# UE5 World Partition 装饰物剔除（VisualGrid）：精确 OBB 复核、LI 展开统计与批量 CL（NeoRing）

对象：S1Game（UE5.5.4 GR fork）NeoRing 地图的移动端场景资产删减。工具链：离线 `.uasset` 包扫描（`offline_inventory.py`）+ 编辑器 `load_object` 精确 OBB（`actor_obb.py`）+ `runtime_grid` 批量修改 + P4 批量 CL/校验。

一句话结论：**NeoRing 当前不含 HLOD 的场景 Actor 为 77,889 个唯一包 / 115,764 个展开实例；其中标记 VisualGrid（移动端剔除）的装饰物 20,943 个唯一 / 39,111 个展开（26.9% / 33.8%）。** 2026-12-17~18 的 OBB 复核清空 72 个多标（>1.5m 非表面件）、补标 1,039 个漏标（≤1.5m），并回退历史补标中 32 个 >1.5m 的实际差异，已分 3 个 CL 提交：1361556（72）、1361561（1,039）、1361563（32）。

历史口径纠错：最早报告里的 149,973 个场景 Actor 是把已经被 `get_actor_descs()` 按 LI 实例重复展开的 desc 又乘了一遍虚高的 `world_weight`，属于重复计算；修正后为 115,156（不含 920 HLOD）。本文统计以 2026-12-18 磁盘扫描为准，并把“唯一 Actor 包”和“LI 展开实例”两个口径分开写清楚。

## 1. 结论与当前口径

**当前快照（2026-12-18 磁盘态，不含 920 个 HLOD）：场景总 Actor 77,889 唯一 / 115,764 展开；VisualGrid 装饰物 20,943 唯一 / 39,111 展开。** 含 HLOD 时对应为 78,809 唯一 / 116,684 展开（上一轮口头播报的含 HLOD 数字）。

| 范围 | 唯一 Actor | 展开 Actor | 占场景比例（唯一 / 展开） |
|---|---|---|---|
| 场景总量（不含 HLOD） | 77,889 | 115,764 | 100% |
| VisualGrid 装饰物（剔除） | **20,943** | **39,111** | **26.9% / 33.8%** |
| 保留常驻 | 56,946 | 76,653 | 73.1% / 66.2% |
| 附：含 920 个 HLOD 的场景总量 | 78,809 | 116,684 | — |

VisualGrid 装饰物按类型拆（全场景仅这三类还有 VisualGrid 标记；光源已全部恢复）：

| 类 | 唯一 Actor | 展开 Actor |
|---|---|---|
| StaticMeshActor | 20,398 | 38,546 |
| NiagaraActor | 353 | 373 |
| DecalActor | 192 | 192 |
| **合计** | **20,943** | **39,111** |

- **删减/改网格不改变场景 Actor 数量**：本轮只修改外部 Actor 包的 `runtime_grid` 属性；场景总量变化来自资产/实例内容变化，与剔除无关。
- **本轮净变化**：OBB 复核补标 +1,039、清空 -72、回退 -32（实际 diff）；最终 VisualGrid 20,943 唯一 / 39,111 展开。
- **三个已提交 CL**：1361556（清空多标 72）、1361561（补标漏标 1,039）、1361563（回退 32）。
- **未计入项**：4 个没有任何实例引用的 LI 资产（1,142 个包）、920 个 WorldPartitionHLOD；光源（Spot/Rect/Point 共 4,635 唯一）已全部退出 VisualGrid。

**图 1 · NeoRing 装饰物剔除全景数据流：包 → 规则/OBB 判定 → runtime_grid 写回 → Group7=0 运行时剔除 → 唯一/展开双口径统计**

图 1（全景数据流）：① 外部 Actor 包 79,951 个 .uasset（磁盘），含类路径 / bIsSpatiallyLoaded / 现有 runtime_grid / LI 复用实例；② 判定（规则 + OBB）：目标类 StaticMesh / Niagara / Decal，精确 OBB = 组件 bounds × scale，阈值 OBB max ≤ 150cm，例外：光源恢复、表面件语义；③ 写回 runtime_grid：VisualGrid = 可剔除，""（None）= 默认常驻，本轮 72 清空 / 1,039 补标；④ 移动端运行时：RuntimeGrid = VisualGrid → Group7 缩放 = 0 → LoadingRange = base × 0 → 网格不加载；⑤ 当前统计输出（不含 HLOD）：场景 77,889 唯一 / 115,764 展开；装饰 20,943 唯一 / 39,111 展开，占比 26.9% / 33.8%；常驻 56,946 唯一 / 76,653 展开。含 920 HLOD 时场景为 78,809 / 116,684。

