# DFM 深度专题　PVS 驱动的子关卡聚类与流送

**结论。固定版 DFM Android `1.201.37119.49` 的同版指令已经证明，Level PVS 的查询结果能够改写子关卡的隐藏与卸载覆盖，随后进入 OpenWorld 的加载、显示和 LOD 请求，并在提交后回查实际关卡状态。本轮复查没有找到同版 DFM 中“Level PVS 只用于渲染剔除”或“另有一套完全独立流送实现”的反例。**

这份报告是 [DFM-Six-06-Visibility.md](DFM-Six-06-Visibility.md) 的增量复核。基线报告 1783 行，SHA-256 为 `e3bd8e08e17f2ebcbc0e7bcdb924dc7ce68b57dd48b2172fea08215f8b80449c`，保留原样。本文补充禁用预载层的消费者反查、首次预载原因、异步失败清理、两类 pending 容器的不同生命周期、PVS 统计字段与全局量、两套并行配置线索、HD 阶段延迟配置，以及 GR 当前源码对照。基线已逐条证明的八状态、视点位集、请求合并与优先级规则只在需要时引用，避免把同一结果重复包装成新发现。

## 1　证据分级与版本锁定

| 证据层 | 本文用途 | 能证明的范围 |
|---|---|---|
| 同版 ELF 指令与 SDK 字段 | 主要实现证据 | 固定 Android 镜像中选定分支的读写、调用与字段映射 |
| 同版静态配置、PerfGear 与编辑器 INI | 配置意图与参数面 | 文件里写了什么、名单交集与数值关系 |
| GDC 公开材料二次整理 | 外部公开叙述 | 讲述者如何描述离线方法与收益，缺少原始实验条件 |
| GR 5.5.4 当前源码 | 跨项目反例对照 | GR 当前实现的 PVS 消费边界，不能外推为 DFM 行为 |
| 15 帧版本未知历史抓帧 | 仅保留为历史材料 | 不能证明固定版 DFM 的 PVS 分支、聚类执行或实时收益 |
| 本轮脚本 | 离线复算 | 只读固定文件并断言机器码、字符串、配置与源码行 |

本轮没有运行游戏、编辑器或真机，没有在线采集、内存测量或性能采样。所有“可卸载”“可释放”“限流”结论都限定在其证据层。静态实现能证明允许发生的路径，运行时触发频率、实际地图命中与资源回收量仍需外部材料。

版本和输入指纹如下。

| 输入 | 固定标识或体积 | SHA-256 |
|---|---|---|
| Android ELF | `1.201.37119.49`，`8cbb29a1d7283485daf2afc5f257fefb76e96b13`，561,598,896 B | `47acb56537a01bbe21b8f957080c3de11e5521c36a9a45e6a0b2d6675841d49e` |
| ELF note 与索引 | note Build ID 与上表一致，索引 `native_image` 同为该镜像，连接 `mode=ro` | 记于 `verify_pvs.json.identity` |
| SDK `OpenWorldStreaming.hpp` | 424,231 B | `86484e927c2459cd636a8769dc5791abf151796a7f9937fe5207cff9d9bc3237` |
| `DefaultOpenWorldSettings.ini` | 317,690 B，928 行 | `60cd2089926bc34bca1de43ef820098a29a34a6481807410748d1140c16a06ec` |
| `DefaultOpenWorldSettings_HD.ini` | 206,003 B，1,282 行 | `91bf3ff5f085d596d490288c6e2d0c129b0b45fad6b1ab64a9156828844a4207` |
| `DefaultOpenWorldEditorSettings.ini` | 259,550 B，636 行 | `ec4912898f406f8b8ba2594234a759acaad3f4e8b0b76e31cd9cb3e1f0bd7f4b` |
| `DefaultOpenWorldEditorSettings_HD.ini` | 328,895 B，413 行 | `2e525cccc52230d955555570883197f64d75a578e446fa18f1fdb8f37dc26788` |
| GDC 二次整理 | 43,003 B，557 行 | `0a8396d0a42b8b975a67730204ec40cb199eecfd791bbc48a0eff37690d4c631` |
| GR 当前源码 | 5.5.4，CL 1374017，`++GR+DevTest` | 10 个已断言文件指纹记于 `verify_pvs.json.gr_current_source_contrast.files` |

## 2　中心问题　PVS 写入怎样到达流送读取

### 2.1 基线已证的同版闭环

基线第 1 至 5 节沿 Android `1.201.37119.49` 普通客户端分支恢复了这条链。

1. 场景设置、主世界设置、画质与阶段共同决定本次是否更新 PVS 查询。视点先进入候选块与记录序号，再经 ID 字典及两组位表形成隐藏集与卸载集。相关视点位结构、稠密位集、Spatial 查询与拒绝/ID 表见基线第 2 节和 L928–1068。
2. 查询结果进入 OpenWorld Collection。对同一个子关卡，距离层可以提出加载、显示与原包或替代包 LOD 请求，Level PVS 可以保存并覆盖其中的加载或显示意图。基线 L528–539 的表格给出四种有效结果，覆盖字段位于子关卡对象 `+528`、`+530`，两条保存路径最终接到 `0x92B9B7C`。
3. 三路目标经 `Marked`、`Pending` 等集合调度。基线 L550–564 记录加载、显示、LOD 分别写入并进入引擎待考虑集合，加载写入包装 `0x111C7AF0`、显示写入 `0x92BAE38` 与 LOD 路径都有机会更新世界集合。基线 L591–603 进一步给出写入 `ULevelStreaming` 的 `bShouldBeLoaded` 位、更新 `StreamingLevelsToConsider` 以及 LOD 切换从失败状态恢复的指令位置。
4. 提交之后还要回查对象处于 `LoadedLevel` 的哪个八状态、实际 `bIsVisible`、目标包名与资产进度。基线 L626–705 与 L741–751 区分了逻辑请求、引擎包、实际加载对象、可见对象和资源驻留。

因此，同版 DFM 除普通 PVS 图元位图之外，还存在 Level PVS 直达子关卡加载与显示请求的闭环。基线已追到 PVS 结果改变子关卡加载/显示目标并进入引擎流送对象的读写证据。固定版结论由机器码、APS2 重定位与字段布局相互吻合支持，GDC 文案只提供公开背景。

### 2.2 仅渲染剔除与完全独立路径的反例判定

