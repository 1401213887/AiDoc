# S1Game 多人技能组长帧归因：PerfDog × Trace 联合分析（异步 PSO 等待 / 纹理流送 Flush / Slate 动态加载）

对象：S1Game（UE5.5.4 fork，Android）2026-12-16 17:17–17:26 连续采集的多人技能四组用例——**射击、小技能、投掷物、大招**；每组 1 份 `.utrace` + 1 个 PerfDog case。设备 NX809J（Android 16 / CPU canoe / GPU Adreno (TM) 840 / RAM 11G），应用 S1Game `com.sarosgame.S1Game` 1.0 (1)，采集端 PerfDog/12.1.260616。

工具链：PerfDog 概览/分节指标 + S1TraceMCP 离线分析（`frame.range`、`frame.list`、`analyze.frame.lite(includeThreadBreakdown)`、`thread.events`、`thread.top_timers`、`timers.export_aggregated_stats`、`gpu.events`）。

一句话结论：**四组稳态 58.1–59.4fps 但未稳 60（p95 20.8–21.5ms、p99 24.1–24.8ms）；PerfDog Avg FPS 55.12–58.08、1%Low 29.0–32.5。问题集中在 17 个 >33.3ms 严重长帧：异步 PSO 等待 4 帧（66.5–141.0ms，全在大招 trace）、纹理流送同步 Flush 4 帧（33.5–35.2ms，另制造 5 个 26.7–31.0ms 中长帧）、Slate 动态 UI 加载 1 帧（107.2ms）、GT 逻辑/网络/WorldPartition 4 帧、多线程混合 4 帧；24–33ms 中长帧则是 GT/RT/RHI 三线程同时逼近饱和。** 核心优化：技能特效 PSO 预收集+预编译、去纹理流送同步 Flush、消灭帧内 UI 动态加载、削 RHI 线程基线（`RHI_Translate` 占大招窗口 67.3%、≈940 draw/帧）、补 `precise` trace 与 PerfDog 功耗。

## 1. 结论速览

- **帧率**：四份 trace Game 帧均值 16.82–17.17ms（**58.1–59.4fps**），p50 16.61–17.29ms、p95 20.84–21.52ms、p99 24.06–24.77ms。平均帧率排名：大招 59.29 > 小技能 59.21 > 投掷物 59.09 > 开火 58.11；只有开火 trace 中位帧率低于 60（57.85fps）。
- **PerfDog**：Avg FPS 55.12–58.08、Smooth 1.30–2.70、1%Low 29.0–32.5、Min 43.0–47.99。小技能最稳（58.08 / 1.30 / Jank 全 0）；射击 jank 最重（TinyJank 84.38、SmallJank 18.75、Jank 9.38、BigJank 4.69、Stutter 0.2%）；大招 Avg 最低 55.12，且 AppCPU 50.2% / TotalCPU 60.42% / GUsage 69.91% / Peak Mem 3787MB 四项最高。
- **17 个 >33.3ms 严重长帧分五类**：① 异步 PSO 等待 4 帧（大招 141.0/120.4/113.8/66.5ms，总超时 374.9ms）② 纹理流送同步 Flush 4 帧（小技能 34.7/33.5、开火 35.2/33.9）③ Slate 动态 UI 加载 1 帧（开火 107.2ms）④ GT 逻辑/网络/WorldPartition 4 帧（小技能 34.8、投掷物 36.5/34.1/33.6）⑤ 多线程混合/RT 渲染侧 4 帧（大招 38.6/34.5/34.2、开火 33.6）。
- **PSO 等待证据链**：RHI 线程 `RHI_Translate → AddDispatchPrerequisiteGraphics → Prereq->Wait` 阻塞 58.7–132.6ms，GT 随之在 `Frame Sync Time` 等 55.4–131.6ms。`AddDispatchPrerequisite` 在引擎里只被 `PipelineStateCache.cpp` 的 PSO 创建路径调用（graphics 4 处），属运行期现建 PSO 的确定性 stall。
- **中长帧（24–33ms）不是单点阻塞**：抽样帧里 GT `UWorld_Tick` 19–25ms、RT 一帧跑 2 次 `RenderViewFamily`（每次 8–16ms）、RHI busy 同时 ≈ 帧时长；整窗 `RHI ExecuteTask` 占 78.1% / 73.2% / 88.5%（大招 / 投掷物 / 开火），RT `RenderViewFamily` 占 58.3–65.0%。
- **优化顺序**：① 技能特效 PSO 预收集+预编译 → ② 移除纹理流送同步 Flush → ③ UI 动态加载/战斗 HUD 刷新 → ④ 削 RHI 线程基线（`RHI_Translate` 占大招窗口 67.3%、750 万次 DrawIndexedPrimitive ≈ 940 次/帧、开火 `Queue Present` 2.97ms/帧）→ ⑤ RT/GT 减负 → ⑥ 补齐 `precise` trace 与 PerfDog 功耗。
- **局限**：trace 缺 `contextswitch` / `contextswitchesprecise` / `stacksampling` / `memory` 通道，只能做 timer/事件级归因；PerfDog 缺 Power / Battery / RefreshRate / CTemp / GClock；每组仅 1–2 分钟单次短测，不代表长时稳定性。

## 2. 测试概况与 PerfDog↔Trace 数据映射

