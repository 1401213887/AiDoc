# DFM 移动端大气散射与顶点雾深度复算

**唯一验证短语：静态计数与历史实绑闭环**

## 0. 结论摘要

- DFM 的移动端大气路径由一组共享 LUT 生成器、相机 Air Perspective（AP）体积生成器、静态全局天空排列和 MobileBasePass 顶点雾消费者组成。LUT 生成器包括 Transmittance、Multi-Scattered Luminance、SkyView、Distant Sky Light。相机 AP 由 `FRenderCameraAerialPerspectiveVolumeCS` 写入三维体积，顶点雾同时读取 AP 和 Distant LUT，高度雾、AP、材质光照、预曝光与 HDR-Lite 的次序可从静态 GLES 原件逐条复算。
- 15 份未知版本历史抓帧中的 AP dispatch 全部使用同一模块 `d7af5fe1…`。J1/J2/J3/J4 与 P1/P2/P3/P4 的有效 UBO 分成两套，地表半径、顶半径、Rayleigh 系数、臭氧参数、太阳方向和光色均不同。J 的臭氧吸收层在地球类 60 km 壳层内有实际作用，P 的合法 0–10 km 大气内臭氧恒为 0。
- Transmittance 实存 RGBA8 与 f32 CPU 复算在 J1H/P1H 分别达到 49,114/49,152 和 49,056/49,152 个 RGB 标量完全一致。Multi-Scattered LUT 与解析上下方向分支、N=15、有效地面反照率反算值和 RGBA16F 打包相符。AP 的 15 帧初始体积多数与当前 UBO 模型接近，P2/P3/P4 的局部或大片偏差、量化误差和 H/L 初态关系共同支持“捕获边界处为旧缓存”，但缺少 dispatch 后读回，不能据此判当前 GPU 输出错误。
- 静态项目 GLES 中，SkyAtmosphere 每端有 30 个真实 PS、2 个 Debug PS 和 1 个 VS，共 33 个排列。六个排列位的资源读取、透射静态调用点和 luminance scaling/discard 语义逐项通过不变量。MobileBasePass 顶点雾把高度雾与 AP 做 front-to-back 合成，AP RGB 先乘 `View_OneOverPreExposure`，合成结果在 PS 中乘 `lit * alpha + inscatter` 后整体进入 `View_PreExposure` 和 HDR-Lite。
- 历史帧侧共有 2,450 笔与顶点雾 AP/Distant 绑定有关的 draw，其中 2,422 笔同时绑定两者，全部事件有 VS/PS stage link。普通路径用 `out_TEXCOORD7` 传递四项雾结果，两个 CDLOD 地形 VS 与六个 PS 把相同结果拆到 `TEXCOORD2/3` 和 `COLOR3` 后重组。`View_CameraAerialPerspectiveVolume`、`View_DistantSkyLightLutTexture` 和唯一一笔直接透射材质消费均已核到真实资源。15 帧 named bindings 中没有 `View_SkyViewLutTexture`，其运行格式与执行实例仍是外部证据缺口。
- 性能证据限于静态源码/指令计数、工作分组启动包络和历史调用次数。15 次 AP dispatch 每次 4,096 invocations，每体素静态样本上界 `[1,2,3,4]`，全活单次最多 10,240 次 sample-iteration。输入没有 GPU timestamp 或 counters，因此不能给出真实耗时、吞吐或实际执行样本数。
- 当前 GR 5.5.4 CL 1374017 与 DFM 的大气介质、相函数、二次深度分布和 LUT 基本设计同源。GR 只用于对照。移动全局天空编译、Distant 资源类型、LUT 缓存、AP 近端淡入、雾与预曝光合成位置、默认参数都有源码差异，不能拿 GR 当前实现覆盖 DFM 的静态包或历史实绑。

## 1. 证据层、版本与复算边界

| 证据层 | 标识与范围 | 能证明什么 | 不能直接证明什么 |
| --- | --- | --- | --- |
| 静态项目包 | `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`，Android 包内 GLES/配置 | 同版全局 GLES 原件、材料 shader、配置层、资源声明和静态启动包络 | 历史 15 帧的同版身份、特定地图实际执行、真机耗时 |
| 静态索引 | `index/dfm.db`、`index/render.db`、包解析产物、项目材料库 | shader 排列、SHA-1/文件哈希、静态指令/环/资源访问计数、配置原文 | GPU 机器码字节数、动态执行次数、帧耗时 |
| 历史抓帧 | J1H/J1L/J2H/J2L/J3H/J4H/J4L/P1H/P1L/P2H/P2L/P3H/P3L/P4H/P4L，共 15 份本地 RenderDoc，版本未知 | 捕获帧内真实绑定、dispatch/draw 参数、资源格式尺寸、初始资源内容、反射和反编译指令 | 与静态包的版本等同、RenderDoc 初始图等于该 dispatch 输出、没有 timestamp 时的耗时 |
| 历史资源初始内容 | `frames.db` 与 `frames_atmosphere_raw.json` 的 `initial_image_*` | 捕获起点缓存状态、H/L 初态关系、对候选模型作有限误差和反事实检验 | dispatch 后像素、上一帧 UBO、最终画面或硬件错误定责 |
| PerfGear/GPM 静态表 | `AndroidDFMPerfGearSettings.json`、`AndroidGPMLevelFeature.json` | 配置行存在、档位值和开关元数据 | 真机某帧实际应用、最终 CVar 回读、缓存是否命中 |
| GR 当前源码 | `UE5EA/Engine`，5.5.4 CL 1374017，`++GR+DevTest` | GR 当前实现的只读参照与可证伪验证方案 | DFM 实现或历史运行值 |

15 份抓帧中每个 frame 的初始资源、绑定和错误模型结果都在题录 JSON 中保留。所有 CPU 模型均是由实绑反编译 GLES 或静态具名 uniform 原件转写的对照模型。CPU f32/f64 结果用于检验数值敏感性和区分候选常量，不代表目标 GPU 的 FMA、舍入或位级执行。

## 2. 参数写入链与 J/P 两套有效 UBO

### 2.1 同版与跨版字段的取法

历史 AP dispatch 的 UBO 是匿名 packed 结构。按 `d7af5fe1…glsl` 的真实 uniform 访问位置回填为语义字段，再对各帧原始 binary32 字段求哈希。J1H/J1L/J2H/J2L/J3H/J4H/J4L 七帧字段哈希一致，为 `f7ed9d30483e1689d80193e4843e5f5a264892bf534a288717079b71d08ba6f0`。P1H/P1L/P2H/P2L/P3H/P3L/P4H/P4L 八帧一致，为 `6d79ac6d51f011eb5e288c98b7468f7f67cc52098e9678e3a19761464b2ff8e9`。这证明抓帧内 AP 调度使用两套稳定数值，不能单凭组名前缀推断地图或画质来源。

| 语义参数 | J-profile 原始值 | P-profile 原始值 | 说明 |
| --- | ---: | ---: | --- |
| BottomRadius km | 6360.0 | 7000.0 | 地表球半径 |
| TopRadius km | 6420.0 | 7010.0 | 顶球半径，壳层厚 60/10 km |
| StartDepth km | 0.5 | 0.5 | AP 起始深度，与静态配置 0.5 一致 |
| RayleighDensityExpScale /km | -0.125 | -0.125 | 尺度高度 8 km |
| RayleighScattering R | 0.0005153008 | 0.0041574268 | 蓝端更强 |
| RayleighScattering G | 0.0009041927 | 0.0077102147 |  |
| RayleighScattering B | 0.0012067598 | 0.0223539863 |  |
| MieScattering RGB | 0.003996 均一 | 0.003996 均一 | 三项相同 |
| MieDensityExpScale /km | -0.8333333 | -0.8333333 | 尺度高度约 1.2 km |
| MieExtinction RGB | 0.00444 均一 | 0.00444 均一 | 消光含散射与吸收 |
| MieAnisotropy g | 0.8000000119 | 0.8000000119 | binary32 的 0.8 |
| Ozone layer width km | 46.2857132 | 25.0 | 分段选择阈值 |
| Ozone d0 linear / km⁻¹ | 0.21838142 | 0.06666667 | 第一段斜率 |
| Ozone d0 const | -9.10793972 | -0.66666675 | 第一段截距 |
| Ozone d1 linear / km⁻¹ | -0.21838142 | -0.06666667 | 第二段斜率 |
| Ozone d1 const | 11.10793972 | 2.66666675 | 第二段截距 |
| Ozone extinction R | 0.0018810000 | 0.0006500002 | 见 2.3 的层范围 |
| Ozone extinction G | 0.0010102964 | 0.0018810000 |  |
| Ozone extinction B | 0.0004787879 | 0.0000850005 |  |
| Volume size X/Y | 32 / 32 | 32 / 32 |  |
| Volume reciprocal | 0.03125 / 0.03125 | 0.03125 / 0.03125 | `1/32` |
| Depth resolution / inverse | 4 / 0.25 | 4 / 0.25 | 四个深度片 |
| Slice length km | 24 | 24 | 二次分布总长 |
| Samples per slice | 1 | 1 |  |
| Sun direction xyz | 0.73575956, 0.26309550, 0.62405014 | -0.84498352, -0.24911028, 0.47323039 | 两套光照姿态不同 |
| Atmosphere light color RGB | 3.00000024, 2.73929596, 2.25882673 | 1.6, 1.6, 1.6 | J 为有色，P 为中性 |

