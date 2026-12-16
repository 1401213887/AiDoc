# UE5 VHM 地形高度错层：PF_G16 高度页请求脉冲与 VTFeedback 两处屏障缺失修复

> 对象：UE5.5.4 `++GR+release` 分叉中的 `VirtualHeightfieldMesh` 插件（VHM V3，`r.VHM.Version=3` 默认）· 工作区 `F:\GR_Release_F`（Build.version CL 1346618）· 验证包体 CL 1346618 Test · 每条结论附 `完整路径:行号`

> **一句话结论：** 高配机（RTX 5090D）+ 自定义画质 + `r.Nanite 0` + 无 TriCluster 关卡下出现的近处地形高度错层，不是 PF_G16 高度池容量问题，也不是 VHM 顶点采样 LOD 推导问题，而是 VHM 自建的 `VHM.FeedbackBuffer` 有两处内存序缺陷：① `AddPass_InitAllBuffers` 在 `ClearUAVUint` 之后缺 UAV 屏障就 dispatch `InitAllBuffersCS`（C++ 侧，V3 串行与 One-Pass 两条路径共有）；② `CollectSubdivideQuadsCS` 的 `APPLY_LQT_OPTIM=1` 路径线程 0 写完 groupshared 前缀和/`BeginOffset` 后缺 `GroupMemoryBarrierWithGroupSync()`（USF 侧，V3 串行默认路径）。两处修改综合后复测，高度错层消失。

## 结论速览

一句话：反馈缓冲的**初始化**与**收集**各缺一道同步，导致 VT 收到残缺的 G16 高度页请求；VHM 采样到未就绪的高度页而错层，Color RVT 不受影响。

| 项目 | 结论 |
|---|---|
| 触发条件 | 高配机（5090D）+ 自定义画质 + `r.Nanite 0` + 无 TriCluster 关卡 → VHM V3 接管地形；`r.VHM.Version` 默认 3（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:117-122`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:698-710`） |
| 现象 | 近处地形高度错层（体感像 VHM 用了 Mip 不对称高度图）；Color 正常；退出关卡重进不复原；升级 NVIDIA 驱动后 G16 高度页请求曲线由连续起伏变为脉冲（现场观测 1/224、47/224） |
| 根因 A | `ClearUAVUint`（整块写 `0xFFFFFFFF`）与 `InitAllBuffersCS`（写 `RWFeedbackBuffer[0] = 0`）对同一 UAV 无屏障，存在写后写竞争（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2145-2152`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldInitBuffers.usf:53-54`） |
| 根因 B | `CollectSubdivideQuadsCS` 优化分支线程 0 写 groupshared 前缀和与三个 `BeginOffset` 后，其余 31 线程无 `GroupMemoryBarrierWithGroupSync()` 直接读（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:381-431`） |
| 修复 | C++ 补 `Transition(FRHITransitionInfo(buffer, ERHIAccess::UAVCompute, ERHIAccess::UAVCompute))`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2146-2149`）；USF 在 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:413` 的 `}` 后补组屏障（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:415-419`） |
| 结果 | 两项综合修复后复测，高度错层消失；PF_G16 池配置（`S1Game/Config/DefaultEngine.ini:535`）未改动 |

## 问题现象与复现条件

一句话：这个现象只在 VHM 接管地形时出现，且随驱动版本变化；`r.VHM.WithOnePass 1` 仍复现，说明缺陷必落在两条收集路径共同经过的环节。

### 2.1 复现配置

- 机器：高配机 RTX 5090D；升级 NVIDIA 驱动后 G16 高度页请求曲线出现脉冲。
- 画质：自定义画质；`r.Nanite 0` 关闭虚拟几何体；关卡没有 TriCluster → 地形由 VHM 渲染，走 VHM V3（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:117-122`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:698-710`）。
- 高度 RVT 格式为 PF_G16；对应 VT 池条目为 `+Pools=(Formats=(PF_G16),MinTileSize=0,MaxTileSize=0,SizeInMegabyte=2,bEnableResidencyMipMapBias=False,bAllowSizeScale=False,MinScaledSizeInMegabyte=0,MaxScaledSizeInMegabyte=0)`（`S1Game/Config/DefaultEngine.ini:535`）。本次修复不改任何池配置。

### 2.2 现象特征

