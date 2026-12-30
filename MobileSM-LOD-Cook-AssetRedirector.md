GR / DEVTEST　·　STATIC MESH　　2026.12.30

# Mobile SM 该不该单独做成一份资产？

**建议按制作方式拆分。** 如果移动端独立建模、合材质、重排 UV，单独的 Mobile SM 会让美术更容易维护。只改面数或复用部分 LOD 的物件继续共用 SM。多个 PC 物件合成一个 Mobile 物件，保留场景替换流程。

**92 / 92** · 符合截图分档的 Android 样本，LOD0–2 的几何载荷为零

**53 / 92** · 仍引用本 SM 移动段未用、PC 段使用的材质包

**9 / 186** · 可配对的 SM 中，原包已有 Mobile MinLOD 覆盖

先确认要解决的是哪种成本。若想减小包体，现有样本指向材质依赖，单独拆网格没有确定的几何收益。若想让双方独立迭代，拆分能省掉跨平台 LOD 编号和重导协调，但必须把资产配对、碰撞、槽位和预览做成可检查的规则。

UE 5.5.4 · ++GR+DevTest · Build.version 记录 CL 1374017 · 截图二为 GRTrunk 路径，本次核对 D:\GR_DevTest。历史 Cook 不是本次构建，不能由版本文件反推其具体 CL。
`UE5EA/Engine/Build/Build.version:2-9`

阅读建议　先看选型和图 1。查打包数据看 03，查换包条件看 04，决定哪些物件值得试点看 05–06。

## 01　放在同一个源文件里，影响了什么？

两张图控制两个不同的问题。图一的 Min / Max 在**一件网格内部**选择哪些 LOD 可以用。图二的表会影响**引用最终指向哪一件网格**。同一条引用如果先命中 SM 重定向，后面读取的是目标 SM 自己的 Min / Max。原件中即使还有三档移动模型，这条引用也不会自动去取。

```
关卡引用 → 解析生效的包映射 → 读所选 SM 的平台区间 → 输出可用几何
  ├─ 没有 SM 映射 → 原件（6 档）→ Mobile 3–5
  └─ 命中 SM 映射 → 独立目标（假设 3 档）→ Mobile 0–2
材质与贴图的包映射独立生效。
```

图 1　以 Android、一对一关卡引用为例。这里描述依赖关系。Cook 过程中可能先加载多个包，最终应以选中的对象和导入表为准。

`UE5EA/Engine/Source/Editor/UnrealEd/Private/Cooker/CookRequestCluster.cpp:1622-1627`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Private/MultiSiteLocaleRedirector.cpp:167-181`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:495-519`

| 生产场景 | 建议入口 | 判断依据 |
| --- | --- | --- |
| 同一物件，减面或复用档位 | 共用 SM，按平台分档 | 碰撞、插槽、关卡引用共享。保留档位重叠能力，避免双份同步。 |
| 同一物件，移动端独立建模或烘焙 | 显式配对两件 SM | 两端都从 LOD0 开始，可独立签出与重导。前提是同一组件放上去仍然正确。 |
| 多面墙合成一栋楼 | 沿用 MPSC 场景替换 | 需要改变 Actor 数、变换和碰撞归属。把每面墙都指向同一栋楼会重复摆放。 |

MPSC 的多对一工具写入 `MultiVS1`，清理其余 PC 网格碰撞，可把同一外挂碰撞挂到首个 PC 网格与 Mobile 网格。工具按首个 PC Actor 的变换新建 Mobile Actor，分别设置 `MultiPlatformWindows`、`MultiPlatformMobile`。World Partition 启用条件过滤时检查平台归属。

`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:413-433`
`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:467-494`
`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:552-601`
`UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:806-859`

## 02　沿着截图一，从 FBX 追到绘制

### 一份资产，两组绝对编号

`UStaticMesh.MinLOD` 和项目扩展的 `MaxLOD` 都是 `FPerPlatformInt`，两端都包含边界。图中第一行是 Default。假设共 6 档，Windows 无额外覆盖就取 0、1、2，Android 和 iOS 所属的 Mobile 组取 3、4、5。具体平台键优先于平台组，最后才回退 Default。按质量分档功能开启时 Min 另取质量配置，Max 仍走平台。

`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:936-938`
`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:999-1004`
`UE5EA/Engine/Source/Runtime/CoreUObject/Public/UObject/PerPlatformProperties.h:120-138`
`UE5EA/Engine/Config/Android/DataDrivenPlatformInfo.ini:21`
`UE5EA/Engine/Config/IOS/DataDrivenPlatformInfo.ini:25`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:499-519`

1. **导入移动版本。**项目提供的 MPSC AddLOD 面板先处理 MI（材质实例）和纹理。工具将 PC MI 复制到 `/Game/__Mobile__/` 镜像路径，导入并赋移动贴图。随后追加 FBX，可选更新凸包。FBX 入口从原有 LOD 数开始编号，并记录各级来源。这里列的是已核实的一条制作路径，无法仅从截图确定使用了哪个按钮。
   `S1Game/Plugins/Editor/MPSC/Source/MPSCAddLOD/Private/SMPSCAddLODPanel.cpp:124-138`
   `S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:138-177`
   `UE5EA/Engine/Source/Editor/UnrealEd/Private/FbxMeshUtils.cpp:439-448`
   `UE5EA/Engine/Source/Editor/UnrealEd/Private/FbxMeshUtils.cpp:473-479`
2. **保持槽位关系。**新增 LOD 的 Section 在共同长度内按顺序复用 LOD0 的材质索引，再删除新增槽，Mobile Min 写成旧 LOD 数。Section 增减或顺序改变会让按序映射失去依据。这个入口没有保证 PC Max 一定正确。
   `S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/Private/MPSCUtilHelpFunc.cpp:227-259`
3. **写入完整区间。**批处理接口 `SetOverlapMinMaxLOD(meshes, 0, 2, 3, 5)` 能复现截图。它将输入限制到末档，可让两端重叠。注意实现只在 PC Max 不等于末档时才添加两项 Mobile 覆盖。旧 `SetMinMaxLOD` 已标注废弃。重导还会保存并恢复 Min、Max 和移动碰撞数组，换了档数后应回读。
   `S1Game/Plugins/Editor/BPLibForPythonTool/Source/BPLibForPythonTool/Public/BPLibForPythonToolBPLibrary.h:104-110`
   `S1Game/Plugins/Editor/BPLibForPythonTool/Source/BPLibForPythonTool/Private/BPLibForPythonToolBPLibrary.cpp:1571-1613`
   `UE5EA/Engine/Source/Editor/UnrealEd/Private/ImportUtils/StaticMeshImportUtils.cpp:792-793`
   `UE5EA/Engine/Source/Editor/UnrealEd/Private/ImportUtils/StaticMeshImportUtils.cpp:837`
   `UE5EA/Engine/Source/Editor/UnrealEd/Private/ImportUtils/StaticMeshImportUtils.cpp:890-891`
   `UE5EA/Engine/Source/Editor/UnrealEd/Private/ImportUtils/StaticMeshImportUtils.cpp:1369`
4. **按屏幕尺寸切换。**手动工具把绝对索引减去 Mobile Min，作为移动阈值下标。图中移动端第一档的阈值写到源 LOD3。自动计算另有 Mobile 分支。普通静态网格代理综合组件覆盖和有顶点的连续区间得到上下限，再按屏幕尺寸和距离比例选档，最后受当前流送可用档限制。
   `S1Game/Plugins/Editor/BPLibForPythonTool/Source/BPLibForPythonTool/Private/BPLibForPythonToolBPLibrary.cpp:1733-1764`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:3384`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:3419-3455`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshRender.cpp:555-578`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshRender.cpp:584-612`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshRender.cpp:3987-4010`

### 截图里另外两项，容易跟渲染分档混淆

顶部裁掉一部分的复选框若为“是否保留Mobile LOD”，对应合图工具 `bKeepMobileLOD`。工具用 `DesktopMaxLOD + 1 == MobileMinLOD` 识别独立移动段，决定合并时是否延伸到移动末档。它只影响这条制作流程。

`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/ResourcesPackedToolSettings.h:51-52`
`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:2677-2680`
`UE5EA/Engine/Plugins/ResourcesPackedTool/Source/ResourcesPackedTool/Private/ResourcesPackedToolUtilities.cpp:829-894`

### 同一件 SM 在 PC 和 Mobile 上怎么碰

**当前 PhysX 构建中，两端共用同一套碰撞定义，按各自平台格式 Cook。**前提是最终加载同一件 SM，且没有工具另行改写物理输入。截图的 PC 0–2、Mobile 3–5 控制渲染。`Mobile Collision Lod Config` 显示 0 个元素，仅表示此处没有列出物理档位。填成 `[3]` 也不会让这个 PhysX 构建改用 LOD3。

`UE5EA/Engine/Intermediate/Build/Win64/x64/UnrealEditor/Development/Engine/Definitions.h:55`
`S1Game/Intermediate/Build/Win64/x64/S1Game/Development/Engine/Definitions.h:55`
`S1Game/Intermediate/Build/Android/a/S1Game/Development/Engine/Definitions.h:55`
`S1Game/Intermediate/Build/Linux/x64/S1GameServer/Development/Engine/Definitions.h:56`
`UE5EA/Engine/Source/Runtime/Core/Public/Misc/Build.h:687-691`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:1405-1431`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:1440-1470`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:1514-1525`

| 检查位置 | 双端共用的输入 | 实际效果 |
| --- | --- | --- |
| 简单碰撞 | SM 的 BodySetup.AggGeom | 盒、球、胶囊和凸包来自同一份定义。凸包可烘焙普通与镜像数据。渲染切档不更换简单形状。 |
| 复杂碰撞 | ComplexCollisionMesh 或当前 SM | 优先从外挂取一次，读取外挂自己的 LODForCollision。没有外挂时用自身的这个整数。通常只取允许碰撞的 Section，记录每面材质索引。bMeshCollideAll 开启时取来源网格 LOD0 的所有面。 |
| Collision Complexity | BodySetup 生效的 TraceFlag | Simple And Complex 分别响应。Use Simple As Complex 两类查询都用简单形状。Use Complex As Simple 两类查询都用三角面，已有凸包也不会创建简单形状。 |
| 组件与实例 | 取当前 SM 的 BodySetup | 组件变换、碰撞开关和通道响应仍影响结果。NoCollision 或不需要 Cook 碰撞数据的标记可能使物理数据在保存前被清空。另挂的碰撞组件独立处理。 |

`UE5EA/Engine/Source/Runtime/Engine/Classes/PhysicsEngine/BodySetup.h:165`
`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:1394-1397`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:346-349`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:406-415`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9674-9678`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9751-9758`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:9778-9795`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:1204-1220`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/PhysicsInterfacePhysX.cpp:923-941`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:1394-1415`

**渲染裁剪和物理取面分开进行。**Cook 时渲染序列化使用目标平台缓存，常规三角碰撞从主 RenderData 取面。选档时只把碰撞索引限制在来源网格可用档数内，没有拿平台 Min / Max 再限制一次。因此 Android 可以只保留 LOD3–5 的渲染缓冲，同时携带由 LOD1 烘焙出的独立物理网格。反过来，PC 也可以取材于 LOD3。物理数据不随镜头远近切换。

`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:7500`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:7813-7814`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:1048-1067`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/PhysDerivedData.cpp:120-138`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:524-526`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:646-651`

