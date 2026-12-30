GR / DEVTEST　 ·　美术管线改造方案　 ·　2026.12.30

# 一对一 Mobile SM 全量拆分

**两端独立制作模型，关卡只摆一次，碰撞按用途配置。**所有一对一移动网格最终独立成件。保留原件路径，通过现有 AssetRedirector 按平台选择整件 SM。迁移工具负责分档转换，按需同步共享碰撞，构建负责拒绝配置漂移。

**1 个引用** · 地图、蓝图和实例继续使用原逻辑路径

**2 件模型** · PC 与 Mobile 独立 FBX，各自从 LOD0 开始

**按需共享碰撞** · 可独立制作，涉及共同玩法时核对查询结果

本文是待实施的设计，优先解决维护清晰度。美术从第 02 节看日常操作，物理与玩法从第 03 节看一致性，编辑器和构建从第 04–05 节看接入，第 06–08 节用于分工和验收。全拆覆盖已确认的一对一物件，包括仅减面和档位重叠的资产。多对一建筑、仅移动端物件和无移动版本的 PC 专用物件保持原流程。分批是迁移手段，终态不再给一对一保留拼接式 LOD。

基于 D:\GR_DevTest 的 UE 5.5.4 源码和本机资产。Build.version 记录 CL 1374017。截图二来自另一个 GRTrunk 路径，未核对其分支。[原管线和旧 Cook 证据](MobileSM-LOD-Cook-AssetRedirector.md)保留为背景，本方案按新的全拆目标制定。
`UE5EA/Engine/Build/Build.version:2-9`

## 01　关卡永远引用原路径

给一件物件一个稳定的名字。以泳池躺椅为例，PC 美术仍然编辑原包，移动美术在镜像目录编辑同名包。编辑器工具从任意一侧都能跳到另一侧。关卡美术只摆原件，不新建 Mobile Actor，不新增平台文件夹。多人协同时，改移动几何只签出移动网格及其实际变化的依赖。

```
关卡引用 /Game/…/SM_A → AssetRedirector 读取已发布的配对表
  ├─ PC / 专服     → 原路径 SM_A             → 本端 BodySetup
  └─ Android / iOS → __Mobile__ 镜像 SM_A    → 本端 BodySetup
图示为按需共享模式。两端 BodySetup 都从 PC 的规则与简单形状、共享的复杂网格生成。
```

图 1　实线表示包选择和输出，虚线表示选用共享策略时的碰撞输入。示例为两端各三档，专服仅沿用原件的逻辑路径和物理定义，不要求保留可视数据。

```
PC 与关卡引用    /Game/Arts/Scene/Rush/Props/SM_PoolBed_01
移动渲染目标    /Game/__Mobile__/Arts/Scene/Rush/Props/SM_PoolBed_01
建议复杂碰撞源  /Game/Arts/Scene/Rush/Props/Collision/SM_PoolBed_01_Collision
```

第三行仅供需要共享复杂碰撞时参考。已有合格碰撞源直接复用。两个渲染包保持同名顶层对象，包映射只换包名。若一件物件既需要被替换，又有个别实例必须坚持 PC 版，整包重定向无法按实例区分。先拆分逻辑引用或解决该特例，再发布这对资产。

### 谁记录配对，谁决定它生效

**一个配对只维护一条源记录。**建议由项目多平台场景制作工具（MPSC）管理按原包路径分文件的 JSON，例如 `S1Game/Build/StaticMeshPairs/Arts/Scene/Rush/Props/SM_PoolBed_01.json`。不放进 Content，不新建运行时硬引用。美术通过按钮创建、改名和删除。记录与资产同一 CL 提交。生成的 INI 只供工具消费，禁止两处手填。

| 拟增字段 | 例子 | 用途 |
| --- | --- | --- |
| Source / Target | 原件与镜像长包名 | 同名同类、双向唯一。移动目录用于推荐位置，发布以此记录为准。 |
| State | Draft / Active | 草稿允许独立试览，不进正式替换表。Active 必须完备。 |
| CollisionSource / Policy | 简单 / 复杂各按需选独立、共享或禁用 | 记录谁负责，共享项的规则从指定来源读取，避免复制第二份可编辑配置。 |
| SlotMap / LODMap | 旧 3、4、5 → 新 0、1、2 | 迁移与组件检查依据。保留显式例外及来源，常规索引由工具生成。 |
| SchemaVersion / 校验摘要 | 规则版本、碰撞输入摘要 | 比较两端和上次发布值。只改可视模型且共享项不变时无需改另一端。 |

现有插件直接遍历目录，移除平台前缀形成规则。**必须先改扫描逻辑，再往镜像目录放第一份草稿。**对已纳管的源、目标、草稿及碰撞包，通用扫描一律跳过。既有未分类 SM 先冻结到兼容清单逐条核实，不能一刀切清空。MI、纹理和其他类型继续沿用原流程。多对一用场景工具，不能因路径相似同时命中包替换。

`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:451-493`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:608-640`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Private/MultiSiteLocaleRedirector.cpp:171-181`
`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:552-601`

## 02　美术只需要四个常用操作

把现在的“追加移动 LOD”改成“创建或打开移动版”。资产详情页显示原件、移动版、碰撞源、两边的 LOD 数和最近一次验证结果。任何一侧都能反查，不要求美术记住镜像路径或编辑 INI。

| 按钮 | 美术操作 | 工具负责 |
| --- | --- | --- |
| 创建 / 打开移动版 | 选 PC SM，提供移动 FBX 或从旧段提取 | 先查已有目标和引用。存在则打开差异页，绝不自动覆盖。全新建成草稿，独立导入移动 LOD0。 |
| 重导当前版本 | 在目标 SM 选择新 FBX | 只更新该端。保留另一端几何、碰撞定义与公共槽位。发现源文件指到另一端、UCX 改写碰撞或槽序变化时给出差异。 |
| 同步碰撞 | 仅共享项从原件或共享碰撞页发起 | 显示受影响的所有配对和待签出包。按第 03 节单向更新，重建物理并重读。移动 FBX 不再自动反写 PC 凸包。 |
| 对比 / 发布 | 同视角查看两版、预览关卡 | 检查槽位、Socket、碰撞和引用，列出阻断原因。通过后发布配对，失败保持原状态。 |

现有 `SMPSCAddLODPanel` 串联移动 MI / 贴图、FBX 追加与可选凸包更新。可以保留创建移动 MI 和贴图的能力，分离后两步。禁止对已配对 SM 再跑旧的按 LOD0 顺序改槽、删新增槽、写 Mobile Min 或替换 AggGeom 的动作。保留旧入口仅用于未迁移资产。

`S1Game/Plugins/Editor/MPSC/Source/MPSCAddLOD/Private/SMPSCAddLODPanel.cpp:124-138`
`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:138-177`
`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:227-259`
`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:276-290`
`S1Game/Plugins/Editor/BPLibForPythonTool/Source/BPLibForPythonTool/Private/BPLibForPythonToolBPLibrary.cpp:1571-1613`

