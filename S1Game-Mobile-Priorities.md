# S1Game 移动端渲染与性能工作优先级

2026-12-28  ·  GR DevTest  ·  Android Vulkan 为主，iOS Metal 单独验收

**先用同一候选包确认三档实际运行路径。** 通过后，性能组优先处理低端 NeoRing 流送与内存、冷启动到首战的 PSO、长局持续掉帧。渲染组同步校准 Low 的视口、曝光和抗锯齿，接着查多人角色与大面积环境材质。三角洲手游最有用的经验，是让材质、特效、预编译和流送都按设备能力与实际玩法分配预算。

优先级按能否进入并完成一局、战斗信息是否可靠、影响持续时间、证据强度与改造成本排列。没有线上机型占比，未按用户规模估算收益。表中顺序是资源冲突时的取舍，渲染和性能可以并行。发现关键技能不可见、遮挡错误或启动失败，直接按阻断问题处理。

| 顺序 | 主要工作 | 首轮要交付的结果 |
|---|---|---|
| 发包前置 | 同包双管线与机型验收 | 一份包在 Low、Mid、High 的真实 Pass、材质、缓存及包体清单 |
| 1 · P0 | 低端大世界流送、内存和落地 | 按连续跑图、传送、重进分组，复现并定位极慢点，核对碰撞与资源就绪 |
| 2 · P0 | 启动和首战 PSO | 同时控制预编峰值、首次使用等待和跳绘，避免优化一项损伤另外两项 |
| 3 · P0 | 长局帧率与帧间隔 | 从 GPU、提交线程和显示队列中锁定首个超时环节，解释 60 → 48/40 档 |
| 4 · P1 | Low 画面、曝光与 AA | 先校准视口和颜色，再用相同画面范围和曝光决定 FXAA 能否上线 |
| 5 · P1 | 多人角色和技能可读性 | 敌友与远近角色分别测量，保留预警，控制多层透明和粒子模拟 |
| 6 · P1 | 场景材质与植被 | 从当前真机帧选三个高覆盖材质，逐项验证减层、减采样和预深度 |
| 7 · P1 | 场景可见量、绘制提交和 CPU | 在高密街区压可见件数、Section 和提交成本，建立可重复的内容检查 |
| 8 · P1 | 设备、内存、帧率与画质组合 | 形成可验证的默认值、合法组合、例外和回退，统一记录生效值 |
| 9 · P2 | Mid / High 光照与高阶优化 | 结合实际画面改善和耗时决定 GI、阴影和局部灯投入，保留小规模技术试验 |

## 先把发包基线定下来