### Mobile Collision Lod Config 的设计用途

这是项目自研的碰撞 LOD 流送功能。SM 上的 `PcCollisionLodConfig` 和 `MobileCollisionLodConfig` 填写各端要用的**复杂碰撞来源 LOD 编号**。它们不指定凸包，也没有和渲染档位逐项绑定。编辑器仍会处理这两个数组，改值会更新 BodySetup、使旧物理数据失效并请求重建。

`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:2618-2643`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:5751-5758`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshPhysicsLod.cpp:307-319`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetupLod.cpp:43-48`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetupLod.cpp:112-119`

构建物理档位时，两端的编号合并去重、排序，去掉超过末档的值。BodySetup 记录的是合并表下标。例如 PC 填 `[0,2,3]`，Mobile 填 `[2,3]`，合并表为 `[0,2,3]`，BodySetup 的 Mobile 下标为 `[1,2]`。若一端没有有效条目，就补下标 0，表示合并表的第一项。两端都没有有效条目时，把合并表本身补成 `[0]`。这是配置换算规则，不能用它反推当前 PhysX 的碰撞来源。

`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshPhysicsLod.cpp:253-303`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetupLod.cpp:572-618`

专用 Cook 路径要求非 PhysX 构建、启用 `bUseStreamingCollisionLOD` 并开启 `p.UsePhyLodData`（默认 0，正常启用值 1）。Linux / LinuxArm64 在这里走常规 Cook。满足条件后，Android / iOS 按 Mobile 表筛选，其他目标按 PC 表筛选。该路径另有 `ComplexLodCollisionMesh`，受默认关闭的 `p.UseComplexLodCollisionMeshs` 控制。当前 PhysX 构建在编译时排除了这套分平台序列化和物理流送注册，单改 CVar 无法启用。

`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetup.cpp:150-154`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/BodySetupLod.cpp:662-689`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshPhysicsLod.cpp:13-17`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshPhysicsLod.cpp:56-69`

### 从 Android 物理数据反查碰撞档位

对第 03 节的 92 件样本，分别读取当前源文件中 StaticMesh 和 BodySetup 两个导出的属性。16 件 SM 有非空 Mobile 数组，其中 13 件还显式开启了流送。既有 Android 文件中 85 件各有 1 份 PhysX 三角网格，另 7 件没有发现这类网格。盒、球等可直接创建简单形状，因此没有三角网格不能推断没有碰撞。

| 同样为 0–2 / 3–5 的源资产 | SM 上的 Mobile 数组 | LOD For Collision | 渲染 Section 面数，依次 LOD0 至 5 | Android 物理数据 |
| --- | --- | --- | --- | --- |
| Common/Props/Factory/SM_FactoryWall02_04 | [2]，流送已勾选 | 1 | 652 / 364 / 44 / 44 / 28 / 12 | 1 份三角网格，364 面，吻合 LOD1。Use Complex As Simple。 |
| Common/Armament/SM_Screen_01_b | 未写入显式条目 | 3 | 946 / 728 / 440 / 324 / 192 / 138 | 1 份三角网格，324 面，吻合 LOD3。Use Complex As Simple。 |
| Rush/Props/SM_PoolBed_01 | [1]，流送已勾选 | 1 | 608 / 426 / 288 / 120 / 74 / 64 | 2 个凸包及其镜像，另有 1 份 426 面三角网格。Simple And Complex。 |

**工厂墙是能区分两种配置的样本。**源件 PC 数组为 [0,2]，Mobile 数组为 [2]，BodySetup 中的 Mobile 下标为 [1]，所指的源 LOD2 只有 44 面。旧 Android 文件实际保留了 364 面物理网格，符合常规 LODForCollision=1。拆件时若只留下移动三档，就要单独决定是否沿用这份阻挡几何，直接复制数字 1 会指向原 LOD4。

样本路径均相对 `Arts/Scene`。工厂墙源 .uasset 的 LODForCollision、流送开关及 Mobile 数组标签分别位于 0x7889、0x7B2F、0x7B48。Android .uexp 的 PhysX MESH 头起点为 0xA5。按 PhysX 3.4 的版本 14 格式核对网格数、顶点数、三角面数和索引范围。第 03 节说明了这批未完成 Cook 的时间和局限。面数吻合可佐证源码路径，不能证明顶点逐一相同。没有同批 PC 成品作二进制对照，截图未提供资产名。

`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/PropertyTag.cpp:512-525`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:349-359`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/PhysDerivedData.cpp:105-115`
`UE5EA/Engine/Source/Runtime/Engine/Private/PhysicsEngine/PhysDerivedData.cpp:150-154`
`UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/GeomUtils/src/GuSerialize.cpp:165`
`UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/GeomUtils/src/mesh/GuMeshData.h:66-74`
`UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/PhysXCooking/src/mesh/TriangleMeshBuilder.cpp:868-897`
`UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/PhysXCooking/src/convex/ConvexMeshBuilder.cpp:109`

## 03　打包后，哪部分真的留下来了？

检查已有 `Saved/Cooked/Android_ASTC/S1Game/Content/Arts/Scene` 下 451 个 `SM_*.uasset`。对照当前同路径源资产，92 个满足 6 档、Min 为 0 / 3、Max 为 2 / 5，均未命中当前表的整件 SM 映射。逐件核对 Cook 的 Section、缓冲区大小、数据资源表和材质导入。详见第 08 节的 92 件明细。

这些文件的日期为 2026-12-21。Cook 设置还标记 `CookInProgress=true`，对应日志最后一次进度仍有 54,603 包。以下是已有单件文件的观察结果，不能当成正式包、全量项目比例或净节省。没有重跑 PC / iOS / Android，也没有拿到截图资产的路径。

`S1Game/Saved/Cooked/Android_ASTC/S1Game/Metadata/CookedSettings.txt:1-5`
`S1Game/Saved/Logs/cook_verify_mobile.log:63648`

### 实例 A　SM_PoolBed_01

/Game/Arts/Scene/Rush/Props/SM_PoolBed_01 · 源资产与截图分档相同

```
源索引       LOD0   LOD1   LOD2    LOD3    LOD4    LOD5
Section 面数  608    426    288     120      74      64
外置字节        0      0      0    5283    3531    内联
载荷位置       空     空     空   .ubulk  .ubulk   .uexp
```

图 2　Section 仍能读出 608 个三角形，不表示 Android 还存着这 608 个三角形的渲染缓冲。外置字节包括序列化开销，不能和顶点、索引缓冲净大小直接相加。

**92 件的结果一致。**LOD0–2 的缓冲区序列化大小和对应外置数据大小都为零，LOD3、4 有外置数据，LOD5 内联。统计范围不涵盖碰撞、距离场、Nanite、TriCluster 或其他派生数据。

### 源码为什么会得到这个结果

Cook 将平台属性解析成目标值。普通 LOD 的序列化先写 Section 和最大偏差，再判断是否写缓冲。`r.StaticMesh.StripMinLodDataDuringCooking` 的代码初值是 0，BaseEngine.ini 配置为 True。即使只关掉这个变量，本分支在 Cook 时仍显式比较索引与 Min、Max。只看开关名容易漏掉上限。

`UE5EA/Engine/Source/Runtime/CoreUObject/Public/UObject/PerPlatformPropertiesImpl.inl:25-32`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:137-141`
`UE5EA/Engine/Config/BaseEngine.ini:3723-3724`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:567-575`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:1045-1073`

| 普通渲染 LOD | 区间外 | 区间内 |
| --- | --- | --- |
| 资产或平台不支持流送 | `IsLODCookedOut` 返回真，跳过缓冲体。 | 可视数据保留时走内联。 |
| 允许流送 | 进入可选数据分支。到最近边界的距离大于 `MaxNumOptionalLODs` 时丢弃载荷。默认 0，本次查到的分组没有改写该值。 | 按平台流送上限划分外置和内联，最少留一档内联。 |

`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:3880-3908`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:582-597`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:613-654`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:660-665`
`UE5EA/Engine/Source/Runtime/Engine/Public/StaticMeshResources.h:78`
`UE5EA/Engine/Config/BaseEngine.ini:2592-2606`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:1112-1139`

对称地推算，若 PC Cook 也选原件且取 0–2，在相同的可选档限制下，3–5 的普通几何应为空。这条是代码推断。项目的移动 TriCluster 还会按目标的 Min 选择源几何并参与缓存键，不能把普通 LOD 的统计外推到所有路径。

`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:467-470`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:477-490`

### 实例 B　还有一条通向 PC 材质的引用

`SM_NR_POI10C_02_Building_01` 的 LOD1、2 只用槽 4，移动三档只用槽 0–3。Android 文件的 `StaticMaterials[4]` 仍指向导入项 −5，外层包索引 −12 对应 `MI_NR_POI10C_02_Building_01_MergeLOD2`。该材质包也能在本地 Cook 目录找到。

原因在于 `UStaticMesh::Serialize` 单独写出材质数组，数组元素还会序列化 `MaterialInterface`。几何分支丢掉一档不会同步删除它的槽。组件又按索引取 `OverrideMaterials`，并已有针对 MergeLOD 槽不匹配的保护，直接压缩槽位会影响已有组件。

