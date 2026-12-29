# 三角洲手游的 DRS 如何决定主场景分辨率

**Android 1.201.37119.49 · Vulkan · 离线分析**　这版最有证据支持的手游主路径是 PerfGear 按设备、画质和场景选像素目标，再由普通视口驱动换成主场景绘制比例。引擎内有完整的逐帧动态分辨率算法，但 Vulkan 初始化分支把默认动态驱动依赖的支持位清零。仅把 `OperationMode` 设为 2，仍过不了这一关。

> 这里的 DRS 指动态分辨率缩放（Dynamic Resolution Scaling）。判定它是否工作，要看谁接管了本帧的 `ScreenPercentageInterface`，以及主场景视口是否随有效计时变化。单帧 66%、GPU 忙碌或帧率下降都无法单独回答这个问题。

## 01　先分清谁控制哪些像素

| 控制对象 | 何时决策 | 实际写到哪里 | 本版 Android 证据 |
|---|---|---|---|
| 输出与固定场景目标 | 设备初始化、画质或模式切换 | PerfGear 给出背缓冲短边和场景短边，普通驱动输出主比例 | 能从配置追到原生命令、回调和视图写入 |
| 逐帧主场景 DRS | 状态允许时，按帧事件提交历史计时 | 动态驱动写同一个主比例接口，所有视图共用本次结果 | 功能存在，初始请求关闭，默认 Vulkan 支持检查也不通过 |
| 局部 Pass 降采样 | 粒子重要性系统分别检查各自的时间窗口 | 分离半透明、CustomDepth、Distortion 各有独立 CVar | 三条定时检查都需要 `GIsHD`，项目默认配置为关 |

```text
设备等级 × 有效画质 × 场景       用户偏好 × OperationMode × 暂停状态
            │                                  │
        PerfGear                         动态分辨率状态
       ┌────┴─────┐                    平台支持？本帧启用？
   背缓冲目标   场景目标                        │ 允许时
       │          │                     计时 → 历史 → 比例
   窗口尺寸   普通比例驱动                      动态比例驱动
                  └──────── 视图族主比例接口 ────────┘
                                │
                         主场景有效绘制区域
           HD 局部调度 ──→ 各自 Pass 的比例或 VRS
```

在已核对的视口逻辑中，动态驱动有机会先安装。检查失败且接口为空时才构造普通驱动。如果其他代码已经安装接口，这段也会跳过普通构造。背缓冲仍然提供尺寸基准。Secondary 在视图族的另一个字段上处理。

## 02　PerfGear 如何从设备落到分辨率

**先定档，再选列。** Android 的 `ApmUtil.lua` 第 76–82、143 行读取 QCC 的 `level6`，结果为 0 时再查 `level6_regex`，把等级传给 `SetDeviceLevel`。`AndroidGPMLevelFeature.json` 按 `DeviceLevel` 找行。行内 `BackBufferResolution` 决定输出短边目标，`SceneColorResolutionItem` 按有效画质列取场景短边。帧率档还会限制可选画质。单独处理帧率的路径可跳过这次设备表分发。

| 设备 | 公共默认画质 | 背缓冲短边 B | 默认场景短边 S | 普通比例 P | 同档六列 S，按 VeryLow 到 Super |
|---|---|---:|---:|---:|---|
| L5 | High | 1080 | 900 | 83% | 720、720、720、900、1080、1080 |
| L4 | High | 1080 | 720 | 66% | 720、720、720、720、1080、1080 |
| L3 | Medium | 900 | 720 | 80% | 720、720、720、720、900、900 |
| L2 | Low | 720 | 720 | 100% | 六列均为 720 |
| L1 | VeryLow | 600 | 600 | 100% | 六列均为 600 |
| L0 | VeryLow | 480 | 480 | 100% | 六列均为 480 |

按普通手机局内分支复算，假设有效 Surface 足够大，未命中设备、GPU、平板、LiteHDR 或其他临时覆盖。公共表的 100% 可能只有 480 像素。两个 720 目标，也可能因为输出尺寸不同而分别显示 66% 和 80%。

