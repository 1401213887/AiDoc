# DFM 手游渲染专题｜LiteHDR 与 Tile Memory Heap

**结论**　LiteHDR 能把调色放进主场景最后一个子通道。写色压缩还受精度策略和视图矩形约束。QCOM Tile Memory Heap 与 MTK Dynamic Cache 则从设备能力、内存需求和资源用途决定可否使用。三件事可分开变化。现有帧能直接证明子通道调色和曝光回写，**没有一帧能证明两种厂商内存路径启用，也不能给出它们节省的实测带宽或 GPU 时间**。

| 要判断什么 | 最有区分力的证据 | 这批材料给出的答案 |
|---|---|---|
| 调色是否在同一 pass | 图像身份、输入附件、subpass 序号、最终写掩码 | 10 帧读写同一 SceneColor，随后仍 STORE 并独立采样放大 |
| 是否压缩了颜色 | 写色 H、实际算式、读端逆变换 | 94 帧中可识别分式的 13,927 笔 H 全为直通，含上述 10 帧的 1,334 笔 |
| 当前调色用哪份曝光 | descriptor、动态偏移、已写常量及 VS 选择 | 三组都用更新前的槽。10 帧还在本次调色回写早先用过的 Aux |
| 是否申请过 Tile | RT 标志、申请谓词、缓存对照 | VK Lite 124 条有 31 条带相关位。相同程序也存在无标志组合 |
| 是否真正使用厂商内存 | 扩展、heap、usage、绑定命令、分配链 | 94 帧 17,878 张图像没有 QCOM usage，均未启用两种扩展。暂态图像也落在普通设备本地内存 |
| 哪部分开销可算 | 格式、尺寸、样本数、读写假设 | 716×1572 的 32 位面少一次整写整读，名义差 8.587 MiB/帧。可复算条件见第八节 |

## 一、材料边界与复查方式

- **静态包**　Android 1.201.37119.49，ARM64 `libUE4.fix.so` Build ID `8cbb29a1d7283485daf2afc5f257fefb76e96b13`。下文裸地址、成员偏移均十六进制，行号、事件、图像号及字节量为十进制。无符号字段保留偏移。原生分派、枚举、Global 着色器和 stable 记录各自验证。
- **表与配置**　`F:\dfm_perfgear_tools\json` 下的表，`F:\dfm-re-kit.tar\dfm-re-kit\artifacts\pak\DeltaForce\Config` 下的 ini。两端表可对照。没有用 Android 实现替 iOS/Metal 下结论。
- **历史实绘**　烬区、攀升 15 帧与四图 79 帧均无可确认的同版身份。J/P、D 等沿原清单编号，不能据 H/L 推定六列档位，也不能拼成连续帧。旧 16 个候选中烬区 Pos3_low（J3L）两次已有复核均报 `Invalid section name length 0`，不计入 94。见 `Frame-Samples-20261228.md` L25、`DFM-Six-06-Visibility-20261230-R2.md` L1201。四图记录为 Adreno 830。按原 SHA 校验后只读 RDC 结构、初态与命令，无重放、无新增设备采集。
- **缓存**　Android VK/GLES 两个 stable v20 和既有手机缓存时间序列分别核对。前者有静态类型关联，后者可核程序正文与链接。两者都不能证明当帧执行。下文 `vk:` / `gles:` 是 Global 资源号，项目材质另编号，PSO 和手机记录又各自编号。
- **复查**　报告名和 TSV 相对 `F:\dfm-workspace\reports`。本题产物相对 `D:\GR_DevTest\.planning\2026-12-30-dfm-15\LiteHDR`。`frames.csv` 从帧 SHA 到 pass、附件、barrier、绑定和事件，`gain.csv` 到逐笔 H，`exposure.csv` 到亮度复算，`stable.csv` 到排列和 RT。`anchors.txt`、`slots_final.log`、`cards.py` 给出指令、虚表和来源。完整命令、反例及未解项见同目录 `audit.md`。

## 二、先分画质、设备与运行时

### 2.1 画质列不是设备编号

按 Level1 至 Level6 读原值。`AndroidDFMPerfGearSettings.json` L425–444、1511–1548、1960–2017、3040–3056、3405–3418 与 `IOSDFMPerfGearSettings.json` L424–436、1364–1400、1771–1818、3035–3050、3075–3088、3340–3354。`check_cfg.py` 另查 Gear/LevelFeature 全表与 Lua 符号。

| 控制 | Android | iOS | 对判断的限制 |
|---|---|---|---|
| r.Mobile.OnePassLiteHDR | 111000 | 111000 | 进入强制候选的表值 |
| r.Mobile.FixPreExposureReadback、r.Mobile.UsePreExposure | 各 111000 | 各 111000 | 与 Lite 共列，读回和视图曝光另有消费者 |
| r.Mobile.EyeAdaptation | 111111 | 111111 | 所有列都有眼适应，不能识别 Lite |
| r.CpuEyeAdaptation | 100000 | 100000 | Settlement 还配 111000，覆盖开关默认 OFF，需看实际模式 |
| r.Mobile.IgnoreUpdatingPPWhenLiteHDREnabled | 000000 | 000000 | 外部档可变 |
| r.Mobile.LiteHDRVignette | 该表未列 | 000111 | 不能从 iOS 表反推 Android 运行值 |

`DefaultGame.ini` L1306–1311 原序 L0→5。反向按 **L5→0** 是 High、High、Medium、Low、VeryLow、VeryLow，对应第 **4、4、3、2、1、1** 列，默认推导 OnePass 为 **001111**。这一步假定没有手选或覆盖。`PerfGearExternalAndroid.json` L46–85 的 8、9 两档均关 Mobile.EyeAdaptation，Ignore 为 1、0。`AndroidGPMLevelFeature.json` L1006–1010、1157–1164 的 TonemapMethod 六列全 1 仅在“未知”行、DeviceLevel 0，无法上推为全局默认。`DefaultEngine.ini` L503、507、1403 为 UsePreExposure=True、MobileHDR=True、Fix=0，`Android/AndroidEngine.ini` L273 又有 Mobile.EyeAdaptation=0。BaseEngine 的 LiteShaderPaths 两处是注释。运行时需按配置层、模式、表命中和最后写入重建。

### 2.2 设备表有正向开关

`PerfGearAndroidBlackList.json` 的名称不能代替逐行判断。表中 `r.Vulkan.Mobile.EnableTileMemoryIfAvailable` 下称总命令。

| 行区间与匹配 | 表中写入 | 可用反例 |
|---|---|---|
| L563–673，sm-s901b、sm-s908b、sm-s711b，版本比较 ≤12，RHI=Unknow | r.Mobile.LiteHDRDrawCallBarrier=1 | 只能推断有兼容分支 |
| L2783 起，AllAndroidVulkan，版本比较 ≥5 | PostponeSceneRendererSubmit=1、RemoveTranslucentSelfDependency=1 | 未要求 QCOM/MTK，推迟提交无法识别 Tile |
| L2814–2950，Vulkan，adreno(tm)840、845、850 | 总命令=1、UseTileMemoryHeapQCOM=1、PostponeSceneRendererSubmit=1 | 四图 830 不在这三行 |
| 同区间，Vulkan，mali-g1-ultramc12、mali-g1-ultramc11、mali-g2-ultranxmc12 | 总命令=1、UseDynamicCacheMTK=1 | 走另一套分配与 pass 入口 |

没有从行名解读芯片代际。版本比较的来源见下一节。表行、持久化键、设备创建与逐图成功是四个观测点。

### 2.3 从 Lua 走到表匹配和命令分派

`ApmUtil.lua` L60–82、143–144 的 Android 路径先取 level6，结果 0 才再取 level6_regex，然后 SetDeviceLevel，另把 r.MobileMSAA 加入强制更新名。`SDK/Packages/PerfGear.hpp` L1297–1301 指向 `11f9a6a4→11f9a748`。下面按实际分支区分三类表。

