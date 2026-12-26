# 三角洲手游遮挡剔除方案：软件遮挡（SOC）+ GPUDriven/HZB 剔除 · 架构流程与 Shader 源码

**逆向对象** com.tencent.tmgp.dfm v1.201.37119.49（libUE4.fix.so / libUE4.mem.bin）· 2026-12-26 ｜ **证据来源** 离线 pak 的 GLES global shader（glsl_global）、配置 ini、libUE4 反汇编与 SPIR-V 偏移

**一句话结论**：三角洲手游的遮挡剔除是两条并行车道——GPU 侧 HZB + GPUDriven 剔除（FHZBBuildCS 建 HZB，FGPUDrivenCullingCS 做视锥/距离/HZB 剔除，FGPUDrivenBuildDrawCS / FGPUDrivenInstancingCS 生成间接参数），CPU 侧软件遮挡剔除 SOC（r.so.* / r.SOC.* 一整组 CVar，三角形投影后按屏幕面积筛选 occluder，再由 0x111cb7a4 主驱动调度）。Android 上 r.AllowOcclusionQueries=0，硬件 occlusion query 被关掉；r.Mobile.AllowSoftwareOcclusion=True 打开 SOC，GPU 车道由 des.EnableClusterISMRender=1 等配置启用。关键数字：GPUDriven 4 个剔除变体、HZB 36 个变体、FGPUDrivenCullingCS 线程组 64×1×1、ClusterInstanceData 48 字节 / FinalClusterInstanceData 32 字节、SOC 主驱动 9672 字节。

**目录**

1. 全景：两条车道与总架构
2. GPU 车道：HZB 构建（FHZBBuildCS）
3. GPU 车道：FGPUDrivenCullingCS 剔除
4. GPU 车道：从计数到间接绘制
5. CPU 车道：软件遮挡剔除 SOC
6. 配置总表：遮挡剔除相关 CVar
7. GPU 车道：单帧时序与数据流
8. 边界与未确认项

## 一、全景：两条车道与总架构

**一句话结论**：剔除不是一个 pass，而是「GPU 侧 HZB 遮挡」与「CPU 侧软件遮挡」两条互不依赖的车道，最后在绘制提交处汇合。

全景（对应图1）：

- GPU 车道：`FHZBBuildCS` 从上一帧深度（`VisBufferTexture`）建 HZB → `FGPUDrivenCullingCS` 逐 ClusterInstance 做视锥、距离、HZB 遮挡测试 → `FGPUDrivenBuildDrawCS`/`FGPUDrivenInstancingCS` 生成间接参数 → ClusterISM 提交。
- CPU 车道：SOC 调度函数读 `r.SOC.*`/`r.so.*` → 主驱动 `0x111cb7a4` 把候选三角形投影到屏幕空间 → 按面积阈值筛选 occluder 列表 → 对 occludee 做遮挡测试。
- 硬件查询：Android 上 `r.AllowOcclusionQueries=0`（`AndroidEngine.ini:150`，覆盖 `DefaultEngine.ini:430` 的 `=1`）。
- 集群渲染：`des.EnableClusterISMRender=1`（`DefaultEngine.ini:1407`）。

| 层 | 实现 | 证据 |
|---|---|---|
| GPU 剔除 | `FGPUDrivenCullingCS` × 4 变体，64×1×1 线程组 | `1600_Compute_FGPUDrivenCullingCS_77805779be.glsl:16` |
| HZB 构建 | `FHZBBuildCS` × 36 变体，8×8 线程组 | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:14` |
| 间接参数 | `FGPUDrivenBuildDrawCS` × 2、`FGPUDrivenInstancingCS`、`FGPUDrivenCleanCS`、`FInitIndirectArgs1DCS` | `0611_Compute_FGPUDrivenBuildDrawCS_2ca249845c.glsl:16`、`0560_Compute_FGPUDrivenInstancingCS_28c28c7b98.glsl:16`、`0446_Compute_FGPUDrivenCleanCS_1f6256422d.glsl:4`、`0487_Compute_FInitIndirectArgs1DCS_2288988b5b.glsl:4` |
| CPU 软件遮挡 | 调度 `0x1058ed14`、主驱动 `0x111cb7a4`、面积筛选 `0x103ea048` 等 | `libUE4.fix.so` 函数地址（见 §五） |
| 硬件查询 | `r.AllowOcclusionQueries=0`（Android 覆盖为 0） | `AndroidEngine.ini:150`、`DefaultEngine.ini:430` |
| 集群渲染 | `des.EnableClusterISMRender=1` | `DefaultEngine.ini:1407` |

为什么是两条车道：HZB 剔除需要「上一帧深度」且只覆盖 GPU 可见的实例；SOC 不依赖上一帧，可以在 CPU 上对 occludee 做一次独立判定，两者互补。Android 关闭了硬件 occlusion query（`AndroidEngine.ini:150`），所以软件遮挡是唯一能替代它的 CPU 方案。

## 二、GPU 车道：HZB 构建（FHZBBuildCS）

**一句话结论**：`FHZBBuildCS` 在**一个 8×8 线程组**里把 2×2 像素的 min/max 深度逐级归约成 3 级 HZB，同时写出「最远深度（furthest）」和「最近深度（closest）」两张图，每级各一对。

流程（对应图2）：

1. 每个线程按 `gl_LocalInvocationIndex` 的位重排映射到 2×2 像素块；
2. `texelFetch(VisBufferTexture, ...)` 取 4 个 `uint` 位模式，`uintBitsToFloat` 转 float；
3. `min` 得到 furthest、`max` 得到 closest；
4. 写 `ci0`/`ci3`（level 0）；
5. 放进 `shared float[64]`，`barrier()`；
6. 线程 `gl_LocalInvocationIndex < 16` 各合并 4 个值写 level 1（`ci1`/`ci4`）；
7. 线程 `< 4` 再合并 4 个写 level 2（`ci2`/`ci5`）。

核心源码（0090 变体，节选）：

```glsl
layout(local_size_x = 8, local_size_y = 8, local_size_z = 1) in;