- 近处地形高度错层，体感像 VHM 使用了 Mip 不对称的高度图；
- 地形 Color 正常；
- 退出关卡、重新进入下一局不复原；
- 升级 NVIDIA 驱动后，G16 高度页请求曲线从连续起伏变成脉冲（现场观测到 1/224、47/224）；
- 强制 `r.VHM.WithOnePass 1`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:154-164`）仍复现。

> **关键判别：** One-Pass 不经过 `CollectSubdivideQuadsCS` 的 groupshared offset 广播，因此「只缺 groupshared 屏障」无法解释 One-Pass 仍复现；问题必包含两条路径共用的环节（见「两处缺陷的覆盖范围与依赖关系」）。

> **为什么 Color 正常：** `VHM.FeedbackBuffer` 只由 VHM 的 Collect pass 写入、只用于地形高度的 RVT 页请求（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2859-2973`）；地形 Color 走材质 RVT 采样自带的反馈路径，不经过 `VHM.FeedbackBuffer`。

## VHM Feedback 链路全景

一句话：每帧 VHM 先清空反馈缓冲并把计数置 0，再由 Collect pass 追加可见 quad 的页请求，最后整块回读给 VT 系统决定 G16 高度页的生产与上传。

**图 1 VHM V3 的 FeedbackBuffer 生命周期与两处缺陷位置（箭头标注传递的数据/操作）**

> 图版说明（同名 HTML 内联 SVG）：VHM V3 每帧依次经过 SubmitWork_V3 → 创建 FeedbackBuffer（MaxFeedbackItems+1）→ InitAllBuffers（ClearUAVUint 0xFFFFFFFF 后缺 UAV 屏障 → InitAllBuffersCS 置 [0]=0，缺陷 A）→ Collect（V3 串行 CollectSubdivideQuadsCS 缺组屏障即缺陷 B / One-Pass CollectQuadsOnePassCS 不经过缺陷 B）→ SubmitVirtualTextureFeedbackBuffer → 8 槽 staging → FeedbackAnalysisTask → G16 高度页请求 → VHM 采样。

跟着一帧走一遍：

