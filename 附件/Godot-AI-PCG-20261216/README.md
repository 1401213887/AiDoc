# Godot 4 场景生成对照样例

从 **Preview/project.godot** 启动。Windows 测试基线为 Godot 4.8 beta 自编译版，Vulkan Forward+。预览只需要 Godot。其余目录用于查看和重建数据。

## 直接看场景

用 Godot 导入 Preview 下的工程后运行主场景，或在本文件所在目录执行下列 PowerShell 命令。无需先打开源码工程。

~~~powershell
$godot = 'F:/godot/bin/godot.windows.editor.x86_64.console.exe'
& $godot --path ./Preview
~~~

- 1 和 3 分别显示 TopoTopo 松林的近景和总览。预览使用种子 37 的展开版 GLB，便于免插件加载。该图没有角色、碰撞和导航。
- 2 和 4 分别显示 KILN 山谷的近景和总览。地形有碰撞，植被按 MultiMesh 分组。两张图共用 KILN 的光照预设和预览雾效。预览把山谷地形网格可见范围的切换余量设为 0，源场景保留默认值。
- 右键拖动转向，WASD 移动，Q/E 下降和上升，Shift 加速，H 隐藏说明。自由镜头没有物理阻挡。Views 保存四个预设机位的实机截图。

## 复核数据

在上一步设置 $godot 之后执行。第一行加载 KILN 的输出并做 25 次物理查询。第二行在普通进程内注册 TopoTopo 导入扩展、执行后处理并重新实例化。原生编辑器版复测时曾在输出结果后异常退出，因此随包的 instances_check.gd 仅将插件后处理的基类换成 RefCounted，移除 @tool，保留原方法体。原脚本及首次编辑器运行记录一并保留。第二个工程仅供脚本测试，不要把它当成常规导入的预览工程。

~~~powershell
& $godot --headless --path ./Preview --script res://verify_kiln.gd --quit-after 24
& $godot --headless --path ./Graphs --script res://glb_check.gd --quit-after 10
~~~

用输出里的 VALLEY、MEADOW、RAYS、POST_PLUGIN、REOPEN 核对 Checks/Evidence/summary.txt。完整记录包括本机日志目录、证书、编辑器缓存等报错。native.log 为不加载扩展的 packed 对照，预期报错 43。成功路径没有依赖编辑器缓存写入。

Terrain3D 检查另放在 Checks/Terrain。该目录不含原生二进制。在本机有同版插件时，先把 F:/Terrain3D/project/addons/terrain_3d 整个目录复制到 Checks/Terrain/addons/terrain_3d，打开一次该检查工程让编辑器注册扩展。也能使用官方 v1.1.0-stable 发布包。检查脚本针对原始种子 37 和 128 × 128 个采样点，不能当通用导入插件。运行三帧后读取资产计数，纯 headless 模式以区域记录数为准。

~~~powershell
& $godot --path ./Checks/Terrain --script res://check.gd --quit-after 36
~~~

## 调整 AI 生成的节点图

主图在 Graphs/pines/graphs/main.json。改变 vars.seed_id、vars.trees 或 vars.road_width 后，在样例包根目录使用 Node.js 22.18+。以下命令会更新 Graphs 内的生成文件。MCP 服务供代理按需连接，预览与重建可以完全分开。

~~~powershell
npx --yes topotopo@0.5.3 cook ./Graphs/pines --for godot --instancing packed --force --no-cache
npx --yes topotopo@0.5.3 ./Graphs/pines/graphs/main.json --node plant --export ./Graphs/land.r16
~~~

如需让 AI 通过标准输入输出编辑图，MCP 客户端的命令设为 npx，参数依次为 --yes、topotopo@0.5.3、mcp、--package、Graphs/pines 的绝对路径。首次只让代理修改一个参数，检查 git diff，确认没有替换美术资产或移动已锁定的地标。手工覆盖层属于报告建议，当前样例未实现。

默认 packed 产物在 Graphs/pines/outputs/pines/pines.glb。若要更新无插件预览，改用 --instancing expand 重新生成并把展开版 GLB 拷到 Preview/pines.glb。保留原始文件可恢复种子 37。Checks/Terrain/data 单独保存了测试时的 packed GLB、R16、侧车 JSON 和原始图。

## 重建 KILN

使用 Python 3.11+ 的独立虚拟环境。输入为官方 examples/terrain 的 7 个模型描述、调色板和工程配置。这里使用 KILN 内置 soft_toy 风格。重建文件位于 Graphs/KILN/godot/assets/kiln，预览不会自动更新。需要应用修改时一起替换 Preview/assets/kiln 下的模型、材质、分块和场景。

~~~powershell
Push-Location ./Graphs/KILN
python -m venv .venv
& ./.venv/Scripts/python.exe -m pip install kiln-gen==0.35.0
& ./.venv/Scripts/python.exe -m kiln lint
& ./.venv/Scripts/python.exe -m kiln build
Pop-Location
~~~

## 许可与范围

- [TopoTopo](https://github.com/topotopo-dev/topotopo/tree/v0.5.3) 的内建 nature 和 architecture 资产包、导入脚本与图输出见 Licenses/TopoTopo-LICENSE.txt 及 NOTICE。原图由本次调研编写，地形和树实例由程序生成。
- [KILN](https://github.com/lukasgolino/kiln/tree/main/examples/terrain) 的输入样例和构建产物随附 Licenses/KILN-LICENSE.txt 及 NOTICE。两项代码均标注 Apache-2.0。两份 LICENSE 与 NOTICE 分开保留。
- [Terrain3D](https://github.com/TokisanGames/Terrain3D/releases/tag/v1.1.0-stable) 使用 MIT 许可，单独安装。预览脚本仅用于源码工程查看，不包含导出模板、角色控制器、寻路、打包验证或性能承诺。

