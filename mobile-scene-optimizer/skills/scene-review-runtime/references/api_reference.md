# 执行接口与恢复契约

## 版本与运行边界（0.2.1-rc1）

本版是宿主内Agent包，不是独立客户端，不提供独立模型API或Token配置。模型分析由当前宿主完成；包不读取当前宿主的认证文件、额度或Key。公司渠道是否实际启用只能由宿主账户配置/管理员确认，包不能自行证明额度归属。

0.2.1-rc1代码接入完成，身份、名字与frontmatter不变。继承旧版候选筛选＋结构保护，再叠加视觉语义审查，不恢复“深度不变就可删”。新UE现场与新增类型适配尚未验证，代码与离线校验不等于场景验收。

试验driver支持当前已加载AndroidVulkan_Preview编辑上下文；只有筛选candidate、无结构保护/冲突、无缺事实且原执行器门槛通过的普通无碰撞、无Overlap/脚本/未知硬依赖StaticMeshActor可以恢复短editor试藏。eligible维持短试验资格的原意，不是召回或删除批准。六类原生类型的其他成员仅可召回，非StaticMeshActor适配未验证，pending_adapter/只读；有碰撞者pending_functional，不试藏。导航真只标功能待审且原标记保留，不单凭该标记重定义短试验资格；GR临时隐藏setter只改bHiddenEdTemporary和渲染状态，不证明永久删除安全。

准备阶段独立由scene_prepare按用户指定Level资产在当前父世界中加载唯一容器、进入干净LI；不切主地图、不丢弃已有编辑、不加载整图或改过滤。源地图/RuntimeGrid/平台Tag/资产保存/P4写/新增Actor全部禁止。只有用户明确要求保持单一无关未保存内容时可acknowledged_dirty_content；精确dirty集合必须不变，map/ExternalActor/ExternalObject及当前直接Actor/mesh/material依赖不可豁免。选择集在scope外时准备阶段可记录原选择，试验前必须明确调整并负责恢复。

代码复用了ZXB的取景、显隐、差分和帧边界思想，并消解旧冲突：不使用全显恢复，不把小像素比例当可删，不把射线/包围盒入屏当真实可见，不扫描资产文件夹，不以顶点/面积“可剔率”筛删。旧脚本保留不修改，当前包自包含review-only组件。

## 不同运行环境

- `scripts/ue_review_driver.py`：只在UE内Python执行，依赖已连接Unreal编辑器与GR扩展；只标准库+unreal。
- `scripts/review_core.py`：宿主本机Python离线运行，Schema检查仅标准库；基础图像指标需Pillow，⑱分析需Pillow和numpy。
- `scripts/test_review_core.py` / `scripts/test_ue_driver.py` / `scripts/test_actor_framing.py` / `scripts/test_actor_observation.py` / `scripts/test_actor_binding.py`：本机unittest与合成图，执行器mock unreal，不是真场景认证。
- `scripts/example.py`：包级自检入口，检查自身文件及是否意外包含模型HTTP/凭据调用；不操作UE。
- `assets/example_asset.txt`：运行模式和限制声明，不是脚本或模型输入指令。

## 候选筛选API与只读计数

`scripts/candidate_screening.py`只依赖标准库，不导入unreal、不操作Actor，不授予试藏或删除权限。准确公开API为`evaluate(record)`、`summarize(records)`；policy_version为decoration-screening-v1，不是专家包版本号。

`evaluate(record)`接收详细record字典：class、spatially_loaded（bool/None）、extent（三轴世界cm半尺寸）、label、components（读取mesh对象basename）、tags、grid、hidden及primitive_components。driver的describe真实读取并评估；primitive_components覆盖全部Primitive，每项含component/collision/overlap/navigation_flag。未知不补False/0。grid的Python None或字段缺失均为未知，missing_facts含grid；原生FName空值实际读成字符串"None"或空字符串才是有效读取，禁止把Python None转成"None"冒充无grid。

