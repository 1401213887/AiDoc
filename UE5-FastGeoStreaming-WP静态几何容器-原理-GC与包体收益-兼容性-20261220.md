# UE5 FastGeoStreaming：World Partition 静态几何容器——原理、GC/包体收益与兼容性边界（2026-12-20）


对象：Unreal Engine 5.8.1 源码树（`release` 分支，Build.version 5.8.1）`Engine/Plugins/Experimental/FastGeoStreaming/`。方法：源码通读 + 行号引用校验（2026-12-20）。

一句话结论：**FastGeo 是「离线 WP Cell Transformer + 运行时 WorldSubsystem」：cook 期把 Cell 内静态网格 / ISM / SkinnedMesh / Decal / 灯光 Actor+Component 转成非 UObject 的纯 C++ 数据（`FFastGeoComponent` 系列）存入每 Cell 一个 `UFastGeoContainer`，运行时以容器级状态机直接构建 `FPrimitiveSceneProxy` / `FBodyInstance` 并异步注册。它消除的是 Actor/Component 壳的 GC mark 成本和流式加载卸载抖动，不减少 StaticMesh / 材质 / 贴图等资产本体的 GC 开销；对 cooked 包体只压缩对象壳开销（导出表、对象名、property tag、`Assets` 索引去重、可选 `FTransform3f` 实例存储），资产密集型包体收益有限。**

## 1. 结论速览与插件定位

**结论：FastGeo 是 UE 5.8 的 Experimental 插件，默认关闭；它把 World Partition Cell 里的静态几何 Actor/Component 在 cook 期转成非 UObject 的纯 C++ 数据，运行时用容器级状态机直接构建 Proxy 和 BodyInstance。**

| 维度 | 普通路径 | FastGeo 路径 |
|---|---|---|
| 对象形态 | `AActor` + `UPrimitiveComponent`（每个都是 UObject） | `FFastGeoComponent` 纯 C++ 数组，挂在 `UFastGeoContainer` 下（每 Cell 一个容器） |
| 渲染注册 | `RegisterComponent` → `CreateSceneProxy` | 容器 `Register` → 直接 `CreateSceneProxy` → `Scene->AddPrimitive` |
| 物理注册 | `OnCreatePhysicsState` → `BodyInstance` | 异步 `BodyInstance.InitBody` + Surrogate 占位 |
| GC | 每个 Actor/Component 都是节点 | 组件不在 GC 图；容器与 `Assets` 表仍在图 |
| 包体 | 导出表 + 对象名 + property tag | 手写二进制 + `Assets` 索引 |
| 启用门槛 | 默认 | Experimental，`EnabledByDefault: false`（`FastGeoStreaming.uplugin:10`）、`IsExperimentalVersion: true`（`FastGeoStreaming.uplugin:13`） |

插件自述：`"A system that extracts and converts a partitioned world's geometry to optimize world streaming performance."`（`FastGeoStreaming.uplugin:6`）。模块两个：运行时 `FastGeoStreaming`（`FastGeoStreaming.uplugin:17`）与编辑器 `FastGeoStreamingEditor`（`FastGeoStreaming.uplugin:22`）。总开关 `FastGeo.Enable`（`FastGeoStreamingModule.cpp:16`），转换器开关 `FastGeo.EnableTransformer`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:241`）。

**图 1 · 全景数据流。输入是 WP Cell 白名单 Actor/组件（`DefaultFastGeoStreaming.ini:2` 至 `DefaultFastGeoStreaming.ini:20`）；离线转换 `UFastGeoWorldPartitionRuntimeCellTransformer::Transform`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:345`）做引用保护与组件拷贝，原组件 `MarkAsGarbage`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:434`）；每 Cell 生成 1 个 `UFastGeoContainer`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:374`），容器内是手写序列化的 `FFastGeoComponent` 数组（`FastGeoContainer.cpp:1917`）；运行时 `UFastGeoWorldSubsystem` 挂 Level AddToWorld/RemoveFromWorld（`FastGeoWorldSubsystem.cpp:520`、`FastGeoWorldSubsystem.cpp:540`），容器状态机直接 `CreateSceneProxy` + `Scene->AddPrimitive`；最终渲染器看到标准 Proxy，而 Actor/Component 壳不在 UObject 图里。**


## 2. 离线转换：WP Cell Transformer 如何把 Actor/Component 变成数据

**结论：`UFastGeoWorldPartitionRuntimeCellTransformer::Transform(ULevel*)` 在一个 World Partition Cell 变换时扫描 Actor：先按白名单/黑名单和一组硬性 Reject 条件筛，再做 Actor 引用保护，能转的组件拷进 `FFastGeoComponent`，原组件 `MarkAsGarbage`，整个 Cell 汇入一个 `UFastGeoContainer`。**

