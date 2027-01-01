# DFM GeneBatch 场景自动合批与 Runtime Atlas 深度复原

**结论先行：**本地材料足以复原 DFM 的离线合批输入、图集数据结构、运行时请求队列和图集采样的静态边界，但不足以把 15 帧中的任一“双多”绘制直接归因给 GeneBatch，也不足以给出换页驻留或净省耗时。99 笔多标签且多实例绘制全部证实“实例化与图集查表同时发生”，可直接归因生产者的是 **0 笔**；标签不能当作对象 ID、连通性判据或 GeneBatch 独占指纹，相同几何与图集也不能预测实例数。

本文是 [DFM-Six-01-Batch.md](DFM-Six-01-Batch.md) 的继跑深挖版，范围仍是本机已有可读静态包、配置、历史抓帧摘要与既有派生结果。没有设备操作、外发、导入、共享工具改写、GR 改码或 GPU 回放。静态原二进制为国服 Android `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`；15 帧与四图 79 帧的游戏版本均未知，三组材料不跨版混算。

## 1　证据分层与一句话边界

| 层 | 本地材料 | 能证明 | 不能证明 |
|---|---|---|---|
| SDK/反射 | `GeneBatch.hpp`、`GeneBatchRuntime.hpp`、`GeneBatchBlueprintGlue.hpp` | 离线行、区域、图集、代理、运行时对象及字段布局 | 每张地图实际选了哪行、某个字段是否在目标函数中被读 |
| 原二进制静态 | `libUE4.fix.so`，SHA-256 `47acb56537a01bbe21b8f957080c3de11e5521c36a9a45e6a0b2d6675841d49e` | 请求生产、队列节点、消费者分派、BatchType 0/1 两路径、空实现与包装入口 | 函数在某帧是否被调用、动态参数、实际耗时 |
| 离线配置 | `DefaultGeneBatchSettings.ini` 10 个 section、37 个 HLOD 项 | 字段显式真、显式假、缺失三态，以及已写出的分簇/图集键值 | 缺省继承后的有效值、历史帧采用的 section/平台/材质 |
| 15 帧实绘 | 原 RDC 摘要、`GeneBatch-99.tsv`、`GeneBatch-tiles.tsv` | 绘制输入、索引/顶点、标签到图集格、采样器、绑定、mip 链状态 | 生产者身份、逐像素采样 mip、可见性、驻留页表、GPU/CPU 时间 |
| 四图 79 帧 | `MeshLOD-Quad-Evidence.md`、`quad-results.json`、`final_check.json` | 另一批样本中蒙皮/裁剪/提交的反例，提醒“提交量不等于可见工作量” | 不能并入 15 帧分母，不能证明 GeneBatch 或纹理驻留 |
| 推断 | 本文明确标注的机制解释 | 形成可证伪假设与实验矩阵 | 不能写成已测事实 |

## 2　离线配置：37 项三态、分簇与图集键

`DefaultGeneBatchSettings.ini` 的 10 条 `LODSettings=` 共展开 **10 个 section、37 个 HLOD 项**。本轮修订解析器，不再把缺失布尔写成 `0`：显式为 `True/False` 才记为 `true/false`，字段未出现记为 `missing`。下表来自 [offline-config-summary.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/offline-config-summary.tsv)，完整分布见 [offline-config-summary.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/offline-config-summary.json)。

| 字段 | 作用域/行数 | 显式 true | 显式 false | 缺失 | 只读结论 |
|---|---|---:|---:|---:|---|
| `bClusterISM` | HLOD / 37 | 37 | 0 | 0 | 37 项都显式要求按 ISM 聚类 |
| `bCrossGrid` | HLOD / 37 | 0 | 37 | 0 | 37 项显式关闭跨网格 |
| `bCrossLayer` | HLOD / 37 | 0 | 37 | 0 | 37 项显式关闭跨层 |
| `bIgnoreIBL` | HLOD / 37 | 0 | 20 | 17 | 17 项没有该字段，不能补成 false |
| `bIgnoreAOLightmap` | HLOD / 37 | 3 | 0 | 34 | 仅 3 个大件项显式忽略 AO 光照图 |
| `bIgnoreLightmap` | HLOD / 37 | 0 | 0 | 37 | 原 INI 全缺失；不能称“全部保留”或“全部忽略” |
| `bOverrideBaseMaterial` | HLOD / 37 | 3 | 0 | 34 | 仅 3 项显式覆盖基础材质 |
| `bMergeMeshInstance` | HLOD / 37 | 0 | 12 | 25 | 12 项显式关闭，其余未写 |
| `bMergeMeshType` | HLOD / 37 | 0 | 37 | 0 | 37 项显式关闭按类型合并 |
| `bBakeMeshes` / `bBakeMaterials` | HLOD / 37 | 0 / 0 | 8 / 6 | 29 / 31 | 仅在部分 LQ 项显式关闭 |
| `AnalyzeSettings.bAggressive` | HLOD / 37 | 37 | 0 | 0 | 37 项显式开启 |
| `ManualGroupSetting.bEnable` | HLOD / 37 | 20 | 0 | 17 | 20 项显式启用人工组设置 |

非布尔字段同样保留缺失与值分布：

- `AtlasGroupKey`：37 项中显式 21 项，值为 `1` 3 项、`2` 14 项、`3` 4 项；其余 16 项缺失，不能据 SDK 枚举猜继承默认。
- `MipGenSetting`：**37/37 缺失**。SDK 结构中存在不等于本 INI 为这些 HLOD 指定了 mip 生成策略。
- `LightMapUVSettings`：**37/37 缺失**。不能填写所谓默认范围、误差阈值或强制全精度/归一化标志。
- `MergeMaterialMinLOD`、`bMergeMaterial`、`bMergeCollision`、`bUseOriginalMesh`、`bAllowNonSquareAtlas` 等也均未在这些 HLOD 项中显式出现；仅凭缺失不能断言引擎实际默认值。
- `StrictAlignUsages` 属于 section 根配置：10 个 section 中 **7 个显式写出空元组，3 个未写该根字段**。显式空与省略分开记录，不把省略当 false。

