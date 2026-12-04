# 低端机 + 低视距档：r.StaticMeshLODDistanceScale = 1.5（代码实现，可迁移）

> 来源：`//GR/release` 工作区 `D:\GR_release`，pending CL 1327770（2026-12-04，未编译、未提交）。
> 适用：GR/S1Game 的 UE5EA 引擎分支（带 @CYH 的 LOD Distance Scale / DrawCallBudgetTrack 改动）。
> 迁移到其他分支时，**按"锚点"手工插入**，不要按行号直接套 patch，因为各分支 `Scalability.cpp` 版本不同。

---

## 1. 需求与判定口径

| 项 | 口径 |
|---|---|
| 低端机 | `r.DeviceProfile <= 1`（0 SuperLow / 1 Low；Windows_Low=1，1060 3G、UnKnown_Super_Low 等=0） |
| 低配置 | **实际生效**的 ViewDistanceQuality == 0（即 `SetGroupQualityLevel` 实际套用的 ini 段，已经过地图/平台限档） |
| 生效平台 | `PLATFORM_WINDOWS && !WITH_EDITOR` |
| 目标值 | 新 CVar `r.GR.LowEnd.StaticMeshLODDistanceScale`，默认 1.5；设为 ≤0 则关闭（用于 A/B） |

**为什么不包含移动端：**
- Android/iOS 的设备档没有设置 `r.DeviceProfile`，它默认是 1，直接读会把所有手机都判成低端机。
- `Config/Android/AndroidScalability.ini` 中 `ViewDistanceQuality@0/1` 本来就是 2.0，比 1.5 切 LOD 更早，改成 1.5 等于提高画质。

如果目标分支的移动端也要做，需要换一个判定条件（例如 `sg.FirstLaunchQuality` 或 Android_Low 设备档里的自定义 CVar），不要沿用 `r.DeviceProfile`。

---

## 2. 设计要点：为什么只改 CVar 源头

`r.StaticMeshLODDistanceScale` 在引擎里的读点约有十处，可分为两类：

| 读法 | 位置 |
|---|---|
| 直接读 CVar | `SceneVisibility.cpp`（`ViewData.LODScale`，主视图）、`Imposter/ImposterInstanceCulling.cpp`、`Nanite/NaniteCullRaster.cpp`、`LandscapeRender.cpp`（地形会主动抵消它）、`RayTracing.cpp` |
| 读 `GetCachedScalabilityCVars().StaticMeshLODDistanceScale` | `ShadowSetup.cpp`（阴影 LOD）、`StaticMeshRender.cpp`、`NaniteShared.cpp`、`NaniteResources.cpp`、`ParticleSystemRender.cpp` |

- 缓存由 `UnrealEngine.cpp::ScalabilityCVarsSinkCallback` 在 CVar 变化后刷新。这个字段不会触发 `bRecreateRenderstate`，**不需要重建 proxy**。
- 每个读点还会乘以资产自身的 `UStaticMesh::LODDistanceScale[sg.ViewDistanceQuality]`（@CYH 加的每档系数）。这是独立的乘子，**本改动不碰它**。
- 结论：**只在 CVar 源头写值**，不去十处读点各乘一个系数，以免漏改或重复乘。

**一个必须处理的坑：** GameFundamental 插件的 `FDrawCallBudgetTrack` 每次进入 Battle 都会执行 `ResetLODDistanceScale()`，用 `ViewDistanceQuality@N` 中的 `r.StaticMeshLODDistanceScale` 把 CVar 设回去（SetByCode）。Windows 的 Scalability 没有这个键，于是会被**重置为 1.0**。只改引擎侧的话，开局就会失效。

---

## 3. 代码改动（3 个文件）

### 3.1 `UE5EA/Engine/Source/Runtime/Engine/Private/Scalability.cpp`

**(a) 新增 CVar**：锚点是 `CVarDeviceProfile`（`r.DeviceProfile`）定义的结尾 `ECVF_Default);` 之后、`#if !UE_BUILD_SHIPPING` 之前。

