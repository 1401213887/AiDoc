# 三角洲行动手游 · PSO 方案逆向分析报告

> 目标：`com.tencent.tmgp.dfm` v1.201.37119.49（versionCode 2362）· UE 4.24.2 Shipping · Android_ASTCClient · 2026-12-17

## 结论摘要

三角洲不是在 4.24 里打开一个“PSO 开关”了事。它在回植的 UE4.27 `ShaderPipelineCache` 之上自研了 `/Script/DFMPSO` 插件，做成 **“离线采集 → UsageMask 数据 → 打包 PSO 缓存 → 启动/加载/后台三时机预编译 → 运行期异步优先（AuxRHI/Task）+ 同步兜底（RT/RHI）→ 版本化落盘 + APM 上报”** 的完整闭环。

| # | 问题 | 结论 | 主要证据 | 置信度 |
|---|------|------|----------|--------|
| 1 | 是否有异步 PSO？ | **有**。Task 调度器 + AuxRHI 工作池两条异步创建链路 | `r.AsyncPipelineCompile`、`r.PreCompileAllowAsyncCompile`、`r.DFPSOTaskScheduler`、`r.AuxRHI.WorkerPool.*`、`FCompilePipelineStateTask`、`PSO_CreateInTask` / `PSO_CreateInAuxiliaryRHI` | 高（字符串 + 日志字段） |
| 2 | 是否所有 PSO 都异步？ | **否**。RT/RHI/Task/AuxiliaryRHI 四个创建位置并存；最近使用 DrawCommand 会强制派回 RT，AuxRHI 受限/满载时同步兜底 | `PSO_CreateInRT` / `PSO_CreateInRHI`、`r.ForceRecentlyUseDrawCommandDispatchToRT`、`bDisallowAuxRHI`、`ModularWeapon.mesh.WeaponDisableAuxRHIFPP` | 中高（结构证据，占比待动态统计） |
| 3 | 是否开启 PSO 预加载 / 预编译？ | **有完整体系**。启动 GameFlow、关卡加载、后台预热三时机 + 全质量补齐 + Loading 回退保护 | `UGPFlow_PreCompilePSO`、`UDFMFlowPrecompilePSO`、`OnBeginLoadingPrecompilePSOMobile`、`pso.BackgroundWarm.Enable`、`PrecompileAll`、`IsVideoMPLoading Fallback ...` | 高（字符串 + 流程节点 + 日志文案） |
| 4 | PSO 缓存是否随包？ | **是**（ShaderPipelineCache game-content PSO 文件 + 哈希文件 + 版本标记） | `r.ShaderPipelineCache.GameFileMaskEnabled`、`ShaderPipelineCache.CacheFile`、`CompiledPSO_`、`VulkanPSO.cache`、`PSODoneVersion` | 中高（文件名/字段直接证实，pak 内清单不可读） |
| 5 | 具体哪些档位开启 / 默认值？ | **静态不可确认**。QCC 只到 DeviceLevel；PSO CVar 由 pak 内 PerfGear DataTable / ini 下发 | `Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`；QCC_500638030 无 PSO 字段 | 待动态验证 |

## 一、对象、方法与证据来源

| 层 | 对象 | 能确认什么 | 限制 |
|----|------|------------|------|
| 配置层 | APK `assets/`（`QCC_500638030` 10,446 B、`UE4CommandLine.txt` 40 B） | QCC 6 档设备分档（level 0-5，defLevel=4）、GPU 匹配规则；commandline 只有 uproject 路径 | QCC 内无任何 PSO 字段；APK assets 不含 PerfGear / Default*.ini |
| pak 层 | `assets/main.obb.png`（明文 ZIP 1.39 GB）→ 17 个 `pak-0-*` | 单一 `Android_ASTCClient` flavor；UE4 pak v11；`FPakInfo`（magic 0x5A6F12E1）位于尾部；压缩方法表含 Oodle | pak index + data 全加密（index 首字节非 0xFF）；`PakSelector` JSON 为 PSLM 加密封装；无法列出内部文件 |
| 代码层 | `libUE4.so`（561,598,448 B，ELF64 arm64，strip） | 解出 959 条 PSO 相关字符串 + 完整日志格式；类 / 枚举 / 函数命名；CVar 全表；文件产物名 | ASCII 逐字节 XOR 0x10，UTF-16 每 word XOR 0x1010；定制 RELR + 无 RTTI，静态无 xref；无法追到函数与默认值 |
| 公开资料 | GDC 2024 双端管线分享、GDC 2026 移动端最佳实践摘要、UE 4.27 PSO Caching on Android 文档 | 引擎基线 UE 4.24（部分回植 4.27 特性）；4.27 CVar 集合作为对照蓝本 | 非项目源码；具体参数未公开 |
| 运行时 | 之前 Civi 2 真机截屏 / logcat（34,832 行）/ 设置界面 | 6 画质档与 QCC level 一一对应；移动端设置没有 PC 的“重新预热着色器”按钮 | Shipping 裁掉 UE 日志，logcat 无 PSO 行；无 root / 不可调试 |