### 存量六档怎样拆

1. **先快照。**在无重定向的制作进程读取两端实际 Min / Max、ScreenSize、渲染 Section、Socket、原点、Bounds、UV、构建与减面来源、碰撞和组件引用。按有效区间处理，重叠档复制到两端。PC 上限以实际平台值为准，不能总用 Mobile Min 减 1。
2. **先做出独立目标。**移动端原 LOD3 / 4 / 5 写入新 0 / 1 / 2，原 PC 0 / 1 / 2 原样保留到验收结束。将移动端有效阈值转为新件自身阈值。若源是自动计算，先记录实际切换点，再比较新 Bounds 下的效果。清理遗留 Desktop / Mobile 分段覆盖，保留确有需求的质量分档。不要继承 PC 专用 Nanite、材质合并或自动减面设置而不检查。
3. **建立独立重导来源。**优先移动原始 FBX。现有 `SetLodFromStaticMesh` 可作拷贝起点，但链式减面会近似，复用材质槽也会重排索引。跨越分界的 BaseLODModel 要先固化结果或重建本端减面链。给新 LOD0 设置自己的主导入记录，完成一次实际重导。没有可重复来源的标成待补源，暂不清理旧档。

`UE5EA/Engine/Source/Editor/StaticMeshEditor/Private/StaticMeshEditorSubsystem.cpp:683-708`
`UE5EA/Engine/Source/Editor/StaticMeshEditor/Private/StaticMeshEditorSubsystem.cpp:776-827`
`UE5EA/Engine/Source/Editor/StaticMeshEditor/Private/StaticMeshEditorSubsystem.cpp:848-869`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:3419-3455`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/ImportUtils/StaticMeshImportUtils.cpp:890-891`

### 同一组件不改引用，仍有四类兼容问题

**材质。**公共槽名和数字索引都要稳定。检查关卡、蓝图、运行时代码的 SetMaterial 和 OverrideMaterials。合并槽后两个原槽可能各自有不同覆盖，不能硬合成一个。首版保留被引用槽的索引，未使用位置可用不引入 PC 材质依赖的占位。无法兼容时先处理消费端。工具里的 SlotMap 本身不会改变运行时取值。

**强制档位。**普通组件 ForcedLodModel 为 0 表示自动，旧值 4 指向原 LOD3，移动件应使用 1。组件 MinLOD 是从 0 开始。不得把共享关卡上的 4 全局改成 1。优先移除不再必要的强制值，确需强制的实例用组件级平台设置，在预览、烘焙和 Cook 的目标副本上换算。HISM 有独立强制档逻辑，单独测试。

**实例和烘焙。**核实 Pivot、尺度、Socket 名与变换、顶点绘色、逐实例数据、LightMap UV 和依赖 Bounds 的剔除。顶点色或逐 LOD 烘焙数据与新网格拓扑不一致时重投或重烘。**对象身份。**检查按路径比较、保存的软引用以及玩法状态。运行时对象可能返回镜像路径，需按配对反查逻辑 ID，避免把平台路径写入共享存档或跨端协议。

`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:3239-3263`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshRender.cpp:3946-3949`
`UE5EA/Engine/Source/Runtime/Engine/Private/HierarchicalInstancedStaticMesh.cpp:1884-1896`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/Lightmass/Lightmass.cpp:1716-1724`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/SoftObjectPath.cpp:818-829`

## 03　碰撞跟谁走，哪些判定要一致

**SM 提供形状，组件把形状放进世界，Actor 可以整体关闭碰撞。**在常规静态网格路径下，两件 SM 可以独立保存和 Cook 各自的碰撞。AssetRedirector 选择包，既不复制碰撞数据，也不要求两个包的物理形状相同。

| 在哪里看 | 这一层负责什么 |
| --- | --- |
| Static Mesh 编辑器 | 简单形状在 UStaticMesh → BodySetup → AggGeom，可含盒、球、胶囊及凸包。复杂碰撞由本件的 LODForCollision 和启用碰撞的 Section 提供，或指定 ComplexCollisionMesh 外挂源。Collision Complexity 决定查询使用哪些形状。 |
| 关卡或蓝图里的 StaticMeshComponent | 引用当前 SM，结合组件变换创建 BodyInstance。可跟随 SM 默认预设，也可单独改 Collision Enabled、对象类型、通道响应及物理材质覆盖。例如同一件箱子摆两次，第一处挡人，第二处可以只做装饰。 |
| Actor | 持有组件并提供整体碰撞开关。普通 StaticMeshActor 的根组件就是 StaticMeshComponent。蓝图另加的 BoxCollision 或 CapsuleComponent 拥有独立形状，单换 SM 不会换掉这类组件。 |

`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:1366-1372`
`UE5EA/Engine/Source/Runtime/Engine/Classes/PhysicsEngine/BodySetup.h:165`
`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:1397`
`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:1784-1785`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshActor.cpp:32-38`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:1394-1415`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:2423-2428`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:2934-2938`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/PrimitiveComponent.cpp:959-987`
`UE5EA/Engine/Source/Runtime/Engine/Private/Actor.cpp:5360-5372`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodyInstance.cpp:951-964`

当前 PhysX 构建下，项目另写的 CollisionStripperLoader 子系统直接返回不创建。普通 SM 按上述路径理解即可。Simple And Complex 分开响应两类查询，Use Simple As Complex 让两类都用简单形状，Use Complex As Simple 让两类都用三角网格。因此不能从“有凸包”推断“角色一定会碰凸包”。

`UE5EA/Engine/Source/Runtime/Engine/Private/CustomizeExtend/Physics/CollisionStripperLoader.cpp:243-248`
`UE5EA/Engine/Source/Runtime/PhysicsCore/Public/BodySetupEnums.h:12-19`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/PhysicsInterfacePhysX.cpp:923-940`

### 选择共享还是独立，要看物件参与什么判定

建议在配对记录中将简单形状、复杂形状分别标为“本端独立、共享来源、无需该类形状”，依据实际生效的复杂度和查询通道检查。独立模式只检查本端有效性与涉及的玩法结果，不做几何同步，也不要求三角形数相同。没有碰撞需求的装饰可以禁用碰撞。只参与本地表现的网格可以单独简化。若碰撞完全交给独立组件，检查它与视觉网格不会重复阻挡。

门窗、掩体、楼梯等需对齐玩家能否穿过、站立和命中。项目里普通弹道和 HitCheck_DSStatic 走同一射线入口，使用复杂查询并请求物理材质。假如 Mobile 视觉减面封闭了窗洞，又用自身三角面作复杂碰撞，就可能出现手机上撞墙而专服能穿过的情况。可用各自简化但保留洞口的碰撞，也可直接共享一件低面数碰撞源。若两端视觉网格不同，还要检查玩家看见的洞口与可射击范围是否相符。

