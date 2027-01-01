# 三角洲手游 Forward 管线与 S1Game 的优化取舍

2026-12-27 · Android Vulkan · GR DevTest UE 5.5.4 · Build.version CL 1374017

**优先做场景材质减采样，再验证植被能否只裁一次。** S1 Low 已能把不透明、透明和 Tonemap 放进同一 Render Pass。最值得花时间的是找出大面积覆盖的场景材质，看看一层混合、一层细节或者一组虚拟纹理读取换回了多少可见效果。画质上可以并行验证现有的曝光方案，Mid 保留常规后处理作为对照。

**最有用的对照在 S1 自己的一帧里。** 旧 TDM 抓帧排除带局部灯资源读取的程序后，101 个带有虚拟纹理和纹理数组读取的 Draw，材质读取指令中位数是 13。另 22 个不读虚拟纹理的 Draw，中位数只有 2。三角洲十帧中同时读主光阴影和反射的 1396 个 Draw，中位数也是 2。前两组材质和几何并不相同，不能把差值全算给 VT。这个结果足够用来决定先查谁。

[逐 Draw 明细](DFM-Forward-S1Game-Draws.csv) · [三角洲十帧复核](file:///F:/dfm-workspace/reports/Forward-Captures-20261227.md) · [S1 分档](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1808) · [S1 颜色对齐原方案](file:///D:/GR_DevTest/docs/Low-OnePass-曝光对齐-开发文档.md)

## 1. 三角洲这条管线怎么走

下面复原的是烬区和攀升旧帧中有证据的工作。图中两个出口各在两帧攀升高档出现，不能按 high/low 文件名推定具体开关。上游可能有独立深度、阴影或准备工作，图中只展开主颜色及后续的颜色处理。

```text
                      主颜色 Render Pass
     部分植被先做遮罩裁剪（烬区 Pos3）
                          ↓
  材质 ── 主光与阴影 ── 间接光 ── 反射 ── 场景颜色
                      │                   ↓
             Lightmap / PRT / 其他     后续绘制可取子通道深度
                                          ↓
        ┌─────────────────────────────────┴────────────────────┐
   攀升 Pos1、Pos4                                       攀升 Pos2、Pos3
   段末读颜色附件 → LUT → 输出                          主段之后还有全屏处理
         └ 条件写低分辨率 Aux                           后段读 Input0/6 → LUT
   后一颜色段出现 SceneColorTexture 读取                 随后出现 UI 绘制
```

**光照落在材质 PS。** 攀升 Pos4 的 EID 247 对两张材质纹理、Lightmap、反射捕获和方向光阴影各有一条图像读取指令。十帧主段 1650 个 Draw 中，1460 个含方向光 PCF 读取，1396 个还读反射捕获，588 个读 Lightmap，398 个读 PackedPRTRadianceTexture。后两类在同一个 PS 内没有同时出现。攀升 Pos2 的 PRT 覆盖 233/264 个 Draw，Pos4 是 0/75。说明只拿一帧概括全游戏的间接光会漏掉路径。静态 PCF 指令一条也不代表硬件只访问一个 texel。

**颜色输出要看写的值。** 1534 个 Draw 有第二路输出，逐份追到的都是 gl_FragCoord.z。另有 42 个 Draw 的 PS 读子通道深度。两件事分别证明有深度输出代码和深度读取代码，无法确定两者绑定同一资源，也不能从输出数量认定存在材质 GBuffer。判别 Deferred 还要看到法线、材质属性等写入及后续光照消费。

**光源分桶是能力，消耗要看材质是否读取。** [离线光网格报告](file:///F:/dfm-workspace/reports/Light-Grid-20261226.md) 有定长、链表和位图等变体。本批 191 份不同主段 PS 的资源名中没有找到常见的局部灯网格标识，129 个 Draw 有循环，循环本身不能证明在逐灯计算。原生的 Point1 也不能理解成每像素算一盏灯。标识缺失不能排除其他灯光实现。

**两种后处理各有适用条件。** 攀升 Pos1 EID 1486、Pos4 EID 430 的同一支 PS 取子通道颜色、查 LUT，并有条件写 Aux。Pos2 EID 1415、Pos3 EID 944 在后续颜色段读取 PostprocessInput0、PostprocessInput6 再查 LUT。能确认两种数据来源。触发条件、UI 是否复用同一物理附件、驱动是否保留片上数据，仍要靠对应帧的 RenderPass 和绑定信息判断。

### 2027-01-01 补证 · OnePass 的深度和颜色保存次数

**按 Vulkan 附件的 storeOp 计，94 帧的主场景都是深度 0 次、模板 0 次、颜色 1 次。** 加上单独的最终输出 Pass，主画面共保存颜色 2 次。这里统计每帧各 Pass 要求保留结果的附件数，按附件引用计一次。未计 Clear、每次片元覆盖、呈现、存储图像写入或计算缓冲区。它不能测出 GPU 的实际外存写事务或内部拆分。

| 历史样本 | 主场景 RenderPass 内的数据流 | 主场景结束与后续 |
|---|---|---|
| 10 帧，716×1572，1× | S0 写 C0 与 D1，含仅写深度的绘制。S1 输入槽 0、1 对应 D1、C0，混合回 C0。S2 读并覆盖 C0，完成调色 | 保留 C0。后续单独放大并叠加 UI，保存最终颜色 |
| 79 帧，1080×2376，1× | S0 写 C0 与 D1。S1 可读 D1、C0，继续写 C0。751 笔中 747 笔开混合，446 笔实际有深度输入读取 | 保留 C0。另段采样调色并叠加 UI，保存最终颜色 |
| 5 帧，1080×2376，2× | S0 写 2× C0 与 D2。S1 可读 D2、C0，继续写 C0 并 Resolve 到 1× C1 | 丢弃 2× C0，仅保留 C1。另段采样调色并叠加 UI，保存最终颜色 |

C 为 B10G11R11，D 为 D24S8，数字是该 RenderPass 的附件编号。各主场景子通道均只绑定一个颜色输出槽，依赖均带 BY_REGION。S1 以混合为主，935/943 笔开混合。仍有 4 笔开深度写入，分别是 P2H@1311、P2L@1323、P3H@876 和 P3L@876，不能一概称为只读深度。上述十帧旧表的 1650 笔已按帧、EID、PS SHA-256 前缀与新事件表全部配对，其中 1534 笔 Location 1 输出 gl_FragCoord.z，但均无第二颜色输出槽，不能算成一次额外 DepthAux 保存。

烬区 J1H 主段从 E106 开始。S0 的 110 笔中，102 笔允许同时写色和深度，4 笔只写深度，4 笔只写色。S1 有 3 笔混合。S2 的 E586 完成调色，保存图像 3481。最终段从 E599 开始，E607 采样 3481，输出 1080×2376 的 A2B10G10R10，后续 UI 沿用该输出。攀升 P2H 主段从 E265 开始，图像 495228 解析到 495232，E1415 采样后者。两例均没有中间子通道的额外附件 Store。

整帧还需另算曝光、阴影、CustomDepth 和虚拟纹理等目标。J1H 加入 44×98 的 R16 曝光目标后为颜色 3、深度 0。P2H 再有一份 D16 阴影，为颜色 3、深度 1。P1H 的 E123 单独保存 358×786 的定制颜色与深度，主段的深度仍可丢弃。全部 94 帧有 60 帧为颜色 4、深度 1，按同一附件在不同 Pass 中再次 STORE 分别计数。样本构建号未知，不能外推到全部设备、画质、帧预测和透明特效组合。

核查见[94 帧附件与事件表](DFM-Forward-OnePass-94.tsv)、[旧 15 帧事件](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv)、[四图 79 帧](file:///F:/dfm-workspace/reports/Shader-Quad79-20261231.md)和[LiteHDR 专题第六节](DFM-Deep-LiteHDR.md)。表中 depth_write_enabled 按测试与写掩码均开启统计，rgb_write_enabled 按 RGB 写掩码统计，两者均不代表像素实际通过测试的次数。表末两列按序记录每帧导出的 pass JSON、原始附件摘要 JSON 的 SHA-256。

### 和离线包交叉校验

[Android 1.201.37119.49 的原生注册与选择](file:///F:/dfm-workspace/reports/Dual-Pipeline-20261226.md#L31) 有 Forward 234 个、Deferred 210 个 BasePass 注册对象。路径之外还有世界类型、LightMapPolicy、天光等维度。222 个 LDR 入口直接返回 0，另外 126 个 HDR 包装也固定返回 0，剩下 96 个只表示仍可进入后续判断。注册数不能拿来算实际材质变体数。项目 [DefaultEngine.ini 514–515](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L514) 选 PackForwardShader=1、PackDeferredShader=0。目前没有从设备档位推到必跑 Deferred 的依据。

[Lite Tonemap 变体](file:///F:/dfm-workspace/reports/Mobile-Tonemap-20261226.md#L57) 有查表、白平衡、曝光、暗角、颜色解码、纹理输入和 Aux 等选项。Vulkan stable PSO 命中 124 行 Lite，其中 41 行有步长 16 的纹理 Aux，83 行不带 Aux。另有 44 行常规 ES2 Tonemap。旧帧两个调色 PS 哈希不能直接匹配本版 Global，结论仅到功能结构相符。公开 LiteHDR 整理稿中的 64 位 GBuffer 和带宽收益不用于估算这里的 Forward。

## 2. S1 当前已经做到了什么

**2027-01-01 补证。** [Low 与 Mid 的附件统计和可优化项](S1-Forward-Attachments.md)另有[离线 HTML](S1-Forward-Attachments.html)和[逐附件表](S1-Forward-Stores.tsv)。普通 1× 主视图按 D / C 计，Low 内联保留 HDR 时是 0 / 2，Mid 无完整预深度、TAA 时推导为 1 / 2。两档多出的颜色目标用途不同。

[工程分档](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1808) 与 [AndroidScalability](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L282) 分开看。表中是静态设置，画质级与最终运行值须再核对。引擎 [BaseDeviceProfiles.ini 1140–1168](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseDeviceProfiles.ini#L1140) 和项目 DefaultDeviceProfiles.ini 1979–2014 合并后，Adreno 6xx 普通低档、65x、66x 分别有通往 Low、Mid、High 的父链，具体设备还受匹配规则影响。

| 项目 | Low | Mid | High |
|---|---|---|---|
| 主路径 | Forward | Forward | Deferred，保留为画质参照 |
| 局部光和 GI | 局部光关，LuxGI 关 | 局部光关，GI 质量 1 时 LuxGI 开 | 按 Deferred 和画质配置 |
| 颜色与 AA | 请求内联 Tonemap，关闭 Bloom，AA 质量 0 时无 AA | 没有 Low 的内联覆盖，BloomQuality=1，AA 质量 1 时为 TAA | TAAU，CSF 1.5，ScreenPercentage 50 |
| 深度与阴影 | Mobile.EarlyZPass=2，ShadowQuality=0 | 继承 Android 的 EarlyZPass=0，阴影质量 1 时 ShadowQuality=1 | 独立验证，不套用前向假设 |

**主通道。** [MobileShadingRenderer.cpp 3780–3796](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L3780) 在自动模式下 Vulkan 选 SinglePass。[SceneUtils.cpp 94–104](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/SceneUtils.cpp#L94) 和渲染器 484–490 还检查 HDR、Forward、Vulkan、样本数或 Shader Resolve 支持、bResolveScene、强制 MultiPass 等条件。SinglePass 本身不能保证内联 Tonemap 生效。

[RenderForwardSinglePass 2553–2629](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2553) 先准备 LUT，依次画 MaskedPrePass、不透明与 Masked、可选扩边。NextSubpass 后画贴花、调制阴影、雾和透明。内联条件成立时再 NextSubpass 进入 RenderMobileCustomResolve，2237 行跳过常规后处理链。内联时 SceneColor 还要另看 125–132、842–847 的 DiscardColor 开关，不能从 SinglePass 推导出一定没有 Store。LUT 也有 [缓存复用检查](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessCombineLUTs.cpp#L529)。

**光照已有裁剪。** [MobileBasePass.cpp 51–72](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L51) 连局部光模式 1 都显式返回 DISABLED，模式 2 另走 BUFFER。渲染器 1614–1631 的 ComputeLightGrid 还可能服务聚簇反射。看到网格生成就关掉会有误伤风险。[MobileBasePassRendering.h 545–565、590–598](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePassRendering.h#L545) 单独控制局部光、AO 和 LuxGI，Forward 的 LuxGI 质量宏固定为 0。关闭 LuxGI 时，[MobileLightingCommon.ush 1008–1062](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/MobileLightingCommon.ush#L1008) 转入 [GetSimpleGIData](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/LuxIrradianceVolume/LuxGIShared.ush#L2290)，保留天空 SH 和粗糙反射近似。

[当前 BasePass PS 981–994、1160–1188](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/MobileBasePassPixelShader.usf#L1160) 已停用旧的整段预计算间接光调用，普通 Forward 不透明和 Masked 跳过独立 AccumulateReflection，水和部分透明另有入口。不能按旧帧的反射读取重复报收益。同理，[动态阴影参数 475–476](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePassRendering.cpp#L475) 和 [ToonMobileLightingCommon.ush 291–309](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/ToonMobileLightingCommon.ush#L291) 表明 ShadowQuality=0 时主光阴影函数在采样前返回 1。白图绑定本身不足以判断实际开销。

**发包前单独核对 Cook。** [ShaderCompiler.cpp 3991–4006](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/ShaderCompiler/ShaderCompiler.cpp#L3991) 用移动路径决定 FORWARD_SHADING，[ReadOnlyCVARCache.cpp 51–66](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/ReadOnlyCVARCache.cpp#L51) 还涉及平台 ini 与 OpenGL 支持。当前工作树在 Runtime/Engine、RenderCore、Developer/Android 与项目 Config 中未检出旧方案的 DualPipelineCook、FMobileShadingPathScope 等标识。分档表只说明选路意图，不能证明同一发行包已经带齐双管线。新增质量级时，按管线和材质类型分别核对实际 Cook 清单、设备命中的 PS 与首次 PSO 编译数。不要把每个质量开关都扩成全材质的独立维度。

## 3. 用同一套规则比较材质

从 PS 的图像读取指令反查资源，表中只计名字为 Material_ 开头的静态读指令，包含数组、VT 页表和物理纹理，排除阴影、反射和其他引擎纹理。每个 Draw 权重相同。DFM 取同时读反射捕获和主光阴影的子集，S1 旧帧取读反射且没有 MobileBasePass_Forward_ 局部光纹理读取的子集。这样可减少把深度段、UI 和局部光循环混进比较的影响。仍然存在场景、美术风格、材质类型与覆盖差异。

| 历史样本 | Draw 数 | 材质读取中位数 | 材质读取均值 | 同架构 AOC 平均总指令 |
|---|---:|---:|---:|---:|
| DFM 十帧筛选后 | 1396 | 2 | 2.95 | 未汇总 |
| 其中攀升 Pos4 高档 | 63 | 3 | 3.21 | 1002 |
| S1 旧 TDM 筛选后 | 123 | 13 | 10.98 | 1470 |
| 其中有 VT 读取 | 101 | 13 | 12.79 | 1567 |
| 其中无 VT 读取 | 22 | 2 | 2.64 | 1026 |

不同 PS 各计一次时，DFM 130 份中位数 3，S1 29 份中位数 12。差距并非单一高频 Draw 造成。AOC 列用同一 a740 目标的历史结果作旁证，不能折算成 845 耗时。三角洲用 [攀升 Pos4 统计](file:///D:/shaders/dfm_pansheng_pos4high/pass_stats.csv)，S1 用 [a740 日志](file:///D:/shaders/s1_real_a740.txt) 按入口关联 65 份 PS。S1 目录中的 rich.csv 与 a640 的加权结果一致，未混入此列。

**举两个可回看的 Draw。** S1 [TDM Frame 1684](file:///D:/shaders/s1game_845_real_basepass/manifest.json) 的 EID 1035 所用 PS 在该段复用 47 次。18 条图像读取中，材质普通纹理 4 条、两个数组合计 5 条、VT 页表 2 条、物理纹理 2 条，其余是反射、AO、轮廓和阴影。EID 911 的材质部分同样有 13 条，又出现 8 条灯光网格相关读取。当前代码已经裁掉部分引擎项。追查材质时先从这类程序入手，换到新包要重新按 Shader 哈希、材质实例和屏幕覆盖定位。

同一组 101 个 Draw 都有 4 条 VT 读取，也都有纹理数组读取，其中 74 个有 5 条数组读取。两种特征高度重合。仅凭资源名无法判定是地形、建筑、RVT 还是其他虚拟纹理用途。需要找出实际材质图和绑定。只有在相同资产上分别替换混合层、VT 采样和数组采样，才能知道哪一项值得改。

## 4. 建议按这个顺序做

### 第一项　先把 Low 场景材质分成能简化和必须保留细节的两类

DFM 的 [Vulkan 六档覆盖](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L428) 允许最底两档强制全粗糙、非金属、关闭法线计算。再上一档就保留法线，降 Lightmap 方向性和反射质量。[PerfGear 的 MaterialQuality](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L505) 六列取 1、2、3、4、5、5。机型、玩家画质、实际编译索引必须分开核对。

S1 的 [AndroidEngine.ini 38–42](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidEngine.ini#L38) 四项 Vulkan bEnableOverride 都关闭。[MobileBasePassRendering.cpp 357–371](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePassRendering.cpp#L357) 已有法线、全粗糙、非金属等编译控制。[MaterialInterface.cpp 333–357](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Materials/MaterialInterface.cpp#L333) 会把有效覆盖加入质量级使用集合。引擎 BaseEngine.ini 3732 的 r.MaterialLOD.Enabled=0 是另一层设置，不能用来否定资产已有 QualitySwitch。[Scalability.cpp 425–452](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Scalability.cpp#L425) 还可能把材质质量变化延迟到重启。

1. 新帧先把高覆盖的建筑、地表和植被 PS 对应到实际材质，优先取前三个。以热区覆盖和实际片元负载排序，不能只数重复 Draw。先保留角色、近景武器、头发、水、重要金属和玩法标识的表现。
2. 在同一材质做三个单变量版本。第一个烘平次级颜色与细节混合，减少数组层。第二个只合并同 UV、相同导数与寻址条件的 VT 查询，或对远景使用已有低频结果。第三个独立试验法线与粗糙度简化。若两次 VT 查询的坐标或 LOD 不同，强行合并会改变画面。
3. 先试现有 QualitySwitch 或单独的远景材质实例。若分档覆盖能消掉相同指令，再考虑平台级设置。不要一开始把角色与环境一起强制非金属。检查最终 SPIR-V、AOC 的 TEX/GPR、命中质量级、首次 PSO 等待及 Cook 体积。若省下的指令没换来稳定的设备收益，保留原材质。

### 第二项　让通过 PreZ 的植被有机会省掉第二次裁剪

烬区 Pos3 八组候选在几何规模、视深和逐实例距离上吻合，前一遍 PS 有 1–2 条 OpKill，后一遍均为 0。新增的 317 → 1402 只有两面，单靠几何量会匹配四次。[逐组依据](file:///F:/dfm-workspace/reports/Forward-Captures-20261227.md#L30) 也列出了不能由此确认的深度状态。

S1 Low 已设 EarlyZPass=2。[RendererScene.cpp 5287–5297](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/RendererScene.cpp#L5287) 选择 MaskedOnly，其他条件可能升级为全预深度。[MobileBasePass.cpp 1315–1329](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L1315) 满足条件时使用 CF_Equal 且不写深度。[MobileBasePassPixelShader.usf 483–490](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/MobileBasePassPixelShader.usf#L483) 仍调用覆盖裁剪，[MaterialTemplate.ush 4665–4693](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/MaterialTemplate.ush#L4665) 还处理 LOD 和抖动。源码注释记录过编译条件和本帧实际预深度不一致造成整片实心四边形的问题。

先选固定几何、无风摆、无 WPO/PDO、无渐变 LOD 的高过绘树叶。对照现状、无预深度且正常裁剪、预深度加免重复 Mask 裁剪三组，比较预深度与主着色合计时间。第三组要确认同一视图和 MeshBatch 已实际写深度、覆盖一致、深度比较为 Equal、无共面串色，缓存绘制命令和 PSO 也选到同一变体。无法证明时回退正常裁剪。禁止仅凭 EarlyZPass=2 全局删除 clip。即使省掉 clip，若透明度与颜色共用贴图，采样也可能留下。检查相机运动、LOD 切换、轮廓、远处细叶和 MSAA 样本边缘。

### 第三项　保留 Low 的内联路径，按画质缺口决定 Mid 走哪条

本地 [PostProcessTonemap.usf 804–861](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/PostProcessTonemap.usf#L804) 已有颜色附件读、去 PreExposure、Tint 和 LUT。P4 shelf **1379605** 已补固定曝光、无 Bloom 时局部对比度、暗角与抖动。[验证记录](file:///D:/GR_DevTest/.planning/2026-12-26-forward-onepass-tonemap/progress.md) 显示仅做过隔离编译和合成输入验证。本次确认 shelf 仍 pending，当前工作树仍是原简化路径。优先验该方案，避免重复开发。

- Low 继续按现有 CSF 0.75、ScreenPercentage 100 对照。[PostProcessTonemap.cpp 1243、1291](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessTonemap.cpp#L1243) 使用 SceneColor Extent 设置 viewport。不要单独降低 ScreenPercentage 来验证内联收益。
- Mid 在需要 TAA、Bloom、邻域采样或独立缩放时保留常规后处理。试验内联时先让对照组关闭相同功能、对齐曝光与分辨率，分开记录功能取舍和减少中间读写各自的收益。覆盖角色肤色、暗部、天空渐变、入洞出洞和受击提示。
- 若固定曝光验收后仍缺明暗适应，再试当前帧稀疏统计、下一帧使用。旧帧与快照的 Aux 示例仅检查 X 分量，16×16 块可能有 16 次写同一地址。S1 试验应明确定义二维采样位置、唯一写入、汇总与平滑、相机切换时的历史重置，同时测 UAV 写入是否导致片上优势消失。不要先把这套代价加到 Low。

### 第四项　把透明过绘、AA 和材质成本分开管理

[三角洲 Android AA 表](file:///F:/dfm-workspace/reports/Mobile-AA-20261226.md#L104) 六列 MSAA 样本数为 1、1、1、1、2、4，另有设备例外。1× 表示没有多重采样，不说明后处理 AA 是否开启。[特效预算与快速透明](file:///F:/dfm-workspace/reports/Mobile-FX-20261226.md#L62) 把总预算和动态透明压力分开。超过阈值时有请求 MSAA=1 和 FastTrans 的代码，但还要满足前置开关，无法确认哪些设备执行，也无法把 150000 分换成毫秒。

S1 可以先在同一 AA 模式中，按屏幕覆盖、叠层和材质成本分别统计技能烟雾、弹道、屏幕受击。保留交互提示，优先缩短高过绘尾段、减粒子层数或换低成本材质。再以机型和场景选 AA，避免技能发动时切换附件采样数。[单独的 BulletTest MI 8 近景实验](file:///D:/GR_DevTest/.planning/2026-12-25-bullettest-vfx-gpu-time/findings.md#L185) 在 1072×536、约 700 MHz、关闭测试特效时，FXAA、2×、4× 三组整帧 GPU 均值为 18.71、23.27、29.82 ms。三组还存在速度面等路径差异，数据只提示 AA 选择值得独立测。不能作为 S1 正式包的预算或收益。

### 第二轮再看材质精度和间接光

**精度只在高覆盖热点上改。** [两帧历史 a740 汇总](file:///D:/shaders/capture_compare_notes.md#L597) 中，攀升 Pos4 的 ALU16 占 ALU 约 53.4%，S1 旧 TDM 为 19.1%。这是整段对照，混入了不同材质和光照代码。先减层数，再对颜色混合权重、遮罩和归一化后的局部量逐段试 half。世界坐标、VT 页寻址、深度、曝光和临界阈值保留原精度。以编译后 ALU16、寄存器、真机时长和远景抖动为准，避免把整个 Shader 批量换精度。

**间接光按实际受益对象分配。** DFM 同一主段能见到不同物件分别走 Lightmap 和 PRT，不能由此推出两者自动互斥的算法。S1 可以先在 Mid 分别检查室内静态墙面、室外地表与动态角色的 LuxGI 成本及画面贡献。如果主要差异只出现在室内或角色，再评估可复用的预计算结果。要同时检查明暗交界、可破坏物、昼夜变化和新增贴图内存。Low 已有天空近似，缺少对应收益证据前无需引入 PRT 或整套新烘焙流程。

### 抓新帧时顺手查两处

- **占位资源。** Android 父档设置 MobileOutline.ApplyAfterTranslucency=1，[渲染器 1895–1913](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L1895) 与 [SceneTextures.cpp 1633、1675–1678](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneTextures.cpp#L1675) 可使 BasePass 绑定黑色轮廓图。PS 519–536 行还有取样表达式。AO 另受编译宏和白图回退控制。只对新包中确认仍有实际读取且恒为中性值的路径做裁剪，回归角色眉毛、头发、边缘光和植被。若编译器已经消掉或根本不执行，结束该项。
- **附件写回。** 仅在没有后续消费者时试 DiscardColor。检查移动水、场景捕获、超分、截图以及 RenderPass 实际 storeOp。以 1072×536、每像素 4 字节举例，一次完整颜色写出为 2,298,368 字节，约 2.19 MiB。压缩、分块、驱动与采样数会改变外存流量。先测是否真有这笔写出，再决定是否需要改动。

## 5. 首轮验证怎么判

建议在实际匹配 Low 和 Mid 的设备上各选三类固定镜头。保留项目当前材质、加载距离、镜头、光照和 AA 作为 A 组。B 组只改变被测项。记录实际 DeviceProfile 父链、材质质量级、LuxGI、主色附件格式、采样数、PreZ 与 Tonemap 事件，避免仅凭 CVar 回读判断运行路径。

| 场景 | 第一轮只改什么 | 同时看什么 | 不继续投入的信号 |
|---|---|---|---|
| 大面积墙面、地面和远景 | 前三种高覆盖材质各减一个混合层，再独立测 VT 复用 | 最终 PS、片元指令、纹理等待、GPU 帧时间、材质边界 | 旧样本中的重路径已消失，或仅低覆盖小物件命中 |
| 林地或草丛横移 | 仅给满足深度条件的植被尝试省掉第二次 Mask 裁剪 | PreZ 加 BasePass 总耗时、光栅和片元计数、闪洞与共面错误 | 出现实心卡片、遮挡缺口，或额外几何与变体代价抵消收益 |
| 角色近景、入洞出洞、技能集火 | 对照颜色 shelf，另开一轮固定 AA 测特效覆盖 | 调色前后同像素、暗部和肤色、受击提示、GPU P95 | 丢失关键效果，或者 P95 没有稳定改善 |

建议按 A/B/A 交错跑，分别比较同频段、相近温度下的中位数和 P95，分开计冷启动 PSO 与热身后的运行成本。单 Render Pass 内的子阶段若不能准确计时，就以完整主面和整帧的差分为准，配合片元与带宽计数核对。只有收益重复出现、画面通过且包体和首次卡顿可接受，才扩大覆盖范围。两款游戏不同机位的 PC 回放时间不具备这个比较条件。

## 附录 · 复核明细

本次基于本地导出和当前源码，没有重放手机帧，也没有改代码或配置。DFM 版本快照覆盖 chunk 1、2、71。旧 Vulkan 抓帧版本未确认。S1 是 2026-09-11 导出的真实材质 TDM Frame 1684，未混入默认材质帧。抽查本机 Android 材质调试目录未取得可确认属于当前 Low 包的对应 PS。当前实现依据 [Build.version](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version)、工程配置与源码，不能把旧帧的指令当作当前包的数值。

[CSV](DFM-Forward-S1Game-Draws.csv) 共 1908 行数据。按 D:/shaders/ 加 dump 和 spv 两列定位程序，eid 来自本次绘制，去重后的 spv 文件名可指向更早的首次使用。S1 取 MobileBasePass 的 258 个 Draw。DFM 烬区六个已有导出和攀升四个主颜色段共 1650 个 Draw，含内嵌绘制。攀升 Pos2/3 后续调色 EID 在原始 manifest 中，不在这个主段 CSV 里。

| 列 | 含义 |
|---|---|
| all、mat、texarr、vt | 静态图像读取总条数、Material_ 读取条数、其中纹理数组、其中虚拟纹理。子项不能再加到总数上 |
| ref、pcf、lm、prt | 反射捕获、方向光阴影、Lightmap、PRT 对应的图像读取指令数 |
| sm、ao、outline、lights | 屏幕阴影、环境遮蔽、角色轮廓、S1 MobileBasePass_Forward_ 资源读取数。lights 不能识别所有游戏的局部光实现 |
| t1、z、subd、subc | 有无第二路输出、有无直接存 FragCoord.z 到位置 1、子通道深度和颜色读取条数 |
| loop、kill、ops99、unknown | OpLoopMerge、OpKill、OpImageWrite 条数和无法追到资源名的读指令数。出现 OpKill 不能单独判定为 Masked |
| arch740_instructions | 仅填已有同架构 AOC 记录的两帧，其余留空 |

要复算首表，DFM 取 dump 以 dfm_ 开头、ref 和 pcf 均大于零。S1 取 dump 为 s1game_845_real_basepass、ref 大于零、lights 等于零，再按 vt 是否大于零分组。对 mat 求中位数与均值，按 ps_sha256_12 去重可看是否受高频实例影响。静态读取按 SPIR-V 操作码 87–98 追图像操作数，未展开循环，也未按像素覆盖加权。

延伸阅读见[三角洲手游 GI、实时光照与 Android 分档](DFM-GI-Light-Tiers.md)，含设备默认画质、内存门槛、六档阴影与灯光预算、PRT 和光图的像素程序复核。

## 2026-12-28　与整款游戏的排期关系

上文排序只比较 Forward 内部的优化机会。跨整款游戏的工作顺序见 [S1Game 移动端渲染与性能工作优先级](S1Game-Mobile-Priorities.md)。低端渲染先验证内联视口、固定曝光与最终呈现 AA，再评估多人角色、场景材质与植被。MI 8 的同包对照中，内联后画面偏移且有效宽度减少，需在画面一致时重测。对应[实测记录](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/Saved/NeoVfx/MI8_NoAA536.md#L43)和[视口代码](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessTonemap.cpp#L1291)。
