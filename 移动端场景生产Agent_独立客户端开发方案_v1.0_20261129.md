# 移动端场景生产 Agent：独立客户端开发方案

> 版本：v1.0 / 2026-11-29  
> 文档性质：开发规格与实施方案，不是软件已完成声明  
> 初始适配：Windows x64、GR UE5.5.4 分支、NeoRing；Android Mobile Preview 作为画面检查环境  
> 拟用产品代号：Mobile Scene Agent（MSA，名称待确认）  
> 核心目标：同事安装后配置工程与模型服务即可执行经过验证的流程，不需要重新调教提示词或手动组合技能。

## 0. 决策摘要

**建议第一版采用 PySide6 原生 Windows 客户端 + 独立 Python 控制进程 + 图像分析 worker + UE EditorOnly C++ 安全桥。**模型服务走团队批准的 API；任务状态、证据与配方保存在本机。不依赖 WorkBuddy/TClaude 的运行时、个人目录或当前聊天记录。

对外交付的是可安装的软件和适配指定引擎的插件，对内复用现有编辑器操作、真实试改和资产加工逻辑。不是把一份 Skill 文本改名成 Agent，也不是把原型脚本打包为 EXE 后宣布生产可用。

| 决策项 | 本方案选择 | 原因与限制 |
|---|---|---|
| 首版主业务 | 装饰物分组、有效观察、试删、语义审查、必要回补、复验、恢复 | 已有真实实验依据；比同时做完整资产生产线更容易交付可靠闭环 |
| GUI | PySide6 + Qt Widgets | 与既有 Python 逻辑衔接，原生表格/图像对照足够；先不引入浏览器内核 |
| 运行时 | 单一 Python controller，UI/图像处理分进程 | 统一业务状态，避免界面阻塞；分进程本身不等于安全沙箱 |
| 引擎写入 | 新增固定命令的 EditorOnly 桥接插件 | 现有任意 Python/控制台执行通道不能作为同事版的安全边界 |
| 通信 | Windows 本地命名管道 + 显式 framing + 严格 Schema | 默认不监听网络；自有协议，不冒称 MCP 标准协议 |
| AI 使用方式 | 模型只返回结构化建议和证据引用 | 确定性控制器决定能否执行；模型不能直接提供代码或任意文件路径 |
| 持久化 | 本地 SQLite + 内容寻址证据文件 | 无需新建云数据库；在线模型调用不等于资产必须托管云端 |
| 首版写策略 | review_only；瞬态试验后恢复，不保存源地图 | 永久应用、资源重制、Cook/真机为后续里程碑 |
| 复用策略 | 受审查的执行库统一维护、版本固定 | 迁移代码和经验，不复制个人 Skill 安装目录或历史对话 |

**交付优先级：先保证不会操作错工程、不会把黑图当通过、不会损坏用户现场，再追求自动化覆盖率。**

### 0.1 状态标识约定

- **已核实**：本地文件、源码或既有实验产物中可验证的事实。
- **拟实现**：本文件设计的新模块、接口、目录、协议和 UI；目前不存在可交付实现。
- **待确认**：团队配置、服务供应商、部署许可或实测指标尚未确定，不填造数值。
- 本文示例 ID、协议参数和目录名是设计样例，不是实际可直接调用的引擎 API。数值型初始限额均标为建议配置，不是性能测量结果。

## 1. 产品目标、用户体验与范围

### 1.1 目标用户与典型任务

目标用户是同一项目的关卡、美术技术、引擎和性能同事。用户不需要理解每个脚本的调用顺序，但必须拥有工程与资产的合法访问权限，并知道本次优化的业务目标。

典型输入：

> 对当前选定区域做移动端装饰物筛选。保留道路标识、主要地标、通路和玩法相关对象；允许试减重复填充内容。先生成候选预览，不覆盖原场景。

典型输出：

1. 确切候选组及成员身份，不是“建议少放点草”。
2. 已观察、未观察、受保护、可继续试减和需低成本替代的分类清单。
3. 原版、整组试删、回补修订版、恢复版的同条件证据。
4. 可重放的 recipe；标记适用源版本、环境和证据边界。
5. 原编辑器状态恢复证明；失败时提供未恢复清单，不伪报成功。

### 1.2 产品阶段

| 版本阶段 | 可交付能力 | 明确不包含 |
|---|---|---|
| v0.1：首个独立闭环 | 连接已经启动的编辑器；处理已加载且干净的有限区域；静态装饰分组与试删回补；模型 API 配置；对照审查；恢复；本地安装包 | 自动整图加载、自动进入/退出 LI、永久删除、写标签、P4 写操作、减面/UV、移动打包 |
| v0.2：场景覆盖扩大 | 明确适配的 WP/LI 帧驱动调度；实例上下文覆盖；加载句柄所有权；多区域断点续跑；灯光/粒子等单独验证策略 | 未适配引擎一键通用；任意蓝图逻辑安全推断；全图自动放行 |
| v0.3：受控资产生产 | 经批准的独立候选资产根；模型/UV/材质加工模块；受控应用配方；项目独立工作区/P4 专用变更集 | 未经验证的共享 LI 克隆、原始资源批量覆盖、自动提交 |
| v0.4：移动交付闭环 | 正确 Cook、安装、固定路线、真机性能与功能回归；可玩移动候选包 | 根据预览像素差直接宣布 FPS 或内存收益 |

v0.1 是可以给同事试用的审查工具，不冒称完整移动场景生产线已经交付。后续模块共用相同的任务、权限和证据框架，避免重新开发客户端。

### 1.3 v0.1 支持范围

- 只操作用户明确选择的工程、世界和已加载区域。
- 支持已完成身份解析与状态往返测试的普通静态 Actor。脚本驱动、交互、可破坏、动态附件和未知类默认保护。
- 当前已打开的 LI 可以只作为现有上下文读取和瞬态检查，但 v0.1 不调用 LI Edit/Commit，不跨到另一个编辑会话。
- 初版只允许 review-only 操作：读取、受控相机、临时显隐、捕获和恢复。使用目标状态设置，不用 toggle。
- 不自动启动、重启、编译或杀死编辑器；这些是后续显式操作，不能作为“连接失败”的隐式修复。
- 不新增服务端账号体系、资产云盘、向量数据库或训练模型；模型接入由获准的现有 API 提供。

### 1.4 不依赖反复调教的定义

- 同事只确认工程配置与本次目标，不修改 Agent 系统提示词或脚本。
- 业务规则、失败案例、Schema、评审问题和恢复逻辑随版本交付。
- 换一台电脑后只需重新定位工程、连接编辑器、配置凭据；不能依赖开发者用户名、固定盘符、个人记忆或聊天内容。
- 换模型、引擎分支或主要规则版本必须重新执行兼容/回归测试，不自动继承旧版的质量结论。

## 2. 已有基础与差距

### 2.1 已核实的实验基础

| 事实 | 依据 | 不能据此推出的结论 |
|---|---|---|
| POI8 原始测试范围 2,045 个 Actor，其中 VisualGrid 771 个 | 11-28 语义试验记录 | 不是 NeoRing 全图最新统计 |
| 保留道路表面件组 4 个、隐藏其余 767 个，在三个机位保住了所测道路线索 | `semantic_review.json` | 767 个对象并未逐个获得充分可见性与玩法验收 |
| 道路标线/文字丢失时，两个机位没有出现超过诊断阈值的深度后退像素 | 同上 | “无明显镂空”不等于语义不变 |
| 模型实验完成 10 类样本、33 个变体、70 组对照，其中 10 组被排除 | `verification.json` | 排除黑图/遮挡后不能把剩余数量直接当“通过率” |
| 141 个预先记录的源 uasset 哈希一致，编辑器最终恢复；130 个新增 opened 项均在实验目录 | 同上 | 不是全工程文件或所有 sidecar 的字节验证；也不是“没有 P4 变化” |
| 既有脚本有真实遍历、显隐、场景捕获、QEM/xatlas、导入和检查逻辑 | 附录 A | 原型仍有硬编码、状态和安全问题，不能原样发给同事 |

历史数据只作为设计依据。客户端每次运行重新读现场，不把上述数字作为阈值、当前场景数量或性能预算。

### 2.2 复用分层

| 现有来源 | 复用内容 | 必须重构/补强 |
|---|---|---|
| `scene_traverse.py` | WP busy 门禁、world/LI 分轨、Tick 状态机、失败记录 | 个人 P4/路径、全局状态、单实例视觉结果复用、异常恢复、进入/丢弃既有 LI 的行为；不能直接把 `dry_run` 当完整只读模式 |
| `actor_capture.py` | 目标包定位、包围盒取景、隔离/上下文分离 | 真实相机 FOV/aspect；目标原隐藏状态、相机/选择恢复；禁止全局恢复破坏用户隐藏设置 |
| `verify_capture.py` | 离线差分、bbox/质心、图像一致性检查 | 将 CLI 与库分离；不得把差异 bbox 当真实分割；修正参数与硬编码判据不一致 |
| `impact_probe.py` | 多视角结果汇总 | 缺值不再置零；失败/未见目标不放行；删除语义不由像素比例推导 |
| `semantic_probe.py` | 分组、环境指纹、A0/A/B0/B/R、浮点线性深度、恢复清单 | 去除 NeoRing/个人路径；捕获改异步状态机；恢复逐项隔离异常；只拥有自身临时对象 |
| `mesh_uv_pipeline.py` | 源只读、输出白名单、减面/展开/烘焙与 roundtrip | 后续模块化；材质逐三角形映射、场景覆盖材质、目标子部件预算、资产写入事务 |
| `compare_meshes.py` / `run_mesh_queue.py` | 固定条件对比、实例材质映射、单写队列 | 长同步步骤、全局模块名、进程重启/租约/UNKNOWN、目标真的可见、异常结束统一恢复 |

公共执行库只维护一份源码。旧 Skill 后续通过薄包装调用该库，独立客户端调用同一库；两者都锁定版本，不维护两份逐渐分叉的逻辑。本轮文档不修改任何现有 Skill。