入口与前置：`Transform`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:345`）检查总开关（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:350`）和转换器开关（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:350`），并要求 `FPhysScene::SupportsAsyncPhysicsStateCreation()` 与 `SupportsAsyncPhysicsStateDestruction()`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:355`、`FastGeoWorldPartitionRuntimeCellTransformer.cpp:901`），否则报错返回。`FastGeo.Debug.Transformer`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:234`）打开时输出逐 Actor 的 Allow / Reject / Discard 报告与原因。

白名单默认值（`DefaultFastGeoStreaming.ini:2` 至 `DefaultFastGeoStreaming.ini:8`）：Actor 允许 `PackedLevelActor`（`DefaultFastGeoStreaming.ini:2`）、`StaticMeshActor`（`DefaultFastGeoStreaming.ini:3`）、`WorldPartitionHLOD`（`DefaultFastGeoStreaming.ini:4`）、`WorldPartitionAutoInstancedActor`（`DefaultFastGeoStreaming.ini:5`）、`PointLight`（`DefaultFastGeoStreaming.ini:6`）、`SpotLight`（`DefaultFastGeoStreaming.ini:7`）、`RectLight`（`DefaultFastGeoStreaming.ini:8`）；组件允许 `StaticMeshComponent`（`DefaultFastGeoStreaming.ini:11`）、`DecalComponent`（`DefaultFastGeoStreaming.ini:12`）、`PointLightComponent`（`DefaultFastGeoStreaming.ini:13`）、`SpotLightComponent`（`DefaultFastGeoStreaming.ini:14`）、`RectLightComponent`（`DefaultFastGeoStreaming.ini:15`）；`InteractiveFoliageComponent`、`LandscapeNaniteComponent`、`LandscapeMeshProxyComponent`、`WaterBodyMeshComponent`、`SplineMeshComponent` 在禁止列表（`DefaultFastGeoStreaming.ini:16` 至 `DefaultFastGeoStreaming.ini:20`）；Actor 侧 `WaterBody`、`Info` 在禁止列表（`DefaultFastGeoStreaming.ini:9`、`DefaultFastGeoStreaming.ini:10`）。

Actor 判定链：

- `CanAlwaysIgnoreActor`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:336`）跳过 `WorldSettings`、`WorldDataLayers`、`LevelInstanceEditorInstanceActor`、BuilderBrush。
- `IsAllowedActorClass`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:926`）先查 Disallowed 类（Settings 与系统内置），再查 Allowed 类；带 `FastGeo` tag（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:980`）可强制纳入。
- `CanTransformActor`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1017`）进一步 Reject：`NoFastGeo` tag（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1062`）、`GetIsReplicated()`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1086`）、RootComponent 非法、Mobility 不支持、EditorOnly、`Children.Num()>0`、`IsChildActor()`、带蓝图逻辑的 Blueprint Actor（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1117`）。
- `CanTransformComponent`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1274`）Reject：非 `USceneComponent`、类不在白名单、有 `LODParentPrimitive`、`BodyInstance.bNotifyRigidBodyCollision`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1316`）。
- 引用保护：`BuildActorsReferencesMap`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:554`）扫所有 Actor 的 `FObjectPropertyBase` 引用；`GatherTransformableActors`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:633`）在 `FastGeoWorldPartitionRuntimeCellTransformer.cpp:710` 用引用表，任何被「非完全可转 Actor」引用的目标都 Reject，避免原代码持有的 `AActor*` 悬空。

落地动作：`GatherTransformableActors(InLevel->Actors, ...)`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:369`）；每 Cell 建一个 `UFastGeoContainer`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:374`）并 `InLevel->AddAssetUserData(FastGeo)`；对可转组件调 `InitializeFromComponent`，转完从 Actor 移除并 `Component->MarkAsGarbage()`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:434`）；完全可转 Actor 从 `InLevel->Actors` 置空，部分可转 Actor 保留壳并重建 Root；启用碰撞的 primitive 生成 `AFastGeoSurrogateActor`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:474`）；最后 `FastGeo->OnCreated()`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:497`）。

**图 2 · 离线转换判定。`Transform` 先在 `CanAlwaysIgnoreActor`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:336`）跳过引擎自身对象，再由 `IsAllowedActorClass`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:926`）按白名单放行（`FastGeo` tag 强制纳入，`FastGeoWorldPartitionRuntimeCellTransformer.cpp:980`；`NoFastGeo` tag 拒绝，`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1062`），再经 `CanTransformActor`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1017`）拒绝 Replicated（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1086`）、有 Children/ChildActor、Blueprint 带逻辑（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1117`）、EditorOnly、Root 非法、Mobility 不支持等 Actor，组件侧 `CanTransformComponent`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1274`）拒绝非白名单类、LODParentPrimitive、`bNotifyRigidBodyCollision`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1316`）。最后 `BuildActorsReferencesMap`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:554`）扫所有 Actor 的 `FObjectPropertyBase` 引用，`GatherTransformableActors` 在 `FastGeoWorldPartitionRuntimeCellTransformer.cpp:710` 把被非完全可转 Actor 引用的目标 Reject。允许的组件 `InitializeFromComponent`（`FastGeoPrimitiveComponent.cpp:179`、`FastGeoStaticMeshComponent.cpp:302`）后原组件 `MarkAsGarbage`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:434`），碰撞 primitive 生成 `AFastGeoSurrogateActor`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:474`），最后 `OnCreated`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:497`）。**