保留单包、Android Low/Mid 走 Forward、High 走 Deferred 的既定方案。[三档配置](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1808) 指定运行请求，[引擎默认](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L3811) 是 Deferred。[编译定义](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/ShaderCompiler/ShaderCompiler.cpp#L3522) 会改变 Shader 变体。当前本地配置和材质实现没有找到原型的双管线开关，P4 CL 1239741 仍为 pending shelf。[11 月原型](file:///D:/GR_DevTest/.planning/2026-10-29-mobile-dual-pipeline-cook/progress.md#L528) 同包两路进过 NeoRing，[旧包增量估计](file:///D:/GR_DevTest/.planning/2026-10-29-mobile-dual-pipeline-cook/findings.md#L360) 约 2.2 GB。后续序列化 tag3 和反射捕获修改缺同等复验。当前 CI 是否另行引入了实现，需要查候选包和构建记录。不能凭本地文件判定发行包一定缺变体。

[DFM 离线样本](file:///F:/dfm-workspace/reports/Dual-Pipeline-20261226.md#L5) 也能区分“引擎有两套类型”和“这次打包选了哪套”。本版导出配置只选 Forward，不能推定所有发行内容或真机档位。S1 应按以下三步验收，已有同版证据时直接复用。

1. 用同一包哈希记录构建命令、全局与材质 Shader 库、反射捕获、稳定键、PSO 文件和增量包大小。按档检查实际 Shader / RenderPass、关键材质默认回退、丢绘及反射。用启动日志和抓帧交叉验证，控制台回读仅作辅助。
2. 用 845、865、888 或以上及 Mali 覆盖冷启动、大厅、NeoRing、首场交战、结算和第二局。P4 本地 BaseDeviceProfiles #9、DefaultDeviceProfiles #49 落后于 #10、#50。CL 1376619 已修订 Mali 与 Xclipse 匹配，核查 G715/G720、G72 实际父链，避免重复修复。
3. iOS 单列。[iOS 档位](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1231) 有独立缩放配置，[UpscalerArbiter](file:///D:/GR_DevTest/S1Game/S1Game.uproject#L1113) 平台列表只有 Win64 和 Android。取低、高各一台验 Metal 的实际管线、附件、内存、首见编译和长局热稳态。本文没有足够的 iOS 实测来量化收益。

## 1　先查清 MI 8 的异常慢点和内存压力

本次重读了 12 月 24 日 [200 张截图与日志](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/_run.log) 和[原表](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/NeoRing_OSD_final.csv)。原图显示 Development、LocalCL 1373072。**有 80 张的 Frame 实际显示至少 100 ms，74 张为三位整数，6 张为四位整数。** 旧表按四个数字还原小数，80 张全部被缩小，其中 32 张原先落在 33.3 ms 以内。旧报告的点位 P95、最慢点、线程相关性不能据此指导渲染减面。

| 原图 | 原表 Frame → 屏幕 Frame | 能区分的问题 |
|---|---|---|
| [#12](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp012.png) | 20.69 → 20.69 ms | 819 Draw、BasePass 530，适合查绘制提交，并非最卡地点 |
| [#72](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp072.png) | 21.87 → 218.73 ms | 空中、World Partition 红色告警，原统计会判为达标 |
| [#92](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp092.png) | 39.69 → 3969.70 ms | Game 显示 3858.22 ms，无同样的红字。还需查 GT、分配、IO、GC 和系统调度 |
| [#148](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp148.png) | 54.60 → 546.02 ms | 红色告警，Draw 235.54、RHIT 322.39 ms，两个线程读数也被截断 |
| [#165](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/tp165.png) | 19.42 → 19.42 ms | 红字为纹理流送池超预算，与 World Partition 告警分开统计 |

[逐点复核 CSV](S1Game-Mobile-NeoRing-Audit.csv) 保留原值、原图路径、日志行、告警与重读结果。80 张中 71 张有 World Partition 红色告警，66 张截图后紧接着触发脚本低内存强停，二者重叠 62 张。全日志有 88 次可用内存低于 600 MB 主动强停，包含重复采集。**这些记录不能算作系统杀进程，也不能据此判定存在内存泄漏。** 12 月 23 日的[另一轮 200 点](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261223/_run.log) 同样筛查没有命中该红字与长读数模板，未确认包、设备状态与测试条件相同，先核对差异。

S1 已有 [Low 的分帧注册参数](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1850) 和[纹理与 VT 限额](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L407)。借鉴 [DFM 内存分档](file:///F:/dfm-workspace/reports/Mobile-Streaming-20261226.md#L3)，把物理内存、运行可用量与各资源池拆开记录。先做三组复现。

- 从同一冷启动连续跑到 #72、#92 对应区域，再按旧顺序传送，最后单独重进。保持默认材质和加载距离，按包、进程、首次到达、流送追赶、落地后稳定观察分别报数。加入快速移动、进出建筑和两局往返。若仅传送或自动恢复触发，单独治理压力测试，正常局性能以连续路线为准。
- 同步采集系统 MemAvailable、进程 PSS、驱动、纹理与 VT、网格、PSO、UI、异步加载、组件注册、GC、碰撞就绪、可见 Cell 缺口和原始帧时间。检查[已改的 36 个移动网格](file:///D:/GR_DevTest/.planning/2026-12-23-mobile-collision-fix/task_plan.md#L12) 是否在受测 Cook 中，核对行走地面、掩体与碰撞，不能把高度偏差直接归因给它们。
- 验收同时看落地等待、连续移动时的卡顿和缺块、两局峰值与回收后的基线。不能靠缩短加载距离或降低纹理池把压力转移给弹出、碰撞和重复读盘。

## 2　启动预编与首次交战一起验收

[旧 MI 8 对照](file:///D:/GR_DevTest/UE-Android-PSO预编译内存爆表-845进大厅前被系统杀死-根因与规避.md#L52) 中，预编开启时峰值 PSS 5.17 GB，停在启动图后被杀。关闭时进入大厅约 3.23 GB。另一台 NX809J 的[多人技能短测](file:///D:/GR_DevTest/docs/S1Game-多人技能组长帧归因-PerfDog-Trace联合分析-PSO等待-纹理流送Flush.md#L11) 有 17 个超过 33.3 ms 的长帧，其中 4 个等待图形 PSO，整帧 66.5–141.0 ms。两台设备、不同包、不同阶段，不能用这些数推算当前包开关收益，也不能定位到某个具体技能。

[Android 配置](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidEngine.ini#L45) 已开启文件缓存、异步预缓存和条件跳绘。启动暂停后，[项目判断是否有任务](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Unlua/GFUnluaHelper.cpp#L1074)，[Lua 恢复批处理](file:///D:/GR_DevTest/S1Game/Content/Script/Client/Modules/Startup/ShaderPrecompileMdt.lua#L54)。[构建脚本](file:///D:/GR_DevTest/S1Game/Scripts/Function_Engine/PSO/pso.py#L149) 已有分目录能力，移动 cook / shk 一次解析一个 variant，目录缺失时可回退公共目录。先核实这次到底带了哪些键、选了哪套、完成了多少。

参照 [DFM 按质量、区域和频次筛选候选](file:///F:/dfm-workspace/reports/PSO-Selection-20261226.md#L3)，S1 先按管线和实际材质质量隔离，再按大厅必需、进图必需、首战角色／武器／技能、结算分批。保留低频项的异步路径，按内存余量限制并发和驻留。冷缓存与第二局分别记录到大厅时间、峰值 PSS、首次使用等待、未完成项、跳绘次数和最长延显帧数。关键目标与预警要求首次可见时完整。

优先排查两个源码差异，均未证实是历史长帧根因。

- [MeshPassProcessor.cpp](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MeshPassProcessor.cpp#L1576) 在允许跳绘且未完成时请求异步 PSO 并直接返回。计数应放在实际返回点，关联材质、角色、技能和首次成功绘制，不能只看后续日志。
- [移动 PSO 收集](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L1457) 按附件 VRS 能力及开关设置标志，[实际 RHI](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Public/RHICommandList.h#L1264) 看着色率纹理是否存在。另查 Masked 的[实绘深度状态](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L1315)与[预收集分支](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileBasePass.cpp#L1510)。先比最终键的附件、深度状态、样本数和 Subpass，再决定是否新增变体。

12 月 16 日另有 4 帧纹理数组同步 Flush。CL 1361745 后，[普通](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Streaming/Texture2DArrayStreaming.cpp#L111)和[动态数组](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Streaming/Texture2DArrayDynamicStreaming.cpp#L101)已传入 bFlushRHIThread=false。[RHI 仍有 Staller](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/RHI/Private/RHICommandList.cpp#L2512)，新包复测残余等待即可。

## 3　把长局掉帧和偶发卡顿分开处理

[BKQ-AN00 这局 NeoRing](file:///D:/GR_DevTest/docs/2026-12-25_20261225_144843_trace_帧率下降分析.md#L21) 在 60 FPS 上限下，对局均值 51.79 FPS，最差 30 秒 41.8 FPS，那个窗口却没有超过 33.3 ms 的长帧。120 Hz 屏上，16.7 与 25 ms 交替就会落在约 48 FPS，持续 25 ms 就接近 40 FPS。单独解决首战尖刺，仍会留下持续不流畅。

[低谷窗口](file:///D:/GR_DevTest/docs/2026-12-25_20261225_144843_trace_帧率下降分析.md#L152) 的 GT 限帧等待为零。RHI 统计里 Acquire Backbuffer 约 15 ms，战斗阶段缺 GPU Pass 时间线。[外层计时](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanViewport.cpp#L1082) 还包括复制命令，[内层计时](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanSwapChain.cpp#L732) 包住取交换链图像。不能将两层相加或把等待当成 GPU 着色时间。

固定 120 Hz、60 FPS、场景与相机，先复现平静跑图、多人交火、缩圈与结算。同步采 GPU 提交执行区间、帧呈现时间、队列深度、fence、RHI 翻译独占时间、GT/RT、频率与温度。以 30 秒最差窗口、25 ms 档占比、P95/P99、输入到显示延迟和热机后功耗验收。

- GPU 工作下降且呈现恢复时，按该机真实 Pass 排序。High 优先拆 BasePass、Deferred 光照和阴影、透明、TAAU 与 HUD。没有有效分段计时，就用同机交错 A/B/A 的整帧差。
- GPU 有余量而 Acquire 仍长时，保持画质，单独对照刷新率、帧节奏与队列策略。先验证当前 PresentMode 和实际出帧，避免直接解锁帧率。
- GT、RT、RHI 自身工作逼近预算时，分别查角色和技能 Tick、HUD 重建、重复 ViewFamily 的来源、InitViews、动态绘制命令与提交批次。对比扣除等待后的独占时间。多人短测中的 GM 面板加载不计入常规 HUD。

## 4　渲染首先修正 Low 视口、曝光和抗锯齿

Low 已有 [单 Render Pass 与内联 Tonemap](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2553)。MI 8 的 [BulletTest 同包对照](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/Saved/NeoVfx/MI8_NoAA536.md#L5) 在 16 个特效、无 AA 时，独立后处理 20.21 ms，内联 17.53 ms。但[有效画面](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/Saved/NeoVfx/MI8_NoAA536.md#L43)从 953×536 变成 893×536，向左偏约 60 像素且偏暗。**2.68 ms 只是这次路径差，对齐画面后要重新测量。**

1. 保持 Low 的 CSF 0.75、ScreenPercentage 100，先核对 [TargetSize 与视口](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessTonemap.cpp#L1243)、ViewRect 原点、宽高比约束、旋转和安全区。用正式包区分相机黑边与错误偏移，验证准星对中、各宽高比和左右裁切。
2. 复用 [1379605 曝光 shelf 的验证结果](file:///D:/GR_DevTest/.planning/2026-12-26-forward-onepass-tonemap/progress.md)。先与相同曝光和功能的常规 Forward 对照，再看 Deferred 美术基准。核对室内外切换、肤色、头发、描边、暗部、天空渐变和受击提示。隔离编译及合成输入通过，Android 绑定与实际镜头仍需验收。
3. [12 月 28 日 MI 8 近景测试](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/Saved/NeoVfx/MI8_InlineAA536.md#L9) 中，16 人、16 特效下，最终旋转 FXAA、2× MSAA、4× MSAA 相对无 AA 的整帧 GPU 增量分别为 **0.17、4.49、10.08 ms**。先试 FXAA，对照无 AA 和 2×，重点看运动细线、远敌、准星和文字。[实验开关](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanViewport.cpp#L27) 默认关闭，CL 1381490 是 BulletTest 实验。最终旋转会滤到已合成 UI，需检查设备最终画面。若模糊，评估仅对场景处理的额外读写，保留无 AA 回退。

[DFM 的档位与机型例外](file:///F:/dfm-workspace/reports/Mobile-AA-20261226.md#L104) 支持分设备定方案。Mid 先保留常规 TAA 和 Bloom，High 保留 TAAU 基线。低端实验证明不了其他机型的最优选项。

## 5　多人先看角色，再按重要性压特效

[另一轮 MI 8 测试](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/Saved/NeoVfx/MI8_VFX_Squad16.md#L9) 在约 660 MHz、含速度面的旧路径中，单模板人换成 16 套第三人称角色后，无特效场景 9.929 → 18.165 ms，差 8.236 ms。在 16 人场景再加 16 个特效摆位，增加 1.639 ms。前者涉及数量、资产、LOD 和速度等工作，不能除以 15 当单角色成本。该样例缺完整动画蓝图、武器、动态阴影和网络，不能与上节约 708 MHz 的内联数据相减。

- 固定相机分别测 1/4/8/16 人、近远、敌友、基础装和高复杂度皮肤，逐步加武器、动画和阴影。先找材质槽与 Section、发片遮罩、轮廓、速度、蒙皮和动画更新的主要成本。[移动队友在部分路径提升一级细节](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Components/S1CharacterAvatarComponent.cpp#L1223)，全敌人测试可能漏掉队友成本。
- [Android 各档 Niagara 质量都为 0](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1698)，且禁用 GPU 粒子。样例里 DiMian 在 Low 没有启用的发射器，还有部分材质回退告警。先逐技能验敌我范围、弹道、命中反馈、烟雾遮挡与消散时间，确认低档替代效果。正式包丢失玩法提示时直接升 P0。
- [DFM 对动态特效与屏幕特效分别计量](file:///F:/dfm-workspace/reports/Mobile-FX-20261226.md#L18)，还控制弹着、枪口和拖尾上限。S1 的 [FFXBudget](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L261) 已汇总 GT、并行任务、RT 和 RHI 绘制压力，[Niagara](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L3243) 有按预算剔除和豁免条件。先核对移动包是否启用及每类资产如何配置，再补屏幕覆盖、叠层、材质开销与玩法优先级。先减重复火花、远处尾迹、装饰残留，保留预警和遮挡。按真实技能组合记录同时激活数和 GPU 增量，不能把 DFM 的分数换算成毫秒。

## 6　环境材质先减层，再试植被重复裁剪

[复算逐 Draw 数据](DFM-Forward-S1Game-Draws.csv)，S1 旧 TDM 筛选后 123 个 Draw 的材质图像读取静态指令中位数为 13，其中 101 个带 VT 和数组读取的 Draw 为 13，22 个不带 VT 的为 2。[DFM 旧十帧](file:///F:/dfm-workspace/reports/Forward-Captures-20261227.md#L26) 相应筛选后 1396 个 Draw 为 2。场景、样本和覆盖率不同，静态指令不能折算为耗时，也没有证据把差额全算到 VT。

先在现包真机取高覆盖墙面、地面、植被前三个热点。按实际 Shader 哈希回溯材质实例，分轮烘平次级混合、减少数组层、复用同坐标同导数 VT、简化远景法线与粗糙度。优先用现有质量分支和远景实例，保留角色、武器和关键金属。[平台通用覆盖](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidEngine.ini#L38) 目前未开，不能推断单个资产缺少分档。

[DFM 有八组疑似前后两遍](file:///F:/dfm-workspace/reports/Forward-Captures-20261227.md#L32)，早段裁剪，晚段无 OpKill。S1 的 [Masked PS](file:///D:/GR_DevTest/UE5EA/Engine/Shaders/Private/MobileBasePassPixelShader.usf#L249) 特意保留裁剪防止实心叶片。只对实际写过预深度、覆盖一致、深度 Equal 的静态资产验证，先排除风摆、WPO、PDO 和渐变 LOD。看两遍合计时间、片元量、包体与首见 PSO，横移时检查漏光、实心卡片和共面串色。详见[材质与植被实验设计](DFM-Forward-S1Game.md#L85)。

## 7　削减可见件数与 CPU 提交

用 #12、#60 等高绘制量点位重采稳定镜头，另取室内门口和林地横移。分开查 World Partition 加载、可见 Primitive、BasePass / Prepass 绘制、Section、三角形、片元负载与 RT/RHI 时间。项目的 [DrawCallBudgetTrack](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L61) 已有按绘制量调整 LOD 的入口，开关默认关。先用已有的平台标签、VisualGrid、HLOD 和合批工具减少重复装饰与远景小件。按区域保存超预算资产清单，给资产检查补材质采样、Section、顶点和每镜头总量。保留掩体、战术标志物、脚下碰撞和远敌轮廓。旧 Nord 的 DC 建议值不能直接用作 NeoRing 的硬性门槛。

[DFM 的静态路径](file:///F:/dfm-workspace/reports/Mobile-Visibility-20261226.md#L3) 允许 PVS 先减少候选，再做软件遮挡。S1 [Android 默认关 PVS](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1712)，Low 请求软件遮挡模式 3。[组件登记](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PVS/PVSSceneData.cpp#L211) 和[工作线程数大于门限](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L5051)也影响执行。先确认移动 Cook 桶覆盖最新合并网格、实际 worker 数、剔除计数，再在遮挡密集街区按启动配置做现状、PVS 单独、组合的对照。记入 CPU 查询、数据内存与预处理时间，覆盖快速转向和开门。收益不稳定或有误剔时停止扩大。全图重分区和新的 GPUDriven 管线后排。

## 8　先记录最终画质组合，再做自适应

[DFM 的 Android 档位](file:///F:/dfm-workspace/reports/Resolution-Tiers-20261227.md#L11) 中，其中三个设备等级的默认场景短边同为 720，背缓冲短边却分别是 1080、900、720。另一层再限定目标帧率能选择哪些画质。值得借鉴的是分开管理 GPU 能力、内存、玩家偏好和场景阶段，S1 可以沿用现有三档和 [UpscalerArbiter](file:///D:/GR_DevTest/S1Game/Config/DefaultUpscalerArbiter.ini#L9)，无须重建六档。

从第一轮就记录 DeviceProfile 父链、首启与保存画质、场景、刷新率、目标 FPS、最后写入来源、实际 ViewRect、输出短边、AA、上采样器、GI 与阴影。有了前三项数据再决定可开放组合。Low 的 0.75 × 100% 与 High 的 1.5 × 50% 按 720 基准算，内部短边都约 540。输出尺寸、时域成本和 UI 清晰度差异很大。当前只配置 High 自动选 TAAU50，需检查真实尺寸与实际处理的 Pass。

[DFM 的 VRS 管理器](file:///F:/dfm-workspace/knowledge/rendering/vrs.md#L85) 可能已更新缓存状态，但写入被更高优先级的设置拒绝。S1 首批抓帧也要核对以下三个开关最终是否生效。

- **VRS**　[项目 BasePass 设置为 0](file:///D:/GR_DevTest/S1Game/Config/DefaultEngine.ini#L343)。[管理器](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/VariableRateShading/VariableRateShadingImageManager.cpp#L387) 还需硬件能力、Enable 和 InGame.Enable。[移动 Forward](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2454) 有条件挂着色率图，[移动 Deferred 初始化](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L2863) 将它置空。逐绘制着色率另查，不能单凭日志里 r.VRS.Enable 1 判定省了片元。
- **半透明降分辨率**　[动态降采样判断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/TranslucentRendering.cpp#L2413) 属于 FDeferredShadingSceneRenderer。[移动标准透明](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileTranslucentRendering.cpp#L7) 用 ViewRect 直接绘制，移动 Deferred 也走 FMobileSceneRenderer。核对实际目标尺寸和合成事件，切勿把桌面路径套给手机。
- **全局动态分辨率**　[Android Vulkan 构建](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/VulkanRHI.Build.cs#L56) 编入 Swappy 分支。[RHI 支持判断](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/Android/VulkanAndroidPlatform.cpp#L608) 要求初始化时开启 Swappy 且 Android 支持标记为真。[项目](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1684)和[默认标记](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/ApplicationCore/Private/Android/AndroidApplication.cpp#L27)不满足这两个条件。当前先测固定方案。确认 GPU 像素受限后，再在支持独立缩放的路径试有限档和恢复延时。遇到 CPU、流送或呈现等待，保留清晰度。

## 9　按战斗画面需要决定光照升级

[DFM 的正常内存配置](DFM-GI-Light-Tiers.md#L22) 从高清档起请求 PRT、提高级联与局部灯预算，超低内存另有限制。S1 已有[分档阴影和 MMH](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L123)、[LuxGI](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L489)。先保 Low 天空近似与无动态主光阴影路线，检查暗部敌人和角色接地。Mid 查室内、门口和室外间接光，High 分开测 MMH、人物投影、局部灯、描边和反射。用同一机位对照角色与掩体亮度、远处轮廓、运动闪烁、GPU 时间和页池峰值。发现光照或阴影已占据主要帧时，相关减负直接并入第 3 项。

暂缓整套 PRT 替换、全图可见性重分区和帧预测。尤其[帧预测](file:///F:/dfm-workspace/reports/FramePrediction-20261226.md)需要核对实际源帧、重投影与输入延迟，只有基础帧稳定、还能承受额外开销时再测快速转向、遮挡揭露、准星和透明拖影。

## 第一轮验收建议

下表给实验目标，未作为项目新增硬指标。845 沿用 30 FPS 目标，60 FPS 取本次对局设置。其余组合按实际开放上限。分别报告冷启动、第一局和第二局，静态机位做同频同温 A/B/A，长局保留真实热降频。[单独一轮计时校验](file:///D:/GR_DevTest/.planning/2026-12-25-bullettest-vfx-gpu-time/findings.md#L30) 中，开关特效的 UE 平滑 GPUTime 差 0.284 ms，而 SDP 提交执行区间并集差 1.779 ms。两种指标无法按固定比例换算。复用[已有 Gauntlet 多回合流程](file:///D:/GR_DevTest/.planning/2026-11-25-mobile-gauntlet-v2/progress.md#L18)。

| 场景 | 主指标 | 回归检查 |
|---|---|---|
| 冷装进大厅、首次交战、第二局 | 启动时间、峰值 PSS、首次 PSO 等待、未完成与跳绘数量 | 三档实际路径分别符合预期，关键对象首次显示完整，无系统杀进程 |
| 845 连续跑图和独立传送压力 | 33.3 ms 超时比例，流送与落地时长、最差窗口、内存回收 | 保持默认材质和加载距离，缺块、坠落和脚本强停单列 |
| 60 FPS 长局与缩圈 | 16.67 ms 预算、25 ms 档占比、最差 30 秒、输入延迟、温度与功耗 | 不以平均 FPS 或 stat unit GPU Time 代替 GPU 执行区间 |
| Low 角色近景、草地、洞口、瞄准 | 同视口 GPU P95、显示清晰度、颜色和透明过绘 | 准星、文字、敌我提示、阴影轮廓与玩法遮挡均需通过 |

## 复核方法与适用范围

- [引擎版本](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version) 为 UE 5.5.4，Build.version CL 1374017。P4 独立核对实际文件修订、shelf 和待提交实验。DFM 参考本机 Android 1.201.37119.49 快照、外部表和版本未知的历史 Vulkan 抓帧，25 张知识卡指纹均 unchanged。没有新增 DFM 事实。S1 的正式游戏历史 Trace、跑图截图、旧 TDM 和 BulletTest 分别使用，未做跨项目 GPU 时间换算。本次未重新 Cook 或操作手机。
- 跑图按 [原始数字串](file:///D:/GR_DevTest/S1Game/Saved/Screenshots/neoring_grid_200_20261224/osd_raw.csv) 和每个文件的最后一次截图成功记录关联，200 张文件大小全部一致。对 2248×1080 原图 Frame 行，取横坐标 1740–1919、纵坐标 280–310 的红绿通道差，用 #148 的 ms 字形作归一化相关匹配。以模板左边界 1828 或 1842、得分大于 0.80 识别三位或四位整数。按 14 像素数字间距、6 像素小数点宽度，使用 #72、75、100、138、148、176 的数字模板重读，另人工检查 #78、92。最低数字匹配分 0.870。80 条的前四位都与原始数字串完全吻合。其他行未全部重读，留空不代表零，CSV 不能据此直接计算新帧时间分位数。
- [旧提取逻辑](file:///C:/Users/djangozhang/.codex/skills/workbuddy/ZXBMobileDebug/scripts/neoring_osd_extract.py#L143) 限制四位数字，[解析时](file:///C:/Users/djangozhang/.codex/skills/workbuddy/ZXBMobileDebug/scripts/neoring_osd_extract.py#L514) 跳过小数点后按两位小数重排。建议按实际小数点与单位定位，分别覆盖两、三、四位整数，超范围进入复查队列。对 Game、Draw、RHI 同样回归，避免再把异常样本判为达标。共享技能保持原样。
- WP 告警用 #138 红字模板，在左上区域做归一化相关匹配，阈值 0.85，命中组最低 0.925，未命中组最高 0.547。[告警可保持约两秒](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingPolicy.cpp#L954)，[Frame 读数经过平滑](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/UnrealClient.cpp#L363)，[显示保留两位小数](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/UnrealClient.cpp#L605)。截图代表采样时的状态，无法推断一帧阻塞了几秒、卡顿发生率或具体根因。日志 Pawn 坐标早于截图，角色仍可能在移动。