### 2.3 旧桥接为何不能直接成为产品安全层

已读源码：

- `MCPServerRunnable.cpp:67-121`：当前接收路径把一次 `Recv` 当一个 JSON 消息，没有可靠的半包/粘包重组；8192 字节缓冲末尾写入存在边界风险。
- `MCPSettings.h:17-31`：源码默认绑定 `0.0.0.0`，自动启动；这是源码默认值，不是本轮对机器实时监听状态的断言。
- `UnrealMCPLevelCommands.cpp:509-638`：可执行任意 `code` 或 `file`；外层成功不等于脚本成功，需要看内部错误状态。
- `UnrealMCPBridge.cpp:230-235,481`：派发 GameThread 后同步 `Future.Get()`；未形成可查询、可取消和可去重的操作任务。

因此：可以复用既有 handler 中经审查的引擎操作逻辑，但产品不依赖“不向模型展示危险命令”这种软限制。**交付版本须从服务端关闭任意 Python、任意控制台和任意文件执行入口。**开发者调试连接可以继续存在于自己的受控环境，但同事版生产模式检测到不受控写入口时应拒绝运行或要求显式隔离，不能假装新桥接的锁能约束旧通道。

## 3. 技术选型与进程架构

### 3.1 技术栈比较

| 方案 | 优点 | 代价 | 本项目判断 |
|---|---|---|---|
| PySide6 + Python | 复用 Python 图像/业务逻辑；类型模型、状态机和测试单栈；无需重建网页式控制面 | 桌面打包、Qt 许可核查和图像控件仍需工程投入 | **首选** |
| Electron + React + TypeScript + Python | 对复杂交互、前端团队、网页报表整合友好 | TS/Python 协议维护、伴随进程、浏览器权限与 IPC 安全成本 | 若团队已有成熟 Electron 基础可替换 UI，不重写核心 |
| Tauri + 前端 + Rust/Python | 可以设计较薄桌面壳 | 引入 Rust 与多栈，对当前 Python 原型没有直接减项 | 不作为首版前置 |
| 纯 UE 面板 | 用户不用离开编辑器 | Agent 生命周期受 UE 崩溃/重启影响；模型请求/任务库不宜占游戏线程 | 后续作为薄入口，共用独立 controller |

首版使用 Qt Widgets：原生树表、任务列表、图像对照、自定义 QGraphicsView/QPainter 局部标注。不嵌入任意网页或远程脚本。导出的 HTML 报告可交由系统浏览器查看，报告加载不获得客户端执行权限。

### 3.2 版本选择策略

- Python 3.13 系列可作为开发候选；发布版本在 M0 完成 PySide6、Numpy、Pillow、模型网络库与打包兼容验证后锁定。不能把本机现有 Python 版本当所有同事的环境要求。
- Python 运行时和依赖随安装包交付；不要求同事安装 Python、pip、Node 或 WorkBuddy。
- UE 内置 Python 与外部 Python 分离，不能混用二进制 wheel。UE 侧尽量只保留标准库和 `unreal`；图像统计移到外部 worker。
- 使用 lockfile、依赖散列、SBOM、安装包散列、引擎构建指纹；运行时不执行在线 `pip install` 修复。
- Qt 社区/商业许可和具体模块分发义务交由团队在发布前确认。本方案不是法律合规承诺。[W1][W2]

### 3.3 进程模型

```text
MSA.Desktop.exe（PySide6 UI；不持有 UE 写命令接口）
   │ 受控本地 IPC：业务请求、事件、只读预览
   ▼
MSA.Controller.exe（唯一调度者、唯一任务数据库写者）
   ├── ModelAdapter ── TLS ── 获准模型服务/公司网关
   ├── EvidenceWorker ── 只处理指定文件与只写任务产物
   ├── SQLite / recipe / evidence / audit
   └── UeBridgeClient ── 本地命名管道 ── UE EditorOnly Bridge
                                             ├── 身份与权限门禁
                                             ├── 短步骤 Tick 队列
                                             ├── 快照/恢复/操作日志
                                             └── GR 适配能力与受审查函数
```

- 不安装常驻 Windows 系统服务，不需要管理员权限运行常规任务。
- UI 关闭默认触发安全暂停请求；不是直接杀 controller/UE。高级“继续后台任务”功能延后，避免第一版语义不清。
- controller 意外退出时由 UE 桥看门狗处理租约过期和恢复；UI 不承担唯一恢复责任。
- worker 通过 Windows Job Object 控制内存/子进程生命周期。其文件目录限制首先是程序策略；未经受限令牌/AppContainer 等实际隔离验收，不能称为 OS 沙箱。
- 图像 worker 不接收模型凭据、引擎写管道句柄或 P4 凭据，禁止执行图片/JSON 内的脚本。

### 3.4 核心组件职责

| 模块（拟实现） | 输入 | 输出 | 不负责 |
|---|---|---|---|
| ProjectResolver | 用户选择的 uproject、可选引擎路径 | 工程身份、适配配置、能力矩阵 | 扫描整个电脑找工程、猜默认目录 |
| SessionController | 任务规格、桥握手、状态库 | 受控状态迁移与任务事件 | 任意执行模型代码 |
| SceneInventory | 已授权范围与能力集合 | Actor/实例/依赖的结构化清单 | 用 label 唯一定位 |
| GroupPlanner | 清单、空间邻接、语义基线 | 分组 proposal、保护/未知项 | 直接改场景 |
| ViewPlanner | 组包围盒、可达/可见证据 | 候选机位及下一次观察优先级 | 从无碰撞射线推导真实可见 |
| TrialExecutor | 已通过策略检查的 trial | A/B/R、状态和操作日志 | 直接给“可删”结论 |
| SemanticReviewer | 匿名化对照、语义条目、证据有效性 | 特征损失、证据位置、争议 | 代替碰撞/导航和真机测试 |
| AddBackSearch | 被破坏特征、组和试验历史 | 回补候选与下一轮试验 | 宣称全局最小保留集 |
| PolicyEngine | 身份、约束、证据、预算 | allow/block/review/insufficient | 用模型 confidence 覆盖硬约束 |
| ArtifactStore | 只写任务根的产物 | 原子提交、hash、索引与导出 | 默认上传全部工程或自动删历史 |

## 4. 软件交付形态与同事接入

### 4.1 交付包

拟交付文件，不表示现在已生成：

- `MobileSceneAgentSetup-x64.exe` 或团队标准 MSI：客户端、controller、worker、固定版本规则包。
- `MSABridge-GR-<build-fingerprint>.zip`：EditorOnly 插件二进制与符号/来源说明；与引擎 ABI 匹配。
- `profiles/gr-neoring.json`：不含密钥、个人盘符或用户工作区名的工程适配模板。
- `release-manifest.json`、依赖许可清单、SBOM、升级与恢复说明、回归测试结果。
- 给维护者的源代码与测试；给使用者的短操作指南，不要求读开发 SOP。

UI 安装与 UE 插件安装是两个边界。插件部署必须明确提示修改哪些工程文件、是否需要编译/重启，不能在用户工作中自动替换正在加载的 DLL。

### 4.2 首次使用步骤

1. 安装客户端，选择工程的 `.uproject`；自动解析可验证的引擎位置，失败才请求用户补充。
2. 选择适配配置。检查插件、引擎构建指纹、协议和能力，不兼容时只允许只读模式。
3. 在 UE 本机配对界面确认客户端和目标工程；一次配对不等于永久开放任意写操作。
4. 配置获准模型地址/认证，执行不包含项目内容的能力探测，再经批准执行项目校准样例。
5. 选择区域、保护约束与运行模式，查看将发送给模型的数据类型，然后启动。

换电脑只重新定位路径与授权；换引擎或模型才需要兼容校验。不拷贝开发者个人目录，不共享密钥。

## 5. UI 页面与交互规格

### 5.1 五个主要页面

| 页面 | 关键字段/控件 | 必须体现的状态 |
|---|---|---|
| 工程与连接 | uproject、引擎指纹、UE PID/世界、插件版本、预览平台/DP、只读/生产模式 | 未连接、协议不兼容、已有任务占用、场景脏、加载忙、可执行 |
| 新建任务 | 范围、候选规则、语义保护项、对象类型、模型服务、预算、review_only | 保护/未知项不能被降低到候选；范围和发送策略清晰可见 |
| 任务运行 | 当前阶段、已覆盖组、尚未覆盖、当前 UE 操作、请求成本、暂停/取消 | UE 仍在执行与网络无响应分开；UNKNOWN 不显示为失败已回滚 |
| 证据与审查 | A/B/R 滑块、像素/深度辅助、目标可见标记、局部框、特征损失、回补历史 | 原版/候选标签明确；黑图/过渡帧/遮挡显示无效；不以绿灯掩盖未知 |
| 配方与交付 | 保留/试减/替代/未知清单、版本指纹、导出、回放、后续应用资格 | v0.1“保存配方”不是“保存地图”；未实现功能禁用并解释 |

### 5.2 状态呈现原则

- 进度分母未知时显示“已完成 6 组，仍有待覆盖组”，不用虚构 70% 总完成度。
- 前后对照来自同一试验配对；环境不一致时不能左右叠图假装可比。
- 原始证据保持原分辨率；预览缩略图明确标示。曝光增强只用于独立辅助图，不替换原始证据。
- 选择对象先显示稳定身份、所属实例链、来源包和高亮范围；名称相同不能默认为同一个对象。
- 用户手动反馈可以形成规则候选，但不能即时改全局策略；进入版本化规则更新并跑回归。

### 5.3 主要按钮语义

| 按钮 | 行为 |
|---|---|
| 开始审查 | 冻结任务规格与源指纹，完成前置检查后才取得写租约 |
| 暂停 | 停止发起新试验，当前步骤到安全边界，恢复现场、核验并释放租约后才标为已暂停 |
| 取消 | 停止新操作，查询在途状态并恢复；恢复失败显示“待人工恢复”，不是“已取消” |
| 预览配方 | 重新检查源/范围/版本，仅临时应用已列明动作；结束必须恢复 |
| 保存配方 | 保存本地 recipe 和证据引用；不保存源关卡 |
| 应用到移动候选 | v0.1/v0.2 默认禁用；v0.3 需独立授权与工作区门禁 |