1. **入口**：默认 `r.VHM.Version=3`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:117-122`），`FVirtualHeightfieldMeshRendererExtension::SubmitWork` 调到 `SubmitWork_V3`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:698-710`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2840`）。
2. **创建缓冲**：`VHM.FeedbackBuffer`，元素类型 `uint32`，长度 `r.VHM.MaxFeedbackItems + 1`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2859-2862`）；CVar 代码默认 40960（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:96-100`），工程配置 81920（`S1Game/Config/DefaultEngine.ini:318`）。布局：`[0]` 作原子追加计数，`[1..N]` 存每个可见 quad 的反馈条目。
3. **初始化（缺陷 A 所在）**：每个 WorkDesc 调 `AddPass_InitAllBuffers`，仅 `WorkIndex == 0` 传入 `VTFeedbackBufUAV` 把反馈缓冲清一遍（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2899-2901`）。pass 的 lambda 内先 `ClearUAVUint` 把整块缓冲写成 `0xFFFFFFFF`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2145`），紧接着 dispatch `InitAllBuffersCS` 写 `RWFeedbackBuffer[0] = 0`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2152`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldInitBuffers.usf:53-54`）。
4. **收集请求**：`GetVHMWithOnePass()`（默认 0，`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:154-164`）为假走 V3 串行，循环 `MaxLevel - 3 + 1` 轮 `CollectSubdivideQuadsCS`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2909-2921`）；为真走 `CollectQuadsOnePassCS`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2923-2938`）。两条路径都把 `PackData` 写到 `RWFeedbackBuffer` 的 `[1..N]`；每个有效线程写 1 条（`MultiWriteCount = 1`，`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:376-378`），写入起点由 `InterlockedAdd(RWFeedbackBuffer[0], ...)` 返回的旧值决定（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:409-412`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:421-433`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:202-219`）。
5. **回读与消费**：帧末 `SubmitVirtualTextureFeedbackBuffer(GraphBuilder, VTFeedbackBuf, Desc)`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2971-2973`）→ `GVirtualTextureFeedback.TransferGPUToCPU`（`UE5EA/Engine/Source/Runtime/Renderer/Private/VT/VirtualTextureFeedbackBuffer.cpp:127-129`）；GPU 拷到 staging，挂到 8 槽 pending 环（`UE5EA/Engine/Source/Runtime/Renderer/Private/VT/VirtualTextureFeedback.h:62`、`UE5EA/Engine/Source/Runtime/Renderer/Private/VT/VirtualTextureFeedback.cpp:188-195`）；CPU 的 `FVirtualTextureSystem::GatherFeedbackRequests` 把缓冲切块（`UE5EA/Engine/Source/Runtime/Renderer/Private/VT/VirtualTextureSystem.cpp:2748-2792`），`FeedbackAnalysisTask` 扫描每项、跳过哨兵 `0xFFFFFFFF`（`UE5EA/Engine/Source/Runtime/Renderer/Private/VT/VirtualTextureSystem.cpp:1487-1521`），把有效项变成 G16 高度页请求。
6. **结果**：请求驱动的页表/物理页更新完成后，VHM 顶点着色器才能采到正确高度；请求因缓冲损坏而丢失或错位，就表现为近处高度错层。

## 根因 A：ClearUAV 后缺 UAV 屏障（C++ 路径，两条 Collect 路径共有）

一句话：`AddPass_InitAllBuffers` 在同一个 RDG pass 的 lambda 里先清空整个 UAV、再 dispatch 一个 1 线程 compute shader 把 `[0]` 置 0；两次写同一块 UAV 之间没有 UAV barrier，新驱动下清空可重排/重叠到置 0 或收集写入之后。

### 4.1 代码事实

| # | 事实 | 位置 |
|---|---|---|
| A1 | `AddPass_InitAllBuffers` 的 pass lambda 先 `ClearUAVUint(RWFeedbackBuffer, 0xFFFFFFFF...)` | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2142-2145` |
| A2 | 紧接着 `FComputeShaderUtils::Dispatch(InitAllBuffersCS, 1,1,1)` | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2152` |
| A3 | `InitAllBuffersCS` 在 `CLEAR_VT_COUNT` 分支写 `RWFeedbackBuffer[0] = 0` | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldInitBuffers.usf:51-55` |
| A4 | `CLEAR_VT_COUNT` 仅当 `VTFeedbackBufUAV != nullptr` 时打开；调用点仅 `WorkIndex == 0` 传入 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2132-2133`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2899-2901` |
| A5 | 工程关闭 VHM AsyncCompute（`r.VHM.UseAsyncCompute=0`），pass 走 `ERDGPassFlags::Compute` | `S1Game/Config/DefaultEngine.ini:345`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:56-59` |
| A6 | 引擎自身的 VT feedback 清空在 `ClearUAVUint` 后显式 `Transition`，证明「clear 后要 UAV 屏障」是引擎既定用法 | `UE5EA/Engine/Source/Runtime/Renderer/Private/VT/VirtualTextureFeedbackBuffer.cpp:94-96` |
| A7 | 修复在 `ClearUAVUint` 与 `Dispatch` 之间补 `Transition(FRHITransitionInfo(buffer, ERHIAccess::UAVCompute, ERHIAccess::UAVCompute))` | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2146-2149` |

### 4.2 为什么必须有序

> `ClearUAVUint` 与后续 compute shader 对同一资源的访问都是 UAV 无序访问；D3D12 要求两次 UAV 访问之间插入 UAV barrier（UE 里表现为 `Transition(UAVCompute → UAVCompute)`）才能保证先后可见性。缺屏障时二者属于未定义顺序，清空操作可以与 `RWFeedbackBuffer[0] = 0` 及随后的 Collect 写入重叠或穿越。

**图 2 缺陷 A：修复前 ClearUAV 与 InitAllBuffersCS 无序（左）与补 UAV 屏障后顺序执行（右）**

> 图版说明：左侧无 UAV 屏障，ClearUAVUint 写全缓冲 0xFFFFFFFF 与 InitAllBuffersCS 写 [0]=0、Collect 写条目之间可重排；右侧在两者之间插入 Transition(UAVCompute→UAVCompute) UAV barrier，顺序固定为 Clear → 置 0 → 写条目。

### 4.3 损坏反馈缓冲的两条路径

