# UE5 NeoRing 建筑 LevelInstance：PC/Mobile 多平台资产接入、平台过滤对比预览与 360° 环拍验证（2026-12-20）

对象：S1Game（UE5.5.4 GR fork）NeoRing 地图中 26 个建筑 LevelInstance（9 顶层 / 17 嵌套）。工具链：离线 `.uasset` 盘点 + 编辑器 LI 编辑上下文（scene_traverse）+ MPSC Python 工具（`multiplatform_candidates.py`、`multiplatform_alignment.py`）+ 引擎 `PreviewPlatformScriptLibrary` 平台脚本接口 + 编辑器两态截图/360° 环拍验证脚本（`platform_preview_compare.py`、`platform_preview_compare_cli.py`、`platform_preview_diff.py`、`platform_orbit_video.py`）。

一句话结论：**NeoRing 26 个建筑 LI 的 PC/Mobile 双端资产绑定已闭环**——PC 395 个源 actor 打 `MultiPlatformWindows`、Mobile 209 个合并网格 actor 打 `MultiPlatformMobile`，并按 `<原目录>/MultiPlatformWindows` 与 `<原目录>/MultiPlatformMobile` 归位；全部提交 CL 1364023（707 文件）。编辑器内切到 AndroidVulkan_Preview（Android_High）做两态视觉对比：26/26 结构对齐（轮廓 2px 容差覆盖率 0.968~1.000，全部 aligned_diff），26/26 俯视角 360° 环拍无帧差尖峰（spike 0，osc 均值 1.42%~4.41%，最大 6.20%），未见成片闪烁。飞书报告（26 张三拼图 + 26 个环拍 mp4）：https://sarosgame.feishu.cn/docx/IDb7dkJOco1r7IxRI1AcpSbInyg

## 1. 结论与交付清单

**结论：资产侧、平台过滤机制侧和视觉验证侧三条线在 2026-12-20 全部闭环，结果已随 CL 1364023 提交，编辑器内三种态（PC / Mobile / 环拍）均通过自动指标复核。**

| 交付项 | 内容 | 位置 / 编号 |
|---|---|---|
| PC/Mobile 资产绑定 | 26 个建筑 LI：PC 395 个源 actor、Mobile 209 个合并网格 actor；标签 + FolderPath + local transform 对齐 + 跨 LI 补 spawn + 旧 Common 重复清理 | P4 CL 1364023（707 文件） |
| 对齐工具 | 多对 1 候选生成 `multiplatform_candidates.py`、对齐计划 `multiplatform_alignment.py`、MPSC 脚本接口 `MPSCScriptLibrary` | S1Game/Plugins/Editor/MPSC/ |
| 引擎脚本接口 | `UPreviewPlatformScriptLibrary.SetPreviewPlatformTag / GetPreviewPlatformTag` 与 `wp.editor.previewplatformtag` 控制台命令 | UE5EA/Engine/Source/Editor/UnrealEd/{Public,Private}/PreviewPlatform/ |
| 编辑器对比能力 | 平台两态截图、嵌套 LI 隔离、Game View、贴身 autofit、背景参考差分、360° 环拍视频 | ZXBUnrealEditorDebug skill 能力⑲；装饰物处理专家 skill 能力⑨ |
| 验证结果 | 26 LI 截图 v5：轮廓 IoU 0.968~1.000，changed 5.35~39.55%，全部 aligned_diff；26 LI 环拍：spike 0 | D:/GR_DevTest/Saved/Screenshots/platform_compare/ |
| 飞书报告 | 26 张三拼图 + 3 张表 + 26 个环拍 mp4 附件 | https://sarosgame.feishu.cn/docx/IDb7dkJOco1r7IxRI1AcpSbInyg |

| 指标 | 数值 |
|---|---|
| 已处理建筑 LI | 26 个（9 顶层 / 17 嵌套） |
| PC 源 actor（MultiPlatformWindows） | 395 = 253（首轮 folder）+ 89（漏补）+ 53（跨 LI 复用） |
| Mobile actor（MultiPlatformMobile） | 209 = 158（首轮）+ 51（跨 LI spawn） |
| 删除重复 actor | 8 个旧 Common 路径重复 mobile（19_1A×1 + 20/21/22/29_2A×7）；另有 4 个无 PC 源孤儿 mobile 删除 |
| FolderPath | 首轮 158 mobile + 253 PC；后续补齐 89 PC + 53 PC 同规则归位 |
| 26 LI 目录扫描 | 0 缺 tag / 0 串标 / 0 错拼 |
| CL 1364023 | 707 文件 = 305 add（208 mobile actor + 93 __ExternalObjects__ + 4 MPSC）+ 394 edit（390 外部 actor + 2 MPSC + 2 PreviewPlatformScriptLibrary）+ 8 delete |
| v5 截图对比 | 26/26 成功；轮廓 IoU 0.968~1.000；changed 5.35~39.55%；全部 aligned_diff；全局位移全部 (0,0) |
| 360° 环拍 | 26/26 成功；俯视角 50°、36 帧（10°/帧）、12fps；剔除首尾接缝 spike 0；osc 均值 1.42%~4.41%，最大 6.20% |

**图 1 · 全景数据流：资产输入 → 匹配/对齐 → 补齐/打标 → 编辑器验证 → 环拍与提交**

图 1（全景数据流）：① 输入资产：PC 源 actor SM_Building*；Mobile 合并 mesh 165 个；26 个已处理 LI（9 顶层 / 17 嵌套）；示例 01_1B：8 PC / 6 Mobile。→（mesh 名 / bounds）② 匹配与对齐：bounds 并集求解 PC 集；158 mobile local loc/rot/scale 对齐；4 孤儿 actor 删除；35 PC 补 MultiPlatformWindows。→（local tf / Folder/tag）③ 补齐与打标：PC 395 → MultiPlatformWindows；Mobile 209 → MultiPlatformMobile；漏补 89 PC；跨 LI 补 53 PC + 51 mobile spawn；Folder: <原目录>/MultiPlatformWindows 或 <原目录>/MultiPlatformMobile。→（两态截图 / 指标）④ 编辑器验证：Preview Platform Tag 两态；只显示目标 LI + Game View；贴身取景 autofit；轮廓 IoU 0.968~1.000；changed 5.35~39.55%；全部 aligned_diff。→（报告 / mp4）⑤ 环拍与提交：俯视角 50° 环拍 36 帧 / 12fps；26/26 无帧差尖峰；未见闪烁；P4 CL 1364023：707 文件；305 add / 394 edit / 8 delete。贯穿示例 LI_Building_NR_01_1B（嵌套于父 LI L_NR_POI12_C_Art）：顶层父 LI 1689 actors 中只保留目标子 LI 容器 → 画面只剩 01_1B 建筑 + 天空；子 LI inner 1212 actors = untagged 1204 + MultiPlatformWindows 8；Mobile 态 1210 actors = untagged 1204 + MultiPlatformMobile 6（4 原 + 2 跨 LI spawn）；v5 截图 changed 30.11%、轮廓 IoU 1.000、verdict=aligned_diff；环拍（Mobile 态）帧差 mean 11.91、spike 0、osc max 0.045。验证结论与交付：26/26 LI 视觉对比通过（轮廓 0.968~1.000，全 aligned_diff，无 mismatch）；相位相关全局位移全部 (0,0)；Mobile actor 计数与改动记录逐项一致；26/26 环拍剔除首尾接缝后 spike 0，osc mean 1.4~4.4%、max 6.2%；P4 CL 1364023 提交 707 文件 = 305 add / 394 edit / 8 delete；飞书报告 IDb7dkJOco1r7IxRI1AcpSbInyg（26 张三拼图 + 26 个环拍 mp4）。注：标签合法集合 MultiPlatformWindows / MultiPlatformMobile / MultiPlatformConsole / MultiPlatformAll（Engine.h:29-31；LevelEditorActions.h:33）。

## 2. 平台过滤机制：Preview Platform Tag 与 MultiPlatform 标签