## 3. 数据结构：Container / Cluster / Component 三层

**结论：外层 `UFastGeoContainer` 仍是 UObject（`UCLASS(Within = Level)`、`UAssetUserData`，`FastGeoContainer.h:171`），内含 `ComponentClusters`（`FastGeoContainer.h:534`）与 `HLODs`（`FastGeoContainer.h:535`）两个 typed 数组；组件本体是纯 C++ 的 `FFastGeoComponent`（`FastGeoComponent.h:38`），类型识别用 `FFastGeoElementType`（`FastGeoElementType.h:7`），不依赖 UObject 反射。**

- 容器成员：`ComponentClusters: TArray<FFastGeoComponentCluster>`（`FastGeoContainer.h:534`）、`HLODs: TArray<FFastGeoHLOD>`（`FastGeoContainer.h:535`）、`Assets: TArray<TObjectPtr<UObject>>` 带 `UPROPERTY()`（`FastGeoContainer.h:538`）、`MaterialAssetHardRefs` 故意不标 `UPROPERTY`（`FastGeoContainer.h:547`）；注释（`FastGeoContainer.h:540`）说明材质已通过 `Assets` 被 GC anchor，不标 UPROPERTY 省掉每个容器 GC mark 阶段的一次重复 `UObject*` 遍历，仍手动序列化。另有 `SurrogateActor` UPROPERTY（`FastGeoContainer.h:560`）。
- Cluster：`FFastGeoComponentCluster : IFastGeoElement`（`FastGeoComponentCluster.h:26`），按组件类型分数组：`StaticMeshComponents`（`FastGeoComponentCluster.h:91`）、`InstancedStaticMeshComponents`（`FastGeoComponentCluster.h:92`）、`SkinnedMeshComponents`（`FastGeoComponentCluster.h:93`）、`InstancedSkinnedMeshComponents`（`FastGeoComponentCluster.h:94`）、`ProceduralISMComponents`（`FastGeoComponentCluster.h:95`）、`DecalComponents`（`FastGeoComponentCluster.h:96`）、`Rect/Spot/PointLightComponents`（`FastGeoComponentCluster.h:97` 至 `FastGeoComponentCluster.h:99`）。`AddComponent`（`FastGeoComponentCluster.cpp:261`）按 `FFastGeoElementType` 往对应数组 emplace。
- Component：基类 `FFastGeoComponent : IFastGeoElement`（`FastGeoComponent.h:38`），字段 `ComponentIndex` / `LocalTransform` / `WorldTransform` / `DetailMode`（`FastGeoComponent.cpp:113`）；`FFastGeoPrimitiveComponent : FFastGeoComponent, IPrimitiveComponent`（`FastGeoPrimitiveComponent.h:29`）持 `FBodyInstance BodyInstance`（`FastGeoPrimitiveComponent.h:187`）、`FFastGeoPhysicsBodyInstanceOwner`（`FastGeoPrimitiveComponent.h:191`）、`FPrimitiveSceneInfoData`（`FastGeoPrimitiveComponent.h:192`）。具体子类包括 StaticMesh、ISM、SkinnedMesh、InstancedSkinnedMesh、ProceduralISM、Decal、Point/Spot/RectLight。
- 接口桥接：模块启动时 `IPrimitiveComponent::AddImplementer`（`FastGeoStreamingModule.cpp:41`）与 `IStaticMeshComponent::AddImplementer`（`FastGeoStreamingModule.cpp:46`）把 `UFastGeoContainer` 注册为两类组件接口的实现者，让引擎通用代码（Streaming、Navigation、PSO、统计等）能按接口取到组件，而不用依赖 UObject 继承。

**图 3 · 三级数据结构。容器 `UFastGeoContainer` 是 `UCLASS(Within = Level)` 的 `UAssetUserData`（`FastGeoContainer.h:171`），持有 `ComponentClusters`（`FastGeoContainer.h:534`）、`HLODs`（`FastGeoContainer.h:535`）、`Assets`（`FastGeoContainer.h:538`，UPROPERTY）、非 UPROPERTY 的 `MaterialAssetHardRefs`（`FastGeoContainer.h:547`，注释 `FastGeoContainer.h:540` 至 `FastGeoContainer.h:547` 说明省 GC 重复遍历的原因）与 `SurrogateActor`（`FastGeoContainer.h:560`）。Cluster 是纯 C++ 的 `FFastGeoComponentCluster`（`FastGeoComponentCluster.h:26`），按类型存 `StaticMeshComponents`（`FastGeoComponentCluster.h:91`）、`InstancedStaticMeshComponents`（`FastGeoComponentCluster.h:92`）等数组（`FastGeoComponentCluster.h:97` 至 `FastGeoComponentCluster.h:99`）。组件基类 `FFastGeoComponent : IFastGeoElement`（`FastGeoComponent.h:38`）同样是纯 C++，`FFastGeoPrimitiveComponent : IPrimitiveComponent`（`FastGeoPrimitiveComponent.h:29`）持 `FBodyInstance`（`FastGeoPrimitiveComponent.h:187`）与 `PrimitiveSceneData`（`FastGeoPrimitiveComponent.h:192`）。`FastGeoStreamingModule.cpp:41` 与 `FastGeoStreamingModule.cpp:46` 把容器注册成 `IPrimitiveComponent` / `IStaticMeshComponent` 实现者，让引擎通用路径按接口取组件。Surrogate 是 UObject：`AFastGeoSurrogateActor`（`FastGeoSurrogateActor.h:12`）与 `UFastGeoSurrogateComponent`（`FastGeoSurrogateComponent.h:13`），仅碰撞场景生成。**