四组用例在同一台 NX809J 上连续采集（17:17:30–17:26:23），每组先录 `.utrace`、随即在 PerfDog 结束并上传。**注意：trace 文件名与 PerfDog case 名有两组交叉**，下表是按时间戳与时长核对后的真实对应关系（文内统一用 A/B/C/D 称呼）。

| 组 | trace 文件（起录） | Game 帧窗口（时长） | 帧数 | PerfDog case（命名时刻） | 时长 | case ID |
|---|---|---|---|---|---|---|
| A 射击 | 大招 …Client_1…_171730 | 17:17:30 → 17:19:45（134.85s） | 7995 | PD_20261216_17_19_45_射击（17:19:45） | 2m8s | 86122921-… |
| B 小技能 | 小技能 …Client_2…_172036 | 17:20:36 → 17:22:36（120.49s） | 7134 | PD_20261216_17_22_37_小技能（17:22:37） | 2m2s | 0b121be1-… |
| C 投掷物 | 投掷物 …Client_3…_172313 | 17:23:13 → 17:24:49（95.88s） | 5665 | PD_20261216_17_24_47_投掷物（17:24:47） | 1m36s | 91ac4ec5-… |
| D 大招 | 开火 …Client_4…_172519 | 17:25:19 → 17:26:23（63.72s） | 3703 | PD_20261216_17_26_23_大招（17:26:23） | 1m3s | cf1aad43-… |

**映射依据（三处互证）**：① 文件名时间戳（起录）+ Game 帧窗口时长 = 录制结束时刻，与 PerfDog case 命名时间差 ≤2s（A 17:19:44.85↔17:19:45；B 17:22:36.49↔17:22:37；C 17:24:48.88↔17:24:47；D 17:26:22.72↔17:26:23），PerfDog 上传时间比命名时间再晚 1–4s（17:19:49 / 17:22:38 / 17:24:49 / 17:26:25）；② 时长一一吻合（134.85s↔2m8s、120.49s↔2m2s、95.88s↔1m36s、63.72s↔1m3s）；③ 数据特征吻合：jank 最重的 PerfDog 射击 ↔ 4 个 66–141ms 长帧的 trace 大招；最平稳的 PerfDog 小技能 ↔ 最平稳的 trace 小技能。

**名称交叉**：trace「大招」实际对应 PerfDog「射击」，trace「开火」实际对应 PerfDog「大招」；若按同名硬配，trace 大招 134.85s 对 PerfDog 大招 1m3s、trace 开火 63.72s 对 PerfDog 射击 2m8s，时长直接对不上。

完整 case ID：`86122921-c4ef-433f-a1ed-f2f4e592e9dd`（射击）、`0b121be1-4d2b-442e-9746-02cbbf8bbbbb`（小技能）、`91ac4ec5-ad28-48f4-b695-8152d8677d11`（投掷物）、`cf1aad43-8e74-4a92-af36-e1022821b71d`（大招）。

**图 1 · 四组 trace Game 帧窗口与 PerfDog case 的时间线配对（色条 = trace 窗口，条上方 = 同刻结束并命名的 PerfDog case）**

图 1（时间线配对）：A 射击——trace 大招 17:17:30 起录，Game 帧窗口 17:17:30→17:19:45（134.85s、7995 帧），对应 PerfDog 射击（2m8s、Avg 55.84）；B 小技能——17:20:36→17:22:36（120.49s、7134 帧），对应 PerfDog 小技能（2m2s、Avg 58.08）；C 投掷物——17:23:13→17:24:49（95.88s、5665 帧），对应 PerfDog 投掷物（1m36s、Avg 56.74）；D 大招——trace 开火 17:25:19→17:26:23（63.72s、3703 帧），对应 PerfDog 大招（1m3s、Avg 55.12）。横轴为墙钟时间 17:17–17:27。

**Trace 时间轴特点**：4 份 `.utrace` 的 `durationSec` 分别为 1332.5 / 1504.2 / 1637.5 / 1731.3s，但 Game 帧只出现在末尾 63.72–134.85s（前面是录制开始前的空段）；本文所有窗口与统计均取 Game 帧首尾，且已剔除末端 1 个未闭合帧（`frame.range` warning 已注明）。

## 3. PerfDog 指标总览

四组通用口径：PerfDog 概览/分节值；时长 1m3s–2m8s；设备与亮度等环境一致（Brightness 81，射击组 89）。**小技能最稳、大招（D）最重、射击（A）jank 最多**。

| 组 | 时长 | Avg FPS | Smooth | 1%Low | Min FPS | Median FPS | Std(FPS) | Var(FPS) |
|---|---|---|---|---|---|---|---|---|
| A 射击 | 2m8s | 55.84 | 2.70 | 29.0 | 43.99 | 58.00 | 4.58 | 20.96 |
| B 小技能 | 2m2s | 58.08 | 1.30 | 31.9 | 45.98 | 59.97 | 3.52 | 12.38 |
| C 投掷物 | 1m36s | 56.74 | 1.99 | 29.7 | 43.00 | 59.98 | 4.55 | 20.72 |
| D 大招 | 1m3s | 55.12 | 2.45 | 32.5 | 47.99 | 57.48 | 4.77 | 22.74 |

