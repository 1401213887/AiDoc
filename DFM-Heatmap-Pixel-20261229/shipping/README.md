# Shipping 专题数据说明

[专题](../Perf-Heatmap-Shipping-20261230.md)　[逐次回放](../index.html#shipping)　[标准库复算](../dfm_shipping.py)　[反例测试](../test_shipping.py)

国服 Android `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。十六进制地址是映像虚拟地址，结构偏移为十进制字节。CSV 使用 UTF-8 BOM，首行为列名。页内显示的行号包含这行。`0` 是实际记录值，`-` 表示不适用、没有捕获值或空列表，具体含义见下表。没有真实受测对象的标识、游戏映像或真机采样数据。

## 复算

在解压后的包根目录运行以下命令。只用 Python 3.9 或更高版本的标准库，不需要 UE、游戏客户端或联网。

    python -B -X utf8 -S dfm_shipping.py
    python -B -X utf8 -S -m unittest test_shipping

也可以给第一条命令增加 `--dir shipping` 或指定表所在目录。校验器会检查表头、记录数和关联关系，从起点、等待条件、回执、位姿序列、外部输入独立计算下一步，检查计数、游标、分支、数据和写入位置。最后按键排序的 JSON 计算 SHA-256 以检测其余变化。规范化摘要为 `4072e54202cc2dcfe93188e3403e429a223ac87136c230b0016103430366fe4f`。

27 张表共 5,422 行。29 项测试包括完整复算和刻意改坏单项记录的反例。每个反例要求在语义检查时失败，不依靠最后的摘要。交付表可独立做一致性复核。重跑原生取证还需要同版本本地映像、指令环境、工程源码和 NDK，未随包分发。不要把两次运行同一份输入称为两个独立版本。

## 先看这三张表

| 表与数据行数 | 如何复核 |
| --- | --- |
| [连续回放](s5-ship-round.csv) 225 | `track / delay / type` 确定一轮，`tick` 从 1 开始。`turn` 第三个位姿回到原朝向，`move` 还改变位置。`registered` 与 `callback` 是定时器登记与触发入口。`reply` 是本次更新前输入的编号，0 表示未输入。`request / recorded` 为更新后的两个编号。`views` 是位置 +24 里的记录数。`compare / append / step` 表示经过位置判断、视角采集调用、游标写入。`detailAccess` 表示本次主更新读写过受观察的首视角区域。`tickStores` 只列主更新期间关键写入的地址及其偏移，空表示没有。时钟、世界、容器服务、日志、基准位置计数、定时器触发时刻及文件关联等外部效果已隔离 |
| [单步对照](s5-ship-matrix.csv) 3,456 | 每行重新初始化。`5/9/12` 走主更新，`reflect/dump` 独立调用采集或 Dump。`names` 为初始空、六个统计名、仅虚构名、移除虚构名后的空表。`matched=1` 表示预填 97/97，9 的未匹配为 97/82，其他路径的未匹配为未登记。`seeded=1` 同时预置绘制、GPU、阈值、指针列表和单项统计表。`initial` 是倒计时旧值。`cursor / dumpIndex` 初始为 1/0。`reads / writes` 是分析器访问起点去重，`stores` 记录 24/48/72/272 的写入，`externalHits` 只监视指定视角、位置、配置、名字和实验表内存，不指代所有外部内存。`finished` 与 `finishedMore` 仅测试 12 |
| [相邻变换](s5-ship-pose.csv) 192 | `dxBits / dyBits / dzBits` 为从原点开始的平移量，`rotated` 在单位旋转与绕 Z 轴旋转 180° 之间切换。`distanceBits` 是平方和，`thresholdBits` 是阈值，均为 float32 位模式，未比较时为 `-`。`poseReads` 只计变换区访问。请求 0/0 仍未满足非零条件。等于阈值转 4，大于才转 1，且这条判断属于 9 |

**定位一个反例。** 在连续表筛选 `track=turn、delay=2、tick=6`。三种任务的更新后状态依次为 5、5、4，主游标依次为 0、0、1，主视角数依次为 1、1、0。切换到第 18 次，类型 4 已到 6，主视角数仍为 0。切换 `move` 时，第 12 次类型 4 转 1，实验到此结束。

## 其余证据

| 表与数据行数 | 范围 |
| --- | --- |
| [版本](s5-ship-engine.csv) 2 · [映像分节](s5-ship-sections.csv) 2 | 当前和兼容版本。按装载段核对相同构建的两份文件，`equalCapture` 只涉及指定文件区间 |
| [枚举](s5-ship-enum.csv) 7 · [身份](s5-ship-identity.csv) 4 · [基准](s5-ship-benchmark.csv) 24 | 枚举值、查表槽、返回值和格式化调用参数。受控日志级别下未调用的记录用 `-` 占位，不能当作设备日志 |
| [Lua 导出](s5-ship-lua.csv) 64 | 8 组运行时开关 × 8 个全局量。执行写入值和标签的片段，按注册服务的参数记录。未运行 Lua 环境。`tag=19` 为本段写入的整数标签，`tag=1` 为布尔标签 |
| [发出端](s5-ship-issue.csv) 37 · [接收端](s5-ship-receive.csv) 140 | 五种玩家条件 × 三条入口。无输出的入口也占一行。接收端每种绑定各 35 次。`ret` 仅表示已选核心接收端的返回值。名字池与委托传递由实验提供，未运行实际玩家命令链 |
| [线程与开关](s5-ship-thread.csv) 128 | `ready` 为命令行就绪，`noThread` 和 `namedArg` 为测试输入。`collect` 同时改变独立采集与游戏线程采集，渲染线程采集保持 1。`multi / namedFlag / names / warnings` 为线程条件、命名事件标志、列表长度及隔离日志调用数。`touched` 只计算随后一个 5 更新对指定开关、表、输出和配置的访问 |
| [预处理](s5-ship-gr.csv) 24 | GR UE 5.5.4，三种构建 × 三个二值开关。`stats / gpuStats / profileGPU` 是宏的有效状态，后续各列是参照命令片段中对应处理是否保留。`digest` 为消除空白后的片段摘要。不能把它当成 DFM 编译定义 |
| [字面量](s5-ship-literals.csv) 36 · [匹配上下文](s5-ship-names.csv) 20 · [使用位置](s5-ship-uses.csv) 31 | 只计连续 ASCII、UTF-16LE、UTF-32LE 字节。`Nul` 要求匹配后立即跟结束符，未要求开头边界。使用位置为选定函数的引用，不保证覆盖拼接和间接引用 |
| [入口](s5-ship-roots.csv) 74 · [候选访问](s5-ship-members.csv) 226 · [等待配置](s5-ship-waitcfg.csv) 20 | 方法与生命周期从 X0、状态分派从 X19 追局部别名，含同一代码的不同入口。`R/W` 为候选范围重叠的读写，`pass/index/escape` 表示地址传出或发生索引等，需回查参数身份。`visits` 是遍历次数，不是运行频次。等待表从可识别的配置返回值开始 |
| [路径](s5-ship-paths.csv) 5 · [分支](s5-ship-branches.csv) 80 · [地址](s5-ship-anchors.csv) 91 | 单入口局部控制流。`syntacticReturns` 为按图列举的返回路线数，`noDispatch` 排除外部扩展，`respectingZero` 再检查显式置零约束。并非所有路线都可执行。分支表另列 9 和 12 的计数片段。地址表保留关键调用、方法槽、数据地址和写入点 |
| [打印](s5-ship-print.csv) 60 · [结束](s5-ship-end.csv) 48 | `batch` 表示视口是否有六名。`formatted` 为数值参数，`parts` 为输出片段数。无键和空数组都无数值，片段数不同。`lastTick` 指最后一次更新，`final` 还包含 5 的外部停止。没有写实际报告 |
| [独立特效基准命令](s5-ship-othercmd.csv) 10 · [追加](s5-ship-otherreads.csv) 404 · [聚合](s5-ship-otherreduce.csv) 12 | 四个数组各 101 个值。下一位置保留哨兵。原始零值、常量、阶梯三类输入，分别计算降序下标 10–29 中非零项的平均数。没有有效项时的 NaN 仅属于该基准的这组离线条件 |