### 2.2 读取顺序的经验修正

反编译原件 `d7af…glsl` L508–520 给出密度与介质的实际计算顺序。臭氧两项在指令中使用常数索引 `cu_h[10..13]`，不能按人类可读字段命名顺序猜测。早期把 d0/d1 对应反会令 J 图产生约 17 灰阶偏差，按真实指令交换后恢复到远小于半浮 ULP 的主体误差。该修正是脚本保留反例和最终取值的原因。

### 2.3 介质、消光与臭氧

对高度 `h = max(0, |P|-BottomRadius)`，反编译 AP、静态具名生成器和 GR 同源代码都表现出一致的三项结构。

```text
scatter(h) = exp(MieScale*h) * MieScatter
           + exp(RayScale*h) * RayleighScatter

extinction(h) = exp(MieScale*h) * MieExtinction
              + exp(RayScale*h) * RayleighScatter
              + ozoneDensity(h) * OzoneExtinction

ozoneDensity(h) = h < width
                ? clamp(d0_linear*h + d0_const, 0, 1)
                : clamp(d1_linear*h + d1_const, 0, 1)
```

J 的 d0 在约 41.70656885 km 达到 0，在 46.2857132 km 达到 1。d1 从该宽度后为 1，下降至约 50.86485715 km 的 0。因此活跃 tent 约为 41.70657–50.86486 km。400,001 点 f32 网格最大密度 `0.99998665`，差异来自网格与 binary32 运算。

P 的分支宽度为 25 km。d0 的零根为 `10.00000067 km`，刚高于 top 的 10 km。`h < 25` 时只可能走 d0，合法 0–10 km 内其原始线性式始终为负，clamp 到 0。d1 只在 `h >= 25` 才选择，已超出顶球。400,001 点合法范围网格最大值为 0。故 P-profile 的臭氧消光在有效大气内不贡献吸收，不能把表中的非零 RGB 系数误读为有实际臭氧层。

### 2.4 相函数与数值比例

```text
Rayleigh(mu) = 3/(16*pi) * (1 + mu^2)
MieHG(mu,g)  = (1-g^2) / (4*pi*(1+g^2-2*g*mu)^(3/2))
Isotropic    = 1/(4*pi) = 0.07957747…
```

`d7af…glsl` L473–480 的 Mie 分母为 `4*pi*(1+g²-2gμ)^(3/2)`，其中 `μ=dot(sunDir,radialDir)`。g 取实绑 binary32 的 `0.8000000119`。

| μ | Rayleigh | Mie HG g=0.8 |
| ---: | ---: | ---: |
| -1.0 | 0.1193662073 | 0.0049121896 |
| -0.8 | 0.0978802900 | 0.0057414073 |
| -0.5 | 0.0746038796 | 0.0075163656 |
| 0.0 | 0.0596831037 | 0.0136403924 |
| 0.5 | 0.0746038796 | 0.0372112028 |
| 0.8 | 0.0978802900 | 0.1326291192 |
| 1.0 | 0.1193662073 | 3.5809862196 |

Mie HG 的前向/后向比为 `3.5809862196 / 0.0049121896 = 729`。此前口头速算出现的 27 已排除，固化脚本与结果一直为 729。高度 0 处把 Rayleigh/Mie 的 RGB 散射系数一起计入后，前向/后向比如下。

| Profile | R | G | B |
| --- | ---: | ---: | ---: |
| J | 177.12 | 113.03 | 88.31 |
| P | 28.70 | 16.20 | 6.32 |

J 的 Rayleigh 系数更小，前向加权比更偏 Mie。P 的 Rayleigh 蓝端更强，前向/后向比更低且分色明显。各向同性 `1/(4π)` 用于 MultiScatter 解析分支、DistantSkyLightLUT 和 AP 模型中的 Multi 项。

## 3. 几何边界、路径与坐标精度

### 3.1 球射线和 cap

模型中的 `path_inside_atmosphere` 按生成器最近的合法根分支计算球壳内路径。外顶球起点先求内向顶球交点，裁到顶球边界；AP 再把起点沿径向内移 `0.001 km` 处理顶外进入。AP 自身对 `r <= bottom` 或顶外且无内向顶交点的起点清为 `RGB=0, alpha=1`，该清黑规则与通用几何 helper 分开。采样时太阳可见性判断还会把点沿径向向内移 `0.001 km`，再测该偏移原点是否被底球遮挡，命中则太阳项为 0。

路径 cap 为 `9,000,000 km`。J 顶球直径 `12,840 km`，余量 `8,987,160 km`，cap/直径 `700.93`。P 顶球直径 `14,020 km`，余量 `8,985,980 km`，cap/直径 `641.94`。任何留在顶球内的弦长都不超过直径，顶外起点又会裁到内向交点，故该 cap 对合法球内弦长不构成数值限制。

### 3.2 极端高度与方向

`verify_boundaries.py` 对两套半径检查了 bottom/top ±1 m、恰好落在 bottom/top、top+100 km 的内向与外向射线。代表值如下，完整 2×11 项在 `results-boundaries.json.geometry`。

| J 案例 | 原点半径 km | 方向 z | 球内路径 km | 意义 |
| --- | ---: | ---: | ---: | --- |
| bottom-1m 向外 | 6359.999 | +1 | 0.001 | 最近正根落回底球表面 |
| bottom+1m 向内 | 6360.001 | -1 | 0.001 | 立即撞底球 |
| bottom+1m 向外 | 6360.001 | +1 | 59.999 | 穿出顶球 |
| top-1m 向外 | 6419.999 | +1 | 0.001 | 到顶球表面 |
| top+1m 向内 | 6420.001 | -1 | 0.001 | 进入顶球 |
| top+100km 向内 | 6520 | -1 | 100 | 从顶外交点裁入 |
| top+100km 向外 | 6520 | +1 | 0 | 不进入大气 |

P 的对应 shell 厚 10 km。例如 bottom+1m 向外为 9.999 km，top+100km 向内为 100 km。精确落在底球表面且向外时 helper 的路径为 0，AP 则按起点 `r <= bottom` 单独清黑。精确落在顶球且向外同样无有效体积贡献。

### 3.3 存储精度与计算的精度下限

| 半径 km | f32 邻值间隔 km | f32 间隔 m | f16 间隔 km | f16 最近值 km | f16 误差 km |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6360 | 0.00048828125 | 0.48828125 | 4 | 6360 | 0 |
| 6420 | 0.00048828125 | 0.48828125 | 4 | 6420 | 0 |
| 7000 | 0.00048828125 | 0.48828125 | 4 | 7000 | 0 |
| 7010 | 0.00048828125 | 0.48828125 | 4 | 7008 | -2 |

四个数量级处的 f32 ULP 都是约 0.488 m。把半径、原点和差分简单存成 half 会在 7010 km 引入 -2 km，足以改变 10 km 壳层的大比例。LUT 像素可存 RGBA16F，不代表几何半径可在 half 中计算。历史 `d7af` 的槽位按 f32 解码，实际 camera sky origin 在 J 约 6360.201171875 km，P1/P2 约 7000.201171875 km，P3 为 7000.22607421875 km，P4 为 7000.22119140625 km，显示调度端已量化到 f32 网格。

CPU f32 朴素球二次式反例以 `origin=(R+h,0,0)`、`direction=(-sinβ,cosβ,0)`、`h=0.201024 km`、`β=acos(R/(R+h))+δ`，使用 `b²-4ac` 判别式。δ 为正表示越过几何切线向内。

| δ rad | 几何/f64 命中 | 四半径 f32 朴素式 | f32 弦宽误差 vs f64 |
| ---: | --- | --- | --- |
| `+1e-6` | 命中，f64 判别式约 +2.9…+3.0 | R6360/6420/7000/7010 全 miss | 无法给出根 |
| `+1e-5` | 命中 | 四者命中 | R6360 -1.33098 km，R6420 -1.25413 km，R7000 -0.63223 km，R7010 -0.62291 km |

