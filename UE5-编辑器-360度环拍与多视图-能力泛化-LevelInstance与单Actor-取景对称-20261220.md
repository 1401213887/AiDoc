# UE5 编辑器 360° 环拍与标准多视图截图：LevelInstance / 单 Actor 泛化能力与取景对称（2026-12-20）

对象：S1Game（UE5.5.4 GR fork）编辑器内对 LevelInstance / 单个 Actor 做 360° 环拍录像与标准多视图截图的能力。工具链：`orbit_video.py`（宿主 CLI）、`orbit_capture.py`（单 Actor UE 侧）、`platform_preview_compare.py`（LI 复用 ⑲ 的平台过滤/隔离/取景）；挂 ZXBUnrealEditorDebug 能力⑳。

一句话结论：**360° 环拍从「LevelInstance 专用」泛化为「顶层 LI / 嵌套 LI / 主世界单 Actor / LI 内单 Actor」四种目标通用；默认只录干净环拍 + 俯/正/后/左/右五视图截图与视角短视频，闪烁分析（--analyze）与前景拟合（--view-autofit）都是可选附加项。取景用容器/焦点统一包围盒保证对称，「远」是整片合并 mesh 的 bounds 本质而非 bug。** 2026-12-20 在 NeoRing 四个用例实测通过。

## 1. 结论与交付清单

**结论：能力已泛化并落地到 skill，四个目标类型全部实测通过；取景对称（容器/焦点统一包围盒），环拍与闪烁分析解耦，多视图/短视频默认输出。**

| 交付项 | 内容 | 位置 |
|---|---|---|
| 通用环拍 CLI | `orbit_video.py --li <LI>` / `--actor <label>` / `--li <LI> --actor <label>`，统一产物 mp4 + contact sheet + JSON | C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/ |
| 单 Actor UE 侧 | `orbit_capture.py`：目标查找、隔离、包围盒、环绕相机、平台 tag 切换、cleanup | 同上 |
| LI 复用 | `platform_preview_compare.py` 新增标准视角 `compare_view_set/frame/adjust` + cleanup 补 `_restore_touched_hidden` | 同上 |
| skill 文档 | ZXBUnrealEditorDebug 能力⑳、装饰物处理专家 能力⑩、decoration-cull-expert 别名 | C:/Users/djangozhang/.tclaude/skills/ |
| 验证 | NeoRing 四用例：顶层 LI 11_1A / 嵌套 LI 01_1B / 主世界 Actor Building_23 / LI 内 Actor WeaponCase_7 | D:/GR_DevTest/Saved/Screenshots/orbit_video_report_v3/ |

| 指标 / 事实 | 数值 |
|---|---|
| 目标类型 | 4 种：顶层 LI、嵌套 LI、主世界单 Actor、LI 内单 Actor |
| 环拍 | 默认 36 帧 / 12fps 干净 mp4 + 9 宫格；`--analyze` 才输出闪烁指标 |
| 标准多视图 | 默认 `--views all` = top/front/back/left/right，五张全分辨率 PNG + 3 列拼图 |
| 视角短视频 | 每视角 18 帧 / 12fps（水平 ±15° 摆动、俯视 roll 360° 转台）；`--no-view-videos` 可关 |
| 01_1B 五视图（对称） | center=(-54996,47929,1263)，dist 17212，五个视角一致 |
| 「远」的本质 | 整片合并 mesh bounds 覆盖 ~90m footprint（extent 8000~9000，Z 仅 500~1000） |

**图 1 · 全景数据流：目标类型 → 取景 → 环拍/多视图/短视频 → 可选分析**

