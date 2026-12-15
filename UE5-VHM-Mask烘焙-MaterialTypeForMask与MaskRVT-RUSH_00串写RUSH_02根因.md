# VHM Mask 烘焙：MaterialTypeForMask / MaskRVT、命令行 Builder 与 RUSH_02 跨地图串写根因

> 对象：UE5.5.4 分叉中的 `UVirtualHeightfieldMeshComponent`、`VirtualHeightfieldMesh::BuildMaskTexture()`、`WorldPartitionVirtualHeightfieldMeshBuilder`。
> 一句话结论：`MaterialTypeForMask` 只是 `MaskRVT` 为空时的兜底类型；编辑器与命令行共用同一个 `BuildMaskTexture()`；`RVT_BridgeLandscape_WorldHeight_RUSH_02_Mask.uasset` 在 1322598 变错不是代码回归，而是 `RUSH_00_Main` 的两个 VHM 组件跨地图硬引用 RUSH_02 的 Mask/MinMax/MaskRVT 资产，RUSH_00 的 VHM 构建任务用本图 RVT/场景烘焙后覆盖了 RUSH_02 的资产。正确版本（#602 1322196、#629 1331283）都来自 `[VHM] Commit RUSH_02_Main`，错误版本（#601 1321112、#603 1322598、#628 1330704、#630 1331619）都来自 `[VHM] Commit RUSH_00_Main`。


## 结论速览


本文回答三个问题：VHM 组件上的 `MaterialTypeForMask` 与 `MaskRVT` 是什么关系；编辑器 Build Mask 与命令行 Build Mask 为什么效果不一样；RUSH_02 的 `RVT_BridgeLandscape_WorldHeight_RUSH_02_Mask.uasset` 为何在 1322196（正确）与 1322598（错误）之间变了，之后又为何在 1331283 变对、1331619 又变错。文件行号均以本工作区 `C:\GR_main` 当前同步版本为准，引用格式为 `完整路径:行号`。


- **MaterialTypeForMask 只是兜底值**：唯一解析函数 `GetMaterialTypeForMask()` 写作 `MaskRVT ? MaskRVT->GetMaterialType() : MaterialTypeForMask`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Public/VirtualHeightfieldMeshComponent.h:134`）。填了 Mask RVT 之后，Inspector 下拉框完全不生效。
- **它只服务于 BuildMaskTexture**：唯一调用点是 `HeightfieldMinMaxTextureBuild.cpp` 的 `BuildMaskTexture()`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:457`）。该字段决定 RVT 页输出的层布局（`GetLayerCount/GetLayerFormat`）以及从哪一层、哪个通道抠出 Mask（`GetMaskLayerIndex` + `MaskCopyCS`）。Super 系列（BC5 BC5 BC3 / BC6H BC5 BC1）Mask 在第三层 BC3 的 **blue** 通道；普通 `*_Mask_YCoCg` 在 **alpha** 通道；无 Mask 类型返回 `-1`（`UE5EA/Engine/Source/Runtime/Engine/Private/VT/RuntimeVirtualTexture.cpp:433`）。
- **编辑器按钮与命令行 Builder 调的是同一个 `BuildMaskTexture()`**，逐 tile 渲染/取层/降采样代码完全一致。命令行多出 `BuildMinMaxHeightTexture`，并缺少 RVT builder 那套烘焙前准备（`PreBakeRVT` CVar、`BlockTillLevelStreamingCompleted`、shader 编译等待、`FGlobalComponentRecreateRenderStateContext`、`TickLandscape`、feature level 对齐），且不会在 `MaskTexture == null` 时创建资产。
- **RUSH_02 Mask 变错的直接原因不是区间内的代码回归**：1322196 与 1322598 之间 UE5EA 源码只有 1322447（Toon RimLight / 统一描边，与 VHM/RVT 无关）。1322598 是 `[VHM] Commit RUSH_00_Main` 的产物：RUSH_00_Main 世界里的两个 VHM 组件把 `MaskTexture`/`MinMaxTexture`/`MaskRVT`/`Material` 硬引用到了 RUSH_02 资产，`VirtualTexture` 却指向本图 `RUSH_00` 的 RVT Volume。RUSH_00 的 VHM 任务于是用 RUSH_00 的变换/包围盒/场景把 Mask 烘焙进 RUSH_02 资产，把它覆盖成错值。
- **正错交替的解释**：所有正确版本（#602 1322196、#629 1331283）都来自 `[VHM] Commit RUSH_02_Main` 任务；所有错误版本（#601 1321112、#603 1322598、#628 1330704、#630 1331619）都来自 `[VHM] Commit RUSH_00_Main` 任务。谁最后跑，资产就呈现谁的结果。


## MaterialTypeForMask 与 MaskRVT 的关系


一句话：这两个字段共同决定 `VTMatType`，其中 `MaskRVT` 优先，`MaterialTypeForMask` 只是 `MaskRVT` 为空时的兜底；而 `VTMatType` 控制的是“RVT 页输出长什么样”以及“Mask 存在哪一层/哪个通道”。