- 原生类型精确为StaticMeshActor、SpotLight、RectLight、PointLight、NiagaraActor、DecalActor。spatially_loaded=false或已知非原生类型为not_candidate；空间加载/类型未知为unknown，不能当成合格执行对象。
- 三个独立召回分支是no_primitive_or_no_collision、small_collidable_bounds、decoration_name；三值逻辑True/False/None，已知命中仍可保留召回线索，但missing_facts不为空阻止执行。dimensions_cm=2*extent；有碰撞尺寸分支要求三维整尺寸均严格<150cm，等于150cm不命中，不用半尺寸比较。所有有碰撞者即使命中名称或尺寸分支仍pending_functional，不试藏。
- 仅label与components[].mesh对象basename参与名称词匹配，不看资产目录。DECAL/CABLE/TREE/BUSH/FENCE/RIPPLE/ROAD/ROADBLOCK仅召回；ROADBLOCK无碰撞也加入functional待审，不自动试藏。tags不是结构豁免，未知标签/功能事实不得放行。
- WALL/GROUND/FLOOR/CEILING/INWALL/STAIR/PLATFORM/BUILDING/MERGED/CLIFF/BASEMENT/PILLAR/ROOF命中时默认结构保留。仅结构命中为structural_guard=protected；同时装饰命中如Ground_Decal为ambiguous，默认保留待人工/美术澄清，不能用decor标签覆盖。CEILING不继承旧统计“直接剔”；当前没有结构类别解锁/覆盖API，protected/ambiguous不能试藏，trial_reduce不能越过硬保护。
- 非StaticMeshActor的五类原生类型required_reviews含adapter，适配未验证，pending_adapter/只读。碰撞、Overlap、导航真、标签或功能缺失会标functional；navigation_flag=true只增加功能待审，保持原标记，不单凭此标记重定义试验资格，不扩大永久删除权限。

返回字段为policy_version、recall_status（candidate/unknown/not_candidate）、recall_branches、dimensions_cm、collision_state（none/disabled/enabled/unknown）、type_hints、structure_hints、structural_guard（none/protected/ambiguous）、guard_reasons、missing_facts、required_reviews，以及固定approval=false、permanent_removal_allowed=false、depth_note。required_reviews中的structure_semantics/visual_semantics/functional/adapter是审查类别，不是批准状态；evaluate不生成eligible。

只有recall_status=candidate、structural_guard=none、missing_facts为空且原执行器门槛通过的普通无碰撞StaticMeshActor可恢复短editor试藏。driver保留eligible的短editor试验含义并叠加筛选限制；candidate/control执行组仍须eligible=true且无protection_reasons。筛选candidate可能同时结构受保护或待审，不能直接送入执行组。

`summarize(records)`同时支持带screening的详细record和平铺评估记录，汇总全部筛选计数；其中trial_eligible仅统计record的显式eligible=True，不重新evaluate或授予权限。module按同包hash方式加载，records来自冻结的详细库存：

```python
screening_summary = module.summarize(records)
# 可另生成只读核对结果，不写回record或冻结inventory_details。
diagnostic_screening = [module.evaluate(record) for record in records]
```

不得回写冻结inventory_details、删除新字段、重算并篡改eligible或伪造基线来使校验通过。evaluate的核对结果不是新证据或执行批准。

摘要含policy_version、not_approval=true、total、recall_candidate/recall_unknown/recall_not_candidate、structure_protected/structure_ambiguous、trial_eligible、pending_functional/pending_adapter。维度可重叠，不相加当互斥分区、批准或收益。功能/结构硬保护和未验证适配只读保留；导航真仅标待审，不按pending_functional总数反推试验资格。

`validate_screening_contract(proposal)`硬验证双required，session.configure在基础分组校验后调用。`validate_trial_binding`对版本0.2.1+或含screening_policy_version的run启用新版校验，政策标记必须匹配；单独validate-proposal不代替这层证据校验。

`validate_screening_records(root, manifest, members)`重算全部详细record的screening，核对最小inventory、冻结baseline、sidecar、summary及eligible门槛。篡改事实、资格、清单或附加“深度通过”不能绕过；这是完整性检查，不是签名、授权或语义批准。旧run只按原协议离线兼容，不删除新标记伪装旧run；反馈进入新版复验必须符合新合同并产生新证据。

## 加载执行器

