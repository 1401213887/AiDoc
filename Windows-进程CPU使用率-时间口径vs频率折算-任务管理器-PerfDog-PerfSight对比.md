# Windows 进程 CPU 使用率：时间口径 vs 频率折算（任务管理器 / PerfDog / PerfSight 对照）

对象：S1Game `WindowsCPUUsageTrack`（引擎侧）、任务管理器进程列、PerfDog v12.1 PC 端、PerfSight。
结论：引擎测**时间口径**，任务管理器测**频率折算口径**，两者中等负载差 25%~28%；**PerfDog PC 端与引擎一致**（实测 12.5% vs 12.4%）；PerfSight 有采集但无读取接口。
环境：AMD Ryzen 9 9950X，16 核 32 线程同构核，Windows 11 build 26100。

## 1. 结论速览

- 引擎现有算法测的是**时间占比**：Δ进程(kernel+user) ÷ Δ系统(kernel+user) × 100，分母实际等于「墙钟 × 逻辑核数」。数值本身准确，与 PDH 的 `\Process\% Processor Time` 一致。
- 任务管理器测的是**按频率折算后的占用**。约 12 线程满载时，它比时间口径高 25%~28%；整机饱和时两者趋同。
- 要对齐任务管理器，可在现有读数上乘 `min(整机 Utility, 100) ÷ 整机 Time`（3 秒滑窗），5 秒平均误差 0.2~1.3 个百分点，但整体仍系统性偏低 0.6~1.4 个百分点。
- **PerfDog 的 PC 端进程 CPU 与引擎同口径**：同为时间占比、不折算频率。4 线程满载实测 PerfDog 12.5%、引擎 12.4%~12.5%、任务管理器约 16%。
- PerfSight 采集的是同一批整机频率计数器，但 DLL 没有任何读取接口，**不能复用**。
- 引擎侧最该先修的是 `OpenProcess` 失败后静默失效：Shipping 下读数恒为 0、限流永不触发、且无任何报错。

## 2. 引擎现有算法：时间口径

一句话结论：引擎读的是「本进程占整机 CPU 时间的比例」，不是「整机有多忙」，也不含频率信息。

### 2.1 数据来源与公式

`FWindowsCPUUsageTrack::OnQueryCPUUsageTimerCallBack` 每秒触发一次，调用 `FPlatformMisc::GetCpuUsage`，后者转到 `FProcessCPUMonitorEx::GetCPUUsageByProcessTime`。

```
FWindowsCPUUsageTrack.cpp:151   bool bGetCpuUsage = FPlatformMisc::GetCpuUsage(CPUUsage);
WindowsPlatformMisc.cpp:4268   bool FWindowsPlatformMisc::GetCpuUsage(double& value)
WindowsPlatformMisc.cpp:134    bool GetCPUUsageByProcessTime(double& value)
```

计算分三步：

1. `GetProcessTimes` 取本进程累计 kernel + user 时间（`WindowsPlatformMisc.cpp:169`）。
2. `GetSystemTimes` 取系统累计 idle / kernel / user，三者相加作为总量（`WindowsPlatformMisc.cpp:170`）。
3. 两次采样做差后相除（`WindowsPlatformMisc.cpp:200`）。

```
processTimeDiff      = Δ(进程 kernel + user)
systemTimeDiff       = Δ(idle + kernel + user)
systemIdleTimeDiff   = Δidle
systemActiveTimeDiff = systemTimeDiff − systemIdleTimeDiff
value = processTimeDiff / systemActiveTimeDiff × 100
```

> **关键：分母等于墙钟 × 逻辑核数。** Windows 的 `GetSystemTimes` 返回的 kernel 时间已经包含 idle。代码先给总量加上 idle、再减掉 idle，两次抵消后分母只剩 Δ(kernel+user)。这不是「系统活跃时间」——如果按变量名 `systemActiveTimeDiff` 去「修正」成真实活跃时间，分母会随系统空闲而缩小，读数虚高数倍。

### 2.2 为什么是这个值

代入数字：32 逻辑核、4 线程满载，1 秒里进程用掉 4.0 s CPU 时间，系统总量增长 32.0 s，读数 4.0 ÷ 32.0 = 12.5%。这正好等于「任务管理器进程列的纯时间口径」，也和 PDH `\Process(x)\% Processor Time ÷ 逻辑核数` 对得上。

取舍：这个口径**可复现、不受温度与功耗策略影响**，代价是**不反映频率和大核/小核能力差异**——同样 50% 的占用，线程跑在大核和小核上实际干的活不同。

### 2.3 输出到哪些下游