| 候选解释 | 本轮检查 | 判定 |
|---|---|---|
| Level PVS 只在查询后清渲染候选 | 基线已证它覆盖子关卡加载/显示意图并写入引擎对象。本轮 `LevelPVSCullingCount` 六个引用全部是报告标签或字段读取，不能支持一条独立的纯渲染实现 | 同版反例未找到 |
| 有一条与 OpenWorld 流送无关的平行实现 | 同版 `LevelPVSEnabledLayers`、查询后的隐藏/卸载集合、覆盖字段与 `bShouldBeLoaded`/`bShouldBeVisible` 提交链已经在同一实现中闭合。原始搜索另未给出独立入口 | 同版反例未找到 |
| 禁用层、并行参数或 pending 数组解释了另一条路径 | 逐项反查分别得到静态名单、配置线索和容器生命周期。它们没有形成绕过上述闭环的新 PVS→流送链 | 候选被限定，未形成反例 |
| 全部 PVS 在任何引擎中都只服务渲染 | GR 当前源码已有 HLOD warmup 与角色更新跳过两个非渲染消费者 | “所有 PVS 仅渲染”的普遍说法被 GR 反例否定 |
| GR 的非渲染复用可充当 DFM 独立流送证据 | 两条 GR 调用均不修改 WorldPartition Cell 或关卡包请求。GR 也缺少 DFM 的 `AAssetsStreamer` 同套字段 | 只能作边界对照 |

## 3　禁用预载层的配置字段与消费者反查

SDK 将 `UOpenWorldStreamingSettings.SecondaryWorldPreloadDisabledLayers` 定义为 `TArray<FName>`，对象偏移 `+0x178`，Num/Max 位于 `+0x180/+0x184`，`LevelPVSEnabledLayers` 位于 `+0x208`。`verify_pvs.py` 读取同版 SDK、ELF 与 `taint_settings.py` 的传播结果，核对 getter `0xFE5446C` 的单条尾跳 `b 0x11516DC0`。

- 索引到 getter 的直接 `bl` 有 26 个站点、20 个唯一 owner。到返回助手 `0x11516DC0` 的直接 `bl` 另有 4 个站点、4 个 owner。
- 从这些入口对返回的 `x0` 做过程间寄存器、栈槽与参数传播，覆盖 39 个抽象状态、36 个函数、27 条边，其中 18 个函数带污点。对目标数组 `+0x178` 与 Num `+0x180` 的命中为 0。
- 同一跟踪器能命中其它 settings 字段，作为阳性对照。`+0x19B` 命中 `0x923C530 ldrb`，`+0x1F0` 命中 `0x923C550`，`+0x1F1` 命中 `0x923C6B4`。`+0x280` 命中 `0x9297D54 ldrb`，`+0x1BC` 在 `0x92BECE0/EE88/EED4` 三条读取中出现。结果排除了“跟踪器对所有偏移都返回空”的解释。

配置侧可精确复算两份名单。

| 配置 | `SecondaryWorldPreloadDisabledLayers` | `LevelPVSEnabledLayers` | 精确字符串交集 |
|---|---|---|---:|
| 普通配置 L47–54 | 8 项，含 `PrecomputedVisibility`、`LevelPrecomputedVisibility`、`Batch_PrecomputedVisibility`、`Batch_PrecomputedVisibility_LLQ` 等 | L161–181 共 21 项，均为批处理或交互相关层 | `[]` |
| HD L19–26 | 同 8 项 | L113–120 共 8 项，为 Big/Mid/Small MeshGroup、Landmark、Room 与三类 PhysicsProxy | `[]` |

普通配置 L131–133 把 `Batch_PrecomputedVisibility`、`Batch_PrecomputedVisibility_LLQ`、`LevelPrecomputedVisibility` 定义为流送层，均为 Priority 30000、LoadDistances 1600。名单交集为空说明 PVS 允许层没有逐字出现在副世界预载禁用名单中。它不能证明这些禁用层在任何运行时条件下都已完全排除，也不能从名字推断 LLQ 对应哪一个位图格式。

**边界。** 有限线性数据流只能说明已追踪的原生 getter 返回流未直接读取该字段。字段仍可作为 UObject 反射成员由配置加载，按名访问、虚调用或更远间接传播未被数学排除。有效运行时设置值、禁用层是否跳过某次预载以及地图层分布均缺外部证据。

## 4　首次预载原因　`EOpenWorldPreloadReason`

同版 SDK L430–436 定义 `None=0`、`SecondaryWorldPreload=1`、`DistancePreload=2`，并把 `UOpenWorldStreamingLevel` 的 `+0x14A` 命名为 `bDisabled`。相邻字节 `+0x215` 位于未展开的 `Pad_0x1A0[0x80]` 范围，SDK 没有给出该字节的具名成员。`verify_pvs.py` 对 7 个函数、42 条指令的定向检查显示该字节的读写行为与预载原因枚举一致。

| 路径 | 决定性指令 | 行为 |
|---|---|---|
| 次世界预载写 1 | `0x923CE58 mov w17,1`，`0x923CEFC strb w17,[x20,+0x215]` | 写入 `SecondaryWorldPreload` |
| 条件禁用 | `0x923CF00/04` 读 `[x8,+0x34]` 并判断，`0x923CF54 strb w17,[x20,+0x14A]` | 满足条件时写 `bDisabled=1` |
| 3D 距离预载 | `0x92C07E0` 读 `+0x215`，`0x92C07E4 cbnz`，非零跳过，`0x92C07EC` 写 2 | 仅旧值 0 时记录 `DistancePreload` |
| 普通距离预载 | `0x92C441C/4420/4424/4428` 同形 | 仅旧值 0 时写 2 |
| 两个读取点 | `0x924A5A0`、`0x924B0AC` 比较 `+0x215==1`，再要求 `+0x14A==0` | 只有未禁用的次世界原因进入后续分支，其中一条到 `0x924B1A4` |
| 复位 | `0x9250554–570` 无条件清 `+0x215`，旧值为 1 时取 `[x22+0x128]`、清 `+0x14A`、以 `w1=0` 调 `0x924A788` | 清除原因并撤销对应的次世界禁用状态 |

镜像另有三个小访问函数。`0x936D5E8` 读 `+0x215` 返回，`0x936D5F0` 比较是否等于 1，`0x936D600` 写 `+0x215`。`0x936D5DC` 只是相邻前一函数的 `ret`，早期草稿把它命名为 `ResetConsiderCulledState` 缺少依据，已撤回。基线已证的 `+0x214 bConsiderCulled` 与该字节相邻，相关访问位于 `0x936D5D8/5E0`，须按实际指令分别核对，不能混为同一字段。