## 2. VisualGrid 剔除机制：runtime_grid 与 Group7 缩放

**结论：`runtime_grid = "VisualGrid"` 把 Actor 分到第 7 组加载网格（Group7），Android 全画质档把该组 LoadingRangeScale 配成 0，因此该网格的加载半径为 0（不加载）。** 注意术语方向：「恢复 VisualGrid」= 让它被剔除；「清空 VisualGrid」= 让它常驻加载。

| runtime_grid | 含义 | 移动端行为 |
|---|---|---|
| "VisualGrid" | 可剔除（进入 VisualGrid 层） | `wp.Runtime.LoadingRangeScale.Group7=0;VisualGrid` → 该网格不加载 |
| ""（None/清空） | 不剔除（默认网格常驻） | 正常流送加载 |

Actor 侧属性是 FName：`Actor.h:916` 定义 `FName RuntimeGrid`（编辑器里的 `runtime_grid`），`WorldPartitionActorDesc.h:431` 在 ActorDesc 中持久化同名字段。平台侧配置在 `AndroidScalability.ini` 的 5 个视距档全部设置 `wp.Runtime.LoadingRangeScale.Group7=0;VisualGrid`（`AndroidScalability.ini:53`、`AndroidScalability.ini:65`、`AndroidScalability.ini:77`、`AndroidScalability.ini:84`、`AndroidScalability.ini:91`）。

运行时取值链：`WP.Runtime.LoadingRangeScale.Group7` 绑定 `GWPLoadingRangeScale[7]`（`WorldPartitionRuntimeSpatialHash.cpp:227`）；`FSpatialHashStreamingGrid::GetLoadingRange()`（`WorldPartitionRuntimeSpatialHash.cpp:335`）按 `GroupID` 取缩放系数，其中 `case 7` 使用 `GWPLoadingRangeScale[7]`（`WorldPartitionRuntimeSpatialHash.cpp:381`），返回值是 `LoadingRange * LoadingRangeScale`（`WorldPartitionRuntimeSpatialHash.cpp:389`），系数 0 即 0 加载半径。运行时按组调值也支持第 7 组：`UWorldPartitionRuntimeSpatialHash::SetGridLoadingScaleByGroup()` 的 `case 7` 在 `WorldPartitionRuntimeSpatialHash.cpp:1557`。

编辑器侧可用 `wp.editor.gridshowflag <GridName> <0|1|2|*>` 按 RuntimeGrid 批量隐藏/显示/只看（命令注册在 `WorldPartition.cpp:343`），用于确认某网格内的 Actor 集合。

**图 2 · VisualGrid 在移动端不加载的机制：Actor 属性 → 网格分组 Group7 → AndroidScalability 全档 Group7=0 → LoadingRange × 0**

图 2（运行时机制）：① Actor 属性：runtime_grid = "VisualGrid"，AActor.RuntimeGrid（FName），随外部 Actor 包 / ActorDesc 持久化（Actor.h:916、WorldPartitionActorDesc.h:431）；② 运行时网格分组：网格名 VisualGrid 对应 GroupID = 7，网格加载范围按组缩放；③ Android 画质配置：AndroidScalability.ini 中 ViewDistanceQuality@0..4 全档 `wp.Runtime.LoadingRangeScale.Group7=0;VisualGrid`（AndroidScalability.ini:53 / 65 / 77 / 84 / 91）；④ FSpatialHashStreamingGrid::GetLoadingRange()：LoadingRangeScale = GWPLoadingRangeScale[7] = 0，return LoadingRange * 0 = 0，该网格不产生加载半径（WorldPartitionRuntimeSpatialHash.cpp:227 / 381 / 1557）。

## 3. 装饰物判定规则与语义例外

**结论：现行装饰物集 = 目标类且 `bIsSpatiallyLoaded=True`，其精确 OBB 最大边 ≤ 150cm（恰好 150cm 算装饰物）；光源全部豁免恢复；表面件语义与 DecalActor 不按尺寸判多标。**