- 阈值判断：`CPUUsage > GCPULimitPercent` 决定 Busy/Relaxed（`WindowsCPUUsageTrack.cpp:164`）。
- Niagara 预算：每次采样经 `OnNiagaraTick` 喂给 `FFXBudget::SetCPUUsage`（`WindowsCPUUsageTrack.cpp:173`、`WindowsCPUUsageTrack.cpp:440`）。
- Stat：`OnBeginFrame` 里写 `STAT_CPUUsage` 等计数器（`WindowsCPUUsageTrack.cpp:183`）。

## 3. 任务管理器：频率折算口径

一句话结论：任务管理器进程列把频率折算进了占用率，所以睿频时它比时间口径高；本机实测比值与 `% Processor Performance` 吻合。

### 3.1 怎么确认它是折算口径

没有逆向任务管理器本身，结论来自黑盒实测：本机 12 线程满载时引擎读数 37.3%、任务管理器 47.3%，比值 1.27，与同时刻整机 `% Processor Performance`（约 123%~127%）一致。

进程级 `% Processor Utility` 拿不到：`Process V2` 对象只提供 `% Processor Time` / `% User Time` / `% Privileged Time`，没有 Utility；Utility 只存在于整机或按核的 `Processor Information`。

### 3.2 对齐公式

```
任务管理器 ≈ 引擎读数 × Σ min(整机Utility, 100) / Σ 整机Time    （3 秒滑窗求和）
```

两个必须注意的点：

1. **整机 Utility 必须截到 100。** 整机饱和时任务管理器不再给进程额外加频率折算。24 线程满载不截 100 会算出 82.6%，实际 69.0%，误差 13.6 pp。
2. **PDH 读 Utility 必须加 `PDH_FMT_NOCAP100`。** 格式化值默认截到 100，睿频时会被提前截断，比值就错了。

### 3.3 整机比值为什么要滑窗

进程自身读数很稳（逐秒标准差约 0.2），抖的是整机 Utility / Time 比值：在本机观察区间内逐秒在 0.89~1.45 之间跳动，由其它进程的突发负载造成。不平滑进程读数、只对整机比值取 3 秒滑窗（`ΣUtility / ΣTime`），逐秒抖动从任务管理器的 2~3 倍降到持平。3 秒与 5 秒效果接近，10 秒更平但反应变慢。

## 4. PerfDog PC 端：同为时间口径

一句话结论：PerfDog 的 Windows 进程 CPU 与引擎算法一致——时间占比、按逻辑核归一、不做频率折算；已用实测坐实。

### 4.1 采集链路

PerfDog v12.1 是 Java 前端（`PerfDog.jar` 380 MB），Windows 采集端是打包在 jar 内的 `windows/x64/PerfDogServer.exe`（16 MB），通过 gRPC（`windows_collector.proto`）把 `Performance` 消息发给前端。

`Performance` 消息里与 CPU 相关的字段：

| 字段 | 内容 | 含义 |
|---|---|---|
| `cpu` | `StatCPU{user, kernel, system}` | 本进程 CPU |
| `systemCPU` | `SystemCPU{idx, user, kernel}` | 每核占用 |
| `systemCPUClock` / `coreCPUClock` | 频率值 | 整机 / 每核频率，独立指标 |
| `treeCpu` | `StatCPU` | 进程树 CPU |
| `cpuSchedule` | ETW 调度数据 | 线程级调度 |

### 4.2 计算方式

采集端导入 `GetProcessTimes`、`NtQuerySystemInformation`，以及 PDH（但 PDH 只用于 `\Processor(_Total)\% Processor Time` 和 GPU 计数器）。前端处理类 `com/perfdog/core/a7` 的方法 `Qf` 中，进程 CPU = `getUser() × 100 + getKernel() × 100`，即时间口径；频率作为独立曲线展示。

PerfDog 的「Normalized」归一化 CPU 只出现在 Android 侧：通用数据结构有 `NormalizedCpuUsage` 字段，Android 导出的 xlsx 也有 `AppCPU[%] Normalized` 列；Windows 处理类不引用该字段。

### 4.3 实测坐实

用 PerfDog 挂测试进程跑 4 线程满载：PerfDog 显示约 12.5%。这一组数字同时排除了两种可能：

- 若按单核归一，应显示约 400%（4 线程 / 32 核 = 12.5%，单核口径即 400%）——不是。
- 若做了频率折算，应接近任务管理器的约 16%——不是。

所以 PerfDog 与引擎在 PC 上可以直接互相印证，拿 PerfDog 的数据对照引擎 CPU 阈值没有口径问题。

## 5. PerfSight：有采集、无读取接口

一句话结论：PerfSight 采 CPU，数据只往后台走；DLL 不提供任何读取接口，Windows 侧的查询函数是空壳，不能当实时数据源复用。

