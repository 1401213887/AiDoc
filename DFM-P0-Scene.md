# 场景资产组织与剔除｜从 NeoRing 的两块墙看 DFM 的合批边界

[四项总览](DFM-P0.md)

**先做两个小实验。** 一是在 NeoRing `02_1A` 把两段相隔较远的墙保留在同一个 WP Cell 里，比较一个图元与两个图元的提交量。二是在 Android Low 保持 SDOC 的条件下，验证 PVS 能否在它之前减少候选。前者检验合批粒度，后者检验剔除路径。两项分开跑，保持全图加载距离不变。

| 工程决策 | 最直接的依据 | 对 S1Game 的影响 |
|---|---|---|
| 资产按共同可见性分组，分开决定流送、图元和绘制的粒度 | 同一 LI 的两段墙在 PC 导出已同格，移动替代件的局部 XY 包围矩形却有约 85% 未被两源框覆盖 | 同一 Cell 仍可有多个可独立剔除的图元。先检查转角、上下楼、门洞 |
| 批次预算同时核对光照资源和剔除条件 | DFM 历史帧按同几何、管线和部分贴图算出 116 个可能合并的额外绘制。仅补上反射捕获图像，余 64 个 | 优先查反射边界、Uniform Buffer、LOD 和间接绘制条件，避免放宽正确性检查 |
| 先核实 PVS 消费，再决定烘焙投入 | NeoRing 移动生成清单仍列出 369 个 PVS 包路径。Android 父档关闭预计算可见性，低档还存在调度分支差异 | 分别量生成、驻留、候选、剔除、提交，零候选不能解释为无遮挡 |

