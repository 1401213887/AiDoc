# S1Game 移动 Forward 的附件写回与 DFM 对照

**主场景 RenderPass 内，S1Game Low 的基准是 Depth 0、Color 2，Mid 的基准是 Depth 1、Color 2。** Low 多留了一份内联调色前的 HDR 场景色。Mid 的第二张颜色图存的是深度副本。建议先试 Low 的 HDR 丢弃，再查 Mid 的 DepthAux 消费者。先看表 1 选定计数范围，第二、三节按阶段复算，第四节给出优化和验收条件。

Android Vulkan ES3.1 · UE 5.5.4 · 2027-01-01 · 本机 GR DevTest 工作区

## 1. 先固定写回的范围

**表 1　每帧每个图形附件按一次 STORE 计，单元格为 Depth / Color。** 同一图像在下一段重新 LOAD、STORE 时再计一次。一次 RenderPass 内多次写片元、NextSubpass、Clear 或读输入附件均不另算。Depth 指原生深度附件，Stencil 不另加一次，DepthAux 按颜色附件计。这里不统计计算着色器、拷贝命令或物理 DRAM 事务。

| 对象 | 主场景结束 | 累计到场景输出，暂不计独立 UI | 累计到 UI 完成 | 再做一次旋转绘制 |
|---|---:|---:|---:|---:|
| DFM 94 份历史帧 | 0 / 1 | 0 / 2 | 0 / 2 | 样本无此额外阶段 |
| S1 Low，内联调色，保留 HDR | 0 / 2 | 0 / 2 | 0 / 3 | 0 / 4 |
| S1 Low，关闭 HDR 保存的试验目标 | 0 / 1 | 0 / 1 | 0 / 2 | 0 / 3 |
| S1 Mid，70% + PS TAA + 空间放大 | 1 / 2 | 1 / 5 | 1 / 6 | 1 / 7 |

**适用条件。** S1 两行基准均按首启、普通游戏主视图、单采样、单视图、MobileHDR、Forward SinglePass、没有完整预深度、无强制覆盖推导。Low 的主路径由两份旧 845 帧交叉验证。Mid 未找到与当前配置完全匹配的真机帧，表中是条件推算。UI 假定单独打开一次 Slate Pass。DFM 的调色或放大和 UI 已在同一最终 Pass，两个累计列的第二次保存指同一附件。

**表 1 只跟踪主画面及主场景随附的深度。** 不含独立 Velocity、CustomDepth、阴影、HZB 各 mip、Bloom、曝光、VT、额外透明和 UI 模糊中间目标。Mid 若恰有一段独立 Velocity 重新挂接主深度并保存速度图，计入该段后，含 UI 的 1 / 6 变为 2 / 7，其中一次 Color 是速度。若再旋转则为 2 / 8。不要把该例套到没有速度绘制或合并了 Pass 的帧上。

### 计数如何从源码推出