- 包内可直接读取的 `assets/QCC_500638030` 与既有 Android-DeviceLevels 报告的 SHA256 一致。L46、148 的 L5 显式项包括 Adreno 830、840 和 Mali-G1-Ultra MC11/12、G2-Ultra-NX MC12/16。845、850 在 GPUDeviceFeature L12、49 和 Tile 行有记录，但不能认作 L5 明列，另有 L81 的 800 系列阈值及机型规则。若 840 落 L5 且用默认 High，OnePass 列是 0，同时 QCOM 行仍可候选。这给出了**静态配置层的反方向反例**，没有宣称该机已绑定堆。
- `11f9a854 / 11f9ab78` 还能从 AndroidRHIPlatformInfo 取 ForceDeviceLevel，成功时减一后落 `+400`。`11f9a864→11d0d1e0` 汇集黑名单，`11d0d344→11d0e7a4→11d0eb6c` 验 Android 行结构。`PerfGear.hpp` L467–480 的 GPUName、DeviceName、RHIType、OSType、版本、内存、驱动、ConsoleList、PerfgearConsoleItems 对应 `+08/18/28/29/30/40/50/60/70`。`11d0d7b4/c4` 把驱动和 Android 版分别与 `+50/+30` 比较，可由 `2cb00ca` 日志参数次序交叉核实。因此表中 ≥5、≤12 是 Android 版本条件。`11d0cdd4` 比较时一侧为 −1 的版本分量不贡献数值。`1199d074` 返回 3，经 `11d0d77c` 映到表 RHI 4 即 Vulkan，表 0 跳过 RHI 门，OS 0 或 2 可过。
- **GPU 字符串匹配方向会改变结果。** `11d0d29c→1130a694→11e5f0f8` 的缓存首次初始化可见 `11e5f1e8` 以 0x1f01 调 glGetString，PLT 重定位 `1efea280`。这条来源不能用 Vulkan 设备名字替代。`11d0c740/77c` 和 `11d0d964–da90` 将实际值、行值转 ASCII 小写，删除 U+0020 空格。`11d0da94–dbb8` 在行值里找运行串，查找成功继续检查其他条件。对正常非空字符串，`Adreno (TM) 840` 可命中，带额外后缀的 `Adreno (TM) 840 rev` 则不匹配该短行。`GPUDeviceFeature.json` L234 与 QCC 去空格后是 `mali-g2-ultra-nxmc12`，DX6_DC L2932 附近是 `mali-g2-ultranxmc12`。中间的连字符会保留。实际返回若是带连字符的前者就不能靠此行打开，另一种拼写可通过这一关。
- `11d0d7dc–8a4` 追加每项 0x20 的命令名和值，匹配后继续扫表。`11f9a86c→11f9b3d0` 的 ExecBeforeDeviceLevelSet 逐条调用 `1110c3e0`，命中变量查询时经虚表 +88 带 0x09000000 设置，未命中时可拼接名称与参数到 `114fbda0`。这解释了总命令和变量的分派差异，但命令是否到达回调还受对象和上下文制约。`11f9ab18→115d38f8` 的 ExecAfterDeviceLevelSet 另读第二张列表。通过筛选并不证明最后值没有被覆盖。
- `DefaultGame.ini` L1642–44 的 Device5/4 两个低档位置映射 6/7，Device0 映射 8/9。Android 主表 L150–196 的 MSAA 六列是 1、1、1、1、2、4，默认映射全 1。`ApmUtil.lua` L218–238 还有 iOS 机名包含 iphone7/8/9、ipad4/5/6/7 时请求所有档 CpuEyeAdaptation=1 的分支，以及部分 Android/OpenHarmony 机名强制 MSAA=1 的分支。不能用某一个表值直接反推实绘样本数。

## 三、从 OnePass 走到具体的 RT 和调色

### 3.1 两条进入路径与二次筛选

1. `1a06b140` 把 `r.Mobile.OnePassLiteHDR` 注册至引用存储 `203643f0`，初值 0。`10ad2c80` 缓存查询对象至 `20379768`，`10acc178–1f8` 先置候选 1。指针有效且值非零走强制支，仍要求视图字节 `+2392/+2394` 都为 0。结果进入 `sp+108` 与 `2038f98b`，后者正是全局 RT 对象 `2038f670+31b`。
2. 空指针或零值走 `10acc1c4 / 10ad5714` 的 `r.LiteHDRWhenPossible`，注册默认 0。非零才进 `10ad8840`。从视图表 `+138` 取 `+140` 个视图，步长 `6350`，`10ad8c68–94` 将每次结果和旧候选相与。首个不合格视图足以让剩余视图无法恢复。`10ad8ad4–8af4` 的 BloomQuality>0 且视图 `+2700` 正值可否决。`10ad89ac–8c68` 还把 MotionBlur、RadialBlur、Ghosting、Distortion、AO 等开关与视图或能力条件合并，包含 LensFlare、LightShaft、DOF 相关限制、`+2c48` 阈值和 `[view+8]+30` 掩码 `0x18`。不能压成“所有后处理均关闭”或任一 CVar 独立否决。
3. `10acceb8→108865e8`，`10886c78` 将反值存入 `+f31`，后面仍可被改写。`10887478–cc` 将同一 RT 对象传入 `1087ee40`。`10acdc3c` 再核本次视图，`10ace940` 落 `sp+128`，`10acf244–248` 才决定进入调色块或绕开。跨视图候选、单视图最终决策、分配和最终绘制需要分别验证。

### 3.2 场景色格式、替换及 Aux 资源

格式号由 `SDK/CoreUObject_structs.hpp` L94–129 解码。2=BGRA8，10=FloatRGBA，11=DepthStencil，18=A2B10G10R10，21=R16F，26=FloatR11G11B10，37=RGBA8。PF26 是 32 位浮点打包 RGB，无独立 alpha。PF18 与 PF2/37 同为 32 位，但可用颜色精度和 alpha 不同。

| 原生位置 | 输入和分支 | 输出 |
|---|---|---|
| 1087ee40–ef9c | `+3ac` 记 feature>2，`+3b0` 记 MobileShadingPath。视图 `+2396/+2392` 影响 `+3b9`，`+2394` 并入 w22 | 视图可使最后选择回到 PF10 |
| 1087f024–104、1087fe38 | `+3b9` 为零初选 26，否则 10。MobileHDR、32bppMode 与能力字节 `20143ddc` 再筛 | 有转为 2 的路径 |
| 1087f118–160、1087fe40 | `r.Mobile.SceneColorFormat` 取 1/2/3 查表 `3ae2c64` 得 10/26/2。格式表步长 0x28，支持位偏移 0x20 | 不支持或 `+3b0≥1` 退回上一步候选 |
| 1087f188–1fc | PixelFormat32Bit=1、`+3ac=0`、候选 26、`+3b0=0` 时再看 PixelFormat32BitR10 | 前者注册 1，后者默认 0。后者非零改为 18。`+3b9` 或 w22 还可强制 10 |
| 1087f4e4–4f8、1087f814–83c、10f706cc | 对象已有 RT 且 `+384` 变化 | 释放 `+10` 旧引用，记录格式，交场景色分配。引用丢弃不等于底层立即释放 |
| 1087f6a8–708、1087f620→10880f64→108813b8 | 尺寸向上对齐到 4，记录 `+350/+354`。`1088141c` 看 `+31b` | `10881454/64` 分别 sdiv 宽高，正值截断。检查 `+120` 尺寸和 `+128/130/138` 等引用以判定复用 |
| 10881770→10896408、1088179c | 另有 Aux buffer 描述 | 每元素 16 B，按缩小后的宽高乘积申请。可见纹理及 buffer 两类准备，不代表一次绘制同时写二者 |

`r.LiteHDRSceneColorUseBuffer` 在 `1a26d924` 以 `1f5abee4` 引用注册，静态初值 1。`10ad2adc→10acfa50` 有效值至少 1 才检查平台表 `1f5aa5a4`、位集合或平台描述比较。通过到 `10ad0730` 或 `10acfad8`，关闭或缺失走 `10ad4c74` 清零。`104fc504→104fb7cc–818` 还同时查小写 `r.mobile.onepasslitehdr`。这解释了仅凭 UseBuffer=1 无法断言最终类型。`r.Mobile.LiteHDREyeSetupOpt` 注册 1，`10ace228` 优化支读实际 Aux 尺寸，零值到 `10ad7a30` 的另一组尺寸计算。

### 3.3 同一候选的子通道、MSAA 与调色方法

- `10acf250` 样本数 ≥2 转 `10ad7178`。`10adbf80` 比矩形，等与异两路分别出现目标 `1a37bc28 / 11d63c58` 和原始 action 9/5。`10adc298` 准备 `LiteHDRTonemapRendering`，经 `10adc22c→10ad4c50→10acf2d4` 回调色选择。不能把这组原始 action 数字直接当作抓帧的 Vulkan load/store 枚举，也不能由 MSAA 推出关闭 Lite。
- 单样本 `10acf258–268` 按 DrawCallBarrier==1 分流到 `10ad71c0`，可见 NextSubpass 路径。`10ad0ddc` 后还有 `r.EnableBarrierAfterLiteHDRTonemap` 控制。`10ad0fec–ff4` 的 Postpone 非零跳过 `10ad24ec` 早提交点，单凭这个跳转不能证明各 pass 已合并或 Tile 内容跨提交保留。
- `1a06b18c` 的 `r.Mobile.OnePassLiteHDR.TonemapMethod` 初值 0。`10acf2d8` 为 0 走常规 Lite，1 经 `10ad7218→fe628c0→1a047958` 到 Analytical，其他值绕过这个局部分派。`1a069ac8 / 1a047314 / 1a047c64` 给 Analytical 八个排列，b0 解码、b1 纹理、b2 夜视。`vk:2761` 通道先缩放 0.05，再用 `z(91z+6.4)/(z(92z+6.5)+0.1)`，`vk:3108` 有亮度及夜视混合。不要直接套常规 LUT 算式。
- `10b9c9b8→10b9d0c4` 的 IgnoreUpdatingPP 仍叠加 OnePass 与视图条件。`10c05eb8–ef8` 这处 VRS 候选需 OnePass 为零。`Resolution-Policy-20261226.md` L66 和 `9c2048c/9c204ec` 的 LiteHDRFixedR10G10B10A2 与 ForceScreenPercentage 是独立控制。11f9c2d4 与 11f9c4d0–514 还要求设备级 ≤3、1f5aa59c 为零且 Fixed 开启，才用 100 × clamp(ForceScreenPercentage, 0.1, 1)。不能将某一分辨率、启用某个扩展或一个 VRS 分支外推至整机。