| 组 | Avg(FTime) ms | Std | Var | FTime≥100ms % | Delta>100ms /h | Drop(FPS) /h | Tiny / Small / Jank / BigJank（/10min） | Stutter % |
|---|---|---|---|---|---|---|---|---|
| A 射击 | 17.90 | 4.02 | 16.16 | 0.01 | 27.92 | 225.00 | 84.38 / 18.75 / 9.38 / 4.69 | 0.2 |
| B 小技能 | 17.22 | 2.35 | 5.54 | 0 | 0 | 147.54 | 4.92 / 0 / 0 / 0 | 0 |
| C 投掷物 | 17.63 | 4.53 | 20.52 | 0.02 | 37.13 | 112.50 | 25.0 / 6.25 / 6.25 / 6.25 | 0.3 |
| D 大招 | 18.14 | 3.44 | 11.82 | 0 | 0 | 114.29 | 38.1 / 9.52 / 0 / 0 | 0 |

| 组 | AppCPU %（归一） | TotalCPU %（归一） | TotalCPU≤60% 时间 % | GUsage % | GTemp / BTemp ℃ | Brightness |
|---|---|---|---|---|---|---|
| A 射击 | 40.11 (19.25) | 48.63 (23.33) | 100 | 63.88 | 45.94 / 30.32 | 89 |
| B 小技能 | 44.97 (23.15) | 53.83 (27.73) | 99.19 | 69.88 | 48.67 / 31.07 | 81 |
| C 投掷物 | 41.12 (20.18) | 49.70 (24.39) | 100 | 63.24 | 47.84 / 32.00 | 81 |
| D 大招 | 50.20 (24.95) | 60.42 (30.13) | 48.44 | 69.91 | 49.64 / 32.00 | 81 |

| 组 | Mem Avg / Peak MB | Mem+Swap Peak MB | Swap Avg / Peak MB | Available Avg / Peak MB | Virtual Avg GB |
|---|---|---|---|---|---|
| A 射击 | 3663.4 / 3716 | 4041 | 330.1 / 350 | 2129.9 / 2207 | 22.36 |
| B 小技能 | 3699.8 / 3737 | 4052 | 316.4 / 320 | 2048.3 / 2123 | 22.41 |
| C 投掷物 | 3703.1 / 3743 | 4054 | 312.1 / 313 | 2027.3 / 2067 | 22.41 |
| D 大招 | 3768.1 / 3787 | 4170 | 335.7 / 389 | 2052.8 / 2101 | 22.50 |

**图 2 · PerfDog 四组关键指标（Avg FPS / 1%Low、Smooth、CPU、GUsage 与 TotalCPU≤60% 时间占比）**

图 2（PerfDog 四组对比）：A/B/C/D 的 Avg FPS 依次 55.84 / 58.08 / 56.74 / 55.12；1%Low 29.0 / 31.9 / 29.7 / 32.5；Smooth 2.70 / 1.30 / 1.99 / 2.45；AppCPU 40.11 / 44.97 / 41.12 / 50.20；TotalCPU 48.63 / 53.83 / 49.70 / 60.42；GUsage 63.88 / 69.88 / 63.24 / 69.91；TotalCPU≤60% 时间占比 100.0 / 99.19 / 100.0 / 48.44。

- **帧率与流畅度**：Avg FPS 55.12–58.08、Median 57.48–59.98；Smooth 1.30（小技能）–2.70（射击）。射击 jank 最重：TinyJank 84.38、SmallJank 18.75、Jank 9.38、BigJank 4.69、Stutter 0.2%、Delta(FTime)>100ms 27.92/h；投掷物次之（25.0 / 6.25 / 6.25 / 6.25、Stutter 0.3%、Delta 37.13/h）；大招 Tiny 38.1 / Small 9.52，无 Jank/BigJank；小技能仅 Tiny 4.92。FTime≥100ms 仅 A 0.01%、C 0.02%。
- **CPU**：AppCPU 40.11–50.20%（归一 19.25–24.95%）；TotalCPU 48.63–60.42%（归一 23.33–30.13%）。D 大招压力最大：TotalCPU 60.42%，且仅 48.44% 时间 ≤60%（其余三组 99.19–100%）。
- **GPU**：GUsage 63.24–69.91%。B 小技能 69.88% 与 D 大招 69.91% 最高，A 63.88%、C 63.24%。D 组 CPU+GPU 双高。
- **内存**：Avg 3663.4–3768.11MB，Peak 3716–3787MB（D 最高）；Mem+Swap Peak 4041–4170MB；Swap Avg 312.1–335.7MB / Peak 313–389MB；Available Avg 2027.3–2129.9MB / Peak 2067–2207MB（余量约 2GB）；Virtual Avg 22.36–22.50GB。单次 1–2 分钟无异常增长曲线。
- **温度/功耗**：GTemp 45.94–49.64℃、BTemp 30.32–32.00℃、ThermalStatus 全 0（无热节流；时长短看不出温升）。**缺失**：CTemp/NTemp、GClock、RefreshRate、Battery/Power 全部无数据 → 功耗、降频、帧能耗（FPower）无法评估。
- **网络**：Avg Send 5.23–9.17KB/s、Avg Recv 9.94–22.79KB/s，流量很低。
- **与 trace 的口径差**：PerfDog Avg FPS 比 trace 帧级平均（58.1–59.4）低 1.1–3.7fps；PerfDog 按秒统计对卡顿折算更重，仅作趋势对照，不做绝对数值对账。

