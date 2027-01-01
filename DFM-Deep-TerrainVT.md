# DFM 地形虚拟纹理、Clipmap 与动态更新深度分析

**地形高度由顶点着色器直接读物理图集，材质细节由像素着色器的虚拟纹理页表定位，RVT 压缩是材质页的生产环节，Clipmap 描述符是另一套可由材质采样的多环数据。** 这四条链路在本地材料里都有独立证据，证据成熟度不同。材质 VT 的查找、回退、反馈与物理槽已用 15 份历史帧做完数值复算。原生侧已追出脏页、合并、静默刷新、任务预算与 AVT 淘汰的静态分支。Clipmap 已从静态 GLES 材质库还原出真实描述符 ABI 并通过合成数值模型验证边界，尚未取得版本匹配的实机 UBO 或连续运动帧。

本文接续 [DFM 手游地形 CDLOD 如何实现](DFM-CDLOD.md)。CPU 距离选块、象限掩码、共享网格、Morph、接缝与形变入口沿用前文，不重复证明。本文集中补齐纹理侧，并给出可直接实施的完整工程方案。

## 01　证据分层与总览

| 层级 | 对象 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| 静态原生 ELF | Android 1.201.37119.49，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13` | 注册默认值、消费者 PC、分支、结构尺寸、预算与队列算法 | 该分支在真机执行、运行时 CVar 最终值、实际耗时 |
| 静态 GLES/Vulkan 程序与 PSO | 同版库与缓存 | Shader ABI、公式、排列存在、哪些材质进入本地 PSO 覆盖 | 某地图某帧一定使用该程序 |
| 配置与外部档位 | DefaultEngine、DeviceProfiles、PerfGear 等 | 项目键值、可配置组合 | 某台设备最终解析值 |
| 15 份历史 Vulkan 帧 | 烬区与攀升，版本未知 | 真实绑定、页表全 mip、物理池全图、反馈拷贝与绘后 GPU 变化 | 与静态版逐字节同构 |
| 79 帧独立 RVT 样本 | Adreno 830，版本未确认 | 物理页 ASTC 压缩由 High 档 4×4 PS 绘制完成 | 与 15 帧同批次或平均刷新率 |
| 复算模型 | float32 可执行模型、合成 Clipmap 描述符 | 公式在边界与反例上的数学后果 | 实机 UBO 数值或实机画面 |
| 工程建议 | 本文第 08 至 10 节 | 可实施架构、预算、同步与验收条件 | DFM 已如此实现 |

```text
地形源高度 ─► 高度物理图集 1024² BGRA8 ─► VS 按实例偏移直接采样
                                           └─ 缺页回退仅见设计入口，431 实例 B.z 全为 1

地形像素材质 ─► 页表/间接表/双层物理池 ─► textureGrad 采样
                  ▲                          │
                  │ 页表更新 PS              └─► 稀疏 R32_UINT 反馈
                  │                               │ 拷贝、读回、压缩
                  └──── CPU 调度 ◄───────────────┘
                           │
                           ├─► RVT 生产（历史样本走 4×4 ASTC High PS）
                           ├─► 脏区队列、静默刷新、Gather 预算、AVT 释放
                           └─► Clipmap 描述符与材质 sampler2DArray 采样
```

## 02　CDLOD 几何与高度页

### 已确认的基础

- CPU 用相机到节点 XY 矩形最近距选块，四子递归返回接管信息并写父块四象限掩码。15 帧的 431 个实绘实例、1,724 个象限决策与模型逐项吻合，提交 882,688 个三角形。
- 历史帧高度物理图为 `1024² B8G8R8A8_UNORM`、单 mip、线性过滤。本批有效网格 33×33，槽起点为 33 的倍数，最多排 31×31 槽，单图基础层约 4 MiB。
- 顶点着色器先按层过渡参数做奇数格点折叠，再夹到地图边界并同步修正 UV，最后从高度图取 R/G 解高度、B/A 解法线。解码等价于 `(256×R8 + G8 − 32768)/128`，历史帧量化步长约 7.81 mm。
- 粗高程与细分节点走不同资产入口。节点 LOD 达组件阈值 `+0x328` 时用 `+0x648` 粗资产，更细时按节点 XY 查 `+0x708` 的 `HeightmapAssets`。
- 根页和驻留节点关联物理槽。更新路径对关联项做双向链表摘挂，检查本节点、父节点与四子节点关联，并比较任务计数。`MaxFileLoadTaskCount` 与 `MaxRequestsOneFrame` 数据段初值为 2 和 1。尚未证明严格 LRU 顺序或每帧实际上传页数。
- 431 条实绘实例的 `B.z` 全部为 1。缺页时让细块采粗祖先的比例公式是可实施设计，历史样本未观测到比例小于 1 的实例。

### 高度页与材质页的边界

高度页由实例常量 `A.zw` 给出左上 texel 的归一化坐标，VS 直接采样。材质页由像素的虚拟 UV、导数、间接表与页表查得，PS 采样两张物理纹理。两者共享“分页与物理槽”概念，页格式、纹理格式、读者、失败后果和更新链路各自独立。原生 `r.VT.AVT.*` 属于虚拟纹理分配淘汰框架，现有证据不能把它直接归为 CDLOD 高度图集管理。

## 03　材质 VT 的数据模型

### 页表、间接表与编码

15 帧的 21 笔地形材质绘制全部绑定 `R16_UINT` 页表，`pu_u[3].x=1` 选择 compact 6 位编码。J1/J2/J4 为 512² 页表、10 mip，J3/P2/P3/P1/P4 为 1024²、11 mip。实测页表字语义如下。

```text
compact flag == 1
  bits  0..3   resident level r
  bits  4..9   physical tile X
  bits 10..    physical tile Y
  项为 0      空项
另一种 branch 用 8 位字段，本批消费均为 6 位分支

residentScale = 1 / (1 << r)
tileXY        = ((word >> 4) & 63, word >> 10)
physicalUV    = (tileXY*264 + frac(pageXY*residentScale)*256 + 4) / physicalSize
gradient      = pageGradient * residentScale * 256 / physicalSize
```

有效区域四叉树满足子层 `r` 不大于父层。`r` 大于当前 mip 表示祖先页回退并平铺，有效项始终满足 `r≥m`。J1/J2/J4/P1/P4 覆盖整张表，J3/P2/P3 只寻址左上 `D×D` 子树，其中 J3 为 85 项，P2/P3 为 341 项，表外内容归其他状态或陈旧数据。

间接表只有负期望层级会访问。J1/J2/J4/P1/P4 为 1×1 全零 `R32G32B32A32`，`w=0` 永不替换。J3H 为 8×8 `RGBA16`、39 项 `w=1`，P2/P3 为 16×16 `RGBA16`，`w=1` 项分别 16/16/19/21。命中时 shader 用 `v52=2^z`、`m+=z`、`off` 粒度重算页表坐标和分数部分。间接帧所有 `k=z` 顶层条目被 producer 填了 `r=z` 页，当前 PS 只到 `k≤z−1`，顶层对当前消费不可达。

### 反馈字与降采样

地形 PS 在 16×16 像素网格上判断阈值，向 `R32_UINT` 缓冲视图写请求字。主要位域如下。

```text
feedback = spatial_marker
         | (pageX & 0xfff)
         | ((pageY & 0xfff) << 12)
         | (clamp(pathMip + 1, 0, U + 1) << 24)
```

`r.vt.FeedbackFactor` 注册初值 16，三个消费者 `0x1087F870 / 0x10F701C8 / 0x1A241B04` 统一取 `d=max(F,1)`，输出 `ceil(w/d)` 与 `ceil(h/d)`。15 帧 UBO 的 stride 为 45 或 68，分别对应 `ceil(716/16)` 与 `ceil(1080/16)`，缓冲字数 `stride×ceil(h/16)` 为 4,455 或 10,132。`r.VT.FeedbackStagingType` 与反馈采样间距是不同参数，Android 根档位在 `DefaultDeviceProfiles.ini#L433` 设其值为 1，静态注册默认值为 0。

### 15 帧可执行模型结果

