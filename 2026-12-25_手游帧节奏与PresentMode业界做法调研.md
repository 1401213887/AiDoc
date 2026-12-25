# 手游帧节奏 / Present Mode / 锁帧：业界做法调研

> 日期：2026-12-25 · 背景：S1Game 在 120Hz 屏上出现 16.67/25ms 量化台阶（60 / 48.3 / 40.2fps 跳档），
> 我们在 `VulkanSwapChain.cpp` 加了 `r.Vulkan.PresentModeOverride` 把 Android 的 FIFO 改成 MAILBOX。
> 本文收集引擎厂商、平台方、GPU 厂商和已上线手游的公开做法，用于判断这条路线是否合理。
> 只引用能找到出处的公开资料；**没有公开资料的项目内部实现不做推测**。

## 1. 结论速览

| 维度 | 业界主流做法 | 我们当前 |
|---|---|---|
| Present mode | **FIFO**（Android 上只有 FIFO / MAILBOX 满足 vsync 要求，IMMEDIATE 不可用） | 改为 MAILBOX（实验） |
| 帧节奏器 | **Swappy**（Android Frame Pacing 库）或引擎自带 pacer（UE：GDT `VK_GOOGLE_display_timing`） | GDT 已关（`r.Vulkan.ExtensionFramePacer=0`），Swappy 项目里显式关（`a.UseSwappyForFramePacing=0`） |
| 帧率上限 | 软件锁帧 + **目标帧率取刷新率整除值**（120Hz：120/60/40/30；90Hz：90/45/30） | `t.MaxFPS=60`（由 `s1.MaxFPS` 写入，大厅写死 60） |
| 屏幕刷新率 | 用 `setFrameRate()` / Swappy 让面板刷新率**贴合目标帧率**；Android 15 起游戏默认 60Hz，要高刷必须显式申请 | 未调用；设备 SF 显示 `fps=60 @ vsync 120Hz` |
| 掉帧处理 | 稳定降档（60→40/30）+ 动态分辨率保预算，而不是在两个档之间来回跳 | 在 16.67/25ms 之间交替（48.3fps） |

一句话：**业界解决“台阶抖动”的思路是“选一个能整除刷新率的目标帧率 + 帧节奏器让每帧呈现间隔恒定”，而不是去掉 vsync。** MAILBOX 在移动端基本只用于降输入延迟或跑分对照。

## 2. 平台方（Google / Android）

### 2.1 Android Frame Pacing（Swappy）
来源：developer.android.com/games/sdk/frame-pacing、source.android.com/docs/core/graphics/frame-pacing

- 定位：OpenGL/Vulkan 游戏的帧同步库，解决两类问题：
  - **短帧卡顿**：帧做得太快，提前上屏 → 用 `VK_GOOGLE_display_timing` / `EGL_ANDROID_presentation_time` 给每帧打呈现时间戳，**不让帧提前出现**；
  - **长帧卡顿 + 队列填充延迟**：用 `VkFence` 在应用侧注入等待，避免背压堆积。
- **多刷新率**：能把面板刷新率切到最接近目标帧率的值；例：60+90Hz 设备做不到 60 时**降到 45 而不是 30**；60+90+120Hz 设备可用档位 120/90/60/45/40/30。
- **省电**：60fps 内容跑在 120Hz 面板上，每帧被刷两次 → Swappy 会把刷新率设到贴近目标帧率的值。
- 官方推荐配置（关自动模式、手动指定间隔）：
  ```
  swappyAutoSwapInterval(false);
  swappyAutoPipelineMode(false);
  swappyEnableStats(false);
  swappySwapIntervalNS(1000000000L / yourPreferredFrameRateInHz);
  ```
- 官方案例：《Mir 2》接入 Swappy 后 Android Vitals “慢会话”比例从 40% 降到 10%。
- 官方对“非最优方案”的点名：**尽快提交帧**（导致队列填满、背压和输入延迟）、**只靠 Choreographer**（长帧仍会队列填充）。

### 2.2 刷新率 API 与 Android 15 行为
来源：developer.android.com/games/optimize/display-refresh-rate-change、/games/optimize/power

- **Android 15 起游戏默认刷新率为 60Hz**；要 90/120 必须通过 `setFrameRate()` 或 Swappy 显式申请，系统仍可能因电量/温度覆盖。
- 建议：用 `Display.getSupportedModes()` 查面板档位，**UI 上只提供面板支持的帧率选项**；目标帧率稳不住就降一档，“稳定的 60 比不稳定的 120 更好”。
- 测量：`adb shell dumpsys SurfaceFlinger --timestats -clear -enable` 取 present-to-present 直方图（Play 的慢会话指标就是基于 SF 呈现间隔）。

