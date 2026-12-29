# GeneBatch 场景自动合批、Runtime Atlas 与 HLOD

[六项总览](DFM-Six.md) · [离线阅读](DFM-Six.html#s1) · [逐笔绘制查询](DFM-Six.html#draws)

**GR 最值得先验证的是在同一可见区域内，让重复几何保留实例化，让材质差异通过顶点索引查表表达。** DFM 的静态构建接口把网格、材质、图集、HLOD 父子关系分开记录。另在 15 份历史 Vulkan 帧中，1,212 次图集绘制有 99 次同时用了多个顶点标签和多个实例，其中一笔用两个标签绘制了 95 个实例。合批评估应同时看提交次数、实例展开面数、被遮挡后仍提交的几何和纹理驻留。仅凭图块数无法反推出节省了多少次绘制。

本文的 **DFM 静态证据** 来自国服 Android `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。**本机历史帧版本未知**。两组证据可以对照设计，缺少同版构建结果到事件的映射，不能把下文每笔图集绘制都认定为 GeneBatch 产物。

## 1　离线构建决定哪些东西能够一起画

[项目入口](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L188)指向 GeneBatchDFMDefault 和自动创建方法，Android 在启用平台中，分析平台有 Android_ETC2。大、中、小件的默认网格边长分别为 12,800、6,400、6,400，引入地标后还有 25,600。**分析平台名不能确定交付纹理格式**。下文旧帧有实际 ASTC 绑定。

按反射接口的输入输出可以重建以下数据流。箭头表示数据依赖，蓝图调用次序和各关卡实际选择仍待验证。

```text
网格键 + 组件、LOD、分段、材质 → 过滤与分组 → 可合并表 / 失败对及原因
                                      ├→ HLOD 结果、实例组、合并分段
                                      └→ 材质参数、图集区域、贴图来源
二者 + 质量参数 → 运行时数据表 → POI 组件、代理、HLOD 父子引用
```

- [过滤入口](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatchBlueprintGlue.hpp#L212)可以分别检查移动性、复制、网格标签、材质及局部光烘焙。[输入组件](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L2418)还带层、网格、包围盒、投影标志和能否聚类 ISM。通用设置指向 AllowAnalyzeMaterials，但[引用清单](file:///F:/dfm-workspace/derived/asset-references-1.201.37119.49.tsv#L1211)只有路径命中，同名对象计数为零，无法列出实际获准材质。
- [分析接口](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatchBlueprintGlue.hpp#L557)接收代数、个体数和能否合并的分段表。[通用配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L2)填 100、10，[目标枚举](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L184)列出顶点、绘制、实例、包围盒体积和图集分辨率。可据此推断会比较多种成本，不能确定搜索算子、权重，或认定做了 1,000 次完整烘焙。[结果行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L2104)里的 EstimateDrawCall 是估计值。
- [HLOD 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L408)分别保存父 GUID、是否用 ISM、合并网格及分段组 GUID。[运行时表生成](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatchBlueprintGlue.hpp#L407)接收图集、HLOD、最终分段和 Quality。[POI 数据](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatchRuntime.hpp#L118)持有网格、代理输入、组件、图集、父子表。[合并输入](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1778)仍保留源网格序号、LOD、分段、变换、本地材质号和光照图缩放偏移。因此一个离线组可包含多个分段，之后还会遇到不同通道和可见性选择。
- [完整构建与仅分析](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L321)有可复核的差异。前者开 PVS 和复制 LightMap，另配 ProfilingMethod、大件与近距大件的 LQ_Ignore。后者关两项，且把 HQPCG 的源层、HQ、LQ 从同一层级串拆成三个字符串。分析结果与正式包的层对应及内存需另核。相邻的 [GridProxy](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldEditorSettings.ini#L319) 设置了 2048 图集、代理网格和纹理打包，其参数不能套给 GeneBatch。

## 2　聚类、减面和 HLOD 的三个边界

**空间与顶点。** 将 [DefaultGeneBatchSettings.ini](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L1) 每条 `LODSettings=` 按 `(HLODIndex=` 切开，10 条共 37 项，全部显式开启 `bClusterISM`、关闭跨网格和跨层。通用段另列成本最低 LOD 的单网格顶点门槛 3,000、格内全部实例顶点门槛 8,000。下表节选[通用第 6 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L6)，全部单位为顶点或引擎距离单位。期望值和上限是[不同字段](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1156)。

| 标签 | 层号 / 父号 | 期望顶点 / 范围 | MinLODIndex / MipIndex / 图集键 | 关键约束 |
|---|---|---|---|---|
| H0 | 0 / 未列 | 30,000 / 12,800 | 0 / 未列 / 未列 | ISM 最少 2，累计 2,500，单 LOD 可合并上限 65,535 |
| Big_H1 | 1 / 0 | 100,000 / 25,600 | 99 / 2 / 1 | 覆盖基础材质，忽略 AO 光照图，DrawDistances 填 12,800 |
| Mid_H1 Small_LQ Room_LQ | 1 / 0 | 100,000 / 25,600 | 1 / 1 / 2 | 排除 `*/Runtime/Room/*_Decorations*` |
| Big_LQ | 2 / 0 | 9,000 / 25,600 | 1 / 1 / 2 | MaxVertexCount 和单 LOD 可合并上限也填 9,000 |

H0 的两项减面条件按「相对首 LOD 允许偏移、顶点数、比例」写成 (4,400,0.5)、(3,800,0.5)，Decorations_H0 改成偏移 3、2。Big_H1 的 12,000 / 8,000 / 5,000 / 3,000 对应 0.2 / 0.3 / 0.4 / 0.5。Big_LQ 把末项换成 1,000，四项偏移均为 2。以上 BoundHeight 均为 45。**Big_LQ 有 12,000 的条件和 9,000 的上限同时存在**，应检查减面前后各用哪一份顶点数。[条件结构](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1356)没有给出比较方向、命中次序或保留率语义，不能直接乘比例，99 的特殊含义也未确认。

**材质与玩法。** [白名单结构](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L2604)细分静态开关、参数层、纹理参数正则、图集通道和数值偏移。[聚类配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L2690)允许按范围映射或步长处理，[保存模式](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L243)有中位数和重置默认值。[失败原因](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L217)分别列出投影、网格、图集、通道、基础材质、数值参数数量、包围与顶点。可见即使纹理能装入同一张图，其他约束仍可能拆批。

| 配置对照 | 本次逐项核对结果 |
|---|---|
| [爆破](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L16)、[SOL](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L20)、[SafeHouse](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L79) | 分别列 5、6、4 项。仅 SOL 列 Big_H1。SafeHouse 把 Landmark 放进 H0 白名单。SOL 的 6 项中 5 项显式保留 Rocks 原网格，Big_H1 未列该覆盖。 |
| [Theme-SOL](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L46) 对 [Theme-MP](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L58)，[LQ-SOL](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L67) 对 [LQ-MP](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L77) | 两对各从 SOL 行去掉两处 `UseOriginalMesh_MeshGroupOverride=(("Rocks", True)),` 后与对应 MP 行逐字符一致。两条 LQ 的两个标签均关网格及材质烘焙，Big_LQ 参数聚类级别均为 1，M_General_Rock 单列为 2。几何复用与参数聚类可以分别配置。 |
| [IceLand](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L84) | 三个远景或低配项未显式列减面条件。Landmark_H0 仍写图集键 3，图集组仅显式列三项，通用段有四项。缺少键解析与继承结果，不能断言越界或实际分组。 |

**加载与替换。** 通用 Big_H1、Big_LQ 共享父级 0。[HQ 大件](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L121)和 [LQ 大件](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L141)加载距离都写 12,800，LOD0/1 为 25,600 / 102,400，两者的 LOD0Layer 都指向 HQ 大件 H1，LLQ 则另指自己的 H1。[独立 H1 定义](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L137)还写了 `bClient=False`。这几列无法拼成一条按层号递增的客户端切换时间线。合并后的 [HLOD 组件](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatchRuntime.hpp#L173)保留 SubBounds、CullingScreenSizes 与子可见性关联，具备记录局部可见性的条件，实际能裁掉多少分段仍需观察提交。

## 3　Runtime Atlas 从装箱成本到像素 Mip

### 静态端能算出什么

[图集结构](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1832)同时保留 POTBoundingResolution、BoundingResolution、NetResolution 和 Regions。[区域](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1874)另外保存位置、分辨率、源纹理及 SourceMipIndex。用本版离线 `native --no-cache` 从[两个反射入口](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L2847)跟到直接调用，得到比字段名更明确的面积算法。

| 问题 | 本版原生证据与复算 |
|---|---|
| 总面积分母取哪一组尺寸 | GetTotalResolution 在 `0x8A27968` 调 `0x8A1347C`，从 Map 偏移 0 读两个 32 位数相乘，取 POTBoundingResolution.X × Y。 |
| 占用面积是否去重 | GetOccupiedResolution 在 `0x8A2786C` 调 `0x8A133D0`，取 +0x18 的数组和 +0x20 的数量，每项跨 0x50 字节，对 +8、+12 的 Resolution 分量乘加，空表返回 0。循环不读 Location，故不做矩形求并。 |

假设 POT 包围为 2,048²，内含一块 1,024² 和两块 512²，按两函数结果相除为 1,572,864 / 4,194,304 = **37.5%**。这是自算的装箱指标。即使两个区域坐标重叠，求和仍会计两次。该比例不能给出屏幕覆盖率、压缩后字节数或本版选择烘焙方式的阈值。

[烘焙枚举](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L275)中 1 为 RuntimeBake、2 为 EditorBake。AtlasBakeMethod、MeshBakeMethod 的原生反射入口分别在 `0x8A27750`、`0x8A27B94` 向结果写 2，但[两者允许蓝图覆盖](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L2841)。通用四组中，近景、低配近景、地标显式填 4096。中远景和低配近景指定 ASTC 8×8、忽略各向异性。HLOD 项的 MipIndex、区域 SourceMipIndex、视图 base_mip 与像素采样 LOD 处在不同阶段。

[顶点工厂记录](file:///F:/dfm-workspace/reports/Shader-Factories-20261228.tsv#L62)可见 `TEXTURE_ATLAS_VERTEX_ON=1` 的设置点。`r.UseGeneBatchMeshComponents` 原生注册点 `0x8A66E94` 传入 0，项目 [RendererSettings](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L570) 填 0、[ConsoleVariables](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1186) 填 1。[r.RuntimeAtlasMipHD](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1219) 配置为 1，当前注册索引未命中该键。仅凭这些静态记录，不能确认运行时值或旧帧的 Mip 策略。

### 旧帧实参如何落到一个图块

以投影遮罩 [J3H@173](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L538) 为例。[顶点程序](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/9a319f69e633534885aec337a5f12f0a31a10e0612c6a363e57a77ced52aa0a6.glsl#L167)取 `a=round(ATTRIBUTE3.w×255)`。在[历史状态](file:///F:/dfm-workspace/derived/techniques/states-3692fd8c45dc1436057d97f4f5f652e16017d4861fd61213993e8a386c7c4f26.json#L1)的 `J3H → atlas → 173 → colors` 中，528 个索引均对应 a=1。先在 `vu_h[19+floor(a/4)][a%4]` 取第一表的 y 分量，解出的两个选择字节为 1 和 0。该槽用低字节 1，再选[第二表](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/9a319f69e633534885aec337a5f12f0a31a10e0612c6a363e57a77ced52aa0a6.glsl#L196)的 `vu_h[211].y`，传到 TEXCOORD14.z 的值取整为 13,187。其他槽可选另一张表或另一字节。

[像素程序](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/136883525905d3f4c1ec3bbcecf0e93a86cd797d9f01737963b197aaf928489d.glsl#L23)按三个 5 位字段还原 `x=(p>>10)&31`、`y=(p>>5)&31`、`w=(p&31)+1`。代入 `13,187=12×1024+28×32+3`，原点 (12,28)/32，边长 `s=4/32`。[实际视图](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L5216)宽 2048，图块为 256×256，左上格对应 (768,1792) 像素。下面按[采样指令](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/136883525905d3f4c1ec3bbcecf0e93a86cd797d9f01737963b197aaf928489d.glsl#L38)化简，U 是宽度常量。

```text
dx = dFdx(uv)                       dy = dFdy(uv)
t  = 1 / (U × s)                    ρ  = max(length(dx), length(dy))
b  = clamp(ρ, t, min(8 × t, 0.5))
q  = (x,y)/32 + s × (fract(uv) × (1 − 2b) + b)
mask = textureGrad(T2, q, s × dx, s × dy).z
```

遮罩小于约 0.3333 时丢弃。这里 U=2048，内缩每侧 1 至 8 个基准图素。导数取自折回前的 UV，传给采样器时乘 s，未乘内缩系数。据此推断，这样可以避免 0.99 跨到 1.01 时，折回差值 −0.98 把本来 0.02 的足迹放大 49 倍。实际选级还受采样器和屏幕导数影响。

### 宽度差异不能直接换成跳过的 Mip 数

按帧、事件、槽名和 view 对接 [Frame-Bindings](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L1)，再按帧和 sampler 接 [Frame-Samplers](file:///F:/dfm-workspace/reports/Frame-Samplers-20261228.tsv#L1)。3,038 条图集绑定全部从 mip 0 开始，缩小与放大均 LINEAR，级间 NEAREST，偏移为 0。1,688 条启用各向异性且上限 4，另 1,350 条关闭。U / 视图宽度为 1、2、4、8 的分别有 2,295、650、40、32 条，另 21 条 U=0 且绑定 1×1 图，排除出正常内缩计算。这里按绑定次数计数，同一视图可在不同绘制中重复出现。

- [J1H@166](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L4) 两槽 U=1024，s=0.5，[实际宽 128、共 7 级](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L133)，[采样器](file:///F:/dfm-workspace/reports/Frame-Samplers-20261228.tsv#L4)关闭各向异性。按[该笔 PS](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/68a5eee598414fdb5909969adc78abf722eec0ecf57d00e0ec482831acb80dfe.glsl#L100)，每侧内缩换算到绑定图为 `128×0.5×[1/512,8/512]=[0.125,1]` 图素。假设未折回足迹为 1/16，等向近似 `log₂(128×0.5/16)=2`，误用 U 会得到 5。此处只演示估算，未读到逐像素导数。
- 排除零宽后，172 笔在同次绘制中出现不同宽比。[J1H@298](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L21) 三槽比例为 2、2、1，[绑定](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L469)都是 2048 宽，级数为 9、9、10。用一个全局偏移解释这三槽会遗漏差异。

## 4　按实绘重算合批与反例

从 [Shader-Atlas](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L1) 出发，用 [colors 的提取约定](file:///F:/dfm-workspace/tools/tech_sample.py#L75)与[表选择规则](file:///F:/dfm-workspace/tools/tech_atlas.py#L204)复算。每个标签取 `codes[byte][(table_row−lookup_row)/64−1]`，按上节公式解码，按格子累计索引数除以 3。3,038 行 cells 全部一致，原始状态记录的混标签三角形为零。再按 `(code,eid)` 去重，与[实绘表](file:///F:/dfm-workspace/reports/Shader-Events-20261228.tsv#L1)核对 VS、PS、索引数 n 和实例数。多槽同一次绘制只计一次。

| 顶点 W 标签 | 实例数 | 绘制数 | n/3 合计 | n/3 × 实例数合计 |
|---|---:|---:|---:|---:|
| 单 | 1 | 440 | 256,589 | 256,589 |
| 单 | 大于 1 | 252 | 16,986 | 130,674 |
| 多 | 1 | 421 | 736,674 | 736,674 |
| 多 | 大于 1 | 99 | 30,287 | 178,260 |
| 合计 | | 1,212 | 1,040,536 | 1,302,197 |

**多标签与多实例能在一次绘制中共存。** [P2H@739](file:///F:/dfm-workspace/reports/Shader-Events-20261228.tsv#L2243) 一次提交 222 个索引、95 实例，即 7,030 面。状态中标签 45、46 分别出现 192、30 次。[VS](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/7c9a1d6de3baf56a05e6eecab1ca53b1bff69d69cdffd56509e24b467ec9a194.glsl#L378)查第一表下标 49 的 y、z 分量，第二表 x、y 输出分别来自基址 102、166。[PS](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/76406a6d4dc35a9d4c4fd8ff93e3f1a535ea4604d4a4a84d0b798caa6af8abb2.glsl#L84)的槽 0 读 y，槽 1 读 x。两个整数 29,313 和 31,361 解为 (28,20,2) 和 (30,20,2)。[两槽](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L1686)的两格面数依次是 10 / 64 和 64 / 10，且[图像不同](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L19796)。把两槽同坐标当成同一材质，或把槽数再乘到面数上，都会算错。

**标签也不能代替材质或物件身份。** [P1H@658](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L1230) 的标签 1 和 7 分别覆盖 96、72 面，低字节选择器都为 1，三个槽各自都只有一个图块。相反，[J1H@369](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L75) 单实例可有 33 个标签，[J4H@209](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L973) 单标签可有 165 个实例。另有 10 笔标为 instance 却只提交一个实例，如 [J2H@420](file:///F:/dfm-workspace/reports/Shader-Events-20261228.tsv#L425)。跨通道也会误配，J3H@173 和 [@1344](file:///F:/dfm-workspace/reports/Shader-Atlas-20261228.tsv#L910) 复用同一视图同一格，变换后的范围却沿 X [相隔 10,093.01](file:///F:/dfm-workspace/reports/Shader-AtlasGaps-20261228.tsv#L2) 个单位。

只取 `role=base` 剩 1,204 笔，共 3,018 个图集槽位、展开 1,301,124 面，另有 6 笔后段混合、2 笔投影遮罩。按 PS 的非空图像绑定精确匹配 [PackedPRTRadianceTexture](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L19793) 和 [LightMapTexture](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L468)，分别命中 331、615 笔，交集 0，另 258 笔未命中这两个名字。**99 笔多标签多实例全部在 base，三组分别占 47、42、10 笔，展开 72,374、84,304、21,582 面。** 两种光照路径下都能观察到这种组合。未命中两名仍可能有其他光照，绑定共现无法证明跨光照类型可以合为一批。

## 5　GR 先查已有路径，再做三组对照

本机 [GR 5.5.4](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L1) 为 ++GR+DevTest，CL 1374017。[ExMeshMergeUtilities](file:///D:/GR_DevTest/S1Game/Plugins/GameFeatures/ExMeshMergeUtilities/Source/ExMeshMergeUtilities/Private/ExMeshMergeUtilities.cpp#L2655) 在 SVT 分支写顶点 A=UniformIndex，数组分支写 B=Texture2DLayer。[材质编译器](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Materials/HLSLMaterialTranslator.cpp#L5737)已按 UniformIndex、参数块大小和偏移取集合向量。先查现有材质是否占用 A/B、生成的 Shader 如何读取它们，不能直接覆写。另一条 [HLOD 构建路径](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/HLOD/HLODBuilder.cpp#L251)把 MeshSection 回落到 Instancing，[实例聚合](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/HLOD/HLODBuilder.cpp#L227)按组件描述符哈希分组。[动态合批分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshDrawCommands.cpp#L653)还检查相邻状态桶、PrimitiveId 流和单实例前提，不能把这三处计成同一项收益。

建议在 GR 固定同一组重复楼体、同一套材质与相机轨迹，按以下顺序实测。保留原加载距离，记录[移动端远景组倍率](file:///D:/GR_DevTest/S1Game/Source/S1BRGame/Game/S1HLODGridScale.cpp#L21)，分开比较落地与滑翔。每组预热后重复三遍，分别报告中位数和 P95。

1. **原始组件与同格 ISM**。保持 LOD 和材质一致，分别统计源组件、产出分段、实例数、BasePass 与阴影实际 Draw、渲染线程提交时间。用 `索引数÷3×实例数` 对齐展开面数。
2. **固定几何，增加材质合并**。逐槽采集标签、查表结果、视图尺寸、级数和采样器，检查 UV 跨整数、斜视、细栏杆投影和缩小驻留宽度后的渗色。另报图集填充率、实际驻留字节、上传峰值和 GPU 通道时间。
3. **固定材质，改变簇与 HLOD**。用开阔街口、门洞遮挡、远近切换三段比较同格整簇与按可见区域拆簇。若 Draw 降而遮挡段展开面数和 GPU 时间上升，先缩小簇并复查子包围剔除。只有可见质量、驻留和时延一起过关，才扩大范围。

以上为 GR 验证方案。本次只读离线资料，未执行构建或设备测试，缺少同场景开关前后的原始基线，不能给出净省 Draw、毫秒或显存比例。
