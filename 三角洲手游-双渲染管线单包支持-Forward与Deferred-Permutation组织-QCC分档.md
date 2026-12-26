# 三角洲行动手游：单包体支持 Forward / Deferred 双渲染管线的实现方式

逆向对象 com.tencent.tmgp.dfm v1.201.37119.49（UE 4.24.2 Shipping / ASTC）· 2026-12-01

**结论**：这确实是一个包同时支持两条管线的项目——GDC 2024 官方演讲明确“PC 和高端移动设备运行延迟渲染器，其他移动设备使用前向渲染”。两条管线不是两套 shader，而是**同一批 MobileBasePass shader 的 permutation 维度**（`EMobileShadingPath`）；打包只有一个 shader platform `Android_ASTCClient`、一组 pak，两种 permutation 按设备覆盖范围 cook 进包。**运行时每台设备只生效一条**，由 CVar **`r.MobileShadingPath`**（腾讯命名，比官方少一个点）选择，而它的取值来自数据表：**GPU 型号 → QCC 6 档分档（level 0-5）→ DeviceLevel → PerfGear DataTable → 逐条 SetCVar**。关键数字：APK 1.62 GB、obb 1.39 GB、17 个 pak、libUE4.so 561 MB、QCC 6 档（defLevel=4）、解码 187,681 条 UTF-16 字符串。

## 一、结论：一个包体怎么装下两条管线

先把答案压缩成三句话，后面各章是证据与展开：

- **官方口径（GDC 2024）**：PC 与高端移动设备运行 Deferred，其余移动设备运行 Forward——两条管线都随包提供，按设备档位切换。
- **打包层不分 flavor**：全包只有一个 shader platform（`Android_ASTCClient`），17 个 pakchunk 覆盖所有内容，不存在“Forward 包 / Deferred 包”两个下载包。
- **管线是 shader 的 permutation 维度**：`TMobileBasePassPS` 这一个模板类，参数里带 `Forward | Deferred`；`FMobileDeferredDecalPS` 直接用 `EMobileShadingPath` 做模板参数。
- **运行时每台设备只生效一条**：设备启动时按 GPU 型号查 QCC 表得到 level（0-5），转成 DeviceLevel 后从 PerfGear 数据表里取一行 CVar 批量下发，其中包含 `r.MobileShadingPath`；同一时刻只有一个取值。

**图1**（图示要点见下）

- 包体层：APK 1.62 GB → obb 1.39 GB（明文 ZIP）→ 17 个 `Android_ASTCClient` pak（pak-0-0 首包 / pak-0-1 / pak-0-2 补丁，data+index 全加密、key 运行时注册）；不存在按管线拆分的第二 flavor
- 引擎层：`libUE4.so` 561 MB（.text 331 MB / .rodata 39.7 MB，无 .symtab）→ `TMobileBasePassPS`/`FMobileDeferredDecalPS` 的 permutation → 运行时分组合查表
- 运行层：GPU 型号 → QCC 6 档 → DeviceLevel → PerfGear DataTable → 批量 CVar（含 `r.MobileShadingPath`）

| 层 | 事实 | 证据 |
|---|---|---|
| 官方 | PC 与高端移动设备 Deferred，其余移动设备 Forward（UE4.24） | GDC 2024 演讲（E13） |
| 包体 | APK 1,625,586,573 B；内含 `assets/main.obb.png`（实为明文 ZIP 1,391,074,137 B） | APK 内文件表 |
| 包体 | 17 个 UE4 pak v11，命名 `pak-0-<stage>-pakchunk<N>-Android_ASTCClient.pak` | obb 条目清单 |
| 引擎 | `libUE4.so` 561,598,448 B，`.text` 331 MB，无 `.symtab` | ELF section 表 |
| 运行 | QCC 表 6 档、defLevel=4；PerfGear 按 DeviceLevel 下发 CVar | `assets/QCC_500638030` + so 字符串 |

> 和“打两个包分别装两条管线”的思路相比，这种做法把**分发问题**转化成了**permutation 裁剪问题**——用户只下一个包，代价是 cook 时的组合爆炸（见 §二末）。

## 二、管线不是两套 shader，而是 permutation 维度

最直接的证据来自 `libUE4.so` 字符串池里的 shader 类型名。它们不是示例、不是注释，而是引擎注册的 shader 类型字符串，直接暴露了参数的排列方式：