字符串解码方法：`libUE4.so` 的 ASCII 字符串逐字节 XOR 0x10；UTF-16（TEXT 宏）按 16-bit word 整体 XOR 0x1010。用已知明文 `r.MobileShadingPath` 验证后全量扫描，筛出 959 条 PSO 相关字符串，保存于 `D:\apk_download\DeltaForce\scripts_pso\pso_strings.txt`。

## 二、配置层：QCC → DeviceLevel → PerfGear → CVar

`assets/QCC_500638030`（OBB 内另有 `TApmDir/QCC_CN_Android`）是 10,446 字节 JSON：`version=202607291`、`classLevelNum=6`、`classLevelValues=[0..5]`、`defLevel=4`，内置 `filter-gpu` / `filter-model` / `filter-soc` 与 `gpu_vendor series` 兜底匹配。全文没有任何 `pso` 字段——它只回答“这台设备是第几档”，不回答“PSO 怎么开”。

PSO 开关走的是和 `r.MobileShadingPath` 同一条链路：GPU 型号 → QCC 命中 level → `EPerfGearQualityLevel` / `SetDeviceLevel` → 查 `AndroidDFMPerfGearSettings` DataTable → 逐条 `SetCVar`（`Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`）。因此 PerfGear 表有可能按档位置开/关 PSO 预编译与异步，但表在加密 pak 内，静态看不到值。

| CVar 家族 | 代表项 | 作用 |
|-----------|--------|------|
| 总控 / 缓存 | `r.ShaderPipelineCache.Enabled`、`StartupMode`、`GameFileMaskEnabled`、`CacheFile`、`pso.EnablePrecompiledPSOCacheFile`、`r.ProgramBinaryCache.RestartAndroidAfterPrecompile`、`r.Vulkan.PipelineCacheFromShaderPipelineCache` | 引擎级 ShaderPipelineCache 总开关、启动模式、game-content PSO 文件与 Android 二进制程序缓存 |
| 预编译时机 | `r.GameLaunch.EnableGameLaunchPreCompilePSO`、`PreCompilePSOLevel`、`EnablePreCompilePSOOnDownloading`；`pso.EnablePrecompileOnLoading`、`EnablePrecompileOnPreLoadMap`、`EnablePrecompileOnUseStreamingSetting`、`WarmPSOWhenLoadMap`、`WarmPSOInSafeHouse`、`UseNewMobileLoadingPrecompilePSO`、`SkipLoadMapPrecompileIfAllDone` | 启动 / 下载后 / 进图 / PreLoadMap / StreamingSetting / 安全屋等各时机开关 |
| 后台 / 批处理 | `pso.BackgroundWarm.Enable`、`CurrentQualityOnly`、`BatchSize`；`pso.PrecompileLowCPUMode`；`r.ShaderPipelineCache.BatchSize`、`BatchTime`、`PrecompileBatchSize`、`PrecompileBatchTime`、`BackgroundBatchSize`、`BackgroundBatchTime`、`BackgroundBatchTimeBudgetMs`、`PreCompileMask` | 批大小、批时间预算、后台低 CPU 模式 |
| 异步 / 线程 | `r.AsyncPipelineCompile`、`r.PreCompileAllowAsyncCompile`、`r.AuxRHI.Enable` / `Parallel` / `FlushMode`、`r.AuxRHI.WorkerPool.Enable` / `MinNum` / `MaxNum` / `Priority`、`r.AllowDispatchToAuxRHI`、`r.ShaderPipelineCache.AllowAuxRHIPreCompilePSO` / `AuxRHIInFlightLimit`、`pso.FilterAuxRHIDispatchedOnPrecompile`、`r.ForceRecentlyUseDrawCommandDispatchToRT`、`r.ContinueRecentlyUseDrawCommandNum`、`r.Vulkan.ForcePSOSingleThreaded` | 异步开关、AuxRHI 工作池并发与上限、最近使用 DrawCommand 派回 RT |
| 资源 / 跳过 | `r.PSOPrecompileInAndroidMemory`、`r.PSOPrecompileInAndroidOpenGLMemory`、`pso.AllowPSOCacheMoreThanMemory`、`pso.AllowPSOPrecompileSkip`、`AllowPSOPrecompileSkipComputeShader`、`pso.MaxPrecompilePSOPerLaunch`、`pso.DisableIOS4GDevicePrecompileOnLoading`、`pso.DisableSaveIfUnPrecompileFinished` | 内存门槛、单次启动最大 PSO 数、跳过策略 |
| 质量 / 全量 | `r.MaterialQualityLevel`、`r.ForcePrecompilePSOWithMaterialQualityLevel`、`pso.EnablePrecompileAllOtherQuality`、`DFMPSO.EnablePrecompileAllQuality` / `PrecompileQuality` / `EnableStartupPrecompileAll` / `EnableOpenWorld` / `EnableMatQuality` | 当前质量档与“把其余质量档补齐”的策略 |
| 持久化 / 上报 | `DFMPSO.AutoSave`、`AutoSaveTime`、`CheckProgressRate`、`Upload`、`MapName`、`IgnoreBranchID`、`EnableBranchLogPSO`、`r.PSOPrecompileAreaName` | 进度自动保存、分支/地图维度、APM 上报控制 |