## 4. Trace 帧统计与平均帧率

**结论：四组平均帧率 58.1–59.4fps，差距 ≤1.2fps 且主要由「整体帧间隔略大于 16.67ms」决定，而不是由 hitch 决定**——把 >33.3ms 的 hitch 耗时扣掉，平均帧率也只提高 0.02–0.20fps。

| 组（trace） | 窗口 s | 帧数 | Avg ms | p50 ms | p95 ms | p99 ms | Max ms | >33.3ms 帧数 | 平均帧率（帧数/时长） | 1000/AvgMs | 中位帧率（1000/p50） |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A 射击（大招） | 134.85 | 7995 | 16.824 | 16.613 | 21.349 | 24.341 | 141.04 | 7 | 59.29 | 59.44 | 60.19 |
| B 小技能 | 120.49 | 7134 | 16.851 | 16.721 | 21.522 | 24.774 | 34.76 | 3 | 59.21 | 59.34 | 59.81 |
| C 投掷物 | 95.88 | 5665 | 16.885 | 16.763 | 21.382 | 24.062 | 36.53 | 3 | 59.09 | 59.22 | 59.66 |
| D 大招（开火） | 63.72 | 3703 | 17.173 | 17.287 | 20.842 | 24.075 | 107.22 | 4 | 58.11 | 58.23 | 57.85 |

- **口径**：主口径「平均帧率 = 帧数 / 窗口时长」；「1000/AvgMs」为平均帧耗时倒数；「中位帧率 = 1000/p50」。两口径差 0.15–0.20fps（帧耗时合计比窗口时长短 0.20–0.25%，差额来自帧间空隙和末尾未闭合帧）。
- **排序**：大招 59.29 > 小技能 59.21 > 投掷物 59.09 > 开火 58.11（帧数/时长口径，1000/AvgMs 口径同序）。**开火是唯一中位帧率也低于 60 的（57.85fps，p50 17.287ms）**，整体节奏偏慢一档；其余三组常态≈60fps，问题是零星 hitch。
- **p95 / p99 对应的瞬时帧率**：p95 20.84–21.52ms ≈ 46.5–48.0fps；p99 24.06–24.77ms ≈ 40.4–41.6fps——尾部 5%/1% 帧都掉出 60 较多。
- **长帧分布（帧耗时直方图）**：大招 21.7–28.4ms 桶 296 帧、≥28.4ms 19 帧；小技能 ≥23.4ms 约 135 帧（其中 ≥24.7ms 75 帧）；投掷物 ≥23.7ms 74 帧；开火 ≥24.1ms 38 帧。即 24–33ms 的中长帧每组有几十到几百帧，不只那几个 >33ms 的尖刺。
- **与 PerfDog 的关系**：trace 帧级平均 58.1–59.4 vs PerfDog Avg 55.1–58.1，差 1.1–3.7fps（PerfDog 按秒折算）。组合排序一致：小技能最稳、大招/开火最重。

## 5. 长帧根因：17 个 >33.3ms 严重长帧 + 24–33ms 中长帧

**结论：17 个严重长帧可归为 5 类，其中 4 类有明确的单点调用链（PSO 等待 / 纹理流送 Flush / Slate 动态加载 / GT 逻辑与流送）；剩下的 24–33ms 中长帧没有单点，是 GT、RT、RHI 三线程同时逼近 16.7ms 预算的结果。** 帧号均用引擎 `absoluteFrameNumber`（`GFrameCounter`）。

### 5.1 分类总表

| 类别 | 帧数 | 组分布（帧号 / 时长 ms） | 最长 ms | 总超时 ms（相对 16.7ms） |
|---|---|---|---|---|
| ① 异步 PSO 等待（RHI） | 4 | 大招：74628/141.0、74199/120.4、76027/113.8、75537/66.5 | 141.0 | 374.9 |
| ② 纹理流送同步 Flush（RT 等 RHI） | 4 | 小技能：88068/34.7、85056/33.5；开火：99708/35.2、102383/33.9 | 35.2 | 70.5 |
| ③ Slate 动态 UI 加载 | 1 | 开火：100103/107.2 | 107.2 | 90.5 |
| ④ GT 逻辑/网络/WorldPartition | 4 | 小技能：87412/34.8；投掷物：95425/36.5、95873/34.1、92246/33.6 | 36.5 | 72.2 |
| ⑤ 多线程混合 / RT 渲染侧 | 4 | 大招：71422/38.6、73500/34.5、77791/34.2；开火：1388/33.6 | 38.6 | 74.1 |

### 5.2 ① 异步 PSO 等待（4 帧，66.5–141.0ms）

以最大的一帧 74628（141.0ms）为例：GameThread 在 `Frame Sync Time` 停了 129.4ms（`GameThreadWaitForTask`）；同一帧 RHI 线程 `RHI_Translate` 耗 140.9ms，其中 `AddDispatchPrerequisiteGraphics` 子项 132.6ms，卡在 `FTaskBase::WaitWithNamedThreadsSupport` 等一个图事件。其余 3 帧形态完全一致。

