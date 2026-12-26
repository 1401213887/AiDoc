# 三角洲手游性能分档机制：PerfGear 三维矩阵（QCC 设备等级 × 画质 × 帧率）与 GameplayQuality

**对象**：com.tencent.tmgp.dfm v1.201.37119.49（UE 4.24 Shipping，Android_ASTCClient）。**证据**：dfm-re-kit 离线解出的 143 份明文 ini、25 张 PerfGear DataTable（自写递归 tagged-property 解析，25/25 字节级吃完）、反射 SDK、5,856 份 Lua。**结论**：分档不靠 UE DeviceProfile（只剩 `r.MobileContentScaleFactor` 等几行），核心是自研插件 PerfGear 的三维矩阵——QCC `level6` 给出设备等级 0–5（5=一档）× 画质 6 列（VeryLow..VeryHigh+Super）× 帧率（局内 25/30/40/50/60 + 90/120），再叠加设备档层、GPU(38)/机型(255) 补丁、内存三档、黑名单(137)、假画质(Fake/Impatient) 和 13 种游戏阶段覆盖；另有一套 0=最好、5=最差的 `GameplayQuality` 专管 CPU/玩法开销。**移动端没有任何 Deferred 分档配置**：`r.PackDeferredShader=0`，PerfGear 全部表里无 `r.MobileShadingPath`。

## 一、结论：分档是 PerfGear 三维矩阵，不是 DeviceProfile

一句话：设备等级决定「能选什么、默认是什么」，画质档决定「绝大多数 CVar 取哪一列」，帧率档决定 `t.maxFPS`，三者组合后再被几层补丁和游戏阶段覆盖，最后由 `UPerfGearPipeline::Apply()` 逐条 SetCVar。

**图1 全景**（图示要点）

- 输入：设备信息（GPU 字符串/机型/SoC、物理内存 GB、OS/驱动）；用户设置（画质 SetQualityLevel、帧率 SetFPSLevel）
- QCC 规则表：`GetDeviceLevelByQcc("level6")`，失败再试 `"level6_regex"` → int 0..5（5=一档）
- UPerfGearPipeline：`SetDeviceLevel(APMDeviceLevel)` + `SetQualityAndFPSLevel(Q,F)` + `SetCurMode`（13 种阶段）；PlatformConfig 第 L 行给默认画质/帧率与画质×帧率 ENABLE/DISABLE/UNSUPPORT 组合；`Apply()` 逐条 SetCVar
- 叠加层（顺序为推断）：① DFM+AndroidDFMPerfGearSettings 主表（64+155 行，画质列→CVar）→ ② AndroidGPMLevelFeature（设备等级×画质：分辨率、sg.GameplayQuality）→ ③ GPUDeviceFeature(38)/AndroidDeviceFeature(255) 补丁（-1=不覆盖）→ ④ AndroidMemoryFeature（正常/低/超低）→ ⑤ PerfGearAndroidBlackList（137 行兼容规避）→ ⑥ PerfGearExternalAndroid 假画质 → ⑦ SwitchMap 阶段覆盖
- 输出：CVar 批量生效（r.*/fx.*/au.*/weapon.*/sg.*）；`sg.GameplayQuality=N` 选中 AndroidScalability.ini 的 `[GameplayQuality@N]`、`@Mode`、`@Mode@N`，以及 `[PlatformMemoryLevel@GB]`、`[ModularMode@N]`、`[MaxFPS@N]`
- UE DeviceProfile（启动期，虚线）：GPU 正则 → Android_Low/Mid/High，只设 MobileContentScaleFactor、线程亲和、个别驱动规避

| 维度 | 取值 | 来源 | 证据 |
|---|---|---|---|
| 设备等级 DeviceLevel | 0–5（5=一档，0=未知/最低） | QCC `level6` 规则（随包，支持远端更新） | `PerfGear.hpp:1301`、`LiteDownloadManager.lua:1508` |
| 画质档 Quality | VeryLow/Low/Medium/High/VeryHigh（+Super 第 6 列） | 玩家设置；默认值按设备等级 | `PerfGear.hpp:72`、`DisplaySettingLogic.lua:20` |
| 帧率档 FPS | 局内 25/30/40/50/60；扩展 90/120（144/165/185 Android 关闭） | 玩家设置；受画质限制 | `DefaultGame.ini:1305`、`DisplaySettingLogic.lua:28` |
| 游戏阶段 Mode | Default/SOL/PVE/BigWorld/Lobby/SafeHouse/InGame/OutGame/LobbyDisplay/InMPGame/Settlement/InRaidGame/InBlastingGame | 流程切换时 SetCurMode | `DefaultGame.ini:518` |
| 玩法档 GameplayQuality | 0–5（0=最好） | 由 ② 层按画质列派生 | `AndroidScalability.ini:173`、`AndroidScalability.ini:559` |

UE 原生 DeviceProfile 只剩一层薄壳：规则段 `DefaultDeviceProfiles.ini:295` 先清空引擎默认规则再按 GPU 正则重排，兜底 `^OpenGL ES 3.` → Android_Mid（`DefaultDeviceProfiles.ini:410`）；三档本体只设 `r.MobileContentScaleFactor`（High=1.5，Mid/Low=1，`DefaultDeviceProfiles.ini:529`、`DefaultDeviceProfiles.ini:543`），基类 `Android` 只放线程亲和与 `r.VT.FeedbackStagingType`（`DefaultDeviceProfiles.ini:427`）。画质相关 CVar 随后被 PerfGear 整体覆盖，可视为历史遗留。

