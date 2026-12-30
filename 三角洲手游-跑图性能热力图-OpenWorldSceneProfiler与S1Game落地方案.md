# 三角洲手游跑图性能热力图与 S1Game 落地方案
三角洲手游国服 Android 1.201.37119.49 已能从位置和视角记录复算无底图热力图。内存指标还可从系统的 VmRSS 起算。渲染统计写回、状态 5 的出口和启用模型的预测公式仍未确认。第 1 至 4 节讲三角洲，第 5 节起为独立的 S1Game 方案。

**阅读入口**　[Shipping 与普通换点](DFM-Heatmap-Pixel-20261229/index.html#shipping)　[跨图与 PSO 触发条件](DFM-Heatmap-Pixel-20261229/index.html#flow)　[状态 5 的首写和推进核验](DFM-Heatmap-Pixel-20261229/index.html#state5)　[DFM 像素复算与证据表](file:///E:/AiDoc/DFM-Heatmap-Pixel-20261229/index.html)　[三角洲的取证范围](#part1)　[工程改动清单](#part5)　[NeoRing 200 点复核](#part6)　[分期验收](#part9)　[点位明细](#part11)

<a id="part1"></a>

## 1　OpenWorldSceneProfiler 如何从跑图生成空间性能热力图

**有这项研发测试能力。** 一条原生路径把地图上的采样点、相机方向和性能读数连到按指标生成的二维图像，并带有图片提交逻辑。现有材料没有普通玩家对局触发它的证据。`map-heatmap.md:5` `Perf-Heatmap-20261229.md:3-5`

### 整套系统的原理摸清了吗

**普通指标从记录到颜色已经过同版指令对照。** 五张合成图共 5,242,880 个像素的数值与颜色一致。测试代入样本和表行并模拟容器操作，尚未与同轮真机 PNG 对照。单个视角内的跨帧取数、同一位置的视角取大、同像素不同位置取大，要分开理解。`Perf-Heatmap-Pixel-20261229.md:114-119` `Perf-Heatmap-20261229.md:50`

| 问题 | 已经能解释 | 还不能确定 |
|---|---|---|
| 一个视角的数值从哪里来 | 60 个位置字段、84 个视角字段可读取，52 个可追到采集或统计块写入。内存、流送时长有更完整的路径。`Perf-Heatmap-Pixel-20261229.md:25-32` | BasePassDrawCallNum 与 GPUTime 的有效渲染回填、跨帧口径、状态 5 如何继续。`Perf-Heatmap-Pixel-20261229.md:48-61` |
| 一个像素为何变红 | 两层取大、四边排除、半径 20 的最近源补洞、普通色带和专项配色均已核验。`Perf-Heatmap-Pixel-20261229.md:68-91` | 启用推理的模型及综合总分公式。同版默认专项路径返回双零。`Perf-Heatmap-Pixel-20261229.md:95-97` 两个预测入口共 40 次测试均没有读取传入的特征对象。`Perf-Heatmap-Methods-20261229.md:35-39` |
| 生成的图如何反馈 | 已核入口同时受任务和指标开关约束，能生成 PNG 并构造 DWorld 图片提交信息。`Perf-Heatmap-20261229.md:44-46` | 平台如何接收、跨设备汇总、比较版本和展示。是否有普通玩家对局触发这条路径也没有证据。 |

**可以直接改读数验算。** 打开 [离线像素演算与 13 个状态入口](file:///E:/AiDoc/DFM-Heatmap-Pixel-20261229/index.html)，能切换系统内存与绘制次数案例、检查 144 个固定字段的来源，也能下载 [复算器与样例](file:///E:/AiDoc/DFM-Heatmap-Pixel-20261229.zip)。合成案例里，原始视角值 210 和 330 先取 330，同像素的另一位置为 270，结果仍为 330。附近未采样的点也能变红。`Perf-Heatmap-Pixel-20261229.md:7-21`

1. **选择区域。** 任务提供地图、区域、点位与目标位姿。地图决定候选指标表，画质决定所用参考值。`Perf-Heatmap-20261229.md:11-14` `Perf-Heatmap-20261229.md:20`
2. **定位后测量。** 等待场景状态满足要求，在就绪点位按视角记录位置、方向、POI 和指标。`Perf-Heatmap-20261229.md:19`
3. **结束后反馈。** 已核入口先检查任务和指标开关，再把相应的成本样本投影到栅格，用颜色缓冲编码 PNG，调用图片提交逻辑。`Perf-Heatmap-20261229.md:44-46` `Perf-Heatmap-20261229.md:60-63`

下面沿着一个假设的 `BasePassDrawCallNum` 样本演算。图中的坐标、两次绘制量和预算都是教学用数值。只有色表区间和已注明的处理分支来自该版证据。S1Game 的工程方案从第 5 节开始。

<a id="part2"></a>

## 2　SceneProfile 布点、流送等待与多视角采样

**一个采样点需要同时回答“站在哪”和“看向哪”。** 同一处路口转向建筑或空地，显示的资源会变。保留视角能让后续排查回到产生高读数的画面。`OpenWorldStreaming.hpp:1183-1186` `OpenWorldStreaming.hpp:2735-2766`

| 输入 | 已确认的内容 | 证据 |
|---|---|---|
| 测试地图 | 默认配置包括 Iris_SceneProfile、Dam_Iris、Forrest。33 条不同的 SceneAutomation 烹饪配置反映构建范围。 | `DefaultGame.ini:678-681` `DefaultGame.ini:761-1081` |
| 地图关联 | Iris_SceneProfile 关联 Iris_Automation、Iris_SceneCruising。40 条以 _SceneProfile 结尾的依赖记录按 MapName 去重后为 39 个，Fault 出现两次。不能由此推算实测地图数。 | `DefaultOpenWorldTileSettings.ini:432` `DefaultOpenWorldTileSettings.ini:464-536` |
| 区域与点位 | 候选方法有 NavMesh、Collision、NavMesh_Hydrant。区域能指定间距、二维边界、子区、关卡和渲染详情点，自定义点带位置和朝向。 | `OpenWorldStreaming.hpp:358-363` `OpenWorldStreaming.hpp:1209-1221` `OpenWorldStreaming.hpp:2160-2173` |
| 连续路线 | 位置数组、记录文件、样条、分段命令和流送等待均有字段，另有速度、POI 和位置更新接口。尚未证实每条路线都进入同一出图分支。 | `OpenWorldSceneAutommation.hpp:27-48` `OpenWorldSceneAutommation.hpp:67-84` `OpenWorldSceneAutommation.hpp:143-167` |

**调度有等待阶段。** `0x92DB94C` 调度，`0x92E5C98` 定位加载，`0x92E64DC` 检查就绪条件及队列。`0x92E68CC` 的同一条进度日志含 PerfQuality、Location、Rotation、POI、FPS 和 MeshMemory KB。其中一条分支会调用 `0x92DDB34`，它的调试日志包含 Pitch、Yaw 和帧号。配置提供 SOC 和 GPU 等待帧字段，实际角度数和帧数还需读取任务资产。`Perf-Heatmap-20261229.md:19` `OpenWorldStreaming.hpp:2755-2766`

**同一个位置可以保留多条视角明细。** 同版调度表中，状态 2 进入定位加载，状态 3 检查就绪，状态 4 按类型分支。`0x92E6E08` 和 `0x92E7468` 两处都能调用 `CollectGameThreadProfileData`。在追加明细的分支中，代码先取最后一条位置记录，再将它内部的明细数量加一，写入新条目。两处调用后均可进入状态 5，此处能看到计数递减。状态号只适用于该版。倒计时初值取 SOCWiatFrameCount，已对调度器和 CollectRenderThreadProfileData 各连续执行四次。计数从 2 降到 −2 时状态始终为 5，采样游标也没有变。`Perf-Heatmap-Methods-20261229.md:3-14` `Perf-Heatmap-Pixel-20261229.md:37-48` `map-heatmap.md:19-26` `Perf-Heatmap-20261229.md:19`

在这条路径上能查到 StreamingTime、MeshMemorySize、BasePassDrawCallNum、BasePassTriNum、GPUTime、GPU_ShadowDepths 等指标的读取代码。单项是否启用、计时器在某台手机上是否有效，仍需对应的表行和实测。预测 GPU 评分与实测 GPU 时间需要分别标注。`Perf-Heatmap-20261229.md:40`

**流送计时何时停止。** 进度分量 PercentageProgresses.Z 超过 99 且流送关卡的可见性一致时，符合条件的点会记下单精度时钟差。之后检查额外停留时间及队列，所以总停留时间可以比 StreamingTime 更长。`Perf-Heatmap-Pixel-20261229.md:30` `Perf-Heatmap-Pixel-20261229.md:57`

<a id="part3"></a>

## 3　世界 XY 投影、同像素取大与 HintColors 画质预算

**普通成本分支会保留同像素更高的读数，再按本档预算着色。** 这样容易发现某个高成本朝向，代价是单个像素无法反映出现频率、楼层和持续时长。专项评分另有处理，不能把这个规则推广到所有指标。`Perf-Heatmap-20261229.md:21-22`

**合成示例，非实测。** 为便于看清行列，下面单独用 8 × 6 演示投影，列号 0 到 7、行号 0 到 5，行向下递增。若 X 范围 0–800、Y 范围 0–600，实际无底图算法会算出 800 × 600。它按短轴求整数倍率，再分别与截断后的跨度相乘。恰好落在任一边界的点均不直接参与写值。`Perf-Heatmap-Pixel-20261229.md:69-71`

| 步骤 | 算法 | 代入点 (350, 250) |
|---|---|---|
| 列 | `px = floor((x − minX) × W / (maxX − minX))` | floor(350 × 8 / 800) = 3 |
| 行 | `py = floor((y − minY) × H / (maxY − minY))` | floor(250 × 6 / 600) = 2 |
| 行优先索引 | `index = py × W + px` | 像素 (3, 2) 的索引为 2 × 8 + 3 = 19 |
| 成本聚合 | 普通指标先对视角按字段取大，再比较同像素的多个位置 | 假设朝向 A 为 210 次绘制，B 为 330，保留 330。灰格表示没有给出样本。 |

**填补空像素。** 在原始非负格外逐圈扩展到 20 像素。每格优先取最近的方环，同环内有多个候选才取最大值。仍然空缺的格透明，读数为 0 的格有效。`Perf-Heatmap-Pixel-20261229.md:76-78`

**预算跟着模式与画质走。** 移动端 MP、SOL、Blasting 有各自的 SceneProfileMetric 表和对应 PC 表。Cracked 取 MP，Dam_Iris 取 SOL。表行包含 MetricName、DesName、bNeedUpload，以及 VeryHigh、High、Medium、Low、VeryLow 五档参考值。`DefaultOpenWorldSettings.ini:290-292` `OpenWorldStreaming.hpp:1157-1167`

普通分支按 `读数 / 参考值` 同可缩放区间比较。假设参考值为 300、缩放为 1，330 ÷ 300 = **1.10**，即超预算 10%，对应红色区间。下表为移动端普通指标的颜色，左闭右开，直接取色，超出上界取末色。HD 有独立色表。专项分支以“上界减当前值”为分母计算颜色系数，转整数后取低 8 位。`Perf-Heatmap-Pixel-20261229.md:82-91` `Perf-Heatmap-20261229.md:22` `DefaultOpenWorldSettings.ini:287-289` `OpenWorldStreaming.hpp:2791-2795`

| 相对参考值 | 锚点 | 成本指标的读法 |
|---|---|---|
| [0, 0.8) | 绿 | 低于约八成预算 |
| [0.8, 1.0) | 黄 | 接近预算 |
| [1.0, 1.2) | 红 | 接近或略超预算 |
| [1.2, 100) | 紫 | 超出约两成或更多 |

`OpenWorldProfilerTipsSettings` 另有 21 个 ProfileKey，属于提示设置。仅靠这个数字无法推算实际图片数量。`DefaultOpenWorldSettings.ini:1-2` `Perf-Heatmap-20261229.md:38`

<a id="part4"></a>

## 4　ProfileImages PNG、DWorldUpload 条件与反馈边界

**能确认代码会在满足条件时进入图片生成和提交流程。** 要验证某一次任务真的送达，还缺同一 ReportTag 的输出文件、运行日志和服务端回执。`Perf-Heatmap-20261229.md:23` `Perf-Heatmap-20261229.md:44-46`

**注意报告的读写方向。** 嵌套读入能处理 DetailInfos 数组，单视角写出只用第一条明细。热力图按字段取最大值，首条视角的数据未必能解释整张图。结束函数中能追到 JSON 路径构造和释放，尚未确认实际写出。`Perf-Heatmap-Pixel-20261229.md:103-106`

**回传字段如何读。** 本入口的 camera 填指标名，worldname 由画质档和区域拼成，version 填时间串。首阶段成功且有待提交对象时，才会继续提交图片描述。初始计数为零且只走这条链，连续失败时元数据最多尝试三次，含首次。`Perf-Heatmap-Methods-20261229.md:61-71`

| 环节 | 已核实的行为 | 仍需补证 |
|---|---|---|
| 任务开关 | `DWorldUpload` 的解析值通过回调 `0x930C304` 写入分析器。`0x92DD4B0–0x92DD4DC` 先查指标 `bNeedUpload`，再查任务标记。`Perf-Heatmap-20261229.md:44` | 本次任务参数及实际表行，其他入口的保存规则 |
| 编码 | `0x92DB1CC` 经 `0x92DCE78` 到 `0x92EA904`。能看到 SaveProfileImage、ProfileImages、ImageWrapper、.png 和 `MapAnalyse_*.json` 文件名。`Perf-Heatmap-20261229.md:61-62` `Perf-Heatmap-20261229.md:23` | PNG 实物、JSON 是否落盘及完整字段 |
| 提交 | DWorldTools 图片描述带 camera、worldname、pic_name，外层含 platform、version、pics。有成功和失败处理。`Perf-Heatmap-20261229.md:46` | 后端展示、机型合并、跨版本对比、成功送达 |

进度日志中的 FPS 由相邻更新时间差取倒数再转成整数。还可见停止 AI 生成、解除帧率上限和关闭移动阴影缓存的命令引用，执行情况待查。因此不能把红点解释成玩家平均 FPS 或帧耗时 P95。JadeHalo、MapGem 和 PhysX 的同名线索也不足以证明上述图片如何展示。`Perf-Heatmap-20261229.md:50-52`

**最小验证办法。** 找同一轮的 PNG、MapAnalyse JSON、一行 Mobile 指标预算和任务记录。固定一个 POI 和两个朝向，核坐标、颜色、开关与回执。若要确认玩家参与，还需要同版正常对局的启动证据。`Perf-Heatmap-20261229.md:65`


<a id="part5"></a>

## 5　S1Game 落地方案一　复用 HotPoint、FrameStats 和编辑器跳转

**先把已有的定点调度和逐帧读数接到同一个采样任务里。** 工程已有 `StartRecordHotPointStatsData`、`LogStats`、`RecordFrameStats`，也能把编辑器视口移到给定位置。首版应交付可复核的本地热点列表，重点补齐实际相机、采样阶段、有效性判据与样本编号。本节以后标为“建议”的内容属于设计，尚未改动工程。`S1GameCheatExtension.h:1018-1037` `S1GameCheatExtension.h:1056-1065` `ScenePerfDataPanel.cpp:386-408`

### 现有入口可以复用到哪一步

| 能力 | 可复用的实现 | 接入时的处理 |
|---|---|---|
| 区域布点 | Num1 读取高度格、区域边界、间距、旋转次数和等待参数。`S1GameCheatExtension.cpp:9554-9583` `S1GameCheatExtension.cpp:9589-9612` | 多区域循环内会清空点列，还有固定坐标排除区与高度偏移。新任务先展开整张点表，再按地图与层去重，手工点保留原 ID。 |
| 高度表 | 高度生成端写到 `Saved/PixelPartition/PointData.csv`，Num1 从 `Content/PixelPartition/PointData.csv` 读。`S1GameplayHeightMapActor_2.cpp:149-150` `S1GameplayHeightMapActor_2.cpp:163-186` `S1GameCheatExtension.cpp:9556-9565` | 当前工作树没找到该 Content 文件。先查候选包如何分发，并校验地图、表版本与行数。首轮直接用已核坐标，避免依赖这一步。 |
| 指定点与路线 | Num2 收显式 XYZ 列表，定时切点。Gauntlet 可读三列 `PointDataSenceRun.csv` 移动和旋转调试相机。NeoRing 路线已有 MoveToLocation 和到达检查。`S1GameCheatExtension.cpp:9642-9663` `GauntletAICheatManager.cpp:1669-1721` `RunScene_NeoRing1.txt:9-16` | 角色传送测到达，调试相机查视野，连续移动测实际路线，分别标记模式。路线和镜头不混算。 |
| 空间日志 | `LogStats` 组装小地图坐标、世界 XYZ、视角、数值、物理内存与时间。取到 PlayerViewLoc，但输出位置使用 Pawn，角度转整数。`S1GameCheatExtension.cpp:9461-9475` `S1GameCheatExtension.cpp:10396-10424` | 新增相机 XYZ、旋转浮点值、FOV 和帧号。位置精度足够后，才能从热点准确复现镜头。 |
| 逐帧采样 | `StartRecordFrameStats` 初始化并开启 Stat，逐帧添加数值，停止时导出 `Profiling/FrameStats/FrameStats_*.csv`。现有标题以指标为主。`S1GameCheatExtension.cpp:8818-8847` `S1GameCheatExtension.cpp:9104-9154` `S1GameCheatExtension.cpp:9261-9270` `S1GameCheatExtension.cpp:8868-8874` `S1GameCheatExtension.cpp:9275-9300` | 复用指标读取，在同帧附上样本键。每个窗口结束就保存，减少低内存重启造成的丢数。 |
| 复现场景 | `ScenePerfDataPanel` 已有跳转按钮，可写视口位置和旋转，按阈值显示 BasePass、DepthPass 面数和 Draw Call。`ScenePerfDataPanel.cpp:133-142` `ScenePerfDataPanel.cpp:399-408` `ScenePerfDataPanel.cpp:463-497` | 先输出可复制的 `(X,Y,Z)(Pitch,Yaw,Roll)` 纯数字文本。后续再加导入、地图校验、FOV 和资源关联。 |

**采集入口有构建和环境限制。** 已核主入口受 `!UE_BUILD_SHIPPING && STATS` 保护，会向服务端发 `t.MaxFPS 30`，这不能证明客户端帧限生效。新任务应保存并核对两端状态，结束后恢复原值。现成 `export_heatmap.py` 按 timer 名和调用深度排布，本次在上述源码和 QA 脚本范围内未找到把热点日志完整转成世界 XY、画质预算图和跨版本回跳的消费端。团队另有外部平台的可能性仍在。`S1GameCheatExtension.cpp:9479-9486` `export_heatmap.py:3-15`

### 先修会把结果归错点的行为

1. **点位与朝向分开计数。** 区域模式按 Tick 计数，调用 LogStats 后才查剩余点列。取出最后一个点后队列已空，下一次记录随即走结束分支，多视角任务的尾点可能只留下首个视角。完成条件应同时检查当前点所有朝向和剩余点数。旋转次数须大于 0，按绝对目标角切换，逐次核对真实相机。`S1GameCheatExtension.cpp:9626-9636` `S1GameCheatExtension.cpp:10270-10290` `S1GameCheatExtension.cpp:10312-10325` `S1GameCheatExtension.cpp:10335-10369`
2. **重跑不沿用上次状态。** Num2 在首次传送前就输出一次 LogStats，定时回调随后先采再递增索引。建议把第一条标为准备阶段，每轮重置计数器，成功写完最后一个窗口再结束。当前区域路径会调用 Exit，改由外层任务决定是否退出。`S1GameCheatExtension.cpp:9671-9697` `S1GameCheatExtension.cpp:10001-10020` `S1GameCheatExtension.cpp:10025-10040` `S1GameCheatExtension.cpp:10314-10324`
3. **空间日志与逐帧读数只采一遍。** 同一 Tick 可依次调用两套记录器。帧采集依赖 `StatUnitDataInsertPos` 与 `NeededStatUnitDataIDList`，LogStats 会重新初始化并在末尾清空。原样并开有后续行缺列风险。建议提取只读采样函数，由同一个窗口写明细和汇总，旧日志只消费快照。`S1GameCheatExtension.cpp:375-382` `S1GameCheatExtension.cpp:9339-9344` `S1GameCheatExtension.cpp:9261-9270` `S1GameCheatExtension.cpp:9472-9475`
4. **隔离诊断开销。** LogStats 超内存阈值会执行 `memreport -full` 并修改计数器。重型采集移至窗口后单独复跑，记录触发原因和恢复点。若继续边测边抓，必须标出受影响的时间段。`S1GameCheatExtension.cpp:9452-9459`

<a id="part6"></a>

## 6　NeoRing 200 点复核与 World Partition 异常分流

**先分清“没到位”和“到位后慢”。** 2026-12-24 启动的历史批次跨到 12 月 25 日。原报告识别流程缩小了 80 个三位或四位整数的 Frame 读数，32 个曾落在 33.3 ms 以内。这里沿用既有截图复核结果，重新逐点关联目标坐标、截图日志行与重投记录，没有重跑手机。`S1Game-Mobile-Priorities.md:34` `S1Game-Mobile-NeoRing-Audit.csv:1-201` `_run.log:4581-4589`

**图的读法。** 以原始下发的目标世界 XY 画点，右方为 +X，上方为 +Y，单位 cm。坐标与本地点表的 200 个点逐一相符。图没有套小地图底图，也不填充未采区域。长读数特指复核后的屏显 Frame ≥ 100 ms。83 点有复核值，117 点的屏显数字未复核。下表中的“未标记”只表示没有对应标记。`heatmap_points.json:1-26` `S1Game-Mobile-NeoRing-Audit.csv:1-201` `_run.log:3-4589`

| 图例 | 点数 | 如何处理 |
|---|---:|---|
| 红色，长读数和 WP 告警同时出现 | 71 | 优先核对加载、碰撞、到达时刻和可用内存 |
| 黄色，长读数且未标记 WP 告警 | 9 | 查游戏线程、GC、IO 和调度时间线，保留其他原因 |
| 蓝色，仅标记 WP 告警 | 12 | 保留未就绪证据，补采稳定窗口 |
| 灰色，两项均未标记 | 108 | 不能据此判定达标 |
| 白边，抬高 Z 后重投 | 25 | 与上述分类重叠，其中 17 个有长读数。按尝试编号分开保存 |

有 66 个长读数的截图下一行记录了脚本低内存强停，62 个还带 WP 告警。这些是事件共现，不能据此判定内存泄漏、系统杀进程或者 WP 导致长帧。截图读数也无法代替稳定窗口的帧时间分布。`S1Game-Mobile-Priorities.md:44` `UnrealClient.cpp:359-364`

### 第一轮用哪些点验证

| 点位 | 这次核到的事实 | 推荐的复测动作 |
|---|---|---|
| #12 | 屏显 20.69 ms，819 Draw、BasePass 530。`S1Game-Mobile-Priorities.md:38` | 做绘制负载对照，确认 Draws 和分 Pass 计数拆开存。 |
| #72 | 目标 Z 为 1853 cm，静止回执 19733.6 cm，相差 178.806 m。旧表 21.87 ms，复核 218.73 ms，伴 WP 告警。`_run.log:4581-4589` `S1Game-Mobile-NeoRing-Audit.csv:73` | 验证静止不能替代落地。传送过程留作压力样本，缺碰撞或高度异常时不得进入地面稳态图。 |
| #92 | 旧表 39.69 ms，复核 3969.70 ms，Game 显示 3858.22 ms，未见相同 WP 红字。`S1Game-Mobile-Priorities.md:40` `_run.log:1084-1085` | 同点做连续进入、传送、重进三次独立复现，采集时间线确定阻塞区段。 |
| #98 | 审计表记第一次 Pawn Z 为 −4517.4 cm，之后抬高重投，截图前一次回执为 3859.0 cm。`S1Game-Mobile-NeoRing-Audit.csv:99` `_run.log:1235-1238` | 截图必须归到最后一次尝试。仅有重投后的 Z，不能还原最终相机 XYZ。 |
| #165 | 屏显 19.42 ms，红字是纹理流送池超预算。`S1Game-Mobile-Priorities.md:42` | 将纹理池告警与 WP 状态分栏，避免混在一起计数。 |

同一批 200 点的明细在第 11 节。保存目标位置是为了重现采集计划，保存实际 Pawn 和相机位姿才能定位看到的内容。


<a id="part7"></a>

## 7　S1Game 落地方案二　按视角采集原始帧并生成可回跳的预算图

**建议把一个采样单元定义为“同一任务、同一模式、同一点、同一次尝试、同一视角、同一阶段”。** 这样传送后第一帧、相机旋转时的流送和稳定画面的帧耗时都有归属。下面的字段、文件名、阈值和时长是首轮设计参数，尚未在项目实现或实机标定。

### 采集状态与数据归属

1. **生成任务。** 首轮用第 6 节的五个坐标，保持默认材质与现有加载距离。冻结包版本、地图版本、点集、画质、实际生效的渲染路径、渲染分辨率、帧限、FOV、温度与电量状态。冷启动、重进、连续移动、定点传送各自有独立模式。`S1Game-Mobile-Priorities.md:46-48`
2. **从请求定位开始计时。** 分别记录命令时刻、Pawn 到位、目标流送源就绪、地面碰撞通过和相机稳定时刻。按第 9 节同时核对流送源、目标格命中和激活查询，记录全局状态供诊断。流送源缺失或目标格无法确认时单列原因。定点超时单列到达失败及已等待时长，每次重投增加 Attempt。`WorldPartitionSubsystem.h:103-114`
3. **按视角预热。** 第一轮取 Yaw 0°、90°、180°、270°，固定 Pitch 和 FOV。建议先检查实际位姿连续 10 帧稳定，随后预热 30 帧。首轮地面点可试用 XY 偏差 ≤ 100 cm、相机角误差 ≤ 2°、等待上限 45 s，结合碰撞与地面高度标定 Z。高台、多层建筑需指定层和着陆面。计时覆盖等待全程，禁止仅因性能慢就剔除样本。
4. **采稳定窗口。** 每个视角固定试采 5 s，以 120 个不同来源帧作为分位数可靠性提示。5 s 只有 100 帧相当于 20 FPS，即使帧源完整也会低于这个数。此时照常报帧数、慢帧、P95 与超时比例，标注样本量偏低。用来源帧号连续性判断采集缺失，避免把真正的低帧率过滤掉。中途失去到位条件时拆段。连续移动另用带时间戳的路径窗口，不应用静止判据。
5. **完成一个视角就保存。** 先写临时分片，成功关闭并校验字段后提交索引。截图、Trace 和 MeshDraw 报告在独立诊断轮采集，带回同一个样本键。重启仅重试未完成的键。首轮 5 点 × 4 朝向 = 20 个计划窗口，完整批次 200 × 4 = 800 个。5 s 稳态的理论下限是 4000 s，约 67 分钟，未计传送、预热和重试。建议分批复测固定对照点，监控温升和降频。

### 客户端和工具各改在哪里

建议先把任务状态留在 `CheatExtension` 的非 Shipping 测试路径。`S1GameCheatExtension.cpp` 的主入口解析参数并构造点位列表，现有 Tick 只驱动一个采样任务。任务单独持有点位游标、视角游标、尝试次数和当前窗口，调用不改全局采集状态的读数函数。采集未开启时保持旧行为。先用显式点集验证，后续接入区域生成器。`S1GameCheatExtension.cpp:9479-9526` `S1GameCheatExtension.cpp:375-382`

离线工具建议新增在 `Tools/UEQAAgents` 下，负责检查列名与单位、验证计划覆盖、按模式及楼层分组、出图、生成同视角差异表。编辑器改动集中在 `ScenePerfDataDisplayer`，先读视角清单，再复用既有视口定位。导入时校验当前地图、位置与旋转分量数量、数值是否有限、活动视口是否可用。默认只定位，避免把编辑器采样混进真机基线。`ScenePerfDataPanel.cpp:386-408`

### 文件与采样口径

建议以 `Saved/Profiling/SceneHeatmap/<RunId>/` 为本地输出根目录。数据由测试构建生成，离线工具只读成功写完的分片。以下是最小字段契约。

| 建议文件 | 写入内容 | 消费方 |
|---|---|---|
| `run.json` | RunId、SchemaVersion、CL、包标识、地图和点表版本、模式、设备与画质、实际管线、分辨率、帧限、材质和加载距离、预算版本、地图中心及半范围 | 离线脚本先检查两轮条件是否一致，差异项单列 |
| `views.csv` | RunId、Mode、PointId、Layer、Attempt、ViewId、目标 XYZ、实际 Pawn XYZ、Camera XYZ、Pitch、Yaw、Roll、FOV、阶段起止、流送源状态、目标格命中数、激活查询结果、落地与相机状态、失败原因、截图路径 | 点表对账、失败分布、回跳及复跑 |
| `frames.csv` | 视角完整键、Phase、单调时钟、采样帧号、Unit 游标、来源帧号或未知标记、FrameMs、GameMs、RenderMs、RHIMs、Draws、Prims、GPUms、有效位、内存字节与采样时刻 | 逐帧窗口和采样完整率。低频内存记录按时间关联，不复制成独立帧样本 |
| `budgets.csv` | 地图、设备档、画质、管线、分辨率、帧限、指标名、统计量、单位、上限、版本 | 同类预算归一化，没预算或预算非正时只显示绝对值 |
| `cells.csv`、`index.html`、`diff.csv` | 格索引、指标、分位数、预算比、有效与预期视角数、最差样本键、相机、证据链接、基线差值 | 研发和美术从热格找到依据，QA 复跑同一镜头 |

**Frame、GPU 和屏显值需要分开。** `InsertStatUnitData` 能取得 RawFrameTime、RawGameThreadTime、RawRenderThreadTime、RawRHITTime、RawGPUFrameTime、Draws、Prims 和 UsedPhysical。引擎以帧间隔换算 RawFrameTime，FrameTime 另做 0.9 / 0.1 平滑。GPU 来自 RHI 上一帧计数。先用改变负载的对照测试确认 GPU 计时响应和帧延迟，未校准时只作诊断。没有来源帧标识的字段保留未知状态，不宣称同帧因果。`S1GameCheatExtension.cpp:10509-10538` `UnrealClient.cpp:343-374` `UnrealClient.cpp:389-394`

**别把已有聚合值再当原始帧。** 普通 Stat 组能取到 IncAve、IncMax，内存还存在字节与换算值两种口径。每个指标要登记来源、单位、统计方式和是否允许做分位数。若帧时间来源没有刷新，整段标“计时源未验证”，不能靠数值相同判定重复帧。`S1GameCheatExtension.cpp:9387-9428` `S1GameCheatExtension.cpp:9452-9455` `S1GameCheatExtension.cpp:10535-10537`

### 如何把一个稳定窗口变成可点击的热格

**坐标。** 先保留地面点的实际 Pawn 坐标用于分格，另存相机位置用于复现。小地图沿用现有中心与半范围公式，`u = 0.5 − (X − Cx) / (2 × Ex)`，`v = 0.5 + (Y − Cy) / (2 × Ey)`。左下原点换到屏幕左上时用 `px = floor(u × W)`、`py = floor((1 − v) × H)`。中心在 (0, 0)、半范围各 100、点 (50, 50)、画布 8 × 8 时，u = 0.25、v = 0.75，落在 (2, 2)。世界 +X 在这个变换里向左，历史复核图用的笛卡尔坐标另有标注。上线前用三个不共线地标核方向、旋转和比例。半范围非正或超界时记异常，恰在最大边界时钳到最后一格。`S1GameCheatExtension.cpp:10408-10414` `S1GameCheatExtension.h:1035-1037`

**聚合。** 建议先用 50 m 地面方格，固定地图原点并分层。负坐标按 floor 分格，未采格透明。每视角对有效原始帧升序排序，以 `ceil(0.95 × N)` 的一基排名取 P95。例如 150 帧取第 143 帧。同时报 P50、最大值和超预算帧占比，防止少量尖刺被 P95 隐藏。同格按指标分别选最差有效视角，保留其完整键和其他视角。不要把不同指标各自的峰值拼成一帧。

**着色。** 假设目标为 30 FPS，单帧预算 1000 / 30 ≈ 33.33 ms。假设一个视角 P95 为 40 ms，预算比为 1.20。首版建议按小于 0.8、[0.8, 1.0)、[1.0, 1.2)、大于等于 1.2 分为绿、黄、红、紫，例子为紫色。显示绝对值和超预算比例，帧限启用时同时看超时分布。Draws、Prims 另行标定，只在有正预算时上色。未就绪点单列，缺朝向的格子显示覆盖率并禁止判绿。

**从图回到问题。** 选中热格后先展开实际相机、样本编号、等待分解、原始帧和截图。首版复制数字位姿到 `ScenePerfDataPanel`，检查地图、FOV 与画质。编辑器只辅助定位，最终收益回同档手机和相同路线确认。绘制量异常再单独触发工程现有的 `r.MeshDrawCommands.DumpStats` 路径，核对可见资产与 Pass。`ScenePerfDataPanel.cpp:393-408` `S1GameCheatExtension.cpp:10236-10243`

<a id="part8"></a>

## 8　三角洲已核路径和 S1Game 设计取舍

**两边都按空间定位，S1Game 首期多保留一层“视角窗口”，以便复测。** 增加的成本是原始帧存储、试跑时长和状态校验。只需要筛静态高绘制量区域时，可以先采少量视角，覆盖率必须随图显示。

| 问题 | 三角洲同版静态证据 | S1Game 建议 |
|---|---|---|
| 热点代表什么 | 普通成本在同像素取较大值，按画质参考值着色。`Perf-Heatmap-20261229.md:21-22` | 稳态帧时间先算各视角 P95，再按格保留最差视角。尖刺与等待另列 |
| 如何确认有效 | 确认有就绪等待和逐角逻辑，具体采集资产未取得。`Perf-Heatmap-20261229.md:14` `Perf-Heatmap-20261229.md:19` | 同一条尝试同时记录目标与实际位姿、等待、失败原因和有效窗口 |
| 反馈到哪 | 代码有条件生成 PNG 并提交图片信息，后台形态待证。`Perf-Heatmap-20261229.md:44-46` | 首版输出离线图、逐格差异、视角明细、截图与编辑器回跳。稳定后再接已有 QA 产物管理 |

<a id="part9"></a>

## 9　实施顺序、验收清单与版本回归

**可以启动 S1Game 测试包的五点试采和离线出图开发。** 现有入口能接收坐标，项目已有流送查询、Stat 读取和编辑器定位。三角洲后台如何接收图片不影响首版。历史 200 点验证了目标坐标、日志和截图能相互查找。要把热格用于版本判断，还缺同一候选包的连续帧、实际落点、相机复现和重复测量。以下为实施与验收建议，未在真机执行。

### 先用一个固定镜头验证计时

**先跑 #12，确认测试包能用。** 在开启 `STATS` 的非 Shipping Android 包上，核对入口可调用、客户端实际帧限和分片能写出并读回。先用显式坐标，保持默认材质与加载距离。由一个任务管理读数，避免两套记录器互相重置。`S1GameCheatExtension.cpp:9479-9486` `S1GameCheatExtension.cpp:10500-10516`

**把引擎帧和 Unit 更新分开检查。** 建议由 CheatExtension 的 Tick 驱动任务，在采集期间注册 `OnEndFrame`，结束或切换世界时解除。每次在相同阶段记录 `GFrameCounter`、单调时间、`CurrentIndex` 和 `RawFrameTime`。主循环先更新计时、执行 Tick，在帧末广播之后递增帧号。`RenderStatUnit` 调用 `DrawStat` 才有这条读数更新路径。非 Shipping 的历史游标从 199 回到 0 属于正常更新，它只能提示历史槽是否推进。引擎帧号也不能代替 GPU 来源帧号。`LaunchEngineLoop.cpp:6063-6064` `LaunchEngineLoop.cpp:6213` `LaunchEngineLoop.cpp:6510-6513` `UnrealEngine.cpp:19998-20004` `UnrealClient.h:307-318` `UnrealClient.cpp:431-450`

**试验与失败处理。** 同一镜头关闭和开启 Unit 各录 15 秒，回读开关状态，再做一次已知负载变化的对照。已有代码会请求 `stat unit -nodisplay`。用时间戳和同轮 Trace 对齐帧间隔，核实刷新频率、缺口和跨视角偏移。固定帧率设置可能改写逻辑时间，需连同固定步长和实际帧限一起记录。若游标停滞、数据为空或帧归属不明，保留原始记录并标明原因，暂停用这段数据计算稳态 P95。真实慢帧照常保留。GPU 校准可单独进行。`S1GameCheatExtension.cpp:8959-8966` `UnrealClient.cpp:343-364` `UnrealEngine.cpp:2977-2995`

### 再确认采到的是目标场景

**传送请求和到达分开记。** `SetPerfTestLocAndRot` 在客户端会转发命令，权限端调用 `TeleportTo` 时没有检查返回值，随后还会设置旋转。每次尝试独立记录目标、实际 Pawn、所在楼层、地面碰撞、相机位置、朝向和 FOV。用 #72 验证错层不能进入稳态图，用 #98 验证重投后只关联本次尝试。`S1GameCheatExtension.cpp:2757-2778` `S1GameCheatExtension.cpp:10416-10424`

**流送完成有两种容易误判的情况。** 传入的提供者取不到流送源时，子系统直接返回 `true`。玩家控制器关闭流送源时可走到这条分支。显式查询也可能没有命中任何格子，此时遍历没有执行，结果保留初值 `true`。这两种情况是源码显示的风险，历史日志不能证明它们曾经发生。`WorldPartitionSubsystem.cpp:836-847` `PlayerController.cpp:3844-3852` `WorldPartitionStreamingPolicy.cpp:1194-1205` `WorldPartitionStreamingPolicy.cpp:1238-1248`

**NeoRing 建议这样验收。** 参考项目已有的目标位置、网格与半径查询，在同一个 World Partition 的局部坐标系下使用相同查询条件。先清空结果数组，检查 `GetIntersectingCells` 是否成功且命中目标格，再检查 `IsStreamingCompleted(Activated, …, false)`。计数只在到位检查阶段采集。分别记录源缺失、查询失败、零命中、等待激活、错层与相机未稳，非 WP 地图另记“不适用”。同时满足目标场景、地面和相机条件才开始预热。首轮不额外增加预加载源或改变加载范围。`GUVCoreLibrary.cpp:266-275` `StandaloneTeleportPreloader.cpp:262-276` `WorldPartitionSubsystem.cpp:874-892` `WorldPartition.h:515-517` `WorldPartitionStreamingPolicy.cpp:254-270` `WorldPartitionStreamingPolicy.cpp:290-296`

### 从五点试采到版本回归

首轮选 #12、#72、#92、#98、#165，每点四个朝向。按任务、模式、点位、楼层和朝向对账 20 个计划窗口，重投保留不同的 Attempt。20 个结果中可以包含明确的失败。若全都失败，或没有可复算、可复现的有效镜头，采集仍未通过。先从一个成功样本手工回跳，核对地图、FOV 和同机复测画面，再扩展到全图。`ScenePerfDataPanel.cpp:386-408`

| 阶段 | 执行位置与交付物 | 通过条件 |
|---|---|---|
| P0 · 五点试采 | 客户端在 CheatExtension 的热点入口旁增加独立的测试采集状态，沿用 Stat 读取。QA 在 NeoRing 配置 5 点 × 4 朝向，附加多区域、单点、尾点与中断重跑用例 | 20 个计划键全部有结果，成功、超时、失败可对账。首条预采不入表，最后一个点的 4 个朝向都尝试过。重投与切换朝向不串帧。至少一个成功窗口可从原始帧重算 P95。原始长读数保留精度，缺字段不补零 |
| P1 · 本地出图 | QA 工具放在 `Tools/UEQAAgents` 下独立读取分片，先出稳态 P95、流送就绪时长、失败点、Draws 和 Prims。渲染与场景组复查高成本镜头 | 三个地标方向一致。逐个复核试点有效格，至少一个镜头能按相机位姿回跳，原始帧重算的 P95 与图一致。扩大样本后再抽查 5 个热格。无数据不填色。固定包开启和关闭采集各复测，记录测量开销 |
| P2 · 200 点与路线 | 扩到 800 个视角。按设备档、画质和实际管线分别建立基线，在相同地点补连续移动与重进路线 | 同一组条件至少独立跑 3 轮，报告成功率与重跑波动。失败点和缺失覆盖单列，路线结果与传送结果分开。按相同视角对齐版本，注明最差朝向是否切换 |
| P3 · 反馈回归 | 工具组给 ScenePerfDataPanel 增加带地图和字段校验的导入，QA 归档同一任务的图、差异表和证据。按问题类型分派 | 任何回归可追至包、设备、地点、镜头、原始窗口与复测结果。没有匹配基线时标为不可比。只有复测能重现且超过波动范围的项才建议纳入自动拦截 |

**建议的回归规则。** 先按条件和相同视角配对，取每轮 P95 的中位数。例子中基线 30 ms、新版 34 ms，增加 4 ms、约 13.3%。可先试用“增幅超过 10% 且绝对增量超过 2 ms 且超过同包波动”做复查提醒。阈值需要用同包重复运行校准。若基线为零、同条件缺样本或只完成部分朝向，禁止用百分比作通过结论。最差视角切换时保留前后两个视角分别复测。

**验收时再检查四件事。**

- [ ] 明确客户端和服务端帧限，材质与加载距离保持一致。相机、采样模式、设备温度和包标识随结果一起保存。
- [ ] 覆盖两个区域、同 XY 不同楼层、空点表、零旋转次数、流送超时、重投、采集中断和恢复。负坐标、地图边界与无预算均有可重复的结果。
- [ ] 在 #72 检查落点，在 #92 核线程时间线，在 #98 看重投编号。用 #12 复核绘制量，用 #165 检查告警分类。出现真实慢帧时不能因为慢而丢弃。
- [ ] 定位完成后用相同候选包在手机复测，保存原始数据、退出被测应用并验证进程已结束。本次文档工作没有启动游戏。

<a id="part10"></a>

## 10　证据基线与本地参考

**三角洲部分来自同版配置、反射头和原生静态分析，S1Game 部分来自 DevTest 工作树与旧批次记录。** 原生定位写静态虚拟地址，引用行号指向取证记录。S1Game 行号以 2026-12-29 本地文件为准。

- 国服 Android `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。首轮已对照 23 个直接调用点和回调重定位。追问复查了调度表和 10 个直接调用点，复查范围与首轮有重叠。`Perf-Heatmap-20261229.md:56` [原生路径取证记录](file:///F:/dfm-workspace/reports/Perf-Heatmap-20261229.md) · [知识卡](file:///F:/dfm-workspace/knowledge/performance/map-heatmap.md) · [指标配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini) · [导出头](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp)
- 本地引擎 Build.version 为 5.5.4，Changelist 1374017，分支 ++GR+DevTest。历史截图标注 LocalCL 1373072，不把工作树等同于历史测试包。`Build.version:2-9` `S1Game-Mobile-Priorities.md:34` [采集实现](file:///D:/GR_DevTest/S1Game/Plugins/GameFeatures/CheatExtension/Source/CheatExtension/Private/S1GameCheatExtension.cpp) · [高度表](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Actor/S1GameplayHeightMapActor_2.cpp) · [编辑器面板](file:///D:/GR_DevTest/S1Game/Plugins/Editor/ScenePerfDataDisplayer/Source/ScenePerfDataDisplayer/Private/ScenePerfDataPanel.cpp) · [WP 查询](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Public/WorldPartition/WorldPartitionSubsystem.h) · [路线](file:///D:/GR_DevTest/Tools/UEQAAgents/script/RunScene_NeoRing1.txt)
- [历史点位复核表](file:///D:/GR_DevTest/docs/S1Game-Mobile-NeoRing-Audit.csv) · [采集日志](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/_run.log) · [历史评估文档](file:///D:/GR_DevTest/docs/S1Game-Mobile-Priorities.md) · [#72 原图](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp072.png) · [#92 原图](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp092.png) · [#98 原图](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp098.png)。正文、图和点位明细可离线查阅，源文件及截图链接需要本机对应路径。

<a id="part11"></a>

## 11　NeoRing 点位明细与日志回查

**这份清单能定位原图和最后一次高度回执，不能从历史截图还原缺失的相机与逐帧数据。** 依照截图日志行回查本次下发的目标 XYZ，单位 cm。Pawn Z 取同点截图前的最后一次回执，抬高重投时覆盖首次静止的 Z。Frame 为已复核的屏显毫秒值，空缺写“未复核”。WP、重投与下一行低内存强停均为标记。明细只用于复查，不计算整批帧分位数。`S1Game-Mobile-NeoRing-Audit.csv:1-201` `_run.log:3-4589`

| 原图 | 目标 XYZ | Pawn Z | Frame ms | WP | 重投 | 强停 | 截图日志行 |
|---|---|---:|---:|---|---|---|---|
| [#1](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp001.png) | -65263, -65000, 3336 | 3219.0 | 未复核 | — | — | — | `_run.log:12` |
| [#2](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp002.png) | -75263, -60000, 2729 | 2611.3 | 未复核 | — | — | — | `_run.log:22` |
| [#3](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp003.png) | -80263, -40000, 2704 | 2586.6 | 未复核 | — | — | — | `_run.log:32` |
| [#4](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp004.png) | -90263, -35000, 2130 | 2019.1 | 未复核 | — | — | — | `_run.log:42` |
| [#5](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp005.png) | -85263, -35000, 2130 | 2019.1 | 未复核 | — | — | — | `_run.log:52` |
| [#6](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp006.png) | -75263, -35000, 2547 | 2429.8 | 未复核 | — | — | — | `_run.log:62` |
| [#7](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp007.png) | -65263, -35000, 13101 | 12983.3 | 未复核 | — | — | — | `_run.log:72` |
| [#8](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp008.png) | -70263, -25000, 1327 | 1210.3 | 未复核 | — | — | — | `_run.log:82` |
| [#9](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp009.png) | -60263, -20000, 884 | 774.3 | 未复核 | — | — | — | `_run.log:92` |
| [#10](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp010.png) | -55263, -25000, 1311 | 1193.9 | 未复核 | — | — | — | `_run.log:102` |
| [#11](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp011.png) | -60263, -45000, 2227 | 2109.5 | 未复核 | — | — | — | `_run.log:112` |
| [#12](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp012.png) | -70263, -50000, 3419 | 3301.6 | 20.69 | — | — | — | `_run.log:122` |
| [#13](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp013.png) | -55263, -50000, 2484 | 2366.9 | 未复核 | — | — | — | `_run.log:132` |
| [#14](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp014.png) | -50263, -50000, 2833 | 2715.5 | 未复核 | — | — | — | `_run.log:142` |
| [#15](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp015.png) | -45263, -50000, 2995 | 2877.8 | 未复核 | — | — | — | `_run.log:152` |
| [#16](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp016.png) | -40263, -45000, 2306 | 2188.9 | 未复核 | — | — | — | `_run.log:162` |
| [#17](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp017.png) | -50263, -20000, 1141 | 1031.3 | 未复核 | — | — | — | `_run.log:172` |
| [#18](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp018.png) | -45263, -20000, 1926 | 1810.0 | 未复核 | — | — | — | `_run.log:182` |
| [#19](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp019.png) | -40263, -20000, 12087 | 11969.5 | 未复核 | — | — | — | `_run.log:192` |
| [#20](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp020.png) | -35263, -30000, 2690 | 2573.7 | 未复核 | — | — | — | `_run.log:202` |
| [#21](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp021.png) | -30263, -30000, 3002 | 2891.2 | 未复核 | — | — | — | `_run.log:212` |
| [#22](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp022.png) | -20263, -25000, 3503 | 3385.9 | 未复核 | — | — | — | `_run.log:222` |
| [#23](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp023.png) | -15263, -20000, 3339 | 3222.0 | 未复核 | — | — | — | `_run.log:232` |
| [#24](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp024.png) | -15263, -45000, 3400 | 3283.0 | 未复核 | — | — | — | `_run.log:242` |
| [#25](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp025.png) | -25263, -40000, 3461 | 3344.5 | 未复核 | — | — | — | `_run.log:252` |
| [#26](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp026.png) | -30263, -55000, 1902 | 1784.5 | 未复核 | — | — | — | `_run.log:262` |
| [#27](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp027.png) | -20263, -50000, 2442 | 2324.3 | 未复核 | — | — | — | `_run.log:272` |
| [#28](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp028.png) | -15263, -75000, 3769 | 3652.3 | 未复核 | — | — | — | `_run.log:282` |
| [#29](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp029.png) | -20263, -75000, 2874 | 2756.4 | 未复核 | — | — | — | `_run.log:292` |
| [#30](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp030.png) | -25263, -70000, 3059 | 2942.0 | 未复核 | — | — | — | `_run.log:302` |
| [#31](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp031.png) | -35263, -60000, 2734 | 2617.7 | 未复核 | — | — | — | `_run.log:312` |
| [#32](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp032.png) | -30263, -80000, 3692 | 3582.4 | 未复核 | — | — | — | `_run.log:322` |
| [#33](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp033.png) | -263, -80000, 3047 | 2930.1 | 未复核 | — | — | — | `_run.log:332` |
| [#34](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp034.png) | -5263, -80000, 3047 | 2930.1 | 未复核 | — | — | — | `_run.log:342` |
| [#35](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp035.png) | -10263, -80000, 3053 | 2935.2 | 未复核 | — | — | — | `_run.log:352` |
| [#36](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp036.png) | 4737, -75000, 3017 | 2900.1 | 未复核 | — | — | — | `_run.log:362` |
| [#37](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp037.png) | 14737, -75000, 3486 | 3369.1 | 未复核 | — | — | — | `_run.log:372` |
| [#38](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp038.png) | 9737, -70000, 3388 | 3271.5 | 未复核 | — | — | — | `_run.log:382` |
| [#39](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp039.png) | 19737, -70000, 3477 | 3360.2 | 未复核 | — | — | — | `_run.log:392` |
| [#40](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp040.png) | 24737, -85000, 5050 | 4932.2 | 未复核 | — | — | — | `_run.log:402` |
| [#41](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp041.png) | 54737, -65000, 4062 | 3945.0 | 未复核 | — | — | — | `_run.log:412` |
| [#42](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp042.png) | 44737, -75000, 5070 | 4952.3 | 未复核 | — | — | — | `_run.log:422` |
| [#43](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp043.png) | 39737, -70000, 3719 | 3602.2 | 未复核 | — | — | — | `_run.log:432` |
| [#44](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp044.png) | 29737, -70000, 4239 | 4123.3 | 未复核 | — | — | — | `_run.log:442` |
| [#45](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp045.png) | 34737, -65000, 3588 | 3470.7 | 未复核 | — | — | — | `_run.log:452` |
| [#46](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp046.png) | 29737, -45000, 4167 | 4050.5 | 未复核 | — | — | — | `_run.log:462` |
| [#47](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp047.png) | 39737, -45000, 4489 | 4379.3 | 未复核 | — | — | — | `_run.log:472` |
| [#48](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp048.png) | 44737, -45000, 4129 | 4011.8 | 未复核 | — | — | — | `_run.log:482` |
| [#49](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp049.png) | 49737, -50000, 4008 | 3890.5 | 未复核 | — | — | — | `_run.log:492` |
| [#50](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp050.png) | 64737, -55000, 4410 | 4292.1 | 未复核 | — | — | — | `_run.log:502` |
| [#51](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp051.png) | 59737, -45000, 4610 | 4492.1 | 未复核 | — | — | — | `_run.log:512` |
| [#52](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp052.png) | 54737, -40000, 4414 | 4296.3 | 未复核 | — | — | — | `_run.log:522` |
| [#53](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp053.png) | 64737, -30000, 4513 | 4397.2 | 未复核 | — | — | — | `_run.log:532` |
| [#54](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp054.png) | 49737, -20000, 2901 | 3016.2 | 未复核 | — | — | — | `_run.log:542` |
| [#55](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp055.png) | 39737, -20000, 3499 | 3382.4 | 未复核 | — | — | — | `_run.log:552` |
| [#56](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp056.png) | 34737, -30000, 3576 | 3458.5 | 未复核 | — | — | — | `_run.log:562` |
| [#57](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp057.png) | 29737, -20000, 4694 | 4577.6 | 未复核 | — | — | — | `_run.log:572` |
| [#58](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp058.png) | 24737, -25000, 3414 | 3296.4 | 未复核 | — | — | — | `_run.log:582` |
| [#59](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp059.png) | 19737, -40000, 4582 | 4466.9 | 未复核 | — | — | — | `_run.log:592` |
| [#60](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp060.png) | 24737, -50000, 4289 | 4171.5 | 未复核 | — | — | — | `_run.log:602` |
| [#61](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp061.png) | 9737, -45000, 2874 | 2757.2 | 未复核 | — | — | — | `_run.log:612` |
| [#62](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp062.png) | 14737, -45000, 4333 | 4215.5 | 未复核 | — | — | — | `_run.log:622` |
| [#63](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp063.png) | 4737, -50000, 2639 | 2526.7 | 未复核 | — | — | — | `_run.log:632` |
| [#64](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp064.png) | -263, -55000, 3032 | 2915.2 | 未复核 | — | — | — | `_run.log:642` |
| [#65](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp065.png) | -5263, -55000, 2090 | 1972.4 | 未复核 | — | — | — | `_run.log:652` |
| [#66](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp066.png) | -10263, -55000, 2073 | 1956.0 | 未复核 | — | — | — | `_run.log:662` |
| [#67](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp067.png) | -10263, -30000, 3561 | 3443.8 | 未复核 | — | — | — | `_run.log:672` |
| [#68](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp068.png) | -5263, -30000, 3478 | 3360.8 | 未复核 | — | — | — | `_run.log:682` |
| [#69](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp069.png) | -263, -25000, 3731 | 3614.0 | 未复核 | — | — | — | `_run.log:692` |
| [#70](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp070.png) | 4737, -25000, 3428 | 3310.9 | 未复核 | — | — | — | `_run.log:702` |
| [#71](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp071.png) | 4737, 0, 1823 | 1706.0 | 未复核 | — | — | — | `_run.log:712` |
| [#72](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp072.png) | -263, 0, 1853 | 19733.6 | 218.73 | 是 | — | 是 | `_run.log:4589` |
| [#73](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp073.png) | -5263, -5000, 1786 | 19684.0 | 318.60 | 是 | — | — | `_run.log:778` |
| [#74](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp074.png) | -10263, 5000, 1902 | 22186.2 | 未复核 | 是 | — | — | `_run.log:819` |
| [#75](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp075.png) | -5263, 20000, 11578 | 12051.5 | 1989.12 | — | — | — | `_run.log:837` |
| [#76](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp076.png) | 14737, 10000, 1855 | 608.5 | 429.85 | 是 | — | 是 | `_run.log:4555` |
| [#77](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp077.png) | 9737, 10000, 1797 | 25433.4 | 223.80 | 是 | — | — | `_run.log:903` |
| [#78](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp078.png) | 19737, 15000, 2039 | 1821.6 | 1852.43 | 是 | — | — | `_run.log:913` |
| [#79](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp079.png) | 24737, 0, 10849 | 2456.6 | 未复核 | — | — | — | `_run.log:923` |
| [#80](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp080.png) | 9737, -15000, 12149 | 12031.6 | 未复核 | — | — | — | `_run.log:933` |
| [#81](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp081.png) | 14737, -15000, 3834 | 3717.8 | 未复核 | — | — | — | `_run.log:943` |
| [#82](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp082.png) | 19737, -15000, 3440 | 3322.4 | 未复核 | — | — | — | `_run.log:953` |
| [#83](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp083.png) | 34737, -5000, 3594 | 3476.5 | 未复核 | — | — | — | `_run.log:963` |
| [#84](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp084.png) | 44737, -15000, 3474 | 3356.7 | 未复核 | — | — | — | `_run.log:973` |
| [#85](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp085.png) | 54737, -15000, 3924 | 3807.3 | 未复核 | — | — | — | `_run.log:983` |
| [#86](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp086.png) | 59737, -15000, 3452 | 3336.5 | 未复核 | — | — | — | `_run.log:993` |
| [#87](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp087.png) | 49737, 5000, 11620 | 10680.3 | 129.32 | 是 | — | 是 | `_run.log:4521` |
| [#88](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp088.png) | 64737, 5000, 3348 | 6601.7 | 366.96 | 是 | — | — | `_run.log:1036` |
| [#89](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp089.png) | 59737, 15000, 2090 | 5508.9 | 425.16 | 是 | — | — | `_run.log:1046` |
| [#90](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp090.png) | 54737, 15000, 2322 | 2205.3 | 未复核 | — | — | — | `_run.log:1065` |
| [#91](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp091.png) | 44737, 10000, 10896 | 10779.1 | 3605.43 | — | — | — | `_run.log:1075` |
| [#92](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp092.png) | 39737, 10000, 2198 | 2080.7 | 3969.70 | — | — | — | `_run.log:1085` |
| [#93](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp093.png) | 29737, 10000, 1418 | -630.8 | 306.86 | 是 | — | — | `_run.log:1130` |
| [#94](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp094.png) | 34737, 20000, 2199 | 1300.8 | 未复核 | — | — | — | `_run.log:1140` |
| [#95](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp095.png) | 29737, 40000, 1765 | 17000.6 | 315.93 | 是 | — | 是 | `_run.log:4487` |
| [#96](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp096.png) | 39737, 40000, 2048 | 18848.5 | 未复核 | 是 | — | — | `_run.log:1183` |
| [#97](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp097.png) | 44737, 35000, 2838 | 22818.8 | 未复核 | 是 | — | 是 | `_run.log:3711` |
| [#98](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp098.png) | 49737, 30000, 2459 | 3859.0 | 248.08 | 是 | 是 | — | `_run.log:1238` |
| [#99](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp099.png) | 64737, 35000, 4268 | 30000.0 | 未复核 | — | 是 | — | `_run.log:1250` |
| [#100](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp100.png) | 54737, 45000, 1683 | 1565.6 | 2153.56 | — | — | — | `_run.log:1260` |
| [#101](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp101.png) | 59737, 50000, 4466 | 25780.1 | 512.90 | 是 | — | 是 | `_run.log:1305` |
| [#102](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp102.png) | 49737, 55000, 2779 | 21327.8 | 194.92 | 是 | — | 是 | `_run.log:1339` |
| [#103](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp103.png) | 34737, 45000, 1389 | 14291.4 | 290.35 | 是 | — | 是 | `_run.log:1373` |
| [#104](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp104.png) | 24737, 55000, 412 | 11757.4 | 336.94 | 是 | — | 是 | `_run.log:1407` |
| [#105](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp105.png) | 9737, 45000, 386 | 13052.0 | 288.25 | 是 | — | 是 | `_run.log:1441` |
| [#106](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp106.png) | 14737, 45000, 290 | 1690.0 | 485.73 | 是 | 是 | 是 | `_run.log:1477` |
| [#107](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp107.png) | 19737, 45000, 9935 | -109.7 | 360.74 | 是 | — | 是 | `_run.log:1511` |
| [#108](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp108.png) | 24737, 25000, 1901 | 10588.3 | 152.01 | 是 | — | 是 | `_run.log:1545` |
| [#109](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp109.png) | 4737, 30000, 1280 | 12773.5 | 134.98 | 是 | — | 是 | `_run.log:1579` |
| [#110](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp110.png) | -263, 25000, 11542 | 15942.0 | 未复核 | — | 是 | 是 | `_run.log:1616` |
| [#111](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp111.png) | -10263, 30000, 857 | 740.6 | 未复核 | 是 | — | 是 | `_run.log:1650` |
| [#112](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp112.png) | -263, 55000, 409 | 19740.8 | 362.63 | 是 | — | 是 | `_run.log:1684` |
| [#113](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp113.png) | -5263, 55000, 356 | 18142.8 | 228.13 | 是 | — | 是 | `_run.log:1718` |
| [#114](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp114.png) | -10263, 55000, 336 | 11305.7 | 579.39 | — | — | 是 | `_run.log:1752` |
| [#115](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp115.png) | -15263, 60000, 1582 | 2982.0 | 299.26 | 是 | 是 | 是 | `_run.log:1788` |
| [#116](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp116.png) | -20263, 60000, 1667 | 14508.3 | 486.72 | 是 | — | 是 | `_run.log:1822` |
| [#117](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp117.png) | -30263, 50000, 643 | 14248.1 | 504.73 | 是 | — | 是 | `_run.log:1856` |
| [#118](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp118.png) | -35263, 55000, 843 | 23164.7 | 755.99 | 是 | — | 是 | `_run.log:1890` |
| [#119](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp119.png) | -40263, 35000, 1727 | 20576.3 | 362.33 | 是 | — | 是 | `_run.log:1924` |
| [#120](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp120.png) | -45263, 40000, 646 | 2046.0 | 484.85 | 是 | 是 | 是 | `_run.log:1960` |
| [#121](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp121.png) | -50263, 40000, 661 | 2061.0 | 未复核 | — | 是 | — | `_run.log:1996` |
| [#122](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp122.png) | -35263, 25000, 2634 | 2516.2 | 未复核 | — | — | 是 | `_run.log:2006` |
| [#123](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp123.png) | -30263, 25000, 1994 | 7260.8 | 674.54 | — | — | 是 | `_run.log:2040` |
| [#124](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp124.png) | -25263, 40000, 1539 | 28400.0 | 456.29 | 是 | — | 是 | `_run.log:2074` |
| [#125](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp125.png) | -20263, 35000, 12166 | 27888.6 | 未复核 | — | 是 | 是 | `_run.log:2111` |
| [#126](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp126.png) | -15263, 30000, 2263 | 13968.8 | 184.28 | 是 | — | 是 | `_run.log:2145` |
| [#127](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp127.png) | -25263, 15000, 2845 | -886.3 | 363.65 | 是 | — | 是 | `_run.log:2179` |
| [#128](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp128.png) | -20263, 5000, 1965 | 25619.3 | 191.63 | 是 | — | 是 | `_run.log:2213` |
| [#129](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp129.png) | -15263, 5000, 1950 | 22051.2 | 未复核 | 是 | — | 是 | `_run.log:2247` |
| [#130](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp130.png) | -25263, -10000, 3219 | 19395.5 | 未复核 | 是 | — | 是 | `_run.log:2281` |
| [#131](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp131.png) | -30263, 0, 2609 | 20412.7 | 141.61 | 是 | — | 是 | `_run.log:2315` |
| [#132](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp132.png) | -35263, 0, 1985 | 3709.3 | 未复核 | — | 是 | 是 | `_run.log:2351` |
| [#133](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp133.png) | -50263, 10000, 1898 | 3298.0 | 906.41 | 是 | 是 | 是 | `_run.log:2387` |
| [#134](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp134.png) | -45263, 10000, 10690 | 12090.0 | 未复核 | — | 是 | 是 | `_run.log:2423` |
| [#135](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp135.png) | -40263, 10000, 1899 | 1206.1 | 393.49 | 是 | — | 是 | `_run.log:2457` |
| [#136](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp136.png) | -70263, 10000, 840 | 25677.6 | 583.36 | 是 | — | 是 | `_run.log:2491` |
| [#137](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp137.png) | -60263, 10000, 1052 | 2452.0 | 391.19 | 是 | 是 | 是 | `_run.log:2527` |
| [#138](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp138.png) | -55263, 5000, 1044 | 22405.5 | 97.73 | 是 | — | 是 | `_run.log:2561` |
| [#139](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp139.png) | -65263, -10000, 959 | -144.8 | 未复核 | 是 | — | 是 | `_run.log:2595` |
| [#140](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp140.png) | -75263, -10000, 1294 | 10743.4 | 789.22 | 是 | — | 是 | `_run.log:2629` |
| [#141](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp141.png) | -80263, -10000, 1119 | 23350.2 | 1007.36 | 是 | — | 是 | `_run.log:2663` |
| [#142](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp142.png) | -90263, -10000, 1147 | 645.2 | 未复核 | 是 | — | 是 | `_run.log:2697` |
| [#143](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp143.png) | -85263, -5000, 1056 | 19977.8 | 645.99 | 是 | — | 是 | `_run.log:2731` |
| [#144](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp144.png) | -75263, 20000, 379 | 2262.8 | 240.53 | 是 | — | 是 | `_run.log:2765` |
| [#145](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp145.png) | -80263, 20000, 413 | -9905.4 | 408.34 | 是 | — | 是 | `_run.log:2799` |
| [#146](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp146.png) | -85263, 20000, 941 | 823.6 | 未复核 | — | — | 是 | `_run.log:2833` |
| [#147](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp147.png) | -90263, 15000, 976 | 319.1 | 439.50 | 是 | — | 是 | `_run.log:2867` |
| [#148](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp148.png) | -65263, 30000, 498 | 375.7 | 546.02 | 是 | — | 是 | `_run.log:2901` |
| [#149](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp149.png) | -55263, 30000, 1342 | 21189.1 | 475.84 | 是 | — | 是 | `_run.log:2935` |
| [#150](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp150.png) | -60263, 35000, 656 | 539.1 | 202.52 | 是 | — | 是 | `_run.log:2969` |
| [#151](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp151.png) | -70263, 40000, 1330 | 6482.1 | 861.36 | 是 | — | — | `_run.log:3003` |
| [#152](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp152.png) | -55263, 60000, 1871 | 1755.3 | 未复核 | — | — | — | `_run.log:3013` |
| [#153](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp153.png) | -60263, 60000, 1955 | 1838.7 | 未复核 | — | — | — | `_run.log:3023` |
| [#154](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp154.png) | -65263, 55000, 2930 | 2454.5 | 未复核 | — | — | — | `_run.log:3033` |
| [#155](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp155.png) | -75263, 45000, 829 | 713.4 | 未复核 | — | — | — | `_run.log:3043` |
| [#156](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp156.png) | -85263, 50000, 1459 | 1065.2 | 未复核 | — | — | — | `_run.log:3053` |
| [#157](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp157.png) | -90263, 45000, 831 | 713.5 | 未复核 | — | — | — | `_run.log:3063` |
| [#158](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp158.png) | -50263, 65000, 731 | 614.8 | 未复核 | — | — | — | `_run.log:3073` |
| [#159](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp159.png) | -45263, 70000, 1494 | 1377.1 | 未复核 | — | — | — | `_run.log:3083` |
| [#160](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp160.png) | -40263, 70000, 13212 | 13094.8 | 未复核 | — | — | — | `_run.log:3093` |
| [#161](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp161.png) | -25263, 75000, 2341 | 2223.6 | 未复核 | — | — | 是 | `_run.log:3103` |
| [#162](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp162.png) | -30263, 75000, 1624 | 19234.2 | 508.69 | 是 | — | 是 | `_run.log:3137` |
| [#163](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp163.png) | -20263, 85000, 1140 | 2540.0 | 437.67 | 是 | 是 | 是 | `_run.log:3173` |
| [#164](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp164.png) | -15263, 85000, 1842 | 19036.3 | 454.06 | 是 | — | 是 | `_run.log:3230` |
| [#165](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp165.png) | 24737, 90000, 917 | 800.1 | 19.42 | — | — | 是 | `_run.log:3264` |
| [#166](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp166.png) | -5263, 85000, 826 | 426.0 | 未复核 | — | — | 是 | `_run.log:3298` |
| [#167](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp167.png) | -263, 85000, 838 | 3414.1 | 480.18 | — | — | — | `_run.log:3332` |
| [#168](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp168.png) | 4737, 90000, 907 | 717.2 | 未复核 | — | — | — | `_run.log:3342` |
| [#169](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp169.png) | -10263, 80000, 1587 | 1470.5 | 未复核 | — | — | — | `_run.log:3352` |
| [#170](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp170.png) | 4737, 65000, 385 | 267.6 | 未复核 | — | — | 是 | `_run.log:3362` |
| [#171](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp171.png) | 9737, 75000, 681 | 2525.1 | 519.41 | — | — | 是 | `_run.log:3396` |
| [#172](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp172.png) | 14737, 80000, 9024 | 10424.0 | 900.03 | 是 | 是 | 是 | `_run.log:3432` |
| [#173](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp173.png) | 19737, 70000, 4093 | 24779.5 | 328.67 | 是 | — | 是 | `_run.log:3466` |
| [#174](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp174.png) | 29737, 65000, 917 | 18710.9 | 未复核 | 是 | — | 是 | `_run.log:3500` |
| [#175](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp175.png) | 39737, 65000, 10849 | 22024.4 | 261.76 | 是 | — | 是 | `_run.log:3534` |
| [#176](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp176.png) | 44737, 75000, 946 | 13835.2 | 713.93 | — | — | 是 | `_run.log:3568` |
| [#177](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp177.png) | 34737, 80000, 860 | 744.4 | 未复核 | — | — | 是 | `_run.log:3602` |
| [#178](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp178.png) | 29737, 90000, 4882 | 4765.1 | 未复核 | — | — | 是 | `_run.log:3636` |
| [#179](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp179.png) | 54737, 70000, 3643 | 5043.0 | 274.29 | 是 | 是 | — | `_run.log:3672` |
| [#180](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp180.png) | 89737, 45000, 2250 | 3650.0 | 未复核 | 是 | 是 | — | `_run.log:3747` |
| [#181](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp181.png) | 79737, 55000, 4510 | 2625.1 | 未复核 | — | — | 是 | `_run.log:3757` |
| [#182](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp182.png) | 74737, 55000, 2794 | 20145.3 | 708.59 | 是 | — | 是 | `_run.log:3791` |
| [#183](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp183.png) | 69737, 25000, 2112 | 8774.2 | 107.36 | 是 | — | 是 | `_run.log:4453` |
| [#184](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp184.png) | 74737, 25000, 2104 | 20287.6 | 429.70 | 是 | — | 是 | `_run.log:3860` |
| [#185](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp185.png) | 79737, 30000, 2103 | 18925.2 | 170.68 | 是 | — | 是 | `_run.log:3894` |
| [#186](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp186.png) | 84737, 30000, 2387 | 11644.5 | 368.49 | 是 | — | 是 | `_run.log:3928` |
| [#187](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp187.png) | 89737, 15000, 3443 | 4763.9 | 519.06 | 是 | — | 是 | `_run.log:3962` |
| [#188](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp188.png) | 94737, 20000, 3443 | 4843.0 | 923.87 | 是 | 是 | 是 | `_run.log:3998` |
| [#189](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp189.png) | 79737, 5000, 3691 | 4539.6 | 383.19 | 是 | — | 是 | `_run.log:4032` |
| [#190](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp190.png) | 84737, 5000, 3575 | 15012.6 | 583.16 | 是 | — | 是 | `_run.log:4066` |
| [#191](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp191.png) | 69737, 0, 3268 | 16936.5 | 314.75 | 是 | — | 是 | `_run.log:4100` |
| [#192](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp192.png) | 74737, -5000, 3937 | 5337.0 | 357.67 | 是 | 是 | 是 | `_run.log:4136` |
| [#193](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp193.png) | 94737, -10000, 3481 | 6481.0 | 546.02 | 是 | 是 | 是 | `_run.log:4172` |
| [#194](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp194.png) | 89737, -25000, 4975 | 7975.0 | 217.19 | 是 | 是 | 是 | `_run.log:4208` |
| [#195](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp195.png) | 79737, -25000, 3648 | 6648.0 | 763.45 | 是 | 是 | 是 | `_run.log:4244` |
| [#196](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp196.png) | 74737, -30000, 4951 | 7951.0 | 373.36 | 是 | 是 | 是 | `_run.log:4280` |
| [#197](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp197.png) | 69737, -30000, 4411 | 5811.0 | 331.33 | 是 | 是 | 是 | `_run.log:4316` |
| [#198](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp198.png) | 69737, -55000, 4410 | 7410.0 | 296.53 | 是 | 是 | 是 | `_run.log:4352` |
| [#199](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp199.png) | 74737, -55000, 4775 | 7775.0 | 未复核 | 是 | 是 | — | `_run.log:4388` |
| [#200](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp200.png) | 89737, -55000, 5469 | 5351.6 | 未复核 | — | — | — | `_run.log:4398` |