- **计数被清回 `0xFFFFFFFF`**：若 `ClearUAVUint` 在 `RWFeedbackBuffer[0] = 0` 之后落地，`[0]` 变成 `0xFFFFFFFF`。Collect pass 里 `InterlockedAdd(RWFeedbackBuffer[0], N, FeedbackBeginOffset)` 返回的旧值从 `0xFFFFFFFF` 开始，`FeedbackPos = 0xFFFFFFFF + (ThreadID + 1)` 以 uint32 回绕到 `[0]`、`[1]`…，条目覆盖计数槽与开头条目（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:411`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:425`）。
- **已写条目被清成哨兵**：若 `ClearUAVUint` 晚于部分 Collect 写入落地，已写条目变成 `0xFFFFFFFF`；CPU 侧 `FeedbackAnalysisTask` 把 `0xFFFFFFFF` 视为空槽跳过（`UE5EA/Engine/Source/Runtime/Renderer/Private/VT/VirtualTextureSystem.cpp:1496-1519`），对应 G16 高度页请求直接丢失。

结果就是 G16 高度页请求稀疏、成脉冲状（现场 1/224、47/224），近处地形所需的高度页没有及时生产/驻留；VHM 采样到错误 mip 的高度，而 Color 路径不受该缓冲影响。

### 4.4 为什么升级驱动才复现、为什么重进不复原

- 违反的是 UAV 内存序要求，属**驱动实现相关的时序竞争**：旧驱动下清空与 dispatch 恰好表现为串行，未暴露；更新驱动后调度/实现变化使竞争显形。这也解释了「别的机器不复现、5090D 新驱动复现」。
- 竞争发生在**每一帧的初始化 pass**，与关卡状态无关，所以退出重进下一把不会修复。

> **验证要点：** 修复后 `ClearUAVUint` 必须先完成，`InitAllBuffersCS` 才能写 `[0]=0`。

## 根因 B：CollectSubdivideQuadsCS 缺 groupshared 屏障（USF 路径，V3 串行）

一句话：`APPLY_LQT_OPTIM=1` 的串行收集 shader 里，thread 0 负责计算前缀和并原子分配 `SubdivideQuadBeginOffset` / `FinalQuadBeginOffset` / `FeedbackBeginOffset`，块结束后没有 `GroupMemoryBarrierWithGroupSync()`，其余 31 个线程立刻读取这些 groupshared 变量。

### 5.1 代码事实

| # | 事实 | 位置 |
|---|---|---|
| B1 | `COLL_THREAD_TOTAL = 32`，每组 32 线程 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:7` |
| B2 | `APPLY_LQT_OPTIM` 硬编码为 1，编译期固定走优化分支 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:269` |
| B3 | groupshared 声明：`NumActiveGroupThread`、`FeedbackBeginOffset`、`SubdivideQuadFlag[]`、`SubdivideQuadBeginOffset`、`FinalQuadFlag[]`、`FinalQuadBeginOffset` | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:193-199` |
| B4 | 优化分支中 thread 0 计算两列前缀和，并对 `OutDispatchArgsBuffer`/`FinalDispatchArgsBuffer` 做 `InterlockedAdd` 写回 `SubdivideQuadBeginOffset`、`FinalQuadBeginOffset` | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:381-407` |
| B5 | thread 0 再做一次 `InterlockedAdd(RWFeedbackBuffer[0], NumActiveGroupThread, FeedbackBeginOffset)`，把组内反馈槽起点写入 groupshared | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:409-412` |
| B6 | 该 `if (ThisThreadID == 0)` 块闭合后原本没有任何 `GroupMemoryBarrierWithGroupSync()`；修复在块后补上 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:413-419` |
| B7 | 其余线程随后直接读 `FeedbackBeginOffset` 计算 `FeedbackPos` 并写反馈条目 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:421-433` |
| B8 | 同一批线程直接读 `SubdivideQuadBeginOffset`/`SubdivideQuadFlag`、`FinalQuadBeginOffset`/`FinalQuadFlag` 写后续缓冲 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:440-460` |
| B9 | 同函数未优化分支在相同位置**有**组屏障，证明优化分支是重构遗漏 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:349-364` |

### 5.2 为什么是数据竞争

> **groupshared 写入只有经过 `GroupMemoryBarrierWithGroupSync()` 才保证对组内其他线程可见。** 没有屏障时，threads 1..31 可能读到 `FeedbackBeginOffset` / `SubdivideQuadBeginOffset` / `FinalQuadBeginOffset` 的旧值（例如初始化时的 0），或读到未完成的前缀和数组。

**图 3 缺陷 B：CollectSubdivideQuadsCS 32 线程 groupshared 可见性（左：缺组屏障；右：补屏障后）**

> 图版说明：左侧 Thread 0 写前缀和与三个 BeginOffset（groupshared）后，Threads 1..31 无 GroupMemoryBarrierWithGroupSync 直接读（VirtualHeightfieldMesh3.usf:425 的 FeedbackBeginOffset、:454/:459 的 SubdivideQuadBeginOffset/FinalQuadBeginOffset）；右侧在中间插入 GroupMemoryBarrierWithGroupSync（VirtualHeightfieldMesh3.usf:418）。

后果：

- `FeedbackPos = FeedbackBeginOffset + (ThisThreadID + 1)` 错位 → 不同组/线程互相覆盖或把条目写到无效槽位，反馈条目丢失或重复；
- `OutSubdivideQuadBuffer` / `FinalQuadBuffer` 写偏移错位 → 细分/最终 quad 数据覆盖，地形网格划分结果异常。

> **修复方式：** 在 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:413` 的 `}` 之后、`#if VHM_WITH_FEEDBACK` 之前插入 `GroupMemoryBarrierWithGroupSync()`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:415-419`，英文注释 + `Engine ZXB` region）。

## 修复内容与验证

一句话：两处改动都在 default CL 迁出未提交；shader 通过 override global shader cache 注入 Test 包体，C++ 通过重编 Test exe 覆盖包体，两项综合后复测通过。

### 6.1 改动一：C++ UAV 屏障

文件 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2145-2152`：