`vt_model.py` 按真实 GLSL 用 float32 复算采样、间接替换、页表字解码、物理 UV、梯度和反馈字。21 笔 UBO 不变量全部通过，`u[0].zw=D`、`u[2].x=U=log2D`、`u[0].y=1`、`bias=8`、两轴偏移为 0、marker 为 0、compact 为 1。

| 帧 | 反馈字数 | sentinel | direct | indirect hit | miss | 当前配置未解释的唯一值数 |
|---|---:|---:|---:|---:|---:|---:|
| J1H/L J2H/L J4H/L P1H/L P4H/L | 4455 | 0 | 3599 / 3880 / 4335 / 3701 / 4455 | 0 | 856 / 575 / 120 / 754 / 0 | 0 |
| J3H | 10132 | 885 | 558 | 7101 | 0 | 1588（212） |
| P2H / P2L | 10132 | 0 | 523 / 524 | 8229 / 8228 | 0 | 1380（181） |
| P3H / P3L | 10132 | 0 | 2019 / 2019 | 7736 / 7749 | 0 | 377（87）/ 364（83） |

主要边界复算结论如下。

- 外域 UV 先夹到 `[0,1]`，`fract(1.0)` 回绕到 texel 0。J3H mip0 的 `(0.999,0.999)` 得表项 `0x811`，与 `1.0` 的 `0x3` 不同。
- `i40=floor(f45−min(anis,cap))+bias`，只有 `i40<0` 查间接表。`cap=0` 与 `cap=2` 的差异已数值验证，cell(3,4) 扫 m 从 −20 到 −1 时可达路径 `k` 覆盖 0 到 7。
- `m>U` 时 J3H m3 与 m100 均得同一表项 `0x3`、同一物理 UV、反馈 level 被 clamp 到 4。miss 与 mip0 采样等价，仅反馈 level 不同。
- 反馈缓冲在绘制前由 `vkCmdCopyBuffer` 拷到读回缓冲，同首提交紧邻 `ALL_GRAPHICS=32768`、`SHADER_WRITE(64)→SHADER_READ(32)` 屏障。15 帧绘前源都含非平凡数据，其中 indirect 帧大量字无法由当帧表单独解释，说明反馈缓冲保留跨帧或跨 VT 状态。绘前拷贝是上一状态快照，不能当作当帧新请求已读回。
- 提交后 GPU 实际变化的仅 J3H 的 13 个字，12 个唯一值，2 direct 与 10 indirect。每个都用 float32 等向梯度算出相同 m、路径、表项、物理 UV 与反馈字。一个值重复写于索引 6364 与 6636，写入点均为各 cell 左上像素。

### 物理池

15 帧两张 ASTC 物理池全读完成，字节数、块大小与行跨度全部一致。

- 池尺寸 4224² 为 16×16 槽，5544² 为 21×21 槽。池内每槽面积一致，未见全零 ASTC 块。
- 未引用槽数量分别为 J3H 2、P2H/L 14、P3H 6、P3L 5、P4H/L 25，其余多数帧全槽被引用。未引用槽仍含非零块，说明物理池不会在失去引用时立刻清空。
- 多数帧每槽内容哈希互异。J3H p0 有 2 组同内容槽对，p1 有 3 组，其中包含 uniform 低熵槽。P3 双池均出现同内容槽对且双槽被引用，可解释为页复制、共享或低熵巧合，未定因。
- P4H/P4L 存在四组同层同槽别名。最醒目的是 mip4 槽 `(8,11)` 同时被精确层 4 的 `(35,35)` 与 `(29,36)` 引用，经祖先平铺到 mip0 覆盖 320 texel 超过容量 256。mip5 槽 `(2,12)` 经两路引用覆盖 1,280 texel 超过容量 1,024。其余两组 `(9,1)`、`(6,10)` 为精确 mip5 别名，mip0 覆盖恰为 1,024。可能为槽复用残留、表滞后或内容共享，需 producer/更新时序实测才能定因。实现方案必须用 generation 与 pin 防止该类同层别名。

## 04　原生虚拟纹理调度与动态更新

本节 PC 均为静态版 Android ELF 的只读反汇编结果。注册值来自 `cvar_defaults.json`，静态消费点来自 `native_xrefs.py` 与 `native_consumers.py`。有界 ADRP/LDR 扫描漏报不等于不存在，报告把已命中的直接证据与未定位语义分开。

### 项目与设备配置

| 来源 | 键 | 值 |
|---|---|---:|
| DefaultEngine.ini L504–505、573–574、610 | `r.Mobile.VirtualTextures` / `r.MobileCDLOD.LandscapeType` / `r.VT.TileSize` | `True` / `3` / `256` |
| AndroidEngine.ini L176–178、275、277 | `UseAuxRHI` / `ProduceLockedTilesUseLegacyPath` / `EnableLocalHeightmap` / `FlushBeforeUpdateRootHeightmap` | 0 / 1 / 0 / 1 |
| DefaultDeviceProfiles.ini L433 | Android 根档位 `r.VT.FeedbackStagingType` | 1 |
| AndroidDeviceFeature 与海外表 | `Mobile.VirtualTextures=0 / CDLOD.UseVT=0 / RenderVTDetailLayerInMainPass=1` | 每表 37 行三键成组 |
| GPUDeviceFeature 与海外表 | 三键相反组合 | 每表 3 行 |
| 原生注册 `0x1B21A82C` | `r.VT.TileSize` / `TileBorderSize` / `MaxAnisotropy` | 128 / 4 / 8 |
| PerfGear 六列 | `RVT.TileCountBias` / `MaxUploadsPerFrame` / `MaxAnisotropy` | −3,−3,−2,−1,−1,0 / 1,1,2,2,2,4 / 1,1,1,2,4,4 |

注册初值与配置覆盖分列。设备表只说明存在双路径能力，不能代替某台设备最终值。

### 脏区入口与合并

`r.Clipmap.MarkVTDirty` 的消费者在 `0x10D5B0CC`。入参 `x0=this`、`x1=key64`、`x2` 指向 12 字节值。key 为 0 或 CVar 为 0 时直接返回。非零时对 `key>>4` 计算哈希，查找 `this+184/+192/+236` 描述的开放寻址集合，节点 32 字节，含 key、12 字节记录向量与 next 链。相同 key 复用节点，新 key 调 `0x10D5B35C` 插入，命中后向节点向量追加调用方 12 字节记录，容量不足调用 `0x10386DA0` 增长。该函数是“按 VT key 去重、追加脏记录”的入口。

`r.vt.EnableCombineFlushDirtyPages` 消费者函数 `0x1114D284` 遍历 `this+19288` 指针表与 `this+19304/+19320` 脏位图。对当前对象 `x20`，`[x20+72]` 为条目数，`[x20+88]` 为 16 字节逐项数组，`[x20+96...]` 为组合描述，`[x20+64/+68]` 为总范围。

```text
if EnableCombineFlushDirtyPages == 1:
    if combinedCount > 2:
        dispatch(key, extra=[x20+76], [x20+80], descriptor=x20+104) once
    elif descriptor origin==(0,0) and descriptor extent==totalExtent:
        dispatch(..., x20+104) once
    else:
        for each of entryCount items in x20+88:
            dispatch(copy of 16B item)
else:
    same per-item loop
clear x20+96... and update dirty bitmap
```

CVar 非 1 时固定逐项提交。值为 1 时优先把大矩形或原点归零且尺寸等于全对象的 16 字节描述一次交给 `0x1114D678`，条件不满足回退逐项。helper 内对 key 取低 22 位索引 296 字节表项，核对高位 generation，收集 `+248` 对象数组并去重，再对每个对象调核心函数 `0x105BD4DC`。

### 静默刷新与立即刷新

核心函数 `0x105BD4DC` 对每个目标对象按 key 哈希查节点，节点 8 字节为 `{key, packed}`。层字段位于 packed 高 4 位，坐标经位展开后与 entry、payload 的矩形求重叠。命中且槽表有效时读取 `r.vt.EnableSilentlyFlushDirtyPages`。

| CVar | 观测到的行为 |
|---:|---|
| 1，注册默认 | 把 `key | ((packed&0xfffffff)<<32)` 追加到调用方 `x7` 延迟队列，不立即删除，不触发即时通知。容量不足调 `0x1114BDE8` |
| 0 | 收集对象 id，遍历后调 `0x1114FA20(this, global, id, 1)` 移除 entry，并调 `0xFE5E914/0xFE5E920` 走通知或事件路径 |
| 不满足 bucket/slot 条件 | packed 写入调用方 `x6` 输出数组，属于新增或保留条目 |

