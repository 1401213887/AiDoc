# S1Game 移动端超分接入 — 仲裁器预设表 · 机型分档 · 能力降级

对象：S1Game 移动端（UE 5.5 / Android Vulkan）接入的四套超分 SGSR / ArmASR / ANF / NSS，外加引擎 TAAU。核心是一条配置 `r.Mobile.Upscaler` 选中「预设」，预设把 Upsampling / ScreenPercentage / 插件参数 / AA 打包成组，仲裁器整组应用与还原，并按机型档位自动挑。

当前默认行为：**Adreno 8xx → ANF50，其余 Android_High → TAAU50，Low / Mid 不接管**。8 个 CL 已入库（1321139 / 1321144 / 1321145 / 1321146 / 1321149 / 1321150 / 1321152 / 1321186）。


## ① 核心结论与操作指南

**一句话结论**：超分不再靠手改一堆 CVar 来切，而是一条配置——`r.Mobile.Upscaler` 选中一个「预设」，预设里把 Upsampling / ScreenPercentage / 插件参数 / AA 打包成一组，仲裁器整组应用、整组还原，并按机型档位自动挑。

当前 S1Game 已入库的默认行为：**Adreno 8xx 走 ANF50，其余 Android_High 走 TAAU50，Low / Mid 不接管（维持原状）**。


### 要开某种超分，三种做法

| 场景 | 做法 | 生效条件 |
|---|---|---|
| 临时验证某个方案 | 控制台发 `r.Mobile.Upscaler <Id>` 1=SGSR50 2=ASR50 3=ANF50 5=TAAU50 0=TAA100 | 包内有仲裁器；立即生效，不重打包 |
| 让某档永久用某个方案 | 改 `S1Game/Config/DefaultUpscalerArbiter.ini` 的 `+TierPresets` | 重新 cook 出包（ini 进 pak） |
| 给原本不开超分的档开 | 同上，再加 `[Android_X DeviceProfile]` 的 `r.MobileContentScaleFactor` | 重新 cook 出包 |

> `r.MobileContentScaleFactor` 不在仲裁器管辖范围：它只在建窗时读一次（`AndroidWindowUtils.h:111-122`），只能留在 DeviceProfile。想开超分就得同时把输出分辨率提上去，否则是“720p 再渲染 50%”，画质没有意义。

```ini
# 例：让 High 档改用 SGSR
+TierPresets=(Tier="Android_High",PresetId=1)

# 例：给 Mid 开超分（需同时改 DeviceProfile 的 CSF）
+TierPresets=(Tier="Android_Mid",PresetId=1)
```


## ② 仲裁器架构：预设表 · 档位匹配 · 能力降级

**这一节回答**：一条配置是怎么从 DeviceProfile 一路走到实际 CVar 的，以及中途可能在哪里降级。


**图 1 · 启动到生效：一条配置驱动整条链路**

```
DeviceProfile(Android_Adreno8xx_Vulkan)
  → 档位 Tier(沿父链上溯找到 Android_Adreno8xx)
  → 预设 Preset(TierPresets 查表: 8xx → PresetId=3)
  → 可用性检查(插件编入 / Vulkan / ANF 矩阵核心)
  → 整组写 CVar(先切插件, 再按 ini 顺序写)
  → 渲染生效(降级时改走 TAAU50)
```


### 数据结构

两个结构体撑起全部配置（`UpscalerArbiterSettings.h:15`、`UpscalerArbiterSettings.h:41`）：

| 字段 | 类型 | 含义 |
|---|---|---|
| `FUpscalerPreset::Id` | int32 | `r.Mobile.Upscaler` 等于该值时选中本预设 |
| `FUpscalerPreset::Plugin` | int32 | 互斥启用的插件：0=无 1=SGSR 2=ASR 3=ANF 4=NSS |
| `FUpscalerPreset::bRequiresVulkan` | bool | ANF / NSS 为 true，非 Vulkan 平台自动降级 |
| `FUpscalerPreset::CVars` | TArray&lt;FString&gt; | "CVar=Value" 列表，**按书写顺序**写入 |
| `FUpscalerTierPreset::Tier` | FString | DeviceProfile 名，如 `Android_Adreno8xx` |
| `FUpscalerTierPreset::PresetId` | int32 | 该档位使用的预设 |
| `FallbackPresets` | TArray&lt;int32&gt; | 选中预设不可用时按序尝试 |