#define _Globals_PixelViewPortMinMax (cu_u[1])
#define _Globals_OutputViewportSize (cu_u[0].xy)
#define SPIRV_Cross_CombinedVisBufferTextureSPIRV_Cross_DummySampler cs0
uniform uvec4 cu_u[2];

layout(r32f) uniform writeonly highp image2D ci0;   // level0 furthest
layout(r32f) uniform writeonly highp image2D ci1;   // level1 furthest
layout(r32f) uniform writeonly highp image2D ci2;   // level2 furthest
layout(r32f) uniform writeonly highp image2D ci3;   // level0 closest
layout(r32f) uniform writeonly highp image2D ci4;   // level1 closest
layout(r32f) uniform writeonly highp image2D ci5;   // level2 closest
uniform highp usampler2D SPIRV_Cross_CombinedVisBufferTextureSPIRV_Cross_DummySampler;

shared float SharedFurthestDeviceZ[64];
shared float SharedClosestDeviceZ[64];
```

```glsl
// 2x2 像素读取 → min(furthest) / max(closest)
vec4 _105 = uintBitsToFloat(uvec4(
    texelFetch(SPIRV_Cross_CombinedVisBufferTextureSPIRV_Cross_DummySampler, ivec2(_90.xw), int(0u)).x,
    texelFetch(SPIRV_Cross_CombinedVisBufferTextureSPIRV_Cross_DummySampler, ivec2(_90.zw), int(0u)).x,
    texelFetch(SPIRV_Cross_CombinedVisBufferTextureSPIRV_Cross_DummySampler, ivec2(_90.zy), int(0u)).x,
    texelFetch(SPIRV_Cross_CombinedVisBufferTextureSPIRV_Cross_DummySampler, ivec2(_90.xy), int(0u)).x));
float _112 = min(min(_106, _107), min(_109, _110));   // furthest
float _115 = max(max(_106, _107), max(_109, _110));   // closest
if (all(lessThan(_76, _Globals_OutputViewportSize))) {
    imageStore(ci0, ivec2(_76), vec4(_112));
    imageStore(ci3, ivec2(_76), vec4(_115));
}
SharedFurthestDeviceZ[gl_LocalInvocationIndex] = _112;
SharedClosestDeviceZ[gl_LocalInvocationIndex] = _115;
barrier();
```

```glsl
// level1：线程 0..15 各合并 4 个值；level2：线程 0..3 再合并 4 个
if (gl_LocalInvocationIndex < 16u) {
    float _131 = SharedFurthestDeviceZ[gl_LocalInvocationIndex + 16u];
    ...
    float _146 = min(min(_112, _131), min(_136, _141));
    float _149 = max(max(_115, _133), max(_138, _143));
    if (all(lessThan(_150, _151))) { imageStore(ci1, ivec2(_150), vec4(_146)); imageStore(ci4, ivec2(_150), vec4(_149)); }
}
if (gl_LocalInvocationIndex < 4u) {
    float _182 = min(min(_161, SharedFurthestDeviceZ[_165]), min(SharedFurthestDeviceZ[_170], SharedFurthestDeviceZ[_175]));
    if (all(lessThan(_186, (_158 >> uvec2(1u))))) { imageStore(ci2, ivec2(_186), vec4(_182)); imageStore(ci5, ivec2(_186), vec4(_185)); }
}
```

| 项 | 值 | 证据 |
|---|---|---|
| 线程组 | 8×8×1 = 64 线程 | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:14` |
| 每线程输入 | 2×2 像素（4 次 texelFetch） | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:38` |
| level 0 输出 | `ci0` furthest、`ci3` closest | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:47-48` |
| level 1 | 线程 <16，`ci1`/`ci4` | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:58-76` |
| level 2 | 线程 <4，`ci2`/`ci5` | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:93-104` |
| 共享内存 | `SharedFurthestDeviceZ[64]`、`SharedClosestDeviceZ[64]` | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:30-31` |

36 个 `FHZBBuildCS` 变体：除了 0090 这种「VisBuffer 2×2 → 3 级」形态，还有 `ParentTextureMip` 单级下采样（`0370_Compute_FHZBBuildCS_1acb18ba12.glsl:8` 绑定 `ParentTextureMip`）等，覆盖不同的输入与输出组合。

## 三、GPU 车道：FGPUDrivenCullingCS 剔除

**一句话结论**：`FGPUDrivenCullingCS` 对每个 `ClusterInstanceData` 依次做「距离 → 视锥 → HZB 遮挡 → 近球保护」四道测试，通过后按 LOD 用 `imageAtomicAdd` 累加实例计数，写出 `FinalClusterInstanceData`。

流程（对应图3）：

1. `gl_GlobalInvocationID.x < NumClusterInstances` 才处理；
2. `NumInstancesAndNumLods & 0xFFFF == 0` → 写全 0 结束；
3. 距离测试：`(distance(BoundCenter, ViewPoint) - SphereRadius) > CullDistance` → 写全 0 结束；
4. 视锥测试：`BoundCenter·P - P.w > |BoundExtent|·|P.xyz|` 任一平面成立 → 写全 0 结束；
5. HZB 遮挡：8 角点经 `LastViewProjectMatrix` 投影到 NDC 包围盒，取 mip，4×4 `textureLod` 取 min，`_299.z < min` → 被遮挡；近球保护 `dist² < r²` → 不剔除；
6. LOD 选择：`UseDitheredLOD<=0` 单 LOD，`imageAtomicAdd(ci0, GPULodBuffer_FirstIndex + LOD)`；`UseDitheredLOD>0` 对 `[LODlo..LODhi]` 各做一次 atomicAdd；
7. 写 `FinalClusterInstanceData`。

输入/输出结构体（对应图4；SPIR-V `OpMemberDecorate` 实测偏移）：

| 结构 | 大小 | 成员（偏移） |
|---|---|---|
| `ClusterInstanceData`（ci2 输入） | 48 B | `FirstIndex`@0、`GPUInstanceBuffer_FirstIndex`@4、`GPULodBuffer_FirstIndex`@8、`NumInsatncesAndNumLods`@12、`BoundCenter`@16、`SphereRadius`@28、`BoundExtent`@32、`CullDistance`@44 |
| `FinalClusterInstanceData`（ci1 输出） | 32 B | `FirstIndex`@0、`GPUInstanceBuffer_FirstIndex`@4、`GPULodBuffer_FirstIndex`@8、`NumInstancesAndLodIndex`@12、`LocalIndex`@16（uvec4） |

位域细节（`1600_Compute_FGPUDrivenCullingCS_77805779be.glsl:195-196`、`1600_Compute_FGPUDrivenCullingCS_77805779be.glsl:224-226`）：

- `NumInsatncesAndNumLods` = bit[15:0] NumInstances | bit[23:16] NumLods | bit[31:24] 最高 LOD 索引
- `NumInstancesAndLodIndex` = bit[15:0] NumInstances | bit[23:16] 高 LOD | bit[31:24] 低 LOD

核心源码（1600 变体，节选）：

```glsl
struct ClusterInstanceData
{
    uint FirstIndex;
    uint GPUInstanceBuffer_FirstIndex;
    uint GPULodBuffer_FirstIndex;
    uint NumInsatncesAndNumLods;
    vec3 BoundCenter;
    float SphereRadius;
    vec3 BoundExtent;
    float CullDistance;
};