### 5.1 采集什么

插件是对闭源 `PerfSight.dll`（4.7 MB）的薄封装，只做动态加载和转发。Windows 采集策略通过 `PerfSight::Strategy` 传入，含 `cpu_info_enbale` 和 `cpu_info_interval`（`PerfSightBridge.h:15`、`PerfSightBridge.h:21`），对应策略 ID `kPcCpuInfoSwitch` / `kPcCpuInfoInterval`（`PerfSightDefine.h:13`、`PerfSightDefine.h:18`）。

DLL 导入 `pdh.dll`，内嵌的计数器路径有：

- `\Processor Information(_Total)\% Processor Time`
- `\Processor Information(_Total)\% Processor Utility`
- `\Processor Information(_Total)\% Processor Performance`
- `\Processor Information(_Total)\Processor Frequency`

另外还有 `GPU Process Memory(pid_...)` 和 `GPU Engine(pid_...)`。

### 5.2 为什么不能复用

1. **没有导出接口。** DLL 的 51 个 `PS_*` 导出全是 `Set*` / `Post*` / `Mark*` / `InitContext`，唯一的 Get 是 `PS_GetSDKVersion`。
2. **插件查询函数在 Windows 上是空壳。** `TApmHelper::GetApmInfo` 只在 Android / iOS 分支实现，末尾直接 `return 0`（`TApmHelper.cpp:1536`）。枚举里虽然有 `CpuUsage = 11`（`TApmHelper.h:451`），在 PC 上调它只会拿到 0。频率查询同样：`TApmHelper.cpp:1549` 与 `TApmHelper.cpp:1565` 都只在 Android / Harmony 分支有效。
3. **数据只往后台走。** 采集结果经 `PS_PostValue*` 上报 APM 后台，适合看长期趋势，不适合喂给每秒一次的 Busy/Relaxed 判断。

能借鉴的是它的**方法**：它采的那四个计数器正是对齐任务管理器所需的，照着同样的思路自己用 PDH 读即可，不依赖第三方。

## 6. 实测数据

测试工具 `cpu_usage_ui.exe`：同一进程内产生可控负载，同时读引擎算法、折算算法，并用 UI Automation 读任务管理器界面。误差单位均为百分点。

### 6.1 引擎算法 vs 任务管理器

| 负载 | 任务管理器 | 引擎算法 | 折算算法 | 引擎逐秒误差 | 折算逐秒误差 |
|---|---|---|---|---|---|
| 1 线程 100% | 4.35% | 3.11% | 4.11% | 1.24 | 0.73 |
| 4 线程 100% | 16.88% | 12.43% | 16.21% | 4.44 | 1.49 |
| 8 线程 100% | 32.96% | 24.86% | 32.31% | 8.10 | 1.94 |
| 12 线程 100% | 47.70% | 37.12% | 46.83% | 10.58 | 2.53 |
| 16 线程 100% | 62.83% | 49.58% | 61.94% | 13.24 | 2.53 |
| 20 线程 100% | 76.28% | 61.83% | 75.72% | 14.45 | 3.15 |
| 24 线程 100% | 80.24% | 73.12% | 79.51% | 7.12 | 2.97 |
| 32 线程 100% | 84.27% | 83.83% | 83.83% | 3.94 | 3.94 |
| 8 线程 50% 占空比 | 16.74% | 12.22% | 16.16% | 4.52 | 1.32 |
| 16 线程 30% 占空比 | 19.64% | 14.82% | 19.18% | 4.82 | 1.25 |

差距随负载先增后减：中等负载睿频最高，差距最大（16 线程达 13.24 pp）；整机饱和后睿频下降，差距收窄（32 线程仅 3.94 pp）。

### 6.2 折算算法加 3 秒滑窗后

| 负载 | 任务管理器 | 折算算法 | 折算逐秒标准差 | 任务管理器逐秒标准差 | 平均误差 | 平均偏差 |
|---|---|---|---|---|---|---|
| 4 线程 100% | 16.66% | 16.06% | 0.88 | 0.78 | 1.07 | -0.60 |
| 12 线程 100% | 47.89% | 46.94% | 1.35 | 1.35 | 1.48 | -0.95 |
| 20 线程 100% | 74.78% | 73.40% | 2.58 | 2.09 | 2.03 | -1.38 |
| 8 线程 50% | 16.72% | 16.01% | 0.66 | 0.61 | 0.81 | -0.71 |

加滑窗前，折算算法逐秒抖动是任务管理器的 2~3 倍；滑窗后两者持平。折算算法仍系统性偏低 0.6~1.4 pp，负载越高偏得越多，原因未查清（推测整机平均值低于负载线程所在核的频率）。

