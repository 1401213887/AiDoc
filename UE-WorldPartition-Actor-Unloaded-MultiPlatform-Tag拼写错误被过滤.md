# UE World Partition：Actor 显示 (Unloaded) 无法加载 —— MultiPlatform Tag 拼写错误被多平台过滤剔除

S1Game / UE 5.5.4（++GR+DevTest）编辑器，Level Instance 关卡 `LI_Building_NR_06_1A`。该关卡里 `SM_Building_NR_06_1A_05`（以及同样问题的 `SM_Building_NR_06_1A_02`）在 Outliner 里一直显示 `(Unloaded)`、点不开。根因是这两个 Actor 的 Tag 写成了 `MultiPlatformWindow`（比引擎常量 `MultiPlatformWindows` 少一个 `s`），World Partition 的多平台/区域过滤要求 Tag 等于全局 `GCookSupportPlatform` 或含 `MultiPlatformAll`，拼错后两者都不满足，Actor 被永久剔除。资源、包、引用本身完好。修复：Tag 改为 `MultiPlatformWindows`，CL 1352850。

**目录**：1 一句话结论 · 2 `(Unloaded)` 从哪来 · 3 根因：多平台过滤判定链 · 4 排查方法 · 5 修复与验证 · 6 避坑清单 · 7 附录 A 源码位置清单 · 8 附录 B 编辑器直连 · 9 附录 C 变更记录

## 1. 一句话结论

`(Unloaded)` 既不是资产损坏也不是引用丢失，而是 Outliner 给「只有 ActorDesc、还没加载的 World Partition Actor」画的固定后缀。它加载不出来是因为被 World Partition 的 **多平台过滤** 剔除：过滤条件要求 Actor 的 MultiPlatform Tag 命中 `GCookSupportPlatform` 或 `MultiPlatformAll`，而该 Actor 的 Tag 拼成了 `MultiPlatformWindow`（合法常量只有 `MultiPlatformWindows` / `MultiPlatformMobile` / `MultiPlatformAll`）。

| 项 | 值 |
|---|---|
| 受影响 Actor（Label） | `SM_Building_NR_06_1A_05`、`SM_Building_NR_06_1A_02` |
| 外部 Actor 包 | `/Game/__ExternalActors__/Arts/Scene/Level_Instance/NeoRing/LI_Building_NR_06_1A/1/KM/99AXMQTZNMRB0BPF7QPYEX.uasset`（`_05`）、`/Game/__ExternalActors__/Arts/Scene/Level_Instance/NeoRing/LI_Building_NR_06_1A/2/WV/V62W5TETJJHFY8QVNO59CW.uasset`（`_02`） |
| 修复前 Tag | `MultiPlatformWindow`（字符串长度前缀 `0x14` = 20） |
| 修复后 Tag | `MultiPlatformWindows`（字符串长度前缀 `0x15` = 21） |
| 过滤入口 | `Runtime/Engine/Private/WorldPartition/WorldPartitionActorLoaderInterface.cpp:190`（`PassActorCookConditionsFilter`） |
| 生成侧同一条件 | `Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:799`（`IsActorSupportCookConditions`） |
| 日志指纹 | `Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:824`：`MultiPlatform filter actor, label is: …` |
| 最终提交 | CL 1352850（两个 .uasset，`#6` / `#7`） |

> 图 1 · 一个 World Partition Actor 从外部包到 Outliner 的路径：第 ④ 道（多平台/区域过滤）是本案被剔除的位置（图见同名 .html 版）

## 2. 现象：`(Unloaded)` 是 Outliner 自己画的

Outliner 对「已解析出 ActorDesc、但 Actor 实例尚未加载」的行使用 `FActorDescTreeItem` 的渲染逻辑：先取 `ActorDescInstance->GetUnloadedReason()` 作为 `UnloadState`，再拼成 `{ActorLabel} ({UnloadState})`。