### 档位匹配：沿 DeviceProfile 父链上溯

从激活的 DeviceProfile 开始，逐级往父档走，第一个出现在 `TierPresets` 里的名字胜出（`UpscalerArbiterModule.cpp:79`，父链接口见 `DeviceProfile.h:106`）。

以 Adreno 850 为例：`Android_Adreno8xx_Vulkan` → `Android_Adreno8xx` → `Android_High`。配置里同时有 8xx 和 High 两行，8xx 更近所以先命中，不会掉到 High 的 TAAU。


### 应用顺序：顺序错了会被插件回调覆盖


**图 2 · 一次切换的写入顺序**

1. 快照 Baseline —— 记录所有预设涉及过的 CVar 的初始值（只记一次）
2. 切插件开关 —— 先关旧插件、开新插件
3. ANF 硬件校验 —— 仅当预设是 ANF，查 `IsSrTechniqueSupported()`
4. 还原非本预设项 —— 把本预设没有的接管项写回 Baseline
5. 按 ini 顺序写预设项 —— `TemporalAA.Upsampling` → `ScreenPercentage` → 插件参数 → `AntiAliasing`

五步是硬的，不能换序（`UpscalerArbiterModule.cpp:196` 起）：

1. **快照 Baseline**：所有预设里出现过的 CVar，第一次被接管前记下原值。
2. **切插件开关**：关旧开新。SGSR / NSS 关闭时会把 `r.ScreenPercentage` 还原成它开启时的快照（`SGSRTU.cpp:601`），所以这一步必须最先。
3. **ANF 硬件校验**：仅当预设是 ANF。backend 只在 `r.ANF.Enabled=1` 之后才按需创建（`ANFConfig.cpp:410`），提前查必然是 false。
4. **还原非本预设项**：本预设有、上一个是另一个方案的 CVar（如 SGSR 的 Quality），写回 Baseline。
5. **按 ini 书写顺序写预设项**：SGSR 的 Quality 回调会改写 SP（`SGSRTU.cpp:593-598`），两者顺序必须可控且数值一致。


### 可用性检查与降级


**图 3 · 可用性检查与降级（三道门）**

- 门 1：插件已编入？（查 Enable CVar 是否存在）→ 否 → 沿 FallbackPresets 降级
- 门 2：需要 Vulkan 且当前是 Vulkan？→ 否 → 降级
- 门 3：预设是 ANF 且硬件支持？→ 否 → 改走降级预设（TAAU50 → TAA100）
- 全过 → 整组应用；全部不可用 → 无预设（曾接管过则还原 Baseline，从未接管则完全不碰）

三道门依次是：插件是否编入（查 Enable CVar 是否存在）、是否需要且具备 Vulkan、是否 ANF 且硬件支持（`ANFBackend.h:151`）。任一不过就沿 `FallbackPresets` 往下找，日志写明降级原因。

> **ANF 那一道是必须的**：只有 Vulkan 不代表有矩阵核心。没有这道门，不支持的机型会拿到 `r.ANF.Enabled=1` 然后静默不工作——SP=50 却没有任何超分，画质比 TAAU 还差，日志里也看不出异常。


## ③ 机型分档与超分选型

**这一节回答**：哪些机型落哪档、每档用什么超分，以及为什么。


**图 4 · 机型 → 档位 → 预设**

（机型 → 档位 → 预设的完整对应见下方「机型分档」表）

