# 交接文档：S1Game 崩溃分析（TAPD 1168880148001289242 / World.cpp:3642 check）

> 交接时间：2026-11-25 12:50
> 交接原因：上下文用尽，转到新会话继续
> 接手要做的事：**编译 → 覆盖 exe → 复现验证**（代码已改完，只差验证）

---

## 0. 30 秒速览

| 项 | 内容 |
|---|---|
| 崩溃 | `UNREAL_ASSERT_EXCEPTION(0x00004000)`，`check()` 失败于 `World.cpp:3642` |
| 根因 | **ZXB 非阻塞取消补丁引入的竞态**：`HasRemainingWork()` 漏算 `bPendingCancellation`，导致 Level 被提前标记"组件已注册"，残留批次卡在队列里 |
| 代码 | ✅ **已改完**（`AsyncRegisterLevelContext.cpp` 两处），❌ **未编译、未验证** |
| 当前卡点 | 编译中断在 **220/527**，`F:\GR_Release_F\S1Game\Binaries\Win64\S1Game.exe` 还不存在 |
| 下一步 | ① 续编（增量，约 10 分钟）→ ② `stage_exe.py` 覆盖包体 → ③ `set_build_version.py --cl 1307066` → ④ 跑大厅反复触发 Flush → ⑤ 确认 3642 / 1977 两处 check 不再触发 |

---

## 1. 任务背景

| 项 | 值 |
|---|---|
| TAPD bug | https://www.tapd.cn/tapd_fe/68880148/bug/detail/1168880148001289242 |
| CrashSight | https://crashsight.qq.com/crash-reporting/crashes/6a5434988d/7a0629f6f28f14e13900e96d0b9fcba0d/report?pid=10 |
| CrashSight appId | `6a5434988d` = 代号GR / PC |
| 崩溃包体 | `Beta_Test.0.1307066`，影响设备 1 台 |
| 包体路径 | `D:\DownLoad\grgame\custom\Beta_Test\S1Game\1307066\Win64\S1Game_Beta_Test_0.1307066.1307066.1307066_1307066_Development_Win64` |
| 包体 pdb | 上面这个目录下 `S1Game\Binaries\Win64\S1Game.pdb`（4.4 GB） |
| 源码树 | `F:\GR_Release_F`（引擎 `F:\GR_Release_F\UE5EA`） |
| 源码 CL | 1312475（**比包体的 1307066 新**，所以跑测要谎报版本） |

UE 5.5.4 源码引擎 + 平级工程布局。`check()` 在 Development 包里会触发 `UNREAL_ASSERT_EXCEPTION`，Shipping 里被编译掉。

---

## 2. 根因（已确认，证据齐全）

### 2.1 断言原文（从 dump 字符串里读出来的）

```
Assertion failed: !Level->bAreComponentsCurrentlyRegistered || !AsyncRegisterLevelContext
|| !AsyncRegisterLevelContext->HasRemainingWork() [File:...\World.cpp] [Line: 3642]
```

### 2.2 崩溃栈（pdb 符号化后，已验证）