**意义与边界。** 次世界路径先写入 1，距离路径只在空值时写 2，因此后到的距离原因不会覆盖首次记录。这能保留请求来源，避免同一关卡的次世界属性被后来的距离扫描冲掉。复位只在旧原因为 1 时额外撤销 `bDisabled`。本地证据未给出 `0x924A788` 的完整下游副作用、某张地图的原因分布或读清后实际预载结果。

## 5　异步装载失败与清理

基线已经列出八种流送状态与失败可被直接完成的事实。本轮沿三条同版函数补出失败写入 2、完成扫描再次确认、清理移出并复位状态的具体指令。

| 阶段 | 函数与关键位置 | 实际动作 |
|---|---|---|
| 异步装载主体 | `0x10FDCC8C`，大小 `0xe40` | 读 `+0xB8`，若已是 2 则 `0x10FDD734` 返回 0，不重复改写 |
| 目标冲突失败 | `0x10FDCEE0–CEE8` | `mov w8,2` 后写 `+0xB8`，格式串 `0x33A3EE0` 明示同一目标已被另一关卡使用，该关卡会被标为 failed to load |
| 缺包失败 | `0x10FDD570–5B4` | 使用 `0x39A723E` 的 `Couldn't find file for package %s.`，在 `0x10FDD5B0/B4` 写 2 |
| 成功进入加载 | `0x10FDD054–60` | 同一状态字节写 3，对应 Loading |
| 完成扫描 | `0x929A8F4`，大小 `0xe90` | `0x929B4C8 bl 0x92B9D50` 后于 `0x929B4CC` 重读 `+0xB8`，仍为 2 的关卡暂存，循环末逐项调 `0x929A404` |
| 失败清理 | `0x929A404`，大小 `0x4f0` | 在 state 2 分支经 `[关卡+0x10]` 的对象 `+0x90` 数组查找匹配项，移出后把被移出对象 `+0xB8` 写 0，并在 `0x929A7E0` 写 `+0x387=1` |

清理分支的查找指令是 `0x929A618 ldr x8,[x21,+0x90]!` 与 `0x929A630 cmp x12,x20`。匹配后进入取回与移除路径，精确解码点为 `0x929A714 ldr x22,[x8,w10,uxtw 3]`、`0x929A774 strb wzr,[x22,+0xb8]` 与 `0x929A7E0 strb w9,[x19,+0x387]`。格式串 `0x2FADCA4` 为 `DISCARD %s (FailedToLoad)`。

这条路径让失败对象离开当前关卡集合、状态归零并留下内部 dirty 标记，之后具备重新考虑的入口。它没有展示每次失败都会自动重试，也没有证明重试必然成功。成功加载、资源引用释放、取消底层异步请求和最终内存回收属于另外的观察点。

## 6　`AAssetsStreamer` 两类 pending 容器的生命周期

同版 SDK 与镜像绑定给出以下对象字段。偏移只在其所属 `AAssetsStreamer` 方法族内解释，原始无类型偏移在其它类中大量碰撞。

| 偏移 | 字段 | 类型或用途 |
|---|---|---|
| `+0x508` | `CacheAssetsPath` | `TMap<FIntVector, FSoftObjectPath>` |
| `+0x558` | `CacheBatchAssetsPath` | `TMap<FIntVector, FSoftObjectPath>` |
| `+0x630` | `DeferStreamOutAssetsPath` | `TSet<FSoftObjectPath>` |
| `+0x6A0` | `PendingAsyncHandles` | `TArray<uint64>`，Num/Max 为 `+0x6A8/+0x6AC` |
| `+0x7B8` | `PendingBatchLoaders` | `TArray<TSharedPtr<FBulkDataBatchLoader>>`，Num/Max 为 `+0x7C0/+0x7C4` |
| `+0x7C8` | `bUseBatchedAssets` | `bool` |

### 6.1 `PendingAsyncHandles` 只清逻辑长度

`0x92C81F4` 大小 5268，有两处向 `+0x6A0` 追加 8 字节元素。两处都先调用 `0x876D3B8` 取得返回寄存器中的句柄或指针，再在 `0x92C8A58–A84` 与 `0x92C9228–9258` 读 Num/Max、扩容并写入。具体 API 名称未由本机材料唯一确定。

重置路径为 `0x92CA758`，大小 552，直接 caller 为 `0x9211BD0`。它先计算两组计数差，`[+0x470]−[+0x49C]` 与 `[+0x4C0]−[+0x4EC]`，用 `cmp w20,w21` 比较，不等时经 `0x92CA860` 跳过清零。相等时才检查 `+0x6AC` 的符号位，非负时 `str wzr,[x19,+0x6A8]` 只写 Num，负值分支对 `+0x6A0` 调通用重置 `0x1108F4C0`。这条路径未遍历 Data，未逐项等待、取消或释放 uint64 句柄。

### 6.2 `PendingBatchLoaders` 会释放共享引用

模式更新函数 `0x92C5580` 在 `0x92C5608–561C` 比较并写 `+0x7C8`，值改变即调 `0x92C5408` flush。flush 先调 `0x92C50C0` 清查询状态，读取 `+0x7C0`，非零时使用 UTF-16LE 格式串 `0x302E492` 打印 `Flush clearing %d pending batch loaders of %s`，随后以 `w1=0` 调 `0x92C51E8` 处理 `+0x7B8`。

`0x92C51E8` 大小 196，唯一直接 caller 是 `0x92C5574`。它遍历 `TArray<TSharedPtr<FBulkDataBatchLoader>>`，从每项 `[x22,+8]` 取控制块，用 `0x92C5224–2C` 的 `ldaxr/stlxr` 原子减强引用。归零时 `0x92C5248 blr x8` 走控制块虚析构，再减弱引用并经 `0x92C526C blr x8` 调另一释放槽，最后 `0x92C527C` 清 Num。批量追加函数为 `0x92C5934`，大小 6112，caller 为 `0x92FE894`、`0x936FE78`，在 `0x92C5C18` 以 16 字节写入一个 `TSharedPtr`。