分档链路要**合并引擎和项目两层 ini** 才看得全：引擎 `BaseDeviceProfiles.ini` 的匹配规则给出基础档位，项目 `DefaultDeviceProfiles.ini` 用 `BaseProfileName` 覆盖。

| 芯片 | GPU | 命中 profile → 父链 | 档位 | 预设 |
|---|---|---|---|---|
| 845 / 855 | Adreno 630 / 640 | Android_Adreno6xx_Vulkan_LowDriver → Android_Low | Low | 不接管 |
| 865 | Adreno 650 | Android_Adreno65x_Vulkan → Android_Adreno65x → Android_Mid | Mid | 不接管 |
| 888 | Adreno 660 | Android_Adreno66x_Vulkan → Android_Adreno66x → Android_High | High | TAAU50 |
| 8 Gen 1 | Adreno 730 | Android_Adreno73x_Vulkan → Android_Adreno73x → Android_High | High | TAAU50 |
| 8 Gen 2 / 3 | Adreno 740 / 750 | Android_Adreno7xx_Vulkan → Android_Adreno7xx → Android_High | High | TAAU50 |
| 8 Elite 及以后 | Adreno 8xx | Android_Adreno8xx_Vulkan → Android_Adreno8xx | 8xx | ANF50 |

> 865 落 Mid **不在项目 ini 里**：`Android_Adreno65x` 的 `BaseProfileName=Android_Mid` 定义在引擎 `BaseDeviceProfiles.ini`，项目 ini 里唯一提到 Mid 的规则是注释掉的。只 grep 项目 ini 会误判“Mid 没有机型”。

同一台设备在不同工程档位可能不同：S1Game 把 `Android_Adreno73x` 覆盖成 High，BulletTest 没有自己的 DeviceProfiles、用引擎默认，12S（Adreno 730）就落在 Mid。所以档位映射必须按各工程自己的配置写，不能跨工程照搬。


### 选型依据

| 方案 | 静态画质 Laplacian | GPU Time（40 次均值） | 结论 |
|---|---|---|---|
| ANF 50% | **591.6（+58%）** | 7.93 ms | 画质最好；需矩阵核心，只给 8xx |
| SGSR 50% | 343.6（−8.2%） | **7.28 ms** | 画质接近原生、成本最低；空间上采样 |
| TAAU 50% | 289.2（−22.7%） | 7.49 ms | 无硬件门槛，作为全高档兜底 |
| ASR 50% | 213.3（−43%） | 7.92 ms | 两头不占优，未启用 |

数据来自荣耀 BRM-AN00（Adreno 850）大厅固定机位，口径与完整对比见《S1Game-移动端超分四方案对比》。


## ④ 真机验证记录

**这一节回答**：这套逻辑在真机上到底验过哪些、结果如何。测试机小米 12S（Adreno 730，不支持 ANF）。

| 用例 | 期望 | 实测 |
|---|---|---|
| 启动按档位自动选 | 命中 Android_Mid | `preset -> 1 (SGSR50) via tier Android_Mid, 3 cvar(s) changed` |
| 档位未匹配 | 不接管任何 CVar | `no tier match, leaving settings untouched` |
| 控制台指定 Id | 整组应用 | `SGSR.Enabled/SP/Quality/AA` 全部 `LastSetBy: Code` |
| 切到另一预设 | 插件参数还原 | `SGSR.Quality 3→1`（回到接管前值），SGSR 关闭 |
| ANF 在无矩阵核心机型 | 降级 | `ANF not supported by this GPU, fallback to 5 (TAAU50)` |
| 无效 Id=99 | 走降级链 | `Preset 99 not found` → `fallback from 99` |
| 回 -1 | 还原 Baseline | `SP 50→100`、`Upsampling→0`、插件全关 |
| 插件真实渲染 | 画面有超分 | 截图 OSD：`SGSR - Upscale 808x360 -> 1616x720` |

有一条实测细节值得记：从 SGSR50 切到 TAAU50 时报 `3 cvar(s) changed` 而不是 2，因为 SGSR 关闭回调先把 SP 还原成 100，仲裁器再写回 50。这正是“先切插件、后写 CVar”顺序必要性的现场证据。