### 3.4 Lite 调色之后，放大和全尺寸 TonemapAux 如何分开

`10ad144c–1474` 的可达分支要求 renderer `+b7` 非零、`sp+114` 为 1、有视图。逐视图循环到 `10ad14b8` 读先前保存的 `sp+128`，非零走 `10ad1514→10ae0a80`，零走 `10ad244c→10ad249c→1220ed8c` 的移动后处理。以下只描述到达这些代码块的路径。

- **先分辨资源。** 在 `108813fc–1408`，RT `+31b` 为零转 `108815e8`。`r.PostProcessing.TonemapNotRenderBackBuffer` 非零且视图 `+2d0 / +3040` 两矩形不同，才进入 `10881654`。若已有 `+118` 且描述宽高等于目标 `+350/+354`，`108816c0–6f8` 跳过重建。否则 `10881708–728` 以 `TonemapAux` 名传 `+118` 给 `10896408`。另一路 `1088174c–770` 的名字实际拼为 `LiteHDRceneColorAux`，传 `+120`，是前述降采样资源。不能按 Aux 后缀合并两图，也不能认为本次未走申请就自动清空前一份引用。
- **是否添加放大节点。** `10ae0e4c–e84 / 10ae1d10–40` 的 `w23` 为两矩形任一分量不同，或相同时 `r.Mobile.ForceUpScale==1`。若为零，`10ae0f38` 跳过节点构建。否则 `10ae0fa0–1118` 将原节点连至新对象。`10ae0ff0` 一带的回调 `1a221bb8` 使用 SceneColor 和 FrameBuffer，`1a221d64→13acef24→1093bfc0` 进入可由 `1093d0ac / 1093d25c` 的 FUpscaleParameters 和 Upscale 复查的实现。`1220f33c–3ac` 也有同一组矩形和强制项，后面仍有 FSR、GSR 等分流，见 `Mobile-AA-20261226.md` L44–50、68。
- **是否取全尺寸辅助输出。** D 表示目标 `+350/+354` 与第一矩形宽高不同，T 表示 TonemapNotRenderBackBuffer 非零，V 表示命令上下文对象虚表 `+420` 返回低位 1（`10ac5df4` 固定返回 1），M 表示 `r.CanManualCombinePass` 非零，L 表示 RT `+31b` 非零，P 表示 `+118` 非空。`10ae0eb0–f34 / 10ae1d44 / 10ae1f68–7c` 给出 `w27 = D && T && !(V && M) && (L || P)`。`10ae11c0→10ae1d98` 命中时取 `2038f788`，即 `2038f670+118`，复制 `+8/+10` 引用及描述尺寸，另一路从视图目标取，`10ae1358–138c` 包为 OverriddenRenderTarget。普通后处理在 `12211a5c→fe6b7f4→1a241380` 独立得到同一谓词，`12212c94` 再用。**L 可让谓词通过，不能单由它保证 P 非空。** 读出的资源与本次申请是否同一代要靠句柄时序核实。
- `19a634cc` 的 M 和 `1a180f08` 的 T 都以 0 注册。Android 项目 AndroidEngine L203 将 M 配为 1，双端主表 Android L2624、iOS L2447 的六列也都为 1。在 V 成立时该值足以令上述输出条件失败，仍不能据此断定节点没有加入。`output_path.py` 复核 69 个指令、13 个标签，枚举强制值 0、1、2 和其余布尔量共 384 组，四种判断组合在局部模型内都存在，未把每组当成可达设备状态。
- `r.Mobile.ForceUpScale` 注册 0，与 `r.LiteHDR.ForceUpScaleFactor` 分离。后者 `1a06b2c0` 的浮点实参来自 `293f6d0`，约 0.9。注册返回的数据槽 `20364460` 在本地直接引用表中没有读点。另一个 `r.MobileTonemapperUpscale` 注册 0，Engine AndroidEngine L74 配 1，`10adedb8 / 12213db8` 查询后写 `203681a8 / 20379718`。直引表只定位到这两次写。核对了两侧配置、名称、注册、指令以及上述真正起作用的读点，未将 0.9 用作实际倍率或将配置 1 认定为融合。间接读取仍需实现或执行轨迹。

**排除其他同名引用。** `1067227c–298` 先以浮点符号位初始化视图 `+2354/+2355`。通过平台筛选且 `w28` 非零时，`106732cc–3318` 在 MobileHDR 关闭或 OnePass 非零时可翻转前一布尔量，另按平台更新后一项。`105e7c5c–80` 的另一处查询影响 `105e6588` 的异或与 0/1/2 选择，`105e6638→105e9f90` 可见三位状态打包。形态和反转剔除方向相符，未用 GR 同名字段替其定名。`a2dda1c` 在 FXColorPaletteActor 的颜色更新函数中查询 TonemapMethod，`a2dd804` 读完紧接一次新调用，未见该返回值决定方法，真正方法分派仍看 `10acf2d8`。这些引用本身都不能代替调色事件。

## 四、颜色到底在哪里压缩、恢复和混合

### 4.1 写端和读端配对

`1093ebfc` 检查 RT `+31b`，随后要求两矩形四个分量相等，`1093fc88–90` 还要求 `r.Mobile.LiteHDRPrecisionMethod==1`。该引用 `1f5abda0` 静态初值 1。`1093fc94–b8` 组装 `H=(a,1/a,a,1)`，否则 `1093ec34` 组装 `(1,1,0,0)`。`1a374260` 的 `r.HDRLite.Adjustment` 注册 5。Inside/Outside 调整各有注册 20 和 `14c45efc/14c45f80` 设置点，尚不能将这两个数代入本次 H。

对已识别的写色分式，令 X 为进入该式的单通道颜色，可能已经乘过预曝光。

```text
写色   Y = X · H.x / (1 + X · H.z)
直通   H = (1, 1, 0, 0)       → Y = X
压缩   H = (a, 1/a, a, 1)     → Y = aX / (1 + aX)
恢复   U = clamp(Y, 0, 1)     → X' = H.y / (1/U - 1)
```

最后一式仅适用于解码排列，在 0<U<1、a>0 且忽略量化时可逆。U=0 用数学极限解释，U=1 有奇点，实际行为还受精度和实现影响。可检查的完整链如下。

- `colors.py materials` 通过 `frame_compare.gl_stream` 校每份项目源 SHA256。31,191 份 GLES PS 中 27,156 份逐式匹配，27,088 份只取 x/z，68 份还取 w，4,035 份无此表达式。4,370 份项目 VS 不含 H。`materials_check.py` 零个同名但不同式的例外。项目 1 L373、210 L79/81、8777 L71/88 可直接读。4,856 条可关联 stable 有 4,504 条 xz、54 条 wxz、298 条未命中。命中含 PF2、26、10。27,156 份里 8 份甚至没有 View_PreExposure 文本，不能统一假设 X 都含同一预曝光。
- **GLES stable 47** 是可直接配对的读端。Global VS 2979 L42 将 `View_HDRLiteAdjustment.y` 写 `TEXCOORD3.z`。PS 2303 L98 先做倒数变换，乘 CPU 曝光或 `texelFetch` 曝光、z 和 OneOverPreExposure，再计算 LUT。L104–110 将查表前 RGB 写线性 Aux，主色乘约 1.05 并保留输入 w。另一 VS 2079 L40 同传 y。`gles:44` L25 的 Analytical 直接取 H.y。`vk:2254` L40 可核倒数式，后面还有曝光和预曝光相关乘项。跨 API 对应按运算结构解释，未认定为同一程序。
- 手机 BC 的合成前后顺序还可查 `Shader-Delta-Basement-20261229.md` L56–66 和 `Shader-Delta-Tide-20261229.md` L68。体积项单独乘倒预曝光与合成后再乘预曝光可能只抵消其中一项。手机槽位没有据此映射成正式项目键。

### 4.2 排列与更新频率

`Mobile-Tonemap-20261226.md` L57–99、159–169 与本次 `mobile_tonemap.py --family lite`、`--native` 交叉。`1a069a00→1a046ea8` 注册上界 6,144，两端各实际 1,440 个 ID、844 份资源。低九位从 b0 到 b8 依次为眼适应曝光、调色 LUT、标准 ACES LUT、白平衡、暗角、输出 Aux、解码、纹理取色、ACEScc。`q=ID//512`，步长为 `[32,16,2][q%3]`，曝光纹理位 `(q//3)%2`，Aux buffer 位 `(q//6)%2`。相同资源能共用多个 ID，不能把步长当两个布尔量。