先确认编辑器运行和连接，核实当前世界、平台、dirty、PIE、加载忙状态。PIE只使用is_in_play_in_editor或播放查询；禁止把editor_play_simulate/editor_request_begin_play当查询，它们会启动模拟/播放并触发游戏资产加载。TCP可连不等于游戏线程可执行；空响应/超时不能当preflight通过。停止播放接口只提交异步请求，必须再读is_in_play_in_editor=false且加载结束后继续，不在销毁或FlushAsyncLoading过程中立即导入执行器。若宿主有ZXBUnrealEditorDebug，先加载其API发现能力；如果没有，可以用本包preflight检查实际反射，不额外索要个人路径。

将下面符号路径替换为本包安装后的真实绝对路径，使用JSON序列化构造路径字符串而不是字符串拼接。它只是加载已审核本地模块，不是模型生成任意Python代码。实际加载使用importlib.util.spec_from_file_location并给模块名加入文件hash；运行文件升级前先恢复/关闭旧会话，不覆盖活动模块。不要依赖裸import命中另一个安装目录中的同名sys.modules缓存。configure按当前文件路径装载review_core并存不可变proposal版本。

```python
import importlib.util
from pathlib import Path
import hashlib
import sys
path = Path("<本包>/skills/scene-review-runtime/scripts/ue_review_driver.py")
name = "msa_driver_" + hashlib.sha256(path.read_bytes()).hexdigest()[:12]
spec = importlib.util.spec_from_file_location(name, path)
driver = importlib.util.module_from_spec(spec)
previous_bytecode = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(driver)
    sys.modules[name] = driver
finally:
    sys.dont_write_bytecode = previous_bytecode
print(driver.preflight())
```

`<本包>` 是说明符号，不是可直接执行路径；先由宿主定位当前插件安装目录。UE的不同execute调用不保证共享顶层局部变量，下一调用不能假定`driver`或`session`仍存在：通过上一输出的hash模块名读取`sys.modules[name]`，已建立会话通过`sys.modules['_msa_loaded_review_owner']`取得。首次begin必须使用刚加载的hash模块，不能命中其它安装目录。调用任一未知GR API前检查反射存在性和签名。

```python
session = driver.begin({
    "world": "<现场读到的世界路径>",
    "preview": "AndroidVulkan_Preview",
    "scope_mode": "current_loaded",
    "acknowledge_cooperative_trial": True,
    "capture_time_mode": "material_snapshot",
    "lease_seconds": 120
})
print(session.status())
```

run_id可省略让程序生成；如果提供必须新且安全，不能覆盖旧run。输出根由UE实际project_saved_dir决定，不依赖本机固定盘符或开发者用户名。

## 静态带光照可信采图（0.1.2-rc5）

begin的可选capture_time_mode为live（默认）或material_snapshot。静态场景审查明确使用material_snapshot：采集真实world game_time，首次render时写入材质Time覆盖CVar并以float32真实读回值为准；用户已有固定值时原样沿用。每run快照相同，trial/full restore/close/pause/error后还原原值。检测外部时钟改变阻断并保留外部值，仍独立尽力恢复源显隐。逐帧live时间记录在capture request，不进入恒定capture_contract_hash。

静态lit关闭capture历史，但保留Lighting；单次调用session.capture_static_trial(trial_id,group_id,target_id,plan_hash,mode='context')。每次只跑一个trial，不在一次MCP请求里循环许多trial：真实五次render/export/readback可同步完成，缩短主线程占用并避开宿主超时。方法在同一次游戏线程调用内完成A0/A/B0/B/R并恢复，没有sleep、不伪造空B。组级/负控传camera并省target_id/plan_hash。五帧不经过普通Tick队列，避免它们间主视口重绘/共享GI状态更新；snapshot与单事务缺一时仍可能漂移。

这仅是静态材质时间下的lit检查，不冻结物理、不证明动态风动/运行时可见性，也不证明主视口LuxGI完整光照等价。manifest真实记录persistent_view_state=false、LuxGI.SceneCapture读回以及main_view_lighting_equivalence=false；此时local_candidate被硬拒绝，即使像素稳定。未知最终效果必须保留，不能把稳定画面当可删批准。

## P2 范围准备、状态与暂停

按执行器同样的hash模块加载方式导入scripts/scene_prepare.py，调用：

```python
prep = preparation_module.prepare({
    "world": "<实际父世界完整路径>",
    "target_level": "<用户指定Level资产包路径>",
    "timeout_seconds": 600,
    "acknowledged_dirty_content": []
})
print(prep.poll())
```

