# S1Game 帧率限制 — 帧时间片 · t.MaxFPS 原理 · stat unit 等待统计

对象：UE5EA / S1Game Win64 客户端。手段：在 GT 帧首（`UEngine::UpdateTimeAndHandleMaxTickRate`）把每帧补齐到「自然帧长 + 时间片」，用 sleep 让出 CPU 压低帧率，并受下限帧率约束。关键 CVar：`t.FrameWaitSliceMs` / `t.FrameWaitSliceMinFPS`；stat unit 新增 `Wait` / `Slice` 两行。核心结论：GT 与 RT 是流水线，GT 推迟出帧即整条管线跟随，不挑瓶颈线程；等待期间线程挂起，不占 CPU 核。

## 一句话结论与参数

不改渲染管线、不插 RT。GT 每帧开头把本帧补齐到「自然帧长 + 时间片」，等待用 `FPlatformProcess::SleepNoStats` 整段挂起。由于 GT 与 RT 是流水线，GT 推迟出帧就让整条管线跟着慢下来，不挑瓶颈在哪个线程；且等待期间不占 CPU。

| CVar | 类型 / 默认 | 含义 |
|---|---|---|
| `t.FrameWaitSliceMs` | float / 0 | 每帧在自然帧长之上多出的等待时间（ms），0 = 关闭 |
| `t.FrameWaitSliceMinFPS` | float / 0 | 触发下限帧率：自然帧率已低于它则不等待；否则把目标帧长钳到 `1/MinFPS`。0 = 不设限 |

| 场景 | 输入 | 目标帧长 | 结果 |
|---|---|---|---|
| 纯 CPU 有余量 | Busy 11ms，Slice 2ms | 13ms | ≈ 76.9 fps |
| 同上加下限 | Busy 11ms，Slice 2ms，MinFPS 85 | min(13, 11.76) = 11.76ms | ≈ 85 fps |
| RT 瓶颈 | RT busy 16ms，GT busy 5ms，Slice 2ms | 18ms | ≈ 55.6 fps |
| 叠加 t.MaxFPS=60 | Busy 12ms，Slice 2ms | max(12, 16.67) + 2 = 18.67ms | ≈ 53.6 fps（低于上限） |

## 为什么把等待放在 GT 帧首

`t.MaxFPS` 的原理就是「在这一帧把时间补满再放行」，本方案复用同一条路径，只把固定的 `1/MaxFPS` 换成动态目标帧长。

引擎原逻辑：`WaitTime = max(1/MaxTickRate - DeltaRealTime, 0)`（`UnrealEngine.cpp:3546`），在 `UnrealEngine.cpp:3576` 起的块里等满 `WaitEndTime`，再把 `FApp::SetCurrentTime` 设为等待结束时刻（`UnrealEngine.cpp:3664`），`LastRealTime = CurrentRealTime`（`UnrealEngine.cpp:3681`）。因此下一帧的 `DeltaRealTime` 天然不含这段等待，不会自增。

GT 一推迟，RT 本帧就没有新命令可跑，只能等下个 `BeginFrameRenderThread`（`LaunchEngineLoop.cpp:5820`）；GT 在帧尾 `FFrameEndSync::Sync()`（`LaunchEngineLoop.cpp:6488`）又等 RT。整条系统以 GT 出帧节拍为准，所以不挑瓶颈线程。

已废弃的 v1 反例：把等待插在 RT 帧尾 `EndFrameRenderThread`（`LaunchEngineLoop.cpp:5876`）。RT 非瓶颈、本来就在等 GT 时，这段等待被既有空闲吸收，帧率纹丝不动。

图1（GT 帧循环）在 HTML 版中给出：帧首算等待 → 帧时间 → Tick 世界 → 帧尾同步 → 回帧首；帧首下方是 `WaitTime = max(t.MaxFPS 补齐, 帧时间片)` 与 `SleepNoStats`，帧尾下方是「RT 等 GT 投递命令 → 整条流水线跟随 GT 节拍」。

## 目标帧长的四个输入

目标帧长由「忙时 + 管线开销」起步，先与帧率上限对齐，再叠加时间片，最后被下限帧率钳住。

1. **Busy** = `max(GGameThreadTime, GRenderThreadTime, GRHIThreadTime, RHIGetGPUFrameCycles(0))`，与 stat unit 的 Game / Draw / RHIT / GPU 同口径，均为扣除 idle 的忙时（`UnrealEngine.cpp:3406`）。
2. **PipelineOverhead**：忙时最大值会低估真实帧长 —— 线程串行依赖、RT 等 Present / GPU 查询被算作空闲（`SlateRHIRenderer.cpp:971`）、移动端常无 GPU 时间戳。差值 `DeltaRealTime - Busy` 只在连续 ≥2 帧无等待时学习，单步限幅 ±0.5ms、样本上限 0.2s（`UnrealEngine.cpp:3423`）。
3. **帧率上限对齐**：`Natural = max(Busy + Overhead, 1/MaxTickRate)`（`UnrealEngine.cpp:3435`）。GR 有用户帧率上限（`s1.MaxFPS` 经 `GetMaxTickRate` 生效，`UnrealEngine.cpp:13051`），跑满上限时每帧都在等，开销学不到；不对齐就会把时间片整个吃掉。
4. **时间片与下限**：`Target = Smooth + SliceMs`，再 `min(Target, 1/MinFPS)`（`UnrealEngine.cpp:3442`）。目标帧长不大于自然帧长时直接不等待，即「帧率已低于下限就不再压」。