```
00 KERNELBASE!RaiseException
01-05 ReportAssert -> FWindowsErrorOutputDevice::Serialize -> LogfImpl -> AssertFailedImplV -> CheckVerifyFailedImpl
06 S1Game!`UWorld::AddToWorld'::`103'::Impl::ExecCheckImplInternal+0x2e     <- 断言在这里
07 S1Game!UWorld::AddToWorld+0x1b20
08 S1Game!ULevelStreaming::UpdateStreamingState+0x183                        <- MakingVisible 分支
09 (inline) FStreamingLevelPrivateAccessor::UpdateStreamingState
0b (inline) UWorld::FlushLevelStreaming::__l2::<lambda_1>::operator()
0c S1Game!UWorld::FlushLevelStreaming+0x11d                                  <- 同步阻塞式 Flush
0d S1Game!UHallSceneSubsystem::FlushStreamLevel+0x3e9                        <- 业务层 C++ 入口
0e+ UFunction::Invoke -> ProcessEvent -> FFunctionDesc::CallUE -> Lua
```

**触发路径**：Lua RPC 回调（`FUEConnectModule::Tick` → `LuaSockStream::OnPbRpcCall`）→ `UHallSceneSubsystem::FlushStreamLevel()` → `World->FlushLevelStreaming(Full)` → `UpdateLevelStreaming` → `UpdateStreamingState` → `World->AddToWorld(Level, MakingVisible)`。

`UHallSceneSubsystem::FlushStreamLevel` 源码在 `F:\GR_Release_F\S1Game\Source\S1FrontEnd\Private\SubSystem\HallSceneSubsystem.cpp:85-94`：

```cpp
void UHallSceneSubsystem::FlushStreamLevel()
{
    if (!bEnableFlushStreamLevel) { return; }
    if (UWorld* World = GetWorld()) { World->FlushLevelStreaming(EFlushLevelStreamingType::Full); }
}
```

Lua 侧调用点在 `F:\GR_Release_F\S1Game\Content\Script\Client\Modules\Hall\Subsystem\BP_HallSceneSubsystem.lua`（约 300-330 / 415-470 行）。

### 2.3 dump 现场字段（cdb + pdb 实测，非推断）

**崩溃帧 `UWorld::AddToWorld` 的局部变量**

| 变量 | 值 | 含义 |
|---|---|---|
| `this` (UWorld) | `0x0000025c68817480` | |
| `Level` | `0x0000025bad82a900` | |
| `AsyncRegisterLevelContext` | `0x0000025baad9f160` | |
| `NumComponentsToUpdate` | **10** | `GLevelStreamingComponentsRegistrationGranularity`，说明走的是**增量模式**（带时间片） |
| `bIsGameWorld` | true | |
| `StartWorkUnitsRemaining` | 15 | |

**ULevel 状态**

| 字段 | 值 | 解读 |
|---|---|---|
| `bAreComponentsCurrentlyRegistered` | **1** | 3574 行每次进 AddToWorld 都会先清 0，所以这是**本次调用内**刚 Finalize 置上的 |
| `bAlreadyUpdatedComponents` | 0 | 3647 行还没执行，确实挂在 3642 |
| `IncrementalComponentState` | 0 (Init) | Finalize 分支的收尾动作 |
| `CurrentActorIndexForIncrementalUpdate` | 0 | 同上 |
| `PendingVisibilityState` | 1 (MakingVisible) | |
| `bIsAssociatingLevel` | 1 | |
| `bAlreadyMovedActors` / `bAlreadyShiftedActors` | 1 / 1 | MoveActors、ShiftActors 阶段已过 |
| `Actors.Num` | 31 | |

**FAsyncRegisterLevelContext 状态（关键）**

| 字段 | 值 | 解读 |
|---|---|---|
| `AsyncAddPrimitiveQueue.AddPrimitivesArray.ArrayNum` | **1** | `HasRemainingWork()` 为真的**直接原因**：还剩 1 批没处理 |
| `AsyncAddPrimitiveQueue.NextBatch.ArrayNum` | 0 | |
| `AsyncAddPrimitiveQueue.AsyncTask.Batches.ArrayNum` | 0 | 任务侧已无批次 |
| `AsyncAddPrimitiveQueue.AsyncTask.Task.Pimpl.Reference` | **0x0** | 异步任务已被 `Reset()` |
| `AsyncAddPrimitiveQueue.bPendingCancellation` | **false** | 取消后的延迟回收**已经执行过** |
| `bCanLaunchNewTasks` | **false** | 回收进队列的这批**没人处理** |
| `bIncrementalRegisterComponentsDone` | **true** | 所有 Actor 都已注册完 |
| `SendRenderDynamicDataPrimitivesQueue`（两个队列） | 0 / 0 | 与该队列无关 |

> ⚠️ 残留那批里有几个组件**读不到**：minidump 没收录那块堆内存（`dq 0x25ee1973540` 返回 `??`）。`FCancellationToken::bCanceled` 同样读不到（`std::atomic<bool>` 且内存未收录）。**不要猜这两个值。**

### 2.4 机制：`HasRemainingWork()` 看不见"取消后还没回收"的工作

原始实现（`AsyncRegisterLevelContext.cpp:193` 改前）：

```cpp
bool FAsyncAddPrimitiveQueue::HasRemainingWork() const
{
    return !AsyncTask.IsCompleted() || !AddPrimitivesArray.IsEmpty() || !NextBatch.IsEmpty();
    //      ↑ 没算 bPendingCancellation
}
```

取消发出后，被跳过的组件还留在 `AsyncTask.Batches` 里。**任务一跑完，`HasRemainingWork()` 就返回 false，可实际还有活没干。** 那些组件要等下一次 `Tick()` 的回收分支才被 `Insert(..., 0)` 塞回 `AddPrimitivesArray`。

### 2.5 完整时间线（8 步）

1. **上一次 AddToWorld**：所有 Actor 已注册完，在自旋等最后一个异步任务时时间片超时 → 走 ZXB 非阻塞取消，`bPendingCancellation = true`（`World.cpp:3615-3634`）。析构时的 `Tick()` 发现任务还没完，保持 pending，直接返回。
2. `FlushLevelStreaming` 的 `while` **紧循环**几微秒后又进 AddToWorld，时间片是新的，继续自旋。
3. `OnIncrementalRegisterComponentsDone()`（`ActorComponent.cpp:232`）先调 `Tick()`：看到 pending 且任务未完成，在 277 行 `return false`（**正确**）。
4. **竞态窗口**：紧接着调 `HasRemainingWork()`，任务恰好在这两步之间跑完 → 返回 false，被误判"全部完成"。
5. 进 Finalize：`Level.cpp:1977` 的 `check(!AsyncRegisterLevelContext.IsValid() || !HasRemainingWork())` **被同一个 bug 骗过** → `bAreComponentsCurrentlyRegistered = true`。
6. 跳出循环，`World.cpp:3639` 执行 `SetCanLaunchNewTasks(false)`。
7. 3640 行作用域结束，`FRegisterComponentContext` 析构 → `Process()` → `Tick()` 这时才执行**延迟回收**，把被跳过的组件 `Insert` 回 `AddPrimitivesArray`（于是那 1 批出现了）。但 `bCanLaunchNewTasks == false`，`AsyncRegisterLevelContext.cpp:331` 直接跳过，不处理。
8. `World.cpp:3642` check 失败 → 崩溃。

**为什么能确定是第 7 步的回收 Insert**：Finalize 之后再调 `AddPrimitive` 会先撞上 `check(!bIncrementalRegisterComponentsDone)`（`AsyncRegisterLevelContext.cpp:85`），所以回收 Insert 是唯一可能的来源。dump 里"pending=false、Task 已 Reset、队列剩 1 批、bCanLaunch=false"正好是**回收执行完但没被消费**的样子。

### 2.6 为什么偏偏是 FlushLevelStreaming 路径

正常逐帧 streaming 下，下次进 AddToWorld 要等约 16ms，任务早跑完了，第一个 `Tick()` 就能正常回收。**Flush 的 while 紧循环让"取消后马上回来自旋等待"变成常态**，任务完成的时刻经常落进第 3、4 步之间的窗口。

补充（上一轮的结论，仍成立）：`World.cpp:3615-3634` 那段 ZXB 补丁用 `GetIsInBlockTillLevelStreamingCompleted()` 做分支条件，而该 counter **只在 `BlockTillLevelStreamingCompleted`（`World.cpp:4609`）里递增**，`FlushLevelStreaming` 路径不设这个标记，所以补丁对这条路径实际上是失效的。这是"为什么这条路径特别容易中"的另一半原因。

### 2.7 Shipping 隐患（线上可能有反馈）

Shipping 里 `check()` 被编译掉，同样的竞态**不会崩**，但残留那批组件不会创建 SceneProxy，表现为**大厅场景偶现物体不可见**。如果线上有这类反馈，很可能是同一个根因。

---

## 3. 已完成的代码改动（唯一改动文件）

**文件**：`F:\GR_Release_F\UE5EA\Engine\Source\Runtime\Engine\Internal\Streaming\AsyncRegisterLevelContext.cpp`
**注意**：`F:\GR_Release_F` **不是 git 仓库**（`git status` 报 not a repository），没法 `git diff` 看改动，下面是改后的实际内容。

### 改动 1：`FAsyncAddPrimitiveQueue::HasRemainingWork()`（约 195-205 行）

```cpp
bool FAsyncAddPrimitiveQueue::HasRemainingWork() const
{
#pragma region Engine ZXB
    // [ZXB] bug=1168880148001289242：非阻塞取消后，被跳过的组件仍滞留在 AsyncTask.Batches 中，要等下一次 Tick 才回收进 AddPrimitivesArray。
    // 若不计入 bPendingCancellation，任务在 Tick 与本函数之间恰好跑完时会误报"无剩余工作"，
    // 导致 Level 提前 Finalize(bAreComponentsCurrentlyRegistered=true)，随后 FRegisterComponentContext 析构时回收出的组件
    // 因 bCanLaunchNewTasks=false 残留在队列中，触发 World.cpp AddToWorld 中的 check(!bAreComponentsCurrentlyRegistered || !HasRemainingWork())。
    return bPendingCancellation || !AsyncTask.IsCompleted() || !AddPrimitivesArray.IsEmpty() || !NextBatch.IsEmpty();
#pragma endregion
}
```

### 改动 2：析构函数"已完成但未 Tick"分支（约 185-191 行）

```cpp
    // [ZXB] 已完成但未经 Tick 收尾的批次也要 Reset，否则 AsyncAddInFlight 残留会让组件的帧末更新永久被跳过
    if (AsyncTask.IsValid() && AsyncTask.IsCompleted())
    {
        AsyncTask.Reset();
        // [ZXB] bug=1168880148001289242：HasRemainingWork() 已计入 bPendingCancellation，析构时任务已结束则一并清掉，避免下方 check 误报
        bPendingCancellation = false;
    }