`S1Game/Source/S1Framework/S1Game/Private/GameFramework/S1CharacterMovementComponent.cpp:15004-15009`
`S1Game/Source/S1Framework/S1Game/GAWeapon/GAWBulletActor_Trajectory.cpp:975-996`
`S1Game/Plugins/GenericWeaponSystem/Source/GenericWeaponSystem/Private/GWSWeaponWorldSubsystem.cpp:545-555`
`S1Game/Plugins/GenericWeaponSystem/Source/GenericWeaponSystem/Private/GWSWeaponWorldSubsystem.cpp:943-945`

**独立制作时的迁移步骤。**拆分前记录原件实际使用的碰撞形状和预设。两件 SM 分别导入或保留所需的简单形状，在各自编辑器里选择有效的碰撞 LOD 或外挂源，复核 Section 开关与物理材质。若旧碰撞取自 LOD3，拆分后该档通常对应 Mobile LOD0，PC 若仍需那份形状，必须先保留相应几何或另选合格来源。重建本端物理数据，在同一关卡对照角色通行与射击。后续单改一端不触发另一端重建，涉及共同玩法的修改触发跨端回归。

### 需要共享时的做法

以下流程和图 2 针对希望统一维护碰撞的物件。简单形状和预设可由原件维护并同步。确需共享复杂三角面时，使用独立碰撞源。各端保留自己的 BodySetup 并分别 Cook。只有选择共享来源的部分需要同步。

本机 Android 与 Linux Server 的 Development 构建宏均指向 PhysX。截图中的 `MobileCollisionLodConfig` 对应的独立物理 LOD 序列化受非 PhysX 条件限制。`ComplexCollisionMesh` 仅存在于编辑器数据，最终各端吃的是宿主 Cook 出来的物理数据。将移动网格指向 PC 渲染网格自身还可能遭遇同一条包重定向，故复杂源使用第三个独立包，且不进入替换表。

`S1Game/Intermediate/Build/Android/a/S1Game/Development/Engine/Definitions.h:55`
`S1Game/Intermediate/Build/Linux/x64/S1GameServer/Development/Engine/Definitions.h:56`
`UE5EA/Engine/Source/Runtime/Core/Public/Misc/Build.h:691`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:1406-1421`
`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:1780-1796`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:1444-1452`

```
旧渲染档       LOD0   LOD1   LOD2   LOD3   LOD4   LOD5
Section 面数    608    426    288    120     74     64
PC 新档位         0      1      2
Mobile 新档位                          0      1      2
旧 LOD1 有效碰撞面 → 共享碰撞源 LOD0 → PC 和移动端
原件的 2 个凸包 → 工具同步 → 移动件
```

图 2　SM_PoolBed_01。上方为旧 Cook 记录的 Section 面数，下方是建议迁移结果。原件保存的 LODForCollision 为 1，示意按常规非全三角形路径提取。最终以构建前的实际物理输入为准。

### 共享模式下，先分类再决定是否新建碰撞资产

| 旧物件 | 改造方式 | 必须拦住的情况 |
| --- | --- | --- |
| 明确无碰撞 | 核对组件是否开启查询。确认为纯装饰的，两端一致保留 NoCollision。 | 组件需要碰撞，但原件标记 NoCollision 或 bNeverNeedsCookedCollisionData。PhysX 保存前可能清空物理数据。 |
| UseSimpleAsComplex | 同步盒、球、胶囊、凸包等简单形状及规则。不额外做一件三角碰撞网格。 | 需要阻挡却没有有效形状，或移动 FBX 自动生成了另一套。 |
| 已有外挂复杂碰撞 | 复用合格的同一包。两边都指向它，核对外挂自身的 LODForCollision 和有效 Section。 | 误指向原 PC / Mobile 渲染件、嵌套外挂、被目录映射重定向、无有效三角形。 |
| 用自身某级作复杂碰撞 | 拆前按旧配置提取实际碰撞网格，建独立单档碰撞件，从其 LOD0 取。两端复用。 | 直接复制旧 LODForCollision 数字、新件默认取 0、先裁 PC 再提取。 |
| UseSimpleAndComplex | 同时做简单和复杂两条。UseDefault 要先解析各端项目默认值，存在分歧需确认预期。 | 用统一改成 ComplexAsSimple 来消除差异，改变了原本的查询和模拟语义。 |

`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:345-347`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:405-415`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9674-9678`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9751-9753`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9776-9795`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9851-9858`

### 共享模式下的同步流程

1. **先取迁移前基准。**在关闭 SM 重定向的制作进程，等待编译完成，读取 BodySetup 和组件实例。按旧 `bMeshCollideAll` 调用碰撞数据提供接口，导出局部顶点、三角形、每面物理材质及需要的 UV。全三角形分支取 0，常规分支用 LODForCollision 和启用碰撞的 Section。已有外挂只递归一层。旧 PC、Mobile、专服若本来就不一致，先列为需玩法确认的差异，不静默选一边。
2. **简单形状和规则单向复制。**用 `UBodySetup::CopyBodyPropertiesFrom` 起步，它会复制 AggGeom、DefaultInstance、PhysMaterial、PhysicsType、双面与 TraceFlag，并清除复制过来的凸包后端指针。另逐项核对镜像和非镜像、bMeshCollideAll、WalkableSlopeOverride、BuildScale3D、CollisionReponse、bNeverNeedsCookedCollisionData、SM 的自定义碰撞标记和导航相关设置。禁止共享 BodySetup 指针、GUID 或已 Cook 的物理对象。仅调用 `CopyBodySetupProperty` 会漏 AggGeom。
3. **将复杂碰撞和视觉材质解耦。**共享件保持本地空间与原件一致，不二次应用导入比例。每个有效面对应稳定的碰撞槽。优先保留原有效物理材质，必要时使用带指定 PhysicalMaterial 的轻量专用材质，排除它们及其依赖被平台或地区替换。两端启用 `bUseComplexCollisionMeshPhysicalMaterials`，保存时由外挂槽填入 `ExtraPhysicalMaterials`。若旧项目依赖宿主材质重映射，须先对照旧结果建立面到物理材质表，再切此选项。
4. **更新和失效处理。**先保存并构建共享碰撞源，再更新两件宿主。只有碰撞输入变化才使两个 BodySetup 的物理缓存失效并重建。等异步编译完成，在游戏线程处理 PhysX 数据，必要时批处理进程采用同步编译。保存后冷加载重读并校验。共享碰撞被多对复用时，列出全部反向引用，不能只更新正在编辑的那一对。

`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:245-266`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:2359-2382`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:4906-4914`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshPhysicsLod.cpp:330-341`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9678-9723`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:5583`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:728-731`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:1295-1311`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:5661-5662`

### 三个容易漏掉的差异

**简单查询的物理材质。**Body 或组件覆盖优先。BodySetup.PhysMaterial 为空时还可能回落到视觉槽 0。两边换了 MI，就算复制的字段完全相同也可能落到不同地面类型。同步工具应比较解析后的值，在确认不依赖动态换材质后显式设置相同的简单物理材质。

**复杂查询的物理材质。**Override 仍可能覆盖整套面材质。检查有效面索引均落在列表内、引用非空、解析后的物理材质与原始查询相符。动态换材质、物理材质蒙版和依赖实例覆盖的对象需单独验证，不能强制一张固定表覆盖其逻辑。

**物理表面和渲染材质查询是两个接口。**`GetMaterialFromCollisionFaceIndex` 按宿主的 LODForCollision 与渲染 Section 反查。在独立外挂下它可能与物理命中不匹配。依赖脚步、弹道的逻辑优先核对实际 Hit.PhysMaterial。依赖渲染材质的玩法需要显式面到槽映射，含蓝图、脚本调用一并审计。

`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodyInstance.cpp:3440-3486`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodyInstance.cpp:3531-3588`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:4134-4151`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:3594-3626`