## ⑤ 关键约束：Upsampling / AA / CSF 三者关系

**这一节回答**：为什么切方案时这几个参数必须一起动，单独改会出什么问题。

| 约束 | 规则 | 违反后果 |
|---|---|---|
| Upsampling vs 上采样器类型 | SGSR（空间）要 0；ASR / ANF / NSS / TAAU（时间）要 1 | 设错：插件根本不注册，画质暴跌 −85% |
| AA method vs 时间超分 | 时间超分要求 `r.Mobile.AntiAliasing=2`（TAA） | AA=FXAA 时 `PrimaryScreenPercentageMethod` 不进 TemporalUpscale，插件不被调用 |
| CSF vs 生效时机 | `r.MobileContentScaleFactor` 只在建窗读一次 | 运行时改无效；仲裁器不接管它 |
| CVar 优先级 | 仲裁器用 `SetByCode`，高于 DeviceProfile / Scalability | 同一 CVar 不能两边都写，否则 DP 侧改动静默失效 |

AA 进入 TemporalUpscale 的判定在 `SceneView.cpp:1028`：`AntiAliasingMethod == AAM_TemporalAA && r.TemporalAA.Upsampling != 0` 才置 `TemporalUpscale`。

**AA 已纳入预设**：6 个预设都写 `r.Mobile.AntiAliasing=2`，保证切方案时 AA 状态确定、各方案同一基准可对比。代价是它用 `SetByCode` 压过 scalability 的画质设置项——High 档玩家在设置里调抗锯齿会失效。


### 关于 Gen4TAA

`r.Mobile.SupportsGen4TAA` 曾被显式写进 `DefaultEngine.ini`，后来确认是冗余并已移除（提交 1321186）。它的引擎默认值就是 1（`ConsoleManager.cpp:4462`），且 `SupportsGen4TAA()` 运行时直接读 CVar 当前值（`RenderUtils.cpp:830`）。

对低配没有影响：低配 `sg.FirstLaunchQuality=0` → `r.Mobile.AntiAliasing=0`，完全不走 TAA 分支（`SceneView.cpp:1028` 的前置条件就不满足）；velocity 也只是“允许”渲染，还要过 `bNeedsVelocity`（`VelocityRendering.cpp:280`）。


## ⑥ 配置项速查


### `S1Game/Config/DefaultUpscalerArbiter.ini`

```ini
; 预设：Id = r.Mobile.Upscaler 取值；Plugin: 0=无 1=SGSR 2=ASR 3=ANF 4=NSS
+Presets=(Id=0,Name="TAA100",Plugin=0,CVars=("r.TemporalAA.Upsampling=0","r.ScreenPercentage=100","r.Mobile.AntiAliasing=2"))
+Presets=(Id=1,Name="SGSR50",Plugin=1,CVars=("r.TemporalAA.Upsampling=0","r.ScreenPercentage=50","r.SGSR.Quality=3","r.Mobile.AntiAliasing=2"))
+Presets=(Id=2,Name="ASR50",Plugin=2,CVars=("r.TemporalAA.Upsampling=1","r.ScreenPercentage=50","r.ArmASR.ShaderQuality=1","r.Mobile.AntiAliasing=2"))
+Presets=(Id=3,Name="ANF50",Plugin=3,bRequiresVulkan=True,CVars=("r.TemporalAA.Upsampling=1","r.ScreenPercentage=50","r.Mobile.AntiAliasing=2"))
+Presets=(Id=4,Name="NSS50",Plugin=4,bRequiresVulkan=True,CVars=("r.TemporalAA.Upsampling=1","r.ScreenPercentage=50","r.Mobile.AntiAliasing=2"))
+Presets=(Id=5,Name="TAAU50",Plugin=0,CVars=("r.TemporalAA.Upsampling=1","r.ScreenPercentage=50","r.Mobile.AntiAliasing=2"))

; 档位 -> 预设（激活 profile 沿父链逐级查，先命中者胜）
+TierPresets=(Tier="Android_Adreno8xx",PresetId=3)
+TierPresets=(Tier="Android_High",PresetId=5)
;+TierPresets=(Tier="Android_Mid",PresetId=1)
;+TierPresets=(Tier="Android_Low",PresetId=1)

; 不可用时的降级顺序
+FallbackPresets=5
+FallbackPresets=0
```

