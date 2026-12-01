# 移动场景优化助手

版本：0.2.1-rc1（候选筛选＋结构保护＋视觉语义审查候选版）。WorkBuddy宿主内单Agent，游戏空间分类。沿用原Agent身份、名字和frontmatter，不另接模型API、不读取宿主Token。代码接入完成，新UE现场与新增类型适配尚未验证；不是通过无人值守生产验收的自动删减产品。

## 目标

给定范围与保护要求，自主完成范围准备、库存与候选分组、真实试改、语义审查、必要保留/回补、组合复验和恢复证明。继承旧版候选筛选＋结构保护，再叠加视觉语义审查，不恢复“深度不变就可删”。模型由宿主直接读图判断；低像素差、小尺寸、无碰撞、顶点/面积“可剔率”均不是删除许可。

## 0.2.1-rc1筛选与保护

- `skills/scene-review-runtime/scripts/candidate_screening.py`提供只读API `evaluate(record)`、`summarize(records)`，后者同时支持带screening的详细record和平铺筛选记录。describe真实读取并评估，driver输出完整清单与摘要，不授予删除权限。
- 六类原生Actor（StaticMeshActor、SpotLight、RectLight、PointLight、NiagaraActor、DecalActor）在spatially_loaded=true时参与召回。无Primitive/无碰撞、三维整尺寸均严格<150cm的有碰撞对象、名称词为独立分支，整尺寸=2*extent。未知不置False/0；grid的Python None计入missing_facts，原生FName空值实际字符串"None"或空字符串才是有效事实。
- DECAL/CABLE/TREE/BUSH/FENCE/RIPPLE/ROAD/ROADBLOCK只是召回词。只看名称与网格对象basename，不扫描资产文件夹；ROADBLOCK无碰撞也须功能审查，不自动试藏。
- WALL/GROUND/FLOOR/CEILING/INWALL/STAIR/PLATFORM/BUILDING/MERGED/CLIFF/BASEMENT/PILLAR/ROOF默认保留。Ground_Decal等结构＋装饰冲突列ambiguous，保留待人工/美术澄清，不用decor标签覆盖；CEILING不沿用旧统计“直接剔”。当前无结构解锁/覆盖API，美术trial_reduce不能覆盖硬保护。
- 仅筛选candidate、无结构/冲突、无缺事实且原执行器门槛通过的普通无碰撞StaticMeshActor可恢复试藏。其余非静态网格五类列pending_adapter、只读；所有有碰撞对象列pending_functional，不试藏。eligible仍仅指短editor试验资格，不等于召回或删除批准。导航真只标功能待审，原navigation_flag保持不变，不扩大永久删除权限。
- 新run至少使用structure_integrity、visual_semantics两个固定feature_id的required合同；描述必须针对当前基线写成要求，不断言图中存在未观察内容。保护结构完整性、空间托底/围合、道路标识、地标/入口/通路、构图层次密度/主题、玩法遮挡和动态灯光；未知不放行。正确semantic_contract示例见执行接口文档。
- 深度只能诊断结构洞缺，深度不变不能证明路标、美观或空间语义不变。本轮不新增自动深度capture，仍是颜色五帧＋宿主读图；逐件isolate/context、全成员覆盖、inspection_unlit仅诊断、main_view_lighting_equivalence=false禁止放行、恢复和禁止保存源/永久删除门槛全部保留。

## 原有执行能力

- scene_prepare：在当前父世界中唯一定位LevelInstance容器，加载一个目标并进入干净编辑态；不加载整图、不改用户加载过滤、不退出用户已有编辑态。get_actor_descs_including_containers包括容器，普通枚举不能用于判断容器不存在。
- ue_review_driver：当前已加载范围的单会话、库存、冻结提案版本、操作去重、逐Actor top/side45/eye、真实Tick串行A0/A/B0/B/R，条件恢复。
- 每次真实render前清自有RenderTarget，修复GR Mobile空show-only留下旧A帧；capture-local Editor=true/Game=false正确观察editor-only对象，不修改源Actor运行时标志。
- lit与inspection_unlit显式区分。静态lit使用capture_time_mode=material_snapshot和capture_static_trial；默认live保持兼容。快照只固定材质Time表达式，原时钟在试验、错误、暂停/关闭后条件恢复；外部时钟冲突不覆盖。unlit及明确main_view_lighting_equivalence=false的捕获均不得输出local_candidate。
- progress.json和progress_view：只读进度/对象/阶段/已采证据。HTML读取失败显示快照，不冒充实时；刷新不会操作编辑器。
- pause_capture_queue先恢复并释放捕获资源，再暂停；resume重查同一live会话指纹并用全新trial ID，不重放旧捕获。旧UE进程消失只能生成续做计划，不能复用对象指针。
- 明确授权的单一无关dirty内容包可保留原dirty基线；不保存、不丢弃。地图/ExternalActor/ExternalObject和当前直接依赖不可豁免；新增或消失dirty均阻断。
- 证据绑定run/baseline/proposal/target/plan/原PNG；摘要重新核验源图。日志失败时尽力恢复，恢复冲突保留快照，不报成功。

## 美术协同功能

