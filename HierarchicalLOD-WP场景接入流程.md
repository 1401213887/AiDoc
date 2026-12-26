# HierarchicalLOD 接入 World Partition 场景

**建议先在独立 WP 小图跑通一栋楼、两个实例、一个平台、一级代理。** 第一轮要证明每块网格都能在正确的距离被替换，保存、重开和打包后仍然有效。第二轮在一个街区测收益，最后再决定是否推广。现阶段可以准备样板和基线，正式地图暂缓批量构建。

2026-12-26 核查 · `//GR/DevTest` · UE 5.5.4 · 本机 `Build.version` 标记 CL 1374017。本文依据 P4、当前源代码、配置与本地资产包字符串。以下操作是试点方案，尚未在编辑器、Cook 包或真机上执行。以 NeoRing 举例，其他 WP 地图沿用相同步骤，按本图重新核对层、网格和距离。

## 1. 先确认要接入哪一套

| 场景中的问题 | 已有 WP 远景 HLOD | 杨铭在移植的 HierarchicalLOD |
|---|---|---|
| 什么时候起作用 | 源 Cell 卸载后，由可用的远景代理补位 | 源物体仍加载时，在近处原件和中距离合并代理之间切换 |
| 谁决定是否显示 | WP 流送、HLOD Layer 和源 Cell 状态 | `ALODActor`、子组件的 `LODParentPrimitive`、距离与视角 |
| 从哪里生成 | WP 地图的 `Build HLODs`，生成 `AWorldPartitionHLOD` | `Hierarchical LOD Outliner`，生成 `ALODActor`、`UHLODProxy` 和代理网格 |
| 用什么诊断 | `wp.Runtime.HLOD`、相应 Grid 的范围 | Development 下的 `r.HLOD`、`r.HLOD.ListUnbuilt` 和帧捕获 |

**先确定哪些对象值得合并。** 对准一栋楼，从近到远记录原件消失、原 Cell 卸载、已有 WP 远景出现的位置。如果装饰物本来就会在计划切换点之前被剔除，或加载范围内几乎没有可用的中距离区间，先换对象。优先找中距离仍可见、材质可合并、绘制调用多的静态结构。原件通常仍在内存里，新增的网格和纹理也要占空间，不能预设能省内存。

### 版本和证据

| P4 记录 | 已核实的内容 | 接入时的处理 |
|---|---|---|
| 杨铭 CL 1160493、1162398，已提交 | NeoRing 已有的移动端 WP HLOD 网格 LOD 与加载参数 | 保留为现状基线，不能证明新合批已接入 |
| 杨铭 CL 1346866，pending，有 5 个搁置文件 | 放开 WP 的旧版配置，递归处理已加载的 Level Instance（下称 LI），按实例分别聚类，增加可选小叶子合并，修正同级多簇只烘最后一个等问题 | 只作为可审查的原型，下面标为“搁置版”的结论均针对它 |
| 杨铭 CL 1351442，pending，13 个打开文件，查询时无搁置文件 | 新增涉及 PrimitiveComponent、LODActor、HLODProxy、HLODProxyDesc 和 LevelInstanceLevelStreaming 的文件 | 先取得可复现的完整版本或等效提交，逐项复核后文问题。文件名无法证明修复内容 |

这 13 个文件本地版本均等于 P4 最新已提交版本。当前 `WorldSettings.h:1342–1352` 仍在 WP 地图隐藏两项设置，`HierarchicalLOD.cpp:1701–1716` 仍只保留同级最后一个代理。不要直接安排美术在现版批量烘焙。2024 年的 `/Game/Arts/Scene/Level_Instance/HLOD/SM_Building_01_1A_0_HLOD` 可参考旧代理资源组织，不能作为本次移植的验收样例。

### 样板选址和排除对照

