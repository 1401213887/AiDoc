# 动态性能预算体系｜DFM Android 与 S1Game 的采样、调度和恢复

[四项总览](DFM-P0.md)

**建议 S1Game 先给已有调节器补上“为什么动、实际动了什么、何时恢复”的记录，再用一个可逆的 Niagara 动作验证收益。** DFM 有共享 CPU 任务预算，也有设备负载建议驱动的阴影调整。角色、特效和分辨率各自有判断条件与执行端。当前证据能连通前两条控制链，仍不足以推出一个按 CPU/GPU 毫秒统一排序、跨四域扣减额度的控制器。

| 工程判断 | 直接依据 | 对 S1Game 的含义 |
|---|---|---|
| CPU 任务可以共同分时 | `FrameBudgetManager` 给 `HeavyTask` 发额度，后者计时、在任务边界停止、回报积压 | 对能延迟的工作同时记耗时与最长等待，验收包含加载延迟 |
| 设备建议能触发画质写入 | 两种设备信号都可触发 `OnWorkloadChanged`。同一阴影 CVar 保留应用优先级时，写回会被拒绝 | 单一写入方持有基准值，恢复时重新确认归属和实效 |
| 同名指标可能测量不同东西 | MAGT 一条 `gpu` 参数来自帧间隔，DRS 另取 RHI 计时，特效另用分数 | 记录来源、有效位、对应帧。GPU 归因不清时，禁止自动降分辨率 |
| 先验证路径是否可用 | S1Game Android Vulkan 的默认 DRS 有平台门槛，Niagara 三档均指定 Q0 | 首测选择允许降频的非关键循环特效，原画质档与超分预设不动 |