**结论：编辑器的「Preview Platform Tag」只是改了一个全局平台名 `GCookSupportPlatform`；World Partition 的两条过滤点读同一个平台名，只加载标签集合包含它（或 `MultiPlatformAll`）或完全未打平台标签的 actor。** 因此同一份 LI 关卡在切换平台名后自动变成「只加载 PC 源 actor」或「只加载 Mobile 合并网格 actor」，这就是两态视觉对比的基础。

| 标签 | 含义 | 定义位置 |
|---|---|---|
| MultiPlatformWindows | 仅 Windows（PC 态）加载 | `Engine.h:31` |
| MultiPlatformMobile | 仅 Mobile 态加载 | `Engine.h:30` |
| MultiPlatformAll | 两态都加载（未打平台 tag 的 actor 也按 All 处理） | `Engine.h:29` |
| MultiPlatformConsole | 主机平台（本工程未使用，但合法） | `LevelEditorActions.h:33` |

- **全局平台名**：`GCookSupportPlatform` 默认 `MultiPlatformWindows`（`CoreGlobals.cpp:214`）；总开关 `GIsEnableCookSupportConditions` 默认 `true`（`CoreGlobals.cpp:216`）。
- **Actor 支持平台集合**：`FWorldPartitionActorDesc::GetActorSupportPlatform()`（`WorldPartitionActorDesc.cpp:853`）收集 actor tags 里含 `MultiPlatform` 的标签；为空则返回 `MultiPlatformAll`。
- **过滤点 ① Streaming Generation**：`IsActorSupportCookConditions`（`WorldPartitionStreamingGeneration.cpp:799`）取 `GlobalPlatform = GetGlobalCookSupportPlatform()`（`WorldPartitionStreamingGeneration.cpp:809`），若 `ActorSupportPlatform` 不含 GlobalPlatform 且不含 All（`WorldPartitionStreamingGeneration.cpp:821`、`WorldPartitionStreamingGeneration.cpp:838`）则返回 false，不注册进 streaming 图，并打日志 `MultiPlatform filter actor`（`WorldPartitionStreamingGeneration.cpp:824`、调用点 `WorldPartitionStreamingGeneration.cpp:923`）。
- **过滤点 ② LoaderAdapter**：`ILoaderAdapter::PassActorCookConditionsFilter`（`WorldPartitionActorLoaderInterface.cpp:190`）同样读取 `ActorSupportPlatform`（`WorldPartitionActorLoaderInterface.cpp:202`），在 `PassActorDescFilter` 之外再按 cook 条件过滤（`WorldPartitionActorLoaderInterface.cpp:399`），决定 actor 是否加载。
- **切换入口**：菜单 Scalability → Preview Platform Tag 走 `FLevelEditorActionCallbacks::PreviewActorMultiPlatformTags`（`LevelEditorActions.cpp:867`）→ `GEditor->SetPreviewPlatformTag`（`LevelEditorActions.cpp:871`）。
- **引擎实现**：`UEditorEngine::SetPreviewPlatformTag`（`EditorEngine.cpp:6307`）执行 `GCookSupportPlatform = Platform;`（`EditorEngine.cpp:6310`）并 `PreviewPlatformChanged.Broadcast();`（`EditorEngine.cpp:6311`）；声明见 `EditorEngine.h:3144`。
- **热切换重载**：`ILoaderAdapter::OnPreviewPlatformChanged`（`WorldPartitionActorLoaderInterface.cpp:655`）调用 `RefreshLoadedState()`（`WorldPartitionActorLoaderInterface.cpp:671`），WP 重新流送；LI 编辑会话不中断、`dirty=False`，每次切换约 3~6s。
- **脚本入口（本次新增）**：`UPreviewPlatformScriptLibrary::SetPreviewPlatformTag`（`PreviewPlatformScriptLibrary.h:73`、实现 `PreviewPlatformScriptLibrary.cpp:170`）校验合法 tag 后用 `FTSTicker` 延迟到下一 core tick 调 `GEditor->SetPreviewPlatformTag`（`PreviewPlatformScriptLibrary.cpp:185`），避免在 WP loading context 内同步切换触发断言；`GetPreviewPlatformTag`（`PreviewPlatformScriptLibrary.h:77`、`PreviewPlatformScriptLibrary.cpp:192`）返回当前 `GCookSupportPlatform`；控制台命令 `wp.editor.previewplatformtag [Tag]`（`PreviewPlatformScriptLibrary.cpp:198`）。
- **Game View（G 键）**：`ToggleGameView` 绑定 `EKeys::G`（`LevelViewportActions.cpp:39`）；脚本入口 `ULevelEditorSubsystem::EditorSetGameView`（`LevelEditorSubsystem.cpp:262`）/ `EditorGetGameView`（`LevelEditorSubsystem.cpp:274`）→ `FEditorViewportClient::SetGameView`（`EditorViewportClient.cpp:6489`），隐藏线框、坐标轴、sprites、选择框，截图不出现编辑器辅助元素。

**图 2 · 平台过滤机制：Actor Tags → 全局平台名 → 两条 WP 过滤点；下排为切换入口、重载链与 Game View**

图 2（平台过滤机制）：① Actor Tags：MultiPlatformWindows / Mobile / Console / All；GetActorSupportPlatform() 收集含 MultiPlatform 的 tag，空→MultiPlatformAll（WorldPartitionActorDesc.cpp:853）。→（tags）② 当前平台名 GlobalPlatform：GetGlobalCookSupportPlatform() = GCookSupportPlatform；默认 MultiPlatformWindows（CoreGlobals.cpp:214）；菜单 LevelEditorActions.cpp:867，脚本 PreviewPlatformScriptLibrary.cpp:170。→（GlobalPlatform）③ 过滤点 ① Streaming Generation：IsActorSupportCookConditions（WorldPartitionStreamingGeneration.cpp:799）；GlobalPlatform 与 All 都不含 → false，不注册 streaming 图（WorldPartitionStreamingGeneration.cpp:923）；日志 MultiPlatform filter actor（WorldPartitionStreamingGeneration.cpp:824）。→ 过滤点 ② LoaderAdapter 加载：PassActorCookConditionsFilter（WorldPartitionActorLoaderInterface.cpp:190）；ActorSupportPlatform 不含 GlobalPlatform/All → false（WorldPartitionActorLoaderInterface.cpp:202、WorldPartitionActorLoaderInterface.cpp:399）；当前平台 / 非当前平台 actor 由此决定是否加载。下排：切换入口（菜单 Scalability → Preview Platform Tag：FLevelEditorActionCallbacks::PreviewActorMultiPlatformTags，LevelEditorActions.cpp:867 → GEditor->SetPreviewPlatformTag（LevelEditorActions.cpp:871）；脚本 PreviewPlatformScriptLibrary.SetPreviewPlatformTag，PreviewPlatformScriptLibrary.cpp:170 → 延迟到 next core tick 调 GEditor->SetPreviewPlatformTag（PreviewPlatformScriptLibrary.cpp:185）→（PlatformTag）UEditorEngine::SetPreviewPlatformTag（GCookSupportPlatform = Platform; PreviewPlatformChanged.Broadcast();，EditorEngine.cpp:6307-6311；脚本读回 GetPreviewPlatformTag()，PreviewPlatformScriptLibrary.cpp:192；控制台 wp.editor.previewplatformtag [Tag]，PreviewPlatformScriptLibrary.cpp:198）→（Broadcast）WP 热切换重载（ILoaderAdapter::OnPreviewPlatformChanged，WorldPartitionActorLoaderInterface.cpp:655 → RefreshLoadedState()，WorldPartitionActorLoaderInterface.cpp:671；加载/卸载按 tag 过滤的 actor，LI 编辑态同样生效；脚本轮询：tag==目标 + WP 不 busy + 计数稳定 1.5s）→ Game View（G 键）：ToggleGameView 绑定 EKeys::G（LevelViewportActions.cpp:39）；EditorSetGameView（LevelEditorSubsystem.cpp:262）→ SetGameView（EditorViewportClient.cpp:6489）；隐藏线框 / 选择 / sprite / 坐标轴。两态在编辑器中的实际表现（2026-12-20 实测）：MultiPlatformWindows 态（默认，生效前）加载 PC 源 actor（如 01_1B 8 个 Windows 源），MultiPlatformMobile actor 被过滤卸载；MultiPlatformMobile 态（生效后）加载 Mobile actor（01_1B 6 个），Windows 源被卸载；untagged actor 视为 MultiPlatformAll 两态都在；切换后 LI 编辑会话不中断、dirty=False；每次切换耗时约 3~6s（WP 重新流送 + 计数稳定）；Game View 打开后红框线框、坐标轴、sprites 全部不再入镜，cleanup 时按原值还原；过滤点使用 IsEnableCookSupportConditions() 开关（默认 true，CoreGlobals.cpp:216）；PCG/世界生成等其它路径同样受影响。