1. **合并和过滤。** `0x11F9A938`、`0x11F9CE08` 处理设备与特征，特征值 −1 保留已有值。`0x11C476B0` 处理模式下限。`0x11F99394` 至 `0x11F99B44` 先比有效画质字节，再比合并后的同键字符串。L5 从 Low 切 Medium 同为 720，可能没有新命令。同一 Low 从局内进入满足下限的 `LobbyDisplay` 则可升至 900。两种变化都能由模式和表解释。
2. **分别更新输出与场景。** `r.ResolutionByPixel` 通过委托进入 `0x11F9C110`。手机表的背缓冲同步开关六列均为 0。普通分支用背缓冲目标并考虑 Surface 上限，`0x11F9C648` 将像素目标写给 `r.OverrideMobileContentScaleFactor`。另算 `p = 100 × S / B`，严格大于 99 取 100，否则向零截断，尝试写入 `r.ScreenPercentage`。`AndroidEngine.ini` 第 22 行的 80 是原配置值，不再额外乘一次。
3. **写入视图。** 普通驱动按 `K = (P / 100) × (r.FSRScreenPercentage / 100)` 计算，乘积非正回到 1。视图条件允许时再乘逐视图百分比并限制在 0.01–4。`r.SecondaryScreenPercentage.GameViewport` 单独写 `ViewFamily +140`。FSR 比例字段本身无法证明超分 Pass 已执行。

以 L4 High 为例，`720 / 1080` 经整数化得到 66%。若 FSR、逐视图均为 100%，理论绘制短边是 `1080 × 0.66 = 712.8`，实际取整还要看视口。场景目标、窗口、交换链、颜色附件的分配尺寸以及有效视口分别记录。

## 03　为什么请求打开，视口仍走普通路径

**第一关是请求。** `DefaultGameUserSettings.ini` 第 4 行为 `bUseDynamicResolution=False`。`r.DynamicRes.OperationMode` 注册值为 0。默认状态下可以把请求条件写成下面的式子。

```text
request = !paused && (mode == 2 || (mode == 1 && userPreference))
```

`PauseDynamicResolution` 会在已启用时调用关闭接口并把引擎 `+3320` 置 1。`ResumeDynamicResolution` 清掉这个字节，再调用 `0x113BCD00` 重算。`+3321` 才是用户偏好。暂停期间即使 Mode 2 也不会请求启用。恢复会重新读取条件。

**第二关是平台支持。** 这是本次对旧结论的补充。以下地址仅对应本版 Android ELF，偏移均为十进制字节。

| 证据 | 可复核的动作 |
|---|---|
| 识别 Vulkan 对象 | `0x1957F470` 装入虚表 `0x1E8E3748`。重定位的 +40 指向 `0x1957F4F0`，返回字符串 Vulkan。+16 指向 `0x12161CC8`，其中 `0x12161D60` 直接调用 `0x12162DA8` |
| 核对支持位写入 | 该函数检查对象 +88。为空时进入初始化流程，`0x12162E50` 把 `0x20144809` 写为 0，`0x12162E58` 也把另一计时条件 `0x2014480E` 写为 0。已初始化的分支会跳过这段 |
| 核对读取和跳转 | 默认状态 +24 的 `0x1AC68E20` 会检查附加对象和 `0x20144809`。视口针对这个实现内联了同一判断。`0x107A1E34` 读零会落入回退，另一分支的 `0x107A530C` 读零也跳回接口检查 |
| 识别真正的输出 | 动态路径经 `0x107A5320` 检查启用值，`0x107A5378` 调 +32。`0x1AC68EA0` 安装到视图族 +152。`0x107A1E48` 发现已有接口便跳过普通构造，否则 `0x107A1F0C` 写同一槽。`Get/SetScreenPercentageInterface` 在 `0x1B3F96B8/C0` 直接读写 +152 |

**结论范围。** 默认状态、上述初始化生效且没有后写时，Mode 2 也不能让默认动态驱动接管视口。`0x107A52E4` 保留不同支持回调的虚调用。对这一版可见静态路径的结论不能覆盖运行时替换、自定义控制器、其他图形后端或其他版本。也不能由视口回退推断所有计时事件都停止。

