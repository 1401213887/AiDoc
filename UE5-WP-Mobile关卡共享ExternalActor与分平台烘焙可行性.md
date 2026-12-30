# UE5 WP - Mobile 关卡共享 External Actor 与分端烘焙
**同名双图在 BulletTest 跑通了编辑器、Android Cook 和实包。** PC 维护一份摆件，Mobile 读取源包并独立生成 HLOD。目录联接只解决文件可见性。UE 还要收集源 Actor，并把它们的世界引用指向 Mobile。

**验证范围**　UE 5.5.4 · NeoRing 静态网格小样 · Android Development。整图、分端 Tag / LOD、MMH、LuxGI 和联机仍待验证。

```text
原图摆件 A（源包、GUID 只读）
  └─ Mobile 世界（按 Tag 选件、按 LOD 取几何）
      ├─ 本端重建 HLOD、MMH、LuxGI，隔离原图 8,183 个生成包
      └─ Cook 写出主图和流送 Cell，供客户端加载
```

## BulletTest 实测 · 7 个 NeoRing 路障

从 S1Game 原样复制 7 个相邻路障到 BulletTest 源图，配套 18 个常驻对象，沿用特效测试图的天空、天光、金属平台和建筑。Mobile 外部 Actor 目录只有 WorldDataLayers、MiniMap 和 HLOD。

| 环节 | 实测结果 |
|---|---|
| 编辑器 | 关闭映射时 0 个路障，开启后 7 个。逐个核对 GUID、坐标和网格。源包仍在 PC 目录，实例属于 Mobile 的 PersistentLevel |
| HLOD | 只改测试副本的自动 HLOD 开关。Mobile 独立生成 1 个代理，内含 7 个实例。新版源图侧 30 个文件在 Cook 和装机前后哈希一致 |
| Android Cook | ASTC 全量 Cook 通过。IoStore 里有 Mobile 主图和 1 个流送 Cell，未打入 PC 版 NeoRing 主图或这批独立源包 |
| 小米 8 实包 | 首进和重进均加载 7 个原始路障，代理实例坐标误差小于 0.1 cm。停用流送源后由代理显示路障，再关闭 HLOD，路障全部消失 |

**使用限制。** 映射在整个进程生效，PC 和 Mobile 分进程开图。HLOD 构建仍按 Windows 筛选，MapCheck 提示代理需重存。父材质 `M_Scene_Stylized` 报着色器回退，画面一致性待验。

[测试图入口](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/OpenNeoRingMobile.bat)　·　[插件源码](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/Plugins/NeoRingShare/Source/NeoRingShare/Private/NeoRingShare.cpp)　·　[验证记录](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run5/audit.txt)　·　[复现步骤](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/README.md)

实测 A　[编辑器](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/editor-v2.png)　·　[真机近景](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run5/viewport.png)　·　[仅 HLOD](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run5/proxy.png)　·　[两者都关](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run5/empty.png)

## 01  LOD 和平台 Tag 解决了什么