| 帧（abs） | trace 索引 | 时刻 s | 时长 ms | RHI AddDispatch 等待 ms | GT wait ms |
|---|---|---|---|---|---|
| 74628 | 3554 | 1257.49 | 141.0 | 132.6 | 131.6 |
| 74199 | 3125 | 1250.16 | 120.4 | 118.0 | 112.4 |
| 76027 | 4953 | 1281.21 | 113.8 | 111.2 | 100.4 |
| 75537 | 4463 | 1272.91 | 66.5 | 58.7 | 55.4 |

**源码链**：`RHICommandList.cpp:494` 定义 `FRHICommandListBase::AddDispatchPrerequisite`，`RHICommandList.cpp:498` 把等待包成 lambda 入队（`EnqueueLambda`），`RHICommandList.cpp:503` 调 `Prereq->Wait()`，`RHICommandList.cpp:506` 在 `LQT_ASYNC_PSO` 下打印 `Blocked on %s pso`。该函数在引擎里**只**被 `PipelineStateCache.cpp` 的 PSO 创建路径调用：graphics 4 处为 `PipelineStateCache.cpp:4261`、`PipelineStateCache.cpp:4311`、`PipelineStateCache.cpp:4592`、`PipelineStateCache.cpp:4642`（compute 2 处为 `PipelineStateCache.cpp:3986`、`PipelineStateCache.cpp:3995`）。

**推断**：4 次都集中在同一段战斗窗口（1250–1281s），形态一致，指向技能/特效材质变体的 PSO 未预热、运行期现场创建。trace 未打开 `LogAsyncPSO` verbose 日志，拿不到 PSO hash 对账。

**图 3 · 三类严重长帧的证据链（thread.events 原始时间线）：PSO 等待 141.0ms / Slate 动态加载 107.2ms / 纹理流送 Flush 34.7ms**

图 3（三类严重长帧证据链，均为 inclusive ms）：
① 异步 PSO 等待（trace 大招 #74628，141.0ms）：GT Frame Sync Time（GameThreadWaitForTask）129.4；RHI RHI_Translate 140.9 → AddDispatchPrerequisiteGraphics 132.6 → Prereq->Wait（等异步 PSO）132.6；GT busy 9.5 / wait 131.6；RHI busy 143.7。
② Slate 动态 UI 加载（trace 开火 #100103，107.2ms）：GT Slate::Tick 97.2 → Slate::DrawWindows 97.1 → MainBattlePanelMobile_C 94.7 → BP_MobileBtnClick_C [BtnGM] 87.2 → GMP_SendMessage SwitchGMShow 87.0 → TryLoadDynamicWidget 86.9；同帧 UWorld_Tick 7.4；RHI WaitForTasks 67.3。
③ 纹理流送同步 Flush（trace 小技能 #88068，34.7ms）：RT FinalizeNewMips 30.2 → LockTexture2DArray_Flush 28.9 → RHICmdList_FlushRHIThread 28.9 → Explicit wait for RHI thread 28.9；GT Frame Sync Time 20.5；RHI 33.3。

### 5.3 ② 纹理流送同步 Flush（4 帧 + 5 个中长帧）

RT 在 `FTextureStreamIn::FinalizeNewMips` 中触发 `STAT_RHIMETHOD_LockTexture2DArray_Flush`，最终走到 `RHICmdList_FlushRHIThread` 的 `Explicit wait for RHI thread`，一帧直接等 27–31ms；部分帧 GT 随后在 `Frame Sync Time` 等 20ms 左右（88068 为 20.5ms、99708 为 20.9ms）。

| 帧（组 / abs） | 时长 ms | RT 主链（inclusive ms） | GT wait ms |
|---|---|---|---|
| 小技能 88068 | 34.7 | FinalizeNewMips 30.2 → LockTexture2DArray_Flush 28.9 → RHICmdList_FlushRHIThread → Explicit wait for RHI thread 28.9 | 20.5 |
| 小技能 85056 | 33.5 | RenderThreadCPU 0.85：RenderViewFamily 14.3（InitViews 4.9）+ FinalizeNewMips 11.1（Lock flush 9.7）+ SubmitBufferUploads 4.1（VirtualDecompress 3.3），RT busy 38.3 | — |
| 开火 99708 | 35.2 | RenderViewFamily 11.0 + FinalizeNewMips 28.5 → Lock 27.4 → wait 27.4；RT busy 44.1 | 20.9 |
| 开火 102383 | 33.9 | FinalizeNewMips 31.9 → Lock 30.8 → wait 30.8；RT busy 33.3 | — |

同一机理还制造了 **5 个 26.7–31.0ms 的中长帧**：小技能 #5961 29.3ms（FinalizeNewMips 22 → Lock 21）、#6885 28.7ms（FinalizeNewMips 24 → Lock 23，GT Frame Sync 19）；开火 #3076 31.0ms（FinalizeNewMips 26 → Lock 24）、#160 30.3ms（FinalizeNewMips 26 → Lock 24）、#1649 26.7ms（FinalizeNewMips 28 → Lock 27）。**它是中长帧的第一大单一来源**（开火 5 个抽样中长帧里 3 个、小技能 5 个里 2 个）。

