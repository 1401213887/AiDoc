## Shipping 是否裁掉了主视角统计和普通换点

**当前国服 Android 版可以确认是 Shipping。普通状态 5 中确实没有主视角渲染统计回填和到期换点的默认代码。** 证据支持统计功能在构建时被关闭。现有材料还不能确定这两段是否被同一个宏裁掉，也不能确定改成 Development 就能恢复。

最有区分力的实验从同一个状态 4、同一组三个位姿开始。类型 4 走 9，能连续把游标从 0 推到 3，主视角记录却一条都没新增。类型 0 和 2 走到 5，均追加了第一条视角，之后游标一直为 0。两类结果不能互相替代。[按更新顺序回放](index.html#shipping) · [逐次记录](shipping/s5-ship-round.csv) · [证据表与复算说明](shipping/README.md)

样本为 `1.201.37119.49`，ARM64，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。以下地址均为这份映像的虚拟地址，字段偏移用十进制。结论限定在已检查的原生分支、扩展未接管、允许更新、没有指定调试游标的条件。电脑上离线执行选定指令，外部服务与输入受控。未运行真机客户端，也没有修改游戏、采集现场日志或发送报告。

### 1　先看谁在推进，谁在写图

给状态 4 预置一条空位置记录和三个变换。前两个变换位置相同、朝向不同。第三个要么仍在原位置，要么沿 X 轴移动 1 个引擎单位。分别把等待初值设为 0、1、2。开始更新后不再写分析器的状态、游标、倒计时和主视角数组。实验提供请求号来源、定时器触发时机、错误编号和正确编号。执行原生回执处理与主更新，隔离文件、命令、时钟和引擎服务。

| 任务类型 | 三个变换位置相同，省略原地等待 | 第三个变换平移后 | 首轮后的主视角数 |
| --- | --- | --- | --- |
| 0，普通采样 | 4 → 5，游标 0 | 同样停在 5 | 1 |
| 2，先等抓帧 | 4 → 8 → 5，游标 0 | 同样停在 5 | 1 |
| 4，预置 PIX 位姿 | 4 → 9 → 4 → 9 → 4 → 9 → 6，游标 3 | 4 → 9 → 4 → 9 → 1，游标 2 | 0 |

[18 轮共 225 次主更新](shipping/s5-ship-round.csv)中，15 次主游标自增全部发生在 9。114 次以 5 开始的更新都没有读写首视角明细。类型 2 的定时器回调为 `0x930BDA0`，首次匹配使 8 进入 5。类型 4 注册 `0x930C050`，下一位姿又要登记新的请求。两路都有等待回执的代码，处理结果不同。

这组实验从已有位姿开始，回答的是能否连续推进。此前[150 次从启动命令开始的对照](state5/s5-start.csv)中，类型 4 的 30 次都因没有位姿走 `0 → 1 → 6`。其余 120 次到达 5，后续 7,680 次有效更新没有自行换点。[78 组回执对照](state5/s5-pixroute.csv)也显示在 5 再收到完成通知只更新编号。不能把预置位姿的成功归为普通冷启动成功。

### 2　计数过零时，有没有一条能走的边

进入 5 有两处。`ProfileSample` 在 `0x92E6E08`、`OnCaptureGPUFrame` 在 `0x92E7468` 调用 `0x92DDB34`，随后把分析器 +4 复制到 +272，再执行 `ChangeProfileState(5)`。+4 来自配置 +184 的 `SOCWiatFrameCount`，本版拼写如此。+188 的 `GpuTimeWaitFrameCount` 初始为 60。[配置读取](shipping/s5-ship-waitcfg.csv)从 20 处可识别的调用继续跟踪，只看到 `0x92DA340` 取前一项。字段见同版 `OpenWorldStreaming.hpp` 第 2762–2763、2779–2780 行。

主更新 `0x92DB73C` 进入 5 后，`0x92DBBB0` 开始的四条指令如下。独立的 `CollectRenderThreadProfileData` 在 `0x933DA40` 有同样的前三条，第四条也检查 `W8`。

    LDR W9, [X19, #272]
    SUB W9, W9, #1
    STR W9, [X19, #272]
    CBZ W8, 0x92DBDF8

**减法的结果在 W9，分支检查的是扩展开关 W8。** `SUB` 不更新条件码。沿[本地可达分支](shipping/s5-ship-branches.csv)继续到返回，也没有再读计数决定退出。拓扑比多等几帧更能说明问题。只要走这条默认路且没有外部写入，任何 32 位初值都只会按 32 位回绕递减。外层更新仍可写 +288 和 +464。`0x92DBA0C` 在分派之前按调试配置指定 +48，不能算自主推进。

| 当前入口 | 计数与额外条件 | 实际动作 | 单步结果 |
| --- | --- | --- | --- |
| 5 的内联段 `0x92DBB5C` | 无到期判断 | +272 减一，没有写状态 +24 或游标 +48 | 640/640 留在 5 |
| 独立采集 `0x933D9C4` 与 Dump `0x933D90C` | 默认段 | 前者只减 +272，后者不访问主对象字段 | 各 640 组，均未推进 |
| 9 的 `0x92E6F00` | 先比较减前值，旧值 ≤ 0 时才继续处理请求。已在等待时要求 +280 非零且等于 +284 | 清编号，重置 +272，在 `0x92E7118` 写 +48，按剩余内容转 4、1、6 或 11 | 160/640 推进 |
| 12 的 `0x92E86F0` | `SUBS` 后用有符号 `B.GT`，旧值 ≤ 1 时推进 | `0x92E870C` 写明细索引 +72。普通任务已结束且还有下一条明细才回 11，其余到 6 | 560/896 推进明细 |

[3,456 组独立单步](shipping/s5-ship-matrix.csv)包含 8 个计数初值、相同和不同的位置、末位、待处理明细、匹配与不匹配的回执、不同视口列表，以及有无预填的 GPU 和绘制统计。包含有符号最小和最大值。表中步数属于各自的入口，不能当成线上发生概率。

**状态 9 的位置判断可以精确到单精度边界。** 游标先自增。存在下一位姿时，`0x92E7144` 调用 `ShouldSampleNextLocation`。`0x92ED998–0x92ED9E0` 按 48 字节步幅读取两个变换的平移，计算三维差值的平方和。与 `0x2940650` 的 `0x38D1B717` 即 `0.0001f` 做严格大于比较。大于时转 1，等于或更小时转 4。只转向不触发换位置。在原点把 X 差值设为 `0.01f` 及其两边相邻的单精度数，分别验证了等于、略低于、略高于的情况。实际坐标先按单精度相减，世界坐标较大时要看舍入后的差值。[192 组位姿与回执](shipping/s5-ship-pose.csv)中，5 的 96 组一次也没读变换。9 的 48 组未通过编号条件，其余 20 组转 4、28 组转 1。

[控制流统计](shipping/s5-ship-paths.csv)覆盖内联 5、独立采集和 Dump 的 68、58、42 条局部可达指令。除扩展分发和栈异常处理，三个子图没有普通调用或间接调用。内联还包含共用的更新尾段。扩展回调由边界服务表示，[先前的开关对照](state5/s5-guard.csv)表明采集前置返回 2 可以跳过递减。尚未取得接管后会写主视角并换点的实际实现。

### 3　为什么确认是 Shipping

| 独立检查 | 这份映像的结果 |
| --- | --- |
| 引擎枚举和构建格式化 | `0x194853C0 → 0x13ACBA54 → 0x11411770` 返回 4。`0x11E67E24` 的[枚举映射](shipping/s5-ship-enum.csv)将 4 解析为 Shipping，3 为 Development，5 为 Test。`0x11E67C88` 也给构建格式化入口传 4 |
| 项目的 UE 版本接口 | `GameVersionUtils.GetUEBuildConfiguration` 经 `0x133A7A04` 到 `0x133A7AA0`。默认段 `0x133A7B28` 使用 Shipping 字符串。见[返回值和格式化参数](shipping/s5-ship-identity.csv) |
| 原生基准输出参数 | `0x1A95C178` 起的三处输出依次传 `UE_BUILD_SHIPPING=1`、`UE_BUILD_TEST=0`、`UE_BUILD_DEBUG=0`。[8 个日志级别](shipping/s5-ship-benchmark.csv)中 0–3 被过滤，4–7 一致。只截获服务入参 |
| Lua 全局注册 | `0x10EFBDC4` 将 1 放入参数，`0x10EFBDD8` 交给 `UE_BUILD_SHIPPING` 的注册端。[8 组输入](shipping/s5-ship-lua.csv)均给出整数 1，`PLATFORM_ANDROID=1`，`_WITH_EDITOR=0`。改变 HD 输入时 `DFHD_LUA` 确实跟着变 |

[版本构造](shipping/s5-ship-engine.csv)给出 4.24.2，兼容版本 4.24.0，记录的 CL 为 0，分支 `++UE4+Release-4.24`。`libUE4.fix.so` 与相应本地镜像的 [.text 和 .rodata](shipping/s5-ship-sections.csv) 逐字节相同，相关方法槽经重定位核对。它们来自同一构建，不能当成两个版本做因果比较。

包内 `DefaultGame.ini` 第 712 行的 `PPBC_Development` 是打包设置。`DefaultGameversion.ini` 第 7 行的 `Release` 对应游戏自己的枚举，见 `GameCore.hpp` 第 358–368、2392–2396、2494–2498 行。`VersionUtil.lua` 第 143–157 行的 `IsShipping` 对多个游戏渠道都成立。判断原生构建时，优先看上表实际传入的值。

### 4　为什么补开统计组仍缺主视角回填

图片沿分析器 +88 的 `AnalyseOutputs` 找位置元素，每项 304 B。再从该元素 +16 的数组取 664 B 视角明细。**同一次采样必须能看到对应明细 +24 的 `BasePassDrawCallNum` 或 +196 的 `GPUTime` 被实际写入。** 分析器 +24 是状态，位置 +24 是视角数。三种 +24 必须先核对基址。[前一轮联合实验](state5/s5-chain.csv)里，帧级耗时和独立 `StatsOutputs` 能得到非零结果，包括 RT 13 ms、GPU 12 ms，主视角相应两项仍未回填。

1. **发命令。** `OnBeginProfile`、`ProfileSample` 和 `OnStartDumpRenderDetail` 都有到 `InitProfileEnvironment` 的调用。在有效玩家条件下，这个入口发出五条环境设置，没有统计组命令。单独调用拼写为 `ExcuteStatCommand` 的批量重载，才在受测发出端观察到六条 `stat … -nodisplay`，依次为 `SceneRendering`、`InitViews`、`physics`、`Engine`、`Memory`、`Foliage`。另一个重载只发传入文本。[15 组发出端条件](shipping/s5-ship-issue.csv)保留玩家缺失、失效、有效和缓存复用的差异。未找到普通采样直接调用这两个重载的证据。
2. **解析和登记名称。** 从初始化槽 `0x1EFD6940` 可跟到虚表槽 `0x1E8F17C0` 的 `0x10D73ED4`。把捕获的命令独立送到这个接收端，经合成委托连接同包基础视口。接收端解析首词，处理末尾 `+` 和 `STATGROUP_` 前缀，最后在 `0x10D73F3C` 返回 0。[140 次输入](shipping/s5-ship-receive.csv)中，有效视口在 `0x2041E240` 增删名称。虚构名 `TEST_Missing_937` 同样能加入，重复命令还能移除。`-nodisplay` 未在这条路径触发统计线程处理。这里只测了一个接收端和配对的视口，不能把它的返回值推成整条控制台的结果。
3. **排查线程条件。** 非多线程平台的警告来自 `0x1AC9A88C` 的名称列表复制。四组已定位槽共享 `0xAF84358 / 0x1AC9A88C / 0xAF84364`。只有在命令行已准备好且命中 `nothreading` 时，这段才拒绝复制。[128 组试验](shipping/s5-ship-thread.csv)里 96 组复制六名，16 组拒绝且出现警告，16 组拒绝且静默。`statnamedevents` 在 `0x121546C0` 实际改变了另一处运行时标志。再改变 HD 和独立采集器开关，5 依然没有读这些开关、名单或主明细。命令行标志和编译期 `ENABLE_STATNAMEDEVENTS` 需要分开。
4. **检查数据端。** 从 [74 个入口](shipping/s5-ship-roots.csv)跟踪约定的对象寄存器和局部别名，得到 [226 条字段候选](shipping/s5-ship-members.csv)。`ProfileGPUTickCnt` 和 `GPUTimeThreshold` 只看到构造阶段的 `0x92D74DC` 初始化。`MapStatValues` 的普通读取端是 `PrintStatValues`，未见普通填充端。`ModifyCaptureLastFile` 经 +120 取得的视角指针用在 +632 的文件名。`GetStatValue` 的参数是分类规则与 `TMap<FName,int64>`，只按同一偏移号会误认成分析器成员。已知 `GetAnalyseOutputsRef` 能返回 +88 的地址，外部持有者仍可能另写。局部扫描不覆盖所有动态别名。
5. **核对输出。** [60 组直接打印试验](shipping/s5-ship-print.csv)分别预置无键、空数组、单个零和非零等输入。5 执行到 66 次更新，手动调用打印函数仍能原样读出 `2.25、9.5、15.75`。无键也没有变成零样本。[48 组结束试验](shipping/s5-ship-end.csv)里，显式停止 5 经 `0x92DB0D8` 调用 `OnEndProfile` 后到 7，未调用打印。末位的 9 则经 6，在 `0x92DBC08` 调用打印。保存和文件出口已隔离，不能从没有打印倒推实时内存为空。

### 5　编译裁剪的正反证据

[Epic 的 UE4.27 构建说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference?application_version=4.27)说明常规 Shipping 会移除部分命令、统计和分析工具。这个通则只能提供背景。DFM 自报 4.24.2，现有资料没有它的同源开发包或分析器 C++ 预处理结果。

**同包里还有一套能发命令、取值端却恒为零的实现。** `AScreenEffectBenchmark` 的 HD 片段能发 `r.GPUStatsEnabled 1` 和 `stat GPU`，移动分支没有发出这两条。[命令片段](shipping/s5-ship-othercmd.csv)与[取值端记录](shipping/s5-ship-otherreads.csv)可交叉查找。`0x14A14778` 和 `0x14A14954` 的默认段将零写入返回位置。四个序列各追加 101 次，404 次均为零，未写位置的哨兵仍为 −19。后续排序取降序下标 10 到 29 的非零均值，[两组正对照](shipping/s5-ship-otherreduce.csv)分别得 6.25 和 81.5。全零组没有非零样本，模拟环境得到 NaN。这是独立特效基准的结果，不用于给热力图填零或推断颜色。

**对照预处理能解释为什么还看得到命令。** 以本机 GR UE 5.5.4、CL 1374017 为参照，用 NDK r25 的 Clang 14.0.6 在 `aarch64-linux-android29` 下执行 `-E -P`，只预处理 `Build.h` 和两个相关片段。关闭编辑器、编辑器专属数据、开发者工具、CSV 统计与 GPU Profiler Trace。[24 种组合](shipping/s5-ship-gr.csv)出现两种命令主体。16 组 `STATS=0` 仍有首词解析、budget 和名称广播，统计线程、分组管理、单独的 `-nodisplay` 逻辑及成功标志均消失。8 组 `STATS=1` 具备相应处理。这和 DFM 当前接收端的前一种形态相符。

| 参照构建，仅限上述条件 | STATS | HAS_GPU_STATS | WITH_PROFILEGPU |
| --- | --- | --- | --- |
| Shipping 默认 | 0 | 0 | 0 |
| Test 默认 | 0 | 0 | 0 |
| Development 默认 | 1 | 1 | 1 |
| Shipping 只开 `FORCE_USE_STATS` | 1 | 0 | 0 |
| Shipping 只开 `ALLOW_PROFILEGPU_IN_SHIPPING` | 0 | 0 | 1 |

参照源码相对 `UE5EA/Engine/Source/Runtime`。`Core/Public/Misc/Build.h` 第 215–229、259、281、304、326、395 行决定宏，`RHI/Public/RHIDefinitions.h` 第 52–54 行决定 GPU 统计。`Core/Private/Stats/StatsCommand.cpp` 第 1897–2388 行用于预处理，重点看 2152–2185、2217、2366–2384 行。`Engine/Private/GameViewportClient.cpp` 第 466–475、4383 行起，以及 `Engine/Private/UnrealEngine.cpp` 第 2481–2483 行是视口参照。**Test 的相同表现和 Shipping 的可选开关说明，形态不能唯一反推宏。** 参照代码不含 DFM 的分析器主体。

**字面量只作旁证。** [.rodata 三种编码计数](shipping/s5-ship-literals.csv)中，`STATGROUP_` 的连续匹配只有 `STATGROUP_None`。`STATGROUP_Physics` 与 `STATGROUP_physics` 均为零，六个 `-nodisplay` 均是[完整命令的尾缀](shipping/s5-ship-names.csv)。`r.GPUStatsEnabled` 只出现在带参数的字符串里。另有[11 个内建名称与 10 个 ProfileGPU 名称](shipping/s5-ship-uses.csv)，包括 `STAT_Unit` 和 `STAT_FPS`。解析器 `0x10D741EC–0x10D74214` 能以指令拼出 `STATGROUP_`。因此单搜字符串不能证明实现不存在。

### 6　P0 还差哪条证据

**当前排查优先级应移到匹配构建和真实写入点。** 单靠延长等待、重发六个名称、补单帧 GPU 值、重复发送回执或用状态 9 的游标替代 5，都不能恢复已核对的普通路径。暂不建议在复现端直接加 `if (--FrameCounter <= 0) Next()`。那会在没有渲染数据时跳到下一点，并把缺样本误作有效零值。

| 要区分的问题 | 最小有效对照 | 可以判定什么 |
| --- | --- | --- |
| 通用统计开关还是项目条件 | 同一源码、平台、内容与扩展版本，交叉设置 Shipping / Development 与实际 `STATS` 值，保留预处理后的采集、Dump 和状态更新函数体。另记 `HAS_GPU_STATS`、`WITH_PROFILEGPU` 和项目宏 | 相同构建内只改统计条件就恢复哪一段。若只恢复命令管理，继续查项目条件和 GPU 条件 |
| 谁写入主视角 | 同一次运行对齐分析器标识、主数组元素和视角索引，记录构造后 +24、+196 的首次数值写入、来源帧、执行方以及数组扩容前后的目标 | 排除默认清零、独立 `StatsOutputs`、旧帧及不同元素。要区分有效零值与从未写过 |
| 谁让 5 正常离开 | 记录同一对象的 +24、+48、+72、+272、请求号以及首个改变状态或主游标的调用来源，追到下一视角实际追加 | 排除调试指定、显式停止、外部切图、回执重放、9 和 12。扩展接管需同时保留调用前后值 |

本机较早的 WindowsClient 内存报告和同一 Android 构建的两个镜像不能代替这组对照。`0x92E975C` 与 `0x92E9980` 附近的预测失败文本另指 `ORT_API_MANUAL_INIT`，也不能据此把预测、原始热力图、实际落盘与报告回执都归到 Shipping。其余缺口沿用[状态 5 专题](Perf-Heatmap-State5-20261230.md)、[P0 的像素来源](Perf-Heatmap-P0-20261229.md)与[跨图和 PSO](Perf-Heatmap-Flow-20261230.md)。

[91 处地址和调用关系](shipping/s5-ship-anchors.csv)可用于交叉核对。27 张表共 5,422 行，二次生成逐字节一致。在解压目录运行 `python -B -X utf8 -S dfm_shipping.py` 复算所有表，再运行 `python -B -X utf8 -S -m unittest test_shipping` 检查 29 项测试。交付包只含表、说明和离线校验器，复算不需要游戏或网络。表格的一致性校验与重新执行原生实验是两项不同的验证。