- NeoRing 主图 `__ExternalActors__/Maps/NeoRing/NeoRing/` 中有 **920** 份包包含 `/Script/Engine.WorldPartitionHLOD`，未命中 `/Script/Engine.LODActor`。这是磁盘包的类名扫描，无法据此排除运行时生成或其他地图的实现。
- 在 `__ExternalActors__/Arts/Scene/Level_Instance/NeoRing/` 的 29 个目录、28,543 个包中，25,597 个含 StaticMeshActor 类名，226 个含 `bEnableAutoLODGeneration` 字符串，其中 225 个同时含 `HLODLayer`。构造函数里 Actor 和组件的默认值均为关。**先用编辑器读组件有效值和拒绝原因**，不能把字符串命中数当开关值、合格数量或实际实例数。
- 推荐样本 `/Game/Arts/Scene/Level_Instance/NeoRing/LI_Building_NR_21_1A`。其 75 个外部包中 60 个含 StaticMeshActor 类名，25 个含 VisualGrid，9 个含 Windows 标签，4 个含 Mobile 标签，类别可能重叠。主图与 `POI_Art/L_NR_WildPoint/NR_Wild_GB_Mid_D_Art` 均找到该 LI 引用，适合复现直放、旋转复用及嵌套。
- 该 LI 的 `A/TG/690732X6HFILAR2DX0DHL3.uasset` 含 `HL_Building` 和 Windows 标签。主图下 `0/RU/SSFC6GQMRFF5TGBQYPX8ZU`、`3/EW/EAQL3F38K4HUW3AYGIELQ7`、`7/6G/LJTS0U2PZKHOLUHLBP314H` 三个 WP HLOD 包均引用它。把它列入**排除对照**，在 Windows 查旧层归属，在 Mobile 查是否被错误烘入。不改这件外壳。

## 2. 引擎和工具还要做什么

下表是拿到完整版本后的复核清单。已实现的项用样板验证即可，缺失的项再开发。

| 优先级 | 待核查或补齐 | 放行标准 |
|---|---|---|
| 首次构建前 | 合入完整实现，构建 S1GameEditor，核对 WP 配置可编辑、空簇跳过、同级逐簇烘焙、烘焙结束恢复全局状态 | 空图不崩，同级两簇有各自的有效网格，连续构建无崩溃、无异常内存持续增长 |
| 进场景前 | 给构建增加可检查的范围和成员清单。根据实例、平台、区域、有效 RuntimeGrid、Data Layer、空间加载方式和流送单元分组，限制可参与的静态组件 | 读入清单和实际加载清单一致，未加载的目标域应中止或明确跳过并保留旧产物。禁混 Windows 与 Mobile、常驻与 VisualGrid、不同开关的 Data Layer |
| 进场景前 | 明确与 WP 远景、TriCluster、现有合批的归属。入簇、抽取网格、隐藏子件使用同一份组件清单 | 第一轮新旧代理的源件清单无交集，排除件不会被合并或误隐藏。后续如需同一建筑做近中远三级交接，单独验证每段的显示责任 |
| 进场景前 | 用稳定的实例标识、平台、层级和簇标识区分产物。按域清理，保留其他域，烘焙失败保留有效旧件 | 双实例不会串绑。同一 LI 的两个簇不会重名覆盖。无改动重烘无重复，改一处不误删另一处，切换平台不清掉另一端 |
| 进包前 | 选定保存方式，验证跨 LI 引用、WP 流送关系、Cook 合并和组件重绑。必要时按实例 GUID 与组件标识恢复父子映射 | 关编辑器重开、PIE、独立 Development Cook 包、卸载再加载四处核对成员、变换和父链。没有引用报错、意外常驻或跨格连带加载 |
| 批量前 | 为旧版 Builder 增加可按图、平台、LI 范围执行并校验的批处理入口，记录输入版本、产物和失败项 | 能在干净工作区复现，能检测过期代理和孤儿包，失败不自动提交。复用现有命令行逻辑前验证它是否加载了目标 LI 和所有外部包 |

### 三处特别容易漏掉的问题

**① 选中一栋楼并不限定构建范围。** 搁置版 `PreviewBuild` 会先处理主关卡，再递归读取 `GetLoadedLevel()`。未加载的 LI 会被跳过。主关卡收集旧代理时没有区分 LI，发生变化时非 LI 分支会删除关卡内的旧 `ALODActor`。小叶子单簇路径也未见写入 `DomainTag`，普通路径遇到 Volume 会以 Volume 名覆盖标签。同一 LI 多簇的标签相同，生成名称还会用到该标签。局部重建必须有“其他域不变”的实际结果才能进正式图。

**② HLOD Layer 留空仍可能进入 WP 远景。** 搁置版读取 Actor 的显式层，WP 在生成流送数据时会给没有显式层的空间 Actor 补默认层。要同时核对 Actor 级资格、解析后的层和 WP 最终成员。另一个方向，搁置版绕过了 Actor 级检查，但组件仍要通过 `ShouldGenerateAutoLOD`。含普通网格和 ISM 的混合 Actor 可能借普通网格入选，后续又提取其他组件。第一轮只选单一普通静态网格的 Actor。