| 判断 | 原件位置 | 结果与限制 |
|---|---|---|
| b6 解码 | 10acf710–758、10ad77a8 | PrecisionMethod=1 且 `+3040..304c` 与 `+2d0..2dc` 四项相等。Analytical 对应 b0 |
| b7 纹理 | 10acf7d0–7ec、10ad9204–254 | `samples>1 && (SampleSceneColorFromTextureWhenMSAAActive 非零 或 两矩形相等)`。ccmp 条件不满足时 NZCV=0，HI 为假。Analytical 对应 b1 |
| b5 写 Aux | 1a06925c/2b8、10acf5bc–604、10acfb68–84、10acfc54 | DownSample=16、Frequency=1 为注册值。计数加一，大于 1000 回零，取余为零才保留原请求。CpuEyeAdaptation>0 且 DisableWriteSceneColorUAVWhenCPUEyeAdaptationActive≥1 又可清掉请求 |
| 无相应曝光资源的分支 | 10acfadc、10ad73dc–428 | `sp+d0` 位为零时另填排列字段，输出位清零、步长填 16，继续传解码、纹理和 buffer 选择 |
| 输入来源 | vk:2041 / 1544、gles:143 / 2896 | 子通道加载或 GLES 帧缓冲取色与 MobileBackBuffer 采样成对。GLES 还存在条件宏和回退，需实际扩展及编译结果 |

仅计取余条件，完整 1001 次计数周期内 Frequency=1、2、3、16 分别放行 1001、501、334、63 次。计数点是执行该代码的次数，不能按显示帧率直接换算。`10892978 / 10892c28` 还读移动预曝光，`108929a4 / 10892dbc` 检 Fix≥1，`10892a38→10892f50` 进入回读，`10892a3c` 可见索引加一模二，`10893114` 取首 float，`10892a84` 将 `+504` 或 1 写至 `+4f8`。CPU 回读环、SceneColorAux、亮度 R16 和眼适应槽是不同级，不能把它们合并成固定一帧延迟。

`10acf554–594` 同时看视图 `+2a10` 是否为正和 LiteHDRVignette 取值。`10acf8c4–910` 中 LiteHDRTonemapGetViewportSizeMethod 注册默认 1，非零取 RT 全局尺寸 `+350/+354` 来算宽高参数和倒高，零转 `10ad73ac` 用先前目标描述的尺寸。分配尺寸、用于暗角的比例和实际绘制矩形需分别抓取。

**Aux buffer 的消费者**　`Mobile-Bloom-20261226.md` L111–128 与本次 `boundaries.py aux`。基础 Setup 同查 UseBuffer 与 OnePass，再看能力和 `+241`，`104fb888→104fccf0→104fcdb0` 可达 `FMobileAutoExposureSetupPS<3>`。GLES 2942 的 PS 3293 以 `x+y×stride` 写 RGBA32F buffer，PSO 15 的 PS 1521 用相同形式 texelFetch，做权重、非负夹限、倒预曝光、RGB 均值、log2、范围和直方图 scale/bias。VK 1585 明列 LiteHDRSceneColorAuxBuffer，未见这个 PS 的 stable 命中。对照 `Setup<0>/<1>` 是四次/一次普通纹理采样。复核 41 条 VK、4 条 GLES 带 Aux 的 Lite stable 分别归 8/4 个 PS，全部只测 x。静态两端可配资源类型和寻址，缺失绑定与 stride 时不能证明同一缓冲。第六节的旧帧证明的是纹理链。

### 4.3 量化、透明和亮部

取 a=5，单通道非负、无抖动，假设 UNORM 按最近码舍入后做数学逆变换。这里不模拟浮点 PF26、硬件转换及实际 LUT。`verify.py` 的 `quant` 可复算。

| X | 编码 Y | 8 位恢复 | 10 位恢复 |
|---:|---:|---:|---:|
| 0.18 | 0.473684 | 0.18060 | 0.18030 |
| 1 | 0.833333 | 0.98605 | 0.99649 |
| 4 | 0.952381 | 4.05000 | 3.97551 |
| 16 | 0.987654 | 16.80000 | 15.53846 |
| 64 | 0.996885 | 50.80000 | 68.00000 |

最大码 M=255/1023，最后一个有限码恢复为 `(M−1)/a` 即 50.8/204.4。若半步向上舍入，到 1 的门槛为 `(2M−1)/a` 即 101.8/409。a 增大会改变暗部斜率与亮部压缩。PF18 的两位 alpha 也不能直接套用 RGB 十位精度。

对 0.1 与 1 做各半透明混合，先编码再混再解为 0.28，在线性域混为 0.55。两编码直接加为 1.16667，若夹至 1 会落在逆式端点。该反例只测试运算顺序。实帧的分式常量全为直通，不能把这两个数当成已观察到的色偏。


## 五、缓存里的共现如何解释

### 5.1 控制相同程序后，RT 标志仍可变

`stable.py` 读 Android `DeltaForce_SF_VULKAN_ES31_ANDROID.stable.upipelinecache` 与 `DeltaForce_GLSL_ES3_1_ANDROID.stable.upipelinecache`，用原工具 `pso_states.load` 和索引按 VS/PS SHA1 关联，定长段 RT0 格式从 105 开始，紧接创建标志。两份 v20 各 95,674 与 5,991 条，图形 95,647 与 5,973 条。

| API | 常规 Lite PSO | 解码与格式 | 资源与读取 | Analytical |
|---|---:|---|---|---:|
| Vulkan | 124，24 个 PS | 74 个 PF26 全不解码，28 个 PF18、22 个 PF37 全解码 | 全 1×，b7=0，80 条有曝光读取，41 条有 Aux，步长 16，写纹理 | 5 条、2 个 PS |
| GLES | 12，12 个 PS | 6 个 PF2 全解码，6 个 PF26 全不解码 | 全 1×，b7=0，8 条有曝光读取，4 条有 Aux，步长 16，写 buffer | 4 条、4 个 PS |

VK 121 条尾字段 `(3,2)`。70071、70394 为 `(5,4)`、RT 26+26+21，只有前者写 Aux。74219 为 `(1,0)` 且 ds=0，仍用 70071 同一 PS 2421，正文含 subpassLoad。尾字段不能单独还原 pass，多个 RT 也不能直接当作 UAV。关键行见 `stable.csv`。

`controls.py` 对照完整 VS/PS SHA1、vertex 和全部定长字节，仅屏蔽偏移 110 的 0x60，即 RT0 标志 `0x6000`。VK 124 条有 93 条零、18 条只有 0x2000、13 条为 0x6000，后两类都在 PF26。得到 **13 组零/2000/6000 三联，5 组零/2000 二联**。例如 PSO 2863、27282、39175 都是 PS 769、ID 2103，RT0 分别为 `0x00100209 / 0x00102209 / 0x00106209`。各自 usage mask 是 `0xf800000000000031 / 0x2000000000000030 / 0x2000000000000022`，对照未固定这项。不能将它叫作同档的 A/B 性能实验。

VK 的 `FPostProcessTonemapPS_ES2` 还出现 7 对零/2000，例 356/10132。GLES Lite 无这两位。结合第七节申请者可排除“有标志就一定是 Lite”和“Lite 必带标志”。相同 0x2000 在不同厂商路径都可出现，缓存无法判定分配结果。

### 5.2 手机缓存按正文去重

`timeline.py` 检查 403 目录到 `402_43_off`，核 60 种主文件，按完整程序 SHA256 得 4,569 个 BC 与 151 个 SPIR-V。`399_42_post` 和 `400_42_late` 间隔 26.047 秒，`settle.log` 对主文件和掩码等检查均 confirmed，9,410 条记录、4,080 对。`controls.py` 再查 linked_G 引用与重复 VS 正文。

- 400_42_late 中 19 个具名 ColorGradingLut 子通道 PS 共享 VS 正文前缀 `41b30baa`。6 个带 RGBA32F Aux 的 PS 均步长 16，只判 x。r21、829、3125、4184 不解码，r2676、3626 解码，合计 8 个包装引用。其余 13 个不写该 Aux。记录号只在这份快照内有效。
- 以正文摘要跨局追溯，`001_hd` 已有两个，`030_04_post` 新见三个，`045_06_post` 再见一个。与选取的六个旧帧阶段和静态 Lite/Analytical SPIR-V 做正文精确交集为零。不同编译产物可以等价，首见不表示当局首次绘制。BC 缺少名称不作反证。

另用 `stage_overlap.py` 读取 LE2110 较早的 `25_mp_post / 47_sol_post / 86_end`。三个 9,253,635 B 主文件与包含 `001_hd` 在内的五份快照逐字节摘要一致，SHA256 前缀 `bd378148b521`。`pso-link-2348` 的 15 份 SPIR-V 全部已覆盖，其中 8 份具名 LUT PS 均能在 `400_42_late` 找到。两份带 Aux 的正文对应 r21→r21、**r713→r829**。同一程序会换记录号。见 `LE2110-Stages-20261228-cache.tsv`、`VulkanPSO-LE2110-20261228-spv.tsv`。这些文件没有增加独立的程序样本。

### 5.3 帧预测为什么有五项，末项和 Store 各受什么控制

**决定是否追加末项的是经过单视图复核且样本数小于 2 的 Lite 结果。预测 Store 另看过程掩码。** 这是两处布局构造在相应入口下的条件，不能从磁盘某条记录倒推整帧一定执行过 Store。