`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:7873-7877`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:4786-4800`
`UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:3239-3263`

**优先查这 53 件。**按每件 SM 的 PC 段材质包集合减去它的 Mobile 段集合，再做全样本去重，得到 77 个候选材质包，其中 66 个在本机 Cook 目录有文件。部分材质还可能供别的 SM、物理表面或组件覆盖使用。该差集只证明引用存在，尚不能算作可移除体积。

## 04　图二这张表在哪些环节生效？

本机 `S1Game/Config/AssetRedirector.ini` 保存的是项目插件生成的包路径规则。它可以替换一件 SM，也可以只替换 MI 和纹理。这里要与内容浏览器里移动资产产生的 `UObjectRedirector` 区分开。后者不能单独表达按平台选两个版本的意图。

### 构建时生成

注册的 PreBuild 步骤调用 `Cmdlet_AssetRedirect.py`，在 PLATFORM 为 none 且目标为 Android / IOS 时补成 mobile，同时传地区参数。命令行入口 `-run=AssetRedirect` 调用 `WriteRedirectorWithPlatformAndCountry`。本地 `BuildS1Android.bat` 直接执行增量 UAT，脚本本身未见相同的生成步骤。复测时要记录实际加载的表，不能靠目标平台名猜测。

`S1Game/Scripts/BuildScripts/Register/RegisterBats.json:2-12`
`S1Game/Scripts/BuildScripts/Register/Cmdlet_AssetRedirect.py:37-43`
`S1Game/Scripts/BuildScripts/Register/Cmdlet_AssetRedirect.py:55-58`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectCommandlet.cpp:41-69`
`S1Game/Scripts/BuildS1Android.bat:22-35`

以 Mobile、无区域覆盖为例，插件按目录遍历 `__Mobile__` 下的 `.uasset`，去掉目录前缀反推 OldName，再按平台和地区合成规则写回配置。PC 无地区时清表返回。这里没有核实原包一定存在、双方都是 SM 或材质槽兼容。因而把文件放进镜像目录，本身就可能改变包映射。

`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Public/MultiSiteLocaleRedirectorDefines.h:9-10`
`S1Game/Config/DefaultMultiSiteLocale.ini:2-5`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:451-493`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:608-640`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:569-578`

### Cook 与加载

运行模块在 Game、专服、Cook 等条件下启用。地区与同包策略可以关掉注册，或切到另一张表。插件只解析 `OldName`、`NewName`，用 `Type_Package` 加入 Core Redirects。正常的 Cooker 依赖图遍历会先重写依赖包名，再查找这个包，另有 Linker 导入修正。其他直接引用、强制收集或地区策略仍可能带入原包。

`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Private/MultiSiteLocaleRedirector.cpp:31-66`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Private/MultiSiteLocaleRedirector.cpp:149-181`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:333-378`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/Cooker/CookRequestCluster.cpp:1622-1633`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerLoad.cpp:2016-2018`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerLoad.cpp:2086-2111`

### 为什么仅在运行时换 INI 不可靠？

项目默认启用 Pak、关闭 IoStore。旧异步加载器在没有既有 Linker 时会查询包重定向。AsyncLoading2 的此处导入表改写在 `WITH_EDITOR` 内，两条加载路径不能互相代替。软引用的路径修正还有开关和“旧对象是否已在内存”的判断。因此要检查 Cook 后的硬引用、冷启动软加载和已加载场景三种情况。仅替换 INI 无法补回包中没有的数据。

`S1Game/Config/DefaultGame.ini:93-94`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/Serialization/AsyncLoading.cpp:6569-6581`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/Serialization/AsyncLoading2.cpp:5444-5459`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/SoftObjectPath.cpp:667-669`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/SoftObjectPath.cpp:818-829`

### 编辑器与离线烘焙

普通编辑器的预览平台能改变 `FPerPlatformInt` 的取值，却不保证已经加载的组件换成另一件 SM。插件预览工具会检查保存、切图、重写配置、注册规则并重开地图。本机 12 月 21 日的 Cook 日志记录重定向开启，12 月 30 日的编辑器日志记录未开启。这是两次历史启动的状态。

`UE5EA/Engine/Source/Runtime/CoreUObject/Public/UObject/PerPlatformProperties.h:148-162`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:47-57`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:403-433`
`S1Game/Saved/Logs/cook_verify_mobile.log:3145-3147`
`S1Game/Saved/Logs/S1Game.log:4016-4017`

移动 MMH 阴影烘焙有自己的预加载流程。它从 Mobile 目录另行收集无地区映射，检查冲突、注册并验证，再用组件约束和平台 Min / Max 选几何。若只给 Cook 增加 SM 白名单，MMH 继续扫全目录，两边就可能烘出不同模型。应把这两条入口一起改。

`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/MultiSiteLocaleRedirectorEditor.cpp:13-44`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/MMHEditorBuildUtils.cpp:79-119`
`UE5EA/Engine/Source/Editor/UnrealEd/Private/Lightmass/Lightmass.cpp:1716-1724`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:530-549`

## 05　已有的整件 SM 重定向，实际在换什么？

当前 5,634 条包规则中，按目标包保存的主对象类读到 2,995 个 Texture2D、1,638 个材质实例、686 个 StaticMesh、212 个 ObjectRedirector、98 个材质参数集合，以及各 1 个 TextureCube 和 NiagaraSystem。另有 3 行目标文件本机未找到。按 `SM_` 文件名前缀计数会混入重定向对象并漏掉占位网格。

**686 个目标 SM 中，500 个没有在本机找到同位置的原包。**目录反推可以生成这类规则，可能是仅供移动端直接使用的资源或工作区同步范围所致。剩余 186 对两侧均为 SM，含 9 对 PlaceHolding。以下数字是保存时标签的差异，不能说明关卡用到了每一对，也不代表这些差异都需要修。

`S1Game/Config/AssetRedirector.ini:2-3`
`S1Game/Config/AssetRedirector.ini:357-359`
`UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/SavePackage/SavePackageUtilities.cpp:2549-2560`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:6671-6679`

| 186 对中有差异的字段 | 数量 | 迁移时怎样看 |
| --- | --- | --- |
| Materials | 142 | 槽数不同要查组件覆盖，槽数相同仍需核对名称和顺序。 |
| MaxDrawDistance | 126 | 核实最终组件可见距离和远景消失点。 |
| CollisionComplexity | 27 | 比较简单与复杂查询、弹道及脚步表面。 |
| DefaultCollision | 19 | 比对通道和实例覆盖。不能仅看碰撞体数量。 |
| 原包已有 Mobile Min 覆盖 | 9 | 优先查双重维护。核实实际命中的包，再决定保留哪一套。 |

同一对可命中多项。详见第 08 节的 186 对明细。

### 门和灯给出了两种不同的后果

**SM_Door_10_01** 的原件通过二进制属性回读确认就是图一的 0–2 / 3–5。镜像目标却只有 LOD0，MaxDrawDistance 从 20,000 变成 0。若该引用命中整件重定向，继续修改原件 LOD3–5 对这条引用没有作用。两者都使用复杂碰撞作为简单碰撞，简单碰撞体数从 4 变为 0 不能据此判定无碰撞。

`S1Game/Config/AssetRedirector.ini:353`

**SM_Lamp_NR_20_1A_01_B** 的原件和目标都有 6 级，原件 Min 为 0 / Mobile 3，目标 Min 为 0。槽数从 2 变 3，复杂度从 `UseSimpleAndComplex` 变成 `UseComplexAsSimple`。换包既没有自动把 6 档变成 3 档，也无法保证碰撞等价。目标的实际最高索引还要读 Max，单看 LOD 数不能断定 6 档全进包。

`S1Game/Config/AssetRedirector.ini:2280`

## 06　如何让拆分真的更清晰

**建议让美术在源 SM 上看到一条明确的配对关系，构建自动生成规则。**只负责减面的资源留在原 SM。对本来就要独立制作的一对一物件，关卡继续引用逻辑原路径，移动版单独建资产。两端各自从 LOD0 起算。以下是设计建议，当前工程尚未按此改造。

| 比较项 | 现有单 SM 分档 | 按目录自动换包 | 推荐的一对一显式配对 |
| --- | --- | --- | --- |
| 美术修改一端 | 同一文件，重导需保另一端索引和阈值 | 独立重导，目录位置决定规则 | 独立重导，编辑器能看到源、目标和最终命中 |
| 共享内容 | 共用槽、Socket、碰撞与大部分资产属性 | 目标提供整套属性，可能悄悄改变 | 记录共享约束，差异需有映射或阻断 |
| 几何和依赖 | 按区间裁普通几何，仍可能带 PC 材质 | 能分离依赖，也可能两包都被引用 | 验证 Cook 引用和最终包，保留明确的共享依赖 |
| 主要风险 | 分档漂移、同档重用、签出冲突 | 同名误替换、地区开关、预览不同步 | 需建设配对检查、预览和迁移工具 |

### 实施前先约定四件事

1. **谁维护对应关系。**建议用仅编辑器读取的配对表，记录原包、目标包、平台、用途与碰撞策略。优先保持包内对象名一致。禁止自环、链式重定向、一个源对应多个有效目标和未解析的 ObjectRedirector。避免给原 SM 新增会把目标强制带进 PC 的硬引用。
2. **如何兼容现有表。**新 SM 规则按显式清单生成，原有纹理和 MI 规则继续使用。既有 SM 规则先只报告冲突，逐项确认后再收窄目录扫描。平台几何选择独立于地区内容开关，明确同一包既有平台版又有地区版时的优先次序。Cook、预览和 MMH 应共用最终解析逻辑。
3. **物件替换后保持什么。**对比原点、朝向、尺度、Bounds、Socket、光照 UV、材质槽名和索引、组件覆盖、绘制距离。旧 LOD3→新 LOD0 时重新换算强制 LOD、组件 Min 与屏幕阈值。MMH 将 `ForcedLodModel` 减 1 后参与选级，不能原样搬数字。检查实例化组件、植被、HLOD 和已有合图输入。
   `UE5EA/Engine/Source/Editor/UnrealEd/Private/Lightmass/Lightmass.cpp:1716`
   `UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp:3244-3254`
4. **碰撞以谁为准。**需要一致的复杂碰撞优先复用经确认的外挂源，或复制经核准的简化碰撞。核对通道、碰撞复杂度、物理材质、面索引、导航及专服命中。门原有 LOD0 与新件 LOD0 即使同名也可能是不同几何。目标缺失时，迁移期仅允许显式回退到仍有移动段的原件。已拆掉移动段的资产应在构建时报告错误。

### 用三组对照把收益分开

先选 `SM_PoolBed_01` 作为单槽对照，选上文 NeoRing 建筑验证材质残留，再选门和灯验证已有双重配置。另放一套多对一墙体检查重复实例。先核对关卡确实引用了这些资产，缺失的用独立测试关卡显式放置。

- **A 现状**　不改源资产，记录每件实际选中的包、各 LOD 几何、材质导入与物理结果。
- **B 保留单 SM**　仅在实验分支处理无用的 PC 材质依赖，保留槽索引并排除组件覆盖、物理材质和其他用途，验证能否单独解决包体问题。
- **C 仅拆独立制作项**　选相同移动几何和材质，独立目标从 0 开始，显式替换。与 B 比较新增收益，避免把材质优化重复归因给拆包。

同一修订、地图、地区与压缩选项下分别做干净的 Windows、Android Cook，检查最终容器、依赖闭包与启动日志。补做 iOS 和专服适用路径。比较去重后的压缩字节、冷加载、常驻内存、跨端重导次数与签出冲突。覆盖硬引用、软路径、重开地图、预览、烘焙、弹道和远近切换。试点通过前保留旧移动段和可回滚的映射快照，避免长期维护两套移动模型。

如果 B 和 C 的包体相近，是否拆分就由独立制作和重导成本决定。只有明确降低制作成本、并且显示与物理验收通过的类别才扩大迁移。

## 07　复核方法与资料边界

下列检查均为只读。报告中的规则数来自本地配置快照，资产字段来自本地文件保存值。没有打开编辑器改动内容，没有重跑 Cook、烘焙或真机测试。

### 怎样从源文件和旧 Cook 产物复算？

1. 从 `AssetRedirector.ini` 按行取 OldName 和 NewName。把 /Game/ 换成 S1Game/Content/ 并补 .uasset。读取包内 AssetRegistry 主对象类和标签，按包字节序处理字符串，并校验标签末尾等于依赖数据偏移。MinLOD 可读保存标签。MaxLOD 另经名称表定位 `PerPlatformInt` 属性，实读 Default 和 Mobile 两个数字。
   `UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/SavePackage/SavePackageUtilities.cpp:2549-2560`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:6674-6679`
   `UE5EA/Engine/Source/Runtime/CoreUObject/Public/UObject/PerPlatformPropertiesImpl.inl:25-42`