#pragma endregion
    check(!HasRemainingWork());
```

### 改动后的行为

| 场景 | 改前 | 改后 |
|---|---|---|
| 任务在 `Tick` 和 `HasRemainingWork` 之间刚好跑完 | 误判"做完了"→ 提前 Finalize → 3642 崩 | 返回 false，Level 停在注册阶段，下次 `Tick` 回收后在循环内处理掉 |
| 作用域结束才回收 | Level 已被标为注册完成 → 崩 | Level 还没标完成，3642 条件成立，下次 AddToWorld 接着处理 |
| `Level.cpp:1977` 的 check | 可能被骗过 | 只要还有没回收的组件就进不了 Finalize |
| Shipping 包 | 残留组件没 SceneProxy，物体不可见 | 组件不会丢 |

### 调用点核对结论（已逐个看过）

`ActorComponent.cpp:233` / `Level.cpp:1977` / `World.cpp:3642` / `Tick()` 结尾（约 379 行）/ 析构函数 —— 均不受负面影响的语义变化。

另专门核查过"等待任务时清掉批次导致回收丢组件"：`WaitForAsyncTask()` 只在 `bPendingCancellation == false` 时可达，**不存在**。

唯一行为变化：Flush 路径上若时间片未用完，循环会多空转一会儿等已取消任务退出；取消后任务很快结束，开销可忽略。

---

## 4. 编译环境改造（**接手必读，否则会卡在同样的坑**）

### 4.1 现象

首轮全量编译（1602 actions）到 951 时变得极慢，日志里 **194 条 `exit code 9001`**：

```
SetFileInformationByHandle ... (Access is denied.) -> exit code 9001
```

UBT 随后对同一 action **自动回退到非 UBA 重编**（所以不是真的编译失败，日志里 0 条 `: error`），但拖慢约 20%。

### 4.2 根因

1. UBA 在本机对 **F: 盘的 `.obj` 替换/删除稳定失败**（F 盘是本地 NTFS 固定盘，文件属性正常，怀疑实时扫描类驱动短暂持有句柄）。
2. **`-NoUBA` 命令行参数无效**：`XmlConfig.ApplyTo(TargetOptions)` 在命令行解析**之后**执行，XML 会覆盖命令行。
3. **只关 `bAllowUBAExecutor` 还不够**：`bAllowUBALocalExecutor` 的 getter 是 `bAllowUBAExecutor || 私有字段`，而**私有字段默认就是 `true`**。日志里写的是 "Unreal Build Accelerator **local** executor"，就是它。两个都必须显式关。

### 4.3 已改的三份配置（全部改为 false）

| 文件 | 备份位置 |
|---|---|
| `F:\GR_Release_F\UE5EA\Engine\Saved\UnrealBuildTool\BuildConfiguration.xml`（**真凶，原本是 true**） | `E:\AiTemp\BuildConfiguration.engine-saved.bak.*.xml` |
| `C:\Users\djangozhang\AppData\Roaming\Unreal Engine\UnrealBuildTool\BuildConfiguration.xml` | `E:\AiTemp\BuildConfiguration.user.bak.*.xml` |
| `F:\GR_Release_F\S1Game\Saved\UnrealBuildTool\BuildConfiguration.xml`（工程级，优先级最高） | 原文件是空模板 |

三处都写了：

```xml
<bAllowUBAExecutor>false</bAllowUBAExecutor>
<bAllowUBALocalExecutor>false</bAllowUBALocalExecutor>
```

验证结果：日志里 `Unreal Build Accelerator` / `UbaSessionServer` **0 次**，`exit code 9001` **0 次**，改用本地并行执行器（16 进程）。

> ⚠️ **XML 注释里不能出现 `--`**，字符 `--` 会让 XML 解析失败（踩过一次）。

> ⚠️ **别忘了杀残留进程**：12:21 那次被中断的 UBT 子进程没死，一直用旧配置跑、占着日志文件（表现为 `Device or resource busy`）。用 `taskkill //F //PID <pid> //T` 清掉。