`GetDynamicResolutionCurrentStateInfos`（`0x1B2D5B90`）提供了独立的诊断线索。状态值 0 对应无对象或不支持，1 对应支持但关闭且未暂停，2 对应支持且关闭并暂停，3 对应支持且启用。前面三种情况下，两个比例字段保持 −1。状态 3 仍需验证本帧的驱动与视口。

## 04　如果平台支持，反馈算法怎样运转

**对象分工。** 引擎持有状态对象。状态负责启停、帧事件和装入驱动，状态 `+8` 指向共享代理。渲染线程代理持有计时结果、环形历史和当前比例。临时驱动只引用代理与本次 ViewFamily。`0x1AC68E68` 创建 24 字节驱动，`0x1AC6A458` 可为另一个视图族复制驱动并沿用代理。`0x1AC6A3F0` 查上界，`0x1AC6A494` 给各视图写 `min(当前比例, MaxScreenPercentage / 100)`。这条路径没有再乘普通驱动的 P 和 FSR 比例。

| 帧内阶段 | 发生的事 | 本版原生定位 |
|---|---|---|
| 0 帧开始 | 将启用位 +16 复制到本帧记录位 +17。捕获游戏线程耗时，直接或排队交给渲染侧，补上渲染线程耗时 | `0x1AC68FD4`、`0x1AC6AD9C`、`0x1AC6A7A4` |
| 1 动态绘制开始 | 视口发出事件，尝试安装驱动。查询模式记录区域开始 | `0x107A5358`、`0x1AC6B240` |
| 2 动态绘制结束 | 记录区域结束。中间两点只包围动态绘制范围 | `0x107A3F6C`、`0x1AC6B250` |
| 3 帧结束 | 记录帧末并结束本帧记账，清除当前查询索引和标志 | `0x108F4D84`、`0x1AC690CC`、`0x1AC6B388` |

事件数值与名称按调用位置和查询用途标注。`EmitDynamicResolutionEvent` 通过 `0x1B2D5D20 → 0x13AD5748 → 0x107A739C` 分发。该函数比较上一个事件值，能过滤重复事件，并在部分跳号时递归补齐。不同派发入口不能累计为多次独立采样。

**两种 GPU 数据来源。** 初始 `GPUTimingMeasureMethod=0`，从 RHI +1216 取得帧计时，换算后将同一数值写入历史 +12 与 +16。只有另一能力条件成立且方法为 1，才走四个查询点。每组占 72 字节，四个查询位于 0、16、32、48，历史 ID 在 +64。收齐四个结果、ID 仍在窗口内才回填。全帧时间 `D = (t3−t0)/1000`，动态绘制区间 `d = (t2−t1)/1000`。这版默认估算公式用 **D**，没有将 d 再计一次，也没有看到据此先扣掉固定开销。见 `0x1AC6A804–0x1AC6A980`、`0x1AC6B210–0x1AC6B274`、`0x1AC697C0–0x1AC6993C` 和 `0x1AC6332C`。

**每条历史占 24 字节。** `+0` 是产生样本时的线性比例 R，`+4/+8` 是 GT/RT 毫秒，`+12/+16` 是上述 D 与 d，`+20` 是标志 H。两条计时路径分别从两个能力字节取反得到 H。下文只使用已确认的条件，不给标志强加设备语义。

- 本次通过 `DFMLuaSupport.hpp` 第 96–103、180–184 行与 `0x15F1E8B0 → 0x15E97B90` 对齐返回结构。`0x20154588` 和 `0x2015458C` 分别对应 `GameThreadTime` 和 `RenderThreadTime`，与 `0x1AC68FF4` 和 `0x1AC6A7E8` 的来源相同。`RHIThreadTime` 是独立字段。
- 重置路径 `0x1AC68C8C → 0x1AC6A060` 让当前比例回到 1，清有效计数与更新间隔，并使在途查询 ID 失效。接下来第一次建样返回无效 ID。暂停、恢复与重置有不同入口，不能假定每次暂停都会清历史。

### 比例怎样计算和提交

以下按注册初值、正计时和 `OutlierThreshold=0` 复算。15 项注册见 `0x1AC73E94–0x1AC74354` 与 `0x1B1D80FC`，反馈主体在 `0x1AC6316C`。

