# PRT 全局光照、探针和方向编码

[六项总览](DFM-Six.md) · [离线阅读](DFM-Six.html#s3) · [逐笔绘制查询](DFM-Six.html#draws)

DFM 的同一支顶点程序确实可以搭配单读和三读两种 PRT 像素程序。按 Android **1.201.37119.49** 第 25 局 232 终态的程序正文去重，关联有效 Packed 读取的 210 支 VS 中有 **54 支兼有两类搭档**。画质与内存表能解释何时请求 PRT，仍不足以预测某笔绘制的方向编码。对 GR 最有用的结论是先把体积覆盖、流送与方向重建分开计量。GR 的 Low 档进入有效区后也能发出三次体采样，但三次分别取红、绿、蓝的球谐系数，和 DFM 按法线选三面解决的是不同问题。

本文区分三类证据。Android 配置、SDK 和 GLES 归入静态材料。g20–g25 是本版离线 Vulkan 图形缓存，链中有搭档只证明组合存在。P2H@487 等来自本机 15 份**版本未知**的历史帧，能核对当时的绑定与程序。文中计算例子没有使用手机实时参数，末节给出 GR 验证方案。

## 一、先判断哪一层能决定读法

| 决策层 | 已核实的输入与结果 | 还缺什么 |
|---|---|---|
| 是否请求 PRT | [Android 内存表](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json#L160)正常、[低内存](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json#L365)六列均为 0/0/1/1/1/1。[超低内存](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json#L660)全 0，另有 [GiLowMemMobile](file:///F:/dfm_perfgear_tools/json/AndroidMemoryFeature.json#L615) 全 1 | 最后应用顺序、覆盖值和资源就绪状态 |
| 编译哪些材质档 | [主表](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L505)六列请求材质索引 1/2/3/4/5/5。[Vulkan](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L428) 对应 VolumeGIQuality 为低/低/中/高/高/高，索引 0–5 均保留。[GLES](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L420) 的 3–5 标记 Cook 丢弃 | 具体材质和平台选择的排列键 |
| 实际编入几处读取 | [SDK 枚举](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/MaterialShaderQualitySettings.hpp#L17) 把 VolumeGIQuality 与 MaterialQualityTier 分列。图形程序可独立数 Packed 采样点 | 暂未建立从单个枚举值到指令数的一对一映射 |
| 某片元是否采样 | 先检验空间边界，体外可直接采用远场，体内才按该程序读取 | 当帧坐标、覆盖、实际分支及 GPU 计数器 |

[默认配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L594) 还有 `r.EnableForceUsePRT=True`。本机 `dfm.cmd render cvar PRT --only register` 可核到 `r.PRT.SampleMode`、`r.PRTForceQuality`、`r.PRTLighting` 三个不同注册点，分别为 0x1A3F3E30、0x1A2CE808、0x1A2CE3E4。注册信息没有给出可复核的取值到 PS 的选择链。尤其不能仅凭 SampleMode 名称就给 0、1 赋予单向、三向含义。下文“单读”只描述一个空间读点，它仍可随法线变化。

## 二、从探针资产到可采样体积

[布点参数](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L17617) 同时有 VoxelSize、大小盒宽、不同精度宽度和方差阈值。[UPRTScriptObj](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L66920) 按 tileid、SubID 保存包围盒和 DVF 尺寸，记录 ZX 范围，天然光与人工光各有子掩码、块偏移及树尺寸。[后续字段](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L66961) 还列出漏光平面、体素到平面的索引、ProbeIndices1234、权重、局部位置、天空可见度环境立方体及去色带数据。由此能把“探针稀疏存储”和“材质连续取样”分开。索引名含 1234 并不能证明片元逐个读取四个探针，PS6443 实际访问的是同一张 3D 纹理。

[块内时刻](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L66986)和[全局元数据](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L67124)都保留 SavedTodNum 与 SavedTime[6]。[远场对象](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L67142)另存全域、过渡 AABB 和基础纹素尺寸。[附加地图](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L17449) 则有八个目录槽、启用索引和块号到前缀的映射。[天空组件](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L58479) 持有 TODIndex、脏标志与批次完成通知，还提供[就绪查询](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L58513)。六个时刻槽、八个附加目录槽与下文六个方向区各有用途。没有证据显示每块必有六个有效时刻，或同时驻留六份完整纹理。

地图事件也可能触发切换。[阶段配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Breakthrough.hpp#L3822) 分列加载、卸载清单，[移动端字段](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/SOL.hpp#L24127) 和 [LoadEventLevels](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/SOL.hpp#L24204) 的 bIsSwitchPRT 提供另一条入口。[Android 配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L365) 同时允许提前清理与清理后重载。注册表另见 `r.Prt.AllowTODLerp`、`r.Prt.BlocksUpdateEachFrame`、`r.PRTBuffer.UploadSizeLimitPerFrame`。因此建议把空间换块、时刻变更、事件换景分别打点，逐项观察请求、准备完成、上传和首次采样。现有证据支持这套排查顺序，尚不能确定插值在哪个处理器执行、实际上传量或并发驻留峰值。

## 三、解开一次读取和三次读取

**历史实绘。** 攀升 P2H@487 的 PS 为 4f00ed49…，组 159 共 18 笔。按 [帧索引](file:///F:/dfm-workspace/index/frames.db) 的 `uses` 视图，set 0、binding 6 以 view 583596 读取 image 583595，sampler 644 为 LINEAR、三轴 REPEAT。128×128×32、RGBA16F、一个 mip，未计对齐的体数据为 128×128×32×8 = 4 MiB。对 15 帧筛同一 Packed 资源名且 samples>0，共 700 笔、54 支 PS、5 帧，每个模块只有一个静态采样点。700 是绑定到这些程序的绘制数，体外像素可能跳过读取。

[历史 GLSL](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/4f00ed494ab028243a78e9376cff728dc14ab0f91060594b2ef6a1187986a81a.glsl#L314) 先偏移位置，体内在 [L354–367](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/4f00ed494ab028243a78e9376cff728dc14ab0f91060594b2ef6a1187986a81a.glsl#L354) 取一次 (C,A)，令近场 RGB 为 `C × (1 − A × max(Nz,0))`，另一路取 A²。原始 SPIR-V 的 word 8866 位于唯一可达读取路径，控制流无回边，排除了“循环三次”的解释。[历史控制流复核](file:///F:/dfm-workspace/reports/Shader-Delta-Arena-20261229.md#L49)

**本版缓存。** g20:187 的 [r6365](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-links.tsv#L2617) 实配 VS4946 与 [PS6443](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-stages.tsv#L3854)。法线归一化后，令 P 为偏移后的点，H 为该 PS 的常量行，`u = fract((P × H7.xyz − H8.xyz).yxz)`，乘法逐分量。三次共用 u.xy，令 `t = u.z × H11.x + H11.y`，`k = 0.1666259765625`。同一分支 #450 内，[三个读点](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-reads.tsv#L15229) 的纵深为下表所示，括号内条件成立取 1。

| 读点 | 纵深 | 权重 |
|---|---|---|
| #503 | k × (t + [Nz≤0]) | Nz² |
| #509 | k × (t + 2 + [Ny≤0]) | Ny² |
| #515 | k × (t + 4 + [Nx≤0]) | Nx² |

[指令核验](file:///F:/dfm-workspace/tools/arena_prt.py#L40)显示三次各取 RGB 和各自的 A² 后加权，最后对标量限幅。单位法线确保三权重相加为 1。六个分区按 +Z、−Z、+Y、−Y、+X、−X 排列。法线某分量过零时区号跳变，该项权重降到零。其余两项如果不变，理想数学结果不会因此发生有限跳变。即使某项权重为零，程序中仍有对应读点。

**非均匀方向算例。** 取 N=(0.48,−0.64,0.60)，t=0.5，按 Z/Y/X 得区号 0/3/4，纵深约 0.08331/0.58319/0.74982，权重 0.36/0.4096/0.2304。假设这三面的 RGB 依次为纯红、纯绿、纯蓝，A 为 0.2/0.5/0.8，则近场 RGB=(0.36,0.4096,0.2304)，标量为 0.36×0.04+0.4096×0.25+0.2304×0.64=0.264256。先混 A 再平方会得到约 0.2126，不能互换。只翻转 Ny 会让第二个读点从 −Y 选到 +Y，权重不变，适合作为定向色块验证。旧单读若固定纹素，则此次翻转对 Nz 衰减项无影响，实测还要排除法线引起的位置变化。

**边界算例。** 用偏移点计算归一化绝对距离 d，令 `b=max(20×max(dx,dy)−9, (20dz−7)/3)`，远场权重为 saturate(b)。横向从 0.45 到 0.50，竖向从 0.35 到 0.50，后者在归一化空间宽三倍。取 d=(0.475,0.10,0.38)，两项为 0.5、0.2，若近场红为 0.36、远场红为 0.10，混合后为 0.23。将 dx 改为 0.5，远场权重已满，仍可能发出采样。[旧帧分支](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/4f00ed494ab028243a78e9376cff728dc14ab0f91060594b2ef6a1187986a81a.glsl#L320) 用 >1.0001，BC #448–450 转半精度后与 1 比较，GLES 用 >1。不要用最终颜色判断是否跳过取样，临界测试应向两边留出精度余量。

**GLES 交叉核对。** 从本机项目库重新读取 [#3660](file:///F:/dfm-workspace/derived/base-1.201.37119.49/material-gles.tsv#L3662)，L191–199 给出 PRTUvOffset、SmoothVolumeSize、GIDistant 等具名参数。L205 的 `0>0.5` 恒假，L207/209/210 选三面，L221 混合 RGB 并把边界权重放入 w。[十支同类程序](file:///F:/dfm-workspace/tools/arena_prt.py#L67) 均含三处读点，材质表 uses 均为 0。它们支持空间公式的解释，无法证明这一 GLES 路径实际绘制，也不能把 BC 的 A² 输出直接套给 GLES。

## 四、沿正文追到 g25，再检验切换假设

以[逐局表](file:///F:/dfm-workspace/reports/Shader-Delta-Chain-g25-89a6505cac8f.tsv#L21)为分母。把 [stages](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-stages.tsv#L3578) 中 `new=1、kind=ps` 的 ref 与 [reads](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-reads.tsv#L13884) 连接，只计 `MobileBasePass_PRTLighting_PackedPRTRadianceTexture`，按 ref 分组。右列从 [links](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-links.tsv#L2449) 取新增搭配，按 VS、PS 正文对去重，允许复用旧 PS。

| 终点与采集标签 | 新 PS 总数 | 新 PS 单读 / 三读 | 新增含 Packed 的搭配 |
|---|---:|---:|---:|
| g20 · 187 总裁区，精致 | 194 | 60 / 44 | 104 |
| g21 · 197 攀升，精致 | 67 | 28 / 0 | 30 |
| g22 · 203 攀升演练，精致 | 5 | 1 / 0 | 1 |
| g23 · 212 攀升演练，标准 | 25 | 0 / 0 | 0 |
| g24 · 222 风暴眼，标准 | 84 | 0 / 8 | 9 |
| g25 · 232 断层，标准 | 24 | 0 / 4 | 4 |

后五局新增 205 支 PS，29 支单读、12 支三读，合计 65 个读点。g24 多出的一对 [r6727](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-links.tsv#L2874) 使用[旧 PS4981](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-reads.tsv#L16539)。g23 没有新增，既可能复用旧程序也可能未绘制。g20 同一局新增两类，g24、g25 标准标签下出现三读。记录写入时间、采集标签、配置列与实绘时间并不等价，不能凭这些数字反推标准档强开三向。

**同一 VS 的反例。** 比对 [g3:r1257](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-stages.tsv#L316)、[g20:r1439](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-stages.tsv#L3607)、[g25:r1439](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-stages.tsv#L4288) 的 sha256 全值相等，均以 a1610a7d 开头。它在 [g3:r1466](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-links.tsv#L206) 配 PS1423，[只读 #406](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-reads.tsv#L1645)。在 [g20:r4408](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-links.tsv#L2474) 配 PS6255，[三读 #291/297/303](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-reads.tsv#L15059)。g25 的 [r4905](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-links.tsv#L2909) 和 [r7060](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-links.tsv#L2930) 又与三读 PS3803、6379 实配。[PS3803](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-reads.tsv#L17017) 和 [PS6379](file:///F:/dfm-workspace/reports/Shader-Delta-Through-g25-89a6505cac8f-reads.tsv#L17081) 连同前两支的 Packed 读点均通向 out_Target0。这排除了从 VS 身份唯一确定方向读法的假设，仍可能受材质、着色排列和资源格式共同约束。

把以上四支 PS 按完整正文带回 232，依次得到 1731、6563、3803、6379。它们与 VS1439 的包装分别是 1813、4443、4905、7060，单读和三读在同一份终态缓存内共存。PS1731 还读材质集合纹理，另三支在所列资源表中没有这一读点。这组反例适合排除 VS 唯一决定读法的说法，不能用来估算只替换方向解码的净收益。

**终态复算。** 在 [232 图形缓存](file:///F:/dfm-workspace/derived/phone-1.201.37119.49-LE2110-20261228/maps-20261229/232_25_late/VulkanPSO_46D343D44CF03760D430FD8573BA2D5C.5143.6060001) 对声明 Packed 的 BC 程序按[正文与实际引用](file:///F:/dfm-workspace/tools/vkpso_compare.py#L156)归并。756 支中 39 支无读点，598 支单读，119 支三读。有效的 623+121 对按 VS 分组，142 支只有单读搭档，14 支只有三读搭档，54 支两者都有。另有 5 支原始 SPIR-V 各一个读点，仅一支能追到输出，未并入 BC。此处计静态指令位置，分支、循环及驱动优化都会改变执行量。

按 [b8b65f9f… 正文](file:///F:/dfm-workspace/reports/Shader-Delta-Eye-20261229.md#L63)追踪 PS6443，187→197→203→212→222→232 的记录号依次为 6443→6564→6573→6614→6774→6816。232 唯一实配 r6705=VS5018+PS6816，原号 r6443 已是链接记录。历史 VS 有 43 行常量，当前搭档 42 行，[颜色运算也不同](file:///F:/dfm-workspace/reports/Shader-Delta-Eye-20261229.md#L65)。因此不能认定 P2H@487 与当前程序是同一材质。

## 五、GR LuxGI 应该怎样测

[GR 5.5.4，CL 1374017](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L2) 的 [Android GI 档](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L488) 依次为关、Low、Mid、High、High。前三级写入每帧安装预算 3/3/6 MiB。[Forward BasePass](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePassRendering.h#L595) 的启用位取自排列，质量宏固定为 0。[Deferred](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileDeferredShadingPass.cpp#L529) 读质量 CVar 后还会[重映射](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileDeferredShadingPass.cpp#L460)。比较前先核实际 pass 和生效排列。

[Low 入口](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/MobileLightingCommon.ush#L977) 仍有“仅天空 SH”的旧注释，但实际调用 GetLuxGISimpleMip1Lighting。有效 scale 下先检查[全局烘焙掩码与 XY 范围](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/LuxIrradianceVolume/LuxGIShared.ush#L2889)，掩码小于 0.5 可提前返回。进入探针区后，[Mip1 硬件采样](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/LuxIrradianceVolume/LuxGIShared.ush#L2744)把 TexelZ 限制在半纹素内侧，分三个 Z 段各读一个 half4，重建 RGB 两带 SH，再以法线做 DotSH 并除以 π。背面与粗糙反射可复用这些系数。[最终权重](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/LuxIrradianceVolume/LuxGIShared.ush#L2926)还受掩码限制。例如掩码 0.7、距离权重 0.8，探针贡献仅 min(0.8,0.4)=0.4。把 GR 三次取样直接缩成一次会丢掉两个颜色通道。

建议按三个互不替代的实验收敛结论，以下未在设备上执行。

1. **方向响应。** 固定位置、天空、曝光和材质，在离线测试排列冻结取样坐标，输入轴向、上述斜法线及其 Y 镜像，保存间接光 RGB、背面与粗糙反射。分别拟合平方权重与 SH 曲线，再恢复法线偏移测漏光。
2. **空间成本。** 固定分辨率和可见几何，沿门洞、薄墙、体积边缘等距取样，记录实际进入体采样分支的像素比例、3D 采样、缓存缺失、GPU pass 时间和亮度跳变。若有一百万次片元调用，40% 进体，单读换三读的理想增量为 80 万个采样请求。过滤、缓存和线程分歧使它不能直接换算为字节或毫秒。
3. **流送峰值。** 同路线冷、热各跑一组，分开记录[每帧安装字节上限](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LuxMobileGI/LuxGIStreamingManager.cpp#L110)、待装页、上传 GPU 时间和 P95/P99 帧时。先固定驻留比较方向重建，再固定 Shader 比较安装预算。只有等待上传与帧时峰值同步变化时，才把流送列为首要优化对象。