> 上表是“存在且可配”的 CVar 全集（字符串直接证实），不是“全部已启用”。每个 CVar 的默认值与 PerfGear 按 DeviceLevel 覆盖后的最终值都在代码立即数 / 加密 pak 内，静态无法读取。

## 三、pak 与缓存产物层

包体仍为“单 flavor + 17 个加密 pak”：文件名形如 `pak-0-{0,1,2}-pakchunk{ID}-Android_ASTCClient.pak`，分布在首包、补丁批 0-1、补丁批 0-2 三组，合计约 1.13 GB。最大 chunk：chunk1（262 MB）、chunk20（217 MB）、chunk264（150 MB）、chunk71（124 MB）、chunk28（112 MB）。全部只有 `Android_ASTCClient` 这一个 shader platform，**没有按 PSO 或渲染管线拆出专用 flavor / chunk**。

抽出的两个小 pak（chunk288 36,643 B、chunk77 48,297 B）验证了格式：`FPakInfo` v11，magic `0x5A6F12E1` 在文件倒数 204 字节处，压缩方法表第一项 `Oodle`，index 偏移/长度正常（如 chunk288 index @0x8866 size 0x1F0），但 index 首字节不是标准未加密标记 0xFF，按 AES/自定义方案加密；`PakSelector` 的两个 JSON 只有 45/44 字节，以 `PSLM` 头加密。因此无法静态列出 pak 内部哪些资源是 PSO 数据、PerfGear 表在哪一 chunk。

随包 / 运行时 PSO 产物清单（代码字符串）：

