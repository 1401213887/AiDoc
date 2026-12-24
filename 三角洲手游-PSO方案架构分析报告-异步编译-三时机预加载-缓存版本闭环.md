# 三角洲行动手游 · PSO 方案架构分析报告

> 目标：`com.tencent.tmgp.dfm` v1.201.37119.49（versionCode 2362）· UE 4.24.2 Shipping · Android_ASTCClient · 2026-12-18
> 完整图文版（含 9 张架构/流程图）：`E:\AiDoc\三角洲手游-PSO方案架构分析报告-异步编译-三时机预加载-缓存版本闭环.html`

## 零、证据等级说明（必读）

- **【确证】**：直接从 APK/OBB 字节或 `libUE4.so` 解码字符串读到的字面事实（类名/方法名/CVar 名/枚举值/日志格式/文件名/QCC JSON 内容/偏移）。
- **【推断】**：由命名、日志字段、UE 机制惯例和结构一致性推得的行为/流程/关系，**未反汇编、未运行时验证**。
- **【待确认】**：配置值或运行时事实（CVar 默认值与 PerfGear 档位值、某档是否启用、实际异步占比、pak chunk 归属、真实分支条件）。
- **【外部资料】**：非本次架构分析，来自公开网络/官方文档（如 PC 端入口、UE4.27 文档对照）。

| 结论 / 说法 | 【确证】直接观测到的事实 | 【推断】由命名/日志推出 | 【待确认】 |
|-------------|---------------------------|--------------------------|-------------|
| 存在 DFMPSO PSO 插件 | `/Script/DFMPSO`、`FDFMPSOModule`、`DFMPSO.stub.init.cpp` 路径、`UDFMPSOCacheSystem` 等类/方法/枚举/日志字符串 | “自研插件”（无官方同名模块，且与 ShaderPipelineCache 分工） | 实际运行时启用的档位/开关 |
| 有 PSO 预编译/预加载体系 | `UGPFlow_PreCompilePSO`、`UDFMFlowPrecompilePSO`、`OnBeginLoadingPrecompilePSOMobile`、`pso.BackgroundWarm.Enable`、`[PrecompilePSO]` 日志、`PSO CompilationComplete on stage`、`IsVideoMPLoading Fallback...` | 三时机（启动/加载/后台）流程、超时按成功、回退 legacy loading 的实际走向 | 默认开关值、哪些 DeviceLevel 开启 |
| 有异步 PSO 且不是全异步 | `r.AsyncPipelineCompile`、`r.PreCompileAllowAsyncCompile`、`r.DFPSOTaskScheduler`、`r.AuxRHI.WorkerPool.*`、`FCompilePipelineStateTask`、`DoAsyncCompile`/`AuxCompileAllowed` 日志字段、`PSO_CreateInRT/RHI/Task/AuxiliaryRHI` | AuxRHI/Task 是异步通路、四桶对应四条真实路径、最近使用 DrawCommand 派回 RT 的语义、判断顺序 | `r.AsyncPipelineCompile` 实际值、真实异步/同步比例 |
| PSO 缓存与版本管理 | `CompiledPSO_`、`VulkanPSO.cache`、`PSODoneVersion`、`ShaderPipelineCache.CacheFile`、`GameFileMaskEnabled`、game-content PSO 条目日志 | 缓存随包分发、落盘与重热闭环的流程先后 | 实际文件是否生成、位于哪个 pak chunk |
| UE4.27 ShaderPipelineCache 回植 | 完整的 `r.ShaderPipelineCache.*` CVar 群、`FShaderPipelineCache`/`FPipelineFileCache`/`FVulkanPipelineStateCacheManager` 字符串、`r.ProgramBinaryCache.RestartAndroidAfterPrecompile` 与 4.27 Android 文档一致 | “整块回植/移植”的判断与移植范围 | 是否逐行一致、是否有 Tencent 二次改动清单 |
| 配置下发经 PerfGear | QCC JSON 内容（6 档、无 PSO 字段）；`Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`、`AndroidDFMPerfGearSettings` 字符串 | PSO 开关确实走 PerfGear DataTable 下发（而非代码硬编码/远程配置） | PerfGear 表内容与每档取值 |
| PC 端“重新预热着色器”/Saved/PSOCache | — | — | 【外部资料】来自公开玩家资料，非本次 APK 架构分析，不能当作手游证据 |

## 结论摘要

【确证】包里存在一整套与 UE4.27 `ShaderPipelineCache` 一致的名字体系，以及 `/Script/DFMPSO` 插件类/方法/枚举/CVar/日志字符串；【推断】据此判断为“回植 4.27 底座 + 自研 DFMPSO 插件”，并拼出 **“离线采集 → UsageMask → 打包缓存 → 三时机预编译 → 运行期异步优先/同步兜底 → 版本化与 APM 上报”** 的闭环结构（流程先后、调用关系、分支语义未反汇编或动态验证）；【待确认】实际开关值与哪些档启用。

| # | 问题 | 结论 | 主要证据 | 置信度 |
|---|------|------|----------|--------|
| 1 | 是否有异步 PSO？ | **有**。Task 调度器 + AuxRHI 工作池 | `r.AsyncPipelineCompile`、`r.PreCompileAllowAsyncCompile`、`r.DFPSOTaskScheduler`、`r.AuxRHI.WorkerPool.*`、`FCompilePipelineStateTask`、`PSO_CreateInTask` / `PSO_CreateInAuxiliaryRHI` | 高 |
| 2 | 是否所有 PSO 都异步？ | **否**。四条创建位置并存；热路径回 RT，AuxRHI 受限/满载时同步兜底 | `PSO_CreateInRT` / `PSO_CreateInRHI`、`r.ForceRecentlyUseDrawCommandDispatchToRT`、`bDisallowAuxRHI`、`ModularWeapon.mesh.WeaponDisableAuxRHIFPP` | 中高 |
| 3 | 是否开启 PSO 预加载/预编译？ | **有完整体系**。启动 GameFlow、关卡加载、后台预热三时机 + 全质量补齐 | `UGPFlow_PreCompilePSO`、`UDFMFlowPrecompilePSO`、`OnBeginLoadingPrecompilePSOMobile`、`pso.BackgroundWarm.Enable`、`PrecompileAll`、`IsVideoMPLoading Fallback ...` | 高 |
| 4 | PSO 缓存是否随包？ | **缓存产物名与相关日志存在**（是否随包属于【推断】） | `r.ShaderPipelineCache.GameFileMaskEnabled`、`ShaderPipelineCache.CacheFile`、`CompiledPSO_`、`VulkanPSO.cache`、`PSODoneVersion` | 中高 |
| 5 | 具体档位默认值？ | **静态不可确认**。QCC 只到 DeviceLevel；PSO 开关由 pak 内 PerfGear DataTable / ini 下发 | `Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`；QCC_500638030 无 PSO 字段 | 待动态验证 |

