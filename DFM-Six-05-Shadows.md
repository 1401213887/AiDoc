# 移动阴影缓存、动态投影与局部刷新

[六项总览](DFM-Six.md) · [离线阅读](DFM-Six.html#s5) · [逐笔绘制查询](DFM-Six.html#draws)

**GR 最值得先测的是哪些静态物体迫使整级缓存重建，以及哪些几何在不同投影区重复提交。** 本次复算 DFM 五帧的 88 笔补画，共 211,596 个提交三角形，其中 20 对在同帧两区使用相同索引区间、顶点流和着色程序。每对只计第二次，共 65,653 面，占 31.03%。两区视口不同，20 对的顶点常量偏移也各不相同，不能将这个比例当作可节省的 GPU 时间。另一项新增证据来自 Android 静态程序，动态转静态支持按对象重设等待值、定期递减和到期复查，适合用来设计 GR 的稳定期实验。

**证据范围**　DFM 静态样本为 Android **1.201.37119.49**，ARM64 Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。原生地址均指向[该版图形程序](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so)，另列包内 INI 和外部档位。烬区 J、攀升 P 的 [15 份 Vulkan 历史帧](file:///F:/dfm-workspace/reports/Frame-Inventory-20261228.tsv#L2)**版本未知**，是独立截图。H/L 取自文件名，P2L、P3L 的事件号按提交顺序推算，见[锚点说明](file:///F:/dfm-workspace/reports/Frame-Samples-20261228.md#L68)。GR 以 [5.5.4、++GR+DevTest、CL 1374017](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L2) 的本机源码为准。下文均未测得 GPU 毫秒数。

## 一、历史帧里的阴影图怎样更新

沿着主着色的方向光比较采样反查同帧图像，再找它作为 D16 深度附件的写入。15 帧合计 2,284 笔绘制绑定该比较采样。10 帧使用 2048×1024 图，未找到同图深度附件写入，仍有读者。另 5 帧使用 3072×1024 图，[附件](file:///F:/dfm-workspace/reports/Frame-Targets-20261228.tsv#L18) 为 `LOAD/STORE`，[深度通道](file:///F:/dfm-workspace/reports/Frame-Passes-20261228.tsv#L22) 无颜色附件。仅据宽度无法认定三级都在更新，未见写入也无法推得静态缓存命中率。

以 J3H 为例，[131 和 168](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L657) 各用 6 个索引、1 个实例，深度测试 ALWAYS，读 [ShadowDepthTexture 32521](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L5203) 写入 32524。两笔各自之后紧跟 LESS_OR_EQUAL 深度补画。五帧的十笔恢复都用 [VS 050a0737](file:///F:/dfm-workspace/reports/Frame-Programs-20261228.tsv#L226) 和 [PS 4c0cae24](file:///F:/dfm-workspace/reports/Frame-Programs-20261228.tsv#L71)。VS 命中存在别名的 Global 1091，PS 有一次纹理读和 FragDepth 输出，未精确命中该版 Global。它们支持“从另一张图恢复深度后继续画”，尚不能定位源图的写入帧或内容，也没有显示下节的 80 矩形实例化分支。

两个裁剪区 A、B 起点为 (4,4)、(1028,4)，均为 1016×1016。每次更新的裁剪面积合计 `2×1016² = 2,064,512`，占整图 65.63%。假设矩形全覆盖，每点只读写各一个 D16，逻辑数据量为 `2,064,512×4 / 2²⁰ ≈ 7.88 MiB`。这只是估量复制规模，实际片元覆盖、压缩、片上保留及附件载入存储都可能改变外存流量。

### 新增复算 · 相同笔数下的负载差异

表中 A、B 分别给出补画笔数和提交三角形数，排除恢复矩形。裁剪列统计 PS 含 Kill 的补画。配对列每对只计 B 一侧。末列为[方向光比较采样的绘制数](file:///F:/dfm-workspace/reports/Frame-Shadow-20261228.tsv#L2)，不代表通过分支的像素数。

| 帧与原始事件 | A 笔 / 面 | B 笔 / 面 | 裁剪笔数 | 跨区对 / 面 | PCF 绘制 |
|---|---:|---:|---:|---:|---:|
| [J3H](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L657) | 6 / 32,987 | 22 / 27,293 | 3 | 4 / 10,903 | 262 |
| [P2H](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L2124) | 10 / 23,091 | 12 / 30,271 | 1 | 4 / 18,496 | 250 |
| [P2L](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L2467) | 6 / 20,836 | 16 / 34,430 | 3 | 6 / 20,836 | 252 |
| [P3H](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L2815) | 5 / 13,635 | 3 / 7,709 | 0 | 3 / 7,709 | 159 |
| [P3L](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L3051) | 5 / 13,635 | 3 / 7,709 | 0 | 3 / 7,709 | 159 |
| 合计 | 32 / 104,184 | 56 / 107,412 | 7 | 20 / 65,653 | 1,082 |

复算用 `TRIANGLE_LIST` 的 `n × instances / 3`，88 笔实例数都是 1。帧内按 IB、字节偏移、索引类型、首索引、索引数、顶点偏移、首实例、实例数、拓扑、VS/PS 完整摘要匹配，再逐槽比较 `vertex_stream`（缓冲、偏移、步长、输入频率和属性），数据见[只读帧库](file:///F:/dfm-workspace/index/frames.db)。对比范围仅限同一帧 A 与 B，匹配均一对一。未对常量内容、变换或角色身份作等同假设。

- **少画几笔也可能交更多面。** J3H 的 A 区只有 6 笔，单是 141 就有 55,572 / 3 = 18,524 面。B 区有 22 笔，总面数反少 5,694。P2H 与 P2L 都有 22 笔，后者多 1,904 面。H/L 标签无法隔离场景变化。
- **跨区重合程度随帧而变。** P2L 的 A 区 6 笔全部在 B 找到搭档。155→191 同用 IB 590232、偏移 831104、首索引 6594，均为 564 面。[VS 常量](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L21669) 从 670144 变到 690112。P3 两帧则都是 B 的 3 笔全部在 A 找到搭档。若要减少提交，先检查各级投影包围体是否确有重叠需求。
- **裁剪成本另算。** 7 笔含 Kill 的补画只占 6,257 面，约 2.96%。大三角形、双面和材质纹理读仍可能使片元成本偏高。不能按面数直接削减这部分预算。

### 反例 · 投影、预写和接收要分开

[P2L@196](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L2476) 在上述 B 区向 D16 写深度，材质采样 [589519](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L21684)，与 191 同为 1,692 索引、同一 PS，VS 却分别采用[八权重与四权重输入](file:///F:/dfm-workspace/reports/Shader-Delta-Caster-20261229.md#L11)，不能合并。另一个同为 1,692 索引的 [J4H@142](file:///F:/dfm-workspace/reports/Shader-Delta-Prewrite-20261229.md#L13) 在主视图预写，后续与 766 着色配对。按索引数或 discard 判投影都会误计。

[J3H@282](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L687) 为 GREATER_OR_EQUAL、写深度、颜色掩码 0。[1324](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L935) 为 EQUAL、不写深度、颜色掩码 15，读 [PRT 32709 与 PCF 32524](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L8052)。[旧口径七对](file:///F:/dfm-workspace/reports/Frame-Foliage-20261228.tsv#L2)中只有三对含这次 PCF 读取。五帧 88 笔与各自帧的预写候选未匹配到相同 IB 绑定和偏移，也未读相同遮罩图，见[匹配规则](file:///F:/dfm-workspace/tools/frame_foliage.py#L117)。不能据此排除源图已有其投影，或阴影视图换用了代理和其他 LOD。

## 二、DFM 静态实现把哪几种工作分开

### 静态缓存、级联和对象选择

[项目设置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L491)分别声明静态与 CSM 接收、移动阴影缓存，另在 [L535–540](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L535) 写移动编译上限 3 和滚动开关 1。[方向光](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L42550)还有 `bEnableShadowCache`。组件的[动态、缓存瓦片、每帧更新、静态投影](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L24246)分别存储。字段存在只能证明有独立表达能力。

| 外部 Android 档位 | L1 | L2 | L3 | L4 | L5 | L6 |
|---|---:|---:|---:|---:|---:|---:|
| [总级联上限](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L807) | 1 | 2 | 2 | 2 | 2 | 2 |
| [动态级联上限](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L607) | 0 | 0 | 2 | 2 | 2 | 2 |
| [远级联上限](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L827) | 0 | 0 | 0 | 1 | 1 | 1 |
| [CSM 分辨率上限](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L567) | 512 | 512 | 1024 | 1024 | 1024 | 2048 |
| [静态网格动态阴影缓存](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L2551) | 0 | 0 | 0 | 1 | 1 | 1 |

`0x1081EBD4–0x1081EC44` 中，类别字段 +1728 为 1 的记录须满足 `max(0,记录[+1424]) < 动态上限`。值为 0 的类别另查 +1760。因此 L2 可以有两级总上限，同时挡住第一类。另有[阶段覆盖](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini#L254)，PLANE 与 JET 的五列总上限各为 1 与 0。外部六档、阶段五列、[Android 可扩展性组](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L111)不能直接对应，缺加载顺序和实际回读。

**HISM 先限制候选范围。** `0x10658DD0–0x10658E14` 与 `0x1065D320` 显示，在 +104 非空分支，MobileShadowOpt 开启时上限减一且不越过下限。ForceHISMShadowCasterLOD 大于 7 取资源数 N−2，再钳到合法区间作为新下限。例如五级资源、区间 0–4，文件初值 8 在优化关闭时得到 3–4，开启时得到 3–3。另一路 `0x1ACE23EC–0x1ACE2438` 选择阴影或主视图最小 LOD 偏移。[光源范围测试](file:///F:/dfm-workspace/reports/Foliage-Shadows-20261228.md#L61)按各轴严格分离排除节点，边界相切仍保留。未证实两处 LOD 调整对同一批次叠加。

### 矩形复制、滚动和擦除

[矩形 VS](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/1501_Vertex_FCopyCachedShadowMapRectVS_75120384cc.glsl#L17) 从槽 i 和 i+80 取目标矩形与源 UV 变换。CPU 在 `0x104CB4E8–0x104CB524` 向上取整 N/80，81 个矩形分 80 和 1 两批。[复制 PS](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/2397_Pixel_b7e9700e54ff.glsl#L12) 直接写采样深度。[滚动 PS](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/0296_Pixel_158400f8fb8c.glsl#L23) 先减 UV 偏移，严格落在有效区内且旧深度 ≤0.99989998 才加 Z 偏移并限幅，否则写 1。[擦除 PS](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/2113_Pixel_FEraseShadowDepth2DPS_a218bbb838.glsl#L9) 直接写 1。三者对应不同操作。Vulkan 988、GLES 157 归档中都有[实例化配对](file:///F:/dfm-workspace/reports/Mobile-Shadows-20261226.md#L15)，未取得当帧开关。

**新增静态证据**　`0x10661DB4–0x10661E00` 将计数差 Δ 与间隔 I 比较，同时将每项 +4936 与 +4980 之差 Q 和批量阈值 B 比较。按有符号条件还原，局部触发式为 `Q > B 或 (Q > 0 且 (Δ < 0 或 Δ ≥ I))`，触发后 `0x1066233C` 写 2 并更新 +6060。取镜像初值 I=2、B=40，Δ=1 时 Q=40 不触发，41 触发。Δ=2 时 Q=1 即触发。这里 40 是调度判断，80 是复制容量。调用方 `0x1081B8F0` 另测掩码 9，单独的 2 无法命中，不能把本判断等同于整级失效。

### 失效与动态转静态的时间边界

[植被清理入口](file:///F:/dfm-workspace/reports/Visibility-Followup-20261228.md#L44)检查 Static 和未置[强制动态位](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L28338)。`0x091BDCD0` 对 EraseShadowCache 要求非零，`0x1275C0FC` 要求正数，第三处还分 1 和 2。后续虚调用尚未定位到具体图像。另一条动态转静态路径受 [DefaultEngine 的 0](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1180) 与 [Android 的 1](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L173) 两层设置影响。

**本次追到对象等待记录的写入和消费。** 下面只使用指令可确定的计数单位。

1. `0x1A3F5B70` 注册 `DelayTimeToBeStatic`，槽 `0x1F5AC240` 文件初值 2000。`0x108313F4→0x1083351C` 的一条路径把该值写到对象记录。`0x1083447C` 另有可指定延迟的入口，正参数取 `trunc(s0×60)`，否则取该槽。命中相同键时 `0x1083462C` 覆写 +8，未命中可新建。后一个入口未查到直接调用者。
2. `0x1082AAA8→0x1082DD04` 检查两个开关，通过后将全局值 `0x1F5A8218` 与记录管理结构 +276 比较。相同则返回，变化才给 +272 加一。仅当新计数为 10 的倍数才扫描。每条记录步长 24 字节，`0x1082DEC0–0x1082DED0` 读旧值、减 10 写回，按**旧值 ≤9**进入到期处理。
3. 因而初值 10 在第一次扫描后为 0，第二次才到期。2000 在无重写、持续有效时需 201 次扫描。到期还检查空指针和另一集合，满足条件才在 `0x1082DF88` 以 0 调用状态切换函数。无法把 2000 直接换成毫秒、固定帧数或某次纹理更新。

## 三、GR 已有的更新路径与建议实验

GR [Android @2](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L146) 配置 1024、两级、CSMCaching=1，还开启 MMH。先确认实际通道与分档，分开记 MMH 和常规 CSM。[移动渲染入口](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L1705)调用阴影深度绘制，[接收者列表](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L540)单独维护。以下针对[非虚拟方向光 CSM](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L4476)。

| 条件 | GR 当前动作与定位 |
|---|---|
| 光空间、半径等兼容，缓存有效、尺寸相符、上一帧额外静态主体数 ≤5 | [完全吻合](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L4496)走 MovablePrimitivesOnly。否则计算光空间重叠率，严格大于 [0.75](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L478) 才滚动，等于阈值走[静态重建和动态合成](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L4532)。基础条件不兼容可走 Uncached。 |
| 滚动 | [剔除](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L5860)保留经常移动、未记入静态集合或触及新露出区的主体。[复制](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowDepthRendering.cpp#L1305)用新旧 Z 范围求缩放和平移，[像素阶段](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/CopyShadowMaps.usf#L110)保留深度 1。额外主体在[收集处](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L2774)计数，不能与 DFM 补画笔数对号入座。 |
| 移除与失效 | [删除命中静态 ID](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/RendererScene.cpp#L8243)会使对应缓存失效，[释放图并清位图](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ScenePrivate.h#L2989)。另有[交互创建条件](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneCore.cpp#L142)，发生相应交互时[静态投影变化](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneCore.cpp#L380)可遍历该灯所有缓存。有效图[闲置超过两秒](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L7379)也会被清理。 |

**建议按风险顺序验证，以下方案尚未实施。**

1. **先量基线。** 固定光向、分辨率、相机轨迹与加载状态，以当前缓存、关闭缓存全画、候选改动三组重复同一路线。每灯每级记录模式、失效原因、重叠率、静态主体、补画面数、跨级配对与复制像素，分开采 CPU 收集、GPU 复制、深度和接收时间。关闭缓存会改变[斜率偏差](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowDepthRendering.cpp#L194)，做图像对照时另取同偏差强制重建参考。
2. **先测边界，再做局部修复。** 同半径方形仅横移边长的 24%、25%、26%，理论重叠率为 76%、75%、74%。记录实际对齐后的值，控制额外主体为 5 与 6，观察下一帧模式。固定镜头移除树、平移门、切换 [HISM LOD](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/HierarchicalInstancedStaticMesh.cpp#L1800)。候选方案在每级合并旧、新包围盒投影，外扩过滤半径及取整误差，清理后重画所有覆盖者。删除前排树时核对后排阴影能否恢复。缺旧边界、光向变化或修复成本超过整级时回退全画。
3. **最后测稳定期。** 让门反复启停，变化时立刻清旧印并转动态，静止后按真实经过时间等待，重动即重置。静态写入完成后才撤动态。逐帧比对接收端阴影遮罩，单列残影、漏影、级联接缝及最长持续帧数。比较稳定段和突发加载段的中位数、P95 与峰值，只有图像通过且节省大于额外拷贝、收集和同步时才扩大范围。