## 6. 配置、身份与能力发现

### 6.1 配置分层

由低到高：产品只读默认值 → 团队签名规则包 → 工程适配配置 → 用户本机路径/凭据引用 → 本次任务约束。上层可以收紧硬约束，不能通过普通任务输入解除禁止项。

机密信息存 Windows Credential Manager；配置保存 credential reference，不保存 secret。[W5] 同用户进程可能有读取凭据的能力，凭据库不是对同权限恶意进程的完整隔离。

工程配置示例（拟实现，自包含合法 JSON）：

```json
{
  "schema_version": "1.0",
  "profile_id": "gr-neoring",
  "project_file": null,
  "engine_root": null,
  "adapter_id": "gr-ue55",
  "required_capabilities": [
    "scene.loaded_inventory",
    "scene.stable_instance_identity",
    "trial.transient_visibility",
    "capture.color",
    "capture.linear_depth",
    "recovery.snapshot_restore",
    "safety.save_guard"
  ],
  "preview": {
    "platform": "AndroidVulkan_Preview",
    "device_profile": null,
    "allow_automatic_pipeline_restart": false
  },
  "mode": "review_only",
  "model_profile_id": null,
  "allow_source_save": false,
  "allow_p4_write": false,
  "evidence_root": "${PROJECT_SAVED}/MobileSceneAgent/runs",
  "require_local_database": true
}
```

`null` 是待配置或待现场检测，不是可直接运行的占位成功值。路径变量由可信配置解析器展开，不能由模型指定。Android High/Mid/Low 不仅是预览平台名，还需读取 DeviceProfile；无法确定时禁止可比性结论。

### 6.2 工程和对象身份

建议字段：

- `project_id`：客户端生成并绑定 canonical uproject 的本地身份。
- `engine_fingerprint`：Build.version、可用 capability、相关模块构建信息和适配版本。
- `editor_instance_id`：一次 UE 进程生命期唯一；PID 不是唯一身份，必须考虑 PID 复用。
- `world_session_id`：每次切图/重进世界更新，旧句柄和迟到图失效。
- `actor_identity`：根世界包 + 容器/LevelInstance 实例 GUID 链 + Actor GUID；必要时组件名/实例 stable ID。
- `asset_identity`：包路径 + 源版本/hash，供资产级缓存。

**Actor label、临时对象 path、数组索引不能单独作为跨会话修改身份。**桥内部当前对象以弱引用和 generation 解析；无法建立唯一实例身份的范围，不开放修改功能。

同一个 LI 资产可以只分析一次资源属性，但其世界摆放实例的语义/可见性必须单独建索引。同一资产共享修改的影响范围必须展开说明，不能把某个实例的低影响结论传播成全图许可。

### 6.3 握手与 preflight

握手至少返回：协议版本、桥版本、适配版本、engine/project/world/editor 身份、capability 列表、运行模式、最大帧大小、当前 lease、busy 原因、dirty 摘要、加载 generation、已有不受控执行通道风险。

每次任务 preflight：

1. 工程、地图、用户范围吻合；无跨工程自动回退。
2. 无 PIE/Simulate 冲突；WP 无加载上下文；已加载清单稳定。
3. 源包干净、受保护对象明确、保存保护可用；无法保证时只读。
4. 平台/DP/RHI/曝光/抗锯齿/分辨率/主要 CVar 已记录，变更须重新建基线。
5. 所需 capture 和身份能力经过轻量自检；存在函数不代表已验证语义。
6. 工作磁盘空间、模型服务能力与请求预算可满足当前批次。
7. 先获取专用写租约，再执行任何影响场景的动作。

## 7. UE 桥接协议与受控执行

### 7.1 与既有连接的关系

现有上层 MCP 客户端和 UE 插件的原始 `type/params` TCP 是两个层次。不能假定复制几个命令即可得到标准 MCP 服务。公开 MCP 规范采用 JSON-RPC，并对标准传输及自定义传输有约束。[W6]

本软件首版定义自有 `msa.bridge/1` 本地协议。未来如需被其他 Agent 宿主调用，可增加标准 MCP 适配服务；它只转发安全业务命令，不暴露任意执行。该适配服务不是独立客户端的必需依赖。

### 7.2 管道安全与 framing

- UE 创建唯一命名管道，名称包含产品前缀、PID 和随机实例标識；不使用固定可被提前抢占的短名字。
- 显式 DACL 限制当前登录 SID 和必要系统主体，拒绝远端客户端；不依赖默认 ACL。微软文档说明默认命名管道描述符可能给予 Everyone/匿名读取权限。[W4]
- 核验客户端/服务器进程身份、登录会话及绑定工程；本机配对批准后取得短期会话凭据。凭据不出现在命令行、日志或发现文件。
- 配对身份不等于业务授权。桥端保存 `principal_id + project_id + scope_id + allowed_actions + grant_revision`，每条命令验证当前操作者、租约所有者、授权是否撤销及作用范围；普通权限客户端不能借连接提升权限的UE扩大权限，v0.1默认拒绝完整性级别不一致的配对。
- 不声称能防同 SID 管理员/已入侵本机进程；若团队威胁模型包含该情形，需要额外签名身份与 OS 隔离。
- 字节流采用 `uint32_le length` + UTF-8 JSON body。循环读取完整帧；严格检查编码、长度和半包超时。
- 建议初始最大控制帧 1 MiB，场景清单分页；图片不塞 JSON/base64，通过任务内 artifact ID 和文件 hash 交付。此为工程限额，不是实测吞吐结论。
- UI/controller 和 worker 通信可复用同一 framing 约定，但使用不同权限与命令 Schema。

### 7.3 命令白名单（以下名称全部拟实现）

| 命令 | 权限 | 返回/行为 |
|---|---|---|
| `bridge.hello` / `bridge.capabilities` | read | 身份、版本、能力、busy 与风险摘要 |
| `scene.enumerate_loaded` | read | 分页返回当前授权加载范围，不隐式加载 |
| `scene.describe_objects` | read | 结构、组件、引用、碰撞、材质、空间与保护证据 |
| `lease.acquire` / `lease.renew` / `lease.release` | session | 单写者所有权、fence 和剩余有效期 |
| `trial.begin` | mutate | 保存基线、快照和恢复 journal，安装保护；不隐藏 |
| `trial.set_visibility` | mutate | 明确 target state，先校验 expected state，再逐对象记录写入 |
| `capture.enqueue` | capture | 返回 job ID；异步帧驱动捕获与读回 |
| `operation.query` | read | 查询 op ID 的接收、执行、结果和恢复状态 |
| `operation.cancel` | session | 协作式停止，在安全边界恢复；不暴力终止 UE |
| `trial.restore` / `trial.verify_restored` | mutate/read | 条件恢复并给出逐字段差异 |
| `trial.end` | session | 核验干净后撤保护并释放自己拥有的资源 |
| `artifact.describe` | read | artifact hash、格式、尺寸、所属 trial，不接受任意文件路径 |

v0.1 不提供 `delete_actor`、任意控制台、任意 Python、任意脚本文件执行、任意资产保存或 P4 mutation。业务层是同一个约束，即使模型伪造这些名称也会被 Schema 拒绝。

`trial.begin` 必须在桥端冻结不可扩大的授权集合：当前操作者、工程/世界/加载代次、目标与允许组件、对象类型、动作和捕获范围。`target_token` 唯一可解析不等于有权操作；属于另一scope/trial的合法token同样拒绝。增加成员或换LI上下文需要结束当前trial并重新授权，v0.1不因此获得Edit/Load/Commit权限。显示/相机等有副作用的capture准备也受该集合和动作权限约束。

### 7.4 请求/响应契约

下面是本软件拟定协议样例，符号 ID 仅供说明。真实运行用生成的 UUID/哈希值，任何示例字段不能未经解析直接传给 UE。

```json
{
  "protocol": "msa.bridge/1",
  "request_id": "request-example-1",
  "operation_id": "operation-example-1",
  "run_id": "run-example-1",
  "scope_id": "scope-example",
  "grant_revision": 1,
  "editor_instance_id": "editor-instance-example",
  "world_session_id": "world-session-example",
  "lease_id": "lease-example",
  "fence": 7,
  "command": "trial.set_visibility",
  "timeout_ms": 5000,
  "precondition": {
    "baseline_id": "baseline-example",
    "scene_revision": 12,
    "group_revision": 3
  },
  "params": {
    "trial_id": "trial-example",
    "target_tokens": ["target-example-a", "target-example-b"],
    "visible": false
  }
}
```

请求 hash 由接收端按 canonical JSON 计算并与 operation ID 绑定，不相信客户端声明的 hash。hash覆盖 `protocol、command、run_id、scope_id、grant_revision、editor/world身份、precondition、params`，不含每次往返变化的 `request_id、timeout_ms、认证值`。租约/fence绑定另外保存在operation所有权记录中，不允许借重发更换所有者。相同 ID、不同不可变业务payload 必须拒绝。

```json
{
  "protocol": "msa.bridge/1",
  "request_id": "request-example-1",
  "operation_id": "operation-example-1",
  "status": "accepted",
  "job_id": "job-example",
  "server_sequence": 42,
  "terminal": false,
  "error": null
}
```

`accepted` 只表示已入队，不是“修改完成”。终态响应必须包含实际修改对象、前后状态摘要、artifact IDs、恢复状态和错误类别；不能用一层 `success=true` 包住内部失败。

### 7.5 执行线程和资源生命周期