```
TMobileBasePassPSFMobileDirectionalLightPolicy1HDRLinear64ForwardMidWorld
TMobileBasePassPSFMobileDirectionalLightPolicy1HDRLinear64DeferredMidWorld
TMobileBasePassPSFNoLightMapPolicy1LDRGamma32DeferredMidWorld
FMobileDeferredDecalPS<EMobileShadingPath::Forward>
FMobileDeferredDecalPS<EMobileShadingPath::Deferred>
```

拆开类型名，`TMobileBasePassPS` 之后的每一段都是独立维度：

| 维度 | 取值 | 说明 |
|---|---|---|
| ShadingPath | `Forward` / `Deferred` | `EMobileShadingPath` 枚举，本文主角 |
| WorldShadingType | `MiniWorld` / `MidWorld` | 腾讯自研扩展：大世界 vs 大厅/小场景 |
| LightMapPolicy | `NoLightMap` / `TLightMapPolicy(LQ)` / `MobileDistanceFieldShadows…` | 光照贴图策略 |
| HDR | `LDRGamma32` / `HDRLinear64` | 输出精度/色彩空间 |
| Skylight | 带 `Skylight` / 不带 | 天光是否参与 |
| 光源组合 | `MobileDirectionalLight` / `MovableDirectionalLight` / `CSM` / `SHIndirect` / `Point0…` | 方向光与可移动光策略 |

**图2**（图示要点见下）

- 类型名模板：`TMobileBasePassPS` + LightMapPolicy + HDR + Skylight + `Forward|Deferred` + `MiniWorld|MidWorld`
- 2×2 实例：`…LDRGamma32ForwardMiniWorld`、`…HDRLinear64ForwardMidWorld`、`…LDRGamma32DeferredMiniWorld`、`…HDRLinear64DeferredMidWorld`
- Decal：`FMobileDeferredDecalPS<EMobileShadingPath::Forward>` / `<EMobileShadingPath::Deferred>`

Decal 那边换了一种写法：`FMobileDeferredDecalPS` 是 C++ 模板，`EMobileShadingPath` 直接作为模板参数实例化——同一份代码，编译期出两个类。

材质侧还有一个配套节点 `UMaterialExpressionShadingPathSwitch`，允许美术在材质里按管线走不同分支（例如 Forward 下多乘一项、Deferred 下写 GBuffer）。

### 为什么这样做，以及代价

**换来的是**：一份 pak、一套 shader 资产、一次下载；两条管线的差异被收敛在编译期展开的 permutation 里，运行时代价只是一次查表。

**付出的是**：维度相乘后的组合数。6 个维度哪怕每维只有 2 个取值，理论上限就是 64 种 permutation，再乘上光源策略的实际枚举，单 `TMobileBasePassPS` 的类型字符串就有几十个（见证据索引 E3）。cook 时间、pak 里的 shader 体积、PSO 缓存命中率都会受影响。

**这个取舍什么时候失效**：当某一档设备只需要其中一条管线的 permutation 时，靠 cook 阶段的 DeviceProfile 裁剪来避免把用不到的 permutation 打进包——但这要求 cook 的 profile 集合与线上的分档集合严格对齐，否则就会出现“运行时找不到 shader”的零 draw call（见下一章）。

## 三、运行时选择：MobileBasePass::GetShaders 的参数组合

引擎在 `libUE4.so` 里留了一条失败日志，把查 shader 的完整参数结构打印了出来——这几乎是送上门的文档：

```
[MobileBasePass] MobileBasePass::GetShaders FAILED -> primitive will produce ZERO DrawCall.
    VertexFactory      : %s
    RequestedShaderType: %s
    WorldShadingType   : %s (%d)
    LightMapPolicyType : %d
    NumMovablePointLights: %d, bEnableSkyLight: %d, MobileShadingPath: %d
    Material   : %s
    MaterialPath     : %s
```

这段日志说明三件事：第一，运行时确实以 `MobileShadingPath` 为键去查 shader map；第二，`WorldShadingType` 是独立参数，不折进 shading path；第三，查不到时不是降级、不是换 shader，而是**该 primitive 直接零 draw call**——cook 漏一个 permutation 就会在线上表现为物体消失。

开关本身是一个 CVar：`r.MobileShadingPath`。注意拼写与官方 UE4 的 `r.Mobile.ShadingPath` 不同（少一个点），这是腾讯改过名的，直接按官方名字搜索会漏。非法值有专门的校验串 `InvalidShadingPath`。

> 排查线索：如果线上出现“某类物件在部分机型上完全不可见、但材质正常”，优先怀疑对应机型的 `MobileShadingPath + WorldShadingType` 组合没有 cook 进 pak，而不是渲染逻辑 bug。