| 产物 / 路径 | 相关字符串 | 作用 |
|-------------|------------|------|
| ShaderPipelineCache game content file | `r.ShaderPipelineCache.GameFileMaskEnabled`、`ShaderPipelineCache.CacheFile`、`Encountered a PSO entry %u that references unknown file ID: %s`、`pso.EnablePrecompiledPSOCacheFile` | PSO 描述表随包分发（按 file ID 索引条目），运行时按 GameUsageMask 选条目预编译 |
| `CompiledPSO_` 哈希文件 | `Load compiled PSO hashes (Number = %d) from file : %s`、`The compiled PSO hashes file %s (version %d) is incompatible with the current version %d.` | 已编译 PSO 哈希清单 + 版本兼容校验（自研 DFMPSO 增量缓存） |
| Vulkan pipeline cache 二进制 | `VulkanPSO.cache`、`VulkanPSO_`、`TempScanVulkanPSO_`、`savevulkanpsocacheonexit` | Vulkan 设备级 pipeline cache（PSO 二进制 blob） |
| 版本 / 进度标记 | `PSODoneVersion`、`PSOVersionStr`、`PSOVersionNeedUpdate`、`PSOCacheFileValid`、`SetPSODoneVersion`、`GetPSODoneVersion`、`UpdatePSOVersion` | 版本一换触发重热；进度与完成标记落盘 |
| 缓存路径 | `Cache PSOCache Path %s`、`ShaderPipelineCache.CacheFile`；PC 端 `Saved/PSOCache` / `UserSystemSettingHD.ini` 的 `PSODone` | 运行时缓存目录与完成标记 |

PC / 手游差异：PC 端设置里有“重新预热着色器”按钮、`Saved/PSOCache/GameVer_*` 目录和 `UserSystemSettingHD.ini` 的 `PSODone=<version>`；手游端设置界面（实机截屏）没有该按钮，说明移动端预热完全挂在启动 / 加载 / 后台的自动流程里，`PSODoneVersion` 这套版本标记两边共用。

## 四、代码层：双底座与生命周期

### 4.1 底座 A：回植的 UE4.27 `FShaderPipelineCache`

`libUE4.so` 中存在一整组 4.27 Android PSO Caching 痕迹：`FShaderPipelineCache::Initialize`、`FPipelineFileCache Begin saved NewEntries...`、`FVulkanPipelineStateCacheManager::OnShaderPipelineCacheOpened/PrecompilationComplete`，以及完整 CVar 群 `r.ShaderPipelineCache.Enabled` / `StartupMode` / `GameFileMaskEnabled` / `PrecompileBatchSize` / `PrecompileBatchTime` / `BackgroundBatchSize` / `BackgroundBatchTime` / `BackgroundBatchTimeBudgetMs` / `PreCompileMask` / `ReportPSO` / `SaveBoundPSOLog` / `SaveCurrentUsageMask` / `AsyncSavePSOCache` / `LazyLoadShadersWhenPSOCacheIsPresent` / `CompileUniqueShadersOnly` / `AllowAuxRHIPreCompilePSO` / `AuxRHIInFlightLimit` 等。其中 `r.ProgramBinaryCache.RestartAndroidAfterPrecompile` 是 UE 4.27 Android 文档标配项，基本可确定整块从 4.27 回植并继续魔改。

日志保留 game-content PSO 文件路径痕迹：`New ShaderPipelineCache GameUsageMask [%llu(%llx)=>%llu(%llx)], Enqueued %lld of %d tasks for precompile.`、`ShaderPipelineCache: GameUsageMask [%llu] precompile complete.`、`Encountered a new graphics PSO: %u` / `compute PSO`、`FShaderPipelineCache completed %u tasks in %.2fs`。

### 4.2 底座 B：自研 `DFMPSO` 插件

插件路径 `/Script/DFMPSO`，字符串含 `D:/Ma5Release_CN_Android_Release/DFMSource/Intermediate/Build/Android/DeltaForceClient/Inc/DFMPSO/MetaCode/DFMPSO.stub.init.cpp`，说明它编译进 Android Shipping 的 `DeltaForceClient` 目标。