每次poll是独立UE调用，不在游戏线程sleep。READY后prep.review_spec(capture_profile='lit',lease_seconds=120)生成driver.begin用的精确spec；只清理准备阶段自己新开的LI自动选中的容器（scope外），不改用户原有/外部选择。省略target_level表示adopt当前scope；已有目标LI且clean时adopt，不退出它。其他LI已有编辑态拒绝。唯一容器必须由get_actor_descs_including_containers按child_container_package查到，主世界GUID才可load；普通枚举漏container不是资产不存在。load/edit/commit均等待WP idle与真实回读，不重复发请求。

状态存在实际工程Saved/MobileSceneAgent/preparations/<id>/state.json；status只输出scope摘要和hash，不反复输出几千对象。使用sys.modules['_msa_scene_prepare_owner']取得活跃对象。pause/resume只限同UE与原指纹；旧进程不能复用指针，resume(id)只给PLAN_ONLY。

试验driver关闭且cleanup恢复后prep.close()/poll收尾：只退出自己新开的clean LI，commit(True)仅在li_dirty=false时允许，没有编辑改动可丢弃；只unload自己新加载的容器。绝不退出adopt原LI、不unpin用户对象、不改load flags。发现dirty或身份变化停止，保留所有权日志。

试验中session.status()/progress.json包含当前对象、phase、队列完成数及pending_restore。只读页面：本机运行scripts/progress_view.py --run-root <实际run>，展示progress.html；HTML自动读取失败显示生成时快照，不能冒充实时。

暂停调用session.pause_capture_queue()：安全边界恢复显隐/相机/选择、释放Capture/RT，当前半途trial保留为abandoned，未做jobs保留。session.resume_capture_queue()重核同live环境、proposal和指纹，未完成job重新生成trial ID，不能重放旧capture。暂停态可续租约；关闭或冲突态不能复活。进程丢失只能新run，不给旧指针。

## 产物格式

driver在实际工程Saved目录生成以下运行产物，库存按begin时baseline冻结，不回写为新事实。

- inventory.json：最小schema保持原样，顶层schema_version/run_id/baseline_hash/targets；每target仅target_id/path/label/eligible/protection_reasons，给Schema校验用。不在此文件塞入screening新字段。
- inventory_details.json：真正Actor路径、模型/材质/碰撞/空间/隐藏状态等事实；新版全部详细record含spatially_loaded、全部primitive_components和screening=evaluate输出，顶层带screening_summary，给分组与归因用。
- candidate_screening.json：run-root下完整清单，顶层schema_version=1、run_id、baseline_hash、policy_version、summary、approval=false、targets；每target含target_id/path/label/eligible/protection_reasons/screening。保留candidate/unknown/not_candidate及所有保护、缺事实、功能/适配待审对象，不是批准表。
- proposal.json：当前groups+semantic_contract；新run遵守双required核心合同。每次configure还将完整版本存proposals/proposal_<hash>.json，trial绑定完整proposal_hash。成员相同却修改required合同不能借旧trial通过。candidate/control均不得含硬保护成员，空control为负控。
- manifest.json：初始环境、active_trial、每个op状态、capturerequests、待恢复快照、已结束试验与cleanup；新版manifest和session.status()包含screening_summary，仅作统计，不改变权限。
- trials/{trial_id}__A0/A/B0/B/R.png：显式SceneCapture渲染PNG，固定1280×720/FOV90/capture-local曝光+2EV；确认实际尺寸，源场景无Actor增减。
- reviews.json：宿主实际读图后的结构化观察和回补建议。不是像素统计自动生成。
- recipe.json：最终保留/试减/未知/局部候选及覆盖限定，不能作为未授权永久删除入口。
- cleanup.json：内存显隐/相机/选择/loaded scope/dirty/CVar最终核对；磁盘hash/P4读核对另存证据。

## 逐步执行协议

只执行通过validate-proposal的proposal，configure在UE内也校验。无需逐物件向用户确认，但首次trial必须已得到范围与不保存/不并发编辑的授权。

```python
session.configure(proposal)
session.trial_begin("begin_01", "trial_01", "road_group")
```

一份会话不能并发写。operation ID重复且payload相同只返回已有结果；不同payload拒绝。传输超时先`session.query("begin_01")`，不能创建新ID再做一次。