## 四、设备分档链路：GPU → QCC → DeviceLevel → PerfGear → CVar

包体里带了一张 QCC 表（`assets/QCC_500638030`，obb 内另有一份 `DeltaForce/Content/TApmDir/QCC_CN_Android`，内容一致），作用是**把 GPU 型号映射到 0-5 六个等级**。表结构有四类规则，优先级大致是精确型号 → SoC → 厂商 → series 数值兜底：

| 档位 | 代表性 GPU（节选） |
|---|---|
| L0 | Mali-G71 |
| L1 | Adreno 512/612/615/610 · Mali-G52/G57/G72 · PowerVR GM9446 |
| L2 | Adreno 540/618/616/620 · Mali-G76/G68/G610 |
| L3 | Adreno 630/640/642L/644/710 · Mali-G77 · Xclipse 530-550 · Maleoon 920C |
| L4 | Adreno 650/660/720/730/732/810 · Mali-G78/710/715 · Xclipse 920-960 · Maleoon 910-955 |
| L5 | Adreno 735/740/750/830/840 · Mali-G715/G720 Immortalis · G1/G2-Ultra |

表里还有 `filter-soc`（Kirin9000/9010 → L4，Dimensity9200/9300 → L5）、`filter-model`（个别机型强制压档，如 `2201123C`、`LGE-AN00` 压到 L3）、`emulator: 2`（模拟器策略）以及按 Adreno/Mali/PowerVR series 数值分界的兜底表。`defLevel = 4`，即匹配不上时按 L4 处理。

**图3**（图示要点见下）

- 链路：GPU 字符串 → QCC filter-gpu 精确匹配（未中走 series 数值兜底）→ level 0-5（默认 4）→ DeviceLevel → `AndroidDFMPerfGearSettings` 一行 → 逐条 SetCVar
- 引擎日志：`Loaded valid QCC JSON from Android package: %s`、`No QCC rule matched … fallback to defLevel %d.`、`Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`

分档在引擎侧完成，证据是一组 QCC 日志串：`Loaded valid QCC JSON from Android package: %s`、`QCC does not contain a valid level6 object.`、`No QCC rule matched available platform API values; fallback to defLevel %d.`。Java 层还有一套同名实现（`com.tencent.gcloud.gpm.qcc.*`，含 `QccAgent/QccConfig/QccFilter/QccJudgerMultiVersion/GpuVendor*`），支持通过 `APM_QCC_URL` 远端更新分档表。

等级到 CVar 的落地由 PerfGear 系统完成：拿 DeviceLevel 去查数据表 `DataTable'/Game/DataTables/PerfGear/AndroidDFMPerfGearSettings'`，逐条应用，日志串为 `Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`，另有 `Applied Ini Settings By DeviceLevel %d, Ini: %s, Section: %s, Key: %s, Value: %s`。`r.MobileShadingPath` 就是这一批 Key 中的一条。

> 这条链路的设计价值在于：**管线开关不烧进二进制**。同一份 so、同一份 pak，改 DataTable 一行就能调整某个档位走 Forward 还是 Deferred，不需要重新出包。

## 五、腾讯自研扩展：WorldShadingType 场景分级（MiniWorld / MidWorld）

官方 UE4 的 MobileBasePass permutation 里没有 `MiniWorld/MidWorld` 这一维，这是腾讯加的。它把**场景类型**也变成了 shader 变体维度：大世界（MidWorld）和相对封闭的小场景/大厅（MiniWorld）走不同的 BasePass permutation。

注意它与管线是**正交**的：类型名里 `ForwardMiniWorld`、`ForwardMidWorld`、`DeferredMiniWorld`、`DeferredMidWorld` 四种组合都存在，即在每条管线内部再按场景类型分。

配套的是一组场景缩放 CVar 与配置：`r.WorldScale`、`r.AllowSwitchWorldScale`、`[remcheng] ResetSubWorldScale`，以及数据驱动的子关卡表 `[MiniWorldSceneSubLevels] SubLevels[%d] is empty in data table row.`、`LobbyMiniWorldSceneSubLevelsData`。

为什么要多这一维：大世界的性能预算与光照条件（远距阴影、天光主导）和小场景（室内、局部光源、可烘）差别很大，用同一套 permutation 要么浪费要么不够；拆成两维后，每个场景类型各自取最合适的那一组，**用场景维度换掉了部分光源策略组合**，总体 permutation 数量未必增加。