**源码钩子**：`FTextureStreamIn::FinalizeNewMips` 的 scope 在 `TextureStreamIn.cpp:389`（`TextureStreamIn.cpp:391` 的计时器名）；锁的计时器 `STAT_RHIMETHOD_LockTexture2DArray_Flush` 在 `RHICommandList.cpp:2503`，函数是 `FDynamicRHI::LockTexture2DArray_RenderThread`（`RHICommandList.cpp:2501`），**无条件** `RHICmdList.ImmediateFlush(EImmediateFlushType::FlushRHIThread)`（`RHICommandList.cpp:2505`）。引擎对普通 2D 纹理流送锁有 CVar `r.FlushRHIThreadOnStreamingTextureLocks`（定义在 `Texture2D.cpp:104`，默认 0 见 `Texture2D.cpp:106`；在 `Texture2DMipAllocator_AsyncReallocate.cpp:63` 读取、`Texture2DMipAllocator_AsyncReallocate.cpp:82` 传给 `RHILockTexture2D`），但 2DArray 这把 Lock 不受该 CVar 控制——要避开的是触发 2DArray lock 的这条流送路径本身。

### 5.4 ③ Slate 动态 UI 加载（1 帧，107.2ms）

开火 100103（107.2ms）整帧 GameThread 都在 `Slate::Tick` 里：`Slate::Tick` 97.2 → `Slate::DrawWindows` 97.1 → `DrawWindow` 95.0 → `SWidget_FastPathUpdate` 94.8 → `MainBattlePanelMobile_C` 94.7 → `BP_MobileInputCtrl_C` 87.4 → `Tick Widgets` 87.2 → `BP_MobileBtnClick_C [BtnGM]` 87.2 → `GMP_SendMessage Tag=EnhancedInput.SwitchGMShow` 87.0 → `TryLoadDynamicWidget` 86.9 → `UObject_ProcessEvent_Function_Invoke` 86.9。同帧 `UWorld_Tick` 只有 7.4ms，RHI 有 67.3ms 在 `WaitForTasks` 空等。

这是测试期点 GM 按钮触发（疑似调试操作），但机理是 **帧内同步动态加载 Slate 控件**，正常流程里任何「按需创建/加载动态 Widget」都可能复现同类长帧。

### 5.5 ④ GT 逻辑 / 网络 / WorldPartition（4 帧）

- 小技能 **87412 / 34.8ms**（GT busy 29.8ms）：`UWorld_Tick` 22.8 → `Net Tick Time` 15.1 → `UEnNetConnection_ReceiveFrameDelayedBunches` 15.0 → **`OnRep_UpdateInventoryIdentity` 11.8ms**（`UFunction::Invoke Execute` 11.8）；另 Tick 6.0（TG_PrePhysics `ReleaseTickGroup Block` 2.7 / DuringPhysics 3.0）。
- 投掷物 **95425 / 36.5ms**（GT busy 34.4ms）：`UWorld_Tick` 9.3；`RedrawViewports` 12.2 → `FViewport_Draw` → `UWorld::UpdateLevelStreaming` 11.2 → `WorldPartitionLevelStreaming_28R1A2MVIOBWSQGIW55UMM6NN` 10.4 → **`RemoveFromWorld` 10.4ms（`ActorRouteEndPlay: 146 actors` 1.0ms）**；`Slate::DrawWindows` 9.1 → `MainBattlePanelMobile` → **`BP_Mobile_SkillInfo_Throw_C` 5.9ms**；`ProcessMouseMove` 1.6（`BP_EnhancedJoyStick`）。
- 投掷物 **95873 / 34.1ms**：GT busy 30.2ms，`UWorld_Tick` 24.9ms。 投掷物 **92246 / 33.6ms**：GT busy 33.6ms，`UWorld_Tick` 27.1ms、Slate Tick 3.1ms，verdict `GameThreadCPU` 0.85。

### 5.6 ⑤ 多线程混合 / RT 渲染侧（4 帧）

- 大招 **71422 / 38.6ms**：GT busy 31.5、RT busy 19.2、RHI busy 21.2（混合）；大招 **73500 / 34.5ms**：`RenderThreadCPU` 0.85，RT busy 38.1ms；大招 **77791 / 34.2ms**：`GameThreadCPU` 0.85，GT busy 34.2ms。
- 开火 **1388（absoluteFrameNumber 缺失）/ 33.6ms**：`RenderThreadCPU` 0.85，RT busy 41.1ms，GT wait 25.0ms。
- 这类帧在 `analyze.frame.lite` 多为 `Inconclusive 0.4`：没有单线程打满整帧、也没有明确的 wait 链，属于余量不足时的抖动。

### 5.7 中长帧（24–33ms）：三线程同步逼近饱和

抽样 5 个/份（共 20 帧）的中长帧呈现同一形态：**GT `US1GameEngine::Tick` 16–26ms（主体 `UWorld_Tick` 19–25ms）；RT 一帧内跑 2 次 `RenderViewFamily`（每次 8–16ms，含 `InitViews` 单次 3–5ms（全样本 2.8–6.3ms）、`Scene::UpdateAllPrimitiveSceneInfos` 2.0–5.6ms（最高 7.1ms 见投掷物 95425）、`View Visibility` 2–3ms）；RHI `RHI_Translate` 多段 4–9ms 且 `Queue Present` 部分帧 3–8ms；`RHI busy` 同时 ≈ 帧时长。**