图 1（全景数据流）：目标类型（顶层 LI / 嵌套 LI / 单 Actor）→ 取景（对称，容器/焦点统一包围盒 _li_bounds；单 Actor 精确 bounds）→ 三种产物（360° 环拍 mp4 + 9 宫格、五视图截图 + 3 列拼图、每视角短视频 18 帧/12fps）→ 可选分析（--analyze 才算闪烁指标，wrap_diff/spike_frames/osc_ratio）。360° 环拍流程：compare_orbit_setup 按 360° 最坏距离定固定半径（俯视角 50°、每 5° 采样）；4 角度实测前景框 → dist_scale/center_delta 修正（目标 max 边 80%）；预转一整圈 + 第 0 帧预热 → 逐帧 invalidate ×2 + 截图 → ffmpeg 编 mp4；指标（仅 --analyze）：帧差 mean/max、spike、osc、wrap_diff。标准多视图流程：compare_view_set / actor_orbit_set_view 放相机到 top/front/back/left/right；视角短视频水平四视图 ±15° 正弦摆动、俯视 roll 360° 转台；--views-only 只拍多视图、--no-view-videos 关视角视频；--view-autofit 可选前景拟合（默认关）。命令：orbit_video.py --li <LI> | --actor <label> → <prefix>_<state>_360.mp4 / _view_<v>.png / _view_<v>.mp4 / _360.json。

## 2. 能力概览：四种目标与三种产物

**结论：一个 CLI（`orbit_video.py`）覆盖四种目标，默认只做干净的环拍与多视图，不绑定闪烁分析；环拍是环拍，闪烁分析是可选附加项。**

| 目标 | 参数 | 取景/隔离 | 平台态 |
|---|---|---|---|
| 顶层 LevelInstance | `--li LI_Building_NR_11_1A` | pin+edit 顶层 LI，`--isolate-scope tagged` 只留 MultiPlatform* actor | 默认 mobile |
| 嵌套 LevelInstance | `--li LI_Building_NR_01_1B` | edit 顶层父 LI，只保留目标子 LI 容器 actor（⑲ 隔离口径） | 默认 mobile |
| 主世界单 Actor | `--actor SM_NR_Vision_Building_23` | `orbit_capture.actor_orbit_prepare` 隔离其余 Actor（保留环境光类） | 默认 current |
| LI 内单 Actor | `--li LI_Building_NR_11_1A --actor SM_WeaponCase_7` | 先进 LI 编辑态，再在 inner actors 里找目标 | 默认 current |

- **干净环拍**：默认只录 360° mp4 + 9 宫格 + 拍摄元数据 JSON（`target_kind/orbit/orbit_fit/views/cleanup`），JSON 不含 `metrics`；`--analyze` 才计算帧差/亮暗反转/spike/wrap_diff。
- **标准多视图**：默认 `--views all` 拍 top/front/back/left/right 五视图，出五张 PNG + 3 列拼图；`--views-only` 只拍多视图不录 360 mp4。
- **视角短视频**：默认每视角另录一段 mp4（水平 ±15° 摆动、俯视 roll 360° 转台）；`--no-view-videos` 关。
- **预览平台**：LI 模式默认 `--state mobile`（走 MultiPlatformMobile 过滤态）；单 Actor 默认 `--state current` 不切平台。

## 3. 取景与包围盒：对称取景与「整片合并 mesh」的 bounds 本质

**结论：标准视图用容器/焦点统一包围盒（`_li_bounds`）取景保证对称；「远」的根因是这些建筑是「整片合并成一个 mesh」，其 bounds 覆盖整个建筑区 footprint，不是取景 bug。**

### 3.1 对称取景

- LI 模式取景中心统一走 `_li_bounds`（`platform_preview_compare.py:307`）：它取 `_focus_actors`（`platform_preview_compare.py:290`）的并集——嵌套 LI 时焦点是「目标子 LI 容器 actor」（含内部 untagged 道具），顶层 LI 时是带 MultiPlatform* tag 的建筑 actor。
- 嵌套 LI 的容器 AABB 之所以对称：它包含 1204 个 untagged 道具，道具均匀散布，把中心拉回建筑群几何中心。
- 单 Actor 模式用 `actor_orbit_prepare`（`orbit_capture.py:225`）里 `_bounds_of`（`orbit_capture.py:185`）的目标 bounds，天然精确对称。

### 3.2 为什么「用 tagged 建筑 Actor 并集」反而不对称