struct FinalClusterInstanceData
{
    uint FirstIndex;
    uint GPUInstanceBuffer_FirstIndex;
    uint GPULodBuffer_FirstIndex;
    uint NumInstancesAndLodIndex;
    uvec4 LocalIndex;
};
```

```glsl
// 距离剔除：球心到视点距离 - 半径 > CullDistance → 剔除
_157 = _Globals_ViewPoint;
_158 = distance(_139.BoundCenter, _157);
if ((_158 - _139.SphereRadius) > _139.CullDistance)
{
    _163 = false;
    break;
}
```

```glsl
// 视锥测试（2 组平面）：BoundCenter·P - P.w vs |BoundExtent|·|P.xyz|
if (any(greaterThan((_139.BoundCenter.zzzz * _Globals_FrustumPlanes(2) + (_139.BoundCenter.yyyy * _Globals_FrustumPlanes(1) + (_139.BoundCenter.xxxx * _Globals_FrustumPlanes(0)))) - _Globals_FrustumPlanes(3), _199 * abs(_Globals_FrustumPlanes(2)) + (_196 * abs(_Globals_FrustumPlanes(1)) + (_193 * abs(_Globals_FrustumPlanes(0)))))))
{
    _220 = false;
    break;
}
```

```glsl
// HZB 遮挡：8 角点投影 → NDC 包围盒 → 取 mip → 4×4 textureLod 取 min
vec4 _427 = min(min(min(min(vec4(1.0), vec4(textureLod(HZBTexture, _353, _356).x, ...)), ...), ...), ...);
if (_299.z < min(min(_427.x, _427.y), min(_427.z, _427.w)))
{
    _439 = false;   // 被遮挡
    break;
}
// 近球保护：球心距视点 < 半径 → 不剔除
bool _440 = _439 || lessThan(_300 * _300, vec3(_139.SphereRadius * _139.SphereRadius)).x;
```

```glsl
// LOD 选择 + 计数
uint _454 = (_139.NumInsatncesAndNumLods >> 16u) & 255u;          // 低 LOD
uint _455 = ((_139.NumInsatncesAndNumLods >> 24u) & 255u) - 1u;   // 高 LOD
...
uint _514 = imageAtomicAdd(ci0, int(_139.GPULodBuffer_FirstIndex + _511), _148);
```

4 个变体：

| 变体文件 | 差异 |
|---|---|
| `1600_Compute_FGPUDrivenCullingCS_77805779be.glsl` | 基础版：距离→视锥→HZB→LOD，`ci0` 计数、`ci1` 输出 |
| `1664_Compute_FGPUDrivenCullingCS_7cd8cfbec6.glsl` | HZB 采样改为整数 texel 坐标 + `findMSB` 选 mip（`1664_Compute_FGPUDrivenCullingCS_7cd8cfbec6.glsl:168`、`1664_Compute_FGPUDrivenCullingCS_7cd8cfbec6.glsl:177-178`），输出缓冲改为 `ci2` |
| `2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl` | `CullingMode` 位掩码 + `iimageBuffer ci1` 统计计数 |
| `3209_Compute_FGPUDrivenCullingCS_f25aebe001.glsl` | `CullingMode` + 统计 + 整数 texel 版 HZB 采样（与 1664 同） |

`2938` 的 `CullingMode`（`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:43`）语义：`bit0=1` 时距离不通过不早退（`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:104`）、`bit1=1` 时视锥不通过不早退（`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:134`）、`bit2=1` 时 HZB 判定被遮挡也不早退（`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:187`）；同时写 `ci1[0]=NumClusterInstances`（`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:80`），并用 `imageAtomicAdd` 累加 `ci1[3]`（距离后）、`ci1[1]`（视锥后）、`ci1[2]`（HZB 后）三个计数（`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:109`、`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:136`、`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:193`）。输入输出缓冲在 `2938` 里换成了 `ci3`（输入）/`ci2`（输出）（`2938_Compute_FGPUDrivenCullingCS_df0ee0eeef.glsl:59-68`）。

注意：1600 只做了 2 组视锥平面（`FrustumPlanes(0..3)` 与 `FrustumPlanes(4..7)`，`1600_Compute_FGPUDrivenCullingCS_77805779be.glsl:112`、`1600_Compute_FGPUDrivenCullingCS_77805779be.glsl:117`）；四个变体都只有这 2 组（8 个平面槽），与标准 6 平面视锥不同。

## 四、GPU 车道：从计数到间接绘制

**一句话结论**：剔除只产出「每个 LOD 有多少实例」的计数，`FGPUDrivenBuildDrawCS` 把计数拆成「首 LOD 计数 + 其余 LOD 计数和 + 非零 draw 位图」，`FGPUDrivenInstancingCS` 再把 cluster 的实例写进重排后的实例索引缓冲，`FInitIndirectArgs1DCS` 算 dispatch 数。

流程（对应图5）：

1. `FGPUDrivenCullingCS` 写 `ci0[LOD]` 实例数（`imageAtomicAdd`）；
2. `FGPUDrivenBuildDrawCS` 读 `ci0` + `cs1`（draw 描述）：`ci0[drawIndex*5+1] = ci0[首 LOD]`，`ci1[draw] = 其余 LOD 计数和`，`ci2` 位图标记非零 draw；
3. `FGPUDrivenInstancingCS` 按 cluster 遍历 LOD 区间，累加前面 LOD 计数得到偏移，写 `ci1[偏移] = FirstIndex + i`；
4. `FInitIndirectArgs1DCS` 用 `ci1[InputCountOffset]` 算 dispatch 数，写 indirect args 前 3 个 uint；
5. `FGPUDrivenCleanCS` 在下一帧前清零 `ci0/ci1/ci2`。

`FGPUDrivenBuildDrawCS`（0611 变体，58 行）：

```glsl
if (gl_GlobalInvocationID.x < _Globals_NumIndirectDraws)
{
    uint _45 = (gl_GlobalInvocationID.x * 5u) + 1u;
    uvec4 _47 = texelFetch(cs1, int(gl_GlobalInvocationID.x));   // draw 描述
    uint _48 = _47.x;   // 首 LOD 索引
    uint _49 = _47.y;   // LOD 数
    uint _51 = 0u;
    for (uint _54 = 1u; _54 <= _49; ) {                          // 其余 LOD 计数求和
        _51 += texelFetch(cs0, int((_48 > 0u) ? (_48 - _54) : 0u)).x;
        _54++;
    }
    imageStore(ci0, int(_45), uvec4(texelFetch(cs0, int(_48)).x));   // 首 LOD 计数
    if (texelFetch(cs0, int(_48)).x > 0u) {
        uint _78 = imageAtomicOr(ci2, int(gl_GlobalInvocationID.x / 32u), 1u << ((gl_GlobalInvocationID.x % 32u) & 31u));
    }
    imageStore(ci1, int(gl_GlobalInvocationID.x), uvec4(_51));        // 其余 LOD 计数和
    if ((_Globals_ForceLOD >= 0) && (uint(_Globals_ForceLOD) != _49)) {
        imageStore(ci0, int(_45), uvec4(0u));
    }
}
```

`FGPUDrivenInstancingCS`（0560 变体）：

```glsl
// 单 LOD 路径（UseDitheredLOD <= 0）
uint _75 = ci2[gl_GlobalInvocationID.x].GPULodBuffer_FirstIndex + ((ci2[gl_GlobalInvocationID.x].NumInstancesAndLodIndex >> 16u) & 65535u);
for (uint _80 = ci2[gl_GlobalInvocationID.x].GPULodBuffer_FirstIndex; _80 < _75; ) {
    _77 += imageLoad(ci0, int(_80)).x;          // 前面 LOD 计数累加 → 偏移
    _80++;
}
int _88 = int(ci2[gl_GlobalInvocationID.x].GPUInstanceBuffer_FirstIndex + _77);
for (uint _90 = 0u; _90 < _69; ) {               // 写实例索引
    imageStore(ci1, int(uint(_88) + _90), uvec4(ci2[gl_GlobalInvocationID.x].FirstIndex + _90));
    _90++;
}
```

`FGPUDrivenCleanCS` 与 `FInitIndirectArgs1DCS`：

```glsl
// 0446：帧前清零三个计数/索引缓冲
imageStore(ci0, int(gl_GlobalInvocationID.x), uvec4(0u));
imageStore(ci1, int(gl_GlobalInvocationID.x), uvec4(0u));
imageStore(ci2, int(gl_GlobalInvocationID.x), uvec4(0u));
```

```glsl
// 0487：dispatch 计数 = (ci1[InputCountOffset] * Multiplier + Divisor - 1) / Divisor
imageStore(ci0, int(0u), uvec4((((ci1[_Globals_InputCountOffset] * _Globals_Multiplier) + _Globals_Divisor) - 1u) / _Globals_Divisor));
imageStore(ci0, int(1u), uvec4(1u));
imageStore(ci0, int(2u), uvec4(1u));
```

| Shader | 作用 | 证据 |
|---|---|---|
| `FGPUDrivenBuildDrawCS`（0611） | 首 LOD 计数 → `ci0[draw*5+1]`；其余 LOD 和 → `ci1[draw]`；非零 draw 位图 → `ci2` | `0611_Compute_FGPUDrivenBuildDrawCS_2ca249845c.glsl:33-56` |
| `FGPUDrivenBuildDrawCS`（0661） | 同上，多 `imageAtomicAdd(ci3,5)` 记录 draw 总数 | `0661_Compute_FGPUDrivenBuildDrawCS_30dcd9461b.glsl:32` |
| `FGPUDrivenInstancingCS` | 按 cluster 的 LOD 区间写重排实例索引 `ci1` | `0560_Compute_FGPUDrivenInstancingCS_28c28c7b98.glsl:58-68` |
| `FGPUDrivenCleanCS` | 清零 `ci0/ci1/ci2` | `0446_Compute_FGPUDrivenCleanCS_1f6256422d.glsl:11-13` |
| `FInitIndirectArgs1DCS` | 算 dispatch 数写 indirect args 前 3 个 uint | `0487_Compute_FInitIndirectArgs1DCS_2288988b5b.glsl:20-22` |

## 五、CPU 车道：软件遮挡剔除 SOC

**一句话结论**：SOC 是 CPU 端的软件遮挡剔除——候选 occluder 三角形投影后按屏幕面积阈值筛选，配置挂在 `r.so.*`、`r.SOC.*`、`r.SkipSocCollectData*` 三组 CVar 上；调度入口 `0x1058ed14`，主驱动 `0x111cb7a4`。

流程（对应图7）：

1. 配置：`r.SOC.TriggerOpt`（`0x203a10d8`）、`r.SOC.AllowAsyncProcess`（`0x1f5ac07c`）、`r.SkipSocCollectData`（`0x203a1190`）、`r.so.*`，全部注册在 `0x1a372c20`；
2. 调度 `0x1058ed14`（2592 B）：
   - `AllowAsyncProcess == 0` → `0x1058f4bc`（`0x1058ed70`、`0x1058ed80`）；
   - 否则看 `r.SkipSocCollectData`：`==2` → `0x1058f5d8`（`0x1058ed7c-0x1058ed84`），`==1` → `0x1058f604`（`0x1058ed88-0x1058ed8c`），其它 → `0x1058ed90`；
   - `0x1058f5d8`：比较 `[x8+0x34]` 与 `[x8+0x44]`，前者 ≥ 后者时把 `[x8+0x44]` 写成前者 + `r.SkipSocCollectDataTimeInterval`（`0x1f5ac084`）（`0x1058f5e0-0x1058f5fc`）；
   - `0x1058f604`：查字节 `[0x1f5a8204]` 的 bit0（`0x1058f608-0x1058f60c`）；
   - 两个调用点调 `0x111cb7a4`：`0x1058efb8`（栈上对象）、`0x1058f52c`（先 `0x112ac064` 分配 `0x3070` 字节，`0x1058f4d4`）；
3. 主驱动 `0x111cb7a4`（9672 B，调用者只有 `0x1058ed14`）：读 `MaxDistanceForOccluder`（`0x1f5ac064`，`0x111cb8a0`）、`MaxDistanceForInstanceOccluder`（`0x1f5ac068`，`0x111cb8a4`）、`MaxOccluderNum`（`0x1f5ac070`，`0x111cb944`）、`MinScreenRadiusForOccluder`（`0x1f5ac05c`，`0x111cbd10`）、`MinBoundingBoxScreenRadiusForOccluder`（`0x1f5ac060`，`0x111cbd3c`）、`VisualizeBuffer`（`0x1f5ac0b0`，`0x111cbd6c`）、`TriggerOpt`（`0x203a10d8`，`0x111cd7e0`、`0x111cda54`）；
4. 面积筛选 `0x103ea048`：`fabs` 有向面积 → 按 `r.so.OccluderUsesSphereScreenSize`（`0x203a1120`）在 `0x1f5ac05c`/`0x1f5ac060` 间选阈值（`csel` @ `0x103ea28c`）→ `fcmp` + `b.mi` 跳过小于阈值者（`0x103ea294-0x103ea298`）；
5. 通过者写入 `[x19+0x38]` 指向的数组，`0x80` 字节/条（`add x22, x9, x8, lsl #7` @ `0x103ea2c0`）。