| 类 / 模块 | 职责 | 代表方法 / 字段 |
|-----------|------|----------------|
| `FDFMPSOModule` | 插件模块生命周期 | `StartupModule` / `ShutdownModule` / `IDFMPSOModule` |
| `UDFMPSOCacheSystem` | PSO 缓存与预编译总控 | `Initialize` / `PrecompileAll` / `StartPrecompileInMaskStage` / `SetUsageMaskStage` / `EnterUsageMaskStage` / `OnGameFlowEnter` / `OnPreLoadMap` / `OnPostLoadMap` / `OnBeginLoadingPrecompilePSOMobile` / `OnEndLoadingPrecompilePSOMobile` / `StartBackgroundWarm` / `StopBackgroundWarm` / `StopPrecompile` / `PSOCacheFileValid` / `SaveProgressToIni` |
| `FDFMPSOWarmupDriver` | 后台 / 全质量预热驱动 | `StartWarmQuality` / `StartBackgroundWarm` / `PauseBackgroundWarm` / `BuildQualityQueue` / `OnPeriodicTick` / `AdvanceToNextWarmable` / `LoadProgressFromIni` / `WriteIniGuardAndDone` / `SaveOnExit` |
| `UDFMPSOAutomation` | 采集自动化驱动（Tickable） | `StartAutomationForFrontend` / `Characters` / `Effects` / `GameItems` / `OpenWorld` / `CreateNewLoadReq` / `OnOpenWorldProfileState` / `AutomationComplete` |
| `ADFPSOCollecterActor` | 场景内 PSO 采集 Actor | `BeginPSOCollect` / `OnCollectPSOData` / `OnEndPSOCollect` / `OnSpawnResourceActors` / `OnInitPSOCollecter` / `Tick` |
| `UGPFlow_PreCompilePSO` / `UDFMFlowPrecompilePSO` | 启动 / 切图 GameFlow 流程节点 | `Run` / `OnFlowStart` / `OnFlowProcessing` / `OnFlowFinish` / `CheckPrecompileProgress` / `GetTimeLimitSeconds` / `IsMainFlow` |
| `UDFMGameLaunchManager` | 启动期预编译决策与版本 | `ShouldPreCompilePSO` / `StartPreCompilePSO` / `CanPreCompilePSO` / `SetPSODoneVersion` / `PreCompileAll` |
| `UDFMGameGPMManager` | 上报 / 统计 | `UploadPSOToAPM` / `UploadPSOPreCompileToApm` / `OnPrecompileAllPSOFinish` |

| 枚举 | 取值 | 含义 |
|------|------|------|
| `EDFMPSOStage` | `None` / `START_UP` / `ENTER_MAP` / `ALL_CHARACTER` / `ALL_EFFECT` / `ALL_GAMEITEM` | 预编译阶段：启动、进图、全部角色/特效/道具 |
| `EPSOCachePrecompileState` | `Uninitialized` / `Precompiling` / `PrecompilingAll` / `PrecompilingAllBackground` / `PrecompiledAll` | 预编译状态机（含后台全量） |
| `EPSOPrecompileEvent` | `Start` / `StartInMatch` / `Finish` / `Skip` | 预编译事件打点 |
| `EPSOCollectState` | `NotStarted` / `WaitToSpawnResouceActors` / `SpawnResouceActors` / `CollectPSOData` / `Completed` / `Failed` / `End` | 离线采集状态机 |
| `EPSOCollectResourceCategory` | `Res_ParticleSystem` / `Res_SkeletalMesh` / `Res_StaticMesh` | 采集资源类别 |
| `EPSOSaveMode` | `BoundPSOsOnly` / `Incremental` / `SortedBoundPSOs` | PSO 保存模式 |

### 4.3 生命周期流程

