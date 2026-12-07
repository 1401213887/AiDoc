# S1Game 编辑器启动 NeoRing 耗时优化：无用资源预加载审计与 -EditorFastStartup 参数化

> 工程 D:/GR_DevTest（UE 5.5.4 ++GR+DevTest）· 地图 /Game/Maps/NeoRing/NeoRing · 2026-12-07

**结论**：编辑器打开 NeoRing 的 135.5s 里，绝大部分不是引擎慢，而是四类只有运行时才需要的重型预加载被同步执行了——Wwise 音频事件 9822 个 LoadObject（11.3s）、Rush 怪物 26 条配置整链加载（阻塞 17.3s，连带 53 次 StateTree 编译）、Content 目录全量 FileCache 扫描（34.4s 后台）、16 万个废弃资产参与 AssetRegistry 索引。统一收进启动参数 `-EditorFastStartup` 后：135.5s → 98.0s（干净对照 129.5s → 98.0s，省 31.4s），不带参数时三项指标完全回退。地图加载本身（WorldPartition initialize）未优化。

## 1. 结论与数据

优化没有动渲染、没有动资源格式，只做了一件事：把编辑器场景编辑用不到、但启动时被同步拉进来的资源摘出去。

| 指标 | 原路径（不带参数） | 加速路径（-EditorFastStartup） | 变化 |
|---|---|---|---|
| Total Editor Startup Time | 129.473s | **98.043s** | -31.4s（-24%） |
| Wwise LoadObject 数量 | 9822 | 28 | -99.7% |
| StateTree 编译次数 | 53 | 0 | -100% |
| Content 目录 FileCache 扫描 | 1 次（34.4s 后台） | 0 次 | 消除 |
| Engine 初始化前耗时 | 94.4s | 46.8s | -47.6s |

两次测量的 AssetRegistry Discovery 分别为 13.33s / 13.43s，后台环境可比。

为什么原路径是 129.5s 而不是最初 135.5s：最初基线测于 2026-12-04，此后 `Content/Delete` 的 15.99 万个废弃资产一直移在 `S1Game/Content_Disabled/`，AssetRegistry 缓存从 1909.7 MiB 缩到 1664.3 MiB。该动作属文件操作、不受启动参数控制。彻底复原需把两个目录移回 `Content/`。

## 2. 启动耗时构成

引擎初始化前占 69%（94.4s / 135.5s），其中至少 43.6s 可摘掉；真正的地图加载只占 37s。

| 阶段 | 时间段 | 耗时 | 主要内容 |
|---|---|---|---|
| 进程启动 → 首行日志 | 21:28:41 → 21:28:44 | 3.2s | DLL 早期加载 |
| 引擎 Preinit | 21:28:44 → 21:29:00 | 15.8s | ini（941 条 LogConfig）、D3D12 RHI、Streamline |
| 插件 StartupModule | 21:29:00 → 21:29:11 | 11.2s | Python 3.11、CEF3、Steam SDK |
| 类/CDO 加载 | 21:29:11 → 21:29:24 | 13.2s | Default__ 对象、Niagara 组件构造 |
| **Wwise 永久加载** | 21:29:24 → 21:29:35 | **11.3s** | 9823 个 FPermanentLoadModule LoadObject |
| **框架预热** | 21:29:36 → 21:30:08 | **32.3s** | 22 个骨骼网格 15.15s、53 次 StateTree、294 次 Niagara |
| Engine Init 收尾 | 21:30:08 → 21:30:15 | 7.4s | TextureStreaming、事务系统 |
| NeoRing 地图加载 | 21:30:16 → 21:30:53 | 37.4s | WorldPartition initialize 29.5s |
| 收尾 → 帧循环 | 21:30:53 → 21:31:05 | 11.6s | Pak 挂载、LuxGI 初始化 |

优化后（98.043s 实测）：引擎初始化前 46.8s，地图加载 51.2s（其中 WP initialize 40.1s）。

同时段三条后台任务抢磁盘 IO：
- `AssetRegistryGather 37.78s`（Discovery 15.22 / Gather 3.82 / StoreResults 18.74，Wall 130.13s）
- `FileCache 扫描 Content 34.38s` + `检索 MD5 17.21s`（`FileCache.cpp:336`）
- AssetRegistry 缓存 8 个 bin 共 1.9GB，每次启动读写各一次

设计取舍：AssetRegistry 初始加载在启动期走阻塞分支，每帧最多占用主线程 `MaxSecondsPerFrameToUseInBlockingInitialLoad = 5.0f`（`AssetRegistry.cpp:163`）。换来的是资产浏览器一打开就完整，代价是启动期主线程被周期性占用，也是后台扫描与地图加载互相拖慢的原因。

## 3. 无用资源审计：17 秒的同步阻塞

`UMonsterConfigStore` 在编辑器预览世界里把 26 条 Rush 怪物配置逐行 `LoadSynchronous()` 成硬引用，一条配置就是一条完整资产链的入口（`MonsterConfigStore.cpp:165`）。