**已发现的具体风险。**当前源件 `Common/Armament/SM_Screen_01_b` 为 UseComplexAsSimple，未挂外挂，显式 LODForCollision 为 3。若先删 LOD3–5，旧索引将被夹到剩余档位内，可能不报错却悄悄换了碰撞形状。此件应作为迁移工具的首批回归用例。

## 04　预览时能看见换了哪件模型

**制作窗口保留原引用，单件快速对比，整图用独立预览进程。**主编辑器始终允许同时打开两件 SM。平台切换不做全局热替换，避免已加载的原件、蓝图默认对象和软引用缓存各自指向不同版本。

当前渲染平台和 Actor 平台标签各有入口。旧重定向面板的预览涉及保存、切图、写配置、注册和重新加载，退出也要处理旧引用。它没有提供“当前进程所有引用均已切换”的保证。可从已有 S1Editor 工具入口接入新按钮，保留地区预览原用途。

`S1Game/Source/S1Editor/Private/S1Editor.cpp:350-365`
`UE5EA/Engine/Source/Editor/LevelEditor/Private/LevelEditorActions.cpp:810`
`UE5EA/Engine/Source/Editor/LevelEditor/Private/LevelEditorActions.cpp:871`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/EditorEngine.cpp:6307-6311`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/EditorEngine.cpp:6426`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:403-433`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:60-123`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/SoftObjectPath.cpp:818-829`

| 入口 | 用户看见什么 | 实现约束 |
| --- | --- | --- |
| PC / Mobile 单件对比 | 同镜头双视口，显示两件路径、LOD、面数、材质槽、Socket、碰撞及命中表面。 | 用临时预览组件显式装载两个包。移动材质按同一配对规则解析。标为制作预览，不能替代整图和包体验收。 |
| 移动整图预览 | 一键打开指定地图与相机位置。角标显示平台、地区、配对版本和草稿状态。点选组件能看到原路径 → 实际对象路径。 | 父进程提示未保存变更，只传保存过的地图、相机与预览配置。子进程启动前确定规则，先注册再加载地图，同步设移动渲染平台和 Actor 过滤。禁用预览中的源包保存、自动保存与 P4 签出，配置输出隔离到 Saved。 |
| PIE 与退出 | 普通 PIE 明确显示 PC 资产。移动验证走独立启动入口。修改草稿后点刷新，重新启动预览实例。 | 关闭即丢弃进程级映射。主编辑器不改 AssetRedirector.ini，不替换关卡组件，不卸载用户打开的资产。支持草稿的会话必须有明显标识。 |
| MMH / 其他离线生成 | 日志记录实际网格、选中档、材质和规则版本。 | 替换 MMH 单独扫目录的来源。沿用现有冲突检查和平台过滤。逐项检查 HLOD、合图、合批、PVS 及光照产物，按目标重建确实依赖网格的部分。 |

`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/MultiSiteLocaleRedirectorEditor.cpp:13-44`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/MMHEditorBuildUtils.cpp:79-119`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/Lightmass/Lightmass.cpp:1716-1724`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:530-549`
`UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:806-859`

如果仍保留顶部渲染平台下拉框，切换时提示“只切换渲染设置，当前使用 PC 资产”，旁边提供整图预览按钮。这样一次点击能到达正确场景，又不会让美术把着色器预览误认成资源替换。

## 05　复用 AssetRedirector，分开管理平台和地区

复用现有命令行入口、包名规则、`FCoreRedirects::AddRedirectList` 和 Cooker 的依赖改写。建议在同一插件内引入一套共享的配对解析函数，新增平台 SM 专用配置节和轻量启动模块。建议将生成与解析拆成三个职责。配对检查器只读源记录和资产，规则生成器输出已验证的最终包名，注册模块只消费生成物。编辑器、构建与 MMH 不再各自推导映射。首版无需改渲染器或重写 Cooker。

### 生成物长什么样

```
[MobileStaticMeshRedirects]
SchemaVersion=1
+PackageRedirects=(OldName="/Game/Arts/Scene/Rush/Props/SM_PoolBed_01",NewName="/Game/__Mobile__/Arts/Scene/Rush/Props/SM_PoolBed_01")
```

上面是建议新增的 AssetRedirector.ini 片段，仅示意一条。当前插件只读取 [CoreRedirects]。新节需专门读取，按完整长包名注册 Type_Package，禁止 MatchSubstring。部署时附目标平台、区域、生成版本、规则数与内容摘要。早期注册只需读取独立文件，不把整份带旧 [CoreRedirects] 的配置预先塞入全局配置缓存。

1. **先生成。**扩展 `-run=AssetRedirect`，在未启用替换的进程验证源记录。按版本、目标与地区输出独立文件至 `Saved/AssetRedirect/<目标>/<地区>/`，校验通过后原子发布。Cook 传明确路径，Stage 将同一产物放到运行包的 `Config/AssetRedirector.ini`。现有读取、清表、地区表生成与路径拼接要一起改，避免试览或并发作业覆盖正式表。
2. **再合并规则。**目录扫描仍生成非纳管映射。对已纳管原件及目标，无论哪个入口都不再为 SM 生成第二条旧规则。无地区版时只选择平台目标，有专用地区几何时直接生成原件到最终目标的一跳映射。一个源有互斥需求、地区约束不明或需要运行时切换多份几何时，先报冲突，保留旧流程直至明确组合。禁止原件 → 移动件 → 地区件的链式替换。
3. **独立于地区开关注册。**现插件在部分地区 Cook 会关闭通用重定向，也可能改读 AntiHarmony 表。把固定的几何选择从这个开关中分离，保留原有地区内容策略。写额外软引用名单时只纳入确实需双份驻留的地区资产，不把整套 SM 强制重复收进包。PC 和专服不启用移动几何，且检查通用表没有越权更改相同包。

