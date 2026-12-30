# 三角洲手游实时性能热力图的设计与实现
《三角洲行动》的 OpenWorldSceneProfiler 在预设的相机位置和朝向上采集性能数据，按指标生成俯视图。普通指标图在每个采样格保留观测到的最大值，颜色表示峰值占画质预算的比例。附近空格可以借用这个值。因此，热力图适合定位需要复查的观察位置，具体开销来自哪些物体，还要回到相应视角判断。[^1]

## 1　OpenWorldSceneProfiler 的系统架构

场景就绪后，采样器把当前位姿的观察结果追加到 `AnalyseOutputs`。**生成热力图只需要已有记录，连续跑图还需要调度器把相机送到下一个位姿。** 当前 Shipping 可以保存部分结果，但状态 5 的默认实现缺少渲染回填和自动换点。[^2]

**图 1**　绿色实线串起已有读数到 PNG 的路径。红色叉号标出默认实现的缺口，黄色问号表示还缺证据。

1. **从点表到相机。** 运行时读取 `ProfileArea` 中的有序坐标，按俯仰角和偏航角展开位姿队列。主游标选定当前位姿，相机定位、转向，等加载进度、关卡可见性、等待时间和任务队列满足要求。区域配置列出导航网格、碰撞等采样方式，投影、过滤与去重规则尚未确认。[^3]
2. **从相机到视角明细。** 状态 4 把相机角度、内存和资源池需求写入当前位置的视角明细，初始化渲染字段和等待计数。另有 9 项流送统计共用的接口直接返回，明细只收到默认零值。[^4]
3. **状态 5 的两个缺口。** 默认逻辑只递减计数，既没有把来源帧的 `GPUTime`、`BasePassDrawCallNum` 回填到主视角，也没有在到期时推进主游标。独立计时写入 `StatsOutputs`，它与主视角的关联、外部扩展是否接管，以及具体编译裁剪条件均待确认。[^5]
4. **从记录到 PNG。** 显式停止也能触发 `OnEndProfile`。开启出图后，`SaveProfileImage` 读取已有记录，对同一指标先取各朝向峰值，再投影到 XY 网格，同格取大。空格在 20 格内取最近格的值，同距取大。最后用像素值除以预算，查色带生成热力图。[^6]

“实时”指在游戏运行时采集，保存时才把记录画成图。一次采集可以生成内存、纹理需求等多张图。保留原始读数后，还可以换一套预算重新着色。

### 热点落在哪里

假设相机站在山坡上的 A 点，转向建筑群时测得更高的内存读数。这个高值会记在**相机所在的山坡**。要复现红格对应的场景，应先找回相机位置与朝向，再看当时加载了什么。[^7]

**图 2**　相机在 A 点观察两个方向。图中只示意位置关系，热点标在相机处。

下文以国服 Android 1.201.37119.49 的 `Memory` 图为例，使用无底图投影。读数和预算为合成数据，色带来自同版移动端配置。当前 Shipping 的普通采样可能停在首个视角，原因与影响见第 6 章。[^8]

## 2　位姿采样与场景就绪条件

一次观察由位置和朝向共同确定。位置决定去哪里加载场景，朝向决定从这里看到什么。两者合在一起称为一个**位姿**。[^9]

### 空间覆盖与方向覆盖

区域配置 `ProfileArea` 提供有序坐标。采样器在每个位置上依次取出每个俯仰角，并在该角度下遍历偏航角，得到 `SampleTransforms`。例如相机俯仰固定，分别朝山路和建筑群看，一个位置就对应两个位姿。[^10]

减少位置会扩大采样点之间的空隙。减少朝向可能漏掉某个位置开销最大的画面。假如建筑群只在第二个方向可见，保留山坡上的采样点却跳过这个方向，热力图仍会有颜色，峰值却可能偏低。因此比较两次跑图时要对齐实际保留的位姿，光对齐点数还不够。[^11]

**图 3**　位置不变时，朝向仍能改变相机的可见范围。按位姿抽样可能只保留一个方向。

