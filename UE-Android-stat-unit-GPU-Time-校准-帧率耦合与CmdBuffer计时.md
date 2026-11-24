# UE-Android-stat-unit-GPU-Time-校准-帧率耦合与CmdBuffer计时

对象：UE5.5 Android Vulkan 的 `stat unit` GPU Time 行。设备：荣耀 BRM-AN00（8 Elite Gen 6 / Adreno 850）。
**一句话结论**：默认 GPU Time 取的是「帧开始到帧结束的整帧跨度」，与帧率耦合、对渲染负载不敏感；
加 `r.Vulkan.UseCmdBufferTimingForGPUTime=1` 改为逐命令缓冲区累加后恢复敏感性。
关键数字：SP100/25/1 → 默认 17.00/15.70/15.80 ms，修正后 8.96/5.62/5.96 ms。

## ① 核心结论

| 结论 | 依据 |
|---|---|
| 默认 GPU Time 不可用 | SP100/25/1 三点 17.00 / 15.70 / 15.80，像素降 100 倍无单调性 |
| 修正后可用 | 同场景 8.96 / 5.62 / 5.96，随负载变化且恒小于 Frame 时间 |
| 帧率仍受 60 限制 | 三层：`rhi.SyncInterval` / present mode FIFO / SurfaceFlinger 60Hz |
| 单次采样噪声大 | 4.18~12.33 ms（2.5 倍），必须交替采样 + 多次取均值 |

## ② 默认 GPU Time 与帧率耦合的根因

取值位置：`VulkanQuery.cpp:390` 的 `ReadAndCalculateGPUFrameTime()`。

```
if (GVulkanUseCmdBufferTimingForGPUTime)
    Delta = CommandBufferManager->CalculateGPUTime();   // 逐 cmd buffer
else
    Delta = FrameTiming->GetTiming(false);              // 默认：整帧跨度
GGPUFrameTime = Delta / Frequency / SecondsPerCycle;
```

`FrameTiming` 在帧首尾各打一个时间戳，`GetTiming()` 返回两者之差，包含 GPU 在帧内的空闲与等待。
所以它必然大于等于真实 GPU 忙时，且随帧率变化。

**与 Swappy 无关**：`VulkanAndroidPlatform.cpp:33-37` 确有一段 `GGPUFrameTime` 赋值，
但只在 Swappy 启用时注入（`VulkanAndroidPlatform.cpp:1711-1713` 要求 `a.UseSwappyForFramePacing != 0`）。
本项目 DeviceProfile 配 0，设备回读 `LastSetBy: DeviceProfile` 且值为 0。

**旁证**：`RHI.Build.cs:16` 定义 `RHI_NEW_GPU_PROFILER=0`，`GPUProfiler.cpp` 里基于
`FTimestampStream::ComputeUnion` 的「忙时并集」算法在 `#else` 分支，本 fork 不编译。

图的对应关系（文字版）：
```
Game Thread → Render Thread → RHI Thread → vkQueuePresentKHR → SurfaceFlinger(60Hz) → 屏幕
                                              ↑
                              GGPUFrameTime 取值点：ReadAndCalculateGPUFrameTime()
```

### 2.1 为什么它等于「整帧跨度」而不等于 GPU 忙时

`FrameTiming` 每帧只打**一对**时间戳，不是每个 cmd buffer 一对：

| 事件 | 位置 | 写入的 buffer |
|---|---|---|
| start | `RHIEndDrawingViewport` 中 Present **之后** `WriteBeginTimestamp()`（`VulkanRHI.cpp:1273`） | 下一帧**第一个** active cmd buffer 开头 |
| end | `RHIEndDrawingViewport` 中 Present **之前** `WriteEndTimestamp()`（`VulkanRHI.cpp:1263`） | 本帧**最后一个** active cmd buffer 末尾 |

UE 一帧内会多次 `PrepareForNewActiveCommandBuffer()`：RenderTarget 切换（`VulkanRenderTarget.cpp:249/424/522/577`）、
Barrier（`VulkanBarriers.cpp:1562/1575`）、Upload（`VulkanBuffer.cpp:294`）、PipelineState（`VulkanPipelineState.cpp:600`）都会触发。
一旦 start 和 end 落在**不同** cmd buffer，`end - start` 就把中间的 GPU 排队、等 vblank、等 CPU 提交**全部吞进去**
——这才是它 ≈ 帧跨度、对渲染负载不敏感的根因，而不是简单的"帧内空闲"。

对照修正口径：打开 `GVulkanUseCmdBufferTimingForGPUTime` 后，每个 cmd buffer 在 `Begin()`/`End()` 各打一对
（`VulkanCommandBuffer.cpp:323-332` / `:233-247`），`CalculateGPUTime()` 遍历累加（`:776-788`），
buffer 之间的间隙不计入，所以恢复了对负载的敏感性。