```cpp
RHICmdList.ClearUAVUint(Parameters->RWFeedbackBuffer->GetRHI(), FUintVector4(0xffffffff, 0xffffffff, 0xffffffff, 0xffffffff));
#pragma region Engine ZXB
// [ZXB] 确保 ClearUAV 落地后再由 InitAllBuffersCS 写回计数，避免同一 UAV 写后写竞争
RHICmdList.Transition(FRHITransitionInfo(Parameters->RWFeedbackBuffer->GetRHI(), ERHIAccess::UAVCompute, ERHIAccess::UAVCompute));
#pragma endregion

FComputeShaderUtils::Dispatch(RHICmdList, ComputeShader, *Parameters, FIntVector(1, 1, 1));
```

### 6.2 改动二：USF groupshared 屏障

文件 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:413-421`：

```hlsl
	}

#pragma region Engine ZXB
	// [ZXB] Thread 0 writes the prefix sums and the three BeginOffsets; the other 31 threads read them immediately below.
	// Without this barrier the reads are a groupshared data race, which corrupts feedback/subdivide/final write offsets.
	GroupMemoryBarrierWithGroupSync();
#pragma endregion

#if VHM_WITH_FEEDBACK
```

### 6.3 验证过程

- **Shader 验证**：Test 包体不读 `.usf`，改走 override global shader cache：非 Editor 且非 Shipping 构建优先加载 `Engine/OverrideGlobalShaderCache-PCD3D_SM6.bin`（`UE5EA/Engine/Source/Runtime/Engine/Private/ShaderCompiler/ShaderCompiler.cpp:5347-5368`）。本次以 CL 1346618 生成 184,303,640 字节的 `GlobalShaderCache-PCD3D_SM6.bin` 并改名放到 Test 包体 `Engine/` 下；启动日志出现 `LogShaders: Display: ../../../Engine/OverrideGlobalShaderCache-PCD3D_SM6.bin has been loaded successfully`（`UE5EA/Engine/Source/Runtime/Engine/Private/ShaderCompiler/ShaderCompiler.cpp:5367`）。`LogShaders` 在 Test 构建默认 verbosity 为 Error（`UE5EA/Engine/Source/Runtime/RenderCore/Public/ShaderCore.h:92-94`），需加 `-LogCmds="LogShaders Log"` 才能看到该行。
- **C++ 验证**：不带 `-EnableLQGAPSystem` 重编 Test 客户端（该 Test 包 pak 为标准 AES），用 `stage_exe.py` 覆盖包体 `S1Game/Binaries/Win64/S1Game-Win64-Test.exe`（出厂版备份为 `.orig`）。
- **综合结果**：两项综合后在包体中进局复测，近处地形高度错层消失。

> **归因边界：** 未做「只上 A」与「只上 B」的单项隔离包体复测。归因按「能同时覆盖两条 Collect 路径 + 解释 One-Pass 仍复现 + 解释驱动更新才暴露」锁定 A；B 是 V3 默认串行路径上真实存在的 groupshared 数据竞争（与 A 共用同一反馈条目写入链路），一并修复。

## 两处缺陷的覆盖范围与依赖关系

一句话：A 在两条收集路径共用的初始化 pass 里，B 只在 V3 串行收集 shader 里；综合修复中 A 解释跨路径复现与驱动相关性，B 消除默认路径上的另一处偏移竞争。

| 维度 | 缺陷 A：ClearUAV 后缺 UAV 屏障 | 缺陷 B：groupshared 缺组屏障 |
|---|---|---|
| 位置 | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2145-2152` | `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:413-419` |
| V3 串行（默认，`r.VHM.Version=3`、`r.VHM.WithOnePass=0`） | 命中（`AddPass_InitAllBuffers` 每帧清缓冲） | 命中（`CollectSubdivideQuadsCS`） |
| One-Pass（`r.VHM.WithOnePass=1`） | 命中（共用 `AddPass_InitAllBuffers`） | 不经过（走 `CollectQuadsOnePassCS` → `RecordFeedback`，后者在 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:208` 已有组屏障） |
| 被破坏的数据 | 反馈计数 `[0]` 与条目 `[1..N]` | 反馈写偏移、Subdivide/Final 写偏移与前缀和 |
| 与「One-Pass 仍复现」 | 能解释 | 不能单独解释 |
| 与「升级驱动才暴露」 | 能解释（UAV 内存序依赖驱动实现） | 可叠加放大；但驱动/编译器是否重排 groupshared 读取不是必要条件 |
| 与「Color 正常、重进不复原」 | 能解释（每帧初始化、Color 不经过该缓冲） | 能解释（每帧收集、Color 不经过该缓冲） |

> 结论：主线根因按 **缺陷 A** 记录；**缺陷 B** 是同一链路（V3 默认路径）的并发缺陷，必须一并保留修复。两项综合后复测通过。

## 已知残留与后续建议

- **旧 V1 路径存在同形态代码**：`VirtualHeightfieldMesh::AddPass_InitBuffers`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:1959-1986`）在 `ClearUAVUint`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:1984`）后直接 dispatch `InitBuffersVHM_CS`，同样没有 UAV barrier；该路径由 `r.VHM.Version == 1` 触发（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:699-701`），默认 3 不走。若后续还有 V1 分支或回退需求，建议同样补 `Transition(UAVCompute→UAVCompute)`。
- **工程 `r.VHM.UseAsyncCompute=0`**（`S1Game/Config/DefaultEngine.ini:345`）是此前为规避 VHM 闪烁保留的开关，与本次两处缺陷无直接因果关系，本次未改动。
- **排查中排除的方向**：