1. **算两个预算。** F 来自 `t.MaxFPS`。基础预算 B 为 `max(33.3, F > 0 ? 1000/F : 0)` 毫秒，目标 T 为 `0.9 × B`。用 B 判断超预算，用 T 提议比例。F 为 60、90、120 时都得到 B≈33.3、T≈29.97 ms。这里的帧预算与前面背缓冲短边分别属于两段计算。
2. **判 CPU 限制。** 从新到旧看最多 16 条，跳过 D 小于 0 的样本。`cpuBound = GT > D || RT + (H ? 1 : 0) > D`。如果 H 置位且受 CPU 限制，则候选为 `min(R, 1.0)`。其他情况使用 `R × sqrt(T / D)`。H 为 0 时仍要做 CPU 判断，它影响快速路径。
3. **加权和快速降档。** 有效样本的候选按 `1, 0.9, 0.9², …` 加权平均。无 CPU 限制且 `D > B` 时连续数递增，否则清零。连续数到 2 停止回看。只有已采用数大于 0 且等于连续数才清有效历史并跳过常规等待。一条有效超预算记录也可能满足。
4. **控制振荡。** 普通路径上调小于相对 2% 时忽略，否则取 `当前 + 0.9 × (候选 − 当前)`。下调不做这两步。最终夹在 50%–100% 之间。常规变化要求旧间隔计数至少为 8，提交后计数清零。8 是更新函数检查的计数，不能换算为固定的屏幕刷新次数。

| 合成输入，时间按新到旧 | 结果 | 说明 |
|---|---|---|
| 90 FPS，R=1，GPU 40 ms，CPU 很轻，只有一条有效记录 | 立即到 86.56% | `sqrt(29.97/40)`，约保留 74.93% 像素面积 |
| 同上，RT 也为 40 ms，H=1 | 保持 100% | RT 加 1 ms 后超过 GPU，触发 CPU 保护 |
| GPU 32 ms，R=1，旧计数 7 或 8 | 分别为 100% 和 96.78% | 在目标与超预算线之间，只走常规等待 |
| GPU 依次 28、40、40、20 ms，R=1，旧计数 0 | 候选 92.80%，保持 100% | 只采纳前三条，连续数 2 小于采纳数 3 |
| GPU 25 ms，R=0.7，旧计数 8 | 上调至 75.98% | 原建议 76.64%，回升时混合差值 |

以上是反馈模型的合成算例。拿 L4 的普通 66% 乘 86.56% 会得到错误结论。即便动态路径能运行，本版也没有证据表明它会自动用 L4 的 66% 当上界。

## 05　HD 路径怎样单独调整三个 Pass

在 `FParticleSignificanceEvaluateSystem` 中，`0x14A32A58` 按时间间隔调度，`0x14A32B6C/78/84` 分别调用三个检查函数。`g.Significance.ParticleSignificanceTickInterval` 的初值为 0.05。三个函数各自检查 `GIsHD`、自己的 `GPUTimeCheck`、对象与计时接口。三个 `GPUTimeCheck` 的数据初值都为 1，但前面的 HD 条件仍然有效。

| 控制对象 | 高 / 低阈值初值 | 百分比动作 | 消费的 CVar |
|---|---|---|---|
| 分离半透明 | 2.0 / 1.0 | 百分比分支直接降到 50，回升加 25，另有 VRS 分支 | `r.SeparateTranslucencyScreenPercentage` 或 `r.VRS.Significance.Translucency` |
| CustomDepth | 1.0 / 0.5 | 降到配置下限，回升加 25 并夹上限，初始 50–100 | `r.CustomDepth.ScreenPercentage` |
| Distortion | 0.6 / 0.3 | 独立判断，同样有 50、75、100 的初始调节范围 | `r.Distortion.DownsampleScreenPercentage` |

**局部策略有自己的历史窗口。** `Recent5` 与 `Recent10` 分开存储。滚动平均超过高阈值时可请求降档，低于低阈值且满足时间间隔时可请求回升。数组刚填满时不保证立即计算。半透明在 `g.Significance.SeparateTranslucencyScheduleMode=0` 分支允许单次高值触发。`g.Significance.ScheduleMode` 为 1 且两个能力条件成立时，半透明可改走 VRS。三项 `ScreenPercentageTimeThreshold` 数据初值均为 10。这里报告比较使用的原始数值，实际时间单位、采样质量和最终覆盖值未做同机测量。