### 何时采样

相机移动后，引擎可能还在加载新区域，或卸载上一处的资源。过早读取会把过渡期的开销记到新位置。采样器依次检查加载进度、关卡可见性、额外等待时间和任务队列。进度超过 99 且请求可见性与实际状态一致后，仍需满足等待时间和队列条件，才进入采样。[^12]

这里有两个不同的时间点。`StreamingTime` 记录从开始加载到进度和可见性首次达标的时间。采样还要等待其他条件满足，后续的额外等待与队列排空不计入这个字段。用它评估加载时长时，还应单独记录每个位姿的实际停留时间。[^13]

## 3　位置统计与视角统计的数据模型

`AnalyseOutputs` 中的每条位置记录包含一组公共统计和一个视角数组。位置统计描述“这里加载了什么”，视角统计描述“朝这个方向采样时观测到了什么”。[^14]

**图 4**　位置只保存一份公共统计。视角数组保留各自的读数，直到针对某个指标制图。

例如，常驻关卡和已加载且可见的关卡按实例去重后得到 `LoadedLevelNum`。这是位置级数据，转动相机时无需为每个方向重复累计。相机角度、`Memory` 和资源池需求则跟随每条视角明细保存，保留了回查峰值所需的上下文。[^15]

**按视角记录，也可能测的是全局开销。** `Memory` 虽然写在视角中，测量的是进程内存，不能把两个方向的读数相加，也不能把读数差直接算成一栋建筑的内存。在没有平台回调覆盖时，Android 采集端读取 `/proc/self/status` 中的 `VmRSS`，把 kB 数字乘 1024 后以字节保存。[^16]

以山坡上的 A 点为例，两个方向分别读到 1536 和 2304 MiB。第二个读数来自 `2359296 × 1024 = 2415919104` 字节。制图时只为当前指标挑选较大者。若纹理需求的峰值出现在第一个方向，两张图在 A 处各自保留峰值，两个峰值却未必同时发生。[^17]

## 4　空间聚合、补洞与预算着色

制图器先决定每格代表多少内存，再决定用什么颜色显示。在山坡附近，三个位置的四条视角读数经过聚合，只留下两个直接采样格。[^18]

### 同一位置、同一像素各取一次最大值

同一位置有多个朝向时，先保留该指标在所有已采朝向中的最大值。随后用水平坐标 XY 投影，落入同一格的多个位置再次取最大值。下文把有采样点落入的格子称为直接格。位置级指标省去第一步。投影忽略高度，所以桥上和桥下的读数也可能竞争同一格。[^19]

A 附近的 B 和 C 分别记录了 2048 和 2560 MiB。用两个边界点 (0,0) 与 (512,512) 定义范围，图幅为 1024 × 1024，每个坐标单位对应 2 格。坐标乘 2 后向下取整，A 和 B 就会落在一起。边界点本身不直接写值。[^20]

| 位置 | 视角读数（MiB） | 位置峰值（MiB） | 直接落点 | 该格保留的值 |
|---|---|---|---|---|
| A (100,100) | 1536、2304 | 2304 | (200,200) | 2304 MiB，来自 A |
| B (100.1,100.1) | 2048 | 2048 | (200,200) | 与 A 合并，仍为 2304 MiB |
| C (104,100) | 2560 | 2560 | (208,200) | 2560 MiB，来自 C[^21] |

### 空格取最近的样本，同距取较大值

制图器从直接格向外逐圈填充，最多 20 格。每一圈是正方形，距离按横向和纵向格数中较大者计算。越近的样本越早到达，填过的格子不再改变。同一圈有多个候选时才取较大的值。这个规则保住了原始峰值，也使相邻色块之间出现清晰的边界。[^22]

**图 5**　优先选距离最近的直接格。中点到两端一样远，才比较内存值。

| 列号 x | 200 | 201 | 202 | 203 | 204 | 205 | 206 | 207 | 208 |
|---|---|---|---|---|---|---|---|---|---|
| 距 A | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| 距 C | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| 数值来源 | A | A | A | A | C | C | C | C | C |