### 2.3 与我们现场数据的对照
- 我们 12-25 设备 `dumpsys SurfaceFlinger`：`activeFrameRateMode={fps=60.00 Hz, vsyncRate=120.00 Hz}` —— 与 “Android 15 游戏默认 60Hz 渲染速率” 的描述一致（**设备 Android 版本待确认**）。

## 3. 引擎厂商

### 3.1 Unreal Engine（官方文档 + 本地 UE5EA 源码）
来源：dev.epicgames.com「移动设备的帧平滑」；本地 `UE5EA/Engine/Source`

| 项 | 官方说明 / 本地默认值 |
|---|---|
| `FrameRateLock` / `bEnableDynamicMaxFPS` | AndroidRuntimeSettings；后者允许 120Hz 设备上 120 |
| `r.setframepace N` | 4.25+ 推荐方式，直接设帧节奏 |
| `rhi.SyncInterval` | 4.24 及更早的旧方式（1=60Hz） |
| `a.UseSwappyForFramePacing` | **默认 0**（本地 `AndroidPlatformFramePacer.cpp:14-22`）；文档称“表现始终比传统 pacer 更流畅，建议开启，计划将来设为默认” |
| `r.Vulkan.ExtensionFramePacer` | **默认 1**（本地 `VulkanAndroidPlatform.cpp:58`），即 GDT 帧节奏器 |
| `r.Vulkan.CPURenderthreadFramePacer` / `CPURHIThreadFramePacer` | 默认 1（`VulkanSwapChain.cpp:55/63`） |
| Android present mode | `SupportsQuerySurfaceProperties()=false` → 恒 FIFO；`-vulkanpresentmode=` 在 Android 上不生效 |

⇒ **UE 官方在 Android 上的设计就是 FIFO + 帧节奏器（GDT 或 Swappy）**，没有提供 MAILBOX 路径——这也是我们必须改代码才能切 MAILBOX 的原因。

### 3.2 Unity
来源：Unity 官方 Support / ScriptReference

- **Android/iOS 上 `QualitySettings.vSyncCount` 一律忽略**，“移动操作系统不允许非同步渲染”；帧率只由 `Application.targetFrameRate` 控制。
- 默认（`targetFrameRate=-1`）在移动端**固定 30fps** 省电。
- 请求值不能整除刷新率时**向下取整到能整除的值**（60Hz 屏请求 45 → 30）。
- **Optimized Frame Pacing**（Player Settings → Android）= Swappy，2019.2 起集成。

### 3.3 腾讯游戏引擎侧公开文章
来源：腾讯技术工程《常说的手机刷新率60Hz、120Hz有什么不同?》（侯鑫，2020-09）

- 用短帧/长帧卡顿图示解释 Android 帧节奏问题，结论同 Google：**UE4.25 / Unity 2019.2 已合入 Swappy**，用呈现时间戳 + fence 解决长短帧卡顿。
- 指出 UE4 接 Swappy 时没用其自动模式，而是按 `r.setframepace` 手动设 `SwappyGL_setSwapIntervalNS`，`SwappyGL_setAutoSwapInterval(false)`。
- 观点：“FPS 不是越高越好”，**帧时间不是刷新周期整数倍时就会出现不均匀呈现**（40fps 不如稳定 30fps 观感好，引 WWDC 2018 苹果的例子）。

## 4. GPU 厂商 / Khronos

来源：Khronos Vulkan-Samples《选择合适的交换链图像数量》（Arm 贡献）、Arm SIGGRAPH 2020《Vulkan on Mobile Done Right》

- 移动 GPU 不支持 IMMEDIATE；**Android 上满足 vsync 要求的只有 FIFO 和 MAILBOX**。
- **应该：用 `VK_PRESENT_MODE_FIFO_KHR` 避免不必要的 CPU/GPU 负载；用三缓冲。**
- **不应该：除非特别需要（如降低输入延迟），不要用 MAILBOX** —— 它会让应用不停提交新帧，CPU/GPU 在没必要时也保持活跃；且请求 MAILBOX 通常会拿到 4 张图（与我们日志 `num images 4` 一致）。
- 想限 30fps 省电：在 **CPU 侧**限帧，同时保持三缓冲。

## 5. 已上线手游的公开可见做法

能查到的公开信息只到“玩家可见行为”这一层，**各项目引擎内部 present mode / pacer 配置没有公开资料，不做推测**。

| 观察 | 来源 | 说明 |
|---|---|---|
| 帧率档位做成**离散选项**（30/60/90/120），高帧率多按**机型白名单**开放 | 百度百科「高帧率模式」，王者荣耀 / 和平精英 / 原神 / QQ 飞车等 | 和“目标帧率取刷新率整除值”一致 |
| 厂商 **MEMC / 独显插帧**（OPPO 超帧、iQOO Q1、Redmi D1）：游戏原生锁 45/60，再插到 90/120 | 手机厂商教程（OPPO / iQOO / Redmi） | 插帧前提是**原生帧率稳定锁在固定档**；原生帧间隔抖动会让插帧失效或增加延迟 |
| 机型对 120 帧做“稳帧”而非“不锁帧” | 同上 | 厂商侧调度也以“稳定档位”为目标 |