**③ 代理在编辑器出现，仍可能在包里失效。**

- 若 `bSaveLODActorsToHLODPackages` 开启，当前描述数据按子 Actor 的 `FName` 保存，在同一个 `InLevel` 里查找，找不到会移除。主关卡代理引用 LI 内部对象、同一 LI 放两遍，都需要验证。关闭该选项时检查外部 Actor 和跨包硬引用，避免 WP 将不同流送组串在一起。
- 项目配置 `wp.MergeActors=1`、`wp.AutoInstancing=0`。现有 WP 处理仍会对符合条件的静态网格创建新组件、销毁源 Actor。`MigrateComponent` 保留了 `OriginalActorInstanceGuid`，未见复制 `LODParentPrimitive`。且 `ALODActor::PostRegisterAllComponents` 中主动更新父链的代码受 `WITH_EDITOR` 限制。
- **最小定位实验**。同一份样板分别按默认配置、仅样板源件勾选 `bIgnoreCookStageActorProcessing` 两种方式 Cook。若只有后者正常，优先处理迁移冲突。可先对实际入簇对象局部豁免，再评估保留合批并重映射父子关系的收益。不要为了样板全局关闭 WP 合并。

## 3. 场景接入流程

### 第一步 · 场景 TA 准备独立样板和基线

1. 用同一套 WP 配置建测试图。先放两组相互隔开的普通静态网格，每组至少两个紧邻物件，证明同一级能生成两份独立代理。再加入测试专用的 `LI_Building_NR_21_1A` 副本，直放一次、在父 LI 里旋转平移再放一次。用引擎支持的方式处理 LI 和外部包，确认不会写回共享建筑。
2. 选同平台、同网格、同 Data Layer、会一起卸载的静态构件。第一轮排除门、可破坏物、交互物、透明玻璃、WPO、动态材质、植被、ISM/HISM、跨平台替换件、已合并的 TriCluster 和已有 WP 代理源件。室内外、不同遮挡区先分开。
3. 记录每组源 Actor 的实例路径、GUID、组件、材质槽、变换、网格、平台、数据层、WP 归属和原剔除距离。保留一份未生成新代理的基线。固定近景、切换前后、远景、绕背和进屋机位及一条跨格往返路线。

### 第二步 · 引擎与 TA 确认输入和平台

先选目标端，在编辑器 `Settings → Preview Platform Tag` 选 `MultiPlatformMobile`，也可执行下列第一条命令。等下一帧及 WP 加载稳定后，再执行第二条回读。Windows 用 `MultiPlatformWindows`。先记下原值，完成后恢复。

```text
wp.editor.previewplatformtag MultiPlatformMobile
wp.editor.previewplatformtag
```

核对日志 `[PreviewPlatformTag] current=MultiPlatformMobile`。在 WP 编辑器完整加载目标区域，包括嵌套 LI 及相关数据层，逐实例核对直接子件数。空域或少件先处理流送和过滤，不要靠调低聚类门槛解决。

**只在测试副本上做下面的对照。** 这些预测依据 1346866 搭配当前组件代码。拿到后续版本后，以实际输出更新规则。

| 样本 | Include Actor in HLOD | Include Component in HLOD | 显式 HLOD Layer | 预期或需核查 |
|---|---|---|---|---|
| 普通静态网格，试验组 | 关 | 开 | 无 | 搁置版可参与旧版入簇，WP Actor 级资格应为关。核对实际入簇和 ActorDesc |
| 组件开关对照 | 关 | 关 | 无 | 当前组件检查应拒绝 |
| 原有远景外壳 | 保持原值 | 保持原值 | 有效层 | 旧版聚类应跳过，原有 WP 产物保持原状 |
| 默认层继承对照 | 开 | 开 | 无 | 测试图有默认层且空间加载时，检查有无重复归属。正式样本先排除 |
| 纯 ISM 或 HISM | 任意 | 开 | 无 | 搁置版旧路径按组件类型跳过，混合组件需另验 |

还需有有效网格、可见、非 Movable、有效包围盒。只勾 `Exclude from HLOD Levels` 不能保证生效，当前 WP 下该入口受限，且组件判断会读取源 Level 的 `bAllowSpecificExclusion`。不要全图批量修改 Include 开关。

### 第三步 · 在测试图的主关卡 World Settings 配一级代理

以下参数仅用于首次验证。打开 `HLOD System`，选测试专用 `HLODSetupAsset` 或编辑 `HierarchicalLODSetup` 数组，二者选一种。资产优先，还要检查项目是否强制了全局设置。若两项都看不到，先核对编辑器版本。