### 2.1 字段定义与解析规则


- `MaskTexture`（`TObjectPtr<UTexture2D>`，默认 `nullptr`）：烘焙结果写回的资产，运行时 VHM shader 直接采样它（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Public/VirtualHeightfieldMeshComponent.h:56`）。
- `MaskRVT`（`TObjectPtr<URuntimeVirtualTexture>`，默认 `nullptr`）：借用的 RVT 资产，只取它的 `MaterialType()` 作为有效类型（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Public/VirtualHeightfieldMeshComponent.h:59`）。
- `MaterialTypeForMask`（枚举，默认 `BaseColor_Normal_Specular_Mask_YCoCg`）：`MaskRVT` 为空时的兜底材质类型（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Public/VirtualHeightfieldMeshComponent.h:63`）。
- 解析函数：`GetMaterialTypeForMask()` 返回 `MaskRVT ? MaskRVT->GetMaterialType() : MaterialTypeForMask`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Public/VirtualHeightfieldMeshComponent.h:134`）。
- 唯一使用点：`BuildMaskTexture()` 中 `ERuntimeVirtualTextureMaterialType VTMatType = InComponent->GetMaterialTypeForMask();`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:457`）。


> **注意**：`MaskRVT` 只提供“材质类型描述”，`BuildMaskTexture` 实际渲染 `RenderPagesStandAlone` 用的是组件自身的 `VirtualTexture`（主 WorldHeight RVT）的 Volume 变换/包围盒与 `GetRuntimeVirtualTextureSceneIndex_GameThread(VirtualTextureComponent)`；并不会去渲染 MaskRVT 资产的页。


支持的枚举定义见 `UE5EA/Engine/Source/Runtime/Engine/Public/VT/RuntimeVirtualTextureEnum.h:48`；与 Mask 相关的两个 Super 类型在 `UE5EA/Engine/Source/Runtime/Engine/Public/VT/RuntimeVirtualTextureEnum.h:57` 和 `UE5EA/Engine/Source/Runtime/Engine/Public/VT/RuntimeVirtualTextureEnum.h:64`。


### 2.2 类型决定“从哪一层、哪个通道取 Mask”


`GetMaskLayerIndex()`（`UE5EA/Engine/Source/Runtime/Engine/Private/VT/RuntimeVirtualTexture.cpp:433`）对 `*_Mask` 系列返回 2（第三层），`Mask4` 返回 0，无 Mask 的类型返回 -1（`UE5EA/Engine/Source/Runtime/Engine/Private/VT/RuntimeVirtualTexture.cpp:444` 与 `UE5EA/Engine/Source/Runtime/Engine/Private/VT/RuntimeVirtualTexture.cpp:461`）。随后 `DownsampleMaskAndCopy()` 判断 Super 两种格式时把 `bMaskInBlueChannel = true`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/HeightfieldMinMaxRender.cpp:384`），选择 `TVHMMaskTextureCS_RGBA8_B`（从 `.b` 取，`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/HeightfieldMinMaxRender.cpp:395`）；其余（含普通 `*_Mask_YCoCg`）选 `TVHMMaskTextureCS_RGBA8_A`（从 `.a` 取，`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/HeightfieldMinMaxRender.cpp:391`）。通道读取在 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/HeightfieldMaskRender.usf:35`（alpha）与 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/HeightfieldMaskRender.usf:40`（blue）。


| MaterialType | GetLayerCount | GetMaskLayerIndex | Mask 通道 | MaskCopyCS 变体 |
| --- | --- | --- | --- | --- |
| Super_BaseColor_Normal_Specular_Mask (BC5 BC5 BC3) | 3 | 2 | blue (.b) | RGBA8_B |
| Super_BaseColorBC6H_Normal_Specular_Mask (BC6H BC5 BC1) | 3 | 2 | blue (.b) | RGBA8_B |
| BaseColor_Normal_Specular_Mask_YCoCg | 3 | 2 | alpha (.a) | RGBA8_A |
| Mask4 | 1 | 0 | alpha (.a) | RGBA8_A |
| 其余无 Mask 类型（如 BaseColor_Normal_Specular） | 1~3 | -1（非法） | — | 会去索引 Targets[-1] |


