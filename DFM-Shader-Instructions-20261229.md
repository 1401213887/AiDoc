# DFM 手游的 Shader 指令数规范与各档数据

[交互图表](DFM-Shader-Instructions-20261229.html) · [全部分档、程序、逐笔绘制和复算脚本](DFM-Shader-Instructions-20261229.zip) · 2026-12-29

**可读的 DFM Android 构建里，能确认屏幕特效按指令数计分，粒子基准会记录平均指令数。没有找到一套对场景、角色、地形、UI 通用的 VS / PS 指令上限，也没有找到超限就拒绝导入、Cook 或提交的规则。** 团队内部美术规范、编辑器插件或 CI 仍可能另有门槛。下面把项目明文参数、通过程序逻辑推导的边界、实绘着色器离线编译分开列出。

| 想判断的事 | 可以使用的数值 | 适用范围 |
|---|---|---|
| 这个粒子是否进入检查清单 | MID 过绘 ≥ 3、屏占比 ≥ 20%、DrawCall > 4、粒子数 ≥ 50，满足任一项 | 只看已定位的清单筛选分支。记录的平均指令数没有用于这四个比较 |
| 屏幕效果何时给调度带来压力 | 每单位 `NumMaxInstructions`，普通分支 2,592 分，后处理分支 3,456 分 | 非 HD、资源行命中、`QuadArea` 为 0 或 1，需再检查合计和保护条件 |
| 场景 Shader 通常多大 | 历史主场景 2,274 笔写色，九个目标的 PS 中位数 945–1,082，P95 为 1,198–1,360 | 按真实 VS/PS 组合在 AOC 联编。主程序静态指令数，不能填进效果资源表 |
| 600、800、2,000 表示什么 | 引擎复杂度图例的三项刻度。效果评分还独立用到 600 和 800 | 两段原生逻辑的输入、用途不同 |