函数末尾 0x105BD708 再读一次 CVar，结果未用于分支。真正分流发生在 0x105BD690。把“静默刷新”理解成直接写 GPU 不准确，静态证据显示它是一个延迟收集开关。

`EnableSilentlyFlushDirtyPages` 另有三个消费者。`0x10AE8D34` 在调用 `0x10F07480` 后若值为 1 则调 `0x1114DD60(this, ctx)`。`0x1A5DAAB0` 在 `w24==1` 且值为 1 时经 thunk `0x13ACF6B0` 调同一 worker。`0x105BD690/0x105BD708` 已述。

### 每帧预算、Gather 与提交

| CVar 与注册默认 | 静态消费者与作用 |
|---|---|
| `r.VT.MaxUploadsPerFrame=2` | 二级槽指向按线程选择的二元素 int 数组。`0x10AE8CE4` 读预算并与对象 `+1136/+1180` 计数合成 `w2=max(delta,1)` 传 `0x10F07480`。`0x1114DDA4` 作为 `0x1114DD60` 每帧预算 `w27`。`0x1316E480`、`0x1A5DB180`、`0x1B2E59CC` 写入任务字段 |
| `r.VT.MaxUploadsPerFrame.Streaming=0` | 同样按线程二元素数组读。`0x1316E4BC/0x1316E5C4` 写入任务对象 `+1280` 邻域，`0x1B2E5A18` 复制任务字段 |
| `r.VT.MaxTilesProducedPerFrame=32` | `0x1316E4D8/0x1316E5E0`、`0x1A5DB1DC`、`0x1B2E5A70` 取 `min(value, INT_MAX)` 写任务 `+1280` 或 `+28` |
| `r.VT.MaxContinuousUpdatesPerFrame=1` | `0x10AE8E50`、`0x1316E4F8`、`0x1A5DB1DC`、`0x1B2E5ABC` 写任务 `+1288` 或 `+36` |
| `r.VT.MaxReleasedPerFrame=5` | `0x10563544` 位于释放函数 `0x105634F4`，比较对象 `+408`，做 hash map 删除、队列压缩与释放。`0x1B2E5B54` 写任务字段 |
| `r.VT.NumGatherTasks=1` | `0x10F07E58` 读每线程设置，后续 clamp 到 1..16 |
| `r.VT.GatherTasksMinCoreCount=6` | `0x10F07E84` 读取。CPU 核数低于此值且任务数≥2 时写 warning 并降为 1 |
| `r.VT.PageUpdateFlushCount=8` | `0x10F07F04` 读取，clamp 上限 128，写每个 56 字节 Gather 任务 `+40` |

`0x10F07E00` 完整反汇编给出 Gather 任务打包规则。任务数受 CPU 核数与最小核数规则限制，常规路径为 `clamp(NumGatherTasks,1,16)`。输入条目数除以任务数后每任务条目数再 `min(...,64)`。每个任务 56 字节，输出 `x24` 非空且全局状态有效时批量分配并链接。`0x10F08A10` 是 Gather 内的条目 worker，只由 `0x10F08244` 调用。

`r.vt.EnableSilentlyFlushDirtyPages.ForceAllVT=0` 唯一 xref 在 `0x10F08A70`。worker 读二级值到 `[sp+216]`，在 `0x10F08DA8` 当 ForceAllVT 非零时与 `[obj+192]!=0` 走同一路径 `0x10F08CE0`。该路径读 `[obj+344]` 表，以低 16 位索引取两个 DWORD 拼成 56 位 key，用两组 64 位乘法混合算哈希，mask `0x3ff` 查 1,024 项去重表，并把新项写入上限 4,096 的数组。语义是强制常规条件不满足的条目进入同一 Gather 收集路径。`r.vt.EnableSilentlyFlushDirtyPagesLog=0` 在 `0x10574B3C` 与 `0x1114E0EC` 两处均为日志门控。

`0x10F07480` 读取对象 `+53248` 邻域的待处理计数，全零则返回。否则按 `w2` 预算与 `w4` 位标志调用 `0x10F07BB8` 准备 8 字节元素数组并填入 packed 64 位描述。静态证据确认它位于预算约束的输出或入队阶段，位域全集尚未解完。

`0x1114DD60` 是延迟 dirty/upload 的主要 worker。开头读 `MaxUploadsPerFrame` 得 `w27`，比较队列占用 `[+1056]`、空闲量 `[+1100]` 与目标预算。需要扩容时走 `0x1114DE80`，设 `[+1056]=w27`，紧缩 `[+1048]` 的 16 字节环形队列，更新 `+1096` 空闲头与 `+1100` 空闲数。随后遍历 `[+1008]` 的 1,024 桶位图，命中项再进入 `0x1114E0E0` 后的处理。worker 内可见对 `0x1114EAE4`、`0x1114D960`、`0x1114DB04`、`0x1114FA20`、`0x1061B16C`、`0x1114CCA4`、`0x115617A0`、`0xFE66790`、`0x1168EF2C`、`0xFE5E914` 的调用，其中 `0x1114FA20` 移除条目，`0xFE5E914` 进入通知路径。`Log` 开启时 worker 额外输出日志。

`0x1A5DA958` 串起提交侧。它先按 `r.VT.SubmitThrottledRequests` 决定是否节流，不跳过时调 `0x105751AC` 处理 pending 队列，再以 `w2=max([x21+484],1)`、`w3=[x21+488]`、`w4=([x21+28]==0)` 调 `0x10F07480`，更新预算计数并饱和到 0。满足 `w24==1` 且 `EnableSilentlyFlushDirtyPages==1` 时调 `0x1114DD60`。随后若 `0x203C8000+3080` 对应开关为 1 则调 `0x1A5D9D30`，再调 `0x1057496C` 并尾跳 `0x1A5D5AB8`。

### FeedbackStagingType 的六个消费者

注册默认 0，Android 根档位设 1，六个二级读取点都按标志选路径。静态证据支持“1 启用 CPU/环形暂存与脏合并路径，0 启用另一条直接资源路径”，不据此给每个 RHI 虚槽硬套 API 名称。

| PC | 函数 | 值非 0 分支 | 值 0 分支 |
|---|---|---|---|
| `0x10742A28` | `0x107427AC` | 取 `this+slot*88`，复制 `+60` 的 16B 条目并调 `0x107377F8`，索引 `(idx+1)&3` 计总数，为四槽环形提交 | 取 slot `+128` RHI resource，经 vtable #256 发命令或 allocator 入队 |
| `0x10A709BC` | `0x10A70948` | 从 slot `+56` 条目数循环复制 16B 条目到输出 `x19+24` | 取 `+128` 资源经 `0xFE623C4` 或 RHI 接口复制到输出 |
| `0x10ACC440` | `0x10ACB618` | 在 `0x10ACC460–0x10ACCE94` 构造并设置 RHI 描述，含 `sp+848` 的 292B 结构 | 跳 `0x10ACCE98`，条件满足时进入 `0x1056E5C4` 与 `0x108865E8` 的后续路径 |
| `0x10AE763C` | `0x10AE7124` | `0x10AE76B0` 调 `0x1114D284`，进入 CombineFlush | 跳 `0x10AE908C` |
| `0x1199E2F4` | `0x1199E14C` | 构造 descriptor 调 RHI 虚槽 #1944，结果存 `[x20+24]`，随后 #1560、#2064 创建资源 | 走 #520，把 `[x20+48]` 填 0xFF（`0xFE4C3F0`），再走 #528 |
| `0x1A5DB0CC` | `0x1A5DABB4` | `0x1A5DB140` 经 thunk `0x13ACF6C4` 调 `0x1114D284` | `0x1A5DB67C` 转另一条虚调用路径 |

第 3 与第 4 行的 PC 落在同一大函数中，前者是更靠近 `FeedbackStagingType` 主检查的初始化块，后者位于 `0x10AE7124` 内的另一检查点。两处都直接或间接把 Android 默认值 1 与脏合并路径联系起来。

### 入口级开关与未解语义