沿 y = 200 看，(201,200) 距 A 只有 1 格，距 C 有 7 格，沿用 A 的 2304 MiB。(204,200) 距双方均为 4 格，采用 C 的 2560 MiB。纵向距离也会造成平局，例如 (200,210) 到两个源的距离都是 10，因此正对 A 的上方或下方也可能出现 C 的颜色。[^23]

### 颜色表达预算压力

地图、平台和画质档决定当前指标的参考值。普通指标用 `q = 指标值 / 预算` 查色带。移动端默认色带从绿、黄、红到紫，分界依次为预算的 80%、100%、120%。等于分界值时进入下一档。[^24]

取合成预算 2048 MiB，A 格占 `2304 / 2048 = 112.5%`，显示红色。C 格占 `2560 / 2048 = 125%`，显示紫色。两个格子都是直接采样格，周围的红色和紫色来自补洞。[^25]

**图 6**　按预算着色只改变颜色。补洞扩大着色范围，直接采样格始终只有两个。

保持读数不变，把预算改为 2560 MiB 后，A 格降到 90%，变黄。C 格恰好为 100%，变红。场景负载没有变化。比较版本时如果只看颜色，预算放宽就可能被误读成性能优化。[^26]

## 5　热力图判读与性能验收

一张图适合回答“先去哪里复查”。判断对应的开销是否真的下降，还需要把样本覆盖、原始读数和预算分开比较。

**先看覆盖。** 一个孤立的直接格最多能覆盖 41 × 41 格。本例的两个源相距 8 格，补洞后覆盖 `(41 + 8) × 41 = 2009` 格，其中 2007 格都借用了邻近读数。因此，即使所有读数都没变，仅调整点间距也可能改变红区面积。若按直接格统计达标率，分母只计有有效读数的直接格。另报已完成位姿占计划位姿的比例，避免漏采被当作达标。[^27]

**再看读数有没有来源。** 未填格的标量为 −1，显示透明。已有位置却没有视角时，普通视角字段可能从 0 开始聚合，结果显示绿色，这个零还会向周围传播。判定绿色是否可信，至少要知道该位置有几条明细、该字段是否收到过有效写入。[^28]

**最后回到产生峰值的朝向。** 平铺报告只保存首个视角。若只用它重建本例，A 只剩 1536 MiB，原本读数较低的 B 以 2048 MiB 成为同格最大值。按 2048 MiB 的预算，这格仍是红色，却少算了 256 MiB，峰值位置也从 A 变成了 B。留存完整视角数组，才能解释这类“同色、不同值”的差异。[^29]

一次可复查的交付应把位姿清单、逐视角读数、实际预算行与 PNG 关联到同一轮任务。需要追踪渲染开销时还应保留来源帧。任务结束、图片写出、服务端收到报告是三个独立结果，应分别确认。[^30]

## 6　Shipping 的渲染统计与状态 5 换点

国服 Android 1.201.37119.49 保留了区域准备、加载等待、视角记录和出图功能。**要在这个版本完成自动跑图，关键缺口是主视角的渲染统计写回，以及普通采样完成后切换位姿的逻辑。** 已有记录能生成 PNG，甚至可以在只采了一部分时生成。[^31]

### 谁为渲染指标提供数值

有效的渲染统计需要把一帧的测量结果写进对应的视角明细。以 `GPUTime` 和 `BasePassDrawCallNum` 为例，当前实现保留了字段、初始清零和制图读数，尚未确认默认采集路径会把当前帧的有效值写回这两个字段。

独立采集器可以把耗时写进自己的 `StatsOutputs`，热力图读取的是 `AnalyseOutputs`。两份数据之间缺少已确认的传递关系。[^32]

固定的 84 个视角指标中，已确认输入来源的有 3 项，分别为 `Memory`、纹理需求和静态网格需求。另有 9 项流送统计的接口直接返回，只复制预先清零的值。还有 72 项尚未确认有效来源。验收时应将这 9 项标为“默认返回零”，将其余 72 项标为“来源待确认”。两类都应从有效样本中剔除。[^33]