> 图文版包含 8 张图：图1 总体分层架构、图2 配置下发链路、图3 离线采集→打包流程图、图4 双底座组件架构、图5 运行时序图、图6 UsageMask 三维与状态机、图7 运行期创建决策流程图、图8 缓存版本与重热闭环流程图。

## 一、证据来源与边界

| 层 | 对象 | 能确认什么 | 限制 |
|----|------|------------|------|
| 配置层 | APK `assets/`：`QCC_500638030`（10,446 B）、`UE4CommandLine.txt`（40 B） | QCC 6 档设备分档（level 0-5，defLevel=4）、GPU 匹配规则 | QCC 无任何 PSO 字段；APK assets 不含 PerfGear / Default*.ini |
| pak 层 | `assets/main.obb.png`（明文 ZIP 1.39 GB）→ 17 个 pak | 单一 `Android_ASTCClient` flavor；UE4 pak v11；`FPakInfo` 尾部 magic 0x5A6F12E1；压缩方法表含 Oodle | pak index+data 加密（index 首字节非 0xFF）；`PakSelector` JSON 以 PSLM 加密；内部清单不可读 |
| 代码层 | `libUE4.so`（561,598,448 B，ELF64 arm64，strip） | 959 条 PSO 相关字符串、类/枚举/方法命名、CVar 全表、日志格式、缓存产物名 | ASCII 逐字节 XOR 0x10、UTF-16 每 word XOR 0x1010；定制 RELR + 无 RTTI。（2026-12-23 更正：先前“静态无 xref”系自写 ADRP 解码 bug；修正后 5,715,827 条 ADRP 中 1,813,110 条指向 .rodata，可用 ADRP+ADD 定位字符串→函数，已用 WSL Kuna 解编译锚点函数，见第十三节） |
| 运行时 | 之前 Civi 2 截屏 / logcat（34,832 行）/ 设置界面 | 6 画质档与 QCC level 对应；移动端无“重新预热着色器”按钮 | Shipping 裁掉 UE 日志，logcat 无 PSO 行；无 root、不可调试 |

解码方法：`libUE4.so` 的 ASCII 字符串逐字节 XOR 0x10；UTF-16（TEXT 宏）按 16-bit word 整体 XOR 0x1010。用已知明文 `r.MobileShadingPath` 验证后全量扫描，筛出 959 条 PSO 相关字符串（`scripts_pso/pso_strings.txt`）。

## 二、配置与分档链路（图2）

> 证据等级：【确证】QCC JSON 内容、CVar/日志字符串；【推断】PSO 开关经 PerfGear DataTable 下发；【待确认】各档实际取值。

`assets/QCC_500638030`（OBB 内另有 `TApmDir/QCC_CN_Android`）是 10,446 字节 JSON：`version=202607291`、`classLevelNum=6`、`classLevelValues=[0..5]`、`defLevel=4`，内置 `filter-gpu` / `filter-model` / `filter-soc` 与 series 兜底匹配。全文没有任何 `pso` 字段——它只回答“这台设备是第几档”，不回答“PSO 怎么开”。

PSO 开关走和 `r.MobileShadingPath` 相同的链路：GPU 型号 → QCC 命中 level → `EPerfGearQualityLevel` / `SetDeviceLevel` → 查 `AndroidDFMPerfGearSettings` DataTable → 逐条 `SetCVar`（日志 `Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`）。表在加密 pak 内，最终值静态不可读。

| CVar 家族 | 代表项（节选） | 作用 |
|-----------|----------------|------|
| 总控 / 缓存 | `r.ShaderPipelineCache.Enabled` / `StartupMode` / `GameFileMaskEnabled` / `CacheFile`；`pso.EnablePrecompiledPSOCacheFile`；`r.ProgramBinaryCache.RestartAndroidAfterPrecompile` | ShaderPipelineCache 总开关、启动模式、game-content PSO 文件、Android 程序缓存 |
| 预编译时机 | `r.GameLaunch.EnableGameLaunchPreCompilePSO` / `PreCompilePSOLevel` / `EnablePreCompilePSOOnDownloading`；`pso.EnablePrecompileOnLoading` / `OnPreLoadMap` / `OnUseStreamingSetting`；`pso.WarmPSOWhenLoadMap` / `WarmPSOInSafeHouse` / `UseNewMobileLoadingPrecompilePSO` | 启动/下载后/进图/PreLoadMap/安全屋各时机开关 |
| 后台 / 批处理 | `pso.BackgroundWarm.Enable` / `CurrentQualityOnly` / `BatchSize`；`pso.PrecompileLowCPUMode`；`r.ShaderPipelineCache.BatchSize` / `BatchTime` / `BackgroundBatchTimeBudgetMs` / `PreCompileMask` | 批大小、时间预算、后台低 CPU 模式 |
| 异步 / 线程 | `r.AsyncPipelineCompile`；`r.PreCompileAllowAsyncCompile`；`r.AuxRHI.Enable` / `Parallel` / `FlushMode` / `WorkerPool.*`；`r.AllowDispatchToAuxRHI`；`r.ShaderPipelineCache.AllowAuxRHIPreCompilePSO` / `AuxRHIInFlightLimit`；`r.ForceRecentlyUseDrawCommandDispatchToRT` | 异步开关、AuxRHI 并发与上限、最近使用 DrawCommand 派回 RT |
| 资源 / 质量 / 落盘 | `r.PSOPrecompileInAndroidMemory`；`pso.AllowPSOCacheMoreThanMemory` / `AllowPSOPrecompileSkip` / `MaxPrecompilePSOPerLaunch`；`r.MaterialQualityLevel` / `r.ForcePrecompilePSOWithMaterialQualityLevel`；`DFMPSO.EnablePrecompileAllQuality` / `AutoSave` / `Upload` | 内存门槛、质量档与全质量补齐、自动保存与上报 |

> 上表是“存在且可配”的 CVar 全集（字符串直接证实），不是“全部已启用”。每个 CVar 的默认值与 PerfGear 覆盖值都在代码立即数 / 加密 pak 中，静态读不到。

## 三、离线采集与打包（图3）

> 证据等级：【确证】类名/状态/DataTable 名/产物名来自字符串池；【推断】流程先后、条件分支与“打包随包”关系；【待确认】PSO 数据在 pak 中的实际位置。