2. 筛选同路径源件是 6 档且四个数字匹配图一的样本。按本批 Cook 格式定位 .uexp 的 LOD 数组，校验六档连续记录、Section 个数和标志、内联标志。每条 Section 有材质索引、三角数等字段。该批非内联记录末尾包含三项缓冲大小。不要拿 Section 三角数推算入包几何。
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:349-388`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:1045-1073`
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:1168-1171`
   `UE5EA/Engine/Source/Runtime/Engine/Public/StaticMeshResources.h:592-597`
3. 通过 BulkData 资源索引联查 .uasset 的 `FObjectDataResource`。检查 SerialSize 和 RawSize，并按偏移核对 .ubulk 位置流头。内联档直接核对 .uexp 的位置流。以泳池躺椅为例，LOD 数位于 .uexp 字节偏移 15459，首档从 15463 起。LOD3 / 4 的外置资源索引为 4 / 5，偏移为 0 / 5283。
   `UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerLoad.cpp:7394-7400`
   `UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/ObjectResource.cpp:390-407`
   `UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerSave.cpp:793-800`
4. 按这批文件的 `StaticMaterials` 数量和各槽的 36 字节布局交叉核对，解析导入索引与 OuterIndex，保留包编号后缀。分别取 LOD0–2、LOD3–5 的 Section.MaterialIndex 所指材质包集合，先对单件求差，再全局去重。不能把旧 Cook 与当前源文件的匹配当作同一 CL 的证明，换版本需重新确认序列化格式。
   `UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:4786-4800`
   `UE5EA/Engine/Source/Runtime/Engine/Private/SkinnedAssetCommon.cpp:243-251`
   `UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/ObjectResource.cpp:349-368`

### 网络资料勘误

[Epic 的静态网格平台 LOD 说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-per-platform-lods)可用于理解 Minimum LOD，不能直接解释本分支的 Maximum LOD 和双端区间。[Epic 的 Core Redirects 说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/core-redirects-in-unreal-engine)中，标准配置读取支持 MatchSubstring。该插件自己解析两项名称，没把写出的 `MatchSubstring=true` 转成匹配标志。此处按包名理解，不应推断可以靠一条目录前缀规则替换所有资产。

[UE 5.4 CVar 索引](https://indxzero.github.io/ue544cvarwiki/articles/r.staticmesh.stripminloddataduringcooking/index.html)记录的代码初始值 0 与本地声明一致。项目实际配置、显式的索引比较和可选流送分支见第 03 节。外部资料只用于对照通用行为。

`UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMesh.h:999-1004`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirectorEditor/Private/AssetRedirectEditor.cpp:574`
`S1Game/Plugins/MultiSiteLocaleRedirector/Source/MultiSiteLocaleRedirector/Private/MultiSiteLocaleRedirector.cpp:171-181`
`UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp:137-141`
`UE5EA/Engine/Config/BaseEngine.ini:3724`

排查时同时记录 `r.MeshStreaming`、`r.StaticMesh.StripMinLodDataDuringCooking`、LODGroup、NeverStream、Min / Max、当前生效的重定向表及 `NeedEffecRedirector`。现场证据优先看加载后的对象路径、导入表和载荷大小。

## 08　逐件复查

可按资产名搜索。第二张表只列出两端包均能核实的配对，原包缺失的规则不作为迁移依据。

### Android Cook 样本 · 92 件

网格路径相对 /Game/Arts/Scene/，材质路径相对 /Game/。偏移为 .uexp 首档起点，单位字节。LOD0–2 的外置载荷均为 0，LOD5 均内联。槽列显示仅由 PC 段使用的索引。

