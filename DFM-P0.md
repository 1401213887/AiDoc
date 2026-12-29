# 三角洲手游的四项性能策略与 S1Game 的验证顺序

[离线合订本](DFM-P0.html) · [NeoRing 点位筛选](DFM-P0.html#points) · [200 点明细](DFM-P0-NeoRing.csv)

**建议先验证预载取消，再决定从哪一项性能开销动手。** S1Game 的 C++ 句柄表会漏掉有效键，Lua 共享加载在取消时可能留下等待或引用。两者都有离线反例，可先做回归用例。线上影响还需实测。

首轮采集保留现有画质和可见范围。NeoRing 分开记录落地失败、流送追赶和稳定后的绘制成本。多人战斗分开记录 GT、RT、RHI 的工作与等待。前者决定该改资产边界、预载还是注册节奏，后者决定该减提交、优化等待还是调特效。

## 四项研究如何落到项目

|专题|DFM 有哪些做法值得研究|S1Game 第一项验证|决定是否继续的依据|
|---|---|---|---|
|[01 CPU 渲染架构](DFM-P0-CPU.md)|按核心条件收缩任务，准备事件有多个检查点|移动 BasePass 先查任务完成与首次消费的间隔。冷进格另查命令缓存重建，先别调 RHI 宽度|关键路径缩短才算收益。等待转移到 RHI 或呈现时要查队列|
|[02 场景资产组织与剔除](DFM-P0-Scene.md)|同样的加载与开镜距离可以配不同 LOD。历史合批候选加上反射捕获约束后从 116 降到 64|在 02_1A 保持同一 Cell，比较两段墙分开和合并。另查 Android Low 的 PVS 是否真正测试过图元|同时看提交批数、实例展开面数、RT/RHI 时间、纹理驻留与遮挡错误|
|[03 内存与流送](DFM-P0-Memory.md)|分档限制场景保留，区分隐藏、卸载和回收。常规与立即 GC 走不同分支|先验证取消是否遗漏活动句柄。再查大厅旧包与新图、航线 HLOD 与减少 GC 两处重叠|若内存峰值降低但次局首见长帧或缺图变多，应收窄驱逐范围|
|[04 动态性能预算](DFM-P0-Budget.md)|HeavyTask 取额度并回报，厂商负载建议另有阴影调节路径|先旁路记录调节器的决定。Niagara 若已在 Q0，单独验证非关键循环特效降频和恢复|检查实际生效与恢复、最老任务年龄、积压、反复切换和关键提示完整性|

四项是研究优先级。实施时先验证 S1Game 的具体问题，避免把 DFM 的配置数值或内部结构直接搬到不同引擎版本。下文给出一个四方向共用的案例和代码检查。各专题可独立阅读。

<!--cohorts-->

## 首轮只选这些改动

|优先实验|起点|先隔离的变量|不建议直接做的事|
|---|---|---|---|
|取消是否真的到达引擎|[预载任务取消入口](file:///D:/GR_DevTest/S1Game/Content/Script/Client/Modules/PreLoad/AssetLoadWorker/AssetLoadWorker.lua#L114) → Lua → C++ → `FStreamableHandle`|先跑下面两种乱序完成，再记录主动取消、回调和剩余句柄|用“Lua 不再收到回调”证明 IO 已停|
|移动 BasePass 有没有真实等待|[命令准备](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1606) → [移动绘制](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePassRendering.cpp#L708)|记录派发、开始、完成、第一次消费和消费返回。已在消费前完成的工作，继续挪同步点通常没有等待可省|仅凭计时器名 `ParallelMdcDispatchDraw` 调高录制任务数|
|剔除能否减少最终提交|NeoRing `02_1A` 两墙同格，保留相同 Cell 和材质，单独改图元粒度|原样跑一遍，再单独查 PVS 数据、[worker 门槛](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5048)及 [SDOC 前的测试入口](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6698)|同时改加载半径、PVS、遮挡和合批，或把包围框空隙折算成 GPU 收益|
|调节一个有余量的执行器|先找 CPU 排队项，再查 GPU 超支时有哪些实际可降档的资源|在同一回放里只记录预算建议、实际消费和未完成工作，下一轮才允许调一个模块|将排队等待、物理未就绪当成像素太贵，同时降低分辨率和特效|

### 一个可以先做单元测试的预载问题

[句柄表](file:///D:/GR_DevTest/S1Game/Source/S1FrontEnd/Public/SubSystem/StreamableHandleSubsystem.h#L74)用 `TMap` 保存整数键。ID 从 −1 开始[递增分配](file:///D:/GR_DevTest/S1Game/Source/S1FrontEnd/Private/SubSystem/StreamableHandleSubsystem.cpp#L229)，[单项和列表完成](file:///D:/GR_DevTest/S1Game/Source/S1FrontEnd/Private/SubSystem/StreamableHandleSubsystem.cpp#L59)都会按键删除。[取消函数](file:///D:/GR_DevTest/S1Game/Source/S1FrontEnd/Private/SubSystem/StreamableHandleSubsystem.cpp#L113)却先检查 `HandleId >= Num()`，然后按键取值。只有键仍然连续且从 0 开始时，这个上界才恰好与键存在等价。

1. 先发请求 0 和 1，令 0 先完成。此时表为 `{1}`，取消 1 会直接返回，[Lua](file:///D:/GR_DevTest/S1Game/Content/Script/Common/Subsystem/StreamableHandleSubsystem.lua#L85) 仍会清除回调。
2. 相同状态下，若迟到的取消 0 到达，0 小于 1，会对缺失的键调用 [`operator[] → FindChecked`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Public/Containers/Map.h#L1406)。需专门验证重复取消和完成回调重入，不据此推定已有线上崩溃。

[离线验证](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/keys.py)先核对当前源码条件，再枚举发出 0 至 3 后所有存活子集和四个待取消键。[64 种组合](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/key-matrix.tsv)有 12 种存在键被挡、12 种缺失键通过。组合没有按线上频率加权。这是条件枚举，未调用真实 UE 对象。

建议用按键查询的结果决定后续动作，先保留局部强引用并处理表项所有权，再取消仍活跃的句柄，避免跨回调持有容器内部指针。单项、批量、已完成、重复取消、同资源共享请求分别测回调次数和最终持有者。即便调用了 [CancelHandle](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/StreamableManager.cpp#L625)，其他消费者仍可能需要同一资源。改动收益要以实际 IO、引用和回厅驻留来评估。

### 共享预载还要测先关哪个界面

第二个问题在 Lua 层，可以与上面的 C++ 条件分开重现。[界面预载](file:///D:/GR_DevTest/S1Game/Content/Script/Client/Mvc/UserWidgetBase.lua#L455)走同一个 Worker 控制器，[销毁界面](file:///D:/GR_DevTest/S1Game/Content/Script/Client/Mvc/UserWidgetBase.lua#L328)会尝试[取消该任务](file:///D:/GR_DevTest/S1Game/Content/Script/Client/Mvc/UserWidgetBase.lua#L504)。可以让两个测试界面先后请求 A = {x}、B = {x, y}。确保资源未命中内存，B 在等待 A 发起的 x，同时自己发起 y。

|顺序|[原脚本离线重放](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/03-memory/worker_replay.lua)结果|联调验收建议|
|---|---|---|
|两个都完成|A、B 均收到完成，x 的计数和引用项清空|保留对照|
|先取消 A，完成 y|B 没收到完成，x 仍有 1 个等待计数|只要 B 还需要 x，就保留或移交底层请求。失败也要明确通知 B|
|在 x 完成前或刚完成后取消 B，此时 y 在途|A 收到完成，B 收到取消，x 的计数和引用仍各为 1|取消时同时清理等待项、已收到的共享资源和自己的请求。每份引用只释放一次|

[离线驱动](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/03-memory/worker_replay.py)加载项目 Lua，用替身模拟引擎和对象池。四种时序各跑一次有、无迟到回调的对照，断言均通过。观察止于脚本表和回调，尚未验证真实 UI 组合触发频率、UObject 保留时间或内存增量。先用这组用例约束取消语义，再验证更积极的资源驱逐。

## 为什么从 NeoRing 开始

在同一批 200 张截图中，应用恢复后首张的长读数比例为 **77.1%**，其他截图为 **5.8%**。如果把这两种情况混在一起算一个场景分数，加载追赶、落地偏差和场景本身的绘制量就很难分开。

|12 月 24 日 MI 8 历史截图|保留点位|屏幕 Frame ≥100 ms|WP 红色告警|下一行记录低内存强停|
|---|---:|---:|---:|---:|
|恢复成功后，该进程首张成功截图|96|74|81|83|
|其余截图，含首次启动及同进程后续点|104|6|2|4|
|全部|200|80|83|87|

**怎么复算。** 将[原审计表](file:///D:/GR_DevTest/docs/S1Game-Mobile-NeoRing-Audit.csv)按截图日志行连到[采集记录](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/_run.log)，检查每张图片实际字节数和点号。日志有 205 次成功截图，按点保留最后一次。按恢复成功记录和目标进程划段，段内序号计入后来被覆盖的截图。仅采用已复核的长读数，空值表示没有 ≥100 ms 证据。低内存列只看截图紧邻的下一行，脚本在下一点开始前检查系统 `MemAvailable`，小于 600 MB 时主动停进程。全日志 88 次，其中 87 次紧邻保留截图。这个数不能当作系统杀进程次数、UE 低内存标记或泄漏证据。[采集器判断](file:///C:/Users/djangozhang/.codex/skills/workbuddy/ZXBMobileDebug/scripts/neoring_collect.py#L350) · [复算脚本](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/cohorts.py) · [200 行明细](DFM-P0-NeoRing.csv)

**还要处理两种偏差。** 25 张截图之前有抬高 Z 重投，原审计表的高度取自重投前。新表保留原值 `audit_z` 和截图前最后一次日志值 `pawn_z`，`dz_m` 为后者离最初目标高度的绝对差。排除这 25 张后，两组仍有 57/72 和 6/103 张长读数。按首次低内存强停划分，之前两组分别为 6/8、6/88，之后分别为 68/88、0/16。采集次序、路线、恢复原因及机器状态没有随机化，不能把差值解释成重启引起的性能损失。原图来自历史开发包 LocalCL 1373072，单张 OSD 读数也不能代替逐帧耗时或 P95。[原始测量局限](file:///D:/GR_DevTest/docs/S1Game-Mobile-Priorities.md#L34)

### 三处值得复测的位置

- **#72 查落地。** [早期记录](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/_run.log#L713)与[最后一次](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/_run.log#L4580)目标都是 (−263, 0, 1853) cm，同一 XY 两次都报告静止，Pawn Z 分别为 1554.8 和 19733.6 cm，相差 181.788 m。[保留图](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp072.png)显示 218.73 ms。早图已覆盖，无法比较两次帧时。下次先录碰撞命中高度、MovementMode、Cell 激活、相机和速度。浮空超时单列，保留失败样本。
- **#91、#92 查同进程长停顿。** [同一段的第 4、5 张](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/_run.log#L1066)，屏幕分别显示 [3605.43 ms](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp091.png) 和 [3969.70 ms](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp092.png)。均无同类 WP 红字，截图后也没有紧邻强停。复跑 #88 至 #92，记录 GT 任务和等待、IO、GC、系统调度及 GPU 提交，避免只研究恢复后的首点。
- **#12 查提交。** [原图](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp012.png)有 819 Draw、530 笔 BasePass、Frame 20.69 ms。适合检验场景提交压力，须补多个方向与连续帧。另设 [#165](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp165.png) 检查纹理池告警，防止把不同红字合并计数。

## 到达、物理可用、画面稳定要分开记录

**DFM 跑线中有实际的进度判定。** 在 Android 1.201.37119.49 的[原生镜像](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so)中，`0x93BC7A4–0x93BC824` 在一个分支里递减计时值。计时值为负且 [`WiatForStraming`](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldSceneAutommation.hpp#L45) 为真时，以参数 2 调用 `0x9233058`。可用[数组偏移 0x258](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldSceneAutommation.hpp#L84)、元素步长 0x70、标志偏移 0x38 复核对象身份。2 对应 [General](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L419)。常规实现 `0x92330DC–0x92330E8` 以 `0xA14 + 4 × Importance` 取 [PercentageProgresses](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L1754)，整数大于 99 才返回真。调用处为假则退出本次更新，为真才把本段内部状态写为 3。状态名、其他分支行为与真实等待时间尚未验证。

[物理及分级加载接口](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L1885)各有独立实现。物理分支 `0x923318C` 先看 `bPhysicsLoadingCompleted`，为零返回假，通过后还有检查。这一条跑线分支直接调用的是分级进度查询，不能断言它同时确认了物理。另有[场景分析器](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L2755)为相机方向、遮挡和 GPU 时间分别留出参数。两种工具之间的调用关系尚未证实。

**S1Game 可以复用已有查询，先记录它们何时分歧。**

|里程碑|当前 S1Game 证据|建议判定|
|---|---|---|
|传送请求|[BugItGoTo](file:///D:/GR_DevTest/S1Game/Plugins/GameUniverses/Source/GameUniversesCore/Private/Cheat/GUVCheatManager.cpp#L29) 先写目标日志，再尝试移动 Pawn|分别记录请求与实到坐标，给每次重投独立编号|
|物理可用|[HasCreated](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/CustomizeExtend/Physics/CollisionStripperLoader.cpp#L668) 查碰撞网格状态。默认分支下，[CheckLevelLoadStatus](file:///D:/GR_DevTest/S1Game/Plugins/GameUniverses/Source/GameUniversesCore/Private/GUVCoreLibrary.cpp#L235) 可因该格已创建而跳过 WP 查询|独立检测可走表面、目标平面和角色落地。屋顶、水域、跳伞分别定义有效状态|
|目标区域激活|[现有预载查询](file:///D:/GR_DevTest/S1Game/Source/S1BRGame/GameUniverse/NewbieGuide/NewbieGuideCondition/StandaloneTeleportPreloader.cpp#L255) 对空间范围查 Activated。非 WP 世界直接成功|复用查询思路，显式记目标 Grid、半径及是否有 WP。先旁路记录，不额外放置会改变负载的预载源|
|视角稳定|[DFM 采样流程](file:///F:/dfm-workspace/reports/Perf-Heatmap-20261229.md#L19) 分开定位、等待和记录|固定实际视口、位姿和朝向，确认遮挡结果可用、GPU 计时对应帧到齐，才汇总稳态。加载等待、超时与位姿错误另报|

不要把进入稳态前的长帧删掉。每个点同时输出从请求到可玩的延迟、从可玩到稳定的帧数、稳定窗口的分布，以及未达标的原因。

## 为什么不先改加载时间片

S1Game 里至少有三层条件会影响“加载太慢”的判断。实测要按调用实例记账，尤其不要把 UpdateLevelStreaming 的每次预算当成整帧上限。

### 1　红字与同步等待

[RuntimeHash](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeHash.cpp#L527) 在对局开始后检查需要激活、允许阻塞、正常参与流送且尚未可见的 Cell。[SpatialHash 分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeSpatialHash.cpp#L2444) 用到阻塞源的距离、格子尺寸和加载范围评估紧迫程度。[默认阈值](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeHash.cpp#L27) 中 Critical 取 0.25。这是一项空间判断，不能换算为毫秒。应先记录实际 RuntimeHash 类型。

非 Shipping 下，[屏幕提示](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingPolicy.cpp#L930) 可以在上次异常后保留两秒。Critical 还要通过 [`wp.Runtime.BlockOnSlowStreaming`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingPolicy.cpp#L32) 等条件，才会请求阻塞。该变量源码初值为 0。[GameEngine](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/GameEngine.cpp#L1942) 消费请求后，仍要看 [`UWorld::BlockTillLevelStreamingCompleted`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4560) 的提前返回。`s.BlockLevelStreamingType` 非零时可覆盖 URL 的 `DelayBlockLevelStreaming`。负值直接返回，正值还受开赛状态和时间限制。

项目还可在[首登或重连配置](file:///D:/GR_DevTest/S1Game/Plugins/GameUniverses/Source/GameUniverses/Private/GUVCore/Object/GUVObject_Root.cpp#L1198)允许时增加最高优先级流送源，并在[一次阻塞调用前后](file:///D:/GR_DevTest/S1Game/Plugins/GameUniverses/Source/GameUniverses/Private/GUVCore/Object/GUVObject_Root.cpp#L1230)交换加载范围系数。[进入对局的 Lua 路径](file:///D:/GR_DevTest/S1Game/Content/Script/Client/Modules/Loading/LoadingShowCtrl.lua#L597)有 0 和 10 秒两个取值，[参数写入](file:///D:/GR_DevTest/S1Game/Content/Script/Client/Modules/Loading/LoadingShowCtrl.lua#L657)需同实机 URL 核对。单机传送未必经过这些入口。这样既可能有警告而没有同步等待，也可能存在其他入口发起等待。

### 2　单个关卡的注册时间和整个更新循环的时间

|层次|静态证据|怎么判断实际采用哪一个|
|---|---|---|
|外层关卡遍历|[AndroidEngine.ini](file:///D:/GR_DevTest/UE5EA/Engine/Config/Android/AndroidEngine.ini#L85) 在 ConsoleVariables 写 `s.World.UpdateLevelStreaming.TimeBudgetMs=0`。[Low](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1856)、[Mid](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1889)、[High](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1923) 分别请求 3.0、2.2、1.8 ms|[Engine.ini 节按 SystemSettingsIni 应用](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/Misc/ConfigCacheIni.cpp#L5862)，[普通 DeviceProfile 项](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/DeviceProfiles/DeviceProfileManager.cpp#L727)优先级[更高](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Public/HAL/IConsoleManager.h#L148)，[写入会比较优先级](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/HAL/ConsoleManager.cpp#L406)。记录实际父链、最终值和 LastSetBy|
|内部注册工作|[BaseEngine](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L1635) 配置自适应模式及 0.5–1.0 ms 基础范围。[AddToWorld](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L3422) 在限时路径区分自适应时间片和固定时间，并叠加优先加载或 Grid 的额外时间|查 `s.AdaptiveAddToWorld.Enabled`、`bConsiderTimeLimit`、当前时间片、额外时间和已消耗时间。自适应开启时只改 `s.LevelStreamingActorsUpdateTimeLimit` 可能无效|
|历史反例|旧版 [845 日志](file:///D:/GR_DevTest/S1Game/Saved/Logs/845crash/S1Game.log#L1102) 记录自适应为 1，后续[写入外层为 0](file:///D:/GR_DevTest/S1Game/Saved/Logs/845crash/S1Game.log#L1730)|这是 12 月 1 日启动材料。不能套到 12 月 24 日 NeoRing，亦不能保证候选包有相同的配置或最终值|

**关键交互在 [World.cpp 的提前返回](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4880)。** [计时起点](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4812) 早于等待并行更新完成和优先级整理。非专服、预算为正且耗时已超限时，循环在处理下一个关卡前直接返回。若前置工作已经用完预算，甚至可能一个关卡也没处理。相反，单个关卡内部的多轮状态更新也可能跨过预算。

- [遍历作用域](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L224)仍会在析构时结束。这个返回会越过本次 [AllLevelsChangedEvent、待清理关卡检查和条件 GC 请求](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4936)，也会跳过自适应开启时的 `EndUpdate`。后者负责[历史样本](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L309)和[更新时间戳](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L389)。[WP 游戏世界](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionSubsystem.cpp#L571) 还会换用自己的阈值并关闭每次流出后强制 GC 的选项。
- 这能证明某次调用没经过这些分支。其他调用及其他 GC 触发路径照常可能运行。只有提前返回频率、积压量、回收请求和内存时间线一起变化，才值得继续验证它对峰值的影响。不能直接把 `return` 改为 `break`，部分遍历时广播“全部变化”的语义也要核对。
- 现有 [`UpdateStreamingState_CellDebug`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4901) 动态计时器在内层花括号内创建。[作用域宏](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Public/ProfilingDebugging/CpuProfilerTrace.h#L396) 对应的对象在 `World.cpp:4912` 已析构，实际 [`UpdateStreamingState` 调用](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4917) 在外面。按该计时器排名会漏掉更新本身。建议把同一个 Cell ID 记到真正包围调用的计时段，保留每次重入、等待和外层返回原因。

### 3　首个实验该怎么做

保持原材质、加载范围、画质和相机。先只观察，记录每次更新的前置耗时、开始时待处理数、处理数、提前返回位置、待回收数、是否执行 `EndUpdate`、GT 实际工作和可用内存。进程和路线分组，图形、物理和加载状态共用帧号、时间戳及 Cell 标识。冷启与热机分开。

1. 若外层为 0 或极少提前返回，结束这个假设。转查单 Cell 的注册重活、预载持有、GC、IO 及 RHI 等待。
2. 若频繁零处理或同一组 Cell 长期排在队尾，在测试包用同路线交错比较现值和略放宽的外层预算。一次只改一项。看达到可玩状态的 P95、最老等待时长、回收延迟、PSS 峰值以及 GT P99 是否一起改善。
3. 若排队下降但 GT 尖峰上升，撤回预算变更，改查内容拆分和注册批量。若只缩短流送时间却出现碰撞未就绪、弹出、关键动作或战斗提示缺失，该组不通过。

## 加载期、战斗期和航线应分开测量

**为什么加载阶段需要单独的预算。** 复算 DFM [七组逐帧任务配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L300)，排除标为 `UnControl=True` 的 EndPhysics，只加总其余明确写出的 `BaseBudget`。以下是配置字段的算术对照，未把它们当成实测毫秒。

|MaxFPS 组|FramingTimeBudget|受控项显式基础值之和|其中 HeavyTask|
|---|---:|---:|---:|
|Loading|5.00|25.60|0.20|
|Normal|6.00|2.46|0.16|
|90|5.00|2.70|0.20|
|120|4.50|2.55|0.15|

<!--score-->

以 HeavyTask 为例，七组均写权重 3、排空参数 15。按[动态预算专题](DFM-P0-Budget.md)的静态分支，压力连续存在时，负载估计为 1.5 的任务，积压计数从 0 到 5 再到 15，排序分数从 4.5 到 6 再到 9，之后这一项不再增大。Normal 组此例的保底仍为 max(0.16, 1.5 / 15) = 0.16。分数翻倍不代表最终分到的时间也翻倍。

[Loading 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L303)光是 StaticTick、AddToWorld、RemoveFromWorld 就分别写了 10、8、5。Normal 行有一个受控项没有显式基础值，因此 2.46 只是其余八项之和。各模块是否注册、是否有活、何时切到该组，都会改变真实执行。S1Game 可以从这里借鉴两点。

- 对局加载期优先保证可玩条件。将必须完成的工作、可分帧工作、已积压工作分列，给后两类同时设置时间目标和可等待时长。遇到单个工作项大于整份额度，记录超支并优先拆项，避免低优先级任务一直得不到执行。
- 战斗期先把 CPU 可延迟队列与 GPU 画质调节分开。计时包含呈现等待时不要据此降低像素量。效果侧可用一个非关键循环特效试验降频，固定人数和 AA，保留关键弹道与技能预警。进入、退出、用户手动改档都要检查最终生效值，防止旧建议覆盖新选择。

**先测一次不启用动态 LOD 的切档。** DFM 的阴影调整有一个恢复风险。若同一个 CVar 仍保留调节时的 Console 优先级，Code 级的恢复写入会被拒绝，而管理器仍会清掉记录。S1Game 有一处独立的风险。[DrawCall 跟踪器的重置函数](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L143)调用默认 Code 级的 Set，即使写同一个值，也可能改变下次谁能改它。建议在进战斗前后和回厅后各做一次 [Android 视距 1→2 档](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L56)，核对组级别、`r.StaticMeshLODDistanceScale` 是否从 2.0 到 1.5，以及每次的 SetBy。若只有档位变化，先定位最后一次成功写入的来源。两条路径都是条件性的代码证据，详见[动态预算专题](DFM-P0-Budget.md)。

**为什么跳伞阶段值得单独采样。** S1Game 的[登机逻辑](file:///D:/GR_DevTest/S1Game/Source/S1BRGame/GameUniverse/PlayerAbilities/FlightMgr/GUVObject_FlightMgr.cpp#L439)相邻请求移动远景 HLOD 和减少 GC 模式。[常规 GC 路径](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/UnrealEngine.cpp#L2127)还看 FullPurge 和低内存条件。把航线、跳伞、落地、首次交火画在一条时间线上，记录各 Grid 的加载范围、旧资源最后一次引用、回收和新分配。首次复测不改变 HLOD 或 GC。若二者时间不重合，优先查纹理、渲染目标或其他实际增长项。自动传送样本不能替代航线实测。

NeoRing 保留样本中，87 次紧邻强停记录的系统可用内存范围为 202–578 MB，中位 360 MB。当前 [Android 父档](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1719) 给低内存 GC 的参考阈值为 128 MB。[引擎判断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/UnrealEngine.cpp#L1846) 用的是运行期阈值和[按帧缓存的内存值](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/HAL/PlatformMemoryHelpers.cpp#L14)，非 Shipping 另扣开发内存，[Android 基类默认实现](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/GenericPlatform/GenericPlatformMemory.cpp#L586)返回 0。即使两处都读取 MemAvailable，采样时刻与阈值也不同。既不能把脚本强停算作 UE 内存告警，也不能凭截图后的一次读数排除此前的压力。[七组配置及内存复算](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/joint.py)

## 两条路线共用的验收表

|场景与变更|主要量|同时保留的反例|下一步|
|---|---|---|---|
|NeoRing 进图、传送和应用恢复，仅加观测|到达、物理命中、目标 Cell 激活、可玩、稳定、GC、首个完整帧|连续跑线、重投、超时、空中视角|按阶段切段。只在稳态比较渲染，另报等待与失败率|
|稳定场景，单栋楼改一次分组|可见件、Section、提交 Draw、实例展开面数、GT/RT/RHI 独占时间、峰值驻留|门洞、贴墙、楼上楼下及远处 HLOD 切换|若 Draw 下降而面数或内存上升，按可见区和驻留寿命缩小分组|
|多人技能，冷首见与同局重复分开|等待链、GPU 有效工作、实际呈现间隔、可延迟队列累计工作|关特效但 AA 不变、同特效固定人数、只施加加载压力|等待集中先查依赖。只有对应模块持续超支才调节其预算|
|回厅再进，队列与资源释放同时观察|待处理和最老年龄、引用来源、UE/Lua 回收、PSS、重复读盘和下一局首见|用户切画质、打断、切后台与开局重入|卸载通过后再做动态预算。打断和退出时确认实际值恢复|

[12 月 16 日 NX809J 多人技能短测](file:///D:/GR_DevTest/docs/S1Game-多人技能组长帧归因-PerfDog-Trace联合分析-PSO等待-纹理流送Flush.md#L11)有 17 个超过 33.3 ms 的长帧，图形 PSO 等待和纹理流送同步 Flush 各 4 个。此处用它们说明为什么要把等待单列。不能拿这台设备的数据解释另一个包的 MI 8 截图。原 Shader 研究继续负责程序与组合取证，本轮不从缓存命中推算运行成本。

首轮建议同包、同设备、同档位做交错 A/B/A，冷启与已预热分开，记录初始温度、频率、真实管线、视口、目标帧率和实际开关。对每个独立回放报告样本量、时长、帧时间中位数、P95、P99、最差连续窗口与错误数。若差异没有超过重复基线波动，就保留现状。出现漏绘、穿地、关键特效缺失或跨局状态未恢复，优先排除功能回归。

## 证据范围与复核入口

- DFM 为本地 Android `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。原生地址按该文件定位。反射、静态配置和可到达的指令路径无法替代对局实测。历史烬区与攀升 15 帧版本未确认，不能跨版推断开关和耗时。
- S1Game 以本机 [Build.version](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L2) 的 UE 5.5.4、++GR+DevTest、CL 1374017 标识引擎。工作区为混合修订，`World.cpp` 为 #9、`WorldPartitionStreamingPolicy.cpp` 为 #5，`DefaultDeviceProfiles.ini` 本地 #49、检查时库头 #50。`S1Game.uproject` 本地已开，有变更。本轮不据此推定已发布包、设备档或编辑器关联。
- 本轮为离线分析，未改变工程、设备、采集器和共享技能。各测量方案是建议。没有同场景新包实测前，不预估节省的毫秒、内存或功耗。合订本含四篇正文和筛选数据，原始证据链接依赖本机 D、F 盘和本地工具路径。