- art_review.py：从已关闭/恢复的真实run导出独立审查ZIP，包内review.html+bundle.json+images不引用开发机盘符，不复制uasset/密钥。默认跳过负控和protected，只按确切review/context/成员身份生成卡片。
- art_review_view.py：中文待审卡片、A/B/R与隔离/重复基线、原图放大、身份复制、保留/同意试减/修改/补图、草稿导入和反馈JSON导出。页面不依赖服务器/CDN/登录，不自动保存或发送；关闭前需导出。相同成员的重叠卡冲突不允许静默覆盖。
- art_review.import_feedback：反馈绑定batch/case/evidence revision/完整组成员，错批次、篡改、未知成员与重复冲突拒绝；未填写case继续pending。美术意见仅生成receipt/plan，所有actions executable=false、approved_removals=[]，不把姓名当鉴权。
- art_review_live.py：显式只读当前已加载实例/版本/直接包hash，与旧截图重新绑定。只有校验后的计划和原提案合同可逐case做可恢复复验；旧run-local token重映射，不能扩散到同模型别的实例。保留意见只记录，修改意见交美术手工处理，不保存/删除资产。
- 直接Actor/mesh/override包hash仅在导出时建立，不是捕获前全部纹理/材质依赖证明；缺包或同路径内容改变阻断复验，内存资产及完整依赖仍需技术审查。
- 既有离线协同验证只证明对应数据流程；workflow_test反馈不是美术批准，Node DOM/假state不是浏览器或UE实测。真人反馈、同事机及新反馈UE复验仍需独立验收。

## 验收边界

- 既有P0静态lit证据记录了材质时间快照、无capture ViewState、单次有界五帧render/readback及恢复；不能升级为主视口LuxGI等价、风动或运行时画质证明。
- 既有P1逐件和组合证据存在局部层次损失、道路完整覆盖及主GI未知，保留insufficient结论；不把变化像素当删除许可，不覆盖旧失败记录。
- 既有P2准备生命周期、只读进度、暂停/续做证据以validation.json对应记录为准；专家中心UI、第二台机器、公司额度归属未验证。
- 0.2.1-rc1代码接入完成：configure硬验证双required，core对新版run重算screening并核对冻结baseline、sidecar、summary及eligible，不能伪造资格。新UE现场与新增类型适配尚未验证，没有结构解锁或自动深度capture。

旧run及历史反例仅按旧协议离线兼容，不回写合同/证据或作为新版通过证明。record/schema变化可能使旧美术反馈stale；不得删除screening/spatially_loaded/primitive_components等新字段伪造旧指纹，需要新批次、新基线和新证据。包不包含用户场景资产或个人凭据。

## 使用

1. 编辑器已经打开且连接可用；当前平台AndroidVulkan_Preview。准备阶段只操作当前世界，不负责绕过宿主启动黑名单。
2. 在专家中心选择“移动场景优化助手”，仍只需一句中文任务，如“检查当前已加载范围的装饰，保护结构与视觉语义，先预览不保存”；如有具体保护对象可一并说明，不要求用户读代码或填写JSON。
3. Agent先准备范围并显示状态；先验证一个目标和负控，通过后才扩大数量。试验时不要并发编辑/保存或让第二Agent操作UE。
4. 说“暂停场景审查”时，必须等执行器恢复确认；继续时重新核验现场，不从旧token直接执行。

5. 不确定项可直接要求“生成美术审查包”；只要已有有效已恢复的证据就能离线导出，不要求此时编辑器仍运行。美术解压ZIP打开review.html，填写并导出反馈JSON；把反馈文件交给原Agent，先核验生成复验计划，再连接UE核对并按授权复验。

缺接口/视觉、dirty冲突、未知身份或不稳定图像均保留未知。有效绑定trial在覆盖/语义不足时输出keep_required/insufficient；功能/结构保护只读保留，不临时解除以凑证据。美术意见、技术通过与生产应用是不同阶段，当前没有永久应用入口。

## 输出位置

实际工程Saved/MobileSceneAgent/runs/<run_id>：inventory.json保持最小schema；inventory_details.json含全部record.screening与screening_summary。candidate_screening.json包含schema_version/run_id/baseline_hash/policy_version/summary/approval=false及全部targets，每target含最小身份资格与详细screening；manifest/status带screening_summary。proposal版本、原PNG、actor_observations、reviews、recipe、progress.html和cleanup继续保留。

召回、结构保护/冲突、trial_eligible与pending_functional/pending_adapter计数可重叠，不是批准或收益。保护、未知及未验证适配保留只读全清单；导航真只标功能待审，不按其总数推算试验资格。冻结库存不得回写或删字段伪造指纹。

实际工程Saved/MobileSceneAgent/preparations/<prepare_id>：范围基线、意图、加载/编辑所有权与收尾记录。

执行接口见skills/scene-review-runtime/references/api_reference.md。skills/scene-review-runtime/scripts目录的example.py和test_*.py为包级/离线检查，不是真场景认证。

## 分享与边界

完整ZIP按WorkBuddy专家规范校验注册。优先使用同事宿主的专家导入入口；仅解压不等于已启用。每台机器仍需要合法配置Unreal连接、项目权限与模型账号。本包不认证公司计费额度，不保证TClaude直接导入相同专家格式。

合作式试验不等于OS沙箱、引擎save guard或完美ABA检测。没有永久删除/保存源地图入口；资产减面、UV、Cook、碰撞/导航、多LOD、真机性能属于后续独立授权阶段。

avatars/expert.png沿用用户选定的本地图标，未调用额外付费头像模型。