合成规则在 `MaskCopyCS`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/HeightfieldMaskRender.usf:17`）：2×2 取 4 个源纹素，全 0 → 0，全 1 → 1，否则输出 0.5 并取非 0/1 值的最大值（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/HeightfieldMaskRender.usf:64`），结果写到 R8 目标（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/HeightfieldMaskRender.usf:83`）。


**图 2 决策与映射（文字版）**

决策：`MaskRVT != null` → `VTMatType = MaskRVT->GetMaterialType()`（下拉框被忽略）；`MaskRVT == null` → `VTMatType = MaterialTypeForMask`（兜底）。

| MaterialType | 层数 | Mask 层 | Mask 通道 | MaskCopyCS 变体 |
|---|---|---|---|---|
| Super_BaseColor_Normal_Specular_Mask (BC5 BC5 BC3) | 3 | 2 | blue (.b) | RGBA8_B |
| Super_BaseColorBC6H_Normal_Specular_Mask (BC6H BC5 BC1) | 3 | 2 | blue (.b) | RGBA8_B |
| BaseColor_Normal_Specular_Mask_YCoCg | 3 | 2 | alpha (.a) | RGBA8_A |
| Mask4 | 1 | 0 | alpha (.a) | RGBA8_A |
| 其余无 Mask 类型（如 BaseColor_Normal_Specular） | 1~3 | -1（非法） | — | 会去索引 Targets[-1] |

MaskCopyCS 合成规则：2×2 取 4 个源纹素，全 0 → 0，全 1 → 1，否则输出 0.5 并取非 0/1 值的最大值，写入 PF_R8 目标。



## BuildMaskTexture 的烘焙链路


这是一条“逐 tile 单独渲染一张 RVT 页，再把 Mask 属性降采样成单通道 R8 贴图”的离线烘焙流程，编辑器按钮与命令行 Builder 共用；Runtime 阶段只消费生成的 `MaskTexture`。


1. **前置检查**：`HasMaskHeightTexture()` 要求组件非空、`IsMinMaxTextureEnabled()`（主 RVT 类型 == `WorldHeight`）、`MinMaxTexture != nullptr`、`VirtualTextureVolume` 与其 `VirtualTextureComponent` 非空（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:412`）。`IsMaskTextureEnabled()` 只检查主 RVT 类型 == `WorldHeight`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshComponent.cpp:206`）。
2. **取尺寸与变换**：`VirtualTexture = InComponent->GetVirtualTexture()`（主 WorldHeight RVT），`VTDesc = VirtualTexture->GetProducerDescription(...)`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:455`）；`NumTilesX = VTDesc.WidthInBlocks * VTDesc.BlockWidthInTiles`，`NumTilesY` 同样用 `WidthInBlocks * BlockWidthInTiles`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:463` 与 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:464`）；`Transform`/`Bounds`/`SceneIndex` 来自组件的 `VirtualTextureVolume->VirtualTextureComponent`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:447`）。
3. **逐 tile 渲染**：每个 tile 先 `IStreamingManager::Tick/AddViewLocation/StreamAllResources` 流送（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:495`），再 `ENQUEUE_RENDER_COMMAND` 里填 `FRenderPageBatchDesc`：`RuntimeVirtualTextureMask = 1 << VirtualTextureSceneIndex`、`UVToWorld = Transform`、`WorldBounds = Bounds`、`MaterialType = VTMatType`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:516`），4 个输出 RT 都是 B8G8R8A8（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:524`），调用 `RenderPagesStandAlone`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:534`）。
4. **抠 Mask**：`GetMaskLayerIndex(Desc.MaterialType)` 选层（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:537`），`DownsampleMaskAndCopy` 降采样到 `PF_R8` 的 `FinalRenderTarget`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:542`）。
5. **生成 mip 与回读**：`GenerateMaskTextureMips` 生成 mip 链，staging 回读成 `FinalPixels`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:565`），最后 `InComponent->InitializeMaskTexture(...)`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:624`）。
6. **写资产**：`InitializeMaskTexture` 仅当 `MaskTexture != nullptr` 才调用 `MaskTexture->Modify()` 和 `UHeightfieldMaskTexture::BuildTexture()`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshComponent.cpp:235`）；`BuildTexture` 设置 `TC_EditorIcon`、`SRGB=false`、`TF_Nearest`、`TMGS_LeaveExistingMips`、`AllMips`、`NeverStream=true`、`LODGroup=Project02`，然后 `Source.Init(SizeX, SizeY, 1, NumMips, TSF_G8, Data)`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/HeightfieldMaskTexture.cpp:17`）。
7. **运行时消费**：VHM shader 用 `MaskTexture.Load(int3(TexPos, TextureLevel))`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VirtualHeightfieldMesh.usf:398` 与 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Shaders/Private/VHM_CollectQuad.usf:75`）决定 quad 是否保留 / 开洞。


**图 1 数据流（文字版）**

1. 输入字段：`MaskRVT` / `MaterialTypeForMask` 决定 `VTMatType`；`VirtualTexture`（经 Volume → 主 WorldHeight RVT）提供 Transform/Bounds/SceneIndex/VT 尺寸；`MaskTexture` 为输出目标；`MinMaxTexture` 与主 RVT 类型用于前置检查。
2. tile 循环：`TileY/TileX = 0..NumTiles-1`，`UVRange = (Tile/NumTiles, (Tile+1)/NumTiles)`。
3. 逐 tile 流送：`IStreamingManager Tick(0) + AddStreamingView(StreamingWorldPos) + StreamAllResources(0)`。
4. 渲染命令：`RenderPagesStandAlone(Desc)`，`Desc.Scene / UVToWorld / WorldBounds / MaterialType=VTMatType / RuntimeVirtualTextureMask = 1 << VirtualTextureSceneIndex`。
5. 输出到 4 个 B8G8R8A8 TileRenderTarget（TileSize×TileSize，`bClearTextures=true`，`vLevel=0`）。
6. `GetMaskLayerIndex(VTMatType)` 取层：2（*_Mask）/ 0（Mask4）/ -1（无 Mask，非法）。
7. `DownsampleMaskAndCopy` → FinalRenderTarget（`PF_R8`，NumTilesX×NumTilesY）：Super 类型读 blue(.b)，其余读 alpha(.a)。
8. `GenerateMaskTextureMips` + staging 回读 → `FinalPixels` → `InitializeMaskTexture` → `BuildTexture` 写 MaskTexture 资产。
9. 运行时 VHM shader `MaskTexture.Load(int3(TexPos, TextureLevel))` → `QuadMask` 决定 quad 保留 / hole。



## 编辑器 Build 与命令行 Builder 的差异


两者最终调用同一份 `VirtualHeightfieldMesh::BuildMaskTexture()`，所以算法本身没有差异；差异集中在调用前的世界状态、字段解析、资产创建、以及提交范围。以下逐项给出源码依据。


### 4.1 编辑器入口（VHM 细节面板按钮）


- 按钮绑定在 `FVirtualHeightfieldMeshComponentDetailsCustomization`，启用条件是 `IsMaskTextureEnabled()`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/VirtualHeightfieldMeshDetailsCustomization.cpp:140`）。
- 如果 `MaskTexture == nullptr`，会弹窗创建 `UTexture2DFactoryNew` 资产并 `SetMaskTexture`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/VirtualHeightfieldMeshDetailsCustomization.cpp:223`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/VirtualHeightfieldMeshDetailsCustomization.cpp:230`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/VirtualHeightfieldMeshDetailsCustomization.cpp:244`）。
- 用 `FScopedTransaction` + `Modify()`，然后调用 `VirtualHeightfieldMesh::BuildMaskTexture(VirtualHeightfieldMeshComponent)`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/VirtualHeightfieldMeshDetailsCustomization.cpp:239`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/VirtualHeightfieldMeshDetailsCustomization.cpp:247`）。
- 运行在已打开的编辑器世界：视口持续 tick，shader 已编译、Texture 已流送、Landscape 组件已更新、组件已 `OnRegister()` 填好 `VirtualTextureRef`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshComponent.cpp:41`）。编辑器只加载视口附近的 WP cell，因此参与的 RVT 写入 primitive 集合与整图加载可能不同。