## 二、设备等级从哪来：QCC level6 → SetDeviceLevel(APMDeviceLevel)

一句话：设备等级由腾讯 GPM SDK 的 QCC 规则给出，PerfGear 只消费这个整数；包里没有任何「机型 → 档位」的 DataTable。

1. Lua 统一入口 `LiteDownloadManager:GetDeviceAPMLevel()`（`LiteDownloadManager.lua:1508`）：iOS/Android 调 `UDFMGameGPM.GetDeviceLevelByQcc("level6")`；Android 返回 0 时再试 `"level6_regex"`（`LiteDownloadManager.lua:1519`）；其他平台固定 4。
2. C++ 侧签名 `static int32 GetDeviceLevelByQcc(FString ConfigName)`（`DFMGameSDK.hpp:2877`）。
3. 等级交给 `UPerfGearPipeline::SetDeviceLevel(int32 APMDeviceLevel)`（`PerfGear.hpp:1301`），参数名直接写明来源是 APM/GPM；Lua 设置面板也有 `DisplaySettingLogic.SetDeviceLevel`（`DisplaySettingLogic.lua:89`）。
4. 等级命名见 `AndroidGPMLevelFeature` 行名：一档=5、二档=4、三挡=3、四档=2、五档=1、未知=0。

QCC 规则表本身随包携带（APK `assets/QCC_500638030`，obb `DeltaForce/Content/TApmDir/QCC_CN_Android`，按精确 GPU → SoC → 机型 → series 数值兜底匹配，`defLevel=4`），并可通过 `APM_QCC_URL` 远端更新——这部分证据来自同目录旧报告《三角洲手游-双渲染管线单包支持…QCC分档》E7/E8，本次离线套件的三个 pak 里不含该文件。

> 两处口径待确认：QCC 表 `defLevel=4`（匹配不上按 L4），而 Lua 把返回 0 当作「没匹配上」并重试 regex，PerfGear 表又把 0 叫「未知」。最可能的解释是 QCC 的 L0 是真实最低档（旧报告：Mali-G71 → L0），`defLevel` 只在 level6 对象整体缺失时生效；需要 C++ 侧 `GetDeviceLevelByQcc` 反编译确认。

## 三、设备等级 × 画质 × 帧率：PerfGearPlatformConfig 组合表

一句话：`DefaultGame.ini [/Script/PerfGear.PerfGearPlatformConfig]`（`DefaultGame.ini:1305`）每平台 6 行，按设备等级给出默认画质/帧率，并用 ENABLE/DISABLE/UNSUPPORT 限定「某档画质下能开哪些帧率」，画质越高可选帧率越少。

**图2 Android 6 行组合矩阵**（图示要点）

- 数值见下表（图中所有数字均在表内列出）。

| 设备等级 | 默认 画质 / 帧率 | 各画质下可选帧率（ENABLE） |
|---|---|---|
| L5 一档 | High / High（50fps） | VeryLow:25,30,40,50,60,90,120；Low:25,30,40,50,60,90,120；Medium:25,30,40,50,60,90,120；High:25,30,40,50,60,90,120；VeryHigh:25,30,40,50,60,90 |
| L4 二档 | High / High（50fps） | VeryLow:25,30,40,50,60,90,120；Low:25,30,40,50,60,90,120；Medium:25,30,40,50,60,90；High:25,30,40,50,60；VeryHigh:25,30,40,50 |
| L3 三档 | Medium / Medium（40fps） | VeryLow:25,30,40,50,60；Low:25,30,40,50,60；Medium:25,30,40,50；High:25,30,40；VeryHigh:25,30 |
| L2 四档 | Low / Low（30fps） | VeryLow:25,30,40,50,60；Low:25,30,40；Medium:25,30；High:25；VeryHigh:— |
| L1 五档 | VeryLow / Low（30fps） | VeryLow:25,30,40；Low:25,30；Medium:25,30；High:—；VeryHigh:— |
| L0 未知/最低 | VeryLow / VeryLow（25fps） | VeryLow:25,30；Low:25；Medium:—；High:—；VeryHigh:— |

结构体是 `FQualityFpsSetting`（`PerfGear.hpp:919`）：5 个 `FFpsConfig`（每个 10 个状态：VeryLow..VeryHigh + Status90/120/144/165/185）加 `DefaultQualityLevel/DefaultFPSLevel/InnerTestQualityLevel/InnerTestFPSLevel`。运行时查询接口 `GetMaxQualityLevelByPlatformAndDeviceLevel(platform, DeviceLevel)`（`DFMDeviceLevel.hpp:34`）、`GetMaxQualityLevelByFPS / GetMaxFPSLevelByQulaity`，Lua 设置面板据此置灰选项。

帧率档到实际帧数的映射来自主表 `t.maxFPS` 行的 SwitchMap：InGame / InMPGame / InRaidGame = 25/30/40/50/60/60，InBlastingGame = 30/40/50/60/60/60，Lobby / SafeHouse 固定 30。代入例子：L3 三档机若选 VeryHigh 画质，按表只能开 VeryLow/Low 帧率，即局内 25 或 30 帧。

为什么这样设计：把「画质」和「帧率」拆成两个玩家可调的轴，用组合表兜底，换来的是玩家自由度 + 不会出现「中端机 VeryHigh+60 帧」这种必卡的组合；代价是 6×5×10 的组合需要逐档实测维护。当机型分级本身不准（QCC 归错档）时，这张表会同时锁错默认值和上限，因此才需要第七章的机型/GPU 补丁。