`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectCommandlet.cpp:41-69`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:227-231`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:254-282`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:333-378`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Private/MultiSiteLocaleRedirector.cpp:31-66`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Private/MultiSiteLocaleRedirector.cpp:149-181`
`S1Game/Config/DefaultGame.ini:270`

### 为什么还要调整启动顺序

现 Runtime 插件在 Default 阶段加载，依赖 Engine 与 GenericSDK。此时引擎已处理过一批默认对象引用。建议新增仅依赖 Core / CoreUObject 的轻量模块，在 PostConfigInit 只安装延迟回调，在 `PreObjectSystemReady` 读已生成表并注册。这里不扫描资产、不加载 SM、不访问编辑器对象。`InitUObject` 本身会读标准 CoreRedirects 配置，故新平台节单独命名，避免误注册。

`S1Game/Plugins/MultiSiteLocaleRedirector/MultiSiteLocaleRedirector.uplugin:24-26`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/MultiSiteLocaleRedirector.Build.cs:33-41`
`UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp:7110`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/CoreNative.cpp:47`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/Obj.cpp:5519-5524`
`UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp:4026-4044`
`UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp:4219`
`UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp:4964-4966`

这是候选接入点。原型要记录 Core Redirects 就绪、表注册、首个业务包加载和默认对象引用顺序。如果项目某条启动链更早访问业务包，需将注册提前到重定向系统就绪后的首个可用位置。检查目标参数与实际平台一致，表缺失、过期或指向错误目标时禁止继续出包。

注册前检查源目标重复、循环、目标被继续重定向、跨类、包内对象异名与挂接碰撞冲突。批量调用的返回值只表示添加过规则。逐条回读 `GetRedirectedName`，并在旧插件和地区表装载后复查。维护本次实际新增列表，不能按文件重算后删除，避免误撤其他模块拥有的映射。

`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/CoreRedirects.cpp:2270-2316`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/CoreRedirects.cpp:2386-2399`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/CoreRedirects.cpp:2512-2524`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/MMHEditorBuildUtils.cpp:91-114`

### 所有入口都要拿同一份结果

| 入口 | 改造与验收 |
| --- | --- |
| 流水线与本地打包 | 现有 PreBuild 和直接调用 UAT 的本地脚本统一执行生成与验证。检查 -asset_platform 与 -TargetPlatform 一致，Android / iOS 选择移动表。未指定来源或混合目标要报告错误。NoCook 只接受配套产物，不借换 INI 改旧包。 |
| Cook 与 Worker | 依赖图在逐平台循环前重写包名，PC 和移动端分进程。每个 Worker 回报同一版本和规则数，不一致立即停。编辑器内 Cook 转到独立进程，避免继承已加载的原件。规则变化要让相关引用者、WP 单元和烘焙缓存失效，首批使用干净 Cook。 |
| 移动包与地区包 | 核对硬引用导入表、冷启动软加载、动态字符串、已加载对象和依赖闭包。地区切换不能改变已验证的几何选择。对强制收包和直接引用目标单独追因。Pak 与 IoStore 的加载代码有差异，不依赖运行时临时修改 INI 纠正错误 Cook。 |
| Windows 与 Linux Server | 不注册这批移动 SM。服务端已有排除 __Mobile__ 的配置，必须在无移动渲染包的前提下验证原件物理数据与命中行为。检查 PC 地区包照常切换其合法内容。 |

`S1Game/Scripts/BuildScripts/Register/RegisterBats.json:2-12`
`S1Game/Scripts/BuildScripts/Register/Cmdlet_AssetRedirect.py:37-43`
`S1Game/Scripts/BuildS1Android.bat:22-35`
`UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp:3745-3774`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/Cooker/CookRequestCluster.cpp:1594-1596`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/Cooker/CookRequestCluster.cpp:1622-1636`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/CookOnTheFlyServer.cpp:3011-3024`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/Cooker/CookDirector.cpp:1615-1634`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/UnrealEdEngine.cpp:266-285`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/Serialization/AsyncLoading.cpp:6569-6581`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/Serialization/AsyncLoading2.cpp:5444-5459`
`S1Game/Config/DefaultGame.ini:270`

## 06　按依赖顺序拆成五个工单

首批选定四种物件做一条完整流程，验收后按目录批量迁移直至一对一全部完成。旧方案只在未迁移集合保留。对仅减面的物件可由工具生成独立 Mobile 网格，记录生成来源和参数。原件变化时提示重新生成，移动侧一旦开始手工制作就显式转为独立重导，禁止后台覆盖。工具应支持只读预检、重复执行、按清单恢复，不允许失败后留下半套已生效资产。

| 工单与责任方 | 主要改动点 | 交付完成的判断 |
| --- | --- | --- |
| 01　基础工具 / 构建 | 盘点原件与真实引用。建立配对记录、草稿隔离、兼容清单、冲突检查。改 AssetRedirectEditor、AssetRedirectCommandlet 与 MMH 目录收集。 | 只读扫描不改包。放入草稿后正式映射无变化。未纳管内容与旧版逐项对齐。 |
| 02　美术工具 / 物理 | 改 MPSCAddLOD、MPSCUtil 和 MPSCScriptLibrary，增加双向打开、独立导入、碰撞提取与同步、依赖追踪。批量操作和 UI 调用同一逻辑。 | 可在不删旧段的情况下创建目标，重导移动 FBX 不改 PC。共享碰撞变更能找到两端全部宿主。 |
| 03　编辑器 / 构建 | 实现轻量注册、独立整图预览、Cook 与运行包同表校验。S1Editor 显示命中来源，直接打包脚本补生成步骤。 | 普通编辑器引用不变。独立预览、MMH、Cook 和运行时命中同一移动包。专服原路径有效。 |
| 04　场景工具 / TA | AssetsChecker 识别配对而非凭 Mobile Min 推断。ResourcesPackedTool 按当前端网格找末档，已配对时禁用保留 Mobile 段逻辑。ActorMerger 禁止将首件旧边界复制到独立输出。 | 两个独立的 0–2 都可通过合法检查。反向导入、合图、合批不会重新拼回两端 LOD。 |
| 05　内容团队 / QA | 发布、对照测试、清理旧段和遗留工具入口。按目录交付成组 CL，含源、目标、必要碰撞与配对文件。核对自动生成的其他脏包。 | 已确认的一对一全部有唯一有效配对，旧内嵌段、未归类冲突、未解决的玩法碰撞差异和错误落盘均清零。 |

`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCScriptLibrary.cpp:175-184`
`S1Game/Plugins/Editor/AssetsChecker/Source/AssetsChecker/Private/AssetsCheckerUtilForPython.cpp:218-243`
`UE5EA/Engine/Plugins/ResourcesPackedTool/Source/ResourcesPackedTool/Private/ResourcesPackedToolUtilities.cpp:829-894`
`UE5EA/Engine/Plugins/ResourcesPackedTool/Source/ResourcesPackedTool/Private/ResourcesPackedToolUtilities.cpp:3349-3358`
`S1Game/Plugins/ActorMerger/Source/ActorMerger/Private/ActorMerger.cpp:1001-1008`
`S1Game/Plugins/ActorMerger/Source/ActorMerger/Private/ActorMerger.cpp:1464-1471`