### 4.4 构建脚本参数（`build_s1_client.py`）

```bash
PY="C:/Users/djangozhang/.workbuddy/binaries/python/versions/3.13.12/python.exe"
SKILL="C:/Users/djangozhang/.workbuddy/skills/S1Game自动化Debug/scripts"

"$PY" "$SKILL/build_s1_client.py" \
  --project "F:/GR_Release_F/S1Game/S1Game.uproject" \
  --engine-root "F:/GR_Release_F/UE5EA" \
  --config Development \
  --extra-args=-EnableLQGAPSystem \
  --log /tmp/s1build.log
```

- **必须显式给** `--project` / `--engine-root`：脚本默认自动探测会定位到 `C:\GR_main`（另一棵树），编错代码树。
- **必须带 `-EnableLQGAPSystem`**：包体 pak 是加密的（85 GB），不带这个读不了 pak。
- 脚本只调 UBT，**不 cook、不 stage、不 pak**，产物直接落 `S1Game\Binaries\Win64\`。
- 脚本结尾会 `unlink` 旧日志，本机被 WorkBuddy safe-delete 拦截会**抛异常**；处理办法是先把旧日志 `mv` 走（`E:\AiTemp`），让脚本跳过 unlink。

---

## 5. 当前进度（接手从这里继续）

| 项 | 状态 |
|---|---|
| 首轮全量编译 | 1602 actions，被 UBA 拖到 951 后中断（进程残留，已 kill） |
| 关 UBA 后重跑 | 527 actions（增量），编到 **220/527（42%）被用户中断** |
| `S1Game.exe` | ❌ **不存在**（`F:\GR_Release_F\S1Game\Binaries\Win64\` 里只有 DLL，没有 exe / pdb） |
| 日志 | `F:\GR_Release_F\S1Game\Saved\S1GameAutomationDebug\build_S1Game_Development.log`，113,630 字节 |
| 编译进程 | 已全部结束 |

**续编命令就是上面 4.4 那条**，增量应该只补剩下的 307 个 action（约 10 分钟量级）。日志文件在的话先 `mv` 到 `E:\AiTemp\` 再跑。

---

## 6. 复现与验证方案（**未执行，接手要做**）

### 6.1 编译

见 4.4，等到 `S1Game.exe` + `S1Game.pdb` 出现在 `F:\GR_Release_F\S1Game\Binaries\Win64\`。

### 6.2 覆盖进包体

```bash
"$PY" "$SKILL/stage_exe.py" \
  --package "D:/DownLoad/grgame/custom/Beta_Test/S1Game/1307066/Win64/S1Game_Beta_Test_0.1307066.1307066.1307066_1307066_Development_Win64" \
  --exe "F:/GR_Release_F/S1Game/Binaries/Win64/S1Game.exe" \
  --check-only     # 先看计划，确认后再去掉这个参数