## 四、画质档如何变成 CVar：PerfGearSettings 主表与设备档层

一句话：主表按画质列给值，`AndroidGPMLevelFeature` 再按「设备等级 × 画质列」二维覆盖分辨率、玩法档等。主表行结构 `FPerfGearStructure`（`PerfGear.hpp:743`）：ParamGroup / ConsoleName / Level1..6 / MinLevel / SwitchMap / MapSwitchMap / bLobbyClampExempt。

### 4.1 主表：DFMPerfGearSettings（64 行，通用）+ AndroidDFMPerfGearSettings（155 行）

| CVar（Android 主表） | VeryLow / Low / Medium / High / VeryHigh / Super | MinLevel | 说明 |
|---|---|---|---|
| `r.MaterialQualityLevel` | 1/2/3/4/5/5 | VeryLow | 材质质量, 0极低, 1低, 2中, 3高, 4极高 |
| `r.Shadow.MaxCSMResolution` | 512/512/1024/1024/1024/2048 | VeryLow |  |
| `r.Shadow.MaxNumDynamicShadowCascades` | 0/0/2/2/2/2 | VeryLow |  |
| `r.Shadow.CSM.MaxCascades` | 1/2/2/2/2/2 | VeryHigh |  |
| `Character.TPPCastShadow` | 0/0/1/1/1/1 | VeryLow | 角色是否投射3p阴影 |
| `r.MobileMSAA` | 1/1/1/1/2/4 | VeryLow | MSAA的采样数，当值为1时采用TAA算法，但是此次TAA的质量为0，既不开启T |
| `r.Mobile.MaxNumDynamicLocalLights` | 4/4/8/8/12/12 | VeryLow |  |
| `r.Mobile.MaxNumDynamicLocalFlashLights` | 0/0/1/2/4/4 | VeryLow |  |
| `r.Mobile.OnePassLiteHDR` | 1/1/1/0/0/0 | VeryLow | 某些画质下是否启用LiteHDR |
| `r.Mobile.UsePreExposure` | 1/1/1/0/0/0 | VeryLow |  |
| `r.BloomQuality` | 0/0/0/2/3/3 | High | 泛光特效质量 |
| `r.DepthOfFieldQuality` | 0/0/0/1/1/1 | High |  |
| `r.Mobile.PixelProjectedReflectionQuality` | 0/0/0/0/1/1 | VeryHigh |  |
| `r.SSAALevel` | 0/0/2/2/2/2 | VeryLow | SceneCapture SSAA等级 |
| `r.Tonemapper.Quality` | 0/0/2/2/2/2 | VeryLow |  |
| `r.MaxAnisotropy` | 1/1/1/2/4/4 | VeryLow | 贴图资产各向异性级别 |
| `fx.EffectQualityLevel` | 1/1/2/2/3/3 | VeryLow |  |
| `FX.MaxCPUParticlesPerEmitter` | 150/150/250/450/850/900 | VeryLow |  |
| `openworld.foliage.Grass.UniformDensityFactor` | 0.8/0.85/0.9/1/1/1 | VeryLow |  |
| `r.CDLOD.LOD1DistanceAddition` | 3200/3200/3200/6400/10800/10800 | VeryLow | 地形CDLOD LOD1 额外增加的距离 |
| `ModularWeapon.Weapon1PUse3PMesh` | 1/1/1/0/0/0 | VeryLow |  |
| `skill.GPClientLodBiasVersion1` | 3/3/3/2/1/0 | VeryLow |  |

读法：`r.Mobile.OnePassLiteHDR` 低三档=1、高三档=0，说明低配走一条简化 HDR 路径；`r.MobileMSAA` 只有 VeryHigh/Super 开 2x/4x；`r.MaterialQualityLevel` 1–5 对应 `AndroidEngine.ini` 里 6 档 `ForwardShadingQuality_*` 材质降级（`AndroidEngine.ini:428`，Impatient/Ultra_Low 档强制全粗糙、非金属、PCF_1x1）。

### 4.2 SwitchMap：按游戏阶段覆盖

`FModeSwitchItem`（`PerfGear.hpp:723`）有两种类型（`PerfGear.hpp:198`）：`ESwitchOverride` 在该阶段直接换一组 6 列值；`ESwitchOffCustom` 对应设置菜单的开关，关闭时用 `DefaultOffSwitchValue`。实例：`r.BloomQuality` 在 InGame 默认 OFF→0、在 LobbyDisplay/OutGame/Settlement 强制全 0；`r.MobileMSAA` 在 InGame 默认 ON，关掉退回 1；`t.maxFPS` 的帧数映射也是 SwitchMap 给的。

### 4.3 设备档层：AndroidGPMLevelFeature（6 行 × 6 画质列）

行结构 `FPerfGearDeviceLevelFeature`（`PerfGear.hpp:877`）→ `FDeviceLevelFeatureStruct`（`PerfGear.hpp:861`）：BackBufferResolution、MinLobbyQualityLevel、SceneColorResolutionItem、FeatureItems[]。

