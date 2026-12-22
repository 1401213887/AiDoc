# PerfDog CPU 使用率计算原理逆向（PC 端：PDH + 进程快照，40ms 采样，2026-12-22）

PerfDog v12.1.260616 PC 端 · PerfDogServer.exe（PE x64, sha256 2a31079e…）+ PerfDog.jar com/perfdog/core/a7.class · rizin 0.9.1 静态反汇编 + 内嵌 FileDescriptorProto 解析 + javap

对象：PerfDog v12.1.260616 PC 端。采集进程 `windows/x64/PerfDogServer.exe`（16,436,272 字节，PE x64，sha256 `2a31079e83e41a71ffe3fc5632f11ce83832407af9cbb9c48700fa127ce1e8b2`，从 `PerfDog.jar` 内提取）与桌面端 `PerfDog.jar`（`com/perfdog/core/a7.class`）。工具链：rizin 0.9.1 线性反汇编、内嵌 protobuf 描述符解析、`javap` 字节码检查。

一句话结论：**PC 端 AppCPU% = (ΔUserTime + ΔKernelTime) ÷ (Δt × 逻辑核数) × 100**，其中进程时间来自 `NtQuerySystemInformationEx`（class 0x6B）进程快照的 100ns 计数，代码里 ÷10000 转毫秒；**TotalCPU% 直接取 PDH 计数器 `\Processor(_Total)\% Processor Time`**（0–100，原样使用）。采样节拍 40ms（25Hz），时间戳是 QPC 换算的毫秒。两者都是时间占比，不含频率归一化，不区分大小核。

关键数字：Windows 进程快照 class = 0x6B(107)；时间换算常量 10000.0；时钟除数 = QPC 频率/1000（每毫秒 tick 数）；采样周期 40.0ms；`Performance.time` 主路径存毫秒×1e6（纳秒）；Android 侧 1074 个 1s 样本验证 TotalCPU = 8 核均值，平均绝对误差 0.386 个百分点。

## 1. 结论与公式速览

一句话结论：AppCPU 是「本进程 user+kernel CPU 时间占整机能力（墙钟 × 逻辑核数）的比例」，TotalCPU 是 Windows PDH 给出的整机时间片占比；原生侧算比例、桌面端只对 user/kernel 乘 100。

```
Δt(ms)          = 本次采样毫秒 - 上次采样毫秒
N               = 逻辑处理器数量（logicalProcessor 容器求和）
capacity        = Δt(ms) × N                       // 单位：core·ms

AppUser%        = ΔUserTime_ms   / capacity × 100
AppKernel%      = ΔKernelTime_ms / capacity × 100
AppCPU%         = (ΔUserTime_ms + ΔKernelTime_ms) / capacity × 100

TotalCPU%       = PDH \Processor(_Total)\% Processor Time   // 已是 0–100
```

| 指标 | 数据来源 | 计算方式 | 单位 / 范围 |
|---|---|---|---|
| AppCPU%（进程） | NtQuerySystemInformationEx(class 0x6B) 进程快照：`+0x28 UserTime`、`+0x30 KernelTime`（100ns） | 先 ÷10000 得毫秒，Δ 累加进桶；`min(桶, capacity)` 后 ÷ capacity | 0..1 比例（原生）→ 桌面 ×100 得 0–100% |
| TotalCPU%（整机） | PDH `\Processor(_Total)\% Processor Time` | PdhGetFormattedCounterArrayW 取格式化值，原样写入 system | 0–100%（已是百分比） |
| 采样时刻 Performance.time | QPC tick ÷ (freq/1000) = now_ms | 主路径写入 `now_ms × 1e6`（纳秒） | ns（与 TimeInfo.timeNs 对应） |
| 频率归一化 | PC 端无 | StatCPU 只有 user/kernel/system 三个字段 | — |

代入数字（完整演算见图 2）：8 逻辑核、40ms 窗口内进程用掉 12ms user + 4ms kernel。capacity = 40×8 = 320 core·ms；user = 12/320 = 3.75%，kernel = 4/320 = 1.25%，AppCPU = 5.00%；若同拍 PDH `_Total` 为 57.0%，则 TotalCPU = 57.0%。单核跑满一拍恰好是 40/320 = 12.5%。