| 设置 | 第一轮建议 | 目的 |
|---|---|---|
| `SupportPlatform` | 与上一步回读值完全相同，只做一端 | 为空或不匹配会跳过该层网格构建。切换渲染预览不能代替 Actor 标签 |
| `SimplificationMethod` | `Merge` | 先验证替换和材质，再单独评估减面。比较合并前后材质槽和实际 Draw Call |
| `DesiredBoundRadius` / `DesiredFillingPercentage` / `MinNumberOfActorsToBuild` | 从构造默认值 2000 cm、50%、2 开始 | 半径和填充率参与成本计算，不是硬边界。跨房间就缩小半径或按遮挡区域拆组 |
| `bGenerateSingleClusterForLevel` / `bGenerateClusterBaseVisibility` / `bOnlyGenerateClustersForVolumes` | 先全部关闭 | 先走一般聚类，避免把整关当一组、误用旧建筑流程或缺少 Volume 导致空结果 |
| `bAutoMergeSmallLeafLevelInstances` | 先关，普通路径通过后再单测 | 搁置版默认阈值 5000 cm，判断的是叶子 LI 世界轴对齐包围盒的三条完整边长，均严格小于阈值才符合正常尺寸条件。它会绕过一般聚类参数，50 m 不是切换距离。应另行拒绝无效 bounds |
| `bUseOverrideDrawDistance` / `OverrideDrawDistance` | 首轮可在已知有效的中距离区间选一个正值，单位 cm | 例如样板在 60 m 仍完整加载，可临时取 4000 cm 验证。通过后按视距和画质回调，或关掉覆盖按 `TransitionScreenSize` 计算，构造默认为 0.315 |

### 第四步 · 先检查聚类，再烘焙与保存

1. 从 `Window → Hierarchical LOD Outliner` 进入，点 **Regenerate Clusters**。它会改动关卡。核对每个簇的成员、域、平台、层级、包围盒和排除件。搁置版日志 `[@gr#13]` 可核对 LI 遍历，`[@gr#14]` 的计数只在对应的小叶子分支出现。
2. 点 **Generate Proxy Meshes**，检查 `HLODResults` 和 `LogHierarchicalLODUtilities`。每簇应有正确的网格、材质和正切换距离。同级两簇的资源不可互相覆盖。检查 UV、法线、色差、阴影、贴图分辨率和材质槽。只减少 Actor 数不能证明减少了绘制调用。
3. 用 Outliner 的保存图标保存代理数据，检查脏包和 P4 清单。典型产物是地图同级的 `HLOD/<地图名>_0_HLOD.uasset`，另按实际保存策略检查地图、外部 Actor、代理描述、网格、材质及纹理。不能只保存一个 umap，也不能假定一定有持久化的外部 LODActor 包。
4. 关闭编辑器重新打开地图，核对代理数、`SubActors` 数和身份、每个源组件的 `GetLODParentPrimitive()`、两次摆放的变换及网格。无改动再生成一次，再仅改一个实例、再卸载另一个域测试。用版本差异确认未改区域与另一个平台不受影响。

**入口提醒**。普通 `Build → Build HLODs` 和项目 `BuildHLOD.bat` 在 WP 图走 `WorldPartitionHLODsBuilder`，后者还包括 P4 提交和回退动作。Outliner 的 `Build All` 会先 `ClearHLODs()`。正式图上不要用这些动作试错。

### 第五步 · QA 与引擎验收实际切换

按顺序跑 **重开编辑器 → PIE → 独立 Development 包 → 目标移动真机**。每一步都保留近、中、远三张同机位对照或抓帧，以及加载清单。下面的操作用于定位问题。

| 观察位置或命令 | 通过条件 |
|---|---|
| 近景、开镜、进屋 | 原件显示，代理不重复绘制。原件负责碰撞、射线与交互，代理保持无碰撞 |
| 超过切换点但源 Cell 仍在 | 代理接替对应原件。用帧捕获看实际提交的网格和 Section，稳定帧无双绘、漏件或长时间空洞，排除件不随父代理隐藏 |
| 跨 Cell、快速往返、传送、重进，开关 Data Layer | 源与中景代理按设计共同退出和恢复，已有远景按原规则显示。没有浮空、错位、瞬间闪白、异常常驻。检查两个 LI 互不影响 |
| `r.HLOD.ListUnbuilt` | Development 下应为 0。只统计已加载且有有效子件的未建代理，同时比对期望簇数，避免漏掉整簇或空簇 |
| `r.HLOD 0` 后 `r.HLOD 1` | 同一固定机位排查已加载代理的视觉贡献。切格后要重新确认。仅编辑器可用 `r.HLOD force 0` 查看第一级，结束用 `r.HLOD force -1` 恢复 |