CVar 注册（都在 `0x1a372c20`）：

| CVar | 静态存储地址 | 注册默认 / ini | 证据 |
|---|---|---|---|
| `r.AllowSoftwareOcclusion` | — | 默认 0 | `libUE4.fix.so @0x1a372460`（`mov w2, wzr`） |
| `r.Mobile.AllowSoftwareOcclusion` | — | 默认 1；`AndroidEngine.ini:23 = True`；`DefaultEngine.ini:488 = 1` | `libUE4.fix.so @0x1a3724c4`（`mov w2, #1`） |
| `r.so.MinScreenRadiusForOccluder` | `0x1f5ac05c` | — | `libUE4.fix.so @0x1a376280` |
| `r.so.MinBoundingBoxScreenRadiusForOccluder` | `0x1f5ac060` | `DefaultEngine.ini:1185 = 0.005` | `libUE4.fix.so @0x1a3762cc` |
| `r.so.MaxDistanceForOccluder` | `0x1f5ac064` | — | `libUE4.fix.so @0x1a376318` |
| `r.so.MaxDistanceForInstanceOccluder` | `0x1f5ac068` | — | `libUE4.fix.so @0x1a376364` |
| `r.so.InstanceOccluderCheckInScreen` | `0x1f5ac06c` | — | `libUE4.fix.so @0x1a3763b0` |
| `r.so.MaxOccluderNum` | `0x1f5ac070` | — | `libUE4.fix.so @0x1a3763fc` |
| `r.so.SIMD` / `r.so.SIMDMT` | `0x1f5ac074` / `0x1f5ac078` | `DefaultEngine.ini:1184 SIMDMT=0` | `libUE4.fix.so @0x1a376448`、`libUE4.fix.so @0x1a376494` |
| `r.SOC.AllowAsyncProcess` | `0x1f5ac07c` | — | `libUE4.fix.so @0x1a37652c` |
| `r.so.ThreadName` | `0x1f5ac080` | — | `libUE4.fix.so @0x1a3766f4` |
| `r.SkipSocCollectDataTimeInterval` | `0x1f5ac084` | — | `libUE4.fix.so @0x1a37678c` |
| `r.so.VisualizeBuffer` | `0x203a10b0` | — | `libUE4.fix.so @0x1a3764e0` |
| `r.SOC.TriggerOpt` | `0x203a10d8` | `AndroidEngine.ini:300 = 2`；`DefaultOpenWorldSettings.ini:677` 场景覆盖 2 | `libUE4.fix.so @0x1a376578` |
| `r.SOC.MallocCombine` | `0x203a10f0` | `AndroidEngine.ini:301 = True` | `libUE4.fix.so @0x1a3765c4` |
| `r.so.EnableStealWork` | `0x203a1108` | — | `libUE4.fix.so @0x1a376610` |
| `r.so.OccluderUsesSphereScreenSize` | `0x203a1120` | — | `libUE4.fix.so @0x1a37665c` |
| `r.SkipSocCollectData` | `0x203a1190` | — | `libUE4.fix.so @0x1a376740` |