- PF_G16 池容量（`S1Game/Config/DefaultEngine.ini:535`，`SizeInMegabyte=2` 条目）：本次两处修复未改任何 VT 池配置； - VHM 顶点采样 LOD 推导 / 页表 floor-ceil 采样：未改 shader 采样逻辑； - 仅 groupshared 屏障：`r.VHM.WithOnePass 1` 仍复现，已排除单一根因解释。

## 附录：变更与引用基线

- **工作区**：`F:\GR_Release_F`，`Engine/Build/Build.version` 的 `Changelist` = 1346618（`++GR+release`），本文引用行号以该工作区当前文件为准；depot 最新 CL 已推进，他人提交可能引起行号漂移。
- **P4**：两个修改文件已在 workspace `DJANGOZHAN-PCFW_GR_release_F` 的 default CL 迁出（edit），未 submit；两文件同时提示 `also opened by guozhijun@GR-shiyu-release`，提交前需协调。
- **改动文件清单**：

- `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshSceneProxy.cpp:2146-2149`） - `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh3.usf:415-419`）

- **验证产物**：Test 包体 CL 1346618；shader override `Engine/OverrideGlobalShaderCache-PCD3D_SM6.bin`（184,303,640 B，SHA1 `eabbb626c4196c0ce9fdb0ebc70fe2e906eb0c78`）；重编 exe `S1Game-Win64-Test.exe`（301,458,944 B）。
- **shader override 生成命令**：`UnrealEditor-Cmd.exe S1Game.uproject -run=CookGlobalShaders -platform=Windows ...`（基于 CL 1346618 源码）。