| 维度 | 现行口径（2026-12-18） | 说明 |
|---|---|---|
| 候选类 | StaticMeshActor / NiagaraActor / DecalActor | 光源 Spot/Rect/Point 已全部清空 runtime_grid 恢复常驻（4,635 唯一；CL 1342812 / 1342818 / 1342821 / 1342831） |
| 空间加载 | bIsSpatiallyLoaded = True | 非空间加载的 Actor 不进入候选 |
| 尺寸阈值 | OBB 最大边 ≤ 150cm | 2026-12-18 用户口径：恰好 150cm 算装饰物；2 个 SM_GarbageCan（150.0cm）因此从多标中移出，193 个恰好 150.0cm 的 Actor 补入漏标 |
| 表面件语义 | DECAL / CABLE / WIRE / BUSH 不参与多标审计 | 名字命中表面件语义的即使 OBB >1.5m 也保留 VisualGrid（贴花/线缆等本来就是面片或细长件） |
| DecalActor | 192 个保留原状态，不按 OBB 尺寸复核 | DecalComponent 的 bounds 是 DecalSize 投影盒而非网格体尺寸（DecalComponent.cpp:438）；用户明确 DecalActor 不算多标 |
| NiagaraActor | 353 个保留原状态 | Niagara 没有静态 OBB（bounds 由模拟/fixed bounds 驱动），不进入 OBB 尺寸复核 |
| L0 玩法硬门槛 | 碰撞（BlockAll）/ 导航 / 交互 / 掩体优先保留 | 沿用前序规则；本轮 OBB 复核以既有 VisualGrid 集为输入，不重新放宽硬门槛 |

2026-12-17 复核前，VisualGrid 集包含 19,623 个 StaticMesh/Decal 包（OBB 需复核）与 353 个 Niagara、192 个 DecalActor；复核后当前 VisualGrid 仍包含 20,398 个 StaticMeshActor、353 个 NiagaraActor、192 个 DecalActor。

**边界说明**：多标 72 个中有 10 个名称含 `Decol`/`Decal` 拼写（如 `SM_Building_NR_Internal_01_1A_Decol_01`）与 2 个 `FENCE`（`SM_HandrailFence_01_*`），当前均按非表面件/非豁免处理，随 72 一起清空；如后续统一按贴花或 `FENCE` 语义豁免，可从 72 中再减（且要单独复核）。

## 4. 精确 OBB 提取：为什么不用 ActorDesc 的 AABB

**结论：ActorDesc 与 `get_actor_bounds()` 只给世界 AABB，旋转会膨胀、LI 容器还会二度变换；精确尺寸必须用编辑器 `load_object` 读取组件局部 bounds × scale（旋转不改变 OBB 边长）。**

- **ActorDesc 只有世界 AABB**：`WorldPartitionActorDesc.h:430` 存 `EditorBounds`（FBox），`WorldPartitionActorDescInstance.cpp:98` 的 `GetEditorBounds()` 在 `WorldPartitionActorDescInstance.cpp:100` 再 `TransformBy(GetContainerInstance()->GetTransform())`——LI 实例的容器旋转/平移把所有内部 Actor 的 AABB 再包一层。
- **get_actor_bounds 也是 AABB**：`AActor::GetActorBounds` 在 `Actor.cpp:5443` 调 `GetComponentsBoundingBox`（`Actor.cpp:2250`），后者把组件 world bounds 的 `GetBox()` 累加；`USceneComponent::GetStreamingBounds` 同样返回 `Bounds.GetBox()`（`SceneComponent.cpp:2737`）。
- **旋转膨胀无法靠 AABB 修正**：AABB 与 OBB 的数学界只有 `OBB ∈ [AABB/√3, √3·AABB]`，一个值既不是另一个的上界也不是下界。按 150cm 阈值：AABB ≤ 86.6cm 才可断定 OBB < 1.5m；AABB > 259.8cm 才可断定 OBB > 1.5m；中间地带必须精算 OBB。

**提取流程**（编辑器内只读，脚本 `C:/Users/djangozhang/.tclaude/skills/装饰物处理专家/scripts/actor_obb.py`）：

1. 从外部 Actor 包的 `.uasset` 二进制正则 `PersistentLevel\.([A-Za-z0-9_]+)` 解析对象名；
2. `unreal.load_object(None, pkg + "." + obj)` 单包加载 Actor（不进世界、不改 LI、不保存）；
3. StaticMeshComponent：`half = static_mesh.get_bounds().box_extent × relative_scale3d`，OBB 全尺寸 = 2 × half（旋转不改变三边长度）；
4. DecalComponent：`half = decal_size × relative_scale3d`（`DecalComponent.cpp:438` 的 `UDecalComponent::CalcBounds`）；注意 DecalActor 的 Actor rotation 返回 0，预测世界 AABB 时要取组件的 `relative_rotation`；
5. NiagaraComponent：无静态 OBB（simulation/fixed-bounds 驱动），返回 unsupported，不参与尺寸判定；
6. 取各组件 OBB 最大边 `obb_max_cm`，与 150cm 阈值比较；多组件 Actor 取最大。