2026-12-20 实测根因：`LI_Building_NR_01_1B` 的 6 个 Mobile 建筑 Actor 世界包围盒中心不一致——`SM_Building_NR_01_1B_01` 在西端 `(-59795,46096)`，其余 5 个在 `(-55086~-55238, 47900~48083)`，西端 mesh 把并集中心往西拉约 100uu，画面就偏了。容器 AABB 含道具才对称。

### 3.3 「远」是整片合并 mesh 的本质

| Actor（01_1B Mobile） | extent (X×Y×Z, cm) |
|---|---|
| SM_Building_NR_01_1A_05 | 8982 × 7568 × 1083 |
| SM_Building_NR_01_1B_Indoor_01 | 8802 × 7434 × 818 |
| SM_Building_NR_01_1B_Indoor_Decal_01 | 8789 × 7426 × 803 |
| SM_Building_NR_01_1A_06 / 01_1B_06 | 8555 × 6718 × 541 |
| SM_Building_NR_01_1B_01 | 3772 × 4708 × 537 |

这些 Mobile 合并网格的 bounds 是「整片建筑区合并」的结果：一个 mesh 覆盖半个 180×150 米的区块（X/Y extent 8000~9000，Z 仅 500~1000，是低矮建筑群/室内层）。所以按真实包围盒取景框出的就是整片，必然远。要看单栋建筑，用 `--actor` 指定单栋（如 `SM_Building_NR_01_1B_01`，extent 3772×4708，正常单栋尺寸）。

**图 2 · 取景包围盒对比：单 Actor 精确 bounds / 整片合并 mesh（远）/ 容器统一包围盒（对称）；以及 tagged 并集不对称的根因**

图 2（取景包围盒）：A 单 Actor 精确 bounds（Building_23 extent 1589×1298×805、WeaponCase_7 101×29×40，取景紧凑居中）；B 整片合并 mesh（Mobile 合并网格 01_1B_Indoor_01 extent 8802×7434×818，覆盖整个建筑区 footprint ~90m，框住整片→远）；C 容器/焦点统一包围盒（_li_bounds 取 _focus_actors 并集，嵌套 LI 含 1204 个 untagged 道具，道具均匀散布→中心回到建筑群中心→对称，最终采用）。为什么 tagged 并集不对称：01_1B 的 6 个 Mobile 建筑 Actor 世界包围盒中心不一致——SM_Building_NR_01_1B_01 在西端 (-59795,46096)，其余 5 个在 (-55086~-55238, 47900~48083)，西端 mesh 把并集中心往西拉约 100uu→画面偏；容器 AABB 含道具所以对称。整片合并 mesh 的 bounds 是合并粒度产物（X/Y 8000~9000，Z 仅 500~1000），取景框住整片必然远，不是取景 bug。结论：标准视图用容器/焦点统一包围盒（对称），--view-autofit 前景拟合默认关（会把 Lightmass 体积纳入前景框偏中心）。

## 4. 标准多视图与视角短视频

**结论：五视图围绕目标包围盒中心，方向定义为 top 正俯视、front=+X、back=-X、right=+Y、left=-Y；每个视角截图 + 一段短视频（水平 ±15° 摆动、俯视 roll 360° 转台）。**

- **方向定义**：`_view_direction`（`platform_preview_compare.py:935`；单 Actor `orbit_capture.py:466`）——top 返回 `(0,0,1)`；front/back/right/left 取 `(+X/-X/+Y/-Y)` 水平单位向量，可加 `--view-yaw-deg` 绕世界 Z 旋转。
- **放相机**：`compare_view_set`（`platform_preview_compare.py:974`）/ `actor_orbit_set_view`（`orbit_capture.py:505`）按包围盒 8 角点反解距离 `_fit_distance`（`platform_preview_compare.py:227`），`need = along + max(o_r/tan_h, o_u/tan_v)`。
- **短视频帧**：`compare_view_frame`（`platform_preview_compare.py:1034`）/ `actor_orbit_view_frame`（`orbit_capture.py:567`）——top 俯视转台（pitch=-90、roll=360°×i/n）；水平四视图 `theta = base_az + sweep_deg × sin(2πi/n)`，默认 ±15°。
- **编码**：`_capture_views`（`orbit_video.py:243`）逐视角截图 + 逐帧录视频，ffmpeg libx264（奇数宽 `pad=ceil(iw/2)*2` 补偶数），9 宫格 `_views_contact_sheet`（`orbit_video.py:220`）。