这说明近地平线时把大数平方后再相减的朴素实现会在毫弧度小数千分之一的尺度损失分类与弦宽。它只证明 CPU binary32 算法的敏感性，具体 GPU 是否用 FMA、稳定根式或更高内部精度需目标机器码或实测，不能由此判 DFM GPU 失效。

## 4. LUT 生成器、采样公式与资源读写

### 4.1 静态生成器与启动包络

以下 GLES 编号来自静态包全局 GLSL，VK 为同排列的另一端对照。`glsl_bytes` 是反编译源码字节，`loops` 是后端静态控制流环数，`sample/fetch/read/write` 是静态指令个数，均非动态执行或耗时。

| 生成器 | GLES PIDs | VK 对照 | local size | 目标配置/历史实绑 | 每线程一输出的静态启动包络 |
| --- | --- | --- | --- | --- | --- |
| `FRenderTransmittanceLutCS` | 2086 | 540 | 8×8×1 | 256×64 RGBA8，历史 CS 实绑 256×64 RGBA8 | 32×8×1 groups，16,384 invocations |
| `FRenderMultiScatteredLuminanceLutCS` | 882 解析、644 球采样 | 813、3082 | 8×8×1 | 32×32 RGBA16F，历史 CS 实绑同形 | 4×4×1 groups，1,024 invocations |
| `FRenderCameraAerialPerspectiveVolumeCS` | 607/1175/827/673 | 2827/2640/2566/617 | 4×4×4 | 32×32×4 RGBA16F，历史实绑同形 | 8×8×1 groups，4,096 invocations |
| `FRenderSkyViewLutCS` | 四唯一 2367/2880/43/2395，对应 8 PID | 132/2094/452/330 等 | 8×8×1 | 源码声明 `rgba32f image2D`，Android FastSky 配置 96×50 | 取整 12×7×1 groups，5,376 invocations |
| `FRenderDistantSkyLightLutCS` | 779/1142/498/2394 | 1418/1889/1873/2214 | 8×8×1 | 源码明确单 64 线程归约组，历史实绑 1×1 RGBA16F | 1×1×1 group，64 invocations |

Trans/Multi/AP/SkyView 的 invocation 数按“每线程至多一输出”推导。只有 Distant 的单组归约由源码直接确认。所有启动包络都未计入提前退出或分支禁用后的实际执行。

### 4.2 Transmittance LUT

- 输出与采样。目标 256×64，RGBA8。纹素中心 `u=(x+0.5)/256`、`v=(y+0.5)/64`，由 horizon/rho/r/alt 映射构造参数 `s`，再沿中心球射线在 `path_inside_atmosphere` 内积分。路径仍受 `9e6 km` cap。每个有效样本求介质 extinction，积分后用 `exp(-sum)` 写入 RGB。
- 样本布局。整数 `N = min(sampleCount,64)`，`ds = path/N`，第 j 个样本位于 `path*(j+0.3)/N`。J/P 历史生成绑定 `TransmittanceLutTexture` 均为 256×64 RGBA8，共 15 条 CS 绑定行，均对应实际生成器。
- N 的扫描。从 1 到 64 扫参，N=10 在两套 profile 都唯一远优于邻值。下表先给 f64 模型与实存 RGBA8 的逐通道精确数。

| Profile/frame | N=9 精确 RGB 标量 | N=10 | N=11 | 总数 |
| --- | ---: | ---: | ---: | ---: |
| J1H | 14,627 | 49,071 | 17,908 | 49,152 |
| P1H | 43,049 | 49,039 | 44,292 | 49,152 |

- f32 与 f64。用文档化的 binary32 运算重算后，f32 比 f64 更贴近实存 RGBA8。J1H f32 精确 49,114/49,152，f64 为 49,071。P1H f32 为 49,056，f64 为 49,039。f32 与 f64 量化值一致率 J 99.8515%、P 99.8067%，最大步差 1。此结果支持 10 样本与 f32 路径，不能证明某个 GPU 的逐指令结果。
- Alpha 现象。实存初始纹理的透明通道处处等于 R，而静态原件明确写 0。CPU 对照只使用 RGB。该现象属于 RenderDoc 捕获初始内容/格式通道，不能拿初始 alpha 反推 shader 写出 1 或忽略 RGB 精度。

### 4.3 Multi-Scattered Luminance LUT

- 两个真实分支。GLES 882/VK 813 是 PID0 解析分支，对上下方向作解析积分并读取 Trans LUT。GLES 644/VK 3082 是 PID1，读取 `UniformSphereSamplesBuffer` 对各向同性方向积分。两者目标均为 32×32 RGBA16F。
- 解析模型。CPU 模型包含向上、向下两方向，Trans LUT 可见性，径向偏移 1 m 的地面遮挡，贴地 Lambert 项，级数 `1 + φ + φ² + φ³ + φ⁴` 以及 `MultiScatteringFactor`。实存 32×32 数据与解析分支吻合，未由球面方向分支解释。
- 有效 ground albedo。在假设 `MultiScatteringFactor=1` 下由 RGBA16F 输出反算并扫描 N，得到 J 约 `(0.0466475, 0.04664625, 0.04664875)`，P 约 `(0.40175, 0.401755, 0.401775)`。它们是输出反求的“有效输入”，受 f32 运算与 half 输出舍入影响，不是从配置或运行对象读回的 `GroundAlbedo` 原字段。

| Profile | N=14 精确 RGB | N=15 精确 RGB | N=16 精确 RGB | N=15 rel L2 | N=14/16 rel L2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| J1H | 1,581/3,072 | 2,723/3,072 | 1,595/3,072 | 2.3466e-4 | 1.2273e-3 / 1.1418e-3 |
| P1H | 2,531/3,072 | 2,587/3,072 | 2,526/3,072 | 3.1104e-4 | 3.1627e-4 / 3.2150e-4 |

J 的 N 分离很强。P 的输出较小且被 binary16 舍入，N 分离较弱，不能夸大为其误差可精确判定采样数。把 J 代入 GR/默认风格 0.4 的 albedo，N=15 rel L2 高达 7.006，说明实存 J LUT 绝非该默认输入直接产生。

- Binary16 打包。以反算 f32 输入生成线性 RGB 后按 IEEE binary16 舍到存储格式，结果与 `round_to_half` 相符。J RGB max_abs `1.9069e-6`、rel L2 `1.9018e-4`。P max_abs `1.5244e-5`、rel L2 `1.8944e-4`。P 的多数误差量级本来就受半浮表示粒度支配。

### 4.4 SkyView LUT

- 四个唯一 GLES 变体。PID0/2 用 2367，单光无 Multi。PID1/3 用 2880，单光加 Multi。PID4/6 用 43，双光无 Multi。PID5/7 用 2395，双光加 Multi。bit0 对应 Multi，bit2 对应第二光。bit1 在该 compute shader 没有独有代码差异。输出源码声明 `rgba32f image2D`，这只是反编译声明，历史 15 帧无 named SkyView 绑定，运行格式未证实。
- 相机原点与局部基。相机原点由 `skycam*1e-6 + (0,0,BottomRadius)` 构成，启用 planet-center rebasing 时再加 `WorldOrigin*1e-6`。局部径向为 `normalize(origin)`。`cross(sun,radial)` 在 `abs(dot)>0.99` 的退化情况改用 `(-1,0,0)`。相位角的太阳和视线点积在该局部基中计算。
- 像素方向映射。像素位置 `p=(id+0.5)/size`，先减 `0.5*inv`，再乘 `size/(size-1)` 把边角对齐。acos 使用固定多项式 `-0.0187292993*x^3 + 0.0742610022*x^2 - 0.2121143937*x + 1.5707287788`，作用于 `sqrt(r²-b²)/r` 型参数。上半球 `v<0.5` 从天顶向下到地平线附近，下半球用二次映射到天底，并以 `pi-acos` 区分地平线两侧。方位为 `2π*u`。相机在 top 外时先找外球交点并径向内移 0.001 km，无交写 0。
- 采样分段。有效样本数由 `mix(min(Min,64),min(Max,64),clamp(path*DistanceToSampleCountMaxInv,0,1))` 二次分段，floor 后以 `t ∝ j²` 分布，样本偏移 0.3。非整数时反编译的浮点循环可能多跑一次零长度迭代，不能把循环上界直接当额外有效样本。Android 静态配置 Effects0–3 的 FastSky 为 `1..8` 样本、96×50。
- 光照。主光用 `View_AtmosphereLightColor_0 * View_PreExposure`，每步有 `T_sun`、`phaseScatter`、`(1-beam)/ext` 与 TransAccum。Multi 变体每步加 `MultiLUT(clamp(vec2(mu*0.5+0.5, alt/span))) * scatter`。双光的第二套方向、相位、Trans 与太阳可见性只贡献单散射，共享 extinction 和 TransAccum。输出 RGB 与 alpha 0。