### 4.2 命令行入口（WorldPartitionVirtualHeightfieldMeshBuilder）


- CI 脚本 `S1Game/Scripts/Function_Engine/BuildSVTVHM2.bat:15` 选择 `WorldPartitionVirtualHeightfieldMeshBuilder`，并在 `S1Game/Scripts/Function_Engine/BuildSVTVHM2.bat:65` 用 `-run=WorldPartitionBuilderCommandlet -AllowCommandletRendering -unattended` 启动 `UnrealEditor.exe`；`S1Game/Scripts/Function_Engine/BuildSVTVHM.bat:42`、`S1Game/Scripts/Function_Engine/BuildSVTVHM.bat:45` 则是 SVT 与 VHM 各自独立进程。
- builder 的 `GetLoadingMode()` 返回 `EntireWorld`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.h:16`）。基类 `UWorldPartitionBuilder::Run` 在 `EntireWorld` 分支是 `LoaderAdapterShape->Load()` 后直接调用 `RunInternal()`，既不等流送完成也不 tick（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionBuilder.cpp:279` 与 `UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionBuilder.cpp:284` 与 `UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionBuilder.cpp:286`），而 iterative 分支才在调用前做 `FakeEngineTick`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionBuilder.cpp:266`）。
- `RunInternal` 开头调用 `UWorldPartitionRuntimeVirtualTextureBuilder::LoadRuntimeVirtualTextureActors()`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:39`），内部只按 `ActorDesc->HasProperty(UPrimitiveComponent::RVTActorDescProperty)` 过滤加载（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:40`），并调用一次 `FAssetCompilingManager::Get().FinishAllCompilation()`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:46`）。
- 随后遍历 `UVirtualHeightfieldMeshComponent`（过滤 `It->GetWorld() == World`），先 `BuildMinMaxHeightTexture` 再 `BuildMaskTexture`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:44`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:48`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:52`），并收集 `It->GetMinMaxTexture()`/`It->GetMaskTexture()` 装入 `ModifiedObjects` 保存（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:50`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:54`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:60`）。
- 与 `WorldPartitionRuntimeVirtualTextureBuilder` 相比，VHM builder **没有**：`PreBakeRVT()` 那组 CVar 与加载过滤（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:50`）、`World->BlockTillLevelStreamingCompleted()`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:234`）、`FAssetCompilingManager::FinishAllCompilation()` / `ProcessAsyncTasks()`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:236`、`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:239`）、`GShaderCompilingManager->FinishAllCompilation()`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:241`）、`FGlobalComponentRecreateRenderStateContext`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:246`）、每个组件前的 `TickLandscape(World, 1.f)`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:273`）、以及 AltFeatureLevel 的 `SetGlobalRequiredFeatureLevel/CompileGlobalShaderMap/ChangeFeatureLevel`（`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:308`、`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:311`、`UE5EA/Engine/Source/Editor/UnrealEd/Private/WorldPartition/WorldPartitionRuntimeVirtualTextureBuilder.cpp:314`）。
- 如果命令行拿到的组件 `MaskTexture == nullptr`，`InitializeMaskTexture` 直接跳过（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshComponent.cpp:235`），但 `BuildMaskTexture` 仍返回 true，`ModifiedObjects.Add(nullptr)` 后在 `ModifiedObject->GetOuter()` 会空指针（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:62`）。
- 提交阶段：`S1Game/Scripts/Function_Engine/BuildSVTVHM2.bat:78` 拼 `[VHM] Commit <MapName>` 作为提交消息，`S1Game/Scripts/Function_Engine/BuildSVTVHM2.bat:80` 调 `S1Game/Scripts/P4Scripts/P4_Submit.bat -reopen`；`S1Game/Scripts/P4Scripts/P4_Submit.bat:53` 执行 `p4 submit -d ... -f submitunchanged+reopen`，提交的是该 workspace 里所有 opened 文件，而不是只限当前地图。
- 注意：`VirtualTextureRef` 只在组件 `OnRegister()` 里赋值（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshComponent.cpp:41`），`GetVirtualTexture()` 依赖它（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMesh/Private/VirtualHeightfieldMeshComponent.cpp:82`），所以命令行若组件未注册，`HasMaskHeightTexture` 会静默跳过；`GetRuntimeVirtualTextureSceneIndex_GameThread()` 依赖 `InComponent->SceneProxy != nullptr`，拿不到时会返回默认 0（`UE5EA/Engine/Source/Runtime/Renderer/Private/VT/RuntimeVirtualTextureRender.cpp:3241`）。这些属于“尚未在本轮实测接线验证的差异点”，但它们与烘焙前置状态相关，排查时值得逐项打日志确认。