**为什么不能把这套策略直接套给手机。** `Engine/Config/BaseEngine.ini` 第 2616–2617 行写 `bIsHD=True`，而项目 `DeltaForce/Config/DefaultEngine.ini` 第 298–306 行写 `bIsHD=False`。`0x12202A74–2AF4` 读取该节到 `0x1F5A8214`，还存在 `ISHD` 的命令行覆盖。三个定时检查在 `0x14A32C88`、`0x14A3318C`、`0x14A33664` 读取的正是这个字节。它们的 HD 条件与全场景 Vulkan 支持位彼此独立。半透明写入器还有 `0x14A34B80` 的另一调用点，以上判断限定这三条定时路径。

阈值出自 `0x14A5DF44` 和 `0x14A5E82C–EDD0` 注册引用的 .data 初值。三组历史字段在重定位表 `0x1D6F92B8–93A8`，对应对象偏移 592/608、640/656、680/696。检查函数分别为 `0x14A32BF8`、`0x14A330FC`、`0x14A335D4`，写入器分别为 `0x14A35400`、`0x14A35B10`、`0x14A35DE8`。例外覆盖可对照 `HDDFMPerfGearSettings.json` 第 6399–6405 行和 `ConsoleHDDFMPerfGearSettings.json` 第 11559–11565 行。

## 06　建议的移动端组织方案

以下是可移植的设计建议。**让配置层给出画质边界，让一个主比例驱动拥有写入权，局部 Pass 使用自己的预算。** 这套建议主动连接了设备档和动态上界，DFM 默认动态路径中尚未证实这层连接。

| 模块 | 谁在何时运行 | 输入与输出 |
|---|---|---|
| 1　档位策略 | 游戏线程，设备识别、模式或画质变化时 | 解析背缓冲、静态比例、最小可接受短边、目标渲染 FPS、超分允许范围。输出带版本号的只读策略 |
| 2　状态与回退 | 游戏线程，每帧开始和组装视图族时 | 分开记录请求、支持、暂停原因、计时健康和最终驱动。能力不符、计时持续异常或范围为空时，回到本档固定比例 |
| 3　计时采集 | 游戏线程提交，渲染线程与 RHI 异步回填 | 按帧 ID 关联当时比例、GT、RT、GPU 全帧、可缩放区段及策略版本。延迟、无效、重复、跨策略样本分别计数 |
| 4　比例求解 | 渲染线程，有新样本时 | 在已校准预算下分离 CPU、GPU 和固定开销，短时过载优先降，恢复留滞后。输出绝对主比例、上界与原因 |
| 5　主视图与超分 | 建立 ViewFamily 并渲染时 | 每个视图族只选一个主比例驱动。上界给资源规划，当前值给有效 ViewRect。UI、Secondary、背缓冲和重建输出各自保留自身尺寸 |
| 6　局部 Pass | 仅对有可靠独立计时的 Pass 启用 | 先确认某个 Pass 超支，再调该 Pass 的采样率或 VRS。为每次动作记录归因，避免同一时刻又降低主比例又降低同一效果 |

### 两个落地时必须明确的量

**上界用绝对比例。** 例如 L4 High 的普通结果为 66%，若要求开启 DRS 后画质成本不高于原档位，可把最高绝对比例设为 0.66，再取设备清晰度下限和超分最小输入的较大者作为下限。若团队要求严格的 720 像素，则应明确以 720/1080 的浮点比例和最终整数 ViewRect 为准。两种口径会差几个像素。假如求解器输出 0.60，提交的是 60%，不要再乘 0.66。切换档位时刷新策略版本，使旧样本失效，重置值取本档上限。

**预算用真实渲染节奏。** 若目标是 60 或 90 个真实渲染帧每秒，帧时分别约 16.67 和 11.11 ms。假设试验保留 10% 余量，GPU 目标分别约 15 和 10 ms。临时限帧、显示刷新率、帧预测以及真实渲染 FPS 分开记录。若已测得在当前场景近似固定的 GPU 开销 C，可试验 `R × sqrt((目标−C)/(D−C))`。仅在两项差值均为正、没有 CPU 瓶颈且改变像素量确实能改变耗时时使用。固定开销已超预算时，应先定位固定负载。