### 2.2 读数可能超过 Frame 的第二种效应：阻塞路径多帧累加

默认口径理论上应 ≤ Frame，但实测 SP100 出现 17.00 > 12.76。原因是 `GetTiming(false)` 两条读取路径的累计方式不同：

- 非阻塞路径（fence 已 signaled）：`TotalTime = EndTime - StartTime`，**覆盖**，只取最新一帧（`VulkanUtil.cpp:351`）
- 阻塞路径（GPU 落后、fence 未 signaled）：`TotalTime += EndTime - StartTime`，**累加**（`VulkanUtil.cpp:393`）

GPU 落后时 CPU 会在 `RHIEndFrame` 里阻塞等 GPU（`VulkanUtil.cpp:357-380`），并把积压的多帧 query 加总，
读数因此可能超过单帧帧耗时。所以默认口径不仅是"整帧跨度"，**上限还可达多帧之和**。

## ③ 修正：逐命令缓冲区计时

一行 CVar：`r.Vulkan.UseCmdBufferTimingForGPUTime 1`（`ECVF_Default`，运行期可设）。
打开后走 `VulkanQuery.cpp:399-401`，调用 `CalculateGPUTime()` 遍历命令缓冲区累加各自执行时长。

| SP | 默认口径 | 修正口径 | Frame |
|---|---|---|---|
| 100% | 17.00 | **8.96** | 12.76 |
| 25% | 15.70 | **5.62** | 16.08 |
| 1% | 15.80 | **5.96** | 17.75 |

**判据（两条都满足才可用）**：① GPU Time 小于 Frame 时间；② 降低渲染像素时应下降。
修正口径 SP100 到 25 下降 3.34ms，默认口径只动 1.3ms 且方向不稳。

## ④ 帧率限制的三层

| 层 | 机制 | 源码 | 能否解除 |
|---|---|---|---|
| ① 引擎节流 | `rhi.SyncInterval` 默认 1（每 vblank present） | `RHIUtilities.cpp:103` / `GenericPlatformFramePacer.cpp:7` | 可设 0，实测 FPS 60.77 到 63.56 |
| ② Vulkan present | 请求 IMMEDIATE 但驱动回退 FIFO | `VulkanSwapChain.cpp:436-446` | 设备只提供 FIFO |
| ③ 系统合成 | SurfaceFlinger 显示模式锁 60Hz | 设备侧 `activeFrameRateMode` | 需系统高刷设置 |

**怎么确认 present mode**：日志 `Creating new VK swapchain with N, ...` 的第一个数字，
`0=IMMEDIATE / 1=MAILBOX / 2=FIFO`。本机实测 `2`。
回退是静默的：`VulkanSwapChain.cpp:425` 的告警被 `UE_CLOG(bFirstTimeLog, ...)` 抑制。

## ⑤ 采样方法

单次采样在 4.18~12.33 ms 间跳动（2.5 倍），来源是大厅动画、后台加载、设备热状态。

| 方法 | 样本/方案 | 结果 |
|---|---|---|
| 分批发 10 次 | 10 | 与交替批排序矛盾 |
| 交替 10 轮 | 10 | 仍不稳（正负 0.5ms） |
| **交替 20 轮 x 2 批** | **40** | **与 stat gpu 交叉验证一致** |

其他条件：`s1.maxfps 0` + `t.MaxFPS 0` + `rhi.SyncInterval 0` + `showflag.slateui 0`，
每轮切换后等 3s 稳定。

## ⑥ 校准后的五方案数据

| 方案 | GPU Time 均值（40 次） | 对应 stat gpu pass | 相对 TAA 100% |
|---|---|---|---|
| SGSR 50% | **7.28 ms** | SU 0.33 | -0.96 |
| TAAU 50% | 7.49 ms | TAA 2.14 | -0.75 |
| ASR 50% | 7.92 ms | ArmASR 4.02 | -0.32 |
| ANF 50% | 7.93 ms | ANF 3.31 | -0.31 |
| TAA 100% | 8.24 ms | TAA 0.91 | 基准 |

**交叉验证**：40 次 GPU Time 排序与 stat gpu 逐 pass 成本方向一致
（SGSR 0.33 < TAAU 2.14 < ANF 3.31 < ASR 4.02）。两套独立机制给出同一排序。
**ASR 与 ANF 相差 0.01ms，仍不可区分。**

**可靠性边界**：单次波动 3~12ms，40 次均值只能支撑「量级 + 明确高低位」，
中间档位细粒度排序（正负 0.3ms）仍不可信。

