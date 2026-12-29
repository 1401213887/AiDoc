# GPUScore、特效动态调度与 FastTrans

[六项总览](DFM-Six.md) · [离线阅读](DFM-Six.html#s2) · [逐笔绘制查询](DFM-Six.html#draws)

**DFM 在非 HD 路径用资源表估算特效负载。动态粒子用角度项作开关，按距离折算 `ParticleBenchmark`，屏幕特效用指令数字段与面积字段估分。** 两项相加决定是否调度，超支后按 `GameAttention` 和分数排序，动态项请求调整 LOD，屏幕项请求隐藏。FastTrans 另外只看动态分。对 BulletTest，最有价值的做法是把玩法保护、可节约的像素成本、整帧预算分开验证。历史数据里，单是 4× MSAA 与单采样的**无特效基线**就相差 6.168 ms，足以掩盖全部 16 个特效的增量。

**证据范围**　DFM 静态样本为 Android arm64 `1.201.37119.49`，地址均为[本机镜像](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so)的 ELF VA，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。沿用[移动特效分析](file:///F:/dfm-workspace/reports/Mobile-FX-20261226.md#L9)和[动态分辨率分析](file:///F:/dfm-workspace/reports/DRS-Architecture-20261229.md#L116)的入口，以下补足两类生产式、排序、恢复和历史帧核对。项目[默认关闭 HD](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L306)，[启用分数调度](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1232)。命令行和分档可覆盖，未确认运行值。15 个 DFM 旧帧版本未知，GR 数据单列。

## 一、动态分为什么会随距离变，又会在近处饱和

`OnDynamicParticleAdd` 的 `0x1114618C` 和 `TickDynamicParticle` 的 `0x14A2FA0C` 共用 `0x1103E54C`。后者传入条目地址加 8，所以下表的写回要再加 8。动态集合步长 68 字节。

| 条目偏移 | 从指令到字段 | 作用 |
| --- | --- | --- |
| +16、+20 | `0x1103E718–E748` 三轴差平方和，`0x1103EAC8` 成对写回 | 距离平方 q、综合重要性 |
| +36 | `0x1103EA8C` 写入的第二个浮点数，`0x1103E620–E6C8` 日志参数对应 AngleSig | 角度项 A，单独决定能否计分 |
| +24 | `0x1103E598–E5DC` 计算后写回 | 本条动态分 d |
| +28 | `0x1103E5E0–E5E4` 直接复制组件 +2912 | 玩法关注度，参与超支排序 |

[资源容器](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GPResource.hpp#L1294)的 `ResourceFX` 位于 `0x8B0`。[资源行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GPResource.hpp#L1154)的 `ParticleBenchmark` 在 `0x298`，相加得 `0xB48 = 2888`，正对 `0x1103E5C0` 的读取。`GameAttention` 位于 `0x2B0`，相加为 `0xB60 = 2912`。相邻的 Low、High 和 `GPUConsume` 偏移均不匹配这次非 HD 读取。

令 B 为该基准值，K 为 `g.DynamicParticleBenchmarkDistanceSqr`。`0x14A5E7E0–E7FC` 将名字地址 `0x2E64D78` 与数据 `0x1F2ED638` 关联，文件初值 **640000**。在 K 为正、输入有限、普通执行路径下，

```text
A ≤ 0 或 q ≤ 0       d = 0
其余                 d = B × K / max(q, K)
D = 本轮到达累加点的各条 d 之和
```

原生先除再乘，按单精度执行。`0x1103E784–E788` 在距离小于半径量时直接走角度赋值，另一支有视向点积比较。不能把 A 当作遮挡查询。`0x1103EA88–EAE4` 还组合距离、角度、体量来算重要性与等级，d 只检查角度项的正负。HD 字节非零则转 `0x1103E6E0 → 0xC5D9360`，常规路径取资源行 `+0x2A4 GPUConsume`，绝对值不超过约 `1e-8` 时回退至约 `0.0005`，再做距离折算。

**可复算反例**　固定 A 为正，B 取 48000。距离为 0、400、800、1600、3200 个坐标单位时，d 依次是 0、48000、48000、12000、3000。400 移到 800 即便投影面积缩小，分数仍保持满值。1600 处若 A 变零，分数从 12000 直接归零。此处没有读当前 RT 尺寸、片元调用数或时间戳。

`0x14A32AD8–2B20` 先检查时间差 ≥0.05，再以严格大于 TickInterval（初值 2）置更新位 `+732`。`0x14A2F640–F658、FBE0–FBF4、FCF0–FCF4` 表明只有分数开关与更新位同时有效才覆盖 D。部分对象检查失败也转到累加点，可能沿用条目旧值。故新建时算 d、刷新 D、渲染读取 D 是三个时刻。

## 二、屏幕项如何把指令数和面积换成分值

`0x14A3086C → 0xFE6E9E8 → 0xB3E0270` 查屏幕资源行。非 HD 命中[画质映射](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GPGameplay.hpp#L39683)时，`0xB3E0480–490、0704–0718` 按 312 字节步长取值区并复制。`0x11725ABC–5AC8` 拷贝尾部 32 字节。临时结构从栈 +72 开始，[NumMaxInstructions 和 QuadArea](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GPGameplay.hpp#L39648)偏移 `0x120/124`，正好落在栈 +360、+364。

| 步骤 | 非 HD 正常命中路径，假设非负且无溢出 |
| --- | --- |
| 面积项 P | Q 为 QuadArea。Q 为 0 取 2073600，否则取 `trunc(float(Q) × 1920 × 1080 + 0.5)` |
| 屏幕分 s | I 为 NumMaxInstructions。`trunc((I × P) / H)` 转 float，分支字节为零取 H=800，非零取 600 |
| 汇总 | `0x14A30878–089C` 写单项，`0x14A30A50、0A80` 累加写 S。`0xB3EE250` 另取行 +96 的 GameAttention |

算术见 `0xB3E0808–0864`，中间乘法为 32 位整数。I=40、Q=0 时两个结果分别是 **103680、138240**。Q=1 得同样输出，Q=2 才翻倍。不要把 Q=0 理解成零覆盖，也不能把 1920×1080 认定为当帧分辨率。表未命中、HD 读取行 +120、除数选择的具体资源类别要分开处理。尚无实际行值分布或分数到毫秒的标定。

**S 还有条件追加项。** `0x14A3052C` 保存标志，`0x14A30A64–0A68` 检查其最低位。命中时，`0x14A30BAC → 0xFE6EA00 → 0xB3EE2DC` 取另一分值，`0x14A30BD4–0C04` 使用关注度 1，`0x14A30CF8` 再加到 S。对应名称由 `0x14A30D20–0D2C` 引用的 `SHelmetEffect` 确认。标志初始为零，取决于 `0x14A30324–0338` 返回与状态判断。仅按普通画质表行求和可能漏掉这项，也不应在每轮固定加上它。

## 三、超支后谁先被处理，什么时候恢复

以 [GameplayQuality@3](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L461) 的 Dcap=80000、Scap=60000 和 [Android 两个保留数](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L233)均为 2 举例。`0x14A30DF8–0E24` 用两侧单精度和做总门槛，`0x14A30E64–0F98` 才看单项。[两个回调槽](file:///F:/dfm-workspace/reports/Postprocess-Callbacks-20261226.md#L88)共享对象，以下按到达相应路径描述。

| D、S | 调度动作 | 恢复动作 |
| --- | --- | --- |
| 90000、50000 | 总分恰好 140000，清 +829 | +830、+831 均置 1，申请恢复两类 |
| 90000、50001 | 仅处理动态 | +830 置 1，申请恢复屏幕 |
| 50000、100000 | 仅处理屏幕 | +831 置 1，且当场调用动态恢复 |
| 90000、70000 | 先动态、再屏幕 | 此分支未见新增恢复请求 |

**选择规则**　小数组路径最容易核算。`0x14A31734–17CC` 比动态条目 +28，再比 +24，最后以无符号 +56 破平局。每轮把较小者换到尾部，前方是较高关注度，同关注度时高分在前。屏幕 `0x14A32578–260C` 对应 +8、+16、+24。浮点差约在 `1e-8` 内会进入下一比较。这里没有按累计节约分数达到缺口就停止的逻辑。

`0x14A31950–1978` 的 `fcmp / ccmp / b.ge` 组合只有在 **关注度 < 1 且已跳过数 ≥ 保留数** 时才进入动态标记分支。关注度 ≥1 也会消耗一个跳过名额。屏幕 `0x14A31D1C、1E0C–1E38` 多一道总数不超过保留数就返回的检查。例设四条动态的（关注度，分数）为 (1,10000)、(0.8,40000)、(0.8,30000)、(0.1,10000)，S=50001。仅超 1 分，前两条跳过，后两条均可被标记。两条原始分数合计 40000，只代表候选负载，不能当作降档后净省 40000。若已有三条关注度 ≥1，三条都会跳过。已标记条目在重复超支时进入前排也只会跳过，不能据此认定立刻恢复。

**执行与恢复**　动态 +54 从 0 置 1 后，经对象有效性检查，`0x14A31A58–1A8C` 在对象 +432 集合登记 `DynamicFXMaxLODBiasForScheduler`（`0x14A5E6B0` 注册，初值 2）。PostTick 在 `0x14A34864–486C` 经 `0xFE6EA04` 传给 `0xC5C89A8`，后者写组件 +3628。恢复时 `0x14A32784–27F0` 在额外开关允许时清标记，向同一入口传 0。屏幕 +20 置位后入 +512 集合，`0x14A34A60–4A68` 经 `0xFE6E9F0` 请求 `SetEffectVisibility(false)`。恢复函数先收集并清除已标记条目的标记，再以另一份列表和查询结果补入匹配键（0x14A34EE8–0x14A35138），`0x14A35204–520C` 传 true。`0x14A34B2C–4B58` 依次消费动态、屏幕恢复位并清零。传入 LOD 偏置或显隐请求后，实际少画多少仍取决于资产和运行状态。

## 四、FastTrans 的边缘判断到底保留什么

[切换条件](file:///F:/dfm-workspace/reports/Mobile-FX-20261226.md#L64)只比较 D。Quad 入口有效、当前值不为 1、D>150000 时依次请求 MSAA=1 和 FastTrans=1。当前为 1 且 D≤150000 则先关，再恢复首次缓存的 MSAA。阈值为镜像初值。[PerfGear 另有关闭入口的路径](file:///F:/dfm-workspace/reports/Mobile-FX-20261226.md#L81)。例如 [@0](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L230) 总预算 280000，D=150001、S=0 可以只请求切换。上表四种情况均不触发打开。HD 的 5/10 样本局部降分辨率检查另受 `GIsHD` 约束。

到达[渲染分支](file:///F:/dfm-workspace/reports/Mobile-FX-20261226.md#L92)后，值 2 走[直接采色](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/2764_Pixel_d737d62145ad.glsl#L12)，另一路调用[八邻域检测](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/2053_Pixel_9d9d8eb58117.glsl#L28)和[筛选合成](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/vulkan_global_glsl/0052_Pixel_034ceb5eb75a.glsl#L15)。取低分辨率步长的 Alpha，向右为 x 正、向下为图示下一行。

```text
a b c       Gx = c + 2f + i − a − 2d − g
d · f       Gy = a + 2b + c − g − 2h − i
g h i       E  = 1 − sqrt(Gx² + Gy²)       输出 (E,E,E,1)
取样 texEdge.r > 0.800000011920928955078125 时输出 texColor RGBA，否则 discard
```

[GLES 版本](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak_parsed/glsl_global/1307_Pixel_62ee14c25180.glsl#L18)也使用这组系数。理想同址、无量化时，右列统一比其余高 Δ，则幅值 4Δ，Δ=0.05 已到丢弃边界。若只有右上角高 0.1，幅值约 0.1414，仍通过。**中心孤点即使 Alpha 为 1，八邻域为零时也通过**，相邻输出位置可能失败。等 Alpha 的强 RGB 边也通过。不能从这段 PS 推出最终 RGB 混合、补绘、附件格式或节省比例。

**两路状态也有区别。** 带筛选的合成在 `0x1A05CD0C → 0x1A05D1B0 → 0x1A068AD4` 取状态，直接合成走 `0x1A05BEA4 → 0x1A05C2E4 → 0x1A0688CC`。两处构造分支给同一虚表槽 +72 的参数末两字节分别为 `FF 02`、`FF FF`。这给出了复查深度模板状态的具体入口，但缺少同版状态布局和附件实录，不能认定写入了哪一位模板，更不能把 discard 直接算成最终漏画。

**旧帧核对**　按[帧库口径](file:///F:/dfm-workspace/reports/Frame-Samples-20261228.md#L35)，对三份原始 SPIR-V 做完整 SHA-256 等值连接。`vk:2053/52/2764` 前缀依次为 `d2d2f20b0ac5 / 5f89619c65c0 / 3a8523cf240a`。15 帧 3489 次 PS 绑定、215 个不同 PS 中均为 **0 命中**。这批旧帧没有相同字节的实绘证据，不能排除其他编译版本或其他场景。

## 五、GR 现有路径和 BulletTest 的验证顺序

[GR 5.5.4，CL 1374017](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L2) 的 [Niagara 排序](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraScalabilityManager.cpp#L282)已有重要性降序与实例裁剪入口。[材质分流](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L1129)区分标准和 AfterDOF，先确认目标绘制进入后者。[移动分离半透明](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileSeparateTranslucencyPass.cpp#L19)默认百分比 100、Composition=0。[低分辨率分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileSeparateTranslucencyPass.cpp#L193)创建独立深度和 PF_FloatRGBA，降采深度后绘制。仅对实际进入该路径的视口，1432×720 调到 50% 得 716×360，理论覆盖像素降为 1/4。

**先核对混合，再量收益。** [合成分流](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileSeparateTranslucencyPass.cpp#L243)为 0 且相应排列生效时，非 MultiView 视图将纹理留给 [Tonemap](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/PostProcessTonemap.usf#L363)，公式为 `T.rgb × (1−T.a) + C.rgb × T.a`。独立路径的[像素着色器](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/ComposeSeparateTranslucency.usf#L209)直接返回采样，[混合状态](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/TranslucentRendering.cpp#L1110)为 One / SourceAlpha，即 `T.rgb + C.rgb × T.a`。在相同输入、相同色域的假设下两者相差 `T.rgb × T.a`。取单通道 T=0.4、A=0.5、C=0.2 得 0.3 与 0.5。实际比较要核对预乘、曝光、采样和合成时点，不能由代数直接判定画面错误。

[BulletTest 历史同频段](file:///D:/GR_DevTest/.planning/2026-12-25-bullettest-vfx-gpu-time/findings.md#L253)为 MI 8、1432×720、不限帧、约 705–706 MHz。下表用同档 16 个减全关，单位 ms。

| AA | 全关 | 16 个 | 增量 |
| --- | ---: | ---: | ---: |
| 单采样无 AA | 15.151 | 16.835 | 1.684 |
| FXAA | 15.465 | 17.103 | 1.638 |
| 4× MSAA | 21.319 | 23.601 | 2.282 |

若同时从 4× 切到单采样，整帧差 6.766 ms 中 6.168 ms 已存在于全关，余下交互差仅 0.598 ms。该对照没有启用 DFM FastTrans。单采样增量均值虽低于 2 ms，新增绘制均值 27.64、P95 为 38，需对照[低配 GPU 2/4 ms、DC 20/30 两档](file:///D:/GR_DevTest/.planning/2026-12-25-bullettest-vfx-gpu-time/task_plan.md#L8)分别验收。

**先保证样本数可信。** 本机 BulletTest 独立工程 `Source/BulletTest/VfxLoopActor.cpp` 第 35–41、54–84 行在首次激活和重播时走不同逻辑，重播会创建新 Actor 再销毁旧实例。[旧实验](file:///D:/GR_DevTest/.planning/2026-12-25-bullettest-vfx-gpu-time/findings.md#L22)也出现过瞬时完成。每段应按资源、实例代次、激活后经过时间对齐，剔除重生交界，并以组件快照与实际绘制交叉确认。不要用累计 BeginPlay 次数代替稳定在画数量。

1. **标定模型。** 固定同一角色 LOD、镜头、AA、粒子年龄和循环相位。先取 0/8/16 个，再固定数量改变距离、重叠、屏幕特效。用 `ΔGPU ≈ 固定额外 Pass 成本 + α×新增绘制数 + β×实际着色片元数` 拟合，按材质族分组，留出一个镜头检查误差。若距离分相同而着色数差异大，保留片元项。
2. **分离变量。** 固定单采样，先测 100%，再测 50% 的两种合成。逐帧核实 AfterDOF 绘制数、附件尺寸、深度降采、合成事件与实际样本数。另做 4× 对照。没有进入分离路径的素材作为对照组。用孤点、薄烟、亮边和人物遮挡检查色差与闪烁。
3. **再测调度。** 先旁路记录每条估分、保护位、入选顺序和恢复帧，重放第三节四组分数，并检查切换阈值两侧。执行试验时交错多轮全关与开启，剔除切换帧，按频率、温控、告警分层。取同帧 Vulkan 提交执行区间并集，分别报告配对增量、整帧 P95、绘制数和画质。40 FPS 预留 30% 时常规上限 17.5 ms，帧间隔不能替代 GPU 工作时间。

以上为离线推导与 GR 试验设计。没有同版 DFM 设备回读、实测耗时或新 BulletTest 采样。