下例为普通Tick诊断协议，每行均应在独立宿主调用中执行并让编辑器真实Tick，不在一个UE调用里写sleep或循环等待。静态lit语义审查仍按前述material_snapshot＋capture_static_trial的单次有界五帧事务，不把普通Tick队列假定为同等稳定：

```python
session.capture("cap_a0", "A0")
session.confirm_capture("A0")
session.capture("cap_a", "A")
session.confirm_capture("A")
session.hide("hide_01")
session.capture("cap_b0", "B0")
session.confirm_capture("B0")
session.capture("cap_b", "B")
session.confirm_capture("B")
session.restore_for_capture()
session.capture("cap_r", "R")
session.confirm_capture("R")
session.trial_finish()
```

`capture`使用world-owned未注册SceneCaptureComponent2D真实render/export，不新增Actor、不依赖缓存视口。固定1280×720/FOV90，capture-local Editor=true/Game=false正确观察编辑器only对象，不修改其hidden_in_game。每次render/warmup先clear自有RT，再实际capture_scene；这是防止空show-only残A，不是生成假B图。固定manual曝光+2EV，EyeAdaptation/TemporalAA/MotionBlur关闭，只作用自有Capture，不改全局CVar。begin的capture_profile默认lit；inspection_unlit另关闭Lighting/Fog/Atmosphere并不保留ViewState，仅辅助纹理/几何定位。两profile契约记录到manifest和每图hash，不能混用。无光照diagnostic不得local_candidate；带光照时序漂移仍需P0解决，禁止放宽噪声标准冒充通过。`capture_requested`不等于验收成功；confirm证明PNG在场且环境未变，宿主仍须Pillow解码/尺寸验证并直接看图。截图未完时查询/confirm原请求，不重复请求。特定宿主没有独立截图或图像阅读能力就标证据不足。

`restore_for_capture`只还原显隐，仍保持同一trial相机/选择以拍R，但恢复凭据仍写在manifest中；`trial_finish`最终还原相机和选择。每个trial结束后现场恢复，再由宿主进行语义分析，不让大量token评审期间保持隐藏。

需要继续时主动heartbeat；默认120秒只用于host失联后尽力恢复，不是无人值守安全保证。租约过期不能heartbeat复活，需查询恢复状态。

## ⑱逐Actor隔离、上下文与多视角诊断（0.1.2-rc4）

本节沿用⑱代码集成候选接口。历史empty show-only残帧修复和静态lit稳定性证据仅限对应run，不能升级为主视口LuxGI、动态或最终场景通过；无光照辅助、离线/Mock结果也不作新UE验收证明。复用⑱的包围盒拟合、三视角、隔离对准与上下文差分，不采用全局grid隐藏/全显恢复或像素阈值“可剔”规则，也不新增HitProxy。

- `scripts/actor_framing.py`：标准库纯几何，center/extent使用UE世界cm与半尺寸，实际1280×720横向FOV90。不用旧固定aspect=1.9估计。
- `scripts/actor_observation.py`：本机Pillow/numpy；单目标isolate五图+同机位context五图，检查尺寸、噪声、恢复、投影框及差分重合。输出诊断ROI，不称精确Actor ID mask。
- `scripts/review_core.py analyze-actor`：核验manifest的run/baseline/target/plan/proposal/capture契约与原图hash，生成`reports/<probe_id>/analysis.json`、隔离mask、context差分、叠加图及四格证据；写`actor_observations.json`。
- `summarize-actors`：聚合逐视角结果，保留invalid/unstable/no_resolved_change，不用none/slight/obvious代替删除判断。

使用inventory中的真实token，先configure包含单成员候选组，再计划取景：

```python
plan = session.plan_actor(target_id, preset="side45", azimuth_step=0)
# preset: top / side45 / eye；azimuth_step: 0..3，每次90度有限备用方向。
# eye_ground_z可给实测支持高度；缺失会标render_bounds_bottom_estimate，不认为玩家可达。
plan_hash = plan["plan_hash"]
session.actor_trial_begin("i_begin", "target_side_iso", group_id, target_id, plan_hash, "isolate")
# 按五帧协议执行capture/confirm/hide/restore/finish。
session.actor_trial_begin("c_begin", "target_side_ctx", group_id, target_id, plan_hash, "context")
# 再执行同协议，不换机位。
```