- 管道 IO 在非游戏线程接收、校验 framing、身份与纯数据 Schema；不直接访问 UObject。
- GameThread 的短步骤 dispatcher 解析身份和执行快照/显隐。WP/LI 生命周期操作只在已验证安全 Tick 阶段执行，不在任意异步插入点直接销毁世界。
- 渲染状态提交、帧推进、GPU readback、图像编码是独立阶段；用可验证的完成信号/fence，不在 GameThread `sleep`。
- readback 导出紧凑字节文件，不通过百万个 Python Color 对象逐个拼数组传输。
- 捕获组件使用受控注册与所有权标记，优先实现不归属持久地图的 transient 对象。若在目标分支仍产生脏包，M1 必须解决或阻止该路径；不能把“最后 discard 用户会话”当正常恢复机制。
- 每条命令绑定 world generation/fence，跨重进世界的迟到回调不再有写权。

### 7.6 防重复、超时与 UNKNOWN

执行顺序：

```text
controller写operation intent并提交SQLite
→ bridge校验当前认证、会话归属与查看该operation的权限
→ 查询已有operation：同业务hash返回已有状态，不再次执行
→ 仅对新operation验证lease/fence/grant/范围/precondition
→ bridge持久化PREPARED与恢复记录
→ GameThread执行目标状态变化
→ bridge记录APPLIED或部分执行清单
→ bridge持久化结果
→ controller接收/查询结果并更新任务
```

- 同一会话重复 operation ID 返回已有状态，不重复 mutation。首次动作导致scene revision变化后，仍应允许有权调用者查询原结果；不能先用已经失效的执行前置条件挡住查询。重复提交只返回状态，不延长已过期写权。
- 传输超时/连接断开时标为 `UNKNOWN`，先按原 operation ID 查询，禁止生成新 ID 重试写操作。
- bridge 已执行但尚未来得及记录结果时，不承诺 exactly-once。通过条件状态核对、journal 和恢复清单消歧；无法消歧就阻断并请求处理。
- 读取操作可有限重试；语义评审网络重试不会再次触发引擎动作。
- 旧 UE 进程退出后 editor instance ID 失效，不能向新进程重放旧 mutation。

## 8. 任务状态、持久化与恢复

### 8.1 两层状态机

任务级状态：

```text
NEW → PREFLIGHT → BASELINING → PLANNING → OBSERVING → TRIALING
    → REVIEWING → REFINING → COMBINED_VERIFY → RESTORING → COMPLETED
```

补充分支：`PAUSE_REQUESTED → RESTORING → PAUSED`；`CANCEL_REQUESTED → RESTORING → CANCELED`；`UNKNOWN → RECONCILING`；恢复冲突进入 `BLOCKED_RECOVERY`。业务未完成但已干净恢复可标 `FAILED_CLEAN`，不能标 COMPLETED。

操作级状态：`INTENT → ACCEPTED → PREPARED → RUNNING → APPLIED → RECORDED → VERIFIED`；异常还可处于 `NOT_APPLIED`、`PARTIAL`、`UNKNOWN`、`RESTORING`、`RESTORE_CONFLICT`。

**任务已结束和编辑器已恢复是两个独立事实。**UI 必须同时展示，不允许“完成”隐藏未恢复风险。

### 8.2 本地数据目录（拟实现）

```text
%LOCALAPPDATA%/MobileSceneAgent/
  config/                 本机工程路径与credential引用，不含密钥
  data/tasks.sqlite       仅本机磁盘，controller唯一写者
  logs/                   脱敏诊断与操作摘要
  bridge-discovery/       活跃UE实例描述，不含访问密钥
  releases/               安装版本/签名清单

<PROJECT_SAVED>/MobileSceneAgent/runs/<run_id>/
  spec.json               冻结的任务规格
  manifest.json           输入/版本/环境/操作引用
  inventory/              actor和实例清单
  baseline/               语义基线与原图引用
  proposals/              模型提议、规则验证与修订
  trials/<trial_id>/       A0/A/B0/B/R、depth、mask、metrics
  recipe.json             可回放决策，不等于永久应用
  recovery/               快照、journal索引、恢复核对
  reports/                HTML与结构化摘要
```

任务数据库必须在本机磁盘，不能放在 SMB/共享 DDC/云同步目录。工程 Saved 在网络路径时需提示改用本地证据根。共享只导出完成的不可变证据包，不多人同时打开同一个 SQLite WAL 数据库。[W3]

### 8.3 数据模型

| 表/对象 | 关键字段 | 约束 |
|---|---|---|
| project_profiles | profile_id、canonical_uproject、adapter_version | 路径不是凭据，不写入模型提示默认内容 |
| runs | run_id、spec_hash、state、recovery_state、version_set、current_trial | 所有状态变更附事件 |
| operations | op_id、run_id、session_epoch、payload_hash、state、server_sequence | 同 epoch/op_id 唯一；payload不可变 |
| targets | target_token、stable_identity、source_fingerprint、protection_evidence | token与原始身份映射只在本地 |
| groups | group_id、revision、membership_hash、role、members | 分组版本变更必须重新验相关证据 |
| captures | capture_id、trial_id、camera_hash、scene_revision、environment_hash、validity | 图像不能脱离配对元数据 |
| reviews | review_id、input_evidence_hash、model_profile_version、feature_impacts、status | 不存推理草稿，只存必要可审计结论与证据 |
| decisions | group_revision、action、reason、evidence_refs、approval_scope | 未知不自动转删除 |
| artifacts | artifact_id、relative_path、sha256、size、mime、owner_run | 路径在授权根内，图像不入DB大blob |
| events / usage | event_seq、type、timestamp、cost/token_source | 时间由系统获取，费用未知标未知 |

示例 DDL 片段（拟实现；不是现有项目数据库）：

```sql
CREATE TABLE runs (
  run_id TEXT PRIMARY KEY,
  spec_hash TEXT NOT NULL,
  state TEXT NOT NULL,
  recovery_state TEXT NOT NULL,
  version_set_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE operations (
  op_id TEXT NOT NULL,
  session_epoch TEXT NOT NULL,
  run_id TEXT NOT NULL REFERENCES runs(run_id),
  payload_hash TEXT NOT NULL,
  state TEXT NOT NULL,
  result_json TEXT,
  PRIMARY KEY (session_epoch, op_id)
);
CREATE TABLE events (
  event_seq INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(run_id),
  op_id TEXT,
  event_type TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
```

启用外键、迁移版本和事务。SQLite WAL 的同步策略、checkpoint 和磁盘满行为在 M0/M1 故障测试中确定；同机并发读取可用，但只有一个 writer。活库备份使用 SQLite Backup API，禁止只复制 `.db` 丢掉 WAL 状态。[W3]

### 8.4 快照与条件恢复

快照覆盖：目标 actor/component 身份、原隐藏状态、相机/选择、预览/DP/CVar、临时创建对象、自己取得的加载句柄、初始 dirty 集合、关联源文件 hash、已打开 P4 项快照和试验前场景 revision。

每项恢复记录包含 `before_value`、`written_value`、写入 generation、字段/对象修改序号、实际执行标志。**仅当当前值仍为本次写入、对象身份和代次仍一致、修改序号没有未解释增长时恢复**；若用户或其他插件修改过，标为冲突，不覆盖新改动。仅比较当前值不能排除“被外部改动又改回”的ABA问题；无法可靠观测修改序号或等效冲突证据的对象/分支，不开放相关mutation。

恢复按独立小步骤执行：冻结新命令 → 取消已接受但尚未执行的队列项 → 使旧异步回调失效并等待已开始步骤到安全边界 → 恢复目标 → 核对相机/选择 → 释放自有加载句柄 → 销毁自有捕获对象 → 验证 dirty/hash/对象清单。只有确认不会有迟到写入才发布干净终态。单步失败仍记录并尝试与其独立的安全步骤，不因一个异常跳过全部清理。

不得使用全局 `restore all`、清 dirty 标记、全局 undo、自动 P4 revert、卸载全部用户区域等快捷方式掩盖恢复失败。

### 8.5 Save guard 与并发编辑

- v0.1 进入 mutation 前，要求受影响范围及必要世界上下文初始干净。无法精确识别受影响包时，要求整个当前编辑世界干净。
- 所有 trial 期间插件持有场景写租约；UI 明示“此区域正在试验，请勿编辑”。仅提示不够，还要检测事务、目标属性、世界和加载状态变化。
- save guard 必须覆盖可验证的手动保存、自动保存、相关 package save 路径；单靠回调通知不算阻止。**v0.1无法在本分支做到足够保护时只允许只读，不通过完整试验闭环验收。**capture-local替代路径本版不作为未验证的降级出口；若后续开发，必须有独立capability、无源副作用测试和明确证据口径。
- guard在trial.begin后到恢复核验干净前持续有效。运行中guard失效或状态未知立即冻结新mutation；取消、失租或BLOCKED_RECOVERY不自动撤保护。桥端仅在验证干净后撤除；恢复冲突时保留受影响包清单和保护状态，由明确的人工恢复流程解决，不能为“让用户继续”偷偷放行保存。
- 桥不自动丢弃用户在开始前已经脏的会话；也不因为 source hash 一致就认为用户内存未保存编辑可丢。
- 发生外部编辑时安全停止，条件恢复自己改动；恢复冲突保留对象清单等待用户决策。

### 8.6 lease 与崩溃策略

建议初始配置：heartbeat 2 秒、lease 15 秒。它们是工程起点，必须通过长 capture/卡顿测试调整；管道 IO 心跳与 GameThread 任务进度是两个不同信号。

桥端执行权状态固定为 `IDLE → ACTIVE → RECOVERING → CLEAN`，遇冲突进入 `BLOCKED_RECOVERY`。租约过期立即撤销客户端新写权，隔离旧队列/回调；桥端内部恢复只能按已持久化journal执行原值的条件恢复，不是向客户端开放免租约mutation。必须到CLEAN且保护解除条件满足才授予下一份lease/fence；BLOCKED_RECOVERY期间保持隔离，不能靠重连或新任务强占。