### 迁移时最重要的两道检查

**第一道，确认真是一对一。**候选来自现有分档、旧重定向、资产引用和原始制作清单。交叉检查 MultiVS1、PC / Mobile Actor 标签、已生成的配对 Actor、LevelInstance 与 WP 外部 Actor 包。不能只按同名、Metadata 或当前编辑器加载到的 Actor 判定。一个 PC 物件若已有独立移动 Actor，就先查清摆放数量、变换和用途，避免两个替换流程叠加。

**第二道，确认能删旧段。**先建立无映射前的制作快照和现网实际生效的运行基准。建立草稿，验证两端碰撞，发布映射并用独立进程检查。确认所有入口正确后，在下一份可回退的 CL 删除原件不再需要的档位与遗留平台覆盖。保留重叠区的 PC 档，复查材质依赖、重导和派生资源，再次干净 Cook。已有目标已生效者以原运行结果作基准，不得用旧内嵌段自动覆盖。

`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:413-433`
`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:552-601`
`UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:806-859`
`S1Game/Config/AssetRedirector.ini:353`
`S1Game/Config/AssetRedirector.ini:2280`

## 07　验收、失败处理与回退

验收分成两次比较。第一次用同端迁移前后对比，防止两个新版本一起偏离原行为。第二次用 PC、移动端和专服互相比对，只要求跨端共同玩法的判定符合约定。

| 验收项 | 测试方法与通过条件 |
| --- | --- |
| 独立维护 | 两端各重导一次 FBX，核对另一端网格没有无关差异。单改独立碰撞只更新本端，改共享碰撞后两端都更新，再跑一次同步不产生额外修改。改名、删除、目标缺失和重复规则有清晰报错。 |
| 模型与关卡 | 同相机距离序列核对选中包和 LOD、材质覆盖、Socket、物件数量及变换。覆盖普通组件、蓝图、ISM / HISM、植被、LI 和 WP。退出预览后源地图无额外脏包或镜像路径写回。 |
| 碰撞输入 | 对选择共享的部分，比较规范化后的简单形状、局部变换、复杂三角形及每面材质、有效预设、通道响应和导航。摘要排除 GUID、平台字节布局、对象地址。共享件更改后漏重建任一端必须被检查工具发现。 |
| 包体实测 | 固定局部坐标的射线、胶囊扫掠、重叠测试覆盖门框、台阶、穿透边界、材质交界、负尺度和非均匀缩放。分别测 simple / complex，比较是否命中、阻挡 / 重叠、位置、法线、可行走判定及 PhysicalMaterial。再测客户端预测与专服裁决。位置与角度容差由旧版重复测量和玩法精度确定，不假设跨平台 FaceIndex 数字恒等。 |
| 包和构建矩阵 | Windows、Android、iOS、Linux Server 对照。覆盖普通地区及会关闭旧重定向的地区配置，干净 Cook 与增量 Cook 结果一致。检查硬引用、软引用、最终包清单和启动日志。禁止意外回退 PC 网格、移动包泄漏到专服或缺少碰撞。 |

**故障时如何退回。**草稿失败保留原工作流。已发布但未删旧段，恢复迁移前的规则与匹配资产快照，重建相关包。删旧段后必须成组恢复原始 SM、配对、碰撞、相关组件修改和对应烘焙产物，重新 Cook 与发布。只撤映射会把 PC 细模送到手机。已发版本按整套已验证产物回滚。

**建议首批。**用躺椅测“两个凸包 + 自身复杂碰撞”，用 SM_Screen_01_b 测“碰撞引用即将删除的 LOD3”，用 SM_NR_POI10C_02_Building_01 测已有外挂和 PC 专用材质槽，用 SM_Door_10_01 验证既有目标保护。另选一套多对一建筑作负例，检查它不会被新工具接管。

## 08　迁移前可直接复查的样本

上一份报告从 2026-12-21 未完成的 Android Cook 中定位了 92 件符合截图六档区间的网格。本次重新读取本机对应的源资产保存标签和 `LODForCollision` 属性。下方是工具预检的示例结果，不代表全项目分布，未确认每件都符合一对一场景要求。

**52** · 复核已有外挂

**27** · 需优先复核自身复杂碰撞

**6** · 缺少外挂标签，需补查

**3** · 保留简单碰撞

**4** · 核对无碰撞意图

先按 DefaultCollision 筛 NoCollision，再识别仅简单碰撞。对其余需要三角碰撞的 85 件，按 Art_ComplexCollisionMesh 分类。27 件明确没有外挂，其中 7 件显式选择 LOD1、4 件选择 LOD2、1 件选择 LOD3，另 15 件未读到显式值。只有读取实际对象和物理提供接口后才能批准提取。92 件里还有 24 件的旧 LOD0 与 LOD3 的 Section 材质索引序列不同，需要专门核对覆盖关系。

依据为源文件中 AssetRegistry 的 CollisionComplexity、CollisionPrims、Art_ComplexCollisionMesh 和 Art_ConvexElementsNum，搭配序列化的 LODForCollision 整型属性与旧 Cook 的 Section 记录。标签缺失不等于 False。旧 Cook 不代表拟议流程已通过包体验证。

`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:6671-6679`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:6730-6734`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:6770-6780`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/PropertyTag.cpp:465-483`
`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:1397`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:354-358`
`S1Game/Saved/Cooked/Android_ASTC/S1Game/Metadata/CookedSettings.txt:1-5`

### 92 件源资产的碰撞初筛

相对 /Game/Arts/Scene/。复杂度省略 CTF_Use。简单 / 凸包为简单碰撞体总数和凸包数。问号表示缺标签，横线表示未读到显式属性。宿主的碰撞索引不一定是外挂实际档位。最后一列为旧 LOD0 → LOD3 的 Section 槽序列。