- **验证**：主世界已加载 9/9 StaticMeshActor + 3/3 DecalActor，预测世界 AABB 与实机 `get_actor_bounds` 逐位一致；
- **LI 关卡内验证**：pin 顶层 `LI_Building_NR_16_1A5` 并 edit 后，30/30 个 VisualGrid Actor 的 standalone OBB 与关卡内实测 OBB 一致；
- **容器缩放**：NeoRing 全图 156 个唯一 LI 容器包的容器 scale 全为 (1,1,1)，standalone OBB 与关卡内一致；吞吐 ~0.25s/包，16,294 个复核候选全量计算无失败。

**图 3 · AABB vs OBB 与编辑器精确 OBB 提取流程（组件局部 bounds × scale）**

图 3（OBB 判定）：A——为什么 ActorDesc / get_actor_bounds 不够：世界 AABB 169.9 × 144.3 cm vs 实际 OBB 150 × 80 cm（示例为 150×80 矩形旋转 30°）；ActorDesc 只存世界 AABB（EditorBounds/ActorTransform），LI 实例再乘容器 TransformBy 二次膨胀；数学界 OBB ∈ [AABB/√3, √3·AABB]；源码：WorldPartitionActorDesc.h:430、WorldPartitionActorDescInstance.cpp:100、Actor.cpp:5443、Actor.cpp:2250、DecalComponent.cpp:438。B——编辑器 load_object 精确 OBB（scripts/actor_obb.py）：1) 包二进制正则 PersistentLevel\.([A-Za-z0-9_]+) 提对象名；2) unreal.load_object(None, pkg + "." + obj) 单包加载；3) StaticMeshComponent half = static_mesh.get_bounds().box_extent × relative_scale3d，OBB = 2 × half；DecalComponent half = decal_size × relative_scale3d，AABB 用组件 relative_rotation；NiagaraComponent 无静态 OBB；4) obb_max_cm = max(OBB 三边)，≤150cm 装饰物、>150cm 非装饰物；验证 9/9 StaticMesh + 3/3 Decal AABB 一致，LI 关卡内 30/30 OBB 一致，156 个 LI 容器 scale 全 (1,1,1)，~0.25s/包；阈值示例 Pipeline_259 OBB 136.3/86.3/135.6 标，Guardrail_01_125 150.6 清。

## 5. 统计口径：唯一 Actor 包 vs LevelInstance 展开实例

**结论：场景尺寸必须区分「唯一 Actor 包（资产数据量）」与「按 LI 实例权重展开（玩家实际会遇到）」；旧值 149,973 与 68,248 是重复展开错误，已作废。**

| 口径 | 场景展开 Actor | VisualGrid 展开 Actor | 说明 |
|---|---|---|---|
| 2026-11 初版（作废） | 149,973 | 68,248 | desc 已按 LI 实例重复，再乘虚高 world_weight（18_1A 记 40 实 14；14_1A 记 41 实 21），双重展开 |
| 2026-11 修正 | 115,156 | 45,484 | get_actor_descs 116,076 − HLOD 920；desc 条数本身就是展开数 |
| 2026-12-11 恢复光源后 | 115,156 | 38,354 | 4,635 个光源退出 VisualGrid（展开 7,130） |
| 2026-12-18 当前（不含 HLOD） | **115,764** | **39,111** | 比 115,156 多 608；来自内容/实例变动（+290 唯一包）与本轮 OBB 复核（+1,039 / −72 / −32） |

**当前磁盘扫描方法**（2026-12-18）：扫 3 个 NeoRing 根目录的 `.uasset` 共 79,951 个；剔除 4 个未被任何实例引用的 LI 资产（1,142 个包）后剩 78,809；再剔除 920 个 WorldPartitionHLOD 得场景唯一 77,889。

| 项 | 数量 | 说明 |
|---|---|---|
| 磁盘 Actor 包（3 个根） | 79,951 | `__ExternalActors__/Arts/Scene/Level_Instance/NeoRing` + `.../Maps/NeoRing/POI_Art` + `.../Maps/NeoRing/NeoRing` |
| 4 个未实例化 LI 资产 | 1,142 | L_NR_POI4EX_C_Art_B 555 + GB_Building_NR_26_1A 326 + LI_Building_NR_22_2A 260 + LI_NR_Building_29_2A 1；展开权重=0 |
| WorldPartitionHLOD | 920 | 场景统计默认不含（旧口径也用 116,076 − 920 = 115,156） |
| 场景唯一 Actor（不含 HLOD） | 77,889 | 79,951 − 1,142 − 920 |
| LI 展开 Actor（不含 HLOD） | 115,764 | 按 LI 实例权重求和 |
| 场景唯一 Actor（含 HLOD） | 78,809 | 上文口头播报数字；77,889 + 920 |
| LI 展开 Actor（含 HLOD） | 116,684 | 77,573 常驻 + 39,111 VisualGrid（含 HLOD 的展开） |