```cpp
// [GR] Low-end device + Low view distance quality: r.StaticMeshLODDistanceScale override
static TAutoConsoleVariable<float> CVarLowEndStaticMeshLODDistanceScale(
	TEXT("r.GR.LowEnd.StaticMeshLODDistanceScale"),
	1.5f,
	TEXT("r.StaticMeshLODDistanceScale used on low-end Windows devices (r.DeviceProfile 0:SuperLow / 1:Low)\n")
	TEXT("while the applied ViewDistanceQuality is Low (0). Higher values switch static mesh LODs earlier.\n")
	TEXT(" <= 0: disabled, r.StaticMeshLODDistanceScale follows the ViewDistanceQuality scalability section."),
	ECVF_Default);
// [GR] End
```

**(b) 状态与应用函数**：锚点是 `static void SetGroupQualityLevel(const TCHAR* InGroupName, ...)` 之前，位于 `namespace Scalability` 内部，需要能访问 `CVarViewDistanceQuality_NumLevels` 和 `GetScalabilitySectionString`。

```cpp
// [GR] Low-end StaticMeshLODDistanceScale override
// ViewDistanceQuality level last applied from Scalability.ini (after platform/map clamps), INDEX_NONE before the first apply.
static int32 GAppliedViewDistanceQuality = INDEX_NONE;
static bool GLowEndStaticMeshLODDistanceScaleApplied = false;

static bool IsLowEndStaticMeshLODDistanceScaleActive()
{
#if PLATFORM_WINDOWS && !WITH_EDITOR
	return CVarLowEndStaticMeshLODDistanceScale.GetValueOnAnyThread() > 0.0f
		&& CVarDeviceProfile.GetValueOnAnyThread() <= 1
		&& GAppliedViewDistanceQuality == 0;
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

	// ECVF_SetByCode: the priority FDrawCallBudgetTrack writes this cvar with in battle, so neither write gets dropped;
	// a value typed in the console (ECVF_SetByConsole) still wins.
	CVarSMLODDistanceScale->Set(NewValue, ECVF_SetByCode);
	GLowEndStaticMeshLODDistanceScaleApplied = bActive;
	UE_LOG(LogConfig, Log, TEXT("[GR] LowEnd StaticMeshLODDistanceScale: Active=%d ViewDistanceQuality=%d DeviceProfile=%d -> r.StaticMeshLODDistanceScale=%.2f"),
		bActive ? 1 : 0, GAppliedViewDistanceQuality, CVarDeviceProfile.GetValueOnAnyThread(), CVarSMLODDistanceScale->GetFloat());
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

**(c) 挂接点**：放在 `SetGroupQualityLevel()` 函数体**末尾**，即 `ApplyCVarSettingsFromIni(..., ECVF_SetByScalability);` 所在 `{}` 之后、函数结束的 `}` 之前。

```cpp
	// [GR] Low-end StaticMeshLODDistanceScale override, evaluated on the level actually applied
	if (FCString::Strcmp(InGroupName, TEXT("ViewDistanceQuality")) == 0)
	{
		GAppliedViewDistanceQuality = InQualityLevel;
		ApplyLowEndStaticMeshLODDistanceScale();
	}
	// [GR] End
```

> 挂在 `SetGroupQualityLevel` 上，而不是 `OnChangeViewDistanceQuality` 上，是为了拿到**钳制后的实际档位**。新版分支的 `OnChangeViewDistanceQuality` 会先调用 `GetEffectiveQualityLevel(EQualityGroup::ViewDistance, ...)`（见 CL 1305213），因此两个版本都兼容。

**(d) 注册回调**：在 `InitScalabilitySystem()` 中 `CVarAnimationQuality...SetOnChangedCallback(...)` 这一行之后加入。

```cpp
	// [GR] r.DeviceProfile can arrive from a device profile after scalability init (Windows GPU/CPU rules): re-evaluate then
	CVarDeviceProfile.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeLowEndStaticMeshLODDistanceScaleCondition));
	CVarLowEndStaticMeshLODDistanceScale.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeLowEndStaticMeshLODDistanceScaleCondition));
	// [GR] End