同组诊断串包括 `ActualRequestCount %d != InOriginAssetToBatchInfo.Num() %d, File missing, Perhaps out of gameplay area`、`LoadedObject is null %s, File missing, Perhaps out of gameplay area` 与 `LoadedObject is not UStreamingLayerBatchAssets %s`。它们支持批量请求存在数量、空对象和类型校验，不能推出所有异步失败都会回退到普通路径或重试成功。

**边界。** 两类容器表现不同。`PendingAsyncHandles` 的清零只释放逻辑长度，后台任务是否完成、取消或失败要由外部句柄所有者负责，相关调用未在本组指令中出现。`PendingBatchLoaders` 在 flush 时确实逐项释放 `TSharedPtr` 引用并可能触发析构。两者都不证明关卡的最终资源已经回收。早期草稿把原始偏移命中数当作全 ELF 唯一性，现已撤回，只保留有类型的自指针访存结论。

## 7　统计字段与 PVS 全局量

### 7.1 `LevelPVSCullingCount` 的六个引用

同版 ELF 六处 `LevelPVSCullingCount` 引用全部指向同一 UTF-16 宽串 `0x34359C0`。

| 函数 owner | 引用站点 | 实际角色 |
|---|---|---|
| `0x925F7BC` | `0x925FA78` | 复制标签到临时缓冲，报告序列化 |
| `0x92632FC` | `0x9263690` | 同上 |
| `0x9268A4C` | `0x9268C80` | 同上 |
| `0x926CAA8` | `0x926CD04` | 同上 |
| `0x9273064` | `0x92732F4` | 同上 |
| `0x9271D6C` | `0x9271ED8` | 按 UTF-16 名称逐项比较，命中后读取输出字段 |

前五处在引用后各用 `ldp q0,q1`、`ldur q2,[...,0x1a]`、`stp`、`stur` 复制 42 字节到临时缓冲。它们属于字段名的复制，与六次计数增加无关。

第六处 `0x9271D6C` 是统计报告字段分派。`0x9271ED8/1EDC` 形成宽串地址，`0x9271EE4–1EF4` 以 `ldrh/subs/cbnz` 比较，命中后在 `0x9271EF8` 跳到 `0x9272E94`。该处执行 `ldr s0,[x19,+0x24]`，随后 `0x9272E8C ucvtf s0,s0` 转为浮点返回。`+0x24` 即十进制 36，与基线 L908–910 报告输出记录中的 `LevelPVSCullingCount` 字段吻合。这证明它是字段读取面，计数器生产者仍未定位。

### 7.2 两个全局计数及求和使用

APS2 `R_AARCH64_RELATIVE` 重定位把描述表绑定到两个 BSS 值。

| 统计名称 | 名称串地址 | 值地址 | 类型 |
|---|---|---:|---|
| `GNumPVSCulledInvisibleLevels` | `0x16F0FA0` | `0x1F6A902C` | `int32`，类型串 `0x1B2F836` |
| `GNumPVSCulledUnloadedLevels` | `0x1BD0B29` | `0x1F6A9030` | `int32` |

对应的六个重定位项为 `0x1BD6B528→0x16F0FA0`、`0x1BD6B530→0x1F6A902C`、`0x1BD6B538→0x1B2F836`、`0x1BD6B540→0x1BD0B29`、`0x1BD6B548→0x1F6A9030`、`0x1BD6B550→0x1B2F836`。

`verify_pvs.py` 扫描可执行 PT_LOAD，范围从文件偏移与虚拟地址 0 起，文件大小 464,178,992 B。共解码 5,994,116 条 ADRP，其中 480 个站点、86 个 owner 指向目标页 `0x1F6A9000`。对每个 owner 作线性绝对地址跟踪后，两个精确值的直接读取只有两处，均在 `0x92DEFF8`。

```text
0x92DFD10  ldr w10,[x10,+0x30]   ; 0x1F6A9030 GNumPVSCulledUnloadedLevels
0x92DFD1C  ldr w9, [x9, +0x2c]   ; 0x1F6A902C GNumPVSCulledInvisibleLevels
0x92DFD2C  add w9,w10,w9
0x92DFD34  stp w8,w9,[x12,+0x20] ; +0x20 写 w8，+0x24 写两者之和
```

该 86 个 owner 的直接线性跟踪未发现对两个精确地址的 `STR/STP`。基线 L907–912 已指出这两个量位于 Profiler 全局记录、求和写入报告输出，旁边图元计数 `0x1F6A9024/9028` 未进入该和。本轮把页扫描范围、站点数、唯一读取点与写入缺失量化为 `verify_pvs.json.pvs_global_counters`。

**边界。** 两个全局量可能由统计宏、封装函数、指针传递或其它间接方式更新，本轮未定位写入者、清零时机或更新频率。输出字段之和不能直接当成当前隐藏/卸载集合大小、实际卸载包数、释放字节数或单关卡收益。`LevelPVSCullingCount` 的 `+0x24` 读取也不能证明其上游更新者。

## 8　配置面、离线聚类与调度线索

### 8.1 两套并行参数名称

SDK `FStreamingLevelInfo` 的 `LevelStreamingParallelNum` 位于 `+4`，`StreamingUpdateDistance` 位于 `+8`。同版两份 OpenWorld 配置的默认六档都给出下表结果。HD 另有一条 `DefaultUHDLevelIndexInfo`，L3，Parallel 5、Distance 1600、`DisabledLayers=[""]`。

| 配置来源 | 行 | 六档 Parallel | StreamingUpdateDistance |
|---|---|---|---:|
| `DefaultOpenWorldSettings.ini` | L29–34 | `[5,5,5,3,3,3]` | 每档 1600 |
| `DefaultOpenWorldSettings_HD.ini` | L4–9 | `[5,5,5,3,3,3]` | 每档 1600 |

基线 L443–456 已证该字段随画质档位读取，同一记录也携带禁用层与更新距离。现有流送读取位置未把它当成“本帧最多同时显示多少关卡”的执行上限。

PerfGear 语料中出现另一个名字 `StreamingParallelNum`，其 `ConsoleName` 为 `Openworld.StreamingParallelNum`。`recompute_config.py` 扫到六个文件。