| 序号 | 网格 | 偏移 | LOD3 B | LOD4 B | 槽 | 该 SM 仅 PC 段使用的材质包 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Common/Armament/SM_MetalWall_01_E | 10369 | 14811 | 9043 | 0 | Arts/Scene/Common/Armament/MatInst/MI_MetalWall_02 · 本机有文件 1 / 1 |
| 2 | Common/Armament/SM_Screen_01 | 11946 | 25795 | 17171 | 0 | Arts/Scene/Common/Armament/MatInst/MI_Screen_01 · 本机有文件 1 / 1 |
| 3 | Common/Armament/SM_Screen_01_b | 9944 | 16187 | 11147 | — | — |
| 4 | Common/Armament/SM_Switch_02 | 13729 | 32011 | 26395 | 0 | Arts/Scene/Common/Armament/MatInst/MI_Switch_02 · 本机有文件 1 / 1 |
| 5 | Common/Building/32/1A/SM_Building_32_1A_10 | 56135 | 64311 | 17987 | 0,1,2,5 | Arts/Scene/Common/Building/32/1A/MatInst/MI_Building_32_1A_10_MergeLOD2 · Arts/Scene/Common/Building/32/MatInst/MI_Building_32_1A_03_02 · Arts/Scene/Common/Building/32/MatInst/MI_Building_32_1A_a_03 · Arts/Scene/Common/Building/32/MatInst/MI_Building_32_1A_d_05 · 本机有文件 3 / 4 |
| 6 | Common/Cover/Stone/SM_Field_Cliff_S_A_01 | 32129 | 56471 | 30443 | — | — |
| 7 | Common/Cover/Stone/SM_Field_Cliff_S_D_01 | 25725 | 46007 | 24479 | — | — |
| 8 | Common/Cover/Stone/SM_Field_Rock_Gravel_A_01 | 302 | 18719 | 10859 | — | — |
| 9 | Common/Cover/Stone/SM_Field_Rock_Gravel_C_01 | 301 | 21191 | 12491 | — | — |
| 10 | Common/Cover/Stone/SM_Field_Rock_Gravel_D_01 | 301 | 36851 | 18611 | — | — |
| 11 | Common/Ground/base/MP_01/Ground/SM_MP_01_BaseGround_05 | 33061 | 361319 | 169579 | 2 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_BaseGround_05_MergeLOD2 · 本机有文件 1 / 1 |
| 12 | Common/Ground/base/MP_01/Ground/SM_MP_01_BaseGround_06_03 | 21041 | 156503 | 71639 | 2 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_BaseGround_06_03_MergeLOD2 · 本机有文件 1 / 1 |
| 13 | Common/Ground/base/MP_01/Ground/SM_MP_01_BaseGround_08 | 2801 | 22223 | 12983 | — | — |
| 14 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_03_01 | 33857 | 379931 | 218007 | 3 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_03_01_MergeLOD2 · 本机有文件 1 / 1 |
| 15 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_03_02 | 6045 | 49727 | 30959 | 3 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_03_02_MergeLOD2 · 本机有文件 1 / 1 |
| 16 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_03_03 | 28601 | 128583 | 69075 | 4 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_03_03_MergeLOD2 · 本机有文件 1 / 1 |
| 17 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_04_01 | 20303 | 58951 | 35487 | 3 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_04_01_MergeLOD2 · 本机有文件 1 / 1 |
| 18 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_05 | 51749 | 131951 | 67019 | 8 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_05_MergeLOD2 · 本机有文件 1 / 1 |
| 19 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_06_01 | 25739 | 32371 | 10299 | — | — |
| 20 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_07 | 7185 | 23843 | 8303 | 5 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_07_MergeLOD2 · 本机有文件 1 / 1 |
| 21 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_07_01 | 18075 | 185687 | 93887 | 2 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_07_01_MergeLOD2 · 本机有文件 1 / 1 |
| 22 | Common/Ground/base/MP_01/Ground/SM_MP_01_Ground_07_02 | 50469 | 171299 | 97563 | 6 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_Ground_07_02_MergeLOD2 · 本机有文件 1 / 1 |
| 23 | Common/Ground/base/MP_01/Ground/SM_MP_01_Putprops_10 | 20144 | 19955 | 9647 | — | — |
| 24 | Common/Ground/base/MP_01/Ground/SM_MP_01_StepsDisc_01 | 16799 | 169819 | 92487 | 3 | Arts/Scene/Common/Ground/base/MP_01/Ground/MatInst/MI_MP_01_StepsDisc_01_MergeLOD2 · 本机有文件 1 / 1 |
| 25 | Common/Ground/base/MP_01/Putprops/SM_MP_01_fence_02 | 16513 | 71819 | 26459 | — | — |
| 26 | Common/Ground/base/MP_01/Putprops/SM_MP_01_Hemming_02 | 18995 | 237971 | 135595 | — | — |
| 27 | Common/Ground/base/MP_01/Putprops/SM_MP_01_Putprops_02 | 30650 | 401699 | 182303 | 3 | Arts/Scene/Common/Ground/base/MP_01/Putprops/MatInst/MI_MP_01_Putprops_02_MergeLOD2 · 本机有文件 1 / 1 |
| 28 | Common/Ground/base/MP_01/Putprops/SM_MP_01_road_01 | 30761 | 133919 | 64411 | 2 | Arts/Scene/Common/Ground/base/MP_01/Putprops/MatInst/MI_MP_01_road_01_MergeLOD2 · 本机有文件 1 / 1 |
| 29 | Common/Ground/base/MP_01/Putprops/SM_MP_01_road_04 | 17649 | 82567 | 45979 | 2 | Arts/Scene/Common/Ground/base/MP_01/Putprops/MatInst/MI_MP_01_road_04_MergeLOD2 · 本机有文件 1 / 1 |
| 30 | Common/Ground/base/POI_1_A/Block03/SM_construction_fence_01_02 | 18896 | 163499 | 55259 | — | — |
| 31 | Common/Ground/base/POI_1_A/Block03/SM_construction_fence_01_03 | 11660 | 96107 | 32939 | — | — |
| 32 | Common/Ground/base/POI_1_A/Block03/SM_ParkSquare05_6 | 20604 | 201083 | 88619 | — | — |
| 33 | Common/Ground/base/POI_1_A/Block03/SM_ParkSquare05_7 | 25154 | 115739 | 67695 | 2 | Arts/Scene/Common/Ground/base/POI_1_A/Block03/MatInst/MI_ParkSquare05_7_MergeLOD2 · 本机有文件 1 / 1 |
| 34 | Common/Ground/base/POI_1_A/Block03/SM_POI01_BaseGround_01_Parterre_04 | 2787 | 32503 | 6067 | — | — |
| 35 | Common/Ground/base/POI_1_A/Block03/Stair/SM_POI01_BaseGround_01_Stair | 7302 | 65559 | 32555 | 2 | Arts/Scene/Common/Ground/base/POI_1_A/Block03/Stair/MatInst/MI_POI01_BaseGround_01_Stair_MergeLOD2 · 本机有文件 1 / 1 |
| 36 | Common/Ground/base/POI_1_A/Block03/Stair/SM_POI01_BaseGround_01_Stair02 | 7396 | 56363 | 26167 | 2 | Arts/Scene/Common/Ground/base/POI_1_A/Block03/Stair/MatInst/MI_POI01_BaseGround_01_Stair02_MergeLOD2 · 本机有文件 1 / 1 |
| 37 | Common/Ground/base/POI_1_A/Block03/Stair/SM_POI01_BaseGround_01_Stair03 | 7302 | 56567 | 30047 | 2 | Arts/Scene/Common/Ground/base/POI_1_A/Block03/Stair/MatInst/MI_POI01_BaseGround_01_Stair03_MergeLOD2 · 本机有文件 1 / 1 |
| 38 | Common/Ground/base/POI_1_A/Block04/SM_POI01_BaseGround_06_01 | 17931 | 108943 | 38503 | 2 | Arts/Scene/Common/Ground/base/POI_1_A/Block04/MatInst/MI_POI01_BaseGround_06_01_MergeLOD2 · 本机有文件 1 / 1 |
| 39 | Common/Ground/base/POI_1_A/Block04/SM_POI01_BaseGround_06_03 | 18046 | 151767 | 77023 | 2 | Arts/Scene/Common/Ground/base/POI_1_A/Block04/MatInst/MI_POI01_BaseGround_06_03_MergeLOD2 · 本机有文件 1 / 1 |
| 40 | Common/Ground/base/POI_1_A/Block05/SM_POI01_Block5_Ground_01_03 | 32593 | 83371 | 34951 | 4 | Arts/Scene/Common/Ground/base/POI_1_A/Block05/MatInst/MI_POI01_Block5_Ground_01_03_MergeLOD2 · 本机有文件 1 / 1 |
| 41 | Common/Ground/base/POI_10_A/Lab_Roof/SM_Lab_Roof_01_09_B | 60501 | 140463 | 35131 | 2 | Arts/Scene/Common/Ground/base/POI_10_A/Lab_Roof/MatInst/MI_Lab_Roof_01_09_B_MergeLOD2 · 本机有文件 1 / 1 |
| 42 | Common/Plant/Ivy/SM_Ivy_SignBoard_02 | 1919 | 142619 | 73651 | — | — |
| 43 | Common/Props/Factory/SM_FactoryBillboard01_01 | 8112 | 77703 | 53519 | 0,3 | Arts/Scene/Common/Props/Factory/MatInst/MI_FactoryBillboard01_01_MergeLOD2 · Arts/Scene/Common/Props/Factory/MatInst/MI_FactorySteel01 · 本机有文件 1 / 2 |
| 44 | Common/Props/Factory/SM_FactoryFence02_02 | 5271 | 56483 | 30499 | 0,1,3 | Arts/Scene/Common/Props/Factory/MatInst/MI_Building06_Door_02_01 · Arts/Scene/Common/Props/Factory/MatInst/MI_Building06_Door_02_02 · Arts/Scene/Common/Props/Factory/MatInst/MI_FactoryFence02_02_MergeLOD2 · 本机有文件 3 / 3 |
| 45 | Common/Props/Factory/SM_FactoryWall02_04 | 11457 | 3203 | 2307 | 0 | Arts/Scene/Common/Props/Factory/MatInst/MI_FactoryWall_02_a_02 · 本机有文件 1 / 1 |
| 46 | Common/Props/FlowerBed/SM_Parterre01 | 3586 | 13939 | 7675 | 0,1,3 | Arts/Scene/Common/Ground/base/POI_1_A/MatInst/Grass/MI_Terrain_Cement_Floor_2 · Arts/Scene/Common/Props/FlowerBed/MatInst/MI_Parterre01_MergeLOD2 · Arts/Scene/Common/Props/FlowerBed/MatInst/MI_WashingMachine_01 · 本机有文件 2 / 3 |
| 47 | Common/Props/Putprops/SM_POI01_BaseGround_01_Parterre_01 | 8138 | 23331 | 10227 | 0,1,3 | Arts/Scene/Common/Ground/base/POI_1_A/MatInst/Grass/MI_Terrain_Cement_Floor_2 · Arts/Scene/Common/Props/Putprops/MatInst/MI_POI01_BaseGround_01_Parterre · Arts/Scene/Common/Props/Putprops/MatInst/MI_POI01_BaseGround_01_Parterre_01_MergeLOD2 · 本机有文件 1 / 3 |
| 48 | Common/Props/Putprops/SM_POI01_BaseGround_01_Parterre_04 | 2735 | 12579 | 7527 | 0,1,3 | Arts/Scene/Common/Ground/base/POI_1_A/MatInst/Grass/MI_Terrain_Cement_Floor_2 · Arts/Scene/Common/Props/Putprops/MatInst/MI_POI01_BaseGround_01_Parterre · Arts/Scene/Common/Props/Putprops/MatInst/MI_POI01_BaseGround_01_Parterre_04_MergeLOD2 · 本机有文件 1 / 3 |
| 49 | Common/Props/Putprops/SM_Switch_01 | 22672 | 43819 | 22551 | — | — |
| 50 | Common/Props/Room/BedRoom/SM_FloorMat_01 | 6527 | 8955 | 5699 | — | — |
| 51 | Common/Props/Room/BedRoom/SM_RoomSofa_06 | 18235 | 27843 | 14723 | 0 | Arts/Scene/Common/Props/Room/BedRoom/MatInst/MI_RoomSofa_06 · 本机有文件 1 / 1 |
| 52 | Common/Props/Room/Lamp/SM_FactoryLamp_01 | 8668 | 40667 | 24907 | 0,1 | Arts/Scene/Common/Building/MatInst/MI_LightLamp1 · Arts/Scene/Common/Props/Room/Lamp/MatInst/MI_FactoryLamp_01 · 本机有文件 0 / 2 |
| 53 | Functional/GameplaySetup/Portal04/SM_Portal04_f1 | 4913 | 1687 | 2519 | — | — |
| 54 | Hall/OculusTower/SM_OculusTower_09_06 | 39219 | 350067 | 162931 | — | — |
| 55 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Inwall_01 | 66188 | 371679 | 159439 | — | — |
| 56 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Roof_01 | 51468 | 325851 | 261423 | 0,9 | Arts/Scene/MP_Map/MP_Map_02/Building/MatInst/MI_MP_02_building_01_Roof_01_MergeLOD2 · Arts/Scene/MP_Map/MP_Map_02/MatInst/MI_MP_02_Building_Wall_10A · 本机有文件 2 / 2 |
| 57 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Roof_02 | 120004 | 851487 | 616327 | 0,1,10 | Arts/Scene/MP_Map/MP_Map_02/Building/MatInst/MI_MP_02_building_01_Roof_02_MergeLOD2 · Arts/Scene/MP_Map/MP_Map_02/MatInst/MI_MP_02_Building_Wall_10A · Arts/Scene/MP_Map/MP_Map_02/MatInst/MI_MP_02_Building_Wall_11 · 本机有文件 3 / 3 |
| 58 | MP_Map/MP_Map_02/Building/SM_MP_02_building_01_Window_01 | 20022 | 99847 | 58471 | — | — |
| 59 | MP_Map/MP_Map_02/Mesh/SM_Building_NR_Internal_13_1B_pillar_02 | 2660 | 7739 | 4691 | — | — |
| 60 | MP_Map/MP_Map_02/Mesh/SM_Building_NR_Internal_13_1B_pillar_03 | 477 | 8963 | 5291 | — | — |
| 61 | MP_Map/MP_Map_02/Mesh/SM_MP_02_Prop_01 | 14177 | 73191 | 52471 | — | — |
| 62 | MP_Map/MP_Map_02/Mesh/SM_MP_02_Steps_01 | 201086 | 2160043 | 1183639 | 5 | Arts/Scene/MP_Map/MP_Map_02/Mesh/MatInst/MI_MP_02_Steps_01_MergeLOD2 · 本机有文件 1 / 1 |
| 63 | MP_Map/MP_Map_02/Mesh/SM_MP_02_Steps_02 | 154379 | 150695 | 83591 | 6 | Arts/Scene/MP_Map/MP_Map_02/Mesh/MatInst/MI_MP_02_Steps_02_MergeLOD2 · 本机有文件 1 / 1 |
| 64 | MP_Map/MP_Map_02/Mesh/SM_MP_02_wall_01 | 35604 | 354667 | 126239 | 6 | Arts/Scene/MP_Map/MP_Map_02/Mesh/MatInst/MI_MP_02_wall_01_MergeLOD2 · 本机有文件 1 / 1 |
| 65 | MP_Map/MP_Map_02/Mesh/SM_MP_02_wall_03 | 50196 | 657079 | 370099 | 12 | Arts/Scene/MP_Map/MP_Map_02/Mesh/MatInst/MI_MP_02_wall_03_MergeLOD2 · 本机有文件 1 / 1 |
| 66 | NeoRing/Building/Window/New/SM_Building_NR_05_Window_680X180 | 35194 | 77323 | 33723 | 0 | Arts/Scene/NeoRing/Building/Door/MatInst/MI_NR_Door_01 · 本机有文件 0 / 1 |
| 67 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_02_Building_01 | 74817 | 163415 | 82455 | 4 | Arts/Scene/NeoRing/Ground/POI_10_C/MatInst/MI_NR_POI10C_02_Building_01_MergeLOD2 · 本机有文件 1 / 1 |
| 68 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_Assets_02 | 43215 | 269575 | 91007 | 4,8 | Arts/Scene/NeoRing/Ground/POI_10_C/MatInst/MI_NR_POI10C_Assets_02_MergeLOD · Arts/Scene/NeoRing/Props/Cover/MatInst/MI_AirConditioner_01_02 · 本机有文件 1 / 2 |
| 69 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_GroundMerge_04 | 36271 | 570411 | 93851 | 10 | Arts/Scene/NeoRing/Ground/POI_10_C/MatInst/MI_NR_POI10C_GroundMerge_04_MergeLOD2 · 本机有文件 1 / 1 |
| 70 | NeoRing/Ground/POI_10_C/SM_NR_POI10C_Pillar_01 | 29374 | 46587 | 27443 | — | — |
| 71 | NeoRing/Ground/POI_10_C/SM_NR_POl10C_BStairs_12A | 6996 | 108331 | 75643 | — | — |
| 72 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Building_01_05a | 5623 | 80099 | 69123 | 3 | Arts/Scene/NeoRing/Ground/POI_12_C/Building/MatInst/MI_NR_POI12C_Building_01_05a_MergeLOD2 · 本机有文件 1 / 1 |
| 73 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Building_01a | 90422 | 283299 | 136135 | 8 | Arts/Scene/NeoRing/Ground/POI_12_C/Building/MatInst/MI_NR_POI12C_Building_01a_MergeLOD2 · 本机有文件 1 / 1 |
| 74 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Building_01e | 49196 | 67559 | 45587 | 6 | Arts/Scene/NeoRing/Ground/POI_12_C/Building/MatInst/MI_NR_POI12C_Building_01e_MergeLOD2 · 本机有文件 1 / 1 |
| 75 | NeoRing/Ground/POI_12_C/Building/SM_NR_POI12C_Stair_02 | 55124 | 417963 | 225731 | 5 | Arts/Scene/NeoRing/Ground/POI_12_C/Building/MatInst/MI_NR_POI12C_Stair_02_MergeLOD2 · 本机有文件 1 / 1 |
| 76 | NeoRing/Ground/POI_12_C/MergeGround/SM_NR_POI12C_Ground05_Wall_a | 67171 | 210647 | 143351 | 2 | Arts/Scene/NeoRing/Ground/POI_12_C/MergeGround/MatInst/MI_NR_POI12C_Ground05_Wall_a_MergeLOD2 · 本机有文件 1 / 1 |
| 77 | NeoRing/Ground/POI_12_C/Prop/SM_NR_POI12C_Building_01_01_E | 11181 | 20227 | 9991 | 0,1,2,3,4,5 | Arts/Scene/NeoRing/Ground/POI_12_C/Building/MatInst/MI_NR_POI12C_Building_01_03 · Arts/Scene/NeoRing/Ground/POI_12_C/Building/MatInst/MI_NR_POI12C_Building_01_13b · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_Prop_01_08 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_Prop_05 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_Prop_06 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_Prop_Console_06 · 本机有文件 5 / 6 |
| 78 | NeoRing/Ground/POI_12_C/Prop/SM_NR_POI12C_Building_01_01_G | 443178 | 128291 | 56871 | 0,1,2,3,4,5,6,7 | Arts/Scene/NeoRing/Building/NR_05/Matinst/Indoor/AA/MI_Building_NR_05_1A_Indoor_A_26_01 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_ContainerTank_01_01 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_ContainerTank_01_02 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_Prop_01_01 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_Prop_01_08 · Arts/Scene/NeoRing/Ground/POI_12_C/Prop/MatInst/MI_NR_POI12C_Prop_03 · Arts/Scene/NeoRing/Props/Cover/MatInst/MI_EnvController_07 · Arts/Scene/NeoRing/Props/Cover/MatInst/MI_ScienceContainer_01 · 本机有文件 6 / 8 |
| 79 | NeoRing/Ground/POI_12_C/Prop/SM_POI12C_FactroyC_Cable_01 | 223081 | 357899 | 108959 | — | — |
| 80 | NeoRing/Ground/POI_12_C/Prop/SM_POI12C_FactroyC_Cable_02 | 125605 | 212231 | 29111 | — | — |
| 81 | NeoRing/Ground/POI_12_C/SM_NR_POI12C_Ground05_01_01 | 23164 | 56319 | 56319 | — | — |
| 82 | NeoRing/Ground/POI_12_C/SM_NR_POI12C_Road_01 | 7295 | 64175 | 29087 | 4 | Arts/Scene/NeoRing/Ground/POI_12_C/MatInst/MI_NR_POI12C_Road_01_MergeLOD2 · 本机有文件 1 / 1 |
| 83 | NeoRing/Ground/POI_12_C/SM_NR_POI12C_Road_02_01 | 28609 | 390851 | 306003 | 4 | Arts/Scene/NeoRing/Ground/POI_12_C/MatInst/MI_NR_POI12C_Road_02_01_MergeLOD2 · 本机有文件 1 / 1 |
| 84 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_01 | 29393 | 20979 | 13379 | — | — |
| 85 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_02 | 28609 | 21579 | 14299 | — | — |
| 86 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_03 | 27973 | 20899 | 12899 | — | — |
| 87 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_04 | 28645 | 21819 | 13579 | — | — |
| 88 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_05 | 28421 | 21659 | 13819 | — | — |
| 89 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_06 | 29169 | 21059 | 12899 | — | — |
| 90 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_07 | 27973 | 20899 | 12899 | — | — |
| 91 | Rush/Ground/Map_01/POI_01_A/SM_RUSH01_Boss_Inside_08 | 28609 | 20259 | 12419 | — | — |
| 92 | Rush/Props/SM_PoolBed_01 | 15463 | 5283 | 3531 | — | — |