### 状态 5 为什么没有自动换点

主游标指向当前采样位姿。普通采样在状态 4 追加视角后进入状态 5。状态 5 的默认逻辑每次更新只把等待计数减一，没有根据递减结果修改状态或主游标。即使计数从 2 降到 0 再降到 −1，任务仍可停在同一位姿。因此延长等待时间无法补上这个转换。[^34]

这里的“换点”指主游标推进到下一个位姿，相机可能只转向，坐标不变。

PIX 捕获任务有自己的完成条件。在已有位姿的前提下，状态 9 等待计数满足要求、捕获回执与请求号匹配，再递增主游标。若调用者只要求先抓一帧，状态 8 收到匹配回执后则是追加明细并进入 5。两种捕获任务各自决定回执之后的动作。[^35]

**图 7**　从状态 4 出发。普通采样留下视角，PIX 捕获推进游标。各行省略原地等待。

| 从状态 4 开始 | 同一组输入下的结果 | 主游标 | 新增主视角 |
|---|---|---|---|
| 普通采样 | 5，继续等待 | 0 | 1 |
| 先抓帧再采样 | 从 8 进入 5 | 0 | 1 |
| 已预置位姿的 PIX 捕获 | 从 9 回到 4，下一位姿仍在原位置 | 1 | 0[^36] |

**能否认定为 Shipping 编译裁剪？** 目前只能确认这个构建的默认分支行为。要定位具体编译宏，需要同一源码的构建对照。要判断外部扩展是否接管，需要运行现场的记录。普通跑图恢复的验收标准是同一位姿先收到能追溯到来源帧的渲染读数，再由任务自身推进并写出下一条视角。[^37]

## 附录　实现参数与接口

以下只列复现普通图时容易影响结果的参数，以及需要单独处理的分支。

### 无底图投影

设水平范围为 dx、dy。倍率 `k = trunc(max(1024 / dx, 1024 / dy))`，宽高分别取 `trunc(dx) × k`、`trunc(dy) × k`。本例两轴跨度均为 512，得到 k 为 2，图幅为 1024 × 1024。若两轴都超过 1024，倍率可能为零。复现时应检查任务范围和单位。[^38]

只接收严格位于 XY 边界内的点。列号为 `floor((x − minX) × (W / dx))`，行号同理。各步按单精度计算，数组按 `[行,列]` 读取。A 点的列号为 `floor((100 − 0) × (1024 / 512)) = 200`。补洞半径以像素计，范围和图幅改变后，同样的 20 格可能覆盖不同的世界距离。[^39]

### 平台和指标的作用范围

HD 分支可以在展开朝向之前按位置下标跳采。首次查表还会选择 HD 预算表，普通色带的分界为 100%、120%、140% 和 200%，依次为绿、黄、红、品红、蓝。本例 112.5% 的格子在 HD 色带中为黄色。平台比较时应先对齐位姿，再统一预算和色带。[^40]

`ScenePerformanceGPU` 和 `ScenePerformanceRT` 使用预测返回的两个分量，后一个位置可以覆盖同格前值。当前默认预测调用走失败路径，返回两个零，在正预算下可得到绿色。它们与直接记录的 `GPUTime` 含义不同，不能用预测图的绿色推断实测耗时。[^41]

### 资料与复算