- **采集入口**：`ADFPSOCollecterActor` 按 `EPSOCollectResourceCategory`（`Res_StaticMesh` / `Res_SkeletalMesh` / `Res_ParticleSystem`）生成资源，执行破坏/特效预热（`StartBreakAllDestruction`、`StartPlayAllParticle`、`WarmDynamicFX`），状态机 `EPSOCollectState`。
- **自动化驱动**：`UDFMPSOAutomation` 按 `StartAutomationForFrontend/Characters/Effects/GameItems/OpenWorld` 遍历场景，`CreateNewLoadReq` 加载、`OnOpenWorldProfileState`/`End` 收尾。
- **区域与掩码**：`PSOProfileArea` / `AOpenWorldPSOProfileAreaActor` + `InitAreaInfo(AreaID, AreaName, ...)` + `PSOResourceDataTablePaths` 产出 `GameUsageMask`；质量档由 `r.MaterialQualityLevel` / `DFMPSO.PrecompileQuality` 与 `StartPrecompileAllOtherQuality` 决定。
- **打包产物**：ShaderPipelineCache game-content PSO 文件（`GameFileMaskEnabled` / `ShaderPipelineCache.CacheFile`）、`CompiledPSO_*` 哈希（带版本校验）、`VulkanPSO.cache` / `VulkanPSO_*` / `TempScanVulkanPSO_*`、`PSODoneVersion`；随 17 个 `pak-0-{0,1,2}-pakchunk*-Android_ASTCClient.pak` 分发。

pak 层限制：17 个 pak 合计约 1.13 GB，单一 `Android_ASTCClient` flavor，没有 PSO 专用 chunk/flavor；`FPakInfo` v11 位于尾部（magic 0x5A6F12E1），压缩方法表含 `Oodle`，但 index 首字节非 0xFF（加密），两个小包 chunk288（36,643 B）/ chunk77（48,297 B）验证了这一格式；`PakSelector` 的映射 JSON 以 `PSLM` 加密。因此无法静态列出 PSO 数据位于哪个 chunk。

## 四、双底座组件架构（图4）

> 证据等级：【确证】两套体系的类/方法/CVar/日志字符串；【推断】“回植 4.27”“自研插件”及组件间调用/驱动关系。

**底座 A：与 UE4.27 一致的 `FShaderPipelineCache` 体系**（【确证】字符串；【推断】回植）。证据包括 `FShaderPipelineCache::Initialize`、`FPipelineFileCache Begin saved NewEntries...`、`FVulkanPipelineStateCacheManager::OnShaderPipelineCacheOpened/PrecompilationComplete`，以及完整 `r.ShaderPipelineCache.*` CVar 群（`Enabled`、`StartupMode`、`GameFileMaskEnabled`、`PrecompileBatchSize`、`PrecompileBatchTime`、`BackgroundBatchSize`、`BackgroundBatchTime`、`BackgroundBatchTimeBudgetMs`、`PreCompileMask`、`ReportPSO`、`SaveBoundPSOLog`、`SaveCurrentUsageMask`、`AsyncSavePSOCache`、`LazyLoadShadersWhenPSOCacheIsPresent`、`CompileUniqueShadersOnly`、`AllowAuxRHIPreCompilePSO`、`AuxRHIInFlightLimit`）。其中 `r.ProgramBinaryCache.RestartAndroidAfterPrecompile` 与 UE 4.27 Android PSO 文档一致；【推断】判断为整块回植并二次修改，未见源码不能确认移植范围。

**底座 B：非官方 `DFMPSO` 插件（判断为自研）**（【确证】字符串；【推断】自研与分工）。路径 `/Script/DFMPSO`，编译路径 `D:/Ma5Release_CN_Android_Release/DFMSource/Intermediate/Build/Android/DeltaForceClient/Inc/DFMPSO/MetaCode/DFMPSO.stub.init.cpp` 证实编进 Android Shipping 的 `DeltaForceClient`。核心类：

| 类 / 模块 | 职责 | 代表方法 |
|-----------|------|----------|
| `UDFMPSOCacheSystem` | PSO 缓存与预编译总控 | `Initialize` / `PrecompileAll` / `StartPrecompileInMaskStage` / `SetUsageMaskStage` / `EnterUsageMaskStage` / `OnGameFlowEnter` / `OnPreLoadMap` / `OnPostLoadMap` / `OnBeginLoadingPrecompilePSOMobile` / `StartBackgroundWarm` / `StopPrecompile` / `PSOCacheFileValid` / `SaveProgressToIni` |
| `FDFMPSOWarmupDriver` | 后台 / 全质量预热驱动 | `StartWarmQuality` / `StartBackgroundWarm` / `PauseBackgroundWarm` / `BuildQualityQueue` / `OnPeriodicTick` / `AdvanceToNextWarmable` / `LoadProgressFromIni` / `WriteIniGuardAndDone` / `SaveOnExit` |
| `UDFMPSOAutomation` + `ADFPSOCollecterActor` | 离线采集自动化与场景采集 | 见第三节；`StartAutomationForFrontend/Characters/Effects/GameItems/OpenWorld`、`BeginPSOCollect`、`OnCollectPSOData` |
| `UGPFlow_PreCompilePSO` / `UDFMFlowPrecompilePSO` | 启动/切图 GameFlow 节点 | `Run` / `OnFlowStart` / `OnFlowProcessing` / `OnFlowFinish` / `CheckPrecompileProgress` / `GetTimeLimitSeconds` |
| `UDFMGameLaunchManager` | 启动期预编译决策与版本 | `ShouldPreCompilePSO` / `StartPreCompilePSO` / `CanPreCompilePSO` / `SetPSODoneVersion` / `PreCompileAll` |
| `UDFMGameGPMManager` | 上报与统计 | `UploadPSOToAPM` / `UploadPSOPreCompileToApm` / `OnPrecompileAllPSOFinish` |

## 五、运行时序（图5）

> 证据等级：【确证】参与者/方法名/日志格式；【推断】纵向先后顺序与箭头调用关系（未动态抓时序）。

1. **启动**：`UDFMGameLaunchManager::ShouldPreCompilePSO` / `StartPreCompilePSO`（受 `r.GameLaunch.EnableGameLaunchPreCompilePSO` / `PreCompilePSOLevel` 控制）；`UGPFlow_PreCompilePSO` / `UDFMFlowPrecompilePSO` 作为 `EGameFlowStageType::PrecompilePSO` 流程节点运行，移动端带 `mobile timeout after %.3f seconds`（超时按成功处理），定时 `CheckPrecompileProgress`。
2. **进图 / 加载**：`OnBeginLoadingPrecompilePSOMobile` / `OnBeginLoadingMapPrecompilePSOHD` / `OnBeginMPLoadingPrecompilePSO` / `OnBeginSOLLoadingPrecompilePSO` 在 PreLoadMap/PostLoadMap 周期触发；受 `CanPreCompilePSOInLoading`、`pso.EnablePrecompileOnLoading`、`pso.EnablePrecompileOnPreLoadMap`、`pso.WarmPSOWhenLoadMap`、`pso.UseNewMobileLoadingPrecompilePSO` 控制；不完整时走 `IsVideoMPLoading Fallback to legacy loading for incomplete PSO precompile, Map: %s`。
3. **对局后台预热**：`FDFMPSOWarmupDriver` 受 `pso.BackgroundWarm.Enable` / `CurrentQualityOnly` / `BatchSize`、`pso.PrecompileLowCPUMode`、`r.ShaderPipelineCache.BackgroundBatchTimeBudgetMs` 控制；`PrecompileAll` / `StartPrecompileAllOtherQuality` 补齐其它质量档。
4. **运行期创建**：未命中 PSO 走 `GetAndOrCreateGraphicsPipelineState`，按 `DoAsyncCompile` / `AuxCompileAllowed` / `bDisallowAuxRHI` 分流（见第七节）。
5. **退出 / 上报**：`SaveProgressToIni` / `WriteIniGuardAndDone` / `Engine is exiting, saving PSO cache...`；`DFMPSO.AutoSave`；`SetPSODoneVersion` / `UpdatePSOVersion` / `PSOVersionNeedUpdate`；`UploadPSOToAPM` / `UploadPSOPreCompileToApm` 与 `OnGfxStatsUpdate: Hit / Precompiled / Total`。