## 3. 资产模型：PC 源 Actor、Mobile 合并 Mesh 与 LevelInstance 嵌套

**结论：每个 Building 资产由多个 PC 源 kit actor 与一个 Mobile 合并网格组成，二者共用同一套 local 坐标系（网格顶点坐标就落在建筑在 LI 内的局部位置）；LI 中 mobile 与 PC 源是一对一或多对一的 actor 级绑定，靠 local transform 一致和 bounds 并集来判定。**

- **NeoRing 主世界**：顶层 LevelInstance 实例 64 个；26 个已处理建筑 LI 中 9 个是顶层实例、17 个嵌套在 POI 父 LI 下（`li_stats` 与 `rows.json` 中 9 顶层 / 17 嵌套）。
- **顶层父 LI 例子**：`L_NR_POI12_C_Art` 共 1689 actors（1400 StaticMesh + 241 灯光/其它 + 6 个子 LI 容器），其子 LI 容器 `child_container_package` 指向父关卡资产。
- **目标子 LI 例子**：`LI_Building_NR_01_1B`（实例 label `LI_Building_NR_01_1B2`，资产 `/Game/Arts/Scene/Level_Instance/NeoRing/LI_Building_NR_01_1B`）inner 1212 actors（PC 态）= untagged 1204 + MultiPlatformWindows 8；Mobile 态 1210 = untagged 1204 + MultiPlatformMobile 6。
- **同坐标系证据**：NeoRing 的 PC 源网格与 Mobile 合并网格 bounds 中心都落在同一个远离原点的局部坐标（如 NR_06_1A 都在 (4526, -2500, ~1000) 一线），不是各自归零到自身中心；因此「PC 源 bounds 并集 == Mobile bounds（容差 60uu）」可以当作精确的合并集合判据（164 个 mobile 解出 159 个，其余 5 个见边界章节）。
- **标签规则**：PC 源打 `MultiPlatformWindows`，Mobile 合并网格 actor 打 `MultiPlatformMobile`；untagged 灯光/道具/环境 actor 不参与平台切换，属于 MultiPlatformAll，两态都加载。

| 对象（01_1B） | 数量 | 构成 / 说明 |
|---|---|---|
| PC 源 actor（MultiPlatformWindows） | 8 | folder 3 + 跨 LI 复用 2 + 原有 3 |
| Mobile actor（MultiPlatformMobile） | 6 | folder 4（01_1B_01 / 06 / Indoor_01 / Indoor_Decal_01）+ 跨 LI spawn 2（01_1A_05 / 06） |
| untagged | 1204 | 灯光 / 道具 / 环境 / 声音触发器等，两态都在 |
| Mobile 态加载总数 | 1210 | 1204 untagged + 6 Mobile |

**图 3 · 资产模型：主世界 → 顶层父 LI → 目标子 LI，以及子 LI 内 PC/Mobile/untagged 三类 actor**

图 3（资产模型）：NeoRing 主世界（顶层 LI 实例 64 个，LevelInstance 容器 actor → level asset，26 个已处理 LI：9 顶层 / 17 嵌套）→（pin/edit）顶层父 LI 实例（例 L_NR_POI12_C_Art 1689 actors；inner：1400 SM + 241 灯光等 + 6 个子 LI 容器；child_container_package 指向父关卡资产）→（LevelInstance 容器）目标子 LI（实例 label LI_Building_NR_01_1B2；资产 /Game/Arts/Scene/Level_Instance/NeoRing/LI_Building_NR_01_1B；inner 1212 actors（PC 态））。子 LI 内三类 actor：MultiPlatformWindows 8（PC 源 actor，PC kit 静态网格；Windows 态加载，Mobile 态卸载；Folder <原目录>/MultiPlatformWindows）；MultiPlatformMobile 6（Mobile actor 合并网格；Mobile 态加载，Windows 态卸载；Folder <原目录>/MultiPlatformMobile）；untagged 1204（灯光/道具/环境/声音触发器等，不参与平台对比，MultiPlatformAll 视为两态都加载）。双端资产关系与标签规则：每个 Building 资产有 PC 源 kit（多个 SM_Building_* actor）与 Mobile 合并网格（SM_Building_*_Mobile 或同名），同一建筑族共享 local 坐标系；判定集合 = StaticMesh.get_bounds() 的 PC 源并集 ≈ Mobile bounds（容差 60uu，164 个 mobile 解出 159 个），多对 1（多 PC 件合并成 1 个 Mobile mesh）；资产级绑定 mobile mesh ↔ PC mesh 集合，actor 级绑定 LI 内 mobile actor ↔ 该 LI 实际 PC 源 actor 实例（transform local loc/rot/scale 一致）；标签合法值 MultiPlatformWindows / MultiPlatformMobile / MultiPlatformConsole / MultiPlatformAll（Engine.h:29-31；LevelEditorActions.h:33），untagged → GetActorSupportPlatform 返回 MultiPlatformAll；示例 01_1B：PC 源 8 = folder 3 + 跨 LI 2 + 原有 3；Mobile 6 = folder 4（01_1B_01/06/Indoor_01/Indoor_Decal_01）+ 跨 LI spawn 2（01_1A_05/06）。注：26 个 LI 中 9 个是顶层实例（如 LI_Building_NR_10_1A8），17 个嵌套在父 POI LI 下；4 个孤儿 mobile actor 无对应 PC 源（13_1A_01/02 无 PC actor，22_2A 不在 NeoRing）。

## 4. 接入执行：匹配、对齐、打标、FolderPath 与跨 LI 补齐

**结论：接入分四步落地——先用 bounds 并集求解 mobile↔PC 集合与目标 transform，再按规则打标与归 FolderPath，然后通过三轮审计补齐（漏补 PC 89、跨 LI 复用 53 PC + 51 新 spawn），最后清理 4 个孤儿和 8 个旧 Common 路径重复 mobile。**

### 4.1 工具与规则

- **候选生成**：`collect_level_candidates`（`multiplatform_candidates.py:128`）在 LI 关卡内按网格路径/名称/Bounds 重叠/transform 距离收集 mobile↔PC 候选；`position_fix_suggestion`（`multiplatform_candidates.py:299`）给出位置修正建议；`generate`（`multiplatform_candidates.py:312`）批量产出候选 JSON；`apply_candidate`（`multiplatform_candidates.py:340`）执行绑定（支持 dry_run）。
- **对齐计划**：`match_pc_actors_for_mobile`（`multiplatform_alignment.py:88`）用 bounds 并集 + 命名归属匹配 PC 源；`compute_mobile_target`（`multiplatform_alignment.py:126`）取 PC 源 actor 的 local transform 众数作为 mobile 目标 transform（无解时退到整关建筑结构件众数）；`build_alignment_plan`（`multiplatform_alignment.py:194`）输出每个 mobile 的 needs_move / tag_ok / tags_want、PC tag 修复清单以及 folder_now / folder_want。
- **FolderPath 规则**：`desired_pc_folder`（`multiplatform_alignment.py:174`）把 PC 源归到 `<原目录>/MultiPlatformWindows`（根目录则 `MultiPlatformWindows`，已在其中则不动）；`desired_mobile_folder`（`multiplatform_alignment.py:184`）把 mobile 归到与 Windows 同级的 `<原父目录>/MultiPlatformMobile`。这与文档约定一致，也兼容老面板工具在根级建文件夹的做法（`MPSCUtilHelpFunc.cpp:553`、`MPSCUtilHelpFunc.cpp:581`）。
- **MPSC 脚本库**：`S1Game/Plugins/Editor/MPSC/Source/MPSCUtil/{Public,Private}/MPSCScriptLibrary.{h,cpp}`（本次新增），把原本只有 Slate 面板的 MPSC 功能包成 `UFUNCTION(BlueprintCallable)` 脚本入口，并增加对话框抑制开关，便于自动流程调用。