| 文件 | 行 | ParamGroup | 六档值 | Help |
|---|---:|---|---|---|
| `AndroidDFMPerfGearSettings.json` | 945 | `OpenWorld` | 全部 `"5"` | 跑图时同时加载子关卡数量的最大值 |
| `ConsoleHDDFMPerfGearSettings.json` | 1308 | `StreamingQuality` | 全部 `"5"` | 空 |
| `DFMPerfGearSettings.json` | 770 | `OpenWorld` | 前五档 `"5"`，Level6 `""` | 空 |
| `HDDFMPerfGearSettings.json` | 1063 | `StreamingQuality` | 全部 `"5"` | 空 |
| `IOSDFMPerfGearSettings.json` | 944 | `OpenWorld` | 全部 `"5"` | 与 Android 相同 |
| `WindowsDFMPerfGearSettings.json` | 975 | `OpenWorld` | 全部 `"5"` | 空 |

六行同时把 `bEditOnly`、`bPIEOnly`、`bRuntimeOnly` 写为真，说明单个布尔标签的语义不足以判定生效阶段。原始 ELF 文本命中反射字段 `LevelStreamingParallelNum`，地址 `0x16F17BD`，未命中完整 `Openworld.StreamingParallelNum`。`render cvar StreamingParallelNum --only register` 的 total 为 0。当前证据只把它列为配置意图，没有证明该 CVar 的注册或绑定、有效运行时值、扫描输入及并发加载上限的执行点。

### 8.2 编辑器聚类参数与公开方法叙述

脚本重新解析同版两份编辑器配置。非 HD 默认节是 `OpenWorldBuild.OpenWorldBatchBuildSettings`，其中三类参数如下。

| 配置 | 关键静态值 |
|---|---|
| 非 HD `GridBuildSetting` L318 | `bUseVisibilityData=False`、`bUseTwoPhaseClustering=False`、`MinVisibilityClusterSize=2`、Block/Cell 相似度均 `0.30`、加权剔除距离分位 `0.95`、`bAutoMarkVirtualBatchByVisibility=True`、`MaxClusterDiameter=12800`、`MinClusterInstanceNum=2` |
| 非 HD `SpatialPrecomputedVisibilityBuildSetting` L331 | 相似阈值 `0.95`、Range `2400`、BlockSize `51200`、SizeLimit `64`、VisibilityBlockSize `3200`、Scale 10、NumClustersPerChunk `16`、Cell `200/250`、Mapping `3200`、`bLoadExternal=False` |
| 非 HD `PVBClusterBuildSetting` L334 | `PathSampleCount=200`、`bUseObjectVisibilityStatsConstraints=True`、`ObjectVisibilitySameClusterThreshold=0.30`、`ObjectVisibilityMinSplitClusterSize=2` |
| 非 HD 命名覆盖 | `Dam_Iris_Long3` L405 `bRunObjectVisibilityCollector=True`、L406 Spatial `bLoadExternal=True`。`Crest` L410 `bConsiderBatchPVSCulling=False`、`bLoadExternal=True`，L411 Spatial `bLoadExternal=True` |

非 HD 配置中四类赋值共出现 `GridBuildSetting` 2 次、`PVBClusterBuildSetting` 1 次、`PrecomputedVisibilityBuildSetting` 45 次、`SpatialPrecomputedVisibilityBuildSetting` 3 次。`PVBClusterBuildSetting` 与 `VisibilityOptimizationSetting` 的存在只说明同版客户端包携带这些编辑器配置文本。

HD 配置的词面结果不同。`PVBClusterBuildSetting`、`VisibilityOptimizationSetting`、`bUseVisibilityData`、`bUseTwoPhaseClustering`、`bAutoMarkVirtualBatchByVisibility` 五项各为 0 次。`bRunObjectVisibilityCollector` 只有 3 次，位于 L396、L399、L402，所在节分别是 `OpenWorldBatchBuildSettings~BombDefusal_Mansion`、`~BombDefusal_Dock`、`~BombDefusal_Watch`，三行均为 False。HD 默认 `GridBuildSetting` L5 仍有 `MaxClusterDiameter=6400`、`MinClusterInstanceNum=2`、`ClusterDiameterByLODDistanceFactor=1`，L146 `Skyline` 与 L161 `Mogadishu` 把 `MinClusterInstanceNum` 写为 5。HD 赋值计数为 Grid 3、PrecomputedVisibility 39、Spatial 3。

词面缺失可能来自继承默认节、代码初值或另一套构建入口。它不能推出 HD 运行时不加载 PVB 位图，也不能推出 HD 构建从不使用 Grid 或可见性聚类。参数名也不能直接对应到公开材料中的 Ward 链、评分公式或包重写实现。

本机 GDC 二次整理 L165–197 给出一条公开叙述。

1. L165 称从 PVS 反推不可见组件，再判断整组组件是否可安全卸载。
2. L173 把不可见 Cell 合并压缩为 Block。
3. L174 对同隐同现组件使用贪心 Ward 链聚类。
4. L175 把同簇组件归并成候选子关卡。
5. L176 对候选评分并拆出离群大件，迭代平衡子关卡总数与卸载收益。

其对比表与算术降幅如下。降幅按 `(后值−前值)/前值` 复算。

| 指标 | 表列前值 | 表列后值 | 算术变化 |
|---|---:|---:|---:|
| DrawCall | 210 | 210 | 0% |
| Component | 4,968 | 3,179 | −36.01% |
| Mesh | 1,318 | 802 | −39.15% |
| Texture | 455 | 341 | −25.05% |
| 已加载关卡 | 802 | 489 | −39.03% |

L197 把收益概括为已加载子关卡减少约 39%，组件与 Mesh 降幅接近 40%。表中已加载关卡与 Mesh 的算术符合该概括，组件按表值为 36.01%。材料是公开分享的二次整理，未含原始幻灯片、讲者工程、地图名、测量条件与时间窗口，本文不把该表写成 DFM 同版实测，也不把它与某一客户端二进制配置等同。

### 8.3 阶段显隐延迟配置线索

基线 L572–578 已给出一般性等待规则。设下降请求时间戳为 t、采用延迟为 D，t 与 D 为正时，加载和显示分别在 `0x92BAD78–94`、`0x92BADF0–E0C` 检查 `now−t>D`。任一项非正时可越过等待，`bImmediate` 可把新时间戳置 0。延迟来源 `0x9249A60–0x9249AA4` 优先采用非负的 `OpenWorld.HidingDelaySeconds`，镜像槽 `0x1F01CDA8` 初值 −1，负值回退到 `Context.HidingDelaySeconds`。`QualityHidingDelay` 可按质量下标取值。基线举出的严格边界是 t=10、D=0.5 时，10.500 仍等待，10.625 已可通过。

本轮把同版两份配置中显式写出的延迟值纳入复算。