## 4. 运行时注册：容器状态机 + 直接建 Proxy + Surrogate

**结论：Level 进入世界时容器走 `Unregistered → Registering → Registered` 状态机，批量调每个组件的 `CreateRenderState`，在 worker 线程或分片同步里直接 `CreateSceneProxy` + `Scene->AddPrimitive`；物理状态也异步创建；渲染器看到的是标准 `FPrimitiveSceneProxy`。**

- 触发：`UFastGeoWorldSubsystem` 监听 `OnAddLevelToWorldExtension`（`FastGeoWorldSubsystem.cpp:520`）与 `OnRemoveLevelFromWorldExtension`（`FastGeoWorldSubsystem.cpp:540`）；无 surrogate 时由 `OnLevelStartedAddToWorld`（`FastGeoWorldSubsystem.cpp:323`）调 `Register()`，有 surrogate 时由 `AFastGeoSurrogateActor::PostInitializeComponents`（`FastGeoSurrogateActor.cpp:20`）调 `FastGeo->Register()`（`FastGeoSurrogateActor.cpp:52`）。
- 状态机：`Register()`（`FastGeoContainer.cpp:224`）→ `StartRegisterTransition`（`FastGeoContainer.cpp:256`）：遍历 Cluster 收集 `ShouldComponentAddToRenderScene()` 的组件进 `PendingCreate.RenderState.ComponentsToProcess` → `StartCreateRenderStateWork`（`FastGeoContainer.cpp:768`）与 `StartCreatePhysicsStateWork`（`FastGeoContainer.cpp:727`）→ `TryCompleteRegistration`（`FastGeoContainer.cpp:417`）。
- 渲染批处理：`ExecuteCreateRenderState_Concurrent`（`FastGeoContainer.cpp:1174`）在 async 模式用 `ParallelFor` 并按每帧时间预算限流；开关 `FastGeo.AllowAsyncRenderWork`（`FastGeoStreamingModule.cpp:24`），编辑器强制同步分片（`FastGeoStreamingModule.cpp:30`）；预算 CVar `FastGeo.AsyncRenderStateTask.TimeBudgetMS`（`FastGeoWorldSubsystem.cpp:48`）与 `FastGeo.AsyncRenderStateTask.MaxNumComponentsToProcess`（`FastGeoWorldSubsystem.cpp:62`）。
- 组件建 Proxy：`FFastGeoPrimitiveComponent::CreateRenderState`（`FastGeoPrimitiveComponent.cpp:321`）→ `CreateSceneProxy`（`FastGeoStaticMeshComponent.cpp:365`）→ `FStaticMeshComponentHelper::CreateSceneProxy` → `new FStaticMeshSceneProxy`（`FastGeoStaticMeshComponent.cpp:427`）或 `Nanite::FSceneProxy`（`FastGeoStaticMeshComponent.cpp:423`）→ `BuildSceneDesc`（`FastGeoPrimitiveComponent.cpp:303`）→ `Scene->AddPrimitive`；批处理收尾 `OnCreateRenderStateEnd_GameThread`（`FastGeoContainer.cpp:1263`）。
- 可见性：`FFastGeoComponentCluster::UpdateVisibility`（`FastGeoComponentCluster.cpp:122`）→ `UpdateVisibility_Internal`（`FastGeoComponentCluster.cpp:208`）→ 渲染线程 `UpdatePrimitivesIsDrawn_RenderThread`（`FastGeoComponentCluster.cpp:238`），直接改 drawn 标志，不重建 proxy。
- 物理：`FFastGeoPrimitiveComponent::OnAsyncCreatePhysicsState`（`FastGeoPrimitiveComponent.cpp:414`）调 `BodyInstance.InitBody(...)`，绑定 `BodyInstanceOwner` 并 `SetUserDefinedEntity`；销毁路径 `OnAsyncDestroyPhysicsState`（`FastGeoPrimitiveComponent.cpp:489`）。
- Surrogate：`AFastGeoSurrogateActor`（`FastGeoSurrogateActor.h:12`）+ `UFastGeoSurrogateComponent : UPrimitiveComponent`（`FastGeoSurrogateComponent.h:13`），每个 Cell 一个 surrogate actor，按 `FFastGeoSurrogateComponentDescriptor` 去重；物理命中返回 surrogate 组件，`Item` 对应真实 BodyInstance 索引。开关 `FastGeo.AllowSurrogateComponents`（`FastGeoWorldSubsystem.cpp:69`），转换器生成开关 `bGenerateSurrogateComponents`（`FastGeoWorldPartitionRuntimeCellTransformer.h:159`）。
- PSO：`OnLevelStreamingStateChanged`（`FastGeoWorldSubsystem.cpp:307`）在 Level 变为 `LoadedNotVisible` / `LoadedVisible` 时调 `PrecachePSOs()`。