脚本中的`session`仅为说明符号；每次UE调用从注册表取得实际会话，不依赖上次局部变量。隔离采用capture-local ShowOnly；同一目标隐藏后的B0/B是空show-only列表，允许全黑底。A0/A/R必须看到非黑图且对准诊断有信号；上下文所有图全黑无效。不能为避免黑图给空图加假背景或用修图填充。实际目标与捕获必须同World，否则拒绝，不猜跨LI对应。

批量可用有限帧驱动队列，jobs字段必须完整、trial_id唯一且<=55个ASCII字符：

```python
session.start_capture_queue([
    {"trial_id": "target_side_iso", "group_id": group_id, "target_id": target_id, "plan_hash": plan_hash, "mode": "isolate"},
    {"trial_id": "target_side_ctx", "group_id": group_id, "target_id": target_id, "plan_hash": plan_hash, "mode": "context"}
])
# 仅查询session.status()/manifest，不在UE游戏线程sleep。
# 每个阶段真实Tick推进，A0/A、B0/B、R前预热2个捕获帧。
# 最大24jobs；运行中不配置新proposal、不手动trial/capture/restore。
# PNG未落盘时保留本phase，确认原请求，不重复capture。
# 每图等待截止30秒，独立于heartbeat；截止后失败并完整恢复，不无限续等。
# trial_id在run内不能复用，包括已取消/已放弃试验及派生operation ID。
# 取消：session.cancel_capture_queue()；in-flight时拒绝，等下一安全边界再请求。
```

每个trial有独立快照恢复，不允许触发旧全显模式。取消不自动改old试验为success；失败队列留状态。相机数学计划指向SceneCapture实际图，不保证编辑器当前视口FOV与之相同，不能混用宿主视口截图做投影校验。

```text
python review_core.py analyze-actor --run-root <run> --isolate-trial target_side_iso --context-trial target_side_ctx --probe-id target_side
python review_core.py summarize-actors --run-root <run>
```

`analysis`中的aligned只是对准诊断，必须同时无噪声/恢复不稳定标记；context的change_in_target_region仍需看图解释是目标本体、阴影还是其它变化。no_resolved_change不判occluded，更不批准可删。初始诊断门槛写进每份analysis，不是质量或收益阈值；不能为了让测试过而临时放宽并删掉失败记录。

新run标记actor_observation_required=true：`local_candidate`除了原有完整覆盖和required preserved，还要每成员有绑定的有效isolate/context观察记录。keep_required/insufficient可保留证据不足结果。隔离图不能直接作为场景语义审查的主trial；先把它用于认识对象，再回到context和组级对比。未知对象始终保留，不修改语义合同绕过镜头外required。

## 宿主语义与回补

新run的semantic_contract至少包含structure_integrity、visual_semantics两个固定feature_id，priority均为required；configure与新版run证据校验硬验证，不能替代、删减或降级。描述结合当前基线和覆盖机位写要求，不断言未观察事实。旧run只按旧协议离线兼容，不回写合同/证据；反馈复验遇新合同必须新批次、新基线和新证据。

正确新版示例（仅proposal中的字段片段，不是完整可执行proposal；宿主读当前基线后应具体化描述，不预设现场一定有道路、入口或动态灯光）：

```json
{
  "semantic_contract": [
    {
      "feature_id": "structure_integrity",
      "description": "以本run当前已确认的基线和覆盖机位为参照，要求保留实际观察到的空间托底、围合与承接关系，不产生结构洞缺或破坏已确认的入口、通路；结构保护或结构/装饰冲突对象保持不动。覆盖不足或结构作用不明时须保留并补证。",
      "priority": "required"
    },
    {
      "feature_id": "visual_semantics",
      "description": "以同一当前基线为参照，要求保留实际确认的道路标识、地标/入口/通路可读性、构图层次密度与主题、玩法遮挡及动态灯光表达；先核对这些类别的适用性，不断言画面中一定存在。未覆盖或功能/动态/最终光照未知时不得放行。",
      "priority": "required"
    }
  ]
}
```