| 动作 | 源件 | 复杂度 | 预设 | 外挂 | 简单 / 凸包 | 宿主碰撞档 | 槽序列 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 先提取 | Common/Armament/SM_MetalWall_01_E | ComplexAsSimple | BlockAll | False | 1 / 1 | 1 | 0 → 1 |
| 先提取 | Common/Armament/SM_Screen_01 | ComplexAsSimple | BlockAll | False | 0 / 0 | 2 | 0 → 1 |
| 先提取 | Common/Armament/SM_Screen_01_b | ComplexAsSimple | BlockAll | False | 0 / 0 | 3 | 0 → 0 |
| 先提取 | Common/Armament/SM_Switch_02 | ComplexAsSimple | BlockAll | False | 0 / 0 | 2 | 0 → 1 |
| 先提取 | Common/Ground/base/POI_1_A/Block03/SM_POI01_BaseGround_01_Parterre_04 | ComplexAsSimple | BlockAll | False | 0 / 0 | 1 | 0 → 0 |
| 先提取 | Common/Props/Factory/SM_FactoryWall02_04 | ComplexAsSimple | BlockAll | False | 0 / 0 | 1 | 0 → 1 |
| 先提取 | Common/Props/Putprops/SM_Switch_01 | ComplexAsSimple | BlockAll | False | 1 / 1 | 1 | 0 → 0 |
| 先提取 | Common/Props/Room/BedRoom/SM_FloorMat_01 | ComplexAsSimple | BlockAll | False | 0 / 0 | 2 | 0 → 0 |
| 先提取 | Common/Props/Room/BedRoom/SM_RoomSofa_06 | ComplexAsSimple | BlockAll | False | 4 / 4 | 1 | 0 → 1 |
| 先提取 | Common/Props/Room/Lamp/SM_FactoryLamp_01 | ComplexAsSimple | BlockAll | False | 0 / 0 | 2 | 0,1 → 2 |
| 先提取 | MP_Map/MP_Map_02/Mesh/SM_MP_02_Steps_02 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 1,4,2,0,3,5 → 4,2,1,0,3,5 |
| 先提取 | NeoRing/Building/Window/New/SM_Building_NR_05_Window_680X180 | SimpleAndComplex | BlockAll | False | 4 / 4 | 1 | 0 → 1 |
| 先提取 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_Pillar_01 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Building_01e | SimpleAndComplex | BlockAll | False | 0 / 0 | — | 1,2,0,4,3,5 → 1,2,0,4,3,5 |
| 先提取 | NeoRing/Ground/POI_12_C/Prop/SM_NR_POI12C_Building_01_01_G | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 5,1,3,6,2,0,7,4 → 8 |
| 先提取 | NeoRing/Ground/POI_12_C/Prop/SM_POI12C_FactroyC_Cable_01 | SimpleAndComplex | BlockAll | False | 0 / 0 | — | 0,1 → 0,1 |
| 先提取 | NeoRing/Ground/POI_12_C/Prop/SM_POI12C_FactroyC_Cable_02 | SimpleAndComplex | BlockAll | False | 0 / 0 | — | 0,1 → 0,1 |
| 先提取 | NeoRing/Ground/POI_12_C/SM_NR_POI12C_Ground05_01_01 | SimpleAndComplex | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_01 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_02 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_03 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_04 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_05 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_06 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_07 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_08 | ComplexAsSimple | BlockAll | False | 0 / 0 | — | 0 → 0 |
| 先提取 | Rush/Props/SM_PoolBed_01 | SimpleAndComplex | BlockAll | False | 2 / 2 | 1 | 0 → 0 |
| 补查 | Common/Building/32/1A/SM_Building_32_1A_10 | SimpleAndComplex | BlockAll | ? | 3 / ? | 1 | 0,1,2 → 3,4 |
| 补查 | Common/Props/Factory/SM_FactoryFence02_02 | ComplexAsSimple | BlockAll | ? | 0 / ? | 2 | 0,1 → 2 |
| 补查 | Functional/GameplaySetup/Portal04/SM_Portal04_f1 | ComplexAsSimple | BlockAll | ? | 0 / ? | — | 0 → 0 |
| 补查 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Inwall_01 | ComplexAsSimple | BlockAll | ? | 0 / ? | — | 0 → 0 |
| 补查 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Roof_01 | ComplexAsSimple | BlockAll | ? | 0 / ? | — | 0,1,2,3,4,5,6,7,8 → 1,2,3,4,5,6,7,8 |
| 补查 | MP_Map/MP_Map_02/Mesh/SM_MP_02_Prop_01 | ComplexAsSimple | BlockAll | ? | 0 / ? | 2 | 0,1 → 0,1 |
| 查外挂 | Common/Cover/Stone/SM_Field_Cliff_S_A_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0 → 0 |
| 查外挂 | Common/Cover/Stone/SM_Field_Cliff_S_D_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0 → 0 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_BaseGround_05 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_BaseGround_06_03 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_BaseGround_08 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0 → 0 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_03_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2 → 0,1,2 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_03_02 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2 → 0,1,2 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_03_03 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3 → 1,2,0,3 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_04_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2 → 0,1,2 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_05 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,4,5,6,7 → 0,1,2,3,4,5,6,7 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_06_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0 → 0 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_07 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 3,1,2,0,4 → 3,1,2,0,4 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_07_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 1,0 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_07_02 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,4,5 → 0,1,2,3,4,5 |
| 查外挂 | Common/Ground/base/MP_01/Ground/SM_MP_01_StepsDisc_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2 → 0,1,2 |
| 查外挂 | Common/Ground/base/MP_01/Putprops/SM_MP_01_fence_02 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0 → 0 |
| 查外挂 | Common/Ground/base/MP_01/Putprops/SM_MP_01_Hemming_02 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0 → 0 |
| 查外挂 | Common/Ground/base/MP_01/Putprops/SM_MP_01_Putprops_02 | SimpleAndComplex | BlockAll | True | 2 / 2 | 2 | 0,1,2 → 0,1,2 |
| 查外挂 | Common/Ground/base/MP_01/Putprops/SM_MP_01_road_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/MP_01/Putprops/SM_MP_01_road_04 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/POI_1_A/Block03/SM_construction_fence_01_02 | ComplexAsSimple | BlockAll | True | 0 / 0 | 1 | 0 → 0 |
| 查外挂 | Common/Ground/base/POI_1_A/Block03/SM_construction_fence_01_03 | ComplexAsSimple | BlockAll | True | 0 / 0 | 1 | 0 → 0 |
| 查外挂 | Common/Ground/base/POI_1_A/Block03/SM_ParkSquare05_6 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0 → 0 |
| 查外挂 | Common/Ground/base/POI_1_A/Block03/SM_ParkSquare05_7 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/POI_1_A/Block03/Stair/SM_POI01_BaseGround_01_Stair | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/POI_1_A/Block03/Stair/SM_POI01_BaseGround_01_Stair02 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/POI_1_A/Block03/Stair/SM_POI01_BaseGround_01_Stair03 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/POI_1_A/Block04/SM_POI01_BaseGround_06_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/POI_1_A/Block04/SM_POI01_BaseGround_06_03 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Ground/base/POI_1_A/Block05/SM_POI01_Block5_Ground_01_03 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3 → 0,1,3,2 |
| 查外挂 | Common/Ground/base/POI_10_A/Lab_Roof/SM_Lab_Roof_01_09_B | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | Common/Props/Factory/SM_FactoryBillboard01_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | 2 | 0,1 → 2,1 |
| 查外挂 | Common/Props/FlowerBed/SM_Parterre01 | ComplexAsSimple | BlockAll | True | 0 / 0 | 2 | 0,1 → 2 |
| 查外挂 | Common/Props/Putprops/SM_POI01_BaseGround_01_Parterre_01 | ComplexAsSimple | BlockAll | True | 4 / 4 | 2 | 0,1 → 2 |
| 查外挂 | Common/Props/Putprops/SM_POI01_BaseGround_01_Parterre_04 | ComplexAsSimple | BlockAll | True | 1 / 1 | 2 | 0,1 → 2 |
| 查外挂 | Hall/OculusTower/SM_OculusTower_09_06 | SimpleAndComplex | BlockAll | True | 1 / 1 | — | 0 → 0 |
| 查外挂 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Roof_02 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,4,5,6,7,8,9 → 2,3,4,5,6,7,8,9 |
| 查外挂 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Window_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1 → 0,1 |
| 查外挂 | MP_Map/MP_Map_02/Mesh/SM_MP_02_Steps_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | 1 | 4,0,3,2,1 → 4,0,3,2,1 |
| 查外挂 | MP_Map/MP_Map_02/Mesh/SM_MP_02_wall_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,4,5 → 0,1,2,3,4,5 |
| 查外挂 | MP_Map/MP_Map_02/Mesh/SM_MP_02_wall_03 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,4,5,6,7,8,9,10,11 → 0,1,2,4,5,6,7,8,9,10,11,3 |
| 查外挂 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_02_Building_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | 1 | 1,0,2,3 → 1,0,2,3 |
| 查外挂 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_Assets_02 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,4,5,6 → 2,3,7,6,0,1,5 |
| 查外挂 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_GroundMerge_04 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,4,5,6,7,8,9 → 0,1,2,3,4,5,6,7,8,9 |
| 查外挂 | NeoRing/Ground/POI_10_C/SM_NR_POl10C_BStairs_12A | ComplexAsSimple | BlockAll | True | 0 / 0 | 1 | 0,1,2,3,4,5 → 0,1,2,3,4,5 |
| 查外挂 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Building_01_05a | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2 → 0,1,2 |
| 查外挂 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Building_01a | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3,6,4,5,7 → 3,0,1,2,6,4,5,7 |
| 查外挂 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Stair_02 | SimpleAndComplex | BlockAll | True | 5 / 5 | — | 1,2,3,4,0 → 1,2,3,4,0 |
| 查外挂 | NeoRing/Ground/POI_12_C/MergeGround/SM_NR_POI12C_Ground05_Wall_a | SimpleAndComplex | BlockAll | True | 12 / 12 | — | 0,1 → 0,1 |
| 查外挂 | NeoRing/Ground/POI_12_C/Prop/SM_NR_POI12C_Building_01_01_E | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 4,2,3,0,1,5 → 6 |
| 查外挂 | NeoRing/Ground/POI_12_C/SM_NR_POI12C_Road_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3 → 0,1,2,3 |
| 查外挂 | NeoRing/Ground/POI_12_C/SM_NR_POI12C_Road_02_01 | ComplexAsSimple | BlockAll | True | 0 / 0 | — | 0,1,2,3 → 0,1,2,3 |
| 同步简单 | Common/Ground/base/MP_01/Ground/SM_MP_01_Putprops_10 | SimpleAsComplex | BlockAll | False | 14 / 14 | — | 0 → 0 |
| 同步简单 | MP_Map/MP_Map_02/Mesh/SM_Building_NR_Internal_13_1B_pillar_02 | SimpleAsComplex | BlockAll | ? | 1 / ? | — | 0 → 0 |
| 同步简单 | MP_Map/MP_Map_02/Mesh/SM_Building_NR_Internal_13_1B_pillar_03 | SimpleAsComplex | BlockAll | ? | 2 / ? | — | 0 → 0 |
| 核对禁用 | Common/Cover/Stone/SM_Field_Rock_Gravel_A_01 | SimpleAsComplex | NoCollision | ? | 0 / ? | 3 | 0 → 0 |
| 核对禁用 | Common/Cover/Stone/SM_Field_Rock_Gravel_C_01 | SimpleAsComplex | NoCollision | False | 0 / 0 | — | 0 → 0 |
| 核对禁用 | Common/Cover/Stone/SM_Field_Rock_Gravel_D_01 | SimpleAsComplex | NoCollision | False | 0 / 0 | — | 0 → 0 |
| 核对禁用 | Common/Plant/Ivy/SM_Ivy_SignBoard_02 | SimpleAsComplex | NoCollision | ? | 1 / ? | — | 0 → 0 |