| 文件、行 | 节 | 阶段与字段 | 值 |
|---|---|---|---|
| 普通 L254 | 默认 OpenWorldStreamingSettings | `DefaultStageSettings` `PLANE`，`QualityHidingDelay` | `0.000000` |
| 普通 L255 | 默认节 | `DefaultStageSettings` `JET`，`QualityHidingDelay` | `0.000000` |
| HD L935 | `OpenWorldStreamingSettings~Colosseum` | `OverrideStageSettings` `HLOD`，`ExecConsoleVariables` 中 `OpenWorld.HidingDelaySeconds` | `50,50,50,0,50,50` |
| HD L1065 | `OpenWorldStreamingSettings~Mogadishu` | `OverrideStageSettings` `HLOD`，同一变量 | `50` |
| HD L1121 | 同属 `~Mogadishu` | `OverrideStageSettings` `CUTSCENE`，同一变量 | `50` |

普通配置没有 `OpenWorld.HidingDelaySeconds` 文本。HD 配置没有显式非空的 `QualityHidingDelay=(...)`，并出现上述三处 HLOD 或 CUTSCENE 阶段控制台变量覆盖。它们属于通用 OpenWorld 阶段的显隐延迟配置线索。阶段列表如何激活、六档值或单值如何对应画质、该 CVar 是否在本版注册以及它是否作用于 PVS 卸载等待，都未在本轮证明。把它称为“PVS 专属卸载迟滞”会越过证据。

## 9　邻接预取与卸载迟滞的反查

用户专题要求追查 PVS 邻接预取、位集合和迟滞。本轮分别从知识库、同版头文件与 ELF 原始字节检索，并追到通用距离预载与延迟路径。

- 原问与扩问的真源检查包括 `ask 'PVS 邻接预取' --deep --term AdjacentPreload --term NeighborPreload --term PreloadNeighbor --term Hysteresis`，结果为 `miss | explicit source check`。浅层词形 lead 只出现 `IdleFootholdLengthHysteresis`、`SpinFlipHysteresis`、音频 HRTF 等无关对象。
- `ask 'PVS 卸载迟滞' --deep --term HidingDelaySeconds --term QualityHidingDelay --term Hysteresis` 只命中通用 `OpenWorldStreaming.hpp#L856 HidingDelaySeconds`、两份 OpenWorld 配置和无关 Hysteresis 词形。`ward` 检索还命中了 Forward 等单词中的片段，已作为词形误命中排除。
- 同版三个 OpenWorld SDK 包头未给出 neighbor、adjacency、predict 或 proprefetch 字段。可用成员包括 `EOpenWorldPreloadReason`、`PreloadDistances`、`SecondaryWorldPreloadDisabledLayers`、`HidingDelaySeconds` 与 `QualityHidingDelay`。
- ELF 原始字节对 `AdjacentPreload`、`NeighborPreload`、`PreloadNeighbor`、`PVSPreload`、`PreloadAdjacent`、`LevelPVSPreload`、`UnloadDelay` 的 ASCII 与 UTF-16 搜索均为 0。`PreloadLevel` 等通用词存在，尚未建立与 PVS 邻接关系的调用链。
- 基线 L482–502 已把 `PreloadDistances` 追到距离查询盒，P 是 3D 预载查询半宽，和邻接图或“下一组待加载关卡”无关。第 4 节的首次原因保留、第 8.3 节的 `now−t>D` 是当前能静态确认的两种保守机制。

因此，本地材料支持“通用距离预载、PVS 驱动的隐藏/卸载覆盖、按时间和重要性等待”。没有找到一条可称为“PVS 邻接预取缓存”或“PVS 专用卸载迟滞”的实现。这个否定结论限于已列词形、同版开放字段和原始字节，不能替代运行时可观测的完整行为证明。

## 10　调度、优先级与并发配置的合并结论

基线与本轮证据可以合并成一张调度视图。

| 机制 | 已有证据 | 尚未证明 |
|---|---|---|
| 目标合并与撤销 | 三路待提交目标，目标回到当前值可清对应标志，全部清才可从 Marked 移除 | 实局中撤销比例 |
| 重要性与 Priority | 实际可见且转向隐藏/取消加载者可优先，之后比较层 Importance 与 Priority，同值看 AssetProgress | 各图各阶段真实队列分布 |
| 重要性等待上限 | `OpenWorld.ShowingImportanceTimeLimit` 镜像 60 秒，超时关闭门槛，针对连续非空 Pending 批次 | 某次加载实际等待 60 秒 |
| 隐藏等待 | `now−t>D`，D 来自全局或阶段质量值 | 阶段覆盖在运行时的最终 CVar 与触发频率 |
| 调度输入 | OpenWorld `LevelStreamingParallelNum` 六档配置与 PerfGear `StreamingParallelNum` 六文件 | 两者运行时绑定或限流执行点 |
| 异步资产路径 | `PendingAsyncHandles` 逻辑清零，`PendingBatchLoaders` 引用释放 | 底层任务完成/取消与资源回收量 |

优先级与并发上限属于不同层。Importance、Priority、AssetProgress 决定某些正向请求或下降请求的排队次序，静态配置里的 ParallelNum 只说明可能存在并发限制意图。现有证据未把 PerfGear Help 文案绑定到某个调度函数或线程池上限。

## 11　GR 5.5.4 当前源码对照与可证伪验证方案

GR 对照材料是当前工作区源码，版本 5.5.4、CL 1374017、分支 `++GR+DevTest`。`verify_pvs.py` 断言 10 个文件中 40 条源码行并记录完整哈希。GR 用来检验“PVS 是否只服务渲染”这一普遍命题，不能作为 DFM 安卓二进制证据。

### 11.1 WorldPartition 的 PVS 数据块按自身包围盒流送

`APrecomputedVisibilityCellBucketSetActor` 是持有预计算可见性数据的 WorldPartition Actor。`PrecomputedVisibilityCellBucketSetActor.cpp` L101–164 `Serialize` 存取 Cell Bucket，L176–200 在编辑器准备 grid 定义，L362–368 `GetStreamingBounds` 返回 PVS 数据盒自身边界。L436–438 的 `IsRuntimeRelevant` 只看 `!ForceNonSpatiallyLoaded`，`WorldPartitionStreamingGeneration.cpp` L819 与 L896 用该谓词筛选 ActorDesc。