**Tag 选摆件，LOD 选几何。** [现有流程](https://sarosgame.feishu.cn/wiki/Kj5Kwr9oli3bgHkG4YIcmxELnKd)可以保留，关键是让烘焙和近景使用同一套选择规则。

| 场景 | 原图如何维护 | Mobile 烘焙时要确认什么 |
|---|---|---|
| 同一摆件换 LOD | 共用一个网格。截图示例为默认 0–2，Mobile 3–5 | 检查生成器实际读取的 LOD。两端 Actor 清单相同，轮廓仍可能不同 |
| 四面外墙合成一件 | 原图保留四件 `MultiPlatformWindows` 和一件 `MultiPlatformMobile`，共享碰撞 | 只取合并墙。假设合并墙封了窗洞，沿用原图产物可能让远景仍有窗、墙后仍透光 |

因此，Mobile 图无需再摆一遍场景，只保存本端世界设置和生成物。美术仍在原图同步多对一资产，改动后让受影响的本端产物失效。

## 02  WP External Actor 和主关卡如何互相引用

**主图可以不逐个引用摆件，摆件却记录了自己属于哪个 Level。** [NeoRing 主图](file:///D:/GR_DevTest/S1Game/Content/Maps/NeoRing/NeoRing.umap)的导入表只直接引用一个外部 Actor 包 `WorldDataLayers`。反过来，[外部目录](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/)里 23,324 个包的主对象都能沿 `Outer` 回到原关卡。

`Actor A (+2) → PersistentLevel (−5) → NeoRing (−14) → 原图 Package (−7)`

以原图的[静态网格摆件 A](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/F/00/KKSWUU2089VKX0TIN810WM.uasset)为例。`ExternalPackage` 决定从哪个包读，`Outer` 决定对象归属。两张图都叫 `NeoRing.umap`，目录联接（Junction）也不会改写 A 的导入表。只改描述信息（ActorDesc）则可能让回调去 Mobile 找 A，而 A 仍在原世界。

**要保留源包，映射世界长包名。** 将 `/Game/Maps/NeoRing/NeoRing` 映射到 `/Game/__Mobile__/Maps/NeoRing/NeoRing`，保留 `.NeoRing:PersistentLevel.A` 这段对象路径。A 是对象名的简写。

**重算文件名会变，为什么还能共享？** 新建外部包才按完整对象路径命名。模拟换图后，23,324 个后缀全变了。加载已有包时可以沿用 A 的原包名，无需另存一份。

## 03  编辑器怎样让 Mobile 只读复用原图

**先筛选包，再用一个 WP 基础容器加载。** 从统计中排除原图 920 个 HLOD、702 个 MMH 和 6,561 个 LuxGI 包，共 8,183 个。余下 15,141 个候选包的导入表和软路径表里，均未发现直接指向这三类旧产物或旧 GI 全局图的记录。这支持分开重建，间接依赖仍要测。

1. **收集。** 主容器当前只扫一个目录，流送生成又要求 `BaseContainerCount == 1`。原型在 Mobile 主容器初始化时，按类筛出源图摆件和辅助对象，检查 GUID 冲突后注册描述。主动排除的包不进 `InvalidActors`。保留烘焙体积，每个世界只绑定一份 `WorldDataLayers`。
2. **加载。** 独立进程以 `-WPShareNeo` 启用 `FCoreRedirects`，只重定向原世界长包名。WP 解析描述时修正 `ActorPath`，保留源 `ActorPackage` 和 `ActorGuid`。同进程双开仍要另验实例级映射、PIE 和重复摆放的 Level Instance（LI）。
3. **保护源包。** 启动时绑定的保存回调被编辑器覆盖，试存导致 1 个测试包被改写。恢复备份后，改在 Mobile 容器初始化时接入回调。正常保存和修改属性后保存均被拒绝。迁出、重新外置和删除仍需额外保护。

> **整图验收。** 冷开 Mobile。若 A 通过平台筛选，检查 `A->GetLevel() == MobileWorld->PersistentLevel`，确认未加载原世界。再查 319 个有跨包导入的候选包和 2,638 个含原世界软路径的候选包。只看到 A 还不足以证明引用正确。

## 04  HLOD、MMH、LuxGI 分端重建

**生成前先确定平台，尤其要改 HLOD Builder。** 当前分支会把 `GCookSupportPlatform` 设回 Windows。即使 Mobile 预览只剩合并墙，远景仍可能取错输入。Cook 无法拆掉已经烘进代理网格的几何。

| 生成器 | 构建前 | 结果写到哪里，如何验收 |
|---|---|---|
| HLOD 远景 | Setup、Build 和子任务显式传同一目标平台，核对成员与 LOD | 只复用、清理本端代理。LI 外置网格和 GridInfo 也分开。近远景窗洞一致 |
| 方向光 MMH | 先保存匹配的 WorldSettings 和 Cell，再单独执行 `-MMHBakeTarget=Mobile`。当前读取 Android 几何，只烘 Mip0 | 只更新本端阴影 Cell。保留重定向期间禁止回存的检查，核对窗后阴影 |
| LuxGI | 保留输入体积和遮挡物。按 Mobile 主容器生成 GI Cell | 原图直接导入 `T_NeoRing_LuxGIGlobalMap`。Mobile 要另存全局图并更新世界引用，检查墙后间接光 |

## 05  Cook 如何把共享 Actor 放进运行时关卡

**Cook 进程也要启用映射。** 通过 `-AdditionalCookerOptions` 传入 `-WPShareNeo`，让同一个编辑器插件重新注册描述和世界重定向。样本的常驻相机与流送路障均已加载，未改引擎的 `FLinkerInstancingContext`。

1. 由 Cook 作业明确目标平台。对已加载 Actor 和未加载 ActorDesc 应用相同的 Tag、区域筛选，按 Mobile 网格划分 Cell。
2. 按源包名读取 A，按目标对象路径定位实例。若 A 常驻，移入主图 `PersistentLevel`。若参与空间流送，移入 `_Generated_` 下的 Cell Level 并修复引用。客户端加载 Cook 后的地图和 Cell，无需目录联接。
3. 把 A 的真实源包纳入 Cell 增量依赖。改变源摆件、平台配置或产物版本后，对比增量和干净 Cook，防止复用旧格。

## 06  打包与 DS 联机为什么还要核对地图名

**制作时用两个长包名，发布时优先验证三端沿用原图长包名。** BulletTest 已用 Mobile 路径验证单机，手机无需开启映射。正式发布需要在 Cook 前完成映射，Stage 改目录无法改写包内引用。

| 检查项 | 当前约束与通过条件 |
|---|---|
| 选图 | 客户端和专用服务器（DS）配置都指向原图。BR 条件和 Server 都有 `__Mobile__` 排除规则。核对 `DA_NeoRing`、选图入口和实际 Cook 清单 |
| 分包 | 默认启用 Pak、Chunk，关闭 IoStore。按实际构建核对 Asset Registry、Chunk 和包内主图、Cell、代理资源、GI、MMH 与碰撞，排除另一端独占产物 |
| 联机 | DS 比较重映射后的世界包名，检查 Level 可见性。若保留两个发布名，还需映射世界和流送 Level。跨格、重连、切图都要验证复制和贴墙碰撞 |

## 07  目录联接、UE 双图和构建隔离怎么选

**排除三类旧产物，改变了可行性判断。** 共享整棵可写目录时，HLOD 和 LuxGI 清理旧结果可能删到原图。明确只读共享源件后，主要成本转为处理世界归属和引用。

| 方案 | 适用判断 |
|---|---|
| 整目录 Junction | 只解决文件可见性。保留原世界导入，无法按生成器隔离写入，排除 |
| **同名双图，UE 内映射** | **小样通过。** 分进程时只需编辑器插件配合 Cook。整图还要处理跨包引用和生成物隔离 |
| 单图保留两套产物 | 必须在同一世界共存时考虑。每个生成器都要区分命名、复用、清理和世界级引用 |
| 按平台装配工作区 | 发布映射受阻时备选。扫描前装配规范包名、引用和目标产物，允许临时构建副本，源控仍只维护一份摆件 |

## 08  NeoRing 扩大验证与回退

**下一步用一栋楼验证平台差异，保持现有流送参数。** 任一步出现源包双写、跨端误删、错误几何或联网碰撞差异，停用映射，切回原图和上次有效的产物清单。

1. **冷加载。** 原图移动、增删摆件后重开 Mobile。双向加载[样条](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/F/16/IUGQ8WRNS5N98NQ50SJ4JK.uasset)和[拉索工具](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/2/9T/9HRVUJ48C99D26AUOWVF6H.uasset)，验证循环引用回到同一实例。卸载再加载[散布簇](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/F/0B/35TRAIDKCRN9Q1O6NB321Z.uasset)指向的[植被](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/3/8J/MXCRAYBOG4WADW202R68UT.uasset)。同一 LI 放两次，按 `ContainerID + ActorGuid` 区分。
2. **交替烘焙。** 按 PC、Mobile、PC 顺序重建带窗外墙，检查两端选件、LOD、远景、阴影和 GI。每次对照文件校验值和 P4 清单，另一端零改动。
3. **实包。** Win64、Android、DS 各做干净 Cook，再将样板中的共享摆件移动一米做增量对照。用正式入口进图，验证常驻、跨格、重连及碰撞。

## 核验范围与样本

- **目录。** 两图都叫 `NeoRing.umap`。在 `/Game/__ExternalActors__/` 下，源包继续放在 `Maps/NeoRing/NeoRing/`，Mobile 自有外部包写到 `__Mobile__/Maps/NeoRing/NeoRing/`。主图软引用的 `LightmassMMHImportanceVolume` 属于输入，应保留。
- **摆件。** A 的源包为 `F/00/KKSWUU2089VKX0TIN810WM.uasset`。导出 +2 的 `OuterIndex` 依次指向 Level −5、World −14、Package −7。原图 Reduced 命名复算 23,324 / 23,324 命中。若重新外置到 Mobile，A 的后缀将是 `9/VU/BON0UVOYPX9JG23UOJ4G4X`。
- **统计。** 按主对象类型排除三类旧产物，合计约 37 GiB，仅计源 `.uasset`。候选仍含 9,513 个 StaticMeshActor、64 个 LI、369 个 PVS 对象和 7 个 GridInfo，需再按平台和归属筛选。未展开 LI 子图，未追踪间接依赖、自定义序列化和运行时拼接路径。
- **引用。** 检查 ImportMap 和 SoftObjectPathList。跨包导入与原世界软路径两组重叠 1 包。988 条未匹配到主图 Actor 名的记录中，158 条无子路径，830 条涉及 30 种未按名称匹配的子路径。先在原图建立基线，不能直接判为坏引用。
- **版本。** [项目流程快照](file:///D:/GR_DevTest/.planning/mobile-build-doc.md)为 2026-12-18 rev.17，未核对在线修订。[引擎版本](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version)标记 CL 1374017。主图本机 #12，核对时仓库 #13 涉及碰撞改动。未把本地待提交的 RuntimeGrid 筛选视作构建机已有能力。
- **历史产物。** 12 月 21 日 [Android Cook 目录](file:///D:/GR_DevTest/S1Game/Saved/Cooked/Android_ASTC/S1Game/Content/Maps/NeoRing/NeoRing/_Generated_/)可见 152 对 `.umap/.uexp`，只印证输出形态。11 月旧包批次不同，未取得可核对的包内清单。

### 源码定位

- **01 平台 LOD 与预览**　`StaticMesh.cpp:541`　`StaticMesh.cpp:542`　`EditorEngine.cpp:6310`　`Actor.cpp:704`

- **02 地图保留的引用**　`Level.cpp:687`　`Level.cpp:690`
- **02 保存和还原 Outer**　`SavePackage2.cpp:1478`　`LinkerLoad.cpp:5334`　`LinkerLoad.cpp:5636`　`LinkerLoad.cpp:5641`
- **02 新包命名与旧包加载**　`Level.cpp:4393`　`Level.cpp:4401`　`WorldPartitionActorDescInstance.cpp:121`　`WorldPartitionActorDescInstance.cpp:126`

- **03 收集与去重**　`ActorDescContainer.cpp:76`　`ActorDescContainer.cpp:93`　`ActorDescContainer.cpp:174`　`ActorDescContainer.cpp:196`　`WorldPartitionStreamingGeneration.cpp:2548`
- **03 世界与容器**　`DataLayerManager.cpp:190`　`ActorDescContainerSubsystem.h:111`　`World.cpp:4144`
- **03 实例与引用**　`WorldPartitionActorDesc.cpp:162`　`WorldPartitionActorDesc.cpp:163`　`ActorDescContainerInstance.cpp:112`　`ActorDescContainerInstance.cpp:146`　`LinkerLoad.cpp:7195`　`WorldPartitionActorDescInstance.cpp:171`　`WorldPartitionActorDescInstance.cpp:180`

- **04 HLOD 平台、复用和清理**　`WorldPartitionHLODsBuilder.cpp:256`　`WorldPartitionHLODUtilities.cpp:276`　`WorldPartitionHLODUtilities.cpp:449`　`RuntimeSpatialHashHLOD.cpp:696`
- **04 方向光 MMH**　`MMHEditorBuildUtils.cpp:79`　`MMHEditorBuildUtils.cpp:117`　`MMHEditorBuildUtils.cpp:126`　`MMHEditorBuildUtils.cpp:162`　`WorldPartitionBakeBuilder.cpp:1155`　`StaticLightingEditorUtilities.cpp:251`
- **04 LuxGI 的 Cell 和全局图**　`RuntimeSpatialHashLuxGI.cpp:234`　`RuntimeSpatialHashLuxGI.cpp:286`　`RuntimeSpatialHashLuxGI.cpp:291`　`LuxGlobalMapBaker.cpp:251`　`Lightmass.cpp:7681`

- **05 平台过滤与分格**　`LaunchEngineLoop.cpp:3748`　`LaunchEngineLoop.cpp:3770`　`WorldPartitionStreamingGeneration.cpp:840`　`WorldPartitionStreamingGeneration.cpp:857`　`WorldPartitionCook.cpp:49`　`WorldPartitionCook.cpp:63`
- **05 加载与常驻**　`WorldPartitionRuntimeLevelStreamingCell.cpp:352`　`WorldPartitionRuntimeLevelStreamingCell.cpp:353`　`WorldPartitionRuntimeLevelStreamingCell.cpp:427`　`WorldPartitionRuntimeLevelStreamingCell.cpp:431`
- **05 流送与增量**　`WorldPartitionRuntimeLevelStreamingCell.cpp:535`　`WorldPartitionRuntimeLevelStreamingCell.cpp:542`　`WorldPartitionRuntimeLevelStreamingCell.cpp:553`　`WorldPartitionLevelHelper.cpp:1022`　`WorldPartitionCookPackageSplitter.cpp:197`

- **06 选图和目录排除**　`DefaultGame.ini:205`　`DefaultGame.ini:221`　`DefaultGame.ini:82`　`DefaultGame.ini:270`
- **06 打包与联机**　`DefaultGame.ini:93`　`DefaultGame.ini:94`　`DefaultGame.ini:97`　`PlayerController.cpp:685`　`PlayerController.cpp:727`　`NetDriver.cpp:2602`