[RenderGraphPass.cpp 50–106](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderGraphPass.cpp#L50) 对普通颜色附件默认 EStore，Memoryless 则 ENoAction。ResolveTexture 和原目标相同时跳过 Resolve。深度还要看是否使用该 aspect，DepthRead 也属于使用。随后 [VulkanRenderTarget.cpp 1035–1105](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanRenderTarget.cpp#L1035) 将动作写进 Vulkan 描述。1× 下不会为同一张图的 Target 与 Resolve 计两笔。

[MobileShadingRenderer.cpp 3787–3803](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L3787) 在没有 ForceMultiPass 覆盖时为 Vulkan 选择单 Pass。[设备分档 1683–1728、1808–1879](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1808) 和 [首启质量设置](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Scalability.cpp#L1930) 决定默认档位。已有用户设置、调试开关、地图覆盖和设备子档均可能改变帧结构。项目[超分预设表](file:///D:/GR_DevTest/S1Game/Config/DefaultUpscalerArbiter.ini#L22)注释了 Low 和 Mid 的自动预设，[插件无匹配时保持原配置](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/UpscalerArbiter/Source/UpscalerArbiter/Private/UpscalerArbiterModule.cpp#L205)。

## 2. Low 先去掉内联调色前的那一次保存

**图 1　Low 的颜色数据流。** 圆括号是该阶段新增的附件保存次数。图中假定 UI 单独一次，交换链需要旋转绘制。

```text
场景 S0 几何 → S1 透明 → S2 内联调色 → ViewFamily 输出（C +1）
     │           │                         ↓
     │           └─ HDR SceneColor（C +1）  Slate 同图加载、保存（C +1）
     └─ 主深度用到段末即丢弃（D +0）          ↓
                                      旋转到交换链（C +1）
```

Low 的 AA 质量 0 对应无 AA，EarlyZPass=2 只对 Masked 做预深度，关闭 HZBOcclusion 与实例遮挡，软件遮挡设为 3，ScreenPercentage=100。内联调色使用原位置的 HDR 颜色，第二槽绑定 ViewFamilyTexture，DepthAux 不参与。[槽位绑定 2430–2442](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2430)和[内联调用 2631–2635](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2631)给出了这两张图的关系。

- **Depth 0。** 常规 Low 没有触发保深条件时，[深度创建 327–335](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/SceneTexturesConfig.cpp#L327)使用 Memoryless。独立透明、平面反射、额外 HZB 需求、强制保深、水面 KeepDepth 等仍可改变结果。[保深条件 784–838](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L784)
- **Color 2。** 内联 Tonemap 读了 HDR，再写另一张 LDR。控制 HDR 丢弃的 [DiscardColor 注册值为 0](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L125)。[内联判定 842–855](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L842)与[SceneColor 实际分配 633–644](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneTextures.cpp#L633)表明，满足条件并置 1 后可以只留 LDR。
- **UI 与旋转各加一次。** 旧帧的 Slate 重新加载同一张 LDR，再存回。若 Vulkan 需要 PreTransform，[VulkanViewport.cpp 931–947](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanViewport.cpp#L931)又以 DontLoad_Store 画到交换链。普通复制或直接呈现不应自动加一次图形附件 STORE。

**旧帧实例。** [0.rdc](file:///E:/GPUCapture/845/0.rdc) 图像 110306 为 HDR，8882 为调色结果，110310 为主深度。[845GPUTraceDefault.rdc](file:///E:/GPUCapture/845/845GPUTraceDefault.rdc) 依次为 148969、8930、148971。两帧都先存两份颜色，UI 再存第二张图，最后旋转。另有 CustomDepth 首次保存和 GameplaySeeThrough 重新挂接它的一次保存，以及 R8 掩码。因此两帧各自全部图形段是 D2 / C5，两个深度 STORE 都来自同一张 CustomDepth。

[OnePassForwardDSDontCare.rdc](file:///E:/GPUCapture/Mobile/Forward/OnePassForwardDSDontCare.rdc) 的 HDR 34316、深度 34318 都是 DONT_CARE，只存 9115。它证明这组附件状态曾实际运行。几份旧帧的场景、包体、开关不同，不能用来比较帧耗时。当前 Android 父档还有 [FullscreenApply=1](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1727)，[旧 SeeThrough 入口 1928 与 Deferred 分支 1936–2061](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L1928) 有不同条件，不能给当前所有 Low 帧固定加 D2 / C1。

## 3. Mid 要分清原生深度与颜色格式的深度副本

**图 2　Mid 基准路径。** 图内的两种深度数据有不同消费者。按 Vulkan 格式计，主段为一深两色。按数据用途计，主段保存了两份深度信息和一份场景色。

```text
主场景结束    SceneDepth（D +1） → 速度测试、TAA、按需构建 HZB
             DepthAux  （C +1） → 依赖辅助深度的材质或后处理
             HDR Color （C +1） → TAA 历史色（C +1）
                                 ↓
                            Tonemap（C +1）
                                 ↓
                            空间放大（C +1）→ UI（C +1）→ 可选旋转（C +1）
```

1. **原生深度。** Mid 继承 Android 的 EarlyZPass=0、HZBOcclusion=1，Android 引擎配置的 AllowSoftwareOcclusion=0。TAA 单独就能让 bKeepDepthContent 成立。HZBOcclusion 与软件遮挡的组合也会保深。实际创建 HZB 另由 [ShouldRenderHZB](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L4117) 判断。关闭单一 HZB 开关无法消除 TAA 对深度的需求。
2. **辅助深度。** [RenderUtils.cpp 519–536](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RenderCore/Private/RenderUtils.cpp#L519) 对无完整预深度的 Vulkan HDR Forward 请求 DepthAux。[TonemapSubpass 默认值 0](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePassRendering.cpp#L92)，因此 [渲染器 484–490](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L484) 没有用内联条件取消它。1× Forward 下 [SceneTextures.cpp 1151–1169](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneTextures.cpp#L1151) 以普通颜色附件分配，默认 R16F，精确模式 R32F。若启用完整预深度，则主段通常变为 D1 / C1，预深度段另有 D1，不能只看主段就判定带宽更低。
3. **TAA 与放大。** [AndroidScalability.ini 6、282–288](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L282) 给 Mid 70% 与 AA=2。[AndroidEngine.ini 140–141、175](file:///D:/GR_DevTest/UE5EA/Engine/Config/Android/AndroidEngine.ini#L140) 默认关闭时间上采样及移动 TAA Compute。[TAA 1031–1040](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/TemporalAA.cpp#L1031) 有一次全屏写色。[后处理 4476–4503](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessing.cpp#L4476) 传入的是 SceneDepth 与 Velocity。空间放大条件看 [3993–4012](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessing.cpp#L3993)。后面还有放大时，[Tonemap 4583](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessing.cpp#L4583) 没有直接接管最终输出，由 [PrimaryUpscale 4715–4746](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessing.cpp#L4715) 再写一次。100% 且无需其他末段时可以少一次，但像素总量会上升。
4. **额外速度段。** [移动管线 2127–2138](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2127) 可分别请求不透明、半透明速度。[VelocityRendering.cpp 300–325、353–402](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/VelocityRendering.cpp#L353) 会检查 TAA、相机切换、平台支持和有效绘制。独立挂回 SceneDepth 的实际 RenderPass 即便深度只读，也可能有 STORE。按实际 Pass 计，不能把两次函数调用一律加二。

[FullForward.rdc](file:///E:/GPUCapture/Mobile/Forward/FullForward.rdc) 可复核 TAA → Tonemap → Upscale 三次独立写色。它还包含 FullDepthPrepass，主段没有 DepthAux，分辨率为 1160×576 → 1448×720。该帧只能佐证分支，不能代替本机默认 Mid 的同版验证。

## 4. 与 DFM 对照后的优化顺序

**优先做能单独开关、能验证最后一次读取的改动。** [DFM 94 帧明细](DFM-Forward-OnePass-94.tsv) 中 10 帧同段调色，79 帧独立调色，5 帧仅保存单采样 Resolve。94 帧各有一份主颜色和一份最终颜色。DFM 同段调色的样本复用原色槽，S1 Low 有独立 LDR 槽，直接丢弃 HDR 就能达到相同的主场景保存次数。

| 顺序 | 建议 | 预计减少 | 条件与风险 |
|---|---|---:|---|
| 1 · Low | 单独试 r.Mobile.TonemapSubpass.DiscardColor=1 | 主段 C −1 | 限 1× 内联主视图。核对最后一个 HDR 读者，重点查平面反射、后置扩展、截图及水面。不能同时丢掉 ViewFamily 输出 |
| 2 · Mid | 让段后深度读取统一走已保存的原生 SceneDepth，满足条件后移除 DepthAux | 主段 C −1 | 先查实际绑定，统一 Shader 排列、PSO、MRT 和后处理。保留原生 D1。测试软粒子、雾、水面、后处理材质与低分辨率透明 |
| 3 · Mid | 让 Tonemap 直接输出目标尺寸，或把放大和调色做成一次最终绘制 | 空间放大分支 C −1 | 保留 TAA 历史。插值与非线性调色的先后顺序改变时，验证高亮边缘、色带、清晰度和总 GPU 时间 |
| 4 · 两档 | 先检查交换链预旋转，其次评估最终输出与 Slate 同段 | 满足条件时各 C −1 | 只针对实测存在的独立写回。旋转要验证横竖屏、输入与截图。Slate 要保证同尺寸、同目标且中间没有截图、背景模糊或额外依赖 |
| 5 · 条件项 | 对 Velocity、CustomDepth 的重复保存找最后使用点 | 按实际附件计 | 后续还要读深度或模板则不可丢弃。旧帧的 SeeThrough 只读重挂不能直接证明当前版本仍有同样成本 |

**DepthAux 不能靠改精度开关移除。** [格式逻辑](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/SceneTexturesConfig.cpp#L421) 只区分精度。编译端的 [USE_SCENE_DEPTH_AUX](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/ShaderCompiler/ShaderCompiler.cpp#L3541) 控制输出，[MobileBasePassPixelShader.usf](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/MobileBasePassPixelShader.usf#L1348) 写 SvPosition.z。[SceneTexturesCommon.ush 308–329](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/SceneTexturesCommon.ush#L308) 可在原生深度、输入附件与 DepthAux 采样之间选择。Vulkan Subpass 只能解决同像素依赖，任意 UV 或跨 Pass 消费者必须迁移后再删。

### 可量化的上限与验收

以 1072×536 的 32 位 HDR 为例，少存一张图对应 2.19 MiB/帧的未压缩整面字节数，60 FPS 约 131.5 MiB/s。内联调色仍需读 HDR，不能再虚加一次外存读取节省。Mid 若内部尺寸为 1120×504，R16F DepthAux 整面约 1.08 MiB。后者为算例，实际按对齐后的纹理尺寸复算。压缩、裁剪和驱动行为都会改变实测流量。

验收使用同一构建、场景、机位和分辨率，先固定 TAA、Bloom、透明与 UI，再单变量切换。记录每次 BeginRenderPass 的 image、format、loadOp、storeOp、样本数、下一消费者与实际 GPU 外存写入字节。Low 要看到 HDR 从 STORE 变为 DONT_CARE、LDR 仍 STORE。Mid 要看到第二颜色附件消失，TAA、HZB 与水面深度读取仍有效。最后实测 GPU 工作时间、透明边缘和移动镜头稳定性。

## 5. 证据和边界

[逐附件明细](S1-Forward-Stores.tsv) 来自 11 份本地旧 RDC 的 Vulkan 结构化记录，选出 7 份相关帧，使用 chunk 索引定位，未做实时回放。枚举 STORE=0，DONT_CARE=1。表中只列主段、代表性对照和两份 845 的完整图形段。[只读解析脚本](file:///D:/GR_DevTest/.planning/2026-12-27-dfm-forward-s1game/s1_rp.py)及本次提取的附件描述在原任务目录。DFM 采用[已经核对过的样本](DFM-Forward-S1Game.md)，两组抓帧均不能指定为当前同版。

本机 Build.version 标记 CL 1374017，不代表整个 P4 工作区同一修订。MobileShadingRenderer.cpp 与 VulkanRenderTarget.cpp 有 CL 1381490 本地编辑，本次按实际工作区读取。项目 DefaultDeviceProfiles.ini 本地 #49，检查过 #52 的差异，涉及部分 GPU 的归档调整，本文基于已经落到 Low 或 Mid 的设备。未修改工程源码、配置或已有 CL。未重新 Cook、启动游戏或采集新的 Android GPU 计数器。