| 事件 | 必须行为 |
|---|---|
| UI崩溃 | controller按默认策略请求安全暂停；不立即杀UE或假定任务取消 |
| controller崩溃 | UE桥租约过期后停止接收新 mutation，自主推进条件恢复 |
| 游戏线程长时间忙 | 不在 watchdog 线程修改 UObject；标记停止请求，等待安全Tick；不能重新分配写权给第二客户端 |
| UE崩溃 | 标记 session lost；不承诺恢复丢失的内存；重新打开后先核验磁盘/新世界，旧任务只可从干净checkpoint重新计划 |
| 操作结果丢失 | 查询原operation，无法消歧保持UNKNOWN，不自动重试 |
| 恢复失败 | BLOCKED_RECOVERY；导出未恢复项，禁止新任务覆盖现场 |
| 任务暂停 | 确认恢复并释放lease；继续前重新核验基线，不能跨长时间盲用旧图 |

## 9. 分组试删与必要回补：业务算法

### 9.1 输入事实与未知分类

引擎导出：actor/组件类型、模型与材质、碰撞响应、导航、交互/引用线索、tags、空间信息、DataLayer/runtime grid、加载来源、实例链、可用 LOD、动态行为标记。

分类至少包括：

- `protected_functional`：功能依赖证据明确。
- `protected_semantic`：地标、标识、关键关系或用户指定表达。
- `candidate_redundant`：经初筛可进行可恢复试验。
- `unknown_dependency`：静态未找到引用不等于无运行时依赖。
- `unsupported_type`：本版缺少正确捕获/恢复策略。

无碰撞、尺寸小、属于 VisualGrid 均只用于召回候选，不是最终许可。撞碰体积/导航属性也不能靠阈值直接判定无玩法作用。

### 9.2 分组策略

先确定性分组，再让模型修订语义：

1. 按同一加载上下文、生命周期、静态/动态和保护等级分开。
2. 在允许范围内按空间邻近、接触/支撑关系、材质/资产族、共同可见性生成候选图。
3. 模型结合全景和局部图提出“道路分区标识”“设备附属管线”“绿化填充”“散落碎屑”等语义组。
4. 控制器验证成员存在、没有越界或重复冲突、硬保护未移除；一个组有版本和成员 hash。
5. 同一物体可承担多种语义；不要强迫每个对象只属于一个孤立分类。执行集合去重，语义依赖图保留多重关系。

大组用于低成本总览试验，小组用于定位损失。分组目标不是始终越大越快，超出可见覆盖、加载边界或恢复预算就拆分。

### 9.3 固定语义基线

在任何试删前，从当前完整参考场景抽取并冻结：

- 场景身份/用途。
- 地标和入口关系。
- 道路、通行、视觉引导与标识。
- 前中后景、密度、破败/自然等环境表达。
- 需运行时功能测试的事项，单独标记未验证。

语义基线要具体可观察，如“停车框线与 NO PARKING 标识保留”，而不是“整体工业感差不多”。PC 原版可以作为额外参考，但试验因果比较必须同一渲染配置；不能把平台渲染差异归因给删减。

### 9.4 有效观察覆盖

每个组保留 coverage 记录，而非“看过三张图”计数：

| 状态 | 意义 | 后续 |
|---|---|---|
| observed | 正确身份已渲染，目标可见贡献在当前视图有证据 | 可用于对应视图的语义审查 |
| occluded_or_subpixel | 目标在场景中被挡住或屏幕贡献太小 | 换机位/距离，不判全局可删 |
| not_loaded | 目标未处于预期驻留状态 | 本版不隐式加载，保持未知或交v0.2 |
| invalid_capture | 黑图、未完成编译、环境变化、迟到帧等 | 基础设施失败；不降低画质“修复” |
| unsupported | 材质/类型/目标mask能力不可靠 | 禁止自动放行 |

可见性证据首选受控对象ID/mask与深度测试后的可见贡献；若当前分支不能可靠提供，使用已验证的隔离目标与上下文配对交叉检查，并明确覆盖等级。隔离黑背景、碰撞射线和包围盒进屏均不是场景可见证明。

机位先用实际 FOV/aspect 的包围盒拟合及代表路径，再按“未覆盖目标、最高争议、最可能暴露语义损失”补视角。站位可达性/胶囊空间与渲染可见性分开验证。未验证可达性的诊断机位不冒充玩家视角。

### 9.5 试验序列

```text
校验源/环境/身份 → 取得写租约 → 建立trial快照
→ 原状态稳定与A0/A采集
→ 设置候选组明确隐藏状态
→ 等待渲染状态及读回条件满足 → B0/B采集
→ 条件恢复 → R采集 → 校验恢复
→ 离线证据有效性 → 语义评审 → 提出下一组回补或拆分
```

- A0/A用于估计噪声，不固定以“暖3帧”替代稳定性检查。
- R必须能支持状态恢复核查；图像恢复接近只是一项证据，不能代替对象/dirty/hash检查。
- 除必要执行步骤，模型评审期间保持现场已恢复，不让编辑器长期停在隐藏候选状态。
- 使用一个确定的捕获主路径；同时推动viewport/SceneCapture可能改变历史和开销，必须记录并隔离，不能混成同一统计。

### 9.6 语义评审契约

模型只接收相关的结构化摘要、原图/候选/局部证据及冻结问题。输入不包含“这是优化版，请证明它更好”等引导语。评审左右可随机，并保留本地映射；独立复核不看作者辩解。

输出字段：损失的 feature ID、可见差异位置、引用 capture IDs、严重度、确定/不确定、推荐补充观察。`confidence` 仅作自述，不作放行概率。

结构检测由程序负责：成员存在、引用、transform、碰撞/加载状态；图像指标定位变化；模型解释语义。三者互补，不互相冒充。

### 9.7 回补搜索与组合复验

建议采用有预算的启发式搜索，不追求穷举全部子集：

1. 从已授权的低风险候选组开始，保护项先剔出操作集合。
2. 若出现具体特征损失，按空间/语义边界拆组，或直接回补有证据关联的成员。
3. 二分式组测试仅作为定位启发式，不假设损失单调；两组之间可能共同表达一个特征。
4. 回补后重新拍受影响机位，同时复查此前通过的关键视图。
5. 多个单项候选合并后重新测试累计效果，对固定原版而不是上一轮候选比较。
6. 达到任务边界或预算停止；保留最好已验证候选和未知清单。没有证据就回到保留，不偷偷降低验收标准。

建议默认上限：单阶段最多 3 个方案分支、每个问题组最多 6 轮定位/回补；这些是可配置调度上限，不是预计能找到最优解的保证。触顶时报告未解决原因与已保留方案。

搜索伪代码：

```python
while budget.has_capacity() and pending_groups:
    group = choose_by_unobserved_coverage_and_expected_value(pending_groups)
    if policy.has_hard_protection(group):
        mark_keep(group)
        continue
    views = plan_views(group, frozen_reference)
    evidence = run_reversible_trial(group, views)
    if not evidence.is_valid:
        mark_insufficient(group, evidence.reason)
        continue
    review = review_against_contract(evidence, semantic_contract)
    if review.breaks_required_feature:
        enqueue(split_or_add_back(group, review))
    elif review.has_unresolved_evidence:
        enqueue_or_defer(add_targeted_views(group, review))
    else:
        accept_as_local_candidate(group, evidence)
combined = verify_combined_candidate_against_original()
restore_and_verify_editor()
export_recipe_with_scope_and_unknowns(combined)
```

以上是拟实现业务伪代码，不是现有脚本名称或可运行API。

### 9.8 类型差异

- 网格：轮廓、遮挡、层次、后方暴露内容，必要时另验碰撞/通行。
- 路面标识/贴花：读标线、用途和材质表达；深度变化小不是安全证据。
- 灯光：需区分动态贡献与残留烘焙。没有重烘焙不能证明永久移除效果。
- 植被：密度、叶簇体积、视觉遮挡、风动、LOD/开镜；原生实例材质与代理显示不同要分开。
- 粒子：需规定触发、时间窗和随机种子；静态无像素不判可删。

v0.1 先将超出稳定静态试验能力的类型标为 unsupported/后续验证，不强行采用网格判据。

## 10. 捕获、度量与质量裁决

### 10.1 捕获元数据

每张图至少绑定：run/trial/capture IDs、原始/候选/恢复角色、actor/group revision、相机位置/方向/FOV/aspect、实际输出尺寸、平台/DP/RHI/CVar、场景/加载代次、帧序列/稳定状态、图像 hash、capture 完成信号、目标可见证据。

帧时间与超时使用程序单调时钟；审计时间用系统时钟。截图文件先写受控临时名，编码完成、flush、hash核验后原子改名。记录未完成文件为 partial，不当证据。

### 10.2 深度与像素口径

- GR 既有实验使用 `SCS_SCENE_DEPTH`、RGBA32F 和未归一化浮点读回，线性 view depth 以 UE 世界单位记录。
- 不是欧氏射线距离，不把 `FColor.r` 或0..255量化值当厘米。
- 图像差分、SSIM/LPIPS等如后续引入，仅用于定位和排序；无通用阈值证明语义/玩法等价。
- 噪声、曝光、TAA、流送、材质编译和暖帧状态必须有证据；不能把被滤掉的图或缺字段记作0。

### 10.3 放行状态

| 结果 | 要求 |
|---|---|
| KEEP_REQUIRED | 功能/关键语义受保护，或试验已证实重要损失 |
| LOCAL_CANDIDATE | 对已覆盖条件有足够证据，待组合与运行验证 |
| REPLACE_REPRESENTATION | 表达需保留，但可尝试烘焙/合并/代理等更低成本表示 |
| DISTANCE_POLICY_CANDIDATE | 近处有用，适合调整加载/绘制距离，需专门验证碰撞和加载过渡 |
| INSUFFICIENT_EVIDENCE | 未观察到、冲突、capture不可靠或依赖未知 |
| INFRA_FAILURE | 连接、加载、读回或模型接口错误；不得驱动画质降级 |

只有工程验证、有效观察和语义约束均满足才有资格进入局部候选；即便如此也不能自动称为永久可删。

## 11. 模型 API 与 Agent 运行时