> 图 1：PerfDog PC 端 CPU 使用率全景数据流：OS 快照 → handlers::CPU::execute → StatCPU proto → 桌面端换算（图文版见同名 HTML；关键数值已写入正文表格/列表）

> 图 2：数值演算示例：8 核、40ms、12ms user + 4ms kernel → AppCPU 5.00%（图文版见同名 HTML；关键数值已写入正文表格/列表）

## 2. 进程 CPU 时间来源：NtQuerySystemInformationEx 快照（class 0x6B）

一句话结论：进程的 user/kernel 时间不是 PerfDog 自己维护的计数器，而是每拍从 Windows 进程快照里读出来的原始累计值；解析器只是把快照里的记录指针收集成向量，没有逐字段拷贝。

查询调用链：`PerfDogServer.exe@0x1401e98a0` 动态解析 `NtQuerySystemInformationEx` 并转发参数（解析失败日志 `getProc(NtQuerySystemInformationEx) failed`），调用点 `PerfDogServer.exe@0x1401e7b22`。SystemInformationClass 由 `PerfDogServer.exe@0x1401e7b0e`（`mov r9d, 4`）与 `PerfDogServer.exe@0x1401e7b19`（`lea edx, [r9+0x67]`）算得 0x6B（107）。缓冲区不足时在 `PerfDogServer.exe@0x1401e7a93` 翻倍重试，判定条件是 STATUS_INFO_LENGTH_MISMATCH（0xc0000004，`PerfDogServer.exe@0x1401e7310`）。

快照解析器 `PerfDogServer.exe@0x1401e7740` 逐记录遍历：最小记录 0x50 字节，下一条偏移 = 当前偏移 + `dword[rec+0x04]`（`PerfDogServer.exe@0x1401e77ba`）；遍历时把记录指针 push 进 `vector<void*>`（`PerfDogServer.exe@0x1401e78a3` 调用 `PerfDogServer.exe@0x1401e7360`）。因此 `+0x28/+0x30` 没有字段写入代码——值来自 OS 快照本身。

CPU 采集器按目标 pid 匹配记录：`handlers::CPU::execute` 遍历 service+0x40 的进程列表，比较 `[entry+0x50]` 与 `[this+0x10]`（pid）；命中后取 `[entry+0x28]` 与 `[entry+0x30]` 两个 int64，送 `PerfDogServer.exe@0x1402b43c0` 转换：`cvtsi2sd` 后除以 `[0x1408cc648]` = 10000.0（`PerfDogServer.exe@0x1402b43c8`），即 100ns tick ÷ 1e4 = 毫秒。

> 注：边界说明：class 0x6B(107) 是 Windows 11 上的未文档化扩展进程信息类（文档化的近亲是 5 / 57 / 148），记录头布局与经典 SYSTEM_PROCESS_INFORMATION 不同（长度字段在 +0x04，而非 +0x00）。execute 读取的 +0x28/+0x30（100ns 时间）与 +0x50（pid）仍与经典结构的 UserTime/KernelTime/UniqueProcessId 偏移一致，语义按经典结构对应。

## 3. 计算核心：handlers::CPU::execute 的容量、分桶与比例

一句话结论：execute 用「Δt × 逻辑核数」做容量，把 user/kernel 两个累计桶按容量截断后除以容量得到 0..1 比例；先扣 user 再扣 kernel，因此两者之和不会超过 1（AppCPU 封顶 100%）。