## 6. 对我们 MAILBOX 改动的评估

| 问题 | 评估 |
|---|---|
| 与锁帧冲突吗 | 不冲突：`t.MaxFPS` 是 GT sleep，与 present mode 无关（实测锁 60 稳 60，解锁 131fps） |
| 能消掉“台阶”吗 | **只能消掉渲染侧的被迫降档**（超时帧不再被迫等到 25ms）；**显示侧**呈现仍按 vsync 边界，帧时间不是 8.33ms 整数倍时会出现 2/3 个周期交替的不均匀呈现——这正是 Swappy 要消除的 judder |
| 功耗 | 不锁帧时 MAILBOX 会持续出帧（Khronos/Arm 明确不推荐）；锁帧下影响小，但仍多 1~2 张缓冲图（4 vs 3） |
| 设备兼容 | 代码已先查 `vkGetPhysicalDeviceSurfacePresentModesKHR`，不支持则回退 FIFO（不会崩） |
| 与平台指标 | Play 慢会话、厂商插帧都基于“呈现间隔稳定”，MAILBOX 不直接改善这一点 |

## 7. 建议（按业界做法收敛）

1. **MAILBOX 保留为实验/跑分开关**，默认值维持 `-1`（FIFO），不要作为正式包默认配置。
2. **正式方向：FIFO + 帧节奏器 + 整除档位**：
   - 试 `a.UseSwappyForFramePacing=1`（项目 `DefaultDeviceProfiles.ini:1684` 在 `[Android DeviceProfile]` 里显式写了 0，**关闭原因待确认**），或恢复 GDT（`r.Vulkan.ExtensionFramePacer=1`）；
   - 120Hz 设备上目标帧率用 120 / 60 / **40** / 30；对局重负载持续超 16.67ms 时**主动降到 40**（稳定 25ms），比 48.3fps（16.7/25 交替）观感更好、PerfDog Jank 更少；
   - 需要高刷时通过 Swappy 或 `ANativeWindow_setFrameRate` 显式申请面板刷新率，并在设置里只给面板支持的档位。
3. **从根上削减超预算**：动态分辨率（`r.DynamicRes.*` / 屏幕百分比）把重载段 GPU 压回 16.67ms 内，这是台阶问题的真正解法（报告 §3/§8 已证明掉帧段是 GPU/present 受限）。
4. **验证口径**：用 `dumpsys SurfaceFlinger --timestats` 的 present-to-present 直方图（与 Play 慢会话同口径）对比 FIFO+Swappy / MAILBOX / FIFO+GDT 三种配置，而不只看 HUD 平均 FPS。

## 8. 参考来源

- Android Developers — Frame Pacing 库：https://developer.android.com/games/sdk/frame-pacing
- AOSP — 影格放送速度：https://source.android.com/docs/core/graphics/frame-pacing
- Android Developers — 改善刷新率（Android 15 默认 60Hz）：https://developer.android.google.cn/games/optimize/display-refresh-rate-change
- Android Developers — 优化功耗效率：https://developer.android.com/games/optimize/power
- Android Developers — 慢会话：https://developer.android.com/topic/performance/issues/slow-session
- Android Developers — Mir 2 案例：https://developers.android.google.cn/stories/games/swappy
- Epic — 移动设备的帧平滑：https://dev.epicgames.com/documentation/unreal-engine/frame-pacing-for-mobile-devices-in-unreal-engine
- Unity — targetFrameRate / vSyncCount：https://support.unity3d.com/hc/en-us/articles/360000283043
- Khronos Vulkan-Samples — 交换链图像数量与 present mode：https://docs.vulkan.net.cn/samples/latest/samples/performance/swapchain_images/README.html
- Arm — Vulkan on Mobile Done Right（SIGGRAPH 2020）
- Khronos — VkPresentModeKHR：https://docs.vulkan.org/refpages/latest/refpages/source/VkPresentModeKHR.html
- 腾讯技术工程 — 常说的手机刷新率60Hz、120Hz有什么不同?：https://cloud.tencent.com/developer/article/1708360
- 本地源码：`UE5EA/Engine/Source/Runtime/ApplicationCore/Private/Android/AndroidPlatformFramePacer.cpp`、`VulkanRHI/Private/Android/VulkanAndroidPlatform.cpp`、`VulkanRHI/Private/VulkanSwapChain.cpp`；项目配置 `S1Game/Config/DefaultDeviceProfiles.ini:1660-1685`