1. **离线采集**：`ADFPSOCollecterActor` 按 `EPSOCollectResourceCategory` 生成静态网格/骨骼网格/粒子资源，执行破坏/特效预热（`StartBreakAllDestruction`、`StartPlayAllParticle`、`WarmDynamicFX`）；`UDFMPSOAutomation` 按 Frontend/Characters/Effects/GameItems/OpenWorld 场景批量驱动 `CreateNewLoadReq`。
2. **生成 UsageMask**：每个采集场景按 `PSOProfileArea`（`InitAreaInfo(AreaID, AreaName, ...)`）和阶段（`EDFMPSOStage`）汇总成 `GameUsageMask`；状态由 `EPSOCachePrecompileState` 与 `EPSOPrecompileEvent` 跟踪。
3. **打包缓存**：PSO 描述/game content file（`GameFileMaskEnabled` / `ShaderPipelineCache.CacheFile`）、`CompiledPSO_` 哈希、`PSODoneVersion`、Vulkan cache 等随包或随首启落盘；`r.ProgramBinaryCache.RestartAndroidAfterPrecompile` 控制 Android 预编译后重启策略。
4. **启动**：`UDFMGameLaunchManager::ShouldPreCompilePSO` / `StartPreCompilePSO`（受 `r.GameLaunch.EnableGameLaunchPreCompilePSO`、`PreCompilePSOLevel` 控制）；`UGPFlow_PreCompilePSO` / `UDFMFlowPrecompilePSO` 作为 `EGameFlowStageType::PrecompilePSO` 流程节点运行，移动端带 `mobile timeout after %.3f seconds`（超时按成功结束），定时 `CheckPrecompileProgress`。
5. **进图 / 加载**：`OnBeginLoadingPrecompilePSOMobile`、`OnBeginLoadingMapPrecompilePSOHD`、`OnBeginMPLoadingPrecompilePSO`、`OnBeginSOLLoadingPrecompilePSO` 在 PreLoadMap/PostLoadMap 周期触发；受 `CanPreCompilePSOInLoading`、`pso.EnablePrecompileOnLoading`、`pso.EnablePrecompileOnPreLoadMap`、`pso.WarmPSOWhenLoadMap`、`pso.UseNewMobileLoadingPrecompilePSO` 控制；未完成时走 `IsVideoMPLoading Fallback to legacy loading for incomplete PSO precompile, Map: %s`。
6. **后台预热**：`FDFMPSOWarmupDriver` 在进入对局后按 `pso.BackgroundWarm.Enable` / `CurrentQualityOnly` / `BatchSize`、`pso.PrecompileLowCPUMode`、`r.ShaderPipelineCache.BackgroundBatchTimeBudgetMs` 跑批处理；`PrecompileAll` / `StartPrecompileAllOtherQuality` 补齐其它质量档（`r.MaterialQualityLevel`、`r.ForcePrecompilePSOWithMaterialQualityLevel`）。
7. **运行期创建**：未命中 PSO 走 `GetAndOrCreateGraphicsPipelineState`，按 `DoAsyncCompile` / `AuxCompileAllowed` / `bDisallowAuxRHI` 分流到 AuxRHI/Task 异步或 RT/RHI 同步（详见第五节）。
8. **落盘 / 上报**：退出前 `SaveProgressToIni` / `WriteIniGuardAndDone` / `Engine is exiting, saving PSO cache...`；`DFMPSO.AutoSave` 定时保存；`UpdatePSOVersion` / `PSOVersionNeedUpdate` 判断是否重热；`UploadPSOToAPM` / `UploadPSOPreCompileToApm` 与 `OnGfxStatsUpdate: Hit / Precompiled / Total` 上报命中和预编译量。

## 五、异步 / 同步分流专题

`r.AsyncPipelineCompile` 上游语义：0=同步、1=全部异步（默认）、2=仅 precompile 异步、3=仅非 precompile 异步；三角洲另加 `r.PreCompileAllowAsyncCompile` 单独控制预热阶段是否异步。但实际创建位置不止一条：

- **四条创建路径并存**：`PSO_CreateInAuxiliaryRHI`、`PSO_CreateInTask`、`PSO_CreateInRHI`、`PSO_CreateInRT`（另有 `PSO_Unknow`）。如果所有 PSO 都在异步线程构建，不会保留 RT/RHI 两条同步统计桶。
- **AuxRHI 是有门控的工作池**：`r.AllowDispatchToAuxRHI`、`r.AuxRHI.Enable`、`r.AuxRHI.Parallel`、`r.AuxRHI.FlushMode`、`r.AuxRHI.WorkerPool.Enable/MinNum/MaxNum/Priority`、`pso.FilterAuxRHIDispatchedOnPrecompile`、`r.ShaderPipelineCache.AllowAuxRHIPreCompilePSO`、`AuxRHIInFlightLimit`；按 pass 有 `r.Shadow.UseAuxRHI` / `r.VT.UseAuxRHI`，按模块有 `ModularWeapon.mesh.WeaponDisableAuxRHIFPP`。
- **热路径强制同步**：`r.ForceRecentlyUseDrawCommandDispatchToRT` 与 `r.ContinueRecentlyUseDrawCommandNum`（日志字段 `RecentlyUseDrawCommand:%d`）说明最近使用过的 DrawCommand 对应 PSO 会被派回 RT 创建；`bDisallowAuxRHI` / `IsDisallowAuxRHI` / `AuxCompileAllowed` / `InitDisallowAuxRHI` 是调用点禁用条件。
- **等待与降级**：`FlushAuxiliaryRHIThread`、`FRHICommandListBase::WaitForPreCompileAsyncTasks`、`r.Vulkan.ForcePSOSingleThreaded`、`r.SkipDrawOnPSOPrecaching`、`r.IgnoreDrawWhenPSOCreateFails` 处理同步等待、调试降级和缺 PSO 时的绘制策略。