| 设备等级（行名） | BackBuffer | 大厅最低画质 | `r.resolutionbypixel` | `sg.GameplayQuality` | `fx.maxShow` | `m.streamingLevelIndex` | `UMG.SetUILodLevel` | `gc.ObjectNumIncBetweenGC` | `r.Mobile.MaxNumDynamicLocalLights` | `r.Mobile.AggressiveLODDistanceScale` |
|---|---|---|---|---|---|---|---|---|---|---|
| L5 一档 | 1080 | 3 | 720/720/720/900/1080/1080 | 3/3/2/1/0/0 | 70 | 3/3/2/1/0/0 | 3 | 25000 | — | — |
| L4 二档 | 1080 | 3 | 720/720/720/720/1080/1080 | 3/3/2/1/0/0 | 60 | 3/3/2/1/0/0 | 3 | 18000 | — | — |
| L3 三挡 | 900 | 2 | 720/720/720/720/900/900 | 4/3/2/1/0/0 | 50 | 3/3/2/1/0/0 | 2 | 15000 | — | — |
| L2 四档 | 720 | 1 | 720 | 4/3/2/1/0/0 | 50 | 3/3/2/1/0/0 | 1 | 12000 | — | — |
| L1 五档 | 600 | 0 | 600 | 4/3/2/1/0/0 | 50 | 3/3/2/1/0/0 | 0 | 10000 | — | — |
| L0 未知 | 480 | 0 | 480 | 5/4/3/2/1/0 | 30 | 5/3/3/3/3/3 | 0 | 10000 | 1/4/4/4/4/4 | 10/1/1/1/1/1 |

多值列按 VeryLow/Low/Medium/High/VeryHigh/Super 排列，单值表示 6 列相同，「—」表示该档未配置。代入例子：二档机选 High 画质，场景渲染分辨率 720（VeryHigh 才到 1080）、BackBuffer 1080；未知档锁 480，并额外关 SkyAtmosphere、关 VT、限 1 个动态局部光。

为什么分辨率放在设备档层而不是主表：同一画质名在一档机和五档机上的像素预算完全不同，放进二维表就能让「高清」在不同机器上落到不同分辨率，而不必为每台机器复制一整套画质列。

## 五、GameplayQuality：AndroidScalability.ini 里的 CPU / 玩法第二套档位

一句话：`sg.GameplayQuality`（由第四章设备档层按画质列派生）选中 `AndroidScalability.ini` 的 `[GameplayQuality@0..5]`（`AndroidScalability.ini:173`–`AndroidScalability.ini:559`），**0 最好、5 最差**，几乎不碰渲染，管特效数量、音频、武器开火表现、动画与 significance。

| CVar | @0 | @1 | @2 | @3 | @4 | @5 |
|---|---|---|---|---|---|---|
| `fx.maxImpact` | 8 | 4 | 4 | 2 | 2 | 2 |
| `a.Ragdoll.MaxNum` | 6 | 3 | 3 | 1 | 1 | 0 |
| `au.SetWwiseQuality` | 2 | 2 | 1 | 0 | 0 | 0 |
| `au.Set3PGunFireLimit` | 6 | 4 | 4 | 2 | 2 | 2 |
| `au.GPAudio3PReverb` | 1 | 1 | 0 | 0 | 0 | 0 |
| `r.AnimLODForQuality` | 3 | 2 | 2 | 1 | 0 | 0 |
| `g.ImpactEffects.CullDistanceFor3P` | 150 | 150 | 100 | 100 | 40 | 20 |
| `weapon.EnableShellDropFor3P` | true | true | true | true | false | false |
| `weapon.EnableFireDynamicLighting` | 1 | 1 | 1 | 1 | 0 | 0 |
| `r.EffectScheduler.DynamicFXGPUScoreBudget` | 160000 | 133333 | 106666 | 80000 | 66666 | 66666 |
| `r.EffectScheduler.ScreenEffectGPUScoreBudget` | 120000 | 100000 | 80000 | 60000 | 50000 | 50000 |
| `a.SharkMinTickDeltaTime` | 0 | 0 | 0 | 0 | 0.03 | 0.03 |
| `g.LowDeviceTickRate` | — | — | — | — | — | 0.5 |

叠加规则：同一文件再按模式和地图覆盖——`[GameplayQuality@Raid]`（`AndroidScalability.ini:650`）、`[GameplayQuality@Breakthrough@3]`（`AndroidScalability.ini:1054`）、`@Mogadishu`/`@Skyline`/`@MusicFest` 等地图节，以及 `[GameplayQuality@ExtremePoor]`（`AndroidScalability.ini:1417`）。

| 其他自定义分组 | 选择依据 | 作用 | 证据 |
|---|---|---|---|
| `[PlatformMemoryLevel@3/4/6/8/10]` | 物理内存 GB | mmap、GC 阈值、Lua 低内存、Vulkan PipelineLRU（3–4GB 30MB，6–8GB 50MB） | `AndroidScalability.ini:1686`–`AndroidScalability.ini:1808` |
| `[ModularMode@0..4]` | 内存表的 `sg.ModularMode` | 角色/武器合批贴图尺寸（@0 1024，@4 极低内存 512） | `AndroidScalability.ini:1524`、`AndroidScalability.ini:1653` |
| `[MaxFPS@30/90/120/144/165]` | 当前帧率档 | 动画 LOD、物理 tick、大任务时间片 | `AndroidScalability.ini:1860` |
| `[ShadowQuality@N]` 等标准组 | UE Scalability | Android 上几乎全为 0（被 PerfGear 接管） | `AndroidScalability.ini:111` |

为什么拆出第二套档位：GPU 和 CPU 的瓶颈不同步——同一台机器可能 GPU 撑得住高画质，但 30 人混战时 CPU 扛不住开火特效和音频。把玩法开销单独分档，能在不降画质的前提下按模式（烽火地带 Raid / 全面战场 Breakthrough）单独压 CPU；代价是档位语义反向（0 最好），文档和工具必须写清楚。

