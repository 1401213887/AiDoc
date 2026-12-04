# 低端机 + 低画质：r.StaticMeshLODDistanceScale = 1.5（代码实现）

> 工作区：`F:\GR_Release_F`（UE5EA + S1Game，已含 CL 1305213 的画质分组钳制）
> 来源方案：`低端机低视距档-StaticMeshLODDistanceScale-1.5-代码实现.md`（原按 `ViewDistanceQuality == 0` 判定）
> 本次修正：**判定口径从"低视距"改为"低画质"**。状态：代码已改完，**未编译、未提交**。

---

## 1. 为什么要改判定

原方案判 `GAppliedViewDistanceQuality == 0`，这是**视距档**，不是**画质档**。两者在项目里是两件事：

| 概念 | 项目里的落点 | 玩家的可操作性 |
|---|---|---|
| 画质（设置界面的"低/中/高/极致"） | `UGameUserSettings::SetOverallScalabilityLevel(0..4)` | 整体切换，`sg.*Quality` 全组同步 |
| 视距 | `sg.ViewDistanceQuality`，可单独调 | 独立滑块 |

按视距判会出两个错：
- 玩家选**低画质**但把视距拉到中/高 → 不触发，白改；
- 玩家选**高画质**但把视距拉到低 → 平白把 LOD 提前，画质无谓下降。

所以判定必须落在"画质档"上。

### 1.1 项目里"低画质"的官方定义（挖到的链路）

```
UGenericUserSetting_Engine::SetRenderingQuality()        GenericUserSetting_Engine.cpp:579
        └─ GEngine->GetGameUserSettings()->SetOverallScalabilityLevel(Clamped)
                └─ ApplySettings() → Scalability::SetQualityLevels(ScalabilityQuality)

UGenericUserSetting_Engine::GetRenderingQuality()        GenericUserSetting_Engine.cpp:1027
        └─ GEngine->GetGameUserSettings()->GetOverallScalabilityLevel()
```

`GetOverallScalabilityLevel()` 走的是项目改过的 `FQualityLevels::GetSingleQualityLevel()`（Scalability.cpp:1668），Windows 分支还带 Nanite 匹配判断：

```cpp
if ((Target > 2 && bNaniteEnabled == true) || (Target <= 2) && (bNaniteEnabled == false))
    return Target;      // 档位与 Nanite 开关匹配，返回 0..4
else
    return -1;          // 自定义
```

即：**画质档 = 0 就是"低画质"**，与视距无关。这是设置界面自己的读法，直接复用，不另造口径。

---

## 2. 判定实现（两级）

挂在 `Scalability.cpp` 内部：

```cpp
static bool IsLowRenderingQualityForStaticMeshLODScale()
{
#if PLATFORM_WINDOWS
	if (GEngine)
	{
		if (const UGameUserSettings* GameUserSettings = GEngine->GetGameUserSettings())
		{
			const int32 OverallQualityLevel = GameUserSettings->GetOverallScalabilityLevel();
			if (OverallQualityLevel >= 0)
			{
				return OverallQualityLevel == 0;      // 一级：设置界面口径
			}
		}
	}

	// 二级兜底：Overall == -1（玩家单独调过某一组 / Nanite 与档位不匹配）时，
	// 看"除视距外"的画质组是否都在最低档。视距不参与。
	const FQualityLevels Levels = GetQualityLevels();
	return Levels.AntiAliasingQuality <= 0
		&& Levels.ShadowQuality <= 0
		&& Levels.GlobalIlluminationQuality <= 0
		&& Levels.ReflectionQuality <= 0
		&& Levels.PostProcessQuality <= 0
		&& Levels.TextureQuality <= 0
		&& Levels.EffectsQuality <= 0
		&& Levels.FoliageQuality <= 0
		&& Levels.ShadingQuality <= 0
		&& Levels.WorldPartitionQuality <= 0
		&& Levels.AnimationQuality <= 0;
#else
	return false;
#endif
}
```

兜底用的组集合与 `FQualityLevels::GetSingleQualityLevel()` 保持一致（不含 `LandscapeQuality`），避免两套口径打架。

**为什么需要兜底**：`GetSingleQualityLevel()` 要求 `ViewDistanceQuality == 所有其它组` 才返回有效值。玩家选低画质后再动一下视距滑块，它就返回 -1；这时只有"其它组是否全 0"能正确表达"画质还是低"。