## 六、UsageMask 三维与预编译状态机（图6）

> 证据等级：【确证】枚举值/方法名/CVar 名；【推断】三维聚合关系与状态迁移语义（未反汇编）。

- **三维模型**：阶段 `EDFMPSOStage`（`None` / `START_UP` / `ENTER_MAP` / `ALL_CHARACTER` / `ALL_EFFECT` / `ALL_GAMEITEM`）× 区域 `PSOProfileArea`（`AreaID` / `AreaName`）× 质量级（`MaterialQualityLevel` / `PerfGearQualityLevel`）→ 聚合为 `GameUsageMask` 位掩码。
- **掩码推进**：`SetUsageMaskStage` / `EnterUsageMaskStage` / `GetUsageMaskWithMapAndStage` / `GetPrecompileAllMaskWithQuality`；日志 `SetUsageMaskStage UsageMask: [%llu => %llu], Stage: %d, Quality: %d, AreaID: %d, AreaName: %s, ForPrecompile: %d`。
- **状态与事件**：`EPSOCachePrecompileState`：`Uninitialized` → `Precompiling` → `PrecompiledAll`，旁路 `PrecompilingAll` / `PrecompilingAllBackground`；`EPSOPrecompileEvent::{Start, StartInMatch, Finish, Skip}`；`EPSOSaveMode::{BoundPSOsOnly, Incremental, SortedBoundPSOs}`。
- **入队日志**：`New ShaderPipelineCache GameUsageMask [%llu(%llx)=>%llu(%llx)], Enqueued %lld of %d tasks for precompile.`、`ShaderPipelineCache: GameUsageMask [%llu] precompile complete.`。

## 七、运行期 PSO 创建决策流程（图7）

> 证据等级：【确证】CVar 名/日志字段/统计桶名；【推断】菱形判断顺序与分流语义（未反汇编）；【待确认】各门控/窗口/实际比例。

`r.AsyncPipelineCompile` 上游语义：`0=同步 / 1=全部异步（默认） / 2=仅 precompile 异步 / 3=仅非 precompile 异步`；三角洲另加 `r.PreCompileAllowAsyncCompile` 单独控制预热期是否异步。实际路径分多级：

- **异步资格与最近使用**：`DoAsyncCompile` / `AuxCompileAllowed` 决定能否异步；`RecentlyUseDrawCommand:%d` 与 `r.ForceRecentlyUseDrawCommandDispatchToRT` / `r.ContinueRecentlyUseDrawCommandNum` 会把最近使用（高频）的 DrawCommand 对应 PSO 强制派回 RT 同步创建。
- **AuxRHI 工作池**：`r.AllowDispatchToAuxRHI`、`r.AuxRHI.Enable`、`r.AuxRHI.Parallel`、`r.AuxRHI.FlushMode`、`r.AuxRHI.WorkerPool.Enable/MinNum/MaxNum/Priority`、`pso.FilterAuxRHIDispatchedOnPrecompile`、`r.ShaderPipelineCache.AllowAuxRHIPreCompilePSO`、`AuxRHIInFlightLimit`；按 pass 有 `r.Shadow.UseAuxRHI` / `r.VT.UseAuxRHI`，按模块有 `ModularWeapon.mesh.WeaponDisableAuxRHIFPP`。
- **同步兜底与等待**：`bDisallowAuxRHI` / `IsDisallowAuxRHI` / `AuxCompileAllowed=0` / `InitDisallowAuxRHI` → `PSO_CreateInRT` / `PSO_CreateInRHI`；等待/刷新 `FlushAuxiliaryRHIThread`、`FRHICommandListBase::WaitForPreCompileAsyncTasks`；调试降级 `r.Vulkan.ForcePSOSingleThreaded`、`r.SkipDrawOnPSOPrecaching`、`r.IgnoreDrawWhenPSOCreateFails`。
- **统计证据**：`PSO_CreateInRT` / `PSO_CreateInRHI` / `PSO_CreateInTask` / `PSO_CreateInAuxiliaryRHI`（另 `PSO_Unknow`）四桶并存；若全部 PSO 都在异步线程构建，不会保留 RT/RHI 两个同步统计桶。

**直接回答“全异步还是部分”**：预热批处理以异步为主；运行期通用 PSO 默认尝试异步，但热路径 / 最近使用 DrawCommand、AuxRHI 被禁用或满载的 pass/模块、必须立即使用的场景会走 RT/RHI 同步。因此是 **“异步优先 + 同步兜底”**，不是字面意义的全部 PSO 异步。实际异步占比需动态看 `PSO_CreateIn*` 计数。

## 八、缓存版本与重热闭环（图8）

> 证据等级：【确证】版本/缓存/回退相关字符串与日志格式；【推断】重热流程顺序与回退关系；【待确认】实际落盘文件与开关值。

- **版本判定**：`PSOVersionNeedUpdate` / `PSOVersionStr` / `PSODoneVersion` / `PSOCacheFileValid`；`SetPSODoneVersion` / `GetPSODoneVersion` / `UpdatePSOVersion`。
- **缓存校验**：`CompiledPSO_` 哈希文件带版本检查（`The compiled PSO hashes file %s (version %d) is incompatible with the current version %d.`），`ShaderPipelineCache.CacheFile` 指向 game-content PSO 文件。
- **容错与续热**：`SaveProgressToIni` / `LoadProgressFromIni` / `WriteIniGuardAndDone` / `DFMPSO.AutoSave` / `AutoSaveTime` / `CheckProgressRate`；加载期预编译不完整时 `IsVideoMPLoading Fallback to legacy loading for incomplete PSO precompile, Map: %s`。
- **PC / 手游差异**：手游端设置界面没有“重新预热着色器”按钮（实机截屏【确证】）；PC 端的按钮、`Saved/PSOCache/GameVer_*`、`UserSystemSettingHD.ini` 的 `PSODone=<version>` 属于【外部资料】（公开玩家资料/网页，非本次 APK 架构分析），只能当旁证。