计算顺序（图2 的文字版，箭头按顺序）：

```
Busy = max(Game, Draw, RHIT, GPU 忙时)          ← 四项均为扣除 idle 的忙时
  → Natural = Busy + PipelineOverhead           ← 开销只在连续 ≥2 帧无等待时学习，单步 ±0.5ms
  → Natural = max(Natural, 1/MaxTickRate)       ← 跑满帧率上限时以上限帧长为基准
  → Smooth  = lerp(prev, Natural, 0.1)          ← 约 10~20 帧建立
  → Target  = Smooth + SliceMs                  ← SliceMs = t.FrameWaitSliceMs
  → Target  = min(Target, 1/MinFPS)             ← 仅 MinFPS > 0 时钳制
  → Wait    = max(Target - DeltaRealTime + Carry, 0)   ← Carry 为上一帧等待误差
  → WaitTime = max(Wait, MaxFPS 原等待)         ← 谁更长听谁的；时间片主导则整段 sleep
```

## 等待方式、精度与误差结转

时间片主导时整段 `SleepNoStats` 挂起；Windows 只能睡整毫秒，用跨帧误差结转把平均对齐目标。

- **不自旋**：时间片主导时直接 `FPlatformProcess::SleepNoStats(WaitTime)`（`UnrealEngine.cpp:3595`），绕开引擎原等待尾段的 `while (now < WaitEndTime) SleepNoStats(0)` 让出时间片循环（`UnrealEngine.cpp:3626`）。
- **谁长听谁**：时间片等待与 t.MaxFPS 等待取较大者（`UnrealEngine.cpp:3555`），只在时间片更长时改走 sleep 路径。
- **粒度**：`FWindowsPlatformProcess::SleepNoStats` 把秒截成整毫秒，截成 0 时退化为 `SwitchToThread()`（`WindowsPlatformProcess.cpp:1857`）；引擎启动时已 `timeBeginPeriod(1)`（`WindowsPlatformMisc.cpp:1065`）。
- **误差结转**：`WaitCarry = clamp(期望 - 实际, ±5ms)` 累加到下一帧（`UnrealEngine.cpp:3454`）。0.5ms 级时间片表现为「几帧不等、一帧睡 1ms」，平均对齐目标。
- **阻塞谁**：直接阻塞 GT；RT 是被动推迟，不是我们 sleep 它。
- **不生效分支**：固定帧率（`bUseFixedFrameRate`）与自定义 TimeStep 不会走到时间片逻辑。

时序对比（图3 文字版，均以 RT 瓶颈为例）：

| 情形 | GT | RT | 帧周期 | 帧率 |
|---|---|---|---|---|
| A 未节流 | busy 5ms + 同步等 RT 11ms | busy 16ms（瓶颈） | 16ms | ≈ 62.5 fps |
| B 时间片 2ms | busy 5ms + sleep 13ms | busy 16ms + 空闲 2ms | 18ms | ≈ 55.6 fps |

## stat unit 口径与新增两行

Game / Draw / RHIT / GPU 都是「忙时」，本方案的等待被记为 GT 空闲，不会让 Game 虚高；正因如此新增两行专看等待。

| 行 | 测量区间 | 扣除项 | 本方案的影响 |
|---|---|---|---|
| Frame | 上一帧到本帧的逻辑时间差 | 无 | 包含等待，会变大（这正是压帧率） |
| Game | 相邻 viewport draw 之间的线程时间 | `FThreadIdleStats::Waits`（`UnrealClient.cpp:1878`） | 等待在 `FScopeIdle` 内（`UnrealEngine.cpp:3581`），不计入 |
| Draw | 相邻 Present 之间的 RT 时间 | 全部 RT 等待，含 SwapBuffer / GPU 查询（`SlateRHIRenderer.cpp:971`、`SlateRHIRenderer.cpp:994`） | 不受影响（未阻塞 RT） |
| RHIT | RHI 线程间隔 | RHI 线程 `Waits`（`SlateRHIRenderer.cpp:1029`） | 不受影响 |
| GPU | `RHIGetGPUFrameCycles(0)` | — | 不受影响 |
| **Wait**（新增） | 本帧 GT 总等待 | — | = t.MaxFPS + 时间片合计 |
| **Slice**（新增） | 其中时间片贡献部分 | — | 时间片未主导时不显示 |