- `r.VT.RefreshEntirePageTable=0` 唯一命中在 `0x10F4BA64`，位于大函数 `0x10F4BA18` 入口。`[x0+90]==0` 直接返回。否则若 `[x0+1679]!=0` 或该 CVar 二级值非零，立即跳 `0x10F4BABC` 进入主体。CVar 为零时还扫描 `[x0+1632]` 的每项 16B 记录，仅当某项 `+8` 非零才进入主体，全零返回。主体把该 CVar 结果保存在 `[sp+152]`，随后在 `0x10F4C818` 判为非零时跳 `0x10F4D610` 的大批量分支，遍历对象记录并构造/发送 RHI 更新描述。可证它强制绕过“无待处理项”早退并选择大批量路径。主体是否最终逐项清空或重写全表尚未完全解码，不能写成已证清表。
- `r.VT.ClearFeedbackBuffer=1` 唯一命中 `0x19CA3100`，位于引用 `SceneColor`、`r.ClearSceneMethod`、`r.DoInitViewsLightingAfterPrepass` 的渲染主函数 `0x19CA1E54`。读取二级槽按线程索引取值后与 1 比较，满足时加载全局共享对象 `0x203919c8` 并走 `0x19CA45A0` 的引用计数保留路径。不满足时跳过该块。`0x1250A280` 是共享指针释放例程。该点未出现直接清空 UAV 或缓冲的写入循环，当前只能记为“CVar 门控一个共享对象生命周期分支”，具体清空发生位置需运行态或符号补证。
- `r.vt.LandscapeAutoSyncWeightmap=0` 只有注册点 `0x1A66E264@0x1A66E754`，有界 LDR 扫描无命中。字符串与反射线索可见 `UpdateWeightmapClipmapCachedData`、`WeightmapClipmapActor`、`WeightmapClipmapAdjustedLeftTopWorldPos`、`FDTAPatchTextureIndices`，不能证明自动同步执行。`ask --deep --term LandscapeAutoSyncWeightmap` 无原文命中。此项保持明确外部缺口。
- `r.VT.MaskedPageTableUpdates=1`、`r.vt.EnableReducePagetableSize=0`、`r.VT.UseActualPitch=1`、`r.VT.EnableFeedBack=1` 等注册存在。页表更新 Shader 的掩码与通道语义见 2026-12-26 的 VT 卡与 2026-12-29 的 VT938 卡，本文不重复展开消费者未命中的代码。

### 释放与 AVT 分配淘汰

`r.VT.AVT.*` 主例程 `0x1A53DEAC` 提供两条淘汰策略。

| CVar 与默认 | 观测到的算法 |
|---|---|
| `EnableGC=1` | 仅当值为 1 且 `[this+256]==0` 才走年龄路径，其余走驻留比例路径 |
| `MaxPageResidency=75` | clamp 到 10..95。按 `[obj+92]^2` 区域大小乘百分比除 100 得目标驻留数 `w25`。现驻留 `[obj+224]` 不大于目标直接跳过 |
| `MaxFreePerFrame=1` | 驻留路径每帧最多 `min([this+104], value)` 次释放，传入年龄阈值 15。年龄路径同样受该每帧上限约束 |
| `AgeToFree=300` | 年龄路径传给 `0x1A53DD68` 作为释放年龄门限 |
| `MaxAllocPerFrame=1` | `0x1A53DFA8` 读取。大于等于 1 且 `[this+256]` 非零时，从 `[this+248]` 取候选并调 `0x1A53D144` 至多该次数 |
| `LevelIncrement=3` | `0x1A53D144` 中取已有层，加上该增量，再 clamp 到对象等级上限 `[this+16]`，随后入队等待释放或迁移 |

`0x1A53DD68` 先用 `entry+108` 与对象队列计算年龄分数，低于阈值直接返回。满足时加锁，从内部对象取候选，倒序找可释放项，找到则尾跳释放例程，未找到则从 `this+208/+224` 队列删除、写 -1 哨兵并更新簿记。该 AVT 证据属于通用虚拟纹理物理页准入与回收，不能与第 02 节高度图集链表淘汰混为同一实现。

## 05　Clipmap 的独立证据与边界

### 实库 Shader ABI

同版 GLES 材质库中，128 个同时声明 `ClipmapRawData` 与 `ViewWorldPositionXY` 的 PS 被提取。按纹理调用形态分类为 `direct_3x_clip0_1x_clip1` 50 个、`direct_3x_clip0_only` 10 个、`direct_1x_clip0_only` 8 个、`collection_generic_sampler` 60 个。21 个被本地 PSO 覆盖的材质中，6 个属于 `direct_3x_clip0_1x_clip1`，15 个属于 `collection_generic_sampler`。`uses=0` 只表示未命中该 PSO 覆盖，不能推断线上未用。

代表性程序 `packs340_gles_full.glsl` 声明 `uniform highp vec4 pc0_h[31]`，并定义 `ClipmapRawData(Offset)=pc0_h[1+Offset]` 与 `ViewWorldPositionXY=pc0_h[0]`。真实布局为 1 个观察向量加 6 个描述符，每个描述符占 5 个 vec4，即 raw 加 4 个 origin vec4。`pc4_u[0]` 的两个分量 `Material_ClipmapInfoIndex_0.xy` 分别给两次 Clipmap 选择的描述符索引，实测代表程序取 0 和 1。

```glsl
// 以下为真实 GLSL 的等价整理，pc_h 为 vec4[31]
vec2 delta = worldXY - pc_h[0].xy;
float scaled = max(abs(delta.x), abs(delta.y)) * raw.z;
uint q = uint(clamp(max(log2(max(scaled, -1.0)) + 1.0, 0.0), 0.0, 7.0));
uint shift = (7u - q) * 4u;
uint s = (floatBitsToUint(raw.x) >> shift) & 15u;
uint layer = (floatBitsToUint(raw.y) >> shift) & 15u;
uint originIndex = 2u + descriptorBase + (s >> 1);
vec2 origin = vec2(pc_h[originIndex][(s & 1u) * 2u],
                   pc_h[originIndex][(s & 1u) * 2u + 1u]);
vec2 uv = origin + delta * raw.w * pow(0.5, float(s + 1u));
vec4 sampleValue = texture(ClipmapArraySampler, vec3(uv, layer));
```

Q 环由距离 Chebyshev 范数乘 `raw.z` 选 0..7，每环取 `raw.x/raw.y` 中一个 nibble 得缩放 `s` 与数组层 `layer`，origin 按 `s` 奇偶从 xy 或 zw 取，步距比例 `raw.w×2^-(s+1)`。3+1 程序对 Clip_0 发三次纹理读取，对独立描述符索引的 Clip_1 发一次读取。返回值按 `roundEven(RGBA8×255)` 得每字节，R/G 高 5 位为 layer id，R 低 3 位给权重 `(r&7)×0.125+0.0625`。`clipmap_model_results.json` 的 3+1 复算中三个 Clip_0 调用分别得 `s=[0,1,1]`，Clip_1 取独立描述符 1 得 `s=1, layer=9`。六个返回值可还原 min/mid/max 三层 id 与权重，示例 min/mid/max 为 `[2,8,25]`，权重 `[0.3125,0.9375,0.0625]`。这些具体阈值属于材质 340 的后续混合，不属于通用 ABI。

### 合成数值模型验证

`clipmap_model.py` 构造符合 ABI 的合成描述符，用 numpy float32 复现公式。它是 schema-conforming synthetic model，未捕获 DFM 实机 UBO。