深度只作结构诊断，可用于发现洞缺；深度不变不能证明道路标识、美观或空间语义不变。本轮没有新增自动深度capture接口，仍使用颜色A0/A/B0/B/R五帧＋宿主直接读图，不把无深度变化、几何指标或低像素差当批准。main_view_lighting_equivalence=false、inspection_unlit仅诊断、全成员覆盖、逐件isolate/context、恢复、禁止保存源与永久删除门槛全部保留；美术trial_reduce不能解锁结构硬保护。

1. 直接读取A/B及必要局部图；负控先检查。确认每个成员visible/occluded/not_observed/uncertain，不许把“不在图里”当无影响。
2. 明确每个required特征preserved/lost/uncertain。原图没有可靠表达的条目不能靠脑补建立；核心要求的适用性、覆盖或影响未知时保留，不伪造preserved。
3. lost时优先提出本组内成员add_back；不能从组外创建替代图像伪装修复。
4. 形成新candidate子集和protected回补组，通过新proposal校验；再跑新trial复验。相同组名称可以改变但hash绑定必须更新，已产生审查绑定旧proposal需保留对应版本文件。
5. 多候选组合后对固定原版复验，输出局部结果与未知，不说全图安全。

离线CLI（路径由当前包定位）：

```text
python review_core.py validate-proposal --inventory <run>/inventory.json --proposal <run>/proposal.json
python review_core.py validate-review --inventory <run>/inventory.json --proposal <run>/proposal.json --review <run>/review.json --run-root <run>
python review_core.py metrics --run-root <run> --trial-prefix trial_01
python review_core.py report --run-root <run>
```

validate-review还核对实际manifest中的trial、完整proposal hash、实际A/B路径、五图hash，并解码图片/尺寸/全黑检查。观察版逐个核对实际members与绑定提案和计算hash，只有control允许空列表；采集source_actor_identity_paths按isolate/context及A/B/R阶段核对inventory中的实际Actor路径。summarize-actors每次复核原trial、plan和十张源图hash，不把旧analysis缓存当仍有效的证据。只通过结构不代表语义通过。报告按trial记录的proposal_hash匹配，而非仅按group_id；CLI自动加载实际trial绑定的proposals/proposal_<hash>.json历史版本，验证hash后使用。缺历史版本时失败，不能套当前合同。输出文件不覆盖；同run再次生成报告使用新版本目录或保留原报告，不删除正常产物。

## 美术协同审查与反馈（沿用0.2.0-rc1功能）

沿用scripts/art_review.py（本机离线数据/校验，Python 3.12+；hashlib.file_digest/Path.is_junction）、scripts/art_review_view.py（标准库HTML生成）及scripts/art_review_live.py（仅UE当前scope只读快照和显式复验）。测试对应test_art_review.py、test_art_review_view.py、test_art_review_live.py，fake/DOM不冒称真人或浏览器实测。

```text
python art_review.py export --run-root <实际已关闭run> --output <新批次目录> --trial <context试验ID> --questions-json <明确问题映射JSON>
python art_review.py verify --bundle-root <批次目录>
python art_review.py import --bundle-root <批次目录> --feedback <美术导出的JSON> --output <新回收目录>
```

export_review(run_root,output_dir,trial_ids=None,questions=None,content_root=None)仅读CLOSED且restored=true的run；默认使用reviews.json中的candidate context，跳过protected/负控。逐件证据用原trial/plan/analysis/hash绑定，单件aligned且context有效/无unstable才标valid_static；组级没有独立身份时保守needs_evidence。A0/A/B0/B/R及可用隔离A复制为images安全相对路径，bundle嵌入HTML，无fetch/CDN/server依赖。输出目录和ZIP不能已存在，原证据不可覆盖。

直接包source_assets从明确Content根或严格工程Saved/run布局推导的Content读取（CLI可--content-root）。只记录当前Actor包/mesh/override材料直接.uasset哈希，不复制资产；EXPORT时快照不证明捕获时完整依赖闭包，缺包/non-Game列unavailable，内存资产内容需另验。核验hash是完整性检查不是签名/权限认证。

review.html供美术解压后打开，选择retain/trial_reduce/modify/need_evidence、填写理由（modify另填写修改要求），输入自报姓名，导出JSON后交回。允许partial；不完整卡需补齐/重置。导入已有反馈会成为草稿，冲突需显式覆盖、重叠成员意见矛盾拒绝；页面关闭未导出不承诺保存。姓名非鉴权，workflow_test显著标非人工批准。