- [采样点生成与平台配置](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[字段与容器定义](DFM-Heatmap-Pixel-20261229/DFM-fields.csv)　[完整指标表](DFM-Heatmap-Pixel-20261229/DFM-metrics.csv)
- [Memory 样例输入](DFM-Heatmap-Pixel-20261229/memory.json)　[像素算法与公式](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[复算工具及使用说明](DFM-Heatmap-Pixel-20261229/README.md)　[离线包](DFM-Heatmap-Pixel-20261229.zip)
- [Shipping 构建与状态 5](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[渲染统计与独立采集器](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-State5-20261230.md)　[三条路径回放](DFM-Heatmap-Pixel-20261229/index.html#shipping)
- [覆盖率与样本有效性](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Validity-20261229.md)　[报告与回执](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Relay-20261229.md)　[地图调度与 PSO](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Flow-20261230.md)　[S1Game 落地方案](三角洲手游-跑图性能热力图-OpenWorldSceneProfiler与S1Game落地方案.html)

### 技术依据

[^1]: [`Perf-Heatmap-Pixel-20261229.md:47-49`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:89-98`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:102`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^2]: [`Perf-Heatmap-Shipping-20261230.md:3-7`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[`Perf-Heatmap-Stop-20261229.md:3`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Stop-20261229.md)　[`Perf-Heatmap-Route-20261229.md:55-59`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)

[^3]: [`Perf-Heatmap-Route-20261229.md:9-13`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:63-67`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:77`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^4]: [`Perf-Heatmap-Pixel-20261229.md:47-52`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Route-20261229.md:43-44`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[`Perf-Heatmap-Stop-20261229.md:11`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Stop-20261229.md)

[^5]: [`Perf-Heatmap-Shipping-20261230.md:3`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[`Perf-Heatmap-Shipping-20261230.md:47`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[`Perf-Heatmap-Shipping-20261230.md:64`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[`Perf-Heatmap-Shipping-20261230.md:98-100`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)

[^6]: [`Perf-Heatmap-Stop-20261229.md:9-14`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Stop-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:88-92`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:96-98`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:102`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^7]: [`Perf-Heatmap-Pixel-20261229.md:47-49`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:91-92`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^8]: [`memory.json:2-4`](DFM-Heatmap-Pixel-20261229/memory.json)　[`DefaultOpenWorldSettings.ini:288`](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini)　[`Perf-Heatmap-Shipping-20261230.md:3-7`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)

[^9]: [`Perf-Heatmap-Route-20261229.md:13`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:47-48`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^10]: [`Perf-Heatmap-Route-20261229.md:13`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[`route_model.py:18-29`](DFM-Heatmap-Pixel-20261229/route_model.py)　[`DFM-fields.csv:168`](DFM-Heatmap-Pixel-20261229/DFM-fields.csv)

[^11]: [`Perf-Heatmap-Route-20261229.md:19-24`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[`Perf-Heatmap-Route-20261229.md:70-79`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)

[^12]: [`Perf-Heatmap-Pixel-20261229.md:64-67`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:77`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^13]: [`Perf-Heatmap-Pixel-20261229.md:50`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^14]: [`Perf-Heatmap-State5-20261230.md:13-14`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-State5-20261230.md)　[`DFM-fields.csv:98-101`](DFM-Heatmap-Pixel-20261229/DFM-fields.csv)

[^15]: [`dfm_pixel.py:148-158`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)　[`Perf-Heatmap-Pixel-20261229.md:47-49`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`DFM-metrics.csv:87-88`](DFM-Heatmap-Pixel-20261229/DFM-metrics.csv)

[^16]: [`Perf-Heatmap-Pixel-20261229.md:49`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`DFM-metrics.csv:62`](DFM-Heatmap-Pixel-20261229/DFM-metrics.csv)

[^17]: [`memory.json:7`](DFM-Heatmap-Pixel-20261229/memory.json)　[`Perf-Heatmap-Pixel-20261229.md:29-30`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:92`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^18]: [`memory.json:5-11`](DFM-Heatmap-Pixel-20261229/memory.json)　[`dfm_pixel.py:258-266`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^19]: [`Perf-Heatmap-Pixel-20261229.md:91-92`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^20]: [`memory.json:6-9`](DFM-Heatmap-Pixel-20261229/memory.json)　[`Perf-Heatmap-Pixel-20261229.md:89-91`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`dfm_pixel.py:196-209`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^21]: [`Perf-Heatmap-Pixel-20261229.md:29-32`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`memory.json:7-9`](DFM-Heatmap-Pixel-20261229/memory.json)

[^22]: [`Perf-Heatmap-Pixel-20261229.md:96-98`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`dfm_pixel.py:210-221`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^23]: [`Perf-Heatmap-Pixel-20261229.md:33`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`dfm_pixel.py:270-279`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^24]: [`Perf-Heatmap-Pixel-20261229.md:88`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:102-106`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`DefaultOpenWorldSettings.ini:288`](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini)

[^25]: [`memory.json:3-4`](DFM-Heatmap-Pixel-20261229/memory.json)　[`Perf-Heatmap-Pixel-20261229.md:34`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`dfm_pixel.py:222-239`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^26]: [`DefaultOpenWorldSettings.ini:288`](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini)　[`dfm_pixel.py:235-247`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^27]: [`Perf-Heatmap-Pixel-20261229.md:98`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Stop-20261229.md:23`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Stop-20261229.md)　[`Perf-Heatmap-Validity-20261229.md:23-31`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Validity-20261229.md)

[^28]: [`Perf-Heatmap-Validity-20261229.md:7-16`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Validity-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:52`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:98`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^29]: [`Perf-Heatmap-Pixel-20261229.md:124`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Relay-20261229.md:32`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Relay-20261229.md)　[`memory.json:7-8`](DFM-Heatmap-Pixel-20261229/memory.json)

[^30]: [`Perf-Heatmap-Pixel-20261229.md:139`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Relay-20261229.md:130-138`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Relay-20261229.md)　[`Perf-Heatmap-Stop-20261229.md:32`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Stop-20261229.md)

[^31]: [`Perf-Heatmap-Shipping-20261230.md:3-7`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[`Perf-Heatmap-Stop-20261229.md:3`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Stop-20261229.md)　[`Perf-Heatmap-Pixel-20261229.md:63-68`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)

[^32]: [`Perf-Heatmap-Pixel-20261229.md:52`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-State5-20261230.md:13-15`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-State5-20261230.md)　[`Perf-Heatmap-State5-20261230.md:83`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-State5-20261230.md)

[^33]: [`Perf-Heatmap-State5-20261230.md:142`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-State5-20261230.md)　[`Perf-Heatmap-Route-20261229.md:43-44`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)

[^34]: [`s5-ship-round.csv:83-86`](DFM-Heatmap-Pixel-20261229/shipping/s5-ship-round.csv)　[`Perf-Heatmap-Shipping-20261230.md:25-34`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)

[^35]: [`Perf-Heatmap-Pixel-20261229.md:71-72`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`Perf-Heatmap-Shipping-20261230.md:19-21`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)

[^36]: [`s5-ship-round.csv:83-88`](DFM-Heatmap-Pixel-20261229/shipping/s5-ship-round.csv)　[`s5-ship-round.csv:101-106`](DFM-Heatmap-Pixel-20261229/shipping/s5-ship-round.csv)　[`s5-ship-round.csv:119-124`](DFM-Heatmap-Pixel-20261229/shipping/s5-ship-round.csv)　[`Perf-Heatmap-Shipping-20261230.md:11-19`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)

[^37]: [`Perf-Heatmap-Shipping-20261230.md:47`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[`Perf-Heatmap-Shipping-20261230.md:53-58`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)　[`Perf-Heatmap-Shipping-20261230.md:98-100`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md)

[^38]: [`Perf-Heatmap-Pixel-20261229.md:89-91`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`dfm_pixel.py:196-209`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^39]: [`Perf-Heatmap-Pixel-20261229.md:90-98`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)　[`dfm_pixel.py:204-214`](DFM-Heatmap-Pixel-20261229/dfm_pixel.py)

[^40]: [`Perf-Heatmap-Route-20261229.md:19-24`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[`Perf-Heatmap-Route-20261229.md:57-59`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md)　[`DefaultOpenWorldSettings.ini:289`](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultOpenWorldSettings.ini)

[^41]: [`Perf-Heatmap-Pixel-20261229.md:109-117`](DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md)
