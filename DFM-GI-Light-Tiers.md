# 三角洲手游的 GI、实时光照与 Android 分档

2026-12-27　Android 1.201.37119.49 离线配置、SDK 和原生分析，另对照烬区与攀升的 10 份历史 Vulkan 导出。旧帧没有可核的同版标记。全文的 Q1 至 Q6 指画质列，D0 至 D5 指 DeviceLevel 原值。

**结论**　DFM 的移动 Forward 用 Lightmap 和 PRT 数据保存预计算环境光。绘制时，材质可以读表面光图，也可以按空间位置读体纹理，再叠加方向光阴影和反射捕获。动态局部灯另设预算。最明显的变化在 Q3 高清，常规内存表从这里请求 PRT，动态级联上限从 0 到 2，第三人称角色开始投影，局部灯预算从 4 到 8。Q4 开始增加远影，Q5 和 Q6 主要提高采样质量、局部灯预算和阴影分辨率。

## 1　先看设备默认会走到哪里

[DefaultGame.ini](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini) L1305–1311 为 Android 的六行设备配置。结合 [GPM 设备表](file:///F:/dfm_perfgear_tools/json/AndroidGPMLevelFeature.json) L11–12、165–166、319–320、491–492、681–682、1006–1007 和 [PerfGear 主表](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json) 的 InGame 帧率映射，得到下表。这里假设沿用默认值，内存为正常或低，未叠加机型特例和外部档。可选帧率只取 ENABLE 的格子。

| 设备等级 | 默认画质 · 局内帧率 | 默认光照预算 | 手动选 Q3 高清时的局内帧率选项 |
|---|---|---|---|
| 一档 D5 | Q4 超清 · 50 | PRT 开／体积 GI 高，动态级联 2，远级联 1，局部灯 8 | 25、30、40、50、60、90、120 |
| 二档 D4 | Q4 超清 · 50 | 同 D5 | 25、30、40、50、60、90 |
| 三档 D3 | Q3 高清 · 40 | PRT 开／体积 GI 中，动态级联 2，远级联 0，局部灯 8 | 25、30、40、50 |
| 四档 D2 | Q2 均衡 · 30 | PRT 关，动态级联 0，局部灯 4 | 25、30 |
| 五档 D1 | Q1 流畅 · 30 | PRT 关，动态级联 0，局部灯 4，关 Lightmap AO | 25、30 |
| 未知 D0 | Q1 流畅 · 25 | PRT 关，动态级联 0，设备表另给局部灯 1，关 Lightmap AO | 无 |

这里的“PRT 开／体积 GI 中或高”是内存表的启用请求与 Vulkan 材质表的 VolumeGIQuality 合并估计。D1 和 D2 仍可选 Q3，D3 为追求 60 帧也可以把画质降回 Q2，这些选择会跨过光照门槛。D0 代表表中的“未知”，不把未匹配到的所有设备一概算入 D0。QCC 可更新，设置、机型限制、局内模式和资源下载都能改变结果。**没有玩家分布或使用时长数据，不能用表格行数估算线上 PRT 覆盖率。**

### 内存是第二道门槛

| 自动分档所用的 G | 内存类别 | Q1、Q2 的 r.PRTLighting | Q3 至 Q6 的 r.PRTLighting |
|---|---|---:|---:|
| ≥7 | 正常 | 0 | 1 |
| 5 或 6 | 低，低内存分档开关关闭时归正常 | 0 | 1 |
| ≤4 | 超低 | 0 | 0 |

G 是系统报告的总物理内存按 GiB 向上取整。超低行还有 MaxQualityLevel=1，对应 Low，即 Q2。原生逻辑仅在没有更具体上限时补入该值。强制内存分类、同名设备特性和只改帧率的 Apply 都需要另核。[AndroidMemoryFeature.json](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json) L11–13、160–166、198–200、365–371、439–441、660–666 与[原生选行复核](file:///F:/dfm-workspace/reports/Mobile-Streaming-20261226.md) §1。

[画质面板](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/lua/DFM/Business/Module/SystemSettingModule/UI/SystemSettingDisplayPanel.lua) L335–340 把 Smooth、Balance、HD、UltraClear、UltraHD、Ultimate 分别绑定 VeryLow、Low、Medium、High、VeryHigh、CustomQuality1。L579–592、706–727 在超过 Low 时检查是否要下载 PRT，国服分支直接跳过检查，海外部分精简资源场景才会触发。该检查佐证资源门槛。平台帧率矩阵只有五个标准画质列，不能据此认定所有设备都能选 Q6。

## 2　六个画质档具体改什么

| Android 配置项 | Q1 流畅 | Q2 均衡 | Q3 高清 | Q4 超清 | Q5 UltraHD | Q6 Ultimate |
|---|---:|---:|---:|---:|---:|---:|
| PRT 请求，正常／低内存 | 关 | 关 | 开 | 开 | 开 | 开 |
| 材质索引 r.MaterialQualityLevel | 1 | 2 | 3 | 4 | 5 | 5 |
| Vulkan VolumeGIQuality | Low | Low | Medium | High | High | High |
| CSM.MaxCascades | 1 | 2 | 2 | 2 | 2 | 2 |
| MaxNumDynamicShadowCascades | 0 | 0 | 2 | 2 | 2 | 2 |
| MaxNumFarShadowCascades | 0 | 0 | 0 | 1 | 1 | 1 |
| MaxCSMResolution | 512 | 512 | 1024 | 1024 | 1024 | 2048 |
| Vulkan MobileCSMQuality | PCF 1×1 | 1×1 | 1×1 | 1×1 | 2×2 | 2×2 |
| 第三人称角色投影 | 关 | 关 | 开 | 开 | 开 | 开 |
| 静态网格动态阴影缓存 | 关 | 关 | 关 | 开 | 开 | 开 |
| 动态局部灯上限 | 4 | 4 | 8 | 8 | 12 | 12 |
| 动态手电上限 | 0 | 0 | 1 | 2 | 4 | 4 |

[AndroidDFMPerfGearSettings.json](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json) L505–522、567–673、807–893、1877–1903、2551–2585、3467–3473、4548–4554。[AndroidEngine.ini](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini) L428–434 给出 Vulkan ES3.1 的材质覆盖。按索引连接后，Q1 强制全粗糙、非金属并跳过材质法线计算，Q2 恢复法线，但仍关闭 Lightmap 方向性，保留低质反射。从 Q3 起这两项强制降级解除。PCF 是阴影过滤配置，硬件采样次数还受具体程序和分支影响。

**读表容易误判的三处**

- VolumeGIQuality 描述材质质量。低档仍有 Low 枚举，PRT 是否请求开启另由内存行决定。[DefaultEngine.ini](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini) L594 的 r.EnableForceUsePRT=True 是另一个开关，未证实其无条件覆盖内存策略。仅凭 PRT 关闭也不能推断环境光消失。
- 总级联、动态级联、远级联各有限制条件，不能相加求出一帧画了几层。手电也有单独筛选，不能把 12 和 4 相加解读成每像素 16 灯。
- D1 在 Q1、D0 在 Q1/Q2 设置 r.ForceDisableLightmapAO=1。D0 的局部灯行另写 1/4/4/4/4/4。另有 [PerfGearExternalAndroid.json](file:///F:/dfm_perfgear_tools/json/PerfGearExternalAndroid.json) L11–56 的 FakeUltraLow 和 ImpatientUltraLow，后者显式把 r.ShadowQuality 设为 0、材质索引设为 0，并打开 r.EnableImpatientLight。普通 Q1 不能套用此结论。Android 主表的 r.ShadowQuality 六列为 1，[AndroidScalability.ini](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini) 部分组写 0，最终值取决于应用顺序和运行状态。

## 3　GI 是如何进入 Forward 的

### 表面光图

[Engine.hpp](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp) L16461–16493、53013–53040、53146–53192 有分组烘焙的 LightMapInfos、ShadowMapInfos、图集坐标、移动端附加关卡列表及参与烘焙的灯、静态网格和反射组件。DefaultEngine.ini L426–434、804 允许静态光照，含 SDF 阴影和天光 AO 打入 Alpha 的配置，也列出局部区域烘焙关卡。不同编码需要分别验证 Alpha 的含义。

在[攀升机位 4 的 EID 247](file:///D:/shaders/dfm_pansheng_pos4high/shaders/evt000247_pixel_main_0000b87c_5d7cd765_38e8f87191d7.spv) 中，像素程序用表面光图坐标 in_TEXCOORD4.xy 读取 2D Lightmap，按分支解码单通道或 RGB，包含 exp2 和 Alpha 重映射，再读反射立方体与主光阴影。SPIRV-Cross 加 --vulkan-semantics 的输出 L239–265、286–291、343、500。表面光图便于保留建筑内部局部明暗、遮蔽等细节。

### 预计算空间光照 PRT

1. **离线数据。** Engine.hpp L17617–17628、66914–66993 暴露体素尺寸、分块边界、自然光和人工光体素树、天空可见度、探针索引及权重、漏光平面和压缩人工光数据。这说明系统能把空间光照预计算并分块组织。探针与防漏光数据的存在，不能直接推出像素阶段每次读四个探针。
2. **远处与时段。** L67118–67156 的 UPRTMonolithicFarGIData 保存远场混合边界、天空可见度、反弹光和人工光负载。UPRTGlobalMetaData 有 SavedTodNum 和 6 个时间槽。可支持按时段准备数据，尚未证明每图烘六套、实时插值频率或动态灯会写回 GI。
3. **实际着色。** [攀升机位 2 的 EID 691](file:///D:/shaders/dfm_pansheng_pos2high/shaders/evt000691_pixel_main_0000c75c_5ac77e0f_76406a6d4dc3.spv) L249–304 从位置计算体坐标和边界权重。体内路径在 L291 读取一次 PackedPRTRadianceTexture，以 RGB × (1 − A × max(N.z, 0)) 修正颜色，A² 还参与另一项混合。边缘向备用光照过渡。L332–335 叠加由顶点传来的 in_COLOR4 光照项，L382 取反射捕获，L527 取方向光阴影。这是一个变体中的局部公式，不能把 A 简化成全局统一的 AO。
4. **成本的关键。** 在 398 个带 PRT 读取的 Draw 中，按像素程序去重得到 54 个。逐个反编译，54 个程序都只有一处该 3D 纹理的采样调用。体素树、权重等复杂数据如何被更新成可供采样的体纹理还缺生产端证据。一次静态调用不代表每个像素都执行，也不等于一个物理 texel 或整套 GI 只花一次采样。

[历史 POI 记录](file:///E:/AiDoc/三角洲移动端技术要点总结.md) L439–441 曾记录室内 4096² Lightmap，外部 128×128×32 PRT。这个例子有助于理解空间分工。十帧数据只能确认两条路径按 Draw 混用，不能规定所有室内、室外或角色的路径和尺寸。

## 4　实时光照怎样配合烘焙

**主光与阴影。** DefaultEngine.ini L485–500、535–540 支持可动方向光、静态及 CSM 接收、阴影缓存和滚动 CSM。AndroidEngine.ini L172–175 启用动态转静态优化。原生路径有缓存深度矩形复制与部分区域更新的实现，适合在镜头移动时复用既有阴影。动态上限为 0 会筛掉一类候选，其他候选仍有独立入口。Q1、Q2 仍可能有静态或缓存阴影。角色的 Character.FPPCastShadow 和 r.TPPMeshCastShadowUnderFPP 六列均为 0，Character.TPPCastShadow 从 Q3 才为 1。详见[移动阴影原生复核](file:///F:/dfm-workspace/reports/Mobile-Shadows-20261226.md)。

**局部灯。** 项目允许可动聚光灯。原生函数 0x104FF678 读取总灯、场景灯和手电上限，一条候选筛选分支又分别取 min(总数,5) 和 min(场景,4)。r.MobileNumDynamicPointLights=4 也是独立设置。归档里有 Mobile Light Grid 的注入和压缩计算程序，但两端缓存的 Compute PSO 均未匹配，旧帧也未确认主材质消费网格。因此可确认动态灯有预算和筛选，不足以断言全程使用 Clustered Forward+ 或每像素执行 12 盏灯。详见[局部光网格复核](file:///F:/dfm-workspace/reports/Light-Grid-20261226.md)。

**天光与反射。** Android 表的 r.SkyLightingQuality 六列均为 1。反射捕获是镜面环境项，和漫反射 GI、实时方向光分开统计。高档才开启的 PixelProjectedReflectionQuality 也不能用来判断基础反射是否存在。

## 5　旧帧能确认的覆盖与边界

| 主颜色段像素程序 | Draw | 不同 PS | 含方向光阴影读取 | 含反射捕获读取 |
|---|---:|---:|---:|---:|
| 读 Lightmap | 588 | 37 | 588 | 588 |
| 读 PRT 体纹理 | 398 | 54 | 389 | 364 |
| 未检出这两种读取 | 664 | 100 | 483 | 444 |
| 合计 | 1650 | 191 | 1460 | 1396 |

该样本同一 PS 内同时读取两者的数量为 0。烬区机位 3 的 293 个 Draw 中有 168 个读光图、98 个读 PRT。攀升机位 2 则为 16 和 233，机位 4 为 40 和 0。即使同样标为 high，取景也能明显改变两种路径的比例。主颜色段含嵌入的深度、透明及调色绘制，未检出这两者的 Draw 不能全部归为无光照。统计按静态指令和 Draw 计数，未按像素覆盖、分支执行、GPU 时间加权。

依据为[各帧范围和导出目录](file:///F:/dfm-workspace/reports/Forward-Captures-20261227.md)与[逐 Draw 明细](file:///D:/GR_DevTest/docs/DFM-Forward-S1Game-Draws.csv)，后者只取 dump 以 dfm_ 开头的行。可按 lm、prt、pcf、ref 大于零统计，用 ps_sha256_12 去重。反编译行号使用本机 Vulkan SDK 的 spirv-cross --vulkan-semantics。

**最值得补的实验**　在同一版本、同一台正常内存设备锁 30 帧，固定包含室内、门口、室外和第三人称角色的镜头，切 Q2 → Q3 → Q4。同步记录生效 CVar、PRT 体纹理的生产和更新、方向光图层与缓存复用、局部灯数量和 GPU 时间。再比较同档不同内存设备。当前没有这组对照，也没有同版的线上设备占比，无法把上述变化归因到具体毫秒或用户覆盖率。