1. `10acdc3c` 取 `sp+108` 候选，零直接到 `10ace93c`。视图复核失败从 `10ad703c` 带零返回，成功经 `10ace938` 取 1。`10ace93c–944` 将结果存 `sp+128`，另以无符号 `w23≥2` 清零传参 `w22`。因此后面 `10acf244` 仍能按原结果走 MSAA 调色。`10ace9c4` 已将 `sp+108` 改成指针，不能再把它当标志。
2. 到达 `10aceb58` 时，视图 `+3000` 等于 3 走 `10ad6734–40→fe62854→1a051770`，其余走 `10aceba0–ac→104f8738`。两路都将 `w22` 写入调用前 `sp+18`，被调端先减 0x60 再置 `x29=sp+0x50`，故取值位置是 `x29+28`。更早的 `10aceb54→10ad8224` 可绕开这两个调用。
3. 普通构造 `104f87d0` 取到 `w27`。通过平台与 `104f89f0` 等条件后，`104f8a60–70` 以此决定是否从两项增至三项，增加 `0x402`。视图状态 2 走 `104f96c8–974c`，同一个位决定四项或五项。状态 3 构造从 `1a051a34–4c` 经 `sp+c` 到 `1a051c64–84` 作相同判断。两处五项构造的 `renderer+f35` 为零时末字为 `0x402`，非零时为 `0xc02`，它与 `+f31` 和视图状态分开。
4. `r.Mobile.RemoveTranslucentSelfDependency`、`r.Mobile.RemoveTranslucentWriteDSDependency` 分别在 `1a06ae14 / 1a06ae70` 以零注册。`20364330 / 20364348` 经 `104f8a00–5c` 影响普通布局的第二字。`+f35=0` 时，前者非零取 `0x40403`，否则按后者非零/零取 `0x403 / 0x603`。五项布局的第四字由第三字再按前者置 bit18。AllAndroidVulkan L2807 的前者为 1，未据此认定缓存构建时取值来源。
5. `104f9b28 / 1a052998` 可在 `r.FramePredictionProcessBit` 的 bit2 为零时跳过 Store。调用时 `+f35` 作为第四参数经 `19d22ef8→19d23020` 选择排列。`vk:491` 读输入 0/1，写位置 1/2，`vk:2907` 读 1/2，写 2/3。两份 Lite `vk:2421 / 2043` 均从 0 读并向 0 写。Store 指保存静态颜色和深度的着色器，附件的 `storeOp` 另查真实 pass。

`prediction.py` 在相同 Build ID 上另验 58 个指令点、两个注册名及交叉引用、四份程序正文和双方全部图形记录。磁盘定长段从十进制 209 取八个小端字，241/242 作候选计数和位置。下列布局字为十六进制，按计数截取。复查 `tools/dual_pipeline.py` 的 `state`、`Dual-Pipeline-20261226.md` L133–138、`Frame-Callbacks-20261226.md` L42–54、63–69。

| API、布局 | 候选位置 | 全部行 | 其中常规 Lite | 对照 |
|---|---:|---:|---:|---|
| VK 400,40403,402 | 2 | 635 | 116 | 5 条 Analytical，PSO 1 为 Slate |
| VK 400,603,402 | 2 | 13 | 5 | 85596 为 Slate |
| GLES 400,603,402 | 2 | 16 | 12 | 其余 4 条均为 Analytical |
| VK 400,1c03,403,40403,402 | 0 到 4 | 738 | 2 | 依次 299、1、208、228、2。位置 1 仅 70002，位置 4 仅 70071 与 70394 |
| VK 400 | 0 | 277 | 1 | 74219 其余七字全零 |

五项 738 条均是 PF26+26+21，GLES 无同串。另有 **211 条 VK 记录**尾字段为 `(1,0)`，八字却是 `0,40403,402,0,0,0,0,0`。按两个字搜索会误纳它们。三项末位也能容纳界面程序，因此没有把任一末位命中都算作调色。这些反例都不要求厂商专堆参与。要确认同帧相邻关系，还缺同版视图状态、掩码、完整 attachment 引用和实际 Draw。

## 六、94 帧实绘与曝光时序

### 6.1 附件、内存和 pass

`capture.py` 查原始创建、物理内存、需求、绑定、依赖和混合，`frames.py` 重联 pass、view、descriptor、程序和事件。表内深度均 D24_UNORM_S8_UINT，主色均 B10G11R11_UFLOAT_PACK32，入口均 CLEAR。深度和模板结尾 DONT_CARE。`req` 是普通图的 memory requirements，单位 B，不等于整块内存分配大小。

| 未知版样本 | 场景附件与结束行为 | 子通道和消费者 |
|---|---|---|
| 10 帧 J1H/L、J2H/L、J4H/L、P1H/L、P4H/L | 716×1572，1×，色 0x97 STORE、深 0xe0，各 req 4,894,720 | 0 写色，1 读 [深1,色0]，2 读 [色0] 并覆盖色0，无 resolve。6d0d2c1a 后还有 ab4fd960 采样 |
| 5 帧 J3H、P2H/L、P3H/L | 1080×2376，2×色 0xd0 DONT_CARE、1× resolve 0x17 STORE、2×深 0xe0。req 分别 20,680,704、10,452,992、20,750,336 | 0 写色，1 读 [深2,色0] 并 resolve 到 [1]。f0710f0e 在独立段读 resolve |
| 四图 79 帧 | 1080×2376，1×，色 0x97 STORE、深通常 0xe0，各 req 10,452,992 | 0 写色，1 读 [深1,色0]，无 resolve。316ecb01 独立采样。J9775 深度 usage 例外为 0xa7 |

J1H 的 rp3462 有 external→0、0→1、1→1、1→2、2→2 依赖，均 BY_REGION。最后子通道的 E586 是单三角写色、blend 关、mask 15。图 3481 在 chunk 1807 从颜色写切至着色器读，布局 2→5。E607 将其放大至 1080×2376 A2B10G10R10_UNORM_PACK32。**省去一个中间调色 pass 不等于最后颜色可丢弃**。本例同图的 STORE、barrier、下游采样同时成立。主色没有本地可辨认的 alpha 通道，mask 15 也不能给 PF26 增加 alpha。

94 帧 CreateDevice 启用的是同一组八项，含 create_renderpass2、fragment_density_map、fragment_shading_rate 等，不含 VK_QCOM_tile_memory_heap 和 VK_MTK_dynamic_cache_memory。物理 heap flags 均无 0x8，结构记录无 vkCmdBindTileMemoryQCOM。15,158+1,616+1,104 张图像全部没有 usage 0x08000000。98 张带暂态位 0x40，实际绑定 memory type 的 propertyFlags 都是 1（DEVICE_LOCAL），没有 LAZILY_ALLOCATED。这里只判断捕获所记录的 API 状态，不能排除硬件内部的普通片上优化。

J9775 的深度图 83046 经 view 83049 出现 7 次 INPUT_ATTACHMENT 绑定，4+2+1 分布于 binding 8/5/4。查三次 copy 的原始源和目标均不涉及 83046。创建带采样或传输位不能证明实际复制或 sampler 读取。

### 6.2 写入、混合与调色输入

`gain.py` 取主场景允许写 RGB 的 draw，按实际 PS 正文查同一 `pu_h[n].xxx` 与 `.zzz` 分式，再沿 set 0 binding、动态偏移、提交前 mapped writes 或初态还原 16 B。例 J1H E236，PS `c09ed41d`，b4、H[45]，buffer 177、偏移 7,720,656，写 chunk 1738，提交 1802。`post.py` 再用四图独立 `derived/quad79/evidence.db` 和 aux 数据逐笔核对 11,461 次，全部一致。

| 调色 PS 分组 | 子通道 0 命中 | 子通道 1 命中 | 命中合计 | 未匹配此式 |
|---|---:|---|---:|---:|
| 6d0d2c1a | 1,193 | 134 SrcAlpha/OneMinusSrcAlpha + 7 One/One | 1,334 | 10 个末子通道调色 |
| f0710f0e | 1,081 | 39 同型 Alpha + 8 相加 + 4 关闭 | 1,132 | 0 |
| 316ecb01 | 10,714 | 660 同型 Alpha + 86 相加 + 1 One/OneMinusSrcAlpha | 11,461 | 1,535 |

15,472 笔中，451 个 PS 的 13,927 笔命中均为 `H=(1,1,0,0)`。Alpha 组颜色因子 6/7、加法 1/1，后者 mask 7。未匹配的 1,545 笔不补零。这里统计 draw 与状态，不能据此求片元覆盖、过绘或着色器耗时。10 帧尤其说明，同 pass 调色、Aux、直通写色和无厂商扩展可以同时成立。


### 6.3 J1H 的两个历史输入和一次回写

以下关系在 10/10 帧成立。事件号只取 J1H 这一帧。`frames.py` 还排查了同图拷贝、blit、上传和直接清图，`controls.py` 比实际 memory 与偏移范围。