- 22 个环边界 case 通过。`0`、`0.25`、`0.5`、`0.75` 在 ring0，`1.0` 进入 ring1，`s` 从 0 变 1，layer 从 8 变 9，origin 从 `.xy` 切到 `.zw`，步距比例从 0.5 变 0.25。
- `raw.z` 缩放边界 7 例通过。`raw.z=2` 时 `distance 0.25→0.5→1.0` 使 q 为 0→1→2，s 与 layer 随动，UV 缩放按环减半。
- ring/origin/UV 8 例通过。delta 为 `(0.75,-0.25)` 时 ring0 origin `(0.03125,-0.046875)`，UV `[0.40625,-0.171875]`。同一 world 点进入 ring1 后 `uv=[0.46875,-0.203125]`，来自不同 origin 与层。
- 负方向按绝对值选环。`delta=-0.75` 在 ring0，view 右移 0.25 后 delta 为 -1.0，进入 ring1，UV 从 `[-0.34375,-0.046875]` 变为 `[-0.15625,-0.078125]`。无 clamp 的负 UV 依赖 sampler 寻址模式，实机 wrap 配置未验证。
- 6 个 `nextafter(2^k,0)` 在 float32 中 `log2` 舍入到精确 k，`inner` 变为 2、3、4、5、6、7，提前进入 ring k+1。GPU libm 可能差 1 ulp。生产端应把层切换点放在稳定幂次附近或对边界做一致量化，避免 CPU 与 GPU 选环不一致。
- 固定描述符移动视点。样本 `(1000.75,-2000)`，view 从 `(1000,-2000)` 移到 `(1000.25,-2000)`，描述符与 origin 不变时 UV 从 `[0.40625,-0.046875]` 变为 `[0.28125,-0.046875]`，变化 `-0.125`。若 producer 在下一 UBO 把 origin 补偿 `+0.125`，UV 恢复原值。Shader 只证明必须补偿；实机是否补偿、何时更新 UBO 尚未观测。
- 契约反例。描述符索引 0..5 有效，索引 6 的 raw 读取 `pc0_h[31]`，越出 `vec4[31]`。nibble `s=8..15` 时，index0 读取 `pc0_h[6..9]` 会在相邻描述符内别名，index5 读 `pc0_h[31..34]` 越界。Shader 对 nibble 无 bounds check，合法生产端必须把 `s` 限制到契约范围或由 CPU 修正层描述。以上反例来自合成注入，未证明实机数据触发。

### 原生 r.Clipmap.* 控制链

8 个 `r.Clipmap.*` 加 `ClampLod` 均在同版 ELF 注册。注册 owner 为 `0x19C3E75C` 与 `0x1AA5B3BC`，明确存在引擎侧消费者。下表是已解码控制行为。

| 键与默认 | 消费者 PC | 已证行为 |
|---|---|---|
| `Update=1` | `0x1056E624`、`0x11AB113C` | 0x1056E5C4 入口按线程取值比较 1，非 1 跳 `0x10571F84`。0x11AB087C 内同时要求 Update 与 UpdateMaterialUniform 均为 1 才进入逐项更新 |
| `UpdateMaterialUniform=1` | `0x11AB1168` | 与 Update 共同门控逐项循环，读取对象位图与 192B 项，非 1 跳 `0x11AB11C0`。未逐字段证明写入某个 UBO |
| `UpdateVT=1` | `0x10AC7A68` | 0x10AC7A08 入口取值为 0 时尾跳 `0xFE627B8(this+184)`，非 0 才操作 `+184..+260` 字段并调用 `0x1031AD4C`、`0x10D5B2EC`、`0xFE4DAD4`、`0x10836BE0`、`0x102DADB0` |
| `UpdateMip0CenterPatch=0` | `0x10AC8054` | 非 0 进入 `0x10AC833C` 分支，为 0 跳过该分支。具体补丁写入位置未证 |
| `LockView=0` | `0x1056E650` | 按线程取值为 0 时把 `[x20+4368]` 64 位复制到输出 `[x27+8]`，非 0 跳过该复制 |
| `MarkVTDirty=1` | `0x10D5B120` | 见第 04 节 key 去重 12B 脏记录 |
| `Flush=0` | `0x10D5B5BC`、`0x10D5C0C0` | 非 0 时先 `0x10D5C0AC` 调 `0x1215B33C(this)` 做重置，再以虚槽 #136 输出日志，随后回 `0x10D5B5E0` 继续正常加锁队列流程。并非跳过正常刷新 |
| `FixWorldOffset=1` | `0x12125C80`、`0x1215B604` | 两个坐标偏移包装函数按 provider 坐标重写 `this+912/+916`，详见下文 |
| `EnableDebugLog=0` | `0x10D5BC3C`、`0x115A8688`、`0x1AA56A24` | 三处日志门控 |
| `ClampLod=0` | 无 LDR 命中 | 仅注册已证，有界扫描未定位消费者 |

`0x1215B33C` 是 `Flush` 与 `FixWorldOffset` 共享的重置例程。它先调 `0x10D59C34(this+1016,0)`，再按 `[this+960]` 外层数量重设 `[this+1016]` 的 16 字节槽，按 `[this+940]` 内层数量把 12 字节元素写为三组 0xFFFFFFFF 的 -1 哨兵。`0x1215B33C` 有三处调用者 `0x10574010`、`0x10D5C0B0`、`0x1215B788`。

`0x1215B5B8` 中，虚调用 `[this]+352` 得到 provider。CVar 按线程值大于等于 1 且 provider 非空时，读 provider `+1600/+1604` 两个 int32，取负并 `scvtf` 存 `this+912/+916`。值小于 1 或 provider 为空时把这两个 float 清零。随后置 `[this+1160]=1`，需要时输出调试日志，再调 `0x1215B33C(this)` 与 `0x1215D374(0,0)`。

`0x12125C30` 同样写 `this+912/+916`。`w2 bit0=0` 时直接取 provider `+1600/+1604` 的整数取负转 float。`bit0=1` 时取 provider `+1624/+1628` 的两个 float，截断为 int 后减去 `+1600/+1604`，再取负转 float。CVar 小于 1 或 provider 为空时走 `0x12125E54`，把 `[x1]` 指向的两 float 加到已有 `[this+912/+916]` 后写回。两处可证世界偏移修正的数据来源与门控，尚未直接连到 Clipmap UBO 的 `pc0_h` 写入。

### Clipmap 证据判断

独立的静态证据成立。同版 GLES 材质库确实编译了 `pc0_h[31]` 的 ClipmapRawData ABI 与采样公式，且 21 个带该特征的材质被本地 PSO 覆盖。原生 ELF 也确实注册并消费 `r.Clipmap.*` 控制键，含脏页标记、偏移修正、Update 与 Flush 重置。

尚未闭合的部分有四项。第一，没有版本匹配的运行帧抓取 `pc0_h[31]` 实值，不能把合成模型的 origin、layer、raw 值当 DFM 实机数据。第二，没有连续帧观察 origin 补偿、环切换或数组层上传。第三，原生 `r.Clipmap.*` 与 GLES 材质库中的 `ClipmapRawData` 通过命名和数据结构相容建立联系，尚无符号、UBO 地址或写后读链直接证明二者在实机绑定。第四，这套材质 Clipmap 采样的是 `sampler2DArray`，当前证据与 CDLOD 的 1024² 高度物理图集、材质 VT 的页表池均为不同资源，不能把它直接称为高度页系统。

## 06　RVT 生产与可见时机

### 同版静态生产程序

2026-12-26 复核从两端 GlobalShaderCache 重新解析 23 个限定 VT 类型，每端 20 份代码。`TPageTableUpdateVS/PS` 有 2 个 VS 与 6 个 PS，PS 按通道数共用代码。Vulkan PSO 978、25593 与 GLES PSO 120 把单通道页表更新 VS 与 PS 组成图形行。更新 Shader 从更新缓冲取 x、y、z、w，位展开坐标后编码 compact 页表字。true 路径输出 `L | (X<<4) | (Y<<10)`，false 路径输出 `L | (X<<4) | (Y<<12)`。在 L<16、X<64、Y<64 条件下 true 为 16 位无重叠编码，实际宽字段约束需核提交侧。两条 Vulkan PSO 的 RT0 flags 为 0x9 与 0x6009，GLES 120 与 135 只作 PSO 存在证据，未证明设备当日使用哪条。

`FShader_VirtualTextureCopy_VS/PS` 有双输入输出重组代码，Vulkan PSO 977、19182 与 GLES 135 是图形行。`FShader_VirtualTextureCompress_CS` 有 5 种材质类型，静态库另有逐层检查压缩路径的 `r.RTCCS` 默认 0、`r.RTCCSW` 默认 8。45 条本地计算 PSO 均未命中这五类压缩代码，不能排除运行时另行创建管线。

### 独立 79 帧 RVT 样本