### 6.3 与 PDH 时间口径对照

稳定负载下，引擎算法与 PDH `\Process(x)\% Processor Time ÷ 逻辑核数` 均值一致（12 线程：37.30% vs 37.34%），确认引擎算法本身没有计算错误。

## 7. 引擎代码缺陷与改进建议

一句话结论：数值是对的，问题都在实现细节和限流策略上；按优先级先修「静默失效」，再定口径。

| 级别 | 问题 | 位置 | 建议 |
|---|---|---|---|
| 高 | 句柄失败静默失效：申请了不必要的 `PROCESS_VM_READ`，被安全软件拦截时 Shipping 读数恒为 0、限流永不触发且无报错 | `WindowsPlatformMisc.cpp:127` | 改用 `GetCurrentProcess()`；失败记 Warning 并统计次数 |
| 高 | 口径未定：阈值是按「任务管理器看到的百分比」还是「时间占比」定义，决定要不要换折算算法 | `WindowsCPUUsageTrack.cpp:164` | 先定口径再改代码；只需「本进程多忙」就保持现状 |
| 中 | 无迟滞：单点读数 + 单阈值会来回翻转，每次翻转写一轮 CVar 并切 IO 线程池 | `WindowsCPUUsageTrack.cpp:406` | 几秒滑动平均 + 进出双阈值 |
| 中 | 「原值」保存与恢复不稳：LuxGI 原值为 0 时永不恢复；worker 数无条件恢复成 −1；运行期改动会被旧值覆盖 | `WindowsCPUUsageTrack.cpp:325` | 记录「是否真的改过」标志，只恢复自己改过的项 |
| 中 | 变量名误导：`systemActiveTimeDiff` 实为「墙钟 × 逻辑核数」 | `WindowsPlatformMisc.cpp:197` | 改名并加一行注释 |
| 低 | `checkf` 在非首帧失败时会崩（Dev / Editor） | `WindowsCPUUsageTrack.cpp:152` | 降级为 Warning，保持上一次的值 |
| 低 | Stat 里核数用物理核，分母是逻辑核，口径不一致 | `WindowsCPUUsageTrack.cpp:190` | 改用 `NumberOfLogicalProcessorCount` |

### 7.1 若要落地折算算法

在 `WindowsCPUUsageTrack` 里加一个 PDH 查询，每秒读 `\Processor Information(_Total)\% Processor Time` 与 `\Processor Information(_Total)\% Processor Utility`（后者加 `PDH_FMT_NOCAP100`），按 3 秒窗口求和后乘到现有读数上。PDH 初始化失败时退回现有算法，不影响原有功能。

## 8. 工具、复现与未覆盖

一句话结论：所有结论都能用同一套工具复现；未覆盖的部分集中在机型差异，不影响当前口径结论。

### 8.1 工具

- 测试程序：`C:\Users\djangozhang\cpu_usage_test\cpu_usage_ui.exe`（源码 `cpu_usage_ui.cpp`，`build_ui.bat` 用 MSVC BuildTools 编译）。GUI 里可设线程数与占空比，三色折线分别为引擎算法、折算算法、任务管理器。
- 无头模式：`cpu_usage_ui.exe --auto <线程数> <占空比0-1> <秒数> <输出前缀>`，自动拉起任务管理器、跑负载、写 CSV 与 summary。
- 原始数据：`cpu_usage_test\newalgo\`（无滑窗）、`cpu_usage_test\smooth\`（3 秒滑窗）。
- PerfDog 提取物：`C:\Users\djangozhang\perfdog_extract\`，只做静态字符串与字节码查看，未执行。

### 8.2 复现步骤

1. 关掉其它占用 CPU 的程序，记录空载整机占用。
2. 运行 `cpu_usage_ui.exe`，设 4 线程 / 100%，等 3 秒让任务管理器界面就绪。
3. 读底部统计行，比较三列均值。
4. 用 PerfDog 挂同一进程，记录其显示值；与引擎、任务管理器三者对照。

### 8.3 未覆盖

- 只在一台 AMD 9950X（16 核 32 线程、同构核）上测过；Intel 大小核、超过 64 核（多 processor group）没有数据。
- 折算公式是经验拟合，不是任务管理器源码逻辑；系统性偏低 0.6~1.4 pp 的原因未查清。
- 任务管理器只验证了 Windows 11 build 26100。
- PerfDog 只实测 4 线程满载一组；`treeCpu`（含子进程）是否影响界面读数未单独验证——测试进程没有子进程。

> 行号基线：F:\GR_Release_F 工作区 2026-12-11 快照。PerfDog 结论基于 v12.1.260616 静态逆向 + 4 线程满载实测。