### 如何验收

1. **先查是否接管。** 同一帧记录 `Mode / 用户偏好 / 暂停 / 平台支持 / 状态值 / 视图族驱动类型`。查看 `+152` 的实现是普通表 `0x1EB72980`、动态表 `0x1EB49B88` 或其他实现。地址为本版 ELF VA，不能直接当作运行时绝对地址。
2. **再查是否响应。** 固定设备档、画质、地图、视角与输出目标，分段制造 GPU 像素负载、CPU 负载、恢复期。记录历史 ID、GT、RT、D、d、候选、采用值和触发原因。对比启用与普通路径的主场景 Viewport、Scissor、颜色和深度附件、交换链尺寸。单次抓帧只能确认当帧的绘制区域。
3. **最后判断收益。** 将稳定段的 GPU 工作时间、呈现间隔 P95、有效绘制像素、最低比例停留时间和画质波动放在一起比较。若比例降了而 GPU 时间没有下降，先复查计时来源、CPU 等待与固定开销。旧版本抓帧和其他机型设置不纳入同版运行证据。

## 07　依据与复查

本机快照 `1.201.37119.49`，Android arm64 `libUE4.fix.so`，ELF Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。仅用离线资料，未改包、未运行游戏。文中的建议值和合成输入不代表线上配置。旧报告对 CPU 两个字段、暂停字节、Vulkan 支持条件留有疑问，本次按同版返回结构、名称绑定和虚表补齐。

- **分档与普通驱动**　[ApmUtil.lua](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/lua/DFM/YxFramework/Util/ApmUtil.lua) L76–82、143，[DefaultGame.ini](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini) L299、1305–1311，[AndroidGPMLevelFeature.json](file:///F:/dfm_perfgear_tools/json/AndroidGPMLevelFeature.json) L11、165、319、491、681、1006 起，[AndroidDFMPerfGearSettings.json](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json) L110–118。另见[原生分发路径](file:///F:/dfm-workspace/reports/Resolution-Dispatch-20261226.md)、[普通比例公式及例外](file:///F:/dfm-workspace/reports/Resolution-Policy-20261226.md)和[窗口与视口](file:///F:/dfm-workspace/reports/Resolution-Tiers-20261227.md)。
- **开关与诊断**　[用户设置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGameUserSettings.ini) L4，[项目 HD 配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini) L298–306，[引擎基础配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/Engine/Config/BaseEngine.ini) L2616–2617，[DFMLuaSupport.hpp](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMLuaSupport.hpp) L96–103、180–184。[调试面板](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/lua/DFM/Business/Module/ImGuiPanelModule/Panel/ConsolePerfDebugPanel.lua) L21–26 在非主机平台返回，L57–60、85 的参数与 DynRes 文本不能证明 Android 正在调节。
- **名称和执行点**　重定位记录 `0x1EC4B2A8–B3D0` 对齐状态查询、暂停、恢复、事件和偏好。`0x1EC4A618` 的 `CreateNewPreviousFrameTimings_RenderThread` 经 `0x1B2D437C` 到 `0x1AC62F44`。`0x1EC4A678` 的 `RefreshCurentFrameResolutionFraction_RenderThread` 经 `0x1B2D4794` 到 `0x1AC6316C`。`Curent` 沿用样本拼写。当前比例和上界另见 `0x1EC4A6A8–A708`。
- **验证范围**　[动态反馈旧报告](file:///F:/dfm-workspace/reports/Dynamic-Resolution-20261226.md)和[复算模型](file:///F:/dfm-workspace/tools/dynamic_resolution.py)本次复跑了 15 项注册、22 个回调槽和 10 个合成测试。[本次增量核验](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-drs/verify.py)独立核对 13 个槽位、15 组名称绑定、55 处指令、6 个窗口字段和 18 项局部参数。静态结果仍缺同版同机连续帧的最终驱动、有效视口与 GPU 计时，无法量化实战启用比例或节省的毫秒数。