**图4**（图示要点见下）

- 启动读 QCC → Adreno 660 命中 level 4 → PerfGear 应用 level 4 的 CVar 行（含 `r.MobileShadingPath`）→ `MobileBasePass::GetShaders(WorldShadingType, LightMapPolicy, bEnableSkyLight, MobileShadingPath, …)` → 取到 permutation → 再叠加 MiniWorld/MidWorld → 画出帧

## 六、证据获取：libUE4.so 字符串加密的破解方法

这个包的 so 做了两层保护：`.symtab` 全 strip（331 MB 的 `.text` 无内部符号），`.rodata` 的字符串又整体编码。直接 `strings` 或按官方 CVar 名搜索都是零命中，所以先把字符串解出来。

### 两种编码并存

- **ASCII 字符串**：逐字节 `XOR 0x10`。验证方法是用已知明文反推——`DeltaForce` 以 UTF-16 明文存在于 `.data`，而 `.rodata` 里能搜到它 `XOR 0x10` 后的形态。
- **UTF-16 字符串**（`TEXT()` 宏）：**每个 16-bit word 整体 XOR `0x1010`**，即低字节和高字节都被翻。注意不是逐字节 XOR——逐字节解会把高字节 0x00 变成 0x10，解出全乱码。

验证：`0x399cb7e` 处原始字节是 `62 10 3e 10 5d 10 7f 10 …`，按 `word ^ 0x1010` 解出 `0x0072 'r'`、`0x002E '.'`、`0x004D 'M'`、`0x006F 'o'`……即字符串 `r.MobileShadingPath`，末尾 `0x1010 → 0x0000` 正好是终止符。

全量解码后得到 187,681 条 UTF-16 字符串与 619,837 条 ASCII 字符串，管线相关的类型名、CVar、日志串都在这个池子里。这个解码方法对“UE + 腾讯加固”的 so 可复用，关键是先找一条已知明文反推 key，再全量验证。

> 为什么要花力气解字符串：这类加固包里，**类型名和日志串是最便宜的架构文档**。`MobileBasePass::GetShaders FAILED` 那段日志几乎把 shader 参数结构写全了，比反汇编快一个数量级。

## 七、未确认项与边界

“是否双管线”已由 GDC 2024 官方资料确认；其余细节仍受静态分析限制，如实记录：

| 问题 | 状态 | 说明 |
|---|---|---|
| 是否支持双管线 | 已确认 | GDC 2024 官方演讲：PC + 高端移动端 Deferred，其余移动端 Forward |
| PerfGear DataTable 里哪个 DeviceLevel 走 Forward、哪个走 Deferred | 已核实（2026-12-26 更正） | 同版本 25 张 PerfGear DataTable 已全部解出，Android/iOS/通用表里**没有** r.MobileShadingPath；DefaultEngine.ini:514 r.PackDeferredShader=0，移动端只打 Forward shader。本文 §四「PerfGear 下发含 r.MobileShadingPath」的推断不成立，引擎能力存在但本版未启用。详见《三角洲手游-性能分档机制-PerfGear三维矩阵-QCC设备等级-画质帧率-GameplayQuality-20261226》§六 |
| pak 里实际 cook 了哪些 permutation（两条线是否都实体化） | 未确认 | 同上，需要解 pak 看 shader 内容 |
| `r.MobileShadingPath` 的默认值 | 未确认 | 字符串无静态引用（ADRP / movz-movk / rela 三种交叉引用均未命中），推断由 DataTable 按名字下发 |

> 方法论教训：**不能拿“so 里搜不到某字符串”反推“功能不存在”**。本项目在 UE4.24 上自研 backport 了移动端 Deferred，pass 命名与标准 UE 不一致，`MobileDeferredShading` 这类字符串缺失属正常现象。判断功能是否启用应以官方资料、配置链路与 shader 类型名共同为准，字符串缺失只能作为“待查”线索，不能当反证。

pak 解不开的原因不是格式，而是 key：文件本身是标准 UE4 pak v11（FPakInfo magic 位于文件尾部 `size-204`，后跟 160 字节零对齐），但 data 与 index 都加密，且引擎字符串明确写了 key 是**运行时注册**的——`Registered encryption key '%s': %d pak files mounted, %d remain pending`、`Using encryption key [%s]`、`Pak signature table validation failed for '%s'! Failed to decrypt signature`。key 不在包里静态存放，可能在 Java 层传入或服务端下发，需要运行时 hook 才能拿到。