| 事件 | 阶段 | 读 | 写 |
|---|---|---|---|
| E89 | 75280b09，Setup | 3491，44×98 RGBA32F Aux | 3493，R16F |
| E95 | 568d1c11 | 清零参数为两个 uint、值 0 | buffer 214+64 |
| E99 | 838e0921，归约 | **51971**，另一张 44×98 R16F 初态 | 同一 214+64 累积值和权重 |
| E103 | f30ef217，适应 | 214+64、旧曝光 1303+11520 | 新曝光 1303+11584 |
| E586 | 05a15914 VS、6d0d2c1a PS | VS 仍读 **1303+11520**，PS 输入附件 3481 | 覆盖 3481，并回写 **3491** |
| E607 | ab4fd960 | 3481 已转采样布局 | 独立放大输出 |

3493 与 51971 都绑定 memory 1440，偏移 12,120,064 和 15,568,896，各自 req 32,768，范围不相交。其他九帧也逐一排除别名。因而 E89 新亮度没有直接供 E99 使用。旧曝光内容来自提交前可查数据，J1H 为 2.92211413。两槽交换关系可由多份样本交叉支持，缺连续帧时不能断言精确 N−1 或 N−2。

十帧 VS 的 `vu_h[5].x=1`、`vu_h[7].y=1`。其输出 `t.z=1`，`t.w` 为所选旧曝光乘该系数。PS 取原场景 RGB 为 C，写 Aux 的是 `(C·t.z,1)`。主色为 `max(C/(1+dot(t.xy,t.xy))²,0)·t.w`。各通道不大于 0.001185737 置零，其余取 `(log2(x)+9.72)/17.52`，夹至 [0,1]，乘 31/32 加 1/64 后查 32³ RGBA16F LUT，乘 1.05，输出 alpha 置 1。Aux 位于主色暗角和 LUT 之前。这里按旧帧正文和常量给出，不能把第四节静态 GLES 的输出 alpha 或曝光位置移植到这个 PS。

**Aux 的坐标检查有一个易漏细节。** `p=uint2(FragCoord.xy)`，`t=p/16`，条件只测 `equal(t*16,p).x`。有效矩形是从零开始的 713×1569，视口 y 反转，物理面 716×1572。按每像素一片元且全部执行估算，45 列 ×1,569 行 = 70,605 个条件命中。44×98 个目标坐标每个对应 16 个 y 候选，界内 68,992 次，逻辑边缘 1,613 次。界内候选负载 1,103,872 B，唯一像素载荷 68,992 B，实际图像 req 90,112 B。三者单位和意义不同。缺少逐片元执行与驱动证据，不能确定写入赢家、边缘行为、实际事务数或固定采样行。也不能把纹理坐标边界推给线性 buffer，后者还需实际 stride。

### 6.4 曝光复算和两组对照

1. `uniform.py` 提取 10 份 Aux 初态及实际归约输入，均独立校哈希。对 Aux 假设居中 1:1 采样，RGB 逐通道乘 100 后与 0 取大再算均值，log2 前下限 2⁻¹⁶，夹 [-10,20]，除 32 加 0.5 后转 half。它和 E99 所读旧 R16 的 MAE 在 0.003010–0.004797，比较的是两张来源不同的图。
2. 用真正输入的 8,640 B 初态，末 16 B 验零，前 4,312 个 half 参与。按 16×8 局部组、每线程四次二线性、dispatch [1,4,1]，以理想加法近似，按每 32 行的组截断 `sum/4312×10⁵` 和 `count/4312×10⁵`。J1H 得 59,864/99,999，逆归一化后亮度 0.08917699。组内浮点顺序和采样精度会改变末位。
3. `frames.py:exposure` 用实际参数 h 计算 `L=2^((sum/weight−h8)/h7)/100`，`target=clamp(L·h9,h0,h1)`，`K=h2·h3·h10`，当前 log 为 `log2(K/old)`。按明暗方向取速度，远端用 dt×speed 夹步长，近端用指数衰减与对应系数，再按 h14 混入目标后夹限、取倒数乘 K。J1H 估出 2.92210093。**这是 CPU 模型结果，未读取 E103 输出**。不能因它与旧值接近就认定 E586 用了新值。

另五帧的 `f0710f0e` 均有 32³ RGBA16F LUT、fringe=0、fade=0。P2H E1384 采 resolve，写 90×198 R16F 495421，E1399 读 495327，E1403 读 1306+11520 写 +11584，E1415 仍选旧 2.8205087。`PostprocessInput6` 实绑图 369、1×1 BGRA8，在这五份路径中只进入 w，末尾强制 1，RGB 不受它影响。关 fringe 时仅一次场景采样，不能按源码中的所有条件分支累加。

四图的 `316ecb01` 同样使用 32³ RGBA16F LUT、VS 选择位 1、PS gain 1、fade 0。D13389 E716 写 19951，E733 读 19850，E738 写 3327，E743 更新 3563，E761 仍取 3440，旧值约 9.89062。直方图算法另见 `Shader-Quad79-20261231.md` L123–135，未套用前组的四组归约。两组都不能只凭 LUT 和旧曝光归成 Lite。


## 七、独立追踪厂商内存路径

### 7.1 总命令、设备创建和能力表

`12472c40` 注册 `r.Vulkan.Mobile.EnableTileMemoryIfAvailable`，回调 `195940bc` 读首个数字参数，非零转真，写 AndroidRHIPlatformInfo 下的 EnableMobileTileMemory，0 走移除并刷新。`11641760` 只在 `1f5a3524==-1` 的哨兵状态取配置。已有设备能否热切换须额外证明，不能假定本帧发命令就重新建设备。

`11643400` 枚举名 `VK_QCOM_tile_memory_heap` 与 `VK_MTK_dynamic_cache_memory`，分别关联 `+e30/+e68`。`116437ac` 组 feature 链，`11643808/81c` 的结果进入设备 `+1da0` 的 bit14/bit15。`11644000` 和 `11643f1c` 涉及 QCOM 属性 queueSubmitBoundary、tileBufferTransfers，本地可核到日志，不能据名字推断实际提交策略。`122bdaac` 及 `122bdad8/122bdb28` 接入设备创建前准备。`19a62f18` 的 UseTileMemoryHeapQCOM 对应 `20144879`，`19a62f6c` 的 UseDynamicCacheMTK 对应 `20137058`，静态初值均 0。

`134184bc` 构造设置虚表 `1e8e3748`。按重定位表和实际目标双核，`+118→1957bb54` 查 bit14，`+120→1957bb64` 查 bit15，`+2b8→1957b9d4` 在 Q 能力下带 0x2000 建临时图、取额外 tile size/alignment 后 DestroyImage，返回 size 并写 alignment。这里 `+118` 等是虚表偏移，设备能力 bit14、引擎标志 0x4000、Vulkan heapFlags 0x8 和 image usage 0x08000000 属于不同字段。

### 7.2 QCOM 堆的容量如何得出

`122c0698` 先核设备能力。`122c06f8–0764` 对 memoryTypeBits 逐位检查，要求对应 type 带 DEVICE_LOCAL 且 heapFlags 含 8。匹配从 `122c083c` 回填 index。**没有命中时 w21 仍可能为 0 并继续取第零项**，不能声称一定在这个点安全退出。

`122c0770–7dc` 取所选 heap 大小 C，建立 0x28 B 对象存于 manager+28。`1955ef5c–f00c` 以 C 作 allocationSize 调 vkAllocateMemory。对象 `+08/+0a` 为 type/heap 索引，`+0d` 是调用成功位，`+10` 容量、`+18` 游标、`+20` 句柄。`122c0824–834` 成功才发布 `20144880=C`，失败发布 0。后续开关还可阻止申请，切勿把整堆请求额算作该帧片外流量。

### 7.3 谁能申请

下面均是描述符候选条件。S 为 QCOM 临时图返回的 tile 需求，比较处取低 32 位。W、H 为该目标的尺寸，MTK 的面积乘法按 uint32。取静态默认阈值，端点包含在内。

| 资源 | QCOM | MTK | 定位 |
|---|---|---|---|
| SceneColor | Q 开、C 非零、槽 +118 通过、1×，`0x366666 ≤ S ≤ low32(C)` 加 0x6000 | MTK 开、槽 +120 通过，`0x366666 ≤ 4WH ≤ 0x1600000` 加 0x2000 | 10f70664、10f7084c、10f70b18–90、10f70a90–cc |
| Tonemapper 目标 | 该申请开关默认开，Q 开、C 非零、+118，`0x366666 ≤ S ≤ uint(float(C/2))` 加 0x2000 | MTK 开、+120，`0x366666 ≤ 4WH ≤ 0x6e6666` 加 0x2000 | 115e5f88–60d8，MaxSizeLimit 在 1f5abec4 |
| VT 页表、CSM | 此两处没有用来证明 Q 路径 | 还有 MTK 0x6000 请求。CSM 的 `2WH ≤ 0x619999` 是一项大小门 | 10ac67b4→10ac6c5c、10933058→122c5980 |