### 4.5 Distant Sky Light LUT

- 归约与输出。四唯一 GLES 779/1142/498/2394 均只组成一个 8×8 共 64 线程组，每线程从 `UniformSphereSamplesBuffer` 读取一条方向，写入共享 `GroupSkyLuminanceSamples[64]`，树归约 64 项。最终系数 `0.1963495463 * 0.0795774683 = 1/64`，即 64 方向平均，写 1×1 RGBA。历史 `View_DistantSkyLightLutTexture` 为 1×1 RGBA16F。
- 柱积分。起点半径 `bottom + DistantSkyLightSampleAltitude`。每个方向作固定 10 步柱积分，`ds=path*0.1`，偏移 0.3，各向同性项 `scatter/(4π)`，带 `T_sun`、地面遮挡和 TransAccum，路径同样受 `9e6 km` cap。
- 排列。PID0=779 单光无 Multi，PID1=1142 单光+Multi，PID2=498 双光无 Multi，PID3=2394 双光+Multi。Multi 变体每步加 `MultiLUT*scatter`，并继续使用主光 `T_sun`。双光共享同一套 64 方向样本和一次归约，第二光只增加单光散射项。每方向还乘 `SkyLuminanceFactor`。

## 5. 相机 AP 体积 `d7af`

### 5.1 实际 dispatch 与格式

15 个 frame 的实际 `CameraAerialPerspectiveVolumeUAV` compute 绑定都指向模块 `d7af5fe1323a0d2941fb7cefe95e61e1beea59a7942bc3b5d60507b4f299d72e`，共 15 个事件、每次 8×8×1 组，local `4×4×4`，4,096 invocations，目标 32×32×4 RGBA16F。反编译源将 image 声明为 `rgba32f image3D`，实绑存储为 `R16G16B16A16_SFLOAT`。量化评估以实绑格式为准，声明差异作为生成器/绑定元数据现象保留。

### 5.2 深度片与样本

体素 z 的切比中心映射 `f27=(z+0.5)*0.25`，二次分布 `f30=f27²*4*24`，对应从 StartDepth 后方的片末长度 `[1.5,13.5,37.5,73.5] km`，加 StartDepth 后片末绝对深度 `[2,14,38,74] km`。每层有效样本数 `max(1,(z+1)*perSlice)`，历史 perSlice=1，偏移 `(j+0.3)/N`。

| z | f27 | 片长 km | 末深度 km | N | 名义步长 km | 相对片起点样本距离 km |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0.125 | 1.5 | 2 | 1 | 1.5 | 0.45 |
| 1 | 0.375 | 13.5 | 14 | 2 | 6.75 | 2.025, 8.775 |
| 2 | 0.625 | 37.5 | 38 | 3 | 12.5 | 3.75, 16.25, 28.75 |
| 3 | 0.875 | 73.5 | 74 | 4 | 18.375 | 5.5125, 23.8875, 42.2625, 60.6375 |

表中样本距离是射线有效路径等于整片长时的位置，实际路径会被地面、顶球或场景深度截短。

### 5.3 射线重建与起点

每个 invocation 的体素中心转到 viewport 像素，再映射 NDC，通过预览相机的 1e6 world reconstruction 得到世界位置，归一化为视线方向。相机处于天空时以 `(0,0,camZ*1e-6 + bottom + 0.2)` 作为天空原点，其中 z 的细微 f32 量化值见 3.3。非 sky 或无效相机路径按反编译原件分支处理。顶外起点先求内向 top 交点并沿径向退 0.001 km。起点落底球内或射线不进入壳层时输出 `(0,0,0,1)`，其他有效体素射线长度取大气出口、底球命中与场景剩余深度的最小值。

### 5.4 单步散射、透射和输出

反编译原件 `d7af…glsl` L487–620 的主循环可概括如下。`rp` 为当前射线点，`radial=normalize(rp)`，`h=max(0,|rp|-bottom)`，`ext=extinction(h)`，`scatter=scatter(h)`。

```text
T_lut    = TransmittanceLut(rp, dot(sunDir, radial))
T_multi  = MultiScatteredLut(mu*0.5+0.5, h/(top-bottom))
sunVis   = bottom-sphere occlusion test at rp - 0.001*radial
phase    = MieHG(mu) * mieScatter + Rayleigh(mu) * rayleighScatter
incoming = lightColor * (
             sunVis * T_lut * phase
           + T_multi * scatter
           )
beam     = exp(-ext * ds)
rgb      += TransAccum * (incoming - incoming * beam) / ext
TransAccum *= beam
```

输出有效体素的 `RGB=rgb`，alpha 为 `dot(TransAccum,(1/3,1/3,1/3))`，即三通道平均透射。无效体素为 `RGB=0, alpha=1`。该路径同时包含 Rayleigh/Mie/臭氧 extinction、太阳透射 LUT、多重散射 LUT、贴地遮挡和有限样本前向累加。产物是“从场景深度切出的 inscatter + transmittance”，在顶点雾中与高度雾和材质合成。

### 5.5 实绑 RGBA16F 的量化误差

对当前 UBO 模型的线性输出按实绑 binary16 打包，得到 J RGB max_abs `7.4450e-6`、rel L2 `2.0708e-4`，alpha max_abs `2.4414e-4`。P RGB max_abs `3.0480e-5`、rel L2 `2.1828e-4`，alpha max_abs `2.4414e-4`。这说明正常帧约千分之一以下相对 L2 的一部分来自半浮打包和少量相机起点/f32 舍入，不能把所有模型误差直接归到算法错误。

### 5.6 初始体积反例与旧缓存证据

模型直接对照的是 RenderDoc 捕获边界处的 `initial_image`，并非 d7af 写完后的输出。下表为 RGB 整体相对 L2、切片最大相对 L2，以及单个体素 RGB L2 超过 0.02 的个数。

| Frame | RGB rel L2 | z0 / z1 / z2 / z3 切片 rel L2 | 最大单点 RGB L2 | >0.02 体素数 |
| --- | ---: | --- | ---: | ---: |
| J1H/J1L | 0.3752% | 0.4237 / 0.3771 / 0.4364 / 0.3139% | 0.000247 | 0 |
| J2H | 0.5774% | 0.8292 / 0.6722 / 0.6673 / 0.4512% | 0.001113 | 0 |
| J2L | 0.5774% | 0.8292 / 0.6723 / 0.6673 / 0.4512% | 0.001113 | 0 |
| J3H | 0.5314% | 0.8948 / 0.6233 / 0.6295 / 0.4054% | 0.000989 | 0 |
| J4H/J4L | 0.3799% | 0.4082 / 0.3772 / 0.4564 / 0.3009% | 0.000291 | 0 |
| P1H/P1L | 0.2168% | 0.2348 / 0.2322 / 0.2253 / 0.2061% | 0.000626 | 0 |
| P2H/P2L | 2.2777% | 0.2285 / 0.2350 / 0.2198 / 3.2510% | 0.041922 | 6 |
| P3H/P3L | 24.3044% | 3.5353 / 2.4271 / 1.8402 / 30.5056% | 0.053123 | 672 |
| P4H/P4L | 23.8367% | 4.7336 / 3.3514 / 2.5783 / 29.9900% | 0.076439 | 576 |

- P2 的六个离群体素正好位于 `z=3, y=31, x=13..18`，单点 RGB L2 0.03789–0.04192。它们初始图 RGB 更高、alpha 更低，和当前 UBO 的模型方向相反。P2 其他体素有小而一致的误差，整体 rel L2 主要是这六点拉高。
- P3/P4 的 z3 整片初始 RGB 明显高于当前模型、alpha 明显更低，典型最大点在 `z=3,y=23,x=31`。P4 初始 RGBA 约 `(0.10236,0.12152,0.14966,0.38745)`，当前模型 `(0.05969,0.07410,0.10754,0.60059)`。J1–J4 和 P1 的误差区间更接近量化/旧姿态的小差，没有离群体素。
- 诊断性反事实把底球命中截断完全忽略。J1H/P1H/P2H 的 RGB rel L2 从 0.38%/0.22%/2.28% 恶化到 9.81%/11.30%/11.48%，说明正常帧确受近地截断约束。P3/P4 则从 24.30%/23.84% 降到 14.92%/15.94%，方向上有改善但仍无法复现。该反事实只支持“上一帧相机/起点或旧体积残留”的解释方向，不能证明具体历史姿态。
- 初始缓存关系也支持抓帧起点。Trans J/P 各组内初始哈希一致，分别 `11a7a5f4…` 和 `794872a5…`。Multi 各组内一致，分别 `c15dd5d1…` 和 `6b872015…`。AP 的 J 有 5 个唯一初始哈希，P 有 4 个。同位置 H/L 的 Trans/Multi 初始图相等，AP 仅 J2 的 H/L 不同，J3L 抓帧缺席，其余成对相等。若初始图已是当前帧按当前 UBO 的输出，无法解释 P3/P4 同位置完全相等却在当前方向与尺度上系统偏离，以及 P2 仅六点反向离群。