- **展开权重算法**：扫描 LI 容器包（包含 `/Script/Engine.LevelInstance`）读其引用的子关卡 `.umap` 路径得到父子关系；从主世界 `NeoRing` 权重 1 开始，`child_w = Σ(parent_w × 每父实例引用数)` 迭代收敛；每个 Actor 包的展开数 = 所在关卡权重。当前 LI 父子树 99 条边、51 个加权关卡、共 165 个 LI 包（世界 vs 子关卡），最大权重 21×（`LI_Building_NR_14_1A`）。
- **具体例子**：`LI_Building_NR_18_1A` 权重 14，资产内 508 个 VisualGrid 包 → 508 × 14 = 7,112 个展开实例；`LI_Building_NR_14_1A` 权重 21，57 个 VisualGrid 包 → 57 × 21 = 1,197 个；`LI_Building_NR_05_1A` 权重 1，4,259 个 → 4,259 个。
- **为什么旧数偏大**：`get_actor_descs()` 返回的 desc 已经按 LI 实例重复（18_1A 每个唯一包出现 14 次），旧算法又对去重后的唯一包乘 `world_weight`（且 weight 记成 40/41），等于展开两次；新的离线算法只乘一次，且用 LI 容器包的重建树校验过 18_1A=14、14_1A=21。
- **为什么现在比 115,156 多 608**：同一不含 HLOD 口径下唯一包从 77,599（78,519 含 HLOD − 920）到 77,889（+290），展开从 115,156 到 115,764（+608），是场景内容/实例在这几天变化，不是删减造成。

**图 4 · 当前统计（不含 HLOD）：唯一 vs LI 展开的堆叠柱（VisualGrid vs 常驻）与 LI 权重/旧口径纠错**

图 4（当前统计，不含 HLOD）：场景唯一 77,889（VG 20,943 占 26.9% + 常驻 56,946）；场景展开 115,764（VG 39,111 占 33.8% + 常驻 76,653）；含 920 HLOD 时唯一 78,809 / 展开 116,684。VG 构成：StaticMeshActor 20,398 唯一 / 38,546 展开，NiagaraActor 353 / 373，DecalActor 192 / 192。右侧口径：79,951 磁盘包 − 1,142 未实例化 LI − 920 HLOD = 77,889 唯一；4 个未实例化资产分别为 L_NR_POI4EX_C_Art_B 555、GB_Building_NR_26_1A 326、LI_Building_NR_22_2A 260、LI_NR_Building_29_2A 1；child_w = Σ parent_w × count，99 条边 / 51 个加权关卡，最大权重 21×（14_1A），例 18_1A 508 × 14 = 7,112；旧 149,973 因 desc 已重复 + 又乘虚高 world_weight（18_1A 记 40、14_1A 记 41）作废；修正 115,156，当前 115,764（+608；唯一 77,599→77,889 +290）。

## 6. 2026-12-17~18 OBB 复核与批量修改

**结论：对 16,294 个 AABB 无法直接判定的候选做了精确 OBB 复核，得到 72 个多标（清空 runtime_grid）与 1,039 个漏标（补标 VisualGrid），另有历史补标 32 个 >1.5m 回退。**

### 6.1 复核范围与先验剪枝

复核对象是目标类且 `bIsSpatiallyLoaded=True` 的 StaticMesh/Decal Actor（Niagara 无静态 OBB 不参与；非空间加载的不参与）。利用 AABB 与 OBB 的数学界 `OBB ∈ [AABB/√3, √3·AABB]` 预筛：AABB ≤ 86.6cm 必小于 150cm、AABB > 259.8cm 必大于 150cm，只有中间带需要算 OBB。

| 复核前集合 | 唯一包 | 需算 OBB | 按 AABB 直接确定 |
|---|---|---|---|
| 已标 VisualGrid 的 SM/Decal | 19,623 | 8,120 | 11,503 个 AABB ≤ 0.866m → 必 <1.5m（保留） |
| 非 VG target + spatially loaded 的 SM/Decal | 38,971 | 8,174 | 30,797 个 AABB > 2.598m → 必 >1.5m（保持非 VG） |
| **合计** | 58,594 | **16,294** | 42,300 个由 AABB 界直接跳过 |

### 6.2 复核结果与处置