## 九、设计要点与可借鉴处

> 【推断】以下为基于前述字符串/结构证据的设计归纳，属于分析判断，不是架构分析直接读到的事实。

- **UsageMask 三维（阶段 × 区域 × 质量）**：按 `EDFMPSOStage` 阶段推进 + AreaID/AreaName 区域掩码 + MaterialQualityLevel 质量级，支持增量/后台补齐。
- **三时机 + 超时保护**：启动 GameFlow 节点（移动端 timeout 按成功）、进图 Loading、对局后台预热；加载期不完整退回 legacy loading。
- **AuxRHI 独立工作池 + 多层门控**：PSO 创建从渲染线程剥离到独立 worker pool，带并发/刷新/在途上限、按 pass/模块开关与低 CPU 模式；同时用“最近使用 DrawCommand → RT”避免异步延迟反噬热路径。
- **版本化缓存 + 断点续热 + APM 闭环**：`PSODoneVersion` / `PSOVersionNeedUpdate` / `SaveProgressToIni` / `DFMPSO.AutoSave` + `UploadPSOToAPM` / `OnGfxStatsUpdate`。
- **离线采集自动化**：`ADFPSOCollectorActor` + `UDFMPSOAutomation` 把场景/角色/特效/道具的 PSO 收集做成可遍历流程，而不是人工清单。

## 十、关键证据清单（节选）

偏移为 `libUE4.so` 文件内字节偏移；W = UTF-16（word XOR 0x1010），A = ASCII（byte XOR 0x10）。全量 959 条见 `D:\apk_download\DeltaForce\scripts_pso\pso_strings.txt`。

| 字符串 | 偏移 | 说明 |
|--------|------|------|
| `r.AsyncPipelineCompile` | W @0x3114e1e | 异步 PSO 编译总开关 |
| `r.PreCompileAllowAsyncCompile` | W @0x36b3ae4 | 三角洲增加的预热期异步开关 |
| `r.DFPSOTaskScheduler` / `r.CreatePSOTaskScheduler` / `r.DFRunPSOTaskScheduler` | W @0x36fd246 / 0x32740fc / 0x31f150a | 自研 PSO Task 调度器 |
| `FCompilePipelineStateTask` | W @0x2d94802 | PSO 编译 Task |
| `PSO_CreateInRT` / `RHI` / `Task` / `AuxiliaryRHI` | W @0x37231ba / 0x329a224 / 0x3723198 / 0x391bee0 | 四条创建路径统计桶 |
| `r.AuxRHI.Enable` / `Parallel` / `FlushMode` | W @0x2fa84b6 / 0x2a17ce2 / 0x35312aa | AuxRHI 总开关/并发/刷新 |
| `r.AuxRHI.WorkerPool.Enable` / `MaxNum` | W @0x381ee66 / 0x35205c6 | AuxRHI 工作池 |
| `r.AllowDispatchToAuxRHI` | W @0x35a104e | 允许派发到 AuxRHI |
| `pso.FilterAuxRHIDispatchedOnPrecompile` | W @0x36a309c | 预编译时过滤 AuxRHI 派发 |
| `r.ForceRecentlyUseDrawCommandDispatchToRT` | W @0x33181a4 | 最近使用 DrawCommand 强制派回 RT |
| `r.ContinueRecentlyUseDrawCommandNum` | W @0x2b9c3b8 | 最近使用窗口/数量 |
| `ModularWeapon.mesh.WeaponDisableAuxRHIFPP` | W @0x3548c16 | 武器模块禁用 AuxRHI |
| `r.ShaderPipelineCache.Enabled` | W @0x2b2fb02 | ShaderPipelineCache 总开关 |
| `r.ShaderPipelineCache.StartupMode` | W @0x2f1776a | 预编译启动模式 |
| `r.ShaderPipelineCache.GameFileMaskEnabled` | W @0x2b14fa2 | 启用 game-content PSO 文件 mask |
| `r.ShaderPipelineCache.AllowAuxRHIPreCompilePSO` | W @0x37a11c4 | 允许用 AuxRHI 做预编译 PSO |
| `r.ShaderPipelineCache.AuxRHIInFlightLimit` | W @0x37a1222 | AuxRHI 在途 PSO 上限 |
| `r.ProgramBinaryCache.RestartAndroidAfterPrecompile` | W @0x3370984 | 4.27 Android PSO Caching 标配项 |
| `pso.EnablePrecompileOnLoading` | W @0x38775b0 | 加载期开启 PSO 预编译 |
| `pso.EnablePrecompileOnPreLoadMap` | W @0x2f6fe10 | PreLoadMap 时机开启 |
| `pso.WarmPSOWhenLoadMap` | W @0x3477d7a | 进图时预热 PSO |
| `pso.UseNewMobileLoadingPrecompilePSO` | W @0x39751a4 | 移动端新加载预编译路径 |
| `pso.BackgroundWarm.Enable` / `CurrentQualityOnly` / `BatchSize` | W @0x2ef2028 / 0x3477d2e / 0x3370924 | 后台预热开关与批参数 |
| `pso.PrecompileLowCPUMode` | W @0x2b9749c | 低 CPU 预热模式 |
| `r.ShaderPipelineCache.BackgroundBatchTimeBudgetMs` | W @0x2b97438 | 后台批处理时间预算 |
| `r.GameLaunch.EnableGameLaunchPreCompilePSO` / `PreCompilePSOLevel` | W @0x2ad287a / 0x2bd1fce | 启动期预编译开关与级别 |
| `r.PSOPrecompileInAndroidMemory` | W @0x365f50a | Android 内存内 PSO 预编译 |
| `r.MaterialQualityLevel` / `r.ForcePrecompilePSOWithMaterialQualityLevel` | W @0x2d6e14c / 0x367d92e | 质量档与按质量强制预编译 |
| `UGPFlow_PreCompilePSO::Run` / `UDFMFlowPrecompilePSO` | A @0x167d1f8 / W @0x30d1ff8 | 启动/流程预编译节点 |
| `EGameFlowStageType::PrecompilePSO` | A @0x1d03327 | GameFlow 阶段类型 |
| `OnBeginLoadingPrecompilePSOMobile` | W @0x29ef0e0 / A @0x17f771c | 移动端加载预编译入口 |
| `OnBeginLoadingMapPrecompilePSOHD` | A @0x1d6bbe8 | HD 地图加载预编译 |
| `OnBeginMPLoadingPrecompilePSO` / `SOLLoading` | W @0x2dedc42 / 0x2b51ad2 | MP / SOL 加载预编译 |
| `CompiledPSO_` / `VulkanPSO.cache` / `TempScanVulkanPSO_` | W @0x33187fa / 0x391871c / 0x371fbf6 | PSO 缓存产物名 |
| `PSODoneVersion` / `ShaderPipelineCache.CacheFile` | W @0x2c4f420 / A @0x1c12efc / W @0x2d95280 | 版本标记与缓存文件名配置 |
| `SaveProgressToIni` / `WriteIniGuardAndDone` / `UploadPSOToAPM` / `UploadPSOPreCompileToApm` | A @0x16ba1d3 / 0x1cd188e / W @0x2aeb088 / A @0x17f44ca | 进度落盘与 APM 上报 |
| `ADFPSOCollecterActor::BeginPSOCollect` / `UDFMPSOAutomation::StartAutomationForOpenWorld` | W @0x2deddd8 / A @0x17f785d / A @0x1b9c470 | 离线采集入口 |
| `FDFMPSOWarmupDriver::StartBackgroundWarm` / `UDFMPSOCacheSystem::StartPrecompileInMaskStage` | A @0x1f3f30e / 0x24bab03 | 后台预热与按 mask 预编译入口 |