**证据结论。** 现有材料支持抓帧初始 AP 是 dispatch 前缓存，当前 d7af 正常路径的模型与 J1–J4/P1 实存数值高度一致。P2/P3/P4 的差异未被证明为当前 GPU 结果错误。要裁定当前 UBO dispatch 的最终写出，最少还需同次 dispatch 后资源读回，或能重放该抓帧的上一帧 UBO 与输出。

## 6. 静态全局 SkyAtmosphere 与 MobileBasePass 顶点雾

### 6.1 Global SkyAtmosphere VS 与两类 PS

- `FRenderSkyAtmosphereVS` GLES 986 是全屏三角，顶点 `(-1,-1)/(-1,3)/(3,-1)`，输出 z=`StartDepthZ`。
- GLES 894 对应 PID4 和 PID20，是 `AerialPerspectiveLUT.FastApplyOnOpaque` 快应用。它从 framebuffer fetch/深度重建距离与 slice，近端权重同 AP 二次分布，采样相机体积，写 Target0 RGB=`AP.rgb*w`、A=平均透射，条件满足时 discard。该变体不做大气积分。
- GLES 1790 对应 PID59，是双光、SkyView、Multi 与直接积分组合。空天像素且相机在 top 内时读 SkyView 并叠加两太阳盘，输出 `SkyView*SkyLuminanceFactor + sunDiscs`、alpha 1。其他像素从 `origin + ray*StartDepth` 起积分，路径受地面、顶球和场景深度限制，样本数二次分段并抖动，主光用透射 LUT×相函数加 Multi LUT×scatter，第二光只加单散射，最终 `accumulated*SkyLuminanceFactor + sunDiscs`，alpha 为平均透射。
- GLES 891 对应 PID35，是单光、SkyView、Multi 加直接积分变体。其余排列由相同原件中的条件分支编译组合，静态原件证明存在与结构，不代表 15 个历史抓帧实际运行过这些全局 PS。

### 6.2 33 排列、六位语义与静态不变量

静态包每个端点有 30 个真实 PS、2 个 Debug PS 和 1 个 VS，即 33 个排列。GLES 只有 29 个唯一 PS 文件，因为 GLES 894 同时承担 PID4 与 PID20，VK 为 30 个唯一 PS。`analyze_static.py` 对 45 个唯一 GLES 文件重算大小与 SHA-256，全部匹配索引。

排列位按 b0 到 b5 排列，语义如下。

| 位 | 标记 | 语义 |
| --- | --- | --- |
| b0 | M | 采样 MultiScattered Luminance LUT |
| b1 | F/Y | 采样 SkyView LUT |
| b2 | A | 使用相机 AP 快应用资源路径，透射静态调用点归零 |
| b3 | Y 且非 B | 多一组透射 LUT 查找 |
| b4 | P | 静态透射调用点翻倍 |
| b5 | Y | 乘 SkyLuminanceFactor 并清除 discard |

静态透射调用点公式为 `(1 - b2 + b3) * (1 + b4)`。脚本逐 PID 核验 `b0` 与 Multi 资源使用、`b1` 与 SkyView 使用、`b2` 与 AP 使用、调用点公式、`b5` 的 luminance scaling 与 discard 清除，七项不变量全部通过。源码字节统计 GLES 最小 5,602、中位 22,201、最大 34,673；VK 最小 3,150、中位 25,008.5、最大 42,185。这些是反编译 GLSL 文本大小。

下表列出全部 30 个真实 PS。GLES bytes 和 VK bytes 为对应反编译源字节，sample/loops/discard 是 GLES 静态指标。`sample` 是后端静态采样指令计数，不能直接当每像素执行采样数。

| PID | b0…b5 | GLES | VK | GLES bytes | VK bytes | static sample | loops | discard |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 000000 | 2411 | 1776 | 19,260 | 23,386 | 1 | 10 | 1 |
| 1 | 100000 | 2161 | 1389 | 19,809 | 23,961 | 2 | 10 | 1 |
| 4 | 001000 | 894 | 1450 | 5,602 | 3,636 | 1 | 1 | 1 |
| 16 | 000010 | 497 | 1854 | 22,040 | 28,756 | 2 | 11 | 1 |
| 17 | 100010 | 2776 | 2177 | 22,551 | 29,331 | 3 | 11 | 1 |
| 20 | 001010 | 894 | 3076 | 5,602 | 3,703 | 1 | 1 | 1 |
| 32 | 000001 | 1361 | 460 | 19,539 | 21,262 | 1 | 10 | 0 |
| 33 | 100001 | 1136 | 3203 | 20,088 | 21,809 | 2 | 10 | 0 |
| 34 | 010001 | 2334 | 1848 | 24,102 | 29,347 | 2 | 11 | 0 |
| 35 | 110001 | 891 | 966 | 24,651 | 29,922 | 3 | 11 | 0 |
| 36 | 001001 | 292 | 2779 | 5,863 | 3,150 | 1 | 1 | 0 |
| 38 | 011001 | 2750 | 1209 | 12,021 | 10,711 | 2 | 4 | 0 |
| 40 | 000101 | 1825 | 1849 | 23,309 | 24,735 | 2 | 13 | 0 |
| 41 | 100101 | 517 | 2437 | 23,858 | 25,282 | 3 | 13 | 0 |
| 42 | 010101 | 1974 | 1601 | 27,873 | 32,821 | 3 | 14 | 0 |
| 43 | 110101 | 266 | 2832 | 28,422 | 33,396 | 4 | 14 | 0 |
| 44 | 001101 | 442 | 1895 | 10,819 | 8,154 | 2 | 5 | 0 |
| 46 | 011101 | 2700 | 1009 | 16,050 | 14,301 | 3 | 7 | 0 |
| 48 | 000011 | 859 | 2683 | 22,362 | 26,224 | 2 | 11 | 0 |
| 49 | 100011 | 319 | 1172 | 22,873 | 26,771 | 3 | 11 | 0 |
| 50 | 010011 | 3043 | 298 | 26,925 | 34,721 | 3 | 12 | 0 |
| 51 | 110011 | 200 | 2766 | 27,436 | 35,296 | 4 | 12 | 0 |
| 52 | 001011 | 172 | 477 | 5,902 | 3,217 | 1 | 1 | 0 |
| 54 | 011011 | 1949 | 174 | 12,064 | 10,778 | 2 | 4 | 0 |
| 56 | 000111 | 1744 | 995 | 29,479 | 33,155 | 4 | 17 | 0 |
| 57 | 100111 | 1374 | 1504 | 29,990 | 33,702 | 5 | 17 | 0 |
| 58 | 010111 | 1576 | 2136 | 34,156 | 41,610 | 5 | 18 | 0 |
| 59 | 110111 | 1790 | 3256 | 34,673 | 42,185 | 6 | 18 | 0 |
| 60 | 001111 | 1423 | 1473 | 13,957 | 11,513 | 3 | 8 | 0 |
| 62 | 011111 | 1830 | 3138 | 19,492 | 17,761 | 4 | 10 | 0 |

### 6.3 静态项目 GLES MobileBasePass 顶点雾

原件来自静态项目包材料库解码，代表文件保存在题录 `static_gles_dump/13026.glsl`、`8203.glsl`、`892.glsl`、`282.glsl`。它们是项目 1.201.37119.49 GLES，不能直接套字段号到未知版本历史反编译的 packed UBO。统计范围含 `ref-fog` VS 2,441、PS 24,063。全项目 VS 引 AP 1,353、引 Distant 1,445、两者兼引 1,202。`ref-fog` VS 中分别为 AP 1,351、Distant 1,263、both 1,202，余下为只走高度雾或特化的分支。

`VS 13026` 是 both 完整路径，与 `PS 8203` 配对。设相机到顶点 `delta=worldPos-origin`，单位 cm。

```text
z0   = min(camZ, ExponentialFogColorParameter.z)
dz   = delta.z + camZ - z0
dist = sqrt(delta.x^2 + delta.y^2 + dz^2)
```

非水下且 `MobileBasePass_Fog_ExponentialFogColorParameter.w < 1` 时走完整高度雾，含 IntroFog、起始距离和高度密度。指数用 `exp2(-max(-127,x))`。`abs(x)>0.01` 时积分因子为 `(1-2^-x)/x`，否则用线性近似 `0.69314718-0.2402265*x`。