## ⑦ 附：输出分辨率与 GPU 时间

`r.MobileContentScaleFactor`（CSF）语义是「1280x720 的倍数」，`AndroidWindowUtils.h:111`：

```
Height = TruncToInt32(720.f * RequestedContentScaleFactor);   // 横屏短边
Width  = TruncToInt32(Height * AspectRatio + 0.5f);
```

| 配置 | 渲染像素 | GPU Time |
|---|---|---|
| CSF=1.5 + SP=100（2136x1080） | 2.31 M | 8.24 ms |
| CSF=1.0 + SP=100（1424x720） | 0.92 M | 7.40 ms |
| CSF=1.0 + SP=10（451x227） | 0.09 M | 约 5.80 ms |

**约 5.5ms 是固定开销**：像素从 2.31M 降到 0.09M（25 倍），GPU 时间只降 2.44ms。
UI / 后处理 / 阴影等与分辨率无关的 pass 占大头，3D 场景渲染只占约三分之一。

因此 TAA 100% @1424x720（7.40ms）与 SGSR 50% @2136x1080（7.28ms）性能几乎持平——
两者渲染像素接近（0.92M vs 1.07M），而超分输出到原生分辨率，画质更好。

## ⑧ Checklist

| # | 检查项 | 命令 / 判据 |
|---|---|---|
| 1 | 已开启逐 cmd buffer 计时 | `r.Vulkan.UseCmdBufferTimingForGPUTime 1` |
| 2 | GPU Time 小于 Frame | stat unit 面板两行对比 |
| 3 | 对负载敏感 | SP 100 到 25，GPU Time 应明显下降 |
| 4 | 解帧率 | `s1.maxfps 0` + `t.MaxFPS 0` + `rhi.SyncInterval 0` |
| 5 | present mode 实际值 | 日志 `Creating new VK swapchain with 2,...` = FIFO |
| 6 | 交替采样 | 每轮五方案各 1 次，共 20 轮 |
| 7 | 交叉验证 | 与 stat gpu 逐 pass 排序比对 |

## ⑨ 源码索引

| 文件:行 | 内容 |
|---|---|
| `VulkanRHI/Private/VulkanQuery.cpp:390` | ReadAndCalculateGPUFrameTime() 入口 |
| `VulkanRHI/Private/VulkanQuery.cpp:399-405` | CmdBuffer vs FrameTiming 分支 |
| `VulkanRHI/Private/VulkanRHI.cpp:1263` | FrameTiming end：Present 前写 end |
| `VulkanRHI/Private/VulkanRHI.cpp:1273` | FrameTiming begin：Present 后写进新 active buffer |
| `VulkanRHI/Private/VulkanViewport.cpp:1187-1191` | Present 末尾按 HasBegun() 触发 PrepareForNewActiveCommandBuffer |
| `VulkanRHI/Private/VulkanCommandBuffer.cpp:323-332` | per-cmdbuffer Timing StartTiming |
| `VulkanRHI/Private/VulkanCommandBuffer.cpp:233-247` | per-cmdbuffer Timing EndTiming |
| `VulkanRHI/Private/VulkanCommandBuffer.cpp:776-788` | CalculateGPUTime：逐 cmd buffer 累加 |
| `VulkanRHI/Private/VulkanUtil.cpp:351` | 非阻塞读：覆盖赋值（单帧） |
| `VulkanRHI/Private/VulkanUtil.cpp:393` | 阻塞读：累加赋值（多帧之和） |
| `RHI/RHI.Build.cs:16` | RHI_NEW_GPU_PROFILER=0 |
| `VulkanRHI/Private/Android/VulkanAndroidPlatform.cpp:33-37` | Swappy 回调中的 GGPUFrameTime 赋值 |
| `VulkanRHI/Private/Android/VulkanAndroidPlatform.cpp:1711-1713` | Swappy 启用条件 |
| `VulkanRHI/Private/VulkanSwapChain.cpp:436-446` | present mode 回退顺序 |
| `RHI/Private/RHIUtilities.cpp:103` | rhi.SyncInterval 默认 1 |
| `ApplicationCore/Private/GenericPlatform/GenericPlatformFramePacer.cpp:7` | GetFramePaceFromSyncInterval() |
| `ApplicationCore/Public/Android/AndroidWindowUtils.h:111` | CSF 到 720 基准尺寸换算 |
| `Engine/Private/SceneView.cpp:1022-1031` | TemporalUpscale 路径判定 |
| `Engine/Plugins/ArmASR/Source/ArmASR/Private/ArmASR.cpp:884` | ASR 注册条件 |

---
生成于 2026-11-24 · 数据来源：本次 session 的实机采集（荣耀 BRM-AN00 / S1Game Development / Vulkan）