数据回路：等待结束处写全局 `GEngineFrameWaitMs` / `GEngineFrameWaitSliceMs`（`UnrealEngine.cpp:3667`），`FStatUnitData::DrawStat` 读回并 0.9/0.1 平滑（`UnrealClient.cpp:388`），参与 UnitMax 统计（`UnrealClient.cpp:501`），在 Game 行之后条件绘制（`UnrealClient.cpp:659`、`UnrealClient.cpp:669`）。字段见 `UnrealClient.h:292`、`UnrealClient.h:309`、`UnrealClient.h:327`，extern 声明见 `EngineStats.h:42`。

判读方法：`Frame - max(Game, Draw, RHIT, GPU) ≈ Wait`。对不上说明瓶颈在没被量到的地方（移动端无 GPU 时间戳、RHI 未独立线程等），此时 Wait 行就是最直接的证据。

## 已知限制与失效条件

- **只能压低、不能抬高**：目标帧长小于自然帧长时等待恒为 0。下限帧率的作用是「别再压」，不是「拉上来」。
- **VSync**：帧长被吸附到刷新间隔整数倍，时间片稍大就掉一档（16.7ms → 33.3ms）。GR 默认 `r.VSync=0`。
- **移动端 GPU 时间戳**：`RHIGetGPUFrameCycles` 常返回 0，GPU 瓶颈不可见，只能靠 PipelineOverhead 在无等待帧学到的值兜底；节流期间负载变化而开销冻结时，效果偏小。
- **自激防护**：`r.RenderThreadTimeIncludesDependentWaits=1` 时 Draw 改用 CriticalPath 口径，会把等待期内的 RT 帧间空闲计入 RT 时间并自我放大；实现检测到该 CVar 即弃用 RT 项（`UnrealEngine.cpp:3410`）。
- **卡顿污染**：长卡顿会让 `DeltaRealTime - Busy` 出现巨大样本，故要求连续 ≥2 帧无等待 + ±0.5ms 单步限幅；仍可能被连续卡顿带偏，需看 Slice 行确认实际生效值。
- **亚毫秒时间片**：Windows 只能整毫秒 sleep，0.5ms 级靠跨帧结转，单帧 0/1ms 交替，平均正确、逐帧不平滑。
- **与 t.MaxFPS 同时使用**：取较大值，实际帧长是「上限帧长 + 时间片」，不是两次相加。

## 实现位置（file:line）

| 文件 | 位置 | 作用 |
|---|---|---|
| `UnrealEngine.cpp` | 3387 / 3393 | 两个 CVar 定义 |
| `UnrealEngine.cpp` | 3398 | namespace `FrameWaitSlice` 状态 |
| `UnrealEngine.cpp` | 3406 | `SampleBusyFrameTime`：四项忙时取最大 |
| `UnrealEngine.cpp` | 3415 | `ComputeWaitTime`：目标帧长与等待量 |
| `UnrealEngine.cpp` | 3546 | t.MaxFPS 原有补齐计算 |
| `UnrealEngine.cpp` | 3551 | 时间片与 MaxFPS 等待取较大者 |
| `UnrealEngine.cpp` | 3581 | 等待被 `FScopeIdle` 包裹（口径关键） |
| `UnrealEngine.cpp` | 3595 | 时间片主导时整段 `SleepNoStats` |
| `UnrealEngine.cpp` | 3626 | 引擎原让出时间片等待循环 |
| `UnrealEngine.cpp` | 3454 / 3458 / 3657 | `OnWaitFinished`：误差结转与无等待帧计数 |
| `UnrealEngine.cpp` | 3667 / 14745 | stat unit 全局赋值 / 定义 |
| `EngineStats.h` | 42 | 两个全局的 extern 声明 |
| `UnrealClient.h` | 292 / 309 / 327 | `FStatUnitData` 平滑值 / 原始值 / 采样数组 |
| `UnrealClient.cpp` | 388 / 501 / 659 / 669 | 读回并平滑 / Max 统计 / 两行绘制 |

## 验证方法

```
stat unit                 # 打开面板，确认出现 Wait / Slice 两行
t.FrameWaitSliceMs 2
t.FrameWaitSliceMinFPS 60
```

预期：Frame 变大，Game / Draw / RHIT / GPU 不变，`Wait ≈ Frame - max(Game, Draw, RHIT, GPU)`；压到下限后 Slice 自动收窄或消失。

验收要点：① Slice 平均值与设定值一致（误差结转生效）；② 场景压到低于 MinFPS 时 Slice 归零而不是继续压帧；③ RT 瓶颈场景下 Draw 不变、Frame 变大（说明 GT 在定节拍）。

## 变更记录

- v1：RT 帧尾注入等待 —— 已作废（RT 非瓶颈时被空闲吸收，且亚毫秒依赖自旋）。
- v2：改为 GT 帧首按 t.MaxFPS 原理补齐，纯 sleep 让出 CPU；补 PipelineOverhead 学习、帧率上限对齐、自激防护、卡顿限幅。
- v2.1：stat unit 增加 Wait / Slice 两行。