SDK 的 `FGeneBatchAnalyzeHLODSetting` 表明这些开关是不同拆批维度：空间聚类/跨格/跨层、材质覆盖、光照图与 IBL、mip/图集键、烘焙、材质参数聚类、源网格保留与人工组分别存储。原 INI 还显式给出 `bOverrideBaseMaterial=True`、`bIgnoreAOLightmap=True` 的 3 项，以及 SOL 的 `UseOriginalMesh_MeshGroupOverride=(("Rocks", True))` 等例外。**离线配置能说明“设计上可分别配置哪些约束”，不能说明最终每个批次为什么被拆开。**

相关原文入口：[DefaultGeneBatchSettings.ini](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGeneBatchSettings.ini#L1-L84)、[GeneBatch.hpp](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1156-L1360)、[GeneBatch.hpp 图集与结果结构](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GeneBatch.hpp#L1832-L2032)。

## 3　原二进制：请求生产、FIFO、消费与 BatchType 0/1

本轮 [static_probe.py](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/static_probe.py) 直接读取本地 ELF 的 `.text`/`.rodata`/build-id，完成函数扫描、分支引用、字符串引用和关键指令解码；结果在 [static_probe_result.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/static_probe_result.tsv)、[static_probe_calls.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/static_probe_calls.tsv) 与 [static_probe_result.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/static_probe_result.json)。

### 3.1 请求链

| 地址/函数 | 静态事实 |
|---|---|
| `0x8a4c7ac` `RequestBatch_public` | 校验参数并转交请求构造；`0x8a67fe4` 直接 `BL` 到此，之前从 `[sp+8]` 成对取出两参数 |
| `0x8a45420` type-0 入口 | 构造回调后以 `w1=0` 调 `0x8a455a8`；关键点 `0x8a45548 mov w1,wzr`、`0x8a45550 bl` |
| `0x8a46a18` type-1 入口 | 构造回调后以 `w1=1` 调同一构造器；关键点 `0x8a46b0c mov w1,#1`、`0x8a46b14 bl` |
| `0x8a4c8dc` 公共转交 | 以调用者 `w20/w19` 写入 `w1/w2` 后调 `0x8a455a8`；它是第三个调用点，不等于第三种 BatchType |
| `0x8a455a8` 请求构造 | 在 `0x8a45624 str w22,[sp]` 写 MeshID、`0x8a4561c strb w19,[sp,#4]` 写 BatchType；`0x8a45658 add x0,x20,#64` 后于 `0x8a45660` 调队列追加 |
| `0x8a4d5f8` 队列追加 | `0x8a4d608 mov w0,#32` 分配 32 字节节点；节点 `+8` 存 32 位 MeshID、`+12` 存 8 位 BatchType、`+16` 存回调上下文；经 `[x19]` 尾/头链表做 FIFO 链接。运行时对象传入偏移 `+0x40` 供追加，队列状态位于 `+0x40/+0x48` 一带 |

这纠正了一个容易混淆的点：`0x8a6df68`、`0x8a6df94` 属于组件/HLOD 查询包装，不是队列入口；`0x8a68084` 又是另一函数，内部在 `0x8a680ec` 调用空实现，不能与上述 wrapper 混称。

### 3.2 消费者与两套路径

`0x11a74328`（长度 972 字节）读取运行时对象 `+744` 指向的子系统，再取 `[ptr+5144]`，并从 `+72` 取队列；节点读取点 `0x11a7441c ldr w9,[x10,#8]`、`0x11a74420 ldrb w11,[x10,#12]`，随后在 `0x11a74534` 判 type：

- **BatchType 0 → `0xfe69e3c b 0x8a4d684`**。`0x8a4d684` 长 5,480 字节，从请求字解出 `high8 = POI index`、`low24 = row index`：`0x8a4d6ac lsr w23,w1,#24`、`0x8a4d6b0 and w6,w1,#0xffffff`，每 POI 记录步长 `0x80`，再按 row 查指针表。函数内可见 RSM 缓存查询、追加、异步任务入口、表查询、线性搜索、池分配、delegate 等待。
- **BatchType 1 → `0xfe69e40 b 0x8a4f384`**。`0x8a4f384` 长 2,244 字节，读取第二套隐藏 POI 数组/对象并维护 `this+424` 缓存，另有三个 helper 与复制整数对。该函数只命中日志 `Already Batched.`，没有发现它等于“材质批次”或“纹理批次”的证据。最稳妥称呼是**第二套隐藏 POI 行/独立缓存路径**。

两条路径的可定位日志分别给出行为线索：

- type 0 周边命中 `Request Runtime StaticMesh %d,%d is Out of Range`、`Request RuntimeStaticMesh %d %s`、`Already Batch. Just Call Delegate for %d %s`、`RSM %d Input is not valid.`、`Request Updating %d Textures for %s`、`Batching... Just Add Delegate for %d %s`。这些证明运行时会处理运行时静态网格/RSM、缓存命中/delegate 与纹理更新请求；不能从日志推断本帧实际走了哪条分支或更新了多少字节。
- type 1 仅命中 `Already Batched.`。没有材质合并、图集烘焙或纹理换页字符串可作为其身份依据。
- `0x8a4cbf4` 附近另有 `Table Resource Size for RSM %dKB, SMP %dKB, SM %dKB, TextureAtlas %dKB.` 统计字符串，说明 RSM/SMP/SM/TextureAtlas 被分项计量；现有帧没有该统计输出值，不能换算实际显存。

### 3.3 移动二进制中的空实现、代理与回收

静态探针逐字节核对以下 6 个实现：

| 符号/地址 | 指令/行为 |
|---|---|
| `GeneBatchBakeAtlas` `0x8a6db70` | `c0035fd6`，单 `ret` |
| `GeneBatchBakeMeshes` `0x8a6db74` | 单 `ret` |
| `GeneBatchBakeMeshesMultiprocess` `0x8a6db78` | 单 `ret` |
| `GeneBatchBakeMeshesReBake` `0x8a6db7c` | 单 `ret` |
| `GenerateGeneBatchRuntimeDataTable` `0x8a6dd1c` | `mov x0,xzr; ret`，返回空 |
| `FindLeafHLODChildrenCurrent` 实现 `0x8a50318` | 写空数组后 `ret`；wrapper `0x8a6df94` 在 `0x8a6dfd4` 尾跳到它 |

因此该移动 `libUE4.fix.so` 包含运行时消费与代理，却在这几个符号处不执行完整离线烘焙/运行时数据表生成。它不能证明编辑器或构建工具没有这些实现，但能解释为什么仅凭正式包无法走通“离线烘焙→运行时数据表”的闭链。

其他已定位路径：

- `FindAndLoadAllRuntimeComponent` 的 wrapper `0x8a6df68` 在 `0x8a6df90` 尾跳到实际实现 `0x8a50130`，后者处理组件数组收集并引用 `Adding runtime component: %s` 一类日志。
- `BatchStaticMeshProx` 四段：load `0x8a4ae60`、async `0x8a4b2e0`、batch `0x8a4bb90`、cleanup `0x8a4c0dc`；`0x8a63ce8/0x8a63cf0/0x8a63d00` 等处从组件侧调用它们，说明代理加载、异步、成批、清理是不同阶段。
- `GeneBatchRuntimeSubsystem_OnPreGC` `0x11c8fff0` 长 784 字节，遍历若干 48 字节记录并在 `0x11c90048` 引用函数名。现有证据只支持“有 PreGC 清理/遍历路径”，不能量化回收对象数或驻留下降。
- `r.UseGeneBatchRuntime` 字符串及注册位点在 `0x8a679ac`；`r.UseGeneBatchMeshComponents` 在 `0x8a66e8c`、`0x8a7bb7c`、`0x12232c6c` 等注册/引用。另有 `GeneBatch.EnableWhyNotBatch`、`genebatch.EnableOcclusionBatch`、`GeneBatch.EnableSyncLoadCheck`、`GeneBatch.KeepConsistencyInEachHLODLevel`、`GeneBatch.EnableOriginOccluder` 以及 `GeneBatchRuntime.DumpInfos/ListMergedObject/DumpObjRefsAndMemory/MemoryReport/DumpRSM/Statistic/StatisticMemory/BugItGo/Distribution` 字符串，是后续实机诊断的入口，但本地没有其运行值/输出。

### 3.4 Atlas/索引字段的静态引用边界

[static_probe_fields.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/static_probe_fields.tsv) 记录字段名在 ELF 中的字符串出现及直接 `ADRP+ADD` 引用：

| 字段 | 字符串存在 | 直接 rodata 引用位置 | 本轮可下结论 |
|---|---|---|---|
| `TextureMipIndices` | ASCII 2 | 未命中直接引用 | 不能写成运行时消费者已定位 |
| `AtlasBatchIndirectIndices` | ASCII 1 | 未命中直接引用 | 不能把 99 笔认成该数组驱动的 indirect draw |
| `AtlasBatchIndexerLayers` | ASCII 9 + UTF16 3 | `0x13409714`、`0x1b1b107c` | 均在 GeneBatch 队列关键函数范围外；GLES shader pack 的同名字符串也不能证明 Vulkan 15 帧用了该路径 |
| `SourceMipIndex` | ASCII 1 + UTF16 3 | `0x1a05e564`、`0x1a306ee8/7054/7160/7280/7350`、`0x1a38b828` | 只能确认 SDK 区域字段及这些外部引用，不能映射到历史帧采样 |
| `AtlasMIPIndex` | UTF16 1 | `0x1a2fd378` | 未定位 GeneBatch 生产者/消费者闭链，不能把它等同 sampler `base_mip` |
| `AtlasGroupKey`、`MipGenSetting`、`LightMapUVSettings`、`StrictAlignUsages` 等 | 存在 | 或无命中、或外部命中 | 字符串存在不等于目标运行路径已使用 |

这里的“未命中”只限本探针扫描 ELF 的直接 `ADRP+ADD` 与已选函数范围，不等同于反射、间接表、脚本或别的版本完全没有读取；因此采用“未定位/不能证明”，不写“绝对不读”。

## 4　Runtime Atlas：从离线装箱到 mip/UV 生产消费

### 4.1 离线结构与面积口径

SDK 结构给出完整分层：

- `FGeneAtlasResultMap`：`POTBoundingResolution`、`BoundingResolution`、`NetResolution`、`Regions[]`、`EditorBakedMapTexture`、`MaterialAtlasUsage`、`BakeMethod`、`DataHash`、`bAllowNonSquareAtlas`。
- `FGeneAtlasResultRegion`：`Location`、`Resolution`、`SourceTexture`、**`SourceMipIndex`**、`MaterialAtlasUsage`、`InputTextureDataHash`。
- `FGeneAtlasResultAtlas`：`OwnerGroupGuid`、`AssetNum`、`ChannelUsage`、`maps[]`、`BakeMethod`、`TextureAtlasGuids[]`、`StrictAlignGroupIndex`。
- `FGeneBatchAnalyzeHLODSetting` 另有 `MipIndex`、`AtlasGroupKey`、`MaterialParameterClusterLevelIndex`、`CustomMaterialParameterClusterLevelIndices`、允许非方形图集、流送层覆盖表等。

原 Six 报告已从本版离线 `native --no-cache` 跟到直接调用，本轮继承并引用：

- `GetTotalResolution` `0x8a278b0` 在 `0x8a27968` 调 `0x8a1347c`，取 **POTBoundingResolution.X × Y** 为总面积。
- `GetOccupiedResolution` `0x8a277b4` 在 `0x8a2786c` 调 `0x8a133d0`，遍历 `Regions[]`，把每个 `Resolution.X × Resolution.Y` 累加；不读 `Location`，不做重叠矩形求并。
- 例：POT 包围 2,048² 内放 1,024² + 2×512²，该指标为 `1,572,864 / 4,194,304 = 37.5%`。这是**自算装箱面积指标**，不是屏幕覆盖、压缩字节、可见利用率或本版切换阈值。
- `AtlasBakeMethod` 默认写入 2（枚举中 `EditorBake`），并允许蓝图覆盖为 RuntimeBake 等；不能据默认写死说所有地图只走一种烘焙。
- 根配置 `AtlasGroupSettings` 写出 4096 近景/地标以及 `PF_ASTC_8x8` 中远景、低配近景等期望项，但“写配置”与“某历史帧实际烘焙方法/输出规格”之间仍缺同版执行记录。

### 4.2 15 帧实际绑定：522 行能确定什么

[mip_binding_summary.py](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/mip_binding_summary.py) 将 99 笔事件的 522 个标签-槽行逐一与 `Frame-Bindings-20261228.tsv`、`Frame-Samplers-20261228.tsv` 及 `Shader-Atlas-20261228.tsv` 对接，输出 [mip-binding-summary.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/mip-binding-summary.tsv) 和 [mip-binding-summary.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/mip-binding-summary.json)。全部字段匹配，无非预期混合状态。

| 维度 | 522 行分布 | 解释边界 |
|---|---|---|
| `base_mip` | `0` × 522 | 视图绑定从 mip 0 起算；不是逐像素最终采到的 mip |
| `mips` | `10` × 514、`11` × 8 | 视图 mip 链级数/资源描述，不是采样级 |
| `format` | `ASTC_6x6_UNORM_BLOCK` 263、`ASTC_6x6_SRGB_BLOCK` 259 | 绑定格式，非压缩字节或带宽 |
| `anisotropic` / `max_aniso` | 关 80/max 1；开 442/max 4 | 采样器状态；实际各向异性足迹未测 |
| `min_filter` / `mag_filter` | `LINEAR` × 522 / `LINEAR` × 522 | 放大缩小过滤均为线性 |
| `mip_mode` | `NEAREST` × 522 | 级间不过滤，不表示固定某个 mip |
| `lod_bias` | `0.0` × 522 | 无采样器偏移；屏幕导数仍决定选级 |
| `min_lod` / `max_lod` | `0.0` / FLT_MAX × 522 | 未通过采样器 LOD 夹取限制到单级 |
| `address_u/v/w` | `REPEAT` × 522 全轴 | 折回发生在 shader；内缩是静态纹理边界保护 |
| `uniform_width` U | 512×14、1024×86、2048×22、4096×400 | 与视图宽度 506 行相同、16 行为视图 2 倍 |
| `image_width`（绑定视图宽） | 512×14、1024×86、2048×38、4096×384 | 实际 view 宽 |
| 物理图块边 `side_px` | 64×4、128×12、256×234、512×272 | 等于 `view_width × width32/32`，522 行均校验 |
| `width32`（`s = width32/32`） | 1×6、2×230、4×166、8×30、16×76、32×14 | 图集格宽占整视图比例；`side_px = view_width × s` |

作为更大的分母背景，脚本同时核对 3,038 条材质图集 PS 绑定：`base_mip=0`、`min/mag LINEAR`、级间 `NEAREST`、`lod_bias=0`、三轴 `REPEAT` 均 3,038/3,038；各向异性为 1,688 开、1,350 关，与 Six 报告一致。522 行是其中 99 笔“双多”的子集，不能反过来把 3,038 全部算作 GeneBatch。

### 4.3 内缩、折回与边缘溢色边界

原 15 帧实绘 PS 的公式（Six 第 3 节，基于 `J3H@173` 等实际绑定/Shader）可写为：

```text
dx = dFdx(uv)                         dy = dFdy(uv)
s  = width32 / 32                     U = uniform_width
t  = 1 / (U * s)                      rho = max(length(dx), length(dy))
b  = clamp(rho, t, min(8 * t, 0.5))
q  = (x,y)/32 + s * (fract(uv) * (1 - 2b) + b)
sample = textureGrad(T2, q, s * dx, s * dy)
```

要点：

1. **先 `fract(uv)` 折回图块内部，再乘内缩范围**；导数取折回前 `uv`，传给采样器时乘 `s`。因此 `uv` 在 1 附近跳回 0 时不会把局部足迹错误放大。
2. `b` 的静态下界为 `t=1/(U*s)`，换算到绑定视图像素的每侧内缩是 `view_width × s × t = view_width / U`。对 522 行：`U/view=1` 的 506 行下界为 1 px，`U/view=2` 的 16 行为 0.5 px。
3. 静态上界为 `min(8×view_width/U, view_width×s/2)`。522 行中 `8t > 0.5` 的触发数为 **0**，故上界为 8 px（506 行）或 4 px（16 行）。
4. 三轴 `REPEAT` 且有上述内缩，说明 shader 显式防止“图块内折回点”直接跨入邻区；但**内缩并不保证低 mip 足迹永不越界**。Mip 级越高、同一屏幕导数映射到更少纹素，若采样足迹超过图块有效内区，仍可能跨格/跨 mip 混合；是否发生必须看逐像素实采级、mip 内容与 GPU 过滤，本机没有这些记录。

两个来自完整 3,038 绑定的算例（不属于 99 笔，但用于校准 U 与 `s` 不可混用）：

| 事件/槽 | U / 视图宽 / `s` | mips | 静态内缩范围（绑定视图像素） |
|---|---|---:|---:|
| `J1H@166` 两槽 | 1024 / 128 / 1/2 | 7 | `t=1/512`，每侧 0.125–1 px |
| `J1H@298` 槽 0、1 | 4096 / 2048 / 1/8 | 9 | 每侧 0.5–4 px |
| `J1H@298` 槽 2 | 2048 / 2048 / 1/4 | 10 | 每侧 1–8 px |

`J1H@298` 同次绘制三槽的 `U/view` 为 2、2、1，视图 mips 为 9、9、10；用单一 U 比例或单一“全局 mip 偏移”解释所有槽会遗漏差异。此处仅算静态范围，`base_mip=0`、`mip_mode=NEAREST`、`lod_bias=0` 均不能代替实际选级。

### 4.4 `SourceMipIndex`、`AtlasMIPIndex` 与 shader 绑定必须分栏

| 名称 | 所在阶段 | 本轮证据 |
|---|---|---|
| `SourceMipIndex` | 离线 `FGeneAtlasResultRegion`，从源纹理选哪级进入图集区域 | SDK 字段明确；ELF 只有外部 rodata 引用；没有历史帧的离线区域表可对照 |
| `AtlasMIPIndex` | 名字指向图集运行期 mip/索引概念 | SDK/ELF 字符串与一个外部引用；**未定位**生产者、缓存/页表及消费者闭链 |
| `base_mip` | 运行时 view/descriptor 起始级 | 522/522 为 0，已与 Frame-Bindings 对齐 |
| `mip_count` | 资源链级数 | 522 行 10/11 级，已对齐 |
| `mip_mode`/`min_filter`/`mag_filter`/`lod_bias` | sampler 状态 | 522 行全 NEAREST 级间、LINEAR、偏置 0 |
| 最终采样级 | 每像素 `textureGrad` 与 GPU 过滤后结果 | **缺证据**；未读取像素导数、mip 实际内容或 GPU 采样反馈 |

## 5　UV、索引与图集标签的生产—消费链

### 5.1 顶点/常量表生产标签，PS 消费格子

15 帧中实际运行的 VS/PS 已由原审计逐笔核对：

1. VS 从顶点流读取 `ATTRIBUTE3.w`，`a = round(W × 255)` 得到每顶点标签；两条常量表按 `a` 索引，将选择的字节写入 `TEXCOORD14/15` 等插值量。不同槽可选不同字节/表。
2. PS 将接收到的 15 位局部码按 `x=(p>>10)&31`、`y=(p>>5)&31`、`w=(p&31)+1` 解成图集视图上的格坐标与边长；随后用上节 `fract+渐变内缩+textureGrad` 读取对应 RGB 通道，三个槽可分别进入不同输出通道。
3. 本轮没有拿“SDK 中存在间接索引数组”来替代上述实际消费证据。实际帧是带索引与多实例流的 draw；索引输入、顶点流、标签表和解码内容均逐笔核过，但 `AtlasBatchIndirectIndices` 到事件的映射仍未定位。

### 5.2 99 笔、215 槽、522 次标签-槽查找

从 [GeneBatch-99.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/GeneBatch-99.tsv) 与 [GeneBatch-tiles.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/GeneBatch-tiles.tsv) 重新汇总：

- 15 帧 3,489 笔索引绘制，其中 1,212 笔材质图集绘制；按“多标签 × 多实例”分四格：单/单 440、多标签/单实例 421、单标签/多实例 252、双多 **99**。
- 99 笔来自 11 帧、82 笔 2 槽 +17 笔 3 槽，共 **215 槽、522 个标签-槽行**；按实际索引累计的每实例面数 **30,287**，乘实例后提交 **178,260**。实例数合计 1,162（跨事件求和，不是独立对象数）。
- 215 槽中 **211 槽**每个标签都指向经 ASTC mip0 解码后可区分的图块（整格与四边内缩 6 px 核心摘要都区分）；**4 槽**——`P2H@463`、`P2H@473`、`P2L@485`、`P2L@489` 的第 2 槽——所有标签共用同一整张 512² 图。故“槽内标签数 >1”不保证每个标签产生不同纹理内容。
- 图块去重：522 个标签槽行按 `(image,view,x,y,width32)` 与 `(image,view,decoded_sha,inner_sha)` 两组键各得 **153** 个落点；不同 `decoded_sha` 与 `inner_sha` 各 **129** 个，分布在 **24** 个 image 上。129 个解码哈希中 109 个只在 1 个 `(image,view)` 位置出现、16 个出现在 2 个位置、4 个出现在 3 个位置（合计 153 落点）。这是 mip0 内容事实，不是各 mip/压缩字节或驻留页数。

## 6　15 帧 99 笔：预测矩阵、反例与误判

### 6.1 几何拓扑与光照分布

按实际索引引用的局部 XYZ、共边与三角面关系分类，不依赖标签名：

| 拓扑 | 定义 | 绘制 | 实例 | 未展开面 | 提交面 |
|---|---|---:|---:|---:|---:|
| A | 同位置经共边连成单一组 | 49 | 856 | 2,564 | 43,564 |
| B | 多连通组，且存在跨标签共边 | 15 | 72 | 15,852 | 56,352 |
| C | 标签组无跨标签共点，局部三角面严格分离 | 6 | 36 | 4,108 | 33,272 |
| D | 标签组无跨标签共点，但存在严格穿面 | 29 | 198 | 7,763 | 45,072 |
| 合计 | | **99** | **1,162** | **30,287** | **178,260** |

光照绑定按 PS 的非空图像名分为 `PackedPRTRadianceTexture` **47 笔/72,374 展开面**、`LightMapTexture` **42 笔/84,304 展开面**、两者均未命中 **10 笔/21,582 展开面**。99 笔全在 `role=base`，两类光照路径都能出现多标签多实例；未命中两名只表示没有按这两个名称命中，不能断定无其他光照。材质光图例外因此至少有两层：离线开关在多行缺失/少数显式忽略，实绘绑定又分 PRT、Lightmap 与未命中三组，不能统一处理。

### 6.2 12 条可检验预测

[predict_matrix.py](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/predict_matrix.py) 的输出为 [predict-matrix.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/predict-matrix.tsv)、[predict-events.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/predict-events.tsv) 与 [predict-summary.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/predict-summary.json)。

| ID | 假设 | 结果（population/支持/反例/未定） | 判定与关键依据 |
|---|---|---|---|
| H01 | 双多标签可识别 GeneBatch 生产者 | 99 / 0 / 0 / 99 | `UNIDENTIFIED`；无 ResultMeshGuid/组件/EID 映射 |
| H02 | 双多是 GeneBatch 独占签名 | 1,212 / 0 / 0 / 1,212 | `NOT_DIAGNOSTIC`；全部图集绘制 440/421/252/99，无一有生产者身份 |
| H03 | ≥2 个 W 标签意味着多个断开几何件 | 99 / 50 / 49 / 0 | `REFUTED_AS_TOPOLOGY_RULE`；49 笔单一连通，`P2H@739` 为闭合面 |
| H04 | 每槽给每个标签不同可辨图块 | 215 / 211 / 4 / 0 | `4_COLLAPSE`；四槽共用整图 |
| H05 | 标签值本身固定全局图集区域 | 99 / 0 / 99 / 0 | `REFUTED`；99 笔均出现同标签按槽改区，61 笔连 x/y/size 也变 |
| H06 | 顶点 W 是稳定跨对象 ID | 2 W 变体组 / 0 / 2 / 0 | `REFUTED_AS_ID`；`J3H` 6/7、2/3、8/9 指向同规范区域与内容 |
| H07 | 同几何+同图集 → 同实例数 | 42 / 34 / 8 / 0 | `REFUTED`；8 组 43 行实例数变化，如 `J3H@407/@601/@605` 为 5/13/2（同 key 反例）；详见 6.3 |
| H08 | H/L 对保持几何/图集/变换/着色器/光照/实例数 | 41 对 / 41 / 0 / 0 | 十项字段全同；是样本稳定性，不是普适规则 |
| H09 | 几何+图集+实例变换摘要 → 同实例数 | 57 组 / 57 / 0 / 0 | 由构造决定，不是离线预测量 |
| H10 | 双多只走一种光照绑定 | 99 / 最大类 47 / 52 / 0 | `47 PackedPRT + 42 Lightmap + 10 neither` |
| H11 | 同 IB、同四条实例变换 → 只应一笔 draw | 1 / 0 / 1 / 0 | `REFUTED`；`P3H@574/@362` 同 IB 与 4 条变换、相邻索引段，VS/PS 不同，图集 2 槽对 3 槽 |
| H12 | 双多标签可预测可见像素或净省 DrawCall | 99 / 0 / 0 / 99 | 缺深度可见性、像素贡献、关闭 GeneBatch 的对照与时间戳 |

图集标签的可预测力可归纳为：

- **能预测**：在同一次 draw、同一槽内，标签经当前 VS 常量表映射到某组格子；在 211/215 槽，这能区分解码 mip0 内容；41/41 H/L 对在该样本内保持整套输入一致。
- **不能预测**：生产者是否 GeneBatch、几何是否单件、实例数、是否 Lightmap/PRT、是否普通 Draw 合并、可见像素与净性能收益。
- **会误判的情形**：`W` 值相同不等于跨绘制同一对象；`W` 不同不等于不同对象；多标签不等于多源组件；单次多实例提交不等于省掉 94 次可见 draw；同图集不等于同材质/同光照路径。

### 6.3 关键反例与跨帧控制

1. **单一闭合曲面也有两个 W 标签。** `P2H@739` 按位置焊接后 39 位置、111 边、74 三角面，单一连通部分、无边界；标签 45/46 分别覆盖 64/10 面并共享 12 条边，95 条实例变换互异，提交 `(64+10)×95=7,030` 面。`P2H@703` 以 12 面小网格复现相邻标签与 56 实例。它支持“一个带多材质区域的几何被实例化”，不能还原出 190 个源组件。
2. **W 是查找键，不是资产标识。** `rdc/J3H.json` 中 `@407/547/555/597/601/605/609` 忽略 W 后共享同一形状/分段/槽映射：面数 24+4，W 分别为 2/3、2/3、8/9、6/7、2/3、2/3、8/9；实例数依次 5、1、1、5、13、2、2，光照均为 Lightmap。`Shader-Atlas-20261228.tsv` 的着色器前缀：`@407` VS `9417506c…` / PS `bfaa4b70…`；`@547/@555` VS `6bed9503…` / PS `f373298f…`；`@597/@601/@605/@609` VS `9417506c…` / PS `6e9dca3f…`。三组干净对照：① `@605` 对 `@609`，同 VS/PS、同图集、同去 W 形状、各 2 实例，仅 W 2/3→8/9；② `@601` 对 `@605`，同几何/图集/VS/PS/光照，实例 13 对 2；③ `@547` 对 `@555`，同 VS/PS、各 1 实例，仅 W 2/3→8/9。`@407/597/601/605/609` 三槽格子坐标与解码摘要逐格一致。对照 `J3H@788 vs @1041` **不是** W 重命名：两者 W 同为 `[74,75]`、同去 W 形状与槽位，但实例 8 对 1，VS（`8773b1a1…` 对 `24d5a0e8…`）与 PS（`df92d1c7…` 对 `5887b570…`）均不同，只能作同几何同标签的“多实例对单实例”对照。
3. **同几何同图集，实例数可变。** 42 个几何+图集组里有 8 组、43 行实例数不同，共 115 个不等实例对；加入 VS/PS/光照仍有 7 组、34 行变化；再加入顺序实例变换摘要才变成 57 组全稳定，但摘要本身含实例数信息。同状态反例是 `J3H@601` 对 `@605`：`geometry_sha`、`atlas_sha`、VS/PS、光照与标签 2/3 全同，仅实例数 13 对 2。W 变体反例是 `P2H@868` 对 `@880`：同去 W 几何 `a3e59e27…`、同 `atlas_sha` `274b24ca…`、同 VS `fe27abf1…`/PS `e69f3f22…`、同光照 PRT，标签 4/5 对 2/3，实例 6 对 8；两笔 `geometry_sha` 因含 W 而不同，故不在上面 8 组同 key 反例内（`geometry_no_W_sha+atlas_sha` 下 W 变体共 2 组 9 行：J3H 组 5 行、P2H/L 组 4 行）。`P2H@872` 与 `@868` 同 `atlas_sha`、同 VS/PS，但为 44+8 面、12 实例（`@868/@880` 为 24+4 面），说明同图集也不等于同几何。
4. **44 面部件可独立提交，也可嵌在更大双多输入中。** `J1H@281/@285` 的标签 1 与单标签 `J1H@289` 的 44 面、80 顶点在位置/法线/顶点色/UV 与绕向归一后完全匹配，part hash `333b3658cb1e...`（完整值见 `rdc/J1H.json` parts["1"]）；图集与采样器一致，实例数 11/10 对 14 且变换记录无交集。低画质 `J1L@281/@289` 与 `J3H@847/@1134` 对 `@1138` 复现；跨机位 `J2H/L@147、@190` 也匹配。可能是预制组合网格、分段复用或不同网格版本，不能单凭内容相同断言“重复绘制同一物件”。
5. **共享索引缓冲不保证一次提交。** `P3H@574` 与 `@362` 共用 IB buffer `268572`、顶点流基址、同一组 4 条实例变换（`transform_sha` 同为 `fcbfd521…`）；`@574` 字节区间 `[403584,415800)`（索引计数 6,108，2,036 面、4 个标签，索引值范围 0..2435）、`@362` `[415800,417552)`（索引计数 876，292 面、2 个标签，索引值范围 2436..2872）紧邻。两笔图集是 2 槽对 3 槽：image/view `676762/676763` 与 `676766/676769`（均 U=4096）两组视图相同，`@362` 另有 `753679/753680`（U=1024）一槽；VS（`8773b1a1…` 对 `ab4f34fe…`）与 PS（`df92d1c7…` 对 `b726fff0…`）均不同。它是“相邻分段/不同状态”的最直接候选，仍需 ResultMeshGuid/段身份定位。
6. **规范化图集位置签名 99→31 组，不等于对象数。** 以每槽标签按 W 数值排序、只比较 `(x,y,width32,image,view)` 位置，99 笔归 31 组；这是图集摆放等价类，不含三角分区、解码内容、变换或着色器。原始几何摘要 41 组、去 W 后 34 组，几何+图集 42 组，再带变换摘要 57 组（17 单例、39 双例、1 四例）。不同摘要回答不同问题，不能混报成一个“资产数”。
7. **H/L 不是画质归因证据。** 41 个同机位 H/L 对在十个几何/图集/实例/VS/PS/光照字段全同，说明这批高低文件名样本在该子集上共享提交输入；不能据此认定所有 H/L 都相同或某开关是 GeneBatch。

## 7　四图 79 帧独立旁证：不并入分母的边界样本

[quad79_crosscheck.py](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/quad79_crosscheck.py) 只复核已保存的 [quad-results.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/MeshLOD/quad-results.json)、[final_check.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/MeshLOD/final_check.json)、[residency.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/MeshLOD/residency.json)、[quad-jobs.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/MeshLOD/quad-jobs.json) 与 [MeshLOD-Quad-Evidence.md](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/MeshLOD/MeshLOD-Quad-Evidence.md)，不重开 79 份 RDC。保存审计为 **66/66 通过**；结果在 [quad79-crosscheck.json](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/quad79-crosscheck.json) 与 [quad79-crosscheck.tsv](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/quad79-crosscheck.tsv)。

- 范围为四张终级地图 79 帧，游戏版本未知，与 15 帧两图独立；只作反例与边界，不进入 3,489/1,212/99。
- 共 **2,754 笔蒙皮提交、4,315,884 提交面、4,635,631 逐笔唯一顶点之和、362 个网格摘要**；非零权重 1–5 项分布为 3,641,455 / 607,143 / 291,865 / 95,153 / 15。
- 分通道：`color0` 1,346 笔/2,594,694 面，`shadow` 1,323 笔/1,609,231 面，`fx` 728 笔/1,898,946 面，`scene` 618 笔/695,748 面；`pre` 32、`blend` 53、`eight` 3 为跨通道子组，不能相加当总帧工作量。
- 后 32 帧各有同管线同变换十段（共 320 个 draw 引用）。`J9021@461/@473` 经齐次六平面裁剪后，**仍有输出多边形（至少 3 个输出点）的源三角形数为 0**（该长弓十段样本中仅 15,527 个源三角形裁剪后仍有输出多边形，461、473 均为零），两笔同 VS `d4207c14…`/PS `62cca855…`、面数 1,483/426，却仍出现在提交事件中；`@542/@545` 同样为零。说明“记录了一笔提交/若干面”不等于有可见像素。
- `L5762@878/882/885/889/893` 五笔**同 VS（`d4207c14…`）且同 PS（`224696b2…`）**，面数 1,402/693/693/146/2,826，仅末笔选独立投影；“投影位”不能跨帧当 LOD 编号或 GeneBatch 标签。
- 该批材料讨论蒙皮几何、实例 LOD 与裁剪，没有证据证明这些事件由 GeneBatch 生成，也没有 GeneBatch 纹理图集分页。它对本课题的价值是提醒：任何用提交数、面数或单一标志预测性能的模型都必须单独处理退化/裁剪/实例展开/可见性。
- `MeshLOD/residency.json` 是 `RuntimeSkeletalMesh` 的合成/静态验证记录（16 个顶层案例、`gpu.cases` 5 项、`gpu.checks` 25 个指令检查点、111 个回调点），**不是 GeneBatch Runtime Atlas 纹理驻留证据**，本报告明确排除，不能拿它填换页时间线。

## 8　换页、驻留、退化与性能：已知与明确缺件

### 8.1 本地能确认的机制边界

- 运行时存在异步队列、RSM 缓存、delegate、纹理更新日志及 `OnPreGC` 清理路径；代理分为 load/async/batch/cleanup。
- `DefaultEngine.ini` 写有 `r.RuntimeAtlasMipHD=1`，但当前注册索引未命中该键；`r.UseGeneBatchMeshComponents` 在 RendererSettings 与 ConsoleVariables 分别写 0 和 1；`r.UseGeneBatchRuntime` 有原生注册但无运行值。配置存在与实机生效不能互替。
- 522 行实际绑定给出了 ASTC 6×6、10/11 级链、min/mag LINEAR、各向异性 442 开、`base_mip=0`、REPEAT、静态内缩 0.5/1 至 4/8 px；这是驻留与边缘质量分析的**输入状态**，不是驻留字节或像素结果。
- 可能的退化路径只能列为待证假设：①簇/HLOD 过大使遮挡后仍展开大量实例面；②图集过宽提高 mip/缓存压力并加剧低 mip 跨格渗色；③不同光照/材质/Shader 状态使“看似同图集”仍拆成多 draw；④同步加载/delegate 等待造成帧时延；⑤运行时纹理更新与 PreGC 造成驻留波动。没有任何一项在本机材料中有逐帧计数或开关对照，不写成既成事实。

### 8.2 外部证据缺件清单

| 待验证问题 | 现有材料为何不足 | 所需最小外部证据 |
|---|---|---|
| 某笔 draw 是否 GeneBatch 产物 | 99 笔无对象名/调试 marker；`ResultMeshGuid`、`InstancingGuid`、`AtlasBatchIndirectIndices` 未随事件给出 | 同版离线构建结果/运行时 POI 行/组件与 EID 映射，至少定位 `J1H@281/@289` 与 `P3H@574/@362` |
| 是否真的合并了多个源组件 | 共边/共点/同部件只反映输出几何，预制组合网格也可产生 | 源组件、LOD、DrawSection 列表到 ResultMesh 的可追溯表 |
| 每像素实际采样哪级 mip、是否跨格渗色 | 仅有 sampler/view/静态内缩与 mip0 解码 | 逐像素导数/采样级、完整 mip 链内容、同机位近景/斜视/细栏杆 GPU 抓帧或可复现实验 |
| 纹理换入换出、驻留字节与退化 | 无 page table、上传/驱逐事件、时间线；skeletal residency 不适用 | Runtime Atlas 页/块表、驻留字节与请求/上传/驱逐时间戳、GPU cache 计数、PreGC 前后快照 |
| `AtlasMIPIndex`/`SourceMipIndex`/`MipGenSetting` 的有效关系 | 字符串/外部引用与 INI 缺失不能构成生产消费闭链 | 同版离线区域表、运行时常量与纹理视图/描述符的联动、具体 mip 生成规则回读 |
| 光图/基材例外的最终拆批 | INI 缺失多、SDK 白名单对象未解析，实绘仅见绑定分布 | 有效 `AllowAnalyzeMaterials` 表、材质烘焙/覆盖结果、每批 bIgnoreLightmap 等有效值 |
| 净省 DrawCall/毫秒/显存 | 无同机位开/关、无可见性/GPU 时间、无驻留峰值；79 帧还证明提交可零输出 | 同包同机同视角固定加载距离的 A/B，测 Draw、实例、展开面、可见像素/深度、填充率、驻留、CPU/GPU P50/P95、切换时延 |
| 历史帧配置对应关系 | 帧版本未知；J3L 原 RDC invalid section length 0 被排除；AssetRegistry 未导入 | 与抓帧同版构建号、实际 map/platform/section 选择及有效控制台值 |

## 9　GR 只读对照与可证伪实验

本机 GR 为 `++GR+DevTest` CL 1374017（`UE5EA/Engine/Build/Build.version`）。只读检查表明已有三条不同路径，不能合并成“一个 GeneBatch 等价功能”：

1. `ExMeshMergeUtilities.cpp` L2658–2663 在合并时把选择信息写入顶点颜色通道（SVT 分支 A=UniformIndex，纹理数组分支 B=Texture2DLayer；相关写点还出现 L1773、L1930、L2015）。它证明 GR 已有“每顶点选择材质/图集层”的基础，但没有 DFM 的 GeneBatch 离线数据行或运行时队列。
2. `HLODMaterialTranslator` 不直接负责合批；`HLSLMaterialTranslator.cpp` L5693、L5738–5745 已按 UniformIndex 和桶大小/偏移索引标量/向量参数。若移植顶点查表思路，必须先查现有材质 A/B 通道是否已被占用，以及参数集合布局，不可直接覆盖顶点色。
3. `HLODBuilder.cpp` L261–272 的 `MeshSection` 策略目前回落为 `Instancing`；`MeshDrawCommands.cpp` L576–581 等动态合批还受 PrimitiveId、状态桶与单实例条件约束。这与 DFM“离线聚簇+实例化+图集查表”是三组可分别测量的收益。

建议在 GR 固定同一组重复楼体、材质与相机轨迹，**保持原加载距离和材质/HLOD 几何不变**，预热后重复三遍取中位数与 P95：

| 实验 | 只改变 | 必采指标 | 能推翻/确认什么 |
|---|---|---|---|
| E1 原始组件 vs 同格 ISM | 实例化方式 | 源组件/输出段/实例数、BasePass+Shadow Draw、索引/3×实例、渲染线程提交时间 | 实例化是否只降 CPU Draw 而增加展开几何 |
| E2 同几何加材质合并/图集 | 材质槽与查表，几何/实例不变 | 逐槽标签→格、解码内容、填充率、各向异性开关、mip/边缘图、驻留字节、上传峰值、GPU 时间 | 材质合并收益是否被图集驻留/渗色/带宽抵消 |
| E3 同材质改变簇/HLOD | 簇大小/子包围，材质不变 | 开阔、门洞遮挡、远近距离三段的可见像素/深度、展开面、Draw、时延、遮挡剔除率 | 大簇是否在遮挡区做无效实例面工作 |
| E4 质量切换/流送 | 质量参数与相机移动速度 | 请求/完成量、delegate 等待、页驻留曲线、PreGC、卡顿时延、mip 边缘截图 | 运行时更新/换页退化是否发生及阈值 |

这些是 GR 侧待执行方案；本次未构建、未上设备，因此不报任何净收益数字。静态设计对照也不能当成 DFM 实测性能。

## 10　文件、复算命令与验收

计划、原始摘要与结果均留在 `.planning/2026-12-30-dfm-15/Batch/`；本文同步到 `E:\AiDoc\DFM-Deep-Batch.md`，哈希以 [audit.md](file:///D:/GR_DevTest/.planning/2026-12-30-dfm-15/Batch/audit.md) 最终记录为准。

主要产物：

| 文件 | 用途 |
|---|---|
| `parse_genebatch_settings.py` → `genebatch-settings.tsv` | 37 个 HLOD 明细，布尔三态 |
| `offline_config_summary.py` → `offline-config-summary.tsv/json` | 指定字段与扩展开关的三态/键值汇总 |
| `static_probe.py` → `static_probe_*.tsv/json` | 原 ELF build-id、函数、调用、字符串、字段引用 |
| `audit.py` → `GeneBatch-99.tsv`、`GeneBatch-tiles.tsv` | 原 RDC 摘要的几何/图块/绑定全量审计与导出 |
| `predict_matrix.py` → `predict-*.tsv/json` | 99 笔预测矩阵、31 种规范图集位置、跨帧组与控制 |
| `mip_binding_summary.py` → `mip-binding-summary.tsv/json` | 522 行 mip/采样器/U/视图/格式与静态内缩边界 |
| `quad79_crosscheck.py` → `quad79-crosscheck.tsv/json` | 79 帧独立旁证、`quad-jobs` 的 VS/PS 与面数对照、保存审计与排除 skeletal residency |
| `GeneBatch-99.md/html` | 原 99 笔专题与交互明细 |

复算命令（均为本地只读输入，输出仅到本任务目录）：

```powershell
$b = 'D:\GR_DevTest\.planning\2026-12-30-dfm-15\Batch'
python -B -X utf8 "$b\parse_genebatch_settings.py" `
  --ini 'F:\dfm-re-kit.tar\dfm-re-kit\artifacts\pak\DeltaForce\Config\DefaultGeneBatchSettings.ini' `
  --out "$b\genebatch-settings.tsv"
python -B -X utf8 "$b\offline_config_summary.py"
python -B -X utf8 "$b\static_probe.py"
python -B -X utf8 "$b\predict_matrix.py"
python -B -X utf8 "$b\mip_binding_summary.py"
python -B -X utf8 "$b\quad79_crosscheck.py"
```

`audit.py` 会重新核对 15 帧既有 RDC 摘要、3,489 索引 draw、1,212 图集事件、3,038 槽及 99 笔/215 槽/522 查找；本次不重新解码原件。高度重算与摘要分别只在内存中处理，不导出网格/图片。知识卡由 `finish.py --source` 按原来源回写，再用原问题 `ask` 检查 `evidence=unchanged`；完整命令、退出码、SHA-256、失败修正与知识卡 doc 行号见 `audit.md`。

**终止判断：**本地可读材料中，离线结构/三态、原二进制请求与消费、图集面积/采样静态边界、99 笔预测与反例、79 帧独立旁证都已逐项复算；剩余直接影响结论的问题分别缺同版生产者映射、逐像素 mip/可见性、纹理页驻留/流送时间线、有效材质/配置回读与同机位反事实性能。它们在上述外部证据缺件表中逐项列明，不以推断补齐。
