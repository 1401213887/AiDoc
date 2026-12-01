---
name: scene-review-runtime
description: "This skill should be used by the mobile scene optimization agent to inspect loaded Unreal scene groups, execute reversible trials, validate evidence-bound semantic reviews and emit local add-back recipes without separate model API calls."
agent_created: true
---

# 宿主内场景审查执行组件

## 运行原则

读取 `references/api_reference.md` 后执行。使用当前宿主视觉分析，固定脚本只操作UE和整理证据；不调用独立模型API、不读取宿主Token。公司渠道登录由宿主负责，不能宣称安装包自动获得公司额度。

将实际包目录与UE实际工程Saved目录作为路径来源，不使用开发者盘符。试验driver只操作当前已加载AndroidVulkan_Preview上下文；用户给定Level资产并授权准备时，先用scene_prepare唯一容器加载/干净编辑流程，READY后进入driver。不自动退出用户已有LI、不修改加载过滤、不加载整图、不保存源包、不运行P4 mutation。单一已授权无关dirty内容保持精确基线；地图/场景包永不豁免。

## 执行顺序

1. 用实际Unreal连接核对运行状态，执行preflight检查反射、world/preview、PIE、dirty与busy。只用is_in_play_in_editor或播放query，禁止把editor_play_simulate当状态查询。TCP/空响应不等于可操作；退出播放是异步请求，需重新确认PIE=false且加载结束。存在接口不等于其语义已通过验证。
2. 导入 `scripts/ue_review_driver.py`，建立带授权范围的单会话，读取inventory、inventory_details及run-root的candidate_screening.json全清单和screening_summary。describe真实读取Actor与全部Primitive事实并调用 `scripts/candidate_screening.py` 的 `evaluate(record)`；`summarize(records)`支持详细record和平铺筛选记录，仅汇总。保持初始隐藏、相机和选中状态，缺事实不置False/0，不回写冻结库存。
3. 使用宿主直接读图，先遵守候选筛选与结构硬保护，再提出空间×作用分组。新run的semantic_contract至少含structure_integrity、visual_semantics两个固定feature_id，priority均为required；描述结合当前基线，不预设图中内容。用 `scripts/review_core.py validate-proposal` 校验，session.configure再硬验证双required；不能以单独的基础Schema检查代替新版run证据校验。
4. 先以一目标+负控验证P0再扩量。每render清自有RT防空show-only残帧，使用Editor可见性不改源Actor flags。静态lit使用capture_time_mode=material_snapshot与capture_static_trial，在一次有界调用内真实渲染并同步回读五帧，禁sleep、禁把多trial挤入一次宿主请求；只固定实测材质时间并条件恢复原值，不冻结物理或证明动态/主GI等价。inspection_unlit只诊断，明确main_view_lighting_equivalence=false亦禁止local_candidate。普通Tick队列保留作独立诊断，不能假定与静态事务同等稳定。先使用内置⑱：plan_actor生成top/side45/eye计划，actor_trial_begin为每目标以同plan_hash运行isolate和context。show-only隔离限定在自有捕获组件；不隐藏全世界。可用start_capture_queue按真实Tick串行推进最多24项，不写sleep。固定A0/A、hide、B0/B、restore_for_capture、R、finish序列及warmup；每trial恢复后再分析。capture通过未注册的world-owned SceneCapture组件重渲染，不新建Actor、不保存源场景。
5. 使用analyze-actor核验逐件图像与版本，生成隔离/上下文原图、差分ROI及诊断；summarize-actors保留全部视角，包括invalid/unstable/no_resolved_change。隔离对准不等于场景可见，差分不等于精确身份mask。脚本从不输出可删阈值。再由宿主读图记录覆盖和语义，validate-review对local_candidate额外验证成员观察记录；观察/语义不足时输出keep_required/insufficient，功能/结构硬保护只读保留，不临时解除以凑证据；有效绑定仍须核验。只有全成员已见、双required preserved且捕获/光照等技术门槛均通过时才可能为局部候选，仍非删除批准。
6. 回补/拆组形成新proposal，保留旧proposal版本与对应trial。组合候选对固定原版复验，不把多轮轻微差异相加推安全。
7. 每次trial结束恢复，再做模型分析；不要在长Token评审中保持隐藏。progress_view提供只读阶段与证据页；pause_capture_queue先恢复、释放资源，resume核验指纹并生成新ID。close后scene_prepare只释放自己新开的干净LI/加载，不退出adopt原上下文；检查cleanup、源文件hash和P4清单，输出recipe/report/未覆盖与未恢复项。

## 候选筛选与结构保护（0.2.1-rc1）

继承旧版候选筛选＋结构保护，再叠加视觉语义审查，不恢复“深度不变就可删”。筛选API及semantic_contract正确示例见references/api_reference.md。