SceneColor 的原比较为 `uint32(4WH−0x1600001)≥0xfed66665`，`verify.py` 已检查两端及邻值。无乘法回绕时，面积下限 891,290 像素，场景上限 5,767,168，调色上限 1,808,793，CSM 该项上限 3,198,156。调色处 `ucvtf s0,x8,#1` 再 `fcvtzu w8,s0` 含单精度转换。在临界处不能任意改成整数除法。Q 开关、容量或能力未过可检查 MTK，调色 Q 路径已查 S 后若大小不符则直接退到 `115e5fb8`，没有再试 MTK。SceneColor 同样要区分进入前的分流和进入后的尺寸失败。

### 7.4 QCOM 从图像标志到普通内存回退

`10d20eb0–0fc4` 还要求 `(flags & 0x80002000)==0x2000`、类型值 1、mip 数 1、bit11 清、样本数 1、Q 开关、非零容量和设备 bit14。通过后 `usage=(usage & ~3) | 0x08000000`。`10d2049c` 把 usage bit27 搬到 surface+80 bit0。`10d20834→fe6436c→1955f998` 对正式图再取 vkGetImageMemoryRequirements2 链中的额外 tile 需求。普通 `req` 与这项不可互换。

```text
size == 0                      → 失败，游标不动
引擎 flags 有 0x4000           → 起点 0，若 size>C，清游标并失败
其余                           → 起点 alignUp(cursor, alignment)，末端>C 则失败，保留游标
通过容量检查                   → cursor = 起点 + size
随后 vkBindImageMemory          → 成功或失败
```

`1955fa30–58` 是继续布局，`1955fabc–d4` 是从零布局，`1955fae4` 先写游标，`1955fafc` 再调绑定。`1955fb00–40` 失败分支未见回滚。以 C=1024、alignment=256 的模型为例，从零申请 300 后游标 300，追加 256 从 512 开始、游标 768。再要 257 失败且仍为 768。改要 256 但 bind 失败，游标已到 1024。从零申请 1025 会清游标。该模型只复算这段顺序，无跨提交或互斥保证。

失败 `10d20b8c–bd8` 记录并清 surface bit0，回到 `10d204dc` 选普通 type，`10d20554` 分配，`10d205b8` 普通 bind，`10d20a38` 还有更换 type 的分支。没有将回退入口等同最终成功，也未证明已重建图像并还原全部 usage。成功 `10d20848–54` 增加全局 `2006c76c`，`1074aa38–48` 销毁时递减。这是存活计数，不能当作剩余字节数。

### 7.5 解绑、复用、池和设备退出

| 层次 | 定位 | 能确认的效果 |
|---|---|---|
| 命令缓冲 | 1164c2f0→2006b008，19558120–1b8 | vkCmdBindTileMemoryQCOM 再核能力，以命令状态 `+2d` 高位记是否绑定。仅空/非空状态变化才发命令，非空传结构，空传空指针。未见逐次比较两个非空句柄 |
| pass 自动点 | 19557ab8–b44、19558100→1957a0dc | Q 开且有容量才到。`1958b11c` 关联 r.Vulkan.RHIThread，`12162e8c–a4` 将 >1 存 `20144814`，为 1 跳过此点。ReleaseUnusedTileMemoryHeapQCOM 默认 1 时，计数 <1 请求解绑，否则取整堆句柄。开关为 0 时仍传句柄 |
| 其他命令点 | 1074dd74、117753b0、1074e848、10d1ce6c | 前两处传空，后两处传非空。绕过 pass 自动点仍需查显式路径 |
| RT 池 | 10896c84→fe609e4→19aa8600，19ab3d00 | FreeUnusedTileMemoryRTImmediately 默认 1。排除当前项，检查引用为 1、`+108=0`、描述有 0x6000 中任一位，把合格项转至另一表，按向上取整 KB 扣减池计数 |
| 设备清理 | 1955a188、1955f070/13c、1957e3c8、1955f204/420、1955e630 | manager 位于 device+260。清理可追到普通 +18 数组、+158 延迟表、+1c0 等。`1955a1e4–1f8` 从 device+18 调 `2006ae90` 并清句柄，`1164ad3c–60` 对应 vkDestroyDevice |

从零布局允许重用同一地址区间。未发现本函数逐图归还空洞的表，不能由此证明重叠时 GPU 已不再访问前图。反查 vkFreeMemory 槽 `2006b258`，`10750ff0 / 1955f2c0` 的实调取常规对象 `+10`，`195571d0` 是清函数槽。没有把专堆 `manager+28→+20` 连到单独 free 的直接证据。解绑、移池、销毁、驱动实际回收需分开观察。此处不能断定泄漏。

### 7.6 MTK Dynamic Cache 的完整分歧

1. `10d2049c–4d8 / 10d20b68 / 10d20bf8` 由描述标志、已有分配条件和设备 bit15 写 surface+80 bit1，bit2 来自引擎标志 bit14。`10d2051c–554` 把 bit1 作参数传入。`10d1e738–798` 若为真跳过一般子分配查找，`10d1eaa0–ac8` 以请求尺寸转 `10d2259c`。`10d22630–64c` 构造类型值 `0x3ba46ec2`、字段 +10=1，`10d227c8` 再核 bit15，把原链串入 VkMemoryAllocateInfo.pNext，`10d22668` 调 vkAllocateMemory。共用常规入口仍有独立的分配条件。
2. `10d2058c→10d208d4→fe64378→1955fb4c` 登记分配对象 `+28→+10` 内存句柄。manager+170 表每项 16 B，状态字节初始 0，`+178` 为数量。`1074aab0→fe5f7dc→1955fc44→19570360` 按句柄注销。注销记录不代表在该点释放整块内存。
3. `11e3bd7c→1956a044` 先找可复用 framebuffer，未命中才申请 0x140，`1956a1c4→13acc3b4→10749538`。`10749730–94` 填 `+f8[i]` 的颜色句柄，`+f5/+f6` 分别积累纹理对象 `+88` 的 bit1/2。第零色句柄空时 `107499b0` 置 `+f4.bit0`。`1074995c–98` 写深度句柄 `+138` 与 `+f4.bit1/2`。
4. `11e3bce8→1956a234→1955799c` 读回这些字段，`19557a14–24` 要求能力掩码覆盖 0xa000。`1164331c/20` 的 maxCacheMemoryAllocateCountPerSubpass 与 maxCacheMemoryEvictCountPerPass 用于预留容量。`+f4.bit0` 置位时扫状态 bit0，否则先扫 bit1，命中清低两位并生成动作 2。普通支再按 `+f5` 选色，`1955fd9c` 跳过已标记者，颜色动作取 `+f6` 相应位的反值，深度按 `+f4.bit1` 筛选、动作取 bit2 反值。
5. **描述动作和跟踪状态需分读。** `19557eb0` 颜色入表传 w2=0，`19557fd4` 深度入表用计算值。`1955fd3c` 写低两位为 1 或 3。`19557fe0–58034` 若数组非空，每项 32 B，扩展结构类型 `0x3ba46ec4`，经 `2006b000` 调 vkCmdBeginRenderPass2KHR。空时走 `19558050` 普通入口。材料不足以把动作 0/1/2 逐个等同驱动实际分配、驻留或逐出，保留原始数值。

### 7.7 用本机 SDK 限定验证条件

只用本机 `C:\VulkanSDK\1.4.350.0` 的 `Include\vulkan\vulkan_core.h` L1290–1294、2783、2801、24012–24053 与 `share\vulkan\registry\validusage.json` 做名称及边界对照。`boundaries.py sdk` 固定两文件摘要和 12 个 VUID。它们用于设计核验，不能证明目标驱动版本、扩展可用或实际合规。

- 10976、10766、10726 分别约束启用特性、图像 usage 及所绑内存所属 heap。10735–10738 将普通和专堆的 offset 对齐、size 上限分开。若索引落零或 fallback，需重新核对所用类型和需求。
- 12327、12328、10728 分别覆盖普通 framebuffer、imageless 和动态渲染的 resolve 目标限制。该版规则不允许把这些 resolve 目标绑到 QCOM Tile heap。仅见 1× 不能得出 resolve 目标可用专堆。
- 10746 要求 draw 访问所用的 tile 对象处于活动绑定。05137 要求可释放的子对象在设备销毁前清理，设备销毁本身不能替代专堆 free 证据。该 SDK 的头和注册资料以及 GR 的 Vulkan 第三方头未找到 MTK 同名接口定义，故 MTK 动作继续保留数字。

## 八、性能账和因果边界

### 8.1 名义字节与实际流量

按单层、单 mip、全矩形、无压缩、无对齐开销、32 位每像素、恰好一次写回和一次重新读入、无缓存命中与额外重采样，`B=4WH`，候选差值 `2B`，60 Hz 乘 60 后除 10⁹。若两条路径最终都必须输出和放大，共同成本要消掉。这是假设移除一对中间访问的量级，没有假定命中 Tile，亦非实测上限。

| 尺寸 | 单面 B | 一写一读 B | MiB/帧 | GB/s @60 | MTK 场景/调色的面积门 |
|---|---:|---:|---:|---:|---|
| 716×1572 | 4,502,208 | 9,004,416 | 8.5873 | 0.540265 | 过 / 过 |
| 1080×2376 | 10,264,320 | 20,528,640 | 19.5776 | 1.231718 | 过 / 不过 |