## 十一、未确认项与动态验证方案

| 未确认项 | 原因 | 如何确认 |
|----------|------|----------|
| PerfGear DataTable 每个 DeviceLevel 的 PSO CVar 值 | 表在加密 pak；QCC 无 PSO 字段 | 非 Shipping 包读 CVar / LogDFMPSO；或 dump 进程内 CVar 表 |
| PSO 描述/game-content file 位于哪些 pak chunk | pak index+data 加密，PakSelector 映射 PSLM 加密 | 运行时 hook `FPakFile::Initialize` 取注册 key 后解 index |
| 实际异步 / 同步比例 | 取决于运行期 PSO 类型、DrawCommand 复用、AuxRHI 队列与门控 | 抓 `PSO_CreateInRT/RHI/Task/AuxiliaryRHI` 计数，profile `DoAsyncCompile` 分支 |
| 最近使用 DrawCommand 的窗口值 | 代码立即数 / 加密 ini 不可读 | 运行时回读 `r.ContinueRecentlyUseDrawCommandNum` |
| 移动端是否所有质量档都开全量预编译 | 受多个 DFMPSO / pso CVar 控制 | 切画质档观察 `PrecompileAll PerfGearQualityLevel` 日志或统计 |

动态验证最小闭环：安装同一 APK 跑一局，检查 `/sdcard/Android/data/com.tencent.tmgp.dfm/files/` 下是否生成 `CompiledPSO_*`、`PSOCache` 进度 ini、`VulkanPSO.cache`；用非 Shipping / 打开 `LogDFMPSO` / `LogPSOCacheSys` / `LogPSOWarmupDriver` 抓 `[PrecompilePSO] OnFlowStart/OnFlowFinish`、`PSO CompilationComplete on stage: START_UP`、`IsVideoMPLoading Fallback ...`；统计 `PSO_CreateIn*` 与 `OnGfxStatsUpdate: Hit/Precompiled/Total`。


## 十三、2026-12-23 更新：字符串 xref 修正与函数级锚点

**更正**：此前“静态无 xref”的说法作废——原因是自写扫描器把 ADRP 的 imm21 解错（应为 `immhi<<2 | immlo`）。修正后统计：`.text` 共 5,715,827 条 `ADRP`，其中 **1,813,110 条**目标页落在 `.rodata`（0x1553900..0x3b0cf9e）。用 `ADRP Xd,page` + 后续 `ADD Xd,Xd,#low12` 配对，可把字符串地址映射回代码 PC；再按地址用 Kuna `decompile-all --addr` 解编译。验证例：`r.AsyncPipelineCompile` @0x3114e1e → PC 0x19a611d8 → 函数 0x19a5f6f4（PSO CVar 注册块）。

图9（HTML 内嵌）展示这些锚点；已定位并 Kuna 解编译的函数：

| 锚点函数 | 大小 | 命中字符串 / 判定 |
|----------|------|-------------------|
| `0x104e501c` | 10,312 B | `PipelineStateCache_GetAndOrCreateGraphicsPipelineState`、`GetAndOrCreateGraphicsPipelineState FlushAuxiliaryRHIThread ... DoAsyncCompile:%d ...`、`CreateGraphicsPipelineState PipelineState ... DispatchToAux:%d AsyncCompile:%d ...`、`PSO_Unknow`、`logpso`、`psocache` → 运行期 PSO 创建决策主函数 |
| `0x19a54fbc` | 1,752 B | `CreateGraphicsPipelineState FromCheck ... DispatchToAux:%d AsyncCompile:%d IsRunningAuxRHIThread:%d GAllowDispatchToAuxRHI:%d ...` → RHI 侧创建/分发 |
| `0xf7dc5d4` | 1,156 B | `UDFMFlowPrecompilePSO`、`[PrecompilePSO] OnFlowStart`、`Check Progress every %.3f seconds` → 启动/切图 GameFlow 预编译节点 `OnFlowStart` |
| `0x15f89a04` | 1,544 B | `OnBeginLoadingPrecompilePSOMobile started target %s at stage %s` 等 → 移动端加载预编译入口 |
| `0x12384c34` | 48 B | `[PSOWait] OnPSOCompilationComplete on stage ENTER_MAP ...` → 预编译完成回调/日志 |
| `0x19a5f6f4` | 8,456 B | 注册 `r.AsyncPipelineCompile`、`r.ShaderPipelineCache.*`、`r.AuxRHI.WorkerPool.*`、`r.AllowDispatchToAuxRHI`、`r.ForceRecentlyUseDrawCommandDispatchToRT`、`pso.FilterAuxRHIDispatchedOnPrecompile`、`r.PSOCache.*`、`r.PSOLog` 等（65 条） |
| `0x19ad0738` | 8,488 B | 注册/初始化 `r.ShaderPipelineCache.StartupMode/GameFileMaskEnabled/BatchSize/BatchTime/PrecompileBatchSize/PrecompileBatchTime/BackgroundBatchSize/BackgroundBatchTime/PrecompilePSODiff/AllowAuxRHIPreCompilePSO/AuxRHIInFlightLimit`、`pso.PrecompileLowCPUMode` 等（84 条） |
| `0x15f92104` | 8,152 B | 注册 `pso.EnablePrecompileOnLoading/PreLoadMap/OnUseStreamingSetting`、`pso.WarmPSOWhenLoadMap/InSafeHouse`、`pso.EnablePrecompileAllOtherQuality`、`r.CreatePSOTaskScheduler`、`r.DFRunPSOTaskScheduler`、`LogPSOCacheSys` 等（85 条） |
| `0x15f7ec5c` | 2,268 B | 注册 `pso.BackgroundWarm.Enable/BatchSize/CurrentQualityOnly`、`pso.SkipLoadMapPrecompileIfAllDone`、`LogPSOWarmupDriver` |
| `0xf7c6dc8` | 7,032 B | 注册 `r.GameLaunch.EnableGameLaunchPreCompilePSO`、`EnablePreCompilePSOOnDownloading`、`r.PSOPrecompileAreaName`、`r.PSOPrecompileInAndroidMemory` 等（73 条） |
| `0x15f86c00` / `0x1a38f5b0` | 1,420 / 9,092 B | `r.ProgramBinaryCache.RestartAndroidAfterPrecompile` / `r.MaterialQualityLevel`；`r.VT.UseAuxRHI` 等渲染 CVar 块（93 条） |
| `0x8f32844` | 856 B | `RegisterDynamicKey: Applied runtime obfuscation for GUID %s`、`RuntimeObfuscateKey size %d (expected %d or 0)`、`Decoded key size mismatch` 等 → pak key 动态注册函数本体（附带发现） |