---

## 3. 代码改动（3 个文件）

### 3.1 `UE5EA/Engine/Source/Runtime/Engine/Private/Scalability.cpp`

**(a) include**（第 3–6 行）：读 `GEngine` / `UGameUserSettings` 需要完整定义。

```cpp
#include "Scalability.h"
#include "Engine/Engine.h"
#include "GameFramework/GameUserSettings.h"
#include "GenericPlatform/GenericPlatformSurvey.h"
```

**(b) 新增 CVar**（第 93–102 行，`CVarDeviceProfile` 之后、`#if !UE_BUILD_SHIPPING` 之前）：

```cpp
// [GR] Low-end device + Low rendering quality: r.StaticMeshLODDistanceScale override
static TAutoConsoleVariable<float> CVarLowEndStaticMeshLODDistanceScale(
	TEXT("r.GR.LowEnd.StaticMeshLODDistanceScale"),
	1.5f,
	TEXT("r.StaticMeshLODDistanceScale used on low-end Windows devices (r.DeviceProfile 0:SuperLow / 1:Low)\n")
	TEXT("while the rendering quality level (the one shown in the graphics settings) is Low (0).\n")
	TEXT("Higher values switch static mesh LODs earlier. Independent of the view distance slider.\n")
	TEXT(" <= 0: disabled, r.StaticMeshLODDistanceScale follows the ViewDistanceQuality scalability section."),
	ECVF_Default);
// [GR] End
```

**(c) 状态 + 判定 + 应用**（第 701–809 行，`SetGroupQualityLevel` 之前）：

```cpp
// [GR] Low-end StaticMeshLODDistanceScale override
/** ViewDistanceQuality level last applied from Scalability.ini (after platform/map clamps); INDEX_NONE before the first apply. */
static int32 GAppliedViewDistanceQuality = INDEX_NONE;
static bool GLowEndStaticMeshLODDistanceScaleApplied = false;

// ... IsLowRenderingQualityForStaticMeshLODScale() 见第 2 节 ...

static bool IsLowEndStaticMeshLODDistanceScaleActive()
{
#if PLATFORM_WINDOWS && !WITH_EDITOR
	return CVarLowEndStaticMeshLODDistanceScale.GetValueOnAnyThread() > 0.0f
		&& CVarDeviceProfile.GetValueOnAnyThread() <= 1
		&& IsLowRenderingQualityForStaticMeshLODScale();
#else
	return false;
#endif
}

static void ApplyLowEndStaticMeshLODDistanceScale()
{
	const bool bActive = IsLowEndStaticMeshLODDistanceScaleActive();
	if (!bActive && !GLowEndStaticMeshLODDistanceScaleApplied)
	{
		// Nothing to override and nothing to restore: keep whatever Scalability.ini applied.
		return;
	}

	static IConsoleVariable* CVarSMLODDistanceScale = IConsoleManager::Get().FindConsoleVariable(TEXT("r.StaticMeshLODDistanceScale"));
	if (!CVarSMLODDistanceScale)
	{
		return;
	}

	float NewValue = CVarLowEndStaticMeshLODDistanceScale.GetValueOnAnyThread();
	if (!bActive)
	{
		// Leaving the override: restore what the current ViewDistanceQuality section asks for (cvar default 1.0 if omitted).
		NewValue = 1.0f;
		const FString Section = GetScalabilitySectionString(TEXT("ViewDistanceQuality"), GAppliedViewDistanceQuality, CVarViewDistanceQuality_NumLevels->GetInt());
		GConfig->GetFloat(*Section, TEXT("r.StaticMeshLODDistanceScale"), NewValue, GScalabilityIni);
	}

	if (GLowEndStaticMeshLODDistanceScaleApplied == bActive && FMath::IsNearlyEqual(CVarSMLODDistanceScale->GetFloat(), NewValue))
	{
		return;
	}

	// ECVF_SetByCode: the priority FDrawCallBudgetTrack writes this cvar with in battle, so neither write gets dropped;
	// a value typed in the console (ECVF_SetByConsole) still wins.
	CVarSMLODDistanceScale->Set(NewValue, ECVF_SetByCode);
	GLowEndStaticMeshLODDistanceScaleApplied = bActive;
	UE_LOG(LogConfig, Log, TEXT("[GR] LowEnd StaticMeshLODDistanceScale: Active=%d DeviceProfile=%d ViewDistanceQuality=%d -> r.StaticMeshLODDistanceScale=%.2f"),
		bActive ? 1 : 0, CVarDeviceProfile.GetValueOnAnyThread(), GAppliedViewDistanceQuality, CVarSMLODDistanceScale->GetFloat());
}

static void OnChangeLowEndStaticMeshLODDistanceScaleCondition(IConsoleVariable* Var)
{
	ApplyLowEndStaticMeshLODDistanceScale();
}

bool GetLowEndStaticMeshLODDistanceScaleOverride(float& InOutScale)
{
	if (!IsLowEndStaticMeshLODDistanceScaleActive())
	{
		return false;
	}
	InOutScale = CVarLowEndStaticMeshLODDistanceScale.GetValueOnAnyThread();
	return true;
}
// [GR] End
```

