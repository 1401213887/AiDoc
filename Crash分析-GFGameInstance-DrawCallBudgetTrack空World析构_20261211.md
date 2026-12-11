# Crash 分析：`UWorld::GetTimerManager()` 空指针（TAPD 1168880148001292315）

- **版本**：Beta_Test.2.1.1.2.1333560.Shipping（UE 5.5.4-0+Beta_Test）
- **异常**：`EXCEPTION_ACCESS_VIOLATION_READ`，`expAddr = 0x1F0`
- **影响**：32 台设备 / 30 次，最新上报 2026-12-11 17:19
- **线程**：GameThread
- **分析所用代码**：`F:\GR_Release_F`（行号与崩溃版本 `D:\projects\Beta_Test` 对得上：`GFGameInstance.cpp:338` 正是 `DrawCallBudgetTrack.Reset()`）

---

## 一、结论

`FDrawCallBudgetTrack` 析构时，对**一个已经进入 PendingKill 状态的旧 UWorld** 通过 `TWeakObjectPtr::operator->` 访问 TimerManager。`operator->` 内部走 `Get()`（`bEvenIfPendingKill = false`），对 PendingKill 对象返回 `nullptr`，于是执行了：

```cpp
nullptr->GetTimerManager()   // → 读 this->OwningGameInstance（UWorld 偏移 0x1F0）→ AV READ
```

一句话：**判空用的是 `Get(true)`，函数体里却回头用 `CurrentWorld->`，判空等于白做。**

---

## 二、崩溃现场：为什么能 100% 确定是 `this == nullptr`

崩溃帧落在：

```cpp
// Engine/Source/Runtime/Engine/Private/World.cpp:7604-7607
FTimerManager& UWorld::GetTimerManager() const
{
	return (OwningGameInstance ? OwningGameInstance->GetTimerManager() : *TimerManager);
}
```

- 这行代码的第一件事是读 `this->OwningGameInstance`（`World.h:1596` 的成员）。
- 崩溃地址 `0x1F0` = `0x0 + offsetof(UWorld, OwningGameInstance)`，即 **`this` 为 nullptr**。
- 如果是 `TimerManager` 为空，崩溃会发生在 `FTimerManager` 内部（另起一帧），且地址不会是这种小整数。
- 如果是野指针（已释放的堆内存），地址会是大而随机的值，不会是 `0x1F0`。

所以：`this == nullptr` 是硬证据，不是猜测。

### 调用链（自下往上）

```
FEngineLoop::Tick
 └ US1GameEngine::Tick
   └ UGameEngine::Tick
     └ FAsyncLoadMapHelper::TickWorldTravel        // 异步过图
       └ UEngine::Browse → UEngine::LoadMap        // ★ 旧 World 在这一层被清理
         └ FCoreUObjectDelegates::PostLoadMapWithWorld.Broadcast
           └ UClientMainSubSystem::OnPostLoadMapWithWorld        (ClientMainSubSystem.cpp:508)
             └ ReceiveOnPostLoadMapWithWorld                    // BlueprintNativeEvent → Lua
               └ S1ClientMain:ReceiveOnPostLoadMapWithWorld      (S1ClientMain.lua:249)
                 └ _G.GameInstance:SetGameStageType(...)
                   └ UGameInstance::SetGameStageType            (GameInstance.cpp:211)
                     └ OnGameStageChange 广播
                       └ US1GameInstance → UGVGameInstance → UGFGameInstance::NotifyGameStageChanged
                         └ DrawCallBudgetTrack.Reset()          (GFGameInstance.cpp:338)
                           └ TSharedPtr 引用计数归零
                             └ FDrawCallBudgetTrack::~FDrawCallBudgetTrack()
                               └ EnableTracking(false)
                                 └ CurrentWorld->GetTimerManager()   ← ★ AV
```

---

## 三、根因逐层拆解

### 3.1 直接原因：析构里的判空和实际使用不是同一个指针

```cpp
// Plugins/GameFundamental/.../Comm/DrawCallBudgetTrack.cpp:46-55
FDrawCallBudgetTrack::~FDrawCallBudgetTrack()
{
    if (UWorld* World = CurrentWorld.Get(/*bEvenIfPendingKill=*/true))   // ① 能拿到 PendingKill 的 World
    {
        EnableTracking(false);                                          // ② 内部却用 CurrentWorld->
        ResetLODDistanceScale();
    }
    CurrentWorld.Reset();
}

// 同文件 :57-71
void FDrawCallBudgetTrack::EnableTracking(bool bEnable)
{
    if (bEnable)
    {
        CurrentWorld->GetTimerManager().SetTimer(...);
    }
    else
    {
        CurrentWorld->GetTimerManager().ClearTimer(QueryTimerHandle);    // ③ operator-> → Get() → nullptr
    }
}
```