### AssetRedirector.ini · 186 对 SM

原件路径省略 /Game/Arts/Scene/，镜像目标在 /Game/__Mobile__/Arts/Scene/。单值表示两边相同，箭头从原件指向目标。★ 表示原件设有 Mobile Min。碰撞复杂度省略 CTF_ 前缀。

| INI 行 | 原件 | LOD 数 | MinLOD | 槽数 | 碰撞复杂度 | 预设 | 绘制距离 | 简单碰撞体 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 330 | Common/Building/22/SM_Building_22_1A_Wall_01 | 4 → 3 | 0 | 8 → 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 353 ★ | Common/Building/Door/SM_Door_10_01 | 6 → 1 | 0, Mobile=3 → 0 | 1 | UseComplexAsSimple | BlockAll | 20000 → 0 | 4 → 0 |
| 1965 | Common/Building/02/1A/SM_Building_02_1A_01 | 4 → 3 | 0 | 8 → 7 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 1970 | Common/Building/02/2A/SM_Building_02_2A_01 | 4 → 3 | 0 | 8 → 9 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 1976 | Common/Building/21/1A/SM_Building_21_1A_Wall_01 | 4 → 3 | 0 | 8 | UseComplexAsSimple | BlockAll | 100000 → 0 | 1 → 0 |
| 1977 | Common/Building/12/1B/SM_Building_12_1B_Wall_01 | 4 → 3 | 0 | 3 → 2 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 1978 | Common/Building/21/1A/SM_Building_21_1A_Windmill_01 | 4 → 3 | 0 | 1 → 3 | UseComplexAsSimple | BlockAll | 40000 → 0 | 0 |
| 1981 | Common/Building/21/1A/SM_Building_21_1A_Windmill_02 | 4 → 3 | 0 | 1 | UseComplexAsSimple | BlockAll | 40000 → 0 | 0 |
| 1998 | Common/Building/32/1A/SM_Building_32_1A_Wall_01 | 4 → 3 | 0 | 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 1999 | Common/Building/32/1A/SM_Building_32_1A_Wall_02 | 4 → 3 | 0 | 9 → 6 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 100000 → 0 | 0 |
| 2000 | Common/Building/32/1A/SM_Building_32_1A_Wall_03 | 4 → 3 | 0 | 4 → 5 | UseComplexAsSimple | NoCollision → BlockAll | 40000 → 0 | 0 |
| 2001 | Common/Building/32/1A/SM_Building_32_1A_Wall_04 | 4 → 3 | 0 | 1 → 5 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2005 | Common/Building/12/1A/SM_Building_12_1A_Wall_01 | 4 → 3 | 0 | 5 → 4 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2058 | Common/Building/15/1A/SM_Building_15_1A_Wall_01 | 4 → 3 | 0 | 5 → 7 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2061 | Common/Building/42/2A/SM_Building_42_2A | 4 → 3 | 0 | 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2080 | Common/Building/42/2B/SM_Building_42_2B | 4 → 3 | 0 | 7 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2087 | Common/Building/42/2B/SM_Building_42_2B_A | 1 → 3 | 0 | 1 | UseSimpleAndComplex | NoCollision → BlockAll | 80000 → 0 | 0 |
| 2126 | NeoRing/Props/Floor/MatInst/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 2127 | NeoRing/Props/Floor/Textures/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 2178 | Common/Building/23/1B/SM_Building_23B_01 | 4 → 3 | 0 | 12 → 8 | UseComplexAsSimple | BlockAll | 0 | 0 |
| 2179 | Common/Building/23/1B/SM_Building_23B_01_decal | 4 | 0 | 1 | UseComplexAsSimple → UseSimpleAndComplex | BlockAll | 100000 → 0 | 0 → 1 |
| 2180 | Common/Building/23/1B/SM_Building_23B_02 | 4 → 3 | 0 | 11 → 9 | UseComplexAsSimple | BlockAll | 0 | 0 |
| 2181 | Common/Building/23/1B/SM_Building_23B_03 | 4 → 3 | 0 | 13 → 8 | UseComplexAsSimple | BlockAll | 0 | 0 |
| 2182 | Common/Building/23/1B/SM_Building_23B_04 | 4 → 3 | 0 | 13 → 7 | UseComplexAsSimple | BlockAll | 0 | 0 |
| 2206 | Common/Building/38/2A/SM_Building_38_2A_Wall_02 | 4 → 3 | 0 | 6 → 5 | UseComplexAsSimple → UseSimpleAndComplex | BlockAll | 100000 → 0 | 0 |
| 2228 | NeoRing/Building/NR_13/1A/SM_Building_NR_13_1A | 4 → 3 | 0 | 7 → 10 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2229 | NeoRing/Building/NR_13/1A/SM_Building_NR_13_1A_01 | 4 → 3 | 0 | 6 → 9 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2230 | NeoRing/Building/NR_13/1A/SM_Building_NR_13_1A_02 | 4 → 7 | 0 → 0, Mobile=4 | 4 → 8 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2231 | NeoRing/Building/NR_13/1B/SM_Building_NR_13_1B | 4 → 3 | 0 | 7 → 11 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2261 ★ | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_01 | 7 | 0, Mobile=4 → 0 | 6 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 → 13 |
| 2266 ★ | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_02 | 7 | 0, Mobile=4 → 0 | 6 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2268 ★ | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_03 | 7 | 0, Mobile=4 → 0 | 5 → 3 | UseSimpleAndComplex → UseComplexAsSimple | BlockAll | 80000 → 0 | 12 |
| 2271 ★ | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Stairs_04 | 7 | 0, Mobile=4 → 0 | 5 → 3 | UseSimpleAndComplex → UseComplexAsSimple | BlockAll | 80000 → 0 | 6 |
| 2274 ★ | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Wall_02 | 7 | 0, Mobile=4 → 0 | 3 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2275 | NeoRing/Building/NR_20/1A/SM_Building_NR_20_1A_Wall_03 | 4 → 7 | 0 → 0, Mobile=0 | 1 → 3 | UseSimpleAndComplex → UseComplexAsSimple | BlockAll | 80000 → 0 | 13 → 0 |
| 2280 ★ | NeoRing/Building/NR_20/1A/SM_Lamp_NR_20_1A_01_B | 6 | 0, Mobile=3 → 0 | 2 → 3 | UseSimpleAndComplex → UseComplexAsSimple | BlockAll | 45000 → 0 | 1 |
| 2284 ★ | NeoRing/Building/NR_20/1A/SM_Lamp_NR_20_1A_01_C | 6 | 0, Mobile=3 → 0 | 3 | UseSimpleAndComplex → UseComplexAsSimple | BlockAll | 45000 → 0 | 1 |
| 2286 ★ | NeoRing/Building/NR_20/1A/SM_Lamp_NR_20_1A_01_C_Glass | 2 | 0, Mobile=1 → 0 | 1 | UseSimpleAndComplex | BlockAll | 45000 → 0 | 1 → 0 |
| 2318 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_01 | 4 → 3 | 0 | 5 → 13 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2319 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_01 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseComplexAsSimple | BlockAll | 45000 | 0 → 1 |
| 2320 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_02 | 4 → 7 | 0 → 0, Desktop=4 | 2 → 4 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2321 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_03 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2322 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_04 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2323 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_05 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2324 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_06 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2328 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_07 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2331 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_08 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2337 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_09 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2339 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_10 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2342 | Common/Building/16/1A/SM_Building_16_1A_Wall_01 | 4 → 3 | 0 | 7 → 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2346 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_11 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2347 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_12 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2350 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_13 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2353 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_14 | 4 → 3 | 0 | 5 → 6 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 80000 → 0 | 0 |
| 2358 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_21 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2361 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_22 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2366 | Common/Building/16/1B/SM_Building_16_1B_Wall_01 | 4 → 3 | 0 | 7 → 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2368 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_23 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2373 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_02_24 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll | 45000 | 0 |
| 2376 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Stairs_01 | 4 → 7 | 0 → 0, Mobile=4 | 8 → 11 | UseSimpleAndComplex | BlockAll | 80000 | 41 → 19 |
| 2382 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Stairs_02 | 4 → 7 | 0 → 0, Mobile=4 | 4 → 6 | UseSimpleAndComplex | BlockAll | 0 | 7 → 6 |
| 2402 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Stairs_03 | 4 → 7 | 0 → 0, Mobile=4 | 7 → 12 | UseComplexAsSimple | BlockAll | 0 | 15 → 12 |
| 2404 | Common/Building/41/1A/SM_Building_41_1A | 4 → 3 | 0 | 8 → 5 | UseComplexAsSimple → UseSimpleAndComplex | BlockAll | 100000 → 0 | 0 |
| 2410 | Common/Building/16/2A/SM_Building_16_2A_Wall_01 | 4 → 3 | 0 | 5 → 6 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 100000 → 0 | 0 |
| 2412 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Wall_01_01 | 4 → 3 | 0 | 10 → 13 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 80000 → 0 | 0 |
| 2434 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Wall_02_01 | 4 → 7 | 0 → 0, Mobile=4 | 9 → 15 | UseComplexAsSimple | BlockAll | 80000 | 0 |
| 2469 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Wall_02_02 | 4 → 7 | 0 → 0, Mobile=4 | 4 → 5 | UseComplexAsSimple | BlockAll | 80000 | 0 |
| 2472 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Wall_03_01 | 4 → 7 | 0 → 0, Mobile=4 | 8 → 14 | UseComplexAsSimple | BlockAll | 80000 | 0 |
| 2477 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Wall_05_01 | 4 → 7 | 0 → 0, Mobile=4 | 5 → 7 | UseSimpleAndComplex | BlockAll | 80000 | 1 |
| 2482 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Wall_06_03_Glass | 1 → 7 | 0 → 0, Mobile=4 | 1 → 2 | UseComplexAsSimple | BlockAll → NoCollision | 40000 | 0 |
| 2485 | NeoRing/Building/NR_05/1A/SM_Building_NR_05_1A_Window_01 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseSimpleAndComplex | BlockAll | 40000 | 4 |
| 2515 | NeoRing/Building/NR_02/1B/SM_Building_NR_02_1B_Stairs_01 | 4 → 7 | 0 → 0, Mobile=4 | 5 → 10 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2518 | NeoRing/Building/NR_02/1B/SM_Building_NR_02_1B_Stairs_01_01 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 1 |
| 2557 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Slope_01 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 5 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2559 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Slope_02 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2560 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Slope_03 | 1 → 2 | 0 → 0, Mobile=1 | 1 → 2 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 2562 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_01 | 4 → 7 | 0 → 0, Mobile=4 | 6 → 13 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 2565 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_01_01 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 5 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 3 → 1 |
| 2568 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_01_02 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 5 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 4 → 1 |
| 2571 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_02 | 4 → 7 | 0 → 0, Mobile=4 | 4 → 7 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 2573 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_02_01 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 3 |
| 2575 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_03 | 4 → 7 | 0 → 0, Mobile=4 | 7 → 13 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 2577 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_03_01 | 4 → 7 | 0 → 0, Mobile=4 | 3 → 6 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 2 |
| 2579 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_04 | 4 → 7 | 0 → 0, Mobile=4 | 6 → 12 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 2581 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_04_01 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 2 |
| 2583 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_05 | 4 → 7 | 0 → 0, Mobile=4 | 5 → 8 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 2585 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Stairs_05_01 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 5 → 3 |
| 2587 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Wall_01 | 4 → 3 | 0 | 7 → 18 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2589 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Wall_04 | 4 → 3 | 0 | 4 → 6 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2591 | NeoRing/Building/NR_02/1A/SM_Building_NR_02_1A_Wall_06 | 4 → 7 | 0 → 0, Mobile=4 | 6 → 10 | UseComplexAsSimple | BlockAll | 80000 | 0 |
| 2693 | Common/Building/09/1A/SM_Building_09_1A_Wall_01 | 4 → 3 | 0 | 7 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2781 | NeoRing/Building/NR_17/1A/SM_Building_NR_17_1A_01 | 4 → 3 | 0 | 9 → 16 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2782 | Common/Building/36/1A/SM_Building_36_1A_Wall_01 | 4 → 3 | 0 | 8 → 4 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2785 | NeoRing/Building/NR_06/1A/SM_Building_NR_06_1A_01 | 4 → 3 | 0 | 10 → 15 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 2787 | NeoRing/Building/NR_06/1A/SM_Building_NR_06_1A_02 | 4 → 3 | 0 | 12 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 80000 → 0 | 0 |
| 2789 | NeoRing/Building/NR_06/1A/SM_Building_NR_06_1A_04 | 4 → 7 | 0 → 0, Mobile=4 | 5 → 9 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 6 |
| 2790 | NeoRing/Building/NR_06/1A/SM_Building_NR_06_1A_Decal | 2 → 3 | 0 | 11 → 7 | UseSimpleAndComplex | NoCollision → BlockAll | 30000 → 0 | 1 → 0 |
| 2793 | NeoRing/Building/NR_06/1A/SM_Building_NR_06_1A_Stairs | 4 → 7 | 0 → 0, Mobile=4 | 2 → 5 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 16 |
| 2867 | Common/Building/08/1A/SM_Building_08_1A_Wall_01 | 4 → 3 | 0 | 10 → 9 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2890 | Common/Building/18/1A/SM_Building_18_1A_Wall_01 | 4 → 3 | 0 | 4 → 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2897 | Common/Building/08/1B/SM_Building_08_1B_01_Wall_01 | 4 → 3 | 0 | 6 → 2 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2911 | Common/Building/37/1A/SM_Building_37_1A_Wall_01 | 4 → 3 | 0 | 8 → 4 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2925 | Common/Building/18/2A/SM_Building_18_2A_Wall_01 | 4 → 3 | 0 | 4 → 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2950 | Common/Building/37/2A/SM_Building_37_2A_Wall_01 | 4 → 3 | 0 | 8 → 4 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2951 | Common/Building/10/1A/SM_Building_10_1A | 4 → 3 | 0 | 8 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 2984 | Common/Building/10/2A/SM_Building_10_2A | 4 → 3 | 0 | 7 → 9 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3075 | NeoRing/Building/NR_10/1A/SM_Building_NR_10_1A_01 | 4 → 3 | 0 | 7 → 11 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3079 | NeoRing/Building/NR_10/1A/SM_Building_NR_10_1A_02 | 4 → 3 | 0 | 4 → 5 | UseComplexAsSimple | BlockAll | 80000 → 0 | 2 → 0 |
| 3082 | NeoRing/Building/NR_10/1A/SM_Building_NR_10_1A_02_Decal | 2 | 0 | 4 → 3 | UseSimpleAndComplex | NoCollision → BlockAll | 20000 → 0 | 1 → 0 |
| 3099 | NeoRing/Building/NR_10/1B/SM_Building_NR_10_1B | 4 → 7 | 0 → 0, Mobile=4 | 9 → 18 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3101 | NeoRing/Building/NR_10/1A/SM_Building_NR_10_1A_Stairs_01 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 1 |
| 3104 | NeoRing/Building/NR_10/1A/SM_Building_NR_10_1A_Stairs_02 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 1 |
| 3105 | NeoRing/Building/NR_16/1A/SM_Building_NR_16_1A_01 | 4 → 3 | 0 | 11 → 20 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3108 | NeoRing/Building/NR_10/1B/SM_Building_NR_10_1B_Decal | 2 | 0 | 4 → 3 | UseSimpleAndComplex | NoCollision → BlockAll | 20000 → 0 | 0 |
| 3111 | NeoRing/Building/NR_10/1C/SM_Building_NR_10_1C_01 | 4 → 7 | 0 → 0, Mobile=4 | 7 → 12 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 3 |
| 3114 | NeoRing/Building/NR_10/1C/SM_Building_NR_10_1C_01_Decal | 2 | 0 | 4 → 3 | UseSimpleAndComplex | NoCollision → BlockAll | 20000 → 0 | 0 |
| 3115 | NeoRing/Building/NR_10/1C/SM_Building_NR_10_1C_02 | 4 → 7 | 0 → 0, Mobile=4 | 7 → 13 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3116 | NeoRing/Building/NR_10/1B/SM_Building_NR_10_1B_Stairs_01 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 1 |
| 3127 | NeoRing/Building/NR_22/1A/SM_Building_NR_22_1A_01 | 4 → 3 | 0 | 7 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3245 | Common/Building/07/1B/SM_Building_07_1B_Wall_01 | 4 → 3 | 0 | 7 → 2 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3250 | Common/Building/07/1A/SM_Building_07_1A_01 | 4 → 3 | 0 | 7 → 9 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3269 | NeoRing/Props/Wall/MatInst/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 3310 | Common/Building/14/1A/SM_Building_14_1A_Wall_01 | 4 → 3 | 0 | 5 → 10 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 100000 → 0 | 0 |
| 3364 | Common/Building/29/1A/SM_Building_29_1A_Wall_01 | 4 → 3 | 0 | 5 → 3 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3387 | Common/Building/39/2A/SM_Building_39_2A_01 | 4 → 3 | 0 | 9 → 7 | UseSimpleAndComplex | NoCollision | 100000 → 0 | 0 |
| 3389 | Common/Building/39/2A/SM_Building_39_2A_02 | 4 → 3 | 0 | 11 → 6 | UseSimpleAndComplex | NoCollision | 100000 → 0 | 0 |
| 3391 | Common/Building/39/2A/SM_Building_39_2A_03 | 4 → 3 | 0 | 10 → 4 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3394 | Common/Building/39/2A/SM_Building_39_2A_04 | 4 → 3 | 0 | 1 → 6 | UseSimpleAndComplex | NoCollision | 60000 → 0 | 0 |
| 3502 | NeoRing/Building/NR_03/1A/SM_Building_NR_03_1A_Doors_01 | 4 → 7 | 0 → 0, Mobile=4 | 3 → 5 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 7 → 6 |
| 3507 | NeoRing/Building/NR_03/1A/SM_Building_NR_03_1A_Pipe_01 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 3 | UseSimpleAndComplex → UseComplexAsSimple | BlockAll | 80000 → 0 | 12 → 0 |
| 3509 | NeoRing/Building/NR_03/1A/SM_Building_NR_03_1A_Stairs_01 | 4 → 7 | 0 → 0, Mobile=4 | 4 → 6 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 3 → 2 |
| 3511 | NeoRing/Building/NR_03/1A/SM_Building_NR_03_1A_Wall_01 | 4 → 3 | 0 | 8 → 10 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3513 | NeoRing/Building/NR_03/1A/SM_Building_NR_03_1A_Wall_02 | 4 → 3 | 0 | 6 → 11 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 3515 | NeoRing/Building/NR_03/1A/SM_Building_NR_03_1A_Wall_03 | 4 → 3 | 0 | 4 → 25 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision | 80000 → 0 | 0 |
| 3516 | NeoRing/Building/NR_03/1A/SM_Building_NR_03_1A_Wall_07 | 4 → 7 | 0 → 0, Mobile=4 | 3 → 5 | UseSimpleAndComplex | BlockAll | 80000 → 0 | 3 |
| 3542 | NeoRing/Building/NR_12/1A/SM_Building_NR_12_1A_Decal_01 | 2 | 0 | 4 → 3 | UseSimpleAndComplex | NoCollision → BlockAll | 20000 → 0 | 1 → 0 |
| 3549 | NeoRing/Building/NR_12/1A/SM_Building_NR_12_1A_Stairs_01 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseSimpleAndComplex | BlockAll | 80000 | 8 |
| 3551 | NeoRing/Building/NR_12/1A/SM_Building_NR_12_1A_Wall_01 | 4 → 3 | 0 | 6 → 12 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3555 | NeoRing/Building/NR_12/1A/SM_Building_NR_12_1A_Wall_03 | 4 → 7 | 0 → 0, Mobile=4 | 1 → 3 | UseComplexAsSimple | BlockAll | 80000 | 0 |
| 3557 | NeoRing/Building/NR_12/1A/SM_Building_NR_12_1A_Window_01 | 4 → 7 | 0 → 0, Mobile=4 | 2 → 4 | UseSimpleAndComplex | BlockAll | 80000 | 8 |
| 3567 | NeoRing/Props/Handrail/MatInst/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 3568 | NeoRing/Props/Handrail/Textures/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 3570 | Common/Building/11/1B/SM_Building_11_1B_Wall_01 | 4 → 3 | 0 | 5 → 4 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3572 | Common/Building/01/1A/SM_Building_01_1A_Wall_01 | 4 → 3 | 0 | 6 → 5 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3576 | Common/Building/11/1A/SM_Building_11_1A_Wall_01 | 4 → 3 | 0 | 9 → 13 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3578 | Common/Building/20/1A/SM_Building_20_1A_Wall_01 | 4 → 3 | 0 | 5 → 10 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3579 | Common/Building/20/1A/SM_Building_20_1A_Wall_02 | 4 → 3 | 0 | 5 → 3 | UseComplexAsSimple | NoCollision → BlockAll | 100000 → 0 | 0 |
| 3610 | Common/Building/31/1A/SM_Building_31_1A_Wall_01 | 4 → 3 | 0 | 5 → 4 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3623 | Common/Building/43/2A/SM_Building_43_2A_01 | 4 → 3 | 0 | 6 → 2 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3670 | NeoRing/Building/NR_09/1A/SM_Building_NR_09_1A_01 | 4 → 3 | 0 | 13 → 19 | UseComplexAsSimple | BlockAll | 80000 → 0 | 51 → 0 |
| 3672 | NeoRing/Building/NR_09/1A/SM_Building_NR_09_1A_03 | 4 → 7 | 0 | 4 → 9 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3674 | NeoRing/Building/NR_09/1A/SM_Building_NR_09_1A_Decal | 2 | 0 | 5 → 3 | UseSimpleAndComplex | NoCollision → BlockAll | 30000 → 0 | 0 |
| 3681 | NeoRing/Building/NR_14/1A/SM_Building_NR_14_1A | 4 → 3 | 0 | 8 → 12 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3684 | NeoRing/Props/SharedProps/MatInst/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 3685 | NeoRing/Props/SharedProps/Textures/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 3724 | Common/Building/04/1A/SM_Building_04_1A | 4 → 3 | 0 | 7 → 8 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3789 | NeoRing/Building/NR_01/1A/SM_Building_NR_01_1A_01 | 4 → 3 | 0 | 6 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3793 | NeoRing/Building/NR_01/1B/SM_Building_NR_01_1B_01 | 4 → 3 | 0 | 14 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3795 | NeoRing/Building/NR_01/1A/SM_Building_NR_01_1A_05 | 4 → 3 | 0 | 8 → 11 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3802 | NeoRing/Building/NR_01/1A/SM_Building_NR_01_1A_06 | 4 → 3 | 0 | 8 → 15 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 80000 → 0 | 0 |
| 3810 | NeoRing/Building/NR_11/1A/SM_Building_NR_11_1A | 4 → 3 | 0 | 7 → 10 | UseComplexAsSimple | BlockAll | 80000 → 0 | 0 |
| 3811 | NeoRing/Building/NR_11/1A/SM_Building_NR_11_1A_Decal | 2 | 0 | 4 → 3 | UseSimpleAndComplex | NoCollision | 20000 → 0 | 0 |
| 3856 | Common/Building/19/1A/SM_Building_19_1A_Wall_01 | 4 → 3 | 0 | 9 → 7 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 3873 | Common/Building/35/1A/SM_Building_35_1A_Wall_01 | 4 → 3 | 0 | 9 → 6 | UseComplexAsSimple | BlockAll | 100000 → 0 | 0 |
| 4075 | NeoRing/Props/Room/MatInst/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 4076 | NeoRing/Props/Room/Textures/PlaceHolding | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 4087 | Common/Building/06/Collision/SM_Building_06_1A_Stairs_01_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 4106 | Common/Building/30/1A/SM_Building_30_1A_Wall_01 | 4 → 3 | 0 | 5 → 9 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 100000 → 0 | 0 |
| 4118 | Common/Building/30/1B/SM_Building_30_1B_Wall_01 | 4 → 3 | 0 | 5 → 6 | UseSimpleAndComplex → UseComplexAsSimple | NoCollision → BlockAll | 100000 → 0 | 0 |
| 4124 | Common/Building/40/1A/SM_Building_40_1A | 4 → 3 | 0 | 9 → 7 | UseComplexAsSimple → UseSimpleAndComplex | BlockAll | 100000 → 0 | 0 |
| 5055 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_01A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5060 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_02A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5063 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_03A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5064 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_04A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5065 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_05A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5066 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_06A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5067 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_07A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5068 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_08A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5069 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_09A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5070 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_10A_Collision | 1 | 0 | 2 → 5 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5072 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_11A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5074 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_12A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5077 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_13A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5079 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_14A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5081 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_15A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
| 5084 | Common/Building/32/indoor/Collision/SM_Building_32_1A_indoor_16A_Collision | 1 | 0 | 1 | UseSimpleAndComplex | BlockAll | 0 | 0 |