调度与主驱动：

| 函数 | 大小 | 职责（按反汇编） |
|---|---|---|
| `0x1058ed14` | 2592 B | 先看 `r.SOC.AllowAsyncProcess`（`0x1f5ac07c`，`0x1058ed70`）：为 0 → `0x1058f4bc`；非 0 再看 `r.SkipSocCollectData`（`0x203a1190`，`0x1058ed78`）：`==2` → `0x1058f5d8`、`==1` → `0x1058f604`、其它 → `0x1058ed90`（`0x1058ed7c-0x1058ed8c`）。`0x1058f5d8` 比较 `[x8+0x34]` 与 `[x8+0x44]`，前者不小于后者时把 `[x8+0x44]` 写成前者 + `[0x1f5ac084]`（`r.SkipSocCollectDataTimeInterval`，`0x1058f5e0-0x1058f5fc`）；`0x1058f604` 查字节 `[0x1f5a8204]` 的 bit0（`0x1058f608-0x1058f60c`）。两个调用点都调 `0x111cb7a4`：`0x1058efb8`（栈上对象）与 `0x1058f52c`（先 `0x112ac064` 分配 `0x3070` 字节，`0x1058f4d4`） |
| `0x111cb7a4` | 9672 B | 主驱动，调用者只有 `0x1058ed14` 的两个 `bl`。读 `r.so.MaxDistanceForOccluder`（`0x1f5ac064`，`0x111cb8a0`）、`r.so.MaxDistanceForInstanceOccluder`（`0x1f5ac068`，`0x111cb8a4`）、`r.so.MaxOccluderNum`（`0x1f5ac070`，`0x111cb944`）、`r.so.MinScreenRadiusForOccluder`（`0x1f5ac05c`，`0x111cbd10`）、`r.so.MinBoundingBoxScreenRadiusForOccluder`（`0x1f5ac060`，`0x111cbd3c`）、`r.so.VisualizeBuffer`（`0x1f5ac0b0`，`0x111cbd6c`）以及 `r.SOC.TriggerOpt`（`0x203a10d8`，`0x111cd7e0`、`0x111cda54`） |
| `0x103ea048` | 4556 B | 三角形有向面积 `fabs` 后与阈值比较（见下）。静态调用图里找不到直接 `bl` 调用者 |
| `0x103e20ac`、`0x103eb214`、`0x103ed1b4`、`0x135c1658`、`0x135c1c4c`、`0x103ed6b4` | 1848/1456/1280/1272/1528/2020 B | 同组候选函数（大小与 0x103ea048 相近），本轮未逐函数核对职责 |