| trace / 抽样帧 | 帧时长 ms | GT busy ms | RT busy ms | RHI busy ms | 主要构成 |
|---|---|---|---|---|---|
| 大招 #3110 | 31.1 | 29.2 | 23.3 | 25.1 | UWorld_Tick 24.4；RenderViewFamily 13+9 |
| 小技能 #4242 | 30.5 | 25.3 | 24.2 | 27.4 | UWorld_Tick 19.5；RenderViewFamily 11+12 |
| 投掷物 #2786 | 26.5 | 21.3 | 23.5 | 16.3 | UWorld_Tick 11.8；RenderViewFamily 10+12 |
| 开火 #3076 | 31.0 | 14.1 | 38.8 | 29.7 | RenderViewFamily 11.0 + FinalizeNewMips 26（flush 24） |

**图 4 · 中长帧抽样：三线程 busy 同时接近帧时长（左）；整窗 RHI ExecuteTask / RT RenderViewFamily 占用率（右）**

图 4（中长帧三线程饱和）：左——抽样帧 大招 #3110（帧 31.1ms；GT busy 29.2 / RT 23.3 / RHI 25.1）、小技能 #4242（30.5；25.3 / 24.2 / 27.4）、投掷物 #2786（26.5；21.3 / 23.5 / 16.3）、开火 #3076（31.0；14.1 / 38.8 / 29.7）。右——整窗占用：大招 RHI ExecuteTask 78.1% / RT RenderViewFamily 64.9%；投掷物 73.2% / 58.3%；开火 88.5% / 58.6%；小技能两项数值缺失（inf）。

**整窗占用**：`RHI ExecuteTask` 占窗口 78.1%（大招 105.3s / 134.85s）、73.2%（投掷物 70.1s / 95.88s）、88.5%（开火 56.4s / 63.72s）；RT `RenderViewFamily` 占 64.9% / 58.3% / 58.6%；小技能该两项含 inf 未统计。

**RHI 线程的三笔开销**：① `RHI_Translate` 大招 90.8s（67.3% 窗口），`FRHICommandDrawIndexedPrimitive` 7,518,638 次（≈940 次/帧）、`SetStreamSource` 21,174,582 次、`SetGraphicsPipelineState` 4,436,827 次、`SetShaderParameters` 10,249,227 次；② `RHI_SubmitToGPU` 大招 14.2s；③ `Queue Present` 开火 11.0s（≈2.97ms/帧），是其它三组（大招 0.33ms/帧、小技能 0.97ms/帧、投掷物 1.07ms/帧）的 3–9 倍。

→ 这就是「平均 59fps 却 p95 21ms、长帧不断」的根源：**三条主线程长期贴近 16.7ms 预算，任何一次 Flush、PSO 等待、OnRep 都会把帧推过 20/33ms。**

## 6. 下一步优化方向（按收益/确定性排序）

**结论：先根除 PSO 等待与纹理流送同步 Flush 这两个确定性 stall（吃掉绝大多数 >33ms 帧），再削 RHI 线程常驻高负载；否则 GT/RT 再怎么优化，RHI 卡一次还是 30ms 帧。**

| 序 | 方向 | 证据与具体动作 | 验收指标（同机同场景复测） |
|---|---|---|---|
| **1** | 消除 PSO 现建等待 | 大招 4 个 66–141ms hitch 全在 `AddDispatchPrerequisiteGraphics` 等 PSO（`RHICommandList.cpp:503`）。对技能特效材质变体做 PSO 预收集+预编译（加载期/进战前 warm-up、PSO precache 资产）；打开 `LQT_ASYNC_PSO` 的 Blocked on pso verbose 日志拿 hash 对账；确保技能释放帧不触发 `AddDispatchPrerequisite*` 等待。 | 大招组 4 个 66–141ms hitch 归零；`AddDispatchPrerequisiteGraphics` 等待 >5ms 次数 = 0 |
| **2** | 去掉纹理流送同步 Flush | `FinalizeNewMips`（`TextureStreamIn.cpp:389`）→ `LockTexture2DArray_Flush`（`RHICommandList.cpp:2503`）→ 无条件 `FlushRHIThread`（`RHICommandList.cpp:2505`）等 21–31ms：mip finalize 移出帧内（分帧/异步）、避开 `LockTexture2DArray` 触发全队列 flush、技能资源提前 prestream、调 streaming 预算与 mip bias；注意 `r.FlushRHIThreadOnStreamingTextureLocks`（`Texture2D.cpp:104`，默认 0）只管 2D 不管 2DArray。 | 单帧 `FinalizeNewMips` < 5ms；`Explicit wait for RHI thread` >5ms 次数显著下降（当前已核实：小技能 4 帧、开火 5 帧） |
| **3** | UI 同步加载/刷新 | `TryLoadDynamicWidget` 禁止帧内同步（GM 等动态控件预加载/异步加载）；`BP_Mobile_SkillInfo_Throw_C` 等战斗 HUD 改脏标记+缓存，避免每帧重建。 | `Slate::DrawWindows` 单帧 < 3ms（当前 107.2ms / 97.1ms 与 5.9ms 两档都要压） |
| **4** | 削 RHI 线程基线（放大器的根） | `RHI_Translate` 占窗口 67.3%（大招 90.8s/134.85s）、≈940 DrawIndexedPrimitive/帧 + 21.2M SetStreamSource + 10.2M SetShaderParameters；先做命令数治理（合批/减少冗余状态切换/剔除），并评估已有 `IsSystemAllowParallelTranslate` / `GRHIPrefAllowParallelTranslateByUser` 并行翻译开关；另查 `Queue Present`：开火 2.97ms/帧（是其它组 3–9 倍），结合 GUsage 69.9% 怀疑队列/GPU 背压。 | RHIThread `ExecuteTask` 占窗口 < 60%；`Queue Present` 单帧 < 1ms |
| **5** | RT 渲染 CPU 减负 | 整窗均值 `RenderViewFamily` 10–11ms/帧（大招 10.95、投掷物 9.86、开火 10.07；小技能该次聚合未返回），帧内两次调用、单次 8–16ms；`InitViews` 单次 3–5ms（四份 trace 的 20 个中长帧抽样全覆盖，范围 2.8–6.3ms、最高开火 584）；`UpdateAllPrimitiveSceneInfos` 3–6ms（中长帧 2.0–5.6ms，7.1ms 仅投掷物 95425）；`VirtualDecompress Update Time(Async)` 3.3ms 仅小技能 85056 单帧（`SubmitBufferUploads` 全窗均值仅 0.13–0.15ms/帧，属个例）。排查可见性/primitive 更新/异步解压上传。 | RT `RenderViewFamily` 单帧 < 8ms；p95 帧时 < 18ms |
| **6** | GT 逻辑热点治理 | (a) `OnRep_UpdateInventoryIdentity` 11.8ms：拆分/延后非关键属性 OnRep；(b) `WorldPartition RemoveFromWorld` 10.4ms/146 actors：分帧卸载/预卸载；(c) `UWorld_Tick` 19–27ms 的中长帧需 `task.query` / timers 细分定位热点 Actor/系统。 | GT 中长帧 `US1GameEngine::Tick` < 12ms；`RemoveFromWorld` 单次 < 3ms |
| **7** | 补齐测量 | trace 用 `-trace=default,precise`（补 `contextswitch` / `stacksampling`）；PerfDog 补 Power / Battery / RefreshRate；关键技能帧打 bookmark。 | 长帧可归因到 off-CPU/preempt；功耗/温升可评估 |