```text
dirIns = PrecomputeDirInscatteringColor_0
       * pow(clamp(dot(viewDir, atmosphereLightDir), 0, 1), directionalColor.w)

T       = max(clamp(exp2(-opticalDepth), 0, 1), ColorParameter.w)
fogRGB  = (ExpoFogColor + DistantLUT(0.5) * HeightFogContribution) * (1 - T)
        + dirIns * (1 - exp2(...))
fogA    = T
```

`ColorParameter.w >= 1` 或水下时切换到零散射、alpha 1 或 underwater mix。`VS 892` 是 A-only 特化，AP 仍读、高度雾只算透射 alpha，RGB 常量 0。`VS 282` 是 Distant/高度雾完整但无 AP 的实例，证明同一 family 会随配置折叠高度雾散射项。

同一 VS 中的 AP 路径先把 cm 距离转 km。

```text
distKm = length(delta * 1e-5)
slice  = sqrt(max(0, (distKm*DistanceScale - StartDepth)
                     * SliceLengthInv * DepthResolutionInv))
t      = slice * DepthResolution
w      = t < sqrt(0.5) ? clamp(2*t*t, 0, 1) : 1
apRGB' = AP(uv, slice).rgb * w
apA'   = 1 - w * (1 - AP(uv, slice).a)
```

按实际 UBO `StartDepth=0.5 km`、`DepthResolution=4`、`SliceLength=24`、`perSlice=1`，取静态具名路径默认 `DistanceScale=1` 时，名义权重在 `dist<=0.5 km` 为 0，1 km 为 `1/6`，2 km 为 0.5，3 km 为 `0.8333334`，从 3.5 km 起为 1，中间斜率约每 km `1/3`。历史顶点 VS 的 DistanceScale 经匿名 packed UBO，不把静态默认冒充抓帧逐字段证明，只说明机制和权重区间吻合。

高度雾与 AP 采用 front-to-back 叠放，AP 位于既有雾层之后。

```text
rgb = fogRGB + apRGB' * fogA
a   = fogA * apA'
```

静态 GLES 13026 仅对 AP RGB 再乘 `View_OneOverPreExposure`。合成后的整个 RGB 再乘 `View_CpuEyeAdaptationLightIntensityScale`，结果写入 `out_TEXCOORD7=(rgb,a)`。

`PS 8203` 先完成直接光、局部光、间接光求和得到 `lit`，随后消费顶点插值雾。

```text
combined = lit * in_TEXCOORD7.a + in_TEXCOORD7.rgb
exposed  = combined * View_PreExposure
hdrLite  = exposed * View_HDRLiteAdjustment.x
                  / (1 + exposed * View_HDRLiteAdjustment.z)
Target0.rgb = hdrLite
Target1     = gl_FragCoord.z
```

因此该静态项目的次序是：视锥顶点插值交互相干的高度雾/AP 四分量，像素材质照明后按透射混合，随后整帧预曝光并做 HDR-Lite 抗截断。AP RGB 因生成器使用与主场景不同的曝光约定而在顶点雾内先反预曝光。此结论仅适用于已核实的静态 GLES family，GR 的顺序见第 8 节。

## 7. 历史 15 帧的真实绑定、消费者与反例

### 7.1 Named binding 闭环

`analyze_runtime.py` 从 `frames.db` 重算 4,918 条 named binding 相关行，得到下列闭环。所有生成侧写资源与顶点雾读取资源都落在捕获帧真实事件中。

| 资源 | 阶段/类型 | 实绑格式与尺寸 | 变化/数量 | 结论 |
| --- | --- | --- | --- | --- |
| `CameraAerialPerspectiveVolumeUAV` | CS `image3D` | `R16G16B16A16_SFLOAT`，32×32×4 | 15 行，1 模块 `d7af`，15 事件 | 每帧相机 AP 写出 |
| `TransmittanceLutTexture` | CS `sampler2D` | `R8G8B8A8_UNORM`，256×64 | 15 行，15 事件 | 生成侧透射 LUT |
| `MultiScatteredLuminanceLutTexture` | CS `sampler2D` | `R16G16B16A16_SFLOAT`，32×32 | 15 行，15 事件 | 生成侧多重散射 LUT |
| `View_CameraAerialPerspectiveVolume` | VS `sampler3D` | `R16G16B16A16_SFLOAT`，32×32×4 | 2,435 行，2,435 事件，85 模块，15 帧 | 顶点雾 AP 消费，模块均有 sample 指令 |
| `View_DistantSkyLightLutTexture` | VS `sampler2D` | `R16G16B16A16_SFLOAT`，1×1 | 2,437 行，2,437 事件，82 模块，15 帧 | 高度雾环境光消费 |
| `View_TransmittanceLutTexture` | PS `sampler2D` | `R8G8B8A8_UNORM`，256×64 | 仅 J3H@EID1506，1 行 | 独立材质直接透射，非全局天空 pass |

`View_SkyViewLutTexture` 在 15 帧全部 named bindings 中不存在。这可能意味着这些地图/相机没有走 SkyView，也可能历史版本命名或绑定路径不同。结合静态声明 `rgba32f` 而历史无实绑，运行存储格式与执行于真实地图的实例均保留为外部缺件。

### 7.2 顶点雾 draw 配对与 T7 交接

按实际事件的 AP/Distant 资源绑定分类，共 2,450 笔 draw。both 2,422、AP-only 13、Distant-only 15、neither 0。AP 总数 2,422+13=2,435，Distant 总数 2,422+15=2,437，与 binding 行数吻合。事件涉及 86 个不同 VS、176 个不同 PS、187 个严格 VS/PS 配对，所有事件都有真实 VS/PS stage link。

| 交接 | 数量/结果 |
| --- | --- |
| 普通 VS 输出 `out_TEXCOORD7` | 84/86 |
| 普通 PS 输入 `in_TEXCOORD7` | 170/176 |
| VS 例外 | 2 个 CDLOD 地形 VS，`dabd2c19…` 15 draws，`fb386a1b…` 6 draws |
| 例外输出位置 | 拆到 `out_TEXCOORD2.zw`、`out_TEXCOORD3.zw`、`out_COLOR3` 等 |
| PS 例外 | 与两个 VS 对应的 6 个 PS，合计 21 draws，从所述拆分插值重建 T7，再走同一 `lit*a+rgb` 和 HDR 路径 |

普通高频例子为 VS `24d5a0e8…` 配 PS `38e8f871…`，184 draws。CDLOD 代表为 VS `dabd2c19…` 配 PS `16f4aeff…`，4 draws。完整 187 对及各 PS draw 分拆在 `results-runtime.json.t7_handoff`。这些是未知版本历史 SPIR-V 反编译，结构对应静态 13026/8203，字段号保持隔离。

### 7.3 J3H@EID1506 的唯一直接透射消费者

J3H@1506 的 VS `2bc6fd76…`、PS `4987c1b6…`，216 个索引 ×20 个实例，视口 1080×2376，2× MSAA。状态为 blend 开、`GREATER_OR_EQUAL`、`depth_write=0`、cull none、输出单 Target0。PS 绑定 256×64 RGBA8 `View_TransmittanceLutTexture`、ASTC 6×6 SRGB 512×512 材质纹理、B8G8R8A8 SRGB 256×2 材质纹理、`EyeAdaptationBuffer` R32G32B32A32F。

反编译 `4987c1b6…glsl` L109–137、L174–232、L239–250 显示它先重建 `r,mu,top,bottom`，以 Trans LUT 同式 UV 采样，形成 `v43=max(floorRGB, scale*LUT(UV))`，再按 `v43/max(v43)*scalar` 保留光谱比例并单独控亮，随后乘材质、alpha、抗截断 tone map。它用透射 LUT 调控材质光学厚度和色彩，属于材质消费者。历史中仅此一笔 named `View_TransmittanceLutTexture`，不能据此宣称全局天空只在 J3H 执行。

## 8. 质量排列、工程配置与 PerfGear

### 8.1 静态 Scalability 五层

BaseScalability 与项目 DefaultScalability 的大气区段数值相同，实际行号为 Base L681–811、Default L411–541。下表是对静态文本的归并，不是运行回读。

| 层 | AP depth | AP perSlice | FastApply | FastSky | FastSky samples | direct samples | Trans small | Trans N | Multi N |
| --- | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: | ---: |
| Effects0 | 8 | 1 | 1 | 1 | 2..16 | 2..16 | 1 | 10 | 15 |
| Effects1 | 16 | 1 | 1 | 1 | 4..32 | 4..32 | 0 | 10 | 15 |
| Effects2 | 16 | 1 | 1 | 1 | 4..32 | 4..32 | 0 | 10 | 15 |
| Effects3 | 16 | 1 | 1 | 1 | 4..32 | 4..32 | 0 | 10 | 15 |
| Cine | 32 | 2 | 0 | 0 | 4..32 | 8..32 | 0 | 30 | 20 |