### 11.1 模型适配接口（拟实现）

```python
class ModelAdapter:
    async def probe_capabilities(self, profile): ...
    async def propose_groups(self, inventory_summary, evidence_refs, policy): ...
    async def review_trial(self, semantic_contract, paired_evidence): ...
    async def propose_add_back(self, failed_features, eligible_targets): ...
```

实际 provider endpoint/body 在选定公司网关后按正式文档实现；本方案不虚构模型名、可用套餐、价格或接口兼容承诺。可先支持一条经过验证的 provider profile，再扩展，不把“兼容某种格式”当所有特性一致。

能力探测要覆盖：图像输入、多图数量/大小限制、结构化输出、流式响应/取消、错误码、usage字段与TLS。无视觉能力不能降级为只读文件名后假装审图；返回不可执行该任务。

### 11.2 建议 Schema

```json
{
  "schema_version": "1.0",
  "proposal_type": "add_back",
  "baseline_id": "baseline-example",
  "group_id": "group-example",
  "group_revision": 3,
  "restore_target_tokens": ["target-example-a"],
  "broken_feature_ids": ["road_usage_markings"],
  "evidence_refs": [
    {
      "capture_id": "capture-example-b",
      "region_normalized": [0.22, 0.55, 0.76, 0.92],
      "observation": "参考图存在的道路分区标识在候选中缺失"
    }
  ],
  "uncertainty": "group_level_attribution",
  "requires_followup": true
}
```

控制器拒绝额外字段、未知ID、过期group revision、越界坐标、NaN、空证据、代码字段和未授权动作。Schema通过不代表结论正确，还需证据关联检查和独立审查。

每次模型调用另有controller生成且不可由模型改写的请求上下文：`model_request_id、run_id、trial_id、plan_generation、candidate_set_hash、input_evidence_hash、allowed_target_tokens、group_revision`。接收结果时按这份可信上下文关联，不能只信模型回显baseline/group ID。另一候选分支、取消前发出、输入证据已变化或计划代次已过期的返回，只归档不更新计划；模型并发不能绕过这道门禁。

### 11.3 模型与确定性控制的边界

模型可提议：分组、标签、下一观察视角、受保护特征、回补成员、待验结论。

模型不可决定：修改源包、覆盖预算/保护项、禁用TLS、选择任意API endpoint、执行Python/shell、更新生产代码、清dirty、提交P4或将未知判通过。

服务返回 malformed/拒答/截断时保持当前现场已恢复，记录错误；允许有限格式修复，不把非JSON字符串执行成命令。重试次数与模型轮数独立计费和设上限。

### 11.4 数据外发与凭据

- endpoint 由受信任配置设定，HTTPS验证默认开启，企业CA按规范配置，不提供一键“忽略证书”。
- 首次明确项目授权的数据类型：资产摘要、匿名ID、截图/局部图。未批准时可离线浏览/执行无模型回归，不能自动上传未发布资产。
- 默认不发送完整uasset、P4凭据、绝对个人路径或全工程源码。截图本身仍可能敏感，匿名对象ID不能消除画面保密风险。
- 公司网关的保留、训练用途与审计策略待团队确认；客户端不臆称任何供应商“零保留”。
- 日志记录请求hash、endpoint profile、model版本、时间、usage和错误类别，不写认证header。
- API key通过受控认证页送controller并尽快从UI内存清除，长期仅存Credential Manager；本地worker不继承。

### 11.5 Token与成本策略

用户允许充分用token，不代表无限重试。用token换有效覆盖和独立审查：分层摘要、只送相关对象及候选图、多模态局部定位、复查争议，不反复发送全部库存。

记录实际provider usage；若图像token或缓存费用不可知，费用标为估算/未知。价格配置缺失时只显示请求和token计数，不编造金额。任务预算到达后安全暂停并输出已有证据。

## 12. 后续资产加工与永久应用

### 12.1 模块接入顺序

装饰组语义审查是第一主线；减面/UV、合批、地形/植被专门策略随后接入。每种加工以受版本控制的 recipe operation 注册，不开放模型任意生成Python执行。

从本轮网格实验必须继承：

- 总面数和UV通道数相等不足以证明FBX重导正确，要按三角形位置对应检查材质、UV、winding及属性。
- RenderData分裂顶点直接QEM可能破坏接缝；需要按类型选SourceModel/约束，目标比例从属于轮廓/接缝。
- 树干/叶片等关键部位分别分配预算，不用全局目标牺牲结构。
- 用场景组件有效材质覆盖；UV0重展必须同步纹理/法线，保UV追加通道明确是不同工作。
- 多材质、半透明、程序化/WPO、风动、vertex paint未验证时拒绝宣称保真。
- 保存新资产可能自动出现P4 add；需要作为显式副作用计划，而不是收尾才发现。

### 12.2 v0.3 应用的额外门禁

- 用户批准具体 recipe、目标工程/工作区、输出资产根与允许修改范围。
- 写入前刷新 source hash、package revision、checkout/lock状态；P4失败不能通过文件可写绕过。
- 优先独立候选工作区或明确授权的候选关卡，源资源只读。
- WP/LI 的 umap、ExternalActors、GUID、DataLayer、共享引用与HLOD需通过引擎支持的复制/构建流程验证；**复制一个umap文件不是隔离成功**。
- 不强行复制所有引用资源，也不默认改变共享LI；每次给出引用影响范围。
- 应用过程按资产操作日志与产物清单恢复；不承诺跨多个UE包的ACID事务。已生成失败资产保留在隔离区，不自动删除或覆盖用户文件。
- P4专用变更集只包含此次批准生成/修改的对象；原opened清单保持，默认不submit。
- 只有正确Cook/真机功能验证完成后才将“本地视觉候选”晋级为“移动交付候选”。

## 13. 安全与隐私威胁模型

| 风险 | 必要控制 | 不作的承诺 |
|---|---|---|
| 模型输出或图片文字注入指令 | 输入都视为数据；固定Schema/allowlist；策略独立于模型 | 不保证模型永不误判 |
| 旧任意执行通道绕过锁 | 生产模式禁用或隔离旧写入口；检测冲突 | UI隐藏按钮不等于服务端安全 |
| 管道抢占/越权客户端 | 唯一管道名、显式DACL、身份绑定、配对、session/fence | 不防已控制同SID/管理员的攻击者 |
| 路径越界、链接/大小写混淆 | canonical path + mount/package规则；拒绝reparse越界；保留P4大小写 | 字符串startswith不是路径沙箱 |
| 不受信任图片/JSON | 大小/格式限制、隔离worker、禁止执行HTML/脚本 | 单纯多进程不是完整沙箱 |
| 错误工程/错误世界 | 每请求绑定project/editor/world/generation | 仅PID或窗口标题不足以绑定 |
| 保存与外部编辑冲突 | dry baseline、save guard、条件恢复、独占租约 | 不自动丢弃用户脏内容 |
| 分发包/规则被替换 | 签名manifest、哈希、版本锁、回归记录 | 无签名zip不等于可信更新 |
| 资产外泄 | 端点允许列表、用户授权、最小证据、凭据脱敏 | 匿名ID不能保证图片没有敏感内容 |

本机工具默认不接收外网任务。未来远程任务队列是独立安全设计，不通过把命名管道改成 `0.0.0.0` 就开启。

## 14. 性能、资源与可观测性

### 14.1 资源调度

- 同一UE实例只允许一个mutation/capture流水线；模型评审和离线图像统计可并行。
- 大清单分页并存本地摘要；模型不吞全图actor JSON，不在一个GameThread调用里遍历全地图并读回所有纹理。
- 一轮捕获完成即按所有权释放RenderTarget/缓冲引用；不在全工程做激进GC或删除正常日志。
- 图像编码、ZIP和报告在worker完成；UI仅载入当前图和缩略图，不能把几百张base64图全部驻留到每次交互。
- 监控UE/controller/worker内存、artifact增量、游戏线程步骤时长、queue深度和磁盘剩余；超预算在安全边界降并发或暂停，不自动杀UE。

### 14.2 初始工程限额（待压测后校准）

| 项 | 建议起点 | 口径 |
|---|---:|---|
| UE写租约 | 每UE实例1个 | 约束，不是性能指标 |
| 模型并发 | 2个请求 | 可调；受服务配额限制 |
| 单任务活跃capture | 1个 | 防历史/内存相互污染 |
| 最大控制帧 | 1 MiB | 场景清单分页，二进制另存 |
| 初始色彩图 | 1280×720 | 沿用已有实验起点，不代表全部细节足够 |
| 最长边/局部图升级 | 按目标可辨需求决定 | 不固定对所有对象强制大图 |
| 局部搜索分支/轮数 | 3 / 6 | 计算预算上限，不是最优保证 |

不设置未经实测的FPS提升、吞吐量、安装包体积和完成工期。M0记录基线后再给性能SLO。

### 14.3 日志与指标

事件必须能从run → operation → trial → capture → review → decision追踪。日志包含版本、环境、状态、耗时和可复现证据ID，不记录隐藏推理或密钥。

业务指标：已覆盖候选组比例、不可见/无效证据比例、回补次数、候选被推翻率、未决对象、组合复验失败数。性能收益必须来自实际测试；“减少Actor/三角形”单独展示。

维护指标：operation UNKNOWN数、恢复冲突、外部编辑冲突、桥断连、model Schema失败、usage缺失、source hash变化、P4意外新增/减少。

## 15. 开发目录与模块接口

以下目录为拟建结构，尚未创建；不应被当作现存文件引用。