## 7. 附录：数据口径、缺失与复现注意

- **Trace 分析手段**：S1TraceMCP（`TraceMcpS1CLI.exe`，HTTP JSON-RPC，离线只读）——`session.open / status / meta / channels`、`frame.range`、`frame.list`、`frame.get`、`analyze.frame.lite(includeThreadBreakdown)`、`thread.events`、`thread.top_timers`、`timers.export_aggregated_stats`、`gpu.events`。未修改任何 `.utrace`。
- **通道缺失**：4 份 trace 的 `contextswitch`、`contextswitchesprecise`、`stacksampling`、`memory` 均为空，`loadtime`、`module` Missing，`bookmark`/`log` Partial；因此只能做 timer/事件级归因，无法做 off-CPU / 抢占 / 调用栈采样归因。`analyze.frame.lite` 的 `Inconclusive 0.4` 主要因 contextswitch 缺失 + Present 回溯无法定位（`presentBacktrace.primaryCategory` 为空），本文根因以 `thread.events` 原始时间线为直接证据。
- **帧号口径**：对外统一用 `absoluteFrameNumber`（引擎 `GFrameCounter`）；`frameIndex` 只是 IFrameProvider 的 0-based 下标。个别帧 `absoluteFrameNumber` 为 null（如开火 1388、投掷物 2971/2550），已注明。
- **Trace 时间轴**：`durationSec` 1332.5 / 1504.2 / 1637.5 / 1731.3s 包含录制开始前的空段，Game 帧只在末尾 63.72–134.85s；文中 `t=…s` 是 trace 时间轴秒数（非墙钟）。墙钟 = 文件名起录时间 + (t − 窗口起点)。
- **PerfDog 指标**：取自 4 个 case 页面渲染后的概览与分节（`Avg(FPS)` … `Battery`），未取逐秒曲线；`CTemp/NTemp`、`GClock`、`RefreshRate`、`Battery/Power` 页面显示「没有数据」。PerfDog Avg(FPS) 与 trace 帧级平均差 1.1–3.7fps（口径不同）；`TinyJank/SmallJank/Jank/BigJank` 与 trace 帧级 hitch 非一一对应（如投掷物 PerfDog 报 BigJank 6.25，trace 完整帧 max 仅 36.53ms，疑似来自 trace 尾部未闭合帧/测试起止操作）。
- **复现注意**：要拿到 `contextswitch`/`stacksampling`，trace 命令用 `-trace=default,precise`；关键技能帧打 bookmark 便于后续对齐。PerfDog 补 Power/Battery/RefreshRate。每组 1–2 分钟单次短测，结论不代表长时热/功耗稳定性。
- **源码基线**：`D:/GR_DevTest/UE5EA`（branch `++GR+DevTest`，CL 956881，UE 5.5.4 fork）——引用行号以该本地版本为准。
- **相关产出**：`docs/2026-12-16_多人技能组性能分析报告_PerfDog_x_Trace.md`（含逐帧明细与长帧附录）、`docs/2026-12-16_多人技能组_PerfDog性能概况汇总.md`。