- `Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp:231` `GetUnloadedReason()`：无具体原因时返回默认文案 `"Unloaded"`（`Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp:233`）。
- `Editor/SceneOutliner/Private/ActorDescTreeItem.cpp:126` 把 `UnloadState` 传入，`Editor/SceneOutliner/Private/ActorDescTreeItem.cpp:128` 用 `LOCTEXT("UnloadedActorDisplay", "{ActorLabel} ({UnloadState})")` 格式化。

所以这个后缀只说明一件事：**desc 在，Actor 没加载**。它不能证明网格、材质或包坏了。判断资源是否完好要另做检查（见 §4）。另外 Outliner 搜索框里那串绿色高亮只是搜索词命中（本案搜的是 `06_1A_05`），和 `(Unloaded)` 没有关系。

## 3. 根因：多平台 / 区域过滤的判定链

### 3.1 Tag 从哪来

- 运行时 Actor 侧：`Runtime/Engine/Private/Actor.cpp:692` `AActor::GetActorSupportPlatform()` 遍历 `Tags`，收集名字里含 `MultiPlatform` 的项；一项都没有时补一个 `MultiPlatformAll`。
- ActorDesc 侧（未加载 Actor 走这条）：`Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp:853` `FWorldPartitionActorDesc::GetActorSupportPlatform()` 与 `Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp:870` `GetActorSupportArea()` 用同一套规则。`Tags` 随 ActorDesc 一起序列化（`Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp:717`），存在外部 Actor 包的 `ActorMetaData` 里。
- 合法常量定义在 `Runtime/Engine/Classes/Engine/Engine.h:29` 起：

| 类别 | 常量值 | 出处 |
|---|---|---|
| 平台 ALL | `MultiPlatformAll` | `Runtime/Engine/Classes/Engine/Engine.h:29` |
| 平台 MOBILE | `MultiPlatformMobile` | `Runtime/Engine/Classes/Engine/Engine.h:30` |
| 平台 WINDOWS | `MultiPlatformWindows` | `Runtime/Engine/Classes/Engine/Engine.h:31` |
| 区域 ALL | `MultiAreaAll` | `Runtime/Engine/Classes/Engine/Engine.h:32` |
| 区域 CN / EN / JP | `MultiAreaCn` / `MultiAreaEn` / `MultiAreaJp` | `Runtime/Engine/Classes/Engine/Engine.h:33` |

### 3.2 全局值（拿谁来比）

- 默认值：`Runtime/Core/Private/Misc/CoreGlobals.cpp:214` `GCookSupportPlatform = "MultiPlatformWindows"`；`Runtime/Core/Private/Misc/CoreGlobals.cpp:215` `GCookSupportArea = "MultiAreaAll"`；`Runtime/Core/Private/Misc/CoreGlobals.cpp:216` `GIsEnableCookSupportConditions = true`。
- 读取入口：`Runtime/Core/Public/CoreGlobals.h:326`（`GetGlobalCookSupportPlatform`）、`Runtime/Core/Public/CoreGlobals.h:335`（`GetGlobalCookSupportArea`）、`Runtime/Core/Public/CoreGlobals.h:344`（`IsEnableCookSupportConditions`）。
- 编辑器菜单（会话级，不写 ini）：`Editor/UnrealEd/Private/EditorEngine.cpp:6307` `SetPreviewPlatformTag` → `Editor/UnrealEd/Private/EditorEngine.cpp:6310` `GCookSupportPlatform = Platform`。菜单项定义在 `Editor/LevelEditor/Private/LevelEditorToolBar.cpp:1828` 的 `Preview Platform Tag` 子菜单（枚举值为 `Editor/LevelEditor/Public/LevelEditorActions.h:31` 起的 `MultiPlatformWindows` / `MultiPlatformMobile` / `MultiPlatformConsole` / `MultiPlatformAll`）。
- cook commandlet：`Runtime/Launch/Private/LaunchEngineLoop.cpp:3264` 起按 `-asset_platform` / `TargetPlatform` 把全局设成 Windows / Mobile / All。