- 定位：RTTI `.?AVCPU@handlers@@`，vtable `PerfDogServer.exe@0x1408cc178`，`execute` 入口 `PerfDogServer.exe@0x1401ec260`。
- 进程时间读取：`PerfDogServer.exe@0x1401ec42b`（[rbx+0x28] UserTime）与 `PerfDogServer.exe@0x1401ec437`（[rbx+0x30] KernelTime）各 call 一次 `0x1402b43c0`，结果存入 xmm6/xmm7。
- 累计桶：`PerfDogServer.exe@0x1401ecc40` 计算 `delta = 新累计值 − 旧累计值` 并加进桶；user 桶在 [this+0x20]，kernel 桶在 [this+0x30]（首次采样由 `PerfDogServer.exe@0x1401ecc00` 初始化）。
- 容量：`PerfDogServer.exe@0x1401ec748` 取 `Δt = t_now − [this+0x18]`；`PerfDogServer.exe@0x1401ec754` 乘逻辑核数（`mulsd xmm6, xmm0`）；核数由 `PerfDogServer.exe@0x1401e8840` 对 logicalProcessor 容器逐项求 `(end−begin)/8` 累加得到（空指针日志串 `logicalProcessor | process | system is nullptr` 在 `PerfDogServer.exe@0x1408cc188`）。
- 截断取用：`PerfDogServer.exe@0x1401ec75f` 调 `0x1401ecc10` 取 `min(user桶, capacity)`；剩余容量 = capacity − 已取，`PerfDogServer.exe@0x1401ec772` 再调 `0x1401ecc10` 取 `min(kernel桶, 剩余)`。
- 比例：`PerfDogServer.exe@0x1401ec77b`（`divsd xmm7, xmm6`）与 `PerfDogServer.exe@0x1401ec77f`（`divsd xmm8, xmm6`）。
- 写回：`PerfDogServer.exe@0x1401ec7ae` 写 `StatCPU+0x10 = user`，`PerfDogServer.exe@0x1401ec7b3` 写 `+0x18 = kernel`，`PerfDogServer.exe@0x1401ec7be` 写 `+0x20 = system`（来自 `PerfDogServer.exe@0x14015d1e0`）。

> 图 3：handlers::CPU::execute 内部流程：取进程时间 → 转毫秒 → 累桶 → 按 capacity 截断 → 除容量 → 写 StatCPU（图文版见同名 HTML；关键数值已写入正文表格/列表）

## 4. 整机 CPU 来源：PDH `\Processor(_Total)\% Processor Time`

一句话结论：TotalCPU 不走进程快照，而是系统自带的 PDH 性能计数器；这个值本身就是按时间片统计的 0–100 百分比，与频率无关、与大小核无关。

PDH（Performance Data Helper）是 Windows 性能计数器 API，perfmon 里的计数器路径都通过它读取。PerfDog 用到的导入：`PdhOpenQueryW`、`PdhAddCounterW`、`PdhCollectQueryData`、`PdhGetFormattedCounterArrayW`、`PdhCloseQuery`；`getSystemCPUUsage`（`PerfDogServer.exe@0x14015d1e0`）经 `PerfDogServer.exe@0x140155200` 取数组后，在 `PerfDogServer.exe@0x14015535e` 调 `PdhGetFormattedCounterArrayW` 取格式化值，返回一个 double。计数器路径字符串 `\Processor(_Total)\% Processor Time` 位于 `PerfDogServer.exe#0x8bb908`（文件偏移）。

语义：`% Processor Time` 的定义是 `1 − Δidle/Δtotal`，按每个逻辑处理器的时间片统计后汇总到 `_Total`。所以 8 个 E 核各忙 50% 和 8 个 P 核各忙 50% 都显示 50%；2.4GHz 与 5.0GHz 跑满一秒也显示相同值。

> 注：口径差异：Win11 任务管理器改用 `\Processor Information(_Total)\% Processor Utility`，那个计数器会按频率折算、可超过 100%。PerfDog 用的是经典的 `\Processor(_Total)\% Processor Time`，因此与「时间口径」一致，不反映睿频收益。

## 5. 采样循环、时间戳单位与 proto 传输

一句话结论：主循环每 40ms 一拍，时间戳 `now_ms` 来自 QPC tick ÷ (频率/1000)，按处理耗时补偿睡眠；handler 收到的是毫秒，proto 的 `Performance.time` 主路径存的是毫秒×1e6 的纳秒值。

主采样循环 `PerfDogServer.exe@0x140276ce0`：每拍 `PerfDogServer.exe@0x140276d30` 调时钟函数取 now_ms 存入 xmm6；`PerfDogServer.exe@0x140276e83` 调采样方法 `0x140276b00`，其中 `PerfDogServer.exe@0x140276c0a` 把 xmm6 作为 xmm1 传给每个 handler 的 execute（`PerfDogServer.exe@0x140276c0d` call [vtable+8]）。处理完在 `PerfDogServer.exe@0x140276e88` 再取 now_ms，`PerfDogServer.exe@0x140276e8d` 减得 elapsed(ms)；阈值常量 `PerfDogServer.exe@0x1408d3ce8` = 40.0（double 0x4044000000000000），`PerfDogServer.exe@0x140276e9c` 装 40（0x28），`PerfDogServer.exe@0x140276ea1` 减 elapsed，`PerfDogServer.exe@0x140276ea3` 调 Sleep(ecx)。