### 4.2 数量全链路与三轮补齐

| 阶段 | 输入 / 动作 | 结果 |
|---|---|---|
| ① 盘点与求解 | 26 个建筑 LI；165 个 mobile StaticMesh（+8 Redirector）；读取 164 个 bounds | 159 个 bounds 并集求解成功；mobile mesh 覆盖 160/165（余 5 见边界）；改前仅 7 个 LI 有 mobile tag（10 个 actor） |
| ② 对齐与首轮 | 158 个 mobile local transform 对齐；删除 4 个无 PC 源孤儿 mobile；补 35 个 PC 源 tag；按规则写 FolderPath | loc 24 / rot 147 / scale 5；FolderPath 158 mobile + 253 PC |
| ③ 漏补 PC 源 | solution 的 pc_set 展开成完整 PC actor 后，发现首轮只选了代表 actor：89 个 PC 源漏 tag/folder（14 LI：05_1A 63、06_1A 6、02_1A 3、03_1A 3、01_1A 2、16_1A 2、17_1A 2、29_2A 2，其余 6 个 LI 各 1） | 89 个全部补 MultiPlatformWindows + folder（冷加载 89/89 校验通过；根 49 / Mesh 38 / Decal 1 / decal 1） |
| ④ 跨 LI 复用补齐 | 53 个 PC actor（11 LI）复用了其它建筑的 mesh 但未绑定（02_1B 14、10_1B 10、10_1C 10、05_1A 4、11_1A 3、20_2A 3、29_2A 3、22_1A 1、01_1B 2、19_1A 2、12_1A 1） | 53 PC 打标 + 51 个新 mobile spawn（cross_li_new_mobile_pkgs.json）；新覆盖 2 个资产 19_Stairs_01 / 10_1A_Stairs_02 |
| ⑤ 清理重复 | 删除 8 个旧 Common 路径重复 mobile actor（19_1A×1 + 20_1A×1 + 20_2A×1 + 21_1A×2 + 22_1A×2 + 29_2A×1） | 8 delete；另有 4 个无 PC 源孤儿（10_1A×1、13_1A×3 等）在首轮删除 |
| ⑥ 最终资产态 | PC：395 = 253+89+53 带 MultiPlatformWindows；Mobile：209 = 158+51 带 MultiPlatformMobile | 26 LI 目录扫描 0 缺 tag / 0 串标 / 0 错拼；93 个 __ExternalObjects__ 附带对象随新 actor 提交 |

**执行踩坑与修复**：

- **05_1A 大建筑**：inner 8948 actors、LI yaw=-160°，同一 PC 件摆放几十次，首轮 mobile 落在别的 PC 件位置；用全量 actor 表（8217 行）按同名件找最近实例，11 个位置修正；spawn 分 4 块（3/10/10/6）执行避免编辑器崩溃。
- **旋转轴顺序**：`unreal.Rotator(a,b,c)` 位置参数是 (roll, pitch, yaw)，spawn 时传世界旋转会让 mobile 相对 LI 旋转变成 -yaw（147 个全错）；改为按 PC counterpart 的 local rot/scale 逐项回填并显式用 kwargs。
- **FolderPath 落盘**：`load_object + set_folder_path + save_packages` 在独立 actor 上只写临时态，重启丢失；必须在 LI 编辑世界内通过 scene_traverse handler 设置并 commit（被 WP 过滤的 mobile actor 需 `load_actor(pkg)` 后再设）。
- **根目录 folder 为 None**：`get_folder_path()` 返回 None 时不能拼成字符串「None/...」，应直接落到根级 `MultiPlatformWindows`。
- **跨 LI 执行卡住**：scene_traverse 若在别的 LI 编辑会话启动会 6s 直接结束且不处理；重跑即可。新 spawn 的 actor 包需手动 `p4 add`（05_1A 3 个包）。

**图 4 · 接入执行流水线（数量全链路）与 26 个 LI 的 v5 指标**

图 4（接入执行流水线）：① 盘点与求解：26 个建筑 LI；165 个 mobile mesh（+8 Redirector）；164 个解 bounds 并集：159 成功；mobile mesh 覆盖 160/165；改前仅 7 个 LI 有 mobile tag（10 个 actor）。→（164 mobile）② 对齐与首轮：158 mobile local transform 对齐（loc 24 / rot 147 / scale 5）；4 孤儿 mobile actor 删除；35 PC 源补 MultiPlatformWindows；FolderPath 158 mobile + 253 PC。→（修复 打标）③ 三轮补齐：漏补 PC 源 89 个（14 LI）→ 补 tag + folder；跨 LI 复用 53 PC（11 LI）→ 打标 + 51 个新 mobile spawn；删除 8 个旧 Common 重复 mobile；新覆盖 19_Stairs_01 等 2 资产。→（补齐 spawn）④ 最终资产态：PC 395 = 253+89+53；Mobile 209 = 158+51；26 LI 目录扫描 0 缺 / 0 串 / 0 错；另有 93 个 __ExternalObjects__ 附带对象（随 actor 一并提交）。→（最终态）⑤ 验证与提交：v5 截图 26/26 通过，silhouette 0.968~1.000；环拍 26/26 无尖峰，osc max 6.2%；P4 CL 1364023：707 文件，305 add / 394 edit / 8 delete。各 LI 计数（Windows 源 / Mobile actor / changed / 轮廓 IoU，按 changed 降序）：11_1A 39.6% / 0.992；16_1A 34.6% / 0.999；01_1B 30.1% / 1.000；17_1A 26.2% / 0.983；21_1A 18.7% / 1.000；20_1A 16.3% / 0.997；22_1A 35.9% / 1.000；14_1A 33.5% / 0.987；20_2A 28.3% / 0.997；09_1A 22.2% / 0.997；03_1A 17.6% / 0.999；13_1A 15.7% / 0.993；10_1A 35.1% / 0.968；02_1A 30.1% / 0.983；02_1B 26.5% / 0.987；10_1C 20.1% / 0.996；10_1B 17.1% / 0.999；18_1A 15.3% / 0.985。全部 26 个 LI 均为 aligned_diff（无 mismatch）。

## 5. 编辑器对比验证：隔离、贴身取景、背景参考差分与 verdict

**结论：编辑器内切到 AndroidVulkan_Preview（Android_High）后，对每个 LI 做「PC 态截图 vs Mobile 态截图」的自动差分：只保留目标 LI 的焦点 actor、Game View 去编辑器元素、按背景参考 mask 算前景轮廓、2px 容差覆盖率 + Sobel 边缘 + changed_ratio 三元判定，26/26 全部对齐（aligned_diff）。**

### 5.1 前置与隔离