### 3.3 过滤谓词

过滤共有两个调用点，判定完全相同：

- 编辑器 loader：`Runtime/Engine/Private/WorldPartition/WorldPartitionActorLoaderInterface.cpp:190`。核心判断在 `Runtime/Engine/Private/WorldPartition/WorldPartitionActorLoaderInterface.cpp:203`（平台）与 `Runtime/Engine/Private/WorldPartition/WorldPartitionActorLoaderInterface.cpp:209`（区域）：`!ActorSupportPlatform.Contains(GlobalPlatform) && !ActorSupportPlatform.Contains(COOK_SUPPORT_PLATFORM_ALL)` 即拒绝。
- 流送生成：`Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:799`，同样条件；拒绝时打印 `Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:824` 或 `Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:841` 的 `MultiPlatform filter actor`（区域侧是 `Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:831` 的 `MultiArea filter actor`）。

> 图 2 · 多平台 / 区域过滤的完整判定流程（图见同名 .html 版）

### 3.4 代入本案

- 该 Actor 的 `Tags = ["MultiPlatformWindow"]`（无 `s`）。
- 合法枚举里没有 `MultiPlatformWindow` 这个值（`Editor/LevelEditor/Public/LevelEditorActions.h:31` 起的四个值都没有）。
- 过滤器要求两个条件至少满足一个：`ActorSupportPlatform` 含 `GlobalPlatform`，或含 `MultiPlatformAll`。`MultiPlatformWindow` 既不是任何合法的 `GlobalPlatform`，也不是 `MultiPlatformAll` → 永远被拒。
- 结果：编辑器加载与 cook 流送生成都排除它，Outliner 里永远只有 desc、没有 Actor 实例，于是显示 `(Unloaded)`。

## 4. 排查方法（可复用）

排查顺序：**先分清「整张图没加载」还是「个别 Actor 被过滤」→ 再证资源完好 → 最后看过滤**。

### 4.1 分清「整张图」还是「个别」

在编辑器 Python 里对比 desc 数与实际加载数（`WorldPartitionBlueprintLibrary`）：

```python
import unreal
L = unreal.WorldPartitionBlueprintLibrary
w = unreal.EditorLevelLibrary.get_editor_world()
lvl = unreal.EditorLevelUtils.get_levels(w)[0]
print("world", w.get_path_name())
print("descs", len(L.get_actor_descs()), "loaded", len(L.get_level_actors(lvl)))
```

打开地图后刚加载时通常只有 always-loaded 的少量 Actor（本案为 8 个），因为 `bDisableLoadingOfLastLoadedRegions` 为 True 时不会恢复上次加载区域：`Runtime/Engine/Public/WorldPartition/WorldPartitionEditorPerProjectUserSettings.h:86`（`GetEnableLoadingOfLastLoadedRegions` 直接取反），调用点在 `Runtime/Engine/Private/WorldPartition/WorldPartition.cpp:979` 起。加载区域可以手动触发：`L.load_region(box, "label")`（两个参数，返回 `WorldPartitionEditorLoaderAdapter`）。

### 4.2 证明资源与引用完好

- 从外部包直接把 Actor 拉起来：

```python
pkg = "/Game/__ExternalActors__/Arts/Scene/Level_Instance/NeoRing/LI_Building_NR_06_1A/1/KM/99AXMQTZNMRB0BPF7QPYEX"
actor = unreal.load_object(None, pkg + ".StaticMeshActor_UAID_D0AD08567D83727A02_1324500392")
print(actor.get_actor_label(), [str(t) for t in actor.get_editor_property("tags")])
comp = actor.get_editor_property("root_component")
print(comp.get_editor_property("static_mesh"))
```

- 外部 Actor 的**对象名**是 `StaticMeshActor_UAID_…`，**不是** Outliner 里看到的 `Label`；`desc.name` 是对象名、`desc.label` 才是 Label。
- 网格资产单独验证：`unreal.EditorAssetLibrary.load_asset("/Game/Arts/Scene/NeoRing/Building/NR_06/1A/SM_Building_NR_06_1A_05")` 能正常返回 `StaticMesh`。