**证据范围**　国服 Android arm64 `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。文中地址为[本机原始 ELF](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so)的虚拟地址。同版 LE2110 固定缓存与版本未知的 15 帧分开计算。没有在线回读 CVar，未采集真机耗时。

## 1. 粒子检查清单实际检查什么

[DFMParticleBenchmark.hpp 第 22–36 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMParticleBenchmark.hpp#L22) 的 `AParticleBenchmark` 含相机、FX 资源表和粒子组件。普通基准汇总完成后，`0x15F39AF8–9B78` 先比较第一份 MID 记录的四项。一个条件满足就进入拼接 MID、HIG、LOW 的路径。下一步才从记录 +12 读取指令数并格式化。`0x15F39384–93C8` 关联 `/Content/ParticleCheckList.txt`，`0x15F39D24–9D54` 把路径和字符串传给下游。只能证实这段程序逻辑，未取得实际清单或资产拦截结果。

| MID 记录 | 偏移 | 进入清单的比较 |
|---|---:|---|
| Overdraw | +8 | ≥ 3 |
| 平均 Instructions | +12 | 仅记录，筛选未读 |
| ScreenSize | +16 | ≥ 0.2 |
| DrawCall | +40 | > 4，即至少 5 次 |
| ParticleCount | +44 | ≥ 50 |

**直接验证边界。** 用原版 ARM64 片段和合成数据做 405 组比较，395 组进入、10 组跳过。固定过绘 2.99、屏占比 0.19、4 DC、49 粒子，即使填 50,000 条也跳过。把指令数改成 0，粒子改成 50 就进入。50,000 只用于验证分支。这个结论不排除其他流程检查指令数。

### 平均指令与资源分是两个输出

读回在 `0x15F423C0 → 0x15F42688`，`0x15F42C30–C78` 拷贝 20 字节。把原始 5 个无符号数记作 A、B、C、粒子数、DC。普通聚合函数 `0x15F3A2D8` 按过绘乘面积比例从大到小排序，取前 `K = max(1, trunc(N × 0.3))` 项。N 为 0 时走空结果。A 为正时，排序量 `(B / A) × (A / 1882041)` 在实数下等于 `B / 1882041`，因此指令最重的样本也可能落在统计范围外。

| 聚合结果 | 所选 K 项的算法 |
|---|---|
| Overdraw | 对 B/A 取平均 |
| ScreenSize | A 的最大值除以 1,882,041 |
| AvgInstructions | 对 C/B 取平均，再除以 80 |
| ParticleScore | C 的和除以 (800 × K) |
| 粒子数与 DC | 各自取最大值 |

分母 A 或 B 为零时对应比值按 0 累积。公式按正常数值范围简写，实际存在单精度舍入。关键算术在 `0x15F3AA30–AB38`，0.3、1,882,041、0.2 三个常量位于 `0x15AD318 / 0x15A6448 / 0x15A2210`。**80、800 是换算系数。** 若只取一条且 B > 0，可以推得 `ParticleScore = AvgInstructions × B / 10`。多条要平均各条乘积，不能直接乘两个平均值。

另用 242 组合成序列核对排序和输出，长度 0–120，每个长度两次。例取三条 (A,B,C) 为 (100,100,8000000)、(100,200,16000)、(100,300,24000)。第一条推得指令数 1,000，只有最后一条入选，输出指令数 1、过绘 3、分数 30。复算使用 Unicorn 2.1.4，外部清零与排序深度的数学调用由宿主模拟。详见数据包的 `particle_replay.py` 与 `particle_results.txt`。

`0x15F391E4–9258` 写入[GPResource.hpp 第 1154–1156 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GPResource.hpp#L1154) 的是 **Score**，顺序为 MID→ParticleBenchmark、HIG→ParticleBenchmarkHigh、LOW→ParticleBenchmarkLow。这里只确认了内存字段。普通非 HD 动态调度在 `0x1103E5C0` 读通用字段 `ParticleBenchmark`，再按角度和距离折算，详见[已有评分链](file:///F:/dfm-workspace/reports/DFM-Six-02-FX.md#L17)。另有路径覆写最后两个计数，DC 可为 0。当前未取得 FParticleBenchmarkCS 的可核对主体，无法把 C 还原成特定硬件编译器的指令数，也不能断言写回了资产文件。

## 2. 屏幕特效指令数怎么计费

[GPGameplay.hpp 第 39623–39687 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GPGameplay.hpp#L39623) 给出按 `EPerfGearQualityLevel` 查找的 `FScreenEffectInfo`。其中 `NumMaxInstructions` 和 `QuadArea` 是两个 int32，偏移 0x120 和 0x124。名字中的 Max 不能单独证明有上限检查。普通路径把它当作输入值 I 参与乘法。

1. `0x14A3086C → 0xFE6E9E8 → 0xB3E0270` 取资源。常规非 HD 命中后，栈 +72 开始的结构将 I 与 Q 放在 +360、+364。
2. `0xB3E0520–0634` 解析 `ScreenEffectClass`，再通过默认对象和类继承链判定。类槽 `0x1FA70098` 在 `0xB3E09D8–0A48` 关联 `/Script/GPGameplay` 和 `ScreenPostProcessEffect`，可与[第 104068 行的继承关系](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GPGameplay.hpp#L104068)互证。匹配该类或子类时 H=600，标志为零时 H=800。相同输入，前者分数高约三分之一。
3. `0xB3E07CC、0808–0864` 未走热更替换时，Q=0 取 2,073,600，否则取 `trunc(float(Q) × 1920 × 1080 + 0.5)`，得到 P。屏幕单项分为 `trunc((I × P) / H)`。32 位整数乘法，以下假设非负且不溢出。Q=0 和 Q=1 同分，Q=2 翻倍。1920×1080 是约定尺度，并未读取当帧分辨率。
4. `0x14A30DF8–0E24` 先判断动态分 D 加屏幕分 S **严格大于** 两项预算之和，才会继续逐侧处理。S 可能还包含头盔效果。Android 默认两侧各保留 2 项，关注度 ≥1 的条目也会被保护。屏幕侧数量 ≤2 时有提前返回。超分既不等于禁止使用这个材质，也不保证它马上被隐藏。[排序和恢复逻辑](file:///F:/dfm-workspace/reports/DFM-Six-02-FX.md#L49)

**例子**　@3 的动态和屏幕预算是 80,000 与 60,000。令 Q=1，I=40，普通路径得 103,680，后处理得 138,240。两个都超过屏幕分项，若 D=0 且无其他屏幕项，都没超过 140,000。D=2,000 时，后处理合计 140,240，已越过总门槛，普通路径仍在门槛内。单个效果仍会受到保留数保护。


## 3. Android 所有设备档与玩法档

**先根据设备与画质找数字档，再看玩法是否改写。** 下表每个数字是 `sg.GameplayQuality`，加粗表示国服默认画质所在格。最后一列保留数据表的原始列名。SDK 中常规画质枚举为 0–4，枚举 5 是 TotalNum，不能推定 Super 是玩家可选的第六种普通画质。表中有数值也不代表该机允许选择该组合。

| DeviceLevel | VeryLow / UltraLowValue | Low | Medium | High | VeryHigh | SuperValue |
|---|---:|---:|---:|---:|---:|---:|
| L5 | 3 | 3 | 2 | **1** | 0 | 0 |
| L4 | 3 | 3 | 2 | **1** | 0 | 0 |
| L3 | 4 | 3 | **2** | 1 | 0 | 0 |
| L2 | 4 | **3** | 2 | 1 | 0 | 0 |
| L1 | **4** | 3 | 2 | 1 | 0 | 0 |
| L0 | **5** | 4 | 3 | 2 | 1 | 0 |

[AndroidGPMLevelFeature.json 第 99、253、407、579、868、1238 行](file:///F:/dfm_perfgear_tools/json/AndroidGPMLevelFeature.json#L99) · [国服 AndroidSettings 第 1306–1311 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L1306) · [PerfGear.hpp 第 72–87 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/PerfGear.hpp#L72)

还有两层独立选择。

- **资源行键。** `GetQualityLevel` 包装在 `0x11AC6918` 调 `0x107F6210`。非 HD 屏幕计分的 `0xB3E0418–0444` 与 `GetScreenEffectQualityLevel` 的 `0x107F6188–61B8` 对同一返回值查两张内容相同的表。常规 VeryLow / Low / Medium / High / VeryHigh 分别查 **0 / 1 / 2 / 2 / 4**。High 与 Medium 复用键 2。两张表地址 `0x3A3B430 / 0x3A22FB0`，输入 1–9 对应字节 1、2、2、4、0、0、0、0、4，其他返回 0。没有实际资源行，无法确认各行 I、Q 或工具如何生成 I。
- **材质与特效质量。** [Android 主表原始 Level1–6](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L507) 的 `r.MaterialQualityLevel` 是 1/2/3/4/5/5，[fx.EffectQualityLevel](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L3227) 是 1/1/2/2/3/3。Level 列与 DeviceLevel 分开。前者 Help 只写到 4，保留原始数值 5，不猜含义。[DefaultGame.ini 第 1642–1644 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L1642) 把 L5/L4 的前两档关联外部 6/7，L0 关联 8/9。[外部表](file:///F:/dfm_perfgear_tools/json/PerfGearExternalAndroid.json#L12) 的 6、8、9 将材质质量分别写为 2、0、1，8 还把特效质量写为 0。只有 6 写玩法档 3，与原格相同。

### 分数预算与指令数字段的临界值

下表 I 均为**推导出的第一个严格超过预算的整数**。每格按普通 / 后处理排列。Q=0 或 1，只有一个屏幕项且无额外项。左侧 I 列只比较屏幕预算。右侧 I 列假定 D=0，比较合计预算。两列都没有引入保留与重要性规则，不能当单材质准入标准。

| GameplayQuality | 动态预算 | 屏幕预算 | 合计 | I 首次超屏幕 | I 首次超合计，D=0 |
|---|---:|---:|---:|---:|---:|
| @0 | 160,000 | 120,000 | 280,000 | 47 / 35 | 109 / 82 |
| @1 | 133,333 | 100,000 | 233,333 | 39 / 29 | 91 / 68 |
| @2 | 106,666 | 80,000 | 186,666 | 31 / 24 | 73 / 55 |
| @3 | 80,000 | 60,000 | 140,000 | 24 / 18 | 55 / 41 |
| @4 | 66,666 | 50,000 | 116,666 | 20 / 15 | 46 / 34 |
| @5 | 66,666 | 50,000 | 116,666 | 20 / 15 | 46 / 34 |
| @Raid、@Breakthrough、@Arena | 66,666 | 50,000 | 116,666 | 20 / 15 | 46 / 34 |
| @Breakthrough@5 | 33,333 | 30,000 | 63,333 | 12 / 9 | 25 / 19 |

[AndroidScalability.ini 第 230–231、307–308、384–385、461–462、538–539、617–618 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L230)，[玩法覆盖第 705、775、908、1158 行起](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L705)。[AndroidEngine.ini 第 231–234 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L231) 前两行是注释，后两行才是保留项数。[DefaultEngine.ini 第 306、1232 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1232) 为非 HD 与按分数调度的静态条件。

普通模式与玩法质量的回调分别见 `0xC60B9A8/B9D4/B9E4`、`0xC60C0E4/C110/C120`。顺序为数字档、玩法、玩法加数字，随后按条件再应用数字加地图。组合段见 `0xC60CACC/CB40/CCF4`。SOL、BombDefusal 的相应玩法段未写这两项。Breakthrough@5 屏幕键为全小写，按同键应用且没有更高优先级覆盖时才取表中值。L0 选最低画质是上述 36 个静态格中唯一的 @5。没有线上配置或 CVar 回读，不能推定对局终值。

原 ELF 片段 `0xB3E0808–0864` 以 I=0–240、Q=0–4、两个类标志复验 **2,410 组**。总门槛 `0x14A30DF0–0E14` 对十段配置、三种 D、合计差 −1/0/+1 复验 **90 组**，均通过。详见 `screen_replay.py`。用表中小整数简化复算，临界值 = 预算整除单步分数后加 1。

## 4. 为什么 600 / 800 不能拿来卡场景 PS

[BaseEngine.ini 第 155–163、226–228 行](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/Engine/Config/BaseEngine.ini#L226) 中，MaxPixelShaderAdditiveComplexityCount、MaxES2PixelShaderAdditiveComplexityCount、MaxES3PixelShaderAdditiveComplexityCount 分别为 2000、600、800。Android 精确配置追踪各只命中引擎这一处。[UEngine 声明](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/Engine.hpp#L34151) 对应偏移 1840、1844、1848。`0x1A225B18–5CB8` 先绘制 Good / Bad / Extremely bad 等图例，再取对应字段，按 `MaxShaderComplexityCount=%d` 格式显示。屏幕评分走另一处立即数与类判断。

对可读配置、SDK、Lua、PerfGear 导出和原生渲染信息，用 NumMaxInstructions、InstructionCount、ShaderComplexity、ShaderBudget、ShaderCost、MaterialCheck 等交叉检索。没有找到单个 Shader 超限时判失败的执行链。编辑器端的完整规则、内部内容验收表和同版效果资源行仍是关键缺口。单凭客户端无命中也不能推断内部没有规范。


## 5. 九个 Adreno 架构实绘对照

[15 份旧帧清单](file:///F:/dfm-workspace/reports/Frame-Inventory-20261228.tsv)包含烬区 J、攀升 P，J3L 原件损坏。使用 [Frame-Events](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv) 中 3,489 笔绘制、65 次派发。按完整 SHA-256 匹配 122 VS、215 PS、8 CS。每帧取同时含 B10G11R11 与 D24S8 的主场景 RenderPass，其首个子通道 S0 有 2,362 笔，剔除 88 笔无写色后剩 2,274 笔，72 VS、146 PS、155 对。此口径可复现，不能等同于引擎 BasePass 计数器。

AOC 7.0.5、编译器 E17.51.10.00。采用[工具的 Vulkan 架构清单](file:///C:/Users/djangozhang/.codex/skills/workbuddy/aoc-shader-analysis/assets/aoc/OfflineCompiler.html#L1151)全部九项，别名不重复，A690 / A741 只支持 Direct3D。固定原始 SPIR-V、入口与实际搭档，VS 和 PS 同时编译，CS 单编。使用 Main Shader Stats 的 Total instruction count，按每笔绘制一次统计，最近秩分位数取排序后第 ⌈p × n⌉ 项。表内为 **P50 / P95 / 最大值**。

| AOC 目标 | 主场景 VS | 主场景 PS | PS > 1,024 笔数 | 独立对照 · 同版缓存 PS 单编 |
|---|---:|---:|---:|---:|
| A608 | 391 / 458 / 716 | 1073 / 1333 / 1432 | 1593 | 302 / 1078 / 1200 |
| A640 | 391 / 458 / 716 | 1076 / 1351 / 1451 | 1598 | 302 / 1071 / 1215 |
| A650 | 398 / 465 / 723 | 1074 / 1333 / 1435 | 1582 | 302 / 1073 / 1207 |
| A660 | 401 / 470 / 728 | 1082 / 1360 / 1454 | 1605 | 303 / 1092 / 1255 |
| A730 | 403 / 476 / 728 | 1021 / 1259 / 1367 | 991 | 267 / 1119 / 1272 |
| A740 | 403 / 476 / 728 | 1030 / 1272 / 1380 | 1250 | 270 / 1119 / 1271 |
| A750 | 394 / 477 / 707 | 1015 / 1259 / 1360 | 1124 | 270 / 1118 / 1287 |
| A830 | 385 / 456 / 685 | 945 / 1198 / 1312 | 688 | 258 / 1047 / 1186 |
| A840 | 386 / 457 / 686 | 955 / 1201 / 1315 | 688 | 259 / 1053 / 1208 |

**1,024 是用于反证的假设。** 同一组 Draw 里有 921 笔（40.5%）在一些架构超过、在另一些架构不超过。例如 P1L@219 在 A660 上是 1,166 条，A830 上是 876 条。主程序可能把部分运算移到 Preamble，A6 系列样本 PS 的 Preamble 中位数为 0，A740 为 104，A840 为 102。指令差不能换算为耗时差。结果无法证明任何架构执行更快，也不能据此排除团队使用另一种口径制定硬限额。

**末列严格隔离。** [LE2110 第 41 局终态](file:///F:/dfm-workspace/reports/Shader-Delta-Market-20261229.md#L9)的 391_41_post 与 392_41_late 拉取间隔 24.206 秒，主文件和掩码分别完整一致，GUID、尺寸、解析通过。4,695 个程序中只取能读出原始 SPIR-V 的 150 个，均为 PS。126 个各连 1 个图形包装，17 个各连 2 个，7 个各连 3 个。共 210,313 条全模块 SPIR-V 记录，和历史 345 个模块的完整哈希交集为 0。末列每支等权，只有缓存引用证据，不能称为场景样本或按此比较版本优化幅度。

### 为什么重新联编

- P2H@557 的 VS `755ede56dbef` 单独交给 A740，主程序是 106 条、4 个输出分量、0 个纹理读。搭配同笔 PS `5ea64d6cfd62` 后变成 **445 条、36 个输出分量、2 个纹理读**。还可见 BINNING VS 为 110 条。位置输出以外的运算会因下游需求变化。原始 VS [第 435、467、610–622 行](file:///F:/dfm-workspace/derived/frames/84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab/shaders/755ede56dbef618d880e0218379218a1b8128829084fffc79943d744135f5225.glsl#L435) 展示天空读取和输出。
- 九架构共 20,466 个主场景绘制与架构组合，VS 总数全部与单编有差异。PS 也有 330 个差异，其中 A640 占 219，A730 占 111。J3H@614 与 @696 共用同一 VS `8773b1a1db93`，配不同 PS 后，在 A740 分别是 399、431 条。只用 VS 哈希回填总数会出错。
- [历史对比笔记](file:///D:/shaders/capture_compare_notes.md#L34) 中的早期 VS 统计应按单编口径理解。A740 在本次统一的 S0 写色集合中，单编 VS 中位数 97，联编 403。不同统计集合和编译方式不能拼成同一档位基线。

### 同一架构不同用途的分布

以 A740 作例子，交互页可切到其余八种。类别沿用[逐事件标签](file:///F:/dfm-workspace/reports/Shader-Events-20261228.tsv)与[几何和光照拆分](file:///F:/dfm-workspace/reports/DFM-Six-Draws.csv)。前六行合计 2,274 次。skin4 / skin8 代表蒙皮权重布局，不识别具体人物或武器。late-blend 是晚段有混合的绘制，可能含多种效果。

| 分组 | 笔数 | VS 中位 / P95 | PS 中位 / P95 | PS 最大 |
|---|---:|---:|---:|---:|
| base · 普通顶点 | 1137 | 395 / 409 | 1051 / 1292 | 1380 |
| base · 实例 | 678 | 421 / 447 | 1030 / 1214 | 1292 |
| base · 四权重 | 325 | 464 / 476 | 1020 / 1156 | 1166 |
| base · 八权重 | 55 | 578 / 578 | 948 / 959 | 977 |
| equal · 深度相等着色 | 58 | 470 / 728 | 468 / 719 | 719 |
| terrain · CDLOD | 21 | 465 / 483 | 1214 / 1244 | 1244 |
| pre · 只写深度 | 88 | 292 / 461 | 30 / 99 | 144 |
| late-blend · 晚段混合 | 162 | 475 / 715 | 244 / 1183 | 1226 |
| UI | 779 | 45 / 58 | 123 / 337 | 412 |
| caster · 常规投影 | 81 | 242 / 242 | 6 / 6 | 6 |
| caster-mask · 带裁剪投影 | 7 | 242 / 345 | 19 / 120 | 120 |

**分位数回答的问题取决于权重。** 以 A740 为例，按主场景 155 个独立程序对等权，PS 中位 / P95 为 1,004 / 1,265，VS 为 398 / 578。按 2,274 笔 Draw 计，二者分别为 1,030 / 1,272 和 403 / 476。前者适合筛查内容库，后者体现复用频率。两者均没有按顶点数、屏幕像素数或调用次数加权。

**指令较少也可能有较多纹理读。** 烬区 J3H@483 的 PS 为 Lightmap + PCF，A740 主程序 1,380 条、纹理读 11、GPR 12。J3H@1255 为 PRT + PCF，1,292 条、纹理读 15、GPR 14。两者的 SPIR-V 函数内条数分别为 2,716、2,999，排序与 AOC 相反。这两笔的材质和资源都不同，不能据差值给光照特性定价。联编结果里 Scratch 均为 0，工具部分 occupancy 超过 100%，不作为利用率判断。

**SPIR-V 的量纲。** 对 2,274 笔 PS，函数内所有操作中位 / P95 为 2,059 / 2,799，帧库选定的算术子集为 271 / 360，图像读为 5 / 9。A740 的编译后纹理读为 7 / 14。前一项计入标签、控制流和局部操作，不含 OpFunction、OpFunctionEnd。按 Draw 重复计，OpVariable、OpAccessChain、OpLoad、OpStore 占 3,471,674 / 4,704,548，即 73.8%。这些中间操作没有一一对应的物理显存访问。[算术子集口径](file:///F:/dfm-workspace/tools/frame_spirv.py#L132)

## 6. 高低画质有没有换成更短的 PS

同机位比较完整 PS 哈希，排除缺低档的 J3H。H/L 来自文件标签，与上文数字档没有可验证的映射。结果是集合交集，未对齐每个物体。

| 机位 | 写色笔数 H / L | 独立 PS 数 H / L / 交集 | A740 PS 中位 H / L | A740 PS P95 H / L |
|---|---:|---:|---:|---:|
| 烬区 1 | 106 / 106 | 26 / 26 / 26 | 1051 / 1051 | 1274 / 1274 |
| 烬区 2 | 89 / 89 | 27 / 27 / 27 | 989 / 989 | 1272 / 1272 |
| 烬区 4 | 144 / 132 | 26 / 25 / 25 | 1020 / 1020 | 1272 / 1272 |
| 攀升 1 | 201 / 190 | 43 / 41 / 41 | 1019 / 1019 | 1272 / 1347 |
| 攀升 2 | 247 / 247 | 43 / 43 / 43 | 1103 / 1103 | 1214 / 1214 |
| 攀升 3 | 160 / 160 | 31 / 31 / 31 | 1030 / 1030 | 1292 / 1292 |
| 攀升 4 | 68 / 68 | 20 / 20 / 20 | 897 / 897 | 1272 / 1272 |

低组 **992 / 992** 笔的 PS 在同机位高组中都能找到，高组 1,009 / 1,015 笔也能在低组找到。要求 VS 和 PS 同时匹配时低组为 991 / 992。合并后 A740 的两组 PS 中位 / P95 均为 1,030 / 1,272。现有样本不支持“低画质会整体替换为指令更少的一套场景 PS”的推断。也不能据此断言画质切换无效，运行常量、分支、分辨率、覆盖、资源精度和绘制量仍可能变化。

## 7. 如何把结果用于评审

建议把上表当作**同架构、同阶段、同用途的复查参考**。例如在 A740 对比相似材质时，UI 的 337 条、普通顶点组的 1,292 条、深度相等着色的 719 条都是本样本 PS 的 P95。先检查高于各自参考线且覆盖大、重复多的绘制，再用对应手机 GPU 时间和质量差异确定是否需要调整。小样本的尾部容易由单支程序决定，不能当验收线。

对于屏幕效果，应先回收同版资源表的 I、Q、效果类和生成工具记录，明确它用哪种指令口径，再用分项分数与总分日志比对。粒子则复核 MID 四项条件和高压样本中的 Score。要确认是否存在硬限额，最有用的补证是材质检查脚本或 CI 规则中具体的比较、目标平台、编译选项和失败动作，或一条可复现的超限失败记录。

### 数据与复核

- [帧库说明](file:///F:/dfm-workspace/reports/Frame-Samples-20261228.md) 与 [S0 识别](file:///F:/dfm-workspace/reports/DrawCall-Triangles-20261229.md#L100)。帧库 verify 通过，payload 为 `84592cc84f2b958f9a18382b99bbbb9e1fb199485105bbac044d9290fe00e8ab`。部分 EID 由提交顺序推算，精确身份以帧、阶段、完整哈希为准。
- 345 个模块 × 9 的单编、231 对 × 9 的联编、同版缓存 150 支 × 9 的单编均成功，共 6,534 次 AOC 调用。全帧 31,986 条逐事件结果可按帧、EID、角色、GPU 过滤。聚合使用原始 TSV，补齐 Shader-Events 缺少的 35 个全局计算派发，未将派发残留的图形绑定计入绘制。
- [数据包](DFM-Shader-Instructions-20261229.zip) 含 summary、events、pairs、aoc、cache、matrix、budgets、audit 八张 CSV 和合成测试。AOC 投影看不到实机频率、实际缓存命中、带宽、动态分支执行和覆盖率。旧帧、手机缓存、配置表与合成输入均单独标记。