- **预览平台**：先切 `AndroidVulkan_Preview` + `Android_High`（`AndroidVulkan_Preview` 是高画质 Vulkan 预览 profile，实际渲染管线与移动端 High 档一致）；之后所有切标签、截图、环拍都在这套 profile 下进行。
- **换入目标 LI**：pin + edit LI；嵌套 LI 只编辑顶层祖先 LI，在顶层 level 内找到目标子 LI 容器 actor（`_target_child_actor`，`platform_preview_compare.py:258`），只保留它和环境光类可见，跳过 chain 里的 LevelInstance label（`platform_preview_compare.py:383`、`platform_preview_compare.py:391`）与祖先容器；顶层 LI 用 `--isolate-scope tagged`，只保留带 MultiPlatform* tag 的 actor（`_is_platform_tagged`，`platform_preview_compare.py:248`；`_focus_actors`，`platform_preview_compare.py:290`）。多实例时 `_find_chain`（`platform_preview_compare.py:141`）选最短 chain（顶层实例优先）。
- **隔离实现**：`_apply_isolation`（`platform_preview_compare.py:373`）用 `set_is_temporarily_hidden_in_editor` 隐藏 LI 之外和 focus 以外的 actor；保留 `_is_env_actor`（`platform_preview_compare.py:393`）命中的环境光/天光/雾/后处理类，避免拍黑或天空异常；切到 Mobile 态后重新施加隔离（`compare_poll` 内的 `newly_hidden`，`platform_preview_compare.py:768`），隐藏 Mobile-only 的天空模型。
- **Game View**：`compare_prepare` 调 `editor_set_game_view(True)`（`platform_preview_compare.py:534`），截图中不再有线框、坐标轴、sprites；`compare_cleanup`（`platform_preview_compare.py:786`）/ `compare_cleanup_poll`（`platform_preview_compare.py:831`）还原显隐、切回原 tag、commit discard、unpin、还原 Game View。
- **相机与取景**：`_frame_camera`（`platform_preview_compare.py:334`）按 focus 包围盒 + side45 预设 + padding 1.0（af=1.683 修正 16:9）；`_fit_distance`（`platform_preview_compare.py:227`）预算距离；autofit 循环（`platform_preview_compare_cli.py:279`）先隐藏 focus 拍纯背景 `_bg.png`，求前景 bbox（`_fg_bbox`，`platform_preview_compare_cli.py:153`，阈值 |im-bg|>20），按阻尼 `ratio = maxf / fit_target`（`platform_preview_compare_cli.py:298`）、`zoom = clamp(ratio**0.45)`（`platform_preview_compare_cli.py:305`）、pan 半量（`platform_preview_compare_cli.py:306`）调 `compare_adjust_camera`（`platform_preview_compare.py:674`），目标内容最大边占视口 0.88，迭代最多 7 轮；`compare_set_focus_visible`（`platform_preview_compare.py:709`）用于拍纯背景。
- **推帧预热**：每次截图前 `_shoot`（`platform_preview_compare_cli.py:145`）推 12 帧（每帧 0.25s）等曝光/TAA/Lumen 收敛，否则两态亮度差 13~15、changed 高达 81%。

### 5.2 差分指标与 verdict

- **前景 mask**：优先用背景参考 `_bg.png`：`compare_images` 传入 bg_path 后（`platform_preview_diff.py:133`）差值 >20 为前景，避免贴身取景下旧天空行 mask 失效；否则退回 `_silhouette_mask`（`platform_preview_diff.py:37`）。
- **轮廓覆盖率**：`_tolerant_coverage`（`platform_preview_diff.py:74`）用 2px 膨胀（`_dilate`，`platform_preview_diff.py:53`）算 `(M1∩D2 + M2∩D1)/(|M1|+|M2|)`（`platform_preview_diff.py:156`），result 记为 silhouette.iou。
- **边缘对齐**：`_edge_mask`（`platform_preview_diff.py:61`）对灰度图做 Sobel，2px 容差重合度记为 edge.alignment（对复杂造型的轮廓抖动更宽容）。
- **像素差**：|PC − Mobile| > 8 的像素占比记 changed_ratio；structural = max(silhouette, edge)。
- **判定**：`_verdict`（`platform_preview_diff.py:88`）——structural ≥ 0.93 且 changed ≤ 2% → match；structural ≥ 0.93 → aligned_diff（结构对齐、表面材质/光照有差异）；0.85~0.93 → slight_mismatch；< 0.85 → mismatch。

| verdict | 条件 | 含义 |
|---|---|---|
| match | structural≥0.93 且 changed≤2% | 几何与画面都几乎一致 |
| aligned_diff | structural≥0.93 | 几何/位置对齐，像素差集中在表面（材质/光照/合并网格） |
| slight_mismatch | 0.85≤structural<0.93 | 轻微结构偏移，需人工复核 |
| mismatch | structural<0.85 | 结构不一致（缺件/错位） |

### 5.3 v5 全量结果（26 LI）

26/26 LI 全部 ok=True；相位相关全局位移全部 (0,0)；edge alignment 0.743~0.986；silhouette 0.968~1.000；changed 5.35~39.55%；全部 aligned_diff（无 mismatch / slight_mismatch）。色差较大的几个：11_1A 39.55%（sil 0.992）、22_1A 35.91%（0.9996）、10_1A 35.09%（0.9679）、16_1A 34.59%（0.9989）、14_1A 33.51%（0.987）；低差异：29_2A 5.35%（0.9994）、05_1A 7.36%（0.9979）、19_1A 7.98%（0.9993）。Mobile actor 观测计数与改动记录逐项一致（01_1B：6 个 Mobile；05_1A：32 个 Mobile）。

| LI | 类型 | PC actor | Mobile actor | changed | silhouette | verdict |
|---|---|---|---|---|---|---|
| LI_Building_NR_11_1A | 顶层 | 8 | 7 | 39.55% | 0.9924 | aligned_diff |
| LI_Building_NR_22_1A | 顶层 | 6 | 4 | 35.91% | 0.9996 | aligned_diff |
| LI_Building_NR_10_1A | 顶层 | 8 | 6 | 35.09% | 0.9679 | aligned_diff |
| LI_Building_NR_01_1B | 嵌套 | 8 | 6 | 30.11% | 1.0000 | aligned_diff |
| LI_Building_NR_02_1A | 嵌套 | 36 | 19 | 30.15% | 0.9834 | aligned_diff |
| LI_Building_NR_05_1A | 嵌套 | 166 | 32 | 7.36% | 0.9979 | aligned_diff |
| LI_Building_NR_29_2A | 嵌套 | 14 | 8 | 5.35% | 0.9994 | aligned_diff |

**图 5 · 编辑器对比验证流水线（两态截图）+ 360° 环拍流程与闪烁指标**

图 5（编辑器对比验证流水线）：① 预览平台：ensure AndroidVulkan_Preview + Android_High，set_preview_platform_by_name（能力⑦），全部对比/环拍在 Android Vulkan High。→（准备）② prepare + 隔离：Game View(G) 开 editor_set_game_view(True)；pin + edit LI：嵌套时编辑顶层父 LI，只留目标子 LI 容器；顶层 LI 用 --isolate-scope tagged 只保留 MultiPlatform* actor；相机 side45 padding 1.0（包围盒初值）。→（截图）③ PC 态：autofit + 拍图：switch('MultiPlatformWindows') 等 tag 生效 + WP idle + actor 计数稳定 1.5s；autofit：隐藏 focus 拍纯背景→前景 bbox→阻尼 zoom=ratio^0.45 / pan*0.5，目标 max 边 0.88（≤7 轮）；按最终相机拍 _bg.png 纯背景参考图 → warmup 12 帧 → PC 截图。→ ④ Mobile 态：switch('MultiPlatformMobile') → 等稳定；重施隔离（Mobile 独有的 SM_VisionSkyDome 等也隐藏）；warmup 12 帧 → Mobile 截图。→（指标）⑤ 差分与 verdict：前景 mask = |im − _bg| > 20（背景参考 _bg）；silhouette.iou = 2px 容差轮廓覆盖率；edge.alignment = Sobel 2px 容差；changed_ratio = 像素差 >8 占比；structural = max(silhouette, edge)；verdict：structural≥0.93 且 changed≤2% → match；≥0.93 → aligned_diff；0.85~0.93 slight_mismatch；<0.85 mismatch。→ ⑥ 还原与产物：还原显隐 → 切回原 tag → commit discard → unpin → Game View 还原；产物 _pc/_mobile/_bg/_diffmap.png、_panel.png 三拼、_diff.json/_summary.json；26 LI 全量：26/26 ok，26/26 silhouette 可算 0.968~1.000。360° 环拍视频（platform_orbit_video.py，Mobile 态，俯视角 50°）：1) compare_orbit_setup 按 360° 最坏距离定固定半径（elevation 50°；每步 5° 采样）；2) 4 角度实测前景框（隐藏 focus + 距离修正）→ dist_scale=maxf/0.80、center_delta 平均 → compare_orbit_adjust；3) 预转一整圈（36 次 invalidate 无截图）+ 第 0 帧预热 6 帧 → 再捕获 36 帧（每帧 10°，2 次 invalidate）；4) 编码：仓库 Tools/FFmpegAction/ffmpeg.exe → libx264（宽 1175/1569 奇数需 pad=ceil(iw/2)*2 补偶数）+ 9 宫格 contact sheet；5) 指标：帧差 mean/max（剔除首尾接缝 wrap_diff 单独记）、spike_frames（>中位数 1.8×）、osc_ratio（连续 3 帧亮暗反转像素占比）。结果：26/26 环拍成功（36 帧/12fps，0.8~1.9MB mp4）；剔除 wrap 后 spike 0，osc mean 1.4~4.4%，max 6.2% —— 未见成片闪烁。

