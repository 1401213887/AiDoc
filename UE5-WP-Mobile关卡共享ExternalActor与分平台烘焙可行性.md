# UE5 WP 共享关卡方案与效果验证

**引擎插件迁移后，MI 8 与 Linux DS 均进入 NeoRingMobile。** 900 组查询的命中与阻挡判定一致，逐条对照迁移前记录也无变化。地台仍有一处接触点高度相差 26.66 cm。

UE 5.5.4 · CL 1374017　／　Android Development · ASTC · Vulkan　／　2027-01-01 · 引擎插件 CL 1391720 · 真机联机复测

## 迁移后复测 · 真机进图与碰撞

**标准包进图成功。** MI 8 经 USB 转发连接本轮 Linux DS。客户端[收到地图名](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/join/device.log#L2106)后[重新加载完成](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/join/device.log#L2376)，服务端记录 [Join succeeded](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/join/server.log#L1338)。双方实际加载的 21 个静态网格 Actor 与解包记录逐一对应。

| E1 · 连服后的关卡 | E2 · 真机网络统计 |
|---|---|
| [![E1 · 连服后的关卡](WP-NeoRingMobile-Repack/joined.png)](WP-NeoRingMobile-Repack/joined.png) | [![E2 · 真机网络统计](WP-NeoRingMobile-Repack/network.png)](WP-NeoRingMobile-Repack/network.png) |
| Mobile 门框、球体、风车和 5 个路障均已加载。 | stat net 显示客户端与 DS 的双向收发。 |

### 门洞与球体 · 同机位碰撞对照

绿色胶囊通过门洞，橙色胶囊在 86.00 cm 处受阻。两端结果相同。

| F1 · 查询前 | F2 · 碰撞查询 |
|---|---|
| [![F1 · 查询前](WP-NeoRingMobile-Repack/near.png)](WP-NeoRingMobile-Repack/near.png) | [![F2 · 碰撞查询](WP-NeoRingMobile-Repack/collision.png)](WP-NeoRingMobile-Repack/collision.png) |
| 左侧门洞和右侧白球为 Mobile 专属物件。 | 黄线为射线，绿点为命中点。可放大切换对照。 |

| 查询类型 | MI 8 命中 | DS 命中 | 命中结果或对象不同 |
|---|---|---|---|
| 简单射线 | 274 / 300 | 274 / 300 | 0 |
| 复杂射线 | 274 / 300 | 274 / 300 | 0 |
| 角色胶囊扫掠 | 285 / 300 | 285 / 300 | 0 |
| **合计** | **833 / 900** | **833 / 900** | **0** |

**阻挡一致，接触点有差异。** [900 组查询](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/probe/collision.csv)中，双方均命中 833 次、未命中 67 次，起点重叠判定全部一致。仅地台侧面一组的接触点偏差超过 1 mm。该组 `ImpactPoint.Z` 相差 **26.66 cm**，法线相同，胶囊中心只差 **0.000261 cm**。

**迁移前后对照。** [本轮记录](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/probe/summary.json)与[迁移前记录](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/collision.csv)按对象、方向、路径和查询类型对齐后，900 行数据均相同。额外 [6 组高度复测](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/probe/contact.json)也复现了原结果。下节的 PhysX 独立实验沿用迁移前记录。

<details>
<summary>构建、取样方法与原始证据</summary>

**构建**　BulletTest 启用引擎 Editor 插件 `WorldPartitionActorSharing`（待提交 CL 1391720）。[Android ASTC](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/cook_android.log#L2070) 和 [LinuxServer](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/cook_mobile.log#L2008) 重新 Cook，均以 `-WPActorSharing` 注册 28 个共享 Actor。DS 另加 `-asset_platform=mobile`。两次 Cook 均为 0 错误，分别有 75 和 70 条警告。沿用 Development 运行时二进制，重新封装 [Android](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/stage.log#L456) 和 [DS](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/dsstage.log#L161)。

**包内资产**　[解包对照](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/package.json)确认两个包的 NeoRing 目录均只含 NeoRingMobile 和同一流送 Cell。主图 15 个、Cell 6 个静态网格 Actor 的引用与标签一致，13 份 BodySetup 数据逐字节相同。Mobile 门和球体均在，未打入 PC 主图。

**测量**　E1、E2 来自标准包。F1、F2 与数值来自重新链接的[诊断版](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/TrialCollision.cpp)，其 Android OBB 和 DS Pak 分别与标准包 [SHA-256 相同](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/online.json)。排除天空球后，20 个对象各测 3 个轴、每轴 5 条路径，分别执行简单射线、复杂射线和半径 34 cm、半高 88 cm 的胶囊扫掠。手机 2 轮、DS 3 轮各自可重复，统计取首轮。285 次胶囊命中含 63 次起点重叠，胶囊中心最大差 0.001005 cm。

**边界**　此次只验证静态场景。未覆盖正式 S1Game 的角色移动纠正、武器伤害及公网链路。设备日志有 [SGSR 目录缺失](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/join/device.log#L257)、[材质回退](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/join/device.log#L1682) 和 [UWAActor 缺失](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/join/device.log#L1894)，未阻断联机。两轮结束后均恢复原 APK、OBB 与启动配置，并关闭应用。

[APK](file:///D:/BulletPair731/EngineShare1391720/Android/BulletTest-arm64.apk) · [OBB](file:///D:/BulletPair731/EngineShare1391720/Android/main.1.com.YourCompany.BulletTest.obb) · [LinuxServer 目录](file:///D:/BulletPair731/EngineShare1391720/Server/LinuxServer) · [DS Pak](file:///D:/BulletPair731/EngineShare1391720/Server/LinuxServer/BulletTest/Content/Paks/BulletTest-LinuxServer.pak) · [手机查询日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/probe/device.log#L5061) · [DS 查询日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/probe/server.log#L2709) · [逐条结果 CSV](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/repack/probe/collision.csv)

</details>

<details>
<summary>迁移前联机记录与截图 · 2026-12-31</summary>

**进图通过。** MI 8 安装差异化 Android 包，经 USB 连接归档的 Linux DS。客户端[收到地图名](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/join2/device.log#L2106)后重新进图，服务端记录 [Join succeeded](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/join2/server.log#L1339)。双方实际加载的 21 个静态网格 Actor 全部对应。

| C1 · 连服后的关卡 | C2 · 真机网络统计 |
|---|---|
| [![C1 · 连服后的关卡](WP-NeoRingMobile-Online/joined.png)](WP-NeoRingMobile-Online/joined.png) | [![C2 · 真机网络统计](WP-NeoRingMobile-Online/network.png)](WP-NeoRingMobile-Online/network.png) |
| Mobile 门框、球体、风车和 5 个路障均已加载。 | 实机 stat net 显示双向收发。点击图片可查看原图。 |

### 同一机位看碰撞

**门洞能通过，球体能挡住胶囊。** 绿色胶囊到达门后终点，橙色胶囊前进 86.00 cm 后碰到球体。黄色射线末端的绿点是实际命中位置。

| D1 · 查询前 | D2 · 碰撞查询 |
|---|---|
| [![D1 · 查询前](WP-NeoRingMobile-Online/near.png)](WP-NeoRingMobile-Online/near.png) | [![D2 · 碰撞查询](WP-NeoRingMobile-Online/collision.png)](WP-NeoRingMobile-Online/collision.png) |
| 左侧门洞和右侧白球为 Mobile 专属物件。 | MI 8 实时绘制。放大后按方向键切换同机位画面。 |

| 查询类型 | MI 8 命中 | DS 命中 | 命中结果或对象不同 |
|---|---|---|---|
| 简单射线 | 274 / 300 | 274 / 300 | 0 |
| 复杂射线 | 274 / 300 | 274 / 300 | 0 |
| 角色胶囊扫掠 | 285 / 300 | 285 / 300 | 0 |
| **合计** | **833 / 900** | **833 / 900** | **0** |

**地台侧面的阻挡位置几乎相同。** 胶囊沿地台侧面扫掠时，双方命中同一物体，表面法线相同，胶囊中心仅差 0.000261 cm，但 `ImpactPoint.Z` 相差 **26.66 cm**。这组高度差可以在完全不加载游戏资产的实验中复现。

### 测试方法与证据

**样本与路径**　复用同批差异化 Android ASTC Cook，重新生成 APK 和 OBB。[首次成功联机](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/join2/device.log)直接连接归档 DS。两次碰撞复测给双端程序增加查询和记录功能，Android OBB、DS Pak 的 SHA-256 始终未变。每个诊断版本在手机上测 2 轮、DS 上测 3 轮。各轮结果稳定。从实装 OBB 解出 Android Pak，13 种网格的碰撞数据与 DS 全部相同。

**取样**　主图 15 个、流送 Cell 6 个静态网格 Actor。排除天空球，对其余 20 个对象沿世界 X、Y、Z 各取 5 条路径。每条路径执行 Visibility 简单射线、复杂射线和 Pawn 胶囊扫掠，胶囊半径 34 cm、半高 88 cm。比较相同起终点下整个场景的首个阻挡对象，忽略 Pawn 自身。重复轮次不增加样本数。

**结果**　833 次命中、67 次未命中。285 次胶囊命中里，63 次在起点就有重叠，双方记录相同。其余 222 次中，地台这一例的接触点偏差最大。所有命中位置的胶囊中心最大差为 0.001005 cm。

**范围**　本次验证 USB 转发下的真实连接、静态场景与碰撞查询。未覆盖公网、正式 S1Game 整图、角色移动纠正和武器伤害。设备日志有 `M_Scene_Stylized` 默认材质回退和 `/UWAGOT/UWAActor` 缺失提示。测试后已恢复 MI 8 原 APK、OBB 并关闭应用。

[打包结果](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/stage.log#L461) · [包体哈希与联机核对](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/package_check.json) · [设备日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/device.log#L3747) · [服务端日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/server.log#L1520) · [900 组明细](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/collision.csv) · [结果汇总](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/summary.json) · [测试代码](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/TrialCollision.cpp)

### 地台接触点复测

**复测地台侧面**　沿 Y 轴从 `(−2163, −3817, 1401)` 扫到 `(−2163, −12052, 1401)`，坐标单位为 cm。两端法线均为 `(−0.2672383, 0.9636304, 0)`。固定半径 34 cm，改变半高，复测结果如下。

| 形状及半高 | MI 8 接触点 Z | DS 接触点 Z | 高度差 |
|---|---|---|---|
| 球体 34 cm | 1401.000 | 1401.000 | 0.000 cm |
| 胶囊 44 cm | 1402.443 | 1402.443 | 0.000 cm |
| 胶囊 60 cm | 1402.443 | 1402.443 | 0.000 cm |
| 胶囊 75 cm | 1402.443 | 1379.122 | 23.321 cm |
| 胶囊 88 cm | 1375.786 | 1402.443 | 26.657 cm |
| 胶囊 98 cm | 1402.443 | 1402.443 | 0.000 cm |

半高 75 和 88 cm 时出现明显高度差。球体对照没有高度差。固定胶囊首次参与计算的端点后，双端返回相同高度。

[胶囊中心、法线和接触点](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/contact.json) · [手机复测](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/device.log#L3789) · [DS 复测](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/probe2/server.log#L1562)

</details>

## 26.66 cm 的接触点差异会影响什么

**差异来自 PhysX 的浮点计算和接触点选择。** 命中的是共享地台 `/Engine/BasicShapes/Cube`。两端的碰撞数据逐字节相同。用代码创建盒子和查询形状，完全不加载地图或资产，小米 8 和 Linux 仍分别复现了联机时的六组结果。

胶囊直边贴住地台侧面时，能同时接触的是一段竖线。按现场姿态计算，这段线从 Z = 1347.000 延伸到 1402.443 cm。DS 取了地台上沿，手机取了线上的另一个点。两点沿侧面法线只差 **0.000235 cm**。

<img src="WP-NeoRingMobile-Online/contact.svg" width="680" alt="胶囊与地台侧面的接触线及两端选点" />

**角色移动**　用 [S1 姿态构造值](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Public/GameFramework/S1CharacterMovementComponent.h#L153)（半径 30、半高 90 cm）向地台扫 24 cm。10,855 组命中判定全部一致，双方都命中时，阻挡距离最大相差 约 0.00145 cm。按离地 2 cm 代入 [StepUp 初筛](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/GameFramework/S1CharacterMovementComponent.cpp#L9580)，5 组会走不同分支。这几处台沿比假设地面高约 93～94 cm，超过默认 50 cm 跨高。初筛不同不代表最后一端能跨上去。

**常规子弹**　[客户端和 DS 静态弹道](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/GAWeapon/GAWBulletActor_Trajectory.cpp#L988)调用[半径为零的复杂射线](file:///D:/GR_DevTest/S1Game/Plugins/GenericWeaponSystem/Source/GenericWeaponSystem/Private/GWSWeaponWorldSubsystem.cpp#L550)。从包里取出地台的 48 个三角形，复测 9,165 条射线，4,029 条命中，命中判定、距离和落点全部相同。**带半径的检测**在终点恰好落在表面附近时仍可能分歧。

**建议**　保持 Android 与 DS 共用 Mobile 碰撞资产。角色跨台阶优先用向下探测的台面高度作最终判断。回归测试关注贴边跨阶和带半径弹道擦掩体。这里验证到物理查询和代码分支，未实测 S1 角色回拉、动态骨骼或伤害结算。

### 首次选点对照

**分歧出现在第一次选胶囊端点时。** [PhysX 裁剪扫掠范围](file:///D:/GR_DevTest/UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/PhysX/src/NpSceneQueries.cpp#L225)后，内部临时盒中心 Y 相差 0.00048828125 cm。[GJK](file:///D:/GR_DevTest/UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/GeomUtils/src/gjk/GuGJKRaycast.h#L80) 要在胶囊轴线上找沿搜索方向最远的一端。理论上两端投影相等。[代码用严格大于比较](file:///D:/GR_DevTest/UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/GeomUtils/src/gjk/GuVecCapsule.h#L168)，Android 的下端投影大一个单精度浮点间隔，Linux 两端相等，选了上端。

| 仅改变首次支撑点 | MI 8 接触点 Z | Linux 接触点 Z | 高度差 |
|---|---|---|---|
| 原库默认结果 | 1375.786 | 1402.443 | 26.657 cm |
| 固定上端 | 1402.443 | 1402.443 | 0.000 cm |
| 固定下端 | 1375.786 | 1375.786 | 0.000 cm |

在同源诊断代码中，只改首次端点，保留之后的迭代与[接触点插值](file:///D:/GR_DevTest/UE5EA/Engine/Source/ThirdParty/PhysX3/PhysX_3.4/Source/GeomUtils/src/gjk/GuGJKSimplex.h#L129)。两端每次都能得到目标高度。未干预的重放结果与各自的原库吻合。UE [按时间计算胶囊中心](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Collision/CollisionConversions.cpp#L445)，另把[物理库返回的点](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Collision/CollisionConversions.cpp#L482)写入 `ImpactPoint`。

**复现条件**　沿用原联机试验的 34 / 88 cm 胶囊。单盒场景用 `PxScene::sweep` 稳定复现。直接调用 `PxGeometryQuery::sweep` 跳过场景裁剪时两端均取上沿。独立 DS 启动首帧另测得 Z = 1401.979 cm，首帧只用于提取几何姿态。联机轮次和隔离实验分开计数。

[地台姿态](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/extract/stdout.log#L1253) · [碰撞数据哈希](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileStage/all-bodies.json) · [最小复现代码](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/sweep.cpp) · [首次选点对照](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/traceBuild.py) · [MI 8 迭代](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/android.trace) · [Linux 迭代](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/linux.trace) · [几何核算](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/reason.json)

### 移动与弹道的边界测试

**跨台阶**　地面可走、角色处于行走状态且启用额外检查时，S1 会先比较接触点高度与 `脚底 Z + max(最大跨高 − 离地距离, 0) + 0.707 × 半径`。假设离地 2 cm、最大跨高 50 cm，原 34 / 88 cm 样本的阈值为 1385.038 cm，恰在两个接触点之间。原试验只做了扫掠，没有行走中的角色。

换成 30 / 90 cm 胶囊后，一组短扫中双方前进距离都是 19.66364 cm，接触点却分别在 1374.737 和 1402.854 cm。代入阈值 1380.21 cm 后，手机会继续尝试，DS 会提前返回。[后续仍会检查实际台面高度](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Components/CharacterMovementComponent.cpp#L8015)。姿态参数可由[运行时数据](file:///D:/GR_DevTest/S1Game/Source/S1Framework/S1Game/Private/GameFramework/S1CharacterMovementComponent.cpp#L6420)覆盖。

**擦边**　另将 30 / 90 cm 胶囊扫 82.35 m，10,855 组中 1 组在远端擦过斜面时手机命中、Linux 未命中。原 34 / 88 cm 胶囊扩展 9,165 组长扫，命中一致，但掠过棱边时阻挡距离最大差 1.901 cm。此处涉及实际阻挡距离，与原例的沿面选点不同。

**带半径的弹道**　[武器查询](file:///D:/GR_DevTest/S1Game/Plugins/GenericWeaponSystem/Source/GenericWeaponSystem/Private/GWSWeaponWorldSubsystem.cpp#L958)在半径大于零时走球扫。地台复杂网格上，半径 1 和 5 cm 各 9,165 组均无命中分歧，阻挡距离最大差分别为 0.00586 和 0.00440 cm。再选两条误差最大的路径，把终点刻意设在双端阻挡距离附近，42 个临界长度中有 20 个命中结果不同。这些是构造的边界用例，不能用于估算游戏中的发生率。

[短扫及长扫统计](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/edges.json) · [盒体对照](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/stats.json) · [网格查询代码](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/mesh.cpp) · [网格统计](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/meshStats.json) · [真机明细](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/mesh-android.csv) · [Linux 明细](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/online/contact-study/mesh-linux.csv)

## 同机位截图对比

两图使用同一台 `Trial_Camera`，均加载 7 个路障和 18 个常驻对象。左列为 PC 关卡 `NeoRing`，右列为 Mobile 关卡 `NeoRingMobile`。

### 编辑器 · 2560 × 1440

路障与建筑位置对齐，Mobile 图前景的地面网格更清晰。RGB 通道平均绝对差为 **2.61 / 255**，原因待查。

| A1　PC 关卡 · NeoRing | A2　Mobile 关卡 · NeoRingMobile |
|---|---|
| [![A1 · 编辑器 · PC 关卡 · NeoRing](WP-NeoRingMobile-Compare/editor-NeoRing.png)](WP-NeoRingMobile-Compare/editor-NeoRing.png) | [![A2 · 编辑器 · Mobile 关卡 · NeoRingMobile](WP-NeoRingMobile-Compare/editor-NeoRingMobile.png)](WP-NeoRingMobile-Compare/editor-NeoRingMobile.png) |
| [相机参数](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/pc/editor.json) · [加载日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/pc/editor.log#L2990) | [相机参数](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/mobile/editor.json) · [加载日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/mobile/editor.log#L3023) |

### Android 实包 · 1072 × 536

同一台 MI 8 分别安装两套 APK 和 OBB。两张原生视口截图中有差异的像素为 **0 / 574,592**。两包均按 Android 筛选资产，本轮未测 Win64 客户端。

| B1　PC 关卡 · NeoRing | B2　Mobile 关卡 · NeoRingMobile |
|---|---|
| [![B1 · Android 实包 · PC 关卡 · NeoRing](WP-NeoRingMobile-Compare/android-NeoRing.png)](WP-NeoRingMobile-Compare/android-NeoRing.png) | [![B2 · Android 实包 · Mobile 关卡 · NeoRingMobile](WP-NeoRingMobile-Compare/android-NeoRingMobile.png)](WP-NeoRingMobile-Compare/android-NeoRingMobile.png) |
| [进图](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/pc/mi8/device.log#L4371) · [相机](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/pc/mi8/device.log#L4424) · [包清单](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/pc/IoStore.csv) | [进图](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/mobile/mi8/device.log#L4418) · [相机](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/mobile/mi8/device.log#L4472) · [包清单](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/mobile/IoStore.csv) |

**机位**　两图相机 GUID 相同。位置 XYZ 为 `(−5380, −5660, 1790) cm`，俯仰、偏航、滚转为 `(−5.2°, −74.5°, −3.5°)`，视场角为 86°。真机从 `PlayerCameraManager` 回读的位姿和视场角均与编辑器一致。各组按原分辨率比较 RGB，不跨组比像素。

**怎样确认确实切了图？**　两包的 `libUnreal.so` 一致。NeoRing 目录下各自只含目标主图和一个流送 Cell，真机日志分别命中 `NeoRing / 16UH7C0U5T1WO5PBEQWZ83TZO` 和 `NeoRingMobile / 0BKD11GTK8Y9ZDKNZVU8545QT`。两次各加载 7 个源路障。两张手机图的 SHA-256 相同。

**构建记录**　Android ASTC Development，两次各 Cook 1,976 个包，Cook 汇总为 0 错误，PC 图 853 条警告，Mobile 图 852 条。日志另见水面材质缺失及退出时的 PhysX 报错。已恢复手机原包并退出。

[PC 图 Cook](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/pc/UAT.log) · [Mobile 图 Cook](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/mobile/UAT.log) · [安装与恢复](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/deploy.log) · [机位、像素与哈希](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/evidence.json)

## 迁移前基线 · Android 对应的 DS 打包与 Pak 核验

**Android 服用 `NeoRingMobile`，LinuxServer Cook 时须传 `-asset_platform=mobile`。** 漏传时，Mobile 图也会选中 PC 门和方盒。PC 服另用 `NeoRing` 和 pc 筛选。

**BulletTest Linux x86-64 Development 分步打包成功。** 主图 15 个、Cell 6 个静态网格 Actor 的对象名、归属和网格引用与 Android ASTC Cook **21 / 21** 匹配。去重后 **13 / 13** 种网格的 `BodySetup` 数据逐字节一致。

| 对照物 | LinuxServer 默认 Cook | Android Cook 与 Mobile DS 最终 Pak |
|---|---|---|
| Cell 中的门 | PC 门 | `__Mobile__/RedirectLab/SM_Door_10_01` |
| 主图常驻物 | PC 方盒 | `__Mobile__/DSCheck/SM_DS_Mobile_Sphere` |
| 共享风车 | Mobile 风车 | 两组均由同一条资源重定向规则选中 Mobile 风车 |
| 共享路障 | 5 个 | 保留同一批公共网格 |
| NeoRing 建筑 | 11 个实例 | NR_13、NR_14、NR_38 共用 7 种 Mobile 网格 |

**样本区别**　双图同机位对比使用原场景。真机联机与 DS 验证使用隔离副本，把 7 个路障中的 2 个替换为不同 Tag 的同名门，增加方盒、球体和风车。副本关闭了门的自动替换，单独验证 Tag。风车保留自动替换，因此仅凭风车路径无法判断筛选是否正确。

**Linux DS 启动通过。** Debian WSL 直接运行归档程序，未传地图名或平台筛选参数。DS [挂载 Pak](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/Smoke2/stdout.log#L26) 后[自动进入 NeoRingMobile](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/Smoke2/stdout.log#L1248)。[首次](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/Smoke1/checked.json)与[复测](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/Smoke2/checked.json)回读的 21 个网格引用均与 Android Cook 对应。复测还核对了[移动门标记](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/Smoke2/stdout.log#L1327)和[复杂碰撞模式](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/Smoke2/stdout.log#L1287)。进程已退出。本次已用 MI 8 验证 BulletTest 联机。正式 S1Game 整图待验。

### 包体和原始证据

**构建**　隔离副本新增 [BulletTestServer Target](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/BulletTestServer.Target.cs)。UE 按 [目标平台和显式参数](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp#L3748) 决定筛选值，再由 [WP 生成流送数据](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L812) 时过滤。`-WPShareNeo` 仅供编辑器和 Cook 读取共享源。两端分别构建，DS 仍使用 Linux 目标。S1Game 有自己的 [Server Target](file:///D:/GR_DevTest/S1Game/Source/S1GameServer.Target.cs#L12) 和 [打包入口](file:///D:/GR_DevTest/S1Game/Scripts/BuildScripts/BuildPackageLocalLinuxServer.bat#L14)。

**包体**　[服务端程序](file:///D:/BulletPair731/MobileServerArchive/LinuxServer/BulletTest/Binaries/Linux/BulletTestServer) 与 [Pak](file:///D:/BulletPair731/MobileServerArchive/LinuxServer/BulletTest/Content/Paks/BulletTest-LinuxServer.pak) 已归档。Pak 共 2,939 个文件，11.26 MiB。NeoRing 目录只出现 Mobile 主图和 Cell `0BKD11GTK8Y9ZDKNZVU8545QT`。解出 2,939 个文件，0 个解包错误。包内 1,312 个 `.uasset / .umap / .uexp / .ubulk` 文件与 LinuxServer Cook 原件哈希一致。未发现 PC 主图、PC 门或 PC 方盒。

**核对方式**　从包内读取 ImportMap、ExportMap、预加载依赖及组件的序列化网格引用。平台门位于流送 Cell，平台形状位于主图。Mobile 门采用复杂碰撞，简单凸包数为零。门、球体、风车和路障的 `BodySetup` 与 Android 对照分别为 39,089、26,682、28,047、22,639 字节，包含建筑、地板和天空在内的[全部 13 份 SHA-256 对照](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileStage/all-bodies.json)均相同。联机查询结果见报告开头。实战武器命中与角色移动仍需在正式项目复核。

**分步构建记录**　首次 [UAT Cook](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/UATCook/uat.log#L675) 已完成，汇总 0 错误、70 条警告。当时编译未结束，Stage 缺少收据。服务端[增量编译成功](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/build2.log#L209)后，重跑 Cook 遇到本机 [NNEDenoiserShaders 模块缺失](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileDS/uat.log#L79)。核对原有 Cook 产物后，使用 `-skipcook` 完成 [Stage、Pak 和归档](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileStage/uat.log#L159)。当前仍需修复编辑器模块才能复测单次全流程。日志另有水面材质缺失、控制台变量重复注册等提示。

[Pak 清单](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileStage/List.log) · [解包结果](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileStage/Extract.log#L3050) · [对象与哈希对照](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileStage/audit.json) · [运行时逐对象比对](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/Smoke2/checked.json)

[源对象](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/markers.json) · [碰撞设置](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/physics.json) · [重定向配置](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/AssetRedirector.ini) · [默认 LinuxServer](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/control/parsed.json) · [Android ASTC](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/android/parsed.json) · [最终 DS Pak 解析](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/dsPack/MobileStage/parsed.json)

### 地图名称与本机联机对照

**若 DS 下发原图名，只有 Mobile 图的客户端无法入场。** 以下为原场景的 UE 编辑器 `-server` 与 `-game` 本机实验。两端采用各自对应的地图名可避免这次缺图错误。

| DS 下发地图 | 客户端持有的关卡与结果 | 本机联机日志 |
|---|---|---|
| NeoRing | 持有两图，成功进入 NeoRing | [进图](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/net2/both.log#L2236) · [加入](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/net2/server.log#L2213) |
| NeoRing | **仅有 NeoRingMobile，进图失败。** 客户端收到原图路径后报 `PackageMissing` | [收到图名](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/net2/mobileOnly.log#L2195) · [失败](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/net2/mobileOnly.log#L2808) |
| NeoRingMobile | 仅有 NeoRingMobile，成功进入。服务端提示找不到一个 HLOD Actor 的 GUID | [进图](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/netMobile/mobileOnly.log#L2276) · [加入](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/netMobile/server.log#L2210) · [警告](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/netMobile/server.log#L1987) |

### Server 排除规则与进图链路

**选图和排除是两条路径。** 现有 [MapsToCookServer](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L221) 指向原图，[旧目录规则](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L270) 无法覆盖同目录的 NeoRingMobile。另做对照时不传 `-map`，在两份临时配置中都选 NeoRing，并故意排除同一个父目录以检查规则是否生效。

| 测试排除项 | 实测 | 临时配置和日志 |
|---|---|---|
| `DirectoriesToNeverCookServer` | 读取 0 条排除项，仍生成主图和 Cell | [配置](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/DirectoriesToNeverCookServer/rules.txt) · [日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/DirectoriesToNeverCookServer/cook.log#L2076) · [结果](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/DirectoriesToNeverCookServer/result.txt) |
| `DirectoriesToNeverCook` | 读取 1 条排除项，未生成地图。两次退出码均为 0 | [配置](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/DirectoriesToNeverCook/rules.txt) · [日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/DirectoriesToNeverCook/cook.log#L2073) · [结果](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/compare/ds/DirectoriesToNeverCook/result.txt) |

[收集地图](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/CookOnTheFlyServer.cpp#L9502) 时能识别 Server。处理排除项时，[调用方](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/CookOnTheFlyServer.cpp#L11787) 已计算 `bOnlyCookServer`，但[调用](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/CookOnTheFlyServer.cpp#L11797) 未向 `GetNeverCookPackageNames` 传这个值，遂采用[默认 false](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Classes/CookOnTheSide/CookOnTheFlyServer.h#L999)，跳过了 [Server 专用目录](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/CookOnTheFlyServer.cpp#L13302)。建议补传后回归。正式任务按地图包名精确选图，并检查最终包清单，不能排除两图共用的父目录。

**进图链路**　[服务端发送地图名](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L6895) → [客户端写入 URL.Map](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/PendingNetGame.cpp#L386) → [核对世界包名](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/PlayerController.cpp#L727) → [复制前检查世界](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/NetDriver.cpp#L2602)和 [Level 可见性](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/NetConnection.cpp#L1783)。正式验收还需 Linux 服配 Win64、Android 实包，实测复制、跨格、重连、切图及门窗碰撞。

## 关卡结构与共享方式

两张 WP 图位于 `/Game/Maps/NeoRing/`。PC 维护路障、建筑、天空与灯光。Mobile 只保存本图的管理对象和代理。每张图的外部包都放在 `/Game/__ExternalActors__/Maps/NeoRing/` 下各自的同名目录。

```text
NeoRing.umap · 27 个本地外部 Actor
├─ WorldDataLayers、MiniMap 留在 PC
└─ 7 个路障 + 18 个常驻对象
   ↓ 只读共享 25 个，保留源包与 GUID
NeoRingMobile.umap · 共 28 个描述
├─ 25 个共享对象
└─ 3 个本地对象 · WorldDataLayers、MiniMap、1 个 HLOD
   ↓ Android Cook
NeoRingMobile 主图 + 1 个流送 Cell
```

**为什么只改目录不够？** 外部包记录对象所属的 Level。只修正包名和 World 时，WP 登记了 25 条共享描述，实际加载的路障却是 0 个。补齐 `PersistentLevel` 映射后才加载到 7 个。插件统一处理关卡归属，保留原外部包和 GUID，无需逐个设置 Actor 重定向。

## HLOD 显隐对照 · NeoRingMobile（run7）

**看前排弧形路障。** 停用流送源后仍能看到它们，再关闭 HLOD 才全部消失。7 个代理实例与源路障一一对应，各轴误差小于 0.1 cm。

![① 仅显示 HLOD](WP-NeoRingMobile-run7/proxy.png)

**① 仅显示 HLOD**　停用流送源，代理仍显示 7 个路障。

![② 再关闭 HLOD](WP-NeoRingMobile-run7/empty.png)

**② 再关闭 HLOD**　路障消失，常驻建筑、平台和天空仍在。

![③ 恢复流送](WP-NeoRingMobile-run7/restored.png)

**③ 恢复流送**　路障重新出现，代理隐藏。

![④ 切图后返回](WP-NeoRingMobile-run7/reload.png)

**④ 切图后返回**　经特效图返回，重新加载 7 个源组件。

## Mobile 单图验证与复现（run7）

| 环节 | 实测结果 | 原始记录 |
|---|---|---|
| 编辑器 | PC 有 27 个描述。Mobile 关闭共享时只有 3 个，开启后为 28 个。检查了实际对象的 World、网格、GUID 与位置 | [PC](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/pc.log) · [关闭共享](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/base.log) · [完整编辑器](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/finalgui.log) |
| 回写保护 | 修改共享对象后保存被拒。7 个 S1 样本、30 个 PC 文件和 87 个独立美术文件哈希未变 | [保存测试](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/finalguard.log) · [校验结果](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/audit.txt) |
| 独立 HLOD | 强制重建 1 个代理，内含 7 个实例。原图没有生成该代理 | [重建](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/finalhlod.log) · [重开检查](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/finalmobile.log) |
| Android Cook | 全量 Cook 1,976 个包，0 错误、852 条警告。25 条共享记录的源包、GUID、对象路径和空间标记与编辑器一致 | [UAT](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/UAT.log) · [Cook 脚本](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/cook.bat) |
| 包体 | NeoRing 这组地图仅有 NeoRingMobile 主图和 1 个 Cell。未打入 PC 主图、旧路径或独立 External Actor 包。包内另有特效测试图 | [IoStore 清单](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/IoStore.csv) · [APK](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/BulletTest-arm64.apk) · [OBB](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/main.1.com.YourCompany.BulletTest.obb) |
| MI 8 | 安装后 APK、OBB 与归档哈希一致。两次进图各加载 7 个源组件。原启动参数未改，测试后应用已关闭 | [装包](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/deploy.log) · [设备日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/device.log) · [退出](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/stopped.txt) |

**验收边界**　已验证静态网格样本共享、独立 HLOD 和单机流送。HLOD Builder 仍按 Windows 筛选，MapCheck 提示代理需重存，设备日志中有 12 条 `M_Scene_Stylized` 着色器回退警告。本轮单图测试未覆盖整图、差异 Tag 与 LOD、MMH、LuxGI、自然跨格及正式 DS 联机。

### 实包逐项记录

| 设备日志时间 | 屏幕与对象状态 | 检查结果 |
|---|---|---|
| 04:31:39 至 04:31:56 | 首次进入 NeoRingMobile，流送源开启 | Cell 中 7 个源组件，代理隐藏 |
| 04:32:05 | 停用流送源 | 代理可见，保留 7 个实例 |
| 04:32:10 | 再关闭 HLOD | 代理不可见，画面中只剩布景 |
| 04:32:18 | 恢复 HLOD 和流送源 | 代理隐藏，源路障恢复 |
| 04:32:22 至 04:32:37 | 先到 NeoVfxSquad16，再返回 NeoRingMobile | 同一 Cell 再次加载 7 个源组件 |

日志时间取自 2026-12-31 的 UE 日志。首进与返回的全屏截图 SHA-256 前 12 位均为 `efc791ddbe82`，改名前后的原生截图均为 `0d7024fbd8ee`。

```text
IoStore · NeoRing 关卡清单
Maps/NeoRing/NeoRingMobile.umap
Maps/NeoRing/NeoRingMobile/_Generated_/0BKD11GTK8Y9ZDKNZVU8545QT.umap

APK · SHA-256
2bdc750bb00a15c86e31a0448187637ecc64671650839e3c518a3faa62e75e7b
OBB · SHA-256
ef00cf762c10e069db22c25c14b9b2fb8ef6b1bea5050518935b2237ee060998
```

### 追踪一个路障

从 [7 个路障的清单](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/sample.json) 取第一个 `SM_RoadBlock_01`。名称末尾为 `1563321677`，GUID 为 `CC9782B34001EE0F09A27088565961A2`。

1. [PC](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/pc.log#L2168) 和 [Mobile 编辑器](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/finalgui.log#L3013) 读取同一份 `2/ID/T1W0LT1M1PU5A9W6XM64ZB.uasset`。Mobile 下实例属于 `NeoRingMobile.NeoRingMobile:PersistentLevel`。
2. [Cook 注册记录](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/UAT.log#L1365) 中仍是原 GUID。最终流送 Cell 为 `0BKD11GTK8Y9ZDKNZVU8545QT`。
3. [真机组件记录](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/run7/device.log#L4408) 显示同名对象由该 Cell 加载，网格为 `SM_RoadBlock_01`。设备端按对象名、Cell 和网格比对。

### 复现步骤

1. 在 BulletTest 正常打开 `/Game/Maps/NeoRing/NeoRing`。用[独立编辑器入口](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/OpenNeoRingMobile.bat) 打开 Mobile。原型的 `-WPShareNeo` 只用于编辑器、Builder 与 Cook，重定向在整个进程生效。关闭映射后可检查 Mobile 本地对象。
2. 需要重新打包时，关闭测试工程编辑器，使用[复现脚本与 HLOD 命令](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/README.md)。Android 选择 `/Game/Maps/NeoRing/NeoRingMobile`。旧关卡目录已移出 Content，独立美术资源 `__Mobile__/Arts` 保留。
3. 在已装包的 MI 8 进入 BulletTest，依次执行下面各行。每步等画面稳定，最后经特效图返回。真机无需插件参数。测试结束关闭应用。

```text
open /Game/Maps/NeoRing/NeoRingMobile
set PlayerController bEnableStreamingSource false
wp.Runtime.HLOD 0
wp.Runtime.HLOD 1
set PlayerController bEnableStreamingSource true
open /Game/NeoVfxSquad16
open /Game/Maps/NeoRing/NeoRingMobile
```

[真机测试脚本](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/check_device.ps1)　·　[逐项核验脚本](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/audit.py)　·　[缺少 Level 映射的失败日志](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/rename/logs/diag.log)

### 插件实现与回归检查

**引擎插件 [WorldPartitionActorSharing](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionActorSharing/README.md)**　CL 1391720。默认关闭，在项目的 Editor 目标启用。用 `-WPActorSharing` 读取 `DefaultEngine.ini` 的默认配置，或用 `-WPActorSharing=Lite` 选择一对地图。BulletTest 通过 [ActivationSwitch](file:///C:/Users/djangozhang/Documents/Unreal%20Projects/BulletTest/Config/DefaultEngine.ini#L314) 兼容原入口 `-WPShareNeo`。每个进程启用一组映射。

插件从源包名推导 External Actor 目录，按完整类路径筛选。[映射关卡归属](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionActorSharing/Source/WorldPartitionActorSharing/Private/WorldPartitionActorSharing.cpp#L54)后，只修改[目标容器看到的 Outer](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionActorSharing/Source/WorldPartitionActorSharing/Private/WorldPartitionActorSharing.cpp#L168)。确认没有重名和 GUID 冲突再[整组注册](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionActorSharing/Source/WorldPartitionActorSharing/Private/WorldPartitionActorSharing.cpp#L197)。关闭模块时[移除重定向](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionActorSharing/Source/WorldPartitionActorSharing/Private/WorldPartitionActorSharing.cpp#L80)。

- **编辑器**　[开启共享](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/mobile.log#L2032)时注册 25 个 Actor，加载 7 个路障和 1 个 HLOD 代理。[关闭共享](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/control.log#L2054)时共享路障为 0。[源包写回](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/guard.log#L2120)被拒绝，源文件哈希不变。
- **通用性**　另一组测试从 Harbor 读取 Actor。[异名目标](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/portable.log#L2064)只共享静态网格，[同名异目录目标](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/samename.log#L2072)只共享 PlayerStart。[源图和目标图相同](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/bad.log#L1786)时拒绝启用。
- **差异化 Cook**　[Android ASTC](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/paired_android.log#L2145) 与 [LinuxServer](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/paired_mobile.log#L2089) 均注册 28 个 Actor。[解析产物](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/verified.json)确认 21 个静态网格 Actor 的资产、平台标签和所在关卡一致，13 份 BodySetup 完整数据相同。采用与原联机包相同的 Cook 参数。额外使用 `-unversioned` 时两端属性编码不同，[12 份有 PhysX 数据的网格](file:///D:/GR_DevTest/.planning/2026-12-30-bullettest-wp-share/engine-plugin/unversioned.json)从 NXS 标记开始的内容仍一致，天空球不含该数据。
- **验证范围**　迁移后已验证编辑器、双端 Cook、Android 与 LinuxServer 打包、MI 8 联机进图及碰撞。报告开头为新包实测，原双图和 HLOD 对照沿用早期样本。

## 01  LOD 和平台 Tag 解决了什么

**Tag 选摆件，LOD 选几何。** [现有流程](https://sarosgame.feishu.cn/wiki/Kj5Kwr9oli3bgHkG4YIcmxELnKd)可以保留，关键是让烘焙和近景使用同一套选择规则。

| 场景 | 原图如何维护 | Mobile 烘焙时要确认什么 |
|---|---|---|
| 同一摆件换 LOD | 共用一个网格。截图示例为默认 0–2，Mobile 3–5 | 检查生成器实际读取的 LOD。两端 Actor 清单相同，轮廓仍可能不同 |
| 四面外墙合成一件 | 原图保留四件 `MultiPlatformWindows` 和一件 `MultiPlatformMobile`，共享碰撞 | 只取合并墙。假设合并墙封了窗洞，沿用原图产物可能让远景仍有窗、墙后仍透光 |

因此，Mobile 图无需再摆一遍场景，只保存本端世界设置和生成物。美术仍在原图同步多对一资产，改动后让受影响的本端产物失效。

## 02  WP External Actor 和主关卡如何互相引用

**主图可以不逐个引用摆件，摆件却记录了自己属于哪个 Level。** [NeoRing 主图](file:///D:/GR_DevTest/S1Game/Content/Maps/NeoRing/NeoRing.umap)的导入表只直接引用一个外部 Actor 包 `WorldDataLayers`。反过来，[外部目录](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/)里 23,324 个包的主对象都能沿 `Outer` 回到原关卡。

`Actor A (+2) → PersistentLevel (−5) → NeoRing (−14) → 原图 Package (−7)`

以原图的[静态网格摆件 A](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/F/00/KKSWUU2089VKX0TIN810WM.uasset)为例。`ExternalPackage` 决定从哪个包读，`Outer` 决定对象归属。目录联接（Junction）不会改写 A 的导入表。只改描述信息（ActorDesc）则可能让回调去 Mobile 找 A，而 A 仍在原世界。

**保留源包，同时匹配包名和 World 名。** 将 `/Game/Maps/NeoRing/NeoRing` 映射到 `/Game/Maps/NeoRing/NeoRingMobile`，对象路径改为 `.NeoRingMobile:PersistentLevel.A`。实测只改包名和 World 时，Level 导入仍指向旧 World，25 条描述已登记，7 个路障却全部缺失。补齐 PersistentLevel 映射后才加载成功。

**重算文件名会变，为什么还能共享？** 新建外部包才按完整对象路径命名。此前同名换目录实验中，23,324 个后缀全部改变。加载已有包时可以沿用 A 的原包名，无需另存一份。

## 03  编辑器怎样让 Mobile 只读复用原图

**在同一个 WP 主容器中加载筛选后的包。以下统计来自 S1Game 整图的静态扫描。** 从统计中排除原图 920 个 HLOD、702 个 MMH 和 6,561 个 LuxGI 包，共 8,183 个。余下 15,141 个候选包的导入表和软路径表里，均未发现直接指向这三类旧产物或旧 GI 全局图的记录。这支持分开重建，间接依赖仍要测。

1. **收集。** 主容器当前只扫一个目录，流送生成又要求 `BaseContainerCount == 1`。原型在 Mobile 主容器初始化时，按类筛出源图摆件和辅助对象，检查 GUID 冲突后注册描述。主动排除的包不进 `InvalidActors`。保留烘焙体积，每个世界只绑定一份 `WorldDataLayers`。
2. **加载。** 独立进程以 `-WPShareNeo` 启用 `FCoreRedirects`，统一映射关卡包、World 和 PersistentLevel，无需为每个摆件配置规则。插件在目标容器解析描述时修正 `ActorPath`，保留源 `ActorPackage` 和 `ActorGuid`。同进程双开仍要另验实例级映射、PIE 和重复摆放的 Level Instance（LI）。
3. **保护源包。** 启动时绑定的保存回调被编辑器覆盖，试存导致 1 个测试包被改写。恢复备份后，改在 Mobile 容器初始化时接入回调。旧版已验证普通保存和脏包保存均被拒绝，本次异名图复测了脏包保存。迁出、重新外置和删除仍需额外保护。

> **整图验收。** 冷开 Mobile。若 A 通过平台筛选，检查 `A->GetLevel() == MobileWorld->PersistentLevel`，确认未加载原世界。再查 319 个有跨包导入的候选包和 2,638 个含原世界软路径的候选包。只看到 A 还不足以证明引用正确。

## 04  HLOD、MMH、LuxGI 分端重建

**生成前先确定平台，尤其要改 HLOD Builder。** 当前分支会把 `GCookSupportPlatform` 设回 Windows。即使 Mobile 预览只剩合并墙，远景仍可能取错输入。Cook 无法拆掉已经烘进代理网格的几何。

| 生成器 | 构建前 | 结果写到哪里，如何验收 |
|---|---|---|
| HLOD 远景 | Setup、Build 和子任务显式传同一目标平台，核对成员与 LOD | 只复用、清理本端代理。LI 外置网格和 GridInfo 也分开。近远景窗洞一致 |
| 方向光 MMH | 先保存匹配的 WorldSettings 和 Cell，再单独执行 `-MMHBakeTarget=Mobile`。当前读取 Android 几何，只烘 Mip0 | 只更新本端阴影 Cell。保留重定向期间禁止回存的检查，核对窗后阴影 |
| LuxGI | 保留输入体积和遮挡物。按 Mobile 主容器生成 GI Cell | 原图直接导入 `T_NeoRing_LuxGIGlobalMap`。Mobile 要另存全局图并更新世界引用，检查墙后间接光 |

## 05  Cook 如何把共享 Actor 放进运行时关卡

**Cook 进程也要启用映射。** 通过 `-AdditionalCookerOptions` 传入 `-WPShareNeo`，让同一个编辑器插件重新注册描述和世界重定向。样本的常驻相机与流送路障均已加载，未改引擎的 `FLinkerInstancingContext`。

1. 正式接入时，由 Cook 作业明确目标平台。对已加载 Actor 和未加载 ActorDesc 应用相同的 Tag、区域筛选，按 Mobile 网格划分 Cell。
2. 按源包名读取 A，按目标对象路径定位实例。若 A 常驻，移入主图 `PersistentLevel`。若参与空间流送，移入 `_Generated_` 下的 Cell Level 并修复引用。客户端加载 Cook 后的地图和 Cell，无需目录联接。
3. 把 A 的真实源包纳入 Cell 增量依赖。改变源摆件、平台配置或产物版本后，对比增量和干净 Cook，防止复用旧格。

## 06  打包与 DS 联机为什么还要核对地图名

**两套 Android 包分别选一张图。发布前要确定 DS 下发的地图路径。** 手机加载各自 Cook 后的主图和 Cell，无需映射参数。Android 服与客户端都选 NeoRingMobile，PC 服与客户端都选 NeoRing。

| 检查项 | 当前约束与通过条件 |
|---|---|
| 选图 | 客户端和专用服务器（DS）配置都指向原图。现有 `__Mobile__` 目录排除规则无法匹配新图名，须显式选图。核对 `DA_NeoRing`、选图入口和实际 Cook 清单 |
| 分包 | S1Game 默认启用 Pak、Chunk，关闭 IoStore。BulletTest 这次使用 IoStore。按实际构建核对 Asset Registry、Chunk 和包内主图、Cell、代理资源、GI、MMH 与碰撞，排除另一端独占产物 |
| 联机 | DS 比较重映射后的世界包名，检查 Level 可见性。若异名客户端需要连接同一张 DS 图，还需解决世界与流送 Level 的对应关系。跨格、重连、切图都要验证复制和贴墙碰撞 |

## 07  目录联接、UE 双图和构建隔离怎么选

**排除三类旧产物，改变了可行性判断。** 共享整棵可写目录时，HLOD 和 LuxGI 清理旧结果可能删到原图。明确只读共享源件后，主要成本转为处理世界归属和引用。

| 方案 | 适用判断 |
|---|---|
| 整目录 Junction | 只解决文件可见性。保留原世界导入，无法按生成器隔离写入，排除 |
| **同目录双图，UE 内映射** | **小样通过。** 分进程时只需编辑器插件配合 Cook。整图还要处理跨包引用和生成物隔离 |
| 单图保留两套产物 | 必须在同一世界共存时考虑。每个生成器都要区分命名、复用、清理和世界级引用 |
| 按平台装配工作区 | 发布映射受阻时备选。扫描前装配规范包名、引用和目标产物，允许临时构建副本，源控仍只维护一份摆件 |

## 08  NeoRing 扩大验证与回退

**下一步用一栋楼验证平台差异，保持现有流送参数。** 任一步出现源包双写、跨端误删、错误几何或联网碰撞差异，停用映射，切回原图和上次有效的产物清单。

1. **冷加载。** 原图移动、增删摆件后重开 Mobile。双向加载[样条](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/F/16/IUGQ8WRNS5N98NQ50SJ4JK.uasset)和[拉索工具](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/2/9T/9HRVUJ48C99D26AUOWVF6H.uasset)，验证循环引用回到同一实例。卸载再加载[散布簇](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/F/0B/35TRAIDKCRN9Q1O6NB321Z.uasset)指向的[植被](file:///D:/GR_DevTest/S1Game/Content/__ExternalActors__/Maps/NeoRing/NeoRing/3/8J/MXCRAYBOG4WADW202R68UT.uasset)。同一 LI 放两次，按 `ContainerID + ActorGuid` 区分。
2. **交替烘焙。** 按 PC、Mobile、PC 顺序重建带窗外墙，检查两端选件、LOD、远景、阴影和 GI。每次对照文件校验值和 P4 清单，另一端零改动。
3. **实包。** Win64、Android、DS 各做干净 Cook，再将样板中的共享摆件移动一米做增量对照。用正式入口进图，验证常驻、跨格、重连及碰撞。

## 核验范围与样本

- **目录。** 两图位于 `/Game/Maps/NeoRing/`，分别为 `NeoRing.umap` 和 `NeoRingMobile.umap`。在 `/Game/__ExternalActors__/` 下，源包继续放在 `Maps/NeoRing/NeoRing/`，Mobile 自有外部包写到 `Maps/NeoRing/NeoRingMobile/`。主图软引用的 `LightmassMMHImportanceVolume` 属于输入，应保留。
- **摆件。** A 的源包为 `F/00/KKSWUU2089VKX0TIN810WM.uasset`。导出 +2 的 `OuterIndex` 依次指向 Level −5、World −14、Package −7。原图 Reduced 命名复算 23,324 / 23,324 命中。本次保留原外部包路径。
- **统计。** 按主对象类型排除三类旧产物，合计约 37 GiB，仅计源 `.uasset`。候选仍含 9,513 个 StaticMeshActor、64 个 LI、369 个 PVS 对象和 7 个 GridInfo，需再按平台和归属筛选。未展开 LI 子图，未追踪间接依赖、自定义序列化和运行时拼接路径。
- **引用。** 检查 ImportMap 和 SoftObjectPathList。跨包导入与原世界软路径两组重叠 1 包。988 条未匹配到主图 Actor 名的记录中，158 条无子路径，830 条涉及 30 种未按名称匹配的子路径。先在原图建立基线，不能直接判为坏引用。
- **版本。** [项目流程快照](file:///D:/GR_DevTest/.planning/mobile-build-doc.md)为 2026-12-18 rev.17，未核对在线修订。[引擎版本](file:///D:/GR_DevTest/UE5EA/Engine/Build/Build.version)标记 CL 1374017。主图本机 #12，核对时仓库 #13 涉及碰撞改动。未把本地待提交的 RuntimeGrid 筛选视作构建机已有能力。
- **历史产物。** 12 月 21 日 [Android Cook 目录](file:///D:/GR_DevTest/S1Game/Saved/Cooked/Android_ASTC/S1Game/Content/Maps/NeoRing/NeoRing/_Generated_/)可见 152 对 `.umap/.uexp`，只印证输出形态。11 月旧包批次不同，未取得可核对的包内清单。

### 源码定位

- **01 平台 LOD 与预览**　[`StaticMesh.cpp:541`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp#L541)　[`StaticMesh.cpp:542`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/StaticMesh.cpp#L542)　[`EditorEngine.cpp:6310`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/EditorEngine.cpp#L6310)　[`Actor.cpp:704`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Actor.cpp#L704)

- **02 地图保留的引用**　[`Level.cpp:687`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Level.cpp#L687)　[`Level.cpp:690`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Level.cpp#L690)
- **02 保存和还原 Outer**　[`SavePackage2.cpp:1478`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/SavePackage2.cpp#L1478)　[`LinkerLoad.cpp:5334`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerLoad.cpp#L5334)　[`LinkerLoad.cpp:5636`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerLoad.cpp#L5636)　[`LinkerLoad.cpp:5641`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerLoad.cpp#L5641)
- **02 新包命名与旧包加载**　[`Level.cpp:4393`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Level.cpp#L4393)　[`Level.cpp:4401`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/Level.cpp#L4401)　[`WorldPartitionActorDescInstance.cpp:121`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp#L121)　[`WorldPartitionActorDescInstance.cpp:126`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp#L126)

- **03 收集与去重**　[`ActorDescContainer.cpp:76`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp#L76)　[`ActorDescContainer.cpp:93`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp#L93)　[`ActorDescContainer.cpp:174`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp#L174)　[`ActorDescContainer.cpp:196`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/ActorDescContainer.cpp#L196)　[`WorldPartitionStreamingGeneration.cpp:2548`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L2548)
- **03 世界与容器**　[`DataLayerManager.cpp:190`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/DataLayer/DataLayerManager.cpp#L190)　[`ActorDescContainerSubsystem.h:111`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Public/WorldPartition/ActorDescContainerSubsystem.h#L111)　[`World.cpp:4144`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/World.cpp#L4144)
- **03 实例与引用**　[`WorldPartitionActorDesc.cpp:162`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp#L162)　[`WorldPartitionActorDesc.cpp:163`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionActorDesc.cpp#L163)　[`ActorDescContainerInstance.cpp:112`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/ActorDescContainerInstance.cpp#L112)　[`ActorDescContainerInstance.cpp:146`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/ActorDescContainerInstance.cpp#L146)　[`LinkerLoad.cpp:7195`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/CoreUObject/Private/UObject/LinkerLoad.cpp#L7195)　[`WorldPartitionActorDescInstance.cpp:171`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp#L171)　[`WorldPartitionActorDescInstance.cpp:180`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionActorDescInstance.cpp#L180)

- **04 HLOD 平台、复用和清理**　[`WorldPartitionHLODsBuilder.cpp:256`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionHLODsBuilder.cpp#L256)　[`WorldPartitionHLODUtilities.cpp:276`](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionHLODUtilities/Source/Private/WorldPartition/HLOD/Utilities/WorldPartitionHLODUtilities.cpp#L276)　[`WorldPartitionHLODUtilities.cpp:449`](file:///D:/GR_DevTest/UE5EA/Engine/Plugins/Editor/WorldPartitionHLODUtilities/Source/Private/WorldPartition/HLOD/Utilities/WorldPartitionHLODUtilities.cpp#L449)　[`RuntimeSpatialHashHLOD.cpp:696`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/RuntimeSpatialHash/RuntimeSpatialHashHLOD.cpp#L696)
- **04 方向光 MMH**　[`MMHEditorBuildUtils.cpp:79`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/MMHEditorBuildUtils.cpp#L79)　[`MMHEditorBuildUtils.cpp:117`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/MMHEditorBuildUtils.cpp#L117)　[`MMHEditorBuildUtils.cpp:126`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/MMHEditorBuildUtils.cpp#L126)　[`MMHEditorBuildUtils.cpp:162`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/MMHEditorBuildUtils.cpp#L162)　[`WorldPartitionBakeBuilder.cpp:1155`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionBakeBuilder.cpp#L1155)　[`StaticLightingEditorUtilities.cpp:251`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/StaticLightingSystem/StaticLightingEditorUtilities.cpp#L251)
- **04 LuxGI 的 Cell 和全局图**　[`RuntimeSpatialHashLuxGI.cpp:234`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/RuntimeSpatialHash/RuntimeSpatialHashLuxGI.cpp#L234)　[`RuntimeSpatialHashLuxGI.cpp:286`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/RuntimeSpatialHash/RuntimeSpatialHashLuxGI.cpp#L286)　[`RuntimeSpatialHashLuxGI.cpp:291`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/RuntimeSpatialHash/RuntimeSpatialHashLuxGI.cpp#L291)　[`LuxGlobalMapBaker.cpp:251`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/LuxMobileGI/LuxGlobalMapBaker.cpp#L251)　[`Lightmass.cpp:7681`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Editor/UnrealEd/Private/Lightmass/Lightmass.cpp#L7681)

- **05 平台过滤与分格**　[`LaunchEngineLoop.cpp:3748`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp#L3748)　[`LaunchEngineLoop.cpp:3770`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Launch/Private/LaunchEngineLoop.cpp#L3770)　[`WorldPartitionStreamingGeneration.cpp:840`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L840)　[`WorldPartitionStreamingGeneration.cpp:857`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionStreamingGeneration.cpp#L857)　[`WorldPartitionCook.cpp:49`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/Cook/WorldPartitionCook.cpp#L49)　[`WorldPartitionCook.cpp:63`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/Cook/WorldPartitionCook.cpp#L63)
- **05 加载与常驻**　[`WorldPartitionRuntimeLevelStreamingCell.cpp:352`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeLevelStreamingCell.cpp#L352)　[`WorldPartitionRuntimeLevelStreamingCell.cpp:353`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeLevelStreamingCell.cpp#L353)　[`WorldPartitionRuntimeLevelStreamingCell.cpp:427`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeLevelStreamingCell.cpp#L427)　[`WorldPartitionRuntimeLevelStreamingCell.cpp:431`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeLevelStreamingCell.cpp#L431)
- **05 流送与增量**　[`WorldPartitionRuntimeLevelStreamingCell.cpp:535`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeLevelStreamingCell.cpp#L535)　[`WorldPartitionRuntimeLevelStreamingCell.cpp:542`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeLevelStreamingCell.cpp#L542)　[`WorldPartitionRuntimeLevelStreamingCell.cpp:553`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionRuntimeLevelStreamingCell.cpp#L553)　[`WorldPartitionLevelHelper.cpp:1022`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionLevelHelper.cpp#L1022)　[`WorldPartitionCookPackageSplitter.cpp:197`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/WorldPartition/WorldPartitionCookPackageSplitter.cpp#L197)

- **06 选图和目录排除**　[`DefaultGame.ini:205`](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L205)　[`DefaultGame.ini:221`](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L221)　[`DefaultGame.ini:82`](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L82)　[`DefaultGame.ini:270`](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L270)
- **06 打包与联机**　[`DefaultGame.ini:93`](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L93)　[`DefaultGame.ini:94`](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L94)　[`DefaultGame.ini:97`](file:///D:/GR_DevTest/S1Game/Config/DefaultGame.ini#L97)　[`PlayerController.cpp:685`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/PlayerController.cpp#L685)　[`PlayerController.cpp:727`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/PlayerController.cpp#L727)　[`NetDriver.cpp:2602`](file:///D:/GR_DevTest/UE5EA/Engine/Source/Runtime/Engine/Private/NetDriver.cpp#L2602)