| 用例 | state | 视图距离 top / front-back / left-right |
|---|---|---|
| LI_Building_NR_11_1A | mobile | 2828 / 2287 / 2287 |
| LI_Building_NR_01_1B（嵌套） | mobile | 17142 / 17212 / 17212 |
| SM_NR_Vision_Building_23 | current | 3654 / 3091 / 3031 |
| SM_WeaponCase_7（LI 内） | current | 220 / 176 / 136 |

**图 3 · 标准多视图方向定义与相机位置（top/front/back/left/right）**

图 3（标准多视图方向）：围绕目标包围盒中心，top=正俯视（+Z，pitch=-90°）、front=+X 侧、back=-X 侧、right=+Y 侧、left=-Y 侧，水平相机与中心同高；水平视图可用 --view-yaw-deg 绕世界 Z 旋转。距离按包围盒 8 角点反解 _fit_distance：need = along + max(o_r/tan_h, o_u/tan_v)，tan_h=tan(fov/2)、tan_v=tan_h/aspect，padding 默认 1.05 留边。视角短视频：top 俯视转台（pitch=-90，roll=360°×i/n）；水平四视图 base_az + sweep_deg×sin(2πi/n)，默认 ±15°。五视图默认全拍（--views all）；--views-only 只出多视图；JSON views.<name> 记录 center/extent/dist/location/rotation。

**图 4 · 视角短视频运动：水平 ±15° 正弦摆动与俯视 roll 360° 转台**

图 4（视角短视频运动）：水平四视图在基准方位做 ±15° 正弦摆动（theta_i = base_az + sweep_deg×sin(2πi/n)，i=0..17，第 0 帧=基准视角）；俯视 top 做 roll 360° 转台（roll_i = 360°×i/n，pitch=-90，俯视中心对准包围盒中心，距离=top 方向反解）。每视角 18 帧/12fps（约 1.5s），ffmpeg libx264 编码（奇数宽 pad=ceil(iw/2)*2 补偶数），逐帧 fNNN.png → <prefix>_<state>_view_<v>.mp4。

## 5. 三个关键坑与修复

**结论：三个坑全部是「跨目标状态污染」或「资产 bounds 本质」两类，都已修复或定位根因；落进代码的坑单列说明。**

| 坑 | 现象 | 根因 | 修复 |
|---|---|---|---|
| 视角视频距离缓存串目标 | 图 5「进入房子中间」/图 6「拉太远」：同一会话连续跑多目标，后一个复用前一个的视角距离 | `_VIEW_VIDEO_CACHE` 是模块级缓存，key 不含目标 center/extent | 缓存改存 `_STATE['view_cams']`（每目标 prepare 清空），key 增加 center/extent |
| 整片合并 mesh bounds 大 | 嵌套 LI 五视图「远」 | Mobile 合并网格 bounds 覆盖整片建筑区 footprint（~90m），是资产合并粒度 | 定位为资产本质；要看单栋用 `--actor` |
| 合并 mesh 中心偏移 → 不对称 | 图 8/10「位置更不对/不对称」 | `SM_Building_NR_01_1B_01` 世界包围盒中心在西端 (-59795)，把 tagged 并集中心拉偏 | 标准视图改回容器/焦点统一包围盒（`_li_bounds`），对称；`--view-autofit` 默认关 |
| cleanup 残留 hidden actor | 切 tag 后原可见 actor 的 hidden 标记随重载保留 | tag 切换卸载 actor 再重载，hidden 标记未还原 | `_restore_touched_hidden`（`platform_preview_compare.py:786`）在 cleanup 时补恢复 |

**「整片合并 mesh 的 bounds 是资产本质」这条是技术债，不是取景能修的**：这些 Mobile 合并网格是「整片建筑区合并成一个 mesh」，bounds 是整片 footprint。要更近需要资产侧重算/重新拆分 bounds，或改看单栋。