由此得到的边界是，PVS 数据块作为 Actor 按自己的空间范围被加载，`IsRuntimeRelevant` 决定该 Actor 自身是否参与运行时注册。这条路径未把某个 PVS 查询结果写回其它 Cell 的加载计划。

### 11.2 两套 PVS 与三个消费面

GR 的普通 UE PVS 由 `FPrecomputedVisibilityHandler::UpdateScene` 在 `Level.cpp` L313–318 调 `Scene->SetPrecomputedVisibility(this)`。项目自研网格 PVS 的 `ULevel::SetPVSViewCachedData_RenderThread` 在 L4101–4160 于渲染线程打包解析视图并入 `RenderToGamePVSQueue`，`UpdateCurrentPvsViewData_GameThread` 在 L4288–4331 经 L4299 出队，帧龄达到 `MAX_DELAY_PVS_FRAME_NUMBER=10` 时把数据标为无效，`LevelTick.cpp` L1991 每帧入口调用该更新。这些仍属于视图数据准备与缓存。

`IsVisibleToCurrentViewByPVS` 的非定义消费者分为三面。

| 消费面 | 源码定位 | 实际影响 |
|---|---|---|
| 普通渲染候选 | `SceneVisibility.cpp` L3930、L4891，`NaniteVisibility.cpp` L338、L342 | 清图元或 HLOD 的可见候选 |
| HLOD VT/Nanite warmup | `HLODRuntimeSubsystem.cpp` L727–752 | `wp.Runtime.HLOD.WarmupEnablePVS` 默认 false，开启时不可见 HLOD 可跳过 VT/Nanite 预热请求 |
| 角色更新跳过 | `S1GameCharacterSkipUpdateSubSystem.cpp` L269–284、L156–179 | `p.SkipUpdateSubSystem.EnablePVS` 默认 true，在视锥命中后再用 PVS 判可见，并修改 `bSkipUpdateChildComponentTransform`、`bSkipSmoothClientPosition` |

HLOD 预热与角色更新复用证明 PVS 结果能影响渲染准备以外的 CPU 工作。但是，这两条调用均未修改关卡包请求、WorldPartition Cell 状态、`bShouldBeLoaded` 或 `bShouldBeVisible`。`WorldComposition.cpp` L916–917 的加载/显示目标写入与 `LevelStreaming.cpp` 的流送状态更新也没有直接 PVS bridge 符号命中。GR 也不能提供 DFM 的 `AAssetsStreamer` 或 `ALevelPrecomputedVisibilityAssetsStreamer` 同套实现。

### 11.3 可证伪验证方案

状态为 **未运行，`not_run`**。方案要求在同一地图、相机路径、帧区间、包缓存与 WorldPartition 流送源下，同时记录下列信号。

1. 普通 PVS handler 切换、`PVSCullPrimitive/PVSCullHLODPrimitive` 决策、L4159 入队与 L4299 出队的解析数据及有效性。
2. WorldPartition Cell 状态、包加载与卸载请求。
3. HLOD VT/Nanite warmup 准备请求。
4. 角色的 `bSkipUpdateChildComponentTransform` 与 `bSkipSmoothClientPosition`。

扰动分别施加合法全可见 PVS、合法全隐藏 PVS、无效或空 PVS，并独立切换 `wp.Runtime.HLOD.WarmupEnablePVS` 与 `p.SkipUpdateSubSystem.EnablePVS`。预测结果为渲染候选、受开关控制的 HLOD 预热请求与角色跳过标志随 PVS 内容和开关变化，WorldPartition Cell/包加载计划不因单改 PVS 内容而改变。

可证伪条件是，在隔离其它变量后，只要 PVS 内容扰动能够稳定、可重复地改变 WorldPartition Cell 状态或包加载/卸载请求，现有“GR 的两条非渲染复用不驱动关卡请求”的边界即被推翻。本轮没有执行该实验。

## 12　覆盖矩阵与最小外部缺件

| 专题问题 | 本轮已核验的本地材料 | 结论与余项 |
|---|---|---|
| 离线单元、Block、簇与子关卡重组 | 基线编辑器配置与成品缺口，本轮非 HD/HD 参数复算，GDC 二次整理 | 有参数量化与公开方法叙述，缺同一构建的对象统计、前后映射、Level Block 与最终包清单 |
| 视点、块、ID 字典与位集合 | 基线同版静态指令与合成边界 | 已证普通及 Spatial 查询、位集编码与下游结果，缺实局视点序列和运行命中 |
| 邻接预取 | 深度源检查、SDK 三头文件、ELF ASCII/UTF-16 原字节、基线 `PreloadDistances` | 未找到 PVS 邻接缓存，只有通用距离盒预载，运行时未测 |
| 优先级与并发调度 | 基线 Importance/Priority/AssetProgress，本轮两套 ParallelNum 与六 PerfGear 文件 | 队列规则已证，PerfGear 到 CVar/限流函数的绑定和实际并发缺证 |
| 加载、显示、隐藏、卸载状态 | 基线八状态与提交回查，本轮异步失败移出复位 | 静态状态机完整度提高，实局驻留、共享引用与实际释放量未测 |
| 失败、取消与异步回收 | 本轮失败写 2、完成扫描、状态归零、dirty、两类 pending 生命周期 | 底层任务回调和每句柄映射未定位，不宣称自动重试或释放 |
| PVS 写入到流送读取 | 基线隐藏/卸载集合、覆盖字段、三路目标、引擎对象与回查 | 同版闭环已证，具体地图触发条件与收益缺证 |
| 仅渲染或独立路径反例 | 基线、本轮统计面与禁用层/预载/容器反查、GR 十文件 | DFM 同版未找到反例。GR 只证 PVS 可非渲染复用，不能充当 DFM 流送反例 |
| GPU 细粒度剔除 | 基线历史帧与独立专题边界 | 另有专题。15 帧版本未知不能证明本版 PVS/GPU 执行，本轮不扩写 |

余项的最小外部缺件按问题逐条列出。