**证据范围。** DFM 静态材料限定 [Android 1.201.37119.49](file:///F:/dfm-workspace/workspace.json#L3)，[渲染镜像](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so) Build ID 为 `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。[15 份 Vulkan 历史帧](file:///F:/dfm-workspace/reports/Frame-Inventory-20261228.tsv#L1)版本未知。S1Game 使用工作区 [UE 5.5.4，Build.version 1374017](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L2) 的当前代码，NeoRing 数据取 2026-12-21 的生成日志。下文把实现、配置、历史绘制和待测假设分开，未开展新真机或编辑器实测。

## 1　DFM 如何组织一件建筑外墙

以属于 `BigMeshGroup` 的静态外墙为例，按离线配置和接口追踪可能的去向。本地材料缺少能把源 Actor、构建结果 GUID、运行时 Level ID 和帧内事件一一对应的记录。后面的烬区绘制只验证提交阶段可以发生什么。

### 构建时保留哪些独立选择

[GeneBatch 输入](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L2422)包含 LOD、屏幕大小、剔除距离、可否聚类和逐实例 LOD 数据。[分析设置](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1259)把父 HLOD、聚类 ISM 与合并实例分列，[按 StreamingLayer 覆盖](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1293)的项目还包括最低 LOD、绘制距离、图集组和材质参数聚类级别。[结果行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L411)可以记录原组件、代理、ISM、合并网格、Section 组和遮挡网格。[实例属性](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1506)把 `bUseAsOccluder` 与 `bNotAsSocOccluder` 分列。对制作流程的启发是，在合并渲染几何之前单独审查遮挡物。带窗墙体即使材质完全相同，也要保留实际开口。

[默认生成设置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L321)把大件、近景大件、中件、小件、地标、装饰、房间分层。默认 GeneBatch 写 `bBuildPVS=True`，[Gibraltar](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L381) 写 False 并列出 LLQ。另一个 [Grid 设置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L318)里 `bUseVisibilityData` 和 `bUseTwoPhaseClustering` 都为 False。生成可见性数据、按可见性重分包、运行时使用是三项独立判断。

| 核查对象 | 包内配置或对象 | 可以借鉴的取舍 |
|---|---|---|
| 远景代理 | [默认 GridProxy](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L319)列大件、近景大件、中件，LayerNum 3，AtlasSize 2048。[IceLand](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L343)只列前两类，LayerNum 1，AtlasSize 1024。[NavalBattle](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L447)列大件和中件 | 优先按地图长视线决定远景内容。层数和图集尺寸是构建输入，不能折算成实际纹理驻留 |
| 大件和近景 | [HQ](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L121)与 [LQ](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L141) 大件的 LOD0Layer 同指 `Batch_HQ_BigMeshGroup_H1`，[LLQ](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L145) 指独立 H1。两种 [H1](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L137) 定义均写 bClient=False。Close 另有直接指向 HLOD_Close 的映射 | 共享中间层的名字不能证明客户端重复加载。要对账实际代理包和切换时的父子可见性 |
| 小件和装饰 | [小件与五类装饰](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L125)的 LoadDistances 都写 6400，优先级分别 3000 和 500。装饰在 [LevelPVSIngoreLayers 原拼写名单](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L154)，HQ 小件与 Room 在 [Enabled 名单](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L167) | 仅靠尺寸和半径无法复制这种分类。门锁、掩体标识与纯装饰应分开验收 |
| 房间和可见性数据 | [Room](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L134)用普通 Layer，PVS 数据用 LayerAsset，装饰用 LayerDistance。[Iris_Entry 对象表](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/Objects.txt#L116155)同时出现这三类对象。[RoomVolume](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L3162)有包名、后缀与批次前缀 | 房间可以独立表达。对象表不能证明触发门、门户裁剪或某房间实际卸载 |

**地图差异可以只落在代理距离上。** [距离层 SDK](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L3031)把 Zoom、LOD、预载分列。默认 HQ 大件的 LoadDistances 各项为 12800，ZoomDistances 为 38400，LOD0/1 为 25600/102400。[Mogadishu](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L400)保留前两组，LOD1 前三项为 51200、末项为 38400。[Brakkesh_Long3](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L493)的 HQ 行则改 LOD0 为 19200，保留 LOD1 为 102400。这里沿用配置原值，不给数组位置套机型，也不当作实测切换距离。NeoRing 长廊开镜时应先查代理轮廓与细件的显示策略。

### 流送、图元和实例各管哪一步

1. **子关卡请求。** [Level 对象](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L2951)有 LevelHashId 与 PhysLevelHashId。[原生刷新路径](file:///D:/GR_DevTest/docs/DFM-Six-06-Visibility.md#L11)按前者查询，可分别覆盖加载和显示目标，也能撤销覆盖，登记时还可能使用物理 ID。清单命中数、实际移出世界的包数、释放字节数要分开记。
2. **视图候选。** 在镜像 `0x10B83DFC–0x10B83E20`，常规 PVS 位图非空时可转到位检查，否则仍可进入 SOC 对象判断。[候选位写回](file:///F:/dfm-workspace/reports/Mobile-Visibility-20261226.md#L23)与 SOC 使用同一视图的候选集。OpenWorld 查询、常规 PVS、Level PVS 有[不同开关](file:///F:/dfm-workspace/reports/Mobile-Visibility-20261226.md#L9)。不能从 Level PVS 推出整套每帧都开。
3. **实例距离。** [组件结束距离](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L28491)参与 GPUDriven 的 CPU 记录计算，但镜像 `0x1ACB7954–0x1ACB7970` 在[网格 CullingDistance](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L41569)为正时可改用网格距离乘另一系数。[公式与覆盖分支](file:///F:/dfm-workspace/reports/Visibility-Followup-20261228.md#L22)说明只改实例端点可能无效。[历史 65 次 Dispatch](file:///F:/dfm-workspace/reports/Visibility-Followup-20261228.md#L69)未精确命中本包四个 GPUDriven CS。这只能限定样本，无法判定全游戏采用率。

## 2　同样的贴图为何仍要分批

[烬区 J3H 的 5 笔绘制](file:///F:/dfm-workspace/reports/Shader-Events-20261228.tsv#L742)复用管线 36206、同一索引区间、同一组逐顶点流，每实例 120 个索引。[原记录](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/J3H.json#L1)的实例流与动态偏移不同。PS 的三张材质图像均为 30289、30282、30340，LightMapTexture 均为 30036。下表按连续的反射资源分组。

| 事件 | 各笔实例 | 反射捕获 image | 该组提交面数 |
|---|---:|---:|---:|
| [560](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L5983)、[564](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L5995) | 2、4 | 28042 | 240 |
| [568](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L6007) | 23 | 28040 | 920 |
| [572](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L6019)、[576](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L6031) | 3、17 | 28044 | 800 |

合计 49 实例、1,960 面。该 PS 在 [binding 7 声明 samplerCube](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/a3bf1c6e0f790550e44770c5a9e9555a2047dd0f3b3e58dd5e1369e9602131c0.glsl#L19)，[有条件采样](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/a3bf1c6e0f790550e44770c5a9e9555a2047dd0f3b3e58dd5e1369e9602131c0.glsl#L444)。保持当前单图绑定方案时，若要保留三种反射贴图选择，就不能直接把 5 笔并成 1 笔。即使同图，560 与 564 的 VS 常量动态偏移也不同。尚未证明每个像素都采样，也无法据此还原引擎当时拆批的唯一原因或具体资产身份。

### 全样本复算

[图集槽表](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L1)按 `(code,eid)` 去重，交 [事件表](file:///F:/dfm-workspace/reports/Shader-Events-20261228.tsv#L1) 的 `role=base`，共 1,204 笔，按索引数除三乘实例数计 1,301,124 面。按同帧、同渲染通道起点和子通道、同管线、同 IB 及索引范围、同 vertexOffset 和所有被使用的 VERTEX 流地址分组，先放开 INSTANCE 流。组内有 n 笔就记 n−1 个额外绘制。以下条件逐行累加。

| 需要相同的条件 | 至少两笔的组数 | 组内绘制 | Σ(n−1) |
|---|---:|---:|---:|
| 上述几何与管线 | 82 | 198 | 116 |
| 再加 PS 材质图、LightMapTexture、PRTRadianceTexture | 82 | 198 | 116 |
| 再加 MobileReflectionCapture_Texture | 54 | 118 | 64 |
| 再加其余 PS 采样图像 | 54 | 118 | 64 |
| 再加完整描述符集记录及动态偏移 | 0 | 0 | 0 |

[复算逻辑](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/02-scene/check_draws.py#L16)只比较有静态采样且图像非空的资源名和 image。**反射图像把候选差额削去 52/116，约 45%。** 受影响的 41 组共 108 笔。攀升 P2H、P2L 各减少 22 个候选，烬区 J3H 减少 8 个。P3H、P3L 各自的 17 个差额完全没变。同一机位的高低档相关，不能推广为全图比例。[部分事件号按提交顺序推算](file:///F:/dfm-workspace/reports/Frame-Samples-20261228.md#L68)。只取具有独立事件锚点的 [J3H](file:///F:/dfm-workspace/reports/Frame-Anchors-20261228.tsv#L13) 和 [P2H](file:///F:/dfm-workspace/reports/Frame-Anchors-20261228.tsv#L18) 两个受影响高档样本，330 笔中同一统计仍从 47 降至 17。不同偏移可含相同数据，同地址也不能证明实例连续。这个统计用来找误合批，不能承诺能省 64 次绘制，也不能推出可优化空间为零。

**在 S1Game 怎么查。** [MobileBasePass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L974)只在 ReflectionParameter 绑定时选组件缓存的反射 UB、天空或默认 UB。[命令相等判断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Public/MeshPassProcessor.h#L1498)还查 ShaderBindings，[UB 比较](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshPassProcessor.cpp#L1332)按资源指针。先对照实际渲染排列与资源，在反射边界两侧检查金属、湿地和室内明暗。若当前排列未绑定该参数，转查 Lightmap、材质参数和 LOD。强行统一探针会改变外观。

## 3　NeoRing 的墙从资产到 Cell

### 先确认移动端带了什么

[平台过滤](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L827)先检查运行时相关 Actor 的 Grid，再核平台标签。[None 默认映射首格、未知格放行](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeSpatialHash.cpp#L2178)。[LI 继承](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L1034)还要看父容器是否覆盖子对象以及子对象有没有显式 Grid。最终 [GenerateStreaming](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeSpatialHash.cpp#L1848) 会再跳过不支持平台的整格。要同时记录标签、解析后的 Grid、Container ID 和最终 Cell。仅凭资产路径判断去留会漏掉复用和继承。

以下为[移动 Cook](file:///D:/GR_DevTest/S1Game/Saved/Logs/cook_verify_mobile.log#L59640)和[同日 Windows 预览导出](file:///D:/GR_DevTest/.planning/2026-12-21-visualgrid-platform-grid/progress.md#L50)的离线对读。[逐格复算](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/02-scene/check_grid.py#L11)核对 `Content of Cell` 下的 Package 行数和 Actor Count，包路径集合另行去重。两份日志的 World Bounds、层数和生成模式不同，不能把差值全归因于平台开关。

| 观察点 | 生成记录 | 应优先排查 |
|---|---|---|
| VisualGrid | [Windows L0](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L700569)有 267 格、38,720 个 Actor 条目。移动端记有整格跳过，生成清单没有该 Grid | 它属于平台裁剪。已排除的装饰不再计入运行时剔除收益，检查保留代理、投影与碰撞 |
| MainGrid | [移动 L0](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L154282)有 346 格、60,760 条，中位 79，按升序第 329 格取 P95 为 599。[X1_Y7](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L337720)最高 2,036 条。[Windows L0](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L216761)有 60,977 条 | X1_Y7 优先采样。条目包含 LI 展开，无法直接推成 Draw、当前驻留或卡顿 |
| PVS | [PVSGrid](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L632210) 305、[PVSLarge](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L635290) 64。与 Windows [小格](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L696771)、[大格](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L699859)各自的包路径集合完全相等 | 查运行时是否注册、解压、消费。WP Cell Size 4000 和 30000 不等于剔除查询的 Clipmap 单元 |
| HLOD | 两侧显式列出内容的 [HLOD 网格](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L635968)合计各 919 个不同包路径，[集合相等](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/02-scene/check_grid.py#L48) | 路径相同不能证明代理内部引用、Cook 后字节或运行时可见性相同。逐项排查 PC 装饰是否在远景重现 |

### 例一　两墙同格，合并后中间留空

[历史求解器](file:///D:/GR_DevTest/.planning/2026-12-18-mobile-multiplatform-ai-interface/bounds_solution_v2.json#L479)为 `LI_Building_NR_02_1A` 的移动 `Wall_04` 找到 PC `Wall_04 + Wall_05` 候选。再对齐日志中的包路径、容器 ID 和变换。三条指向同一 LI 实例，偏航 15°，缩放为 1。下表为生成时局部 RuntimeBounds，四舍五入到 uu。

| 对象 | 局部 X | 局部 Y | 所在 MainGrid | HLODRelevant |
|---|---:|---:|---|---|
| [PC Wall_04](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L95260) | −8336 至 −7628 | −2236 至 −16 | [L1_X0_Y−2](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L649122) | true |
| [PC Wall_05](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L95911) | −5600 至 −3633 | −6383 至 −4929 | [同一格](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L649185) | true |
| [移动 Wall_04](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L74984) | −8336 至 −3635 | −6383 至 −16 | [L0_X0_Y−4](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L556042) | false |

- **流送。** PC 的[同一格含 42 条](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L649076)，移动[目标格含 953 条](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L552300)。这是两种生成结果的背景差异。不能把 911 条差值记到一面墙上。尤其在 [Single HLOD 聚类](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L1828)启用时，首个 Actor 的有效 HLOD 层、Grid、空间加载、ContentBundle 和 DataLayers 参与合组。[空间哈希](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/RuntimeSpatialHash/RuntimeSpatialHashGridHelper.cpp#L259)再按 ActorSet 的范围或位置落格。单独拆图元未必能拆 Cell。
- **视图。** 两个源矩形在 X、Y 各相隔约 20、27 米。六个包围面与移动框最大差约 2 uu。[按两源框外接矩形计算](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/02-scene/check_grid.py#L78)，`1 − 两源矩形并集面积 / 外接矩形面积` 约为 85%，按[该实例变换](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L556046)旋转后分别重取轴对齐框仍约 79%。这是包围盒容易产生假阳性的线索，既非画面空白率，也非多画面数。缺源三角形对应与实际遮挡结果，不能认定移动资产制作错误。
- **远景。** 源件与替代件的 HLODRelevant 不同，还需回查构建输入。实时 [Cell 显示和隐藏](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/HLOD/HLODRuntimeSubsystem.cpp#L393)会切换已加载的 HLOD。先查代理到底由哪些源件生成，再录同一门洞在切换前后是否重复、消失或出现 PC 独有装饰。ActorDesc 的 HLODRelevant 与[代理按 Owner 设置的 HLOD 标志](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/StaticMeshRender.cpp#L4203)语义不同。

### 例二　室内件跨格后，流送范围可能改变

从 [164 条候选](file:///D:/GR_DevTest/.planning/2026-12-18-mobile-multiplatform-ai-interface/counterpart_map.json#L1)出发，要求多个不同 PC 包全部能在同容器、同变换下找齐，且各源 RuntimeBounds 外包框与移动框六面误差均不超过 5 uu。该阈值用于本次筛查。[复算](file:///D:/GR_DevTest/.planning/2026-12-29-dfm-p0-s1/02-scene/check_grid.py#L65)留下 **13 个移动包的 52 次摆放**。33 次两侧同格，3 次 PC 同格但移动换格，16 次 PC 跨两格。16 次里有 12 次来自 `16_1A_Indoor_01` 和 `17_1A_Indoor_Decal_01` 各 6 次复用。放宽到 15 uu 后为 24 包、86 次摆放，说明样本受筛法影响。

例如 `01_1A_Indoor_Decal_01` 的 PC 候选分别在 [L1_X3_Y−3](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L648876) 和 [L0_X7_Y−5](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-DumpStreamingGeneration_NeoRing-00011d0c-2026-12-21T13.21.44.019Z.log#L428180)，移动件在 [L1_X3_Y−3](file:///D:/GR_DevTest/S1Game/Saved/Logs/WorldPartition/StreamingGeneration-Cook_NeoRing-0000e4b0-2026-12-21T13.13.20.956Z.log#L584671)。要查一进楼就带进多少其他房间的内容，优先选这类样本。另有 21/52 次摆放的 PC 候选全为 HLODRelevant，移动件为 false。包围盒求解可能遗漏完全被包住的源件，后续还有[标签撤销记录](file:///D:/GR_DevTest/.planning/2026-12-28-revert-batch-windows-tags/progress.md#L5)。这些数字只用于挑选回归点，不能当作当前缺失数量。

## 4　加载之后，哪些图元真的能被剔掉

### Android Low 先看调用顺序

[Android 父档](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1702)写 HZB 与查询为 1，[预计算可见性为 0、MaxQueryCell 为 3](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1712)。[Android_Low](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1808)继承后写实例遮挡、查询与 HZB 为 0，`r.Mobile.AllowSoftwareOcclusion=3`。[Android_Mid](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1858) 和 [High](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1891)直接继承 Android。运行时要按实际选中的设备档、父链、启动参数与后续写入复核。不能拿 Low 替代所有移动端。

| 检查顺序 | 当前源码中的条件 | 最常见的误读 |
|---|---|---|
| ① 有包、能解出视图数据 | [ResolvePVSData](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneOcclusion.cpp#L375)要求 HasData、AllowPrecomputed、ShowFlag 同时成立。还需有效 View 数据和[注册时的图元标志](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PrimitiveSceneInfo.cpp#L2572) | 有 PVSGrid 或输出 Resolve 日志，仍可能零候选 |
| ② 能进入剔除 | [移动调度](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5029)走 RenderThread。[工作线程数](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5048)取 LowLevelTasks workers 与 16 的较小值，须严格大于 [r.PVS.MinWorkerThreads](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L250)，默认阈值 6 | 核心数不等于 worker 数，恰好 6 也过不了。只改并行任务的最低线程数无效 |
| ③ 谁先处理可见位 | [CommandFunction 默认 0](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L231)时，PVS 检查在 [GPU 遮挡包](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L3920)里。[移动串行路径](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6720)有软件遮挡对象就调用其 Process，只有 else 才给串行 GPU 上下文送图元 | 仅把 Allow 设 1 仍可能到不了 PVS。[CommandFunction 非零](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6698)才有位于 SDOC 之前的独立分支。先用串行，之后再试 Parallel.Cull |
| ④ SDOC 实际处理 | [枚举 3](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneSoftwareOcclusion.h#L22) 在 [ES3.1 及以下分配 Snapdragon 对象](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneOcclusion.cpp#L524)。[Process](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SnapdragonOC/SnapdragonOcclusionCulling.cpp#L1980)若加载失败会返回 0 | 软件对象存在与成功剔除要分别记录。此分支返回 0 也不会自动折回上述 else |
| ⑤ 哪些对象例外 | [跳过条件](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L219)包括默认跳过 Nanite，以及[段八叉树接管时](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/TriCluster/TriClusterMaterials.cpp#L478)标为豁免的 TriCluster 几何。[项目支持与运行开关](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L3696)分列 | 同一画面要把普通网格、代理、豁免几何分组。特定角色还有[保留 CustomDepth 的分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L3947)，不能套装饰物策略 |

**配置中的 3 会被覆盖。** [PVS.Culling.MaxQueryCell](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PVS/PVSSceneData.cpp#L87)引用全局变量。有 PersistentLevel 时，[World Tick](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LevelTick.cpp#L1989)调用 [UpdateCurrentPvsViewData_GameThread](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Level.cpp#L4288)，直接按 TaskGraph workers 大于 8 写 10，否则写 5。此处和上表的线程来源、阈值均不同。要在注册和渲染查询处读实际变量，记录写入时序。不能把 ini、控制台回读或初始化值单独当结论。

### 为什么合并后的墙可能连候选都进不了

普通图元在 [GetApproximatePVSIndexingData](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PVS/PVSSceneData.cpp#L755) 用相交非全局网格末级 Clipmap 估算占格。准确剔除开启时，各轴尺寸除以对应 CellSize 向上取整且最少为 1，乘积超过上限就失去该网格的资格。标为 [HLOD 代理的网格](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PVS/PVSSceneData.cpp#L722)只走全局图。到了[实际查询](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Public/PVS/PrecomputedVisibilityUtils.h#L122)，还要按距离选级，计算两端实际索引覆盖的格数。边界跨格会放大数量。任何一格可见、查询不完整或超限都不能据此剔除该图元。

用 `02_1A` 做一个**条件算例**。假设末级 XY 宽 2000 uu，Z 只占一格，以 15° 旋转后轴对齐的历史框代替真实 OcclusionBounds。两块墙各估 2 格，移动大框估 16 格。上限不论 5 或 10，分件都能通过这项尺寸检查，整件都会超出该网格上限。2000 是试算值，真实 Clipmap、组件 Bounds 扩张、是否还有其它网格均需实机读取。相同对象在 [SDOC](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SnapdragonOC/SnapdragonOcclusionCulling.cpp#L1325) 还可能有子查询。先确认是否真的只测了一个大框。

**HLOD 预热也有单独入口。** [WarmupEnablePVS](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/HLOD/HLODRuntimeSubsystem.cpp#L71)默认 false。[开启后](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/HLOD/HLODRuntimeSubsystem.cpp#L727)可影响 VT 和 Nanite 预热，走 [GameThread 的 Bounds 查询](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Level.cpp#L4215)，该调用传 10。它与渲染线程剔除分开验收。若冷转角代理模糊或贴图延迟，单看平均绘制数会漏掉代价。

### 从可见位到真正的绘制

- [FrustumCull](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L1320)检查最小、最大绘制距离与缩放，另有 [HLOD 强制显示或隐藏](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L1251)。[HISM 路径](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/HierarchicalInstancedStaticMesh.cpp#L1774)还会考虑投影、LODDistanceFactor、远裁剪及 EndCullDistance。固定机位也要按普通视角和开镜拆分。
- [GPUScene 路径](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L1299)排序后进入 SetupDrawCommands。[ES3.1](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderUtils.cpp#L1780)取移动 GPUScene 支持配置，[BaseEngine](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L3812)写 1。Android [Vulkan ES3.1](file:///D:/GR_DevTest/UE5EA/Engine/Config/Android/DataDrivenPlatformInfo.ini#L101)支持 UBO，符合 [UniformBufferView 判断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderUtils.cpp#L514)。在这条路径里，[当前命令为间接绘制时不进入同命令压缩](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2355)，多实例或有 Runs 即可触发。不能指望把全楼拆成许多小 ISM 后，渲染器自动把它们拼回一个 Draw。
- **保留 [CompactRequireMatchingCullingDesc=1](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L83)。** [合并条件](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2371)要求相邻有效 StateBucket、剔除标志、ISM 抖动 LOD 一致，默认还比较实际打包的描述符。若仅凭相同 Mesh 合并，后项可能继承首项的屏幕阈值，Depth 与 BasePass 的顺序差异可能造成轮廓不一致。另要检查 [PrevHZB 和实例遮挡开关](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L1617)。[提交时](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L2626)仍会根据间接参数或实例倍数发出绘制，一个命令也可能分多个 Batch。

## 5　给资产和运行时团队的最小实验

| 优先级与场景 | 只改一个因素 | 成果判断与回退条件 |
|---|---|---|
| P0　建筑转角、门洞、跨楼层 | `02_1A_Wall_04` 保持同一移动材质、原三角形与 Cell，按两段墙拆成两个可独立剔除的组件。碰撞和代理保持原版。分别录只见左段、只见右段、两段同见、两段全挡 | 对齐组件 Bounds、PVS 资格、SDOC 子查询、Base/Depth/Shadow 提交面和 RT/GPU 时间。若同见时新增提交抵消收益，或门洞漏墙、漏光，撤回拆分 |
| P0　复用室内件与外景 | 重跑 `16_1A`、`17_1A` 的生成清单。将一个高复用内件按房间分组，在下一轮单独改变 Cell 归属。保留 `01_1A` 跨格反例作对照 | 按 Container ID + 实例变换检查覆盖，统计跨格引用、加载峰值、IO、首次显示延迟。屋内外往返抖动或缺碰撞就回退 |
| P0　低档密集区 | 用下方矩阵在 X1_Y7 与开阔区分别验证 PVS。先维持现有 SDOC 和距离参数 | 记录 PVS 后 SDOC 候选减少量、PVS 查询开销和最终提交。若重复剔除多、帧尾无改善，保留原路径 |
| P1　装饰、重复道具、植被 | 纯装饰先核 VisualGrid。保留件按同房间、同反射捕获、同 LOD 策略建 ISM。林带沿道路转角或坡脊拆 HISM，保持风摆和阴影 | 检查实例展开面、投影、遮挡子树和压缩前后命令。掩体、交互物、可破坏件不按尺寸自动移除 |
| P1　屋顶、远景地标与长视线 | 同一加载距离下只改一类代理的切换距离，比较跑动、急转、开镜和远近往返 | 同时看代理接缝、双显、漏显、VT 首次清晰时间和 P95/P99。若远景遮挡轮廓影响瞄准，保留原轮廓 |

**低档 PVS 对照顺序。** 使用同一 Development 包，记录实际 DeviceProfile、渲染路径、两套线程计数和原始值。每组相对前组只变一项，保持 `PVS.Parallel.Cull=0`。以下以核到 Low 默认值为前提，仅作临时试验。

| 组别 | 改动 | 要验证的判断 |
|---|---|---|
| A | 原样记录，Allow 为 0、软件遮挡为 3 | PVS 包是否加载与注册，SDOC 是否成功运行 |
| B | 只设 `r.AllowPrecomputedVisibility 1` | Resolve 有效后，默认串行分支是否仍无 PVS 测试 |
| C | 在 B 上设 `PVS.Parallel.CommandFunction 1` | 独立 PVS 在 SDOC 前执行。若 worker 未过门槛，预期仍无测试 |
| D | 仅当 worker 门槛阻断时，在 C 上临时设 `r.PVS.MinWorkerThreads 0` | worker 数大于 0 时复核候选。若仍为零，查图元注册标志、网格有效性和超限原因 |
| E | 保留有效组的其它条件，单独关闭 Allow | 复核同路由下的净收益，并恢复全部原值。先得到稳定基线再单独测试并行化 |

**如何量提交。** 使用[非 Test、非 Shipping 的现有导出](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L29)，在选定静止机位执行以下前四行。等至少一个完整渲染帧后执行 Dump，确认下一帧写入 Saved/Profiling，再关闭收集。跨 Pass 核对时分别导出，或清空过滤。采样 CSV 与正式计时分开。

```text
r.InstanceCulling.DebugDumpDrawCommands.MeshName SM_Building_NR_02_1A_Wall_04
r.InstanceCulling.DebugDumpDrawCommands.PassFilter BasePass
r.InstanceCulling.DebugDumpDrawCommands.AfterCompaction 2
r.InstanceCulling.DebugDumpDrawCommands.EnableCollection 1
r.InstanceCulling.DumpDrawCommands
r.InstanceCulling.DebugDumpDrawCommands.EnableCollection 0
```

[命令约定](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L567)和 [CSV 字段](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L351)可核对 Stage、Pass、StateBucketId、LOD、CullingPayload、ScenePrimitiveId、NumInstances 和 NumRuns。拆件改名后同步改过滤串。若构建[没有 MESH_DRAW_COMMAND_DEBUG_DATA](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/InstanceCulling/InstanceCullingContext.cpp#L651)，从一开始就省略名称过滤并保持 SectionIndex 为 −1，按 Pass 和 ScenePrimitiveId 对照，否则会跳过整个 Pass。CSV 不包含最终通过 GPU 测试的实例数。需要用对应帧的间接参数、实际绘制和 GPU 时间交叉核验，按 Pass 分开统计，禁止用一条命令代表一次绘制。

**验收口径。** 每档固定设备、分辨率、材质、加载范围与相机路线，录冷进和热跑，按 A/B/A 重复。分别统计进入 Cell 的实例条目、视锥距离后候选、PVS 合资格和实测数量、SDOC 输入输出、最终绘制与展开面数。[候选和剔除计数](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6747)要一起记录。[百分比统计](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6837)直接做除法，零候选时标为无样本。只在同一视图、同一 Pass、相同 LOD 与几何下，把整批提交面数减去分件参照提交面数，作为连带提交估计。若代理已换网格，改比实帧总量和画面差分。收益要超过重复基线波动，且没有门窗缺口、闪烁、瞄准遮挡变化或流送尖峰回退，再推广到同类资产。