三个关键点：

1. ① 用 `Get(true)`（`bEvenIfPendingKill = true`）**故意**把 PendingKill 的 World 取出来 —— 说明作者知道存在这个状态，**这半步是对的，必须保留**。
2. ② 函数体里没有用刚拿到的局部变量 `World`，而是回头用 `CurrentWorld->`。**← 唯一的错误就在这一处**
3. ③ `TWeakObjectPtr::operator->()` 等价于 `Get()`（默认 `bEvenIfPendingKill = false`），对 PendingKill 对象**返回 nullptr**。

即：`Get(true)` 返回真地址、`operator->()` 返回 nullptr，同一个弱指针在同一个函数里被查了两次、给了两个答案。

于是"判空通过"和"实际拿到 nullptr"同时成立，`0x1F0` 就是这么来的。

### 3.2 为什么此时 World 已经 PendingKill

`UEngine::LoadMap` 里，旧世界的清理发生在 `PostLoadMapWithWorld` 广播**之前**：

```cpp
// Engine/.../Private/UnrealEngine.cpp:17570
WorldContext.World()->CleanupWorld();
...
// :17593
CastChecked<UWorld>(Level->GetOuter())->MarkObjectsPendingKill();
```

```cpp
// Engine/.../Private/World.cpp:2546-2561
void UWorld::MarkObjectsPendingKill()
{
    ForEachObjectWithOuter(this, MarkObjectPendingKill, true, RF_NoFlags, EInternalObjectFlags::Garbage);
    MarkAsGarbage();               // ← 旧 World 被标记 Garbage/PendingKill
    bMarkedObjectsPendingKill = true;
}
```

而 `PostLoadMapWithWorld.Broadcast(NewWorld)` 在之后（崩溃栈上的 `UnrealEngine.cpp:17812`）。
所以 Lua 在 `ReceiveOnPostLoadMapWithWorld` 里改 GameStage 时，**Track 里存的旧 World 必然已经是 PendingKill**。

注意：World 对象此时内存还在（只是标记，GC 尚未回收），所以 `Get(true)` 能取到非空；`Get()` 按语义返回 null。这正是"判空通过但一用就崩"的窗口。

### 3.3 这不是"没考虑到"，而是"漏改了一处"

同一个目录下的三个 Track 类，写法对比如下：

| 类 | 析构里怎么用 World | 结果 |
|---|---|---|
| `FWindowsLowerMemoryTrack` | `Get(true)` 存在 `WorldEvenIfPendingKill`，再用 **局部变量** `World->GetTimerManager()` | 安全（还带诊断日志） |
| `FWindowsCPUUsageTrack` | `Get(true)` 后直接用 **局部变量** `World->GetTimerManager()` | 安全 |
| `FCameraHeightWPLoadingRangeTrack` | `Get(true)` 后直接用 **局部变量** `World` | 安全 |
| **`FDrawCallBudgetTrack`** | `Get(true)` 后**改用 `CurrentWorld->`** | **崩** |

`WindowsLowerMemoryTrack.cpp:594-616` 里甚至留着这个坑的历史注释：

> "Use Get(bEvenIfPendingKill=true) to also cover the window where the World is PendingKill but its memory (and the persistent GameInstance TimerManager) still exists."
> "old IsValid()-guarded code would have SKIPPED ClearTimer here, leaking a dangling timer on the persistent GameInstance TimerManager."

也就是说：**这个坑团队已经踩过、修过、写了注释，`DrawCallBudgetTrack` 是唯一没跟上的那个。** 它抄了 `Get(true)` 这一半，漏了"必须用局部变量"那一半。

---

## 四、命中条件（为什么会崩、为什么不是每局必崩）

### 4.1 崩的路径

1. 进入战斗：`NewStage == Battle` → `DrawCallBudgetTrack = FDrawCallBudgetTrack::Create(GetWorld())`（`GFGameInstance.cpp:326-327`），Track 绑定**战斗世界**。
2. 从战斗返回大厅/登录：Lua 侧 `GameStageCtrl:OnLevelHallState` 判断 `last_LEVEL_Fix == LevelBattle` → `SetGameStageType(Lobby)`（`GameStageCtrl.lua:85-88`）。注释明写"即将从战斗返回大厅"，且"虚拟关卡依赖真实关卡加载后 State 才会变化"。
3. 该调用发生在 `PostLoadMapWithWorld` 回调链里 → 旧 World 已 PendingKill → `Reset()` → 析构 → 崩。