```

会**自动备份**出厂 exe；回滚用 `--restore`。

### 6.3 谎报版本（源码 CL 1312475 vs 包体 1307066）

```bash
"$PY" "$SKILL/set_build_version.py" \
  --package "<上面那个包体路径>" --cl 1307066
```

跑完用 `--restore` 还原。

### 6.4 服务器（CL 1307066，实测可查）

```bash
curl "http://grgame-dir.sarosgame.com/hall/game_server?branch=beta_test&bincl=1307066"
```

2026-11-25 12:45 实测返回（**host 必须用域名，不能填裸 IP**）：

| 服名 | host | port |
|---|---|---|
| 海员偶像后援团 | `lobby-test.grgame.qq.com` | 13971 |
| Beta_Test商业化测试服4 | `lobby-test.grgame.qq.com` | 13795 |
| Beta_Test场景测试3服 | `lobby-test.grgame.qq.com` | 13779 |
| release场景测试1服 | `lobby-test.grgame.qq.com` | 13775 |
| release运营测试服2 | `lobby-test.grgame.qq.com` | 13975 |

服务器会重部署，**每次跑之前重新 curl 确认**。

### 6.5 触发路径（关键：要打出"取消"分支）

目标是让 `AddToWorld` 的**时间片超时 + 非阻塞取消**稳定发生，然后紧接着再进 AddToWorld。

三条可选：

1. **业务路径**（最贴近线上）：大厅里反复触发 Lua RPC → `FlushStreamLevel`。需要先进大厅。
2. **调小粒度**（更容易中）：启动参数或控制台把 `GLevelStreamingComponentsRegistrationGranularity` 调到很小（比如 1~2），让 10 个组件的批次更容易超时。
3. **控制台直调**：`UHallSceneSubsystem::FlushStreamLevel` 是 UFUNCTION（`BlueprintCallable`），可用 `ke *` / 蓝图控制台，或在 Lua 里 `HallSceneSubsystem:FlushStreamLevel()`。取子系统的 Lua 方法见 `F:\GR_Release_F\S1Game\Content\Script\Common\Utils\CommonUtil.lua`（约 470-500 行）。

### 6.6 判据

| 判据 | 期望（改后） | 改前 |
|---|---|---|
| `World.cpp:3642` check | 不触发 | 崩 |
| `Level.cpp:1977` check | 不触发 | 可能被绕过 |
| Level 状态 | 要么 registered=true 且 `HasRemainingWork()==false`，要么 registered=false | registered=true 但队列剩 1 批 |
| 大厅物体 | 全部可见 | 偶现缺失（Shipping） |

跑测工具：`loop_runner.py`（能力 2/6），配置在 `C:\Users\djangozhang\.workbuddy\skills\S1Game自动化Debug\config.json`。默认 case `neoring_rs`（≈42 min），`config.json` 里 `package.root` / `server.*` 需要填（刻意不给内置默认值）。

---

## 7. 关键路径速查

| 用途 | 路径 |
|---|---|
| 断言点 | `F:\GR_Release_F\UE5EA\Engine\Source\Runtime\Engine\Private\World.cpp:3642`（ZXB 补丁在 3615-3634；`FlushLevelStreaming` 约 5155-5206；`BlockTillLevelStreamingCompleted` 4555、4609） |
| 已改文件 | `...\Engine\Internal\Streaming\AsyncRegisterLevelContext.cpp`（析构 ~176-193，`HasRemainingWork` ~195-205，`Tick` ~254-380） |
| Finalize check | `...\Engine\Private\Level.cpp:1977`；`IncrementalUpdateComponents` 1886 起；`IncrementalRegisterComponents` 2067 |
| 完成回调 | `...\Engine\Private\Components\ActorComponent.cpp:232` `OnIncrementalRegisterComponentsDone()`；ZXB check 在 155 行 |
| 业务入口 | `F:\GR_Release_F\S1Game\Source\S1FrontEnd\Private\SubSystem\HallSceneSubsystem.cpp:85-94`（`SetFlushStreamLevelEnabled` 在 229） |
| 同款入口 | `S1FrontEnd\Private\SubSystem\LobbySceneSubsystem.cpp:92`、`S1FrontEnd\Hall\HallSceneMgr.cpp:65` |
| Lua 调用 | `S1Game\Content\Script\Client\Modules\Hall\Subsystem\BP_HallSceneSubsystem.lua`（300-330 / 415-470） |
| dump 与脚本 | `E:\AiTemp\crash_7a0629f6\`（`crash.dmp` 1.5 MB、`img\KERNELBASE.dll`、`k1..k12.txt` 脚本 + `.log` 输出） |
| 编译日志 | `F:\GR_Release_F\S1Game\Saved\S1GameAutomationDebug\build_S1Game_Development.log` |
| 当日工作日志 | `F:\GR_Release_F\.workbuddy\memory\2026-11-25.md`（结论已追加） |

---

## 8. 已知坑（都踩过，别重踩）

1. **构建脚本默认定位到 `C:\GR_main`** —— 必须显式 `--project` / `--engine-root` 指向 F 树。
2. **`-NoUBA` / `-NoUBALocal` 命令行无效** —— 被 XML 覆盖，只能改 `BuildConfiguration.xml`，且两个开关都要关。
3. **XML 注释里不能有 `--`**。
4. **构建脚本结尾 `unlink` 被 safe-delete 拦** —— 先把旧日志 `mv` 到 `E:\AiTemp\`。
5. **被中断的 UBT 子进程不会自动死** —— 会继续用旧配置跑并占着日志（`Device or resource busy`）。用 PowerShell 查 `Win32_Process` 拿 CommandLine 确认启动时间，再 `taskkill //F //PID <pid> //T`。
6. **cdb 分析 minidump 的坑**：
   - 缺 `KERNELBASE.dll` 映像时栈只能展开 3 帧。要从微软符号服务器手动下对应 build 的 DLL：
     `curl -H "User-Agent: Microsoft-Symbol-Server/10.0.0.0" http://msdl.microsoft.com/download/symbols/KERNELBASE.dll/<TIMESTAMP><SIZE>/KERNELBASE.dll`
   - Git Bash 下要 `MSYS2_ARG_CONV_EXCL='*'` 防止路径被改写（否则报 "not a valid store"）。
   - dump 上下文**不允许改寄存器**（`r rsp=` 会报 Bad register error），别想着伪造栈帧。
   - `kn = a b c d` 报 Range error —— x64 正确写法是 `k = <rsp> <rip> <count>`（3 个参数）。
   - `-c` 内联命令容易挂起，改用 `-cf 脚本文件 < /dev/null` + `timeout 280` + 输出重定向。
   - **minidump 只收录部分堆内存**：这次 `AddPrimitivesArray[0]` 的批次内容和 `FCancellationToken::bCanceled` 都读不到（`??`）。**读不到就写"读不到"，不要推断。**