核心指令（`0x103ea048` 面积筛选，节选）：

```
0x103ea270: fabs   s0, s0            ; |有向面积|
0x103ea274: ldrb   w8, [x22, #0x120] ; r.so.OccluderUsesSphereScreenSize (0x203a1120)
0x103ea278: adrp   x9, #0x1f5ac000
0x103ea27c: add    x9, x9, #0x5c     ; r.so.MinScreenRadiusForOccluder (0x1f5ac05c)
0x103ea280: cmp    w8, #0
0x103ea284: adrp   x8, #0x1f5ac000
0x103ea288: add    x8, x8, #0x60     ; r.so.MinBoundingBoxScreenRadiusForOccluder (0x1f5ac060)
0x103ea28c: csel   x8, x8, x9, eq    ; w8==0 取 0x60，否则取 0x5c
0x103ea290: ldr    s1, [x8]
0x103ea294: fcmp   s0, s1
0x103ea298: b.mi   #0x103ea360     ; s0 < s1 → 跳过
0x103ea29c: ldr    x9, [x19, #0x38] ; 目标数组
...
0x103ea2c0: add    x22, x9, x8, lsl #7   ; 0x80 字节/条
```

命名差异：二进制里没有 `SDOC` 字面量，只有 `SoftwareOcclusionCulling` 与 `r.so.*`/`r.SOC.*`；本文把这套实现称 SOC，不把 SDOC 当独立系统。