链路：`UMonsterConfigStore::AnalyseRushMonsterConfigDataTable` → 26 行配置 → `Row->RushMonsterData.LoadSynchronous()`（同步阻塞 17.3s）→ 硬引用 `UFTRushMonsterData` × 26 → 引用链带出：SK_Boss01/02 骨骼网格（2.4s）、StateTree 编译 ×53（约 6.0s）、MonsterAbilities 技能蓝图、AbilitySystem 对象 ×96、Niagara 组件构造。

怎么找到的：靠日志静默区间定位同步阻塞。22:13:30.518 进入加载分支，到 22:13:47.79 连续 17.3 秒没有任何日志，这是 `LoadSynchronous` 独占主线程的典型特征。

| 被连带加载的内容 | 数量 | 编辑器场景编辑是否需要 |
|---|---|---|
| SK_Boss01 / SK_Boss02 骨骼网格 | 2 个（3.15s） | 否 |
| Rush 怪物 StateTree 编译 | 53 次（Elite_01~14 / Boss_01 / Fly_03 / Orc_01~02 / CommonStateTree） | 否 |
| AbilitySystem 对象创建 | 96 次 | 否 |
| MonsterAbilities 技能蓝图 | 若干 | 否 |

调用方审计：`GetRushMonsterDataByID()` 只有 4 个调用点，全部是运行时逻辑——`MonsterSpawnPoint.cpp:450`、`MonsterCheatManagerExtension.cpp:1671`、`GeSkillAction_MonsterSummoning.cpp:797`、`MonsterSpawnExecutor.cpp:50`。

其他类别审计：

| 类别 | 结论 |
|---|---|
| 动画（AnimSequence / AnimMontage / ABP） | 日志中仅 4 条 Animation 警告，无加载记录，不是问题 |
| 武器资产（59 处路径 + 18 个骨骼网格） | 落在 WP init 内；NeoRing 是 BR 地图，武器生成点/拾取物是场景组成，属合理加载 |
| Niagara 组件（294 次构造） | 多为 CDO 构建，随场景 actor 走，未发现明确冗余 |
| Streamline / DLSS（225 + 96 条日志） | 独立线程、横跨全程，不在主线程关键路径 |

## 4. 四项优化的作用机制

四项改动的共同点：把运行时才需要的东西变成编辑器按需，而不是删功能或降画质。

### 4.1 关闭 Auto Reimport 内容目录监控（-8.2s）

`FAutoReimportManager::StartupModule` 会为每个受监控目录建 FileCache，对 Content 全量扫描并计算 MD5。证据：`Scanning file cache for 'Content/' took 34.38s` + `Retrieving MD5 hashes took 17.21s`。

开关是 `UEditorLoadingSavingSettings::bMonitorContentDirectories`（`EditorLoadingSavingSettings.h:129`），引擎原本无命令行开关，因此在 `AutoReimportManager.cpp:283` 加参数判断。代价：源文件（.fbx/.png）改动不再自动导入。

### 4.2 移出 Content/Delete 废弃区（-1.36s，间接）

内容库共 1,186,984 个 .uasset。Delete 相关合计 159,911 个（13.5%）：
- `Content/Delete`：30,420 个 uasset + 555 个 umap
- `Content/__ExternalActors__/Delete`：129,491 个（废弃地图遗留的 world partition actor）

移出后 AssetRegistry 缓存 1909.7 MiB → 1664.3 MiB，Gather 30.08s → 24.63s。文件操作，不受启动参数控制。

### 4.3 跳过 Wwise 事件全量预加载（-10.8s）

`FPermanentLoadModule::StartupModule` 把 `AkAudioEventPath` 下所有音频事件 `StaticLoadObject` 进内存，目的是让运行时音频调用不卡顿。9822 个 LoadObject 里 9794 个（99.7%）来自 `/Game/WwiseAsset/Event`。

编辑器场景编辑不需要常驻。改动在 `PermanentLoad.cpp:111`。游戏进程仍加载，行为不变。

### 4.4 Rush 怪物数据延迟加载（约 -20s）

编辑器预览 World 下只把 26 条软路径记进 `PendingMonsterDataPaths`（`MonsterConfigStore.cpp:165`），`GetRushMonsterDataByID` 首次查询时才 `TryLoad`（`MonsterConfigStore.cpp:196-215`）；运行时（PIE/Game/DS）仍走同步加载，以 `World->IsGameWorld()` 为分界。

## 5. 启动参数 -EditorFastStartup 的实现

三个判断点共用同一个参数，不带参数时每个判断都为 false，代码路径与改动前完全一致。

| 判断点 | 目标 | 规模 | 模块 |
|---|---|---|---|
| `PermanentLoad.cpp:111` | Wwise 事件预加载 | 9822 个 LoadObject | PermanentLoad |
| `MonsterConfigStore.cpp:165` | Rush 怪物数据 | 26 条同步加载 | FTRushModeCore |
| `AutoReimportManager.cpp:283` | 内容目录监控 | Content 全量扫描 | UnrealEd（引擎） |