- 六类原生Actor为StaticMeshActor、SpotLight、RectLight、PointLight、NiagaraActor、DecalActor，只有spatially_loaded=true才有确定召回；无Primitive/无碰撞、三维整尺寸均严格<150cm的有碰撞对象、名称词是独立召回分支。整尺寸=2*extent，不是半尺寸；已知线索可保留召回，但missing_facts不为空仍不得执行。
- describe实读spatially_loaded bool/None、全部primitive_components及screening=evaluate(record)。grid的Python None是未知，missing_facts含grid；只有原生FName空值实际字符串"None"或空字符串才是有效事实。inventory.json最小schema不变；details带全部screening与screening_summary，candidate_screening.json含schema_version/run_id/baseline_hash/policy_version/summary/approval=false及全部targets，每项带最小身份资格和screening；manifest/status带screening_summary。
- summarize同时支持带screening的详细record和平铺记录，只计数、不重算eligible。召回、结构保护/冲突、trial_eligible、pending_functional/pending_adapter是可重叠维度，不是删除批准或收益。core对0.2.1+或含screening_policy_version标记的run重算筛选，核对冻结baseline、sidecar、summary与eligible；不回写冻结details、不改字段凑通过。旧run仅按旧协议离线兼容，不继承新试验权限。
- DECAL/CABLE/TREE/BUSH/FENCE/RIPPLE/ROAD/ROADBLOCK仅召回。只看label与网格对象basename，不扫描文件夹；不以顶点/面积“可剔率”筛删。ROADBLOCK即使无碰撞也必须功能审查，不自动试藏。
- WALL/GROUND/FLOOR/CEILING/INWALL/STAIR/PLATFORM/BUILDING/MERGED/CLIFF/BASEMENT/PILLAR/ROOF为结构默认保留词。结构＋装饰（Ground_Decal）为ambiguous，默认保留待人工/美术语义澄清；不以decor标签覆盖，CEILING不继承旧统计“直接剔”。当前没有结构类别解锁/覆盖API，结构对象不能试藏，美术trial_reduce也不能越权。
- 只recall_status=candidate、structural_guard=none、missing_facts为空且原执行器门槛通过的普通无碰撞StaticMeshActor可恢复短editor试藏；eligible不等于筛选或删除批准。非StaticMeshActor五类适配未验证，列pending_adapter、只读；有碰撞者即使命中小尺寸分支也列pending_functional，不试藏。navigation_flag=true只增加功能待审，不改导航标记，不单凭该标记重定义短试验资格，更不扩大永久删除。
- 新run双required覆盖结构完整性与视觉语义：空间托底/围合、道路标识、地标/入口/通路、构图层次密度/主题、玩法遮挡、动态灯光。以当前基线建立具体描述，未知不得放行，不能改合同绕过。深度仅作结构诊断，可发现洞，但深度不变不证明道路标识、美观或空间语义不变；本轮不新增自动深度capture，仍颜色五帧＋宿主读图。

## 美术协同（沿用0.2.0-rc1功能）

不确定项目在源trial恢复/关闭后用scripts/art_review.py export生成自包含review.html/bundle.json/图片ZIP，问题具体到真实可见表达。有效静态证据与技术不足分开；不稳定/缺失目标不生成虚假可删建议，负控不是美术资产卡。

美术页面可离线填写保留/同意试减/修改/补图，导入/导出反馈JSON，无账号鉴权、服务器或自动保存。脚本art_review.py import只验证并生成不可执行计划，反馈文本从不执行。批次/图像/hash/revision/成员/重叠冲突和当前版本/直接资产hash均需检查；源变化标stale，不能沿用旧token。0.2.1-rc1的record/schema新增字段可能使旧反馈stale，不能删除screening/spatially_loaded/primitive_components伪造旧指纹，也不回写旧run的合同/证据；必须新批次、新基线、新证据。

UE已加载正确范围时，用scripts/art_review_live.py snapshot(member_paths)只读当前记录/版本/hash，重新导入；需要复验且已获范围授权时才显式retest(session,plan,case_id,source_proposal=原卡完整提案)，每次一case，原合同和主GI等技术门槛不绕过。旧卡合同不满足新run双required或反馈stale时停止沿用旧计划，建立新批次和当前基线合同，不改旧卡冒充通过。结构硬保护不能由trial_reduce解锁。workflow_test不是美术批准，默认拒绝执行，测试显式allow_workflow_test=true。修改资产任务手工处理，保留不动源。代码接入完成，真实feedback到新UE复验尚未验收。

## 边界

- 这是短时间、合作式编辑器试验，不是完整save guard或恶意进程隔离。执行期间不允许同时编辑/保存或第二Agent操作UE。
- 同opID查询不重做，重复且不同payload拒绝。timeout不代表动作未执行。
- 任何读不到/未加载/错对象/未授权dirty或授权dirty基线变化/外部场景变化均fail closed，不能把缺值置零。隔离A0/A/R及全部上下文黑图无效；隔离隐藏后的B0/B可为合法空黑底，仅在与有效A/R绑定时使用。
- 不用像素比例决定可删，不凭无碰撞或尺寸判无功能，不用射线代替渲染可见证据。
- 自有manifest保留active_trial和待恢复快照；restore失败不能报完成，不清用户dirty、不用全局undo/restore all、不丢弃用户LI。
- API/模型/权限缺失时报告阻塞，不装个人付费渠道、不临时改工程或升级引擎绕过。

## 本地校验

`scripts/example.py`检查自包含文件与无独立模型HTTP调用；scripts目录的test_*.py用于离线/Mock回归，不是真场景认证。candidate_screening.py仅标准库，actor_framing.py为纯几何，actor_observation.py依赖Pillow/numpy。新UE现场与新增类型适配尚未验证，离线结果不能替代现场验收。

完整接口、路径定位、产物格式和调用顺序见 `references/api_reference.md`。限制声明见 `assets/example_asset.txt`。