| 结果 | 数量 | 构成 | 处置 | 提交 CL |
|---|---|---|---|---|
| **多标**（VisualGrid 且 OBB > 150cm） | **72** | 全 StaticMeshActor：PIPE 19 / WALL 13 / BUILDING 12 / LAMP 12 / GROUND 8 / OTHER 5 / FENCE 2 / GUARDRAIL 1；OBB 最小 150.6cm（SM_Guardrail_01_125）、最大 14,934.8cm（SM_Building_NR_Internal_01_1A_Decol_01） | 清空 runtime_grid → "" | 1361556（72 文件） |
| **漏标**（非 VG 且 OBB ≤ 150cm） | **1,039** | 全 StaticMeshActor；原 grid：None 1,031 + GroundGrid 8；OBB 60.2~150.0cm；语义：OTHER 334 / CRATE 257 / PIPE 134 / CABLE 96 / WIRE 84 / BARREL 51 / BUILDING 43 / GROUND 16 / WALL 6 / FENCE 5 / ROCK 3 / GRASS 3 / DECAL 2 / ROAD 1 / CLIFF 1 / DOOR 1 / GUARDRAIL 1 / LAMP 1 | 标 runtime_grid = "VisualGrid" | 1361561（1,039 文件） |
| 历史补标 >1.5m 回退 | 32 | 380 补标复核出的 51 个 >1.5m 中，实际落盘有 diff 的 32 个（原记 33 中 1 个无 diff） | 清空 runtime_grid | 1361563（32 文件） |

- **多标两步收敛**：原始判定 OBB >150cm 有 2,291 个（SM 2,099 + DecalActor 192；其中恰好 150.0cm 的 2 个 `SM_GarbageCan_01/2` 在 12-18 口径调整后移出）；剩余 2,289 个；再排除 DecalActor 192 与表面件语义（DECAL/BUSH/CABLE/WIRE 等）以及恰好 150 的 2 个 → **72 个**全部 StaticMeshActor。
- **漏标两步收敛**：原先 846 个（OBB <150cm）;按「恰好 150cm 也算装饰物」新增 193 个恰好 150.0cm（如 SM_ChipContainer_01 150.0/80.0/110.0）→ **1,039 个**；全部 StaticMeshActor，其中 8 个原先在 GroundGrid（POI03C Pipeline 系列），被改为 VisualGrid。
- **漏标语义构成**（全部 1,039）：OTHER 334、CRATE 257、PIPE 134、CABLE 96、WIRE 84、BARREL 51、BUILDING 43、GROUND 16、WALL 6、FENCE 5、ROCK 3、GRASS 3、DECAL 2、ROAD 1、CLIFF 1、DOOR 1、GUARDRAIL 1、LAMP 1。
- **GroundGrid 改为 VisualGrid 的 8 个**：`SM_POI03C_Pipeline_25/261/259/267/27/268/31/33`（均在 `L_NR_POI03_C_Art`，OBB 136.3/86.3/135.6cm）。已用编辑器加载并选中 `SM_POI03C_Pipeline_259` 验证；同组 259~264 被编辑器作为一组同时选中（259、261 均为本次改动）。

**图 5 · OBB 复核漏斗：16,294 个候选 → 72 个多标（清空）/ 1,039 个漏标（补标）**

图 5（OBB 复核）：复核候选（2026-12-17 改前）：VisualGrid SM/Decal 唯一 19,623（需算 OBB 8,120；其余 11,503 AABB≤0.866m 必<1.5m）；非 VG target + spatially loaded SM/Decal 38,971（需算 8,174；其余 30,797 AABB>2.598m 必>1.5m）；AABB 数学界 OBB∈[AABB/√3, √3·AABB]。精确 OBB 计算 16,294 候选 = 8,120 + 8,174，全量算完无失败。多标（VG 且 OBB>150cm）：原始 2,291 → 去恰好 150cm 的 2 个 GarbageCan → 2,289 → 排除 DecalActor 192 + 表面件语义 → 72（全 SM；PIPE 19 / WALL 13 / BUILDING 12 / LAMP 12 / GROUND 8 / OTHER 5 / FENCE 2 / GUARDRAIL 1；范围 150.6cm~14,934.8cm；10 个含 Decol/Decal 拼写及 2 个 FENCE 未豁免）→ 清空 runtime_grid CL 1361556（72 文件）。漏标（非 VG 且 OBB≤150cm）：1,039（全 SM；原 grid None 1,031 + GroundGrid 8；OBB 60.2~150.0cm；恰好 150cm 新增 193 个；OTHER 334 / CRATE 257 / PIPE 134 / CABLE 96 / WIRE 84 / BARREL 51 / BUILDING 43 / GROUND 16 / WALL 6 / FENCE 5 / ROCK 3 / GRASS 3 / DECAL 2 + 其余 6 类各 1）→ 标 VisualGrid CL 1361561（1,039 文件）。另回退历史 >1.5m 补标 32 个实际 diff CL 1361563。