**证据范围**　DFM 为 Android `1.201.37119.49` 的 [ARM64 映像](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so)（Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`）、同版 SDK 与本地包配置。下文地址是该映像的十六进制虚拟地址，虚表槽对照了 APS2 重定位。S1Game 以当前工作区与 [UE 5.5.4，++GR+DevTest，CL 1374017](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L1) 为准。分档表示文件意图，静态分支表示可达条件。既有单帧无法证明负载变化先后，本次未采集真机时序。算例和实验判据均不代表线上数值或收益。

## 1　两条能闭合到执行端的 DFM 路径

### 1.1　设备建议到阴影，压力值从哪里来

[UDFMPerfManager](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L100793) 在 `0x14A09944–9BB8` 读取设备级别与芯片信息。设备级别通过门槛后，有基于芯片字符串的 SAGC、MAGT 初始化分支。另有 ADPF 初始化尝试。已有实例、开关、系统接口和运行状态限制实际选择。不能按 SoC 厂牌断言已启用，更不能假设三者同时工作。

**先分清上报和回传。** MAGT 启动路径 `0x8FF8D64–8E4C` 安装回调。`0x8FF8F14–9018` 读 GT、RT 两个计数并换算毫秒，两者与 [FPerfStatData](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMLuaSupport.hpp#L96) 导出入口 `0x15E97B90` 的 `0x20154588/58C` 对得上。第三个读数来自帧时间差 `0x1F5A4178`，可回查 `0x10CED864–D890` 的时差写入和 `0x10CEE548–E574` 的负值修正。

- `MAGT.WorkloadCalcType` 静态初值 1。普通零起计数路径将当前样本纳入后，按**递增前**计数是否已到 1000 判断，首次计算含 1001 次回调。没有换算成显示帧或秒。模式 2 另走 `getPerfReport`。
- 正目标帧率下令 `B = int(1000 / 目标帧率)`。第一个输入近似 `C = 1.1 × max(平均GT毫秒, 平均RT毫秒) / B`。第二个输入 `G = 平均帧间隔毫秒 / B`，若 `G < C` 再取 `min(G, 1)`。`0x8FF9234–92D8` 在启用时将两者乘 100、夹到 10–200、截断并传给 `predictWorkload`。
- **反例**　设目标 60，平均 GT 8、RT 7、帧间隔 20 ms。整数分母为 16，接口约收到 55、125。哪怕额外耗时来自等待，第二项仍可超过 100。仅凭日志 `predictWorkload cpu… gpu…` 就去降像素会误判。供应商如何从输入得出建议仍未知。

| 步骤 | 可以核验的条件与动作 |
|---|---|
| 建议或热状态到达 | `0x8FF8658` 调 `getWorkloadAdvice`。原值变化且活动掩码 `& 4` 时，`0x8FF87C4–87E8` 将无符号 0、1、2、3、4 分别转换为 1、3、4、5、2，其他为 0。ADPF 的 `0x8FFBF3C–C0E4` 用当前、前次有效 thermal headroom 和阈值比较，在状态改变且掩码 `& 2` 时广播。其活动状态停止路径 `0x8FFC770–C7F0` 还会广播 0 |
| 确认自动接收者 | `0x14A07010 → 0x1317A4EC → 0x1317A610` 把虚成员指针 `(0x2B8, 1)` 绑定到同一委托 `0x1F687920`。广播 `0x8FF9350` 的槽 `+0x58` 到 `0x14A566F8`，对象仍有效时调虚表 `0x1D4FB9C0 + 0x2B8 → 0x14A09D78`。另有 `r.PerfManager.SetWorkload` 测试入口，自动链可独立成立 |
| 动作与回落 | `OnWorkloadChanged` 按上次状态 `+0x232` 去重。新值 ≥2 且未激活时进入 `0x14A09F24`，已激活且新值 <2 时走恢复。2→3 不会再叠一层。就该判断块而言，没有第二条时间迟滞线。上游何时改变建议需单独观察 |
| 谁执行 | [DynamicPerfVariables](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L299) 在基础配置中有一项 `r.Shadow.RadiusThreshold`，级别序列为 0.05、0.05、0.045、0.03、0.02、0.02。[结构](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GameCore.hpp#L1153) 中 `CVarType=1` 走 `0x107F6210` 返回值减一后限界，工作负载值只决定进出，不直接当数组下标。`0x14A0A14C–A240` 读取、保存旧值并请求写入，`0x14A0A2FC–A330` 请求写回，随后清理缓存 |
| 渲染侧如何消费 | `0x1A480DF0` 将该 CVar 绑定到 `0x1F5AC318`，`0x10402D50–2D74`、`0x1A44BC84–BCA8` 读取并比较半径平方与阈值平方、距离平方及视图因子的乘积。其他项相同时，阈值越大，越多小投影落到跳过分支。不能用阈值差直接换算 GPU 毫秒 |

**反例成立的条件很具体。若应用后同一浮点 CVar 保留原写入优先级，恢复请求会被拒绝。** 这是按 DFM 自己的实现复核的结果。

1. `0x1315653C` 构造控制台管理器，虚表 `0x1E8E6DD0 + 0x38 → 0x110E1364` 注册此浮点引用。对象虚表 `0x1E8E88A0 + 0x88 → 0x110DCB2C`，恰是应用和写回所用的 Set 入口。
2. `0x14A0A224` 传 `0x09000000`，`0x14A0A328` 传 `0x08000000`。本版名称表 `0x1E8E8E68` 的 9、8 分别指向 `Console`、`Code`。`0x110DCD8C–CDB4` 比较双方标志的高字节，只允许新优先级 ≥ 旧优先级。成功后 `0x110DCC90–CCA0` 将写入来源保存在对象 `+8`。
3. 从 1→2→1，假设触发时把 0.01 写成 0.03，未发生对象替换、优先级重置或其他覆盖。写回时 8 < 9，Set 会拒绝。`0x14A0A3E8–A3F4` 依然清保存表和激活位。反过来，`0x14A0A024` 还能在列表为空时置激活位。验证要同时记工作负载、对象标识、原值、当前值、来源标志和渲染侧比较值。仅靠退出降档的日志会漏报。线上是否有外部路径修正仍未证实。

[Android 分档](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L117) 与 [PerfGear 同名行](file:///F:/dfm_perfgear_tools/json/AndroidDFMPerfGearSettings.json#L527) 又有不同序列。只有知道当时基准、写入顺序、实际阈值、投影物集合，才能判断方向和收益。若基准 0.04 而目标 0.03，这次切换反会放宽筛选。

### 1.2　按目标帧率选组，再由 CPU 任务领用和归还额度

[AndroidEngine](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L279) 指定 `r.Budget.ManagerType=1`，并给 HeavyTask、Streaming、StaticTick 等分别设开关。[DefaultGame](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L292) 有两套名字相近的表。[SDK 布局](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GameCore.hpp#L3028) 的 `+0x48`、`+0x58`、`+0x68` 分别对应旧模块表、动态变量、帧预算模块表。`0x14A09BBC–9C60` 选管理器并读 `t.MaxFPS`，`0x14A0963C–9754` 在类型 1 下走 `+0x68`，按 [模块字段](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/GameCore.hpp#L1186) 注册并设置组额度。

| 组与静态配置 | 生效条件或边界 |
|---|---|
| [Normal](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L304) 6、[90](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L305) 5、[120](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L306) 4.5 | `OnRefreshMaxFPS` 的 `0x122F79C8–7C94` 比较**输入上限**。31 到不足 89、89 到不足 119、119 及以上分别映到这三组。上限 144 也进 120 组。一次掉帧并不会由这个比较自动改组 |
| [Loading](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L303) 5 | 仅 StaticTick、AddToWorld、RemoveFromWorld 的 BaseBudget 已有 10、8、5。组值不能解读为这三项相加的硬上限 |
| [FastLoad 与 Normal](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1889) | `0x14A08898–8A0C` 按加载状态切换，覆盖的是 StaticTick、Streaming 两个全局预算开关。还需分开验证具体组名、注册名单和开关，不能假定加载时十项都参加 |

Normal 表有 StaticTick、HeavyTask、EndPhysics、Network、AsyncStreamableManager、Streamable、SkeletalMeshMerge、AddToWorld、RemoveFromWorld、RTITick。EndPhysics 带 `UnControl=True`。这些名称中没有角色资源池、特效调度器或动态分辨率。`SkeletalMeshMerge` 也不能代表全部角色动画耗时。

**以 HeavyTask 为例看执行。** `0x111A98B0–9908` 检查共享对象、开关及注册状态，虚表 `+0x38` 查条目、`+0x30` 取额度，条件不满足时走本地值。Normal 的 `BaseBudget=0.16` 是分配输入。`0x111A9910–9958` 把领到的值除以 1000，使用单调时钟。`0x111A9B38–9C20` 在完成一项后比较经过时间，超额就退出本轮。`0x111A9C64–9CC0` 以毫秒、队列状态与计数回报 `+0x40`。因而一件不可拆任务能越过额度。这里能确认毫秒，不能将其他系统的同名 Budget 一概解释成毫秒。

**分配如何随积压变化。** 管理器 `0x1D4F6B60` 的 `+0x50 → 0x14A0CD0C` 进入组计算。以下压缩了浮点容差和空表处理。

1. `0x10CF0710–07B8` 依类型用平滑耗时或“待处理数 × 平滑单位成本”估算负载 `L`。有积压或耗时达到额度附近时累计连续数 `C`，压力解除后清零。令 `M = max(MaxDrainFrame, 1)`，分数为 `L × Weight × (1 + clamp(C/M, 0, 1))`。相同负载与权重下，持续积压能把这一项的分数提高到两倍，最终额度还取决于其他项。
2. `0x10CF1E54–211C` 对受控条目给出 `max(BaseBudget, L/M)` 的保底。组值扣除保底和受限的任务粒度余量后，余款最低为零。`0x10CF0100–0528` 用分数占比分配余款，分数不足时可退回权重。保底已超额时，夹零余款并不能抹去超额。
3. `0x14A0CC28–CC90` 还区分当次超额和富余，`0x1079FB64`、`0x107AD164` 分别可下调、上调候选条目的当前额度。压力解除后按新成本、积压和权重重算。能找到候选、在几帧内回到旧值，均需运行记录。

## 2　角色、特效和分辨率各自如何进出降级

| 子系统 | 触发信号 | 执行与反向条件 |
|---|---|---|
| 角色 Significance | `0x10751B0C/14/1C` 依次统计、调池、处理各池。`N` 是有效组件加权后分数严格大于零的数量。`0x13DC35A8–36D0` 受 [非 HD](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L306)、`EnableUpdateResource` 与池存在性约束 | [池配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L37074) 提供上下限。有效区间内，原上限高于当前总额且 N 超过基数时，向“上限 × 系数”插值。否则按 N 是否超过下限回到当前总额或地板值。池值放大 10000 取整，按差额修正余量。人多时资源上限可能增加。缺少把这个数等同于实测 GT 毫秒的证据 |
| 特效 EffectScheduler | [按分数调度](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1232)，以 [GameplayQuality@3](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L461) 动态 80000、屏幕 60000 和 [各保留 2 项](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidEngine.ini#L233) 为例。`0x14A30DF8–0F98` 先比较总和，再判哪侧超限 | 结合关注度和保留数标记候选。PostTick 在 `0x14A34864` 请求动态 LOD 偏置，在 `0x14A34A60` 请求屏幕效果隐藏。`0x14A34B2C–4B58` 消费恢复位，对应清偏置或恢复可见，仍受额外开关和对象状态限制 |
| 默认 DRS | `0x1AC68FF4/0x1AC6A7E8` 分取 GT/RT。渲染侧代理默认在 `0x1AC6A818` 调 RHI `+0x4C0`，同一结果写入全帧与动态区间。方法 1 另需能力位、四个查询完成且历史 ID 有效 | `0x1AC6316C` 对样本判 CPU 限制，用全帧 GPU 时间提议比例，超预算可跳过常规等待。恢复时过滤小幅上调、混合目标、限制提交间隔。驱动 `0x1AC6A494` 才把比例写给视图 |

**三个会改变判断的反例**

- [Breakthrough](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L736) 写 2.5 且启用调池，[SOL](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L815) 写 2.0 且关闭该分支，另有 [细分覆盖](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1146)。不宜只看模式名。N 回落会触发重新分配，无法仅凭池变化指定哪名敌人在该帧恢复全速动画。见 [统计与池更新](file:///D:/GR_DevTest/docs/DFM-Six-04-Characters.md#L45)。
- 特效分数 `(90000, 50000)` 单项超、合计恰好等于 140000，申请恢复两侧。改成 `(90000, 50001)` 才处理动态侧、申请恢复屏幕侧。分数可由指令数与约定面积估算，和真实像素耗时需要另行标定。见 [评分来源](file:///D:/GR_DevTest/docs/DFM-Six-02-FX.md#L38) 与 [执行细节](file:///D:/GR_DevTest/docs/DFM-Six-02-FX.md#L65)。
- DRS 静态初值下，`B = max(33.3, 1000 / 正帧率上限)`，目标 `T = 0.9B`。上限 90 时也不会自动按 11.11 ms 调。普通上升路径忽略相对不足 2% 的变化，旧间隔计数至少 8 才可提交。更关键的是，`0x12162E50` 可清默认支持位，`0x107A1E34` 读零时走普通驱动。仅打开模式不足以证明接管，需看到视图族驱动和实际视图尺寸。见 [能力条件](file:///F:/dfm-workspace/reports/DRS-Architecture-20261229.md#L68)、[计时源](file:///F:/dfm-workspace/reports/DRS-Architecture-20261229.md#L88)、[反馈复算](file:///F:/dfm-workspace/reports/DRS-Architecture-20261229.md#L99)。

**统一到什么程度**　已找到共享任务管理器、设备负载委托和多个局部反馈路径。`UDFMPerfManager` 还暴露 [刷新模块预算、时间限制、动态数据](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L100799) 的接口。若要证明统一调度，至少还需找到共同帧号或同一决策实例向多个域发额度、消费结果回报并影响下一次分配的证据。共享配置对象、复用 GT/RT 计数、同一帧同时降档均不足以证明。运行时覆写、自定义驱动和其他模式仍未排除。

## 3　S1Game 已有的调节器与相互影响

### 3.1　先确定初始档和最终写入方

[引擎 Base](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseDeviceProfiles.ini#L1000)、[项目 Android 父档](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1683)、具体 GPU 子档、用户设置和后续回调共同决定结果。下表只列三条父链的关键输入。CSF 指 `r.MobileContentScaleFactor`，SP 指 `r.ScreenPercentage`。两者处在不同阶段，不能直接从乘积推断 ViewRect。

| Android 档 | 首次画质 / 移动管线 | 与本题相关的文件值 |
|---|---|---|
| [Low](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1811) | 0 / Forward | CSF 0.75、SP 100、移动 FSR 0、`r.ShadowQuality=0`、Niagara Q0 |
| [Mid](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1858) | 1 / Forward | [引擎 Mid](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseDeviceProfiles.ini#L1019) 的 CSF 1 与项目父档相符。本段没有强设 SP，Niagara Q0 |
| [High](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1891) | 2 / Mobile Deferred | CSF 1.5、TAAU 开、SP 50、Niagara Q0。仍需核实运行中的 AA、超分插件和视图尺寸 |

**SP 有多处写入。** [AndroidScalability](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L6) 的六级映射为 `50 70 70 85 100 100`。[S1UserSettings](file:///D:/GR_DevTest/S1Game/Source/S1Misc/Private/S1UserSettings.cpp#L280) 在大厅先约束下限，再以 `SetByScalability` 写 SP，后面的日志打印目标值。[仲裁器配置](file:///D:/GR_DevTest/S1Game/Config/DefaultUpscalerArbiter.ini#L15) 只给 High 配了自动预设 5（TAAU 50），Mid、Low 两行是注释。`r.Mobile.Upscaler` 显式指定优先，自动时[沿父链查找](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/UpscalerArbiter/Source/UpscalerArbiter/Private/UpscalerArbiterModule.cpp#L79)。无预设且未接管过就返回，已选预设不可用时才按候选降级，不能把 5、0 当作每台设备的默认顺序。

[Apply](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/UpscalerArbiter/Source/UpscalerArbiter/Private/UpscalerArbiterModule.cpp#L196) 保存基准、切插件、恢复未覆盖项并按预设顺序写入。[同值跳过，不同值用 SetByCode 并回读](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/UpscalerArbiter/Source/UpscalerArbiter/Private/UpscalerArbiterModule.cpp#L288)。按 [UE 优先级](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Public/HAL/IConsoleManager.h#L142)，Scalability 低于 DeviceProfile，后者又低于 Code，Console 可再挡住 Code。**两次 SP 都为 50，后续行为可能不同**。首次与 High 同值，来源可能仍是 DeviceProfile。若先切到 100 再切回 50，来源可能已变成 Code。恢复一个浮点数不保证恢复后续写权限。应由仲裁器统一计算目标，保留用户切换与当前档案的优先权，逐项读回数值和 `SetBy`，最后核对实际 upscaler 与渲染尺寸。

**Android Vulkan 的 DRS 还隔着平台条件。**

1. [Android 编译定义](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/VulkanRHI.Build.cs#L56) 令 `USE_ANDROID_VULKAN_SWAPPY=1`。[SupportsDynamicResolution](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/Android/VulkanAndroidPlatform.cpp#L608) 要求 [RHI 初始化时 Swappy 已启用](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/Android/VulkanAndroidPlatform.cpp#L1711)，且 [r.Android.SupportsDynamicResolution](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/ApplicationCore/Private/Android/AndroidApplication.cpp#L28) 非零。项目父档写 `a.UseSwappyForFramePacing=0`，后者注册初值也为 0。按这组输入，[写入 RHI 的支持值](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/VulkanRHI/Private/VulkanRHI.cpp#L986) 为假。时间戳可用与 DRS 支持是两件事。
2. [默认动态状态](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/DynamicResolution.cpp#L1098) 还查立体视图与该支持值。[模式](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/UnrealEngine.cpp#L14437) 受暂停和用户开关影响。[s1.DynamicRes.OperationMode](file:///D:/GR_DevTest/S1Game/Source/S1Misc/Private/S1UserSettings.cpp#L848) 初值 0，回调在大厅把非零请求压回 0，按现有优先级写入。这里的[阶段重应用](file:///D:/GR_DevTest/S1Game/Source/S1Misc/Private/S1UserSettings.cpp#L942) 只对 PS5 编译，不能假设 Android 进战斗自动重放。
3. [视口](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/GameViewportClient.cpp#L1613) 还要检查状态并真正安装接口。先记录 `GRHISupportsDynamicResolution`、状态、驱动、主视图和输出尺寸，再谈 [FrameTimeBudget 初值 33.3 ms](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/DynamicResolution.cpp#L35) 是否匹配目标帧率。首轮不要把 Swappy、帧率、动态比例和超分插件一起切换。

### 3.2　战斗、流送、角色和阴影

| 现有入口 | 已具备的行为 | 最容易误判的地方 |
|---|---|---|
| [Battle 生命周期](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Game/GFGameInstance.cpp#L358) 与 [FDrawCallBudgetTrack](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L51) | 战斗创建、离开释放。每秒定时，静态网格距离调节开关 `r.StaticMeshLODDistanceScale.Dynamic.Enable` 初值 0。`UpdateHalfResTranslucency` 调用被注释。[RHI 翻译批量](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L237) 开关初值 1，按 `GNumDrawCallsRHI[0]` 约 1500→2500 反向映到 2048→1024，带 [5 秒冷却](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Public/Comm/DrawCallBudgetTrack.h#L60) | 这是瞬时 Draw 代理和命令翻译粒度。看不到“GPU 超时就降半透”。[析构](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L35) 有 LOD 重置，此处未见同样恢复 RHI 批量。A/B 前后要记录实际批量和 RT/RHI 耗时 |
| [桌面延迟半透计时](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/TranslucentRendering.cpp#L2436) 与 [移动分离半透](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/PostProcess/PostProcessing.cpp#L4468) | 前者在 `FDeferredShadingSceneRenderer` 用前次 Pass 时间。移动延迟仍有[移动渲染入口](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileShadingRenderer.cpp#L3281)，[AfterDOF 是否有 Draw](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileSeparateTranslucencyPass.cpp#L118) 决定相关路径，另读 [移动专用比例，默认 100](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileSeparateTranslucencyPass.cpp#L19) | [低分辨率实现](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/MobileSeparateTranslucencyPass.cpp#L193) 按 ViewRect 分配目标，另有合成成本。主半透、UI 或烟雾未入这条 Pass 时，改该项未必改变热点 |
| [UWorld::UpdateLevelStreaming](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4805) | [Android 引擎基准](file:///D:/GR_DevTest/UE5EA/Engine/Config/Android/AndroidEngine.ini#L91) 为 0，项目 [Low](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1856)、[Mid](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1889)、[High](file:///D:/GR_DevTest/S1Game/Config/DefaultDeviceProfiles.ini#L1923) 分别给 `s.World.UpdateLevelStreaming.TimeBudgetMs` 设 3、2.2、1.8。非 DS、正数时，累计超限在[下一次处理关卡前返回](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4882) | 0 表示不设此限。单次工作仍能越界，内层另有 [AdaptiveAddToWorld](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4841) 和[独立启用项](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L1635)。不要把内外时间相加当新增余量。必须同时记录积压、最长等待、可见与碰撞就绪 |
| [Significance 模拟 Tick](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/SignificanceManager/S1SigManagerCustomComputeExecutor.cpp#L198) | 可按 GameplaySettingTag 将 `MaxCount` 改算为 `TargetMaxCount`。超限后挑可延后的移动组件，修改跳帧与平滑状态 | [进入条件用目标，退出比较原值](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/SignificanceManager/S1SigManagerCustomComputeExecutor.cpp#L264)。假设原值 8、目标 9、到期 10 且至少两项可延后，可能延后两项。先核绑定资产、实际两个阈值与后续补帧，再叠加动态预算 |
| [动画 URO 执行器](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/SignificanceManager/S1SigManagerCustomComputeExecutor.cpp#L397) | `LODBias` 夹上下界后写 `SetCustomUROSetting_GameplayThread` | [Tracker 缺失可返回 false](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp#L1021)，此调用点未使用返回值。[消费处](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp#L384) 仍有强制级别、Root Motion 等条件。记录实际求值帧，保护开镜、近敌、近战和技能动作 |
| [ShadowQuality 1–4](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L130) | 这四档 `r.Shadow.RadiusThreshold` 都为 0.06。[整场阴影筛选](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L2458) 还区分 VSM、缓存模式等，[PerObject](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L3919) 另比 [MinCullScreenPercentage](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/ShadowSetup.cpp#L4037) | 直接复制 DFM 0.02–0.05，在相同整场筛选条件下可能增加投影物。Low 又可能已关阴影。先分辨 CSM、角色自阴影和其他投影的成本与缺失风险 |

**S1Game 有一个可独立复现的优先级风险。** 即使动态 LOD 关闭，[跟踪器构造和析构](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L26)在 World 有效时仍走 [ResetLODDistanceScale](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L143)。无参数指定来源的 [Set(float)](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Public/HAL/IConsoleManager.h#L652) 默认用 Code。[浮点 CVar](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Renderer/Private/SceneVisibility.cpp#L300) 的 [Set](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/HAL/ConsoleManager.cpp#L1324) 没有同值跳过，通过检查即[更新来源](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/HAL/ConsoleManager.cpp#L464)。此后普通 [ViewDistanceQuality 切档](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Scalability.cpp#L771) 用 Scalability，[优先级可能不够](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Core/Private/HAL/ConsoleManager.cpp#L406)。

在动态开关为 0 的情况下，分别在进战斗前、进战斗后、切档后、回大厅读 `sg.ViewDistanceQuality` 与 `r.StaticMeshLODDistanceScale` 的值和来源。按 [Android 视距 1→2 档](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L56) 预期 2.0→1.5。若组已变而值停在 2.0 且仍属 Code，先排查这次重置。若打开动态开关，[配置第 4 档](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L2608) 的双阈值均为零，[注册函数会跳过](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Private/Comm/DrawCallBudgetTrack.cpp#L316)。0、1 档的 2.0 又已达到 [动态上限](file:///D:/GR_DevTest/S1Game/Plugins/GameFundamental/Source/GameFundamental/Public/Comm/DrawCallBudgetTrack.h#L49)，测试时至少应选择留有调整空间的档位。

### 3.3　Niagara 已有完整的局部采样，第一轮优先验证降频

**先读信号。** [编译条件](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Classes/Particles/ParticlePerfStats.h#L13) 默认覆盖非服务器，仍可被显式禁用。非编辑器 `bEnabled` [初值 false](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L404)，[BaseEngine](file:///D:/GR_DevTest/UE5EA/Engine/Config/BaseEngine.ini#L3761) 写 `fx.Budget.Enabled=True`，还要确认 [CVar 回调和 StatsListener](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L531) 存活。[GT 采样](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L166) 与 [RT 采样](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L301) 遍历 World 统计，Draw 来自粒子渲染统计，口径不同于战斗跟踪器的全场 Draw。默认 [60 项历史](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L68) 后按[各自额度求比值](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L341)。[每项压力](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L238) 上升立即跟随目标，下降按时间衰减，初值见 [衰减率与上限](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L103)。

`本次调整值 = min(2, max(目标使用率, 上次调整值 − 0.1 × 经过秒数))`

- 普通压力取 GT、GTConcurrent、RT、RHIDraws 四者调整值的最大值，HF 再纳入 CPUUsage。`fx.Budget.EnabledCPUUsage` [初值关闭](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L43)。GTSpawn 单独统计。这里没有 GPU 执行毫秒。若压力从 1.2 降至 0.5 且其余项持续足够低，单算衰减约需 7 秒，另有统计历史、调度和取整的影响。
- [预算裁剪](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L3242) 检查 `fx.Budget.Enabled`、[fx.Niagara.UseGlobalFXBudget](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraModule.cpp#L133)、[fx.Niagara.Scalability.GlobalBudgetCulling](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L680)、资产 `bCullByGlobalBudget` 与组件豁免，再比较 [WorstGlobalBudgetUse ≥ MaxGlobalBudgetUsage](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L3727)。[Deactivate、PauseResume 等反应](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraScalabilityManager.cpp#L410) 的可恢复性不同。一次性命中特效已过时，就算预算恢复也不应重播。
- [质量切换](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L2859) 结合压力、屏幕大小、状态更新窗口和创建档。Android [EffectsQuality 0 至 Cine](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidScalability.ini#L307) 亦全部写 Q0。要查 [平台覆盖和缓存](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraPlatformSet.cpp#L226)、[创建档](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraSystemInstance.cpp#L2633)、[实例上限](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Public/NiagaraSystemInstance.h#L549)。若确以 0 创建，常规非负画质档无进一步下降空间。即使创建档更高，有限生命周期对象也只为降档入队，升档需无限生命周期，且[每轮可只处理部分候选](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L2951)。
- [模拟频率](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraSystem.cpp#L1864) 另要求正目标频率、`bAllowLowFrequencySimulation` 和 [bScaleSimulationFrequencyByGlobalBudgetUse](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraSystem.cpp#L1942)。后两者[系统初值](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraSystem.cpp#L374)与[预算初值](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraEffectType.cpp#L264)均关，需核验实际资产。它直接读取 HF，经曲线和 [四级量化](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraEffectType.cpp#L411) 后，同[实例级别](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraSystemSimulation.cpp#L1213)或[整组级别](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraSystemSimulation.cpp#L1267)取较大者。强制模拟、离屏或距离级别能改变结果。恢复基准是相同视角和实例状态下的原频率。

**可直接复算的测试样本。** 假定资产允许降频、启用按预算缩放并保持[默认曲线](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraEffectType.cpp#L261)。HF ≤0.5 时比例 1，HF ≥1 时比例 0.25。按 [插值](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Classes/NiagaraEffectType.h#L164) 和 `clamp(round((1−比例)×4),0,3)`，对应级别 0 与 3。若移动标志命中、无覆盖，[32 与 0.75](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L536) 在 [UpdatePlatformInfo](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L2676) 中给出 24 的目标。普通[级别数组](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraSystem.cpp#L1895) 对应 24、18、12、6。若启用位移补偿或默认每帧执行，同一数组改为每帧、24、18、12。**不能看见级别 3 就报告实测降至 6 Hz。**

### 3.4　两项可能污染 A/B 的状态，须单独证伪

1. **Draw 额度可能在重建后由 75 变 100。** [Q0 表值](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L592) 100，移动缩放 0.75。[平台更新](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L2584) 用函数静态变量缓存上次额度，[仅变化时发 RT 命令](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L2655)。[监听器初值](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L149) 100，[Reset](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L486) 重建监听器。若已下发 75，重建后静态缓存仍为 75，可能跳过重发。相同平均 90 次粒子 Draw 的瞬时使用率就从 1.2 变成 0.9。用独立调试进程确认正常值后，若命令可用，以 [CullingMode](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L766) 从 0 切到 1 再回 0，核对 [Reset 触发](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/FX/Niagara/Source/Niagara/Private/NiagaraWorldManager.cpp#L891)、RT 消费和 [GetBudget().RHIDraws](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L430)。若始终一致，保留实际重发来源并排除此假设。
2. **关闭采样未必撤回降频。** [关闭路径](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L538) 移除监听器，[HF getter](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Classes/Particles/FXBudget.h#L55) 直接返回静态值。上面的频率函数本身不再查三个裁剪开关。在 HF 高时停采，追踪 HF、系统实际设置、最终频率和 Tick 数，核实是否有外层清理。即使重建后的 Draw 额度正确，这个问题也可独立出现。A/B 不应靠全局关采样来构造对照。

## 4　从超预算到恢复，最小验证顺序

### P0　先做一个动作的因果验证

**A、B 只差目标循环特效是否允许按预算降频。** 两边都保留统计、同一资产基础模拟频率、相同角色和流送参数。只选环境碎屑、远景装饰等非关键效果。排除弹道、命中、瞄准、遮蔽烟雾、技能预警与敌我识别。若现有样本都没开启低频模拟，先在后续专用测试样本中让两组都允许低频，再比较预算开关。没有可控样本时只记录预测动作，不做全局裁剪。

| 顺序 | 在同一机型、包、设备档、目标帧率和镜头下执行 | 必须看到的证据 |
|---|---|---|
| 0　建基线 | 冷启、预热、进战斗。记录 Profile 父链、阶段、实际帧率限制、温度、AA、SP 及来源、视图尺寸、RHI 批量、FX 监听器与实际 Draw 额度。先排除 3.4 的两个干扰 | 每次冷启的输入一致。若 GPU 计时不可用、滞后帧未知或只随限帧改变，标记无效，保留 CPU 试验 |
| 1　验证触发 | 小场景中保持同一批实例，其他压力项稳定低于曲线起点。按 [fx.Budget.Debug.GameThreadTimeOverride](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L78) 在调试环境短时注入已读回 GT 预算的 1.2 倍，确认普通与 HF 压力，再撤回至原值（默认 −1） | [原有 CSV](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Particles/FXBudget.cpp#L270) 可看 GT、GTCNC、RT、GTSpawn、Adjusted。另记 HF、RHIDraws、预算级别、距离级别、强制执行和逐实例实际 Tick。只验证传递和恢复，注入数据不计性能收益 |
| 2　确认恢复 | 保留目标循环实例，卸掉额外负载。持续观察到历史换完、压力回落、级别与 Tick 回基准，再切大厅和重进战斗 | 压力下降、预算级别恢复、实际模拟恢复分别记时间。若级别恢复但 Tick 未恢复，查距离与强制状态。若压力不落，先查其他最大项与监听器 |
| 3　验证真实收益 | 清除所有注入。固定回放分为轻载、密集装饰 FX、撤去额外 FX、恢复观察四段，交错 A/B 并反向重复。再跑近敌交火、纯像素压力、流送卡顿三个负对照 | 比较对应时段的 GT/并发、RT、RHI、有效 GPU 毫秒与显示帧间隔。检查主瓶颈是否下降，其他段有无退化。纯像素压力下即使 Tick 降了也可能完全不省 GPU |

**判定建议**　按实际目标帧率算每帧期限 `1000/F`，分别统计超期比例、连续超期最长段、P50/P95/P99、动作次数、反复切换次数、卸载到恢复时延、恢复瞬间峰值。GT、RT、RHI、GPU 可以重叠，禁止把四者直接相加。控温并在 A/A 重复里先测噪声。只有瓶颈段改善稳定超过重复波动、恢复后无残留且画质和玩法通过，才考虑扩大样本。特效轨迹跳跃、粒子补发尖峰、遮蔽或命中提示缺失、碰撞未就绪、回大厅仍继承旧值均应暂停扩量。

### P1　向其他域扩展时保留原执行器

- **CPU 积压**　先在 `UpdateLevelStreaming` 记录可延期工作实际耗时、粒度、待处理数、最长等待和超时位置。只离线重算共享额度，验证保底总和与不可拆任务是否已经超限。必须优先完成碰撞和玩法就绪。角色侧独立核对 `TargetMaxCount`、URO 成功率与补帧尖峰，再决定是否接入。
- **GPU 像素压力**　要求有效且和当前负载对应的 GPU 时间，并用固定场景像素变化交叉验证。先确认目标是否在移动 AfterDOF Pass，再单独测降低该 Pass 的净收益和边缘破损。DRS 支持位、超分插件兼容性、比例下限和写入权限齐备后，再由现有仲裁器试主视图比例。阴影单独检查投影物和角色自阴影，避免与分辨率同轮改变。
- **进出和回滚**　每次记录 `帧号 / 样本帧号 / 阶段 / 预算与来源 / 当前压力 / 候选与拒绝原因 / 实际值及写入方 / 恢复原因`。建议只在持续越限且瓶颈匹配时动一项。等待该动作完整反馈，连续低于更低恢复线后逐级撤回，窗口按上面实测延迟标定。无效样本冻结新动作，超时、退出战斗或用户改档时撤销本轮临时限制，按最新档案重新计算，避免用旧快照覆盖用户选择。

**仍需补证**　DFM 目标设备实际走哪条厂商服务、线上动态表和写回结果、角色池单位、FX 分数与 GPU 计时的关系、自定义 DRS 接管情况均缺运行证据。S1Game 的实际运行档、资产绑定、监听器状态以及收益需用上述回放验证。本文没有修改项目或引擎开关。