- PF10 若按 RGBA16F 计 8 B/像素，改单面 32 位只按每次有效访问节省 4WH。PF26、PF18 与 RGBA8 相互替代时均为 4 B/像素，颜色编码本身不产生这样的格式字节差。不能把格式差、合并 pass 和专堆收益对同一访问重复相加。
- 1080×2376 的 2×色 + 1×resolve + 2×深名义 5B=51,321,600 B。三张图的 req 合计 51,884,032 B。前者是样本载荷，后者是单图需求之和，二者都不代表每帧读写。主色 DONT_CARE、resolve STORE 的情形不能假定 2×色、深度都写回片外。
- 边缘、暗角、混合读取、过绘、VRS、纹理缓存、压缩、tile 分块、驱动合并或拆分、栅栏与回写策略都会改变结果。Aux 重复候选与唯一载荷见 6.3。若一次整面读写都已被硬件省去，新增优化对这对访问的片外差可以为零。保持同等图像质量和分辨率才有可比性。

### 8.2 现有实测能解释到哪一步

LE2110 `stages-2234` 目录 20 份 frame.perfetto-trace 全部用本机 trace_processor_shell 查询。原 `LE2110-Stages-20261228-perf.tsv` 19 段 SHA 全符，共 1,011 个 counter 样本。多出 `02_selector` 9 个，单独记在 `traces.csv`。20 份合计 1,020 个 counter 样本，15 份只有全局和进程 GPU Memory，5 份另有 gpufreq。gpu_slice 共 0。17,653 条 slice 的 LiteHDR、TileMemory、tile_memory、DynamicCache、Tonemap、SceneColor、bandwidth 等筛选为 0，正值 error 统计为 0。再核 `gpu.tsv` 是忙碌率、频率、温度类，driver-cold 记录给出驱动与编译器。**已有实测不能将 FPS、内存峰值或整机 GPU busy 归因给上述开关，也没有给出外存读写字节。**

### 8.3 逐项反证

| 命题 | 能推翻或限制它的材料 | 结论强度 |
|---|---|---|
| 子通道调色必须配专堆 | 10 帧 6d0d2c1a 同图、Aux、无两种扩展 | 对这类实绘结构排除必要性，未把旧程序认作同版类型 |
| 一开 Lite 就一定压缩或改 10 位 | 74 条 VK Lite PF26 均无 b6，实帧写端 H 直通，原生另比矩形和精度 | 结构、实际常量、静态门三路相符 |
| 有 Tile 标志便在做 Lite | ES2 有 7 对，MTK 另有 VT/CSM，840 的默认画质与厂商候选可相反 | 排除独占，不能由此声称存在实绘 Tile 正例 |
| 同图读写便不会 STORE | J1H 3481 后继 E607，布局及依赖俱全 | 直接排除 |
| 暂态等于 lazy 或等于 Tile | 98 张暂态图实际类型 flags 1，无两扩展 | 直接排除 |
| 本帧更新曝光立即供本次调色 | 新旧 R16 分离，旧眼槽与新眼槽分离、VS flag=1 | 对三组样本排除，精确延迟未定 |

能连接两项的中间条件是**目标尺寸、样本数、用途和后续消费者**。例如缩小目标会改变 MTK 的面积判定，MSAA 改变 Lite 输入方式且限制 QCOM 创建，独立放大会留下采样依赖。没有证据证明 OnePass 本身写入厂商开关或专堆本身强制选择 Lite 排列。

## 九、GR 当前实现对照与可证伪方案

本机 `UE5EA/Engine/Build/Build.version` 为 5.5.4，`++GR+DevTest`，CL 1374017。以下是当前工作区的只读对照，路径相对 `UE5EA/Engine/Source/Runtime`。没有修改、编译或运行引擎与游戏。

| GR 源位置 | 当前行为 | 与本题的关系 |
|---|---|---|
| Engine/Private/SceneUtils.cpp L94–110 | r.Mobile.TonemapSubpass=1 或多视图，并需 MobileHDR、非移动延迟。inline 要 Vulkan，需支持 ShaderResolve、≤1×，或 r.Vulkan.MobileInlineMSAA 非零且非多视图 2×/4× | 判定内联后仍需看实际消费者和目标 |
| Renderer/Private/MobileShadingRenderer.cpp L484–488、846–855 | 需 ResolveScene、非仅深度、ForceMultiPass≠1 才能内联。DiscardColor 且非模拟平台可置 SceneColorInlineMemoryless。无 shader resolve 的多采样有保留 backing 的保护分支 | 可比较合并、resolve、保留色面三个维度 |
| Renderer/Private/SceneTextures.cpp L627–637 | 在 SceneColor 专用描述上加 TexCreate_Memoryless | 不能据此推其他附件同样丢弃 |
| VulkanRHI/Private/VulkanTexture.cpp L212–216、1624–1629 | 支持时加 TRANSIENT_ATTACHMENT，移除传输与采样位，申请 LAZILY_ALLOCATED | 若还需采样原图，先明确替代输出和读端 |
| VulkanRHI/Private/VulkanMemory.cpp L681–685、2840–2844、3061–3069 | 查 lazy memory type，申请不符时可移除 lazy 再选 | 和 QCOM 专堆、MTK 描述链分别验收 |

上述 GR 路径能对照内联、暂态、lazy 和回退。没有以 GR 代码填补 DFM 的枚举、延迟、堆生存期或性能数字。

### 只给验证设计，本次未执行

**主实验**　同一包、驱动、场景与固定视角，固定分辨率、画质、采样、预曝光、亮度、颜色输出、AA、动态分辨率、VRS、帧率上限、温度与频率区间。分别在可支持的设备上做 Lite 与对应厂商路径的 2×2。关/关、开/关、关/开、开/开四格按实际分派和绑定归组。若有持久化键，以创建设备后的状态验收。记录主场景到最终放大的完整依赖，保持压缩开关固定。另做精度与透明专项。不可达的组合标缺失，不以另一机型补格。

对每格取等长稳态窗口和重复轮次，交错顺序，预热资源，跟踪丢帧及温控。统计 GPU 时间、外存读取和写入、色深 store/load、各 pass 样本、峰值分配与图像差，给中位数及离散范围。以成本 Y 定义 `ΔLite=Y10−Y00`、`ΔHeap=Y01−Y00`，交互量 `Y11−Y10−Y01+Y00`。若交互量不能和重复波动分开，保留不确定性。帧间隔、整机 busy 或帧率上限不能替代 GPU pass 时间。

| 要验证的解释 | 最小新增观测 | 推翻条件 |
|---|---|---|
| 默认档与 GPU 条件能预测主分支 | 记录 GL_RENDERER 原串、设备级/强制级、匹配行、质量列、模式、最终 CVar、视图标志与两矩形 | 实际名字不匹配、后续覆盖或被视图否决，推翻仅按默认档归组 |
| 降位时 H 和读端严格配对 | 固定灰阶及亮点，在 1× 下交叉矩形同异、PrecisionMethod，记录 RT、H、b6、混合前后像素 | H 和解码不配，或同条件输出超出量化误差，需回查曝光及分支 |
| Aux 有固定帧延迟和写入密度 | 连续至少覆盖一次更新和一次跳过的帧，取 Aux/stride、R16、旧新 eye、每阶段结果，分测 Frequency 与 CPU Eye | 同帧同资源重叠、新槽被当前调色采样或真实坐标与模型不符 |
| 同 pass 可以舍弃颜色 | 对比 1×/2×/4×，列出 resolve、有效 load/store、屏障和所有后读 | 有持久化后读且无替代图时推翻可直接丢弃 |
| 厂商内存成功且有净收益 | 同一图的 type、heap、tile size/align、偏移、bind 返回、活动命令、提交边界。MTK 另录 pNext、登记表、动作及驱动结果 | 发生普通回退、未实际访问或统计窗口内带宽未下降，均不能宣称该收益 |
| 容量、复用和最终释放 | 比较阈值两侧、对齐恰满/越界、尺寸切换、RHIThread、计数归零、池移出和退出时成对的 allocate/free | 句柄仍被引用、跨提交重用无同步、游标或释放顺序不同，推翻相应生命周期假设 |

## 十、复查入口

在本题目录执行 `python -B -X utf8 boundaries.py` 复核设备表、SDK、轨迹、Aux 接口与实帧分组。`E:\dfm_analysis\.venv\Scripts\python.exe -B -X utf8 verify.py` 复核同一 Build ID 的 176 条指令、17 处标签及边界模型。同一解释器运行 `prediction.py` 复核末项传参与布局，运行 `output_path.py` 复核放大与辅助输出。另以 `python -B -X utf8 stage_overlap.py` 复核较早缓存。`python -B -X utf8 cards.py verify` 只读复核原卡。`audit.md` 记录其余命令、失败修正、各键位置和逐项外缺。`F:\dfm-workspace\reports` 的 Mobile-Tonemap、Mobile-Bloom、Forward-Captures、Frame-Samples、Shader-Quad79、Android-PerfGear-Matrix、Android-DeviceLevels、Resolution-Policy 与 LE2110-Stages 报告保留原历史。