## 六、Deferred 管线：移动端配置里只有 PackDeferredShader=0

一句话：这个版本的移动端没有任何「按档位切 Deferred」的配置，Deferred shader 根本不进包；PerfGear 的 Android/iOS/通用表里都没有 `r.MobileShadingPath`。

| 位置 | 内容 | 结论 | 证据 |
|---|---|---|---|
| DefaultEngine.ini [RendererSettings] | `r.PackDeferredShader=0` / `r.PackForwardShader=1` | cook 时只打 Forward shader，Android 无平台覆盖 | `DefaultEngine.ini:514`、`DefaultEngine.ini:515` |
| DefaultEngine.ini 同节 | `r.ForwardShading=False`、`r.GBufferFormat=1` | 桌面渲染器设置，与移动端无关 | `DefaultEngine.ini:471` |
| AndroidEngine.ini | `ForwardShadingQuality_GLSL_ES3_1/SF_VULKAN_ES31_ANDROID` 6 档 | Forward 材质质量降级，无 Deferred 对应项 | `AndroidEngine.ini:428` |
| HD/ConsoleHD/Windows PerfGearSettings | `r.UseClusteredDeferredShading`、`r.GbufferOffsetDepthAndOffsetHZB`、GBuffer DepthOffset AO | 只在 PC/主机表，Android/iOS 表 0 条 | DataTable 行（见 §十二） |
| 全部 Lua | 搜不到 MobileShadingPath / Deferred 调用 | 脚本层无切换入口 | — |

> 这修正了同目录旧报告《双渲染管线单包支持…QCC分档》§四的推断：旧报告当时拿不到 DataTable，推测「PerfGear 按 DeviceLevel 下发的 CVar 里含 r.MobileShadingPath」。本次把 `AndroidDFMPerfGearSettings` 等 25 张表全部解出，确认其中没有这一项。引擎二进制里的 `r.MobileShadingPath` 与 BasePass 双 permutation 能力仍然存在，只是 1.201.37119.49 这一版的移动端没有启用。

边界：离线套件只含 pakchunk1/2/71，热更 pak 不在其中。不过 Deferred shader 必须在 cook 时进 ShaderArchive，热更改 ini 补不回来，所以这一版线上走 Deferred 的可能性很低。

## 七、补丁层：GPU / 机型 / 内存 / 黑名单

一句话：这四张表都是「按条件打补丁」，`FPerfGearFeatureData` 里 -1 表示不覆盖；它们修正的是 QCC 分档粒度不够细的地方，不定义档位本身。

`FPerfGearFeatureData`（`PerfGear.hpp:525`）字段：Default/Max QualityLevel、每档画质的 FPS 上限（取值是 `EPerfGearQualityLevel`，6=Custom90、7=Custom120、8=Custom144、10=Custom165、11=Custom185）、MSAACount、BackBuffer 与每档分辨率、每档 FSR、VRSDrawcall/VRSMask/VRRM、LowMemoryDeviceType、DeviceConsoleList（任意 CVar）。