**图 3 编辑器 vs 命令行（文字版）**

编辑器：点击 Build Mask Texture（`IsMaskTextureEnabled`：主 RVT 类型 == WorldHeight）→ 若 `MaskTexture == null` 弹窗创建 UTexture2DFactoryNew 并 `SetMaskTexture` → `FScopedTransaction` + `Modify()` → 调 `BuildMaskTexture(Component)` → 编辑器世界持续 tick、shader 已编译、Landscape 已更新、组件已注册；场景内容是编辑器当前加载的 WP cell/LevelInstance；结果由用户手动保存。

命令行：`BuildSVTVHM2.bat` → `UnrealEditor.exe <uproject> <map> -run=WorldPartitionBuilderCommandlet -Builder=WorldPartitionVirtualHeightfieldMeshBuilder -AllowCommandletRendering -unattended` → `UWorldPartitionBuilder::Run`（LoadingMode=EntireWorld）`LoaderAdapterShape->Load()` 后直接 RunInternal → `LoadRuntimeVirtualTextureActors`（只加载 ActorDesc 带 RVT 属性的 actor，结尾 `FinishAllCompilation`）→ 遍历 World 内 VHM 组件 → 先 `BuildMinMaxHeightTexture` 再 `BuildMaskTexture`。缺失项：PreBakeRVT 的 CVar/加载过滤、`BlockTillLevelStreamingCompleted`、`GShaderCompilingManager->FinishAllCompilation`、`ProcessAsyncTasks`、`FGlobalComponentRecreateRenderStateContext`、`TickLandscape`、feature level 对齐、`MaskTexture==null` 时创建资产。提交：`P4_Submit.bat` 的 `p4 submit -f submitunchanged+reopen` 会提交该 workspace 所有 opened 文件。

共同点：两个入口最终都调用同一个 `VirtualHeightfieldMesh::BuildMaskTexture()`。



## RUSH_02 Mask 错乱根因：RUSH_00_Main 跨地图串写


结论：`RUSH_02_Main_sharedassets/BridgeAsset/IndexMap/RVT_BridgeLandscape_WorldHeight_RUSH_02_Mask.uasset` 被两张地图的 VHM 任务交替覆盖——RUSH_02_Main 有自己的两个 VHM 组件，RUSH_00_Main 也有两个 VHM 组件，后者的 `VirtualTexture` 指向本图 RUSH_00 的 RVT Volume，却把 `MaskTexture`/`MinMaxTexture`/`MaskRVT`/`Material` 硬引用到 RUSH_02_Main_sharedassets 下同名资产。RUSH_00 的任务于是把 RUSH_00 世界烘焙出的 Mask 写进 RUSH_02 的资产。