时钟函数 `PerfDogServer.exe@0x1402b41a0`：首次调用时 `PerfDogServer.exe@0x1402b42e9` 调 QueryPerformanceFrequency 拿 freq，在 `PerfDogServer.exe@0x1402b42a3`–`PerfDogServer.exe@0x1402b42a9` 将 freq ÷ 1000.0 得到「每毫秒 tick 数」，`PerfDogServer.exe@0x1402b42b1` 写入 `[0x140b8b590]`；之后 `PerfDogServer.exe@0x1402b4286` 取 QPC 计数，`PerfDogServer.exe@0x1402b428c` 除以该除数返回毫秒。

> 注：易错点：`[0x140b8b590]` 在静态文件里是 0，除数在运行时才由 `QueryPerformanceFrequency()/1000` 写入。若只读静态值会把它误判成「秒」——本文作者第一轮就踩了这个坑，第二轮找到写入点后纠正为毫秒。

proto 传输：`Performance.time` 是 double（字段 1，见 §7 描述符解析）。主路径 `PerfDogServer.exe@0x140276bd8` 把 xmm6 乘 `[0x1408cc650]` = 1000000.0，`PerfDogServer.exe@0x140276be0` 写入 `[Performance+0x188]`，即毫秒×1e6 = 纳秒（与 `TimeInfo.timeNs` 对应）；而传给 execute 的 xmm1 仍是毫秒。另一条调用路径 `PerfDogServer.exe@0x14027093a` 直接把 xmm6（毫秒）写入 `[Performance+0x188]`。

桌面端换算：`PerfDog.jar!com/perfdog/core/a7.class#Qf` 中 `getUser()×100.0`（字节码 59–65）、`getKernel()×100.0`（字节码 72–78）、`dadd`（字节码 85）得 AppCPU；`getSystem()`（字节码 90）原样作为 TotalCPU。

> 图 4：主采样循环 40ms 节拍：取 now_ms → 调 handler → 算处理耗时 → Sleep(40 − elapsed)（图文版见同名 HTML；关键数值已写入正文表格/列表）

> 图 5：collector.proto 的 Performance / StatCPU 字段与桌面端 ×100 换算（图文版见同名 HTML；关键数值已写入正文表格/列表）

## 6. 口径边界与 Android 对比：不感知睿频、不区分大小核

一句话结论：PC 端原始 CPU 使用率是纯时间占比，不含频率折算，也不建模大小核能力差异；Android 端原始指标同样如此，但它额外提供一个按频率比归一化的指标，PC 端没有对应字段。

PC 端后果：① 睿频不参与——同一 50% 在低频和高频下读数相同，不能反推算力；② 大小核等权——满载 8 个 E 核与满载 8 个 P 核都显示 100%，尽管实际吞吐不同（任务管理器的进程 CPU 列也是时间口径，而 Win11 整机 CPU 用 Processor Utility 会做频率折算）。PerfDog 另有独立的 CPU Clock 指标（`StatSystemCPUClock`），但不参与使用率公式。

Android 端（对照）：进程时间来自 `/proc/<pid>/stat`，整机与每核来自 `/proc/stat`（采集 APK 的 `libnative_lib.so` 链接 libuv，使用 `uv_cpu_info` / `uv_getrusage`，并读 `/sys/devices/system/cpu/cpu%u/cpufreq/scaling_cur_freq`）；采样周期 1s（导出 xlsx 时间列 0/1000/2000ms，monoTime 每行 +1e6µs）。公式与 PC 同形：

```
Android TotalCPU% = mean(各核 busy/total × 100)        // 8 核样本 [54,52,56,77,62,77,34,47] 均值 57.375 → 57
Android AppCPU%   = Δ进程(utime+stime) / (Δt × N) × 100
Android Normalized = raw × (Σ当前各核频率 / Σ各核最大频率)
```

