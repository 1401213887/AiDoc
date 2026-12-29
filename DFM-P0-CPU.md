# DFM 与 S1Game 的移动 CPU 渲染架构

[四项总览](DFM-P0.md) · 01 · Android Vulkan 主视图 · 2026-12-29

**S1Game 先测移动 BasePass 的准备任务有没有赶在绘制前完成，再决定要不要加并行。** 本地 GR 的视图可见性由渲染线程（RT）推进，视锥和相关性计算仍可分给工作线程。Android Vulkan 下常规动态网格收集回到 RT。BasePass 在阴影初始化之后才单独派发准备任务，最后由同一条 `Draw()` 路径录制。只调高 `r.RHICmdWidth` 无法把这段工作拆开。

DFM 最有价值的做法是把帧末组件更新、视图初始化、命令准备和 RHI 线程分开控制。包内有按可分配核心数收缩并行的路径，外部画质表还保留软件遮挡异步处理的选项。**可借鉴的是按阶段做减法，先在工作线程紧张的机型做单变量对照。** 目前没有同版设备时间线支持直接照抄一组零值。

| 优先级 | 从时间线上先找什么 | 决策 |
|---|---|---|
| P0-1 | 转向或进格时，RT 卡在缓存建命令，还是阴影后 BasePass 准备任务拖到第一次消费 | 前者查批大小、重建来源和灯光依赖，后者先测 `r.MeshDrawCommands.ParallelPassSetup`，再测延后同步 |
| P0-2 | 多人、武器和特效密集时 `DynamicPrimitive` 是否占住 RT，游戏线程（GT）的更新任务是否同时抢核 | 先按代理类型和视图数减少重复收集，独立验证 GT 更新策略。Android Vulkan 有平台限制 |
| P0-3 | RT 等提交栅栏、RHI 翻译长、驱动提交或呈现等待，哪一项挡住下一帧 | 分离队列积压和 CPU 工作，再决定是否做 RHI 线程对照。先保留现有移动 RenderPass 和子通道 |

范围以 [本机 Build.version](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L1) 的 UE 5.5.4、`++GR+DevTest`、CL 1374017 及工作区实际文件为准。DFM 使用 [Android 1.201.37119.49 原生文件](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so)，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。下文原生地址和结构偏移均为十六进制，槽号和计数为十进制。函数名只用于已知源码或可见标签。**配置表示候选设置，分支表示有这条路，历史帧只能证明当时的提交。本文没有新增手机实测。**

## 1　DFM 在哪里选择串行，在哪里等

### 1.1　先分清三类配置

[DefaultEngine 的 ConsoleVariables](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1106) 写入 [LowCpuModeEnabled=True 和 Threshold=4](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1128)。[原生文件](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so) 的 `0xA489830/884` 将两项绑定到 `0x1F73BB48/0x1F0D2848`。在 `0xA4852C4–364`，另一个全局标志 `0x200EBBA0` 和启用位都要非零，随后有符号比较，返回值 **大于** 阈值就跳过。通过时可见日志 `UDFMGameInstance Apply CVar for LowCpuMode`，并以节名 `LowCpuMode` 调用 `0x10DBF50C`。另一个标志在 `0x115677B8–C8` 接收对象 `+0x78` 的 bit 1，和 [UCommandlet.IsClient](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L30285) 布局相符，本文保留这个前置条件。

比较用的 `0x10C2B890` 在 `0x10C2BB20–68` 汇总位计数并缓存，原生格式串是 `%d cores and %d assignable cores`。`0x10C2B8EC–914` 优先返回非零的可分配核心数，零时回退到总数。举例说，若两个前置标志成立且配置未被覆盖，总数 8、可分配 4 可以通过，分配 5 就跳过。这个构造例不能推断某款八核手机的实际档位，也不能把 4 当成 UE Worker 数。