## 7. 批量修改、P4 提交与文件锁处理

**结论：批量改 walk 走关卡上下文的 scene_traverse 最稳；少量/被平台过滤看不到的包用 load_object 直改时，必须先迁出、逐包确认可写、保存后读盘校验，失败必须回滚内存。**

- **批量路径（常规）**：`scene_traverse` 在 world 全图或 LI Edit 上下文中遍历 Actor，handler 只改目标包 `runtime_grid`；保存前分块（每 50 个）用 editor provider `unreal.SourceControl.check_out_files` 迁出，保存必须 `save_packages(..., only_dirty=False)`（`only_dirty=True` 会静默跳过）。
- **load_object 路径（绕 WP 平台过滤/未加载）**：`unreal.load_object(None, pkg + "." + obj)` + `set_editor_property` + `modify()` + `save_packages([...], False)`。⚠️ 只能小批量用：`save_packages` 需 `MoveFile` 备份旧 `.uasset`，若包被编辑器占用（关卡/LI 仍在内存）会失败；失败后不 reload 内存会留下“未保存 Actor”。必须逐包读盘验证 `b'VisualGrid' in bytes`。
- **本轮文件锁处理**：3 个漏标包 `SM_WeaponCrates_38/296/298`（`GB_NR_Gap_11B_Art`）在 load_object 保存时被 UnrealEditor 持锁失败。解法：在编辑器内调用 `unreal.EditorLevelUtils.remove_level_from_world` 移除 `/Temp/.../GB_NR_Gap_11B_Art_LevelInstance_*` 临时 Level（levels 7→6），再重新签出 3 个包 → load_object → 设 `runtime_grid="VisualGrid"` → save_packages 成功，dirty=0；3 个文件 reopen 进 CL 1361561 后描述改回 1,039。
- **P4 规则**：改前用 UE provider 迁出（外部 `p4 edit` provider 不认，保存会弹 Check Out 模态框）；`p4 change -i` 更新 pending CL 描述时必须回灌 `p4 change -o` 的完整 spec（只写 Description 掉 Files 会输出 removing files 并把 CL 清空）；depot 路径大小写敏感；提交钩子会重命名 CL 号，提交后按新号 `p4 describe -s` 核对文件数；`p4 -x - diff -sa` 条数须等于文件数（抓 no-op）。
- **P4 文件列表与落盘**：CL 1361556 = 72 个清空；CL 1361561 = 1,039 个补标；CL 1361563 = 32 个回退。磁盘校验：1,039/1,039 含 `VisualGrid`、72/72 不含；`diff -sa` 分别 1039 和 72 全量生效；提交后 default 为 0。

## 8. 校验清单与复现方式

每次批量改完必跑下列闭环；本次全部通过。

1. **磁盘二进制校验**：针对目标清单逐包读 `.uasset` 字节验证 `b"VisualGrid"` 存在/不存在（1039/1039 含、72/72 不含）。
2. **P4 实际差异**：`p4 -x - diff -sa < 清单` 的条数 == 文件数（1039 / 72 / 32 全量）。
3. **提交后 CL 核对**：`p4 describe -s <新 CL> | grep -c '^... //'` 等于文件数（1361556=72、1361561=1039、1361563=32）；`p4 opened` 无 default 遗留。
4. **场景/装饰物重新盘点**：离线扫 3 个 NeoRing 根，计算唯一/展开两口径，与本表数字对齐。
5. **抽样 live 检查**：编辑器 `get_all_level_actors()` 读 `runtime_grid`，确认目标集合已生效；选中的 GroundGrid→VisualGrid 样本 `SM_POI03C_Pipeline_259` 运行时显示 VisualGrid。

```
# 离线盘点（在 skill scripts 目录，Git Bash 下 /Game 参数要 MSYS_NO_PATHCONV=1）
python -X utf8 offline_inventory.py \
  --content D:/GR_DevTest/S1Game/Content \
  --roots __ExternalActors__/Arts/Scene/Level_Instance/NeoRing \
          __ExternalActors__/Maps/NeoRing/POI_Art \
          __ExternalActors__/Maps/NeoRing/NeoRing \
  --world /Game/Maps/NeoRing/NeoRing --out inventory.json

# P4 差异/提交核对
P4CLIENT=DJANGOZHAN-PCFW_GR_DevTest p4 -x - diff -sa < files.txt | wc -l
P4CLIENT=DJANGOZHAN-PCFW_GR_DevTest p4 describe -s 1361561 | grep -c '^\.\.\. //'
```