```cpp
// PermanentLoad.cpp:111-112
const bool bFastStartup = GIsEditor && FParse::Param(FCommandLine::Get(), TEXT("EditorFastStartup"));
const bool bShouldPreloadAkEvents = !bFastStartup || bPreloadAkEventsInEditor;

// MonsterConfigStore.cpp:165
if (IsEditorFastStartup() && World && !World->IsGameWorld())
{
    PendingMonsterDataPaths.Add(Row->MonsterId, Row->RushMonsterData.ToSoftObjectPath());
    continue;
}

// AutoReimportManager.cpp:283-287
const bool bEditorFastStartup = GIsEditor && FParse::Param(FCommandLine::Get(), TEXT("EditorFastStartup"));
if (Settings->bMonitorContentDirectories && !bEditorFastStartup)
{
    SetUpDirectoryMonitors();
}
```

用法：

```
UnrealEditor.exe S1Game.uproject /Game/Maps/NeoRing/NeoRing -EditorFastStartup
```

逃生口：`PermanentLoad.PreloadAkEventsInEditor 1` 可在带参数启动时强制恢复 Wwise 预加载（`PermanentLoad.cpp:21-24`），用于需要在编辑器里完整验证音频的场景。

## 6. 测量方法与噪声控制

同一个参数在不同时刻能测出 98s / 176s / 207s，差异来自 AssetRegistry 后台扫描与地图加载抢磁盘 IO，不是优化失效。

| 启动方式 | Gather / Discovery | WP init | Startup Time | 是否可用 |
|---|---|---|---|---|
| 带参数（刚编译完） | 58.22s / 27.55s | 98s（1:38） | 207.059s | 否，系统恢复期 |
| 带参数（恢复中） | 58.67s / 19.27s | 69s（1:09） | 176.656s | 否 |
| 不带参数（稳定） | 30.25s / 13.33s | 27.8s | 129.473s | 是 |
| 带参数（稳定） | 30.28s / 13.43s | 40.1s | 98.043s | 是 |

规则：
1. 比对必须在系统稳定后做；引擎模块重编译后的前 1-2 次启动不可用（文件缓存冷、DDC 重建）。
2. 先看 `AssetRegistryGather` 的 Discovery 是否可比，再比总耗时。
3. 至少测两次，取第二次或中位数。
4. 断言要落到具体指标（LoadObject 数、StateTree 次数、FileCache 扫描次数），不能只看总时间。

## 7. 已知问题与遗留项

| 项 | 说明 | 影响 |
|---|---|---|
| Content/Delete 已移出 | 15.99 万资产在 `S1Game/Content_Disabled/`，P4 显示 missing | 下次 sync 会拉回；不影响启动 |
| 6 条 Delete 资产缺失警告 | `/Game/Delete/LuxGI/LightmassDebugData`、`/Game/Delete/Liyi/GAR/WeaponAdditivePose/ABPM_WeaponAdditivePose` 等被 LuxGI 与 EditorUtilityToolExtension 引用 | Warning 级，编辑器正常启动 |
| DDC key 不稳定 | 22 个骨骼网格全部打 `The derived data key is different after the build` | 约 14.2s，引擎/DDC 层问题，未处理 |
| 地图加载未优化 | WorldPartition initialize 27.8s ~ 40.1s | 第四档，按需求未做 |
| 引擎初始化前半段 43.4s | Preinit 15.8s + 模块 11.2s + CDO 13.2s；154 个启用插件 | 继续压需裁剪插件，风险高 |

## 8. 附：逐档收益与文件清单

| 阶段 | Startup Time | 本档收益 | 累计 |
|---|---|---|---|
| 基线 | 135.514s | - | - |
| 第一档 关 Auto Reimport | 127.311s | -8.20s | -8.20s |
| 第二档 移出 Delete 区 | 125.951s | -1.36s | -9.56s |
| 第三档 跳过 Wwise 预加载 | 115.177s | -10.77s | -20.34s |
| 复测 | 111.782s | - | -23.73s |
| 怪物延迟加载 | 89.019s / 91.452s | 约 -20.8s | -44.5s |

各档之间系统状态不同，累积值仅供参考；最终结论以第 1 节干净对照为准。

| 文件 | 改动 |
|---|---|
| `S1Game/Plugins/PermanentLoad/Source/PermanentLoad/Private/PermanentLoad.cpp` | 加 `-EditorFastStartup` 判断与 CVar 逃生口 |
| `S1Game/Source/FTRushModeCore/Subsystem/Components/MonsterConfigStore.cpp` | `IsEditorFastStartup()` + 延迟加载分支 + 按需加载 |
| `S1Game/Source/FTRushModeCore/Subsystem/Components/MonsterConfigStore.h` | `PendingMonsterDataPaths` 成员 |
| `UE5EA/Engine/Source/Editor/UnrealEd/Private/AutoReimport/AutoReimportManager.cpp` | 参数判断后跳过 `SetUpDirectoryMonitors` |

所有改动均已 `p4 edit`，未提交。回滚：`p4 revert` 上述四个文件。