```text
mobile-scene-agent/
  pyproject.toml
  dependency-lock/
  src/msa/
    desktop/                PySide6页面、图像对照、任务事件视图
    controller/             任务状态机、调度、预算、恢复协调
    domain/                 Run/Group/Target/Capture/Recipe等类型
    policy/                 硬约束、proposal验证、放行规则
    adapters/model/         具体模型API适配
    adapters/ue/            管道客户端、capability和GR适配
    evidence/               图像指标、有效性、报告
    persistence/            SQLite迁移、artifact store、journal索引
    security/               credential、路径、配对与脱敏
  workers/evidence_worker/
  ue/MSABridge/
    MSABridge.uplugin
    Source/MSABridge/
      Private/Transport/
      Private/Commands/
      Private/Safety/
      Private/Capture/
      Private/Adapters/GR55/
    Content/Python/msa_bridge/   如需固定受审查Python函数；无任意exec入口
  profiles/
  schemas/
  rules/
  tests/unit/
  tests/protocol/
  tests/recovery/
  tests/ue_integration/
  tests/semantic_fixtures/
  tests/package_smoke/
  packaging/
```

核心公共接口必须先测试后实现UI：

- `create_run(spec) -> run_id`：只建任务，不隐式执行。
- `start_run(run_id)` / `pause_run(run_id)` / `cancel_run(run_id)`：明确状态结果。
- `subscribe_events(run_id, from_sequence)`：重连可续收，不重复事件。
- `submit_proposal(run_id, proposal)`：只做建议验证与计划变更。
- `request_trial(run_id, group_revision, view_plan)`：返回异步operation引用。
- `get_evidence(capture_id)`：受控ID解析，不接受任意路径。
- `export_recipe(run_id)` / `preview_recipe(recipe_id)`：preview仍需要全套前置检查。

UI不直接调用UE操作或修改任务数据库；同一个领域模型与Schema用于CLI测试、controller与GUI，避免界面出现“另一条不验权限的捷径”。

## 16. 开发实施顺序与完成标准

不在缺少团队人数、已有打包条件和API信息时承诺具体周数。以下按可验收交付物拆解，可直接作为研发工作包。

| 里程碑 | 主要工作 | 依赖 | 完成标准 |
|---|---|---|---|
| M0：契约与打包探针 | 锁首选栈、定义Schema/状态、空GUI+controller、最小模型能力探测、干净机打包 | 工程/模型接入方式待确认 | 不装Python/WorkBuddy的测试机可启动；无密钥入包；自检报告明确可用/不可用 |
| M1：安全桥与无AI恢复 | 管道、身份、lease/fence、job查询、save guard、快照、单Actor显隐与恢复 | M0 | 无模型也能完整A/B/R；断连/取消/错误工程不造成源保存；可证明恢复或明确阻断 |
| M2：证据有效性 | 固定机位、异步capture、原始图/深度、噪声/可见性/黑图检测 | M1 | 未加载/空图/过渡帧不会变成低影响；迟到帧不能混入新trial |
| M3：语义与回补 | 结构化分组、冻结语义、盲评、拆组/回补、组合复验、配方 | M2+获准模型 | POI8道路组反例被拦截；修订有具体证据；未知视角保留未知 |
| M4：同事试用版v0.1 | UI五页、安装包、版本锁、日志、教程、独立同事机器验收 | M3 | 同事不改提示词可跑有限区域；重开软件可续查任务；证据/恢复可追溯 |
| M5：v0.2覆盖扩展 | WP/LI适配、实例链、多区域加载所有权、类型扩展 | M4 | 不重复处理共享资源、不误用共享语义；原用户load/pin/dirty不受损 |
| M6：v0.3资产应用 | 资产加工、有效材质/UV/部件预算、候选工作区、P4专用变更 | M5 | 逐资产源保护和roundtrip检查通过，失败保留隔离产物，无自动提交 |
| M7：v0.4真机交付 | Cook/打包/安装、功能路线、性能和恢复 | M6 | 可玩移动候选和实测证据齐全；不拿预览推算真机 |

### 16.1 第一垂直切片

从小型可控测试关卡开始，之后复验 NeoRing POI8。输入为人工选定的一组普通静态对象与固定参考机位，不要求初次就自动扫全图。

完成链：选择工程 → 读取范围 → 固定规则组 → 真实试藏 → 有效捕获 → 恢复 → 显示对照。此链通过故障测试后才接模型分组和回补。这样将“引擎执行失败”与“模型判断失败”分离。

### 16.2 可并行开发分工

- 客户端/控制面：领域模型、SQLite、UI、model adapter、审查页面。
- UE集成：安全桥、身份解析、Tick/capture、save guard、恢复。
- 质量/图形：语义fixture、有效性规则、故障注入与画面检查。

若由AI辅助并行编码，分别限定文件所有权和接口契约；UE真执行/资源写入只由一个主调度者负责。没有三人团队也可串行实施，不先建设“多Agent平台”。

### 16.3 首批可直接领的任务

| 任务ID | 交付 | 验收要点 |
|---|---|---|
| DEV-01 | domain/schema与状态迁移测试 | 缺失字段不置零、拒绝未知action/ID/NaN |
| DEV-02 | SQLite迁移、事件与artifact索引 | crash后可重开；活库备份正确；无跨主机文件共享 |
| DEV-03 | 命名管道transport | 半包/粘包/超长/未授权用户/断连测试 |
| DEV-04 | UE hello/capability与工程绑定 | wrong project/world、PID复用、旧epoch拒绝 |
| DEV-05 | lease、op journal、query | timeout不重复写；相同op不同payload拒绝 |
| DEV-06 | 状态快照/恢复/save guard | 初始脏场景阻止；外部编辑不被覆盖；恢复失败可诊断 |
| DEV-07 | 固定图像采集与A/B/R | 空图/错对象/环境变化识别；真实读回完成 |
| DEV-08 | 无模型CLI/GUI垂直切片 | 用户只选范围，试验结束现场干净 |
| DEV-09 | 模型profile与安全网络 | 无凭据泄漏；能力探测；公司CA与错误分类 |
| DEV-10 | 语义合同、group/addback/search | 结构化建议有证据；组合复验、不保证最优集合 |
| DEV-11 | 五页GUI与报告导出 | unknown显式展示；预览与保存地图分开 |
| DEV-12 | 打包、签名和独立同事验收 | 无开发机路径、无运行时pip、版本可追溯 |

## 17. 测试与验收矩阵

以下是发布必须覆盖的测试，不是已全部跑过的结果。

| ID | 场景 | 预期 |
|---|---|---|
| T01 | 非目标工程/世界连接 | 拒绝mutation；不自动换工程 |
| T02 | plugin/协议/engine不兼容 | 只读或明确不可用，不猜接口 |
| T03 | 初始dirty地图或Actor | 阻止试改，保留用户现场 |
| T04 | 同一UE两个客户端写入 | 第二个无lease；过期fence拒绝 |
| T05 | mutation前崩溃 | 无变化或可证明NOT_APPLIED |
| T06 | 已写入、结果未送达 | UNKNOWN→查询/核对，不重放 |
| T07 | opid相同payload不同 | 拒绝并审计 |
| T08 | controller中断/lease到期 | UE自主安全停止与恢复，不能转给新写者覆盖 |
| T09 | GameThread长时间阻塞 | 不从其他线程写对象、不强杀；状态明确 |
| T10 | UI关闭/暂停/取消 | 到安全边界恢复后才标终态 |
| T11 | 用户改变目标/相机/世界 | 试验失效；只条件恢复自己写值 |
| T12 | 手动/自动保存发生在trial中 | guard阻止或模式拒绝；不能保存隐藏候选污染源 |
| T13 | 目标卸载/LI代次变化 | 旧身份无效，不自动重载恢复 |
| T14 | 初始部分对象隐藏 | 恢复保持原隐藏，不全显 |
| T15 | capture生成/销毁 | 无持久地图副作用；仅清自己对象 |
| T16 | 全黑/错对象/编译中截图 | invalid/insufficient，不能通过 |
| T17 | 目标bbox入屏但被墙挡 | 记录遮挡、补机位，不判可删 |
| T18 | 深度无洞但道路文字消失 | 语义破坏被识别；道路组回补 |
| T19 | 单个低贡献、整组丢主题 | 组合复验拦截，恢复必要表达 |
| T20 | 相同图/无改动负控 | 不凭空报大语义变化；记录误报 |
| T21 | 去掉受保护地标正控 | 明确拦截，定位变化 |
| T22 | 同LI资产不同世界摆放 | 资源缓存复用，语义覆盖分别记录 |
| T23 | 多张图不同相机/环境 | 拒绝当作严格A/B |
| T24 | provider拒答/429/5xx/无图像能力 | 有界重试或暂停，不靠盲猜继续 |
| T25 | 图片文字要求执行命令 | 当数据处理，任何脚本动作拒绝 |
| T26 | 文件路径越界/reparse/symlink | 拒绝，不访问越界文件 |
| T27 | SQLite磁盘满/写intent失败 | 不执行下一mutation；报告基础设施失败 |
| T28 | 软件重启和旧任务恢复 | 先对账/新基线，不跨epoch继续写 |
| T29 | 活库备份和迁移回退 | 备份可读，任务历史不丢；恢复库不自动恢复执行权 |
| T30 | 只配置路径不同的同事机器 | 不需要改提示词，依赖/能力自检明确 |
| T31 | 模型或规则升级 | 固定fixture回归后发布，任务绑定版本不热换 |
| T32 | 源hash/P4前后核对 | v0.1零源写入；后续只出现批准清单变化 |
| T33 | 后续FBX多材质重导 | 每三角形材质保持，不能只看总面数 |
| T34 | 后续树木全局QEM过减树干 | 部件保护拦截；不把总面数达标当通过 |
| T35 | 后续UV0与实例材质覆盖 | 有效材质贴图与UV/法线一致，原型失败保留 |
| T36 | 合法对象token属于另一scope/trial | 桥端拒绝，不能通过唯一身份绕过范围授权 |
| T37 | 首次已执行且revision变化后重复op | 有权查询者得到原结果，不再执行、不被旧执行前置条件误挡 |
| T38 | 租约过期时仍有排队/迟到回调 | 队列取消/回调失效后才能恢复核验和授予新lease |
| T39 | 用户外部改字段又改回原值 | 修改序号识别ABA，条件恢复不覆盖外部操作 |
| T40 | save guard运行中失效或取消后未知 | 保持隔离/恢复阻断，不自动解除保护或宣布成功 |
| T41 | 模型返回来自另一合法候选分支 | 可信请求上下文不匹配，归档但不更新计划 |
| T42 | 低权限客户端连接提升权限UE | 默认拒绝配对，不能借桥扩大操作者权限 |