7. **F 树不是 git 仓库** —— 改代码没有版本回滚依托，动引擎前自己先备份。
8. **包体从未运行过** —— `Saved` 目录不存在，`LocalVersion.txt` 是原始值，跑测前必须谎报版本（6.3）。

---

## 9. 未决 / 待确认

- [ ] **代码未编译验证**（最重要）。
- [ ] **未复现验证**：改后 3642 / 1977 是否真的不再触发，需要按第 6 节跑。
- [ ] **`World.cpp:3626` 有句旧注释写"World.cpp:3634"**，check 现在实际在 3642 行 —— 没动，要不要顺手改掉由波哥定。
- [ ] **业务层缓解未做**：建议 `UHallSceneSubsystem::FlushStreamLevel` 不要在 RPC 回调里同步 Flush，改成请求式（下一帧处理），或直接用 `bEnableFlushStreamLevel` 关掉。这是治标但收益明确的一步，等波哥拍板。
- [ ] **Shipping 线上隐患未排查**：若线上有"大厅偶现物体不可见"的反馈，可能与同一根因有关。
- [ ] 另外两处同款 `FlushStreamLevel`（`LobbySceneSubsystem.cpp:92`、`HallSceneMgr.cpp:65`）是否也要按业务层方案调整。

---

## 10. 给接手 Agent 的建议顺序

1. 读第 4 节，确认三份 `BuildConfiguration.xml` 仍是 `false`（可能被别的构建改回去）。
2. 续编（4.4），确认 `S1Game.exe` 产出。
3. 按 6.2 / 6.3 覆盖 exe + 谎报版本。
4. 按 6.5 触发，盯 6.6 的判据。
5. 若仍崩：抓新 dump，重点看 `bPendingCancellation` 是否仍为 true 却 `HasRemainingWork()==false` —— 那说明还有第二条漏算路径（例如 `NextBatch` 在别处被清空）。
6. 验证通过后，把结论补进 `F:\GR_Release_F\.workbuddy\memory\2026-11-25.md`，并把本文件的"未决"清单勾掉。
