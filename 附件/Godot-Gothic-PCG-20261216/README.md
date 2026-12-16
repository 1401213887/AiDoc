# 灰烬山口 · 原创哥特建筑 PCG 样例

**先看近景。** 用 Godot 导入根目录的 project.godot，按 F5。项目默认打开 close.tscn。编辑器中只显示根节点，运行时生成回廊。预览不需要 Node、Blender 或 Python，已用本机 Godot 4.8 beta 自编译版、Windows、Vulkan Forward+ 检查。导出打包需要单独保留 GLB、JSON、着色器源文件，不在本次验证内。

- 1 至 6 看全跨、柱脚、柱头、拱顶、庭院和背面。右键拖动环视。WASD 移动，Q/E 升降，Shift 加速。
- B 在基础体块和精细版间切换。M 在简化和精细版间切换。C 关闭或开启石材着色，保留受光与阴影。建议按 3、C、B 依次检查。
- F 从门前切换到步行模式，再按 F 自由飞行。数字键会回到自由模式。当前只做了地面和柱子的代理碰撞。
- Tab 切到另一个场景，查看荒野与远处的城堡。再按 Tab 回到近景。两处是独立试验。
- [完整方案](notes/方案.html) 可离线阅读，含同机位精细、简化、体块与素模对照。街区规划见 district.json。程序只实例化回廊，未建整座修道院。

![石作近景](views/near-2.png)

## 近景生成

修改 bay.json 后在项目根目录执行以下命令。重建需要 Python 3 与 NumPy，项目包已有生成结果。推荐先调每侧券石数量或种子，再改开口尺寸。命令会重写三份 GLB。大幅改变尺寸后需同步检查构件相交、步行碰撞和固定机位。

~~~powershell
python carve.py
python validate_district.py
~~~

carve.py 生成 mass.glb、mid.glb、cut_stone.glb。所有网格为原创参数化几何，使用顶点色与世界空间程序材质，没有扫描贴图或完成生产 UV 烘焙。close.gd 构建 12 跨样例，三个版本都在内存中供外观对比，不代表量产性能。validate_district.py 只验证街区规划的逻辑连通。Godot 的实测摘要在 notes/checks.txt。可从工程根目录用 Godot 可执行文件加以下参数复查，路径应指向本地落盘目录。

~~~powershell
godot --headless --path . --script res://notes/check.gd --quit-after 70
~~~

## 山口远景原型



| 操作 | 作用 |
| --- | --- |
| 1、2、3、4 | 分别观察入口、廊内、山坡全景和远方要塞 |
| V | 在相同视角切换两份预生成的拱廊，观察高低塔尖与侧廊缺口 |
| 鼠标右键拖动 | 环视 |
| W、A、S、D、Q、E | 自由飞行，按 Shift 加速 |

![山坡机位](views/3.png)

## 复现和修改

只修改天光、雾、地形、草或远景，直接编辑 ash.gd、sky.gdshader 和 weather.gdshader。项目没有集成在线模型，AI 可以根据约束起草参数，离线执行再由人检查。想改拱廊几何时，在工程根目录用 Node.js 22.18 或更新版本执行下列命令，首次使用 npx 需要获取 TopoTopo。已用 Node 24.13 和 TopoTopo 0.5.3 检查了两份几何。

~~~powershell
npx --yes topotopo@0.5.3 ./gallery/graphs/main.json --export ./arcade.glb
npx --yes topotopo@0.5.3 ./gallery/graphs/main.json --var collapse=0 --var spire_h=3.2 --var rubble_seed=621 --export ./low.glb
~~~

命令会重写对应的模型，重新运行项目即可观察变化。参数在 gallery/graphs/main.json 顶部的 vars。建议先用 V 对比两版，试验时只替换 low.glb。

| 参数 | 默认值 | 控制范围 |
| --- | --- | --- |
| vault_h | 9.4 | 主拱高度，单位为米 |
| arcade_h | 6.9 | 两侧连续拱廊的高度 |
| spire_h | 5.8 | 主塔尖高度，也影响小尖塔比例 |
| collapse | 1 | 取 1 时移除两跨侧拱，取 0 时补回。残缺塔身独立保留 |
| rubble_seed | 248 | 改变碎石形状，保留预设散布点和中央通路 |

可把以下要求交给助手，只取数字参数并核对范围，再用上述 CLI 生成变体。

> 生成四组哥特废墟参数。保持主拱高度 9.4 米、拱廊高度 6.9 米和入口的轴线。塔尖取 3 至 7 米，侧廊破损取 0 或 1，碎石种子取 1 至 900 的整数。每次只改一个变量，给出 JSON 和想验证的构图效果。

若主拱或侧拱高度变化较大，请检查拱脚、上部横梁和塔柱的接合。拍摄机位保持固定，优先看入口能否识别、塔尖是否撞在一起、侧廊缺口是否露出断桥。希望扩展为关卡时先规划主路与捷径，再把高程转到 Terrain3D，换用带碰撞的山口近景岩体、可进入建筑和精细石材，最后烘焙导航。草地使用 MultiMesh，其他几何仍是原型级节点，未做大地图流送、遮挡与性能优化。

## 本地验证与边界

山口远景场景是自由相机预览，未内置玩法、角色碰撞或导航。另一次独立测试用同一份 arcade.glb 和手写 gla-export/1 数据，手动给网格加三角形碰撞，再运行 Game Architect 的 GlaLevel.build()。Godot 生成了 88 个导航多边形、出生点、出口、火光和一扇带碰撞的锁门。物理射线命中门，寻路仍从门中穿过。正式关卡应按门状态控制跨门的导航连通，楼梯可以先用 Ramp。未实测 Blender 端导出，也没有把 Game Architect、Sketch3D 或 Terrain3D 捆绑进本工程。

## 工具和资料

- [TopoTopo](https://github.com/topotopo-dev/topotopo) 提供本例的离线几何生成器。gallery/packages 含其内置 architecture、nature 组件，随附 Apache-2.0 许可及声明见 notes/topotopo。
- [Sketch3D Architecture](https://github.com/alexderbin/sketch3d-blender-architecture) 适合用 gothic_fr、ruin 和 seed 生成地标方案。
- [Game Architect](https://github.com/dottyboy/GameArchitect) 负责可探索城堡方案，可查看 [Godot 导入说明](https://github.com/dottyboy/GameArchitect/blob/main/godot/README.md)。
- [Terrain3D](https://github.com/TokisanGames/Terrain3D) 适合作为大地形编辑底座。