### 4.3 查 Tag 与日志

- 单个查：`load_object` 后读 `get_editor_property("tags")`（见 §4.2）。
- 批量扫：在 `Content/__ExternalActors__/<…>` 下扫 uasset 字节里含 `MultiPlatform` / `MultiArea` 的字符串，就能找出哪些包带这类 Tag。
- 日志指纹：`MultiPlatform filter actor` / `MultiArea filter actor`（`Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:824`、`Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:841`、`Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:831`），只在 streaming generation 打印（编辑器 MAP CHECKDEP / cook 期间）。

## 5. 修复与验证

### 5.1 改 Tag

把两个 Actor 的 `Tags` 从 `["MultiPlatformWindow"]` 改成 `["MultiPlatformWindows"]`（`_05`、`_02` 是同一处拼错）：

- 先 `p4 edit` 两个外部 Actor 包（`binary+l` 独占锁；不迁出就保存会弹 Check Out Assets 卡住）。
- 编辑器里改 `tags` 后保存包；ActorDesc 的 `ActorMetaData` 会随之刷新（base64 blob 里字符串长度前缀从 `0x14` 变 `0x15`）。
- 提交走完整前缀（同 2026-12-14 的 1349726）：CL 1352850。

### 5.2 验证

重载地图后 `load_region` 整张图应能看到其余 1,395 / 1,397 个 Actor。但要看到这两个 Actor，还取决于**当前编辑器会话的 Preview Platform Tag**：

- `GCookSupportPlatform` 是会话级全局（默认 `MultiPlatformWindows`，`Runtime/Core/Private/Misc/CoreGlobals.cpp:214`），只在编辑器菜单 `Preview Platform Tag`（`Editor/LevelEditor/Private/LevelEditorToolBar.cpp:1828`）里切换，重启编辑器复位。
- 实测该会话里：单独设 `MultiPlatformWindows` / `MultiPlatformMobile` / `MultiPlatformConsole` 都被过滤，只有把 `MultiPlatformAll` 加进 Tag 才通过（整图 1,397 个 Actor 全加载）→ 说明该会话的 `GlobalPlatform` 是 `MultiPlatformAll`。
- 因此在编辑器里要看它：切 `Preview Platform Tag → MultiPlatformWindows`，或重启编辑器（默认就是它）。
- 若希望它在「多平台 All」预览下也显示，也可以把 Tag 删掉（空 Tag 自动补 `MultiPlatformAll`）。

## 6. 避坑清单

- `(Unloaded)` 不等于资源损坏：先按 §4.2 验包/引用，再查过滤。
- Outliner 顶部的 `The world contains invalid actor files` 是另一条路径：`InvalidActors` 来自 desc/原生类/GUID 校验（`Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp:152` / `Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp:157`，汇总在 `Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp:153` 等地），banner 文案在 `Editor/SceneOutliner/Private/ActorBrowsingMode.cpp:1403`（检测在 `Editor/SceneOutliner/Private/ActorBrowsingMode.cpp:1378`）。本案是 5 个 `GTSpatialZone` 找不到 `/Script/GTSound.GTSpatialZone` 类，与这个 StaticMesh Actor 无关。
- 过滤日志只在 streaming generation 打印，普通加载过程看不到。
- 改完 Tag 必须重载地图/重启，内存里已有的 ActorDesc 不会自动刷新。
- 区域菜单枚举和引擎常量字符串不一致：菜单 `Editor/LevelEditor/Public/LevelEditorActions.h:44` 起是 `MultiAreaChina` / `MultiAreaEnglish` / `MultiAreaJapen`，而 `Runtime/Engine/Classes/Engine/Engine.h:33` 起是 `MultiAreaCn` / `MultiAreaEn` / `MultiAreaJp`；平台侧两者一致。做区域 Tag 时别照菜单字符串写。

## 7. 附录 A · 源码位置清单