## 6. 360° 环拍视频与闪烁检查

**结论：在 Mobile 态（MultiPlatformMobile 预览平台）下用固定半径俯拍 360°、每 10° 一帧共 36 帧（12fps，约 3 秒一圈），对帧差与连续帧亮暗反转做统计：26/26 LI 剔除首尾接缝后无帧差尖峰（spike_frames=0），osc_ratio 均值 1.42%~4.41%、单帧最大 6.20%，未见成片闪烁。**

- **取景**：`compare_orbit_setup`（`platform_preview_compare.py:853`）按 360° 最坏距离（每 5° 采样，`platform_preview_compare.py:863`）定固定半径，俯视角 50°、FOV 90°；随后 4 个角度（0°/90°/180°/270°，`platform_orbit_video.py:173`）隐藏 focus 实测前景框，按「最大前景占比 0.80」求距离修正与中心偏移，经 `compare_orbit_adjust`（`platform_preview_compare.py:894`）落定；之后每帧由 `compare_orbit_frame`（`platform_preview_compare.py:877`）推进。
- **预转一圈**：先 36 次 invalidate 无截图（`platform_orbit_video.py:219`）让 TAA/曝光/流送进入稳定态，再对第 0 帧预热 6 帧，然后捕获 36 帧（`platform_orbit_video.py:229`），每帧 2 次 invalidate。
- **编码**：`find_ffmpeg`（`platform_orbit_video.py:37`）定位仓库 `Tools/FFmpegAction/ffmpeg.exe`；`encode_mp4`（`platform_orbit_video.py:48`）用 libx264，因 1175/1569 宽为奇数需 `pad=ceil(iw/2)*2:ceil(ih/2)*2`（`platform_orbit_video.py:51`）；另生成 9 宫格 contact sheet（`make_contact_sheet`，`platform_orbit_video.py:101`）。
- **指标**：`analyze_frames`（`platform_orbit_video.py:60`）逐帧帧差；osc_ratio 统计连续 3 帧「亮→暗→亮 / 暗→亮→暗」反转像素占比（`platform_orbit_video.py:84`）；spike 定义为帧差 > 中位数 1.8×（`platform_orbit_video.py:87`）。
- **首尾接缝处理**：frame 35 → frame 0 的帧差包含 36 秒绕圈期间曝光/光照的缓慢漂移，不是闪烁；`orbit_postprocess.py:11` 的 `post()` 把 wrap 接缝从 spike/osc 统计中剔除，单独记 `wrap_diff`（`orbit_postprocess.py:22`），spike 只用非接缝帧算（`orbit_postprocess.py:20`）。

全量结果：26/26 环拍成功，mp4 0.8~1.9MB（36 帧、12fps），contact sheet 26 张；spike_frames 全为空（0 个尖峰）；osc_ratio 均值 1.42%~4.41%，单帧最大 6.20%（17_1A）；首尾接缝 wrap_diff 5.0~25.2（非闪烁）。示例 01_1B：帧差 mean 11.91、max 13.25（非接缝）、osc mean 0.03463 / max 0.0451、wrap_diff 17.55。

**图 6 · 26 个 LI 的 v5 截图指标散点（changed vs 轮廓 IoU）与 360° 环拍/提交汇总**

图 6（验证指标分布与汇总）：散点图 x=changed（像素差>8 占比，5.35~39.55%，坐标 0~45%），y=轮廓 IoU（0.968~1.000，坐标 0.92~1.01）；全部 26 个点均为 aligned_diff（0 mismatch）；红色虚线 structural 阈值 0.93（数据全部 ≥0.968）；黄色虚线 changed 2%（全部点在其右侧，说明都存在表面材质/光照差异，但结构对齐）；标注点：29_2A (5.3%, 0.999)、05_1A (7.4%, 0.998)、13_1B (12.7%, 0.994)、01_1B (30.1%, 1.000)、10_1A (35.1%, 0.968)、11_1A (39.6%, 0.992)。汇总数字：v5 截图 26/26 成功，轮廓 IoU 0.968~1.000，changed 5.35~39.55%，全部 aligned_diff（无 mismatch / slight_mismatch），相位相关全局位移全部 (0,0)，Mobile 计数 == 改动记录，取景内容最大边占视口 85~88%、居中无裁切（autofit 7 iters）；360° 环拍 26/26 成功，俯视角 50°、36 帧（每帧 10°）、12fps、mp4 0.8~1.9MB，剔除首尾接缝后 spike_frames = 0（26 个 LI），osc_ratio 均值 1.42%~4.41%、单帧最大 6.20%（17_1A），首尾接缝 wrap_diff 略高（5.0~25.2）来自 36s 一圈的曝光/光照缓慢漂移，非闪烁；P4 提交 CL 1364023：707 文件 = 305 add / 394 edit / 8 delete，305 add = 208 mobile actor + 93 __ExternalObjects__ + 4 MPSC 工具，394 edit = 390 外部 actor + 2 MPSC + 2 PreviewPlatformScriptLibrary，8 delete = 旧 Common 路径重复 mobile actor（19_1A×1 + 20/21/22/29_2A×7）。

## 7. 对比：嵌套 LI 的两种隔离方式

**结论：嵌套 LI 只有「编辑顶层父 LI + 只保留目标子 LI 容器」一种做法能拍出只含目标建筑的画面；编辑子 LI 时父 POI 由顶层父容器代理渲染，隐藏父级 actor 不生效，隐藏顶层容器又会级联隐藏子 LI。**

| 维度 | A · 编辑目标子 LI（旧法） | B · 编辑顶层父 LI，只保留目标子 LI 容器（最终口径） |
|---|---|---|
| 编辑对象 | 子 LI 自身（edit_level_instance(child)） | 顶层祖先 LI（pin + edit） |
| 渲染代理 | 父 POI 整座内容（1689 actors）仍由顶层 LI 容器代理渲染 | 只显示目标子 LI 容器，其余父级 actor / 兄弟 LI / 外部世界隐藏 |
| 隐藏父级 actor | 不生效（父内容由顶层 LI 代理渲染） | 不需要——父级其余 actor 直接隐藏即可 |
| 隐藏顶层容器 | 子 LI 一起隐藏（隐藏标记沿父链继承）→ 拍空 | 不隐藏容器（跳过 chain 中的 LevelInstance label） |
| 背景 | 整座 POI 城市铺满画面，01_1B 8 PC 只看得到局部屋顶 | 只剩目标建筑 + 天空 |
| 轮廓 mask | 前景占比 >45%，与天空背景混合 → 轮廓不可算（None） | 前景 mask 可算；26/26 silhouette 0.968~1.000 |
| 改后验证结果 | 旧法改用 edge.alignment 兜底，无法判断「只显示目标 LI」 | 26/26 均能算 silhouette，全部 aligned_diff |

**图 7 · 嵌套 LI 两种隔离方式对比：A 编辑子 LI 被父 POI 铺满；B 编辑顶层父 LI 只保留目标子 LI 容器**