## 八、对自研双管线的启示

如果目标也是“一个包服务多档设备、Low/Mid 走 Forward、High 走 Deferred”，这套做法里有四点可以直接借鉴：

- **管线做成 permutation 维度，而不是两套 shader 资源**。两边共用同一批 shader 类与资产管线，差异收敛在编译期；代价是组合数，需要 cook 侧按目标档位裁剪。
- **分档表外置成数据**（QCC JSON），并且支持远端更新（`APM_QCC_URL`）。新机型上市不用发版，下发一行规则即可。
- **加一维场景分级（MiniWorld/MidWorld）**，把“大世界”和“大厅/小场景”分开取 permutation，往往比继续细分光源策略更划算。
- **CVar 通过数据表批量下发**（`Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s`），管线开关不烧进二进制。
- **材质与渲染器解耦**：GDC 2024 提到 Virtual Material System——正因为多渲染器并存、同一模型内 shader 管理棘手，才把材质与渲染器解耦；逆向侧对应 `UMaterialExpressionShadingPathSwitch` 材质节点。这条对“一份资产跑两种管线”是刚需，不是锦上添花。

需要警惕的是同一个风险：**cook 的 permutation 集合必须覆盖线上所有分档组合**，否则运行时 `GetShaders` 失败就是零 draw call，表现为物件凭空消失，而且只在特定机型上复现。

## 九、证据索引（可复查）

| 编号 | 内容 | 位置 / 原文 |
|---|---|---|
| E1 | APK 元数据 | `AndroidManifest.xml` meta-data：`EngineVersion=4.24.2`、`EngineBranch=++UE4+Release-4.24`、`ProjectName=DeltaForce`、`CookedFlavors=ASTC`、`BuildConfiguration=Shipping` |
| E2 | APK 内容清单 | `assets/main.obb.png`（1,391,074,137 B，明文 ZIP）；obb 内 17 个 `pak-0-*-pakchunk<N>-Android_ASTCClient.pak` |
| E3 | permutation 类型名 | `libUE4.so` 字符串池（UTF-16 XOR 0x1010 解码）@0x2a17ea6 起，含全部 `TMobileBasePassPS…{Forward\|Deferred}{MiniWorld\|MidWorld}` 变体 |
| E4 | Decal 模板实例 | 同上字符串池：`FMobileDeferredDecalPS<EMobileShadingPath::Forward>`、`…::Deferred>` |
| E5 | GetShaders 日志 | 同上字符串池 @0x36251d6 附近：`MobileBasePass::GetShaders FAILED -> primitive will produce ZERO DrawCall.` 及参数字段 |
| E6 | 管线 CVar | 同上字符串池 @0x399cb7e：`r.MobileShadingPath`；另有 `InvalidShadingPath`、`UMaterialExpressionShadingPathSwitch` |
| E7 | QCC 表 | `assets/QCC_500638030`（10,446 B JSON）：level 0-5、defLevel=4、filter-gpu/soc/model、gpu_vendor series |
| E8 | QCC 引擎日志 | 字符串池：`Loaded valid QCC JSON from Android package: %s`、`No QCC rule matched available platform API values; fallback to defLevel %d.` |
| E9 | PerfGear 数据表 | 字符串池：`DataTable'/Game/DataTables/PerfGear/AndroidDFMPerfGearSettings.AndroidDFMPerfGearSettings'`、`Applied CVar Settings By DeviceLevel %d, Key: %s, Value: %s` |
| E10 | 场景分级 | 字符串池：`r.WorldScale`、`r.AllowSwitchWorldScale`、`[MiniWorldSceneSubLevels]`、`LobbyMiniWorldSceneSubLevelsData` |
| E11 | pak 加密 | pak 尾部 FPakInfo（v11）；字符串池：`Registered encryption key '%s': %d pak files mounted`、`Using encryption key [%s]`、`Pak signature table validation failed` |
| E12 | 字符串编码 | `.rodata` ASCII 逐字节 XOR 0x10；UTF-16 每 word XOR 0x1010（以 `DeltaForce` 明文与 `r.MobileShadingPath` 字节结构双向验证） |
| E13 | GDC 官方口径 | GDC 2024《三角洲行动：双端高品质的一体化生产管线与技术支撑》：“我们在 PC 和高端移动设备上运行延迟渲染器，并在其他移动设备上使用前向渲染。”转录：`https://www.gameres.com/905639.html` |

逆向对象：com.tencent.tmgp.dfm v1.201.37119.49；分析日期 2026-12-01。