| 维度 | PC 端（PerfDogServer.exe） | Android 端 |
|---|---|---|
| 进程时间 | NtQuerySystemInformationEx(0x6B) 快照 +0x28/+0x30（100ns→÷10000→ms） | /proc/<pid>/stat utime+stime（或 /proc/self/stat） |
| 整机时间 | PDH `\Processor(_Total)\% Processor Time`（0–100） | /proc/stat 每核忙闲，TotalCPU = 各核利用率均值 |
| 采样节拍 | 40ms（25Hz），QPC 毫秒时间戳 | 1s（xlsx 时间列 1000ms） |
| AppCPU 公式 | (ΔUser + ΔKernel) / (Δt × N) × 100 | Δ进程 CPU 时间 / (Δt × N) × 100 |
| 频率归一化 | 无（StatCPU 仅 user/kernel/system） | Normalized = raw × Σf_cur / Σf_max |
| 逐核指标 | 无使用率逐核字段（另有 CPU Clock） | CPU_CORE_USAGE / NORMALIZED_CPU_CORE_USAGE |
| 实测验证 | 反编译公式 + 桌面端换算字节码 | 1074 个 1s 样本：TotalCPU=8 核均值 MAE 0.386pp；归一化因子 App/Total 一致 MAE 0.0095；官方公式复算 MAE≈2.6pp |

> 图 6：PC 端与 Android 端的数据源、采样节拍与公式对比（图文版见同名 HTML；关键数值已写入正文表格/列表）

实测旁证（Android）：导出报告 `PD_20261127_20_06_53.xlsx` 一行 App=36 / Total=57 / NApp=19 / NTotal=30，8 核占用均值 57.375≈TotalCPU 57；1074 个样本的 TotalCPU 与 8 核均值平均绝对误差 0.386 个百分点；App 与 Total 的归一化因子之差 MAE 0.0095，说明两者乘的是同一个频率因子。PC 端无对应归一化字段，因此不能在 PC 上做类似换算。

## 7. 证据索引与复现方法

一句话结论：PC 端关键结论均落到具体指令地址或常量；可复现材料在 `F:\ClaudeJobStats\_perfdog_re` 与规划目录。引用约定：`PerfDogServer.exe@<VA>` 为虚拟地址（image base 0x140000000）；`PerfDogServer.exe#<文件偏移>` 为文件偏移；`PerfDog.jar!com/perfdog/...` 为 jar 内类路径。

| 地址 / 位置 | 证据内容 | 支撑结论 |
|---|---|---|
| PerfDogServer.exe@0x1401ec260 | handlers::CPU::execute 入口（RTTI .?AVCPU@handlers@@，vtable 0x1408cc178） | CPU 计算主入口 |
| PerfDogServer.exe@0x1401ec42b / @0x1401ec437 | 取 [rbx+0x28]/[rbx+0x30] 并 call 0x1402b43c0 | UserTime/KernelTime 来源 |
| PerfDogServer.exe@0x1402b43c8 | divsd xmm0, [0x1408cc648]（常量 10000.0） | 100ns → 毫秒 |
| PerfDogServer.exe@0x1401ecc40 | delta = 新值 − 旧值；bucket += delta | CPUTime 桶累计 |
| PerfDogServer.exe@0x1401ec748 / @0x1401ec754 | Δt = t − [this+0x18]；mulsd × 核数 | capacity = Δt × N |
| PerfDogServer.exe@0x1401e8840 | logicalProcessor 容器 (end−begin)/8 求和 | 逻辑核数 N |
| PerfDogServer.exe@0x1401ecc10 | min(桶, capacity) 并扣减桶 | 按窗口容量截断 |
| PerfDogServer.exe@0x1401ec77b / @0x1401ec77f | divsd xmm7, xmm6；divsd xmm8, xmm6 | user/kernel 比例 = 用量/capacity |
| PerfDogServer.exe@0x1401ec7ae / @0x1401ec7b3 / @0x1401ec7be | 写 StatCPU+0x10/+0x18/+0x20 | 写入 user/kernel/system |
| PerfDogServer.exe@0x1401e7b0e–@0x1401e7b22 | mov r9d,4；lea edx,[r9+0x67] → class 0x6B；call 0x1401e98a0 | 快照系统调用与 class |
| PerfDogServer.exe@0x1401e7740 / @0x1401e77ba / @0x1401e78a3 | 解析器：最小 0x50；next=off+dword[rec+4]；push 记录指针 | 进程记录来自 OS 快照 |
| PerfDogServer.exe@0x14015d1e0 | getSystemCPUUsage → 0x140155200 → PdhGetFormattedCounterArrayW（@0x14015535e） | TotalCPU 来自 PDH |
| PerfDogServer.exe#0x8bb908 | 字符串 \Processor(_Total)\% Processor Time | PDH 计数器路径 |
| PerfDogServer.exe@0x1402b41a0 / @0x1402b42b1 / @0x1402b428c | QPC÷(freq/1000) → 毫秒；除数写入 [0x140b8b590] | 时钟单位 = 毫秒 |
| PerfDogServer.exe@0x140276d30–@0x140276ea3 | 取 now_ms → 调 0x140276b00 → elapsed → Sleep(40−elapsed) | 40ms / 25Hz 采样循环 |
| PerfDogServer.exe@0x1408d3ce8 | double 0x4044000000000000 = 40.0 | 采样周期常量 |
| PerfDogServer.exe@0x140276bd8 / @0x140276be0 | ×(1e6)；写 [Performance+0x188] | Performance.time 主路径存纳秒 |
| PerfDogServer.exe#0x8be9d0 | 内嵌 windows_collector.proto 描述符起点 | Performance/StatCPU schema |
| PerfDog.jar!com/perfdog/core/a7.class#Qf | getUser()×100 + getKernel()×100；getSystem() 原样（字节码 59–90） | 桌面端换算 |
| PerfDogServer.exe@0x1408cc188 | 字符串 logicalProcessor \| process \| system is nullptr | 确认对象为逻辑处理器集合 |