**附带确认的 pak index 解密链（Kuna 解编译）**：`FPakFile::Initialize`(0x10a2a7ac) → `FPakInfo` 解析(0x10a2b454) → index 加载/校验(0x10a282fc) → 加密时调 `0x10a25924(buf,len,keyGuidLo,keyGuidHi)`：以 16B GUID 查 `dat_20408140`（entry stride 0x38：16B GUID + 32B stored key material）；未命中报 `Failed to find requested encryption key %s`；命中后 32B stored key 与 BSS 全局 `dat_20407cd0`（32B，运行时填充）逐字节 XOR 得 32B key → `0x10a224cc` 解密 → `0x10a235ec` hash 校验 → `0x10a264fc/0x10a66610/0x10a29f14/0x10a6765c` 解析 index。与 `RegisterDynamicKey: Applied runtime obfuscation` 对应；**静态包里仍无明文 pak key**。

**对原报告的影响**：原来“静态无 xref、无法追到函数”作废；`0x104e501c` 可用于验证/修正图7 判断顺序；CVar 注册块可读代码默认值（立即数），但 PerfGear 覆盖值仍在加密 pak；`0x10a224cc`/`0x10a2394c` 的具体密码/哈希算法与 `0x104e501c` 分支细节仍待逐行阅读。


## 十四、2026-12-23 补全：dfm-re-kit 工具集确证（配置 / Lua / SDK / pipeline cache / pak key）

**证据来源升级**：收到与 `1.201.37119.49` 对应的第三方分析工具包 `dfm-re-kit`（tar.xz，解压 3.14 GB / 28,792 条目），内含**已解密的 143 个 .ini**、**7044 个 Lua 源码**、**AndUEProber 反射 SDK**（`DFMPSO.hpp`/`DFMPSO_functions.cpp`）、**解析后的 .upipelinecache**、以及 **pak key 表**（`pak_keys.txt`）。以下把原报告多处“待确认 / 推断”升级为【确证】，并修正若干错误。

### 14.1 配置层：PSO 开关实际值（原“待确认” → 确证）

| 配置项 | 文件 | 实际值 | 含义 |
|--------|------|--------|------|
| `r.ShaderPipelineCache.Enabled` | DefaultEngine.ini L528；AndroidEngine.ini L24 | **=1**（引擎 BaseEngine.ini L2623 默认=0，项目覆盖开启） | ShaderPipelineCache 确证启用 |
| `r.ShaderPipelineCache.GameFileMaskEnabled` | DefaultEngine.ini L529 | =1 | game-content PSO 文件 mask 启用 |
| `r.ShaderPipelineCache.LogPSO` | DefaultEngine.ini L530 | =1 | PSO 日志开启 |
| `r.ShaderPipelineCache.BackgroundBatchSize` | DefaultEngine.ini L531 | =1 | 后台批大小 |
| `r.ShaderPipelineCache.MinBindCount` | DefaultEngine.ini L532 | =100 | 最小绑定次数阈值 |
| `r.ShaderPipelineCache.LazyLoadShadersWhenPSOCacheIsPresent` | AndroidEngine.ini L25 | =1 | 命中 PSO 缓存时延迟加载 shader |
| `pso.ClearAfterPrecompile` | DefaultEngine.ini L1243 | =1 | 预编译后清理 |
| `r.PSO.PermutationNumLimit` | DefaultEngine.ini L1253 | =15 | 单材质 PSO 变体数上限 |
| `r.PSO.SupprotMultiPSOFile` | DefaultEngine.ini L1254 | =1 | 多 PSO 文件支持 |
| `r.PSO.MinBindCount` / `r.PSO.IgnoreClassNames` | DefaultEngine.ini L1178-1179 | =5 / =MaterialInstanceDynamic | PSO 记录过滤 |
| `DFMPSO.MSPipelineKeyWord` / `ProductionPipelineKeyWord` / `TrunkPipelineKeyWord` | DefaultEngine.ini L1132-1134 | `_MS_` / `_Production_` / `_Stable_` | PSO 缓存文件名关键字（区分 MS/Production/Stable 分支） |
| `LogPSOCacheSys` | AndroidEngine.ini L129 | =Log | Shipping 包保留 LogPSOCacheSys 日志频道 |

### 14.2 分档下发：DeviceLevelSettings 确证（原“待确认” → 确证）

`DeltaForce/Config/DefaultGame.ini` 的 `[/Script/DeviceLevelSettings]` 段直接给出按 DeviceLevel（0-5，对应 QCC level）批量下发的 PSO CVar：

```
[/Script/DeviceLevelSettings]
+CVar_0=r.ShaderPipelineCache.MinBindCount;0
+CVar_0=r.GameLaunch.PreCompilePSOLevel;2
+CVar_0=r.ForcePrecompilePSOWithMaterialQualityLevel;0
+CVar_1=r.GameLaunch.PreCompilePSOLevel;2
+CVar_1=r.ForcePrecompilePSOWithMaterialQualityLevel;1
+CVar_2=r.ForcePrecompilePSOWithMaterialQualityLevel;2
+CVar_3=r.ForcePrecompilePSOWithMaterialQualityLevel;3
+CVar_4=r.ForcePrecompilePSOWithMaterialQualityLevel;4
+CVar_5=r.ForcePrecompilePSOWithMaterialQualityLevel;4
```

**解读**：① 设备档位决定 `r.ForcePrecompilePSOWithMaterialQualityLevel`：L0=0 → L3=3 → L4/L5=4，即**档位越高、预编译时强制使用的材质质量等级越高**（对应“全质量预编译”的档位差异）；② `r.GameLaunch.PreCompilePSOLevel` 仅 L0/L1 设为 2；③ L0 把 `MinBindCount` 清 0。这确证了“GPU→QCC level→DeviceLevel→分档 CVar”链路中 PSO 相关分支的真实取值。