**图 4 · 运行时注册状态机与渲染/物理路径。Level AddToWorld 回调（`FastGeoWorldSubsystem.cpp:520`）或无 surrogate 时的 `OnLevelStartedAddToWorld`（`FastGeoWorldSubsystem.cpp:323`），或 `AFastGeoSurrogateActor::PostInitializeComponents`（`FastGeoSurrogateActor.cpp:20` 调 `Register`，`FastGeoSurrogateActor.cpp:52`）进入 `UFastGeoContainer::Register`（`FastGeoContainer.cpp:224`）→ `StartRegisterTransition`（`FastGeoContainer.cpp:256`）收集组件到 `PendingCreate.RenderState` → `StartCreateRenderStateWork`（`FastGeoContainer.cpp:768`）与 `StartCreatePhysicsStateWork`（`FastGeoContainer.cpp:727`）。批处理 `ExecuteCreateRenderState_Concurrent`（`FastGeoContainer.cpp:1174`）在 cooked + `FastGeo.AllowAsyncRenderWork`（`FastGeoStreamingModule.cpp:24`）下 worker 并行，否则编辑器/PIE 强制同步分片（`FastGeoStreamingModule.cpp:30`）；每帧预算 `FastGeo.AsyncRenderStateTask.TimeBudgetMS`（`FastGeoWorldSubsystem.cpp:48`）、`FastGeo.AsyncRenderStateTask.MaxNumComponentsToProcess`（`FastGeoWorldSubsystem.cpp:62`）。组件 `CreateRenderState`（`FastGeoPrimitiveComponent.cpp:321`）→ `CreateSceneProxy`（`FastGeoStaticMeshComponent.cpp:365`）→ `new FStaticMeshSceneProxy`（`FastGeoStaticMeshComponent.cpp:427`）或 `Nanite::FSceneProxy`（`FastGeoStaticMeshComponent.cpp:423`）→ `BuildSceneDesc`（`FastGeoPrimitiveComponent.cpp:303`）→ `Scene->AddPrimitive`；收尾 `OnCreateRenderStateEnd_GameThread`（`FastGeoContainer.cpp:1263`）→ `TryCompleteRegistration`（`FastGeoContainer.cpp:417`）。物理异步 `OnAsyncCreatePhysicsState`（`FastGeoPrimitiveComponent.cpp:414`）调 `BodyInstance.InitBody`；销毁 `OnAsyncDestroyPhysicsState`（`FastGeoPrimitiveComponent.cpp:489`）。可见性 `UpdateVisibility`（`FastGeoComponentCluster.cpp:122`）→ `UpdateVisibility_Internal`（`FastGeoComponentCluster.cpp:208`）→ `UpdatePrimitivesIsDrawn_RenderThread`（`FastGeoComponentCluster.cpp:238`）。**


## 5. 序列化：手写二进制 + Assets 索引表

**结论：容器用 UObject 标准序列化，内部组件用手写 `Serialize(FArchive&)` 逐字段写出；所有资产指针不写对象路径，而是先收集进容器级 `Assets` 表，序列化时写成 `int32` 下标，加载时还原。**

- 容器：`UFastGeoContainer::Serialize`（`FastGeoContainer.cpp:1917`）先 `Super::Serialize`，构造 `FAssetRemapArchive`（`FastGeoContainer.cpp:1921`，定义在 `FastGeoContainer.cpp:62`），`SerializeComponentClusters` 写出 `ComponentClusters` 和 `HLODs`，再写 `NonRenderOnlyAssetMask` 和 `MaterialAssetHardRefs`。`FAssetRemapArchive::operator<<(UObject*&)`（`FastGeoContainer.cpp:77`）保存时把 `UObject*` 写成 `Assets` 下标，加载时按 `UniqueAssetsArray[Index]` 还原（`FastGeoContainer.cpp:77`）。
- 资产收集：`PreSave`（`FastGeoContainer.cpp:1817`）在 cook 时遍历组件收集去重材质（生成 `MaterialAssetHardRefs` 与 Nanite 软引用）并生成 `NonRenderOnlyAssetMask`；`CollectAssetReferences`（`FastGeoContainer.cpp:1896`）用 `FFastGeoGatherFastGeoContainerAssetRefsArchive` 收集唯一资产；`OnCreated`（`FastGeoContainer.cpp:1901`）在非游戏世界或要求收集时调用它。
- 组件层：`FFastGeoComponent::Serialize`（`FastGeoComponent.cpp:113`）写 `ComponentIndex` / `LocalTransform` / `WorldTransform` / `DetailMode`；`FFastGeoPrimitiveComponent::Serialize`（`FastGeoPrimitiveComponent.cpp:63`）写 bounds、大量 bitfield、`CustomPrimitiveData`、`RuntimeVirtualTextures` 以及 `FPrimitiveSceneProxyDesc` 的持久字段；`BodyInstance` 用 `FBodyInstance::StaticStruct()->SerializeItem`（`FastGeoPrimitiveComponent.cpp:167`）并写 `InstanceBodyIndex`（`FastGeoPrimitiveComponent.cpp:168`）。`FFastGeoStaticMeshComponentBase::Serialize`（`FastGeoStaticMeshComponent.cpp:34`）写 `FStaticMeshSceneProxyDesc` 字段；`FFastGeoInstancedStaticMeshComponent::Serialize`（`FastGeoInstancedStaticMeshComponent.cpp:33`）对实例数组用 `BulkSerialize`（`FastGeoInstancedStaticMeshComponent.cpp:41`、`FastGeoInstancedStaticMeshComponent.cpp:45`）。
- 加载后：`Serialize` 的 `Ar.IsLoading()` 分支做 `ConditionalStripRenderOnlyComponentsAndAssets`（`FastGeoContainer.cpp:1934`，定义在 `FastGeoContainer.cpp:1968`）、`InitializeDynamicProperties(true)`、`CacheMaterialAssets`。非渲染进程（dedicated server）按 `NonRenderOnlyAssetMask` 把纯渲染资产置空并 `StripRenderOnlyComponents`。
- 版本兼容：组件 `Serialize` 没有 `UsingCustomVersion`，格式变更依赖重新 cook，符合 Experimental 插件定位。