### 4.2 为什么不是 100%

以下为代码推断（未复现验证）：

- 只有 `NewStage == Battle` 期间 Track 才有效；若某局 stage 停在 `Travel2Battle` 而未进 `Battle`，Track 为空，`Reset()` 无操作。
- 若 `SetGameStageType(Lobby)` 发生在 `LoadMap` **之前**（旧 World 仍有效），不会崩 —— 只有"加载完之后才切 stage"的路径才命中。
- 大厅若走虚拟关卡且在同一个 World 内切换（不触发 `LoadMap`），也不会命中。

结论：**"打完一局正常结算回大厅"是主要命中路径**，与 32 台设备 / 30 次的量级吻合。

---

## 五、修复建议

### 方案 A（最小改动，建议先合这个）

**保留 `Get(true)`，只把"使用方式"改掉。** 不能改成默认的 `Get()`（见 5.1 说明）。

```cpp
// DrawCallBudgetTrack.cpp
void FDrawCallBudgetTrack::EnableTracking(bool bEnable)
{
    // 必须 Get(true)：timer 挂在 GameInstance 的持久 TimerManager 上，World 死了也要能把 timer 摘掉
    UWorld* World = CurrentWorld.Get(/*bEvenIfPendingKill=*/true);
    if (!World)
    {
        return;   // 连对象内存都没了，timer 也已随之消失，无需清理
    }

    if (bEnable)
    {
        World->GetTimerManager().SetTimer(QueryTimerHandle,
            FTimerDelegate::CreateSP(this, &FDrawCallBudgetTrack::OnQueryDrawCallTimer), 1.0f, true);
    }
    else
    {
        World->GetTimerManager().ClearTimer(QueryTimerHandle);
    }
}

FDrawCallBudgetTrack::~FDrawCallBudgetTrack()
{
    EnableTracking(false);
    ResetLODDistanceScale();        // ★ 移到 if 外，见 6.1
    CurrentWorld.Reset();
}
```

要点：**函数体里绝不能再出现 `CurrentWorld->`**，一律用局部 `World`。

#### 5.1 为什么不能图省事改成 `CurrentWorld.Get()`（默认 bEvenIfPendingKill=false）

`Get(true)` 与 `Get()` 的差别（引擎源码）：

```cpp
// CoreUObject/Public/UObject/WeakObjectPtr.h:347-366  Internal_Get
return ((ObjectItem != nullptr) && GUObjectArray.IsValid(ObjectItem, bEvenIfGarbage))
       ? (UObject*)ObjectItem->Object : nullptr;

// CoreUObject/Public/UObject/UObjectArray.h:1109-1116
IsValid(FUObjectItem* Item, bool bEvenIfGarbage)
{
    return bEvenIfGarbage ? !Item->IsUnreachable()                       // 只要求"未判定不可达"
                          : !Item->HasAnyFlags(Unreachable | Garbage);    // Garbage 一律拒绝
}
```

| 调用 | 对 PendingKill 的 World | 结果 |
|---|---|---|
| `Get(true)` | 忽略 Garbage 标记 | 返回真实堆地址（内存仍在） |
| `Get()` / `operator->()` | 命中 Garbage 拒绝 | 返回 nullptr |

关键：`Get(true)` 返回非空 ⟺ **对象槽位还在、内存还在** ⟹ `this` 是有效地址 ⟹ 读 `this->OwningGameInstance` 不会 AV。
`operator->()` 返回 0 ⟹ 读 `0 + 0x1F0` 必崩。

而**为什么这里必须能拿到 PendingKill 的 World**：

```cpp
// World.cpp:7604-7607
FTimerManager& UWorld::GetTimerManager() const
{
	return (OwningGameInstance ? OwningGameInstance->GetTimerManager() : *TimerManager);
}
```

Game World 的 `OwningGameInstance` 不为空（`CleanupWorld` 不清它，World.cpp 全文件仅 7606/7611 两处引用），所以 timer 实际注册在 **GameInstance 的持久 TimerManager** 上，跨 World 存活。
若改用 `Get()`，World PendingKill 时返回 null → **跳过 `ClearTimer`** → timer 永久残留在持久 manager 里（`CreateSP` 弱引用保证不崩，但留下空转条目）。

