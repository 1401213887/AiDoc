# DFM Deep PSO：预热、按需编译与跨局复用

版本与范围：Delta Force Mobile Android `1.201.37119.49`（LE2110，2026-12-29 离线衍生样本 `maps-20261229`，403 个目录、60 个唯一主缓存、34 个唯一掩码），ELF Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。GR 仅作当前实现的只读对照：引擎 `5.5.4`，Changelist `1374017`，分支 `++GR+DevTest`。所有材料均为本地已有可读文件，未连接设备、未做在线采集、未修改游戏或引擎源码。

工作目录：`D:\GR_DevTest\.planning\2026-12-30-dfm-15\PSO`。本文是该目录脚本与结果的汇总增量报告，历史报告保留原样。

本版已吸收 2027-01-01 续作的原生指令复核。关键修订有四处。DFM 1.201.37119.49 的 `MinBindCount` 注册默认为 0。`GameUsageMask` 不只是保存用的标量，它已有 setter、谓词和消费者组成的静态指令链。`TempScanVulkanPSO_` 是加载时把正式缓存临时改名成该前缀，扫描成功后再恢复正式名，正常终态无残留符合实现。实测外层 `VulkanPSO_*` 是驱动容器，不能把其中前 20 字节当作 `FPipelineCacheFile` v20 头。

---

## 0. 结论摘要

1. **跨局增量是单调整加。** 从 `00_before` 到 `399_42_post` / `400_42_late`，主缓存新增 3,970 个独立正文、3,555 个图形搭配、4,102 个包装，删除与回流均为 0。59 次唯一状态变化全部只增不删。
2. **42 局 post/late 终态完全一致。** 42 对 post 与 late 的主缓存 SHA-256、掩码 SHA-256、文件大小与解析结构完全相同。late 相对 post 的暂停间隔（`late.begin − post.end`）为 6.741–40.549 秒，期间没有新正文进入主缓存或掩码文件。
3. **记录号 `r` 会随插入顺延，不能当身份。** 按原始程序 SHA-256 追踪 4,720 个正文，跨全部状态恒为 1 个标签、1 个展开摘要，标签换主 0 次。4,675 个正文至少换过一次 `r`，最广者用过 52 个不同 `r`。相邻状态同 `r` 位置有 199,658 / 376,692 已换成另一正文。例：`067_09_post r2735` 是 PS `2ab58034…`，`080_10_post` 同一 `r2735` 已是 PS `8359e5e8…`。
4. **正文已缓存不代表搭配已缓存。** 100 个图形搭配在两端正文都已出现后才首次真正被链接，最大延迟 48 个唯一状态。例：VS `725e3eab…cd62` 首见 `030_04_post`，PS `9378d342…a02c` 首见 `067_09_post`，两者首链在 `399_42_post`。
5. **同场景复用仍会新增。** 严格 `(mode,scene,profile)` 重复 0 局。放宽后 12 个同场景复跑局仍新增 1,051 个正文、939 个图形搭配、1,124 个图形包装、1 条计算包装、8 条掩码追加。即便仅换玩法、`(scene,profile)` 相同的 3 局，也仍新增 46 个正文、44 个搭配、45 个图形包装。
6. **`CachedUsageMasks_<GUID>.txt` 在 DFM 二进制里有一等读写实现，并与 `GameUsageMask` 状态链相接。** 1.201.37119.49 的原生代码存在 `SaveCachedUsageMasks` / `LoadCachedUsageMasks`、路径构造、十进制逐行序列化、去重集合与读写日志。保存挂在主 Vulkan pipeline cache 保存成功之后的路径上，且只在“预编译完成保存”与“退出保存”两条入口带掩码写入标志，“仅大小变化保存”入口不带该标志。读取挂在 `ShaderPipelineCache.CacheFile/LastOpened` 成功解析之后。setter `0x1176eac4` 在守卫下写入全局 `[0x201367a0]` 与谓词 `[0x1f5aa528]`，消费者 `0x10a51d40` 的 `0x10a51e20–2c` 用该谓词筛选候选。历史集合 `0x20156f90` 又被 `r.Vulkan.EnableUsageMaskCache` 非零时的 `0x1176e1f4` 入口用于识别已预编译目标。此处只证明静态实现，本次 42 局的实际分支与命中仍未知。
7. **掩码文件与主缓存独立写入。** 掩码 34 个唯一版本全部严格逐行追加（33 次追加，无删改、重排、重复）。402 个相邻样本边界中，22 次两侧同变，36 次主变而掩码仅 mtime 变，1 次仅主变，11 次仅掩码增，87 次主不变而掩码仅 mtime 变，245 次无界内变化。文件 mtime 不能证明写入或编译时刻。
8. **DFM 在通用 UE 框架上加了大量 PSO 专用层，若干注册默认值已有指令级复算。** `cvar_registry.py` 从两条初始化函数解析 1,152 条指令与 37 个命名注册，包括 28 个 PSO 范围 CVar 和 5 个控制台命令。关键注册默认值有 `MinBindCount=0`、`StartupMode=1`、`BackgroundBatchSize=1`、`BatchSize=50`、`PrecompileBatchSize=50`、`BackgroundBatchTime=0`、`BatchTime=16`、`PrecompileBatchTime=0`、`GameFileMaskEnabled=0`。`SetBatchMode` 按 mode 从三对影子槽取值写入 `this+292/+296`。四个 DFM 入口 `0x15f865b4`、`0x15f8a35c`、`0x15f8e0b4`、`0x15f8e7bc` 分别携带不同 mode、比较器与成功后的切模式条件。`TempScanVulkanPSO_` 的临时改名与恢复、`0x15f914c4` 的委托解绑也已闭合。
9. **缓存格式必须分层表述。** DFM 包内明文 `stable.upipelinecache` 的既有报告给出 `FPipelineCacheFile` 版本 20 与 `TOCSTART`。本版 ELF 的 `0x11f15b80` 验证 20 字节头、魔数、版本 20、Game Version、Platform 与 TOC Offset。实测外层 `VulkanPSO_<GUID>.5143.6060001` 从固定 32 字节驱动容器头开始，随后是 16 字节记录头与 zlib 记录，外层头并非上述 v20 魔数。GR 5.5.4 源码为版本 29 与 `TOCSTAR2`，且没有 `CachedUsageMasks` 旁文件。
10. **证据边界。** 本文能证明的是缓存实物增量、确定性复算的身份迁移、静态配置、CVar 注册默认值、原生控制流与数据流。本文不能证明本次 42 局的实际命中率、每次编译的耗时与卡顿收益、运行时实际采用的 CVar 覆盖值、实际执行了多少次掩码谓词命中或“已预编译”分支、驱动层是否因缓存减少编译。这些需要同版设备日志、trace、CVar 回读或受控对照，见第 7 节。

---

## 1. 证据分层与版本

| 层 | 内容 | 本报告中的用法 |
| --- | --- | --- |
| 历史未知版抓帧 | 15 份历史 Vulkan 抓帧，345 个去重程序，11 个与本版 Global 匹配 | 只作背景，不用于本版结论 |
| 静态配置 | Lua、ini、SDK 反射、设备档表 | 证明存在配置入口与默认值，不证明运行值 |
| 原生实现 | `libUE4.fix.so` 反汇编、UTF-16LE 字符串、寄存器数据流断言 | 证明代码路径、注册默认值与门控条件，不证明本次执行 |
| 缓存实物 | 403 个样本目录内的 `VulkanPSO_<GUID>.<ver>` 与 `CachedUsageMasks_<GUID>.txt` | 全量复算的输入 |
| 确定性复算 | `replay_pso.py`、`identity_audit.py`、`cvar_registry.py`、`usage_mask_audit.py`、`cache_header_audit.py`、`pso_control_audit.py` | 本文所有计数、哈希、注册表与指令锚点的直接依据 |
| 推断 | 由实现与缓存形态推出的解释 | 均标明未验证，列入外部缺件 |
| 实测 | 设备运行采样、trace、日志 | 本次没有新增设备实测 |

版本标识：包 `1.201.37119.49`，GUID `46D343D44CF03760D430FD8573BA2D5C`，主文件名 `VulkanPSO_46D343D44CF03760D430FD8573BA2D5C.5143.6060001`，旁文件 `CachedUsageMasks_46D343D44CF03760D430FD8573BA2D5C.txt`。ELF 内 `0x11f16b84` 以 `.%x.%x` 拼后缀，取自 RHI 对象 `+2336`、`+2340` 两个 32 位字段，说明该后缀来自运行时驱动信息，而不是固定常量。

历史报告与本文关系：

- `F:\dfm-workspace\reports\PSO-Selection-20261226.md`：启动/质量筛选、区域位、MinBindCount 与静态枚举统计。
- `F:\dfm-workspace\reports\PSO-Expansion-20261226.md`：包内 95,674 条 Vulkan PSO 的阶段组合、掩码与重复形态。
- `F:\dfm-workspace\reports\PSO-States-20261226.md`：包内明文 `stable.upipelinecache` 的版本 20、`TOCSTART` 与记录布局。
- `F:\dfm-workspace\reports\VulkanPSO-Maps-LE2110-20261229.md`：42 局长序列的既有分析，本文脚本独立重读原件复核。

---

## 2. 403 样本全量复算