**一句话回答“全异步还是部分”**：预加载/预热批处理以异步为主；运行期通用 PSO 也默认尝试异步，但最近使用/高频 DrawCommand、AuxRHI 被禁用或满载的 pass/模块、必须立即使用的场景会走 RT/RHI 同步创建。所以是 **“异步优先 + 同步兜底”**，不是字面意义的全部 PSO 异步。实际异步占比需动态看 `PSO_CreateIn*` 计数。

## 六、设计要点与可借鉴处

- **UsageMask 三维（阶段 × 区域 × 质量）**：`EDFMPSOStage` 阶段推进 + AreaID/AreaName 区域掩码 + MaterialQualityLevel 质量级，支持增量/后台补齐，避免首启一次卡太久。
- **三时机 + 超时保护**：启动 GameFlow 节点（移动端 timeout 按成功）、进图 Loading、对局后台预热；加载期预编译不完整时退回 legacy loading。
- **AuxRHI 独立工作池 + 多层门控**：把 PSO 创建从渲染线程剥离到独立 worker pool，配 `Parallel`、`FlushMode`、`InFlightLimit`、按 pass/模块开关和 `PrecompileLowCPUMode`，同时用“最近使用 DrawCommand → RT”避免异步延迟反噬热路径。
- **版本化缓存 + 断点续热 + APM 闭环**：`PSODoneVersion` / `PSOVersionNeedUpdate` / `SaveProgressToIni` / `DFMPSO.AutoSave` 负责更新后重热与容错；`UploadPSOToAPM` + `OnGfxStatsUpdate` 把命中率、预编译量回传形成线上观测。
- **离线采集自动化**：`ADFPSOCollecterActor` + `UDFMPSOAutomation` 把场景/角色/特效/道具的 PSO 收集做成可遍历流程，是 UsageMask 覆盖全量场景数据的前提。

## 七、关键证据清单（节选）

全量 959 条见 `D:\apk_download\DeltaForce\scripts_pso\pso_strings.txt`。偏移为文件内字节偏移；W = UTF-16（word XOR 0x1010），A = ASCII（byte XOR 0x10）。

