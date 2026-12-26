# -*- coding: utf-8 -*-
"""生成帧预测文档的 8 张 SVG 图。"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from svgkit import Svg, ACC, WARN, BAD, INFO, DIM, TXT, LINE, PANEL, PANEL2, lbl

HERE = os.path.dirname(os.path.abspath(__file__))


def pill(s, x, y, text, color=INFO, w=46, h=18):
    s.rect(x, y, w, h, fill=PANEL2, stroke=color, rx=9, sw=1)
    s.text(x + w / 2, y + 13, text, fs=10.5, fill=color, anchor="middle")


def fig1():
    s = Svg(1000, 580, "图1")
    s.title("图1  帧预测全景：Manager→cvar→SceneColor pass 四段式→下一帧复用")
    # Row 1
    s.box(20, 40, 216, 96, "UGPFramePredictManager",
          ["Tick 0x14a0ecd8 · 0xd0 字节", "CheckCameraMoveDiff /", "CheckCanUseFramePredict"],
          stroke=ACC, line_fs=10.5)
    s.arrow(238, 88, 258, 88, ACC)
    s.box(260, 40, 226, 96, "r.Mobile.FramePrediction",
          ["SetEnableFramePredict 0x10c05b60", "写 \"%d\" → 0 / 1", "取值: 0关 1色+深 2+Reproj 3新路径"],
          stroke=ACC, line_fs=10.5)
    s.arrow(488, 88, 508, 88, ACC)
    s.box(510, 40, 220, 96, "引擎 tick 0x108f40f4",
          ["GetInt() → 全局 0x200e0830", "view 初始化拷入 view+0x3000", "（0x107a217c）"],
          stroke=ACC, line_fs=10.5)
    s.arrow(732, 88, 752, 88, ACC)
    s.box(754, 40, 226, 96, "FMobileSceneRenderer 0x10acb618",
          ["[view+0x3000]==3 → 0x1a051770", "其余(0/1/2) → 0x104f8738", "同一条 SceneColor 渲染 pass"],
          stroke=ACC, line_fs=10.5)

    # Pass panel
    s.rect(20, 152, 960, 300, fill=PANEL, stroke=LINE, rx=12)
    s.text(34, 172, "SceneColor 渲染 pass（同一 RenderPass，pass 名由 passCtx+0x20e 选 FramePredictRendering / SceneColorRendering）",
           fs=12.5, fill=TXT, weight="600")
    y = 224
    pill(s, 40, 186, "bit0", INFO)
    pill(s, 278, 186, "bit1", INFO)
    pill(s, 772, 186, "bit2", INFO)
    s.box(34, y, 208, 100, "① SSAM compute",
          ["0x19d1ba60 · FSSAMCS2 ×9 排列", "读 SceneDepthTexture", "写 OutReprojClipPosAndUV", "(r32f imageBuffer = 顶点缓冲)"],
          stroke=INFO, line_fs=10.5)
    s.box(268, y, 226, 100, "② 重投影网格 draw",
          ["0x19d2085c · FFramePredictVS/PS", "读 PrevSceneColor / PrevSceneDepth", "写 RT0=色 SV_Target0、", "SV_Target1=深度(float)、gl_FragDepth"],
          stroke=INFO, line_fs=10.5)
    s.box(520, y, 226, 100, "③ BasePass 几何（原有）",
          ["PreZ 0x19fbbf10", "0x19fb96e0 / 0x1a052a98", "深度测试盖在重投影底图上", "（bit 无门控，始终跟随）"],
          stroke=DIM, line_fs=10.5)
    s.box(772, y, 196, 100, "④ Store 全屏 0x19d22ef8",
          ["Store<true|false> 全屏", "subpass fetch 最终色/深", "→ FP 色/深纹理", "view+0xf35 选变体"],
          stroke=INFO, title_fs=11.5, line_fs=10.5)
    s.arrow(244, 274, 266, 274, ACC)
    lbl(s, 255, 218, "VB+IB", ACC, 10, "middle")
    s.arrow(496, 274, 518, 274, ACC)
    lbl(s, 507, 218, "色+深", ACC, 10, "middle")
    s.arrow(748, 274, 770, 274, ACC)
    lbl(s, 758, 218, "最终帧", ACC, 10, "middle")

    # texture row inside panel
    ty = 346
    s.box(34, ty, 290, 86, "FramePredictionSceneColorMobile",
          ["FSceneRenderTargets +0x2d0 · 创建 0x1a238988", "r.Mobile.FramePrediction ∈{1,2} 分配", "最终 scene color 拷贝 → 下一帧 Prev 色"],
          stroke=WARN, line_fs=10.5)
    s.box(336, ty, 290, 86, "FramePredictionSceneDepthMobile",
          ["FSceneRenderTargets +0x2d8 · 创建 0x1a23934c", "同上分配条件", "最终深度 → 下一帧 Prev 深度"],
          stroke=WARN, line_fs=10.5)
    s.box(638, ty, 330, 86, "FramePredictionSceneColorMobileReproj",
          ["FSceneRenderTargets +0x2e0 · 创建 0x1a238e9c", "仅 r.Mobile.FramePrediction == 2 分配", "（值 2/3 的写入者未在正式路径找到）"],
          stroke=WARN, line_fs=10.5)

    # feedback: Store 输出 → 下一帧输入（走面板外侧，不压正文）
    s.poly([(968, 274), (992, 274), (992, 519), (626, 519)], ACC, 1.6, dash="5 4")
    lbl(s, 986, 476, "写回", ACC, 11, "end")
    s.box(260, 488, 364, 62, "", ["下一帧：FP 色/深纹理作为 FFramePredictPS/VS 的", "PrevSceneColor/PrevSceneDepth 采样输入"],
          stroke=ACC, line_fs=10.5)
    s.arrow(442, 488, 442, 456, ACC, 1.6, dash="5 4")
    lbl(s, 450, 478, "下一帧 → 进入 pass 的 ② 采样输入", ACC, 10.5)
    s.save(os.path.join(HERE, "fig1_overview.svg"))


def fig2():
    s = Svg(1000, 660, "图2")
    s.title("图2  UGPFramePredictManager 每帧门控链（Tick 0x14a0ecd8）")
    cx, bw = 40, 400
    s.box(cx, 40, bw, 40, "每帧 Tick（0x14a0ecd8）", [], stroke=ACC)
    s.arrow(cx + bw / 2, 80, cx + bw / 2, 96, ACC)
    y = 96
    s.box(cx, y, bw, 44, "① 检查 perfgear.enable_frame_predict_check", ["=0 → 直接 return"], stroke=LINE)
    s.arrow(cx + bw / 2, y + 44, cx + bw / 2, y + 62, ACC)
    y += 62
    s.box(cx, y, bw, 58, "② UpdateAverageFPS (0x10c059e8)",
          ["每 1.0 s：FPSCount=CurFPSCount; CurFPSCount=0", "水/FindEdge 查询节流标志 0.3 s / 0.1 s"], stroke=LINE)
    s.arrow(cx + bw / 2, y + 58, cx + bw / 2, y + 76, ACC)
    y += 76
    s.box(cx, y, bw, 46, "③ perfgear.enable_power_opt != 0 ?", ["=0 → SetEnableFramePredict(0)"], stroke=WARN)
    s.arrow(cx + bw / 2, y + 46, cx + bw / 2, y + 64, ACC)
    y += 64
    s.box(cx, y, bw, 46, "④ perfgear.use_frame_predict != 0 ?", ["=0 → SetEnableFramePredict(0)+ResetStatus"], stroke=WARN)
    s.arrow(cx + bw / 2, y + 46, cx + bw / 2, y + 64, ACC)
    y += 64
    s.box(cx, y, bw, 62, "⑤ CheckCameraMoveDiff (0x10c047b4)",
          ["受 r.Mobile.FramePredictEnableLimit 门控", "旋转差 ≤ 1000° · 位移 ≤ 100 · 近水≤1500 → bNearWater", "→ CamMovementValid；bIgnoreFindEdge 查 0x11e3e510"], stroke=WARN, line_fs=10.5)
    s.arrow(cx + bw / 2, y + 62, cx + bw / 2, y + 80, ACC)
    y += 80
    s.box(cx, y, bw, 78, "⑥ CheckCanUseFramePredict (0x10c0526c)",
          ["t.maxFPS ≥ 90 · !Zoom · !OpenGL · !JetVehicle · !Swimming", "FPSCount ≥ perfgear.frame_predict_fps_limit (85 / PerfGear 70)", "CamMovementValid · !ForbiddenMap · !ParachuteOrGlide"], stroke=ACC, line_fs=10.5)
    s.arrow(cx + bw / 2, y + 78, cx + bw / 2, y + 96, ACC)
    y += 96
    s.box(cx, y, bw, 44, "SetEnableFramePredict(v) 0x10c05b60",
          ["v = 结果 & 1 → r.Mobile.FramePrediction = \"%d\""], stroke=ACC)

    rx = 500
    s.box(rx, 40, 460, 118, "CheckCanUseFramePredict 否决原因 → 遥测状态码",
          ["1 ok / 2 zoom / 3 opengl / 4 jet / 5 swim", "6 fps 不足 / 7 相机运动超限 / 8 禁图 / 9 跳伞滑翔",
           "perfgear.enable_frame_predict_stat_upload 开时上报", "结构: 0x10cef864(1, [0x200f6bf0])"], stroke=INFO)
    s.box(rx, 170, 460, 132, "SetEnableFramePredict 写 cvar 细节",
          ["bSupport32AuxDepthResolve(0xc2)=1：Set(\"%d\", 0x8000000)",
           "bSupport32AuxDepthResolve=0 且开启：先动 r.MobileMSAA", "  vtable[0xb0]，再 Set(\"%d\", 0xa000000)",
           "LastFramePredict(this+0x40) 去重，只写 0 / 1", "日志 [oricai] Enable/Disable Frame Predict!!!"], stroke=LINE)
    s.box(rx, 314, 460, 118, "相机/状态输入点（外部事件）",
          ["OnZoomStateChanged 0x11738c90 · OnJetVehicleStateChanged 0x1581bae0",
           "OnGlobalSwimmingStateChanged 0x12438524", "OnGlobalParachuteOrGlideStateChanged 0x1581ba34",
           "OnGameFlowStageEnter 0x11fd8104 · Leave 0x1204fd90",
           "禁图 DataTable /Game/DataTables/FramePredictBlackMapList"], stroke=DIM, line_fs=10.5)
    s.box(rx, 444, 460, 118, "阈值常量（文件默认值）",
          ["frame_predict_fps_limit 85 (0x1f2ed574) · 运行时 PerfGear 70",
           "FramePredictRotateLimit 1000.0 · YLimit 100.0 (0x1f2ed584/588)",
           "FramePredictNearWaterLimit 1500.0 (0x1f2ed594)",
           "FramePredictFindEdgeCheck 1 · FindEdgeLimit 0.8 (0x1f2ed58c/590)"], stroke=LINE)
    s.save(os.path.join(HERE, "fig2_manager.svg"))


def fig3():
    s = Svg(1000, 360, "图3")
    s.title("图3  r.FramePredictionProcessBit（0x1f5abd8c，ldrb 读，默认 7）：bit0/1/2 控制三段子流程")
    x0, y0, h = 40, 74, 54
    s.text(40, 58, "容器宽度 8 bit（ldrb [0x1f5abd8c]）· MSB 在左", fs=11.5, fill=DIM)
    segs = [(7, 3, 575, "bit[7:3] 未用（无引用，恒 0）", LINE, DIM),
            (2, 2, 115, "bit2", INFO, TXT),
            (1, 1, 115, "bit1", INFO, TXT),
            (0, 0, 115, "bit0", WARN, TXT)]
    x = x0
    for hi, lo, ww, name, col, tc in segs:
        s.rect(x, y0, ww, h, fill=PANEL2, stroke=col, rx=0, sw=1.4)
        s.text(x + ww / 2, y0 + 22, name, fs=11.5, fill=tc, anchor="middle", weight="600")
        s.text(x + ww / 2, y0 + 40, f"[{hi}:{lo}]", fs=10.5, fill=DIM, anchor="middle")
        x += ww
    # mapping table rows (no arrows to avoid crossing)
    rows = [
        ("bit2", "→ 0x19d22ef8（Store<true|false> 全屏）：subpass fetch 最终色/深，写回 FP 色/深纹理。调用点 0x1a052998 / 0x104f9b20", INFO),
        ("bit1", "→ 0x19d2085c（重投影网格 draw，FFramePredictVS/PS）：读 Prev 色/深，写 scene color + depth。调用点 0x1a051ff8 / 0x104f980c", INFO),
        ("bit0", "→ 0x19d1ba60（SSAM compute，FSSAMCS2×9）：读 SceneDepth 求深度梯度边，写 5-float 顶点缓冲。调用点 0x1a051f2c / 0x104f9768", WARN),
    ]
    ry = 152
    for tag, body, col in rows:
        s.rect(40, ry, 44, 28, fill=PANEL2, stroke=col, rx=4, sw=1)
        s.text(62, ry + 19, tag, fs=11.5, fill=col, anchor="middle", weight="600")
        s.text(96, ry + 19, body, fs=11, fill=TXT)
        ry += 36
    s.box(40, 270, 920, 74, "补充",
          ["另有 OutputSceneColorDiff 0x19d227a4（SceneColorDiff 调试）与 FFramePredictErrorRate（2494 compute）",
           "两者独立 shader，不受这三位门控；bit3–7 在 .text 中无任何读取点，可视为恒 0",
           "注册点 0x1a06af84（flags 0x60，默认 7 = 三位全开）"], stroke=LINE, line_fs=10.5)
    s.save(os.path.join(HERE, "fig3_processbit.svg"))


def fig4():
    s = Svg(1000, 500, "图4")
    s.title("图4  单帧渲染顺序与 RT/资源流（值 3 → 0x1a051770；值 1/2 → 0x104f8738，步骤一致）")
    xs = [320, 495, 670, 845]
    w = 140
    y0 = 86
    steps = [
        ("① SSAM", ["0x19d1ba60", "FSSAMCS2×9", "读 SceneDepth → 写 VB"]),
        ("② 重投影 draw", ["0x19d2085c", "FFramePredictVS/PS", "读 Prev 色/深 → RT"]),
        ("③ BasePass", ["PreZ 0x19fbbf10 →", "0x19fb96e0 / 0x1a052a98", "深度测试覆盖底图"]),
        ("④ Store", ["0x19d22ef8", "subpass fetch 最终帧", "→ FP 色/深纹理"]),
    ]
    for (t, lines), x in zip(steps, xs):
        s.box(x, y0, w, 76, t, lines, stroke=ACC if t in ("① SSAM", "② 重投影 draw", "④ Store") else DIM,
              title_fs=12, line_fs=10)
    centers = [x + w / 2 for x in xs]
    for i in range(3):
        xa, xb = xs[i] + w, xs[i + 1]
        s.arrow(xa, y0 + 38, xb, y0 + 38, ACC)
        s.text((xa + xb) / 2, y0 - 6, ["VB+IB", "色+深", "最终帧"][i], fs=10, fill=ACC, anchor="middle")

    by = 196
    s.text(40, by - 10, "纹理/缓冲生命周期（◆=本步读/写，—=无关）", fs=11.5, fill=DIM)
    rows = [
        ("SSAM VB/IB (mgr+0x00 / +0x20)", [1, 1, 0, 0]),
        ("SceneDepth（当前帧）", [1, 0, 1, 0]),
        ("PrevSceneColor / PrevSceneDepth", [0, 1, 0, 0]),
        ("SceneColor RT（当前帧）", [0, 1, 1, 1]),
        ("Depth RT（当前帧，含 aux）", [0, 1, 1, 1]),
        ("FP 色/深纹理 (+0x2d0/+0x2d8)", [0, 0, 0, 1]),
    ]
    yy = by + 4
    for name, marks in rows:
        s.text(44, yy + 15, name, fs=10.5, fill=TXT)
        for j, m in enumerate(marks):
            s.text(centers[j], yy + 16, "◆" if m else "—", fs=12, fill=ACC if m else LINE, anchor="middle")
        s.line(40, yy + 24, 985, yy + 24, color=LINE, sw=0.8)
        yy += 30
    s.box(40, yy + 10, 920, 62, "门控与依赖",
          ["bit0/bit1/bit2 = r.FramePredictionProcessBit（默认 7）；pass 名：passCtx+0x20e=1 → FramePredictRendering，否则 SceneColorRendering",
           "② 在 0x1a051770 的 passCtx+0x20e 分支追加；④ 在 ③ 之后；④ 的输出正是下一帧 ② 采样的 Prev 纹理，形成闭环"], stroke=LINE, line_fs=10.5)
    s.save(os.path.join(HERE, "fig4_timeline.svg"))


def fig5():
    s = Svg(1000, 520, "图5")
    s.title("图5  重投影矩阵 = R⁻¹·InvProj_curr·InvView_curr·View_prev·Proj_prev·R 与坐标流水线")
    y = 48
    labels = [
        ("R⁻¹", ["屏幕旋转逆", "FMatrix::Inverse"], WARN),
        ("InvProj_curr", ["view+idx*64", "+0x4b50"], INFO),
        ("InvView_curr", ["view+idx*64", "+0x4bd0"], INFO),
        ("View_prev", ["view+idx2*64", "+0x3c0"], ACC),
        ("Proj_prev", ["view+idx2*64", "+0x300"], ACC),
        ("R", ["屏幕旋转", "0x200bf0a0 常量块"], WARN),
    ]
    x = 30
    for i, (nm, lines, col) in enumerate(labels):
        w = 140
        s.box(x, y, w, 62, nm, lines, stroke=col, title_fs=12, line_fs=10.5)
        if i < len(labels) - 1:
            s.text(x + w + 4, y + 38, "×", fs=15, fill=DIM)
        x += w + 18
    s.text(30, y + 84, "idx = [view+0x53d0]，idx2 = [view+0xc00]（当前 / 上一帧 FViewMatrices 索引）", fs=10.5, fill=DIM)
    s.text(30, y + 102, "R：0x200bf0a0 常量块按 view+0x2b0 旋转(0x5a=90° / 0x10e=270°)改两处符号；InverseReprojectionMatrix = FMatrix::Inverse(ReprojectionMatrix)", fs=10.5, fill=DIM)

    py = 186
    s.text(30, py - 8, "坐标流水线（VS 用顶点深度，PS 用当前像素深度，共用同一矩阵）", fs=11.5, fill=DIM)
    steps = [
        ("当前像素/顶点", ["uv (0..1) + depth", "uv.y 翻转: (x, 1-y)"]),
        ("当前 NDC", ["(uv*2)-1 得 x,y", "z = depth (0..1)"]),
        ("ReprojectionMatrix", ["vec4(ndc.x,ndc.y,z,1)", "→ clip_prev"]),
        ("上一帧 NDC", ["clip/w → (x,y,z)", "越界(z∉[0,1]或|xy|>1)", "→ 无效 flag"]),
        ("上一帧 uv", ["uv=(ndc.xy+1)/2", "uv.y 再翻转", "× ViewToTextureUV"]),
    ]
    x = 30
    for i, (t, lines) in enumerate(steps):
        w = 172
        s.box(x, py, w, 84, t, lines, stroke=ACC if i in (2, 4) else LINE, title_fs=11.5, line_fs=10.5)
        if i < 4:
            s.arrow(x + w, py + 42, x + w + 14, py + 42, ACC)
        x += w + 14

    dy = 300
    s.box(30, dy, 460, 172, "FFramePredictPS 采样决策（0648_Pixel）",
          ["输入: TEXCOORD0=uv, TEXCOORD1=有效标志(0/1)",
           "无效(flag<0.99) → 直接采 Prev@uv",
           "有效 → 用 gl_FragCoord/ViewSize 得 uv_curr，",
           "  以 uv_curr+当前深度经 InverseReprojectionMatrix 求 uv_reproj",
           "CanOffset(r.offset=1) 且 |d_cur-d_prev|/max < DepthOffsetThreshold(0.1)",
           "  且 length(uv_curr-uv_reproj) > PixelOffsetThreshold → 采 uv_reproj",
           "否则回退采 Prev@uv_curr"], stroke=INFO, line_fs=10.5)
    s.box(510, dy, 460, 172, "阈值来源（C++ setter 0x19d2141c）",
          ["PixelOffsetThreshold = sqrt((v/W)² + (v/H)²)",
           "  v = view+0x778（像素单位的偏移常量，符号未定）",
           "  W,H = 旋转交换后的视口宽高",
           "DepthOffsetThreshold = r.MobileFPDepthOffset (0.1)",
           "CanOffset = r.offset (1) · OutputDebugColor = r.Mobile.FramePredictDebug",
           "ViewSize = 视口尺寸 · ViewToTextureUV = 视口/纹理尺寸"], stroke=LINE, line_fs=10.5)

    s.text(30, 500, "数值示例：1080×2400 视口、v=2 → PixelOffsetThreshold = sqrt((2/1080)²+(2/2400)²) ≈ 0.00203（约 2 像素的 UV 对角长度）", fs=11, fill=WARN)
    s.save(os.path.join(HERE, "fig5_reproj_matrix.svg"))


def fig6():
    s = Svg(1000, 600, "图6")
    s.title("图6  SSAM 缓冲区：5 float 顶点 + 网格索引（AllocateSSAMBuffer 0x19d1b504）")
    s.text(30, 54, "顶点布局（20 字节 / 顶点，5×float）", fs=12, fill=TXT, weight="600")
    cells = [("u", 0), ("v", 1), ("depth", 2), ("u", 3), ("v", 4)]
    x = 30
    for nm, i in cells:
        s.rect(x, 64, 92, 42, fill=PANEL2, stroke=INFO, rx=0, sw=1.2)
        s.text(x + 46, 82, nm, fs=11.5, fill=TXT, anchor="middle")
        s.text(x + 46, 98, f"float[{i}]", fs=10, fill=DIM, anchor="middle")
        x += 92
    s.text(30, 126, "ATTRIBUTE0 (loc0) = float3(u,v,depth)   ATTRIBUTE1 (loc1) = float2(u,v)", fs=11, fill=ACC)
    s.text(30, 144, "初始内容：规则屏幕网格角点 uv∈[0,1]，depth=0；随后 SSAM compute 用 imageBuffer r32f 覆盖写", fs=10.5, fill=DIM)

    gx, gy = 30, 186
    s.text(gx, gy - 8, "网格：顶点 (Tx+1)×(Ty+1)，tile 数 Tx×Ty（TileSize=8）", fs=12, fill=TXT, weight="600")
    tx, ty = 4, 3
    cw, ch = 78, 48
    for j in range(ty + 1):
        for i in range(tx + 1):
            s.rect(gx + i * cw, gy + j * ch, cw, ch, fill=PANEL, stroke=LINE, rx=0, sw=0.8)
    ax, ay = gx + 1 * cw, gy + 1 * ch
    s.rect(ax, ay, cw, ch, fill="#1c2540", stroke=ACC, rx=0, sw=2)
    s.text(ax + 4, ay + 16, "a=(x,y)", fs=10, fill=ACC)
    s.text(ax + cw - 4, ay + 16, "a+1", fs=10, fill=ACC, anchor="end")
    s.text(ax + 4, ay + ch - 5, "b=(x,y+1)", fs=10, fill=ACC)
    s.text(ax + cw - 4, ay + ch - 5, "b+1", fs=10, fill=ACC, anchor="end")
    ly = gy + (ty + 1) * ch + 20
    s.text(gx, ly, "vertexIndex = x·(Ty+1)+y（按 TileCount.y+1 的网格角点排布，v=0 行/列留 padding）", fs=10.5, fill=DIM)
    s.text(gx, ly + 18, "每 tile 两三角形索引： (a, b, a+1) 与 (a+1, b, b+1)，uint32，共 6·Tx·Ty 个", fs=10.5, fill=DIM)
    s.text(gx, ly + 36, "SSAM 的 workgroup (gx+1, gy+1) 负责 tile 起始像素 (8·(gx+1), 8·(gy+1))", fs=10.5, fill=DIM)

    rx = 560
    s.text(rx, 54, "每 tile 写出 5 float（edge / 非 edge 二选一）", fs=12, fill=TXT, weight="600")
    s.box(rx, 64, 410, 96, "edge tile：重投影后分离 > 4× 原距离",
          ["取最大深度梯度像素 P 与邻点 N",
           "length(reproj(P)-reproj(N)) > 4·length(P-N)",
           "写: [uP, vP, depthP, uN, vN]（顶点落在 P，采样 uv 取 N）"], stroke=BAD, line_fs=10.5)
    s.box(rx, 172, 410, 96, "非 edge tile（无深度断裂）",
          ["取 tile 内某采样点 (uv, depth)",
           "写: [u, v, depth, u, v]（顶点与采样同点）",
           "1346 变体用 textureGatherOffset+5×5 邻域做同样判定"], stroke=ACC, line_fs=10.5)
    s.box(rx, 280, 410, 130, "尺寸与缓存（0x19d1b504）",
          ["Tx=ceil(W/Tile), Ty=ceil(H/Tile)，旋转时交换 W/H",
           "NumVerts = (Tx+1)·(Ty+1) → SSAM+0x30",
           "NumIndices = 6·Tx·Ty → SSAM+0x34",
           "TileSize = r.Mobile.SSAMTileSize (8)",
           "缓存键 (W,H,TileSize,r.Mobile.FindEdge)；变化才重建 VB/IB"], stroke=INFO, line_fs=10.5)
    s.box(rx, 422, 410, 112, "Draw 参数（0x19d2085c → RHI vtable[0x3b8]）",
          ["IndexBuffer = SSAM+0x20（RHI 索引缓冲）",
           "NumVertices = SSAM+0x30；NumPrimitives = SSAM+0x34 / 3",
           "顶点缓冲绑定：[SSAM+0x40]/[SSAM+0x70] → vtable[0x100]",
           "索引绑定：SSAM+0x78 → vtable[0x110]"], stroke=LINE, line_fs=10.5)

    s.box(30, 440, 490, 142, "FSSAMCS2 排列与开关",
          ["PER_GROUP_TILE_COUNT{1,2,4,8} × TILESIZE{8,16}",
           "× THREADSIZE{8,16} → 已见 9 组:",
           "(1,8,8) (1,8,16) (2,8,8) (2,8,16) (2,16,8)",
           "(4,8,8) (4,8,16) (8,8,8) (8,8,16)",
           "另有 FSSAMCS（SSAM.usf · LocateMaxGradientDepthPos）",
           "开关: r.Mobile.SSAMTileSize / SSAMInitType(2) / SSAMMode(1) /",
           "SSAMThreadSize(8) / GroupTileCount(2, PerfGear 4) / FindEdge"], stroke=LINE, title_fs=12, line_fs=10.5)
    s.save(os.path.join(HERE, "fig6_ssam_buffer.svg"))


def fig7():
    s = Svg(1000, 500, "图7")
    s.title("图7  Store 全屏 pass：subpass fetch 读最终色/深 → 写 FP 纹理（view+0xf35 选变体）")
    s.box(30, 44, 460, 320, "Store<false>（view+0xf35 = 0）· 0491_Pixel", [], stroke=INFO)
    s.text(46, 92, "附件 (attachment)", fs=11.5, fill=DIM, weight="600")
    atts = [("idx 0", "Depth attachment", "subpassLoad(depth).x", BAD),
            ("idx 1", "Color attachment", "subpassLoad(color)", ACC)]
    yy = 104
    for idx, nm, use, col in atts:
        s.rect(46, yy, 190, 44, fill=PANEL2, stroke=col, rx=6, sw=1.2)
        s.text(56, yy + 18, nm, fs=11, fill=TXT)
        s.text(56, yy + 35, idx, fs=10, fill=DIM)
        s.arrow(236, yy + 22, 296, yy + 22, col)
        s.text(302, yy + 16, use, fs=10.5, fill=col)
        yy += 60
    s.text(46, 236, "输出 (location)", fs=11.5, fill=DIM, weight="600")
    s.box(46, 246, 200, 46, "out_Target1 (loc1) vec4", ["= subpassLoad(color)"], stroke=ACC, title_fs=11, line_fs=10.5)
    s.box(260, 246, 210, 46, "out_Target2 (loc2) float", ["= subpassLoad(depth).x"], stroke=BAD, title_fs=11, line_fs=10.5)
    s.text(46, 312, "→ 写回帧预测色纹理（loc1）/ 深纹理（loc2）", fs=11, fill=DIM)
    s.text(46, 334, "条件：设备支持 subpass depth fetch（真深度附件）", fs=10.5, fill=DIM)

    s.box(510, 44, 460, 320, "Store<true>（view+0xf35 = 1）· 2907_Pixel", [], stroke=WARN)
    s.text(526, 92, "附件 (attachment)", fs=11.5, fill=DIM, weight="600")
    atts2 = [("idx 1", "Color attachment", "subpassLoad(input0) → loc2", ACC),
             ("idx 2", "Depth-in-color attach", "subpassLoad(input1).x → loc3", BAD)]
    yy = 104
    for idx, nm, use, col in atts2:
        s.rect(526, yy, 190, 44, fill=PANEL2, stroke=col, rx=6, sw=1.2)
        s.text(536, yy + 18, nm, fs=11, fill=TXT)
        s.text(536, yy + 35, idx, fs=10, fill=DIM)
        s.arrow(716, yy + 22, 776, yy + 22, col)
        s.text(782, yy + 16, use, fs=10.5, fill=col)
        yy += 60
    s.text(526, 236, "输出 (location)", fs=11.5, fill=DIM, weight="600")
    s.box(526, 246, 200, 46, "out_Target2 (loc2) vec4", ["= subpassLoad(input0)"], stroke=ACC, title_fs=11, line_fs=10.5)
    s.box(740, 246, 216, 46, "out_Target3 (loc3) float", ["= subpassLoad(input1).x"], stroke=BAD, title_fs=11, line_fs=10.5)
    s.text(526, 312, "→ 同样写回 FP 色/深纹理，但深度以 color 通道采样", fs=11, fill=DIM)
    s.text(526, 334, "条件：AuxDepth 路径（深度放 color 附件）", fs=10.5, fill=DIM)

    s.box(30, 376, 940, 104, "view+0xf35 的来历（0x108865e8 @ 0x10888640）",
          ["+0xf35 = 0x10f6f754(view+0x754, 1, 1, 1) & 1 —— 平台特性表(0x20143df4)按平台对匹配 + CVar 覆盖的查询",
           "读取的 CVar：r.Mobile.ForceEnableAuxDepth / ForceDisableAuxDepth / ForceAuxDepthResolve /",
           "  r.Mobile.FramePrediction / r.Mobile.FastTrans / r.MobileHDR / r.MobileShadingPath",
           "同一标志还在 0x1a051c00 选 0x400 / 0xc00（RT 绑定标志）→ store 变体与 RT 格式必须配套"], stroke=LINE, line_fs=10.5)
    s.save(os.path.join(HERE, "fig7_store_subpass.svg"))


def fig8():
    s = Svg(1000, 440, "图8")
    s.title("图8  一个像素的一生：帧 N−1 被存 → 帧 N 被重投影采样 → 新几何覆盖 → 再存")
    y0 = 86
    st = [
        ("帧 N−1 · Store", "最终 scene color/depth", "subpass fetch → 写 FP 纹理"),
        ("帧 N · SSAM", "读 SceneDepth", "每 8×8 tile 定顶点(5f)"),
        ("帧 N · 重投影", "VS: 顶点 reproj 到上一帧", "PS: 逐像素采样 Prev"),
        ("帧 N · BasePass", "新几何深度测试", "盖在重投影底图上"),
        ("帧 N · Store", "写回 FP 纹理", "供 N+1 帧使用"),
    ]
    xs = [30, 230, 430, 630, 830]
    w = 150
    for i, (t, l1, l2) in enumerate(st):
        s.box(xs[i], y0, w, 78, t, [l1, l2], stroke=ACC if i != 3 else DIM, title_fs=11.5, line_fs=10)
        if i < 4:
            s.arrow(xs[i] + w, y0 + 39, xs[i + 1], y0 + 39, ACC)
    s.text(30, y0 + 104, "纹理携带：FP Color(rgb) + FP Depth(float) → PrevSceneColor/PrevSceneDepth (SRV) → scene color+aux depth → FP Color/Depth", fs=11, fill=ACC)
    s.box(30, 226, 460, 92, "静态区域（无深度断裂、相机位移小）",
          ["SSAM 非 edge tile → 顶点保持规则网格",
           "PS 条件满足 → 采样 Prev 的重投影位置 → 复用上一帧像素",
           "BasePass 若没有新几何写该像素，最终色=重投影结果"], stroke=ACC, line_fs=10.5)
    s.box(510, 226, 460, 92, "前景/新物体（深度断裂或新几何）",
          ["SSAM edge tile → 顶点吸附到深度跳变点 P，UV 写邻点 N",
           "PS 在深度比/像素偏移超阈值处回退到当前 uv 采样",
           "BasePass 新几何以深度测试覆盖（重投影已写 gl_FragDepth）"], stroke=WARN, line_fs=10.5)
    s.box(30, 334, 940, 84, "关闭条件：Manager 写 r.Mobile.FramePrediction=0 时",
          ["AllocateRenderTargets 不分配 FP 色/深纹理（字段为 null）→ 0x1a051770/0x104f8738 判空跳过 ②④ 步，pass 名不再是 FramePredictRendering",
           "触发：t.maxFPS<90、缩放/载具/游泳/跳伞、FPS 不足、相机旋转>1000°/位移>100、近水≤1500、禁图、perfgear.use_frame_predict=0"], stroke=LINE, line_fs=10.5)
    s.save(os.path.join(HERE, "fig8_pixel_life.svg"))


if __name__ == "__main__":
    fig1(); fig2(); fig3(); fig4(); fig5(); fig6(); fig7(); fig8()
    print("ok")