另 `DefaultDeviceProfiles.ini` 有设备针对性覆盖：`Android_PowerVRGE8320` 强制 `r.ForcePrecompilePSOWithMaterialQualityLevel=0`；`Android_Mali_G71_AndroidLessEqual8` 设 `pso.EnablePrecompiledPSOCacheFile=1`、`pso.MaxPrecompilePSOPerLaunch=700`。

### 14.3 PSO 缓存确实随包（原“推断” → 确证）

| 文件 | PSO 总数 | Graphics / Compute | 唯一 shader hash | 格式 |
|------|----------|--------------------|------------------|------|
| `DeltaForce/Content/PipelineCaches/Android/DeltaForce_SF_VULKAN_ES31_ANDROID.stable.upipelinecache`（57.3 MB） | **95,674** | 95,647 / 27 | 17,952 | format v20，guid d443d3466037f04c85fd30d45c2dba73 |
| `DeltaForce/Content/PipelineCaches/Android/DeltaForce_GLSL_ES3_1_ANDROID.stable.upipelinecache`（3.57 MB） | **5,991** | 5,973 / 18 | 6,497 | format v20，guid 1b5aedda00fc294898760d3aa44e25e2 |

**结论修正**：手机端**同时携带 Vulkan 与 GLES 两套 PSO 缓存**（Vulkan 是主力 95k，GLES 是兜底 6k）；PSO 条目含 `usage_mask` 字段（如 `0xfc00003ef7e428b3`），与 `GameUsageMask`/`EDFMPSOStage` 位掩码对应，运行时按 mask 选择预编译条目。另有 `PSOWhiteList` DataTable（118 行 `CombineHash` 白名单）用于按 hash 过滤 PSO。

### 14.4 DFMPSO 类结构精确修正（AndUEProber 反射 SDK）

**修正**：此前字符串推断把 `EDFMPSOStage` 当成顺序枚举；SDK 证实它是**位掩码枚举**：`None=0, START_UP=1, ALL_GAMEITEM=4, ALL_EFFECT=8, ALL_CHARACTER=16, ENTER_MAP=32`（`_MAX=33`）。这解释了 UsageMask 是“阶段位掩码 × 区域 × 质量”聚合：stage 直接 OR 进 mask。

| 类型 | 精确定义 |
|------|----------|
| `EPSOCachePrecompileState` | `Uninitialized=0, PrecompilingAll=1, PrecompiledAll=2, Precompiling=3, PrecompilingAllBackground=4` |
| `EPSOPrecompileEvent` | `Start=0, Finish=1, StartInMatch=2, Skip=3` |
| `EPSOCollectResourceCategory` | `Res_StaticMesh=0, Res_SkeletalMesh=1, Res_ParticleSystem=2` |
| `FPSOCollectDataTableInfo` | `PSOCollecterDataTablePath` + `FilteringRule` + `FilterFolders[]` |
| `FPSOCollectResRow` | `ResourceCategory` + `ResourcePath` |
| `UDFMPSOCacheSystem` | 成员 `OnPrecompileAllPSOFinish`（多播委托）+ `PSOAutomation`；方法含 `PrecompilePSOStartup(InPrecompileAreaNames)`、`OnGameFlowEnter(EGameFlowStageType)`、`OnBeginLoadingPrecompilePSOMobile(InAreaName)`、`OnBeginMPLoadingPrecompilePSO(InAreaName)`、`EnterUsageMaskStage(EDFMPSOStage, AreaName)`、`StartBackgroundWarm/StopBackgroundWarm/StopPrecompile/StartAutomation`、`PrecompileAll/ShouldPrecompileAll`、`GetAllQualityWarmProgress/GetPrecompileState/GetLoadingToGameTimeLimits`、`PSOCacheFileValid/IsPSOCacheRedirected/IsWarmPSOWhenLoadMapEnabled`、`ResumePSOBatching/SetBackgroundBatchMode`、`Get()` 单例 |
| `UDFMPSOAutomation` | 成员 `ViewTarget`/`bStartLoadProcess`/`bStartOpenWorld`/`CurMaskState`；方法 `OnOpenWorldProfileState`/`OnOpenWorldProfileEnd`/`CreateNewLoadReq` |

### 14.5 运行时调用链确证（解密 Lua 源码）

- **启动预编译**：`BP_GLS_PreCompilePSO_Mobile` 蓝图（游戏启动步骤）`ExecuteUbergraph` 调 Lua `GCloudSDK.PreCompilePSO`；`PreCompilePSOLogic.PreCompileAll()` 先 `ExecuteConsoleCommand("r.GameLaunch.EnableGameLaunchPreCompilePSO 1")` 再 `DFGameLaunchManager:StartPreCompilePSO()`。
- **资源门控**：`ShouldPrecompilePSO()` → C++ `UDFGameLaunchManager::ShouldPreCompilePSO()`；`IsEnablePreCompilePSOOnDownloading()` 控制下载期预编译。
- **状态/进度**：`GetPSOState()` → `UDFMPSOCacheSystem.Get():GetPrecompileState()`（返回 `EPSOCachePrecompileState`）；`UpdatePreCompileAllPercent()` → `GetPrecompileAllPercent()`，等于 `PrecompiledAll` 时结束。
- **版本标记**：`UpdatePSODoneVersion()` → `SetPSODoneVersion(build_version)`；`ClearPSODoneVersion()` → 置空。
- **PC 端**：`PostLaunchPSOLogic` 检查命令行 `-WarmAllPSOWhenLaunch`（对应 PC 的“完整预热”）；Reporter 上报 `PSOVersionInvalid / PSOCacheFileInvalid / PSOLibrarySizeInKB / PrecompileHow / PrecompileCost / NVDriverCacheState / NVDriverCacheSizeMB`，并从 `GetNVDriverCacheSizeMB()` / `GetNVDriverCacheState()` 取驱动缓存数据。

### 14.6 pak 解密已解决（原“静态无 key” → 有 key 表）

工具包内 `artifacts/pak_parsed/pak_keys.txt` 提供 **GUID → 32 字节 key** 映射表（约 200 条），格式 `<16B GUID hex> <32B key hex>`；第一条是全零 GUID 的默认 key（`00000000000000000000000000000000 → 55c73c59…`）。这与我用 Kuna 解编译得到的结论一致（`0x10a25924` 按 16B GUID 查表 → 32B stored key XOR `dat_20407cd0` 得 real key）；工具包已经跑通解密（143 个 ini、7044 个 Lua、upipelinecache 解析均为解密产物）。因此“拿到合法 key”这一步不再阻塞，可用 `dfm_pak.py` + 该 key 表解出全部 17 个 pak。

**本节证据等级**：全部【确证】（来自 dfm-re-kit 的解密 ini / Lua / AndUEProber SDK / upipelinecache 解析 / key 表，非推断）。修正点：`EDFMPSOStage` 为位掩码、PerfGear 档位值已知（DeviceLevelSettings）、PSO 缓存随包与数量已知、PSO 开关实际值已知。