这正是 `WindowsLowerMemoryTrack.cpp:601-609` 注释记录过的坑：

> "old IsValid()-guarded code would have SKIPPED ClearTimer here, leaking a dangling timer on the persistent GameInstance TimerManager."

**结论：`Get(true)` 是对的，错只错在没用它返回的指针。**

### 方案 B（治本：把清理时机提前到旧世界还活着的时候）

`UGFGameInstance::PreLoadMap` 目前只做了一次广播（`GFGameInstance.cpp:127-130`），可以在 `LoadMap` 之前（旧 World 仍有效）主动收掉所有绑在旧 World 上的 Track：

```cpp
void UGFGameInstance::PreLoadMap(const FString& InMapName)
{
    // 切图前 Old World 仍有效，先把绑定在它上面的 Track 收干净
    DrawCallBudgetTrack.Reset();
    LowerMemoryTrack.Reset();
#if PLATFORM_WINDOWS
    CPUUsageTrack.Reset();
    CameraHeightWPLoadingRangeTrack.Reset();
#endif
    OnPreLoadMap.Broadcast(InMapName);
}
```

注意：这会改变 `NotifyGameStageChanged` 里"每个 stage 重建 Track"的语义，需要确认 `LowerMemoryTrack` / `CPUUsageTrack` 是否依赖创建时机（它们和 DrawCall 不同，是每个 stage 都重建的）。建议只对 `DrawCallBudgetTrack` 先做，验证后再推广。

### 方案 C（架构级）

让 `FDrawCallBudgetTrack` 监听 `FWorldDelegates::OnWorldCleanup` 自行 `Shutdown()`，把"对象生命周期"和"World 生命周期"绑死，而不是靠 GameStage 变更被动析构。同类 Track 都适用。

---

## 六、附带发现的两个问题

### 6.1 `ResetLODDistanceScale()` 被放在 `if (World)` 里面 —— CVar 会残留

```cpp
if (UWorld* World = CurrentWorld.Get(true))
{
    EnableTracking(false);
    ResetLODDistanceScale();     // ← World 无效时不会执行
}
```

`ResetLODDistanceScale()` 只是设 `r.StaticMeshLODDistanceScale` 这个 CVar，**跟 World 没关系**。World 已死时跳过它，意味着退出战斗后 LOD 缩放可能停在动态调整后的值（最大到 2.0）而不是原来画质档的默认值 —— 会造成后续场景的**渲染表现/性能残留**，且现象是"偶发、难复现"。

按方案 A 把它移到 `if` 外面即可。

### 6.2 `if` 里取出的 `World` 变量实际上没被使用

```cpp
if (UWorld* World = CurrentWorld.Get(true))   // World 只在条件里用了一次
{
    EnableTracking(false);                    // 没用 World
}
```

编译器不会报错，但这是典型的"意图和实现脱节"信号 —— 一旦有人在 if 里加一行用 `World` 的逻辑，行为就会和下面 `CurrentWorld->` 不一致。

---

## 七、验证方式

1. **改前复现**：打一局战斗 → 正常结算返回大厅，观察是否必崩（若 lobby 走虚拟关卡可能不触发，需确认实际 `LoadMap` 路径）。
2. **改后验证**：在 `~FDrawCallBudgetTrack()` 里加一条日志：
   ```cpp
   if (World && !CurrentWorld.IsValid())
   {
       UE_LOG(LogTemp, Warning, TEXT("[DrawCallBudget] destructed while World PendingKill, skip ClearTimer"));
   }
   ```
   命中即证明走了 PendingKill 分支，且不再崩。
3. **回归面**：`r.StaticMeshLODDistanceScale` 在退出战斗后是否回到画质档默认值（验 6.1 的修复）。

---

## 八、给 TAPD 的一句话描述

> `FDrawCallBudgetTrack` 析构时对 PendingKill 的旧 World 使用 `TWeakObjectPtr::operator->`（等价 `Get()`，返回 nullptr），导致 `nullptr->GetTimerManager()` 在 `World.cpp:7606` 读 `this->OwningGameInstance`（偏移 0x1F0）崩溃。触发路径：异步过图 `LoadMap` 清理旧 World → `PostLoadMapWithWorld` → Lua `SetGameStageType(Lobby)` → `GFGameInstance.cpp:338` `DrawCallBudgetTrack.Reset()`。同目录 `LowerMemoryTrack` / `CPUUsageTrack` / `CameraHeightWPLoadingRangeTrack` 均已用局部 `World` 的正确写法，仅本类漏改。