| 常量 / 串 | 值 | 含义 |
|---|---|---|
| [0x1408cc648] | 10000.0 | 100ns tick ÷ 1e4 = 毫秒 |
| [0x1408cc650] | 1000000.0 | 毫秒 × 1e6 = 纳秒（Performance.time） |
| [0x1408d3ce8] | 40.0（0x4044000000000000） | 采样周期 ms |
| [0x1408cb370] | 1000.0 | QPC 频率 ÷ 1000 得每毫秒 tick 数 |
| \Processor(_Total)\% Processor Time | 文件偏移 0x8bb908 | PDH 整机 CPU 计数器路径 |
| Performance 字段 1 / StatCPU 字段 1–3 | time double / user,kernel,system double | proto 描述符解析结果（0x8be9d0） |

复现材料：采集/反编译中间产物在 `F:\ClaudeJobStats\_perfdog_re`（含 `server.7z` 解出的各 API 级 PerfDogServer、`win\PerfDogServer.exe`、`dex\`、`apk\`）；逆向过程记录在 `F:\ClaudeJobStats\.planning\2026-12-11-perfdog-cpu\findings.md` 与 `progress.md`；Android 验证数据在 `D:\PerfDog(v12.1.260616)\data\com.sarosgame.S1Game\2026_11_27\PD_20261127_20_06_53.xlsx`。文档生成脚本在 `F:\ClaudeJobStats\.planning\2026-12-22-perfdog-cpu-doc\`（`figs.py`、`gen_doc.py`、`verify_doc.py`、`svg/`、`png/`）。

方法要点：① 用 RTTI 类型描述符/COL/vtable 定位 C++ 类与虚函数（handlers::CPU、StatCPU、Performance、TestCommon）；② 用内嵌 FileDescriptorProto 解析确认 proto 字段与类型；③ 用 javap 确认桌面端 ×100 换算；④ 对运行时初始化的全局除数必须找到写入点再定单位。

## 8. 相关文档

- [Windows 进程 CPU 使用率：时间口径 vs 频率折算（任务管理器 / PerfDog / PerfSight 对照）](./Windows-进程CPU使用率-时间口径vs频率折算-任务管理器-PerfDog-PerfSight对比.html) —— 实测对照，验证 PerfDog PC 端与引擎同为时间口径。
- [S1Game 多人技能组长帧归因：PerfDog + Trace 联合分析（PSO 等待 / 纹理流送 Flush）](./S1Game-多人技能组长帧归因-PerfDog-Trace联合分析-PSO等待-纹理流送Flush.html) —— PerfDog 指标在长帧排查中的使用案例。