```

> 迁移前先 grep 一下 `CVarDeviceProfile.AsVariable()->SetOnChangedCallback`。原生的 `SetOnChangedCallback` 会**替换**旧回调，如果目标分支已有别人挂过，要改成 `OnChangedDelegate().AddStatic(...)`。

### 3.2 `UE5EA/Engine/Source/Runtime/Engine/Public/Scalability.h`

放在 `namespace Scalability { ... }` 内末尾，例如 `SetAdvancedAAGroupQualityLevel` 声明之后：

```cpp
	// [GR] Low-end StaticMeshLODDistanceScale override
	/**
	 * Windows low-end device (r.DeviceProfile <= 1) with applied ViewDistanceQuality Low (0):
	 * writes r.GR.LowEnd.StaticMeshLODDistanceScale (default 1.5) to InOutScale and returns true.
	 * Otherwise returns false and leaves InOutScale untouched.
	 */
	ENGINE_API bool GetLowEndStaticMeshLODDistanceScaleOverride(float& InOutScale);
	// [GR] End
```

### 3.3 `S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp`

```cpp
#include "Scalability.h"   // 加在 #include "Engine/World.h" 之后
```

`ResetLODDistanceScale()`：

```cpp
    // 原：CVarSMLODDistanceScale->Set(LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex]);
    float DefaultScale = LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex];
    Scalability::GetLowEndStaticMeshLODDistanceScaleOverride(DefaultScale); // [GR] low-end + Low view distance: 1.5
    CVarSMLODDistanceScale->Set(DefaultScale);
```

`ApplyLODScaleAdjustment(false)` 分支（动态下调时的下限）：

```cpp
        // 原：NewValue = FMath::Max(CurrentValue - Interval, LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex]);
        float DefaultScale = LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex];
        Scalability::GetLowEndStaticMeshLODDistanceScaleOverride(DefaultScale); // [GR] never drop below the low-end floor
        NewValue = FMath::Max(CurrentValue - LODDistanceScaleData.LODDistanceScaleInterval, DefaultScale);
```

> GameFundamental 模块已经依赖 Engine，`Scalability.h` 位于 Engine/Public，无需修改 Build.cs。

---

## 4. 行为时序

| 时机 | 结果 |
|---|---|
| 启动 `InitScalabilitySystem` → `SetQualityLevels` | 设备档未下发时，`r.DeviceProfile` 为默认值 1。如果视距档是 0，会先套 1.5（见下一行的风险说明） |
| 设备档下发 `r.DeviceProfile=2/3/4` | 回调触发，条件不再满足，按 ini 段恢复（Windows 没配，即 1.0） |
| 用户在设置中切换视距档 | `SetGroupQualityLevel` 重新判断，切到 0 时写 1.5，离开 0 时恢复 |
| 进入 Battle（`FDrawCallBudgetTrack` 创建） | 开局重置为 1.5。DC 超预算时向上加（上限 2.0），回落时最低降到 1.5 |
| 控制台手动 `r.StaticMeshLODDistanceScale x` | SetByConsole 优先级更高，以手动值为准 |

**风险提示：** 中高端机在设备档下发前的短暂窗口内，如果视距档恰好是 0，会被临时写成 1.5，随后 `r.DeviceProfile` 回调会恢复。最终状态正确，只是日志里会多出一对 Active=1/0。

---

## 5. 验证清单

1. 编译 `S1GameClient` / `S1Game` Win64 Test。改动涉及 Engine 模块，由于 `TargetBuildEnvironment.Unique`，会整体重编。
2. 在低端机（或 `-dpcvars=r.DeviceProfile=1`）上把视距档设为低，搜索日志 `[GR] LowEnd StaticMeshLODDistanceScale: Active=1 ... =1.50`。
3. 在控制台输入 `r.StaticMeshLODDistanceScale ?`，确认值为 1.5，来源为 Code。
4. 进入对局后再次检查，确认没有被 DrawCallBudgetTrack 改回 1.0。
5. 输入 `r.GR.LowEnd.StaticMeshLODDistanceScale 0`，确认恢复为 1.0，可用于 A/B 对比。
6. 中高端机上把视距档设为 0，确认最终值不是 1.5。

---

## 6. 迁移注意

- 先确认目标分支中这些符号存在：`CVarDeviceProfile`（`r.DeviceProfile`）、`CVarViewDistanceQuality_NumLevels`、`GetScalabilitySectionString`、`GScalabilityIni`、GameFundamental 的 `FDrawCallBudgetTrack`。
- 如果目标分支已经在 `ViewDistanceQuality@0` 的 Windows/Default Scalability 段里配置了 `r.StaticMeshLODDistanceScale`，本改动会在低端机上覆盖它，在非低端机上恢复为 ini 里的值。
- 源工作区的本地版本是 `Scalability.cpp#50 / .h#14`，depot head 是 `#52 / #16`（CL 1305213，Linsan 的画质分组钳制改动）。本改动与 head 的修改位置不重叠。
- 文件编码为 CRLF，插入代码时保持一致。