该 ini 由插件按同名 config 分支读取（`ConfigHierarchy.h:62`），不需要写进 `DefaultEngine.ini`。项目里已有同样用法：`DefaultStackfulCoro.ini`、`DefaultGenericSkillRuntime.ini`。


### DeviceProfile 侧（仲裁器管不了的部分）

| 档位 | `r.MobileContentScaleFactor` | 3D 输出 | 说明 |
|---|---|---|---|
| Android_Low | 0.75 | 1212×540 | 由系统放大到屏幕 |
| Android_Mid | 未设置（默认 1.0） | 1616×720 | 若要开超分需提高 |
| Android_High | 1.5 | 2136×1080 | 配合 50% 渲染即 1068×540 → 2136×1080 |


## ⑦ 已知问题与技术债

| 问题 | 影响 | 建议 |
|---|---|---|
| ANF 只验证了“不支持→降级” | 8xx 上“正常启用 ANF”未在真机确认 | 有 8 Elite 设备时发 `r.Mobile.Upscaler 3` 核对日志与画面 |
| AA / SP 压过 scalability | High 档玩家调画质设置无效 | 开画质设置界面时需移出这两项，或加让位开关 |
| `Android_High` 里仍留着 `r.TemporalAA.Upsampling=1` / `r.ScreenPercentage=50` | 同一 CVar 两个 owner，改预设时易误判 | 删掉，让 DP 只管 CSF 与 AA 质量档 |
| `UpscalerArbiter.Build.cs` 硬依赖 `ANFAPI` | 禁 ANF 插件的分支会编译失败 | 摘依赖时同步删 ini 里的 ANF 预设 |
| 仲裁器不管 `r.SGSR.Method` | 运行期若改 Method 会连带改 AA，且不还原 | 若用 SGSR TU 模式需把 Method 纳入预设 |


## ⑧ 提交记录

| 提交号 | 内容 | 文件数 |
|---|---|---|
| 1321139 | SGSR 插件 + EyeAdaptation 平台限制放开 | 56 |
| 1321144 | ArmASR 插件 | 74 |
| 1321145 | 引擎 patch（Vulkan / Slate / Renderer 支撑） | 8 |
| 1321146 | ANF 插件 | 47 |
| 1321149 | NG 插件（NSS / NFRU，含预编译 SDK） | 470 |
| 1321150 | UpscalerArbiter + DefaultUpscalerArbiter.ini | 6 |
| 1321152 | S1Game 接入（uproject 启用 5 个插件） | 2 |
| 1321186 | 移除冗余的 Gen4TAA 声明 | 1 |

提交顺序的约束：插件本体先于启用它们的 uproject，否则 sync 到该 CL 会加载不到插件；UpscalerArbiter 依赖 ANFAPI，必须排在 ANF 之后；引擎 patch 排在 ANF 之前。


## ⑨ 相关文档

- 《S1Game-移动端超分四方案对比-画质与GPU耗时》—— 静态画质与 GPU 耗时的完整对比数据
- 《UE-Android-stat-unit-GPU-Time-校准-帧率耦合与CmdBuffer计时》—— GPU Time 指标本身的校准方法

源码位置：`UE5EA/Engine/Plugins/UpscalerArbiter/Source/UpscalerArbiter/Private/UpscalerArbiterModule.cpp`、`UE5EA/Engine/Plugins/UpscalerArbiter/Source/UpscalerArbiter/Public/UpscalerArbiterSettings.h`