**(d) 挂接点 1 —— `SetGroupQualityLevel()` 末尾**（第 862–868 行）：

```cpp
	// [GR] Low-end StaticMeshLODDistanceScale override. Tracks the applied view distance level so the "restore" path below
	// reads the right ViewDistanceQuality@N section, and re-evaluates because the rendering quality level may just have changed.
	if (FCString::Strcmp(InGroupName, TEXT("ViewDistanceQuality")) == 0)
	{
		GAppliedViewDistanceQuality = InQualityLevel;
	}
	ApplyLowEndStaticMeshLODDistanceScale();
	// [GR] End
```

注意与原方案的差别：**`ApplyLowEnd...()` 放在 `if` 外面**。画质档变化不一定伴随视距变化（例如只改了阴影档），`if` 里面调就会漏。

**(e) 挂接点 2 —— `SetQualityLevels()` 末尾**（第 1520–1523 行，`#if WITH_EDITOR ... #endif` 之后）：

```cpp
	// [GR] Low-end StaticMeshLODDistanceScale override: the rendering quality level lives here, not on ViewDistanceQuality.
	// Called outside the "levels changed" branch above so a force-apply also re-evaluates it.
	ApplyLowEndStaticMeshLODDistanceScale();
	// [GR] End
```

这是新增的挂接点，原方案没有。原因见 3.1(d)。

**(f) 注册回调**（第 1148–1151 行，`CVarAnimationQuality` 回调之后）：

```cpp
	// [GR] r.DeviceProfile can arrive from a device profile after scalability init (Windows GPU/CPU rules): re-evaluate then
	CVarDeviceProfile.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeLowEndStaticMeshLODDistanceScaleCondition));
	CVarLowEndStaticMeshLODDistanceScale.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeLowEndStaticMeshLODDistanceScaleCondition));
	// [GR] End
```

已 grep 确认目标分支没有别人给 `r.DeviceProfile` 挂过 `SetOnChangedCallback`，不会被覆盖；将来若有人加，须改成 `OnChangedDelegate().AddStatic(...)`。

### 3.2 `UE5EA/Engine/Source/Runtime/Engine/Public/Scalability.h`

第 355–365 行，`SetAdvancedAAGroupQualityLevel` 之后：

```cpp
	// [GR] Low-end StaticMeshLODDistanceScale override
	/**
	 * Windows low-end device (r.DeviceProfile <= 1) running at the lowest rendering quality level (the graphics settings
	 * preset, NOT the view distance slider): writes r.GR.LowEnd.StaticMeshLODDistanceScale (default 1.5) to InOutScale
	 * and returns true. Otherwise returns false and leaves InOutScale untouched.
	 */
	ENGINE_API bool GetLowEndStaticMeshLODDistanceScaleOverride(float& InOutScale);
	// [GR] End
```

### 3.3 `S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp`

```cpp
#include "Scalability.h"        // 第 6 行，加在 #include "Engine/World.h" 之后
```

`ResetLODDistanceScale()`（第 154–163 行）：

```cpp
    float DefaultScale = LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex];
    Scalability::GetLowEndStaticMeshLODDistanceScaleOverride(DefaultScale); // [GR] low-end + low rendering quality: 1.5
    CVarSMLODDistanceScale->Set(DefaultScale);
```

`ApplyLODScaleAdjustment(false)`（第 173–180 行）：

```cpp
        float DefaultScale = LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex];
        Scalability::GetLowEndStaticMeshLODDistanceScaleOverride(DefaultScale); // [GR] never drop below the low-end floor
        NewValue = FMath::Max(CurrentValue - LODDistanceScaleData.LODDistanceScaleInterval, DefaultScale);
```