### 5.1 数据证据：RUSH_00_Main 的 VHM 组件指向 RUSH_02 的 Mask 资产


- RUSH_00_Main 的两个 VHM 外部 actor：`S1Game/Content/__ExternalActors__/Maps/Rush/RUSH_00_Main/2/KX/WOSHSGRV5JSVTF8HSHJPA1.uasset` 与 `S1Game/Content/__ExternalActors__/Maps/Rush/RUSH_00_Main/E/ND/JJVVI8HONIQZY6NP9PCI0I.uasset`。字符串/引用显示它们的 `MaskTexture` 与 `MinMaxTexture` 分别是 RUSH_02 的 `RVT_BridgeLandscape_WorldHeight_RUSH_02_Mask` / `_MinMax`（以及 Float 版本），`MaskRVT` 是 `RVT_BridgeLandscape_Color_RUSH_02`，`Material` 是 RUSH_02 的 `MI_VHM` / `MI_VHM_Float`。
- 同一 actor 的 `VirtualTexture` 引用是 `PersistentLevel.RuntimeVirtualTextureVolume_UAID_2C58B90F96C4045602_1824173017`，该 Volume 在 RUSH_00_Main 中的文件是 `S1Game/Content/__ExternalActors__/Maps/Rush/RUSH_00_Main/3/N8/2S74JYAG9K0WS0YHLVBBQ9.uasset`，其 `VirtualTexture` 为 `RUSH_00_Main_sharedassets/BridgeAsset/IndexMap/RVT_BridgeLandscape_WorldHeight_RUSH_00`。
- 对照 RUSH_02_Main 的两个 VHM actor `S1Game/Content/__ExternalActors__/Maps/Rush/RUSH_02_Main/5/Y1/0FORXEGXTMX0Z2BI8WSPD0.uasset` 与 `S1Game/Content/__ExternalActors__/Maps/Rush/RUSH_02_Main/C/2R/Q9CCN8AXXBRW410MPFA2L6.uasset`：它们同样引用 RUSH_02 四个资产，但 `VirtualTexture` 解析到的 Volume 是 RUSH_02_Main 的 `S1Game/Content/__ExternalActors__/Maps/Rush/RUSH_02_Main/1/9W/UBEIJTCJLW5SSDVXT47YIV.uasset`，该 Volume 的 RVT 为 `RVT_BridgeLandscape_WorldHeight_RUSH_02`（`MaskRVT` 为 `RVT_BridgeLandscape_Color_RUSH_02`）。
- 两个 RUSH_00_Main VHM actor 的 `#1` 版本创建于 2026/06/12（p4 filelog），之后未改过引用——说明这是历史遗留的跨地图引用，不是 12/02 新引入的。


### 5.2 执行路径：RUSH_00 任务为何写坏 RUSH_02 资产


