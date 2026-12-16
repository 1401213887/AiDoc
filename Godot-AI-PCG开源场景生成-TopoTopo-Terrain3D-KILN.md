# Godot 场景生成实测与开源选型
优先试 **TopoTopo + Terrain3D**。前者把 AI 写出的节点图变成道路、地形和实例，后者让美术保留地形编辑权。要最快看到带地面碰撞的风格化关卡，先看 **KILN**。在本机 Godot 4.8 beta 上，两条路线都得到可渲染的 3D 场景。样例达到可审查布局和玩法尺度的原型水平，写实近景还需要资产、材质与灯光制作。

2026-12-16 · Windows · Godot 4.8.beta.custom_build.cafc17a19 · Vulkan Forward+ · RTX 4070 SUPER。核对开源仓库和许可证，实测 TopoTopo 0.5.3、Terrain3D 1.1.0、kiln-gen 0.35.0。测试版本见 §9。样例包内有源图、可直接运行的双场景预览、日志和验证脚本。

## 01　AI 生成场景规划，PCG 负责几何与约束

**最值得自动化的是反复改动的布局。** 先用一条可检查的要求做验收。穿过山谷的路宽 5 米，石拱门开口比道路宽 1 米，周围有松林，路上不能长树。把这段需求变成路的控制点、门的位置、禁植带、树间距和种子。调整路宽时，让开口、地表压平和植被排除引用同一参数。

1. **AI 作者**读取需求和可用资产清单，输出节点图或受限的场景参数。这里由本次对话的 AI 编写图，通过 TopoTopo 的 MCP 服务调用 `build`，没有训练模型。
2. **程序化生成器**先定路径及地标，再计算高度场和禁植区，最后按坡度、间距和种子选点。每次重建都记录输入版本和种子。
3. **Godot**接收静态 GLB，或把 R16 和实例变换分开导入 Terrain3D。树木可合批，路标、门和可交互物件应独立实例化。验收阶段把违规位置和截图回传给 AI，只改有问题的区域。

**取舍的前提。** 本报告优先考虑可离线编辑的 3D 室外关卡，假设团队愿意维护小型资产库。路径宽度、角色尺寸、资产包围盒和显存预算最终都要落到可测数据。漂亮的单视角画面无法证明多角度细节、可通行性或 GPU 性能。室内与运行时无限地图见 §5。

## 02　TopoTopo 实测，MCP 节点图到 Godot