运行时按包围体、绘制距离与 FOV 判断。不要按相机到 Actor 原点距离机械验收。Android 和 iOS 引擎配置默认关闭 `r.Mobile.AllowDitheredLODTransition`，要专门看硬切时的轮廓、亮度、法线、阴影和开镜跳变，以实际包配置为准。

### 第六步 · 用真实基线决定是否扩大范围

- **比较方法**。同一份源场景，A 包不生成新代理，B 包只增加本次试点。两包保持已有 WP 远景、材质、画质档、分辨率、加载距离、PVS 和其余优化一致。在相同设备、相同温度区间重复同一路线。若必须豁免 Cook 合并，增加一份只豁免、不建代理的诊断包，单独量出该代价。
- **记录数据**。分近景、中景、遮挡密集区、跨格四段，记录 Draw Calls、三角形、渲染线程与 RHI 线程耗时、实际 GPU 工作时间、帧时间 P95、峰值内存、流送卡顿、包体与构建时长。父链会改变原件距离剔除，`r.HLOD 0` 也不会卸掉全部新增资源，开关截图不能代替两包对照。
- **通过条件**。功能检查无漏件、双绘、串绑、碰撞变化、误删或跨端污染。中距离绘制调用下降，目标瓶颈耗时的改善超过多轮波动，近景和遮挡区无明显回退，内存、包体和流送在项目预算内。若只少 Actor 或 Draw Call，GPU 因大簇遮挡变差而变慢，先缩簇或移除该组。
- **扩大范围与回退**。先一栋楼，再同类街区，最后按平台分批。将引擎改动、样板设置和生成资产分开管理，保存源件清单与产物对应关系。回退时恢复原设置与原件，按清单移除本轮新增代理及其专属资产，复核原 WP 远景和 Cook。禁止全图清理共享代理目录。

## 4. 常见症状和排查顺序

| 现象 | 先检查 |
|---|---|
| 面板能开，设置找不到 | 编辑器是否包含完整移植、是否在看主关卡 World Settings、是否已有 Setup Asset 覆盖数组 |
| 有许多 StaticMeshActor，生成 0 簇 | LI 是否加载完整、组件 Include、显式层、可见性、Mobility、纯 ISM、Volume 限定、最小成员数 |
| 有簇但没有网格，或只烘了一簇 | 层的 SupportPlatform 和当前标签、同级循环是否已修复、多个簇的对象名是否冲突 |
| 当前会话可用，重开后无子件 | 保存包是否齐全、描述中的 Actor 名能否跨 LI 唯一定位、子件加载时机、重复实例和父链 |
| PIE 正常，Cook 后重叠或消失 | 对比 `wp.MergeActors` 处理前后组件身份和父链、平台过滤、WP 引用聚类，以及干净启动后的跨格重载 |
| 代理成功，性能无收益 | 原件是否本来已被剔除、是否仍双绘、材质槽数、过大的包围盒、遮挡损失和新增贴图 |

## 5. 源码与版本复查

下表行号对应本机 2026-12-26 的工作区。NeoRing 主图和 `WorldPartitionStreamingGeneration.cpp` 当时在本地 CL 1365399 中，网格平台检查包含本地改动。`DefaultEngine.ini` 也有已有打开记录，本文引用的 WP 合并配置已对照已提交的 #45。没有改动这些文件。