---

## 九、作者与时间线（供追溯）

### 9.1 作者签名

| 位置 | 内容 |
|---|---|
| `DrawCallBudgetTrack.cpp:1` | `// Create by @CYH` |
| `DrawCallBudgetTrack.h:1` | `// Create by @CYH` |
| `GFGameInstance.cpp:327` | `DrawCallBudgetTrack = FDrawCallBudgetTrack::Create(GetWorld());	// Add by @CYH` |
| `GFGameInstance.h:104` | `TSharedPtr<class FDrawCallBudgetTrack> DrawCallBudgetTrack;	// Add by @CYH` |

即：类本体和挂接到 GameStage 生命周期的集成都出自 @CYH。
（`@CYH` 与本 bug 在 TAPD 的当前处理人「陈永昊」拼音缩写吻合，但无版控记录佐证，属推断。）

### 9.2 修同类问题的三连提交（文件系统时间戳，非提交记录）

| 时间 | 文件 | 修复对象 |
|---|---|---|
| 2026-12-02 20:55 | `WindowsLowerMemoryTrack.cpp` | **World 侧**：PendingKill 窗口，改用局部 `World`，留诊断注释 |
| 2026-12-03 23:04 | `WindowsCPUUsageTrack.cpp` | **World 侧**：同上手法 |
| 2026-12-04 23:22 | `DrawCallBudgetTrack.cpp` | **timer 侧**：改 `MakeShareable` + `CreateSP` 弱引用 |
| （12-04 当天，`Source` + `GameFundamental` + `GameUniverses` 下**仅此一个** .cpp 被改动） |

### 9.3 为什么偏偏漏了这一个

12/4 那次改动自带的两段新注释暴露了修复目标：

```cpp
// Create():        "Establish shared ownership first so that Initialize() can safely use AsShared()/CreateSP."
// EnableTracking(): "Use CreateSP so the delegate holds a weak reference to this object; if the track is
//                    destroyed before ClearTimer runs, the TimerManager will safely skip execution."
```

针对的是 **"Track 先死、timer 回调后触发"** 这一类崩溃（timer 侧）。
而本 bug 是 **"World 先死、Track 后死"**（World 侧）。两者崩溃栈相似、根因不同。

推断：12/4 在修 timer 侧时，`Get(true)` 这半句很可能是从 12/2 的 `LowerMemoryTrack` 沿用过来的"正确姿势"，但只沿用了判断条件，没有沿用"必须用局部变量访问"的用法。

### 9.4 为什么这个错误格外隐蔽（不宜简单归因为粗心）

1. **参数名有误导性**：写了 `bEvenIfPendingKill = true`，读代码的人会认为"这个对象已被接管"。
2. **`operator->` 是独立的一次查询**，不是"继续用上面那个指针"，且语义默认值不同。
3. **编译器不报警**：局部 `World` 在 if 条件中已被使用，不触发 unused 警告；`EnableTracking` 内的 `CurrentWorld->` 是合法成员访问。

### 9.5 结构性原因

`FDrawCallBudgetTrack` 与 `FWindowsLowerMemoryTrack` 的骨架完全同源（`Create` → `MakeShareable` → `Initialize` → `EnableTracking` → 析构清理），属复制粘贴产物。副本与原件之间没有任何同步约束——原件 12/2 修好，副本 12/4 修改时不会得到"同目录已修"的提示。

### 9.6 若要 100% 确认 12/4 改动者

本工作目录无 `.git` / `.svn` / `.p4` 元数据，无法从本地取提交记录。需查工蜂 / Perforce：
- 路径：`S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp`
- 时间窗：2026-12-04 23:22 前后

### 9.7 防复发建议

1. 统一入口，禁止裸用 `operator->`：
   ```cpp
   FORCEINLINE UWorld* GetWorldEvenIfPendingKill(const TWeakObjectPtr<UWorld>& Weak)
   {
       return Weak.Get(/*bEvenIfPendingKill=*/true);   // 全项目唯一出口
   }
   ```
2. 把四个 Track 的公共部分（`Create` / `Initialize` / `EnableTracking` / 析构清理）抽成基类模板，析构逻辑只存在一份。
3. Code Review checklist 增加一条：**看到 `TWeakObjectPtr` + `->` 组合，必须确认对象是否可能处于 PendingKill 窗口**。