---

## 附录：源工作区原始 diff（对应 #50/#14/#14，仅供对照）

```diff
--- //GR/release/UE5EA/Engine/Source/Runtime/Engine/Private/Scalability.cpp	2026-09-24 06:59:48.000000000 0800
+++ D:\GR_release\UE5EA\Engine\Source\Runtime\Engine\Private\Scalability.cpp	2026-09-24 06:59:48.000000000 0800
@@ -87,6 +87,16 @@
 	TEXT("Device profile index\n")
 	TEXT(" 0:SuperLow, 1:Low, 2:Medium, 3:High, 4:SuperHigh"),
 	ECVF_Default);
+
+// [GR] Low-end device + Low view distance quality: r.StaticMeshLODDistanceScale override
+static TAutoConsoleVariable<float> CVarLowEndStaticMeshLODDistanceScale(
+	TEXT("r.GR.LowEnd.StaticMeshLODDistanceScale"),
+	1.5f,
+	TEXT("r.StaticMeshLODDistanceScale used on low-end Windows devices (r.DeviceProfile 0:SuperLow / 1:Low)\n")
+	TEXT("while the applied ViewDistanceQuality is Low (0). Higher values switch static mesh LODs earlier.\n")
+	TEXT(" <= 0: disabled, r.StaticMeshLODDistanceScale follows the ViewDistanceQuality scalability section."),
+	ECVF_Default);
+// [GR] End
 #if !UE_BUILD_SHIPPING
 
 static TAutoConsoleVariable<float> CVarTestCPUPerfIndexOverride(
@@ -680,7 +690,71 @@
 	ScalabilityShaderPlatform = ShaderPlatform;
 }
 #endif
-	
+
+// [GR] Low-end StaticMeshLODDistanceScale override
+// ViewDistanceQuality level last applied from Scalability.ini (after platform/map clamps), INDEX_NONE before the first apply.
+static int32 GAppliedViewDistanceQuality = INDEX_NONE;
+static bool GLowEndStaticMeshLODDistanceScaleApplied = false;
+
+static bool IsLowEndStaticMeshLODDistanceScaleActive()
+{
+#if PLATFORM_WINDOWS && !WITH_EDITOR
+	return CVarLowEndStaticMeshLODDistanceScale.GetValueOnAnyThread() > 0.0f
+		&& CVarDeviceProfile.GetValueOnAnyThread() <= 1
+		&& GAppliedViewDistanceQuality == 0;
+#else
+	return false;
+#endif
+}
+
+static void ApplyLowEndStaticMeshLODDistanceScale()
+{
+	const bool bActive = IsLowEndStaticMeshLODDistanceScaleActive();
+	if (!bActive && !GLowEndStaticMeshLODDistanceScaleApplied)
+	{
+		// Nothing to override and nothing to restore: keep whatever Scalability.ini applied.
+		return;
+	}
+
+	static IConsoleVariable* CVarSMLODDistanceScale = IConsoleManager::Get().FindConsoleVariable(TEXT("r.StaticMeshLODDistanceScale"));
+	if (!CVarSMLODDistanceScale)
+	{
+		return;
+	}
+
+	float NewValue = CVarLowEndStaticMeshLODDistanceScale.GetValueOnAnyThread();
+	if (!bActive)
+	{
+		// Leaving the override: restore what the current ViewDistanceQuality section asks for (cvar default 1.0 if omitted).
+		NewValue = 1.0f;
+		const FString Section = GetScalabilitySectionString(TEXT("ViewDistanceQuality"), GAppliedViewDistanceQuality, CVarViewDistanceQuality_NumLevels->GetInt());
+		GConfig->GetFloat(*Section, TEXT("r.StaticMeshLODDistanceScale"), NewValue, GScalabilityIni);
+	}
+
+	// ECVF_SetByCode: the priority FDrawCallBudgetTrack writes this cvar with in battle, so neither write gets dropped;
+	// a value typed in the console (ECVF_SetByConsole) still wins.
+	CVarSMLODDistanceScale->Set(NewValue, ECVF_SetByCode);
+	GLowEndStaticMeshLODDistanceScaleApplied = bActive;
+	UE_LOG(LogConfig, Log, TEXT("[GR] LowEnd StaticMeshLODDistanceScale: Active=%d ViewDistanceQuality=%d DeviceProfile=%d -> r.StaticMeshLODDistanceScale=%.2f"),
+		bActive ? 1 : 0, GAppliedViewDistanceQuality, CVarDeviceProfile.GetValueOnAnyThread(), CVarSMLODDistanceScale->GetFloat());
+}
+
+static void OnChangeLowEndStaticMeshLODDistanceScaleCondition(IConsoleVariable* Var)
+{
+	ApplyLowEndStaticMeshLODDistanceScale();
+}
+
+bool GetLowEndStaticMeshLODDistanceScaleOverride(float& InOutScale)
+{
+	if (!IsLowEndStaticMeshLODDistanceScaleActive())
+	{
+		return false;
+	}
+	InOutScale = CVarLowEndStaticMeshLODDistanceScale.GetValueOnAnyThread();
+	return true;
+}
+// [GR] End
+
 static void SetGroupQualityLevel(const TCHAR* InGroupName, int32 InQualityLevel, int32 InNumLevels)
 {
 //	UE_LOG(LogConsoleResponse, Display, TEXT("  %s %d"), InGroupName, InQualityLevel);
@@ -730,6 +804,14 @@
 	{
 		UE::ConfigUtilities::ApplyCVarSettingsFromIni(*Section, *GScalabilityIni, ECVF_SetByScalability);
 	}
+
+	// [GR] Low-end StaticMeshLODDistanceScale override, evaluated on the level actually applied
+	if (FCString::Strcmp(InGroupName, TEXT("ViewDistanceQuality")) == 0)
+	{
+		GAppliedViewDistanceQuality = InQualityLevel;
+		ApplyLowEndStaticMeshLODDistanceScale();
+	}
+	// [GR] End
 }
 
 // [GR] Add by @Linsan
@@ -983,6 +1065,10 @@
 	CVarLandscapeQuality.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeLandscapeQuality));
 	CVarWorldPartitionQuality.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeWorldPartitionQuality));
 	CVarAnimationQuality.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeAnimationQuality));
+	// [GR] r.DeviceProfile can arrive from a device profile after scalability init (Windows GPU/CPU rules): re-evaluate then
+	CVarDeviceProfile.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeLowEndStaticMeshLODDistanceScaleCondition));
+	CVarLowEndStaticMeshLODDistanceScale.AsVariable()->SetOnChangedCallback(FConsoleVariableDelegate::CreateStatic(&OnChangeLowEndStaticMeshLODDistanceScaleCondition));
+	// [GR] End
 #if WITH_EDITOR
 	ScalabilityShaderPlatform = GMaxRHIShaderPlatform;
 	bScalabilityShaderPlatformHasBeenChanged = false;
--- //GR/release/UE5EA/Engine/Source/Runtime/Engine/Public/Scalability.h	2026-09-24 06:59:48.000000000 0800
+++ D:\GR_release\UE5EA\Engine\Source\Runtime\Engine\Public\Scalability.h	2026-09-24 06:59:48.000000000 0800
@@ -316,4 +316,13 @@
 	// [GR] Add by @Linsan
 	ENGINE_API void SetAdvancedAAGroupQualityLevel(const TCHAR* InGroupName, int32 InQualityLevel);
 	// [GR] End
+
+	// [GR] Low-end StaticMeshLODDistanceScale override
+	/**
+	 * Windows low-end device (r.DeviceProfile <= 1) with applied ViewDistanceQuality Low (0):
+	 * writes r.GR.LowEnd.StaticMeshLODDistanceScale (default 1.5) to InOutScale and returns true.
+	 * Otherwise returns false and leaves InOutScale untouched.
+	 */
+	ENGINE_API bool GetLowEndStaticMeshLODDistanceScaleOverride(float& InOutScale);
+	// [GR] End
 }
--- //GR/release/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp	2026-09-24 06:53:41.000000000 0800
+++ D:\GR_release\S1Game\Plugins\GameFundamental\Source\GameFundamental\Private\Comm\DrawCallBudgetTrack.cpp	2026-09-24 06:53:41.000000000 0800
@@ -3,6 +3,7 @@
 #include "DrawCallBudgetTrack.h"
 #include "Engine/Engine.h"
 #include "Engine/World.h"
+#include "Scalability.h"
 
 static int32 GAllowDebugPrint = 0;
 static FAutoConsoleVariableRef CVarDebugPrint(
@@ -156,7 +157,9 @@
     int32 CurrentViewDistanceQuality = GetCurrentViewDistanceQuality();
     int32 SafeIndex = FMath::Clamp(CurrentViewDistanceQuality, 0, 4);
     static IConsoleVariable* CVarSMLODDistanceScale = IConsoleManager::Get().FindConsoleVariable(TEXT("r.StaticMeshLODDistanceScale"));
-    CVarSMLODDistanceScale->Set(LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex]);
+    float DefaultScale = LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex];
+    Scalability::GetLowEndStaticMeshLODDistanceScaleOverride(DefaultScale); // [GR] low-end + Low view distance: 1.5
+    CVarSMLODDistanceScale->Set(DefaultScale);
 }
 
 void FDrawCallBudgetTrack::ApplyLODScaleAdjustment(bool bIncrease)
@@ -172,7 +175,9 @@
     {
         int32 CurrentViewDistanceQuality = GetCurrentViewDistanceQuality();
         int32 SafeIndex = FMath::Clamp(CurrentViewDistanceQuality, 0, 4);
-        NewValue = FMath::Max(CurrentValue - LODDistanceScaleData.LODDistanceScaleInterval, LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex]);
+        float DefaultScale = LODDistanceScaleData.DefaultLODDistanceScale[SafeIndex];
+        Scalability::GetLowEndStaticMeshLODDistanceScaleOverride(DefaultScale); // [GR] never drop below the low-end floor
+        NewValue = FMath::Max(CurrentValue - LODDistanceScaleData.LODDistanceScaleInterval, DefaultScale);
     }
     CVarSMLODDistanceScale->Set(NewValue);
 }
```