| 文件:行 | 作用 |
|---|---|
| `Editor/SceneOutliner/Private/ActorDescTreeItem.cpp:126` | 取 `UnloadState` |
| `Editor/SceneOutliner/Private/ActorDescTreeItem.cpp:128` | `{ActorLabel} ({UnloadState})` 文案 |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp:231` | `GetUnloadedReason()` |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp:233` | 默认 `"Unloaded"` |
| `Runtime/Engine/Private/Actor.cpp:692` | `AActor::GetActorSupportPlatform()` |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp:717` | ActorDesc 中 `Tags` 的序列化 |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp:853` | `FWorldPartitionActorDesc::GetActorSupportPlatform()` |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp:870` | `FWorldPartitionActorDesc::GetActorSupportArea()` |
| `Runtime/Engine/Classes/Engine/Engine.h:29` | 平台/区域常量定义（`MultiPlatformAll` 起） |
| `Runtime/Core/Private/Misc/CoreGlobals.cpp:214` | `GCookSupportPlatform` 默认 `MultiPlatformWindows` |
| `Runtime/Core/Public/CoreGlobals.h:326` | `GetGlobalCookSupportPlatform()` |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorLoaderInterface.cpp:190` | `PassActorCookConditionsFilter` |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorLoaderInterface.cpp:203` | 平台判定 |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionActorLoaderInterface.cpp:209` | 区域判定 |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:799` | `IsActorSupportCookConditions` |
| `Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp:824` | `MultiPlatform filter actor` 日志 |
| `Editor/UnrealEd/Private/EditorEngine.cpp:6307` | `SetPreviewPlatformTag` |
| `Editor/UnrealEd/Private/EditorEngine.cpp:6310` | 写 `GCookSupportPlatform` |
| `Editor/LevelEditor/Private/LevelEditorToolBar.cpp:1828` | `Preview Platform Tag` 子菜单 |
| `Runtime/Launch/Private/LaunchEngineLoop.cpp:3264` | cook 期按 `asset_platform` 设平台 |
| `Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp:83` | 打开容器时 `ScanSynchronous` 扫外部 Actor 路径 |

## 8. 附录 B · 排查时用的编辑器直连（UnrealMCP × PCGCortex 端口冲突）

本次排查中 UnrealMCP 连不上，改用裸 TCP 直连编辑器 MCP 完成。原因与绕过：

- UnrealMCP 插件默认端口 `55557`（`S1Game/Plugins/UnrealMCP/Source/UnrealMCP/Public/MCPSettings.h:21`），并且桥接 socket 开了 `SetReuseAddr(true)`（`S1Game/Plugins/UnrealMCP/Source/UnrealMCP/Private/UnrealMCPBridge.cpp:156`）。
- 引擎插件 PCGCortexMCP 也抢 `55557`：`DefaultPort = 55557`、扫描区 `55557..55567`（`UE5EA/Engine/Plugins/PCGCortex/Source/PCGCortexMCP/Private/PCGCortexMCPSubsystem.cpp:32`）。
- 结果同一进程里 `0.0.0.0:55557`（UnrealMCP）和 `127.0.0.1:55557`（PCGCortexMCP）并存；连 `127.0.0.1` 会落到 PCGCortex，静默断连；要走本机内网 IP（如 `10.97.6.47:55557`）才能打到 UnrealMCP。客户端若配置 `UNREAL_PORT=55570` 则没有监听方。
- 协议极简：向该端口发裸 JSON `{"type":"execute_python","params":{"file":"C:/…/x.py"}}`（或 `"code":"…"`），读回 JSON 即结果。

## 9. 附录 C · 变更记录

- 2026-12-15 成文。CL 1352850 修复 `SM_Building_NR_06_1A_05` / `SM_Building_NR_06_1A_02` 的 `MultiPlatformWindow` → `MultiPlatformWindows`；验证：地图重载 + `load_region` 后遍历已加载 Actor，确认两 Actor 可加载。