> 不改这里的话，进 Battle 时 `FDrawCallBudgetTrack` 会用 `ViewDistanceQuality@N` 的 ini 值把 CVar 重置回 1.0（Windows 段没配这个键），引擎侧改了个寂寞。

---

## 4. 行为时序

| 时机 | 结果 |
|---|---|
| `InitScalabilitySystem` → `SetQualityLevels(FQualityLevels(), true, true)` | 默认档是全 3（相对最大 -1），判不出低画质，不写。比原方案稳——原方案在视距==0 时会在启动瞬间误写一次 |
| `ApplySettings()` 应用低画质 | `ScalabilityQuality` 先更新，`SetQualityLevels` 内 `SetGroupQualityLevel` 逐个触发；`ViewDistanceQuality` 那一次读到新 Overall=0，写入 1.5，后续十几次被去重挡住，只打一条日志 |
| 只改某一单项（`sg.ShadowQuality`） | 走 `SetGroupQualityLevel` 但不过 `SetQualityLevels`；判定回落到兜底分支，读实时 `sg.*` 值 |
| 设备档下发 `r.DeviceProfile=2/3/4` | 回调触发，条件不再满足，按 `ViewDistanceQuality@N` 段恢复（Windows 没配 → 1.0） |
| 进入 Battle（`FDrawCallBudgetTrack` 创建） | 重置为 1.5；DC 超预算向上加（上限 2.0），回落时最低降到 1.5 |
| 控制台手动 `r.StaticMeshLODDistanceScale x` | SetByConsole 优先级更高，以手动值为准；`ApplyLowEnd...` 的"值没变不写"检查也不会反抢 |
| `r.GR.LowEnd.StaticMeshLODDistanceScale 0` | 回调触发，恢复 ini 值，用于 A/B |

---

## 5. 验证清单

1. 编译 `S1GameClient` Win64 Test。改了 Engine 模块，`TargetBuildEnvironment.Unique` 下会整体重编。
2. 低端机（或 `-dpcvars=r.DeviceProfile=1`）+ 画质设"低"，grep 日志 `[GR] LowEnd StaticMeshLODDistanceScale: Active=1`.
3. `r.StaticMeshLODDistanceScale ?` 应为 1.5，来源 Code。
4. **关键回归**：画质"低"但把**视距**单独拉到高 → 仍应为 1.5（这就是本次修正的目标）。
5. **反向回归**：画质"中/高"，视距拉到低 → 应为 1.0（`ViewDistanceQuality@0` 没配就是 1.0），不能是 1.5。
6. 进对局后再查一次，确认没被 `DrawCallBudgetTrack` 改回 1.0。
7. 中高端机（`r.DeviceProfile=3`）执行同样的画质切换，全程不应出现 1.5。
8. `r.GR.LowEnd.StaticMeshLODDistanceScale 0` → 恢复 ini 值。

---

## 6. 未决 / 需要注意

- **未编译验证**。`Engine/Engine.h` + `GameFramework/GameUserSettings.h` 是本轮新增的 include，若目标分支已有同名宏冲突需单独处理。
- **`GScalabilityIni` 的传参形式**沿用同项目 `DrawCallBudgetTrack.cpp:28` 的写法（`GConfig->GetFloat(..., GScalabilityIni)`），那是已在编译流水线里的代码，形式一致。
- **移动端口径未覆盖**：`r.DeviceProfile` 在 Android/iOS 上默认是 1，直接读会把所有手机判成低端机。`IsLowEndStaticMeshLODDistanceScaleActive()` 已用 `#if PLATFORM_WINDOWS && !WITH_EDITOR` 挡住。若要做移动端，换判据（`sg.FirstLaunchQuality` 或 Android 设备档自定义 CVar）。
- **"低画质"的另一种可能口径**：项目里还有个 `IsSuperLowGraphicQuality()`（`UGFUnluaHelper`，`r.DeviceSuperLowGraphic > 0 && s1.SuperLowGraphicQuality > 0`），那是"超低配画质"开关，比"低画质"更极端。如果目标其实是这个开关，把 `IsLowRenderingQualityForStaticMeshLODScale()` 换成读这两个 CVar 即可，其余代码不动。
- 文件是 CRLF，本轮编辑保持了原编码。