独立报告 `docs/DFM-RVT-ASTC-20261231/三角洲RVT实时ASTC压缩与Wave占用分析.md` 在 Adreno 830 四图 79 帧中追踪到 9 帧物理页压缩。28 个双层页全部由 56 次 High 档 4×4 PS 绘制完成，405 次 Dispatch 只涉及 6 个 CS 且未承担该压缩。单页过程为三个输入先重排为两张 264² 纹理，再每层用 66² 屏外 PS 写 128 位块到 RGBA32_UINT 缓冲，随后缓冲传输到物理页的两个面，之后被地形 draw 读取。每层输出 66×66×16=69,696 字节与传输量一致。该样本证明 DFM 的 RVT 物理页生产可走逐层 PS ASTC 路径，采样、压缩、搬运与页表更新是分离阶段。样本版本未确认，不能与 15 帧的反馈结论合并成同一实现时序。

### 15 帧能看到的同步边界

15 帧中反馈缓冲的拷贝先于地形绘制，因此提供了上一阶段的读回输入。页表与物理池内容在抓取区间内可见且与 UBO 一致。静态版能找到页表更新 Shader 与若干 PSO，但没有在同一帧看到“新反馈读回→Gather→ASTC 生产→物理层写入→页表更新→下一次地形采样”的完整闭环。历史样本也未提供同一页两物理层写完到页表发布的精确 fence 位置。报告把该闭环的实现强度列为工程建议，不声称 DFM 已按每个细节执行。

## 07　动态地形、形变与命名 RVT

- 高度形变由玩法或脚本 `AddDeformations` 进入组件，组件持有 `DeformationPhysicalTexture` 与中心半径缩放。原生注册 `CDLODDeformation.usf` 的 Copy、HeightmapModifyWithDeformationMap、NormalmapModify 三类入口。本库 `render pass FCDLODDeformation` 匹配程序数为 0，尚未观察到玩法调用到 GPU dispatch 的完整时序、每帧次数或耗时。
- 原生 0x1A61FA84 对二维半径与节点范围做相交测试并递归四子，0x1A61B0F8→0x1A61BD8C 有高度产生三角面法线累加、归一化与字节量化。说明组件有邻域重算法线的 CPU 代码入口，本次未证明它何时被调度。
- 命名 RVT 的物理生产与地形材质 VT 通用页表消费相容，但历史 15 帧没有提供具体 RuntimeVirtualTexture 资产名与页表指针的映射。79 帧独立样本支持 RVT 运行路径存在，不能由此给每张地图的材质页来源定名。
- Weightmap Autosync 只找到注册键、字符串与反射字段，无直接静态消费者，也无实机记录。动态权重图同步目前是未证实项。

## 08　完整实现方案

以下是面向 UE 5.5 或自研渲染器的工程方案。可复用 UE 的 CDLOD/高度图集或 VirtualHeightfieldMesh 思路、VT/RVT 框架和现有压缩程序，也可按下列模块实现。文中数值是建议起点，只有标注 DFM 实测或注册的数值才来自目标版。

### 8.1 系统划分与数据契约

建议拆成五个独立资源域，各自有页键、预算和生命周期。

| 资源域 | 页键建议 | 物理存储 | 生产 | 消费 |
|---|---|---|---|---|
| 几何高度图集 | mapId,version,lod,tileX,tileY | RGBA8 单 mip 或 RG16 高度加合法法线 | Cook 分区页加运行时形变 | 地形 VS 与阴影 VS |
| 材质 VT 页表 | mapId,vtId,mip,x,y | R16_UINT 或 R32_UINT 页表纹理 | CPU 或更新 PS | 地形 PS、其他材质 PS |
| 材质 VT 物理页 | vtId,physicalLayer,residentLevel,tile | ASTC/BC/ETC 两张或数组层 | RVT 压缩 PS/CS | 材质 PS 查表后 `textureGrad` |
| 材质 Clipmap | clipId,ring,arrayLayer | `sampler2DArray` 或纹理 atlas | CPU 描述符打包，按环更新数组层 | 材质 PS 3+1 或通用采样 |
| 动态形变与权重 | mapId,regionId,version | 高度/法线或权重图集 | 玩法、GPU 形变或权重同步 | 地形 VS 与材质 PS |

共同规则如下。

- 世界坐标、局部格点、页坐标用整数或双精度计算后再转 float32，避免大世界原点漂移。
- 每种页有 generation。异步任务携带页键、版本、generation、目标物理槽与 fence token。回调发布前逐项比对，过期即丢弃。
- 物理槽有 pin 计数与最后使用帧。被任何当前页表项精确或祖先引用时 pin 大于 0。释放修改页表后还需等最后引用它的 GPU fence 通过，才能重分配给新 generation。
- Shader 寻址参数由 CPU 上界检查，禁止让越界 nibble、索引 6、非法物理槽进入 GPU 表。

### 8.2 材质 VT 页表与采样

建议默认 compact 6 位编码，页表四叉树按需生成 mip。每项存驻留层、物理 tileX/Y 与同代有效性。空项填 0，但渲染前由覆盖构建确保所有可达区域至少解析到常驻祖先。若地图或物理池超过 6 位范围，按设备能力选择 8 位分支并生成对应 PageTableUpdate 排列，CPU 与 GPU 编码器共用同一函数与穷举测试。

页表构建按递归规则。

```text
BuildTable(node, parentResident):
    if node.residentGeneration matches:
        emit node.physicalTile with residentLevel=node.level
        return
    if node can fall back to ancestor A with valid generation:
        emit A.physicalTile with residentLevel=A.level
        return
    request node; keep A mapping until node and all required layers are ready
```

消费侧保留 DFM 实测公式。虚拟 UV 由地形局部位置投影到 VT 域。负期望层级才查间接表，命中后 `v52=max(1,1<<z)`，`k=clamp(i54,0,U)`，取页表项，用实际驻留层 `r` 修正物理 UV 与梯度。两张物理层在同一次采样中使用同一页表字和同一代映射。

页表更新用 GPU 时，建议顶点或计算路径把 8 页一组的更新描述写入上传缓冲，由页表更新 VS/PS 只写变更区域。CPU 预打包可用 `masked` 位图跳过未变项。每帧统计请求、去重、直接命中、间接命中、miss、页表实际改动与上传字节，不把反馈字数等于请求数。

### 8.3 反馈捕获与读回

反馈使用独立 R32_UINT 缓冲或 UAV，建议双缓冲。帧 N 采样期间写 `feedbackWrite[N%2]`，CPU 读取上一轮已由 fence 确认完成的 `feedbackRead`。读回分辨率按 `ceil(width/FeedbackFactor)` 与 `ceil(height/FeedbackFactor)`，只采稀疏网格左上像素。反馈字推荐沿用实测位域，并额外保留 generation 或通过每帧缓冲清零避免旧字混合。若保留 DFM 的跨帧缓冲策略，CPU 必须按当前 UBO 与间接表过滤非法字并计数，不能直接信任旧内容。

时序如下。

```text
Frame N-1  PS 写 feedbackA，提交 fenceA
Frame N    等待 fenceA，拷到 CPU 可读 staging，释放或轮换 feedbackA
            PS 采样页表并写 feedbackB
Frame N+1  CPU 解析 feedbackA，按帧预算产页，写页表和物理层
            栅栏确保两物理层与页表可见后，后续 draw 才采样新页
```

这一版把新反馈的可见延迟定义为至少两个提交边界，工程实现可用延迟隐藏与双缓冲隐藏成本。若真机目标追求更低延迟，可在同帧末尾异步读回并用下一帧早期完成上传，但必须用 fence 证明可见，不靠 sleep 或队列顺序假设。

### 8.4 请求去重、生产预算与 RVT 压缩

CPU 端对反馈字先做配置过滤与 key 去重。每页状态机建议为 `Missing → Requested → Producing → ReadyToPublish → Resident → Retiring → Free`。请求队列按可见性、屏幕覆盖、距相机、是否过渡层、是否当前 pin 排序。已有更粗祖先时立即可画，后台补细页，禁止在细页未齐时提前撤掉父块或邻居过渡层。