**autofit 前景拟合的副作用**：`--view-autofit` 会「隐藏目标拍背景、显示目标拍前景」求像素框，但嵌套 LI 的前景包含 Lightmass 体积/大 decal 等非可见体积，把中心拉偏，所以默认关闭，仅显式开启。

## 6. 工具链与脚本接口

**结论：三脚本分工——`orbit_video.py` 宿主驱动（含编码/指标/多视图/短视频），`orbit_capture.py` 单 Actor UE 侧，`platform_preview_compare.py` LI 复用（平台过滤/隔离/取景）。**

| 脚本 | 职责 | 关键入口 |
|---|---|---|
| orbit_video.py | 宿主 CLI：目标分流、环拍/多视图/短视频、ffmpeg 编码、非接缝指标 | `_run_li`（:343）、`_run_actor`（:433）、`_capture_views`（:243）、`_nonwrap_metrics`（:96） |
| orbit_capture.py | 单 Actor UE 侧：查找/隔离/包围盒/环绕/平台 tag/cleanup | `actor_orbit_prepare`（:225）、`actor_orbit_set_view`（:505）、`actor_orbit_view_frame`（:567）、`actor_orbit_cleanup`（:414） |
| platform_preview_compare.py | LI 复用：pin/edit/隔离/平台切换/标准视角/cleanup | `compare_prepare`（:523）、`_li_bounds`（:307）、`compare_view_set`（:974）、`compare_view_frame`（:1034）、`_restore_touched_hidden`（:786） |

```
# LevelInstance 环拍（默认 state=mobile）
python -X utf8 orbit_video.py --li LI_Building_NR_01_1B --out-dir DIR

# 单个 Actor 环拍（默认 state=current）
python -X utf8 orbit_video.py --actor SM_NR_Vision_Building_23 --out-dir DIR

# LI 内单个 Actor
python -X utf8 orbit_video.py --li LI_Building_NR_11_1A --actor SM_WeaponCase_7 --out-dir DIR

# 只拍五视图（不录 360 mp4）
python -X utf8 orbit_video.py --li LI_Building_NR_11_1A --views-only --out-dir DIR

# 可选：闪烁指标 / 前景拟合
python -X utf8 orbit_video.py --li LI_Building_NR_11_1A --analyze --out-dir DIR
python -X utf8 orbit_video.py --actor SM_Demo --view-autofit --out-dir DIR
```

## 7. 已知问题与边界

- **嵌套 LI「远」**：整片合并 mesh bounds 覆盖 ~90m footprint，标准视图框住整片必然远；看单栋用 `--actor` 指定单栋。
- **`--li` + `--actor` 只在顶层 LI 的直接 inner actors 里查找**；嵌套子 LI 更深层 Actor 需先进入对应子 LI。
- **单 Actor 切平台的风险**：`--state mobile|pc` 时若目标 Actor 标签与所选平台不匹配，会被 WP 卸载导致找不到/不可见。
- **12 帧 smoke 每帧 30°**，`--analyze` 首帧可能报 `spike_frames=[0]`；判断闪烁用默认 36 帧（10°/帧）。
- **`--view-autofit` 前景拟合**：嵌套 LI 会把 Lightmass 体积等非可见体积纳入前景框使中心偏移，默认关。
- **编辑器批量稳定性**：连续跑多个大 LI 后视口可能冻结（截图 md5 不变、内存 5-7GB），需重启编辑器分批跑；Bridge 已改 HTTP keep-alive。

## 8. 参考资料

- 脚本：`orbit_video.py`、`orbit_capture.py`、`platform_preview_compare.py`、`platform_preview_compare_cli.py`（`C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/`）。
- skill：`C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/SKILL.md` 能力⑳；`装饰物处理专家/SKILL.md` 能力⑩。
- 验证数据：`D:/GR_DevTest/Saved/Screenshots/orbit_video_report_v3/`（4 用例 mp4 + 五视图 PNG/拼图 + 视角短视频 + `_360.json`）。
- 前置能力：⑲ 平台资产对比预览（Preview Platform Tag 过滤、嵌套 LI 隔离口径、autofit）、⑰ 遍历场景、⑱ 单 Actor 视觉影响验证。
