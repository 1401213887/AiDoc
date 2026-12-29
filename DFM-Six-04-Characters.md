# Significance 角色、动画与预算管理

[六项总览](DFM-Six.md) · [离线阅读](DFM-Six.html#s4) · [逐笔绘制查询](DFM-Six.html#draws)

**DFM 把角色 CPU 预算和关键动画档位分开控制。** Android 1.201.37119.49 的原生代码显示，角色系统先统计满足条件的组件，再按各资源池的配置调整 CPU 额度。动画另有评分阈值、分档名额和写入前的限制。最能说明区别的是 `Breakthrough@5`。该节把角色 CPU 基值写成 2.0，同时关闭按计数动态调池的路径，仍有其他代码读取 2.0。它还分别写入 0.06667 和 0.4 两个间隔。用其中任一数值推算全场角色动画帧率，或者把 2.0 解释为实测毫秒，都会误判。

静态依据为 [Android 配置](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L722)、[反射 SDK](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L149318) 和 [原生文件](file:///F:/dfm-re-kit.tar/dfm-re-kit/binaries/1.201.37119.49/libUE4.fix.so)，Build ID 为 `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。下文十六进制数为该文件虚拟地址或对象内偏移。历史 Vulkan 帧版本未知，只用于验证绘制侧的观察边界。GR 部分以本机 [5.5.4，++GR+DevTest，CL 1374017](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version#L2) 的工作区源码为准。

## 一、同一玩法有哪些覆盖入口

把 `GameplayQuality` 的数字档、玩法、组合和地图拆开看。二进制中一条路径在 `0xC60C2E8/320` 分别拼出 `GameplayQuality@%d` 和 `GameplayQuality@%s`，在 `0xC60C364/390` 按数字、玩法顺序调用同一应用函数。`0xC60C3B0` 转入组合处理，`0xC60CB00/CB40` 拼接并应用 `@玩法@数字`，地图条件成立后 `0xC60CC78/CCF4` 再应用 `@数字@地图`。`0x10DBF844` 的日志模板明确指向按节和文件应用 CVar。这个顺序只描述该路径，无法代替本局最终值。

下表省略 `g.Significance.` 前缀。T 为 `TotalCharacterClientCPULimit`，E 为 `EnableUpdateResource`，I 为 `SignificanceEvaluateInterval`，G 为 `General.GeneralSignificanceUpdateInterval`。横线表示本节没写该键。

| 配置节 | T | E | I | G | 同节其他条件 |
|---|---:|---:|---:|---:|---|
| [Raid](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L650) | 2.0 | 1 | — | 0.2 | MPGameMode=0 |
| [Breakthrough](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L722) | 2.5 | 1 | 0.03333 | 0.2 | MPGameMode=1，MoveDistanceLimit=3000 |
| [Breakthrough@4](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1115) | 2.3 | — | — | — | 上限因子 0.95，两键均为小写 |
| [Breakthrough@5](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1126) | 2.0 | 0 | 0.06667 | 0.4 | MoveDistanceLimit=6000，武器两项为 0 |
| [SOL](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L801) → [SOL@5](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1230) | 2.0 → 1.7 | 0 → — | 0.03333 → 0.05 | 0.2 → 0.4 | 基段禁用 DPVS 可见性输入 |
| [Arena](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L853) | 2.0 | 1 | — | 0.2 | MPGameMode=0 |
| [BombDefusal](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L926) → [BombDefusal@5](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1489) | 1.5 → 1.7 | 0 → — | — → 0.05 | 0.2 → — | T 反而上升 |

**按大小写精确查找会漏掉 @4。** 第 1115–1116 行原文为 `g.significance.upperclientcpulimitfactor=0.95` 和 `g.significance.totalcharacterclientcpulimit=2.3`。表中按语义并列，未验证运行时查找是否接受两种拼写。[数字档 5](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L629) 另写上限因子 0.9 和 `DisableAnimLOD0=1`。即便 0.9 保留，若 E 最终为 0，下面这条插值路径也不会读它。[Mogadishu](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1164) 与 [Skyline](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1986) 的数字档 5 把 G 写为 1，[MusicFest](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1897) 的六档均把 T 写为 3.0。没有一条“档位越低，T 必定越小”的通则。

### LowCpuMode 另有核心数条件

[DefaultEngine](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L1128) 写 `g.LowCpuModeEnabled=True` 和 `g.LowCpuModeThreshold=4`，[DefaultGame](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultGame.ini#L1531) 的 `[LowCpuMode]` 同时写 T=7、`a.ParallelAnimEvaluation=0` 和多项并行开关。`0xA489834/888` 注册开关与阈值。`0xA4852C4–2EC` 先检查另一个全局标志和开关，核心数返回值大于阈值时跳过。`0x10C2BB44` 的日志区分总核心和可分配核心，`0x10C2B8EC–8F8` 优先返回后者，后者为零才退回前者。仅看设备标称核心数会遗漏条件。

`0xA485350–364` 用 `LowCpuMode` 调同一应用函数，第三参数为 `0x05000000`，上述玩法路径传 `0x02000000`。这是两个独立入口。仍需最终 CVar 来源和应用时序才能确定 7 与 2.0 谁生效。[ExtremePoor](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/Android/AndroidScalability.ini#L1417) 该节只列音频项，也不能与这两个入口合并。

## 二、从组件计数追到池内整数

[系统布局](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L149327) 显示 `ResourcePoolConfig` 在系统 +0x3A8，`ResourcePools` 在 +0x618。[配置和池结构](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L37064) 大小分别为 0x30 和 0x128。`0x13DBDFB0–13DBE12C` 确实按这两个步长读配置、建池并把配置指针存到池 +0x60。选择客户端字段的分支在 `0x13DBE00C–034` 直接取全局 T，与选择 `DSCPULimit` 的分支分开。正值乘 10000 后截为整数。不能仅凭 SDK 同名字段认定建池一定使用配置内的 `ClientCPULimit`。

| 注册键 | 名称引用 → 数据地址 | 实际读取 |
|---|---|---|
| T | `0x13DF53DC → 0x1F2ED350`，静态浮点 5 | 建池、`0x13DC35D4` 调池、`0x1351A8FC` 另一处按池写值 |
| E | `0x13DF589C → 0x1FC5E988` | `0x13DC35B8–5BC` 为零直接返回 |
| 上限因子 F | `0x13DF5A64 → 0x1F2ED398`，静态浮点 1 | `0x13DC35F4/363C` 乘上限 |

### 计数的定义会影响结论

`0x10751B0C/14/1C` 依次调用统计、调池、遍历池。统计函数在 `0x13DC31E4` 把系统 +0x7B4 清零。通过对象有效性和组件 +0x1D4 等于 1 的检查后，它从每条输入取两个浮点数相乘，按可见性系数缩放，累加到组件 +0x20C。`0x13DC33F8–3410` 只有合计严格大于零才加一。每个池读的是这个系统计数 N。它不保证与屏幕人物数、队伍人数或 Draw 数相等。

`0x13DC32A0/3340–3358` 读取 `DisableUseDPVSVisible`。非零时把组件 +0x1E8 置一，否则在 [OwnerCharacter](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L155160) 有效时读其 +0x944。`0x13DC3390/33CC` 在 1 与 `DPVSHiddenFactor` 间选择乘数，后者静态值约 1e−8。**推断**，若初值为零、输入为正且乘积仍可表示，极小正数也能通过严格大于零的测试。因而降低评分和剔除计数可能产生不同结果。这里只能说明该系数分支，不能据此断言全局关闭遮挡剔除。

### 可复算的预算分支

`0x13DC35A8–36D0` 要求非 HD、E 非零、池非空。[项目 bIsHD=False](file:///F:/dfm-re-kit.tar/dfm-re-kit/artifacts/pak/DeltaForce/Config/DefaultEngine.ini#L298) 和 `0x12202A74–2AF4` 对应同一字节 `0x1F5A8214`，另有覆盖入口。令 B、U、H、L、P 依次为 [BaseVisibleCount、UpperVisibleCount、UpperClientCPULimit、FloorVisibleCount、FloorClientCPULimit](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L37074)。按浮点运算和跳转还原如下，忽略非有限输入及极小差值跳写。

```text
若 B < 1 或 U <= B，跳过此池
若 H > T 且 N > B
    a = clamp((N - B) / (U - B), 0, 1)    浮点除法
    目标 = T + a × (F × H - T)
否则若 N > L，目标 = T
否则，目标 = P
```

先比较原始 H 与 T，再乘 F。`0x13DC3660–36C4` 将目标乘 10000 并向零截断写到池 +8，同时用缩放后的浮点目标减旧整数，按差额更新池 +0x20。后续 `0x13DC37DC → 0x13DCD560–598` 把 +0x20 起的三项复制到工作区并检查负数。这给出了资源约束被继续使用的证据，尚未确定其时间单位或全局最优解。

**算例只用假设池参数。** 设 E=1、T=2.5、B=4、U=12、N=8、H=3.5、F=1，则 a=0.5，目标为 3.0，写入 30000。若旧值 25000、旧 +0x20 为 6000，调整后为 11000。相同条件下把 F 改成 0.9，数学目标降到 2.825。反过来，若 E=0，会跳过整个调池函数。建池和 `0x1351A8E8–A950` 的另一条更新路径仍存在，无法从 E=0 得出“角色预算已关闭”。


## 三、角色与 AI 如何进入动画分档

[UCharacterLODComponent](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L155151) 继承 [UAICharacterSignificanceComponentBase](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L50995)，持有客户端和 DS 特征图、资源池名及角色指针。[特征等级](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L53347) 同时有依赖、CPU、Memory、CPUPerformanceIndex 等字段。[系统](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L149329) 还能看到 `bEnableUpdateCostFromStat` 和 `StatMap`。这些字段描述了可用的数据结构，无法证明每局都采样、用哪个单位计费，或具体采用哪种优化算法。

### 两个开关和两类组件

`a.AI.UseCharacterSignificance` 与 `a.Player.UseCharacterSignificance` 在 `0xFD48670`、`0x13DF4DC0` 分别注册。`0xFCD17AC–17C8` 与 `0x13D972E4–7300` 在开关非零的路径上，对 [AICharacterLODComponent](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L44491) 和 [PlayerCharacterLODComponent](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L101612) 虚调用后清空对应指针。AI 还可从上一个条件直接跳入清空段。另有 [SignificanceComponent](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L42276) 位于 +0x25C0，`0xFCD4E04–4E68` 也按 AI 开关分流。看到开关名包含 Significance 就认定必然保留角色 LOD 组件，会把方向读反。未确认当局两个开关值和虚表目标。

### 动画先选候选，再查名额，最后还可能改档

1. **评分。** `0x13DC33E8–33F0` 用前述逐项贡献乘系统 +0x440，累加到组件 +0x1E4。`0x13DC3E68` 调用的函数在 `0x13DC6A30–6A88` 依次用 `>=` 对比 `AnimCriticalLimit0/1/2`。三个浮点静态值为 0.8、0.25、0.1。首个通过的索引写入 +0x1EC，均未通过则沿用 +0x16C。返回条件为候选数字严格小于当前档。未把 General 的距离权重代入这里。
2. **名额。** `0x13DBDF70–DF94` 把 `AnimCriticalBudget0/1/2` 复制到 `0x1FC5EB38` 起的三项，静态初值分别为 1、2、4。`0x13DC5118–514C` 从候选档开始，将计数数组 `0x1FC5EB1C` 与对应预算逐项比较。只有计数小于预算且档号小于当前档，才进入该候选的写入路径。否则递增档号，最多试到 2。另有 `0x13DC5170–5190` 的可见标记、`AnimDistanceLimit` 与当前档判断，符合时 `0x13DC5228–5230` 传入 2。
3. **写入。** `0x13DC5238–5250` 使用 `0x13DC50EC` 设置的页基址加 `0x7B8`，正好是 `DisableAnimLOD0` 注册存储 `0x1FC5E7B8`。开关非零、非 HD、候选为 0 时，传参改成 1。该段没有再次比较档 1 名额。`0x13DC529C → 0x10ED75C0` 在对象和档位检查通过后调整旧档计数，写 +0x1EC、+0x16C 并按参数增加新档计数。`0x10ED774C` 的 `SetAnimLOD` 日志支持动画语义。

例如当前档 3、评分 0.9、档 0 尚有名额，初选为 0。若非 HD 且 `DisableAnimLOD0=1`，上述调用会传 1。**因此 1、2、4 不能相加解释成同屏最多七个动画角色**。它们约束这一轮候选检查，实际落档还会经过改写和其他路径。

构造候选时也有差异。[FeatureLevelClasses](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L53454) 位于 +0x28。`0x124932D0–3318` 的非 HD 路径可按该开关跳过 [ClientAnimFeatureLevel0](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L66200) 的插入，类名在 `0x12493734`。另一组 [PlayerClientAnimFeatureLevel0](file:///F:/dfm-re-kit.tar/dfm-re-kit/resources/andueprober/dfm-1.201.37119.49/SDK/Packages/DFMGameplay.hpp#L144487) 要从 `0x124938DC` 的 HD 分支进入 `0x12493DEC` 才读取此开关，并有其他条件，类名在 `0x129BB1F8`。构造数组的条件和运行中改档的条件要分别审查。

## 四、两个间隔与一个历史帧反例

| 路径 | 静态消费证据 | 可得结论 |
|---|---|---|
| I | `0x14A5F358` 注册并指向 `0x1F2ED6B0`。非 HD 路径 `0x134B37DC–37F4` 将 I 存到 +0x18，与 +0x14 取较大值，再与 +0x10 比较 | 0.06667 只是输入，已有较大约束时可能不改变结果 |
| G | `0x14A5DB90` 对应 `0x1F2ED5E8`。`FGeneralSignificanceEvaluateSystem` 在 `0x14A1AD2C–AD58` 比较当前量减旧值与 G，小于则跳过，否则更新记录 | 0.4 属于通用评估。与基段 0.2 相比门槛翻倍，不能据此承诺工作量减半 |
| 粒子 | [本机专项](file:///F:/dfm-workspace/reports/DRS-Architecture-20261229.md#L116) 的 `0x14A32A58` 调度三项 GPU 检查，[HD 条件](file:///F:/dfm-workspace/reports/DRS-Architecture-20261229.md#L126) 单独生效 | 粒子时间窗口不能用于解释角色 CPU 阈值 |

**历史实绘，版本未知。** 烬区 J3H 中，[386](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L712) 和 [413](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L717) 同用管线 48325、VS `ae702c300888`、PS `cd7438bb46fe`，但材质首张贴图为 [64²](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L5491) 和 [256²](file:///F:/dfm-workspace/reports/Frame-Bindings-20261228.tsv#L5560)。本机早期人工标注把前者归入第一人称段，后者归入其他角色。即便只看 [413、416](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L717) 和 [456](file:///F:/dfm-workspace/reports/Frame-Events-20261228.tsv#L726)，也只可复算单实例三角形数 `(2397+2397+7779)/3=4191`。相同 Shader 无法分出 CPU 更新策略，三笔 Draw 也无法反推出 N 或动画档位。

## 五、GR 现有运行路径和实测方案

**优先核实 GR 的自定义动画更新频率优化（URO）是否成功写入。** [项目执行器](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/SignificanceManager/S1SigManagerCustomComputeExecutor.cpp#L358) 获取角色主 Mesh，把 `CurrentComputeResult.LODBias` 经上下限裁剪后交给 [SetCustomUROSetting_GameplayThread](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp#L1021)。找不到 Tracker 会返回 false，执行器在第 407 行未检查返回值。[引擎](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp#L384) 允许自定义档代替 MinLod，随后对未渲染、受控角色和需要逐帧处理的根运动分别处理。仅凭配置存在无法确认具体资产绑定和写入成功。

[角色回调](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/GameFramework/S1GameCharacter.cpp#L3197) 调 [游戏设置](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/Managers/S1GameSettings.cpp#L625)，[SIMRoleAnimQuality](file:///D:/GR_DevTest/S1Game/Config/DefaultS1GameSettings.ini#L385) 有效且非负时加一选优化表，失败回退默认档。按 [Android 表](file:///D:/GR_DevTest/S1Game/Config/Android/AndroidS1GameSettings.ini#L6)，当自定义索引为 3，优化表 1、2、3 分别跳 4、2、1 帧。限定已渲染、未命中逐帧例外、启用 LOD 映射、无强制覆盖且走 TrailMode 的稳定区间，[FrameSkip+1](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp#L436) 得到 5、3、2 帧周期。60 帧约评估 12、20、30 次。[插值与防连续跳帧](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp#L5929) 还会影响过渡。[第三人称武器](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/GAWeapon/GAWeaponActor.cpp#L737) 可在满足条件时[复制父组件状态](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/SkinnedMeshComponent.cpp#L515)，统计时需识别共享决策。

移动预算另算。[SimulatedTickBudget](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/SignificanceManager/S1SigManagerCustomComputeExecutor.cpp#L198) 可用设置覆盖 TargetMaxCount，第 264 行据此进入协调，第 279 行却按 MaxCount 退出。[结构默认](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Public/SignificanceManager/S1SigManagerCustomComputeExecutor.h#L88) 是 8 且默认未启用设置覆盖。若实际开启且目标 9、原值 8、到期 10、可延期对象充足，循环可能延后两项。最终还要看 [CanSkipSimulateUpdate](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/GameFramework/S1CharacterMovementComponent.cpp#L7236) 的递增和强制覆盖分支。这是可测的边界条件，尚未确认当前资产触发。

### 建议的对照实验，尚未执行

1. 固定 GR 同一回放、设备档、镜头和帧率目标，分别布置 4、8、12、24 个远端角色，玩家与 AI 分列。每组包含遮挡、出掩体、贴脸和快速转身。先记录实际执行器、Tracker 写入成功率、最终 URO 索引、父子关系，再统计每 60 帧的 Update、Evaluate、插值和移动跳帧次数。
2. 同一回放先只换动画优化表，再固定动画只改变移动预算，最后组合。记录 GameThread、动画工作线程、等待点和帧时间的 P50/P95/P99，另列 GPU 工作时间和 Draw 数。若预测 12 次却实际 60 次，先查受控角色、根运动、父级同步与写入失败。绘制数不变时仍可有 CPU 收益。
3. 若试验按计数调池，先只记录模拟结果，逐个核对 N=0、L、B、B+1、U 及以上的目标和变化量，再决定是否切换。分别观察枪口与手部偏移、重现首帧姿态、近敌动作延迟及人群同帧恢复的尖峰。只有成本和画面同时过关，才适合把策略接入 GR。DFM 的静态常数不能直接充当 GR 的时间预算。
