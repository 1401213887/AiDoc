# 📚 E:\AiDoc 技术知识库 · 总导航

> UE 移动端渲染技术知识库。汇集 TBDR 片上优化方法论、头部手游渲染拆解、引擎源码级分析、崩溃定位、Profiling 工具链与项目专项报告。
>
> - **互链约定**：全部相对路径，文件不移动，与 git 自动备份兼容。
> - **本页由 `generate_index.py` 自动生成**，新增文档后重跑脚本即可刷新。
> - 文档总数：**433** · 更新：2027-01-02

---

## 🗂 分类目录

| # | 类目 | 文档数 | 说明 |
|---|------|:---:|------|
| 01 | [01 · TBDR 与片上优化方法论](#01-TBDR-与片上优化方法论) | 33 | TBDR 原理、片上缓存、Subpass/Imageblock、HZB、Forward/Deferred 选型——方法论纵贯线 |
| 02 | [02 · 头部手游案例库](#02-头部手游案例库) | 38 | 单款手游移动端渲染拆解（html）。方法论的具体落地参照 |
| 03 | [03 · 专题横向汇总](#03-专题横向汇总) | 11 | 跨游戏横向对比：半透明 / 遮挡剔除 / DrawCall / FPS 全景 |
| 04 | [04 · 引擎源码级分析](#04-引擎源码级分析) | 25 | PVS、视锥剔除、WorldPartition、TaskGraph、线程池、RDG 等源码深挖 |
| 05 | [05 · 崩溃与稳定性](#05-崩溃与稳定性) | 8 | 崩溃定位与修复：VT / SkeletalMesh / UseAfterFree、帧率掉档排查 |
| 06 | [06 · Profiling 工具与教程](#06-Profiling-工具与教程) | 13 | 高通 SDP / Adreno / Snapdragon Profiler、UE Insights、CPU Trace 工具链 |
| 07 | [07 · 项目专项分析](#07-项目专项分析) | 8 | 具体项目（FateTrigger 等）的单帧 / 纹理 / 三角面分析、AO 实践报告 |
| 99 | [99 · 其它与原始资料](#99-其它与原始资料) | 297 | 未归类资料、大体积归档报告、原始数据（docx/csv/pdf） |

---

## 01 · TBDR 与片上优化方法论

> TBDR 原理、片上缓存、Subpass/Imageblock、HZB、Forward/Deferred 选型——方法论纵贯线

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [三角洲手游遮挡剔除方案：软件遮挡（SOC）+ GPUDriven/HZB 剔除 · 架构流程与 Shader 源码](./三角洲手游-遮挡剔除方案-软件遮挡SOC与GPUDriven-HZB剔除-架构流程与Shader源码.md) | MD | 12-27 |
| [三角洲手游-遮挡剔除方案-软件遮挡SOC与GPUDriven-HZB剔除-架构流程与Shader源码](./三角洲手游-遮挡剔除方案-软件遮挡SOC与GPUDriven-HZB剔除-架构流程与Shader源码.html) | HTML | 12-27 |
| [UE5-Mobile-GPU-Time统计口径-stat-unit与stat-gpu差异原因-TBDR精度限制](./UE5-Mobile-GPU-Time统计口径-stat-unit与stat-gpu差异原因-TBDR精度限制.html) | HTML | 10-14 |
| [UE5 Mobile TonemapSubpass — SceneColor Memoryless 带宽优化复盘](./UE5-Mobile-TonemapSubpass-SceneColor-memoryless-带宽优化复盘.md) | MD | 10-14 |
| [UE-Mobile-TonemapSubpass-真机viewport变小-ScreenPercentage不匹配根因与规避方案](./UE-Mobile-TonemapSubpass-真机viewport变小-ScreenPercentage不匹配根因与规避方案.md) | MD | 10-14 |
| [UE Mobile：HZB / Occlusion 控制 CVar 全开关参考](./UE-Mobile-HZB-Occlusion-CVar全开关参考.md) | MD | 10-14 |
| [Vulkan Subpass × TBDR 带宽优化 · 系统学习指南](./Vulkan_Subpass_TBDR_带宽优化_学习指南.md) | MD | 06-28 |
| [UE5 HZB（Hierarchical Z-Buffer）实现原理与移动端分析](./UE5_HZB_实现原理与移动端分析_技术文档.md) | MD | 06-27 |
| [UE 移动端 iOS vs Android：平台相关工作量全景对比](./UE_Mobile_iOS_vs_Android_平台工作量对比.md) | MD | 06-22 |
| [UE 移动端 Imageblock 与 Tile Shading 落地技术文档](./UE_Mobile_Imageblock_TileShading_落地技术文档.md) | MD | 06-22 |
| [Unreal Mobile TBDR 片上缓存优化：跨平台完整技术方案（最终版）](./UE_Mobile_TBDR_片上缓存优化_跨平台完整技术方案（最终版）.md) | MD | 06-22 |
| [Unreal Mobile TBDR 片上缓存优化：跨平台完整技术方案](./UE_Mobile_TBDR_片上缓存优化_跨平台完整技术方案.md) | MD | 06-22 |
| [UE Mobile TBDR 优化 — 查漏补缺增补卷（100 轮审阅）](./UE_Mobile_TBDR_查漏补缺增补卷.md) | MD | 06-22 |
| [UE Mobile Forward vs Deferred —— 完整文档体系入口](./MobileRenderPath/UE_Mobile_Tech_README.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 11：Velocity / LightingCommon / 平台特化](./MobileRenderPath/UE_Mobile_Tech_DeepDive_11_Velocity_Platform.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 10：实战 FAQ + 改造模板](./MobileRenderPath/UE_Mobile_Tech_DeepDive_10_FAQ.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 09：VertexShader / Material Permutation / Substrate](./MobileRenderPath/UE_Mobile_Tech_DeepDive_09_VertexShader_Material.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 08：Decal / Fog / Sky / Atmosphere](./MobileRenderPath/UE_Mobile_Tech_DeepDive_08_Decal_Fog_Sky.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 07：反射系统全谱](./MobileRenderPath/UE_Mobile_Tech_DeepDive_07_Reflection.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 06：MeshDrawCommand / GPUScene / InstanceCulling](./MobileRenderPath/UE_Mobile_Tech_DeepDive_06_MeshDrawCommand.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 05：虚拟纹理 / 虚拟阴影 / MMH](./MobileRenderPath/UE_Mobile_Tech_DeepDive_05_VirtualTexture.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 04：半透明 / SingleLayerWater / Substrate](./MobileRenderPath/UE_Mobile_Tech_DeepDive_04_Translucency.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 03：后处理链](./MobileRenderPath/UE_Mobile_Tech_DeepDive_03_PostProcess.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 02：阴影系统全谱](./MobileRenderPath/UE_Mobile_Tech_DeepDive_02_Shadow.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 深度补充 01：可见性与遮挡剔除](./MobileRenderPath/UE_Mobile_Tech_DeepDive_01_Occlusion.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 源码索引脚手架](./MobileRenderPath/UE_Mobile_Forward_vs_Deferred_Tech_Doc_Index.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 实战篇](./MobileRenderPath/UE_Mobile_Forward_vs_Deferred_Tech_Doc_Practical.md) | MD | 06-20 |
| [UE Mobile Forward vs Deferred —— 补充篇](./MobileRenderPath/UE_Mobile_Forward_vs_Deferred_Tech_Doc_Appendix.md) | MD | 06-20 |
| [UE 移动端 Forward 与 Deferred 管线差异技术文档](./MobileRenderPath/UE_Mobile_Forward_vs_Deferred_Tech_Doc.md) | MD | 06-20 |
| [iOS / Metal 下实现 TBDR 优化方案：解决方案文档](./iOS_Metal_TBDR_实现方案.md) | MD | 06-20 |
| [UE Mobile TBDR 优化技术：是否需要改造引擎？落地决策文档](./UE_Mobile_TBDR_改造决策文档.md) | MD | 06-20 |
| [《燕云十六声》手游"片上 GBuffer"渲染技术总结报告](./燕云十六声_片上GBuffer_技术总结.md) | MD | 06-20 |
| [UE Mobile Forward 渲染管线代码学习指南](./MobileRenderPath/UE_Mobile_Forward_Pipeline_Study_Guide.md) | MD | 06-19 |

## 02 · 头部手游案例库

> 单款手游移动端渲染拆解（html）。方法论的具体落地参照

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [三角洲手游实时性能热力图的设计与实现](./三角洲手游-实时性能热力图-采样与出图原理及Shipping裁剪.md) | MD | 01-01 |
| [三角洲手游-实时性能热力图-采样与出图原理及Shipping裁剪](./三角洲手游-实时性能热力图-采样与出图原理及Shipping裁剪.html) | HTML | 01-01 |
| [三角洲手游的 DRS 如何决定主场景分辨率](./三角洲手游-DRS动态分辨率-PerfGear分档与Vulkan生效条件.md) | MD | 12-30 |
| [三角洲手游-DRS动态分辨率-PerfGear分档与Vulkan生效条件](./三角洲手游-DRS动态分辨率-PerfGear分档与Vulkan生效条件.html) | HTML | 12-30 |
| [三角洲手游-性能分档机制-PerfGear三维矩阵-QCC设备等级-画质帧率-GameplayQuality-20261226](./三角洲手游-性能分档机制-PerfGear三维矩阵-QCC设备等级-画质帧率-GameplayQuality-20261226.html) | HTML | 12-27 |
| [三角洲手游性能分档机制：PerfGear 三维矩阵（QCC 设备等级 × 画质 × 帧率）与 GameplayQuality](./三角洲手游-性能分档机制-PerfGear三维矩阵-QCC设备等级-画质帧率-GameplayQuality-20261226.md) | MD | 12-27 |
| [三角洲手游帧预测方案：重投影矩阵 · SSAM 网格 · FramePredictRendering · Pass 挂接与 Shader 源码](./三角洲手游-帧预测方案-重投影矩阵-SSAM网格-FramePredictRendering-Pass挂接与Shader源码.md) | MD | 12-27 |
| [三角洲手游-帧预测方案-重投影矩阵-SSAM网格-FramePredictRendering-Pass挂接与Shader源码](./三角洲手游-帧预测方案-重投影矩阵-SSAM网格-FramePredictRendering-Pass挂接与Shader源码.html) | HTML | 12-27 |
| [三角洲行动手游：单包体支持 Forward / Deferred 双渲染管线的实现方式](./三角洲手游-双渲染管线单包支持-Forward与Deferred-Permutation组织-QCC分档.md) | MD | 12-27 |
| [三角洲手游-双渲染管线单包支持-Forward与Deferred-Permutation组织-QCC分档](./三角洲手游-双渲染管线单包支持-Forward与Deferred-Permutation组织-QCC分档.html) | HTML | 12-27 |
| [三角洲手游架构分析经验汇总（方法与踩坑 + 可验证结论）](./三角洲手游架构分析经验汇总-方法与踩坑-可验证结论.md) | MD | 12-25 |
| [黑盒/灰盒系统架构分析通用方法：证据分级法（从三角洲 PSO 架构分析报告提炼）](./黑盒系统架构分析通用方法-证据分级法-从三角洲PSO报告提炼.md) | MD | 12-25 |
| [三角洲行动手游 · PSO 方案架构分析报告](./三角洲手游-PSO方案架构分析报告-异步编译-三时机预加载-缓存版本闭环.md) | MD | 12-25 |
| [三角洲手游-PSO方案架构分析报告-异步编译-三时机预加载-缓存版本闭环](./三角洲手游-PSO方案架构分析报告-异步编译-三时机预加载-缓存版本闭环.html) | HTML | 12-25 |
| [三角洲手游-VirtualMaterialSystem设计架构-多态消解-Cook展开-SRV表驱动](./三角洲手游-VirtualMaterialSystem设计架构-多态消解-Cook展开-SRV表驱动.html) | HTML | 12-05 |
| [鸣潮 移动端渲染技术要点总结](./鸣潮移动端技术要点总结.md) | MD | 10-14 |
| [手游「引擎生成面数」占比实测分析](./引擎生成面数占比-地形与300米外远景-三角洲截帧实测分析.md) | MD | 10-14 |
| [三角洲行动_手游内存规范_v1](./三角洲行动_手游内存规范_v1.html) | HTML | 10-14 |
| [三角洲行动_BR三档机型内存预算_v1.1](./三角洲行动_BR三档机型内存预算_v1.1.html) | HTML | 10-14 |
| [三角洲行动_手游内存规范_v1.2](./三角洲行动_手游内存规范_v1.2.html) | HTML | 10-14 |
| [三角洲行动_手游内存规范_v1.3](./三角洲行动_手游内存规范_v1.3.html) | HTML | 10-14 |
| [《三角洲行动》移动端开发最佳实践 · GDC 2026 技术分享](./三角洲行动-GDC2026-移动端开发最佳实践-LiteHDR与PVS子关卡聚类优化.md) | MD | 10-14 |
| [三角洲行动-地形实现方案-CDLOD+RuntimeVirtualTexture-移动端截帧反汇编分析](./三角洲行动-地形实现方案-CDLOD+RuntimeVirtualTexture-移动端截帧反汇编分析.md) | MD | 10-14 |
| [三角洲行动-GDC2026-移动端开发最佳实践-LiteHDR与PVS子关卡聚类优化](./三角洲行动-GDC2026-移动端开发最佳实践-LiteHDR与PVS子关卡聚类优化.html) | HTML | 10-14 |
| [绝区零 移动端渲染技术要点总结](./绝区零移动端技术要点总结.md) | MD | 07-26 |
| [蛋仔派对 移动端渲染技术要点总结](./蛋仔派对移动端技术要点总结.md) | MD | 07-26 |
| [第五人格 移动端渲染技术要点总结](./第五人格移动端技术要点总结.md) | MD | 07-26 |
| [王者荣耀 移动端渲染技术要点总结](./王者荣耀移动端技术要点总结.md) | MD | 07-26 |
| [《洛克王国：世界》移动端管线设计与优化 — 渲染 Pass / One Pass 技术报告](./洛克王国_pipeline_report.md) | MD | 07-26 |
| [燕云十六声 移动端渲染技术要点总结](./燕云十六声移动端技术要点总结.md) | MD | 07-26 |
| [暗区突围 移动端渲染技术要点总结](./暗区突围移动端技术要点总结.md) | MD | 07-26 |
| [永劫无间 手游 移动端渲染技术要点总结](./永劫无间手游移动端技术要点总结.md) | MD | 07-26 |
| [崩坏 星穹铁道 移动端渲染技术要点总结](./崩坏星穹铁道移动端技术要点总结.md) | MD | 07-26 |
| [和平精英 移动端渲染技术要点总结](./和平精英移动端技术要点总结.md) | MD | 07-26 |
| [光遇 移动端渲染技术要点总结](./光遇移动端技术要点总结.md) | MD | 07-26 |
| [原神 移动端渲染技术要点总结](./原神移动端技术要点总结.md) | MD | 07-26 |
| [三角洲手游 移动端技术要点总结](./三角洲移动端技术要点总结.md) | MD | 07-26 |
| [使命召唤手游 移动端渲染技术要点总结](./使命召唤手游移动端技术要点总结.md) | MD | 07-26 |

## 03 · 专题横向汇总

> 跨游戏横向对比：半透明 / 遮挡剔除 / DrawCall / FPS 全景

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [头部 UE 手游特效方案汇总 · 移动端 VFX 技术路线速查](./头部手游特效方案汇总-UE篇.md) | MD | 10-14 |
| [二次元手游 · AA 抗锯齿方案横向专题](./头部手游AA抗锯齿方案汇总.md) | MD | 10-14 |
| [头部手游特效方案汇总-UE篇](./头部手游特效方案汇总-UE篇.html) | HTML | 10-14 |
| [UE手游物理方案-PhysX到Chaos内核替换-移动端五层分解与UE4UE5差异](./UE手游物理方案-PhysX到Chaos内核替换-移动端五层分解与UE4UE5差异.html) | HTML | 10-14 |
| [头部手游降低 Draw Call 方案汇总](./头部手游降低DrawCall方案汇总.md) | MD | 07-26 |
| [头部手游 · 画质分级方案汇总](./头部手游画质分级方案汇总.md) | MD | 07-26 |
| [头部手游移动端遮挡剔除方案汇总](./头部手游移动端遮挡剔除方案汇总.md) | MD | 07-26 |
| [头部手游半透明渲染方案汇总](./头部手游半透明渲染方案汇总.md) | MD | 07-26 |
| [头部手游半透明渲染方案汇总 · 手机版](./头部手游半透明渲染方案汇总_手机版.md) | MD | 07-26 |
| [头部手游 PSO 方案汇总](./头部手游PSO方案汇总.md) | MD | 07-26 |
| [FPS 手游移动端渲染技术全景对比](./FPS手游技术全景对比.md) | MD | 07-26 |

## 04 · 引擎源码级分析

> PVS、视锥剔除、WorldPartition、TaskGraph、线程池、RDG 等源码深挖

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [UE5-WorldPartition-VisualGrid装饰物剔除-精确OBB复核与LI展开统计-20261218](./UE5-WorldPartition-VisualGrid装饰物剔除-精确OBB复核与LI展开统计-20261218.html) | HTML | 12-19 |
| [UE5 World Partition 装饰物剔除（VisualGrid）：精确 OBB 复核、LI 展开统计与批量 CL（NeoRing）](./UE5-WorldPartition-VisualGrid装饰物剔除-精确OBB复核与LI展开统计-20261218.md) | MD | 12-19 |
| [NeoRing 场景移动端优化阶段报告](./NeoRing-WorldPartition-场景视觉冗余资产剔除-阶段报告-2026-11-04.md) | MD | 11-07 |
| [UE5-异步AddToWorld非阻塞取消-SceneProxy重复创建-在途批次持有机制](./UE5-异步AddToWorld非阻塞取消-SceneProxy重复创建-在途批次持有机制.html) | HTML | 10-22 |
| [UE5 异步 AddToWorld 非阻塞取消：在途建代理与帧末更新并发导致 SceneProxy 重复创建](./UE5-异步AddToWorld非阻塞取消-SceneProxy重复创建-在途批次持有机制.md) | MD | 10-22 |
| [UE5-异步AddToWorld跨帧-SplineMesh顶点工厂未初始化-共享VF先发布后初始化的两层修复](./UE5-异步AddToWorld跨帧-SplineMesh顶点工厂未初始化-共享VF先发布后初始化的两层修复.html) | HTML | 10-18 |
| [UE5 异步 AddToWorld 跨帧 —— SplineMesh 共享顶点工厂「先发布后初始化」竞态与两层修复](./UE5-异步AddToWorld跨帧-SplineMesh顶点工厂未初始化-共享VF先发布后初始化的两层修复.md) | MD | 10-18 |
| [UE5-Editor-PreviewPlatform脚本化切换-UnrealEd绑定与WorldPartition崩溃修复](./UnrealMCP扩展/UE5-Editor-PreviewPlatform脚本化切换-UnrealEd绑定与WorldPartition崩溃修复.md) | MD | 10-14 |
| [自适应线程池调度 — IO 与 PSO 任务跨池借用技术方案](./自适应线程池调度_IO与PSO任务跨池借用技术方案.md) | MD | 06-14 |
| [UWorldPartitionBuilder 加载数量控制 — 技术总结](./WorldPartitionBuilder_LoadControl.md) | MD | 06-14 |
| [WorldPartitionPVS实现](./WorldPartitionPVS实现.md) | MD | 06-14 |
| [UE5 Runtime Virtual Texture — 32位 WorldHeight 烘焙精度损失分析报告](./VT_R32F_PrecisionLoss_Analysis.md) | MD | 06-14 |
| [UE5 TaskGraph Worker 线程动态数量控制 — 技术分析报告](./UE5_TaskGraph_MaxActiveWorkerCount_Report.md) | MD | 06-14 |
| [UE5 线程池架构技术文档](./UE5线程池架构技术文档.md) | MD | 06-14 |
| [SceneVisibility_FrustumCull 优化改动总结（ZXB）](./SceneVisibility_FrustumCull_ZXB_Optimization.md) | MD | 06-14 |
| [RVT Normal 精度优化：BC5 双通道独立端点方案](./RVT_Normal精度优化_BC5双通道独立端点方案.md) | MD | 06-14 |
| [SceneDepthZ Transient Heap Cache Miss 问题分析与修复](./SceneDepthZ_Transient_Heap_CacheMiss_Fix.md) | MD | 06-14 |
| [移动端 PVS 不生效原因分析](./PVS-Mobile-NotWorking-Analysis.md) | MD | 06-14 |
| [RDG TransientAllocator ParallelResourceCreation 切核问题分析与优化](./RDG_TransientAllocator_ParallelResourceCreation_切核问题分析与优化.md) | MD | 06-14 |
| [obj list primitives 调试命令改动总结（ZXB）](./Obj_List_Primitives_ZXB_Command.md) | MD | 06-14 |
| [FPreviousViewInfo 保存流程 — 技术总结](./FPreviousViewInfo_保存流程_技术总结.md) | MD | 06-14 |
| [ComputeRelevance CPU 优化报告](./ComputeRelevance优化报告.md) | MD | 06-14 |
| [CVarLightingChannelExtractStatic 技术总结](./CVarLightingChannelExtractStatic_技术总结.md) | MD | 06-14 |
| [UWorld::Tick 中 TG_LastDemotable 阶段分析与 DeallocateTransformData 调用链](./AiDoc_UWorldTickTGLastDemotableAndDeallocateTransformDataCallChain_20260210.md) | MD | 06-14 |
| [AddToWorld 异步任务超时中断 — 技术实现文档](./AddToWorld异步任务超时中断-技术实现文档.md) | MD | 06-14 |

## 05 · 崩溃与稳定性

> 崩溃定位与修复：VT / SkeletalMesh / UseAfterFree、帧率掉档排查

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [Crash 分析：`UWorld::GetTimerManager()` 空指针（TAPD 1168880148001292315）](./Crash分析-GFGameInstance-DrawCallBudgetTrack空World析构_20261211.md) | MD | 12-12 |
| [交接文档：S1Game 崩溃分析（TAPD 1168880148001289242 / World.cpp:3642 check）](./交接_Crash_World.cpp-3642_20261125.md) | MD | 11-27 |
| [UE5 TaskGraph 限流死锁 — 让出 Worker 无唤醒路径 · 有界让出修复 · GC 增量可达性接管](./UE5-TaskGraph限流死锁-让出Worker无唤醒路径-有界让出修复与GC增量可达性接管.md) | MD | 10-18 |
| [UE5-TaskGraph限流死锁-让出Worker无唤醒路径-有界让出修复与GC增量可达性接管](./UE5-TaskGraph限流死锁-让出Worker无唤醒路径-有界让出修复与GC增量可达性接管.html) | HTML | 10-18 |
| [UE Android 帧率自动降至30fps 排查与修复指南](./UE-Android-帧率自动降至30fps-Swappy-FramePacing排查修复指南.md) | MD | 06-19 |
| [VirtualTexture 崩溃分析与修复总结](./VT_GC_DanglingPtr_Crash_In_AsyncTranscode.md) | MD | 06-14 |
| [UE5 虚拟纹理系统崩溃分析与修复总结](./VT_FCreateCodecTask_OrphanTask_UseAfterFree_Fix.md) | MD | 06-14 |
| [SkeletalMesh OnUnregister DeallocateTransformData 并发崩溃修复](./AiDoc_SkeletalMeshOnUnregisterDeallocateTransformDataConcurrentCrash_20260209.md) | MD | 06-14 |

## 06 · Profiling 工具与教程

> 高通 SDP / Adreno / Snapdragon Profiler、UE Insights、CPU Trace 工具链

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [三角洲手游跑图性能热力图与 S1Game 落地方案](./三角洲手游-跑图性能热力图-OpenWorldSceneProfiler与S1Game落地方案.md) | MD | 01-01 |
| [三角洲手游-跑图性能热力图-OpenWorldSceneProfiler与S1Game落地方案](./三角洲手游-跑图性能热力图-OpenWorldSceneProfiler与S1Game落地方案.html) | HTML | 01-01 |
| [UE-Insights-Queue-Present耗时定位-GPU瓶颈判断](./UE-Insights-Queue-Present耗时定位-GPU瓶颈判断.md) | MD | 10-14 |
| [Snapdragon-Profiler-功耗分析指导手册](./Snapdragon-Profiler-功耗分析指导手册.md) | MD | 10-14 |
| [Snapdragon-Profiler-启动崩溃-msvcp140-Runtime版本不兼容排查修复指南](./Snapdragon-Profiler-启动崩溃-msvcp140-Runtime版本不兼容排查修复指南.md) | MD | 10-14 |
| [高通 SDP 性能热点定位完整资料库](./高通SDP性能热点定位-完整资料库.md) | MD | 07-26 |
| [高通 Adreno GPU 最佳实践系列 · 完整阅读报告](./高通AdrenoGPU最佳实践系列-阅读报告.md) | MD | 07-26 |
| [高通 SDP 工具使用教程 - 移动端 GPU 瓶颈定位指南](./高通SDP工具使用教程-GPU瓶颈定位.md) | MD | 07-26 |
| [Snapdragon Profiler 命令行模式操作文档 (qprof CLI)](./Snapdragon-Profiler-命令行模式操作文档.md) | MD | 07-26 |
| [Snapdragon Profiler 性能指标详解](./SDP-Counters-性能指标详解.md) | MD | 07-26 |
| [第三方插件非注册线程 CPU 耗时 Trace 链路改造技术文档](./ThirdPartyPluginThread_CPU_Trace_TechDoc.md) | MD | 06-14 |
| [Insights_CpuUsage_UserManual_CN](./Insights_CpuUsage_UserManual_CN.docx) | DOCX | 06-14 |
| [Insights CPU Usage Track 技术文档](./CpuUsageTrack_TechDoc.md) | MD | 06-14 |

## 07 · 项目专项分析

> 具体项目（FateTrigger 等）的单帧 / 纹理 / 三角面分析、AO 实践报告

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [UE5 编辑器 360° 环拍与标准多视图截图：LevelInstance / 单 Actor 泛化能力与取景对称（2026-12-20）](./UE5-编辑器-360度环拍与多视图-能力泛化-LevelInstance与单Actor-取景对称-20261220.md) | MD | 12-21 |
| [UE5-编辑器-360度环拍与多视图-能力泛化-LevelInstance与单Actor-取景对称-20261220](./UE5-编辑器-360度环拍与多视图-能力泛化-LevelInstance与单Actor-取景对称-20261220.html) | HTML | 12-21 |
| [UE5-NeoRing-Mobile建筑资产接入-MultiPlatform平台标签-编辑器对比预览与360环拍验证-20261220](./UE5-NeoRing-Mobile建筑资产接入-MultiPlatform平台标签-编辑器对比预览与360环拍验证-20261220.html) | HTML | 12-21 |
| [UE5 NeoRing 建筑 LevelInstance：PC/Mobile 多平台资产接入、平台过滤对比预览与 360° 环拍验证（2026-12-20）](./UE5-NeoRing-Mobile建筑资产接入-MultiPlatform平台标签-编辑器对比预览与360环拍验证-20261220.md) | MD | 12-21 |
| [UE World Partition：Actor 显示 (Unloaded) 无法加载 —— MultiPlatform Tag 拼写错误被多平台过滤剔除](./UE-WorldPartition-Actor-Unloaded-MultiPlatform-Tag拼写错误被过滤.md) | MD | 12-17 |
| [UE-WorldPartition-Actor-Unloaded-MultiPlatform-Tag拼写错误被过滤](./UE-WorldPartition-Actor-Unloaded-MultiPlatform-Tag拼写错误被过滤.html) | HTML | 12-17 |
| [移动端 AO（环境光遮蔽）实践方案技术报告](./移动端AO实践方案技术报告.md) | MD | 07-26 |
| [VirtualHeightfieldMesh 插件分析报告](./VHM_Analysis_Report.md) | MD | 07-26 |

## 99 · 其它与原始资料

> 未归类资料、大体积归档报告、原始数据（docx/csv/pdf）

| 文档 | 类型 | 更新 |
|------|:---:|:---:|
| [工作日志](./工作日志.md) | MD | 01-01 |
| [UE5 WP 共享关卡方案与效果验证](./UE5-WP-Mobile关卡共享ExternalActor与分平台烘焙可行性.md) | MD | 01-01 |
| [UE5-WP-Mobile关卡共享ExternalActor与分平台烘焙可行性](./UE5-WP-Mobile关卡共享ExternalActor与分平台烘焙可行性.html) | HTML | 01-01 |
| [MobileSM-LOD-Cook-AssetRedirector](./MobileSM-LOD-Cook-AssetRedirector.html) | HTML | 01-01 |
| [Mobile SM 该不该单独做成一份资产？](./MobileSM-LOD-Cook-AssetRedirector.md) | MD | 01-01 |
| [一对一 Mobile SM 全量拆分](./MobileSM-1to1-Migration.md) | MD | 01-01 |
| [MobileSM-1to1-Migration](./MobileSM-1to1-Migration.html) | HTML | 01-01 |
| [DFM 粒子基准如何影响运行时特效预算](./DFM-ParticleBenchmark-Deep-20261230.md) | MD | 01-01 |
| [DFM-ParticleBenchmark-Deep-20261230](./DFM-ParticleBenchmark-Deep-20261230.html) | HTML | 01-01 |
| [DFM 粒子性能检查清单是怎样生成的](./DFM-ParticleBenchmark-20261230.md) | MD | 01-01 |
| [DFM-ParticleBenchmark-20261230](./DFM-ParticleBenchmark-20261230.html) | HTML | 01-01 |
| [s5-vk-present](./DFM-Heatmap-Pixel-20261229/state5/s5-vk-present.csv) | CSV | 01-01 |
| [s5-vk-read](./DFM-Heatmap-Pixel-20261229/state5/s5-vk-read.csv) | CSV | 01-01 |
| [s5-setters](./DFM-Heatmap-Pixel-20261229/state5/s5-setters.csv) | CSV | 01-01 |
| [s5-start](./DFM-Heatmap-Pixel-20261229/state5/s5-start.csv) | CSV | 01-01 |
| [s5-reflect](./DFM-Heatmap-Pixel-20261229/state5/s5-reflect.csv) | CSV | 01-01 |
| [s5-order](./DFM-Heatmap-Pixel-20261229/state5/s5-order.csv) | CSV | 01-01 |
| [s5-pixroute](./DFM-Heatmap-Pixel-20261229/state5/s5-pixroute.csv) | CSV | 01-01 |
| [s5-method-writes](./DFM-Heatmap-Pixel-20261229/state5/s5-method-writes.csv) | CSV | 01-01 |
| [s5-location](./DFM-Heatmap-Pixel-20261229/state5/s5-location.csv) | CSV | 01-01 |
| [s5-latch](./DFM-Heatmap-Pixel-20261229/state5/s5-latch.csv) | CSV | 01-01 |
| [s5-hism](./DFM-Heatmap-Pixel-20261229/state5/s5-hism.csv) | CSV | 01-01 |
| [s5-joint](./DFM-Heatmap-Pixel-20261229/state5/s5-joint.csv) | CSV | 01-01 |
| [s5-gm](./DFM-Heatmap-Pixel-20261229/state5/s5-gm.csv) | CSV | 01-01 |
| [s5-guard](./DFM-Heatmap-Pixel-20261229/state5/s5-guard.csv) | CSV | 01-01 |
| [s5-enumerate](./DFM-Heatmap-Pixel-20261229/state5/s5-enumerate.csv) | CSV | 01-01 |
| [s5-gl-rt](./DFM-Heatmap-Pixel-20261229/state5/s5-gl-rt.csv) | CSV | 01-01 |
| [s5-dump](./DFM-Heatmap-Pixel-20261229/state5/s5-dump.csv) | CSV | 01-01 |
| [s5-empty](./DFM-Heatmap-Pixel-20261229/state5/s5-empty.csv) | CSV | 01-01 |
| [s5-draw-roll](./DFM-Heatmap-Pixel-20261229/state5/s5-draw-roll.csv) | CSV | 01-01 |
| [s5-draw](./DFM-Heatmap-Pixel-20261229/state5/s5-draw.csv) | CSV | 01-01 |
| [s5-collector](./DFM-Heatmap-Pixel-20261229/state5/s5-collector.csv) | CSV | 01-01 |
| [s5-dispatch](./DFM-Heatmap-Pixel-20261229/state5/s5-dispatch.csv) | CSV | 01-01 |
| [s5-chain](./DFM-Heatmap-Pixel-20261229/state5/s5-chain.csv) | CSV | 01-01 |
| [s5-ship-waitcfg](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-waitcfg.csv) | CSV | 01-01 |
| [s5-ship-thread](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-thread.csv) | CSV | 01-01 |
| [s5-ship-uses](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-uses.csv) | CSV | 01-01 |
| [s5-ship-round](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-round.csv) | CSV | 01-01 |
| [s5-ship-sections](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-sections.csv) | CSV | 01-01 |
| [s5-ship-roots](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-roots.csv) | CSV | 01-01 |
| [s5-ship-print](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-print.csv) | CSV | 01-01 |
| [s5-ship-receive](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-receive.csv) | CSV | 01-01 |
| [s5-ship-pose](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-pose.csv) | CSV | 01-01 |
| [s5-ship-otherreduce](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-otherreduce.csv) | CSV | 01-01 |
| [s5-ship-paths](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-paths.csv) | CSV | 01-01 |
| [s5-ship-othercmd](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-othercmd.csv) | CSV | 01-01 |
| [s5-ship-otherreads](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-otherreads.csv) | CSV | 01-01 |
| [s5-ship-names](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-names.csv) | CSV | 01-01 |
| [s5-ship-matrix](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-matrix.csv) | CSV | 01-01 |
| [s5-ship-members](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-members.csv) | CSV | 01-01 |
| [s5-ship-lua](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-lua.csv) | CSV | 01-01 |
| [s5-ship-issue](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-issue.csv) | CSV | 01-01 |
| [s5-ship-literals](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-literals.csv) | CSV | 01-01 |
| [s5-ship-gr](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-gr.csv) | CSV | 01-01 |
| [s5-ship-identity](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-identity.csv) | CSV | 01-01 |
| [s5-ship-engine](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-engine.csv) | CSV | 01-01 |
| [s5-ship-enum](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-enum.csv) | CSV | 01-01 |
| [s5-ship-branches](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-branches.csv) | CSV | 01-01 |
| [s5-ship-end](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-end.csv) | CSV | 01-01 |
| [s5-ship-benchmark](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-benchmark.csv) | CSV | 01-01 |
| [s5-ship-anchors](./DFM-Heatmap-Pixel-20261229/shipping/s5-ship-anchors.csv) | CSV | 01-01 |
| [index](./DFM-Heatmap-Pixel-20261229/index.html) | HTML | 01-01 |
| [s5-pso-order](./DFM-Heatmap-Pixel-20261229/flow/s5-pso-order.csv) | CSV | 01-01 |
| [s5-pso-start](./DFM-Heatmap-Pixel-20261229/flow/s5-pso-start.csv) | CSV | 01-01 |
| [s5-pso-args](./DFM-Heatmap-Pixel-20261229/flow/s5-pso-args.csv) | CSV | 01-01 |
| [s5-pso-end](./DFM-Heatmap-Pixel-20261229/flow/s5-pso-end.csv) | CSV | 01-01 |
| [s5-literal](./DFM-Heatmap-Pixel-20261229/flow/s5-literal.csv) | CSV | 01-01 |
| [s5-flow-trigger](./DFM-Heatmap-Pixel-20261229/flow/s5-flow-trigger.csv) | CSV | 01-01 |
| [s5-flow](./DFM-Heatmap-Pixel-20261229/flow/s5-flow.csv) | CSV | 01-01 |
| [s5-flow-lists](./DFM-Heatmap-Pixel-20261229/flow/s5-flow-lists.csv) | CSV | 01-01 |
| [s5-flow-apply](./DFM-Heatmap-Pixel-20261229/flow/s5-flow-apply.csv) | CSV | 01-01 |
| [s5-callers](./DFM-Heatmap-Pixel-20261229/flow/s5-callers.csv) | CSV | 01-01 |
| [Perf-Heatmap-State5-20261230](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-State5-20261230.md) | MD | 01-01 |
| [Perf-Heatmap-Shipping-20261230](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Shipping-20261230.md) | MD | 01-01 |
| [三角洲手游跑图性能热力图，怎样从读数算出一个像素](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Pixel-20261229.md) | MD | 01-01 |
| [DFM-metrics](./DFM-Heatmap-Pixel-20261229/DFM-metrics.csv) | CSV | 01-01 |
| [Perf-Heatmap-Flow-20261230](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Flow-20261230.md) | MD | 01-01 |
| [纹理、网格与大世界怎样分配和回收内存](./DFM-Deep-Memory.md) | MD | 01-01 |
| [DFM-Deep-Memory](./DFM-Deep-Memory.html) | HTML | 01-01 |
| [DFM 手游渲染专题｜LiteHDR 与 Tile Memory Heap](./DFM-Deep-LiteHDR.md) | MD | 01-01 |
| [2026-12-30 工作记录](./.workbuddy/memory/2026-12-30.md) | MD | 01-01 |
| [三角洲行动手游渲染与性能的六项深挖](./DFM-Six.md) | MD | 12-30 |
| [DFM-Six](./DFM-Six.html) | HTML | 12-30 |
| [DFM-Six-Draws](./DFM-Six-Draws.csv) | CSV | 12-30 |
| [PVS 子关卡聚类、流送与多级剔除](./DFM-Six-06-Visibility.md) | MD | 12-30 |
| [PRT 全局光照、探针和方向编码](./DFM-Six-03-PRT.md) | MD | 12-30 |
| [Significance 角色、动画与预算管理](./DFM-Six-04-Characters.md) | MD | 12-30 |
| [移动阴影缓存、动态投影与局部刷新](./DFM-Six-05-Shadows.md) | MD | 12-30 |
| [GeneBatch 场景自动合批、Runtime Atlas 与 HLOD](./DFM-Six-01-Batch.md) | MD | 12-30 |
| [GPUScore、特效动态调度与 FastTrans](./DFM-Six-02-FX.md) | MD | 12-30 |
| [DFM-Shader-Instructions-20261229](./DFM-Shader-Instructions-20261229.html) | HTML | 12-30 |
| [DFM 手游的 Shader 指令数规范与各档数据](./DFM-Shader-Instructions-20261229.md) | MD | 12-30 |
| [DFM-P0](./DFM-P0.html) | HTML | 12-30 |
| [三角洲手游的四项性能策略与 S1Game 的验证顺序](./DFM-P0.md) | MD | 12-30 |
| [场景资产组织与剔除｜从 NeoRing 的两块墙看 DFM 的合批边界](./DFM-P0-Scene.md) | MD | 12-30 |
| [DFM 与 S1Game 的内存和流送，从加载请求到真正释放](./DFM-P0-Memory.md) | MD | 12-30 |
| [DFM-P0-NeoRing](./DFM-P0-NeoRing.csv) | CSV | 12-30 |
| [动态性能预算体系｜DFM Android 与 S1Game 的采样、调度和恢复](./DFM-P0-Budget.md) | MD | 12-30 |
| [DFM 与 S1Game 的移动 CPU 渲染架构](./DFM-P0-CPU.md) | MD | 12-30 |
| [Perf-Heatmap-Route-20261229](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Route-20261229.md) | MD | 12-30 |
| [Perf-Heatmap-Stop-20261229](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Stop-20261229.md) | MD | 12-30 |
| [Perf-Heatmap-Validity-20261229](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Validity-20261229.md) | MD | 12-30 |
| [Perf-Heatmap-Relay-20261229](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Relay-20261229.md) | MD | 12-30 |
| [Perf-Heatmap-P0-20261229](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-P0-20261229.md) | MD | 12-30 |
| [Perf-Heatmap-Build-20261229](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Build-20261229.md) | MD | 12-30 |
| [Perf-Heatmap-Methods-20261229](./DFM-Heatmap-Pixel-20261229/Perf-Heatmap-Methods-20261229.md) | MD | 12-30 |
| [DFM-view-comparison](./DFM-Heatmap-Pixel-20261229/DFM-view-comparison.csv) | CSV | 12-30 |
| [DFM-weights](./DFM-Heatmap-Pixel-20261229/DFM-weights.csv) | CSV | 12-30 |
| [DFM-stat-rules](./DFM-Heatmap-Pixel-20261229/DFM-stat-rules.csv) | CSV | 12-30 |
| [DFM-stop-comparison](./DFM-Heatmap-Pixel-20261229/DFM-stop-comparison.csv) | CSV | 12-30 |
| [DFM-pixel-cases](./DFM-Heatmap-Pixel-20261229/DFM-pixel-cases.csv) | CSV | 12-30 |
| [DFM-fields](./DFM-Heatmap-Pixel-20261229/DFM-fields.csv) | CSV | 12-30 |
| [DFM-methods](./DFM-Heatmap-Pixel-20261229/DFM-methods.csv) | CSV | 12-30 |
| [DFM-GDOC-2024](./DFM-Heatmap-Pixel-20261229/DFM-GDOC-2024.csv) | CSV | 12-30 |
| [DFM-CDLOD](./DFM-CDLOD.html) | HTML | 12-30 |
| [三角洲行动手游的地形 CDLOD 如何实现](./DFM-CDLOD.md) | MD | 12-30 |
| [DFM-CDLOD-patches](./DFM-CDLOD-patches.csv) | CSV | 12-30 |
| [2026-12-29 工作记录](./.workbuddy/memory/2026-12-29.md) | MD | 12-30 |
| [S1Game 移动端渲染与性能工作优先级](./S1Game-Mobile-Priorities.md) | MD | 12-29 |
| [S1Game-Mobile-NeoRing-Audit](./S1Game-Mobile-NeoRing-Audit.csv) | CSV | 12-29 |
| [三角洲手游的 GI、实时光照与 Android 分档](./DFM-GI-Light-Tiers.md) | MD | 12-29 |
| [三角洲手游 Forward 管线与 S1Game 的优化取舍](./DFM-Forward-S1Game.md) | MD | 12-29 |
| [DFM-Forward-S1Game-Draws](./DFM-Forward-S1Game-Draws.csv) | CSV | 12-28 |
| [移动端场景管线 · 五层现状盘点（GR / S1Game）](./移动端场景管线-五层现状盘点.md) | MD | 12-27 |
| [HierarchicalLOD 接入 World Partition 场景](./HierarchicalLOD-WP场景接入流程.md) | MD | 12-27 |
| [2026-12-26](./.workbuddy/memory/2026-12-26.md) | MD | 12-27 |
| [手游帧节奏 / Present Mode / 锁帧：业界做法调研](./2026-12-25_手游帧节奏与PresentMode业界做法调研.md) | MD | 12-26 |
| [PerfDog CPU 使用率计算原理逆向（PC 端：PDH + 进程快照，40ms 采样，2026-12-22）](./PerfDog-CPU使用率-计算原理逆向-PC端PDH与进程快照-40ms采样-20261222.md) | MD | 12-23 |
| [PerfDog-CPU使用率-计算原理逆向-PC端PDH与进程快照-40ms采样-20261222](./PerfDog-CPU使用率-计算原理逆向-PC端PDH与进程快照-40ms采样-20261222.html) | HTML | 12-23 |
| [UE5 FastGeoStreaming：World Partition 静态几何容器——原理、GC/包体收益与兼容性边界（2026-12-20）](./UE5-FastGeoStreaming-WP静态几何容器-原理-GC与包体收益-兼容性-20261220.md) | MD | 12-21 |
| [UE5-FastGeoStreaming-WP静态几何容器-原理-GC与包体收益-兼容性-20261220](./UE5-FastGeoStreaming-WP静态几何容器-原理-GC与包体收益-兼容性-20261220.html) | HTML | 12-21 |
| [2026-12-20](./.workbuddy/memory/2026-12-20.md) | MD | 12-21 |
| [S1Game 多人技能组长帧归因：PerfDog × Trace 联合分析（异步 PSO 等待 / 纹理流送 Flush / Slate 动态加载）](./S1Game-多人技能组长帧归因-PerfDog-Trace联合分析-PSO等待-纹理流送Flush.md) | MD | 12-19 |
| [S1Game-多人技能组长帧归因-PerfDog-Trace联合分析-PSO等待-纹理流送Flush](./S1Game-多人技能组长帧归因-PerfDog-Trace联合分析-PSO等待-纹理流送Flush.html) | HTML | 12-19 |
| [Godot 高精度哥特建筑群 PCG 制作方案](./附件/Godot-Gothic-PCG-20261216/notes/方案.md) | MD | 12-17 |
| [方案](./附件/Godot-Gothic-PCG-20261216/notes/方案.html) | HTML | 12-17 |
| [Godot 场景生成实测与开源选型](./附件/Godot-AI-PCG-20261216/Report.md) | MD | 12-17 |
| [Report](./附件/Godot-AI-PCG-20261216/Report.html) | HTML | 12-17 |
| [UE5-VHM地形高度错层-PF_G16高度页请求脉冲-VTFeedback两处屏障缺失修复](./UE5-VHM地形高度错层-PF_G16高度页请求脉冲-VTFeedback两处屏障缺失修复.html) | HTML | 12-17 |
| [UE5 VHM 地形高度错层：PF_G16 高度页请求脉冲与 VTFeedback 两处屏障缺失修复](./UE5-VHM地形高度错层-PF_G16高度页请求脉冲-VTFeedback两处屏障缺失修复.md) | MD | 12-17 |
| [UE5-VHM-Mask烘焙-MaterialTypeForMask与MaskRVT-RUSH_00串写RUSH_02根因](./UE5-VHM-Mask烘焙-MaterialTypeForMask与MaskRVT-RUSH_00串写RUSH_02根因.html) | HTML | 12-17 |
| [VHM Mask 烘焙：MaterialTypeForMask / MaskRVT、命令行 Builder 与 RUSH_02 跨地图串写根因](./UE5-VHM-Mask烘焙-MaterialTypeForMask与MaskRVT-RUSH_00串写RUSH_02根因.md) | MD | 12-17 |
| [Godot 高精度哥特建筑群 PCG 制作方案](./Godot高精度哥特建筑群PCG-近景石作与可探索回廊.md) | MD | 12-17 |
| [Godot高精度哥特建筑群PCG-近景石作与可探索回廊](./Godot高精度哥特建筑群PCG-近景石作与可探索回廊.html) | HTML | 12-17 |
| [Godot 高精度哥特建筑群 PCG 项目交接](./Godot-AI-PCG高精度哥特建筑群-项目交接-20261216.md) | MD | 12-17 |
| [Godot-AI-PCG高精度哥特建筑群-项目交接-20261216](./Godot-AI-PCG高精度哥特建筑群-项目交接-20261216.html) | HTML | 12-17 |
| [Godot 场景生成实测与开源选型](./Godot-AI-PCG开源场景生成-TopoTopo-Terrain3D-KILN.md) | MD | 12-17 |
| [Godot-AI-PCG开源场景生成-TopoTopo-Terrain3D-KILN](./Godot-AI-PCG开源场景生成-TopoTopo-Terrain3D-KILN.html) | HTML | 12-17 |
| [Windows 进程 CPU 使用率：时间口径 vs 频率折算（任务管理器 / PerfDog / PerfSight 对照）](./Windows-进程CPU使用率-时间口径vs频率折算-任务管理器-PerfDog-PerfSight对比.md) | MD | 12-12 |
| [Windows-进程CPU使用率-时间口径vs频率折算-任务管理器-PerfDog-PerfSight对比](./Windows-进程CPU使用率-时间口径vs频率折算-任务管理器-PerfDog-PerfSight对比.html) | HTML | 12-12 |
| [Mobile 场景复杂度优化 V0](./Mobile场景复杂度优化_V0.md) | MD | 12-11 |
| [CPU Usage Track 使用手册](./使用手册_v2.0.md) | MD | 12-10 |
| [使用手册_v2.0](./使用手册_v2.0.html) | HTML | 12-10 |
| [S1Game 编辑器启动 NeoRing 耗时优化：无用资源预加载审计与 -EditorFastStartup 参数化](./S1Game-编辑器启动NeoRing耗时优化-无用资源预加载审计-EditorFastStartup参数化.md) | MD | 12-08 |
| [S1Game 帧率限制 — 帧时间片 · t.MaxFPS 原理 · stat unit 等待统计](./S1Game-帧率限制-帧时间片-tMaxFPS原理-statunit等待统计.md) | MD | 12-08 |
| [S1Game-编辑器启动NeoRing耗时优化-无用资源预加载审计-EditorFastStartup参数化](./S1Game-编辑器启动NeoRing耗时优化-无用资源预加载审计-EditorFastStartup参数化.html) | HTML | 12-08 |
| [S1Game-帧率限制-帧时间片-tMaxFPS原理-statunit等待统计](./S1Game-帧率限制-帧时间片-tMaxFPS原理-statunit等待统计.html) | HTML | 12-08 |
| [低端机 + 低画质：r.StaticMeshLODDistanceScale = 1.5（代码实现）](./低端机低画质档-StaticMeshLODDistanceScale-1.5-代码实现.md) | MD | 12-05 |
| [低端机 + 低视距档：r.StaticMeshLODDistanceScale = 1.5（代码实现，可迁移）](./低端机低视距档-StaticMeshLODDistanceScale-1.5-代码实现.md) | MD | 12-05 |
| [移动场景优化助手_宿主Agent包_交付说明_20261130](./移动场景优化助手_宿主Agent包_交付说明_20261130.html) | HTML | 12-02 |
| [执行接口与恢复契约](./mobile-scene-optimizer/skills/scene-review-runtime/references/api_reference.md) | MD | 12-02 |
| [宿主内场景审查执行组件](./mobile-scene-optimizer/skills/scene-review-runtime/SKILL.md) | MD | 12-02 |
| [移动场景优化助手](./mobile-scene-optimizer/agents/mobile-scene-optimizer.md) | MD | 12-02 |
| [S1Game 移动端超分接入 — 仲裁器预设表 · 机型分档 · 能力降级](./S1Game-移动端超分接入-仲裁器预设表-机型分档-能力降级.md) | MD | 12-02 |
| [S1Game-移动端超分接入-仲裁器预设表-机型分档-能力降级](./S1Game-移动端超分接入-仲裁器预设表-机型分档-能力降级.html) | HTML | 12-02 |
| [report](./report.html) | HTML | 12-01 |
| [移动端场景生产 Agent：独立客户端开发方案](./移动端场景生产Agent_独立客户端开发方案_v1.0_20261129.md) | MD | 11-30 |
| [移动端场景生产Agent_独立客户端开发方案_v1.0_20261129](./移动端场景生产Agent_独立客户端开发方案_v1.0_20261129.html) | HTML | 11-30 |
| [UE-Android-stat-unit-GPU-Time-校准-帧率耦合与CmdBuffer计时](./UE-Android-stat-unit-GPU-Time-校准-帧率耦合与CmdBuffer计时.html) | HTML | 11-27 |
| [UE-Android-stat-unit-GPU-Time-校准-帧率耦合与CmdBuffer计时](./UE-Android-stat-unit-GPU-Time-校准-帧率耦合与CmdBuffer计时.md) | MD | 11-27 |
| [S1Game 移动端超分四方案对比（画质与 GPU 耗时 · 2136×1080）](./S1Game-移动端超分四方案对比-画质与GPU耗时.md) | MD | 11-27 |
| [S1Game-移动端超分四方案对比-画质与GPU耗时](./S1Game-移动端超分四方案对比-画质与GPU耗时.html) | HTML | 11-27 |
| [UE5 移动端单包双管线：一次 cook 产出 Forward + Deferred Shader](./UE5-移动端-单包双管线-Forward-Deferred-一次cook-改造实践.md) | MD | 11-07 |
| [UE5-移动端-单包双管线-Forward-Deferred-一次cook-改造实践](./UE5-移动端-单包双管线-Forward-Deferred-一次cook-改造实践.html) | HTML | 11-07 |
| [Godot Streaming Virtual Texture 实现：.svt 烘焙、异步流送与调试](./Godot-StreamingVirtualTexture-烘焙页文件-异步流送-调试CVar.md) | MD | 11-07 |
| [Godot-StreamingVirtualTexture-烘焙页文件-异步流送-调试CVar](./Godot-StreamingVirtualTexture-烘焙页文件-异步流送-调试CVar.html) | HTML | 11-07 |
| [Godot CVar 控制台系统 — 会话交接](./Godot-CVar控制台系统-会话交接.md) | MD | 11-07 |
| [Godot 引擎 Runtime Virtual Texture 实现：页表 + 物理池 + 视点驱动](./Godot引擎-RuntimeVirtualTexture实现-页表物理池-视点驱动.md) | MD | 11-02 |
| [Godot引擎-RuntimeVirtualTexture实现-页表物理池-视点驱动](./Godot引擎-RuntimeVirtualTexture实现-页表物理池-视点驱动.html) | HTML | 11-02 |
| [Godot 接入可编辑地形与四叉树 GPU 驱动渲染：架构](./Godot接入地形-高度图编辑-VHM四叉树GPU驱动-架构.md) | MD | 11-01 |
| [UE5-Android-UI纹理内存优化-非4对齐导致ASTC压缩失效-memreport与LLM定位](./UE5-Android-UI纹理内存优化-非4对齐导致ASTC压缩失效-memreport与LLM定位.html) | HTML | 10-31 |
| [UE5 Android UI 纹理内存优化：非 4 对齐导致的压缩失效](./UE5-Android-UI纹理内存优化-非4对齐导致ASTC压缩失效-memreport与LLM定位.md) | MD | 10-31 |
| [S1Game Android 机型分档：DeviceProfile CVar 生效层级与覆盖分析](./S1Game-Android机型分档-DeviceProfile-CVar生效层级与覆盖分析.md) | MD | 10-31 |
| [S1Game-Android机型分档-DeviceProfile-CVar生效层级与覆盖分析](./S1Game-Android机型分档-DeviceProfile-CVar生效层级与覆盖分析.html) | HTML | 10-31 |
| [Claude Desktop + TClaude 本机部署说明（2026-10-29）](./部署说明-Claude桌面端-TClaude.md) | MD | 10-30 |
| [UE5 RVT 烘焙 OOM 排查 — SVT 合并缓冲内存峰值 · VHM GPU 卡死 · 根因与修复](./UE5-RVT烘焙OOM排查-SVT-mip链内存峰值-VHM-GPU卡死-根因与修复.md) | MD | 10-30 |
| [UE5-RVT烘焙OOM排查-SVT-mip链内存峰值-VHM-GPU卡死-根因与修复](./UE5-RVT烘焙OOM排查-SVT-mip链内存峰值-VHM-GPU卡死-根因与修复.html) | HTML | 10-30 |
| [UE5-RVT烘焙OOM全量排查-本地12GB显存-SVT内存峰值-VHM-GPU卡死-失败假设复盘](./UE5-RVT烘焙OOM全量排查-本地12GB显存-SVT内存峰值-VHM-GPU卡死-失败假设复盘.html) | HTML | 10-30 |
| [UE5 RVT 烘焙 OOM 全量排查 — 本地 12 GB 显存 · 构建机 SVT 内存峰值 · VHM GPU 卡死 · 失败假设复盘](./UE5-RVT烘焙OOM全量排查-本地12GB显存-SVT内存峰值-VHM-GPU卡死-失败假设复盘.md) | MD | 10-30 |
| [Godot 扩展方案调研：Clipmap 地形、四叉树 LOD、体素流送、分块加载、动作匹配、延迟光照](./Godot扩展方案调研-Clipmap地形-四叉树LOD-体素流送-分块加载-动作匹配-延迟光照.md) | MD | 10-30 |
| [Godot扩展方案调研-Clipmap地形-四叉树LOD-体素流送-分块加载-动作匹配-延迟光照](./Godot扩展方案调研-Clipmap地形-四叉树LOD-体素流送-分块加载-动作匹配-延迟光照.html) | HTML | 10-30 |
| [1060 机型夜间核验与发掘报告（2026-10-25 16:20 ~ 10-26 08:10）](./1060-夜间优化核验报告-2026-10-26.md) | MD | 10-27 |
| [2060 / 1060 真机 CPU 使用率 AI 自动化优化过程结果报告](./2060-1060真机CPU使用率AI自动化优化过程结果报告-2026-10-25.md) | MD | 10-26 |
| [UE5-MaterialInstance父代理空指针-父材质先于子FinishDestroy-父销毁断开子链接修复](./UE5-MaterialInstance父代理空指针-父材质先于子FinishDestroy-父销毁断开子链接修复.html) | HTML | 10-25 |
| [UE5 材质实例父代理空指针：父材质先于子 FinishDestroy 与「父销毁断开子链接」修复](./UE5-MaterialInstance父代理空指针-父材质先于子FinishDestroy-父销毁断开子链接修复.md) | MD | 10-25 |
| [NeoRing 客户端 CPU 优化最终报告（RTX 2060 + GTX 1060 双机型）](./NeoRing-CPU优化最终报告-双机型-2026-10-24.md) | MD | 10-25 |
| [BuildSVTVHM 流水线启动参数分析](./BuildSVTVHM流水线启动参数分析.md) | MD | 10-25 |
| [NeoRing GTX 1060 机型 CPU 优化报告](./NeoRing-1060机型CPU优化报告-2026-10-24.md) | MD | 10-25 |
| [TAPD 1270542 — 材质父代理空指针崩溃：跨分支交接文档](./TAPD-1270542-材质父代理空指针-跨分支交接.md) | MD | 10-24 |
| [TAPD 1271073 — 载具位姿被 `-inf` 覆盖并污染角色 Bounds：跨分支交接文档](./TAPD-1271073-载具Inf位置污染-跨分支交接.md) | MD | 10-24 |
| [NeoRing 客户端 CPU 优化项全量报告（生效 + 不生效）](./NeoRing-CPU优化项全量报告-2026-10-23.md) | MD | 10-24 |
| [NeoRing 客户端 CPU 优化总结（2026-10-23）](./NeoRing-CPU优化总结-2026-10-23.md) | MD | 10-24 |
| [UE5 AddPrimitive 与 RemovePrimitive 并发：SceneUpdateCommandQueue 空 SceneInfo 崩溃与 claim 作用域修复](./UE5-AddPrimitive与RemovePrimitive并发-SceneUpdateCommandQueue空SceneInfo崩溃-claim作用域修复.md) | MD | 10-23 |
| [UE5-AddPrimitive与RemovePrimitive并发-SceneUpdateCommandQueue空SceneInfo崩溃-claim作用域修复](./UE5-AddPrimitive与RemovePrimitive并发-SceneUpdateCommandQueue空SceneInfo崩溃-claim作用域修复.html) | HTML | 10-23 |
| [UE5 Dynamic Texture2DArray 异步 Mip 读取：同步 IO 自锁根因与异步状态机改造](./UE5-DynamicTexture2DArray-异步Mip读取-同步IO自锁根因与异步状态机改造.md) | MD | 10-22 |
| [UE5-DynamicTexture2DArray-异步Mip读取-同步IO自锁根因与异步状态机改造](./UE5-DynamicTexture2DArray-异步Mip读取-同步IO自锁根因与异步状态机改造.html) | HTML | 10-22 |
| [NeoRing特效用例-CPU使用率优化-utrace热点分析与参数AB](./NeoRing特效用例-CPU使用率优化-utrace热点分析与参数AB.html) | HTML | 10-22 |
| [NeoRing 特效用例 CPU 使用率优化 —— utrace 热点分析与纯参数 A/B](./NeoRing特效用例-CPU使用率优化-utrace热点分析与参数AB.md) | MD | 10-22 |
| [2026-10-20](./.workbuddy/memory/2026-10-20.md) | MD | 10-22 |
| [2026-10-16](./.workbuddy/memory/2026-10-16.md) | MD | 10-18 |
| [2026-10-15](./.workbuddy/memory/2026-10-15.md) | MD | 10-18 |
| [编辑器自动化-打开到截图流程卡顿-MCP两层就绪等待修复](./编辑器自动化-打开到截图流程卡顿-MCP两层就绪等待修复.md) | MD | 10-14 |
| [移动端资产规范 v0.8（草案）](./移动端资产规范_v0.8_草案.md) | MD | 10-14 |
| [移动端资产规范 v0.8 —— 全数值核对报告（对齐三角洲）](./移动端资产规范_全数值核对报告.md) | MD | 10-14 |
| [移动端资产规范 v0.8 —— 面数数值评估与修改建议](./移动端资产规范_面数评估与修改建议.md) | MD | 10-14 |
| [地形草实现原理-权重烘焙-撒点剔除-GR定制](./地形草实现原理-权重烘焙-撒点剔除-GR定制.html) | HTML | 10-14 |
| [dfm_pos4_basepass_ps_aoc_report](./dfm_pos4_basepass_ps_aoc_report.html) | HTML | 10-14 |
| [ZXBUnrealDebug 使用文档](./ZXBUnrealDebug_使用文档.md) | MD | 10-14 |
| [UnrealMobileDeviceViewer CVar 提示漏抓 — FAutoConsoleCommand 限定名正则缺陷](./UnrealMobileDeviceViewer-CVar提示漏抓-FAutoConsoleCommand限定名正则缺陷.md) | MD | 10-14 |
| [UnrealMCP 连不上（mcp_connected: false）排查：插件未启用 + 端口三方不一致 + UCLASS(config=Editor) 决定配置文件位置](./UnrealMCP-连不上-mcp_connected-false-插件启用与端口配置排查.md) | MD | 10-14 |
| [VHM 虚拟高度场（Virtual Heightfield Mesh）实现剖析](./UE5-VHM虚拟高度场-实现剖析-易读版.md) | MD | 10-14 |
| [UE5EA 流送收集触发 FlushAsyncLoading 卡顿 —— 材质 soft 贴图同步加载根因与修复](./UE5EA-流送收集触发FlushAsyncLoading卡顿-材质soft贴图TryLoadSynchronous根因与修复.md) | MD | 10-14 |
| [UE5EA-编辑器弹窗无日志-MessageBoxExt统一拦截AI追踪](./UE5EA-编辑器弹窗无日志-MessageBoxExt统一拦截AI追踪.md) | MD | 10-14 |
| [UE5-VHM虚拟高度场-实现剖析-易读版](./UE5-VHM虚拟高度场-实现剖析-易读版.html) | HTML | 10-14 |
| [UE5 VHM 虚拟高度场（Virtual Heightfield Mesh）实现原理与优化学习文档](./UE5-VHM虚拟高度场-四叉树GPU-Driven地形-实现原理与优化学习文档.md) | MD | 10-14 |
| [UE5-VHM虚拟高度场-四叉树GPU-Driven地形-实现原理与优化学习文档](./UE5-VHM虚拟高度场-四叉树GPU-Driven地形-实现原理与优化学习文档.html) | HTML | 10-14 |
| [UE5-UnversionedProperty序列化-UPROPERTY改动影响面判定-草地ISM改造与包体崩溃归因](./UE5-UnversionedProperty序列化-UPROPERTY改动影响面判定-草地ISM改造与包体崩溃归因.html) | HTML | 10-14 |
| [UE5 无版本属性序列化 · UPROPERTY 改动影响面判定](./UE5-UnversionedProperty序列化-UPROPERTY改动影响面判定-草地ISM改造与包体崩溃归因.md) | MD | 10-14 |
| [UE5 Mobile Deferred Shading 中 LightFunctionQuality 与 ComputeLightFunctionMultiplier 的关系](./UE5-MobileDeferredShading-LightFunctionQuality与ComputeLightFunctionMultiplier关系.md) | MD | 10-14 |
| [UE5 BasePass PS 过程量调试 — 持久 DebugValueBuffer per-draw 绑定方案](./UE5-BasePass-PS-过程量调试-持久DebugValueBuffer-per-draw绑定方案.md) | MD | 10-14 |
| [UE5 LightAccumulator_AddSplit 函数作用](./UE5-LightAccumulator-AddSplit-函数作用.md) | MD | 10-14 |
| [UE-Niagara-Mobile适配-CVar降级清单与不显示排查](./UE-Niagara-Mobile适配-CVar降级清单与不显示排查.md) | MD | 10-14 |
| [UE-S1Game-Android-cook-卡死与62%崩溃-根因定位与修复](./UE-S1Game-Android-cook-卡死与62%崩溃-根因定位与修复.md) | MD | 10-14 |
| [UE5 Android Vulkan — VAT 材质 asuint 编译失败：min16float 无重载根因与修复](./UE5-Android-Vulkan-VAT材质asuint编译失败-min16float无重载根因与修复.md) | MD | 10-14 |
| [UE-Mobile-Toon描边-DX12预览PSO崩溃-MultiPass独立pass与Vulkan门控修复](./UE-Mobile-Toon描边-DX12预览PSO崩溃-MultiPass独立pass与Vulkan门控修复.md) | MD | 10-14 |
| [UE-Mobile-Toon描边-PreOutline深度偏移污染-MSAA角色涂黑与BasePass剔除修复](./UE-Mobile-Toon描边-PreOutline深度偏移污染-MSAA角色涂黑与BasePass剔除修复.md) | MD | 10-14 |
| [UE Mobile SinglePass storeOp 分析：SceneColor/Depth 与洛克王国 One Pass 对齐（恢复 Depth Memoryless）](./UE-Mobile-SinglePass-storeOp-DepthMemoryless-洛克OnePass对齐.md) | MD | 10-14 |
| [UE Mobile SlateUIMaxDC：Slate UI 的 Draw Call 限流实现与渲染链路](./UE-Mobile-SlateUIMaxDC-SlateUI-DC限流-渲染链路与编辑器副作用.md) | MD | 10-14 |
| [UE-Mobile-MeshDrawCommandStats-面数统计口径-与MaxDC截断同口径修复](./UE-Mobile-MeshDrawCommandStats-面数统计口径-与MaxDC截断同口径修复.md) | MD | 10-14 |
| [UE-Mobile-MSAA-实现原理-Resolve机制与深度采样链路](./UE-Mobile-MSAA-实现原理-Resolve机制与深度采样链路.md) | MD | 10-14 |
| [UE Mobile PreZ Pass 作用与「只画 Mask 材质」原理](./UE-Mobile-PreZ-Pass-作用与只画Mask材质原理.md) | MD | 10-14 |
| [UE-Mobile-Forward-Toon角色对齐Deferred-GBuffer量化-Emissive口径-LuxGI压暗顺序-五项修复](./UE-Mobile-Forward-Toon角色对齐Deferred-GBuffer量化-Emissive口径-LuxGI压暗顺序-五项修复.md) | MD | 10-14 |
| [UE Mobile BasePass Draw Call 上限（r.Mobile.BasePassMaxDC）实现与 stat 统计口径](./UE-Mobile-BasePass-DC上限-CVar截断实现与stat-drawcount口径差异.md) | MD | 10-14 |
| [UE Mobile Forward LuxGI 粗糙反射对齐 Deferred — RoughReflection 注入、NaN 爆白与视角排查全记录](./UE-Mobile-Forward-LuxGI粗糙反射对齐Deferred-RoughReflection注入与NaN爆白排查.md) | MD | 10-14 |
| [UE-Mobile-Forward-描边未对齐Deferred-通道语义修复](./UE-Mobile-Forward-Outline-Align-Deferred.md) | MD | 10-14 |
| [UE-BecomeViewTarget-渲染帧准备阶段Detach组件-MarkActorComponentForNeededEndOfFrameUpdate-race-condition修复](./UE-BecomeViewTarget-渲染帧准备阶段Detach组件-MarkActorComponentForNeededEndOfFrameUpdate-race-condition修复.md) | MD | 10-14 |
| [UE 命令行 CVar 通道分流：-dpcvars vs -ExecCmds（ReadOnly/Cheat × 优先级）](./UE-CVar配置-命令行通道分流-dpcvars-vs-ExecCmds.md) | MD | 10-14 |
| [UE Android 打包无日志：相对 -project + 进程 CWD=/ 导致日志路径解析失败](./UE-Android-无日志-ABSLOG-CWD相对路径.md) | MD | 10-14 |
| [UE-Android-非cook迭代-快速装机与批量CVar下发工作流](./UE-Android-非cook迭代-快速装机与批量CVar下发工作流.md) | MD | 10-14 |
| [UE-Android-Vulkan-VAT材质-asuint编译失败-修复与验证](./UE-Android-Vulkan-VAT材质-asuint编译失败-修复与验证.md) | MD | 10-14 |
| [UE-Android-Vulkan启动后确定性闪黑-DynamicUBO与InputAttachment同DescriptorSet修复](./UE-Android-Vulkan启动后确定性闪黑-DynamicUBO与InputAttachment同DescriptorSet修复.md) | MD | 10-14 |
| [UE Android 启动崩溃：Vulkan Chunked PSO Cache × validation layer 组合必崩](./UE-Android-Vulkan启动崩溃-ChunkedPSOCache-validationlayer.md) | MD | 10-14 |
| [TClaude会话监控-飞书通知交互-本地工具构建指南](./TClaude会话监控-飞书通知交互-本地工具构建指南.md) | MD | 10-14 |
| [UE-Android-845黑屏-GPUScene-SSBO-stride修复](./UE-Android-845黑屏-GPUScene-SSBO-stride修复.md) | MD | 10-14 |
| [UE-Android-RHIThread慢49%-VulkanValidationLayer自动加载去除指南](./UE-Android-RHIThread慢49%-VulkanValidationLayer自动加载去除指南.md) | MD | 10-14 |
| [S1Game-AssignSceneProxy并发崩溃-异步关卡流送排查记录.md](./S1Game-AssignSceneProxy并发崩溃-异步关卡流送排查记录.md) | MD | 10-14 |
| [《S1 Mobile性能标准》校准对照报告](./S1Mobile性能标准_校准对照报告.md) | MD | 10-14 |
| [S1 描边实现分析](./S1描边实现分析.md) | MD | 10-14 |
| [RHI_Translate CPU 优化 — 命令列表碎片化与固定开销 · 测量归因 · CVar 验证与落地](./RHI-Translate-CPU优化-命令列表碎片化固定开销-测量归因与CVar验证.md) | MD | 10-14 |
| [RUSH 性能指标与资产规范测算工具 — 能力分析](./RUSH性能测算平台_能力分析.md) | MD | 10-14 |
| [RHI-Translate-CPU优化-命令列表碎片化固定开销-测量归因与CVar验证](./RHI-Translate-CPU优化-命令列表碎片化固定开销-测量归因与CVar验证.html) | HTML | 10-14 |
| [PC-Deferred-BasePass-ShaderPrint-诊断buffer探针与十字准星-完整实现.md](./PC-Deferred-BasePass-ShaderPrint-诊断buffer探针与十字准星-完整实现.md) | MD | 10-14 |
| [Perfetto 使用手册 —— 面向 UE 手游 / 移动端 GPU 性能分析](./Perfetto使用手册-面向UE手游性能分析.md) | MD | 10-14 |
| [MobileShadingRenderer：RenderForwardMultiPass 与 RenderForwardSinglePass 原理分析](./MobileShadingRenderer_RenderForward_SingleMultiPass.md) | MD | 10-14 |
| [GPUScene-实现原理-PC与Mobile差异-合批与InstanceCulling](./GPUScene-实现原理-PC与Mobile差异-合批与InstanceCulling.html) | HTML | 10-14 |
| [MSAA 下角色描边锯齿根因分析](./Mobile-MSAA-角色描边锯齿根因分析.md) | MD | 10-14 |
| [MobileRenderer-Forward-SingleMultiPass-实现原理与ZXB对齐修复总结](./MobileRenderer-Forward-SingleMultiPass-实现原理与ZXB对齐修复总结.md) | MD | 10-14 |
| [Forward LuxGI 对齐 Deferred — 两因素修复（F/D 比值 2.53× → 1.00×）](./Forward-LuxGI-对齐Deferred-两因素修复.md) | MD | 10-14 |
| [Forward 对齐 Deferred 角色渲染 — 全部修改总览](./Forward-对齐Deferred-角色渲染-全部修改总览.md) | MD | 10-14 |
| [claude_code_zelda_guide](./ClaudeCode/claude_code_zelda_guide.html) | HTML | 10-14 |
| [claude_code_guide_v2](./ClaudeCode/claude_code_guide_v2.html) | HTML | 10-14 |
| [B站 Claude Code 热门教程视频汇总](./ClaudeCode/04_bilibili_videos.md) | MD | 10-14 |
| [Claude Code 使用技巧、最佳实践与效率秘籍](./ClaudeCode/03_tips.md) | MD | 10-14 |
| [Claude Code 系统性使用教程](./ClaudeCode/02_tutorial.md) | MD | 10-14 |
| [CL 1088788：Forward BasePass 整理 + PreExposure 模型重构 + r.LuxGI=0 语义变更](./CL1088788-Forward-BasePass整理-PreExposure重构-rLuxGI语义变更.md) | MD | 10-14 |
| [Claude Code 深度研究报告：宏观概览](./ClaudeCode/01_overview.md) | MD | 10-14 |
| [2X2资产达标率分析报告](./2X2资产达标率分析报告.html) | HTML | 10-14 |
| [2026-10-12](./.workbuddy/memory/2026-10-12.md) | MD | 10-14 |
| [2026-09-28](./.workbuddy/memory/2026-09-28.md) | MD | 10-14 |
| [2026-09-29](./.workbuddy/memory/2026-09-29.md) | MD | 10-14 |
| [AiDoc 知识库框架与维护方案](./知识库框架与维护方案.md) | MD | 07-26 |
| [kb_search 知识库 — 框架架构与维护原理](./kb-search-框架与维护原理.md) | MD | 07-26 |
| [UE5 异步关卡流送 CreateSceneProxy 跨线程读物理崩溃（SendRenderDebugPhysics 竞态）修复指南](./UE5-异步关卡流送-CreateSceneProxy跨线程读物理崩溃-SendRenderDebugPhysics竞态修复.md) | MD | 07-26 |
| [UE5 Mobile Forward Path — FoliageShadowIntensity Parameter Not Bound 修复](./UE5-Mobile-Forward-FoliageShadowIntensity-Parameter-Not-Bound修复.md) | MD | 07-26 |
| [UE5 Mobile Forward Path — Foliage 竖直彩色条带（ToonRamp Profile 索引）排查修复](./UE5-Mobile-Forward-Path-Foliage-竖直彩色条带-ToonRamp-Profile索引-排查修复.md) | MD | 07-26 |
| [UE Mobile LuxGI Forward 与 Deferred 效果不一致 — ApplyCartoonShadow 参数绑定修复](./UE-Mobile-LuxGI-Forward与Deferred效果不一致-ApplyCartoonShadow参数绑定修复.md) | MD | 07-26 |
| [UE-MobileBasePassCSM-CommandCount-Mismatch-修复](./UE-MobileBasePassCSM-CommandCount-Mismatch-修复.md) | MD | 07-26 |
| [UE5 Mobile Forward vs Deferred 渲染管线全流程分析](./UE-Mobile-Forward-vs-Deferred-管线全流程分析-含Shader反汇编解读.md) | MD | 07-26 |
| [UE Mobile Forward 比 Deferred 明显偏亮 —— LuxGI 双重 PreExposure + HYBRID 天光重复 根因与修复](./UE-Mobile-Forward比Deferred偏亮-LuxGI双重PreExposure与HYBRID天光重复-根因与修复.md) | MD | 07-26 |
| [UE Mobile Forward LuxGI Permutation 化落地 —— P4 改动汇总](./UE-Mobile-Forward-LuxGI-Permutation化落地-P4改动汇总.md) | MD | 07-26 |
| [UE Mobile Deferred Preview 下 CartoonShadow 参数 unbound 根因与 IS_MOBILE_BASE_PASS 分流修复](./UE-Mobile-Deferred-Preview-CartoonShadow参数unbound根因与IS_MOBILE_BASE_PASS分流修复.md) | MD | 07-26 |
| [RenderDoc-D3D12-DebugPixel-min16float-varying-与-cbuffer数组-E_INVALIDARG根因修复](./RenderDoc-D3D12-DebugPixel-min16float-varying-与-cbuffer数组-E_INVALIDARG根因修复.md) | MD | 07-26 |
| [特效材质移动端兼容修复说明（给美术）](./EFX_Mobile_Material_Fix.md) | MD | 07-26 |
| [8Gen2 vs 8Gen3 寄存器配置对照文档](./8Gen2-8Gen3-寄存器配置对照文档.md) | MD | 07-26 |
| [AOC 性能分析教程](./AOC性能分析教程.md) | MD | 07-26 |
| [2026-07-01](./.workbuddy/memory/2026-07-01.md) | MD | 07-02 |
| [80-78185-2_REV_AL_Game_Developer_Guide](./80-78185-2_REV_AL_Game_Developer_Guide.pdf) | PDF | 07-01 |

---

> 维护：新增或重命名文档后，在本目录运行 `python generate_index.py` 即可重新生成本导航。归类规则见脚本顶部 `RULES`，如分类不准可调整关键词。