图 7（嵌套 LI 隔离对比）：A · 编辑子 LI（LI 嵌套父 POI 时）：编辑目标子 LI（edit_level_instance(child)；get_editing_level_instance_actor() = 子 LI；inner actors = 子 LI 1212 个）→（容器）渲染代理 = 顶层父 LI 容器（父 POI 整座内容 1689 actors 仍被代理渲染；隐藏父级 actor 不生效；隐藏顶层容器→子 LI 也被级联隐藏）。实测（LI_Building_NR_01_1B，嵌套于 L_NR_POI12_C_Art）：顶层父 LI level 1689 actors（1400 SM + 241 灯光/其它 + 6 子 LI 容器）；隐藏父级 actor 不生效；隐藏顶层 LI 容器：子 LI 一起隐藏（隐藏标记沿父链继承）→ 拍空；结果画面 = 整座 POI 城市铺满 → 轮廓 IoU 无法计算（None）；旧法改用 edge.alignment 兜底，无法判断「只显示目标 LI」。B · 编辑顶层父 LI，只保留目标子 LI 容器（最终隔离口径）：编辑顶层父 LI（pin + edit 顶层祖先 LI；父 level 内找目标子 LI 容器，chain 末项 label）→ 只保留 1 个容器（keep = 目标子 LI 容器 ∪ 环境光/天光类；其余全隐藏）→ 子 LI 内容（1204 untagged 随 LI 显示 + 8 Windows / 6 Mobile（按平台过滤切换））。实现（platform_preview_compare.py）：_target_child_actor(ed) 在顶层 LI level 里按 chain 末项 label 找子 LI 容器（platform_preview_compare.py:258）；_focus_actors(ed)：嵌套时 focus=[目标子 LI 容器]，顶层时 focus=带 MultiPlatform* tag actor（platform_preview_compare.py:290）；_apply_isolation：keep=focus 路径+ed；跳过 chain 里的 LevelInstance label（祖先容器不隐藏）+ 环境光类（platform_preview_compare.py:373、platform_preview_compare.py:383、platform_preview_compare.py:391）；相机 _li_bounds/focus 包围盒 + padding 1.0 + autofit（platform_preview_compare.py:227、platform_preview_compare.py:334）；结果画面只剩目标建筑 + 天空；26/26 silhouette 可算 0.968~1.000。结论：嵌套 LI 必须「编辑顶层父 LI + 只保留目标子 LI 容器」——A 的两种隐藏方式都不成立（父内容代理渲染 / 祖先隐藏级联）；B 的做法使画面对比真正聚焦于目标 LI 的平台资产；顶层 LI（chain 长度 1）则使用 tagged focus。

## 8. 工具链改动与引擎脚本接口

**结论：本次提交包含两部分工具链代码——引擎侧只加了 Preview Platform Tag 的 Python/控制台脚本接口（2 文件 edit，不改变引擎原有行为）；项目侧新增/增强了 MPSC 对齐工具与编辑器对比验证脚本（随 CL 1364023 一并提交）。**

| CL 1364023 文件构成 | 数量 | 说明 |
|---|---|---|
| add · ExternalActors | 208 | 新 spawn 的 Mobile actor（含 158 首轮 + 51 跨 LI，扣除合并/调整后 208） |
| add · ExternalObjects | 93 | 新 actor 的附带外部对象 |
| add · MPSC | 4 | multiplatform_alignment.py / multiplatform_candidates.py / MPSCScriptLibrary.h / MPSCScriptLibrary.cpp |
| edit · ExternalActors | 390 | PC 源 actor 打标 + folder；已有 Mobile actor 修 tag / transform / folder / 删除前的修改 |
| edit · MPSC | 2 | MPSCUtilHelpFunc.h / MPSCUtilHelpFunc.cpp（脚本化对话框抑制等） |
| edit · PreviewPlatformScriptLibrary | 2 | PreviewPlatformScriptLibrary.h / .cpp（Set/GetPreviewPlatformTag + 控制台命令） |
| delete · ExternalActors | 8 | 旧 Common 路径重复 mobile actor（19_1A×1 + 20_1A×1 + 20_2A×1 + 21_1A×2 + 22_1A×2 + 29_2A×1） |
| 合计 | 707 | 305 add / 394 edit / 8 delete |

### 8.1 引擎侧改动（Engine ZXB）

- `PreviewPlatformScriptLibrary.h`：新增 `SetPreviewPlatformTag(FName PlatformTag)`（`PreviewPlatformScriptLibrary.h:73`）与 `GetPreviewPlatformTag()`（`PreviewPlatformScriptLibrary.h:77`），均在 `#pragma region Engine ZXB` 内。
- `PreviewPlatformScriptLibrary.cpp`：`SetPreviewPlatformTag`（`PreviewPlatformScriptLibrary.cpp:170`）校验 tag 合法性（`PLATFORM_TAGS` 列表）后通过 `FTSTicker::GetCoreTicker().AddTicker` 延迟调用 `GEditor->SetPreviewPlatformTag`（`PreviewPlatformScriptLibrary.cpp:185`）；`GetPreviewPlatformTag`（`PreviewPlatformScriptLibrary.cpp:192`）返回 `GetGlobalCookSupportPlatform().ToString()`；`FAutoConsoleCommand` 注册 `wp.editor.previewplatformtag`（`PreviewPlatformScriptLibrary.cpp:198`）。
- **为什么延迟**：在 LI 编辑态或 WP loading context 内同步调用 `SetPreviewPlatformTag` 会广播 `PreviewPlatformChanged` 触发 WP 重载，可能命中 loading context 断言；延迟到下一 core tick 后执行，实测切换稳定且编辑会话不中断。

### 8.2 Skill 脚本（能力⑲）

| 脚本 | 职责 | 关键入口 |
|---|---|---|
| platform_preview_compare.py | 编辑器侧被调脚本：LI 隔离、相机取景/调整、平台切换/轮询、环拍 | `compare_prepare`（platform_preview_compare.py:523）、`compare_poll`（platform_preview_compare.py:746）、`compare_switch`（platform_preview_compare.py:724）、`compare_orbit_setup`（platform_preview_compare.py:853） |
| platform_preview_compare_cli.py | 外部 CLI：桥接 MCP、autofit 贴身取景、拍 PC/_bg/Mobile、清理、调用差分 | `Bridge`（platform_preview_compare_cli.py:35）、`main`（platform_preview_compare_cli.py:178） |
| platform_preview_diff.py | 差分与 verdict：轮廓容差覆盖率、Sobel 边缘、changed_ratio | `compare_images`（platform_preview_diff.py:106）、`_verdict`（platform_preview_diff.py:88） |
| platform_orbit_video.py | 360° 环拍：取景拟合、预转、36 帧捕获、ffmpeg 编码、闪烁指标、contact sheet | `main`（platform_orbit_video.py:117）、`analyze_frames`（platform_orbit_video.py:60） |
| orbit_postprocess.py | 环拍指标后处理：剔除首尾接缝、单独记 wrap_diff | `post`（orbit_postprocess.py:11） |

产物目录：`D:/GR_DevTest/Saved/Screenshots/platform_compare/check_all_v5/<LI>/`（每个 LI 的 `_pc.png`、`_mobile.png`、`_bg.png`、`_diffmap.png`、`_panel.png`、`_diff.json`、`_summary.json`）；报告素材 `D:/GR_DevTest/Saved/Screenshots/platform_compare/report/`（`img/*.jpg` 三拼图、`orbit/*.mp4|json|contact.jpg`、`rows.json`、`report.html`）。

## 9. 边界、已知问题与复现方式