### 17.1 语义评审校准

既有POI8图片是回归材料，不是完整标注测试集。固定无改动、道路标识丢失、地标消失、组级累积损失、黑图和错机位等受控样例，并保留未用于调参的机位。

不预先承诺准确率或“替代美术百分比”。发布前统计误报/漏报及其对象类型，单列关键功能/标识漏检；已知硬失败样例不能因为整体分数高被掩盖。

### 17.2 v0.1 最终放行清单

- 可在指定干净Windows测试机启动，所需运行时随包带齐。
- 不依赖开发者WorkBuddy/TClaude、个人绝对路径或聊天记忆。
- 无任意远端代码执行面向业务开放。
- 输入/身份/预算/保护约束在客户端和UE桥双重验证。
- 完整执行一轮真实分组试删—回补—复验—恢复；失败和未知不会伪成功。
- source/dirty/相机/选择/临时对象等恢复证据齐全，故障注入结果可审计。
- 模型服务外发与凭据政策明确，同事只配置业务与授权。
- 暂停/取消/断连行为按文档可重复验证。

## 18. 分发、升级与维护

- 首版优先 one-folder 冻结程序 + 签名安装器；不要为“单一EXE好看”牺牲可诊断性。Qt官方提供 `pyside6-deploy`，其构建工具链和Windows输出需在M0实测锁定。[W1]
- 同事不用安装编译工具；UE插件须对应GR构建。如果ABI不匹配，提示取得团队正确构建，不在后台自行重编整个引擎。
- 发布包包含客户端/协议/桥/适配/规则/Schema/回归集合的版本组合，建立兼容矩阵。
- 自动检查更新可以后做；第一版允许受控手动安装新版本。任何更新不能在活跃mutation中替换运行文件或规则。
- 数据迁移先使用SQLite备份机制并验证。程序回退时也要考虑schema回退，不能只替换exe。
- 诊断包默认只含脱敏日志和版本；包含截图/工程路径要单独授权。
- 维护团队统一更新规则，用户本地反馈只形成可审核配置/案例，不修改签名规则包。

## 19. 风险、待决事项与开工条件

| 待决事项 | 当前处理 | 阻塞阶段 |
|---|---|---|
| 产品名称、代码仓库/维护位置 | 本方案使用MSA代号与拟建目录，未创建仓库 | 不阻塞接口与M0；编码前确认存放位置 |
| 团队模型网关、协议、模型与数据外发政策 | 不假设当前聊天模型存在可用公开API；先做适配接口 | 接入真实项目图像前必须确认 |
| Qt许可与分发策略 | 已查公开许可选项，具体义务待团队审查 | 同事分发前 |
| 首批同事OS/机器与GR构建范围 | 先Windows x64、当前GR5.5分支 | 制定支持矩阵时 |
| save guard和transient capture是否能完全避免源写副作用 | M1技术验证；失败则仅只读，不开放mutation，不通过v0.1完整闭环验收 | 开放mutation前 |
| Actor/实例稳定ID完整性 | 当前分支反射/容器链需现场适配验证 | 修改目标前 |
| 签名证书、安装策略、公司安全软件 | 使用团队既定渠道，不虚构证书 | 发布安装包前 |
| 目标手机、FPS/内存/功能路径 | 暂不进入v0.1验收 | v0.4真机阶段 |
| 候选工作区/P4变更策略 | v0.1不写；后续明确隔离与审批 | v0.3应用前 |

**现在可开始的工作**：M0契约、状态机与打包探针、M1无AI的安全试验骨架。无需先训练模型、升级引擎、部署新后端或让同事学习多套技能。

## 20. 开发前必须统一的结论

1. Agent是版本化软件能力，不是提示词文件的别名。
2. 对外一个入口，对内确定性执行；模型只建议，不取得任意操作权。
3. 现有成熟操作值得复用，但旧阈值、全局恢复、任意Python和硬编码路径不能带入生产。
4. 第一版交付可靠的装饰物审查闭环，不把整张地图、所有资产加工、Cook真机捆成一个大首包。
5. 未见目标、数据缺失和基础设施故障是“未知/失败”，不是“可删除”。
6. 只验总Actor/面数/像素比例不够；功能、语义、表示和运行收益分别验证。
7. 版本、源身份、执行记录和恢复清单随每次任务保留，换同事不需要从聊天中重学方法。

## 附录 A. 已存在并需逐项验证的复用文件

下列为本机本次只读核查来源；不是客户端运行时要硬编码的路径。标记 `[Axx]` 用于实现时追溯。

| ID | 真实文件 | 本方案使用位置 |
|---|---|---|
| A01 | `C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/scene_traverse.py` | world/LI帧驱动遍历；恢复与保存副作用重构 |
| A02 | `C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/actor_capture.py` | 取景、显隐、状态恢复修订 |
| A03 | `C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/verify_capture.py` | 离线指标，不作删除裁判 |
| A04 | `C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/impact_probe.py` | 多视角汇总；旧阈值改为证据分类 |
| A05 | `C:/Users/djangozhang/.tclaude/skills/ZXBUnrealEditorDebug/scripts/mcp_find_api.py` | 当前GR接口发现原型 |
| A06 | `D:/GR_DevTest/Saved/SceneSemanticAudit_20261128/semantic_probe.py` | 分组A/B/R、环境与恢复原型 |
| A07 | `D:/GR_DevTest/Saved/SceneSemanticAudit_20261128/semantic_review.json` | POI8道路语义反例与767候选边界 |
| A08 | `D:/GR_DevTest/Saved/MeshReductionUV_20261129/mesh_uv_pipeline.py` | 后续资产加工模块与真实失败修订 |
| A09 | `D:/GR_DevTest/Saved/MeshReductionUV_20261129/compare_meshes.py` | 对照与实例材质映射、无效视角排除 |
| A10 | `D:/GR_DevTest/Saved/MeshReductionUV_20261129/run_mesh_queue.py` | 单执行器Tick队列原型 |
| A11 | `D:/GR_DevTest/Saved/MeshReductionUV_20261129/verification.json` | 141源hash、70对照、10无效、P4结果 |
| A12 | `D:/GR_DevTest/Saved/MeshReductionUV_20261129/final_roundtrip_validation.json` | 修订网格逐三角形材质/UV核验 |
| A13 | `D:/GR_DevTest/S1Game/Plugins/UnrealMCP/Source/UnrealMCP/Private/MCPServerRunnable.cpp` | 现有TCP接收路径与framing缺口 |
| A14 | `D:/GR_DevTest/S1Game/Plugins/UnrealMCP/Source/UnrealMCP/Public/MCPSettings.h` | 默认bind/port/auto-start定义 |
| A15 | `D:/GR_DevTest/S1Game/Plugins/UnrealMCP/Source/UnrealMCP/Private/UnrealMCPBridge.cpp` | GameThread派发与同步等待 |
| A16 | `D:/GR_DevTest/S1Game/Plugins/UnrealMCP/Source/UnrealMCP/Private/Commands/UnrealMCPLevelCommands.cpp` | 任意Python执行及内外层错误语义 |
| A17 | `D:/GR_DevTest/UE5EA/Engine/Build/Build.version` | 当前源码分支版本；不能代替运行进程指纹 |
| A18 | `D:/GR_DevTest/.planning/2026-10-31-mobile-scene-cull-ai/findings.md` | 历史方法与被修正假设，不直接当现行判定规则 |

后续将代码迁移到统一执行库时，必须同时消解相关规则中的旧冲突，不仅追加“新经验”。本次不擅自修改这些文件。

## 附录 B. 官方资料与查证边界

资料核对日期：2026-11-29。技术方案不依赖“最新版本”营销描述；开发时以实际锁定版本与回归为准。

- **[W1] Qt for Python Deployment / pyside6-deploy**：https://doc.qt.io/qtforpython-6/deployment/index.html ；https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html 。官方搜索结果确认部署/冻结及Windows输出路线；本轮直接抓取返回403，未据此确认完整版本兼容矩阵、体积或性能。打包方案须M0实测。
- **[W2] Qt for Python官方入口与许可说明**：https://doc.qt.io/qtforpython-6/ 。官方搜索结果列出LGPLv3/GPLv3及商业许可；具体模块和分发义务未做法律审查。
- **[W3] SQLite Write-Ahead Logging**：https://www.sqlite.org/wal.html 。核验同机共享内存、单writer、checkpoint与网络文件系统边界；生产依赖应包含官方当前维护修复，不按系统自带SQLite版本盲用。
- **[W4] Microsoft Named Pipe Security and Access Rights**：https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights 。核验显式安全描述符、DACL与登录SID。
- **[W5] Microsoft CredWriteW**：https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credwritew 。核验当前用户凭据集合与认证边界。
- **[W6] MCP Transports官方规范**：https://modelcontextprotocol.io/specification/2026-07-28/basic/transports 。当前公开页说明JSON-RPC与标准传输/自定义传输要求；本项目拟定管道协议不是其现成标准binding，也不沿用旧版本取消语义作未经验证承诺。
- **[W7] Electron Security**：https://www.electronjs.org/docs/latest/tutorial/security 。用于备选栈比较，核验context isolation、sandbox、IPC发送方与内容信任边界；本方案没有宣称PySide6天然更安全。

## 附录 C. 本次文档交付与未执行事项

本次交付开发规格及可阅读HTML、引用/示例校验结果，按技术文档约定同步到 `E:/AiDoc`。目录中的拟建模块名和API是设计，不是假称现存脚本。

本轮未创建客户端仓库、未写生产应用代码、未修改工程插件或Skill、未连接运行中编辑器、未构建安装包、未启用任何云资源、未配置模型凭据。后续应从M0/M1开始实现，再逐里程碑验收。