每帧预算建议按能力配置，初始可参考 DFM 注册值作为保守起点。`MaxUploadsPerFrame=2`、`MaxTilesProducedPerFrame=32`、`MaxContinuousUpdatesPerFrame=1`、`MaxReleasedPerFrame=5`、`PageUpdateFlushCount=8` 属于 DFM 控件默认，并非实测每帧吞吐。PerfGear 还给出上传 1..4 与各向异性 1..4 的档位组合。自研项目应根据目标 GPU 的压缩吞吐、带宽与延迟测试重新标定。

生产者可选两条路径。

- 计算路径。一个 CS 组处理一页多层的 4×4 或更大 ASTC/BC 块。按层顺序组织以降低寄存器压力。输入端先用轻量整理 pass 得到统一 RGBA 布局，再压缩到中间纹理或缓冲，最后由拷贝或散列写回物理页槽。
- 图形路径。按 DFM 独立样本的做法逐层重排后，以 66² PS 绘制写 4×4 块缓冲，再经缓冲传输进物理页的两层。该路径能复用成熟像素压缩代码，成本包含重排、两次压缩与搬运，需要纳入端到端测试。

压缩结果写物理槽前保持在临时槽。两张或全部数据层都完成，页表更新项才以同一 generation 发布。对需要多帧的大页，旧祖先映射保持到发布瞬间。对释放，先从页表移除或重定向到祖先，再等 pin 与 GPU fence 清零，把槽放回空闲池。对 `EnableSilentlyFlushDirtyPages` 类优化，只允许延迟簿记收集，不允许延迟已释放槽的 GPU 回收。

### 8.5 脏区合并与每帧调度

建议把脏区做成 per-key 的 12 字节或 16 字节记录数组，加位图索引，与 DFM 的 `MarkVTDirty` 形态一致。每帧 flush 先按键选择策略。

1. 单条脏区直接更新。
2. 多条小脏区若覆盖范围接近整页或同属一个物理页，合并成一个包围矩形，减少页表与物理上传次数。
3. 不满足合并条件的脏区分批逐项处理，按预算限流。
4. 所有队列消费采用环形缓冲或固定容量数组，读写索引单调递增，回绕时保留空闲计数。CPU 生产与 GPU 提交之间用帧 fence token。
5. 定时任务与流式任务使用独立预算。Gather 任务数建议受硬件线程数限制，小核数平台降为 1，单任务条目数上限 64，任务结构 56 字节可作为缓存友好设计参考。PageUpdateFlushCount 按批次控制每次提交的更新项数量，上限 128。

### 8.6 Clipmap 完整更新算法

Clipmap 适合承载权重图、宏观颜色、高度偏差或大尺度混合层。生产端为每个 clip 维护 8 环元数据。每环保存 `s`、数组层、原点、格式版本与有效边界。观察点变化时建议以 clip texel 对齐量化 view，使原点移动按固定 texel 步进。若使用滚动缓存，环内旧区域可保留，只上传新进入条带与新层。每帧 UBO 一次性发布新描述符，不与正在采样的旧描述符混用。

```text
UpdateClip(clip, quantizedView):
    for each descriptor d owned by clip:
        for ring q in 0..7:
            s = clamp(scaleForRing[q], 0, contractMaxS)
            layer = layerForRing[q]
            originUV = quantizeToTexel(-quantizedView * raw.w * 2^-(s+1) + bias[q])
            ensure array layer resident(layer, generation)
            mark dirty texels entering the ring boundary
        pack raw.x nibbles for s of rings, raw.y nibbles for layer
        write origin vec4s for each descriptor slot
    publish descriptor generation at frame boundary
```

Shader 端必须保证生产与消费的量化规则一致。移动视点时 origin 补偿为 `+deltaView×raw.w×2^-(s+1)`，上一节已给出数值示例。环切换处两个邻近 ring 应同时有效一小段重叠带，再切换新 ring。对 float32 log2 边界，建议 CPU 端按相同 IEEE float32 路径计算 q，并把切换距离量化到 texel 比例。若不能保证 GPU libm 一致，可降低到固定幂次边界并用保守重叠带覆盖 1 ulp 误差。

生产端严格约束 `s<8`、描述符索引小于 6、layer 在数组层数内。材质协议建议保留低 3 位权重编码，decode 用 `roundEven(RGBA8×255)` 后取高 5 位 layer id。若项目可以改协议，建议额外给 layer id 增宽或给权重加更多位，降低 256 色量化误差。

### 8.7 高度图集与动态形变

高度页映射按第 02 节实现。以下补充形变与权重。

- 以整数高度场或权威 CPU 数据为基准，叶节点 32 格、33 个采样点，父层从同一全局坐标抽点，保证共享边完全一致。
- 每个形变记录带 ID、中心、半径、强度、版本。先在受影响叶页及一圈邻接带标脏，再更新高度，随后重算一圈法线。边界像素双写或由重叠区域同步，避免跨页接缝。被换出的页再次载入时重放未合并到基础数据的形变记录，或直接读取权威高度。
- GPU 形变分两阶段，高度写入用临时资源避免同 dispatch 读写冲突，法线重算读取稳定高度结果，输出完成后再更新图集与相关材质 VT 脏区。阴影、碰撞、导航与草按版本失效或同步。
- 权重图更新可与 Clipmap 数组层复用同一滚动上传。Weightmap Autosync 应独立设开关与可观测计数器，避免把字符串名当已实现。自动同步触发源、脏区粒度及与脚本改权的冲突合并策略需在实现前定清。

### 8.8 资源生命周期与并发

建议全部页资源以引用计数或 pin 表管理。加载线程只读 Cook 分区文件并解码，渲染线程只做 GPU 资源提交。每个槽有 `generation` 与 `fenceValue`。释放流程为解除页表引用、记录 fence、加入延迟回收列表，fence 完成后才清零或复用。接收回调用 `pageKey+generation` 校验，不匹配直接丢弃并计数。对多视图、多相机与阴影通道，共享同一物理池与页表，请求去重键加入 view mask。分屏或复杂反射若需要独立反馈缓冲，使用各自写缓冲并统一汇总。

## 09　UE 5.5 落地对照与可证伪验证

当前 GR 版本为 5.5.4、CL 1374017、`++GR+DevTest`，本节只提供对照入口与实验方案，没有修改工程。

| 需求 | 可参考的 UE 位置 | 本项目需补的验证 |
|---|---|---|
| 高度图集与共享采样 | `Runtime/Landscape/Private/LandscapeRender.cpp` 的共享缓冲组织与 `LandscapeVertexFactory.ush` 高度采样 | 对齐现地形、洞、阴影、碰撞，单独统计缺页与回退 |
| 虚拟纹理反馈与页表 | `Runtime/Renderer/Private/VT/VirtualTextureSystem.cpp`、`VirtualTextureFeedback.cpp` | 移动端反馈布局、fence 时机、实际运行 CVar |
| RVT 生产 | `Runtime/Renderer/Private/VT/RuntimeVirtualTextureRender.cpp`、`VT/VirtualTextureCompress.usf` | 选择 PS 或 CS 路径，测压缩质量、寄存器、带宽与端到端延迟 |
| Clipmap 类流送 | 自研或项目现有权重图更新模块，复用 UE 纹理数组与 RDG 资源屏障 | 描述符 ABI 与生产补偿是否一致，跨环与移动是否可视无缝 |

以下实验用于证伪本报告的各项判断。