| GPUDeviceFeature 行 | GPUName | 覆盖内容 |
|---|---|---|
| 8Gen6Pro | `adreno(tm)850` | SuperQualityFPS=4；QualityHighResolution=1080；VRSDrawcall=1 |
| 8Gen6 | `adreno(tm)845` | SuperQualityFPS=4；QualityHighResolution=1080；VRSDrawcall=1 |
| 8Gen5 | `adreno(tm)840` | SuperQualityFPS=4；QualityHighResolution=1080；VRSDrawcall=1 |
| 8Gen4 | `adreno(tm)830` | SuperQualityFPS=4；QualityHighResolution=1080；VRSDrawcall=1 |
| 8Gen3 | `adreno(tm)750` | SuperQualityFPS=4；QualityHighResolution=1080；VRSDrawcall=1 |
| 8Gen2 | `adreno(tm)740` | SuperQualityFPS=4；QualityHighResolution=1080；VRSDrawcall=1 |
| D9600 | `mali-g2-ultra-nxmc12` | SuperQualityFPS=4；VRSDrawcall=1 |
| D9500 | `mali-g1-ultramc12` | SuperQualityFPS=4；VRSDrawcall=1 |
| D9500m | `mali-g1-ultramc11` | SuperQualityFPS=4；VRSDrawcall=1 |
| D9400 | `mali-g925-immortalismc12` | SuperQualityFPS=4；VRSDrawcall=1 |
| D9300 | `mali-g720-immortalismc12` | SuperQualityFPS=4；VRSDrawcall=1 |
| D9200 | `mali-g715-immortalismc11` | SuperQualityFPS=4；VRSDrawcall=1 |
| Kirin9020 | `maleoon920` | VRSDrawcall=1 |
| Kirin9000s | `maleoon910` | VRSDrawcall=1 |
| 8Gen1 | `adreno(tm)730` | VRSDrawcall=1 |
| 7Gen4 | `adreno(tm)722` | QualityMediumFPS=4；VRSDrawcall=1 |
| 7pGen2 | `adreno(tm)725` | VRSDrawcall=1 |
| SD845 | `adreno(tm)630` | BackBufferResoution=720 |
| adreno512 | `adreno(tm)512` | QualityHighResolution=640；BackBufferResoution=640；QualityVeryLowResolution=640 |
| adreno613 | `adreno(tm)613` | QualityHighResolution=640；BackBufferResoution=640；QualityVeryLowResolution=640；+6 条 CVar |
| adreno615 | `adreno(tm)615` | QualityHighResolution=640；BackBufferResoution=640；QualityVeryLowResolution=640；+6 条 CVar |
| adreno619 | `adreno(tm)619` | +1 条 CVar |
| mali-g57 | `mali-g57` | QualityHighResolution=640；BackBufferResoution=640；QualityVeryLowResolution=640；+6 条 CVar |
| 8300 | `powervrroguege8300` | QualityHighResolution=480；BackBufferResoution=500；QualityVeryLowResolution=480；+4 条 CVar |
| 8320 | `powervrroguege8320` | QualityHighResolution=400；BackBufferResoution=480；QualityVeryLowResolution=400；+20 条 CVar |
| 8322 | `powervrroguege8322` | QualityHighResolution=400；BackBufferResoution=480；QualityVeryLowResolution=400；+20 条 CVar |
| 9446 | `powervrroguegm9446` | QualityHighResolution=480；BackBufferResoution=540；QualityVeryLowResolution=480 |
| adreno510 | `adreno(tm)510` | QualityHighResolution=540；BackBufferResoution=540；QualityVeryLowResolution=540 |
| adreno509 | `adreno(tm)509` | QualityHighResolution=540；BackBufferResoution=540；QualityVeryLowResolution=540 |
| adreno508 | `adreno(tm)508` | QualityHighResolution=540；BackBufferResoution=540；QualityVeryLowResolution=540 |
| mali-g71 | `mali-g71` | QualityHighResolution=500；BackBufferResoution=500；QualityVeryLowResolution=500；+4 条 CVar |
| mali-g51 | `mali-g51` | QualityHighResolution=540；BackBufferResoution=540；QualityVeryLowResolution=540 |
| 7sgen3 | `adreno(tm)810` | QualityMediumFPS=4 |
| adreno506 | `adreno(tm)506` | QualityHighResolution=480；BackBufferResoution=480；QualityVeryLowResolution=480；+5 条 CVar |
| adreno505 | `adreno(tm)505` | QualityHighResolution=480；BackBufferResoution=480；QualityVeryLowResolution=480；+5 条 CVar |
| mali-g72 | `mali-g72` | +1 条 CVar |
| mali-g72mp3 | `mali-g72mp3` | （空） |
| maliG57MC2 | `mali-g57mc2` | QualityHighResolution=600；BackBufferResoution=600；QualityVeryLowResolution=600 |

`AndroidDeviceFeature`（`PerfGear.hpp:657`，255 行；海外版 401 行）主要做两件事：172 行设了 `QualityVeryLowFPS`，即按机型解锁高刷帧率上限；37 行把各档分辨率压到 640 并关 VT（`r.Mobile.VirtualTextures=0`、`r.cdlod.usevt=0`）。`GPUDeviceFeature`（`PerfGear.hpp:639`）给 Adreno 740–850、天玑 9200 以上开 VRS，PowerVR GE83xx 压到 400–480p 并附带流式加载/GL 规避。

| AndroidMemoryFeature | 类型 | MaxQuality | Streaming.PoolSize | VT.PoolSizeScale | MeshGroupQuality | sg.ModularMode | 条目数 |
|---|---|---|---|---|---|---|---|
| 正常内存 | NORMAL | -1 | 220 | 1 | 4/3/2/1/0/0 | 1/1/0/0/0/0 | 20 |
| 低内存 | LOW | -1 | 120 | 0.8 | 4/3/2/2/2/2 | 1/1/0/0/0/0 | 26 |
| 超低内存 | VERYLOW | 1 | 45 | 0.2 | 6 | 4 | 50 |

超低内存直接把 MaxQuality 限到 1、Streaming 池 45MB、`sg.ModularMode=4`（`PerfGear.hpp:823`）。黑名单 `PerfGearAndroidBlackList`（`PerfGear.hpp:469`，137 行）按 GPU 名 + 机型 + RHI + OS 版本 + 驱动版本 + 内存比较，内容是驱动 bug 规避，最常见的是 `r.Mobile.SetCustomNumBuffersOH`(71 次)、`r.Vulkan.CpuWaitForFence`(23 次)、`Slate.ForceBackgroundBlurLowQualityOverride`(14 次，Adreno 540–650 驱动 <531)。

## 八、假画质：Fake / Impatient 外部档

一句话：高档机选「流畅/标准」时不会真的降到底，而是套一个保留阴影和材质的 Fake 档；最低档机选流畅时反而再往下压一档。开关是 `perfgear.enable_fake_param=1`（`AndroidEngine.ini:224`），映射在 `[/Script/PerfGear.DeviceFakeQualityConfig]`（`DefaultGame.ini:1641`），结构 `FFakeQualityLevelSetting`（`PerfGear.hpp:705`）/ `FPerfGearExternalStructure`（`PerfGear.hpp:673`）。

| 设备等级 | 选「流畅」(VeryLow) | 选「标准」(Low) |
|---|---|---|
| L5 一档 / L4 二档 | 外部档 6 FakeUltraLow | 外部档 7 FakeLow |
| L3 / L2 / L1 | 真流畅 | 真标准 |
| L0 | 外部档 8 ImpatientUltraLow | 外部档 9 ImpatientLow |