## 6. GC 与包体收益：省掉的是 Actor/Component 壳

**结论：FastGeo 把 Actor/Component 从 UObject 对象图里拿掉，所以 GC mark 不再遍历这些节点和引用边，流式加载卸载也不再创建/销毁这批 UObject；但容器、`Assets` 表中的资产、Surrogate 仍是 UObject，仍在 GC 图里，资产本体的 GC 成本不变。包体同理：只压对象壳开销，不动资产本体。**

| 项目 | 普通路径 | FastGeo | 依据 |
|---|---|---|---|
| GC mark 组件节点 | 每个 Actor + Component 一个 UObject 节点与边 | 每 Cell 1 个 Container + 1 份 `Assets` 表 | `FastGeoContainer.h:534`、`FastGeoContainer.h:538` |
| GC mark 资产 | UStaticMesh/材质/贴图在 GC 图 | 同样在 GC 图（`Assets` 强引用） | `FastGeoContainer.h:538` |
| 流式加载/卸载 | 创建/销毁 N 个 Actor+Component | 注册/注销 1 个容器，组件是普通 C++ 数据 | `FastGeoContainer.cpp:224`、`FastGeoContainer.cpp:526` |
| 后台任务 GC | — | 额外 `FAsyncTaskAssetReferenceManager : FGCObject` 持引用 | `FastGeoContainer.cpp:115` |
| 包体 raw | 导出表 + 对象名 + tagged property | 手写 binary 字段 + `Assets` int32 下标 | `FastGeoContainer.cpp:1917`、`FastGeoContainer.cpp:77` |
| 包体实例数据 | ISM 高精度 `FInstancedStaticMeshInstanceData` | 可选 `FTransform3f`（`EFastGeoInstanceStorageMode`） | `FastGeoInstancedStaticMeshComponent.h:91`、`FastGeoWorldPartitionRuntimeCellTransformer.h:48` |
| 包体资产本体 | StaticMesh/贴图/材质/物理数据 | 不变 | — |

打折项与边界：

- 包级压缩会稀释 raw 大小差异：原 tagged property 的属性名重复度高、压缩率高，去掉后压缩后收益明显小于 raw 对比。
- ISM 存储模式由 `EFastGeoInstanceStorageMode`（`FastGeoWorldPartitionRuntimeCellTransformer.h:48`）决定，`Auto/Compressed` 用 `FTransform3f`（`FastGeoInstancedStaticMeshComponent.h:91`）替代高精度 `FInstancedStaticMeshInstanceData`（`FastGeoInstancedStaticMeshComponent.h:90`），初始化逻辑在 `FastGeoInstancedStaticMeshComponent.cpp:189`。
- 转换后仍保留 UObject 的场景：Surrogate（`FastGeoSurrogateActor.h:12`、`FastGeoSurrogateComponent.h:13`）、`Assets` 里全部资产、容器本身。
- 未做本项目的 cook/GC 实测：收益量级需在同一 map 上开关 `FastGeo.Enable` 对比 cooked 包大小与 GC 耗时。

**图 5 · GC 对象图对比。左：普通路径每个 `AActor` 与 `UStaticMeshComponent` 都是 UObject 节点，mark 沿 Outer/UPROPERTY 边遍历，流式开关成批创建销毁；右：FastGeo 每 Cell 只有 1 个 `UFastGeoContainer`（`FastGeoContainer.h:171`）+ 1 份 `Assets` 唯一表（`FastGeoContainer.h:538`），组件 `FFastGeoComponent` 是普通 C++ 数组（`FastGeoComponent.h:38`）不在 GC 图；资产（StaticMesh/材质/贴图）仍是 UObject 且在 GC 图里；后台任务通过 `FAsyncTaskAssetReferenceManager : FGCObject`（`FastGeoContainer.cpp:115`）额外持有资源引用；碰撞场景的 `AFastGeoSurrogateActor`/`UFastGeoSurrogateComponent`（`FastGeoSurrogateActor.h:12`、`FastGeoSurrogateComponent.h:13`）仍在 GC 图。**