外围：

- `UPrimitiveComponent::bNotAsSocOccluder`（`AIOHeader.hpp:20779`）：单个图元可禁掉 SOC occluder 资格。
- `UEngine::SoftwareOcclusionCullingMeshMaterialName` / `SoftwareOcclusionCullingMeshMaterial`（`AIOHeader.hpp:29320`）：SOC 可视化/调试材质。
- 统计字符串：`SocOccluderNum`、`SocOccludeeNum`、`SocProcessTrisNum` 存在于 `libUE4.fix.so` 字符串表。
- GM 开关：`GMHandleLogic.lua:2963`、`GMHandleLogic.lua:3274`、`GMHandleLogic.lua:4407`、`GMHandleLogic.lua:4413`；可视化 `GPTUECommand.lua:100`（`r.so.VisualizeBuffer 1`）。

## 六、配置总表：遮挡剔除相关 CVar

**一句话结论**：Android 上硬件 occlusion query 关闭、SOC 开启（r.Mobile.AllowSoftwareOcclusion=True）、预计算可见性默认关闭，其余按场景/画质档覆盖；r.HZBOcclusion 有注册但静态镜像读不到默认值。

| CVar | 注册默认（仅填已核对） | Android 配置 | 证据 |
|---|---|---|---|
| `r.AllowOcclusionQueries` | 1 | 0（覆盖） | `DefaultEngine.ini:430`、`AndroidEngine.ini:150`、`libUE4.fix.so @0x1a3735d8` |
| `r.Mobile.AllowSoftwareOcclusion` | 1 | True | `libUE4.fix.so @0x1a3724c4`、`AndroidEngine.ini:23`、`DefaultEngine.ini:488` |
| `r.AllowSoftwareOcclusion` | 0 | — | `libUE4.fix.so @0x1a372460` |
| `r.HZBOcclusion` | 见注 | — | `libUE4.fix.so @0x1a390344`、`libUE4.fix.so @0x19cadf7c`、`libUE4.fix.so @0x19caf2cc` |
| `r.InstanceCulling.OcclusionCull` | 0 | — | `libUE4.fix.so @0x19de0954` |
| `r.SceneCulling.Precomputed` | 0 | — | `libUE4.fix.so @0x1a3717e8` |
| `r.SceneCulling.Async.Query` / `Async.Update` | 1 / 1 | — | `libUE4.fix.so @0x1a3718b0`、`libUE4.fix.so @0x1a37184c` |
| `r.SOC.TriggerOpt` | — | 2 | `AndroidEngine.ini:300`、`DefaultOpenWorldSettings.ini:677` |
| `r.SOC.MallocCombine` | — | True | `AndroidEngine.ini:301` |
| `r.SOC.AllowCacheGeomPrims` | — | False | `DefaultEngine.ini:1248` |
| `r.so.SIMDMT` | — | 0 | `DefaultEngine.ini:1184` |
| `r.so.MinBoundingBoxScreenRadiusForOccluder` | — | 0.005 | `DefaultEngine.ini:1185` |
| `r.Mobile.SupportGPUScene` | — | False | `DefaultEngine.ini:501` |
| `des.EnableClusterISMRender` | — | 1 | `DefaultEngine.ini:1407` |
| `r.Mobile.EnableMovableLightCSMShaderCulling` | 1 | True | `DefaultEngine.ini:491`、`libUE4.fix.so @0x10404720` |
| `r.Mobile.Shadow.CSMShaderCullingMethod` | — | 0 | `DefaultEngine.ini:497` |
| `r.CDLOD.AllowClipRectCull` | — | 1 | `DefaultEngine.ini:1167` |

