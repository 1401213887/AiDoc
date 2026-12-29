# PVS 子关卡聚类、流送与多级剔除

[六项总览](DFM-Six.md) · [离线阅读](DFM-Six.html#s6) · [逐笔绘制查询](DFM-Six.html#draws)

**DFM 已有用 Level PVS 改变子关卡加载和显示请求的原生路径。** 查询命中后，系统拿子关卡的 `LevelHashId` 先查卸载集合，未命中或处理未成功时再查隐藏集合。两个分支都能改变流送目标，还能撤销覆盖。证据止于请求，无法据此计算当帧释放的内存。离线端则只能确认有按共同可见性分组的配置，默认 Grid 明写关闭可见性数据和两阶段聚类。现有材料不支持“所有地图都按 PVS 重排过子关卡”。对 GR，最值得先验证的是同一 WP Cell 内有多少内容会被少数跨房间可见物件连带加载。

静态样本为 Android `1.201.37119.49`，本机[版本配置](file:///F:/dfm-workspace/workspace.json#L2)指向原始材料。[渲染镜像](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so) Build ID 为 `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。下文地址为链接 VA，对象偏移用十进制。15 帧历史 Vulkan 样本版本未知，单独统计。

## 1　先看流送实际消费什么

[SDK 子关卡](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L2951)的 `UOpenWorldStreamingLevel` 经 [ULevelStreamingDynamic](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L29748) 继承流送基类。它将 `LevelHashId`、`PhysLevelHashId` 放在 +408、+412，基类 [LoadedLevel 与可见位](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L29629) 分别在 +296 和 +186 的 0x08 位。[Level Streamer](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldPrecomputedVisibility.hpp#L191) 公开加载进度回调，内部 0x200 字节没有反射字段。以下用镜像中的访存、调用和统计串补齐缺口。为方便阅读，表中的“卸载”“隐藏”按行为命名。

| 刷新阶段 | 本包可复查位置 | 直接证据 |
|---|---|---|
| 定位对象 | `0x920EC4C` 内 `0x920FBB8`、`0x9210928–0x9210970` | 字串标识 `ALevelPrecomputedVisibilityAssetsStreamer::RefreshState`。流送对象 +408 为 −1 时跳过。另选 +412，若为 −1 则回退到 +408。 |
| 先查卸载 | `0x9210974–0x92109DC`、`0x9210A68–0x9210A88` | 用 +408 的值查 Streamer +2384 集合，键相等才以参数 1 调用 `0x92B949C`。返回低位为 1 时走登记分支，目标集合在另一对象 +2440。 |
| 再查隐藏 | `0x9210A8C–0x9210B0C`、`0x9210B98–0x9210BC4` | 先前未命中或返回低位为 0 时可用 +408 查 +2304 集合。相等时以 1 调用 `0x92B9690`，成功走 +2360 登记。 |
| 核对统计 | `0x9210E04–0x9210E3C` | 两组计数分别取 `(+2448)−(+2492)`、`(+2368)−(+2412)`，按此顺序传给 `CulledUnloadedNum`、`CulledInvisibleNum`。 |

**查找键与登记键可以不同。** 两次比较都用 `w8` 中的 Level ID，另选的 `w13` 保存到栈 +120，在两处成功分支取回写入登记集合。例如 Level ID 为 37、Phys ID 为 91 时，这段逻辑用 37 查、用 91 登记。若多个对象登记为同一键，集合计数可能合并。不能把两个计数相加当成实际移除的独立渲染包数，更不能据此认定物理已卸载。

### 为什么能判定它影响流送请求

- **卸载路径**在 `0x92B9528–0x92B95F0` 检查 LoadedLevel、待处理值或虚表 +616，保存先前值和覆盖标记到 +528/+529，分别调用 `0x92B914C`、`0x92B92F0` 压低加载和显示请求。[ShouldBeLoaded 包装](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L29651) 的 `0x1B5990E8` 同样读取虚表 +616。覆盖解除时 `0x92B9554–0x92B9580` 取回保存值。
- **隐藏路径**在 `0x92B9710–0x92B9790` 先检查 +529，已有卸载覆盖会提前返回。独立隐藏使用 +530/+531 保存和恢复显示请求。两类覆盖均可由 `0x9210680/68C` 传 0 撤销。
- 在对象未禁用且状态有差异的分支，`0x92B9200–0x92B9284` 更新 +428/+436，`0x92B93BC–0x92B9430` 读取可见位并更新 +440/+448，两边汇入 `0x92B9B7C`。这里能验证目标变化与待处理标记。SDK 没给这些私有字段命名，后续异步提交、移出世界、资源释放和耗时仍需时序证据。

## 2　从一个坐标查出两份集合

**刷新有位移门槛。** `0x92156D8–0x9215770` 注册 `openworld.LevelPVSRangeXY` 和 `openworld.LevelPVSRangeZ`，默认参数 600、100。`0x920EFB0–0x920F040` 先检查总开关。无强制标记时，若 `dx²+dy²+dz² ≤ 600²` 且 `|dz| ≤ 100`，按初值会绕过此次重算。名字带 XY，指令却把 Z 平方也加进去了。位移 (595,0,100) 的平方和为 364025，大于 360000，会通过这道门。切换视角方向本身没有进入这组算式。

**查询点可以多于一个。** `0x920F060–0x920F130` 在附加点数为正且 FocusOnly、FlushStreaming 同时非零时直接复制附加点。否则先追加主点，再复制已有附加点。每点 12 字节。随后先判断块三轴范围，再遍历块 +72 的 16 位记录。普通解码分支如下。

| 记录位 | 运算 | 原生定位 |
|---|---|---|
| 15–14、13–12 | 各取 0 至 3，乘平面边长 S，再加块的 X、Y 最小值 | `0x920FF70–0x920FFB0`、`0x920FFEC–0x920FFF8` |
| 11–9 | 取 k，`UCVTF #3` 除以 8，再乘加得到高度 `H×(1+k/8)` | `0x920FF78–0x920FFA8` |
| 8–0 | 低 9 位索引块 +40 指向的 float 表，读出 Z 下界 | `0x920FF8C–0x920FFB4` |

`0x92150F4/0x92151A4` 注册的 `PVS.LevelCellSize`、`PVS.LevelCellSizeZ` 对应镜像值 S=400、H=250。平面可编码 4×4 个偏移，跨度 1600，恰与[常规构建块宽](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L323)相符。一个平面位置可有多个高度记录，不能据此断言每块只有 16 条。

**复算例，非实帧数据。** 取记录 `0x9805`，解出 X=2、Y=1、k=4、索引=5。块平面原点 (1000,2000)，假设表第 5 号值为 120，则命中范围为 `[1800,2200) × [2400,2800) × [120,495)`。在其余坐标不变且块包含该点时，Z 从 494 变成 495 即不再命中本条。判定见 `0x920FFFC–0x9210054`。高度上限按镜像值为 468.75，Tide 构建的块高 512 属于另一层参数。

命中后 `0x9210070–0x921008C` 将同一**记录序号**传给两个函数。两者按 16 字节步长在块 +152、+168 的不同表中找结果，已有非空结果时可提前返回。结合[查询枚举](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldPrecomputedVisibility.hpp#L36)，需填充时模式 0 可处理两侧，1 只走全隐藏侧，2 只走全卸载侧。两份非空输入在 `0x9210340/0x92103A0` 走 `0x920ACA0`，遍历较小集合，只把另一边也有的键写出，符合多点共同剔除。空输入可跳过合并或直接接收，不能推广为无条件对全部视点求交。

例如两个非空候选集合分别是 {17,23} 和 {23,41}，按这段逻辑只保留 23。若第二份为空，`0x92100B8–0x92100CC` 或 `0x92100F0–0x9210100` 可以跳过该侧更新。反过来，当累计为空而输入非空时，`0x92101FC`、`0x9210298` 有直接接收分支。这里的空可能代表缺失、尚未填充或没有候选，不能把它一概当作“确认全部可见”。这是 GR 做多视点验证时应单独覆盖的边界。

## 3　离线采样和子关卡重组的证据强度

[默认构建设置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L323)指定 Navigation 生成采样单元，ViewDensity=100、离地偏移 10、ViewCellExtension=100。四个水平朝向加上下共六向。裁剪参数写 90°、16×9，渲染参数写 120°、768×768。按每向各一张满尺寸图估算，每点有 `6×768²=3,538,944` 个名义像素位置。视向重叠、裁剪、实际发起次数和 Resolve 都会改变成本。仅凭这些参数不能求出最终烘焙时长或认定 ViewDensity 就是运行时 Cell 宽度。

| 配置作用域 | 原文 | 能成立的判断 |
|---|---|---|
| [Grid](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L318) | Block、Cell 相似阈值均为 0.30，最小簇 2，可见距离分位 0.95，自动标记前缀 `Batch_AutoVisibility_` | 有按可见性划分虚拟批次的参数，但 `bUseVisibilityData=False` 且 `bUseTwoPhaseClustering=False`。 |
| [GeneBatch](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L321) 与[资产分批](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L333) | 生成配置开启 bBuildPVS，分析配置关闭。大物件列出原层、HQ、HQ_H1、LQ。Batch_PrecomputedVisibility 指向普通 BlockAsset | 能区分内容分层与可见数据打包。另有[独立 Level BlockAsset](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldPrecomputedVisibility.hpp#L161)，两者不可混计。 |
| [PVBCluster](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L334) | 路径样本数 200、启用对象可见统计约束、同簇阈值 0.30、最小拆分簇 2 | [Dam_Iris_Long3](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L405) 显式开启对象统计采集，尚缺按何种相似度重写包归属的证据。 |
| [Spatial](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L331) | 相似阈值 0.95、范围 2400、簇上限 64、每 Chunk 16 簇、Cell 200×250 | 独立空间配置。0.95 既不能替代 PVB 的 0.30，也不能与 Grid 的距离分位混用。 |

逐行统计非 HD 编辑配置的 45 条 `PrecomputedVisibilityBuildSetting=`，全部写 Navigation，40 条考虑 Batch PVS，5 条关闭。保留 Agent 数据、Grid 后生成 Level PVS、为 PostLevelPVS 重建串行关卡三项各有 22 条明写 False，其余 23 条缺项。**离线重组仍是假设。** 要证实某地图重组，至少需要同一轮构建的对象可见统计、重组前后对象到包的映射、最终 Level ID 表。单独看到层名或查询命中，都无法还原分簇公式。

## 4　哪些层可能参与，为什么 Tide 值得单查

将[正向清单](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L161)的 21 个唯一名字，逐档减去[默认禁用层](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L29)的精确同名项。12 个批次层中 HQ 有 7 个、LQ 有 5 个，另有 3 个物理代理和 6 个其他层。下表只做集合运算，不含场景切换、阶段覆盖及实际驻留。

| LevelIndex | 并行数 | 被减去的正向名字 | 剩余数量 |
|---|---:|---|---:|
| 0、1、2 | 5 | 全部 5 个 LQ | 16 |
| 3、4 | 3 | HQ 大件、Close、HQPCG、Room、小件 | 16 |
| 5 | 3 | 上行再减 LQ 大件 HQPCG | 15 |

3、4 档仍保留 HQ 中件和地标。清单没有 LLQ 前缀。[HD 独立配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings_HD.ini#L113)列出 8 个名字，不能直接拼入上述 21 个。普通配置另有七行原拼 `LevelPVSIngoreLayers`，[SDK 设置](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/OpenWorldStreaming.hpp#L3408)只见正向数组，忽略项是否被自定义解析仍未知。

[Tide](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L523) 开启 Z 流送和 Level Hash。普通、Batch、Batch_LLQ 数据层的 Load/Z 距离都为 1600/1500，Level 数据层是 3200/3000，四者优先级同为 30000。HQ 大件加载距离为 12800/12800，中小件为 6400/6400。由此可见，**相机周边要备齐的查询数据和它能影响的几何范围是两种尺度**。距离翻倍不等于内存翻倍，块分布和实际载荷均未知。[Tide 烘焙行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L418)另设 Z 块高 512，并把 Default 与五种装饰层列入黑名单。

[默认 Hash 开关](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L190)为 False，[Tide 覆盖](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L554)与 [AZ-5](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L716)都配有 EnableLevelPVS、LevelPVSFocusOnly 的 `1,1` 字符串及开启的 Hash。Android 内存表[正常](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json#L187)、[低](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json#L410)、[超低](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json#L840)六列却全填 0。[既有复核](file:///F:/dfm-workspace/reports/Mobile-Visibility-20261226.md#L64)还发现临时置零及恢复路径。未拿到场景合并顺序和有效块，不能宣称这两张地图实战必开。

## 5　多级剔除分别能省下什么

- **Level PVS** 的键是关卡 ID。隐藏可减少后续场景参与，卸载才有机会进一步降低驻留，还受共享资源引用影响。两者都可能增加转角恢复成本。
- **普通 PVS 与 SOC** 在[视图候选位路径](file:///F:/dfm-workspace/reports/Mobile-Visibility-20261226.md#L23)分别测试预计算位图与软件遮挡，有条件地清除同一候选位。OpenWorld 视图对象在 +24248，普通位图在 +23808。没有证据表明关卡哈希会直接作为图元位号。
- **GPUDriven** 的 [Culling CS](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/1114_Compute_FGPUDrivenCullingCS_5524804cd8.glsl#L363) 读取 HZB，[BuildDraw CS](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/1563_Compute_FGPUDrivenBuildDrawCS_79e3141f46.glsl#L35) 以 `5D+1` 写间接命令字段，并在条件满足时对第 `D/32` 个字原子置位。D 是绘制候选序号。这里没有证据把三类剔除串成每个对象必过的流水线。

**历史帧复算，版本未知。** [逐事件表](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L1)中 15 帧有 65 条 Dispatch、8 种完整 CS 指纹。按原始字节将[参照目录](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_spv/)内 8 份 `*_Compute_FGPUDriven*.spv` 与这 8 种逐一比对，完全相同为 0。用 3176 号平均亮度 CS 作阳性对照命中 10 次，包括 [J1H@99](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L5)。这个结果限制了跨版本归因，既不能排除另一编译变体，也无法从提交后的 Draw 反推 CPU 已拦截多少关卡。

## 6　GR 对照与验证建议

[GR 5.5.4，CL 1374017](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L2) 已有可借用的观测点。建议先记录假设决策，不改加载。

1. **确定实际分组。** [WP 生成](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L1796)先按 Actor 引用生成簇，SingleHLOD 分支还按 HLOD 层、Grid、空间加载、Bundle 和 Data Layer 合并。[LevelInstance](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/LevelInstance/LevelInstanceActorDesc.cpp#L213) 需满足 Partitioned 等条件才能展开，坐标包含 Pivot，[子 Grid](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L1037) 显式指定时有自己的取值。按容器实例路径、Actor GUID 和最终 Cell 联合统计，避免把同一模板的两处摆放算成一处。
2. **先排除没进包或没启用的基线。** [平台过滤](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeSpatialHash.cpp#L1848) 能在建格前跳过整张 Grid。[Android VisualGrid](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L53) 各档写 Group7=0，作用是[缩放加载距离](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeSpatialHash.cpp#L400)。先核实际 Cook 和 Grid 归属。[Android Profile](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1712) 写 `r.AllowPrecomputedVisibility=0`。[视图解析](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneOcclusion.cpp#L377) 同时要求数据、开关和 ShowFlag，且[图元开关](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5048)按 worker 数严格大于[默认 6](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L250)重算。采样时记录有效值。
3. **分开测预热、激活和可见。** [HLOD](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/HLOD/HLODRuntimeSubsystem.cpp#L725) 可用缓存 PVS 过滤 VT 和 Nanite 预热，[无有效数据时放行](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Level.cpp#L4169)。[WP 策略](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingPolicy.cpp#L505) 则区分 Loaded 与 Activated。可在此旁路记录“本会隐藏”和“本会卸载”，保留多源需求、交互、碰撞和门体变化。遇到无数据、快速传送或其他视点仍需时放行。

GR 的[烘焙入口](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Public/PVS/PVSGpuBakingSystem.cpp#L109)已把采样点累积、Cell 编码与 Bucket 压缩分开。[图元查询](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PVS/PVSSceneData.cpp#L457)先对图元可能使用的网格、视图有效网格、活跃网格做按位与，结果为零就放行。可先在压缩前按最终 Cell 汇总每个视点需要的内容，同时记录无覆盖比例。不能直接拿图元位去索引流送包。[渲染线程分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L6698)还有单独的 PVS 和软件遮挡计时，需核对实际调度分支。

**建议算例，非 DFM 算法。** 四个等权视点，A、B 仅前两点可见，C 仅后两点可见，各占独立 1 MiB。混在一包时每点都需 3 MiB，拆成 AB 和 C 后平均 `(2+2+1+1)/4=1.5 MiB`。若两处过渡点需两包同时驻留，取需求 2、3、3、1，平均就回到 2.25 MiB。先看共现率，再算预取和依赖闭包，避免把 50% 当成实测收益。

固定同一 Cook、画质和路线，覆盖室内门口、上下楼、快速转向和双视点。逐帧关联查询点、Cell ID、目标状态、实际加载/显示回调、额外读入字节、峰值驻留、图元测试数及渲染线程 P95/P99。对照完整可见回放逐帧找漏显，记录恢复首帧和来回切换次数。若只降预热请求而驻留和回调不变，就将收益归于预热。若过渡处出现漏显或抖动，先扩展保留范围并重新验证，再考虑实际卸载。