**松林山口用一张 16 节点图生成，模型不需要逐棵摆树。** [TopoTopo](https://github.com/topotopo-dev/topotopo/tree/v0.5.3) 采用 Apache-2.0 许可。图以 JSON 保存，支持 MCP、CLI、参数化资产和多种输出。本次固定 [npm 对应版本](https://github.com/topotopo-dev/topotopo/blob/v0.5.3/README.md#godot-47)，Node.js 24.13.0。另见 [GitHub 发布记录](https://github.com/topotopo-dev/topotopo/releases/tag/v0.6.5)，两个渠道的版本可能不同。

实机截图见样例包 Views/1.png 与 Views/3.png，分别为石门近景和松林总览。

**跟着一条路走完整张图。** 创建 127 × 127 米的高度场，1 米采样间距产生 128 × 128 个采样点。噪声塑山，沿折线压平 5 米宽的路，拱门跨过道路。坡度筛选和离路距离共同控制松树密度。拱门前留空，地形边缘渐退，避免落点踩到无数据邻区。最后给 360 个点做朝向和缩放变化，复用一个松树原型。见 `Graphs/pines/graphs/main.json:4-6`、`Graphs/pines/graphs/main.json:103-133`、`Graphs/pines/graphs/main.json:146-153`、`Graphs/pines/graphs/main.json:175-194`、`Graphs/pines/graphs/main.json:226-236`。

| 本机验证 | 结果 | 能说明什么 |
|---|---|---|
| 种子 31 至 40，每次强制重建且关闭计算缓存 | 246–288 ms，中位 253 ms | 取 CLI 报告顶层 ms，含生成和输出。不含进程启动、模型思考、Godot 导入及人工。 |
| 每张图 360 个落点，共 3,600 个 | 0 个树干中心进路面，0 个无效高度 | 逐点计算距道路折线的最短水平距离，最小 5.614 m，树间最小 3.400 m。树冠、岩石与角色仍需体积检查。 |
| 种子 37 两次独立强制生成 | GLB 的 SHA-256 相同 | 相同工具版本、资产库和输入下可复现。更换工具或硬件后需重新比较。 |
| 打包实例导入 | 945,756 字节，1 个 MultiMesh 加 3 个普通网格节点 | 调用插件读实例并后处理，在内存中打包再实例化，仍有 360 个实例。 |
| 展开实例导入 | 3,058,772 字节，5 个普通网格节点 | 原生 GLB 可读，体积约为打包版的 3.23 倍。无插件预览采用此版。文件大小不能换算成帧耗时。 |

证据见 `Checks/Evidence/summary.txt:2-11`、`Checks/Evidence/mcp2.log:5`、`Graphs/glb_check.gd:20-29`。逐种子输入和输出在 `Checks/Evidence/seeds.json`。

**导入陷阱。** 本机原生加载 packed GLB 返回错误 43，缺少 `EXT_mesh_gpu_instancing`。TopoTopo 的 [glTF 扩展](https://github.com/topotopo-dev/topotopo/blob/v0.5.3/integrations/godot/addons/topotopo/gltf_instancing.gd) 先读取实例属性，[后处理器](https://github.com/topotopo-dev/topotopo/blob/v0.5.3/integrations/godot/addons/topotopo/instances_post_import.gd) 再构造 MultiMesh。编辑器集成请按 [官方安装说明](https://github.com/topotopo-dev/topotopo/blob/v0.5.3/integrations/godot/addons/topotopo/README.md) 启用插件。只交付展开版 GLB 最省接入工作，但会丢掉这组可单独调度的实例。

## 03　Terrain3D 接入，避免树根悬空

**需要二次雕刻、替换植被和局部重建时，把地形数据与静态网格分开。** [Terrain3D 1.1.0](https://github.com/TokisanGames/Terrain3D/releases/tag/v1.1.0-stable) 使用 MIT 许可，发布说明覆盖 Godot 4.5–4.8+。本机已有对应 GDExtension，测试通过 GDScript 调用，未改 C++ 引擎。这里用的是自写的验证脚本，TopoTopo 常规 Godot 导出不会自动生成 Terrain3D 区域。

- **导地形。** 从图中 `plant` 节点输出 R16 和 JSON。按小端无符号 16 位读值，以 `height_min + value / 65535 × (height_max − height_min)` 恢复米制高度。写入 FORMAT_RF，调用 `import_images([img, null, null], Vector3.ZERO, 0.0, 1.0)`。本例原点为零，格距为 1 米。单个区域的 16,384 个格点与解码后的输入完全一致。见 `Checks/Terrain/check.gd:13`、`Checks/Terrain/check.gd:25-35` 和 [导入实现](https://github.com/TokisanGames/Terrain3D/blob/v1.1.0-stable/src/terrain_3d_data.cpp#L977-L1010)。
- **落树。** 读取实例的 XZ，使用 `get_surface_height()` 查询连续表面，跳过非有限值，按原型调用 `instancer.add_transforms()`。种子 37 在 Vulkan 渲染帧后读到 360 条区域记录和 360 个资产实例。见 `Checks/Terrain/check.gd:74-77`、`Checks/Terrain/check.gd:104-113` 和 [实例区域分组](https://github.com/TokisanGames/Terrain3D/blob/v1.1.0-stable/src/terrain_3d_instancer.cpp#L920-L971)。
- **检查边界。** 早期图有一个落点的邻域缺少有效高度。最终图在地块边缘做密度渐退，并给路肩单独留白。流式地图应从邻块补齐采样边界，不能简单在所有分块间留一条空带。
- **后续适配。** 这次只传了高度和树。道路及地表配色仍在预览网格上。正式接入要把道路、坡地、草地遮罩映射到 Terrain3D 的材质层，保留桥、拱门与交互节点，更新碰撞和导航，隐藏重复地表。项目已有自研地形时，只需替换高度和实例的写入端。

**容易被忽略的 71 厘米误差。** [get_height 实现](https://github.com/TokisanGames/Terrain3D/blob/v1.1.0-stable/src/terrain_3d_data.h#L284-L309) 先向下取整再读格点。[get_surface_height 实现](https://github.com/TokisanGames/Terrain3D/blob/v1.1.0-stable/src/terrain_3d_data.cpp#L722-L756) 对非贴近顶点的位置做双线性采样，并处理洞等标记。以原始树根 Y 为参照，10 个种子的最大绝对差分别是 **0.709526 米和 0.2165 毫米**。这个差值衡量两套高度数据的一致性，碰撞三角形、位移材质和树根枢轴仍需现场检查。记录见 `Checks/Evidence/summary.txt:5`。

## 04　KILN 实测，YAML 到带碰撞的 Godot 场景

**若目标是尽快拿到风格统一、有地面碰撞的原型，KILN 的接入工作最少。** [KILN](https://github.com/lukasgolino/kiln) 的文本格式允许 AI 编辑地形、散布、模型与风格，提供 MCP 接口。本次通过 Python CLI 编译[官方 terrain 示例](https://github.com/lukasgolino/kiln/tree/main/examples/terrain)，没有测试 KILN 的自然语言自动编排。安装包 [kiln-gen](https://pypi.org/project/kiln-gen/0.35.0/) 标注 Apache-2.0。

实机截图见样例包 Views/2.png 与 Views/4.png，分别为道路近景和山谷总览。

示例在 256 × 256 米山谷内叠加山脊、台地、洼地和道路，再按坡度、道路距离、分层权重与噪声筛选树、石、灌木、花草。0.5 米格距产生 513 × 513 个采样点。每个地块边长 32 米，每级 8 × 8 块，共三级。见 `Graphs/KILN/models/valley.kiln.yaml:4-8`、`Graphs/KILN/models/meadow.kiln.yaml:4-16`。

| 验收项 | 观察结果 |
|---|---|
| 构建 | 先执行 lint，再运行一次 build，进程用时 6.31 秒。共 7 个模型定义，写入 26 个文件。包含已有缓存，不代表冷启动。 |
| 场景结构 | 实例化 valley.tscn 和 meadow.tscn。读出 192 个地形网格，三级距离起点 0 / 64 / 160 米。291 个基础 MultiMesh 分组共 21,651 个实例，不重计附加 LOD。 |
| 地面碰撞 | 从 5 × 5 个采样位置向下射线，25 条均命中地形 StaticBody3D。未测试角色爬坡、完整导航或植被碰撞。 |
| 美术风险 | 构建报告 5 条警告，涉及石头底部、草叶面数、树的网格分辨率及 LOD 丢失局部树冠。俯视切换时见到地形缺块，预览脚本将地形可见距离余量设为零，并调整总览机位。移动时的切换仍需回归。 |

关键记录见 `Checks/Evidence/summary.txt:12-16`、`Checks/Evidence/kiln_full.log:8-12`、`Preview/verify_kiln.gd:41-54`、`Preview/compare.gd:48-52`。两套截图共用一套光照、轻雾与相机脚本，便于比较布局。示例没有使用付费模型、第三方写实资产或后期修图。

## 05　开源选型，按场景类型和集成成本决定

**先看目标交付物。** 需要可编辑山地就保存高度和语义遮罩。需要拼房间就保存门和连接关系。需要快速验证风格就保存能重新生成的文本与资产包。以下代码许可按核对版本标注，模型权重、外部服务和素材另计。

| 方案与许可 | AI 和 PCG 如何分工 | 适用条件与主要代价 | 证据 |
|---|---|---|---|
| [TopoTopo](https://github.com/topotopo-dev/topotopo) · Apache-2.0 + [Terrain3D](https://github.com/TokisanGames/Terrain3D) · MIT | AI 写图，程序生成地形、道路和变换，Godot 接收数据 | 首选室外关卡。需要自己接材质控制图、手工覆盖与导航 | 本机实测，见 §2–3 |
| [KILN](https://github.com/lukasgolino/kiln) · Apache-2.0 | AI 改 YAML，Python 生成分块、LOD、材质与地表碰撞 | 首选风格化原型。地形是分块网格，需维护源文件并检查导出警告 | 本机实测，见 §4 |
| [Godot AI Terrain Tools](https://github.com/michaltomczykowski/godot-ai-terrain-tools) · MIT | 代理在编辑器调用地形、侵蚀、道路、涂层和水面工具 | 要在编辑器边说边改，可先试。需 Godot 4.7+ 和 [Godot AI](https://github.com/hi-godot/godot-ai) 4.1+。单独的高度网格，不含大世界流送 | [发布页](https://github.com/michaltomczykowski/godot-ai-terrain-tools/releases)，未实跑 |
| [Godot Agent Kit](https://github.com/Godot4-Addons/godot-agent-kit) · MIT | MCP 控制场景、生成低模地形树石、执行试玩检查 | 快速打样。作者列出 Linux 验证，Windows 未验证。脚本执行权限较大，限可信项目 | 仓库说明 |
| [GF-PCGODOT](https://github.com/millionart/GF-PCGODOT) · Apache-2.0 | 类 UE PCG 的可视化点处理，AI 需另接预设或图编辑接口 | 适合图形化规则编辑。Godot 4.4+，部分节点依赖 KdTree / RTree 原生扩展，需验证导出平台 | [节点与构建要求](https://github.com/millionart/GF-PCGODOT/blob/main/README.md) |
| [ProtonScatter](https://github.com/HungryProton/scatter) · MIT + [Road Generator](https://github.com/TheDuckCow/godot-road-generator) · MIT | 把 AI 生成的区域和控制点转给美术工具 | 适合在已有关卡补景和修路。道路插件可压平 Terrain3D。每层植被只由一个系统生成，示例纹理需另查许可 | 仓库说明 |
| [SimpleXTerrain](https://github.com/prajwal-mx/SimpleXTerrain) · MIT | 节点生成生物群系和地形区块，写入 Terrain3D | 需要随相机流送时再评估。要求 Godot 4.6+ .NET 和 .NET SDK 8+，散布仍为实验功能 | [文档](https://github.com/prajwal-mx/simplex-terrain-docs) |
| [Godot-MCP 的 Terrain3D 扩展](https://github.com/IvanMurzak/Godot-MCP/blob/main/extensions/Godot-AI-Terrain3D/README.md) · Apache-2.0 | 通过 RQL 创建、检查和配置 Terrain3D 节点 | 已有 C# 工程可用。现行模块需核心 RQL，文档测试基线为 Terrain3D 1.0.2，仍需另接内容生成 | 现行单仓文档 |
| [SimpleDungeons](https://github.com/majikayogames/SimpleDungeons) · CC0-1.0 | AI 给出任务节奏与房间类型，插件拼装预制房间 | 模块化室内。需自建任务图适配，验门洞、连通性和回退规则 | 仓库说明 |

**需要更复杂的语义生成时再看以下项目。**

- [SceneWeaver](https://github.com/Scene-Weaver/SceneWeaver)（BSD-3-Clause）把规划、工具选择、检索和反思串进 Blender，默认接 GPT 服务。[Infinigen](https://github.com/princeton-vl/infinigen)（BSD-3-Clause）可做离线程序化资产源。可借用分步骤摆放与多视角返修，交付到 Godot 前要做材质烘焙、减面、碰撞与实例恢复。外部资产逐件核权。
- [SceneSmith](https://github.com/nepfaff/scenesmith)（MIT）适合参考室内分层布置和物理检查。安装说明要求模型服务，资产生成路径涉及较高显存需求。当前优先级低于原生模块拼装。
- [WorldClaw 官方仓库](https://github.com/Tencent-Hunyuan/Hunyuan3D-WorldClaw)与[项目页](https://tencent-hunyuan.github.io/Hunyuan3D-WorldClaw/)值得研究大尺度规划。本次可核对的是方法、论文和示例，未确认可复现的完整开源生成代码与相应许可，未计入可直接集成清单。

## 06　高质量场景的实现顺序，资产、约束与人工修订

**先让同一套资产在一小段可玩区域里成立，再放大地图。** 两张实机图的差距主要体现在轮廓、地表层次与视觉焦点。松林有明确地标但树形重复，草谷分层更丰富但道路边缘偏软、台地缺少尺度参照。提高生成密度本身解决不了这些问题。

1. **先定镜头和玩法。** 选出生点、转弯露出地标、穿过拱门三处镜头。把视线通道、行走胶囊、坡度、桥头净空与地标保护区做成硬约束。程序先验几何，AI 再按截图挑构图。不能用图像打分替代碰撞验证。
2. **围绕一个风格建库。** 资产表记录 ID、尺寸、朝上方向、枢轴、占地半径、树冠半径、材质组、LOD、碰撞与许可。写实先看 [Poly Haven 的 CC0 资产](https://polyhaven.com/license)与 [Terrain3D 成品案例](https://terrain3d.readthedocs.io/en/stable/docs/games.html)，风格化先试 [Kenney Nature Kit](https://kenney.nl/assets/nature-kit)。把不同来源统一到相同单位、色彩和粗糙度范围后再散布。
3. **把分布写成美术规则。** 主路和门决定负空间，树群形成背景层，灌木与石群遮接缝，小草只在近景补尺度。按坡度、湿度、向阳面和道路距离混合材质。树干检查距离，树冠再做一次视线和净空测试。重点地标由美术单独放置并锁定。
4. **保存可逆输入。** 建议把节点图、资产版本和手工覆盖层分开。独立保存“移动、替换、删除、禁生成区域”，用稳定 ID 关联源对象。分块种子由世界种子、区块坐标和规则 ID 决定，边界用邻区数据参与排斥，只让归属区写入。重建后把手工修改回放到独立场景层。
5. **给 AI 有限的修改空间。** 原型可直接让代理改图。给团队批量使用时，先把图封装为模板，AI 只提交有范围的参数和已登记资产 ID。离线可选 [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B)（Apache-2.0 权重）和 [Ollama 结构化输出](https://docs.ollama.com/capabilities/structured-outputs)，用 JSON Schema 约束类型。该模型组合未实测，仍需校验点位、边界与资源预算。

**本例可直接改的三个参数**位于 `Graphs/pines/graphs/main.json` 的 `vars`。其他参数保持原样，先把 `road_width` 从 5 改成 7。拱门开口按公式从 6 米变为 8 米，禁植掩码的距离参数从 5.75 米变成 6.75 米。这只是规则计算值，离散采样后的真实距离仍需复查。把大模型输出映射到这三个字段就能开始做受控迭代。

~~~json
{
  "seed_id": 37,
  "trees": 360,
  "road_width": 5
}
~~~

## 07　落地顺序与验收

**第一轮用一块已有美术资产的小地图验证节省了多少人工。** 建议用同一资产包、同一任务和同一验收机位，分别记录手摆、纯 PCG、AI 辅助 PCG 三组数据。把生成器耗时、推理时间、资源导入和人工修正拆开计时。只看生成器耗时会高估收益。

| 检查 | 本轮已知 | 下一轮可以据此做决定 |
|---|---|---|
| 首次可玩和返工 | 已验证地形、落点、部分碰撞 | 记录首版可走时间、改一次道路的人工分钟、重复修复次数。风险是图快、人慢。 |
| 可达性 | 树干未入路，山谷地面抽样通过 | 用真实角色半径烘焙 [导航网格](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationmeshes.html)，验证出生点、地标和出口，做胶囊扫掠与最窄点检查。 |
| 美术质量 | 实机截图能审查负空间与重复 | 同机位盲评焦点、明暗层次、重复感、穿插漂浮与近景材质。保留美术修订前后两组图。 |
| 柔性修改 | 相同种子重复导出一致 | 锁住一批手工摆放，改路后检查锁定物是否全部保留、远端区块是否发生无关变化。 |
| 性能 | 本轮未测帧耗时或设备上限 | 按原型、区块和材质拆分 MultiMesh。记录 CPU/GPU 帧时、峰值显存、阴影、过绘和加载尖峰。移动端须另做真机验证。 |

[Godot MultiMesh 文档](https://docs.godotengine.org/en/stable/tutorials/performance/using_multimesh.html)明确说明同组不能逐实例做视锥剔除。区块越大，提交越少，镜头只看到一角时可能绘制更多无关实例。用同一相机路径比较区块大小，按目标机帧预算做取舍。

## 08　样例包与复现

**最快的检查方式是运行 `Preview/project.godot`。** 预览使用提前生成的资产，不依赖模型、网络、Python、Node.js 或额外 Godot 插件。按 1、2 看松林和山谷，3、4 看总览，右键转向，WASD 移动，Q/E 升降，Shift 加速，H 隐藏提示。预览是自由镜头，未实现角色控制器。

- `Preview/` 包含展开后的松林 GLB 和 KILN 原生场景。`Graphs/pines/` 保存 TopoTopo 图和 packed 产物。`Graphs/KILN/` 保存 YAML、调色板和构建配置。`Checks/Terrain/` 是独立 Terrain3D 验证工程，需自行安装匹配平台的插件。`Checks/Evidence/` 有实际日志和跨种子明细。
- **验证范围。** 本机进程在测试环境中无法正常写入部分编辑器缓存、用户日志和着色器缓存，读取系统根证书也有报错。因此使用内存加载、插件后处理、PackedScene 重新实例化和 Vulkan 实际渲染交叉验证。独立编辑器检查有一次在打印成功结果后异常退出。随包复测脚本改为普通进程，将后处理类改为 RefCounted，保留算法并重新验证。没有验证全新项目的常规编辑器导入、最终导出包、导航通关或移动端性能。`Preview/compare.gd:18-37` 给出不依赖导入缓存的资源预载方式。
- **命令范围。** 以下为本机 Windows PowerShell，在解压根目录执行。构建命令可选，用于修改后重新生成。预览内容与源图隔离，避免重建覆盖手工编辑。具体替换方法见样例包说明。

~~~powershell
$godot = 'F:/godot/bin/godot.windows.editor.x86_64.console.exe'
& $godot --path ./Preview
& $godot --headless --path ./Preview --script res://verify_kiln.gd
~~~

## 09　版本与证据边界

**优先依据本机运行输出，未执行项目只作候选。** 版本记录在 `Checks/Evidence/summary.txt:1`。路径行号以随包快照为准。仓库链接提供源码和许可复核入口，主分支会继续变化。未做法律审查，代码、模型、下载素材和在线服务条款需要分开确认。

- 原始采样保留每个种子的 GLB 哈希、用时、落点数量和高度差，当前报告中的统计可用 `Checks/Evidence/seeds.json` 重算。`Checks/Evidence/cook-a.json` 与 `Checks/Evidence/cook-b.json` 记录固定种子的两次额外生成。
- TopoTopo 的 253 ms 是特定 16 节点小图的生成中位数。KILN 的 6.31 秒是另一张更大地形和多类资产的构建耗时。输入、缓存和计时范围均不同，不能用两数相除判断哪款工具快。
- 截图来自本机 Godot 视口，展示展开网格和 KILN 生成结果。Terrain3D 另外用区域、实例与高度回读验证。此处没有宣称写实资产自动生成、生产工具链全自动化或大世界稳定帧率。