- **未处理的 3 个 LI 目录**：`GB_Building_NR_26_1A`（326 actor，0 tag）、`LI_NR_Building_29_2A`（1 actor，0 tag）、`LI_Building_NR_22_2A`（260 actor，7 Windows / 2 Mobile）——不被 NeoRing 主世界任何地图/LI 引用（全 Content 1,028,388 个 uasset/umap 扫描，22_2A 唯一外部命中是补丁清单 Chunk1_Content.uasset），不属于「NeoRing 用到的 LevelInstance」，未处理。
- **13_1A_01 / 13_1A_02**：LI 内无 PC actor（PC 源资产缺失），对应 4 个 mobile 中 2 个无 PC 源被删；相关位置用建筑锚点兜底。
- **bounds 求解余 5 个 mobile**：10_1B/10_1C 的 Indoor/Decal 等 5 个 bounds 不可解（合并网格内部件或 bounds 不在同 key 组），靠命名/目录与对应 PC 集绑定（10_1B/10_1C 的 2 间 10_1A kit 房间并集误差 ~50uu，actor transform 设 identity）。
- **PC 计数口径**：`rows.json` 的 `pc` 是比对时 LI 内观测到的 Windows-tag actor 数（含 LI 原先就有的 Windows 源），总和 426 ≥ 本次处理集合 395；Mobile 观测值与本次 209 逐一对应（01_1B=6，05_1A=32）。
- **环拍接缝**：wrap_diff（5.0~25.2）来自 36 秒一圈期间曝光/光照缓慢漂移，已单独记录，不计入 spike/osc 闪烁指标。
- **编辑器批量稳定性**：连续跑多个大 LI 后视口可能冻结（截图 md5 不变、内存 5-7GB），需重启编辑器；环拍分 4 批（每批 6-7 个 LI）各批前重启。批量脚本 Bridge 已改 HTTP keep-alive 避免 WinError 10055。
- **源码基线**：引用行号对齐本地 `D:/GR_DevTest/UE5EA`（UE 5.5.4 fork，++GR+DevTest）与 `C:/Users/djangozhang/.tclaude/skills/` 下 2026-12-20 态脚本；若源码/脚本再变化需按内容重新核对行号。

**复现步骤**：

```
# 1) 单个 LI 两态截图 + autofit + 差分（编辑器需先打开 NeoRing、切 AndroidVulkan_Preview）
python -X utf8 C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/platform_preview_compare_cli.py \\
  --li LI_Building_NR_01_1B --platform AndroidVulkan_Preview --profile Android_High \\
  --out D:/GR_DevTest/Saved/Screenshots/platform_compare/check_all_v5/LI_Building_NR_01_1B

# 2) 360° 环拍（Mobile 态，俯视角 50°，36 帧，12fps）
python -X utf8 C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/platform_orbit_video.py \\
  --li LI_Building_NR_01_1B --elevation 50 --frames 36 --fps 12 \\
  --out D:/GR_DevTest/Saved/Screenshots/platform_compare/report/orbit

# 3) 环拍指标后处理（剔除首尾接缝）
python -X utf8 D:/GR_DevTest/.planning/2026-12-20-platform-preview-compare/orbit_postprocess.py

# 4) 平台标签脚本/控制台
python: unreal.PreviewPlatformScriptLibrary.set_preview_platform_tag("MultiPlatformMobile")
console: wp.editor.previewplatformtag MultiPlatformMobile
```

更详细的能力说明与 Pitfalls 见 skill `C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/SKILL.md` 能力⑲ 与 `C:/Users/djangozhang/.tclaude/skills/装饰物处理专家/SKILL.md` 能力⑨。

## 10. 参考资料

- 平台过滤与脚本接口：`Engine.h:29`、`Engine.h:30`、`Engine.h:31`、`LevelEditorActions.h:33`、`CoreGlobals.cpp:214`、`CoreGlobals.cpp:216`、`EditorEngine.h:3144`、`EditorEngine.cpp:6307`、`EditorEngine.cpp:6310`、`EditorEngine.cpp:6311`、`LevelEditorActions.cpp:867`、`LevelEditorActions.cpp:871`、`WorldPartitionActorDesc.cpp:853`、`WorldPartitionStreamingGeneration.cpp:799`、`WorldPartitionStreamingGeneration.cpp:809`、`WorldPartitionStreamingGeneration.cpp:821`、`WorldPartitionStreamingGeneration.cpp:824`、`WorldPartitionStreamingGeneration.cpp:838`、`WorldPartitionStreamingGeneration.cpp:923`、`WorldPartitionActorLoaderInterface.cpp:190`、`WorldPartitionActorLoaderInterface.cpp:202`、`WorldPartitionActorLoaderInterface.cpp:399`、`WorldPartitionActorLoaderInterface.cpp:655`、`WorldPartitionActorLoaderInterface.cpp:671`、`PreviewPlatformScriptLibrary.h:73`、`PreviewPlatformScriptLibrary.h:77`、`PreviewPlatformScriptLibrary.cpp:170`、`PreviewPlatformScriptLibrary.cpp:185`、`PreviewPlatformScriptLibrary.cpp:192`、`PreviewPlatformScriptLibrary.cpp:198`。
- Game View：`LevelViewportActions.cpp:39`、`LevelEditorSubsystem.cpp:262`、`LevelEditorSubsystem.cpp:274`、`EditorViewportClient.cpp:6489`。
- 对齐/候选工具：`multiplatform_candidates.py:128`、`multiplatform_candidates.py:299`、`multiplatform_candidates.py:312`、`multiplatform_candidates.py:340`、`multiplatform_alignment.py:88`、`multiplatform_alignment.py:126`、`multiplatform_alignment.py:174`、`multiplatform_alignment.py:184`、`multiplatform_alignment.py:194`、`MPSCUtilHelpFunc.cpp:553`、`MPSCUtilHelpFunc.cpp:581`。
- 对比验证脚本：`platform_preview_compare.py:141`、`platform_preview_compare.py:227`、`platform_preview_compare.py:248`、`platform_preview_compare.py:258`、`platform_preview_compare.py:277`、`platform_preview_compare.py:290`、`platform_preview_compare.py:334`、`platform_preview_compare.py:373`、`platform_preview_compare.py:383`、`platform_preview_compare.py:391`、`platform_preview_compare.py:393`、`platform_preview_compare.py:417`、`platform_preview_compare.py:523`、`platform_preview_compare.py:534`、`platform_preview_compare.py:674`、`platform_preview_compare.py:709`、`platform_preview_compare.py:724`、`platform_preview_compare.py:746`、`platform_preview_compare.py:768`、`platform_preview_compare.py:786`、`platform_preview_compare.py:831`、`platform_preview_compare.py:853`、`platform_preview_compare.py:863`、`platform_preview_compare.py:877`、`platform_preview_compare.py:894`；`platform_preview_compare_cli.py:35`、`platform_preview_compare_cli.py:145`、`platform_preview_compare_cli.py:153`、`platform_preview_compare_cli.py:178`、`platform_preview_compare_cli.py:279`、`platform_preview_compare_cli.py:298`、`platform_preview_compare_cli.py:305`、`platform_preview_compare_cli.py:306`、`platform_preview_compare_cli.py:327`、`platform_preview_compare_cli.py:373`；`platform_preview_diff.py:37`、`platform_preview_diff.py:53`、`platform_preview_diff.py:61`、`platform_preview_diff.py:74`、`platform_preview_diff.py:88`、`platform_preview_diff.py:106`、`platform_preview_diff.py:133`、`platform_preview_diff.py:156`；`platform_orbit_video.py:37`、`platform_orbit_video.py:48`、`platform_orbit_video.py:51`、`platform_orbit_video.py:60`、`platform_orbit_video.py:84`、`platform_orbit_video.py:87`、`platform_orbit_video.py:92`、`platform_orbit_video.py:101`、`platform_orbit_video.py:117`、`platform_orbit_video.py:162`、`platform_orbit_video.py:173`、`platform_orbit_video.py:219`、`platform_orbit_video.py:229`、`platform_orbit_video.py:246`。
- 数据与明细：`D:/GR_DevTest/.planning/2026-12-18-mobile-multiplatform-ai-interface/`（folder_updates.json、missed_pc_actors.json、cross_li_jobs.json、cross_li_new_mobile_pkgs.json、final_updates.json、tag_final_audit.json、findings.md、progress.md）；`D:/GR_DevTest/.planning/2026-12-20-platform-preview-compare/`（batch_check_all.py、batch_orbit.py、orbit_postprocess.py、make_report.py、submit_final.py、findings.md、progress.md）；`D:/GR_DevTest/Saved/Screenshots/platform_compare/`（check_all_v5、report/rows.json、report/orbit/）。
- 飞书文档《双端场景创建流程总述》：https://sarosgame.feishu.cn/wiki/Kj5Kwr9oli3bgHkG4YIcmxELnKd ；本次验证报告：https://sarosgame.feishu.cn/docx/IDb7dkJOco1r7IxRI1AcpSbInyg