| 核查点 | 源码位置 |
|---|---|
| 构建分流 | [EditorBuildUtils.cpp:6673–6684](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/EditorBuildUtils.cpp#L6673)、[SLevelEditor.cpp:1187–1196、1508–1514](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/LevelEditor/Private/SLevelEditor.cpp#L1187)、[HLODOutliner.cpp:810–833、870–904、936–939](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/HierarchicalLODOutliner/Private/HLODOutliner.cpp#L810)、[BuildHLOD.bat:46–47、70–71、81–86](file:///D:/GR_DevTest/S1Game/Scripts/Function_Engine/BuildHLOD.bat#L46) |
| 主图设置与默认值 | [WorldSettings.h:923–927、1342–1352](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Classes/GameFramework/WorldSettings.h#L923)、[WorldSettings.cpp:560–591](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldSettings.cpp#L560)、[HLODSetup.h:26–82](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Public/HLOD/HLODSetup.h#L26)、[HLODSetup.cpp:7–22](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/HLOD/HLODSetup.cpp#L7) |
| 聚类和保存 | [HierarchicalLOD.cpp:148–211、290–323、385–462、1182–1209、1285–1356、1523、1701–1716、1841–1885、2166–2187](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/HierarchicalLOD.cpp#L148)、[HierarchicalLODUtilities.cpp:92–109、640–719、753–771](file:///D:/GR_DevTest/UE5EA/Engine/Source/Developer/HierarchicalLODUtilities/Private/HierarchicalLODUtilities.cpp#L92) |
| 组件资格与网格抽取 | [Actor.cpp:229–234、6885–6956](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Actor.cpp#L229)、[PrimitiveComponent.cpp:408、5117–5128、5485–5511](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/PrimitiveComponent.cpp#L408)、[StaticMeshComponent.cpp:3521–3559](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/StaticMeshComponent.cpp#L3521)、[HLODProxy.cpp:303–327](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/HLODProxy.cpp#L303) |
| 平台与有效层 | [PreviewPlatformScriptLibrary.cpp:170–219](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/PreviewPlatform/PreviewPlatformScriptLibrary.cpp#L170)、[EditorEngine.cpp:6307–6312](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/EditorEngine.cpp#L6307)、[ActorEditor.cpp:1062–1065](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/ActorEditor.cpp#L1062)、[WorldPartitionActorDesc.cpp:105–108](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp#L105)、[WorldPartitionStreamingGeneration.cpp:756–764、799–846、1253、1796–1799](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L756)、[WorldPartitionHLODUtilities.cpp:179–203](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionHLODUtilities/Source/Private/WorldPartition/HLOD/Utilities/WorldPartitionHLODUtilities.cpp#L179) |
| 重开与 Cook | [HLODEngineSubsystem.cpp:64–110](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/HLOD/HLODEngineSubsystem.cpp#L64)、[HLODProxyDesc.cpp:119–136、385–396](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/HLOD/HLODProxyDesc.cpp#L119)、[DefaultEngine.ini:269–273](file:///D:/GR_DevTest/S1Game/Config/DefaultEngine.ini#L269)、[StaticMeshActor.h:31–34、86](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Classes/Engine/StaticMeshActor.h#L31)、[WorldPartitionLevelHelper.cpp:411–419、525–536、1157–1166、1596–1734](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionLevelHelper.cpp#L411) |
| 运行时与诊断 | [LODActor.cpp:78–181、224–240、521–552、598–640](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LODActor.cpp#L78)、[PrimitiveComponent.cpp:702–705、2305](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/PrimitiveComponent.cpp#L702)、[PrimitiveSceneInfo.cpp:298–301、2947–2952](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PrimitiveSceneInfo.cpp#L298)、[SceneVisibility.cpp:8253–8349](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L8253)、[AndroidEngine.ini:174](file:///D:/GR_DevTest/UE5EA/Engine/Config/Android/AndroidEngine.ini#L174)、[IOSEngine.ini:146](file:///D:/GR_DevTest/UE5EA/Engine/Config/IOS/IOSEngine.ini#L146) |

**搁置版请按版本单独读**。通过 `p4 describe -S -s 1346866` 和 `p4 describe -S -s 1351442` 可复查搁置状态，通过 `p4 describe -s 1351442` 查看打开的文件清单。以下行号只对应 `p4 print -q //GR/DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/HierarchicalLOD.cpp@=1346866` 的输出。

| 位置 | 核查点 |
|---|---|
| 183–185、411–502、1325–1439 | 已加载 LI 递归、叶子域世界包围盒、单簇分支。487 行还把 `ContainsNaN()` 纳入了强制合并条件，需修正或单测 |
| 1648–1717、1986–2013、2193–2233 | WP 的候选过滤、烘焙状态保护、平台比较及逐簇构建 |
| 229–243、618、1432、2430–2436、2632–2642、2664–2739 | 旧件收集、删除范围、标签写入、同名处理与平台归属。另见同一搁置版本 `Runtime/Engine/Classes/GameFramework/WorldSettings.h:935–939、1356–1367` |

**复查方法**。先把完整版本与这份清单逐项对照，尤其是组件开关、域标记、保存与 Cook 逻辑。后续版本若已有修正，以实际构建和验收结果为准。