`r.HZBOcclusion` 在 `0x1a390344-0x1a390360` 注册：字符串 `r.HZBOcclusion` 传给 `x1`、存储地址 `0x203a1da8` 传给 `x2`、`x3=xzr`、`w4=0x20`，调用点前没有显式默认值装载，静态镜像读不到初值；`0x19cadf7c` 与 `0x19caf2cc` 用 `FindConsoleVariable("r.HZBOcclusion")`（`w2=#1`）在运行时取指针，默认值待实机确认。

## 七、GPU 车道：单帧时序与数据流

**一句话结论**：HZB 是「上一帧的深度」建出来的，所以第 N 帧的剔除用的是第 N-1 帧的 HZB；`LastViewProjectMatrix` 也是上一帧的 view-projection，两者必须同帧对齐。

单帧时序（对应图6）：

帧 N：

1. BasePass 写深度 + VisBuffer；
2. `FHZBBuildCS` 写 HZB(N)；
3. 提交：用 HZB(N-1) 剔除。

帧 N+1：

1. `FHZBBuildCS` 读深度 → HZB(N+1)；
2. `FGPUDrivenCullingCS` 用 HZB + 视锥 → 可见集；
3. `FGPUDrivenBuildDrawCS` / `FGPUDrivenInstancingCS` → 间接参数；
4. 提交：只画可见实例。

跨帧依赖：HZB(N) 供下一帧剔除；HZB 的 `LastViewProjectMatrix`（`1600_Compute_FGPUDrivenCullingCS_77805779be.glsl:48`）说明剔除用上一帧的 view-projection 做投影，与 HZB(N) 对齐。

| 阶段 | 读 | 写 | 证据 |
|---|---|---|---|
| `FHZBBuildCS` | 上一帧深度（`VisBufferTexture`） | HZB 3 级（`ci0..ci5`） | `0090_Compute_FHZBBuildCS_06bdffba81.glsl:47-48` |
| `FGPUDrivenCullingCS` | HZB、`ClusterInstanceData`、`FrustumPlanes`、`ViewPoint`、`LastViewProjectMatrix` | `FinalClusterInstanceData`、`ci0` 计数 | `1600_Compute_FGPUDrivenCullingCS_77805779be.glsl:48-51` |
| `FGPUDrivenBuildDrawCS` | `ci0`、`cs1` | `ci0`、`ci1`、`ci2` | `0611_Compute_FGPUDrivenBuildDrawCS_2ca249845c.glsl:35-52` |
| `FGPUDrivenInstancingCS` | `ci2`、`ci0` | 重排实例索引 `ci1` | `0560_Compute_FGPUDrivenInstancingCS_28c28c7b98.glsl:58-68` |
| `FInitIndirectArgs1DCS` | `ci1` | indirect args | `0487_Compute_FInitIndirectArgs1DCS_2288988b5b.glsl:20-22` |

CPU SOC 车道不在这条时序里：它在帧内独立调度（`0x1058ed14` 读 `r.SOC.TriggerOpt`），不依赖 HZB，也不依赖上一帧深度。

## 八、边界与未确认项

- **r.HZBOcclusion 默认值**：注册点 `0x1a390344-0x1a390360` 无显式默认值装载，静态镜像读不到初值；运行时在 `0x19cadf7c`、`0x19caf2cc` 通过 `FindConsoleVariable` 取指针。
- **SOC 主驱动后半段**：`0x111cb7a4` 里「深度测试 / 写深度缓冲」的逐行逻辑未跟完，本文只覆盖到 occluder 列表构建与调度。
- **SDOC 命名**：二进制无 `SDOC` 字面量，本文按 `SoftwareOcclusionCulling` 称为 SOC；如你在别处看到 SDOC，需再确认是否同一系统。
- **视锥平面数**：四个变体都是 2 组 vec4 平面测试（共 8 个平面槽），与标准 6 平面视锥不同，实际裁剪语义需结合渲染侧传参确认。
- **FGPUDrivenCullingCS 的 CullingMode 变体**（2938/3209）具体由谁置位、何时用哪个变体，本轮未定位到调用方。
- **FramePrediction**：`r.Mobile.FramePrediction` 默认 1、`FFramePredictionStoreStaticColorAndDepth` 等 shader 存在，但它属于帧复用优化，不在本文遮挡剔除主线内。

## 参考资料

- `libUE4.fix.so` / `libUE4.mem.bin`：`F:\dfm-re-kit.tar\dfm-re-kit\binaries\1.201.37119.49\`
- GLES global shader 反编译：`F:\dfm-re-kit.tar\dfm-re-kit\artifacts\pak_parsed\glsl_global\`
- 解密配置：`F:\dfm-re-kit.tar\dfm-re-kit\artifacts\pak\DeltaForce\Config\`
- 反射 SDK：`F:\dfm-re-kit.tar\dfm-re-kit\resources\andueprober\dfm-1.201.37119.49\AIOHeader.hpp`
- 反编译 Lua：`F:\dfm-re-kit.tar\dfm-re-kit\artifacts\lua\`
- 配套图文版（含 7 张 SVG 图）：`E:\AiDoc\三角洲手游-遮挡剔除方案-软件遮挡SOC与GPUDriven-HZB剔除-架构流程与Shader源码.html`
