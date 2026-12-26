# -*- coding: utf-8 -*-
"""从同一份 CONTENT 数据源生成 AiDoc 的 .html（内联 SVG）与 .md（纯文本）。"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
AIDOC = r"E:/AiDoc"
BASENAME = "三角洲手游-帧预测方案-重投影矩阵-SSAM网格-FramePredictRendering-Pass挂接与Shader源码"

TITLE = "三角洲手游帧预测方案：重投影矩阵 · SSAM 网格 · FramePredictRendering · Pass 挂接与 Shader 源码"
SUB = ("逆向对象 com.tencent.tmgp.dfm v1.201.37119.49（libUE4.fix.so / libUE4.mem.bin）· 2026-12-26 ｜ "
       "证据来源 离线 pak 的 GLES/Vulkan global shader（glsl_global / vulkan_global_glsl）、libUE4 反汇编"
       "（地址均为 .so vaddr，.text 内等于文件偏移）、PerfGear 配置")

LEAD = ("<strong>结论</strong>：三角洲手游（DFM，Ma2 UE4.26 分支）的「帧预测 FramePrediction」是移动端帧间复用方案。"
        "<code>UGPFramePredictManager</code> 每帧按 <code>t.maxFPS≥90</code>、相机运动（旋转≤1000°、位移≤100、近水≤1500）、"
        "状态（缩放/载具/游泳/跳伞）与禁图列表决定开关，写 <code>r.Mobile.FramePrediction=0/1</code>；渲染端在 SceneColor 渲染 pass 内按 "
        "<code>r.FramePredictionProcessBit</code>（默认 7，bit0/1/2）依次执行 <strong>SSAM compute</strong>（每 8×8 tile 找深度梯度边，"
        "写 5-float 顶点缓冲）→ <strong>重投影网格 draw</strong>（<code>FFramePredictVS/PS</code>，"
        "<code>ReprojectionMatrix = R⁻¹·InvProj_curr·InvView_curr·View_prev·Proj_prev·R</code> 把上一帧 scene color/depth 重投影铺底）→ "
        "<strong>BasePass 几何深度覆盖</strong> → <strong>Store 全屏</strong>（subpass fetch 把最终色/深拷进 <code>FramePrediction*Mobile</code> 纹理），"
        "供下一帧当 <code>PrevSceneColor/PrevSceneDepth</code>。关键数字：FramePrediction 取值 0/1/2/3（1 分配色+深两张纹理，2 再加 Reproj 色纹理，3 走 "
        "<code>0x1a051770</code> 新路径）；顶点 20 字节（u,v,depth,u,v），NumVerts=(Tx+1)(Ty+1)，NumIndices=6·Tx·Ty（uint32）；"
        "edge 判据 <code>length(reproj(P)−reproj(N)) &gt; 4·length(P−N)</code>；阈值 <code>r.offset=1</code>、<code>r.MobileFPDepthOffset=0.1</code>、"
        "PixelOffsetThreshold=sqrt((v/W)²+(v/H)²)；Store 变体由 <code>view+0xf35</code>（AuxDepth 平台特性位）选择。")

FIGS = {
    1: ("fig1_overview.svg", "图1  帧预测全景：Manager→cvar→SceneColor pass 四段式→下一帧复用"),
    2: ("fig2_manager.svg", "图2  UGPFramePredictManager 每帧门控链（Tick 0x14a0ecd8）"),
    3: ("fig3_processbit.svg", "图3  r.FramePredictionProcessBit（0x1f5abd8c，8-bit，默认 7）：bit0/1/2 三段子流程"),
    4: ("fig4_timeline.svg", "图4  单帧渲染顺序与 RT/资源生命周期（① SSAM → ② 重投影 → ③ BasePass → ④ Store）"),
    5: ("fig5_reproj_matrix.svg", "图5  重投影矩阵 R⁻¹·InvProj_curr·InvView_curr·View_prev·Proj_prev·R 与坐标流水线"),
    6: ("fig6_ssam_buffer.svg", "图6  SSAM 缓冲：20 字节 5-float 顶点 + 网格索引（AllocateSSAMBuffer 0x19d1b504）"),
    7: ("fig7_store_subpass.svg", "图7  Store 全屏 pass：subpass fetch 读最终色/深 → 写 FP 纹理（view+0xf35 选变体）"),
    8: ("fig8_pixel_life.svg", "图8  一个像素的一生：帧 N−1 被存 → 帧 N 被重投影采样 → 新几何覆盖 → 再存"),
}

C = []  # blocks


def h2(t):
    C.append(("h2", t))


def h3(t):
    C.append(("h3", t))


def p(t):
    C.append(("p", t))


def ul(items):
    C.append(("ul", items))


def ol(items):
    C.append(("ol", items))


def table(headers, rows):
    C.append(("table", headers, rows))


def code(lang, text):
    C.append(("code", lang, text))


def callout(kind, text):
    C.append(("callout", kind, text))


def fig(n, note=""):
    C.append(("fig", n, note))


# =============================== 正文 ===============================
h2("一、全景：帧预测的数据流与四段式流程")
p("**一句话结论**：帧预测不是独立 pass，而是塞在 SceneColor 渲染 pass 内部的四段流程（SSAM compute → 重投影网格 draw → BasePass 几何 → Store 全屏），"
  "用三张常驻纹理把上一帧的 scene color / depth 带到这一帧做重投影铺底，再把本帧最终色/深存回去给下一帧用。")
fig(1, "图1：Manager 写 r.Mobile.FramePrediction(0/1) → 引擎 tick 0x108f40f4 把 GetInt() 缓存到全局 0x200e0830 → view+0x3000 → "
       "SceneColor 渲染 pass（0x10acb618 按值分流：3→0x1a051770，其余→0x104f8738）内四段；三张纹理字段 +0x2d0/+0x2d8/+0x2e0。")
p("跟着一帧数据走一遍（对应图1）：")
ol([
    "Manager 每帧决定开关，写 `r.Mobile.FramePrediction`（只写 0/1，见 §二）。",
    "引擎 tick `0x108f40f4` 取 `r.Mobile.FramePrediction` 的 `GetInt()`（`vtable[0x98]`，实现 `0x105bd868`）存全局 `0x200e0830`；"
    "view 初始化在 `0x107a217c` 把它拷进 `view+0x3000`。LastFramePredict 去重（`this+0x40`）。",
    "渲染器 `FMobileSceneRenderer` 顶层 `0x10acb618` 读 `[view+0x3000]`：`==3` 走 `0x1a051770`（经 stub `0xfe62854`），否则走 `0x104f8738`（`0x10acebac`）。"
    "两条实现都在 SceneColor 渲染 pass 内挂钩帧预测，只是 pass 名/子步骤顺序不同。",
    "`FSceneRenderTargets::AllocateRenderTargets`（`0x10880d70`）按 `r.Mobile.FramePrediction` 分配预测纹理：`==1` 建色+深两张，`==2` 再加 `Reproj` 色纹理，"
    "字段 `+0x2d0 / +0x2d8 / +0x2e0`（见 §三）。",
    "pass 内按 `r.FramePredictionProcessBit` 的 bit0/1/2 依次追加：**SSAM compute**（`0x19d1ba60`，写 SSAM 顶点缓冲）→ **重投影网格 draw**（`0x19d2085c`，"
    "`FFramePredictVS/PS`，全屏重投影上一帧色/深，写 scene color 与 depth）→ 原有 PreZ + BasePass 几何用深度测试盖在底图上 → **Store 全屏**"
    "（`0x19d22ef8`，subpass fetch 把最终色/深拷进预测纹理）。",
    "下一帧：预测色/深纹理作为 `FFramePredictPS` 的 `PrevSceneColor/PrevSceneDepth` 被采样（`FFramePredictWithoutFindEdgeVS` 也 texelFetch `PrevSceneDepth`）。",
])
table(["资源", "位置 / 名字", "内容与尺寸", "写入者 → 读取者"], [
    ["SSAM 顶点缓冲", "单例 `[0x20300730]` +0x00（VB）、+0x20（IB）", "VB：5 float/顶点（u,v,depth,u,v），NumVerts=(Tx+1)(Ty+1)；IB：uint32，NumIndices=6·Tx·Ty",
     "AllocateSSAMBuffer `0x19d1b504` 分配并填初始网格 → SSAM compute 覆写 → 重投影 draw 顶点/索引绑定"],
    ["FramePredictionSceneColorMobile", "FSceneRenderTargets +0x2d0 · 创建 `0x1a238988`", "全屏 RGBA 预测色（尺寸随视口）",
     "`r.Mobile.FramePrediction∈{1,2}` 时分配 → Store 写入 → 下一帧 PS 采样"],
    ["FramePredictionSceneDepthMobile", "FSceneRenderTargets +0x2d8 · 创建 `0x1a23934c`", "全屏深度（float）", "同上 → 下一帧 PS/VS 采样"],
    ["FramePredictionSceneColorMobileReproj", "FSceneRenderTargets +0x2e0 · 创建 `0x1a238e9c`", "全屏色（仅值==2 分配）", "值 2 分支使用；写入者未在正式路径找到（§九）"],
])
table(["层", "实现", "一句话作用"], [
    ["管理器", "`UGPFramePredictManager`（GameInstanceSubsystem，0xd0 字节，Tick `0x14a0ecd8`）", "状态机 + 阈值 → 写 `r.Mobile.FramePrediction`"],
    ["SceneColor pass", "`0x1a051770`（值 3）/ `0x104f8738`（值 0/1/2）", "同一渲染 pass 内挂 SSAM / 重投影 / Store"],
    ["SSAM compute", "FSSAMCS2 ×9 排列 + FSSAMCS（`SSAM2.usf` / `SSAM.usf`）", "逐 tile 找深度梯度边，把网格顶点写到 5-float VB"],
    ["重投影 draw", "FFramePredictVS（`0268`）/ WithoutFindEdgeVS（`2641`）+ FFramePredictPS（`0648`）", "全屏重投影上一帧 scene color/depth 到本帧"],
    ["Store 全屏", "FFramePredictionStoreStaticColorAndDepth<false/true>（`0491`/`2907`）", "subpass fetch 最终色/深 → 写 FP 纹理"],
    ["调试/统计", "OutputSceneColorDiff（`2315`）· FFramePredictErrorRate（`2494`）", "差异可视化与错误率统计（独立 shader）"],
])
p("**设计取舍**：这套方案的收益是帧间复用——静态像素直接复用上一帧着色结果（重投影只做一次全屏采样），动态几何靠 BasePass 深度测试覆盖；"
  "代价是额外的 SSAM compute、一次全屏重投影 draw、一次 Store draw 和三张全屏纹理（1 或 2 张色 + 1 张深）。它只在「帧率高且相机几乎不动」的窗口启用"
  "（t.maxFPS≥90、旋转≤1000°、位移≤100），帧率或相机变化超限时立刻退回普通渲染。注意：本次逆向没有确认 BasePass 是否针对预测结果做了额外的几何剔除/跳过，"
  "只能确认「重投影铺底 → 几何覆盖」的顺序。")

h2("二、开关与门控：UGPFramePredictManager 状态机")
p("**一句话结论**：Manager 每帧做一条固定的检查链，全部通过才把 `r.Mobile.FramePrediction` 写成 1；任一不满足写 0（并在遥测里记 2–9 的状态码）。")
fig(2, "图2：Tick 门控链 ①enable_frame_predict_check → ②UpdateAverageFPS（1 s 窗口）→ ③enable_power_opt → ④use_frame_predict → "
       "⑤CheckCameraMoveDiff（旋转≤1000°、位移≤100、近水≤1500）→ ⑥CheckCanUseFramePredict（8 项与条件：t.maxFPS≥90 等）→ SetEnableFramePredict(v)。")
h3("2.1 Tick 检查链（0x14a0ecd8）")
ol([
    "`perfgear.enable_frame_predict_check`（`0x1f2ed578`，默认 1）为 0 直接 return。",
    "`UpdateAverageFPS`（`0x10c059e8`）：累计 `CurDeltaTime`，超过 1.0 s 时 `FPSCount = CurFPSCount; CurFPSCount = 0`；"
    "同时置节流标志 `bCanQueryWater`（`CurWaterQueryDeltaTime > 0.3`，`0x1f2ed598`）与 `bCanQueryIgnoreFindEdge`（`CurCanIgnoreFindEdgeDeltaTime > 0.1`，`0x1f2ed59c`）。",
    "`perfgear.enable_power_opt`（缓存于 `0x1fd73030`）为 0 → `SetEnableFramePredict(0)` 并 return。",
    "`perfgear.use_frame_predict`（缓存于 `0x1fd72ed0`）为 0 → `SetEnableFramePredict(0)` + `ResetStatus()`。",
    "`CheckCameraMoveDiff`（`0x10c047b4`）→ 更新 `CamMovementValid`（`this+0x58`）。",
    "`CheckCanUseFramePredict`（`0x10c0526c`）→ `SetEnableFramePredict(result & 1)`。日志：`[oricai] Enable Frame Predict!!!`（源码行 636）/ `[oricai] Disable Frame Predict!!!`（640）。",
])
h3("2.2 阈值与默认值")
table(["CVar / 字段", "默认", "地址 / 字段", "作用"], [
    ["perfgear.frame_predict_fps_limit", "85（文件）/ PerfGear 70", "`0x1f2ed574`", "FPSCount 必须 ≥ 该值"],
    ["perfgear.enable_frame_predict_check", "1", "`0x1f2ed578`", "Manager 总开关检查"],
    ["perfgear.enable_frame_predict_stat_upload", "1", "`0x1f2ed57c`", "是否上报否决原因状态码"],
    ["r.Mobile.FramePredictEnableLimit", "1", "`0x1f2ed580`", "启用相机运动检查"],
    ["r.Mobile.FramePredictRotateLimit", "1000.0", "`0x1f2ed584`", "相机旋转差上限（度）"],
    ["r.Mobile.FramePredictYLimit", "100.0", "`0x1f2ed588`", "相机位移差上限"],
    ["r.Mobile.FramePredictFindEdgeCheck", "1", "`0x1f2ed58c`", "FindEdge 检查开关（引用点未追到，§九）"],
    ["r.Mobile.FramePredictFindEdgeLimit", "0.8", "`0x1f2ed590`", "FindEdge 阈值（引用点未追到，§九）"],
    ["r.Mobile.FramePredictNearWaterLimit", "1500.0", "`0x1f2ed594`", "近水判定距离（≤ 即 bNearWater）"],
    ["r.Mobile.FramePredictQueryWaterDelta", "0.3", "`0x1f2ed598`", "近水查询节流（秒）"],
    ["r.Mobile.FramePredictQueryCanIgnoreFindEdgeDelta", "0.1", "`0x1f2ed59c`", "ignore-find-edge 查询节流（秒）"],
    ["r.Mobile.FramePredictPrintInfo", "—", "`0x1fd72f28`", "打印 limit info：water dis / rotate diff / pos diff"],
    ["t.maxFPS（引擎已有）", "—", "缓存 `0x1fd72fc0`", "≥ 90 才允许（`CheckCanUseFramePredict`）"],
    ["r.Mobile.FramePrediction", "0", "cvar 对象（注册 `0x1a06af28`，flags 0x20）", "渲染总开关 0/1/2/3；Manager 只写 0/1"],
    ["r.FramePredictionProcessBit", "7（flags 0x60）", "`0x1f5abd8c`（注册 `0x1a06af84`）", "bit0/1/2 三段子流程开关"],
    ["r.Mobile.FramePredictDebug", "1", "`0x1f5ab784`", "PS 的 OutputDebugColor"],
    ["r.Mobile.EnableTranslucentFramePredict", "1", "`0x1f5ab78c`", "半透是否参与预测（引用未追到）"],
    ["r.Mobile.FramePredictLoadBalancing", "1（PerfGear 0）", "`0x1f5ab794`", "负载均衡开关（引用未追到）"],
    ["r.Mobile.GroupTileCount", "2（PerfGear 4）", "`0x1f5ab798`", "SSAM 每 group tile 数"],
    ["r.Mobile.SSAMTileSize", "8", "`0x1f5ab770`", "SSAM tile 边长（8/16）"],
    ["r.Mobile.SSAMInitType", "2", "`0x1f5ab788`", "SSAM 初始化/排列选择（引用未追到）"],
    ["r.Mobile.SSAMMode", "1", "`0x1f5ab790`", "SSAM 模式（引用未追到）"],
    ["r.Mobile.SSAMThreadSize", "8", "`0x1f5ab79c`", "SSAM 线程组尺寸"],
    ["r.Mobile.FindEdge", "1（PerfGear）", "`0x202fed20`", "选 FFramePredictVS / WithoutFindEdgeVS；SSAM 分支"],
    ["r.MobileFPComputeOffset", "1.0", "`0x1f5ab774`", "（PS 侧偏移参数；引用未追到）"],
    ["r.MobileFPPixelOffset", "2.0", "`0x1f5ab778`", "（PS 侧像素偏移参数；引用未追到）"],
    ["r.MobileFPDepthOffset", "0.1", "`0x1f5ab77c`", "PS 的 DepthOffsetThreshold"],
    ["r.offset", "1", "`0x1f5ab780`", "PS 的 CanOffset"],
    ["r.Mobile.DisablePredictMoveableStaticMesh", "1", "`0x1f5ab7a0`", "可移动静态网格（引用未追到）"],
])
h3("2.3 CheckCameraMoveDiff（0x10c047b4）")
ul([
    "入口受 `r.Mobile.FramePredictEnableLimit` 门控（`0x1f2ed580`）。",
    "`CamMovementValid = 旋转差 ≤ RotateLimit(1000.0) && 位移差 ≤ YLimit(100.0) && !bNearWater`；"
    "`bNearWater` 由水查询 `0x1071d388`（距离 ≤ NearWaterLimit 1500 判近水），受 `bCanQueryWater` 节流（0.3 s）。",
    "`bCanQueryIgnoreFindEdge`（0.1 s 节流）时调用 `0x11e3e510` 更新 `bIgnoreFindEdge`（`this+0xc4`）。",
    "`r.Mobile.FramePredictPrintInfo` 打开时打印 `[oricai] limit info water dis : %f`、`rotate diff : %f`、`pos diff : %s`。",
])
h3("2.4 CheckCanUseFramePredict（0x10c0526c）")
p("最终谓词（全部成立才为真）：`t.maxFPS ≥ 90 && !bIsZoom && !bIsOpenGL && !bIsOnJetVehicle && !bIsSwimming && FPSCount ≥ perfgear.frame_predict_fps_limit && "
  "CamMovementValid && !bIsInForbiddenMap && !bParachuteOrGlide`。")
p("`perfgear.enable_frame_predict_stat_upload` 为 1 时按否决原因写 `CurFramePredictStatus`（`this+0xc8`）并上报（`0x10cef864(1, [0x200f6bf0])`）："
  "1 ok / 2 zoom / 3 opengl / 4 jet / 5 swim / 6 fps 不足 / 7 相机运动超限 / 8 禁图 / 9 跳伞滑翔。")
h3("2.5 SetEnableFramePredict（0x10c05b60）")
ul([
    "先解析 `r.Mobile.FramePrediction` cvar 对象（静态缓存 `0x1fd73010`，once 锁 `0x1fd73018`）。",
    "`LastFramePredict`（`this+0x40`）与期望值相同则跳过写 cvar（去重）。",
    "`bSupport32AuxDepthResolve`（`this+0xc2`）为 1：用 `\"%d\"`（格式串 `0x3633798`）格式化 0/1 → `Set(str, ECVF flag 0x8000000)`。",
    "`bSupport32AuxDepthResolve` 为 0 且开启：先解析 `r.MobileMSAA`（`0x1fd73020`）→ 走一个 `vtable[0xb0]` 调用，再 `Set(\"%d\", 0xa000000)`；关闭时也先做同样 MSAA 调用再写 0。",
    "结束后写回 `LastFramePredict = v`。日志 helper 走 `0x10357bfc`。",
])
h3("2.6 状态来源与禁图")
ul([
    "事件回调：`OnZoomStateChanged 0x11738c90`、`OnJetVehicleStateChanged 0x1581bae0`、`OnGlobalSwimmingStateChanged 0x12438524`、"
    "`OnGlobalParachuteOrGlideStateChanged 0x1581ba34`、`OnGameFlowStageLeave 0x1204fd90`、`OnGameFlowStageEnter 0x11fd8104`；单例获取 `0x1581b990`。",
    "禁图名单：`DataTable'/Game/DataTables/FramePredictBlackMapList.FramePredictBlackMapList'`（路径硬编码 `0x14a5cfd0`，结构 `FramePredictBlackListStructure`，"
    "日志 `[oricai] Load ForbiddenFramePredictMapPath`）；命中后 `bIsInForbiddenMap`（`this+0xc0`）=1。",
])
h3("2.7 Manager 字段布局（0xd0 字节）")
table(["偏移", "字段", "偏移", "字段"], [
    ["0x38", "bIsZoom（bool）", "0x39", "bIsOnJetVehicle"],
    ["0x3a", "bIsSwimming", "0x3b", "bIsOpenGL"],
    ["0x3c", "bNearWater", "0x3d", "bParachuteOrGlide"],
    ["0x40", "LastFramePredict（int）", "0x44", "CurDeltaTime（float）"],
    ["0x48", "CurWaterQueryDeltaTime", "0x4c", "CurCanIgnoreFindEdgeDeltaTime"],
    ["0x50", "FPSCount", "0x54", "CurFPSCount"],
    ["0x58", "CamMovementValid（bool）", "0x60", "BlackFramePredictListMap"],
    ["0xb0", "LastForbiddenFramePredictMapName", "0xc0", "bIsInForbiddenMap"],
    ["0xc1", "bCanQueryWater", "0xc2", "bSupport32AuxDepthResolve"],
    ["0xc3", "bCanQueryIgnoreFindEdge", "0xc4", "bIgnoreFindEdge"],
    ["0xc8", "CurFramePredictStatus（int）", "", ""],
])

h2("三、渲染资源与 Pass 挂接")
p("**一句话结论**：`r.Mobile.FramePrediction` 的取值被缓存到 `view+0x3000`，决定「分配哪些纹理」与「走哪条 SceneColor 实现」；"
  "真正把帧预测挂进渲染的是 `r.FramePredictionProcessBit`（默认 7）的三位，以及 passCtx+0x20e 这个 pass 名选择位。")
h3("3.1 r.Mobile.FramePrediction 的取值语义")
ul([
    "值 0：关（`AllocateRenderTargets` 不分配预测纹理；SceneColor 走 `0x104f8738` 且内部各分支不进入）。",
    "值 1：分配 `FramePredictionSceneColorMobile`（+0x2d0）与 `FramePredictionSceneDepthMobile`（+0x2d8）；走 `0x104f8738`。",
    "值 2：再加 `FramePredictionSceneColorMobileReproj`（+0x2e0）；仍走 `0x104f8738`（内部对 `==2` 有专门分支）。",
    "值 3：走 `0x1a051770`（带 `FramePredictRendering` pass 名、PreZ+BasePass、Store 的顺序组合）；`AllocateRenderTargets` 对 3 不分配预测纹理，"
    "该路径对 `+0x2d0/+0x2d8/+0x2e0` 判空跳过。",
    "Manager 的 `SetEnableFramePredict` 只写 0/1；2/3 的写入者未在正式代码路径找到（§九）。",
])
p("`AllocateRenderTargets`（`0x10880d70`）里的判定过程：`r.Mobile.FramePrediction` 的 cvar 对象缓存在 `0x2045bc48`（`0x108810e8` FindConsoleVariable）→ "
  "`0x108811d8` 调 `vtable[0x98]` 取 GetInt → `cmp #1` 走 `0x1088131c`（调 stub `0xfe60810`=`0x1a238988` 与 `0xfe6081c`=`0x1a23934c`）→ "
  "`cmp #2` 走 `0x10881208`（再调 `0xfe60828`=`0x1a238e9c`）。三条创建函数各自把 RDG 纹理句柄存进 `this+0x2d0/0x2d8/0x2e0` 并做尺寸/格式回收日志。")
h3("3.2 进程位：r.FramePredictionProcessBit")
fig(3, "图3：8-bit 容器 bit[7:3] 无引用；bit2 → 0x19d22ef8 Store 全屏；bit1 → 0x19d2085c 重投影 draw；bit0 → 0x19d1ba60 SSAM compute。"
       "调用点：0x1a051f2c/0x1a051ff8/0x1a052994（0x1a051770）与 0x104f9768/0x104f980c/0x104f9b20（0x104f8738）；默认 7。")
h3("3.3 两条 SceneColor 实现与 pass 名")
ul([
    "`0x10acb618`（83 KB 渲染器顶层）在 `0x10aceb58` 读 `[view+0x3000]`：`==3` 跳 `0x10ad66f8`→`0x10ad6740`（stub `0xfe62854`=`0x1a051770`）；"
    "否则 `0x10acebac` 直调 `0x104f8738`。另有 `0x10acecd4`、`0x10ad0f44` 两处同样的 `==3` 分支。",
    "`0x1a051770` 用 `[0x201448d8]` 的 `vtable[0x400]`（BeginRenderPass 类接口）传名字串：`passCtx+0x20e != 0` → `FramePredictRendering`（`0x1a0521e0`、`0x1a05249c`），"
    "否则 `SceneColorRendering`（`0x1a05225c`、`0x1a0525b8`）。",
    "`passCtx+0x20e` 的来源：`0x1053be60`（19 KB，含 `Slate.SplitSubpassEnable`）在 `0x1053f148` 调 `[[passCtx+0x20]]->vtable[0x420]() & 1` 并缓存到静态字节 `0x20150b10`（once 锁 `0x20150b18`），"
    "`0x1053d8f4` 读该缓存置 `+0x20e=1`；独立小函数 `0x13408324` 做同样的事。",
    "0x1a051770 内的固定顺序：`0x1a051f2c` 无条件调 SSAM（`0x19d1ba60`）；`0x1a051ff8`（bit1）调 `0x19d2085c`；`0x1a052144` 调 OutputSceneColorDiff（`0x19d227a4`）；"
    "`0x1a052764`（`(值&~1)==2` 分支）调 PreZ `0x19fbbf10` + `0x19fb96e0` + `0x1a052a98`（BasePass 几何）；`0x1a052998`（bit2）调 `0x19d22ef8`。",
    "`0x104f8738` 内：`0x104f9768`（bit0）→`0x19d1ba60`；`0x104f980c`（bit1）→`0x19d2085c`；`0x104f9b20`（bit2）→`0x19d22ef8`；同样夹带 PreZ/BasePass 子函数调用。",
])
fig(4, "图4：单帧步骤 ① SSAM(0x19d1ba60) → ② 重投影(0x19d2085c) → ③ BasePass(PreZ 0x19fbbf10 等) → ④ Store(0x19d22ef8)；"
       "各步读写资源：SSAM VB/IB、SceneDepth、PrevSceneColor/Depth、SceneColor RT、Depth RT、FP 色/深纹理(+0x2d0/+0x2d8)。")
h3("3.4 预测纹理的尺寸与格式")
ul([
    "尺寸取 view 视口 `[view+0x3040..0x304c]`（旋转时按 `[view+0x2b0]` 交换宽高）；`0x1a238988`/`0x1a238e9c` 的 desc 拷贝当前 scene color 的 clear/格式参数，"
    "flags 出现 `0x209`，并在某条件（格式==1 且 `[x21+0x3a8]≥3`）追加 `0x10000`；depth 创建函数 `0x1a23934c` 的 desc 里出现格式常量 `0x15`、mips/flags `0x10000`/`0x209` 等。",
    "精确的 `EPixelFormat` / `TexCreate_*` 枚举名没有逐位对齐（§九），复刻时按 S1Game 移动端 scene color / depth-in-color 的对应格式对齐即可。",
])

h2("四、进入上一帧：重投影矩阵与重投影网格（SSAM + VS/PS）")
p("**一句话结论**：重投影矩阵就是「屏幕旋转后的 上一帧 ViewProjection × 当前帧 InvViewProjection 再转回屏幕」；顶点来自 SSAM compute 写的低分辨率网格（每 tile 一个 5-float 顶点），"
  "像素级再在 PS 里用当前深度精确重投影并做阈值判别。")
fig(5, "图5：矩阵 = R⁻¹(0x200bf0a0 常量块按 view+0x2b0 旋转改符号，FMatrix::Inverse) × InvProj_curr(view+idx*64+0x4b50) × InvView_curr(+0x4bd0) × View_prev(view+idx2*64+0x3c0) × "
       "Proj_prev(+0x300) × R；idx=[view+0x53d0]，idx2=[view+0xc00]；PS 阈值 PixelOffsetThreshold=sqrt((v/W)²+(v/H)²)（v=view+0x778）、DepthOffsetThreshold=0.1、CanOffset=r.offset=1。")
h3("4.1 重投影矩阵计算（0x19d2085c @ 0x19d208a4 起，0x19d1ba60 里同款）")
ol([
    "从常量块 `0x200bf0a0` 取屏幕旋转基矩阵 R；读 `[view+0x2b0]`（屏幕旋转：`0x5a`=90°、`0x10e`=270°）时改写 R 的两处符号。",
    "`R⁻¹ = FMatrix::Inverse(R)`（`0x10882ef8`）。",
    "按 `FViewMatrices` 数组（用 `[view+0x53d0]` 当前索引、`[view+0xc00]` 上一帧索引，元素 64 字节）取 4 个矩阵：`+0x4b50`（InvProj_curr）、`+0x4bd0`（InvView_curr）、"
    "`+0x3c0`（View_prev）、`+0x300`（Proj_prev）。",
    "行向量约定相乘：`ReprojectionMatrix = R⁻¹ · InvProj_curr · InvView_curr · View_prev · Proj_prev · R`。",
    "`InverseReprojectionMatrix = FMatrix::Inverse(ReprojectionMatrix)`（第二次 `0x10882ef8`，`0x19d20e24`）。",
    "向 PS 参数结构写入：`ReprojectionMatrix`、`InverseReprojectionMatrix`、`PixelOffsetThreshold = sqrt(s10² + s11²)`（`s10 = [view+0x778]/W`、`s11 = [view+0x778]/H`，"
    "`0x19d20dc4`–`0x19d20f24` 的 `fmadd s0,s10,s10,s0` + `fsqrt`）、`DepthOffsetThreshold = [0x1f5ab77c]`（`r.MobileFPDepthOffset`）、`ViewSize = 视口`、"
    "`CanOffset = [0x1f5ab780]`（`r.offset`）、`OutputDebugColor = [0x1f5ab784]`、`ViewToTextureUV = (视口宽/纹理宽, 视口高/纹理高)`（`0x19d20b64`–`0x19d20b7c` 两次 `fdiv`，按旋转交换后的宽高）。",
])
callout("warn", "把 4 个矩阵槽位命名为 InvProj_curr/InvView_curr/View_prev/Proj_prev 是与 UE5EA `SceneView.h` 的 FViewMatrices 布局对照得出的**推断**（离线反汇编没有符号）；"
                "公式结构 `R⁻¹·InvVP_curr·VP_prev·R` 与之自洽。复刻时直接用 UE 的 `FViewInfo::ViewMatrices` 对应成员验证即可。")
p("数值示例：1080×2400 视口、`view+0x778 = 2` → `PixelOffsetThreshold = sqrt((2/1080)² + (2/2400)²) ≈ 0.00203`（约 2 像素的 UV 对角长度）。")
h3("4.2 SSAM 顶点/索引缓冲（AllocateSSAMBuffer 0x19d1b504）")
fig(6, "图6：20 字节顶点 [u,v,depth,u,v]（ATTRIBUTE0=float3, ATTRIBUTE1=float2）；顶点网格 (Tx+1)×(Ty+1)，vertexIndex=x·(Ty+1)+y；"
       "索引每 tile (a,b,a+1)+(a+1,b,b+1)，共 6·Tx·Ty 个 uint32；edge 写 (P.uv,P.depth,N.uv)，非 edge 写 (uv,depth,同 uv)。")
ol([
    "入口 `0x19d1ba60` 先调 `0x19d1b504(SSAMMgr, view)`（SSAMMgr 单例由 `0x19d1b4f8` 返回，全局 `0x20300730`）。",
    "取 `[view+0x3048]-[view+0x3040]` 得到视口宽高；`[view+0x2b0] != 0`（旋转）时交换宽高 → 记为 W/H。",
    "`TileSize = r.Mobile.SSAMTileSize`（`0x1f5ab770`，默认 8）；`Tx = ceil(W/TileSize)`、`Ty = ceil(H/TileSize)`（`fcvtps` 于 `0x19d1b69c/0x19d1b6a4`）。",
    "`NumVerts = (Tx+1)·(Ty+1)` → `SSAM+0x30`；字节数 `= 20·NumVerts`；调用 `0x134eeb3c` 创建动态 VB（flags 0xd 等）。",
    "CPU 初值：对每个网格角点写 `{u = col/Tx 截 1, v = row/Ty 截 1, 0, u, v}`（`0x19d1b6e0`–`0x19d1b754`，stride 0x14）；上传后作为默认网格。",
    "`NumIndices = 6·Tx·Ty` → `SSAM+0x34`（uint32，字节 24·Tx·Ty）；对每 tile 顺序写 6 个索引 `(a, b, a+1, a+1, b, b+1)`，`a = y·(Tx+1)+x`、`b = a + (Tx+1)`（`0x19d1b874`–`0x19d1b9a4`）。",
    "缓存键：`(W, H, TileSize, r.Mobile.FindEdge)` 存在 `SSAM+0x28/0x2c/0x38/0x3c`，完全一致直接 return（`0x19d1b5e0`–`0x19d1b618`）。",
    "字段：`+0x00` VB、`+0x20` IB、`+0x30` NumVerts、`+0x34` NumIndices、`+0x40..+0x78` 每帧 RDG 包装（`0x19d1ba60` 里填）。",
])
h3("4.3 SSAM compute（FSSAMCS2 ×9 + FSSAMCS）")
ul([
    "排列：`PER_GROUP_TILE_COUNT{1,2,4,8} × TILESIZE{8,16} × THREADSIZE{8,16}`，二进制字符串里能看到 9 组："
    "`(1,8,8) (1,8,16) (2,8,8) (2,8,16) (2,16,8) (4,8,8) (4,8,16) (8,8,8) (8,8,16)`；另有 `FSSAMCS`（`/Engine/Private/SSAM.usf`，入口 `LocateMaxGradientDepthPos`），"
    "`FSSAMCS2` 的 usf 是 `/Engine/Private/SSAM2.usf`，入口 `LocateSSAMVertex`。",
    "算法（以 `glsl_global/0369_Compute_1ac7fbe2b733.glsl` 为例，16×16 线程组）：`gl_WorkGroupID.xy+1` 对应顶点网格角点，tile 起始像素 `8·(gx+1, gy+1)`（`glsl_global/0369_Compute_1ac7fbe2b733.glsl:25`）；"
    "在 tile 内反复求深度梯度并记录最大值位置 `SharedDepthGradientInfo[16][16]` 与 `SharedDepth[9][9]`；取最大梯度像素 P 与邻点 N（按梯度方向选 x+1 或 y+1），"
    "对两者用 `ReprojectionMatrix` 重投影；若 `length(reproj(P)−reproj(N)) > 4·length(P−N)`（`glsl_global/0369_Compute_1ac7fbe2b733.glsl:111`），写 5 个 float `(P.uv, P.depth, N.uv)`（`glsl_global/0369_Compute_1ac7fbe2b733.glsl:114-118`），"
    "否则写 `(θ点 uv, depth, 同 uv)`（`glsl_global/0369_Compute_1ac7fbe2b733.glsl:124-129`，point 取 tile 内最大梯度像素位置的邻域）。顶点索引 `x·(TileCount.y+1)+y`（`glsl_global/0369_Compute_1ac7fbe2b733.glsl:74`）。",
    "`1346_Compute_6614f76c6e11.glsl` 是另一变体（16×16，入口同名参数不同）：用 `textureGatherOffset`（`glsl_global/1346_Compute_6614f76c6e11.glsl:62`）做深度梯度、5×5 邻域求 min/max；"
    "边缘判据是 `length(reproj(P)−reproj(N)) > PixelOffsetThreshold`（`glsl_global/1346_Compute_6614f76c6e11.glsl:334`），写 5 float 于 `imageStore(ci0, 5·idx …)`（`glsl_global/1346_Compute_6614f76c6e11.glsl:337-341`）。",
    "uniform：`cu_h[5]` = ReprojectionMatrix(4 vec4) + `cu_h[4].xy=Input_ExtentInverse`；`cu_u[2]` = (TileCount, TextureSize)；`SceneDepthTexture`；"
    "`layout(r32f) imageBuffer OutReprojClipPosAndUV`（写目标就是 SSAM VB）。1346 变体多 `cu_u[2].xy=ViewSize`、`cu_h[5].x=PixelOffsetThreshold`、`cu_u[1].x=TileSize`。",
    "开关与 dispatch：`0x19d1ba60` 读 `[0x202fed20]`（`r.Mobile.FindEdge`）选分支；按 `SSAMTileSize/GroupTileCount/SSAMThreadSize` 选 9 个变体之一，"
    "dispatch 尺寸随变体计算；日志 `[oricai] view size : %s || texture size : %s`。",
])
h3("4.4 顶点着色器：FFramePredictVS / FFramePredictWithoutFindEdgeVS")
table(["项", "FFramePredictVS（`glsl_global/0268_Vertex_13e38459d3f8.glsl`）", "WithoutFindEdgeVS（`glsl_global/2641_Vertex_c845657cd4ac.glsl`）"], [
    ["选的时机", "`r.Mobile.FindEdge != 0`", "`r.Mobile.FindEdge == 0`"],
    ["输入", "`ATTRIBUTE0 vec3(u,v,depth)`（`glsl_global/0268_Vertex_13e38459d3f8.glsl:9`）、`ATTRIBUTE1 vec2(u,v)`（`glsl_global/0268_Vertex_13e38459d3f8.glsl:10`）", "同左（`glsl_global/2641_Vertex_c845657cd4ac.glsl:14-15`）"],
    ["uniform", "`vu_h[4]` = ReprojectionMatrix（`glsl_global/0268_Vertex_13e38459d3f8.glsl:5`）", "多 `vu_u[0].xy = TextureSize`（`glsl_global/2641_Vertex_c845657cd4ac.glsl:5`）+ `PrevSceneDepth` sampler"],
    ["深度来源", "直接用 `ATTRIBUTE0.z`（`glsl_global/0268_Vertex_13e38459d3f8.glsl:30`）", "`texelFetch(PrevSceneDepth, ivec3(uv.xy*TextureSize,0))`（`glsl_global/2641_Vertex_c845657cd4ac.glsl:37`）"],
    ["投影与越界", "`ndc = (uv.y 翻转为 1-v)*2-1`；`ReprojectionMatrix·vec4(ndc.x,ndc.y,z,1)`；w 归一化后 `z∈[0,1] && |x|≤1 && |y|≤1` 才有效（`glsl_global/0268_Vertex_13e38459d3f8.glsl:35`）", "同结构（`glsl_global/2641_Vertex_c845657cd4ac.glsl:37` 起）"],
    ["无效时", "gl_Position=(ndc.x,ndc.y,1,1)；`TEXCOORD1=(0,0,0,0)`；有效时 TEXCOORD1=(1,0,0,0)（`glsl_global/0268_Vertex_13e38459d3f8.glsl:46`）", "同左"],
    ["输出", "`TEXCOORD0=ATTRIBUTE1`、`TEXCOORD1=有效标志`；`gl_Position.z = 2z-w`、`.y = -y`（`glsl_global/0268_Vertex_13e38459d3f8.glsl:51-52`）", "同左（`glsl_global/2641_Vertex_c845657cd4ac.glsl:58-59`）"],
])
h3("4.5 像素着色器：FFramePredictPS（glsl_global/0648_Pixel_301695974157.glsl）")
ul([
    "输入：`TEXCOORD0=uv(0..1)`、`TEXCOORD1=有效标志`；`pu_h[11]` = ReprojectionMatrix(4) + InverseReprojectionMatrix(4) + PixelOffsetThreshold + DepthOffsetThreshold + ViewSize + ViewToTextureUV（`glsl_global/0648_Pixel_301695974157.glsl:7-14`）；"
    "`pu_i[2]` = (CanOffset, OutputDebugColor)；`pu_u[0]=ViewSize`；sampler `PrevSceneColor`、`PrevSceneDepth`（`glsl_global/0648_Pixel_301695974157.glsl:7-14`）。",
    "无效（`TEXCOORD1.x < 0.99`，`glsl_global/0648_Pixel_301695974157.glsl:35`）：直接 `texture(PrevSceneColor, uv*ViewToTextureUV)`。",
    "有效：用 `uv*ViewToTextureUV` 采 Prev 深度得 `d_prev`；把当前像素 `gl_FragCoord.xy/ViewSize`（y 翻转）与 `d_prev` 重投影经 `ReprojectionMatrix` 得上一帧 NDC → "
    "再用 `InverseReprojectionMatrix` 与当前像素的 NDC+depth 反投影回本帧 uv `uv_reproj`（GLSL 中 `_99/_105/_116/_122` 段）。",
    "偏移判定（`glsl_global/0648_Pixel_301695974157.glsl:59-62`）：`CanOffset ≥ 0.999` 且 `|d_cur − d_prev| / max(d_cur, d_prev) < DepthOffsetThreshold` 且 `length(uv_cur − uv_reproj) > PixelOffsetThreshold` → "
    "采 `PrevSceneColor@uv_reproj`（`OutputDebugColor==1` 采重投影、`==2` 叠红）；否则回退 `PrevSceneColor@uv_cur`。",
    "输出：`gl_FragDepth = d_prev`（或 `d_cur`）；`SV_Target0 = color`；`SV_Target1 = depth`（`glsl_global/0648_Pixel_301695974157.glsl:88-90`）。",
])
p("C++ 侧参数结构体（离线偏移）：`FFramePredictVS::FParameters` 0x120 字节、ReprojectionMatrix@0x118（setter `0x19d2138c`）；"
  "`WithoutFindEdgeVS` 0x128 字节、ReprojectionMatrix@0x118 / PrevSceneDepth@0x11e / TextureSize@0x122（setter `0x19d21854`）；"
  "`FFramePredictPS` 0x158 字节、PrevSceneColor@0x118 / PrevSceneDepth@0x11c / TheSampler@0x120 / ReprojectionMatrix@0x124 / InverseReprojectionMatrix@0x12a / "
  "PixelOffsetThreshold@0x130 / DepthOffsetThreshold@0x136 / ViewSize@0x13c / CanOffset@0x142 / OutputDebugColor@0x148 / ViewToTextureUV@0x14e（setter `0x19d2141c`）。")
h3("4.6 重投影 draw 的绘制参数（0x19d2085c）")
ul([
    "画法：`vtable[0x3b8]`（DrawIndexedPrimitive）：`IndexBuffer = SSAM+0x20`（`0x19d211f4`）、`NumVertices = SSAM+0x30`（`0x19d211fc`）、`NumPrimitives = SSAM+0x34 / 3`（`0x19d211ec` 的魔数除法 `/3`）。",
    "顶点流：`vtable[0x100]`（SetStreamSource 类）参数来自 `SSAM+0x40` / `SSAM+0x70`（`0x19d22058`–`0x19d22098`）；索引绑定 `SSAM+0x78` → `vtable[0x110]`（`0x19d22130`–`0x19d22158`）。",
    "VS/PS 选择：`r.Mobile.FindEdge`（`0x202fed20`）非 0 → shader 对象 `FFramePredictVS`（`0x202fedb0`），0 → `FFramePredictWithoutFindEdgeVS`（`0x202fef30`）；PS 固定 `FFramePredictPS`（`0x202ff0b0`）。",
    "字符串 `\"Tried to call DrawIndexedPrimitive with null IndexBuffer!\"`（`0x19d21340` 附近）是 IndexBuffer 判空的防御日志。",
    "两次 `0x19d1b4f8`（取 SSAM 单例）夹在调用前，参数 `(x0=SSAM, x1=passCtx, x2=view)`。",
])

h2("五、回写与下一帧消费：Store 的 subpass fetch")
p("**一句话结论**：Store 是一个全屏 pass，用 subpass fetch 读同一个 render pass 已经算好的最终色/深，写到 FP 色/深纹理；两个变体分别对应「深度在真深度附件」和「深度在 color 附件（AuxDepth）」。")
fig(7, "图7：Store<false>（0491）输入附件 idx0=depth（subpassLoad(depth).x）+ idx1=color，输出 loc1=color、loc2=depth；Store<true>（2907）输入附件 idx1=color、idx2=depth-in-color，输出 loc2、loc3。"
       "view+0xf35=0 选 <false>、=1 选 <true>；+0xf35 = 0x10f6f754(view+0x754,1,1,1)&1（平台特性表 0x20143df4 + AuxDepth CVar 覆盖）。")
table(["变体", "条件", "输入附件", "输出 location", "证据"], [
    ["Store<false>", "view+0xf35 = 0", "idx0 = depth（`subpassLoad().x`）、idx1 = color", "loc1 vec4 = color、loc2 float = depth",
     "`vulkan_global_glsl/0491_Pixel_FFramePredictionStoreStaticColorAndDepth_false_2669248389.glsl:5-28`"],
    ["Store<true>", "view+0xf35 = 1", "idx1 = color（input0）、idx2 = depth-in-color（input1.x）", "loc2 vec4 = color、loc3 float = depth",
     "`vulkan_global_glsl/2907_Pixel_FFramePredictionStoreStaticColorAndDepth_true_e2cf1b660f.glsl:5-28`"],
])
h3("5.1 view+0xf35 的来历")
ul([
    "在 `0x108865e8`（37 KB 的 view 初始化函数）`0x10888640` 处：`w1 = view+0x754`（feature id），`w2 = 1`，`w3 = 1` → `bl 0x10f6f754` → 返回值 `& 1` 存 `view+0xf35`（`0x1088864c`）。",
    "`0x10f6f754` 是「平台特性表（`0x20143df4`，每条 0x30 字节，按平台对 u32×2 匹配）+ CVar 覆盖」的查询函数；它缓存的 CVar 有 "
    "`r.Mobile.ForceEnableAuxDepth`、`r.Mobile.ForceDisableAuxDepth`、`r.Mobile.ForceAuxDepthResolve`、`r.Mobile.FramePrediction`、`r.Mobile.FastTrans`、`r.MobileHDR`、`r.MobileShadingPath`。",
    "`view+0xf35` 另在 `0x1a051c00` 决定 RT 绑定标志选 `0x400` 还是 `0xc00`（`0x1a051c04`–`0x1a051c1c`），所以 Store 变体必须与 RT 布局配套。",
])
h3("5.2 下一帧的消费与关闭路径")
ul([
    "下一帧 `FFramePredictPS` 把 FP 色/深纹理当 `PrevSceneColor/PrevSceneDepth` 采样；`FFramePredictWithoutFindEdgeVS` 对 `PrevSceneDepth` 做 texelFetch。",
    "`FramePredictionSceneColorMobileReproj`（+0x2e0）只在值 ==2 时分配并在 `0x104f8738` 的 ==2 分支与 `0x1a051770` 的 `(值&~1)==2` 分支中被引用（`0x1a051c98`/`0x1a051cf0` 读字段）。",
    "关闭时（值 0）：预测纹理不分配（字段为 null），`0x1a051770`/`0x104f8738` 对字段判空跳过 ②④ 步，pass 名回退 `SceneColorRendering`。",
])

fig(8, "图8：帧 N−1 Store → 帧 N SSAM（8×8 tile 定顶点）→ 重投影（VS 投上一帧、PS 逐像素采样 Prev）→ BasePass 深度测试覆盖 → 帧 N Store 回写；关闭（r.Mobile.FramePrediction=0）时不分配纹理、判空跳过 ②④ 步。")
h2("六、Shader 逐个拆：文件、入口、复用与调试")
table(["Shader（类型对象地址）", "源文件 / 入口", "GLES 文件", "作用与要点"], [
    ["FFramePredictVS `0x202fedb0`", "`/Engine/Private/FramePrediction.usf` · `FramePredictionVS`", "`glsl_global/0268_Vertex_13e38459d3f8.glsl`",
     "FindEdge 开：ATTRIBUTE0.z 作 depth；`ReprojectionMatrix` 投；越界退化 + TEXCOORD1 flag"],
    ["FFramePredictWithoutFindEdgeVS `0x202fef30`", "`/Engine/Private/FramePredictionDebug.usf` · `FramePredictionWithoutFindEdgeVS`", "`glsl_global/2641_Vertex_c845657cd4ac.glsl`",
     "从 PrevSceneDepth texelFetch 取 depth"],
    ["FFramePredictPS `0x202ff0b0`", "`/Engine/Private/FramePrediction.usf` · `FramePredictionPS`", "`glsl_global/0648_Pixel_301695974157.glsl`",
     "逐像素重投影 + 阈值；写 `gl_FragDepth`、`SV_Target0` 色、`SV_Target1` 深"],
    ["FFramePredictionStoreStaticColorAndDepth<false/true> `0x202ff230/0x202ff3b0`", "`/Engine/Private/FramePredictionStoreColorAndDepth.usf` · `StoreStaticColorAndDepthPS`",
     "GLES 体为空（`0615`/`1654`）；Vulkan 反编译 `0491`/`2907`", "subpass fetch 读色/深 → 写 FP 纹理"],
    ["FFramePredictionOutputSceneColorDiff `0x202ff530`", "`/Engine/Private/OutputFramePredictSceneColorDiff.usf` · `OutputSceneColorDiff`", "`glsl_global/2315_Pixel_ae51920bd3ce.glsl`",
     "`mix(vec4(1), vec4(0,0,0,1), abs(0.1B+0.3R+0.6G)<0.02)`（`glsl_global/2315_Pixel_ae51920bd3ce.glsl:18`）；参数 PredictSceneColor/TheSampler/ViewSize"],
    ["FFramePredictErrorRate `0x202ff6b0`", "`/Engine/Private/FramePredictErrorRateCalculate.usf` · `CalculateMain`", "`glsl_global/2494_Compute_bbcdadb3a4d5.glsl`",
     "8×8 线程组数 `R>0.9` 像素（`glsl_global/2494_Compute_bbcdadb3a4d5.glsl:21`）→ `uimageBuffer ErrorRateInfoUAV`（`glsl_global/2494_Compute_bbcdadb3a4d5.glsl:52`）；参数 SceneColorTexture/TextureSize/GroupCount"],
    ["FSSAMCS2 ×9 `0x202ff9b0…0x203005b0`", "`/Engine/Private/SSAM2.usf` · `LocateSSAMVertex`", "`0369`、`0399`、`0923`、`0933`、`0984`、`1346`、`1614`、`1620`、`2132`、`2363`",
     "9 个排列；每 tile 5 float 顶点；1346 为 gather+5×5 变体"],
    ["FSSAMCS `0x202ff830`", "`/Engine/Private/SSAM.usf` · `LocateMaxGradientDepthPos`", "（无独立 GLES 导出，位对象 0x19d6beb0 注册）", "非 FindEdge 的简化变体"],
])
p("补充要点（复刻时需要对齐的参数）：")
ul([
    "`FFramePredictPS` 的结构体偏移见 §4.5；`FFramePredictErrorRate` 的 FParameters：SceneColorTexture、TheSampler、ErrorRateInfoUAV、TextureSize、GroupCount（构造 `0x19d3557c`）。",
    "`FFramePredictionOutputSceneColorDiff` 的 FParameters：PredictSceneColor、TheSampler、ViewSize（构造 `0x19d354d4`）。",
    "SSAM2 的 FParameters（构造 `0x19d35654`）：SceneDepthTexture、TheSampler、OutReprojClipPosAndUV、TileCount、TileSize、TextureSize、ReprojectionMatrix、Input_ExtentInverse、"
    "PixelOffsetThreshold、ViewSize、ViewToTextureUV、TextureToViewUV。",
    "Store 变体对应的 PS 参数只需 subpass input（无额外 uniform）；两个变体在 `0x19d22ef8` 里按 `[x20+0xf35] & 1` 选 shader 对象（`0x202ff230` / `0x202ff3b0`）。",
    "`gl_Position.z = 2z-w; gl_Position.y = -y` 与 PS 里 `uv.y = 1-uv.y` 是 DFM 在 GLES/Vulkan 下的 API 约定补偿，移植到 UE5 时要按 UE 的裁剪空间/UV 原点改。",
])

h2("七、CVar 与 PerfGear 配置总表")
p("Manager 侧与渲染侧分为两组注册：Manager 组注册函数 `0x14a5b104`（`perfgear.*` 与 `r.Mobile.FramePredict*`）；渲染/CVar 组注册函数 `0x19d6beb0`（SSAM/PS/ProcessBit 等）。"
  "完整默认值/地址见 §2.2 表。PerfGear 侧（`F:/dfm_perfgear_tools/perfgear_settings.txt`）：")
table(["PerfGear 行名 / ConsoleName", "设置值", "来源行"], [
    ["perfgear.use_frame_predict", "各档 0；模式覆盖 InGame/InBlastingGame/InMPGame = 1，OutGame/Lobby = 0", "perfgear_settings.txt:189"],
    ["perfgear.frame_predict_fps_limit", "70（6 档同值）", "perfgear_settings.txt:198"],
    ["r.Mobile.FramePredictLoadBalancing", "0", "perfgear_settings.txt:195"],
    ["r.Mobile.FindEdge", "1", "perfgear_settings.txt:196"],
    ["r.Mobile.GroupTileCount", "4", "perfgear_settings.txt:197"],
    ["r.Mobile.FramePredictFindEdgeCheck", "1", "perfgear_settings.txt:199"],
])
p("注意：`DefaultEngine.ini` 里没有 `r.Mobile.FramePrediction` 相关条目，开关完全由 Manager 运行期写入（或控制台手动）。")

h2("八、复刻到 S1Game（UE5.5）的落地映射")
p("**一句话结论**：DFM 这套是「4.26 魔改 RHI + 自定义 RDG 包装 + 自定义 subpass/AuxDepth」，S1Game 是 UE5.5 原生 RDG；逻辑（算法、阈值、shader 公式、矩阵）可以 1:1 搬，管线挂接处用 UE5.5 RDG 原生 API 重写，subpass fetch 视 S1Game 移动端能力用原生 Subpass 或两次全屏拷贝替代。")
table(["DFM 组件", "UE5.5 / S1Game 落点", "注意事项"], [
    ["UGPFramePredictManager（GameInstanceSubsystem）", "S1Game 侧新建 `UGameInstanceSubsystem`（或挂到现有 manager）", "状态源换成 S1Game 自己的缩放/载具/游泳/跳伞/近水/禁图表；没有的项常量 false"],
    ["r.Mobile.FramePrediction（0/1/2/3）", "同名或改名 CVar + 静态缓存（tick 写入全局，view 拷贝）", "值 1/2/3 的分支可保留但先只实现 1"],
    ["FSceneRenderTargets 字段 +0x2d0/+0x2d8/+0x2e0", "S1Game 的 scene targets 管理或自建 RDG 纹理池", "格式对齐 S1Game mobile scene color / aux depth；尺寸=视口"],
    ["SceneColor pass 内的 4 步（0x1a051770 / 0x104f8738）", "在 S1Game 的 mobile base pass / scene color RDG pass 中 `AddPass` 或同 pass 内 draw", "顺序：SSAM → 重投影 draw → BasePass → Store；bit0/1/2 可映射成 3 个 CVar 或一个位掩码"],
    ["SSAM VB/IB（AllocateSSAMBuffer 0x19d1b504）", "RDG buffer（VB 作 vertex buffer + RW buffer 双用）", "顶点 5 float、索引 uint32、缓存键 (W,H,Tile,FindEdge)；SSAM compute 写 VB"],
    ["FFramePredictVS/PS（0268/2641/0648）", "新建 FGlobalShader / FGlobalShaderPS 类 + .usf", "去掉 DFM 的 GLES/Vulkan NDC 补偿（z=2z-w, y=-y），深度约定对齐 UE5 reversed-Z"],
    ["Store<false/true>（0491/2907）", "优先用 S1Game 移动端已有的 subpass fetch 能力；没有则拆两个全屏 PS（读 scene color + depth resolve）", "view+0xf35 换成 S1Game 的 AuxDepth 判定"],
    ["ReprojectionMatrix", "`FViewInfo::ViewMatrices`（当前）+ PrevViewInfo（上一帧）+ 屏幕旋转 R", "`R⁻¹ · InvVP_curr · VP_prev · R`；`InverseReprojectionMatrix = Inverse(.)`"],
    ["SSAM 9 变体", "1~2 个变体即可（如 tile 8/thread 16×16 + gather 变体）", "SSAMTileSize/GroupTileCount/SSAMThreadSize/SSAMMode/SSAMInitType 可裁剪"],
])
ol([
    "**Manager**：照 §二 状态机实现，CVar 沿用同名（注册 flags 尽量对齐，`r.FramePredictionProcessBit` 默认 7）；先在 S1Game 里把开关跑通（日志打印 Enable/Disable）。",
    "**纹理**：在 S1Game 的 scene render target 申请逻辑里按 `r.Mobile.FramePrediction` 建 `FramePredictionSceneColorMobile` / `FramePredictionSceneDepthMobile`（值 2 再加 Reproj 色），尺寸=视口，格式对齐 scene color / depth-in-color。",
    "**SSAM 缓冲**：按 §4.2 实现 CPU 侧 VB/IB 生成 + 缓存；在 RDG 里作为 vertex buffer 与 RW buffer（UAV）双绑。",
    "**Shader 移植**：把 0268/2641/0648/SSAM2/Store/Diff/ErrorRate 移植成 .usf，uniform 名/顺序照 §4/§六 参数表；注意去掉 `gl_Position.z = 2z-w`、`y=-y`、`uv.y=1-uv.y` 这类 GLES/Vulkan 约定补偿，改成 UE5 的裁剪空间与 UV 约定（UE5 深度 reverse-Z）。",
    "**挂接**：在 S1Game 的 mobile scene color / base pass RDG pass 内按 bit0/1/2 插入三步，重投影 draw 与 BasePass 同 pass 且严格在 BasePass 之前；Store 在 BasePass 之后。若 S1Game 没有 subpass fetch，Store 用两个全屏 PS（读 scene color、depth resolve）等价替代。",
    "**闭环**：下一帧把 FP 色/深纹理作为 PrevSceneColor/PrevSceneDepth 传给 PS/VS；验证方式：`r.Mobile.FramePrediction=1` 时抓 RenderDoc 确认 `FramePredictRendering` pass 名、SSAM dispatch、重投影 draw、Store draw 存在且顺序正确。",
])
callout("warn", "移植时最容易踩的两个约定差异：(1) DFM 的 depth 是 [0,1] 正向（`z=depth` 直接进 `ReprojectionMatrix`，`gl_FragDepth=d_prev`），UE5.5 是 reverse-Z，"
                "重投影时 z 要先用当前视图矩阵反算到世界/上一帧再用上一帧矩阵重算，不能直接把 0..1 的 z 当 NDC z；(2) DFM 的 `UV` 是左上原点，`uv.y=1-y` 出现两处，"
                "UE5 的 UV 原点也在左上但 NDC y 向上，改 shader 时保证「屏幕 uv ↔ NDC ↔ 上一帧 uv」三条互逆变换一致即可。")

h2("九、边界与未确认项")
ul([
    "`passCtx+0x20` 的对象类名与 `vtable[0x420]` 符号未定；已知它返回「本帧是否走帧预测渲染」，结果缓存到 `0x20150b10`，决定 `passCtx+0x20e`（pass 名 + 是否发行重投影 draw）。",
    "`r.Mobile.FramePrediction` 取值 2/3 的写入者未找到：Manager `SetEnableFramePredict`（`0x10c05b60`）只写 `\"%d\"` 的 0/1；PerfGear/ini 里也没有该 cvar 的配置项；2/3 是渲染端预留/调试分支。",
    "三张预测纹理的精确 `EPixelFormat` 与 `TexCreate_*` 位名没对到名字：desc 里看到 flags `0x209`（条件追加 `0x10000`）、depth 侧格式常量 `0x15`、以及 `0x400/0xc00`（view+0xf35 选）等常量，但没有 EPixelFormat 枚举名映射。",
    "OutputSceneColorDiff（`0x19d227a4`）与 ErrorRate（`0x2494`）的最终消费端未找到（未见回读，倾向纯调试/统计）。",
    "全局 `[0x201448d8]` 对象类名未定：按调用形态判断为 RHI 即时命令列表包装（`vtable[0x400]`≈BeginRenderPass、`[0x3b8]`=DrawIndexedPrimitive、`[0x100]`=SetStreamSource、`[0x110]`=SetIndexBuffer、`[0x230]`≈SetShaderTexture）。",
    "`r.Mobile.FramePredictFindEdgeCheck`（`0x1f2ed58c`）、`r.Mobile.FramePredictFindEdgeLimit`（`0x1f2ed590`）、`r.Mobile.SSAMMode/SSAMInitType`、`r.MobileFPComputeOffset/FPPixelOffset`、`r.Mobile.FramePredictLoadBalancing`、`r.Mobile.EnableTranslucentFramePredict`、`r.Mobile.DisablePredictMoveableStaticMesh` 的引用点在本次静态追踪里没有定位到（注册地址已知），推测在 SSAM 变体选择/Shading 或半透路径。",
    "`[view+0x754]`（0x10f6f754 的 feature id）、`[view+0x778]`（像素单位的偏移常量，进 PixelOffsetThreshold）的符号名未定。",
    "BasePass 是否针对预测结果做了额外的几何裁剪/跳过，本次未验证（只确认了顺序：重投影 draw 在 PreZ/BasePass 之前）。",
    "FViewMatrices 的 4 个槽位命名（InvProj_curr / InvView_curr / View_prev / Proj_prev）是与 UE5EA SceneView.h 对照的推断；公式本身（乘法顺序、R 的构造、Inverse）是反汇编逐指令确认的。",
])
p("未确认项的收口方式：在真机把 `r.Mobile.FramePrediction 1`（或 2）打开跑一帧，用 RenderDoc/Perfetto 抓一次 `FramePredictRendering` pass，即可实测 RT 布局、格式、"
  "SSAM dispatch 与 Store 变体；`passCtx+0x20` 与 `[0x201448d8]` 的类名可在有符号/带调试信息的版本或通过 RTTI 交叉验证。")

h2("参考资料")
ul([
    "离线逆向工具箱：`F:/dfm-re-kit.tar/dfm-re-kit`（`artifacts/pak_parsed/glsl_global/`、`vulkan_global_glsl/`、`artifacts/symbols/libUE4.names.json`、`binaries/1.201.37119.49/libUE4.fix.so` / `libUE4.mem.bin`）。",
    "PerfGear 配置：`F:/dfm_perfgear_tools/perfgear_settings.txt`、`json/AndroidDFMPerfGearSettings.json`。",
    "GLSL 文件：`glsl_global/0268_Vertex_13e38459d3f8.glsl`、`2641_Vertex_c845657cd4ac.glsl`、`0648_Pixel_301695974157.glsl`、`0615_*`、`1654_*`、`2315_Pixel_ae51920bd3ce.glsl`、`2494_Compute_bbcdadb3a4d5.glsl`、`0369/0399/0923/0933/0984/1346/1614/1620/2132/2363_Compute_*.glsl`。",
    "Vulkan 反编译：`vulkan_global_glsl/0491_Pixel_FFramePredictionStoreStaticColorAndDepth_false_2669248389.glsl`、`2907_Pixel_FFramePredictionStoreStaticColorAndDepth_true_e2cf1b660f.glsl`。",
    "关键函数地址（libUE4.fix.so）：Manager `0x10c05b60/0x10c0526c/0x10c047b4/0x14a0ecd8/0x10c059e8/0x10c054fc`；渲染 `0x10acb618`、`0x1a051770`、`0x104f8738`、"
    "`0x19d1b504`、`0x19d1ba60`、`0x19d2085c`、`0x19d22ef8`、`0x19d227a4`、`0x10f6f754`、`0x1053be60`、`0x13408324`、`0x1a238988`、`0x1a23934c`、`0x1a238e9c`；"
    "全局：`0x200e0830`（FramePrediction 缓存）、`0x20300730`（SSAM 单例）、`0x1f5abd8c`（ProcessBit）、`0x1f5ab770~0x1f5ab7a0`（渲染 CVar）、`0x1f2ed574~0x1f2ed59c`（Manager CVar）。",
    "配套记忆：`C:/Users/djangozhang/.tclaude/projects/D--GR-DevTest/memory/dfm-frame-prediction-analysis.md`。",
])


# =============================== 渲染器 ===============================
INLINE_CODE = re.compile(r"`([^`]+)`")
INLINE_BOLD = re.compile(r"\*\*([^*]+)\*\*")


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inline_html(s):
    s = esc(s)
    s = INLINE_CODE.sub(lambda m: "<code>" + m.group(1) + "</code>", s)
    s = INLINE_BOLD.sub(lambda m: "<strong>" + m.group(1) + "</strong>", s)
    return s


STYLE = """:root{--bg:#0f1420;--panel:#161d2e;--panel2:#1c2540;--line:#2a3552;--txt:#dbe4f5;--dim:#8b96b5;--acc:#35d0a5;--warn:#f0b95c;--bad:#f07c7c;--info:#5aa7ff}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg);color:var(--txt);font-family:"Segoe UI",system-ui,-apple-system,sans-serif;line-height:1.65;padding:32px 20px 80px}
.wrap{max-width:1080px;margin:0 auto}
h1{font-size:25px;margin-bottom:6px}
.sub{color:var(--dim);font-size:13px;margin-bottom:22px}
h2{font-size:18px;margin:34px 0 14px;padding-left:10px;border-left:4px solid var(--acc)}
h3{font-size:15px;margin:18px 0 8px;color:var(--info)}
p{font-size:13.5px;margin:8px 0}
ul,ol{font-size:13.5px;margin:8px 0 8px 22px}li{margin:4px 0}
.stage{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin:14px 0;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px;margin:12px 0}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-weight:600;font-size:12px;white-space:nowrap}
td,th{overflow-wrap:anywhere}
td code{word-break:break-all}
code{font-family:Consolas,monospace;font-size:12px;background:var(--panel2);padding:1px 5px;border-radius:4px;color:var(--txt)}
pre{background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:14px;margin:12px 0;overflow-x:auto;font-family:Consolas,monospace;font-size:12px;line-height:1.55;color:var(--txt)}
.mono{font-family:Consolas,monospace;font-size:12px;color:var(--dim);word-break:break-all}
.callout{border-radius:10px;padding:13px 16px;margin:14px 0;font-size:13.5px}
.callout.good{background:rgba(53,208,165,.10);border:1px solid rgba(53,208,165,.35)}
.callout.warn{background:rgba(240,185,92,.10);border:1px solid rgba(240,185,92,.35)}
.lead{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--acc);border-radius:10px;padding:14px 16px;margin:18px 0;font-size:13.5px}
.cap{color:var(--dim);font-size:12px;margin:-6px 0 18px;text-align:center}
</style>"""


def render_html():
    out = []
    out.append('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
               '<meta name="viewport" content="width=device-width,initial-scale=1">')
    out.append("<title>" + esc(TITLE) + "</title><style>\n" + STYLE + "</head><body><div class=\"wrap\">")
    out.append("<h1>" + esc(TITLE) + "</h1>")
    out.append('<div class="sub">' + esc(SUB) + "</div>")
    out.append('<div class="lead">' + LEAD + "</div>")
    sec = 0
    toc = []
    for b in C:
        if b[0] == "h2":
            sec += 1
            title = b[1]
            anchor = "s%d" % sec
            toc.append((anchor, title))
    # TOC as plain line (not H2)
    out.append('<p style="font-size:12.5px;color:#8b96b5">目录：' +
               " · ".join('<a style="color:#5aa7ff;text-decoration:none" href="#%s">%s</a>' % (a, esc(t)) for a, t in toc) + "</p>")
    sec = 0
    for b in C:
        k = b[0]
        if k == "h2":
            sec += 1
            out.append('<h2 id="s%d">%s</h2>' % (sec, inline_html(b[1])))
        elif k == "h3":
            out.append("<h3>" + inline_html(b[1]) + "</h3>")
        elif k == "p":
            out.append("<p>" + inline_html(b[1]) + "</p>")
        elif k in ("ul", "ol"):
            out.append("<%s>" % k)
            for it in b[1]:
                out.append("<li>" + inline_html(it) + "</li>")
            out.append("</%s>" % k)
        elif k == "table":
            out.append("<table><thead><tr>" + "".join("<th>" + inline_html(h) + "</th>" for h in b[1]) + "</tr></thead><tbody>")
            for row in b[2]:
                out.append("<tr>" + "".join("<td>" + inline_html(c) + "</td>" for c in row) + "</tr>")
            out.append("</tbody></table>")
        elif k == "code":
            out.append("<pre>" + esc(b[2]) + "</pre>")
        elif k == "callout":
            out.append('<div class="callout %s">%s</div>' % (b[1], inline_html(b[2])))
        elif k == "fig":
            fn, cap = FIGS[b[1]]
            svg = open(os.path.join(HERE, fn), encoding="utf-8").read()
            out.append('<div class="stage">' + svg + "</div>")
            out.append('<div class="cap">' + esc(cap) + "</div>")
    out.append("</div></body></html>")
    return "\n".join(out)


def render_md():
    out = ["# " + TITLE, "", "**逆向对象** " + SUB.split("｜")[0].replace("逆向对象 ", "") +
           " ｜ **证据来源** " + SUB.split("｜")[1].replace("证据来源 ", ""), ""]
    # lead: strip html tags
    lead_plain = re.sub(r"<[^>]+>", "", LEAD).replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
    out += [lead_plain, "", "**目录**", ""]
    n = 0
    for b in C:
        if b[0] == "h2":
            n += 1
            out.append("%d. %s" % (n, b[1]))
    out.append("")
    for b in C:
        k = b[0]
        if k == "h2":
            out += ["## " + b[1], ""]
        elif k == "h3":
            out += ["### " + b[1], ""]
        elif k == "p":
            out += [b[1], ""]
        elif k == "ul":
            out += ["- " + it for it in b[1]] + [""]
        elif k == "ol":
            out += ["%d. %s" % (i + 1, it) for i, it in enumerate(b[1])] + [""]
        elif k == "table":
            out.append("| " + " | ".join(b[1]) + " |")
            out.append("|" + "|".join(["---"] * len(b[1])) + "|")
            for row in b[2]:
                out.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
            out.append("")
        elif k == "code":
            out += ["```" + b[1], b[2], "```", ""]
        elif k == "callout":
            out += ["> " + b[2], ""]
        elif k == "fig":
            fn, cap = FIGS[b[1]]
            line = "（" + cap + "）"
            if b[2]:
                line += "：" + b[2]
            out += [line, ""]
    return "\n".join(out)


if __name__ == "__main__":
    html = render_html()
    md = render_md()
    open(os.path.join(AIDOC, BASENAME + ".html"), "w", encoding="utf-8", newline="\n").write(html)
    open(os.path.join(AIDOC, BASENAME + ".md"), "w", encoding="utf-8", newline="\n").write(md)
    print("html", len(html), "md", len(md))
