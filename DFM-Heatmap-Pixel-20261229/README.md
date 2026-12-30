# DFM 无底图热力图复算

**Shipping 与状态 5。** [构建和回填证据](Perf-Heatmap-Shipping-20261230.md)确认当前默认路径缺少到期换点逻辑。[回放三个任务](index.html#shipping)可看到同一批位姿中只有 9 自增主游标。具体裁剪宏仍待同源构建验证。

**跨图和 PSO。** 新增[两路命令 2 与列表触发条件](Perf-Heatmap-Flow-20261230.md)及[384 组命令和 66 组时序对照](index.html#flow)。地图号递增与状态 5 普通采样换点需要分别核对。

**状态 5 的渲染统计和正常推进。** 150 次启动中 120 次进入状态 5，7,680 次有效更新未换点。改变帧统计和读写先后，仍未发现独立耗时回填主视角。补充了 HISM 组件与实例的上游和整图对照。见[状态 5 专题](Perf-Heatmap-State5-20261230.md)和[逐次回放](index.html#state5)。

直接打开 index.html。离线页面能改两组样例的读数、预算、色表和查询位置。报告见 Perf-Heatmap-Pixel-20261229.md。样例为合成值。没有使用项目实测阈值。demo/ 和 rss/ 的 PNG 为 Python 对照图。Memory-native-lab.png 和 Memory-second-low.png 由同版编码指令与本机 zlib 生成。像素集中在左上区域，可在页面局部放大查看。

## 运行

在本目录执行，Python 3.10 或更高版本，依赖 numpy 和 Pillow。脚本只读本地表格和输入，不需要游戏或网络。输出至 -o 指定的目录，同名结果会被替换。

```powershell
python -X utf8 dfm_pixel.py memory.json -o my-memory
python -X utf8 dfm_pixel.py example.json -o my-drawcalls
python -X utf8 test_pixel.py -v
```

- `map.png` 是 RGBA 颜色结果。`pixels.npz` 有两个二维数组。`value[y,x]` 为着色前单精度指标，未填为 −1。`ring[y,x]` 为 0 表示直接落点，1 至 20 表示补洞距离，−1 表示透明。`trace.json` 记录范围、尺寸、输入逐点合并、inspect 查询结果。matching_points 是并列最大贡献点的零基序号。
- `metric` 使用 CSV 中的原始拼法。`palette` 为 mobile 或 hd。`quality` 为 0 至 4，`references` 按 VeryLow、Low、Medium、High、VeryHigh 提供 5 个值。负预算不出图，零预算会走末色，宜单独标记无效。无底图默认缩放 1，半径 20。
- `points` 每项的 xy 是写入位置记录的原始坐标。外圈点参与范围但不直接采值。内部点必须带 position 或 views。`{"xy":[100,100],"position":{"StreamingTime":1.5}}` 传位置字段。`{"xy":[100,100],"views":[{"GPUTime":3.5},{"GPUTime":3.2}]}` 传已写入的明细读数。空明细按本版固定字段零路径处理。单个字段缺失报错，避免把缺值当实测零。
- 也可以用 raw。Memory、UsedPhysical 支持 `{"raw":{"VmRSS_kB":2359296}}`，也可给整数 `ue4.getUsedMemory`，后者优先。AvailablePhysical 支持 MemAvailable_kB 或 MemFree_kB、Cached_kB 和 physical_cap_bytes。StreamingTime 需要 `{"raw":{"load_begin":12.125,"first_visible_ready":12.75}}`，调用者提供满足状态 3 条件的时间。TotleMemorySize 和 MeshMemorySize 可传 accumulated_bytes，分别右移 20 位和 10 位。LightMapSize 可以传 accumulated_texels 或光照图列表，按 mip 调整的像素量累计后右移 20 位。
- `ScenePerformanceGPU` 与 `ScenePerformanceRT` 模拟无外部覆盖的默认双零，不能用于估算 GPU 或 RT 耗时。若要单测专项颜色，可调用 `palette([270],300,gradient=True)`。正预算下 270 是人工注入配色器的数字。
- 为避免分配异常，本工具拒绝非有限输入、无有效跨度、零尺寸和超过 32M 像素的结果。这是复算器限制。默认脚本不执行带底图路径。独立底图函数见下文，未实现动态指标表或后端。没有运行游戏、调用在线服务或打包原始客户端。`compare.log` 是本地指令对照的验证记录，原生对照需要本机同一 Build ID 的二进制和索引，独立复算不需要。


## 各字段允许的最早输入

- `memory-status.json` 从有空格和换行的 Android 文本行开始。执行 `python -X utf8 dfm_pixel.py memory-status.json -o my-status` 可生成与 `memory.json` 相同的标量图和颜色图。`status` 只处理常规格式，排除异常长行及负数。
- `producer_inputs.json` 给出 52 个字段各自的合成输入，包含这个阶段所需的 `raw` 和预期 `value`。`SP+数字` 表示写入函数在相应位置使用的工作区值，`block344+数字` 和 `block352+数字` 表示统计接口返回块的字节偏移。都可用普通 JSON 数字传递，复算器不会读取进程。其中一些只能覆盖最后一步或几步运算。CSV 的“覆盖边界”列给出限制。
- `accepted_components` 为最终一轮累加的 [实例数量, 标志] 列表。`lod_inputs` 为已选中的各项 LOD 计数输入，取每项的低 8 位。物理统计要求已通过 bProfileScenePhysic。`empty_actor_list` 为真时形状和几何数量为零。完整形状输入见 `physics-input.json`。`filter_word3` 是形状接口第二个 64 位返回量的高半部。支持类型 0 至 6。`physics_counts(raw)` 一次返回全部 18 个字段。
- `dfm_overlay.py` 的 `overlay(heat,background,factor)` 输入为同尺寸的 RGBA 热图和 RGBA 或灰度底图，第三个参数是底图权重。`crop_bounds(world_box,point_box,size)` 按 [[minX,minY],[maxX,maxY]] 及 [W,H] 返回 (x0,y0,x1,y1)，右下界不含。无底图默认保存路径跳过两步。
- `DFM-methods.csv` 和 `DFM-fields.csv` 为同版静态方法与字段对照。`DFM-weights.csv` 只转录配置与关联明细偏移。`state-check.log`、`extra-check.log` 为状态、回调分支、统计末端、预测和底图处理的对照记录。`Perf-Heatmap-Pixel-20261229.md` 已包含 `Perf-Heatmap-Methods-20261229.md` 的补充内容。报告正文和页面可独立离线查看。原始证据链接指向研究机器上的文件，移机后这些链接需有相同路径。

## 场景、报告和源数据演算

- `producer_inputs.json` 里的 LoadedLevelNum 使用对象 ID、流送请求和实际可见位。LightMapNum 与 LightMapSize 使用光照图 ID、尺寸和两个 mip 计数。重复 ID 要表示同一个对象。`hd_collect_fresh` 为真时，TotleMemorySize、MeshMemorySize、MeshLODCount 返回 HD 默认新建位置的零值。若直接提供已有位置字段，复算器不会改写它。
- `DFM-pixel-cases.csv` 给出 52 项对应的合成预算、单精度值和颜色。`matrix-check.log` 含密集测试。`levels-check.log`、`physics-check.log`、`lightmaps-check.log` 和 `report-check.log` 对应关卡、物理、光照图及报告。小图和密集图是直接传入固定的 64 × 64 测试缓冲。大图按程序的默认规则算尺寸。
- 执行 `python -X utf8 dfm_report.py` 对比 `report-example.json` 中同一位置的多视角与平铺数据。`dfm_report.point(obj)` 可将已解码的单个嵌套对象转为 `points` 元素。平铺对象需要外部 XY。例子没有模拟整份落盘文件，不能补回丢失的视角。详见合并报告末节。

批量核实 52 组输入时，可在复算器目录用下面的 Python 代码。

```python
import json
from pathlib import Path
from dfm_pixel import rawvalue
samples = json.loads(Path("producer_inputs.json").read_text(encoding="utf8"))
for name, entry in samples.items():
    assert rawvalue(name, entry["raw"]) == entry["value"], name
```


## P0 计时和预测对照

打开 index.html 的「P0 分段实验」，对照同一预算下外层 GPU 时间和主视角 GPUTime 对像素的影响。详细证据见 Perf-Heatmap-P0-20261229.md。以下命令在该目录运行。

```powershell
python -X utf8 dfm_p0.py p0-input.json
python -X utf8 -m unittest test_pixel test_p0 -v
```

- p0-output.json 是原始合成输入的期望结果。可以在输入副本里改 RT 时间、GL 查询时间戳与就绪状态、分类计数、预算、状态控制与预测对照。每个 GL 槽为 [开始, 结束]，null 在本次查询中一直未就绪。这里只模拟查询开启、资源有效、频率为正且查询状态固定时的选择。统计名称用规范化后的 FName 字符串，精确模式按键相等判断。
- ordinary_from_supplied_inner 只取输入 inner_GPUTime。manual_copy_control 手动拿外层值做颜色对照。人工预测向量用于验证同像素最后一次写入与专项插值。程序不会用权重猜出分数，默认调用无外部覆盖。P0 独立脚本需与 dfm_pixel.py、DFM-metrics.csv、DFM-stat-rules.csv 放在一起。
- 14 项原回归及 7 项 P0 回归共 21 项。p0-check.log 是同版离线指令与合成对象的测试结果，含未模拟的环节。客户端文件、内部工作索引和指令实验环境不随包分发。


## 同批读数、平铺投影、PNG 和回调

先打开 [交互页](index.html#lab)，在内存示例里依次点击「B 高」「B 低」「首视角丢峰值」。前两组只改第二视角，固定平铺数字键保持一致。第三组演示只有首视角时会丢掉哪个峰值。相关证据见 [专题](Perf-Heatmap-Relay-20261229.md)。A、B、C、D 和预算是合成数据。B 高、B 低将 C 设为 1.75 GiB，重置为 2 GiB。

```powershell
python -B -X utf8 dfm_relay.py
python -B -X utf8 -m unittest test_pixel test_p0 test_relay -v
```

- 共 32 项。`DFM-view-comparison.csv` 给出全部 144 个固定字段的三种读法，输入均为合成的已写值。`relay-matrix.log` 核对 432 张指定 64 × 64 缓冲的标量与颜色，独立脚本另查 CSV 每项读取、源点颜色及差异格数。`relay-sample.json` 从四条合成 VmRSS 文本复算。`relay-collision.json` 对照只改 B 的两份输入和图片。`dfm_relay.py` 比对 PNG 指纹、整图数值差异范围、解码 RGBA、首视角投影、部分业务字段和回调条件。原生 146 个固定数字键逐位比较的记录见 `relay-collision.log`。随包只保留 Memory 投影，不用预填的其他字段充当有效读数。
- `relay-sampling.log` 和 `relay-events.log` 记录调度与委托。`relay-report.log` 和 `relay-predict.log` 记录档位、查表及预测覆盖。`relay-round.log`、`relay-decode.log` 为 PNG 编解码。`relay-payload.log`、`relay-queue.log`、`relay-feedback.log` 为同图读回、队列和异步结果。`relay-image-fields.json` 只保留合成图片业务字段。`relay-extra.log` 记录 GPU 统计名、三张扩展表及默认合并目标的差异，`relay-merge.log` 记录合并时数组和对象的处理。
- `DFM-GDOC-2024.csv` 是 2024 分享中的历史标准。没有把它当成本版真实表行。复算包不含游戏文件、模型、原始分享或联网实现。状态 5 的真实推进和非零预测仍未解决。

## 主动停止、普通更新与状态 6

[停止专题](Perf-Heatmap-Stop-20261229.md) 对照同一批数据在不同收尾条件下的变化。执行 `python -B -X utf8 dfm_stop.py` 可复核 [2,160 条观测](DFM-stop-comparison.csv) 及小时级文件名。`stop-start.log` 为入口参数、委托与命令值，`stop-run.log` 为 720 组控制与 4 张图，`stop-verify.log` 为 3 次连续采样至停止的结果，`stop-success.log` 为 1,440 组日志和日历对照，`stop-refs.log` 为定向引用。合成条件中的成功日志和图片均不能证明完成了全部样本。运行全部 38 项测试可使用以下命令。

```powershell
python -B -X utf8 -m unittest test_pixel test_p0 test_relay test_stop -v
```


## 空视角、绿色率与预算反推

**样本有效性补证。** 从状态 1 更新至 2 后立即停止，尚未产生视角的末点也能生成 712 个绿格。见[空视角、绿色率与预算反推](Perf-Heatmap-Validity-20261229.md)。

运行 `python -B -X utf8 dfm_validity.py` 可核对四组图、三种布局和两张 PNG 的相容预算。详见 [离线观测](validity.log)。


## 从资源快照到两张整图

**采样与统计补证。** 先按位置抽样，再按展开后的位姿抽样。移动与 HD 共用主位置数组。两项需求池能从流送快照复算，九个流送字段在默认实现只复制零。见[采样顺序、渲染统计与 HD 数据来源](Perf-Heatmap-Route-20261229.md)。

运行 `python -B -X utf8 route_verify.py` 核对位姿、流送统计和两张合成 PNG 的所有 RGBA 通道。运行 `python -B -X utf8 dfm_pixel.py route-mobile.json -o mobile-replay` 或 `python -B -X utf8 dfm_pixel.py route-hd.json -o hd-replay` 可分别保存数值、颜色和补洞距离。参阅[复算模型](route_model.py)和[离线实验](route.log)。

两张图拼接了四次独立首视角，预算分别为 1000 与 2000。复算从已更新的资源快照起算。旧的 `block352+偏移` 只用于验证人为给定中间值时的下游行为。没有观察到状态 5 的自然换点或启用模型。HD 指 Android 样本中的平台分支。


## 从场景组件到热力图

**状态 5 与灯光计数。** 当前默认分支只递减，未发现内部出口。组件与资产输入可算六个位置指标。三项灯光数在对照中来自坐标残留。见[抓帧回执、组件统计与 18 张实验图](Perf-Heatmap-Build-20261229.md)。

运行 `python -B -X utf8 dfm_build.py` 对照 512 组组件标志、432 组状态 9 情形及 18 张合成图。`python -B -X utf8 dfm_pixel.py build-input.json -o result` 输出移动端 A+B 的网格内存图，(208,200) 为 14，红色。见 [输入](build-input.json)、[逐项记录](build-observations.json)、[原指令段实验结果](build.log)。

`position.raw.mesh_snapshot` 必须单独提供。`platform` 控制位置采集，`palette` 独立控制出图。`components` 每个组件一项，给已解析世界与关卡，`flags662` 仅按本版 UStaticMeshComponent 的实现解释。`assets` 按对象 ID 组织。`chosen` 是已选尾部级数。`other` 顺序为 sp+72、80、88、192，`before208` 是旧小计。`skeletal_tails` 是每个骨骼已选的逐级字节数。`laboratory_words` 仅供实验回放，不作为实测数据源。对照 [网格内存输入](pair-position.json) 和 [需求池输入](pair-view.json)，同一组流送输入分别得到 3 KiB 绿色和 10240 B 红色。另 6 张图使用 pair- 文件名前缀。


## 2026-12-30 状态 5 对照

在离线包的根目录运行下方命令。前两条只用 Python 标准库。全图、绘图和全套测试沿用原依赖。

    python -B -X utf8 dfm_state5.py
    python -B -X utf8 dfm_state5.py --objects state5/example-objects.json
    python -B -X utf8 dfm_state5.py --pixels
    python -B -X utf8 dfm_pixel.py state5/example-map.json -o result-hism
    python -B -X utf8 -m unittest discover

[实验数据说明](state5/README.md)列出输入格式与证据边界。输出目录可自行更换。采集平台由 position.raw.hism_snapshot.platform 指定，配色由 palette 指定。旧 accepted_components 入口保持原义。两类输入不可混用。


## 2026-12-30 跨图与 PSO

在包根目录按输入独立复算 10 张表并运行反例测试。只使用 Python 标准库。

    python -B -X utf8 dfm_flow.py
    python -B -X utf8 -m unittest test_flow


## 2026-12-30 Shipping 与普通换点

[27 张表的字段、条件和复算方法](shipping/README.md)。在包根目录执行，均只使用 Python 标准库。

    python -B -X utf8 -S dfm_shipping.py
    python -B -X utf8 -S -m unittest test_shipping