1. RUSH_00 的 VHM job 启动 `WorldPartitionVirtualHeightfieldMeshBuilder`，加载 `RUSH_00_Main` 世界；`RunInternal` 遍历该世界里所有 `UVirtualHeightfieldMeshComponent`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:44`）。
2. 对每个组件，`BuildMaskTexture` 用 `InComponent->GetVirtualTexture()` 取 `VTDesc`（此时是 RUSH_00 的 `RVT_BridgeLandscape_WorldHeight_RUSH_00`），用 RUSH_00 Volume 的 `Transform`/`Bounds`/`SceneIndex` 填 `Desc`（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:447`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:455`、`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:516`），然后 `Desc.MaterialType = VTMatType`（来自 MaskRVT = `RVT_BridgeLandscape_Color_RUSH_02` 的类型）。
3. 烘焙结果经 `InComponent->InitializeMaskTexture(...)` 写回 `InComponent->GetMaskTexture()`，也就是 RUSH_02 的 `RVT_BridgeLandscape_WorldHeight_RUSH_02_Mask`（及 Float 版）；`ModifiedObjects.Add(It->GetMaskTexture())` 把 RUSH_02 的 MaskTexture 加入保存列表（`UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:54`），随后保存并提交。
4. 结果是：RUSH_00 任务把从 RUSH_00 世界/变换烘焙出来的 Mask 写入 RUSH_02 的资产；RUSH_02 任务之后跑时再用正确世界与变换覆盖回正确值。


**图 4 RUSH_00 串写 RUSH_02（文字版）**

RUSH_02_Main：VHM actors `5/Y1/0FORXEGXTMX0Z2BI8WSPD0`、`C/2R/Q9CCN8AXXBRW410MPFA2L6` → `VirtualTexture` = 本图 Volume `1/9W/UBEIJTCJLW5SSDVXT47YIV` → `RVT_BridgeLandscape_WorldHeight_RUSH_02`；`MaskTexture` = RUSH_02_Mask / Float_Mask，`MinMaxTexture` = RUSH_02_MinMax / Float_MinMax，`MaskRVT` = `RVT_BridgeLandscape_Color_RUSH_02`，`Material` = `MI_VHM`。RUSH_02 任务用 RUSH_02 世界/变换/SceneIndex 写入 RUSH_02_Mask → 正确（提交证据：1322196 → #602；1331283 → #629）。

RUSH_00_Main：VHM actors `2/KX/WOSHSGRV5JSVTF8HSHJPA1`、`E/ND/JJVVI8HONIQZY6NP9PCI0I` → `VirtualTexture` = 本图 Volume `3/N8/2S74JYAG9K0WS0YHLVBBQ9`（UAID `...1824173017`）→ `RVT_BridgeLandscape_WorldHeight_RUSH_00`；但 `MaskTexture`/`MinMaxTexture`/`MaskRVT`/`Material` 硬引用 RUSH_02_Main_sharedassets 的 RUSH_02 资产。RUSH_00 任务用 RUSH_00 世界/变换写成 RUSH_02_Mask → 覆盖成错值（提交证据：1321112 → #601；1322598 → #603；1330704 → #628；1331619 → #630）。

同一个被交替覆盖的资产：`S1Game/Content/Maps/Rush/RUSH_02_Main_sharedassets/BridgeAsset/IndexMap/RVT_BridgeLandscape_WorldHeight_RUSH_02_Mask.uasset`。



## 证据链：提交区间排查与正错交替


先把 Mask 资产版本和构建任务对齐：`RVT_BridgeLandscape_WorldHeight_RUSH_02_Mask.uasset` 的 filelog 显示 #602 由 1322196 修改、#603 由 1322598 修改、#628 由 1330704、#629 由 1331283、#630 由 1331619 修改；对应提交消息与改动的文件集合如下。


| CL | 时间 | 提交消息 | 实际改动的资产 | Mask 版本结果 |
| --- | --- | --- | --- | --- |
| 1321112 | 12/01 14:27 | [VHM] Commit RUSH_00_Main | RUSH_02_Mask/MinMax/Float_*（4 个） | #601（RUSH_00 任务写入） |
| 1322196 | 12/01 20:25 | [VHM] Commit RUSH_02_Main | RUSH_02_Mask/MinMax/Float_*（4 个） | #602 正确 |
| 1322598 | 12/02 04:12 | [VHM] Commit RUSH_00_Main | RUSH_02_Mask/MinMax/Float_*（4 个） | #603 错误 |
| 1330704 | 12/08 02:29 | [VHM] Commit RUSH_00_Main | RUSH_02_Mask/MinMax/Float_*（4 个） | #628 错误 |
| 1331283 | 12/08 13:14 | [VHM] Commit RUSH_02_Main | RUSH_02_Mask/MinMax/Float_*（4 个） | #629 正确 |
| 1331619 | 12/08 14:59 | [VHM] Commit RUSH_00_Main | RUSH_02_Mask/MinMax/Float_*（4 个） | #630 错误 |


### 6.1 1322196 → 1322598 之间到底改了什么


- UE5EA 路径下这段区间只有两条提交：`1322447`（2026/12/01 22:13，`Tools_Program_Engine`，`--story=1093996 --user=佘洽聪`，Toon RimLight 场景与角色合并/统一描边，改动 `DeferredShadingCommon.ush`、`DeferredShadingRenderer.cpp`、`SceneTextures`、`ToonUnifiedEdgeMaskRendering.cpp` 等）与 `1322420`（杨博文，RUSH_00 材质/贴图 + `T_Default_Material_Grid_M.uasset`）。前者不触及 `VirtualHeightfieldMesh` / `RuntimeVirtualTexture` / `BuildMaskTexture` 路径。
- `1322598` 本身的受影响文件只有 RUSH_02 四个 VHM 资产；同批次 `1322588` 的 `[SVT] Commit RUSH_00_Main` 改的是 `RUSH_00_Main_sharedassets/.../RVT_BridgeLandscape_*_RUSH_00_SVT.uasset`，证明这一轮加载的是 RUSH_00_Main，VHM 却在写 RUSH_02 的 Mask。
- filelog 显示 RUSH_02 自己的 SVT 提交在 build 之前：1322196（VHM #602）之前是 1322131（SVT RUSH_02）；1331283（VHM #629）之前是 1331253（SVT RUSH_02，12/08 13:00）。这解释了为何 RUSH_02 任务之后马上是正确版本，而 RUSH_00 任务会把它覆盖掉。
- 对比 #602 与 #603 的 uasset 二进制：文件长度 7713 B → 7261 B，属性区与前面 5KB 数据一致，末尾压缩载荷块从 0x3ee（1006 B）变成 0x22a（554 B），说明是同一尺寸 Mask 被另一套场景重新烘焙，支持上面的“不同世界/变换写了同一资产”的解释。


**图 5 版本与任务时间线（文字版）**

- 1321112（12/01 14:27）[VHM] Commit RUSH_00_Main → RUSH_02 #601
- 1322131（12/01）[SVT] Commit RUSH_02_Main
- 1322196（12/01 20:25）[VHM] Commit RUSH_02_Main → #602 正确
- 1322588（12/02 04:01）[SVT] Commit RUSH_00_Main
- 1322598（12/02 04:12）[VHM] Commit RUSH_00_Main → #603 错误
- 1322447（12/01 22:13）为 1322196→1322598 区间唯一的 UE5EA 代码提交（Toon RimLight/统一描边），不涉及 RVT/VHM/Mask 路径
- 1330704（12/08 02:29）[VHM] Commit RUSH_00_Main → #628 错误
- 1331253（12/08 13:00）[SVT] Commit RUSH_02_Main
- 1331283（12/08 13:14）[VHM] Commit RUSH_02_Main → #629 正确
- 1331588（12/08 14:51）[SVT] Commit RUSH_00_Main
- 1331619（12/08 14:59）[VHM] Commit RUSH_00_Main → #630 错误



## 修复建议


1. **修数据（根治）**：RUSH_00_Main 的两个 VHM 组件（`S1Game/Content/__ExternalActors__/Maps/Rush/RUSH_00_Main/2/KX/WOSHSGRV5JSVTF8HSHJPA1.uasset` 与 `E/ND/JJVVI8HONIQZY6NP9PCI0I.uasset`）不应硬引用 RUSH_02_Main_sharedassets 的 `MaskTexture`/`MinMaxTexture`/`MaskRVT`/`Material`。要么把它们改指向 RUSH_00 自己的 VHM/RVT 资产（并补齐 RUSH_00 的 Mask/MinMax 资产），要么如果 RUSH_00 不需要这套 VHM，直接从 RUSH_00_Main 删除这两个 actor。
2. **构建侧加护栏**：在 `WorldPartitionVirtualHeightfieldMeshBuilder::RunInternal` 遍历组件时，校验 `GetMaskTexture()->GetOuter()`/包路径是否属于当前 World 对应的地图资产命名空间（或至少打印 `World->GetName()` + 将要修改的 `MaskTexture->GetPathName()` 的日志），避免某张地图的构建任务写别的地图的资产。
3. **提交阶段隔离**：`P4_Submit.bat` 当前用 `submitunchanged+reopen` 提交工作区所有 opened 文件（`S1Game/Scripts/P4Scripts/P4_Submit.bat:53`），在多个地图 job 共用同一 workspace（`BK-FEIYULLIU-PC61-main_BuildSVTVHM`）时，会把别的任务打开的 RUSH_02 资产一起提交。建议改为只提交本次 `WorldPartitionVirtualHeightfieldMeshBuilder` 明确产出的文件，或在 `BuildMaskTexture` 命中跨地图引用时直接报错中止。
4. **可选加固**：命令行 builder 补齐 RVT builder 的烘焙前置（`BlockTillLevelStreamingCompleted`、`GShaderCompilingManager->FinishAllCompilation`、`ProcessAsyncTasks`、`FGlobalComponentRecreateRenderStateContext`、`TickLandscape`、`PreBakeRVT` 的 CVar/加载过滤、feature level 对齐），并在 `MaskTexture == nullptr` 时明确报错而不是静默跳过（避免 `ModifiedObjects.Add(nullptr)` 在 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/WorldPartitionVirtualHeightfieldMeshBuilder.cpp:62` 空指针）。


## 源码引用校验说明


本文所有 `文件:行号` 引用已通过三项检查：1) 不存在行号简写孤儿引用；2) 行号均不超过文件总行数；3) 关键引用做「行号 + 内容」双断言（检查该行包含预期标识符/字符串）。注意 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:463` 与 `UE5EA/Engine/Plugins/Experimental/VirtualHeightfieldMesh/Source/VirtualHeightfieldMeshEditor/Private/HeightfieldMinMaxTextureBuild.cpp:464` 的 `NumTilesX` / `NumTilesY` 在源码中都用 `VTDesc.WidthInBlocks * VTDesc.BlockWidthInTiles`（Y 也用 WidthInBlocks），本文按源码原样引用。


数据证据（actor 引用、filelog、CL 受影响文件）来自 Perforce `p4 describe -s` / `p4 filelog` / `p4 print` 与对 uasset 的 ASCII 字符串扫描，均使用显式 workspace `DJANGOZHAN-PCFW_GR_main`（`C:\GR_main`）查询；actor 引用中的资产路径为二进制 uasset 的 package/object 名字字符串，已按文件逐一提取核对。


---

行号基线：本工作区 `C:\GR_main` 当前同步版本（2026-12-15）；全部引用已做范围检查与关键内容断言。
