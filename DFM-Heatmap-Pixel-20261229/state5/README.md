# 状态 5 数据说明

这些是国服 Android 1.201.37119.49（Build ID 8cbb29a1d7283485daf2afc5f257fefb76e96b13）的离线对照。世界、对象列表、配置行、驱动响应、计时和调度是合成输入。没有真机原图或原始游戏二进制。请先读[专题报告](../Perf-Heatmap-State5-20261230.md)或使用[逐次回放](../index.html#state5)。

每个 CSV 的表头给出字段顺序。kind 是内部类型，命令值为 kind 加一。hd 为 1 时是 HD。views 是首个位置内的视角数。mainDC 只指主视角 BasePass。mainGPU 单位为毫秒。空视角用短横线标记。独立收集器的外层和内层分别用 outer 和 inner。counter 为更新后有符号计数。frame、tick 和 step 从 0 起，分别在本序列内编号，跨文件不能当成同一实机帧。不同分组共享同一套合成输入，不能相加当作独立样本数。

| 文件前缀 s5- | 可以检查的内容 |
| --- | --- |
| start | 150 次启动，命令消费段至状态 5 后 64 次更新，或至无位姿的 6。soc 和 gpuWait 为配置 +184 和 +188。receipts 是实际委托接收模拟信号的次数 |
| pixroute | 78 个时序。timerSource 为回调时的源值，nextSource 为再次加一，request 为保存的请求号，response 为第一次比较前的回执槽。未通过时补入同号重试，成功入 5 后再重发并观察 4 次更新。未请求的 6 组只更新 1 次 |
| gm | 352 条控制命令、外层暂停、游标指定。objectWrites 按分析器内部偏移列出 |
| joint、chain | 两份同列的 168 次更新。前者使用简化的位置服务，后者执行完整构造及位置统计。cold 留下构造值，control 给定 12,000，vary 逐次递增 |
| order | 52 组、672 条时序。always 每次更新前，sample 只在状态 4 前，capture 只在 8 前，wait 在 5 中计数为 0 的更新前。collector 为 1 时显式调用独立采集 |
| empty | 80 组没有有效位姿的路径。queueQueries 是收尾时查队列的次数 |
| guard、reflect、dump、collector | 受控扩展返回、原生反射入口、临时对象、独立显式采集。137 与 12.5 是辨别写入的哨兵 |
| gl-rt、latch、vk-present、vk-read、draw、draw-roll | 帧计时及绘制。绘制计数未进行 pass 归属。GL 备用槽正值和 Vulkan 查询结果均由实验给出。separated_reader_seconds 为秒 |
| dispatch、setters、method-writes | 分发、状态设置调用和指定函数内识别的对象写入。无记录不代表任意外部路径都不存在 |
| location | 每组 60 项位置量，offset 从 FAnalyseInfo 开始，数值列给比特读回，浮点不得直接按整数含义解释 |
| hism、enumerate | 前者取集合快照，后者从候选组件起步。配对输入为同名前缀加 -inputs.json。前者的开头四组固定例子见 dfm_state5.py 的 check_hism，余下 267 组分别走普通与 HD |
| HISMComponentNum 与 HISMInstanceNum | 每种指标两种配色，末尾 0 是 Rocks，1 是 Rock。同名 JSON 含组件、读出、格子与 PNG 的 SHA-256 |

[可直接输入的组件列表](example-objects.json)每行依次为组件类、网格分组、其他世界、未选层、标志字节、a、b。类 0 标准 HISM 读 a，类 1 OpenWorld HISM 读 a+b，类 2 用作普通组件。分组 null 表示网格为空。a、b 为刷新后的量。具体服务没有在本包重建。[直接画图的输入](example-map.json)使用四个独立位置的原始组件。

[独立复算器](../dfm_state5.py)核对选定的行数、状态、目标字段、计时差、计数组合、信号接收和整图。它不重演二进制。分支地址及内存监视结果来自原离线指令实验。