| 待检验判断 | 实验设计 | 通过或证伪条件 |
|---|---|---|
| Clipmap GLES ABI 在运行时使用 | 同版同设备钩住材质 340 对应的 PSO 与 UBO，读 `pc0_h[31]`、`Material_ClipmapInfoIndex_0`，移动相机并逐帧 diff | 观察到 1 个 ViewWorldPositionXY 与 6 组 descriptors，原点随移动按 texel 补偿即可复用模型。若布局或层号定义不同，上述模型需修正 |
| 原生 `r.Clipmap.*` 控制同一 Clipmap | 运行态采 `r.Clipmap.Update/UpdateMaterialUniform/UpdateVT/FixWorldOffset/Flush` 值，关联对象 `this+912` 与 UBO 写点 | 找到从对象到 `pc0_h` 的写链与更新帧即可证。若只有材质库 ABI 而原生控制指向其他子系统，应拆卡 |
| FeedbackStagingType=1 路径 | 同版运行将 0 与 1 对照，采六个消费者 PC 命中、RHI 资源、FB 拷贝与上传字节 | 1 时四槽索引递增、CPU 暂存 16B 条目、CombineFlush 调用增加即支持。未见差异需检查最终 CVar 与 PSO |
| 静默刷新延迟语义 | `EnableSilentlyFlushDirtyPages` 设 0 与 1，抓 `0x105BD4DC/0x1114DD60` 调用、计数器与 GPU 更新 | 1 时条目进入延迟数组并在后续 worker 批次出现。若两值都同步写 GPU，则当前静态解释需修正 |
| 反馈到页表闭环 | 同版连续帧，记录反馈写 buffer、下一次读回拷贝、页表 RT 附件、物理池写入、下一帧材质读 | 能对齐同一页 key 的写入与读回即可量化延迟帧数。若只见 PS 压缩无页表更新，需补 producer 其他路径 |
| RVT 压缩路径 | 同版本 Adreno 设备分别开关 `r.RTCCS` 与质量项，采实际 PSO/CS 程序哈希与 GPU 时间 | 采到 `RTCCS=1` 走 CS 或 79 帧式 PS 路径即可确认入口。性能结论须另测，不能用静态寄存器数代替 |
| Debug 日志和 ForceAllVT | `EnableSilentlyFlushDirtyPagesLog=1` 观察 `0x10357BFC` 行号输出。切换 `.ForceAllVT` 并比较 Gather 任务条目数与 worker 路径 | 日志出现行 3740 等即支持。ForceAllVT 改变入队数量或命中 `0x10F08A10` 强制路径即支持 |
| ClearFeedbackBuffer 真实效果 | 同版运行切 0/1，抓反馈缓冲写入后到下一帧读回，定位 `0x19CA3100` 生效分支与实际 memset/copy | 能观测到缓冲清零或对象刷新即可命名。若仅共享对象保留标志，应保持当前有限表述 |
| RefreshEntirePageTable 语义 | 同版本 UI 或调试开关触发，抓页表 RT 全量写、页表内存 diff 与 `0x10F4BA18` 内部写点 | 全表或大范围同步重写即证。只绕过早退但无全量写时，应改称强制入口 |
| Weightmap Autosync | 开启 CVar，脚本或地形编辑改权重，抓 weightmap 更新 dispatch、Clipmap 脏区与屏幕混合结果 | 无更新即仍为缺口。有更新则记录触发、上传与可见延迟 |
| AVT 淘汰策略 | 独立虚拟纹理压力场景，分别改 `EnableGC`、`MaxPageResidency`、`AgeToFree`、`MaxAllocPerFrame`、`MaxFreePerFrame`，统计释放页年龄与驻留数 | 预测比例路径驻留目标与每帧上限，年龄路径按年龄阈值。与地形高度图集分别统计 |
| P4 同槽别名成因 | 同版本采 producer 任务与页表写前后两代，跟踪该槽分配、引用与释放 | 能区分槽复用残留、表更新滞后或内容共享。若新版本仍复现超出容量的祖先覆盖，应作为 coherency 缺陷冻结发布 |

## 10　脚本、结果与未决边界

### 本地复算入口

全部脚本与结果位于 `D:\GR_DevTest\.planning\2026-12-30-dfm-15\TerrainVT\`。运行前设置 `PYTHONDONTWRITEBYTECODE=1` 与 `PYTHONPATH=F:\dfm-workspace\tools`，Python 用 `C:\Python314\python.exe -X utf8`。

| 脚本 | 主要输出 | 覆盖与状态 |
|---|---|---|
| `vt_model.py` | `vt_model_results.json`、`vt_model.log` | 15 帧 float32 查找采样反馈模型，21 UBO 全过 |
| `pagetable_scan.py` | `pagetable_results.json`、`pagetable_raw/` | 全 15 帧表与间接表原图 |
| `physical_scan.py`、`physical_analyze.py` | `physical_raw.json`、`physical_results.json` | 15 帧双物理池全读与槽引用分析 |
| `feedback_scan.py`、`feedback_analyze.py` | `feedback_results.json` | 反馈拷贝、屏障、GPU 前后差 |
| `clipmap_shader_scan.py` | `clipmap_shader_scan.json/.log`、`packs340_gles_full.glsl`、`clipmap_samples/` | 128 个 GLES 材质分类与 PSO 覆盖 |
| `clipmap_model.py` | `clipmap_model_results.json/.log` | 合成 Clipmap float32 边界、移动、越界复算 |
| `cvar_defaults.py` | `cvar_defaults.json`、`cvar_defaults_audit.json`、`cvar_defaults.log` | 217 条注册，105 rejected refs 保留 |
| `native_xrefs.py` | `native_xrefs_results.json/.log` | 202 targets、160 xrefs、38 direct、102 secondary、20 address-taken |
| `native_consumers.py` | `native_consumers_results.json/.log`、`cvar_defaults_summary.txt` | 181 标签主题汇总，65 命中 LDR，116 有界扫描未命中 |
| `native_disasm.py` | 若干 `native_*.txt` 反汇编快照 | 只读 AArch64 窗口与完整函数，PC 可复查 |

复现命令示例。

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONPATH='F:\dfm-workspace\tools'
Set-Location 'D:\GR_DevTest\.planning\2026-12-30-dfm-15\TerrainVT'
C:\Python314\python.exe -X utf8 clipmap_model.py
C:\Python314\python.exe -X utf8 native_xrefs.py
C:\Python314\python.exe -X utf8 native_consumers.py
C:\Python314\python.exe -X utf8 native_disasm.py 0x105bd4dc 0x1114d284 0x1114d678
```

### 已回答、已排除与外部缺口

| 项目 | 状态 | 依据与剩余缺件 |
|---|---|---|
| 15 帧材质 VT 查找、回退、反馈、物理池 | 已回答 | 6 PS 变体与 15 帧全量脚本结果。P4 同层同槽别名成因未定，需 producer 运行态或版本匹配生成追踪 |
| 原生脏区、合并、静默刷新、Gather 预算、AVT | 静态已证 | `0x10D5B0CC`、`0x1114D284`、`0x1114D678`、`0x105BD4DC`、`0x1114DD60`、`0x10F07E00`、`0x1A53DEAC` 等。缺运行态最终 CVar、实际计数与耗时 |
| FeedbackStagingType 与 Android 默认 1 | 静态已证 | 六消费点与配置 L433。具体 RHI 虚槽 API 名与真机命中率需运行态 |
| Clipmap ABI、移动与边界 | 静态 shader 与模型已证 | 128 材质、模型边界与反例。缺实机 `pc0_h[31]` UBO、连续帧 origin 补偿与原生控制写链 |
| 高度页与形变 | 继承与部分新增 | DFM-CDLOD 的物理图集与 CPU 法线证据。缺实际运行时缺页回退、形变 dispatch 时序与耗时 |
| RVT 物理页生产 | 独立样本已证 | 79 帧中 9 帧 28 页由 56 次 4×4 High PS 压缩。与 15 帧及静态版的对应关系、同帧可见时序未证 |
| RefreshEntirePageTable 与 ClearFeedbackBuffer | 部分定位 | 分别只有单一 xref，入口门控与共享对象分支已读。完整内部语义需运行态写入追踪或符号 |
| Weightmap Autosync | 明确缺口 | 仅注册点、字符串、反射与 ask 无命中。最小外部缺件为版本匹配运行日志、调用栈或能定位消费者的反编译追踪 |
| ClampLod 等有界扫描未命中键 | 明确缺口 | 仅注册值，可能被间接寻址或其他编译形态消费。需全函数数据流反编译或运行态 |
| 最终 CVar、真机耗时与画面 | 明确缺口 | 无同版设备采集权限，未在线抓取。需目标版运行日志、连续帧抓取与 GPU 计时 |

终止条件按以下口径满足。所有能由本地静态 ELF、GLES/Vulkan 库、PSO、配置、15 帧历史 RDC、79 帧独立 RVT 材料与可执行数值模型回答的有价值问题已完成并留下脚本化证据。余项逐条列明已查材料、决定性 PC 或脚本、最小外部缺件。未把单一检索无结果、有界扫描漏报、工具超时或模型合成值写成事实。详细审计见同目录 `audit.md`，注册与消费者明细见 `findings.md` 与 `native_consumers_results.json`。