| 外部档 | 表内注释 | 覆盖内容 |
|---|---|---|
| 6 FakeUltraLow | 假流畅画质，一档、二挡手机切流畅，上面参数会覆盖真正的流畅 | r.MaterialQualityLevel=2；r.ShadowQuality=1；r.CpuEyeAdaptation=0；r.CDLOD.MaterialQuality=1；sg.GameplayQuality=3；r.gexp=1；r.vt.RenderVTDetailLayerInMainPass=0；r.VT.RVT.TileCountBias=-2；r.Shadow.CSM.MaxCascades=2；r.Shadow.ShadowSurroundCascadeIndex=-1；r.Shadow.ScrollingCSMC.EnableDistFade=1；r.Shadow.AllowFarShadowSurround=0；r.CDLOD.MinLod=0；r.CDLOD.DistanceAddition=4800；r.CDLOD.LOD1DistanceAddition=3200；r.Shadow.MaxCSMResolution=1024；r.Shadow.CSMDepthBias=10 |
| 7 FakeLow | 假标准画质，一档、二挡手机切标准，上面的参数会覆盖真标准 | r.VT.RVT.TileCountBias=-2；r.CDLOD.MinLod=0；r.CDLOD.DistanceAddition=4800；r.CDLOD.LOD1DistanceAddition=3200；r.Shadow.MaxCSMResolution=1024；r.Shadow.CSMDepthBias=10 |
| 8 ImpatientUltraLow | 六档流畅 | r.MaterialQualityLevel=0；r.Mobile.EyeAdaptation=0；r.ShadowQuality=0；r.EnableImpatientLight=1；fx.EffectQualityLevel=0；r.Mobile.ScreenEffectRenderNum=0；r.Mobile.IgnoreUpdatingPPWhenLiteHDREnabled=1；r.CDLOD.MinLOD=1；r.CDLOD.LOD2DistanceAddition=-11136；r.CDLOD.LOD3DistanceAddition=-22272 |
| 9 ImpatientLow | 六档标准, 实质上是原真流畅 | r.MaterialQualityLevel=1；r.Mobile.EyeAdaptation=0；r.CpuEyeAdaptation=1；r.Mobile.ForceDisableMaterialDepth=1；r.Shadow.CSM.MaxCascades=1；r.Shadow.ShadowSurroundCascadeIndex=0；r.Shadow.CSMNormalDepthBias=1；r.CDLOD.DistanceAddition=4800；r.Shadow.RadiusThreshold=0.05；r.Shadow.ScrollingCSMC.EnableDistFade=1；r.EnableImpatientLight=0；r.gexp=-1；openworld.foliage.Grass.UniformDensityFactor=0.8；r.Mobile.ScreenEffectRenderNum=0；r.Mobile.IgnoreUpdatingPPWhenLiteHDREnabled=0 |

为什么这样设计：旗舰机玩家选流畅通常是为了高帧率或省电，而不是想要难看的画面；保留材质质量 2、阴影、2 级 CSM，用户拿到帧率、画面不塌。反过来，L0 设备的真流畅仍然跑不动，于是 Impatient 档把材质降到 0、关阴影和自动曝光、地形 LOD 激进（注释原文「六档标准，实质上是原真流畅」）。代价是同名画质在不同档位语义不一致，QA 和数据分析必须按「设备等级 + 画质」组合看。

同类思路还有 `[/Script/DeviceLevelSettings]`（`DefaultGame.ini:1700`）：按设备等级 0–5 决定启动预编译哪个材质质量的 PSO（CVar_0..5 → `r.ForcePrecompilePSOWithMaterialQualityLevel` 0/1/2/3/4/4），低档机不编高档 shader；平板另有 `PerfGearAndroidPadSizeConfig`（`DefaultGame.ini:1656`）按大/中/小屏 × 设备等级给分辨率。

## 九、贯穿主线：一台骁龙 888 的分档全过程

一句话：把前面几章串成一条线，看一台具体机器从启动到进入烽火地带，每一步被哪张表改了什么。

**图3 骁龙 888（Adreno 660）**（图示要点）

- 步骤与数值见下方有序列表。

1. 启动期 UE DeviceProfile：`SRC_Hardware` 正则 `SM8350` 命中 `Android_Snapdragon_888`（`DefaultDeviceProfiles.ini:346`），只改 `t.ThreadAffinity_InGame`。
2. QCC：GPU 字符串 `Adreno (TM) 660` 命中 level6 规则 → L4（二档；QCC 表来自旧报告 E7）。
3. PerfGear：`SetDeviceLevel(4)` → PlatformConfig 第 5 行，默认画质 High、帧率 High，局内 `t.maxFPS=50`。
4. 玩家把画质改成「流畅」：`Device4FakeQualityConfig.FakeQualityUlturalLow=6` → 外部档 FakeUltraLow。
5. 假流畅实际参数：`r.MaterialQualityLevel=2`、`r.ShadowQuality=1`、`r.Shadow.CSM.MaxCascades=2`、`r.Shadow.MaxCSMResolution=1024`、`sg.GameplayQuality=3`。
6. 设备档层「二档」流畅列：`r.resolutionbypixel=720`、BackBuffer 1080、`fx.maxShow=60`；流畅画质下可选帧率 25–60 及 90/120。
7. 玩法档 `[GameplayQuality@3]`：`fx.maxImpact=2`、`a.Ragdoll.MaxNum=1`、EffectScheduler 动态特效预算 80000、`au.SetWwiseQuality=0`、关 3P 混响。
8. 进入烽火地带：`SetCurMode` → InRaidGame，主表 SwitchMap 生效，再叠 `[GameplayQuality@Raid]` 与 `[GameplayQuality@Raid@3]`。