| 字符串 | 偏移 | 说明 |
|--------|------|------|
| `r.AsyncPipelineCompile` | W @0x3114e1e | 异步 PSO 编译总开关 |
| `r.PreCompileAllowAsyncCompile` | W @0x36b3ae4 | 三角洲增加的预热期异步开关 |
| `r.DFPSOTaskScheduler` | W @0x36fd246 | 自研 PSO Task 调度器 |
| `r.CreatePSOTaskScheduler` / `r.DFRunPSOTaskScheduler` | W @0x32740fc / 0x31f150a | 调度器创建/运行开关 |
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
| `pso.BackgroundWarm.Enable` | W @0x2ef2028 | 后台预热开关 |
| `pso.BackgroundWarm.CurrentQualityOnly` / `BatchSize` | W @0x3477d2e / 0x3370924 | 后台仅当前质量 / 批大小 |
| `pso.PrecompileLowCPUMode` | W @0x2b9749c | 低 CPU 预热模式 |
| `r.ShaderPipelineCache.BackgroundBatchTimeBudgetMs` | W @0x2b97438 | 后台批处理时间预算 |
| `r.GameLaunch.EnableGameLaunchPreCompilePSO` | W @0x2ad287a | 启动期预编译开关 |
| `r.GameLaunch.PreCompilePSOLevel` | W @0x2bd1fce | 启动预编译级别 |
| `r.PSOPrecompileInAndroidMemory` | W @0x365f50a | Android 内存内 PSO 预编译 |
| `r.MaterialQualityLevel` / `r.ForcePrecompilePSOWithMaterialQualityLevel` | W @0x2d6e14c / 0x367d92e | 质量档与按质量强制预编译 |
| `UGPFlow_PreCompilePSO::Run` / `UDFMFlowPrecompilePSO` | A @0x167d1f8 / W @0x30d1ff8 | 启动/流程预编译节点 |
| `EGameFlowStageType::PrecompilePSO` | A @0x1d03327 | GameFlow 阶段类型 |
| `OnBeginLoadingPrecompilePSOMobile` | W @0x29ef0e0 / A @0x17f771c | 移动端加载预编译入口 |
| `OnBeginLoadingMapPrecompilePSOHD` | A @0x1d6bbe8 | HD 地图加载预编译 |
| `OnBeginMPLoadingPrecompilePSO` / `SOLLoading` | W @0x2dedc42 / 0x2b51ad2 | MP / SOL 加载预编译 |
| `CompiledPSO_` / `VulkanPSO.cache` / `TempScanVulkanPSO_` | W @0x33187fa / 0x391871c / 0x371fbf6 | PSO 缓存产物名 |
| `PSODoneVersion` | W @0x2c4f420 / A @0x1c12efc | 预热完成版本标记 |
| `ShaderPipelineCache.CacheFile` | W @0x2d95280 | ShaderPipelineCache 缓存文件名配置 |
| `SaveProgressToIni` / `WriteIniGuardAndDone` | A @0x16ba1d3 / 0x1cd188e | 进度落盘 / 完成标记 |
| `UploadPSOToAPM` / `UploadPSOPreCompileToApm` | W @0x2aeb088 / A @0x17f44ca | APM 上报 |
| `ADFPSOCollecterActor::BeginPSOCollect` | W @0x2deddd8 / A @0x17f785d | 离线采集入口 |
| `UDFMPSOAutomation::StartAutomationForOpenWorld` | A @0x1b9c470 | 自动化打开世界采集 |
| `FDFMPSOWarmupDriver::StartBackgroundWarm` | A @0x1f3f30e | 后台预热驱动入口 |
| `UDFMPSOCacheSystem::StartPrecompileInMaskStage` | A @0x24bab03 | 按 mask 阶段开始预编译 |

## 八、未确认项与动态验证方案

| 未确认项 | 原因 | 如何确认 |
|----------|------|----------|
| PerfGear DataTable 中每个 DeviceLevel 的 PSO CVar 值 | DataTable 在加密 pak 内，静态不可读；QCC 不含 PSO 字段 | 运行时读取 CVar（非 Shipping 包开 console / 日志 LogDFMPSO / hook GConfig）；或 dump 进程内 CVar 表 |
| PSO 描述/game-content file 位于 17 个 pak 的哪些 chunk | pak index + data 加密，PakSelector 映射 PSLM 加密 | 运行时 hook `FPakFile::Initialize` 拿注册 key 后解 index；或导出资源清单比对 |
| 实际异步 / 同步比例 | 取决于运行期 PSO 种类、DrawCommand 复用、AuxRHI 队列与门控 | 抓 `PSO_CreateInRT/RHI/Task/AuxiliaryRHI` 统计，或 profile `GetAndOrCreateGraphicsPipelineState` 的 `DoAsyncCompile` 分支 |
| 最近使用 DrawCommand 的判定窗口实际值 | 代码立即数 / 加密 ini 不可读 | 运行时回读 `r.ContinueRecentlyUseDrawCommandNum` |
| 移动端是否所有质量档都开全量预编译 | 受 `DFMPSO.EnablePrecompileAllQuality`、`pso.EnablePrecompileAllOtherQuality`、`r.MaterialQualityLevel` 等控制 | 切换画质档观察 `PrecompileAll PerfGearQualityLevel` 日志或统计 |

动态验证最小闭环：安装同一 APK 后跑一局，检查 `/sdcard/Android/data/com.tencent.tmgp.dfm/files/` 下是否生成 `CompiledPSO_*`、`PSOCache` 进度 ini、`VulkanPSO.cache`；用非 Shipping / 打开 `LogDFMPSO`、`LogPSOCacheSys`、`LogPSOWarmupDriver` 抓 `[PrecompilePSO] OnFlowStart/OnFlowFinish`、`PSO CompilationComplete on stage: START_UP`、`IsVideoMPLoading Fallback ...` 等日志；再统计 `PSO_CreateIn*` 与 `OnGfxStatsUpdate: Hit/Precompiled/Total`。