`Engine/Config/Android/AndroidScalability.ini` L6–47 在 Effects0–3 四档统一写 AP FastApply 1、perSlice 1、depth 4、FastSky 1、FastSky 1..8、Width 96、Height 50、Trans small 1。它没有在这段重写 Trans/Multi N，相关继承值来自父层。历史帧实际 AP 为 depth 4、perSlice 1，和 Android 静态覆盖机制相符，但版本未知，不能互证同版执行。

### 8.2 项目 Engine 开关与冲突

`DeltaForce/Config/DefaultEngine.ini` 的八个相关行是 L489 `r.Mobile.DisableVertexFog=False`、L503 `r.Mobile.UsePreExposure=True`、L557 `r.SupportSkyAtmosphere=True`、L558 `r.SupportSkyAtmosphereAffectsHeightFog=True`、L571 `r.UsePreExposure=True`、L572 `r.VertexFoggingForOpaque=True`、L1183 `r.SkyAtmosphere.LazyLut=0`、L1358 `r.SkyAtmosphere.AerialPerspective.StartDepth=0.5`。`DeltaForce/Config/Android/AndroidEngine.ini` L33 再次设 StartDepth=0.5。

`F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json` row index 41，L1005 `RowName=SkyLazyLut`，L1007 `ConsoleName=r.SkyAtmosphere.LazyLut`，L1008–1013 Level1..6 全为 `"1"`，L1014–1016 `bEditOnly/bPIEOnly/bRuntimeOnly` 同为 true，L1018 MinLevel VeryLow。工程 Engine 默认写 0，PerfGear 行写 1，且三个适用标志并存。静态表无法决定最终运行值、何时应用或是否命中缓存，故 `LazyLut` 运行值列为缺件，不能任选一侧当实机结论。

`AndroidGPMLevelFeature.json` 只有 DeviceLevel=0 的“未知”行含 `r.SkyAtmosphere=0`，各质量字段均为 `"0"`。该行不能外推到 DeviceLevel 1..5，亦可能属于未知设备兜底，不能当作项目全档关闭大气。

### 8.3 静态与历史性能上界

- 15 次 AP dispatch 每次输出 4,096 体素，z=0..3 的体素静态循环上界分别 1/2/3/4。每帧全活上界 `1024*(1+2+3+4)=10,240 sample-iterations`，15 次合计 153,600。提前退出、贴地/出顶截短、无效起点和零长度迭代会使真实样本更少，缺 counters 时不能测出真实量。
- Trans 固定启动 16,384 线程若每线程一输出，最多 64 内部步到 N=10 时实际为 10 次有效介质积分，静态循环还包含其他控制流。Multi 1,024 invocations，N=15 为实存输出反证。SkyView 96×50 配置下 5,376 启动线程，样本由路径长度在 1..8 间二次映射。Distant 源码明确 64 线程、每线程固定 10 步、一次 64 项平均。
- 全局 SkyAtmosphere 的 30 行表给出源码字节、静态环与静态 sample 指令个数。它们可用于定位哪些排列更复杂、哪些分支被编译折叠，不能换算成毫秒、功耗、带宽或真机执行占比。
- 历史 draw 的 2,450 笔、86 VS、176 PS、187 配对是捕获帧中与资源绑定吻合的调用覆盖。它不提供每笔像素覆盖、GPU 时间或大小核差异。

`results-runtime.json` 与 `results-boundaries.json` 均明确记 `gpu_time_measured=false`、`gpu_counters_available_in_inputs=false`。

## 9. 与 GR 当前实现的只读对照

GR 根为 `D:\GR_DevTest\UE5EA\Engine`，Build.version 为 5.5.4 CL 1374017 `++GR+DevTest`。以下只描述当前 GR，不回写 DFM 事实。

| 主题 | DFM 证据 | GR 当前实现 | 可证伪差异 |
| --- | --- | --- | --- |
| 默认 LUT 采样数 | 静态 Effects0–3 Trans 10/Multi 15，历史初始输出反算吻合 | `SkyAtmosphereRendering.cpp` L166–191 默认 Trans 10、Multi 15 | 基本一致，不能据此推定所有参数相同 |
| 移动全局 SkyAtmosphere | 静态包存在 DFM GLES 986 VS 与 30 个 PS，典型原件为 PS894/1790 | `SkyAtmosphereRendering.cpp` L678–681、L754–759 移动不编译全局 VS/PS，`MaterialTemplate.ush` L2583–2680 由天空材质消费 SkyView/AP | GR 源码不能解释 DFM 全局移动排列。若目标 GR 移动 dump 出现全局这两个 shader，即推翻当前源码理解 |
| Distant LUT 资源 | 历史 VS 实绑 `View_DistantSkyLightLutTexture` 为 1×1 RGBA16F sampler2D | `SkyAtmosphereRendering.cpp` L522–528、L1493–1498 为 `PF_A32B32G32R32F` structured/raw buffer，`SkyAtmosphereCommon.ush` L343–351 移动 VS 读 buffer | 格式与资源类别不同。GR 真机抓帧若显示半浮纹理或 DFM 同版包若为 f32 buffer，即可证伪对应归类 |
| 视点无关 LUT 缓存 | DFM 静态配置有 `LazyLut=0`，PerfGear 行写 1，运行值未知 | `SkyAtmosphereRendering.cpp` L223–224 默认 `CacheViewIndependentLUTs=1`，L1404–1451 以组件参数、尺寸、采样数、luminance、LUT 和资源指针等 CRC 缓存，L1449–1451 决定是否重建 | 可检查相同参数改采样/光源是否重建。GR 默认缓存不代表 DFM LazyLut 已生效 |
| 组件默认参数 | 历史有效 UBO J/P 两套，见第 2 节 | `SkyAtmosphereComponent.cpp` L37–82 默认 Earth 6360–6420、GroundAlbedo 170/255≈0.4、MultiFactor 1、HeightFogContribution 1、ozone tip 25 width 15、Mie g 0.8、StartDepth 0.1；头文件 L181–189 暴露 `SetGroundAlbedo` 与 `SetMultiScatteringFactor` | GR 出厂默认与 DFM 历史有效值不同。DFM SDK 只见字段，无运行对象值，不能把 GR 默认 0.4/1 套给 J |
| AP 近端淡入 | DFM d7af 和静态 GLES 用 slice² 权重；静态路径未发现额外 1 cm 乘子 | `SkyAtmosphereCommon.ush` L67–81 在 `Weight` 后再乘 `saturate(tDepth*1e6)`，L134 注释 1 cm，L123–153 提供 fog-over AP | 对 1 cm 邻域做 depth sweep。GR 应在 1 cm 内额外渐入，DFM 静态/历史模型不应有该乘子 |
| 雾与预曝光顺序 | 静态 DFM 13026 对 AP RGB 先 OneOverPreExposure，再与 fog 合成并乘 eye adaptation，PS8203 整组 `combined` 乘 View_PreExposure | GR `SkyAtmosphereCommon.ush` L118 先对 AP rgb 乘 OneOverExposure，L147–151 同样 fog over AP；`MobileFog.usf` L172–196 独立雾并最终 `FinalFog.rgb *= PreExposure`。`MobileBasePassPixelShader.usf` L1145、L1252 将直接光和 emissive 分别预曝光，L1351–1354 最终整体乘被注释 | 用 constant light/emissive/fog 分离实验检验亮度缩放次数。GR 当前源码的实现路径与 DFM 项目 GLES 不同，需各自 dump 对证 |
| 高度雾与相函数 | DFM 静态顶点雾有方向项、高度积分与特化；d7af 为 R/Mie HG | GR `HeightFogCommon.ush` L39–45 `FORWARD_SHADING` 关闭 density curve/directional，非 forward 才开；`ParticipatingMediaCommon.ush` L81–100 为 Isotropic/HG/Rayleigh 标准式；GR 还有独立 MobileFog 与更丰富天空/定向项 | 用阴影/方向光旋转检验 GR forward 高度雾方向项是否被源码 macro 关掉；相函数值用于对照不是版本身份 |

GR 的介质 `SampleAtmosphereMediumRGB` 在 `SkyAtmosphereCommon.ush` L308–337 同样由 Mie/Rayleigh 指数和臭氧分段分母乘系数组成，相函数 L81–100 与脚本数值一致。GR 是结构和数值验证参照，所有 DFM 结论仍以 DFM 静态原件与历史帧实绑为准。

## 10. 外部证据缺口与可证伪验证方案

以下五项目前不能由本地已读材料裁定，且各自有最小外部缺件。它们不是“尚未搜索”的托词，已查范围、决定性定位和反例在题录 `audit.md` 中逐项列出。