import_feedback(bundle_dir,feedback_path,output_dir,current_state=None)校验batch/bundle/case revision、准确member列表顺序、原PNG sha、重复/重叠冲突及文本字段。不解析意见执行代码，不改原review verdict。回收输出feedback_original.json、receipt.json、plan.json，全部approval=false、production_authorization=false、approved_removals=[]、actions executable=false。默认pending_revalidation；未填写case留pending。当前records/GUID/path/engine/preview/scope/direct包hash变化为stale_plan_only，匹配只标revalidated_plan_only而非ready-to-delete。0.2.1-rc1升级引入screening/spatially_loaded/primitive_components等record/schema变化时，旧反馈也可能stale；不得删除新字段或伪造旧指纹，不修改旧run合同/证据，应建立新批次、新基线、新证据。重复ID不同内容不覆盖，重复处理不意味授权。

当前state通过同包art_review_live.snapshot(member_paths)在UE内读取，输出schema_version/source_version/records和asset_hashes。当前必须已经加载正确scope，无PIE/加载忙；不能用旧bundle record伪装新状态。宿主把返回JSON写入本机--current-state再次import。

```python
# live_module按同包hash加载，session是新已授权且干净的driver会话。
# plan是回收目录plan.json；source_proposal来自原bundle对应case.source_proof.proposal。
result = live_module.retest(session, plan, case_id, source_proposal=source_proposal)
```

复验前必须通过当前筛选和原执行器门槛，结构protected/ambiguous不能因trial_reduce而解锁。旧卡合同不满足新run双required或反馈stale时停止沿用旧计划，建立新批次与当前基线合同，不改旧卡冒充通过。只复验明确一case，plan/hash/原提案/旧成员与新session记录精确绑定，再换新token/new trial ID。保留其他retain成员为protected，不扩大同模型范围；trial_reduce只可恢复试藏，need_evidence只允许显式preset=top/side45/eye补图，requested_change是数据。retain返回no_mutation；modify返回manual_required，不加工资产。snapshot/复验前后直接资产hash重复核验，缺包/内容变化阻断并尽力恢复。新run继续记录旧batch/feedback/case+限制+恢复，不证明主GI/动态/功能/生产应用。原source_proposal的protected组完整存审计，旧保护token不能直接执行或推测新身份；当前明确重绑定的retain成员进新protected组。其它旧保护只保留为unresolved_audit_only，本次仅复验选定case，不宣称整份旧提案已迁移。周边对象/纹理等完整依赖变化并未由成员和直接.uasset hash覆盖，若已知变化需新观察，不把revalidated_plan_only当整场景证明。

purpose=workflow_test计划默认不执行；测试须显式allow_workflow_test=true并标明非美术批准。fake/DOM结果或前版原始trial不能充当新版现场、类型适配或反馈复验通过证明。

## 故障与权限

- 未授权dirty或已授权dirty集合变化、源变化、外部相机/选择、加载变化、PIE均阻止新操作；绝不清dirty或改写原快照。
- restore只恢复本会话记录的写入，外部冲突不覆盖，snapshot保留并标BLOCKED_RECOVERY。首次INTENT或错误日志落盘失败时不执行新action，但仍尝试完整恢复此前变化；日志错误不会冒充恢复成功。完整恢复重试成功后标RECOVERED，旧错误入restore_history；BLOCKED_RECOVERY不允许visibility_only复原误清相机/选择冲突。close最终落盘失败保留可重试状态，不假称closed成功。
- v0.1.1相机回读比较允许位置0.001cm、角度0.0001度的数值误差，并按360度归一；这是UE浮点往返容差，不是画质门槛。超过容差的真实移动仍拦截，原始before值不改，cleanup同时报告exact_equal和within_numeric_tolerance。其它属性仍严格比较。
- 不自动清dirty、全局undo、P4 revert、LI discard或重启UE。
- 脚本锁只限制本包调用；不能限制宿主其它工具或人员编辑，没有完整引擎save guard，也不保证识别所有ABA。必须短试验且不并发编辑/保存。
- 不复制或提取宿主Key。安装Agent包不会改变模型渠道，也不会验证账单归属。
- 收尾`session.close()`；核对cleanup restored=true后才能报告完成。UE进程丢失时旧对象不可用，旧run仅供离线审查，不能宣称自动恢复其内存。