## 7. 生命周期与释放时机

**结论：渲染/物理状态在 Level 移出世界（开始不可见）时通过 Unregister 销毁；容器 UObject 与组件数据跟 `ULevel` 包绑定，只有 Level 包卸载/销毁时才释放。**

- Level 可见性：`OnAddLevelToWorldExtension`（`FastGeoWorldSubsystem.cpp:520`）与 `OnRemoveLevelFromWorldExtension`（`FastGeoWorldSubsystem.cpp:540`）驱动容器 `Tick` 到完成；`OnLevelStartedRemoveFromWorld`（`FastGeoWorldSubsystem.cpp:342`）触发 `Unregister`（`FastGeoContainer.cpp:526`），`StartUnregisterTransition`（`FastGeoContainer.cpp:558`）调 `DestroyRenderState`（`FastGeoPrimitiveComponent.cpp:375`）与 `OnAsyncDestroyPhysicsState`（`FastGeoPrimitiveComponent.cpp:489`），并注销导航。
- Level 卸载：容器是 `UCLASS(Within = Level)` 并作为 `UAssetUserData` 挂在 Level 上（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:374`），随 Level 包一起序列化/加载；Level 包卸载销毁时容器 `BeginDestroy`（`FastGeoContainer.cpp:1702`）启动 `DestroyFence`，`IsReadyForFinishDestroy`（`FastGeoContainer.cpp:1721`）等渲染线程命令完成才释放。
- 清理钩子：`OnWorldCleanup`（`FastGeoWorldSubsystem.cpp:361`）与 `OnLevelComponentsCleared`（`FastGeoWorldSubsystem.cpp:495`）在 world 清理时强制 Unregister 并等待完成。
- 例外：`CreateRuntime`（`FastGeoContainer.cpp:438`）创建 `RF_Transient` 容器（`IsRuntime`，`FastGeoContainer.h:200`），outer 到 PersistentLevel，不随 Level 卸载；`DestroyRuntime`（`FastGeoContainer.h:197`）注销后由 GC 回收。

**图 6 · 生命周期与释放时机。Level 进入世界：`OnAddLevelToWorldExtension`（`FastGeoWorldSubsystem.cpp:520`）→ `Register`（`FastGeoContainer.cpp:224`）→ 创建 RenderState/Physics（`FastGeoContainer.cpp:768`、`FastGeoContainer.cpp:727`）→ Registered。Level 开始不可见：`OnLevelStartedRemoveFromWorld`（`FastGeoWorldSubsystem.cpp:342`）或 `AFastGeoSurrogateActor::PostUnregisterAllComponents`/`EndPlay`（`FastGeoSurrogateActor.cpp:58`、`FastGeoSurrogateActor.cpp:65`）→ `Unregister`（`FastGeoContainer.cpp:526`）→ `StartUnregisterTransition`（`FastGeoContainer.cpp:558`）→ `DestroyRenderState`（`FastGeoPrimitiveComponent.cpp:375`）、`OnAsyncDestroyPhysicsState`（`FastGeoPrimitiveComponent.cpp:489`）、注销导航；此时容器数据仍驻留。Level 包卸载销毁时容器 `BeginDestroy`（`FastGeoContainer.cpp:1702`）+ `IsReadyForFinishDestroy`（`FastGeoContainer.cpp:1721`）等 `DestroyFence` 完成才释放。例外：`CreateRuntime`（`FastGeoContainer.cpp:438`）建的 `RF_Transient` 容器（`IsRuntime`，`FastGeoContainer.h:200`）由 `DestroyRuntime`（`FastGeoContainer.cpp:486`，声明在 `FastGeoContainer.h:197`）注销后 GC 回收；非渲染进程加载时 `ConditionalStripRenderOnlyComponentsAndAssets`（`FastGeoContainer.cpp:1934` 调用，`FastGeoContainer.cpp:1968` 定义）剥掉纯渲染数据。**


## 8. 兼容性与迁移风险：GetOwner、类型转换与引用保护

**结论：编译期不受影响，但运行时一批依赖 Actor/Component 语义的代码会失效或被跳过；转换器的准入条件与引用保护会提前把大多数这类对象挡在 FastGeo 之外。**

| 风险点 | 行为变化 | 依据 |
|---|---|---|
| `GetOwner()` | 返回 `UFastGeoContainer*`，`Cast<AActor>(GetOwner())` 为 null；`GetOwner()->GetName()` 是容器名 | `FastGeoPrimitiveComponent.cpp:759` |
| `GetTypedOuter<AActor>()` | 容器 outer 链没有 Actor，返回空 | `FastGeoContainer.h:171` |
| 按 Actor 遍历 | `TActorIterator` / `GetActorOfClass` / tag 查找找不到已完全转换的 Actor | `FastGeoWorldPartitionRuntimeCellTransformer.cpp:434` |
| 类型转换 | 组件实现 `IPrimitiveComponent`（`FastGeoPrimitiveComponent.h:29`），不是 UObject，`Cast<UStaticMeshComponent>` 返回 null | `FastGeoPrimitiveComponent.h:29` |
| 物理命中 | `HitResult.GetActor()` 返回 `AFastGeoSurrogateActor`，原组件委托不触发 | `FastGeoSurrogateActor.h:12` |
| 带逻辑蓝图 | `IsBlueprintActorWithLogic` 拒绝转换 | `FastGeoWorldPartitionRuntimeCellTransformer.cpp:1117` |
| 碰撞通知 | `bNotifyRigidBodyCollision` 组件拒绝转换 | `FastGeoWorldPartitionRuntimeCellTransformer.cpp:1316` |
| 引用保护 | 被非完全可转 Actor 引用的目标拒绝转换 | `FastGeoWorldPartitionRuntimeCellTransformer.cpp:710` |

规避方式：给需要的 Actor 加 `NoFastGeo` tag（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:1062`）或移出 transformer 白名单；用 `FastGeo.Debug.Transformer`（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:234`）查看逐 Actor 的 Allow/Reject 报告定位被转换对象；插件默认关闭（`FastGeoStreaming.uplugin:10`），不会无意改动现有工程。

## 9. 关键配置项与验证方法

**结论：先用 `FastGeo.Enable` / `FastGeo.EnableTransformer` 打开，按 `FastGeo.Debug.Transformer` 报告确认转换覆盖率，再对比 GC 与包体实测数据。**

| CVar | 默认 | 作用 | 依据 |
|---|---|---|---|
| `FastGeo.Enable` | true | 总开关（`ECVF_ReadOnly`） | `FastGeoStreamingModule.cpp:16` |
| `FastGeo.EnableTransformer` | true | 转换器开关 | `FastGeoWorldPartitionRuntimeCellTransformer.cpp:241` |
| `FastGeo.Debug.Transformer` | false | 转换报告 | `FastGeoWorldPartitionRuntimeCellTransformer.cpp:234` |
| `FastGeo.AllowAsyncRenderWork` | true（cooked） | worker 线程建渲染状态 | `FastGeoStreamingModule.cpp:24` |
| `FastGeo.AsyncRenderStateTask.ParallelWorkerCount` | 1 | worker 上限 | `FastGeoContainer.cpp:45` |
| `FastGeo.AsyncRenderStateTask.TimeBudgetMS` | 0 | 每帧时间预算（0 无限制） | `FastGeoWorldSubsystem.cpp:48` |
| `FastGeo.AsyncRenderStateTask.MaxNumComponentsToProcess` | 0 | 每帧组件数预算 | `FastGeoWorldSubsystem.cpp:62` |
| `FastGeo.AllowSurrogateComponents` | true | Surrogate 开关（ReadOnly） | `FastGeoWorldSubsystem.cpp:69` |
| `FastGeo.StripRenderOnlyComponentsOnNonRenderingProcess` | true | 非渲染进程剥纯渲染数据 | `FastGeoContainer.cpp:54` |

验证清单：

1. 开启插件与 `FastGeo.EnableTransformer`，跑 `FastGeo.Debug.Transformer` 看 Allow / Reject / Discard 统计与拒绝原因（`FastGeoWorldPartitionRuntimeCellTransformer.cpp:234`）。
2. GC 对比：同一场景开关 `FastGeo.Enable`，记录 UObject 总数、GC mark 耗时与流式加载/卸载帧耗时。注意 FastGeo 只减少 Actor/Component 壳，资产叶子仍在 GC 图（`FastGeoContainer.h:538`）。
3. 包体对比：同一份 map 开关 `FastGeo.Enable` 各 cook 一次，比较对应 package 大小；不要只按 raw 结构推算，包级压缩会稀释差异。
4. 排查 Gameplay 失效：重点查 `GetOwner()`（`FastGeoPrimitiveComponent.cpp:759`）、`TActorIterator`、`Cast<UStaticMeshComponent>`、物理命中委托；用 `NoFastGeo` tag 或白名单排除。

## 10. 参考与校验记录

- 行号基线：UE 5.8.1 `release` 分支（HEAD `71fe36aac5a8`，Build.version 5.8.1），2026-12-20。
- 主要源码：`Engine/Plugins/Experimental/FastGeoStreaming/`（Runtime `FastGeoStreaming` + Editor `FastGeoStreamingEditor`）、`FastGeoStreaming.uplugin`、`Config/DefaultFastGeoStreaming.ini`。
- 校验：`.md` 与 `.html` 全部 `文件名:行号` 引用经 `verify_doc.py` 检查行号范围与内容断言；6 张 SVG 经 `svg_lint.py` 与 headless Chrome 渲染目检。
- 未验证边界：本仓库尚无项目侧 cooked 包体/GC 实测数据，§6 的量级判断来自代码结构而非实测；插件为 Experimental（`FastGeoStreaming.uplugin:13`），格式无版本兼容层。