## 十、对 GR 的启示

一句话：三角洲把「机型归档」「玩家可选画质」「CPU 玩法开销」拆成三个独立维度，并且全部数据化；GR 现在只有 DeviceProfile 一维。

| 方面 | 三角洲（本文） | GR 现状 | 可借鉴点 |
|---|---|---|---|
| 机型归档 | QCC 规则表（随包 + 远端更新），6 档 | DeviceProfile 三档（845=Low / 865=Mid / 888+=High），改档要发包 | 归档规则外置成数据，新机型上市免发版 |
| 玩家画质 | 画质 × 帧率两轴 + 组合表兜底，默认值按设备等级 | 无独立画质轴 | 用组合表限制非法组合，而不是只给一个固定档 |
| CPU/玩法 | GameplayQuality 0–5 + 模式/地图覆盖 | 无 | 大规模战斗模式单独压特效/音频/动画 |
| 管线 | 移动端纯 Forward，按 Forward 内部旋钮降配 | Low/Mid=Forward、High=Deferred | Forward 内部的 OnePassLiteHDR / MSAA / CSM / 分辨率分档可直接参考 |
| 低档兜底 | Impatient 外部档、PSO 按等级预编译 | — | 最低档单独一套更激进参数；按档裁剪 PSO 预编译 |

## 十一、未确认项与边界

| 事项 | 状态 | 原因 / 下一步 |
|---|---|---|
| ①–⑦ 层的精确叠加顺序 | 推断 | 依据表注释与字段语义；需反编译 `UPerfGearPipeline::Apply` 确认 |
| QCC `defLevel=4` 与 Lua「0=未匹配」口径 | 待确认 | 见 §二 callout；需反编译 `GetDeviceLevelByQcc` |
| QCC 表本体 | 本次未复核 | 离线三个 pak 不含 `TApmDir/QCC_CN_Android`，数据引自旧报告 E7 |
| `AndroidDefaultQualityAndFPS` / `IOSDefaultQualityAndFPS` | 空表（0 行） | 可能改由云控下发，或已废弃 |
| 热更 pak 是否覆盖上述表 | 未覆盖 | 离线只含 pakchunk1/2/71；用 `reproduce.py --pak-source adb:<serial>` 拉全量可复核 |
| `DeviceFrameDataAssetInstance` | 未解析 | 是 DataAsset 不是 DataTable，本文未用到 |

## 十二、证据索引与复现方法

| 编号 | 证据 | 位置 |
|---|---|---|
| E1 | PerfGear 反射结构/枚举 | `PerfGear.hpp:72`、`PerfGear.hpp:743`、`PerfGear.hpp:525`、`PerfGear.hpp:1301` |
| E2 | PlatformConfig / Mode / Fake / DeviceLevelSettings | `DefaultGame.ini:1305`、`DefaultGame.ini:518`、`DefaultGame.ini:1641`、`DefaultGame.ini:1700` |
| E3 | AndroidScalability 自定义分组 | `AndroidScalability.ini:173`、`AndroidScalability.ini:650`、`AndroidScalability.ini:1686`、`AndroidScalability.ini:1524`、`AndroidScalability.ini:1860` |
| E4 | DeviceProfile 薄壳 | `DefaultDeviceProfiles.ini:295`、`DefaultDeviceProfiles.ini:529`、`DefaultDeviceProfiles.ini:346` |
| E5 | Deferred 打包开关 | `DefaultEngine.ini:514`、`DefaultEngine.ini:515`、`AndroidEngine.ini:428` |
| E6 | Lua 设备等级与画质入口 | `LiteDownloadManager.lua:1508`、`LiteDownloadManager.lua:1519`、`DisplaySettingLogic.lua:20`、`DisplaySettingLogic.lua:24` |
| E7 | 25 张 PerfGear DataTable（资产路径 + RowName） | `DeltaForce/Content/DataTables/PerfGear*/**`，解析产物 `F:\dfm_perfgear_tools\json\*.json` |

DataTable 是 cook 资产，没有行号，引用口径为「资产路径 + RowName」。复现步骤：

```bash
cd F:/dfm-re-kit.tar/dfm-re-kit
.venv/Scripts/python -X utf8 scripts/pak/dfm_pak.py --libue4 binaries/1.201.37119.49/libUE4.mem.bin \
    extract --glob '**PerfGear**' -o F:/dfm_perfgear_out2 resources/paks/1.201.37119.49
cd F:/dfm_perfgear_tools
"F:/dfm-re-kit.tar/dfm-re-kit/.venv/Scripts/python" -X utf8 -I dt_dump.py F:/dfm_perfgear_out2 F:/dfm_perfgear_tools/json
```

`dt_dump.py` 复用套件的 `UAsset`（Ma2 版 FObjectImport=28B / FObjectExport=104B），补上了 StructProperty / ArrayProperty(含内嵌 struct tag) / MapProperty / EnumProperty 的递归解析；25 张表 `consumed == export serial size`，即全部字节吃完、没有残留。注意：dfm_pak 的 `--glob` 用 fnmatch，`*` 不跨目录，必须写 `**PerfGear**`。

相关文档：《三角洲手游-双渲染管线单包支持-Forward与Deferred-Permutation组织-QCC分档》（QCC 表与 r.MobileShadingPath 二进制证据）、《三角洲手游-PSO方案架构分析报告》（DeviceLevelSettings 与 PSO 预编译）。
