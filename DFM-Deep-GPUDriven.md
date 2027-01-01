# DFM-Deep-GPUDriven：GPUDriven 与 GPU 实例剔除深度复核

**版本边界**　国服 Android `1.201.37119.49`，Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`，快照 ELF `F:\dfm-re-kit.tar\dfm-re-kit\binaries\1.201.37119.49\libUE4.fix.so`，561,598,896 字节，SHA-256 `47acb56537a01bbe21b8f957080c3de11e5521c36a9a45e6a0b2d6675841d49e`，`.text` 虚拟地址 `0x07E7BDD0..0x1BAA9FC8`。历史抓帧版本未知，与同版静态实现分开标注。

**一句话结论**　本地材料已经闭合“组件开关 → Proxy 候选门 → CPU 阈值/区间与候选对象 → 距离与视锥/HZB/LOD Shader → 间接参数布局 → Vulkan `vkCmdDrawIndexedIndirect` 消费接口”的大部分静态链路。四条 GPUDriven Compute Shader 的类型、参数布局、工厂与 16 份代码可核对，但本版没有找到它们的运行期 ShaderResource 查询、逐帧填表、RDG 任务或 Dispatch 调用点。15 份历史帧的 65 次直接 Dispatch 全部归类，35 次精确命中当前曝光等程序，30 次属于大气透视、UBO 参数填充与曝光直方图三类，均与当前 GPUDriven 不相容。现有证据不能证明该版实机执行过 GPUDriven，也不能给出真实剔除率、GPU 耗时、带宽或回读成本。

## 1. 证据等级与本轮复算

|等级|含义|本报告中的例子|
|---|---|---|
|静态实现|当前 `.49` ELF 精确指令、SDK 符号、包内配置和归档 Shader 代码|距离缩放写者、HISM 组件字节、四类 CS 代码与接口|
|静态配置|包内 INI 或外部 PerfGear 文件写值，不等于运行真值|`DefaultScalability.ini`、`AndroidDFMPerfGearSettings.json`|
|纯模型与反例|按已核代码等价复算边界，用于证伪，不冒充实机样本|缩放/Nan、距离覆盖、LOD 抖动越界、ForceLOD、HZB mip 分布|
|历史观测|15 份可读 RDC 导出，包版本未知，不能当同版同帧|3,489 次 DrawIndexed、65 次直接 Dispatch、30 次未匹配全归类|
|推断或缺口|缺同帧资源身份、运行 CVar、写者或 GPU 计时|R+172 有效值写者、M 槽/位图生产、四 CS 最终提交与实际成本|

独立复算入口为本题录 `verify_gpudriven.py`。默认模式检查快照、141 条精确指令、16 份 Shader 归档及 8 组模型，输出 `result.json`。`--scan-cvars` 另以 NDK `llvm-objdump` 流式反汇编整段 `.text`，复算静态 CVar 访问面并写 `cvars_scan.json`。最终联跑实际退出码为 0，读取 `82,883,437` 行 objdump、`82,880,815` 行指令、`16,766,541` 行构址，并审计 26 个目标；`cvars_scan.json` SHA-256 为 `945ff9c5236adca1c6d8e33da027b8e05574abede46636ac735259de9d775767`，含扫描摘要的当前 `result.json` SHA-256 为 `8204cd61d7f5f8ee312d36ba2ad15e4a440f85ef5533499bf979bcd3c8620fa4`。历史 Dispatch 分类由 `unmatched_review.py` 复跑，退出码为 0，当前 `unmatched_result.json` SHA-256 为 `694d44a7f2a18d66a96284bfed50883961d8bcab32ee0f916c4e8b629adaf26e`。既有只读工具 `gpudriven_dispatch.py`、`gpudriven_usage.py`、`hzb_variants.py --detail`、`hzb_footprint.py --suite`、`visibility_followup.py --full` 本轮均实际重跑，退出码为 0。

## 2. 从实例数据到 Proxy 门控

### 2.1 HISM 开关到组件与 Proxy

`des.Batch.EnableHISMGPUDriven` 在 `0x8FB4A10` 注册，值存直接变量 `0x1F014AF0`。构造/初始化路径 `0x127C83F8` 引入该 CVar 读取，`0x127C8448 ldrb w8,[x8,#2800]`，`0x127C845C strb w8,[x19,#2384]`。SDK `Engine.hpp:28494` 把 `UInstancedStaticMeshComponent::bUseGPUDriven` 放在 `+0x950`，即十进制 +2384。这里闭合了注册名到组件字节的静态写入链。

Proxy 生成侧，`0x107FB8B0..B8C8` 与 `0x107FBF30..BF3C` 用 `r.GPUDriven.Enable1 != 0` 与组件 +2384 非零共同生成 `P+1928`。候选入口另算 `w25 = (*(0x1F5A8534)==0) ? P+1928 : 0`。`OnlyGPUPath` 快路还要求 `w25!=0`、`OnlyGPUPath!=0`、`Enable1==1`、视图字节 `+9106==0`，之后继续检查 `[P+2032]+8`、`P+2456`、`Shadow` 等。合成反例：`Enable1=2` 且组件字节非零时 `P+1928=1`，但候选要求 `Enable1==1`，因此不放行。该算例只区分条件，不能推断实机取值。

### 2.2 Proxy 动态记录与其余 Enable1 读者

`Enable1` 直接地址 `0x20425430` 的 11 个静态 reader 已逐一定位。除 Proxy/候选门控外，`1ACDF7B4` 准备参数后尾跳 `1ACDF8E0`，实际 owner 经 `1ACE5AD0→1ACE5C64→1ACE86BC→1ACE8EE0→1ACDF8E0`。该函数经 `1AD04BA8` 管理 `P+2464` 的 96 字节元素数组并写两套 Proxy/LOD 动态元素。`1AD03C58` 检查门后转调试/统计 `1ACB74A0` 或尾跳 `1AD03D5C`，后者写另一套 `P+2464` 投影/包围记录。`1ACE5670` 是纯选择器，条件成立返回 `P+2072`，否则返回全局空对象 `0x20425C60`。这些路径静态上处理组件、代理与统计字段，未写 R/M。

### 2.3 全 `.text` CVar 静态访问面

扫描只跟踪直接 `ADRP/ADD/MOV` 构址及简单内存寻址，调用清除非保留寄存器，无条件分支清空，条件分支保守延续。它区分直接变量地址与保存 CVar 对象指针的全局槽。对槽的 STORE 是注册对象指针写入，LOAD 才是从槽取对象或标量，均不等于运行时代码执行。26 个目标里 12 个有静态 reader，14 个只见注册槽 STORE；这只是该版整段 `.text` 的直接跟踪结果，不覆盖任意寄存器别名、运行期反射或外部输入。

|CVar 或类别|直接地址或指针槽|全 `.text` 静态 reader|
|---|---|---|
|`r.GPUDriven.Enable1`|直接 `0x20425430`|11 处：`1044AEF0`、`107FB8B8`、`1ACDF7C4`、`1ACDF920`、`1ACE0F84`、`1ACE2FB4`、`1ACE3CA4`、`1ACE447C`、`1ACE5688`、`1AD03C68`、`1AD03D9C`|
|`CpuCalcMinLod`|直接 `0x1F5B2F04`|`1ACE1B0C`、`1ACE3408`、`1ACE3F34`、`1ACE46D4`|
|`GpuCalcMinLod`|直接 `0x1F5B2F08`|`1ACE1D08`、`1ACE35E0`、`1ACE3F7C`、`1ACE4720`|
|`MinInstanceToSplit`|直接 `0x1F5B2F0C`|`1ACE3F58`、`1ACE46FC`|
|`ShadowMinInstanceToSplit`|直接 `0x1F5B2F10`|`1ACE3FE4`、`1ACE4788`|
|`des.Batch.EnableHISMGPUDriven`|直接 `0x1F014AF0`|`127C8448`|
|`DeferredCulling` / `NumOptimizeDrawCalls`|槽 `0x20425490` / `0x204254A8`|`1ACE3068` / `1ACE3078`|
|`OnlyGPUPath` / `Shadow`|槽 `0x20425460` / `0x20425478`|`1ACE0F94` / `1ACE3048`|
|`CVarGPUDriven_ForceGPUVis`|槽 `0x20425448`|`1ACE0EC0`、`1ACE3094`|
|`Debug`|槽 `0x2041EE48`|`1ACB74C0`、`1ACB7574`|

同次扫描对 `FrustumMethod`、`ReadbackFunction`、`Log`、`CullingMode`、`ForceLOD`、`Debug.DrawCommands`、`Debug.Statisic`、`Debug.CullingInfo`、`Debug.LodInstances`、`Debug.OutputResult`、`FreezeCulling`、`OpenWorld`、`r.EnableHISMHZBSubmit`、`ParallelInstancing` 只见注册 STORE，未见全局槽直接 LOAD。该结论限于这版 `.text` 的直接寄存器跟踪。`ForceLOD` 已出现在 Shader 内部参数字段，`r.EnableHISMHZBSubmit` 另有按名查询路径，因此不能把“未见直接 reader”写成“无消费者”。

### 2.4 CPU 递归拆分与连续区间合并

旧证据与当前逐指令检查一致：`V = foliage.MinVertsToSplitNode`，注册实参为 8192，包内 `DefaultEngine.ini:1136` 为 1024，运行时值未知。逐项表基数 `B[i] = d[i]==0 ? 2 : trunc(V/d[i])`，`d[i]` 为对象 `+124` 的 32 位量，变量名与逐 LOD 顶点规模相符。两处递归体的阈值条件为：令 `S` 为对象字节 `+2456` 非零，`F` 为 `w6` 最低位，`M`、`H` 为两项拆分设置，则 `F=1` 用 `B[i]`，`F=0,S=0` 用 `B[i]*(M!=0 ? M : 1)`，`F=0,S=1` 用 `B[i]*H`。`ShadowMinInstanceToSplit=32` 只在特定分支充当乘数，不能当固定每批实例数。

节点步长 64 字节，按闭区间长度与阈值比较并递归。区间合并检查“已有末项结束值 +1 是否等于新开始值”，相等则扩展，否则追加，该步骤未排序或去重。`0x1ACE34D8–34E0`、`2B2C–2B34` 把区间上下文交给 `0x1ACD8D44`，下游按 `16/144/304/272` 等偏移读取。这里证明 CPU 能形成区间与 LOD 子项计数，尚缺把它写成 `ClusterInstanceBuffer` 的上传与资源身份。

## 3. 路由、开关与 CPU 回退

到达 `0x1ACE3064` 后，`w20 = (DeferredCulling != 0 && NumOptimizeDrawCalls == 1)`。`NumOptimizeDrawCalls=2` 不满足等于 1。`ForceGPUVis` 非零时强制 `w8=1`，否则 `w8=w20`。

|输入例 `(Deferred, Optimize, Force)`|`w20`|`w8`|`P+2424` 八标志|已核路径|
|---|---:|---:|---|---|
|`(1,1,0)`|1|1|全 1|`3710` 尾跳 `1ACE0850`|
|`(1,2,0)`|0|0|全 0|CPU 递归，之后可在 `3720` 条件调用|
|`(0,0,1)`|0|1|全 1|置 `[sp+180]=1` 走 CPU 递归，仍可能后入 `1ACE0850`|
|`(0,0,7)`|0|1|全 1|同上，非零值不按数量解释|

`w20=1` 快路也可先尾跳 `1ACE0850`，其他情形保留 CPU 递归并在返回后按对象、视图和栈标志决定是否再进 `1ACE0850`。因此两级不能画成固定先后。配置层还登记了 `r.GPUDriven.ReadbackFunction` 默认 2、`OpenWorld`、`ParallelInstancing` 等，但无同版现场装配与回读记录。

## 4. 距离缩放缓存与记录公式

### 4.1 同一全局槽的写者

`0x1B1C0864` 直接返回 `0x2045B5B8`，调用点读取 `+28`，得到 `0x2045B5D4`。写者为 `0x110DF11C`，调用者 `0x110DE968`、`0x121F7120`。正常有限分支：

```text
V = max(r.ViewDistanceScale, 0)
S = ApplySecondaryScale >= 1 ? max(SecondaryScale, 0) : 1
g = V * S
*(float *)0x2045B5D4 = g * g
```

`110DF464` 相乘、`110DF480` 平方，正常写路 `110DF574` 与 `110DFD2C` 都是 `stp s9,s14,[x21,#28]`，`x21` 在 `110DF4A0/4A4` 明确指向 `0x2045B5B8`。纯模型边界：`(0.8, Apply=1, Secondary=0.5)` 得 `g=0.4`、槽值 0.16。`Apply=0` 时 S 固定 1。负值 `FCSEL GE` 取 0，NaN 不满足 GE 同样取 0，正无穷平方得无穷。这里是 IEEE 浮点模型，实机异常值与写线程仍缺观测。

`1ACB78D4/E0` 第一次调用后读 `g1`，`1ACB792C/30` 第二次调用后读 `g2`。两读取同一地址，静态地址本身不能证明两次之间槽未更新。两条读取之后进入互斥公式分支，不会把两个值相乘。

### 4.2 记录距离

`s = foliage.LODDistanceScale × component.float_at_2768`，非正取 1。`d2 = g2 × InstanceEndCullDistance × s`，非正取 200000。若 `StaticMesh` 存在且 `StaticMesh.CullingDistance>0`，最终 `d = g1 × StaticMesh.CullingDistance`，该覆盖分支不再乘 `s`。最终经 `fcvtzs` 写入记录块，块位于 `R+104`，距离在块 `+20`，即 `R+124`。这里修正了早期把 `g1/g2` 理解为可能混入同一次乘法的说法。

模型要点：`g1=g2=1`、结束距离 1000、s=2 得 2000，网格覆盖 600 得 600。取 `g1=2,g2=7,foliage=3,component=4,end=999,mesh=600`，最终为 `2*600=1200`，预覆盖值 83916 被完全丢弃。`g1=2,g2=1,end=1000` 无覆盖得 1000，说明没有另一条乘以 g1 的额外项。

静态配置层中，`DefaultScalability.ini` 的 ViewDistanceQuality 0–3/Cine 为 `0.4/0.6/0.8/1.0/10.0`。`AndroidDFMPerfGearSettings.json` 的 Level1–6 对 `r.ViewDistanceScale` 与 `foliage.LODDistanceScale` 均写 1，`foliage.OnlyLOD` 与 `ForceLOD` 均写 -1。这些是不同配置层，覆盖优先级和运行帧实际档位仍需现场 CVar 回读。

## 5. M、R 记录、候选与 CPU 侧命令参数

### 5.1 FScene 内嵌 M 的来源

FScene 表 `0x1E9A76F0` 的 `+1248` 指向 `0x1A2FCA7C`，返回 `this+20176`。本轮又定位 `P+792` 的明确写者：`10810520` 是 Proxy 基类构造体，在 `10810568 bl 10f679a0` 进入更底层构造。后者 `10f679d8` 把 `x1` 记作组件、`10f679e0` 把 `x0` 记作 P，然后 `10f68680 ldr x9,[x20,#240]`、`10f68688 ldr x9,[x9,#440]`、`10f6868c str x9,[x19,#792]`，把组件→容器/World `+240`→Scene `+440` 写入 `P+792`。`10f68eac` 在同一构造中再次读取并取 `[x9,#8]`。因此 `1ACE0850` 从 `[P+792]` 取对象并调用虚表 `+0x4E0`，对应 FScene 的 `+1248` getter，返回 `S+20176` 作为 M。M 的精确 C++ 类型名仍未知，位置与来源已闭合。

构造 `0x119C82F8` 首次清零 M：`M+520` 首指针、`M+5064` 有符号槽号、`M+876` 起 1028 字节及后续 `[1904,4988)` 3084 字节。`M+520` 为空时即使槽号为 0 也退出。位图区按 `880+4*(D>>5)` 计，D=8192 会落到 +1904 的下一初始化段，所以 8192 是首次清零边界推导值，尚无生产者长度约束证明它是硬上限。

### 5.2 240 字节记录与复制语义

`1ACB71BC` 收集组件/LOD 数据，调 `1ACB7830` 构造 96 字节 Q，再调 `1ACB79AC` 构造 240 字节 R 并把 Q 复制到 `R+104`。`1ACB763C` 按 240 字节步长把 R 插入 M 的所有者数组并原子更新计数，`1ACB75F4` 以 24 字节哈希节点查回 `基址+索引*240`，删除时末项补位。

`1ACB788C` 生成 `x8=0xffffffff3f800000`，`1ACB7898 stp x8,xzr,[x0,#64]`，使 `Q+64=1.0`、`Q+68=-1`，即 `R+172=-1`。`1ACB7AFC`、`1ACB7CC8` 写 vptr `0x1EB58560` 并 memcpy 96 字节，保留 -1。`1EB58560` 实际只有 `+0` 析构 `1ACB7450`、`+8` 删除析构 `1ACC680C` 两个槽，+0x10/+0x18 为零，`1EB58580` 起已经是另一对象的虚表，不能把相邻表方法当作 R 的方法。

`1ACE0850` 入口先检查 `M+520+32*signext(M+5064)` qword 非空，再查 R。`1ACE0930` 读 `R+172`，等于 -1 时直接退出。非 -1 路径把 `M+168/176/184` 分别写到 `R+176/184/192`，并更新 Q 的其他字段，但不写 Q+68。集群内固定 `#172` 只有这一处直接读，固定 `#68` 的写入都能归到 208 字节网格元素 E 或异型对象。宽向量候选 `1ACC1B48` 无 R vptr 证据也不能确认为写者。全二进制仍有难以按对象归因的立即数写入与复制路径，因此有效非负值的生产是本地静态缺口，必须用写断点、GPU 回读映射检查或同帧内存快照才能闭合。

### 5.3 候选 D、位图与网格元素 E

非 -1 时，`D = R+96 + Σ较低 LOD/前序记录子项数 + j`。若 `M+876!=0`，读取 `u32(M+880+4*(D>>5))` 的 `D&31` 位，零位直接跳过当前候选。筛选跳过时 D 继续递增，不压缩序号。`M+876==0` 完全绕过位筛选，但仍绕不过槽和 R+172 两道门。

选中候选写入 CPU 网格元素 E，若批次 `+144` 为空则选批次本体。`E+68=0`、`E+96=D`、`E+120=M+184→R+192` 指向对象的首项指针、`E+128=20*D`，`E+56=R+104`。`1044ADA0` 的正路径在条件满足且 `R+172` 有效时提供：`InstanceToRenderIndexBufferSRV=[Q+80]`、`FirstInstanceIndexBufferSRV=[Q+72]`、`InstanceToRenderStartIndex=&Q+68`、`DrawIndex=&E+96`、`IsGPUDriven=1`。备用路径置 `IsGPUDriven=0`，使用 `[0x20427180]` 与 `[0x20427160]`，这两个全局地址由 `134EEADC` 公共函数写入。同名缓冲区与两个 SRV 的静态对位不能证明同帧资源身份。

## 6. Culling、Instancing 与 BuildDraw Shader 逐项语义

### 6.1 16 份程序与四类职责

四类共 16 份不同代码，均 `local_size=64×1×1`，由两端归档及索引 SHA-1 核实：

|阶段|Vulkan Global|GLES Global|已核职责|
|---|---|---|---|
|Clean|`vk:348`|`gles:446`|每个 X 清三个缓冲目标，无可见长度判断。参数元数据为 NumLodBuffer、DebugBuffer、NumDrawBuffer。其 NumDrawBuffer 与 BuildDraw 的 NumDraws 名称不同，绑定同址未证|
|Culling|`vk:1887/2316/3233/1114`|`gles:1600/2938/1664/3209`|每 X 处理一簇，距离/盒体/HZB/LOD 筛选，向 NumLodBuffer 原子预留并写 FinalCluster|
|Instancing|`vk:1237`|`gles:560`|每 X 展开一条 FinalCluster，对应两个编译排列共用各端同一程序|
|BuildDraw|`vk:1563/980`|`gles:611/661`|每 X 处理一个间接绘制候选，写命令计数、首实例前缀与 NumDraws 位图|

Culling 四排列为选 mip 方法 × 是否带 `CullingMode` 位测试。PID 0/1 为浮点 mip，PID 2/3 为整数 mip，PID 1/3 带 `CullingMode&1/2/4` 三条放宽路径，也是调试计数更多的变体。注册回调按低位区分 DEBUG 宏、次低位区分整数 HZB，Instancing 两排列共用代码。旧 PSO 档案两端各 27、18 条 Compute PSO，当前 `hzb_variants.py` 复核 Vulkan 95,674 行、GLES 5,991 行，GPUDriven 与 HZB 构建消费匹配均 0。缓存未覆盖不能证明实机未运行。

### 6.2 Culling 输入输出与剔除条件

`ClusterInstanceData` 为 56 字节逻辑记录，依次含 `FirstIndex`、`GPUInstanceBuffer_FirstIndex`、`GPULodBuffer_FirstIndex`、`NumInsatncesAndNumLods`（原文拼写）、`BoundCenter vec3`、`SphereRadius`、`BoundExtent vec3`、`CullDistance`。`FinalClusterInstanceData` 为 32 字节，前四个 uint 加 `LocalIndex uvec4`。`vk:1114` / `gles:3209` 的 set0 binding 0–8 顺序为三组 cbuffer、HZB、ScreenSizePerLodBuffer、DebugBuffer、NumLodBuffer、FinalCluster、Cluster。字段总宽是 Shader 逻辑布局，不能直接当每帧上传字节数。

距离拒绝条件为 `distance(BoundCenter,ViewPoint)-SphereRadius > CullDistance && (CullingMode&1)==0`。边界相等不拒绝，位 2 或位 4 不覆盖距离条件。另有盒体/平面测试，失败且 `(CullingMode&2)==0` 才拒绝。8 个包围盒角点乘 `LastViewProjectMatrix` 并除 W，记录最大 Z 与 XY 范围。球形快速放行的 GLSL 为 `lessThan((ViewPoint-BoundCenter)^2, vec3(SphereRadius^2)).x`，只取 X 分量。反例：中心 `(0,0,0)`、半径 1、视点 `(0,10,10)` 的三维距离远大于半径，X 分量仍为 0，因此该子条件成立。它只是一个 OR 分支，不能简写成“视点在球内”，也不表示最终必可见。

### 6.3 HZB 16 次采样与两条选层

四份 Culling 代码均有 16 处静态 `textureLod`。Vulkan `vk:1114` 与 GLES `gles:3209` 行号见旧报告，均为 16。选层有两种算法：

1. 浮点路径以 `HZBSize` 缩放投影矩形，取长边一半，先算 `a=max(ceil(log2(longest/2)), HZBUvFactor.z)`，试 `b=max(a-1,0)`。细一级若两轴在 `2^b` 下覆盖 `ceil(max)-floor(min)<=4` 就选 b，否则选 a。采样沿轴取全跨度三等分含端点，16 个调用点。
2. 整数路径按整像素边界、右移一次得闭区间，候选 `m` 由 `hi-lo` 最高位推得，任轴 `(hi>>m)-(lo>>m)>3` 则 m 加一。每轴取 `min(Lm+i,Rm)` 四位置，因此 16 次调用可能落到 1–16 个不同坐标。缩放位模式为 `2130706432 - floatBitsToInt(N) + (m<<23)`，对正常正数 `N=2^e(1+t)` 相对精确 `2^m/N` 的比值为 `(1+t)(1-t/2)`。

复算反例：1920×1080 屏幕投影到 1024² HZB、z=0，整数与浮点选层差 `-1` 占 1.38%，同层 58.08%，浮点粗一级 39.75%，粗两级 0.78%，整数 16 个坐标全不同占 4.63%。严格 2:1 等比例与整像素条件下两算法可同层，一般比例既有更粗也有更细。N=1536 生成缩放比 1.125，N=1024/2048 的 2 次幂在正常结果域精确。HZB 失败时 `CullingMode&4` 可放行。上述是数学与 Shader 静态模型，不含真实纹理采样、过滤、精度、齐次裁剪、缓存命中或带宽。

### 6.4 HZB 构建 48 编号与 36 份代码

每端 `FHZBBuildCS` 48 个编号映射 36 份代码，参数为 3 种输入（P 仅 Parent、V 仅 VisBuffer、PV 混合）× 3 种输出（Furthest、Closest、两者）× 4 种层数（1–4）。位 0 选最远 F，位 1 选最近 C，位 2–3 为层数减一，高两位映射 P/PV/V，PV 两种编号共享同一代码。完整层数样本 `vk:3195`/`gles:1131` 为 `8×8×1`，先算每组 64 个坐标，再按 lane 条件递减为 16、4、1 个活跃线程，最多 4 层。方向为最小深度写 Furthest、最大写 Closest。多层版本只有首层之后的一次组内 barrier，不能解释成每层都有屏障。

GPUDriven Culling 消费 `HZBTexture` 并取 16 次采样最小值，方向与最远深度相容，但静态绑定未证明它来自哪个构建编号、哪种输入或哪一帧。`LastViewProjectMatrix` 名称支持历史视图用途，仍需同帧资源身份确认。

### 6.5 单 LOD、抖动原子预留与越界边界

`UseDitheredLOD<=0` 时，Culling 按距离阈值逐级降低选定 LOD，对 `NumLodBuffer[LOD]` 执行 `imageAtomicAdd(..., n)`，返回旧值写入 Final 的起始索引。Instancing 按更低 LOD 求前缀，再为该簇写出映射，内层每索引循环上限为 1，不能把 Culling 的 n 次计数预留理解成 Instancing 每索引展开 n 份。

抖动分支从 `u15` 解出每簇实例数 n、上界、下界。经阈值循环后 `upper=min(i144,n_lods-1)`、`lower=max(i143,minLod)`。`if (upper-lower>=4) upper--` 只减一次，然后闭区间 `lower..upper` 每项原子加 n，并把每次返回旧值写入 `int t137[4]`，最后只把 `t137[0..3]` 装入 `LocalIndex uvec4`。因此：

- 原差 0..3 不减，项数 1..4。
- 原差 4 减一后为 4 项，正好填满。
- 原差 5、6、7 减一后仍为 5、6、7 项，第 5 项起 `t137` 写入超出声明范围，GLSL 对越界写不保证结果。
- 合成反例 n=3、区间 3..12，原差 9，减一后 3..11 共 9 项，可确定会发出 27 次原子加，且后 5 次局部槽写入越界。该输入仅证明 Shader 公式边界，无生产证据表明会触发。

### 6.6 BuildDraw 与 ForceLOD 顺序反例

BuildDraw 对候选 x 从只读纹理取 `(k,lod)`，命令缓冲槽 `u6=5*x+1` 写入 `NumLodBuffer[k]`。该值非零时对 `NumDraws[x/32]` 原子 OR `1<<(x%32)`。随后写 `DrawIndirectCommandFirstInstanceBuffer[x]` 为 `Σ NumLodBuffer[k-j]`，正常 `k>=lod`，`k=0` 有特判，`0<k<lod` 会发生无符号下溢，模型对后者拒绝预测。最后若 `ForceLOD>=0 && lod!=ForceLOD`，将槽 `5*x+1` 清 0，但不撤回已置的位图位。

反例：`NumLodBuffer=[2,3]`、`x=32,k=1,lod=1,ForceLOD=0`，槽 161 先写 3 后清 0，NumDraws 第 1 个 32 位字 bit0 仍为 1，首实例前缀为 2。位图置位数、调试计数与最终非零命令数必须分开测。正常 `ForceLOD=-1` 时同输入槽 161 保持 3。`vk:980`/`gles:661` 为带额外 Debug 原子加的代码，`vk:1563`/`gles:611` 为另一编译变体，静态计数不能换算执行次数。

## 7. 四类 CS 的注册、元数据与提交链边界

四类各有一条注册，均向 `0x13ACE4B4` 传入类型名、类型对象、`w5=7` 和各自排列数。工厂均分配 280 字节运行时对象，安装派生 vptr，调一次性 `__cxa_guard` 元数据初始化，再进通用构造 `0x19AC7678`。

|CS|注册点 / 类型对象|排列数 `w6`|工厂 / 元数据初始化|静态 FParameters 描述|字段数 / 字节|
|---|---|---:|---|---|---|
|Clean|`19D9A404` / `203048F0`|1|`19D70024` / `19D7EA14`|`2030A998`|3 / 32|
|Culling|`19D9A494` / `20304A70`|4|`19D70230` / `19D7EDB8`|`2030AA38`|21 / 432|
|Instancing|`19D9A514` / `20304BF0`|2|`19D704FC` / `19D7FB54`|`2030AAD8`|7 / 48|
|BuildDraw|`19D9A594` / `20304D70`|2|`19D7075C` / `19D80128`|`2030AB78`|8 / 64|

派生 vptr 分别为 `1E97B568`、`1E97B5B0`、`1E97B5F8`、`1E97B640`。`2030A998/AA38/AAD8/AB78` 是静态元数据描述，280 字节对象是工厂运行时构造，两者都不是每帧 GPU 参数缓冲。Culling 元数据候选字段含 ViewPoint/矩阵/平面/HZBSize/缩放、CullingMode、ForceLOD、UseDitheredLOD、HZB 与其他缓冲。Instancing 为 48 字节、BuildDraw 64 字节，偏移是 CPU 元数据布局，不能直接认定为 UBO 上传偏移。

同版确有完整计算提交设施。阳性对照 `FHZBBuildCS` 从 `1A383460` 按类型 `203A1A98` 与 32 字节记录双键查询，取运行期 ShaderResource，准备 160 字节参数并写 704 字节 RDG 任务，虚槽 `1E9AC2D8→1A38C704` 算 `ceil(X/8)` 与 `ceil(Y/8)`。通用命令对象 vptr `1E8E5908` 保存 shader、参数和 XYZ，虚槽 `1E8E5930→1958853C→19A66414` 最终经 RHI command context `ldr x4,[x9,#32]; br x4` 调用后端。四个 GPUDriven 类型在注册、工厂和元数据初始化之外未找到对应运行期查询或任务构造。相邻 `TGPUSkinCacheCS`、GPU Sort、GPUFFT 以及五个同尺寸分配器均已排除。结论止于“实现、元数据与对象构造存在”，没有静态证据证明设备每帧执行它们。

## 8. 间接参数到图形绘制消费

CPU 元素 E 的 `+68/+72` 送入绘制命令 C 的 `+216/+220`。当 `E+68==0` 或 `E+120` 非空时，`E+120/E+128` 复制到 `C+224/C+232`，`C+240=1`。选择参数时 indexed 分支优先外部 A 的指针与非负字节标志，否则使用 C 的缓冲引用与 `20*D` 字节偏移。

立即路径走上下文虚槽 `+960`，排队路径把索引缓冲、参数缓冲、偏移放命令对象 `+16/+24/+32`，执行槽 `1E8E5930` 类似的表项最终汇到 `19A664AC`，仍走 `+960`。Vulkan 后端 `19559604` 的验证函数成功后绑定索引缓冲，从参数缓冲对象取句柄与基址偏移，32 位加上传入字节偏移，调用以名称解析的 `vkCmdDrawIndexedIndirect`，`drawCount=1`、`stride=20`。若前段已把 `20*D` 作为偏移传入，应直接给 `+960`。相邻 `+944` 会把传入序号再乘 20，串联两路会双乘。非索引 `+936` 走 `vkCmdDrawIndirect`，步长 16。上述为静态字段传递，没有同帧参数缓冲身份证明。

## 9. 历史 15 帧的 Dispatch 全量归类

历史导出含 15 份可读帧，第 16 份 `烬区/Pos3_low.rdc` 的损坏来自旧报告，本轮未重开原 RDC。结构化导出共 3,489 条 `vkCmdBindIndexBuffer`/`vkCmdDrawIndexed`，65 条直接 `vkCmdDispatch`，无 `vkCmdDispatchIndirect`、间接 Draw 或 ExecuteCommands。35 条当前完整 SPIR-V SHA-256 精确匹配 5 个当前程序，30 条归并为三个历史程序：

|未匹配历史 SPIR-V 前缀|次数|结构分类|LocalSize / Dispatch|与当前四类 GPUDriven 的关系|
|---|---:|---|---|---|
|`d7af5fe1323a`|15|大气透视体纹理生成，480B 动态 UBO、两个 sampler2D、image3D 输出|`4×4×4` / `8×8×1`|四类均不相容，当前功能近似 `FRenderCameraAerialPerspectiveVolumeCS`，完整 SHA 不同|
|`568d1c11c6fb`|10|32B UBO 参数化条件填充 writeonly r32ui UAV，写缓冲 214 `[64,72)`|`64×1×1` / `1×1×1`|仅 LocalSize 数相同，绑定/操作码/接口不相容，无 SSBO/原子/间接参数|
|`c369aa73dc8c`|5|272B UBO、HistogramBuffer 64 档与 EyeAdaptationBuffer，输出新曝光四浮点|`1×1×1` / `1×1×1`|四类均不相容，当前功能近似 `FMobileHistogramEyeAdaptionUseBufferCS`，模块大小与 SHA 不同|

`568d` 同帧链为 `568d → vk:3176 → vk:1177`，先写入 8 字节区间，随后当前完全匹配的 `FPostProcessAverageLuminanceCS_ES2` 对同区间原子累加，再由 `FBasicEyeAdaptationUseBufferCS_ES2` 读取。反编译显示旧报告“清零”应修正为 UBO 控制的条件填充，导出未保存动态 UBO 字节，不能静态断言 count 恰为 2 或 value 恰为 0。`c369` 五帧前有完全匹配的 `vk:1511 FMobileHistogramCS` 写同 256 字节直方图。35 条命中组另含 `f30ef217e256→vk:1177`，不能误计入未匹配。

全部 8 个历史原始 SPV 通过 `spirv-val`，1,051 个导出文件逐个 SHA-256 与清单一致。当前四类为 `[64,1,1]`，Clean 需 3 个 R32_UINT 写目标，Culling 含 3 UBO/2 SSBO/HZB/原子，Instancing 含 2 UBO/1 SSBO/两图像读写，BuildDraw 含间接参数纹理缓冲/原子 OR，因此三类历史程序均排除。历史包版本和符号名缺失，未匹配只表示当前 734 个 Vulkan Compute 无同一完整 SHA，不能外推到未知版本全局关闭。

## 10. GR 对照与可证伪验证方案

GR 5.5.4（CL1374017）没有 DFM 的 `r.GPUDriven.*` 或 `FGPUDriven`，只作缓存同步模型对照。`UE5EA/Engine/Source/Runtime/Engine/Public/UnrealEngine.h:390–430` 定义 `FCachedSystemScalabilityCVars`，注释说明渲染线程读取、主线程写入并在变更时 `FlushRenderingCommands()`。`UnrealEngine.cpp:868–1015` 的 `ScalabilityCVarsSinkCallback` 先更新本地副本并比较，变更前刷新渲染命令，最后发布 `GCachedScalabilityCVars`。DFM `110DF11C` 的“重算全局 g 与 g²，再供两个读取点取用”与之同构，可用来验证缓存发布模型，不能当作 DFM 已执行证明。

以下均为待在有授权环境执行的证伪方案，本会话未接触设备或在线采集：

1. **缩放写入与读取**　同版抓取时读取 `r.ViewDistanceScale`、`ApplySecondaryScale`、`SecondaryScale`，在受控画质切换前后跟踪 `0x2045B5D4`，应等于 `(max(V,0)*S)^2`。记录 `1ACB78D4/E0` 与 `792C/30` 两时点值及 R+124。若网格覆盖分支发现乘了 s 或 g2，或正常分支用了 g1，则当前公式被证伪。测试 NaN/Inf/负值需单独设计，不能改动生产配置。
2. **R 有效化**　在 `1ACE0930` 处记录 R+172、M+5064、M+520 槽与 M+876 门，并设只读写观察或硬件 watchpoint 找构造后首个非 -1 写入者。若所有实际进入候选循环的 R 始终保持 -1，则没有有效候选。若 `M+876=0` 而有命令，用于验证位筛选可绕过。不得仅由 `1ACE0930` 之后的静态代码认定必达。
3. **四 CS 实际提交**　同版同帧捕获必须同时保留每个 Dispatch 的 XYZ、实际绑定 SPIR-V 的完整 SHA-256、流水线布局、参数/资源缓冲地址范围和事件序号。当前 Vulkan Compute Clean `348`、Culling `1114/1887/2316/3233`、Instancing `1237`、BuildDraw `980/1563` 是精确对照。若某 Dispatch 的 XYZ 与 `ceil(N/64)` 等推导不符或绑定模块不属于这 8 份，应修正静态推断。反向可追踪工厂 `19D70024/70230/704FC/7075C`、通用构造 `19AC7678` 及 RHI `br x4` 返回地址以定位动态调用者。没有同版 Dispatch 时只能维持“未证执行”。
4. **输出资源与图形消费**　对同帧 Culling→Instancing→BuildDraw 及后续 Draw 校验 `ClusterInstanceBuffer`、`FinalClusterInstanceBuffer`、`NumLodBuffer`、`DrawIndirectCommandBuffer`、`DrawIndirectCommandFirstInstanceBuffer`、`NumDraws` 与图形 SRV 的资源 ID/偏移。重点对齐 `D`、位图字 `M+880+4*(D>>5)`、命令计数 `20*D+4`、图形 `InstanceToRenderStartIndex` 与 Vulkan base offset。若计数非零而位为 0，或位为 1 而 ForceLOD 后计数为 0，均是独立状态，最终应看实际绘制。
5. **HZB 变体与历史视图**　在同帧确认 Culling 绑定 3 的纹理是哪一个 `FHZBBuildCS` 输出，核对选择器编号、尺寸、mip、`HZBSize/HZBUvFactor.z` 与 `LastViewProjectMatrix` 所属帧。选择非 2 次幂纹理尺寸如 1536 时，可与精确倒数模型比较整数位缩放偏差是否影响采样层与放行。仅有 `min` 和矩阵名不能证明上一帧消费。
6. **LOD 边界与性能**　记录实际 n、UseDitheredLOD、min/max LOD、ForceLOD，核对原子返回值与 `LocalIndex` 四个槽。若现场出现跨度差大于 4，应检查驱动对 `t137` 越界的实际代码生成与结果，不能由模型预测 OOB 值。性能量需在同一帧用 GPU 时间戳、硬件计数器或受控负载差分测剔除率、Culling 时间、原子争用、HZB 采样带宽、BuildDraw 时间与 GPU→CPU 回读延迟。静态指令数不能换算耗时。

## 11. 本地未闭合项与最小外部缺件

|未闭合问题|已查材料与决定性排除|最小补充证据|
|---|---|---|
|四类 GPUDriven CS 是否在本版实际提交|注册、类型、工厂、元数据、静态调用窗口、relocation、相邻 RDG/通用提交点、两端 PSO 缓存、15 帧历史导出均未建立连接|同版同帧 Dispatch XYZ、绑定 SPIR-V 完整哈希或模块字节、参数资源 ID 与事件顺序|
|R+172 有效值写者与 M 槽/位图非零生产|R/Q 构造复制固定 -1，唯一直接 reader 提前退出，R 虚表只有两槽，GPUDriven 集群固定写未见，全部历史帧也无 GPUDriven 输出可对应|同版运行期写 watch、R/M 内存快照或 GPU 回读映射记录。静态上仍可能藏在整块复制、别名或未归因宿主对象|
|CPU 区间到 GPU ClusterInstanceBuffer 的上传|CPU 递归与区间合并已核，`1ACD8D44` 交接已核，无填表 DMA/UBO 动作|同帧 CPU 区间计数、上传缓冲与 shader 绑定身份|
|实际 CVar 值、选择排列与剔除率|配置与注册面已核，历史样本未知版本无四 CS|同版帧 CVar 回读、HZB/Culling 排列、候选数/保留数/绘制数|
|实际 GPU 成本|无实机回放、时间戳或硬件计数器|同版同帧 GPU 时间戳、原子/HZB/回读计数器与负载差分|
|三个历史程序的原始符号和第 16 份坏帧|内容、接口与当前语义近似已核，版本与符号未随导出保存，第 16 份损坏仅旧报告记录|历史包精确版本、同版符号/程序索引，或重新取得可读第 16 帧。该缺口不影响其与当前四类不相容的结构结论|

**终止判断**　在本轮授权范围内，可复算的静态实现、配置层、数学模型、反例和历史 15 帧分类均已逐项落盘并复验。剩余执行状态与性能量依赖同版运行记录或内存/GPU 轨迹，当前历史帧版本不明且不含四类程序，不能补足。因此本报告停在可证伪边界，不把静态存在写成实机启用，也不把单个检索未命中当成不存在。

## 12. 复验命令与工件

工作目录 `D:\GR_DevTest\.planning\2026-12-30-dfm-15\GPUDriven`：

```powershell
python -X utf8 verify_gpudriven.py
python -X utf8 verify_gpudriven.py --scan-cvars
python -B -X utf8 unmatched_review.py
python -B -X utf8 F:\dfm-workspace\tools\gpudriven_dispatch.py
python -B -X utf8 F:\dfm-workspace\tools\gpudriven_usage.py
python -B -X utf8 F:\dfm-workspace\tools\hzb_variants.py --detail
python -B -X utf8 F:\dfm-workspace\tools\hzb_footprint.py --suite
python -B -X utf8 -W error F:\dfm-workspace\tools\visibility_followup.py --full
```

关键本地工件：`result.json`（当前为含 `cvar_scan` 的静态与模型联跑结果）、`cvars_scan.json`（全 `.text` 扫描）、`unmatched_result.json`、`unmatched_notes.md`、`unmatched_review.py`、`asm_1acb6f40_1acb82a0.txt`、`asm_1ace0850_1ace0f1c.txt`、`asm_B_enable1_runtime.txt`、`asm_B_registry_dispatch_chain.txt`、知识卡复验输出 `ask-final-gpudriven.txt`。`audit.md` 记录各命令退出码、哈希、知识卡复验和 Q1–Q9 逐题结论。前期 `reports/GPUDriven-Dispatch-20261226.md`、`GPUDriven-Usage-20261226.md`、`HZB-Variants-20261226.md`、`HZB-Footprint-20261226.md`、`Visibility-Followup-20261228.md`、`Visibility-Extra-20261228.md` 与 `DFM-Six-06-Visibility-20261230-R2.md` 保留为来源链，本报告未改写历史报告。