| 控制对象 | 包内证据 | 独立的外部 Android 表及原生限制 |
|---|---|---|
| GT 帧末更新、视图初始化、Pass 准备 | [DefaultGame 的 LowCpuMode](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L1531) 写 `AllowAsyncRenderThreadUpdates=0`、`r.ParallelInitViews=0`、`r.MeshDrawCommands.ParallelPassSetup=0`，也关动画、阴影收集等并行项 | [帧末更新](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L1331)、[InitViews](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L1351)、[命令准备](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L1371) 的 Level1–6 基础列均为 0。各行还有编辑器、PIE、运行时标志，未还原该局应用顺序 |
| 软件遮挡 | [AndroidEngine](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L300) 有 `r.SOC.TriggerOpt` 等独立配置 | [Sched_ParallelOcculusionCulling](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L1451) 的 `r.SOC.AllowAsyncProcess` 六列均为 1。并行策略可以分阶段配置，无法由此确定逐帧建了任务 |
| RHI 并行算法、后端线程 | [LowCpuMode](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L1541) 写 `r.RHICmdUseParallelAlgorithms=0`。[项目 ConsoleVariables](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1191) 另写 `r.Vulkan.RHIThread=0` | [OpenGL 的 AllowRHIThread=1](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L37) 只适用于对应后端。[引擎里 Vulkan=1 的段](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/Engine/Config/BaseDeviceProfiles.ini#L897) 是 Lumin。不能用它覆盖 Android 的判断 |
| 缓存与合并 | [专用动态实例化](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L466) 为 0，[Mobile.SupportGPUScene](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L501) 为 False，[TrackCacheMeshDrawCommandShader](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L220) 为 0 | `0x1A373298/32FC` 分别以 1、0 注册 `r.MeshDrawCommands.UseCachedCommands` 与 `.DynamicInstancing`。关跟踪、关某条合批路线都不能推出缓存失效 |

### 1.2　从视图到 BasePass 的静态调用证据

以下位置均可在 [该版 ELF](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so) 复核。把 `0x10324404` 的首参称作 P，`C = P + 0x190`。同一偏移配合调用者、参数和原生标签一起判断，未将 GR 的结构布局套用到 DFM。

| 节点 | 可复核的调用和判断 | 对 CPU 分析的含义 |
|---|---|---|
| 视图阶段 | 移动大函数 `0x10ACB618` 中 `0x10ACCEB8 → 0x108865E8`，其 `0x10886BC8 → 0x10B825F0`。`0x1A390DA0–DD4` 以 1 注册 `r.ParallelInitViews`，槽 `0x203A2050` | `0x10B839D8–3A70` 一条路径用槽所指 `+4 == 0` 生成 W2，另一个前置测试失败直接给 1。`0x1082445C–98` 对项数 ≤1 或 W2 低位为 1 的路径在本地循环，`0x108244E4–F0` 可用并行度为零也退回。开关为 1 仍可能串行 |
| 动态网格 | `0x1A38FEEC–FF08` 单独注册 `r.ParallelGatherDynamicMeshElements`，存储地址 `0x203A1CB0` | 已查现有引用索引及代码段内 ADRP 后 64 条同寄存器直接寻址，确认注册，未闭合到移动代理调用。间接访问、寄存器转移仍可能存在。不能据 `ParallelInitViews` 或这个名字推断实际收集线程 |
| 缓存选择 | `0x10402A80–AC8` 读取 `UseCachedCommands` 槽、记录标志、Pass 表和存在位，`0x10402C0C–C4C` 组装可见记录。部分失败进入 `0x1040417C`，存在位缺失另跳 | [先前逐字段分析](file:///F:/dfm-workspace/reports/Mobile-Draws-20261226.md#L63) 的样例是槽 7/8。缓存机制有证据，主 Pass 2/3 的命中率未知 |
| 两个移动 Pass | `0x1088921C` 的 BasePass、`0x10889458` 的 StaticBasePass，依次在 `0x108893D8/89620` 以 W4=3、2 调 `0x10324404`。相应视图槽为 `+0x4538/+0x4530` | 两条准备路线可以分开。槽名不足以给所有动态代理或所有静态物件分类 |
| 准备和事件 | `0x19F8FA34` 以 1 注册 ParallelPassSetup。`0x103248C0–E8` 在槽 `0x20330578` 所指 `+4 < 1` 或全局指针为空时直接调 `0x1092EA54`。另一侧 `0x10324A94–AEC` 构造任务、派发并写 `P+0x350` | 关闭后仍要装配命令，只改变执行位置。提前派发能否省时取决于首次消费之前有多少可重叠工作 |
| 合并 | `0x1032450C/52C` 分写两个标志。`0x10931020–24` 测的是 `P+0x19`，通过时 `0x10931120–24` 传 W2=1，经 `0xFE61518` 到 `0x19DADCA0`。另一个标志为 `P+0x1A` | `0x19DADEA8–EF0` 至少比较相邻记录键、无效键和低三位模式，受限分支还有容量等条件。[合并及拆分反例](file:///F:/dfm-workspace/reports/Mobile-Draws-20261226.md#L80) 只说明算法能力。GPUScene 为 False 的配置不能用来宣称该分支在本局执行 |

### 1.3　关键增量是同一个 BasePass 事件可以更早被检查

在 [移动原生路径](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so) 上，`0x10ACEBAC → 0x104F8738`，可见 `0x104F8B00 SceneColorRendering`，随后 `0x104F8D38 → 0x104EAD28`。进入这个分支后，从视图 `+0x4538` 读出的 P 与上面槽 3 对位。

1. **第一次检查受另一项实例化设置影响。** `0x19D6C814–838` 以 0 注册 `r.DynamicInstancingAlternative`，对象槽 `0x202FC778`。`0x104EAF74–B8` 读值，正数跳过这段。否则 `0x104EAFBC–C4` 取 `P+0x350`，非空进 `0x104EF818–8CC`，再在 `0x104EAFE4–EC` 传 `P+0x2E0` 和 3 给 `0x104F71A8`。目前未证明这里一定完成实例合并。
2. **到绘制前还有一次。** `0x104EB060–88` 在 `P+0x374 ≥ 1` 时再看 `P+0x350`。非空走 `0x104EF8D0–98C`，把事件放入单元素列表，调用 `0x2006DC18` 所指对象的虚表 `+0x58`，返回后读 `P+0x60` 的计数。两次检查可以遇到已经完成的同一个事件。没有时间线就不能相加成两段阻塞。
3. **为什么判断为等待。** `0x10ACCF60 → 0x10AD57D0` 另一条分支检查独立事件 `0x20137450`，有 `0x10AD5824` 的 `FRHICommandListBase::WaitForDispatch` 诊断字符串，`0x10AD588C → 0x105882C0` 用同一对象、同样的单元素列表和虚槽 `+0x58`，随后 `0x10AD5914–30` 重查状态。两条路径的调用形状支持“等任务”的解释。这个诊断分支没有提供现场死锁证据。
4. **提交还可能再拆。** `0x104EB0B8` 可走 `0x104EF9B4 → 0x10EE01EC` 包装。另一路 `0x104EB0D4–E4` 在 `P+0x1D0` 非零时进入带额外元数据的路径，`0x104F0660` 和循环内 `0x104F06A0` 均可经 `0xFE5DD0C` 到 `0x19F97C94`。这是命令提交层，距驱动 `vkQueueSubmit` 还有距离。

还有一个容易漏掉的条件。`r.DeferredMeshPassSetupTaskSync` 在 `0x19F8FD50–84` 注册为 1。`0x19BC9E10–34` 也读 `+0x4538` 送入 `0x19F58E1C`。若 `P+0x1D0` 为零就清输出返回。否则开关为零时 `0x19F58E88` 先调用 `0x19DA795C` 消费并清除 `C+0x60` 回调，后续非批处理分支 `0x19DA859C` 也可调用它。**安装该等待回调本身有限制。** `0x10324494–A0` 用 `i32(X1+8)>2` 生成 `P+0x10`，`0x103248EC–F0` 仅在其非零时转至 `0x10324F24–50`，经 `0xFE5C7B4 → 0x19DA78F8` 安装 `0x19F8B514`，它才会检查 `P+0x350` 并写 `C+0x50`。保留这个数值条件，不能把该回调推广到每一条 Android 路径。

### 1.4　分开看录制、RHI 与历史帧

`0x1958B11C–158` 以 1 注册 `r.Vulkan.RHIThread`。Vulkan 初始化段 `0x12162E1C–EA4` 两次查询对象槽 `0x2006CB90`，分别把“非零”和“大于 1”写到 `0x20144810/814`。`0x19576168–1BC` 读数据槽 `0x2006CB98`，小于 2 可直接返回空。另一处 `0x1A3769F4–6A44` 将后一个能力位和额外输入相与，并另读 `r.RHICmdWidth` 槽 `0x20137218`。这说明能力和宽度是两道判断。前述项目 INI 写 0，尚缺该局最终值、BasePass 是否进入分片录制以及实际 RHI 线程模式。

**历史反例，版本未知。** 对 [15 帧清单](file:///F:/dfm-workspace/reports/Frame-Inventory-20261228.tsv#L1) 和 [事件表](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L1) 按 `code` 复算，逐帧 Draw 数均对齐。收录的 3,489 条 Draw、65 条 Dispatch 中，每帧各见 1 个 queue 值、2 个 batch 值和 2 个 cb 值。仅看烬区 [J3H 的 656–1040 行](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L656)，380 条 Draw 中 126 条 `instances>1`。[EID 287](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L688) 和 [1397](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L951) 都有 558 个实例，管线不同。事件表无法区分预制实例和 CPU 动态合批，两个 cb 也无法证明两名录制线程或恰好两次队列提交。

## 2　S1Game 一帧怎样走到提交

这里跟踪 Android Vulkan、移动着色路径、主视图最终场景色。仅深度、SceneCapture、TriCluster 专用批次和独立阴影 Pass 需要另查各自入口。项目配置中 [Android_Low](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1808) 和 [Android_Mid](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1858) 选择 Forward，[Android_High](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1891) 选择 Deferred。实验必须复核设备父链、包内配置和实际 Pass，尤其要把 Deferred 单独的 [MobileCharacterForwardPass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L2589) 算进去。

```text
GT  帧末组件更新 → CalcSceneView → BeginRenderingViewFamilies → FDrawSceneCommand 排队
RT  Scene.Update → OnRenderBegin 的回调 → LaunchVisibilityTasks → 移动 InitViews
    ├─ 先行任务：灯光可见性、静态网格与缓存准备（取决于前置与调度）
    ├─ RT 推进：视锥 → 遮挡 → 等缓存 → Relevance → 动态网格 → 等 VT / 收集完成
    └─ 常规 MeshPass 准备 → Finish → 阴影初始化或可见列表 → 单独发 BasePass Setup
       → BuildRenderingCommands 或晚些合批时消费 Setup → RDG 执行 → Draw 再检查
RHI 命令列表 → Dispatch → Translate / Finalize → Submit → Vulkan 安全提交点 → vkQueueSubmit
```

上图箭头表示依赖或调用先后。任务能否和其他工作重叠，取决于发起与首次使用之间的时间，图中的检查点不一定产生等待。

### 2.1　GT 更新与视图入口

- [项目控制台配置](file:///D:/GR_DevTest/S1Game/Config/DefaultEngine.ini#L349) 写 `AllowAsyncRenderThreadUpdates=2`、`AsyncRenderThreadUpdateBeginPosition=3`。[LevelTick](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LevelTick.cpp#L810) 对应 0 在 GT、1 在 GT 使用 ParallelFor、2 异步任务配合 ParallelFor。异步入口还检查 [模式、Scene 和 SkeletalMeshUpdater](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LevelTick.cpp#L1511)。
- 本地 [GameEngine](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/GameEngine.cpp#L1965) 在 TickObjects 前调 Finish、之后调 Start，后一个调用点本身没有 `==3` 判断。位置 0–2 还有 [LevelTick 中的早启动点](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LevelTick.cpp#L2293)。[Finish](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LevelTick.cpp#L1536) 有上下文才收齐任务。[SendAllEndOfFrameUpdates](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LevelTick.cpp#L1569) 可把未完成工作接到骨骼更新的前置任务上。[异步分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LevelTick.cpp#L1461) 仍在 GT 调用 Update_GameThread。跟踪组件更新时要配对具体任务，不能仅按函数出现顺序推断同一批工作。
- [CalcSceneView](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/GameViewportClient.cpp#L1688) 构造玩家视图，再到 [BeginRenderingViewFamily](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/GameViewportClient.cpp#L1940)。[BeginRenderingViewFamilies](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L6421) 再发送帧末更新。[入队点](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L6587) 已有 CSV 项 `DrawSceneCommand_StartDelay`，测的是入队到 RT 开始的间隔。RT 经 [RenderViewFamilies_RenderThread](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L6242) 调 Render，再执行 GraphBuilder。
- [FFrameEndSync](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp#L6468) 还会受到 [RT 栅栏、r.OneFrameThreadLag、r.GTSyncType 与 VSync](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/UnrealEngine.cpp#L14164) 的约束。GT 的帧末长等待可能来自前帧积压。应沿栅栏找生产者，再评估 GT 本帧工作。

### 2.2　可见性主流程由 RT 推进，内部仍有并行

[移动 Render](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L1340) 先调用 [OnRenderBegin](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L4676)。它先设置 `PostStaticMeshUpdate` 回调，再调 `Scene->Update`。[回调触发处](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/RendererScene.cpp#L7694) 传入 AddStaticMeshesTask。回调里 [准备视图状态并启动可见性](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L4764)，随后 [InitViews](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L1481) 做 [PreVisibility、FX 准备和处理 RT 任务](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L630)。

| 决策或消费点 | 当前分支会做什么 | 观察时容易漏掉什么 |
|---|---|---|
| 可见性调度 | [TaskSchedule 注册](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L596) 为 1。[FVisibilityTaskConfig](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5021) 碰到 `IsMobilePlatform` 就切为 RenderThread。线程能力、并行查询能力和调试显示也可触发回退 | [整图异步分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6310) 才把 BeginInitVisibility 接在传入的前置任务上。移动 [ProcessRenderThreadTasks](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6672) 自己逐视图调用 BeginInitVisibility。改 0→1 不能越过平台判断 |
| 视锥与光源 | [ComputeLightVisibility](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6303) 仍能先发任务。[视锥分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5661) 可对 AlwaysVisible、FrustumCull 用 ParallelFor，缺线程能力或自定义剔除器不安全会串行 | RT 参与和等待分块。粒度见 [FrustumCull 和 Relevance](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5091)，前者按位图字对齐，后者按包，不能用一个“任务数”描述 |
| 遮挡 | [WaitOcclusionTests](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneOcclusion.cpp#L2435) 有独立 RHI 线程才进入，按缓冲帧数、视图族查 [提交栅栏](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneOcclusion.cpp#L2490)。随后 [软件遮挡优先，另一侧运行串行查询上下文](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6720) | 提交栅栏等待、读取查询结果、CPU 软件遮挡分开计。先核实是否有有效 ViewState 与查询，不能把这段全记为 GPU 阻塞 |
| 缓存与相关性 | RT 在 [6763 行](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6763) 等 CacheMeshDrawCommandsTask，再枚举可见位，Finalize 还要等 [相关性前置任务](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5445)。[Finalize](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L3240) 在未提前启动包时对包做 ParallelFor，再合并 | 进格出现尖峰时需同时看缓存准备、包内 ComputeRelevance 和串行归并。一个等待函数的总时长不能代表缓存构建全部工时 |

**低档反例。** 引擎 [AndroidEngine](file:///D:/GR_DevTest/UE5EA/Engine/Config/Android/AndroidEngine.ini#L175) 将软件遮挡写为 0，项目 [Android_Low](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1819) 写为 3，并关硬件查询、HZB 和实例遮挡。[当前分配代码](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneOcclusion.cpp#L522) 在 ES3_1 及以下仅对 Snapdragon 分支创建对象，其他所列方法会 Reset。另有 [PVS 工作线程门槛](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5048)，实际按 `min(Worker数,16) > r.PVS.MinWorkerThreads` 重写启用值，[注册默认](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L250) 为 6。等于 6 时也不通过。

[PVS.Parallel.CommandFunction 默认 0](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L231)，此时一处 PVS 判断位于 [OcclusionCullPrimitive](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L3920)。若软件遮挡已接管，就不能假定同一视图也走了查询上下文里的 PVS。只有切到非零并通过其他条件，[显式 PVS 阶段](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6698) 才在软件遮挡前执行，`PVS.Parallel.Cull` 也才有机会控制该处串并行。实测先记录有效 PVS 数据、候选数和两个分支命中，防止把“多做了剔除”算成并行收益。

### 2.3　动态网格与静态缓存走两条路

**动态代理收集（GDME）。** [AndroidEngine](file:///D:/GR_DevTest/UE5EA/Engine/Config/Android/AndroidEngine.ini#L143) 写 `r.Visibility.DynamicMeshElements.Parallel=0`。即使改为 1，[IsParallelGatherDynamicMeshElementsEnabled](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/PrimitiveSceneProxy.cpp#L153) 还要求 `GSupportsParallelRenderingTasksWithSeparateRHIThread`。该值在 [Vulkan 初始化](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanRHI.cpp#L1050) 由平台能力决定，[Android 实现](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/Android/VulkanAndroidPlatform.h#L130) 直接返回 false。沿此初始化路径，[GetNumDynamicMeshElementTasks](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L674) 返回 0，调大 [r.Visibility.DynamicMeshElements.NumMainViewTasks](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L658) 或关闭 RHI 线程都不会自动解锁。

1. [启动时](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6217) 把 GPU Skin Cache 接到动态收集前置事件。[掩码收集](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6521) 会等这个事件，再整理主副视图掩码。此处即使没有异步 GDME，也可能依赖别的工作。
2. 有异步上下文时，[过滤](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6397) 仍检查代理 `SupportsParallelGDME()`。没有时 [整体移到 RT 列表](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6453)，通过 [RenderThread_Local 任务](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5780) 调 [Proxy->GetDynamicMeshElements](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5884)。常规单组或 `SinglePassGDME()` 只调用一遍，其他情况可能按有效 ViewFamily 分组多次调用。[本地宏默认启用](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Public/Misc/Build.h#L572) `LQT_NIAGARA_DYNAMIC_INSTANCING`，该宏生效时还有按需的 [第二轮](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6492)。
3. [ProcessRenderThreadTasks 末尾](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6824) 收 RT 本地任务、光源与相关性。等待期间线程可以做本地工作。[FinishGatherDynamicMeshElements](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6854) 再等 VT、动态收集及可选第二轮，提交上下文，独立发起 SetupMeshPasses。把 VT 等待归给动态网格会误导优化方向。

**可复用的是合格的静态命令。** [移动 BasePass 和 CSM 注册](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L1647) 都有 CachedMeshCommands。[AddStaticMeshes](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/RendererScene.cpp#L7262) 后，[CacheMeshDrawCommandsTask](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/RendererScene.cpp#L7560) 依赖静态网格、两份材质表达式相关任务，移动额外接入 `CreateLightPrimitiveInteractionsTask`。局部灯光或材质变动可能把成本带到 RT 的缓存等待点，需按任务边核实。

- [r.AsyncCacheMeshDrawCommands](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L4683) 控制是否请求外层异步，还要过多线程 Shader 创建能力。移动路径另排除常规 `CacheMaterialUniformExpressions` 异步请求。[RDG 的 AddSetupTask](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Public/RenderGraphBuilder.inl#L586) 在条件不满足时等前置再执行，关闭 ParallelSetup 且前置已齐时直接执行，未齐时仍可挂 Inline 任务。外层请求为 1 不保证后台独立运行。
- [CacheMultithreaded 和 BatchSize](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PrimitiveSceneInfo.cpp#L61) 则控制内部构建。非编辑器按 [SceneInfo 分批](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PrimitiveSceneInfo.cpp#L591)，支持多线程时 [ParallelForTemplate 构建，再逐批 DeferredFinalize](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PrimitiveSceneInfo.cpp#L801)。合并和建桶仍有串行成本。
- [UseCachedCommands](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L238)、Pass 标志、网格资格与本帧 `bCanCache` [一起判断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L1671)。[距离渐隐和抖动 LOD](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L2390) 可使当帧失去资格，转 [DynamicBuildRequests](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L1768)。若资格成立但该 Pass 索引为负，所示分支不追加可见命令，也不自动转入重建。统计必须分开记录命中、失去资格、无该 Pass、真正动态代理四类。

### 2.4　为何 Finish 后还有 BasePass 准备和等待

[常规 SetupMeshPass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L5382) 特意跳过移动 BasePass 与 MobileBasePassCSM。[Finish](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6893) 等的是上游计算和外层 MeshPassSetup，无法保证每个 Pass 子任务都已结束。对最终场景色，[移动 InitViews](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L998) 随后初始化阴影或准备可见列表，再调 [SetupMobileBasePassAfterShadowInit](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L585)，同时交入已有命令、动态网格、临时重建请求和 CSM 列表。

| 步骤 | 实现条件 | 性能含义 |
|---|---|---|
| 分配与派发 | [DispatchPassSetup](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1528) 估算 MaxNumDraws。非空时 [三条件](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1606) 为允许性能线程、`r.MeshDrawCommands.ParallelPassSetup>0`、`GIsThreadedRendering`。按 [按需创建 Shader 的能力](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1656) 决定是否追加资源初始化任务 | 这组条件独立于 GDME 的 Android 能力位。关并行走调用者内联，BasePass 在此会占用 RT。它也会影响其他 Pass，需按 Pass 拆分 |
| 生成、排序 | [PassSetupTask](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1183) 先按 CSM 可见性合并列表，处理动态命令，更新视图状态，再 [排序](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1295)。移动 BasePass 的专用排序键更新还检查 `EarlyZPassMode != DDM_AllOpaque` | 合并 CSM 列表用于选取正确命令。实例压缩是后一步。命中缓存仍有逐帧成本 |
| 压缩 | [ES3_1 的 UseGPUScene](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderUtils.cpp#L1780) 取 [项目编译宏或缓存](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Public/ReadOnlyCVARCache.h#L66)，[缓存读取](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/ReadOnlyCVARCache.cpp#L111) 对应的 [BaseEngine](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L3812) 配 1。GPUScene 下 [建桶](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshPassProcessor.cpp#L2936)，[SetupDrawCommands](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1299) 直接传 `true` | [DynamicInstancing](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L346) 虽写入上下文，但 [Draw](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1899) 的 GPUScene 分支走 InstanceCulling。单关 `r.MeshDrawCommands.DynamicInstancing` 不能保证这里停止压缩 |
| 同步 | [注册等待回调](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1636) 后，[BuildRenderingCommands](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1790) 在上下文启用且 [r.DeferredMeshPassSetupTaskSync](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L46) 为 0 时先等。注册值为 1，能否延后还取决于 [BeginDeferredCulling](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingManager.cpp#L148) 的 GPUScene、[批处理开关](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingManager.cpp#L17)、ImmediateMode、实例和已注册视图 | [正常模式且批处理上下文未处理](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L1444) 才能入批返回，随后 [MergeBatches](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingMergedContext.cpp#L29) 消费异步批。回退会就地等待。Draw 仍 [检查 TaskEventRef](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1897)，不可重复计等待 |

**先排除阴影命令数量不齐。** [CSM 合并](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L220) 在启用动态 CSM 且需要逐物件选择时，等长列表可按位置选取。两份列表不等长会触发 [一次性诊断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L262)，其后 [按 ScenePrimitiveId 尝试重新对齐](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L341)，无对应 CSM 命令时保留普通命令。若见 `[CSM-mismatch]`，应先核对材质和阴影接收，分离首次诊断成本与后续回退。

[压缩判定](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2355) 要求相邻、有效且相同的 StateBucketId、相同 CullingPayloadFlags 与 ISM 抖动标志。[默认还要比较](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L83) GPU 实际消费的剔除描述。UniformBufferView 路径受批容量和间接绘制限制。相邻键 `A A B A` 在其他条件相同时可得到三组，两个 A 的 LOD 边界不同还会分开。不要为减少组数关闭描述匹配，否则深度与 BasePass 可能各自选中不同实例。[提交循环](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2639) 又会按 NumBatches 追加绘制，压缩后命令条数不能直接当作驱动 Draw 数。

### 2.5　并行录制有三个容易误判的信号

**实际入口。** [Forward 单 Pass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2589)、[Forward 多 Pass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2666)、[Deferred 单 Pass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L3219)、[Deferred 多 Pass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L3370) 都进入 [RenderMobileBasePass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePassRendering.cpp#L699)。这里直接调用 `BasePass.Draw`，而通用 [Dispatch](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1947) 才按 Worker 数、`r.RHICmdWidth` 和 [r.RHICmdMinDrawsPerParallelCmdList](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneRendering.cpp#L545) 拆任务，另有 [DispatchDraw](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1822) 的并行命令列表路线。

- **名字不能作证。** [Draw](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1883) 和 [Dispatch](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1932) 都报 `ParallelMdcDispatchDraw`。甚至 [SubmitDrawCommands](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2586) 的普通执行体也能显示 `DrawVisibleMeshCommandsAnyThreadTask(BasePass)`。必须看到多份不同命令列表、独立任务及其线程和依赖，才能认定分片录制。
- **RDG 与 Pass 内部任务分开判断。** [IsParallelExecuteEnabled 和 IsParallelSetupEnabled](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderGraphPrivate.cpp#L624) 显式排除 Mobile、OpenGL 和 Vulkan Mobile SM5，最终还要与 [Builder 标志](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderGraphBuilder.cpp#L705) 相交。此处不阻止前述代码显式派发的普通 UE Task、TGraphTask 或 ParallelFor。
- **搜索命中要看所属平台。** 项目 [RHICmdWidth=1、RDG.ParallelExecute=0](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L547) 在 Windows_CPU_Low，[Vulkan.RHIThread=0](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L2118) 在 Lumin。两处都不能证明 Android 配置。另查 [UseParallelAlgorithms](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Public/RHICommandList.h#L5675) 和 [锁存判断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1942)，单独运行 RHI 且平台能力为 false 时此通用条件也不成立。

### 2.6　从命令列表到 Vulkan 队列

1. [SubmitDrawEnd](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshPassProcessor.cpp#L1769) 按索引、间接参数等选择 Draw 调用。以 [DrawIndexedPrimitive](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Public/RHICommandList.h#L3949) 为例，Bypass 直接进上下文，正常路径先记录 RHI 命令。测 RT 录制要和实际执行这些命令的线程分开。
2. [Vulkan CVar 注册值 1](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanRHI.cpp#L64)。[初始化](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanRHI.cpp#L1038) 在非 Dump Layer 分支用 `!=0` 给 RHI 线程支持位，`>1` 给并行执行能力位。实际运行再看 [StartRenderingThread](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderingThread.cpp#L626)、[`-norhithread`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderingThread.cpp#L842) 与 [r.RHIThread.Enable](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderingThread.cpp#L1609) 的专用线程或任务线程模式。**注册默认值允许单独 RHI，未打开并行翻译能力。** 实际包仍需核验。
3. [ImmediateFlush](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1767) 区分只等任务、派发和强制 Flush。[执行器](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1637) 等各列表的 DispatchEvent，执行 RHI_Dispatch、[RHI_Translate](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1278) 和 [Finalize](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1384)，再让 RHI_SubmitToGPU 依赖全部 TranslateEvents。[线程选择](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1028) 会将无法异步的工作放回 RT 本地。强制 Flush 或提交且不允许异步时，[RT 等完成事件](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1692)。这只表示 CPU 提交链的同步。
4. 即便后端能力通过，[并行翻译入口](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1597) 仍检查 `r.RHICmd.ParallelTranslate.Enable`、GPU Profile 状态及工程策略。[本地默认](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L380) 配合 [IsConfigAllowParallelTranslate](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L446) 会在 `NumberOfCoresIncludingHyperthreads() <= 8` 时限制并行翻译。另有 [逐列表概率和显式覆盖](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1093)，覆盖键确实拼作 `r.RHIPref.AllowParallelTranslateByUser`。关闭这层限制不能补足后端能力。它和 DFM 的 assignable cores、GR 的 Worker 门槛各有口径。
5. [FSubmitState::Submit](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L1463) 进入 [Vulkan RHISubmitCommandLists](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanCommands.cpp#L1546)。Immediate 上下文请求提交，已开始且位于 RenderPass 外才在此执行 [SafePointSubmit](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanContext.h#L295)，经 [InternalSubmitActiveCmdBuffer](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanCommands.cpp#L1432) 交给管理器。Deferred 上下文直接结束这一批。再经 [CommandBufferManager](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanCommandBuffer.cpp#L638) 和 [FVulkanQueue::Submit](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanQueue.cpp#L74) 到 `vkQueueSubmit`，另有 [Present 路径](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanCommandBuffer.cpp#L663)。RHI 任务数、命令缓冲数、队列提交次数和 GPU 工作时间应分别记录。

## 3　最小实验和停止条件

**先跑基线并确认实验真的切到了另一条路。** 选同一 Development 包、固定机型和温度区间、同一回放与镜头，锁定画质、帧率策略、实际着色路径、分辨率、可见距离与材质。每轮分开记录冷进格、预热后稳态和转向突现。低档优先，另选一台工作线程较充裕的设备做反例。按 A→B→A 重跑，遇到可变负载则交错重复。比较帧时间及各线程 P50/P95/P99、超预算帧比例与重复波动。没有跨过基线波动就保留原设置。

用支持任务追踪的包采集 `cpu,frame,task,bookmark`，必要时配合线程调度轨与 GPU 工作区间。记录当前 DeviceProfile、CVar 和 [LastSetBy](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/HAL/ConsoleManager.cpp#L2885)，另记实际 Schedule、Worker 数、异步 GDME 上下文数、GPUScene、RHI 线程模式和是否允许并行翻译。后几项是分支结果，现有事件不够时需要短时计数或额外埋点，本轮未加入。以 Frame、View、Pass、任务 ID 和命令列表串联，跨帧对齐提交栅栏。不要把各线程耗时求和当帧长。

| 顺序与样本 | 每次只变一项 | 看哪些量，什么情况应停止 |
|---|---|---|
| **1A　静态密集，原地转向** | 先确认非空 BasePass 和实际任务，`r.MeshDrawCommands.ParallelPassSetup` 由 1 对照 0。若确有异步任务、GPUScene 和有效批处理，再恢复 1，独立测 `r.DeferredMeshPassSetupTaskSync` 的 1 与 0 | 记派发、任务开始、完成、首次消费、消费返回。拆出排队、算命令、初始化资源、实际等待。若仅把等待从 MergeBatches 挪到 BuildRenderingCommands，或 RT 省时但 GPU 更晚开工，停止。看 CSM 过渡、深度、透明排序、首次着色器创建尖峰 |
| **1B　冷进格对照原地停留** | 先记录每帧新增、移除和重建 SceneInfo，固定资源序列，单测 `r.MeshDrawCommands.CacheMultithreaded`。若压在合并尾部，再单测正值 BatchSize。只在短诊断段关闭 UseCachedCommands 做负对照 | 看 AddStaticMeshes、材质更新、灯光交互、Cache、DeferredFinalize、RT 等待及四类命令计数。若瓶颈在材质或 IO，优先减少重复重建。检查初次可见丢图、材质变化滞后、LOD 抖动。UseCachedCommands 关闭可能同时改变合并机会，不能将差值全归给缓存 |
| **2A　同镜头低人数与多人特效** | 保持渲染开关不变，按代理类型统计每视图 GDME 次数、元素数和第二轮。若 GT 异步更新与 RT 热段争抢 Worker，单测 `AllowAsyncRenderThreadUpdates` 的 2 与 1 | 对齐 Start、Finish、骨骼前置、DrawSceneCommand_StartDelay、DynamicPrimitive、VT 和 GT 帧末栅栏。若模式未生效或仅把工作挪回 GT，停止。检查角色上一帧姿态、枪口附件、粒子消失、销毁竞态。优先排除重复视图和过期代理，不强开平台能力 |
| **2B　仅在可见性占主要时间时** | 主流程保持 RT，先单测 [r.Visibility.Relevance.NumPrimitivesPerPacket](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5130)，再独立测 `r.Visibility.FrustumCull.NumPrimitivesPerTask`。如需验证 PVS 并行，先在显式阶段已生效的同一路径上只切 `PVS.Parallel.Cull` | 看任务数、最慢包、Worker 可运行却未获调度的时长、RT 归并尾部、可见集、PVS 候选和 SDOC 处理数。若剔除集合变化或镜头穿门、甩枪出现闪隐，先处理正确性。Worker 数未过门槛时本组无效 |
| **3　仅在 RHI 限制帧率时** | 保持 Vulkan 初始化能力不变，按独立启动轮次对照默认模式和 `-norhithread`，核验实际线程。仅在原本已允许并行翻译的样本中单测 `r.RHICmd.ParallelTranslate.Enable` | 记录 RHI_Dispatch、Translate、SubmitToGPU、RT Flush、提交栅栏、QueueSubmit、Present 和 GPU 空洞。关 RHI 还会改变通用并行算法资格，按整组策略比较。若只减少线程切换而 GT 帧末或 GPU 空洞增长，回退。关注驱动异常、卡死、输入延迟和功耗 |

**如何量出可挪走的等待。** 设首次使用该结果的时刻为 U，最后一个必要前置完成为 F，`max(0,F−U)` 是该依赖尚未准备好的时间窗。再看等待轨与线程调度，剔除 RT 帮忙执行本地任务的区间。若 F 早于 U，继续提前派发这项工作没有直接等待收益。若 F 晚于 U，但 Worker 长时间只是可运行，先试减少同时在跑的任务。若任务本体就长，按命令来源减工作或调粒度。最后用整帧尾延迟和 GPU 开工时刻复核。

**如何复算合并。** [导出功能](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L33) 默认排除 Shipping 和 Test。可用时按 [收集与导出流程](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L568) 执行下列命令，等待输出日志和 `Saved/Profiling` 文件后再关闭收集。PassFilter 是子串匹配，汇总时按精确 Pass 与 Stage 分组。[CSV 头](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L352) 没有 View ID，优先取单视图。多视图需额外标识，不能只靠行序配对。资源名等字段还依赖 [DebugData 和渲染状态重建](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L365)，不要把这次重建计入稳态。

```text
r.InstanceCulling.DebugDumpDrawCommands.PassFilter BasePass
r.InstanceCulling.DebugDumpDrawCommands.AfterCompaction 2
r.InstanceCulling.DebugDumpDrawCommands.EnableCollection 1
r.InstanceCulling.DumpDrawCommands
```

确认写盘后执行 `r.InstanceCulling.DebugDumpDrawCommands.EnableCollection 0`，恢复过滤项与阶段选项。分别统计[压缩前](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2291)和[压缩后](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2551)行数、被不同描述隔开的同桶记录、拆批数和最终实际 Draw。后两项用提交循环计数或帧事件补证。[`r.MeshDrawCommands.Stats`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommandStats.cpp#L43) 可另取三角形交叉检查，涉及 GPU 回读。导出、详细统计和正式计时分轮进行。

**第一轮交付只需一张按慢帧排序的表。** 每行保留场景、机器、实际开关、GT 工作与栅栏等待、RT 首次等待对象及对应生产任务、RHI 提交时长、GPU 空洞、帧时间和可见性异常。先判定慢帧到底在等谁，再选择上述一组对照。DFM 的 GDME 真实线程、两项调度表的最终覆盖、分片录制命中率，以及 GR 各设备的耗时收益都仍需运行证据。