### 另外 9 对已有镜像目标且原件仍设有 Mobile Min 的资产

与上面的 92 件分开统计。路径相对 /Game/Arts/Scene/。箭头从原件指向现有目标。先查场景用途、谁是现网生效源，再决定保留和清理哪一份。

| INI 行 | 原件 | 档数 | MinLOD | 槽数 | 复杂度 |
| --- | --- | --- | --- | --- | --- |
| 353 | Common/Building/Door/SM_Door_10_01 | 6 → 1 | 0, Mobile=3 → 0 | 1 → 1 | UseComplexAsSimple → UseComplexAsSimple |
| 2261 | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_01 | 7 → 7 | 0, Mobile=4 → 0 | 6 → 6 | UseComplexAsSimple → UseComplexAsSimple |
| 2266 | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_02 | 7 → 7 | 0, Mobile=4 → 0 | 6 → 6 | UseComplexAsSimple → UseComplexAsSimple |
| 2268 | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_03 | 7 → 7 | 0, Mobile=4 → 0 | 5 → 3 | UseSimpleAndComplex → UseComplexAsSimple |
| 2271 | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_04 | 7 → 7 | 0, Mobile=4 → 0 | 5 → 3 | UseSimpleAndComplex → UseComplexAsSimple |
| 2274 | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Wall_02 | 7 → 7 | 0, Mobile=4 → 0 | 3 → 3 | UseComplexAsSimple → UseComplexAsSimple |
| 2280 | NeoRing/Building/NR_20/1A/SM_Lamp_NR_20_1A_01_B | 6 → 6 | 0, Mobile=3 → 0 | 2 → 3 | UseSimpleAndComplex → UseComplexAsSimple |
| 2284 | NeoRing/Building/NR_20/1A/SM_Lamp_NR_20_1A_01_C | 6 → 6 | 0, Mobile=3 → 0 | 3 → 3 | UseSimpleAndComplex → UseComplexAsSimple |
| 2286 | NeoRing/Building/NR_20/1A/SM_Lamp_NR_20_1A_01_C_Glass | 2 → 2 | 0, Mobile=1 → 0 | 1 → 1 | UseSimpleAndComplex → UseSimpleAndComplex |

本次只读调研并形成改造设计，未修改代码、配置或资产，未实跑迁移、编辑器预览、烘焙、Cook 或多端命中测试。新增按钮、配对结构和发布检查均为拟议功能。