脚本位置：`C:/Users/djangozhang/.tclaude/skills/装饰物处理专家/scripts/`（`offline_inventory.py`、`actor_obb.py`、`ue_direct_edit.py`、`p4_batch.py`、`ue_mcp.py`）；本轮数据与明细：`D:/GR_DevTest/.planning/2026-10-31-mobile-scene-cull-ai/`（`obbscan_results.json`、`obbscan_wrong_nonsemantic_72.json`、`obbscan_missed_1039_le150.json`、`gridfix_results.json`、`current_vg_inventory_20261218.json`）。

## 9. 边界、遗留与假设

- **未实例化 LI 资产**：4 个资产（`L_NR_POI4EX_C_Art_B` 555、`GB_Building_NR_26_1A` 326、`LI_Building_NR_22_2A` 260、`LI_NR_Building_29_2A` 1）未被任何实例引用，展开权重记 0；它们不计入场景唯一/展开总量。此前 `scene_totals.json` 备注 `22_2A` 有包但未实例化，与本轮扫描一致。
- **HLOD**：每个 HLOD 唯一 1、展开 1，共 920 个；本文主口径不含 HLOD（与旧 115,156 口径一致）。含 HLOD 的数字同时列出（78,809 / 116,684），两者不要混用。
- **Niagara / 非空间加载**：VisualGrid 353 个 Niagara 因无静态 OBB 未参与复核；非 VG 的非空间加载目标 677 个未纳入 OBB 复核（规则要求 spatially loaded）。
- **语义未完全豁免项**：72 个多标中 10 个名称含 `Decol`/`Decal` 拼写与 2 个 `FENCE` 目前在清空列表中；若产品语义确认 FENCE/贴花名称豁免，需要从 72 中再减并单独核对。
- **OBB 侧前提**：standalone OBB 使用 Actor 自身 scale；LI 容器 scale 已实测全 (1,1,1)，若将来出现非 1 容器 scale，需把容器 scale 乘入 OBB。世界 AABB/位置必须进 LI 编辑态或用容器变换，本文只使用 OBB 边长做阈值判定。
- **源码基线**：引用行号对齐本地 `D:/GR_DevTest/UE5EA`（UE 5.5.4 fork，profile `++GR+DevTest`）与 `S1Game/Config/Android/AndroidScalability.ini`（2026-12-18 工作区态）；源码/配置若同步变动，行号需按内容重新核对。

## 10. 参考资料

- 引擎 WorldPartition 分组缩放：`WorldPartitionRuntimeSpatialHash.cpp:227`（CVar Group7 定义）、`WorldPartitionRuntimeSpatialHash.cpp:335`（GetLoadingRange）、`WorldPartitionRuntimeSpatialHash.cpp:381`（case 7）、`WorldPartitionRuntimeSpatialHash.cpp:1557`（SetGridLoadingScaleByGroup case 7）。
- 配置：`AndroidScalability.ini:53`、`AndroidScalability.ini:65`、`AndroidScalability.ini:77`、`AndroidScalability.ini:84`、`AndroidScalability.ini:91`（ViewDistanceQuality@0..4 全档 `Group7=0;VisualGrid`）。
- Actor/ActorDesc/组件边界：`Actor.h:916`（RuntimeGrid）、`WorldPartitionActorDesc.h:431`（RuntimeGrid 字段）、`WorldPartitionActorDesc.h:430`（EditorBounds）、`WorldPartitionActorDescInstance.cpp:98` / `WorldPartitionActorDescInstance.cpp:100`（GetEditorBounds TransformBy 容器）、`Actor.cpp:5443`（GetActorBounds）、`Actor.cpp:2250`（GetComponentsBoundingBox）、`SceneComponent.cpp:2737`（GetStreamingBounds）、`DecalComponent.cpp:438`（UDecalComponent::CalcBounds）。
- 调试：`WorldPartition.cpp:343`（`wp.editor.gridshowflag`）。
- 数据与复核报告：`D:/GR_DevTest/.planning/2026-10-31-mobile-scene-cull-ai/obb_scan_report_20261217.md`、`obbscan_results.json`、`obbscan_wrong_nonsemantic_72.json`、`obbscan_missed_1039_le150.json`、`current_vg_inventory_20261218.json`。
- Skill：`C:/Users/djangozhang/.tclaude/skills/装饰物处理专家/SKILL.md`（能力①离线盘点、②视觉/镂空验证、③批量标记、④直改、⑥P4、⑧精确 OBB）。