1. **`AAssetsStreamer` 异步底层。** 需要句柄创建函数 `0x876D3B8` 的符号或源码、任务完成/取消/失败回调、句柄到资产进度计数映射，以及运行时的数组长度和释放量。当前只能区分清零 Num 与释放 `TSharedPtr`。
2. **统计生产端。** 需要 `LevelPVSCullingCount` 输出记录 `+0x24` 的真实更新者，以及两个 `GNumPVSCulled*` 的写入、清零与采样时机。最小补件是带符号的调试构建、统计宏定义或同时间窗的报告与集合读数。
3. **禁用预载层动态访问。** 需要设置对象完整反射元数据、按名查找调用或虚分派证据、运行时有效名单，以及禁用层实际跳过预载的日志。静态名单交集与有限 taint 只能限定结论。
4. **首次预载原因的接收端。** 需要 `0x924A788` 完整副作用、调用后的子关卡/资产动作以及运行时 reason 分布。当前已证原因字节的保留、读取条件与复位。
5. **并行配置绑定。** 需要 `Openworld.StreamingParallelNum` 的 CVar 注册或替代读取点、PerfGear 应用到运行对象的记录，以及实际并行限制执行函数。当前只证两套名字与静态值。
6. **HD 阶段延迟与编辑器构建。** 需要 `ExecConsoleVariables` 到有效 CVar 的运行绑定、HD PC 构建端代码或日志、继承合并后的有效参数、Cook 产物与聚类执行记录。当前只证配置文本和非 HD 客户端随包携带的编辑器字段。
7. **GDC 公开材料原件。** 需要原始幻灯片或报告、讲者工程或算法说明、地图名、硬件/画质档、统计时间窗口，以及 DrawCall、Component、Mesh、Texture、Loaded levels 的采样口径。
8. **DFM 同版地图与运行证据。** 需要同一地图的成品 Level Block、ID 到包名/路径映射、重组前后组件到子关卡归属、最终 Cook 清单、实局请求与状态日志，以及同时包含 CPU/GPU/内存与包引用的 trace。现有历史抓帧版本未知，不能补此缺口。
9. **GR 扰动实测。** 需要执行第 11.3 节的 PVS 内容扰动和两开关独立切换。当前状态 `not_run`，GR 结论仅为当前源码静态对照。

这些余项均需要包外源码/符号、运行时采集或未随本机材料提供的地图产物。继续在现有 ELF 上换关键词会重复已经完成的静态覆盖，不能把未查或单次 miss 当作缺口证据。

## 13　复算入口、结果指纹与勘误

固定 Python 为 `E:\dfm_analysis\.venv\Scripts\python.exe`。在 PowerShell 中可运行以下三条只读分析命令，输出分别写回任务目录。

```powershell
$python = 'E:\dfm_analysis\.venv\Scripts\python.exe'
$pvs = 'D:\GR_DevTest\.planning\2026-12-30-dfm-15\PVS'
& $python -B -X utf8 "$pvs\verify_pvs.py"
& $python -B -X utf8 "$pvs\recompute_config.py"
& $python -B -X utf8 'D:\GR_DevTest\.planning\2026-12-29-dfm-six-studies\06\run_checks.py'
```

| 脚本或结果 | 大小 | SHA-256 | 实际结果 |
|---|---:|---|---|
| `verify_pvs.py` | 43,790 B | `9eda53dd1521b996f058bb5a630ba9a85d5b3d979f1718037d71567d3034e82d` | 退出码 0，最终复跑 6.80 秒，此前一次 7.54 秒 |
| `verify_pvs.json` | 42,986 B | `315b5d199dd2cc5421068d3f8491322e95c27cd5eaa0ef96f7f8121980df0999` | 36 函数禁用层 taint、42 条预载原因检查、36 条失败清理检查、54 条 pending 检查、统计扫描与 GR 40 行断言全部通过 |
| `recompute_config.py` | 20,682 B | `3d74c2a0e42fb80b28b39168c50f4c955923fdd5dc6144c7f7a10a6f6057b7f8` | 退出码 0，最终复跑 0.32 秒，此前一次 0.23 秒 |
| `recompute_config.json` | 120,933 B | `4a407511b265d3e8917d0d691933c88e27291c3f8b840ab550f8bb5d0c2bc658` | 两份 OpenWorld、两份编辑器、六份 PerfGear、GDC 摘录与阶段延迟断言全部通过 |
| 基线 `run_checks.py` | 既有基线脚本 | 结果指纹见基线复核包 | 全量 22 组 `PASS`、0 失败，退出码 0，最终复跑 97.17 秒，本轮早先一次 134.34 秒 |

`verify_pvs.json` 顶层包含 `identity`、`preload_disabled_layers_taint`、`async_failure_cleanup`、`preload_reason`、`assets_streamer_pending_containers`、`level_pvs_culling_count`、`pvs_global_counters`、`gr_current_source_contrast` 与 `boundary`。`recompute_config.json` 顶层包含 `settings`、`editor_settings`、`perfgear_streaming_parallel_num` 与 `gdc_public_writeup`。阶段延迟解析加入 `settings.*.hiding_delay_cvar_overrides` 与 `explicit_quality_hiding_delays`，因此配置文件结果更新为表中的新指纹。

本轮实际遇到并处理的边界如下。

- 新查询中 `ward`、`pending.deep`、`preloadreason.ask`、`asyncfail.deep`、`parallel.deep` 曾返回 miss 或 deepen。均继续转英文标识、原 SDK、原始字节、调用者/被调用者或配置文件，未用单次检索无结果直接定缺口。
- 自然语言中文标题命中有限，例如“流送异步失败”与“预载原因”浅层未直接复用。收尾同时运行原始问题与英文标识/知识卡键查询，稳定键采用卡键、文件路径和小节行号。
- SQLite 索引并发重建期间出现过一次 `database is locked`，稍后只读重试成功。未修改索引原始内容，所有写入均走知识库规定的写锁与 `finish.py`。
- PerfGear 早期表述曾写成六个文件六档全为 `"5"`。复算显示通用 `DFMPerfGearSettings.json` 的 Level6 是空串，正文与卡已纠正为五个平台文件全 5、通用文件仅 Level6 空。
- `LevelPVSCullingCount` 的 `+0x24` 读取只能定位字段消费面。早期把六个字符串引用当作计数实现或把全局量之和当实时集合大小的解读均已撤回。
- HD 编辑器配置 L396 的节名早期误写为 `Retrowar_Night`。复算确认为 `OpenWorldBatchBuildSettings~BombDefusal_Mansion`，L399/L402 对应 Dock 与 Watch。知识卡修正后经 `finish.py rendering/occlusion --verify BombDefusal_Mansion` 返回 `refreshed` 与 `evidence=unchanged`。

本报告与知识库只记录本任务新增依据。原始基线、历史报告、其它专题与公共导航保持原样。