### G1. J/P 原始 `GroundAlbedo` 与 `MultiScatteringFactor`

- 已知。Multi LUT 实存 RGBA16F 与解析分支、N=15、地面 Lambert 和多阶散射模型相符。在假设 MultiFactor=1 时，J/P 有效 RGB albedo 约为 `0.04665` 与 `0.40176`。J 用 0.4 时 rel L2 为 7.006，排除默认 0.4 直接生成 J 输出。
- 缺口。反求有效值是乘积与舍入后的等效量，无法唯一拆出 raw `GroundAlbedo`、`MultiScatteringFactor` 和采样/半浮偏置。GR 头文件有 setter，DFM SDK/配置与历史生成器没有给出同帧 raw 字段。
- 最小外部缺件。与 J/P 抓帧版本一致的序列化 `USkyAtmosphereComponent` 实例参数，或 MultiScatter dispatch 前原始 uniform/constant buffer 中经确认的这些字段。
- GR 证伪方案。分别在 GR 固定 `MultiScatteringFactor=1` 与改变该因子，扫描 ground albedo RGB，记录 MultiScatter 生成输入和 f32 buffer 输出。若同一输出可由两组不同 raw 参数产生，即证明单看输出反求不唯一。DFM 侧若提供 raw 字段，代回现有模型应同时改善实存 LUT 且满足对应乘积，否则模型缺项。

### G2. `r.SkyAtmosphere.LazyLut` 最终运行值与缓存命中

- 已知。DefaultEngine L1183 写 0，AndroidDFMPerfGearSettings row 41 的 Level1..6 写 1，三个适用标志全 true。静态表冲突，历史抓帧看到每帧生成侧 CS 绑定，但无法仅据绑定判断缓存策略、CVar 实际值或每次是否真执行。
- 最小外部缺件。目标版本与目标 map/档位上的运行 CVar 回读、PerfGear 应用日志或带 GPU timestamp 的连续帧 trace。
- GR 证伪方案。GR `CacheViewIndependentLUTs=1` 时保持组件参数与资源不变连续两帧，第二帧应减少 LUT 重建。随后只改采样数、光源方向或光照强度，哈希输入变化应触发重建。将同一测试在 DFM 包按生效 LazyLut 做 A/B，若第二帧始终重建或改参数不重建，可反证静态表推断。

### G3. P2/P3/P4 AP 初始缓存的决定性归因

- 已知。当前 UBO 模型与 J1–J4/P1 初始体积高度一致。P2 六点、P3/P4 z3 大片初始图朝相反亮度/透射方向偏离，H/L 初始图同位置相等，忽略地面截断反事实不能复现。支持旧缓存，尚不能证明当前 d7af 输出就是哪一类。
- 最小外部缺件。这些抓帧同一次 d7af dispatch 之后的 UAV 读回，或可直接重放的前一帧相机/UBO/AP 输出，以及该帧 GPU 捕获保存的 post-dispatch 状态。
- GR 或 DFM 可证伪方案。固定当前 UBO，对比生成前、生成后同一资源。若生成后仍等于旧哈希且与模型差距保持，则是重建/写入/缓存问题。若生成后符合模型而捕获初始图仍偏差，则支持 RenderDoc 初始快照为旧帧缓存。若生成后偏离模型且旧图也不匹配，检查当前 UBO 是否并非 dispatch 实读字段、AP 声明 rgba32f 与实绑 RGBA16F 的写入行为或驱动问题。每一步都以 expected RGBA 与误差带作 falsifier。

### G4. SkyView 的运行时格式与实际执行实例

- 已知。静态 GLES 四唯一 compute 均声明 `rgba32f image2D`，Android Effects0–3 配置 96×50、1..8 samples，双光/Multi 有四个代码分支。15 历史帧所有 named bindings 没有 `View_SkyViewLutTexture`，历史全局 sky 实际模块集合也未在现有结果中建立完整执行实例。
- 最小外部缺件。与静态包同版、确实走 FastSky 的目标地图抓帧中的 compute 调用及输出格式，或相同版本的项目材料/运行日志显示该资源名、格式、尺寸和写入消费者。
- GR 证伪方案。在 GR 移动天空材质路径启用 FastSky，查看生成的 SkyView UAV 类型、读取 SRV 和帧内 dispatch。若输出为 f32 RGBA 而非 RGBA16F，支持静态声明意义。若关闭 FastSky 后该写入消失且改走直接积分，可确认分支控制。将 GR 资源名与历史 15 帧命名差异分开，不能因一个名字缺失就断定 DFM 不执行 compute。

### G5. 实际 GPU 时间、吞吐与真实样本执行

- 已知。历史 AP 每次 4,096 threads、15 次共 61,440 invocations；静态全活单次样本上界 10,240、15 次 153,600。Trans/Multi/SkyView/Distant 有静态启动与样本配置，全局 sky 有 30 行静态成本代理。
- 最小外部缺件。目标机型/档位/地图上同步的 GPU timestamp 或 counters，能与这些 shader 的 EID/管线阶段一一对应，并记录实际 camera height、路径提前退出和降频状态。
- GR 证伪方案。保持场景不变分别改变 Trans N、Multi N、FastSky on/off、AP depth/perSlice 和 LazyLut，对照 GPU timestamp delta 与静态计数方向。若 AMobile 的实际时间不随占优阶段变化，说明瓶颈在别处或计时不可归因，不能用静态指令数替代。DFM 侧没有该 trace 前只保留上界指标。

## 11. 复算脚本、输入输出与哈希

题录目录为 `D:\GR_DevTest\.planning\2026-12-30-dfm-15\Atmosphere`。脚本仅读现有本地数据，使用标准库与本机已有 numpy，未安装新库、未触及设备或在线源、未修改游戏/引擎。

| 文件 | 用途 | SHA-256 |
| --- | --- | --- |
| `analyze_runtime.py` | 重算 15 帧 UBO 分组、named bindings、draw 配对、T7 与直接透射例外 | `81da346de6c43c004a62cf32f89079344e514f8dfdc60cdc059abf273b0bc421` |
| `analyze_static.py` | 重算 30 PS/33 排列、资源语义、45 GLES 文件完整性、生成器包络、配置与 PerfGear | `2f1c8d714f04fe0dc7ff629b8a0daa6757998fe4a92f3e78d3a5bfdd41cf92b8` |
| `atmosphere_model.py` | Trans/Multi/AP CPU 模型、Rayleigh/Mie、采样与量化核心 | `14a83375e9f72353af768c3370d3fdc3cd14e4fc0edca3e3ed817a45bbac6a62` |
| `verify_boundaries.py` | 几何/高度/相函数/精度/N 扫描/初始缓存反例 | `a2d729b0d1eb9122cd32c107e71951e350a5e56ed5f84fe24e92c782b8b391cb` |
| `frames_atmosphere_raw.json` | 从本地索引提取的 15 帧原始复算输入 | `6ed083e8da8d68fb627412c33acb5855306d3912828557daf84b014545f5c8c4` |
| `results-runtime.json` | 运行时实绑/消费者复算结果 | `d73f5c8a10462f1e1bf62f8e216fb0bba0c24d1beac28ba3857c9b4419d923a9` |
| `results-static.json` | 静态排列/包络/配置复算结果 | `f83176ea90978c1984db4c41bfc426fea27dc58ae99154adadc8c8c549a653ec` |
| `results-boundaries.json` | 边界与反例复算结果 | `05ed3f9731aac739b6d2502f96c5ef02afe1faca7478e9ba94530f11621f2242` |

复算命令在题录目录执行。

```powershell
Set-Location 'D:\GR_DevTest\.planning\2026-12-30-dfm-15\Atmosphere'
python -B -X utf8 .\analyze_runtime.py
python -B -X utf8 .\analyze_static.py
python -B -X utf8 .\verify_boundaries.py
```

`verify_boundaries.py` 无 argparse，不支持 `--help`。误传 `--help` 会直接重跑并仍产出同一结果哈希，这一实际操作现象记录在 `progress.md`。输入数据库历史索引哈希包括 `frames.db` `90ba3d51f2c5810d3b3176d5f92fc41ee7d412940b45277817a1c54adb3cf43e`、`dfm.db` `e52221c64bc057c69c6aeee463401899dac7f50657628c92e63a2d7c6fa2115e`、`render.db` `6b7262db35d8ff64c1a22d4c258e2e74d345d8a673ebbe28d94781cefd7b8518`。完整输入和每项不变量在三个 JSON 的 `inputs`、`evidence_boundary` 与各节中。

报告工作副本和同步策略见题录 `audit.md`。本文实验均为离线静态/CPU 复算，未进行真机、引擎修改或外部采集。