脚本与结果位于 `.planning\2026-12-30-dfm-15\PSO\`：

- `replay_pso.py`：逐目录读取两个原件，校验大小与 SHA，解压校验内层 zlib，解析记录、正文、包装、引用与掩码。
- `parse-cache.pkl.gz`：60 个唯一主缓存的解析缓存，按完整文件 SHA-256 建键，可复用加速。
- `results\replay-result.json`、`replay-rounds.tsv`、`replay-transitions.tsv`、`replay-masks.tsv`、`replay-delayed-pairs.tsv`。
- 运行方式：`python -X utf8 replay_pso.py`（首次解析约数分钟，命中缓存后秒级），本次稳定复现。

### 2.1 规模与终态

| 指标 | `00_before` 基线 | `399_42_post` 与 `400_42_late` |
| --- | ---: | ---: |
| 文件字节 | 9,253,635 | 87,109,140 |
| SHA-256 | `bd378148b521fe2154e24db3c5982cc21e46d774ad10747e9fc8ed3df0abad55` | `d2c39e9aac773070f432689544480d82c02fb935e879a441e0ee10f51af2bcb4` |
| 记录 | 1,338 | 9,410 |
| 独立正文 | 750 | 4,720 |
| BC 正文 | 735（VS 613 + PS 122 等分布以结果文件为准） | 4,569（856 VS / 3,692 PS / 21 CS） |
| PS SPIR-V 正文 | 15 | 151 |
| 包装 | 588 | 4,690 |
| 图形包装 | 573 | 4,669 |
| 计算包装 | 15 | 21 |
| 图形搭配 | 525 | 4,080 |

终态 4,720 个正文全部被实际引用（`ever_never_referenced = 0`）。掩码初值两份为 `0x0` 与 `0x4000000000000080`，终态掩码 SHA-256 `153e523676977562c59c58127ef100e1765f880494fe77863e2566aee0aaf80b`，大小 682 字节，35 行。

读数说明：唯一 GUID 只有 1 个，主文件名只有一个版本后缀 `.5143.6060001`。403 个样本中 402 个带 `meta.json`，`00_before` 无 meta，因此该样本只作内容比较，不用来确认时间。

### 2.2 增量分解

- 基线到终态：新增正文 3,970，新增图形搭配 3,555，新增包装 4,102（图形 4,096 + 计算 6），删除正文 0、删除搭配 0、删除包装 0，回流 0。
- 59 次唯一状态变化全部是“只增加不删除”。正文新增按阶段分布与包内静态缓存分列统计，不与设备实际编译次数混算。
- 42 局 post/late 边界一一相同；末局 `399_42_post` 结束到 `400_42_late` 开始间隔 26.047 秒（`settle42.json` 与 `results\replay-result.json` 一致），SHA 与结构仍全同。
- 旧报告口径差异：旧报告写“延迟 8–46 秒”采用 `late.begin − post.begin` 取整，本脚本 `gap_seconds` 采用 `late.begin − post.end`，范围 6.741–40.549 秒，两者不矛盾。

### 2.3 延迟搭配（正文齐、搭配后到）

`results\replay-delayed-pairs.tsv` 与 `replay-result.json` 的 `delayed_pairs`：

- 有 100 个图形搭配在两端正文各自首次出现之后，才在更晚的唯一状态里第一次被真实引用（不是仅被记录）。
- 最大延迟 48 个唯一状态，分布从 1 到 48 个唯一状态。
- 示例：VS `725e3eab…cd62` 首见 `030_04_post`，PS `9378d342…a02c` 首见 `067_09_post`，首链 `399_42_post`。
- 解释边界：这只证明组合在更晚样本才进入缓存，具体由哪个游戏事件触发（材质变体首用、画质切换、地图路径或延迟写入）无法由缓存确定。

### 2.4 正文身份与记录号迁移

`identity_audit.py` 读取 `parse-cache.pkl.gz` 与 `replay-result.json`，9 秒级完成，输出 `results\identity-audit.json`、`identity-relocation.tsv`、`repeat-visits.tsv`、`first-observation-by-round.tsv`、`mask-timing.tsv`、`identity-audit-stdout.txt`。

- 身份以原始程序 SHA-256 建立。4,720 个正文在任一体内最多 1 条记录，跨状态仅 1 个 tag、1 个 expanded digest；全部出现过的 9,410 个记录标签从未换主，标签冲突 0。
- 4,675 / 4,720 个正文曾至少换一次 `r`，最广者在 60 个状态里用过 52 个不同 `r`。不同 `r` 数直方图见 `identity-audit-stdout.txt`。
- 相邻状态共有观察 190,573 次，其中换号 97,432 次，占 51.126%。保留正文按旧顺序读取新 `r` 严格递增，59 次变化中相对顺序下降 0 次，说明变化来自新记录插入导致的顺延。
- 反例：`067_09_post r2735` 是 PS `2ab58034…`、tag `0x68bf22a2`；`080_10_post r2735` 是 PS `8359e5e8…`、tag `0xe571092f`。因此“相同正文在索引/r 号上换了位置”成立，不能据此认为正文被重复存储或被替换。

### 2.5 包装身份与多重性

- 包装身份取 `(tag, expanded SHA)`。终态 4,690 个包装身份从未改绑目标（0 次）。4,658 个曾换 `r`，换号观察 102,226 次。
- 59 次相邻状态共新增 4,102 个包装：图形 4,096，计算 6。图形新增中 3,717 个目标签名此前未见；379 个目标签名已存在，属于同一 VS/PS 新增另一包装。
- 若按整局 pre→post 口径，376 个落在进局前已有的搭配上；差 3 个是同一局内前一个状态刚建立搭配、后一个状态又加包装。
- 终态一个搭配对应的包装多重性：1 个 3,650 对，2 个 273 对，3 个 156 对，5 个 1 对。可见缓存保留同一 Shader 搭配的多份包装记录，来源可能是不同渲染状态或管线描述差异，缓存本身不能替代状态枚举。

### 2.6 重复配置复跑

`results\identity-audit.json` 的复访统计：

| 复跑口径 | 局数 | 新增正文 | 新增图形搭配 | 新增图形包装 | 新增计算包装 | 掩码追加 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 严格 `(mode,scene,profile)` 全同 | 0 | - | - | - | - | - |
| 同场景复跑 | 12 | 1,051 | 939 | 1,124 | 1 | 8 |
| 同 `(mode,scene)` 复跑 | 7 | 611 | 547 | 未单列 | 未单列 | 未单列 |
| 同 `(scene,profile)` 仅换玩法（15/19/22 局） | 3 | 46 | 44 | 45 | 0 | 0 |

结论：同场景再次进入并不能把新增归零。新增与既有缓存、玩法/画质/局内路径以及驱动包装差异相关，不能解释为“首次进入某地图专属”。

### 2.7 首次观察窗口

- 3,970 个新增正文中，921 个（含 61 个 SPIR-V）在该局 post 拉取前已首次出现，3,049 个（含 75 个 SPIR-V）到 post 才首次出现，late 再新增 0。
- “post 前已见”覆盖加载、局内、结算与后台写入等窗口，不等于精确编译时刻。late 无新增说明末次拉取时主缓存与掩码已经稳定。

### 2.8 掩码文件与主缓存时序

34 个唯一掩码状态全部是逐行追加：共 33 次追加，无删改、重排、重复。每个非零行高 6 位只有一个 qfield ∈ {4,8,16,32}，低 58 位只有一个区域位。即运行期写入的掩码是“质量位 + 区域位”的组合，与启动 Lua/原生路径的位定义一致（见第 3 节）。

402 个相邻样本边界（扣掉无 meta 的 `00_before→001_hd`）：

| 边界形态 | 次数 |
| --- | ---: |
| 主缓存与掩码两侧内容同变 | 22 |
| 主缓存内容变，掩码仅 mtime 变（同 SHA） | 36 |
| 仅主缓存内容变 | 1 |
| 仅掩码内容增 | 11 |
| 主缓存内容不变，掩码仅 mtime 变 | 87 |
| 无界内变化 | 245 |

33 次掩码追加的窗口：按样本首次观察，10 次早于该局首个新主缓存，22 次同一样本，1 次更晚。按设备 mtime 与该局首个新主缓存 mtime 比较，21 次掩码更晚、2 次同秒、10 次更早，范围 −1,582 至 +609 秒。`touch_only_mask = 123`，`touch_only_cache = 0`。由于 mtime 只到秒且采样有间隔，这组数据只证明两个文件独立异步写入，不能排除两次样本之间更早或重复写入，也不能把 mtime 或变化次数当编译次数或精确时刻。

---

## 3. 静态配置与启动筛选（沿用并核对旧报告）

本节依据 2026-12-26 已核报告与包内明文导出，不冒充本轮实测。

### 3.1 启动入口

- `PreCompilePSOLogic.lua` 第 26–40、57–63 行：先设 `r.GameLaunch.EnableGameLaunchPreCompilePSO 1`，再调 `DFGameLaunchManager:StartPreCompilePSO()`。SDK `DFMGameLaunch.hpp` 479–489 行给出入口 `0xF7D0B14`，尾跳 `0xF7C00C8`，`0xF7C0394` 直达 `0x15F8E4F8`，与 `PrecompilePSOStartup` 反射入口目标相同。
- `StartPreCompilePSO` 路径读取 `r.ForcePrecompilePSOWithMaterialQualityLevel`，直接调用 PSO 系统的 `PrecompileAll` 则读取 `r.MaterialQualityLevel` 并限制到 0…5。
- `ShouldPreCompilePSO`（`0x1326B834` 一带）对启动级别 1 要求 RHI 查询返回 4（OpenGL 识别），对级别 2 直接允许，其余拒绝。通过后仍需启用开关、系统对象、内存阈值（GB 整数严格大于比较）以及版本串不等于 `PSO Done Version` 才继续。
- 设备档 `DefaultDeviceProfiles.ini` 与 `AndroidGPMLevelFeature.json` 给不同档写入启动级别、强制质量 q 与 MinBindCount；静态文件顺序不能推断最终优先级，检测值与 Lua 的 `APMLevel` 是否一致无证据。

### 3.2 掩码位与筛选方向

- 质量位固定为 `1ULL << (58 + q)`，q 取 0…5。
- 区域位来自 `r.PSOPrecompileAreaName`。SDK `DFMPSO.hpp` 45–54 行的阶段枚举 `START_UP=1、ALL_GAMEITEM=4、ALL_EFFECT=8、ALL_CHARACTER=16` 在 `0x15F8D8AC–D988` 都映射到固定名称 `Login` 的区域查找，`ENTER_MAP=32` 在 `0x15F8D99C–D9A8` 使用传入区域名。阶段枚举本身没有直接 OR 进掩码。
- 默认谓词 `0x19a52908` 只有三条指令，返回 `(x0 & x1) == x0`，即候选掩码包含被请求的全部位。`DFMPSO.EnablePrecompileAllQuality > 0` 时请求可变为全 1。另有 DFM 比较器 `0x15f8dc54` 与 `0x15f8ea20`，前者回退到同一包含关系，后者回退要求高 6 位质量部分与低 58 位区域部分的交集均非零。这些是不同调用点的谓词，不可合并成一个无条件公式。
- `r.ShaderPipelineCache.MinBindCount` 在 DFM 1.201.37119.49 的注册调用中默认值为 **0**。旧稿写默认 100 属于误套旧口径，已撤销。`native\cvar-registry.tsv` 记录的寄存器包装基址为 `0x20156d50`，注册对象指针槽为 `0x20156d58`，当前线程影子指针槽为 `0x20156d60`。包内 `ApmUtil.lua` 第 129 行另有把它设为 0 的命令调用。设备档或 ini 是否覆盖运行时值仍需回读，注册默认值本身不等同实机最终值。

### 3.3 包内明文统计（静态，不等于实机编译）

`PSO-Selection-20261226.md`：Vulkan 95,674 条中 14,068 条覆盖多个质量位，3,405 条低位全零，16 条掩码为全 1。GLES 5,991 条中 1,506 条覆盖多个质量位且全部低 58 位为零。各 q 的候选数、历史报告列出的门槛 100 敏感性候选数与区域并集范围见该报告表格，其中门槛 100 不能当作 DFM 本版注册默认值。`PSO-Expansion-20261226.md`：Vulkan 图形 95,647 条，17,031 个不同阶段组合，12,678 个组合有多条记录，最大组合 113 条。`PSO-States-20261226.md`：两份明文 `FPipelineCacheFile` 版本 20、目录标记 `TOCSTART`、平台编号 Vulkan 21 / GLES 24，记录定长段末 34 字节尚无可靠语义。

---

## 4. DFM 原生 ELF 深化（本轮新增）

目标文件 `F:\dfm-re-kit.tar\dfm-re-kit\binaries\1.201.37119.49\libUE4.fix.so`（561,598,896 字节），`.text` VA `0x7e7bdd0`、大小 `0x13c2e1f8`。工具为 NDK 25.1.8937393 的 `llvm-objdump.exe`。关键字符串为 UTF-16LE，早期用 ASCII 扫描得到 0 命中不能作为不存在依据。

产物：`native\*.asm` 与对应的 `native\*.annotated.txt`（当前各 62 份，`annotate_asm.py` 自动注释 adrp+add 字符串目标）、`native\literal-xrefs.json`、`native\storage-xrefs.json`、`native\wide-strings-pso.txt`（按 PSO 关键词抓取的全部宽字符串，505 行）。`xref_scan.py` 是定位器，所有结论均回读完整函数。续作另把关键事实写成 280 条可执行指令/注册断言，分属 `usage_mask_audit.py`、`cache_header_audit.py`、`pso_control_audit.py`。

### 4.1 `CachedUsageMasks`、`GameUsageMask` 状态链与保存入口

**路径构造 `0x117703f0`**：读单例 `[0x20156ee8]` 的 GUID 字段（`+276`），前缀 `CachedUsageMasks_`、后缀 `.txt`。当 RHI 类型为 4（Vulkan）时选 `VulkanProgramBinaryCache` 目录，否则选另一全局 FString 目录，并处理路径分隔符。结果与实测文件名 `CachedUsageMasks_46D343D44CF03760D430FD8573BA2D5C.txt` 完全一致。同函数还引用 `ProgramBinaryCache`。

**读取 `0x1176ff90`（`LoadCachedUsageMasks`）**：

- 检查全局 `0x1f5ab57c`。
- 清空全局 `TArray<uint64>`（`0x20156f90` 指针、`+8` num、`+12` max，另有标志 `0x20156f9c`）。
- 调路径函数、`0x11770208` 读文件并按 CR/LF 拆行。
- 每行解析十进制 uint64 后加入全局集合。
- 打印 `[martywu] FShaderPipelineCache::LoadCachedUsageMasks` 与 `\t[martywu] LoadCachedUsageMasks: [%llu(%llx)`。

**写入 `0x11770810`（`SaveCachedUsageMasks(uint64)`）**：

- 检查 `0x1f5ab57c`。
- 把参数 x0 加入全局去重 `TArray<uint64>`（`0x20156f90`）。
- 调路径函数，遍历全局数组。`0x10781910` 以 `%llu` 格式化，`0x11770ab8` 用换行连接，`0x11770c80` 经 `IPlatformFile` 写盘。
- 日志为 `[martywu] FShaderPipelineCache::SaveCachedUsageMasks:[%llu(%llx)]` 与 `... Num:%d`。

这与实物文件“每行一个十进制数、严格追加、内容为质量位与区域位”的形态一致。`martywu` 只是代码内日志前缀，不能当外部文档来源。

**全局 `GameUsageMask`、setter 与谓词**：

- `0x1176eac4(x0=mask, x1=comparator_or_null)` 在两次守卫调用 `0xfe55958`、`0xfe55964` 之间把 `x20` 写入 `[0x201367a0]`，并把旧全局值留在 `x21` 返回。比较器 `x1` 为零时改用默认 `0x19a52908`，否则使用调用方传入值，结果写入 `[0x1f5aa528]`。命令行 `psocache` 分支只在此函数内负责首次读取并打印 `Forcing PSO cache from command line`。
- 默认谓词 `0x19a52908` 为 `bics xzr,x0,x1` 后 `cset w0,eq`，即 `(x0 & x1) == x0`。
- 条件谓词 `0x19ac9c80` 读当前线程的 `GameFileMaskEnabled` 影子值。值为零时直接返回真。开启时计算 `x8=x0&x1`，要求 `x8` 分别与 `0x38000`、`0xfc0`、`0x3f` 的交集非零。`0x1176f4ec` 在 `0x1176f760–68` 把 `PreCompileMask` 影子槽 `0x20156d00` 的当前值与这个比较器交给 setter。
- 消费者 `0x10a51d40` 在 `0x10a51df8/dfc` 取得两个页地址。`0x10a51e20` 从 `[0x1f5aa528]` 取谓词，`0x10a51e24` 从 `[0x201367a0]` 取全局掩码，`0x10a51e28` 取表项 `+160` 的掩码，`0x10a51e2c` 间接调用。`0x10a51e30` 在返回假时跳到下一候选，返回真才继续后续筛选。由此可把 `[0x201367a0]` 确认为运行时参与候选判定的 `GameUsageMask` 状态，C++ 源码标识符仍因符号剥离而不可恢复。

**DFM 封装入口 `0x1176e1f4(mask, comparator, mode)`**：

- 它先通过 `0x20156d48` 指向的线程影子数组读取 `GameFileMaskEnabled`，为零时提前返回。
- `r.Vulkan.EnableUsageMaskCache` 直接变量位于 `0x1f5ab57c`。该值非零时，入口扫描全局历史集合 `TArray<uint64>` `0x20156f90`，目标 `x21` 已在集合内则走 `0x1176e758` 的已预编译分支，相关日志为 `Target mask already precompiled.` 与 `Target mask already precompiled in binary.`。变量为零时跳过历史集合查询，直接进入 setter。
- 新目标调用 `0x1176eac4(target, comparator)` 后把 `this+302` 置为 1。后续从 `0x20156d60` 取得 `MinBindCount` 影子数组指针，再按线程索引读出门槛值放入 `x2`，在 `0x1176e528` 调 `0x1176ebf0` 生成有序任务。新目标路径的日志为 `New ShaderPipelineCache GameUsageMask ... Enqueued %lld of %d tasks for precompile.`。
- 同一入口有四个 DFM 调用点，如下表。`w2` 是入口第三个参数，`SetBatchMode` 发生在返回后的不同条件分支，不能把四个调用点概括成同一种批模式切换。

| DFM 调用点 | 传入比较器与 `w2` | 返回后状态与 `SetBatchMode` |
| --- | --- | --- |
| `0x15f865b4` | `x1=0x15f8dc54`，`w2=1` | 调用后即写 `this+392=1`。结果成功且测得 `s0<1.0` 时调 `SetBatchMode(2)` |
| `0x15f8a35c` | `x1=0x15f8dc54`，`w2=2` | 成功才调 `SetBatchMode(2)`，并写 `this+392=3`、`this+393=0` |
| `0x15f8e0b4` | `x1=0x15f8dc54`，`w2=1` | 成功且 `0x19ac8b5c()>0` 时写 `this+392=4`、调 `SetBatchMode(0)`，随后写 `this+393=1` |
| `0x15f8e7bc` | 标志为真选 `0x15f8ea20` 与 `w2=2`，为假选 `0x15f8dc54` 与 `w2=1` | 调用后即写 `this+392=1`。成功且测得 `s0<1.0` 时调 `SetBatchMode(2)` |

两个 DFM 专用比较器的回退路径也已读全。`0x15f8dc54` 在 `0x15f8dde8–ddfc` 计算 `x8=x0&x1`、`x9=x0` 并以相等置结果，即 `(x0&x1)==x0`。`0x15f8ea20` 在 `0x15f8eae8–eb24` 分别检查高 6 位 `0xfc00000000000000` 与低 58 位 `0x03ffffffffffffff` 的交集是否非零，在 `0x15f8ebcc–ebd8` 回退为两者都非空才返回真。二者之前还有由配置字节控制的记录位选择分支，本报告只把已逐指令核对的无分支回退写成确定语义。

**`SetBatchMode` `0x19ac8700`**：写 `this+568=mode`。mode 为 2 时从 Precompile 影子指针槽 `0x20156c70/0x20156cb8` 读取大小与时间，mode 为 1 时从 Batch 槽 `0x20156c58/0x20156ca0` 读取，其余从 Background 槽 `0x20156c40/0x20156c88` 读取。大小写入 `this+292`，浮点时间写入 `this+296`，并打印 `ShaderPipelineCache: SetBatchMode. %d BatchSize:%d BatchTime:%.2f`。`0x11646d00–0x11647180` 是另一处同源批参数读取区，与本函数共同证明三组影子槽的消费者归属。

**装载触发 `0x1176f4ec`**：入口先拷贝宽字符文件名到 `this+256`、写入 `w2` 到 `this+272`，经 `0x1176fdd0` 门控后调用 `0x11647868(file, w2, this+276)` 解析缓存。失败则置 `this+301=0` 返回 0。成功路径在 `0x1176f5b0` 调 `0x1176ed4c(this,1)`，紧接着在 `0x1176f5b4` 调 `0x1176ff90` 读取掩码文件，随后还有 `w2==24` 的特判与 `0x1176fe60`、`0x1176ebf0` 等预处理。`0x1176f4ec` 的直接上位是 `0x1176f1bc`，它用 `GConfig` 读取 `ShaderPipelineCache.CacheFile` 段的 `LastOpened` 键，两处 ini 回退后使用内置默认串。`0x1176f1bc` 的唯一直接调用者是 `FShaderCodeLibrary::OpenLibrary` 的 `0x115646f8`。`0x1176f4ec` 还由 `0x11305b5c` 调用两处。这证明 DFM 在缓存文件成功打开时会读回掩码旁文件，但本次 42 局实际读到了多少条、是否进入历史命中分支，需要运行日志或采样。

**保存触发与解绑**：

- `0x117729a4` 是主 Vulkan 驱动缓存保存函数，对应 GR `SavePSOCache`。它两次经 RHI 虚方法获取 pipeline cache 大小与数据，写盘并更新 `this+1392` 最后大小。在 `0x11772b58`，若 `w22 & 1` 为真且全局单例 `[0x20156ee8]` 非空，则取 `[0x201367a0]` 作为参数调 `0x11770810`。
- `0x117728a8(this, x1, w2, w3)` 是包装。若 `this+249 != 0` 且 `(w2 & 1) == 0`，打印 `skipped saving because we only save if the PSOFC based one failed to load.` 并返回，否则按全局模式清理若干数组后调 `0x117729a4(this, x1, 0, w3 & 1)`。
- `0x11772494` `FVulkanPipelineStateCacheManager::OnShaderPipelineCachePrecompilationComplete` 清 `this+248`。当 `this+250 != 0` 且外部布尔为真时跳过保存，否则调 `0x117728a8(this, this+272, 1, 1)`，带掩码标志。之后处理 `this+288`，并通过 `IConsoleManager` 查 `r.Vulkan.EnableUsageMaskCache`。其值非零且 `this+296` 非空时调 `0x15f914c4(0x20157000, this+296)`。该函数实为 16 字节元素 `TArray` 的委托解绑，逐元素用虚槽 `+48` 比较句柄，命中后用虚槽 `+56` 销毁、释放对象、清槽、调 `0x11389874` 压缩数组并返回 1，未命中返回 0。它不负责 PSO 编译或预热。
- `0x117725a4` 按缓存大小或变化条件保存，日志为 `SaveWhenSizeChanges OldSize:%llu bytes NewSize:%llu bytes`，调 `0x117728a8(this, ..., w3=0)`，不带掩码标志。
- `0x11772718` 以 `SavedDir` 拼 `VulkanPSO.cache`，调 `0x117728a8(this, ..., w2=0, w3=1)`，带掩码标志。
- 退出链 `0x19575218` 用 `0x13acbb0c` 检查命令行参数 `savevulkanpsocacheonexit`，为真则在 `0x1957524c` 调 `0x11772718`，与 GR `VulkanRHI.cpp` 第 615 行同名参数对应。

**证据边界**：静态链已经闭合到 setter、谓词、消费者、历史集合命中分支、入队调用和三组批参数影子槽。实物 42 局显示掩码文件在 33 个窗口追加、另有 123 次只改 mtime，这与“带标志保存时重写整个去重集合”的实现相容。现有材料仍无运行日志或调用计数，不能把某次文件变化指定为预编译完成保存或退出保存，也不能证明本次某个候选实际通过了哪个谓词。

### 4.2 二进制缓存装载、合并与失效

**初始化装载 `0x122be528`**：读两个 CVar。若 `r.Vulkan.PipelineCacheLoad == 0`，打印 `Not loading pipeline cache per r.Vulkan.PipelineCacheLoad=0` 并走空缓存创建。若 `r.Vulkan.PipelineCacheFromShaderPipelineCache` 非零，打印 `FVulkanPipelineStateCacheManager will check for loading, etc when ShaderPipelineCache opens its file`，延后到 ShaderPipelineCache 打开时再装载。为零则在 `0x122be730` 直接调 `0x1177a53c`。同一函数还构造 `VulkanProgramBinaryCache` 路径，处理 `-ClearVulkanBinaryProgramCache`、`AndroidRHIPlatformInfo` 与 `VulkanBinaryProgramCacheCorrupted`，并在缓存不匹配或损坏时删除 binary program cache 目录，最后 `vkCreatePipelineCache`。

**打开回调 `0x11f16b28`（`OnShaderPipelineCacheOpened`）**：

- 以 `.%x.%x` 生成驱动版本后缀，分别拼 `VulkanPSO_<GUID>...` 正式名与 `TempScanVulkanPSO_<GUID>...` 临时名。`this+272` 保存正式名，栈上保存临时名。
- 它先经平台文件虚槽 `+128` 检查正式文件是否存在。缺失时打印 `%s does not exist.`，随后打印 `No matching vulkan PSO cache found or it failed to load, deleting binary program cache folder: %s`，并调 `0x11f17a60` 清理目录。
- 正式文件存在时，经虚槽 `+144` 删除可能残留的临时名文件。随后调用虚槽 `+160`：`0x11f16e48–54` 把临时名地址放入 `x1`，`0x11f16e5c–68` 把正式名地址放入 `x2`，调用点 `0x11f16e70`。该接口沿用 `IPlatformFile::MoveFile(To, From)` 的参数顺序，因此这一步把正式文件改名为临时名，使后面交给扫描器的临时路径实际存在。
- `0x11f16e74–ecc` 构造只含临时路径的单元素数组，并在 `0x11f16ecc` 交给 `0x1177a53c` 校验、合并与扫描。
- 扫描成功后置 `this+250=1`。`0x11f16eec–6f0c` 再调虚槽 `+160`，这次 `x1` 为正式名、`x2` 为临时名，恢复正式文件。扫描失败时进入 `No matching...` 报错并清理目录。
- 因此一个成功完成的正常缓存目录最终只留下正式 `VulkanPSO_` 文件，不留下 `TempScanVulkanPSO_` 前缀。42 局终态没有该前缀，与实现的临时改名再恢复相符。旧的“写出者仍是未解问题”撤销，静态流程已闭合，是否实际发生某次临时扫描仍需运行日志。

**合并装载 `0x1177a53c`**：参数为管理器与一组宽字符串，返回布尔。对每个候选：

- 构造对应名字并追加 `.lru`，同时把 `TempScanVulkanPSO_` 前缀替换为 `VulkanPSO_`。检查文件存在性，缺失打印 `Binary pipeline cache '%s' not found.`。
- 存在则解析校验，失败打印 `Mismatched binary pipeline cache %s`。
- 对有效二进制缓存走 RHI 虚方法创建临时 `VkPipelineCache` 与 `TempPipelineCache`，再走 `vkMergePipelineCaches(Device->GetInstanceHandle(), PipelineCache, 1, &TempPipelineCache)`，断言字符串位于 `VulkanPipeline.cpp` 第 596、587 行附近。合并后更新 `this+1392` 并打印 `Loaded binary pipeline cache %s in %.3f seconds`。
- 读取 `.lru` 文件，把条目插入 `this+1296` 的映射并打印 `Loaded %d LRU size entries for '%s'`。失败打印 `Unable to load lru pipeline cache '%s'`。

**`FPipelineCacheFile` 头校验 `0x11f15b80`**：

- 调用链为 `0x11647868` 在 `0x116478d0` 调 `0x11647cc8`，后者在 `0x116486c8` 与 `0x11648bec` 两处直接调 `0x11f15b80`。另有 `0x19a53dec` 附近的同形校验块，本报告不把它并入已闭合调用链。
- 函数通过虚接口读入 20 字节头到栈 `sp+24`。`0x11f15c1c–c34` 用 4 条 `mov/movk` 合成 `0x5049504543414348` 并与头前 8 字节比较，小端文件字节为 `48 43 41 43 45 50 49 50`，ASCII 显示 `HCACEPIP`。
- `0x11f15c3c–c44` 把头偏移 8 的 `Header Version` 与 20 比较。`0x11f15c48–c58` 把头偏移 12 的 `Game Version` 与全局 `0x201361c4` 比较。旧摘要曾误记该全局为 `0x201362c4`，以 `adrp 0x20136000` 加 `#452` 的复算为准。
- `0x11f15c5c–c68` 把头偏移 16 的 `Platform` 单字节与调用方 `[x24+16]` 低字节比较。`0x11f15c98` 从头偏移 20 复制 16 字节 GUID。`0x11f15c7c` 取头偏移 40 的 64 位 `TOC Offset`，`0x11f15c88` 调虚方法取文件大小，`0x11f15c8c–c90` 要求 `TOC Offset < FileSize`，相等或更大即拒绝。成功后 `0x11f15ca0–ca4` 把头偏移 40 的值与偏移 20 的 GUID 分别保存到输出结构。
- 宽字符串还包含 `FPipelineCacheFile Header Engine Data Version: %d`、`Game Version: %d`、`TOC Offset: %llu`、`FPipelineCacheFile File Size: %lldBytes`、`FPipelineCacheFile: %s is corrupt reading TOC`、`Opened FPipelineCacheFile: %s (GUID: %s) with %d entries.`、`Could not open FPipelineCacheFile: %s`、`Deleting FPipelineCacheFile: %s`。这些与上述寄存器门控一致。

**外层驱动容器与引擎文件分层**：

- 对终态 `399_42_post\VulkanPSO_46D343D44CF03760D430FD8573BA2D5C.5143.6060001` 实测读取，前 32 字节固定为 `20000000010000004351000001000606abf81c0a435100000000010006060000`，前 64 字节见 `native\cache-header-audit.json`。首 8 字节小端 u64 为 `0x100000020`，不等于 `FPipelineCacheFile` v20 的魔数。
- 既有本地解析器 `F:\dfm-workspace\tools\vkpso_compare.py` 也把该 32 字节定义为驱动容器 `HEADER`。其后每条记录是 16 字节索引信息加 zlib 数据，展开后的内部记录头校验 `version==0x8000000c`、`start==80` 和记录类型目录，解压后才是 BC 或 SPIR-V 正文与引用。此层是实测主缓存的结构。
- `0x11f15b80` 证明 DFM 对 `FPipelineCacheFile` 的 v20、魔数、版本和 TOC 门控。旧报告对包内明文 `stable.upipelinecache` 的解析给出了版本 20 与 `TOCSTART`。两份证据处于不同解析层，本文不把外层驱动文件头写成 v20 头，也不把 `stable.upipelinecache` 当成上表实测驱动容器的完整字节布局。

**旁文件与失效**：

- 文件名含 GUID 与驱动版本后缀，`OnShaderPipelineCacheOpened` 在成功合并后才置“已从 PSOFC 装载”标志，失败时清 binary program-cache 目录。旧版本、GUID 不匹配、平台或游戏版本变化、TOC 越界都由头门控或文件名与后缀路径排除。
- 旁文件 `CompiledPSO_` 及字符串 `Saved compiled PSO hashes to file : %s`、`Load compiled PSO hashes (Number = %d) from file : %s`、`The compiled PSO hashes file %s (version %d) is incompatible with the current version %d.`、`The size %ll of compiled PSO hashes file %s is incorrect.`、`... is too small, cannot read %d entries ...`。它属于已编译 PSO 哈希记录或复用检查的独立旁文件，读取时有版本与长度校验。本地样本仍无该实物，实际文件格式与哈希生成或命中规则未验证。

**证据边界**：`0x1177a53c` 体量约 2.6 万字节且含大量内联 FString 操作，本轮完成了字符串、调用目标与主要分支判读，未逐指令还原所有模板错误分支。`0x11f15b80` 的头部字段与判定关系已用 `cache_header_audit.py` 断言，但本地没有同版运行日志证明一次具体加载通过了哪些文件。

### 4.3 队列、预算与 DFM 定制开关

**注册表重建 `cvar_registry.py`**：解析 `19ad1400.annotated.txt` 与 `19ad1e80.annotated.txt` 的 1,152 条指令，得到 37 个命名注册，其中 32 个 CVar、5 个控制台命令。32 个 CVar 有 28 个属于 PSO 范围，另 4 个是同初始化器范围外的 `r.ForceDebugViewModes`、`r.IgnoreUnusedShaderPermutations`、`r.uniform.initcheck`、`r.DumpFailedShaderUniformInfo`。完整机器可读结果在 `native\cvar-registry.json` 与 `native\cvar-registry.tsv`。

注册形态分三类。自动整型与自动浮点 CVar 的注册调用携带默认值和包装构造，包装对象位于 `wrapper base`，`base+8` 仅保存注册对象指针，`base+16` 仅保存一个指针槽，解引用后才得到当前线程影子数组。把 `0x20156c40` 一类地址写成“值就在此”是旧稿错误。引用式 CVar 直接把变量地址放在 `x2`，分注册表 vtable 槽 48 与 56 两种。槽 168 或 176 的 5 项是控制台命令。

**自动影子 CVar 的注册默认值**：

| CVar | 注册默认 | wrapper base | 影子指针槽 |
| --- | ---: | --- | --- |
| `r.ShaderPipelineCache.StartupMode` | 1 | `0x20156c18` | `0x20156c28` |
| `r.ShaderPipelineCache.BackgroundBatchSize` | 1 | `0x20156c30` | `0x20156c40` |
| `r.ShaderPipelineCache.BatchSize` | 50 | `0x20156c48` | `0x20156c58` |
| `r.ShaderPipelineCache.PrecompileBatchSize` | 50 | `0x20156c60` | `0x20156c70` |
| `r.ShaderPipelineCache.BackgroundBatchTime` | 0.0 | `0x20156c78` | `0x20156c88` |
| `r.ShaderPipelineCache.BatchTime` | 16.0 | `0x20156c90` | `0x20156ca0` |
| `r.ShaderPipelineCache.PrecompileBatchTime` | 0.0 | `0x20156ca8` | `0x20156cb8` |
| `r.ShaderPipelineCache.SaveAfterPSOsLogged` | 0 | `0x20156cc0` | `0x20156cd0` |
| `r.ShaderPipelineCache.AutoSaveTime` | 30 | `0x20156cd8` | `0x20156ce8` |
| `r.ShaderPipelineCache.PreCompileMask` | -1 | `0x20156cf0` | `0x20156d00` |
| `r.ShaderPipelineCache.AutoSaveTimeBoundPSO` | 10 | `0x20156d08` | `0x20156d18` |
| `r.ShaderPipelineCache.SaveBoundPSOLog` | 0 | `0x20156d20` | `0x20156d30` |
| `r.ShaderPipelineCache.GameFileMaskEnabled` | 0 | `0x20156d38` | `0x20156d48` |
| `r.ShaderPipelineCache.MinBindCount` | 0 | `0x20156d50` | `0x20156d60` |
| `pso.AllowPSOPrecompileSkipComputeShader` | 0 | `0x20156e18` | `0x20156e28` |
| `pso.AllowPSOPrecompileSkip` | 1 | `0x20156e30` | `0x20156e40` |
| `pso.ForceAllowOpenGLPSOPrecompile` | 1 | `0x20156e48` | `0x20156e58` |
| `pso.PrecompileLowCPUMode` | 0 | `0x20156e60` | `0x20156e70` |

**直接变量 CVar**：

| CVar | 变量地址 | 注册 vtable 槽 | 注册记录 |
| --- | --- | ---: | --- |
| `r.Vulkan.EnableUsageMaskCache` | `0x1f5ab57c` | 48 | `0x20156d68` |
| `r.ShaderPipelineCache.OutputPreCompileInfo` | `0x20156d88` | 48 | `0x20156d78` |
| `r.ShaderPipelineCache.LoadBinaryPipelineCacheAfterShaderPipelineCacheOpened` | `0x1f5ab580` | 48 | `0x20156d90` |
| `r.ShaderPipelineCache.AllowAuxRHIPreCompilePSO` | `0x20156db0` | 48 | `0x20156da0` |
| `r.ShaderPipelineCache.AuxRHIInFlightLimit` | `0x1f5ab584` | 48 | `0x20156db8` |
| `r.ShaderPipelineCache.SaveBackgroundPrecompilePSOHash` | `0x20156dd8` | 48 | `0x20156dc8` |
| `r.ShaderPipelineCache.BackgroundBatchTimeBudgetMs` | `0x20156df0` | 56 | `0x20156de0` |
| `pso.AllowPSOCacheMoreThanMemory` | `0x1f5ab588` | 48 | `0x20156e08` |
| `pso.MaxPrecompilePSOPerLaunch` | `0x20156e78` | 48 | `0x20156e80` |
| `pso.EnablePrecompiledPSOCacheFile` | `0x20156e90` | 48 | `0x20156e98` |

这 10 个引用式注册调用没有在本次注册指令中编码初始变量值，表内只报地址与注册记录。5 个控制台命令是 `r.ShaderPipelineCache.SaveCurrentUsageMask`、`Open`、`Save`、`Close`、`SetBatchMode`，注册记录分别位于 `0x20156df8`、`0x20156ea8`、`0x20156eb8`、`0x20156ec8`、`0x20156ed8`。它们不是 CVar。

**批模式消费者**：`0x19ac8700` 的 `SetBatchMode` 与 `0x11646d00–0x11647180` 都读取上表影子槽。`0x11646f48–0x116470e0` 把选中的大小整数写入 `this+292`、时间浮点写入 `this+296`。按当前线程 `cset w8, ne` 后索引影子数组属于 any-thread CVar 缓存模式，静态反汇编证明读取哪一槽，不能给出运行时数值。注册默认值还会受 ini、设备档、Lua 或控制台覆盖，报告不把它当实机值。

**ELF 中可读的 DFM 定制 CVar/日志（存在性证据）**：`native\wide-strings-pso.txt` 收录了 505 条宽字符串，关键分组如下。

- 通用批处理与保存：`r.ShaderPipelineCache.BatchSize/BackgroundBatchSize/PrecompileBatchSize`、`BatchTime/BackgroundBatchTime/PrecompileBatchTime`、`BackgroundBatchTimeBudgetMs`、`AutoSaveTime`、`AutoSaveTimeBoundPSO`、`SaveAfterPSOsLogged`、`SaveBoundPSOLog`、`SaveBackgroundPrecompilePSOHash`、`AsyncSavePSOCache`、`SaveCurrentUsageMask`、`MinBindCount`、`MaxPrecompileTime`、`PreCompileMask`、`StartupMode`、`PrecompileBatchTime`、`AlwaysGenerateOSCache`、`CacheStablePipelineFile`、`CompileUniqueShadersOnly`、`LoadBinaryPipelineCacheAfterShaderPipelineCacheOpened`、`AllowAuxRHIPreCompilePSO`、`AuxRHIInFlightLimit`、`GameFileMaskEnabled`、`ReadMaskOpt`、`MapMask`、`ExcludeMapMask`、`QualityMaskOverrideAll`、`GameFileMaskPreCompileEnabled`、`PreOptimizeEnabled`、`DoNotPrecompileGraphicPSO/ComputePSO/RayTracingPSO`、`OnlyOpenUserCache`。
- Vulkan 专用：`r.Vulkan.EnableUsageMaskCache`、`r.Vulkan.PipelineCacheLoad`、`r.Vulkan.PipelineCacheFromShaderPipelineCache`、`r.Vulkan.PipelineCacheCompression`、`r.Vulkan.RebuildPipelineCache`、`r.Vulkan.SavePipelineCache`、`r.Vulkan.SavePipelineCacheWhenSizeChanges`、`r.Vulkan.PrintPSOCreateStack`、`r.Vulkan.ForcePSOSingleThreaded`、`r.Vulkan.GraphicsPSOCreateUsedWithLatest`。
- DFM 自研 `DFMPSO.*`：`EnableStartupPrecompileAll`、`SetMaskStage`、`StartSampleIndex`、`CheckProgressRate`、`OpenGLForcePreCompileQualityMask`、`EnablePrecompileAllQuality`、`EnableBranchLogPSO`、`EnableMatQuality`、`EnableAutomation`、`EnableOpenWorld`、`AutoSaveTime`、`AutoSave`、`Upload`、`StopPrecompilePSO`、`IgnoreBranchID`、`MapName`、`PrecompileQuality`、`EnablePositiveSavePipelineBinaryCache`、`DFMPSOExternalPrecompile`、`DFMPSO.StartSampleIndex`、`DFMPSO.SetMaskStage` 等。
- DFM `pso.*` 项目开关：`pso.BackgroundWarm.Enable/BatchSize/CurrentQualityOnly`、`pso.WarmPSOInSafeHouse`、`pso.WarmPSOWhenLoadMap`、`pso.EnablePrecompileOnLoading/OnPreLoadMap/OnUseStreamingSetting`、`pso.EnablePrecompileAllOtherQuality`、`pso.LevelWarmNonAuxFirst`、`pso.MaxPrecompilePSOPerLaunch`、`pso.DisableSaveIfUnPrecompileFinished`、`pso.SkipLoadMapPrecompileIfAllDone`、`pso.AllowPSOPrecompileSkipComputeShader`、`pso.AllowPSOPrecompileSkip`、`pso.FilterAuxRHIDispatchedOnPrecompile`、`pso.UseNewMobileLoadingPrecompilePSO`、`pso.DisableIOS4GDevicePrecompileOnLoading`、`pso.ForceSavePSOLibrayAfterPrecompile`、`pso.ClearAfterPrecompile`、`pso.EnableCleanUp`、`pso.ConditionalPSOCleanUp`、`pso.ForceClearAllPSOWhenPSOCleanUp`、`pso.AllowPSOCacheMoreThanMemory`。
- 阶段与等待日志：`[PSOWait] OnPSOCompilationComplete on stage ENTER_MAP, CurMaskStage=%d, DFMUsageMask=%llu(%llx) -> bCurrentPrecompileBatchComplete=true`、`PSO CompilationComplete on stage: START_UP, %d, %llu(%llx)`、`SetUsageMaskStage UsageMask: [%llu(%llx) => %llu(%llx)], Stage: %d, Quality: %d, PerfQualityMask: [%llu(%llx)], AreaID: %d, AreaName: %s, ForPrecompile: %d, ...`、`StartPrecompileInMaskStage: Stage: %d, AreaName: %s`、`StartPrecompileInMaskStage: Target mask already precompiled in binary. Pipeline`、`StartPrecompileInMaskStage SetUsageMaskStage for %s Failed!`、`PrecompileAll: [%llu(%llx)], Quality: %d`、`PrecompileAll Append AreaMask : AreaName %s , AreaID %d , [%llu(%llx)]`、`PrecompileAll PerfGearQualityLevel: %d`、`StartPrecompileAllOtherQuality: [%llu(%llx)], Quality: %d Pipeline`、`StartPrecompileAllOtherQuality Skip UnSupportMaterialQualityLevel ...`、`PrecompileAllOtherQualityFinished Pipeline`、`PrecompileAll Nothihg To Do`、`OnPreLoadMap %s , GEnablePrecompileOnPreLoadMap is false, return !`、`OnUseStreamingSetting %s , GEnablePrecompileOnUseStreamingSetting is faild, return!`、`StopPrecompile , SetGameUsageMaskWithComparison 0`、`PrecompileAll early out Changed: %d, Initial Percent: %.3f`。
- 移动加载/局内预编译与 DFM 采集：`OnBeginLoadingPrecompilePSOMobile`、`OnBeginSOLLoadingPrecompilePSO`、`OnBeginMPLoadingPrecompilePSO`、`OnEndLoadingPrecompilePSOMobile`、`OnEndSOLLoadingPrecompilePSO`、`OnEndMPLoadingPrecompilePSO`、`UDFMPSOCacheSystem`、`ADFPSOCollecterActor::BeginPSOCollect`、`UGPFlow_PreCompilePSO`、`UDFMFlowPrecompilePSO`、`DFMPSO.EnableAutomation` 等。
- 命中/未命中、编译与 usage 更新日志：`CacheGraphicsPSO UpdateUsage RunTimeHash:%u RegisterPSOHash:%u UsageMask:%llu LastUsageMask:%llu GameUsageMask:%llu NewPSOUsageNum:%d Description:%s`、`CacheGraphicsPSO UpdateUsage RegisterPSOHash:%u ... Description:V_%s_P_%s`、`New Graphics PSO (%u), RuntimeHash %llu, UsageMask: %llu Description: %s`、`FVulkanPipelineStateCacheManager::RHICreateGraphicsPipelineState Found PSOKey:%u PSO:%p ShaderKey:%s`、`... del PSOKey:%u NewPSO:%p MapPSO:%p ShaderKey:%s`、`... faild del PSOKey ...`、`GetAndOrCreateGraphicsPipelineState FlushAuxiliaryRHIThread bDisallowAuxRHI:%d DoAsyncCompile:%d IsRunningAuxiliaryRHIThread:%d AuxiliaryPSOCompileAllowed:%d`、`Failed to create GraphicsPipeline. bFromPSOFileCache = %s VS Hash = %s PS Hash = %s`、`Graphics PSO (%u) compile failure registering to File Cache`、`PSO not found in cache, compiling...`、`New ShaderPipelineCache GameUsageMask [%llu(%llx)=>%llu(%llx)], Enqueued %lld of %d tasks for precompile.`、`... Target mask already precompiled.`、`... Target mask already precompiled in binary.`、`FShaderPipelineCache completed %u tasks in %.2fs (%.2fs wall time since intial open).`、`FShaderPipelineCache ForceBroadcastPrecompilationCompleteImp %u tasks in %.2fs`、`ShaderPipelineCache: GameUsageMask [%llu] precompile complete.`、`cobyli: FShaderPipelineCache::Precompile %u Current PSO %d.`、`cobyli: Precompilation halted: Reached maximum allowed PSOs per launch (%d). Current count: %d. Aborting further compilation.`、`FShaderPipelineCache: Attempting to pre-compile more jobs (%d) than the batch size (%d)`、`FShaderPipelineCache: Cannot reduce BatchSize below 1 to meet target of %f ms, elapsed time was %f ms)`、`ShaderPipelineCache: SetBatchMode. %d BatchSize:%d BatchTime:%.2f`、`ShaderPipelineCache: Precompile Paused/Resumed Batching. %d`。
- 文件缓存块日志：`FPipelineFileCache Begin saved NewEntries:%d, NewPSOUsage:%d Stats:%d bPerformWrite:%d TOCNum:%d`、`Encountered a new graphics PSO: %u`、`Encountered a new compute PSO: %u`、`Encountered a PSO entry %u that references unknown file ID: %s`、`... removed from the game-content file: %s`、`Invalid PSO entry in pipeline cache: %u!`。

**如何读这些字符串**：它们证明 1.201.37119.49 二进制包含对应模块、CVar 名与日志格式，可作为 GR 观测点与 DFM 行为假设的来源。它们不证明本次 42 局运行时 CVar 取值、日志被打印、或某条预热路径被启用。项目 pak 中已核的静态配置仅包括 `DefaultEngine.ini` 528–529 行启用 `r.ShaderPipelineCache.Enabled` 与 `r.ShaderPipelineCache.GameFileMaskEnabled`，`AndroidEngine.ini` 24 行再次启用前者。

### 4.4 按需编译与异步路径

- `r.AsyncPipelineCompile` 存储 `0x20136318` 在 `0x104e62d8`、`0x13279044`、`0x19a559a0` 被引用；`GetAndOrCreateGraphicsPipelineState FlushAuxiliaryRHIThread ...` 日志与 `r.Vulkan.ForcePSOSingleThreaded`、`AllowAuxRHIPreCompilePSO`、`AuxRHIInFlightLimit`、`pso.LevelWarmNonAuxFirst` 一起表明存在同步创建、异步创建与 AuxRHI 辅助编译三套路径及其门控。
- `Failed to create GraphicsPipeline. bFromPSOFileCache = %s ...`、`Graphics PSO (%u) compile failure registering to File Cache`、`PSO not found in cache, compiling...` 表明创建阶段会区分“来自文件缓存”与“未命中编译”，失败结果不会写入文件缓存。
- `CacheGraphicsPSO UpdateUsage` 两条日志同时携带 `UsageMask`、`LastUsageMask`、`GameUsageMask` 与 `NewPSOUsageNum`，可作为运行时观测点。独立的 `0x1176eac4 → 0x1f5aa528/0x201367a0 → 0x10a51d40` 链已证明全局掩码与谓词参与候选判定，但本条日志格式所在函数与 `0x10a51d40` 的调用栈映射及实际打印次数仍需同版日志确认。
- 掩码写盘只由 `0x117729a4` 的带标志分支进入，`0x11772494` 预编译完成与 `0x11772718` 退出保存带标志，`0x117725a4` 的仅大小变化保存不带标志。主缓存自身有三类保存入口。DFM 是否在每局回到大厅时触发其中任一保存，现有缓存只能给出文件变化窗口，不能给出触发器。GR 对应版本的保存入口与批处理见第 6 节。

---

## 5. 复用、回归与迁移的合并结论

### 5.1 已由实物与复算证明

1. 主缓存跨局累积且从不删除：所有 59 次状态变化只增不删；终态全部 4,720 个正文都被引用。
2. 记录索引 `r` 不稳定，正文身份稳定：按原始 SHA 追踪，标签换主 0，正文换摘要 0，`r` 换号占相邻共有观察的 51.126%，且保留正文的新 `r` 严格按旧顺序递增。
3. 包装身份稳定且可与正文分离：终态包装从未重绑目标；同一搭配可对应 1/2/3/5 份包装；379 个新增图形包装复用已见正文签名。
4. 组合到达有延迟：100 个搭配在两端正文均首见后才被首次引用，最大延迟 48 个唯一状态。
5. 同场景复跑仍新增：12 局同场景复跑仍新增 1,051 正文与 939 搭配；3 局仅换玩法仍新增 46 正文与 44 搭配。新增量与玩法、画质、区域或状态变化相关，不能归因于“首次进入”。
6. 掩码文件严格追加且与主缓存独立写入：34 个版本、33 次追加、0 删改；402 个边界中 36 次主变而掩码只动 mtime、11 次仅掩码增、87 次主不变而掩码只动 mtime、123 次仅掩码 mtime 变化。
7. `post` 与 `late` 双拉取一致：42 局全部 SHA 与结构一致，末局暂停约 26 秒仍一致，排除了“post 时尚未写完、late 才补全”的持续现象。

### 5.2 只能推断或仍缺证据

- 实际每局编译了多少 PSO、每次编译耗时、是否引发卡顿：缓存只记录结果，不含时间戳、线程、耗时或调用次数。
- 实际命中率：某帧绑定某 PSO 是否命中文件缓存、是否走驱动缓存、是否现场 `vkCreateGraphicsPipelines` 编译，缓存实物不能回答。
- 掩码语义的静态消费者已经闭合到 `GameUsageMask` setter、默认或 DFM 专用比较器、候选判定 `0x10a51d40`、历史集合命中分支与 `0x1176ebf0` 入队调用。缺少的是本次 42 局的运行时证据，包括实际目标掩码、采用的比较器、`EnableUsageMaskCache` 与 `GameFileMaskEnabled` 的最终值、命中“已预编译”还是新入队的次数，以及这些选择是否减少驱动编译或卡顿。
- 每个新增正文对应的触发事件：无法从缓存区分启动预热、加载期预编译、局内按需编译、后台预热或外部写入。

---

## 6. GR 5.5.4 只读对照

引擎 `D:\GR_DevTest\UE5EA\Engine\Build\Build.version`：`5.5.4`，Changelist `1374017`，分支 `++GR+DevTest`。

| 维度 | DFM 1.201.37119.49（实物 + ELF） | GR 5.5.4 当前源码（只读） |
| --- | --- | --- |
| `FPipelineCacheFile` 版本与 TOC | 包内明文 `stable.upipelinecache` 旧报告为版本 20、`TOCSTART`。ELF `0x11f15b80` 运行时校验魔数 `0x5049504543414348`、版本 20、Game Version、Platform 与 TOC Offset | 版本 29（`EPipelineCacheFileFormatVersions::AddingConservativeRasterization`，`RHI\Private\PipelineFileCache.cpp` L67–96），TOC 标记 `TOCSTAR2`（`FPipelineCacheTOCFileFormatMagic = 0x544F435354415232`） |
| `FPipelineCacheFile` 头门控 | `0x11647868→0x11647cc8→0x11f15b80` 的头字段断言见 4.2 | `FPipelineFileCacheManager` 校验 `Header.Magic && Version == Current && GameVersion && Platform`（`PipelineFileCache.cpp` L2060、L2163） |
| 实测外层 Vulkan 主文件 | `VulkanPSO_<GUID>.<drv>.<drv>` 从固定 32 字节驱动容器头开始，随后 16 字节记录头与 zlib，展开记录校验 `0x8000000c`。另有 `VulkanPSO.cache` 默认名 | 本报告未把 GR 驱动容器头与 DFM 外层文件做字节互换。源码只用于核对上述 FPipelineCacheFile 门控与稳定缓存工具 |
| 掩码旁文件 | `CachedUsageMasks_<GUID>.txt`、`CompiledPSO_` | `rg` 在 GR `RenderCore`、`VulkanRHI` 源码中无 `CachedUsageMasks` / `SaveCurrentUsageMask` 命中，属于 DFM 下游改动 |
| 退出保存参数 | `savevulkanpsocacheonexit`（`0x19575218`） | `VulkanRHI.cpp` 第 615 行同名命令行参数 |
| 预编译完成保存 | `OnShaderPipelineCachePrecompilationComplete` → `0x117728a8(...,1,1)` → `SaveCachedUsageMasks` | `VulkanPipeline.cpp` L718 起同名回调；`SavePSOCache` L754 起 |
| 批参数 | 同源 CVar 三对加 `DFMPSO.*`、`pso.*` 定制层。注册默认值为 BatchSize 1/50/50、时间浮点 0/16/0，mode 2/1/其他由 `0x19ac8700` 映射到 Precompile/Batch/Background 影子槽 | `ShaderPipelineCache.cpp` L124–166 定义 `BackgroundBatchSize/BatchSize/PrecompileBatchSize` 与 `BackgroundBatchTime/BatchTime/PrecompileBatchTime`，`SetBatchMode`、`Tick` 与预算扣减在同一文件；`ShaderPipelineCache.h` L93–105 给出 `BatchMode { Background, Fast, Precompile }` |
| 打开/预编译任务 | `ShaderPipelineCache.CacheFile/LastOpened` 配置 → `0x1176f1bc` → `0x1176f4ec` → `LoadCachedUsageMasks` | `ShaderPipelineCache.cpp` L1030–1120 `OpenPipelineFileCache / OpenPipelineFileCacheInternal`，L2695–2710 `FShaderPipelineCacheTask::Open`，L2747 `GetOrderedPSOHashes(..., MinBindCount, ...)` |
| 稳定缓存工具 | 未见对应物 | `RenderCore\Private\PipelineCacheUtilities.cpp`：`STBLSHDR` / `STBLCACH` 稳定缓存头、版本 5、Oodle 压缩，校验 magic/version/结构大小 |

GR 的工程静态配置（只读，未运行）：

- `S1Game\Config\Android\AndroidEngine.ini` L46–63：`r.ShaderPipelineCache.Enabled=1`、`LogPSO=1`、`StartupMode=0`、`SaveBoundPSOLog=1`。
- `S1Game\Config\DefaultDeviceProfiles.ini` L936–937：`r.ShaderPipelineCache.StartupMode=1`、`r.ShaderPipelineCache.ForcePause=1`；L1014–1020 与 L1039–1045：`GameFileMaskPreCompileEnabled=1`、`ReadMaskOpt=1`、`ExcludeMapMask=1`、`SkipAsyncMaskPSOCreationAfterPreload=1`；L1682：`r.Vulkan.PipelineCacheFromShaderPipelineCache=0`。
- `S1Game\Config\DefaultEngine.ini` L338 `r.ShaderPipelineCache.StartupMode=0`；`UE5EA\Engine\Config\BaseEngine.ini` L3853 `r.ShaderPipelineCache.LazyLoadShadersWhenPSOCacheIsPresent=True`。

GR 有与 DFM 同源的框架与部分同名 CVar/参数，但源码版本、格式版本与项目定制层不同。GR 源码只能用于理解机制与设计验证方案，不能直接充当 DFM 1.201.37119.49 的实现证据。

---

## 7. GR 可证伪验证方案

以下方案不依赖修改引擎默认行为，优先用现有日志、CVar 查询、文件快照与外部 GPU 调试工具。每条先给可观测判据，再给能推翻本文解释的反例条件。

### V1 文件身份、版本与失效

- **操作**：同设备冷启动前、每局回大厅后、退出后各抓一次 `VulkanPSO_<GUID>.*`、`VulkanPSO.cache`、`CachedUsageMasks_<GUID>.txt`、`CompiledPSO_*` 的完整 SHA-256、字节数、mtime、外层前 64 字节与可用日志中的驱动后缀。若同版样本中能合法取出 `FPipelineCacheFile`，另记其 20 字节头、版本、平台、GUID 与 TOC。外层容器头与 `FPipelineCacheFile` 头分别记录，禁止互相代填。
- **支持判据**：外层 `VulkanPSO_*` 头保持固定 32 字节前缀，改版证据来自压缩记录、后缀或日志。单独取得的 `FPipelineCacheFile` 才应匹配魔数字节 `48 43 41 43 45 50 49 50`、版本 20、Game Version、Platform 与 `TOC Offset < FileSize`。GR 若出现 `FPipelineCacheFile` 应显示版本 29 与 `TOCSTAR2`。`r.Vulkan.PipelineCacheLoad=0` 时应出现 `Not loading pipeline cache per r.Vulkan.PipelineCacheLoad=0` 且不再产生加载耗时日志。
- **可证伪**：若实测外层 `VulkanPSO_*` 从偏移 0 直接呈现 `HCACEPIP` v20 头，则本文的驱动容器分层错误。若同驱动、同 GUID 下旧版本 `FPipelineCacheFile` 仍被 `0x11f15b80` 接受且无重建，或 `PipelineCacheLoad=0` 后仍有加载日志与内容增长，则失效路径解释错误。

### V2 掩码写入触发与保存门类

- **操作**：在完整日志级别下记录 `[martywu] FShaderPipelineCache::SaveCachedUsageMasks`、`Num:%d`、`OnShaderPipelineCachePrecompilationComplete`、`FShaderPipelineCache completed %u tasks`、`Saved pipeline lru pipeline cache file` 以及 `savevulkanpsocacheonexit` 退出流程，同时逐秒或每帧快照两个文件的大小与 SHA。
- **支持判据**：掩码文件内容变化只出现在预编译完成回调后的带标志保存，或命令行要求退出保存。`SaveWhenSizeChanges` 一类仅大小变化保存只改主缓存，不同步改掩码。掩码变化时文件行数等于全局去重集合大小，且旧内容始终是新内容的前缀超集。
- **可证伪**：若仅大小变化保存窗口也改写 `CachedUsageMasks`，或掩码出现删除、重排、重复行，或掩码在没有任何保存入口日志的冷启动只读阶段变化，则 `0x117728a8/0x117729a4` 的门控解释不完整。

### V3 掩码读取与真实语义

- **操作**：核对 `LoadCachedUsageMasks` 日志与 `\t[martywu] LoadCachedUsageMasks: [%llu(%llx)` 每行值是否等于旁文件内容。回读 `r.Vulkan.EnableUsageMaskCache`、`GameFileMaskEnabled`、`PreCompileMask` 与 `MinBindCount` 的最终值。固定画质、地图和预热阶段，分别保留、清空、删除掩码文件，记录 `New ShaderPipelineCache GameUsageMask`、`Target mask already precompiled.`、`Target mask already precompiled in binary.`、`Enqueued %lld of %d tasks for precompile`、`SetUsageMaskStage UsageMask`、`CacheGraphicsPSO UpdateUsage ... GameUsageMask` 与新增 PSO 数。
- **支持判据**：静态链预测两层效果。`EnableUsageMaskCache` 非零且同一目标已在载入的历史集合时，入口应走已预编译分支，不再为该目标调用 setter 或入队。清空历史集合后同一目标应回到 setter 与新任务路径。`GameFileMaskEnabled` 开启时，候选还必须通过 `0x19ac9c80` 的三组交集门控，其日志与入队量应随候选掩码改变。
- **可证伪**：若 `EnableUsageMaskCache` 非零、历史确含该目标且运行日志显示进入 `Enqueued`，则历史去重分支解释错误。若 `EnableUsageMaskCache` 为零时清空文件造成差异，则存在未计入的历史依赖。若 `GameFileMaskEnabled` 开启且逐项构造仅改变三组交集位的候选，分支结果却与谓词不符，则消费者谓词语义错误。`EnableUsageMaskCache` 为零时历史文件无差异是预期，不构成反例。

### V4 队列预算与批参数实际取值

- **操作**：启动后查询 `r.ShaderPipelineCache.BackgroundBatchSize/BatchSize/PrecompileBatchSize/BackgroundBatchTime/BatchTime/PrecompileBatchTime/BackgroundBatchTimeBudgetMs/MinBindCount/GameFileMaskEnabled` 及 DFM 的 `DFMPSO.*`、`pso.BackgroundWarm.*`、`pso.MaxPrecompilePSOPerLaunch` 等生效值，记录 `SetBatchMode. %d BatchSize:%d BatchTime:%.2f` 与超预算/降批日志。
- **支持判据**：`SetBatchMode` 日志必须与同一时刻从对应影子槽读出的值一致。DFM mode 2 对应 Precompile，mode 1 对应 Batch，其他值对应 Background。每个 Tick 完成的 PSO 数不超过当前模式设定的 BatchSize。耗时超过 BatchTime 时出现预算停止或后续降批。`MinBindCount` 改变 `GetOrderedPSOHashes` 候选数或 `0x1176ebf0` 返回的任务数。
- **可证伪**：若日志显示实际 BatchSize/BatchTime 与 CVar 查询不一致，或单批数量长期超过设定上限且无降批/异常日志，则 CVar 到批参数的映射解释需修正。

### V5 真实编译与缓存命中、卡顿收益

- **操作**：用外部 GPU 调试工具（Vulkan 层或 RenderDoc 离线抓帧）记录 `vkCreateGraphicsPipelines`/`vkCreateComputePipelines` 调用次数与耗时、是否命中内部缓存，配合 `PSO not found in cache, compiling...`、`Failed to create GraphicsPipeline. bFromPSOFileCache = %s`、`CacheGraphicsPSO UpdateUsage ... NewPSOUsageNum:%d` 与帧时间。对照冷缓存首局、同场景复跑局、清掩码文件局。
- **支持判据**：只有真正调用驱动创建的管线才计入编译；新正文/包装首次入缓存应能与创建调用时间对应；复跑局即使仍新增搭配，也应看到绑定时长或创建次数的区别。
- **可证伪**：若某记录从未出现创建调用却进入缓存（可能来自外部工具写入或旁路），或出现创建调用而主缓存与 `CompiledPSO_` 均无变化，则“缓存存在即编译结果”的推断被推翻。缓存与 trace 的任一单边结果都不足以下结论。

### V6 GR 侧自身验证

- **操作**：用 GR 当前构建分别验证稳定缓存头（`STBLCACH`/`STBLSHDR`，版本 5、Oodle 压缩）与旧格式回退路径，核对 `Header.Magic/Version/GameVersion/Platform` 四条件；检查 `r.Vulkan.PipelineCacheFromShaderPipelineCache` 取 0 与 1 时加载时机差异。对照 DFM 时额外观察是否存在任何 `CachedUsageMasks_*` 旁文件。
- **支持判据**：GR 上不出现该旁文件且版本/标记拒绝行为符合源码四条件；DFM 样本上该旁文件必现且行格式为十进制掩码。
- **可证伪**：若 GR 运行中出现同名旁文件或接受 DFM v20 文件而不重建，则“GR 无此定制、格式不兼容”的判断错误。

---

## 8. 未决问题与明确的外部缺件

| 编号 | 未决问题 | 已查材料 | 最小外部缺件 |
| --- | --- | --- | --- |
| U1 | 42 局中每次主缓存/掩码写入对应的精确触发器 | 403 份实体文件、mtime/meta、原生保存入口 | 同版运行日志（`SaveCachedUsageMasks`、precompile complete、退出保存）与高频文件快照 |
| U2 | 本次 42 局实际采用哪些目标掩码、比较器和开关，多少目标命中历史集合、多少进入新入队 | ELF setter、三种比较器、消费者 `0x10a51d40`、历史集合 `0x20156f90`、DFM 入口 `0x1176e1f4` 与四调用点、实物追加形态 | 保留/清空/删除掩码文件对照实验，配合 `Target mask already precompiled.`、新目标入队与谓词分支日志 |
| U3 | 实际批参数取值、`SetBatchMode` 分流与预算是否生效 | ELF `0x19ac8700`、`0x11646d00–0x11647180`、注册默认值、pak 静态 ini | 设备上 CVar 回读与 `SetBatchMode`、预算停止、分 Tick 完成日志 |
| U4 | 每个新增正文/搭配的真实编译时刻、线程与耗时 | 缓存首见窗口、延迟搭配复算、ELF 编译日志格式 | 同版设备 trace：`vkCreate*Pipelines`、`CacheGraphicsPSO UpdateUsage`、帧时间 |
| U6 | 已闭合数据流对应的精确 C++ 源码标识符 | `0x1176eac4`、`0x10a51d40`、`0x11772494`、`0x117729a4` 与三个比较器的完整指令断言 | 带同版符号或调试信息的构建，或对应源码 |
| U7 | 15 份历史抓帧、旧 AiDoc 架构报告的实际版本与设备值 | 旧报告与记忆索引 | 有版本记录的抓帧与实机配置 |
| U8 | 定长段末 34 字节语义、`CompiledPSO_` 文件实际内容 | `PSO-States-20261226.md`、ELF 读写串 | 带版本注记的写端定义或含 `CompiledPSO_` 的实物样本 |

原 U5 已回答：`TempScanVulkanPSO_` 并非独立写盘产物。`0x11f16b28` 先删残留临时名，再把正式缓存改名为临时名交给 `0x1177a53c` 扫描，成功后把临时名改回正式名，失败时清理目录，见 `pso_control_audit.py` 的 `temp_scan` 组。该组现已断言 `x1=To`、`x2=From` 的两组传参，避免把改名方向写反。正常终态没有该前缀符合实现，不再列为静态未解问题。原 U6 中 `0x15f914c4` 的落地行为也已闭合为 16 字节元素委托数组解绑，见同脚本的 `delegate_unbind` 组。`GameUsageMask` 的静态读写、谓词、消费者与入队调用已分别由 `usage_mask_audit.py` 断言，缺的是本次 42 局实际采用哪条分支的运行证据。

终止条件：有本地证据支持的问题均已复算、逐指令定位或排除。U1–U4 的最小缺件是同版运行日志、trace、CVar 回读或受控对照，U6–U8 的最小缺件是带符号构建、带版本实测或缺失实物，均不在现有本地只读材料中。用户要求停止时同样终止。

---

## 9. 复现命令与脚本

工作目录 `D:\GR_DevTest\.planning\2026-12-30-dfm-15\PSO`：

```powershell
# 403 份样本全量重读与复算（输出 results/replay-*）
python -X utf8 replay_pso.py

# 正文身份、换号、复访、首次观察、掩码时序（输出 results/identity-*、mask-timing.tsv 等）
python -X utf8 identity_audit.py

# 对任意 ELF 虚拟地址做 ADRP+ADD/LDR 定位（示例）
python -X utf8 xref_scan.py 0x20156ee8 0x201367a0 0x20156d60 --out native/storage-xrefs.json

# 给已保存的 llvm-objdump 反汇编自动注释宽/窄字符串地址
python -X utf8 annotate_asm.py native/11772494.asm native/1177a53c.asm

# 重建 CVar/命令注册表（输出 native/cvar-registry.json、cvar-registry.tsv）
python -X utf8 cvar_registry.py

# 逐指令复核 GameUsageMask setter、谓词、消费者、DFM 四调用点与 SetBatchMode
python -X utf8 usage_mask_audit.py

# 核对 FPipelineCacheFile 20 字节头门控与终态外层驱动容器前 64 字节
python -X utf8 cache_header_audit.py

# 核对 TempScan 改名恢复与委托数组解绑
python -X utf8 pso_control_audit.py
```

反汇编命令模板（NDK 25.1.8937393）：

```powershell
$od='C:\Users\djangozhang\AppData\Local\Android\Sdk\ndk\25.1.8937393\toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-objdump.exe'
$elf='F:\dfm-re-kit.tar\dfm-re-kit\binaries\1.201.37119.49\libUE4.fix.so'
& $od -d --start-address=0x11772494 --stop-address=0x117725a4 $elf
```

关键运行结果：`replay_pso.py` 稳定重读 403 样本（60 个唯一主缓存、34 个唯一掩码、402 个带 meta 校验一致）。`identity_audit.py` 约 9 秒，输出与 `results\identity-audit-stdout.txt` 一致：4,720 正文、4,675 个发生换号、相邻共有观察 190,573、换号 97,432（51.126%）、标签换主 0、包装重绑 0、延迟搭配 100（最大 48 状态）。

续作四个脚本均以退出码 0 复跑，汇总见 `results\audit-scripts-stdout.txt`。`cvar_registry.py` 解析 1,152 条注册相关指令，得到 32 个 CVar 与 5 个命令。`usage_mask_audit.py` 165 条、`cache_header_audit.py` 36 条、`pso_control_audit.py` 79 条断言全部通过，共 280 条。对应机器可读结果为 `native\usage-mask-audit.json`、`native\cache-header-audit.json`、`native\pso-control-audit.json`。

---

## 10. 产物、副本与哈希

- 本报告：`D:\GR_DevTest\docs\DFM-Deep-PSO.md`
- 同步副本：`E:\AiDoc\DFM-Deep-PSO.md`（发布时以 SHA-256 核对一致，见 `audit.md` 记录值）
- 计划与审计：`.planning\2026-12-30-dfm-15\PSO\task_plan.md`、`findings.md`、`progress.md`、`audit.md`
- 样本复算脚本：`replay_pso.py`、`identity_audit.py`
- 原生核验脚本：`xref_scan.py`、`annotate_asm.py`、`cvar_registry.py`、`usage_mask_audit.py`、`cache_header_audit.py`、`pso_control_audit.py`
- 结果：`results\*`（含 `audit-scripts-stdout.txt`）、`native\*.asm` 与 `.annotated.txt` 各 62 份、`native\cvar-registry.json`/`.tsv`、`native\usage-mask-audit.json`、`native\cache-header-audit.json`、`native\pso-control-audit.json`、`native\literal-xrefs.json`、`native\storage-xrefs.json`、`native\wide-strings-pso.txt`

知识库合入与复验状态见 `audit.md`。
