# S1Game 移动端超分四方案对比（画质与 GPU 耗时 · 2136×1080）

对象：S1Game 移动端（UE5.5 / Android Vulkan）接入的四套超分——SGSR、ASR、ANF、NSS，外加 TAAU/TAA 作基线。
设备：荣耀 BRM-AN00（骁龙 8 Elite Gen 6 / Adreno 850 / Android 17）。场景：大厅固定机位。
**一句话结论**：画质 **ANF(591.6) > TAA(374.4) > SGSR(343.6) > TAAU(289.2) > ASR(213.3)**；
GPU 耗时 **SGSR(7.28) < TAAU(7.49) < ASR(7.92) ≈ ANF(7.93) < TAA(8.24)**（40 次均值）。
选型取向：**要画质选 ANF，要省 GPU 选 SGSR，ASR 两头都不占优**。

## ① 核心结论与选型建议

| 方案 | 画质（Laplacian） | GPU Time（40 次均值） | 结论 |
|---|---|---|---|
| **ANF 50%** | **591.6（+58.0%）** | 7.93 ms | 画质最好，GPU 成本中上；需 8 Elite Gen 6+ 矩阵核心 |
| **SGSR 50%** | 343.6（−8.2%） | **7.28 ms** | 画质接近原生，GPU 最省；空间上采样器 |
| TAAU 50% | 289.2（−22.7%） | 7.49 ms | 传统基线，稳定但偏软 |
| ASR 50% | **213.3（−43.0%）** | 7.92 ms | 画质最软且不省 GPU，默认配置下不推荐 |
| TAA 100%（基线） | 374.4（基准） | 8.24 ms | 全分辨率渲染，最贵 |

**选型建议**：
- 追求画质、目标机型满足 ANF 硬件门槛 → **ANF**
- 追求性价比、需要覆盖更多机型 → **SGSR**
- ASR 在默认配置（Quality 档、无锐化）下画质与成本均无优势，除非后续调优

## ② 测试条件与口径

| 项 | 值 | 说明 |
|---|---|---|
| 3D 输出分辨率 | 2136×1080 | `r.MobileContentScaleFactor=1.5` 冷启动（`Setting Width=2136 and Height=1080 (requested scale = 1.500000)`） |
| 渲染比例 | SP=50%（TAA 100% 除外） | 输入 1068×540 |
| AA 方法 | `r.Mobile.AntiAliasing=2`（TAA） | 由 AndroidScalability 的 AntiAliasingQuality@2 提供 |
| Gen4 TAA | `r.Mobile.SupportsGen4TAA=True` | DefaultEngine.ini，TAAU 前置 |
| 上采样路径 | SGSR `up=0`；ASR/ANF/TAAU `up=1` | 见 ⑤ 关键机制 |
| 画质指标 | 角色区域 Laplacian 方差 | 裁剪 (950,230)-(1400,900)，单帧 |
| GPU 指标 | `r.Vulkan.UseCmdBufferTimingForGPUTime=1` | 逐命令缓冲区计时，详见另一篇校准文档 |

## ③ 五方案画质对比

### 各方案档位趋势（Laplacian 方差）

| 档位 | SGSR | ASR（SP 档） | TAAU |
|---|---|---|---|
| SP 80% | 556.7 | 349.0 | 308.1 |
| SP 66.67% | 445.4 | 300.5 | 286.8 |
| SP 58.8% | 372.2 | 264.6 | 249.8 |
| SP 50% | 343.6 | 213.3 | 210.6 |

三条曲线都随渲染比例下降而单调下降，说明测量口径一致、可信。

### SP=50 五方案横向对比（修正口径 · 2136×1080）

| 方案 | Laplacian | 梯度均值 | 相对 TAA 100% |
|---|---|---|---|
| TAA 100%（原生） | 374.4 | 7.048 | 基准 |
| **ANF 50%** | **591.6** | 7.716 | **+58.0%** |
| SGSR 50% | 343.6 | 5.832 | −8.2% |
| TAAU 50% | 289.2 | 6.487 | −22.7% |
| ASR 50% | 213.3 | 6.018 | −43.0% |

**ASR 的锐化参数**：`r.ArmASR.Sharpness` 默认 0（不锐化）。实测调到 0.5 / 1.0 对 Laplacian 提升有限
（248 → 235，甚至略降），说明细节本身不足，靠锐化补不回来。

## ④ GPU 耗时对比（40 次均值）

| 方案 | GPU Time | 相对 TAA 100% | 对应 stat gpu pass |
|---|---|---|---|
| **SGSR 50%** | **7.28 ms** | −0.96 | SGSR SU 0.33 |
| TAAU 50% | 7.49 ms | −0.75 | TAA 2.14 |
| ASR 50% | 7.92 ms | −0.32 | ArmASR 4.02 |
| ANF 50% | 7.93 ms | −0.31 | ANF 3.31 |
| TAA 100% | 8.24 ms | 基准 | TAA 0.91 |

**可信度说明**：
- 40 次 = 20 轮交替采样 × 2 批，交替采样用于抵消设备状态漂移
- 单次采样波动 3~12ms，40 次均值只能支撑「量级 + 明确高低位」
- 排序与 stat gpu 的逐 pass 成本方向一致（SGSR 0.33 < TAAU 2.14 < ANF 3.31 < ASR 4.02），可交叉验证
- **ASR 与 ANF 相差 0.01ms，仍不可区分**

### FrameTime 参考（解除帧率限制，10 次中位）

| 方案 | 中位 | 均值 | 样本范围 |
|---|---|---|---|
| TAAU 50% | 15.34 ms | 15.25 | 12.87 ~ 17.83 |
| SGSR 50% | 16.34 ms | 16.54 | 15.88 ~ 19.02 |
| ASR 50% | 16.40 ms | 16.26 | 13.31 ~ 18.23 |
| ANF 50% | 16.46 ms | 16.83 | 14.12 ~ 21.33 |
| TAA 100% | 17.53 ms | 16.88 | 12.09 ~ 20.36 |

注意：大厅场景 CPU-bound（Game Thread ~14.8ms），FrameTime 差异被压缩，不能完整反映 GPU 差异。

## ⑤ 关键机制：空间 vs 时间上采样器

| 类型 | 插件 | 需要的 `r.TemporalAA.Upsampling` | 设错后果 |
|---|---|---|---|
| **空间上采样** | SGSR | **0** | 设 1：画质 360 → 172（反降） |
| **时间上采样** | ASR / ANF / TAAU | **1** | 设 0：−85%（退化为纯空间放大） |

引擎依据 `SceneView.cpp:1022-1031`：

```
AAM_TemporaAAA && r.TemporalAA.Upsampling != 0 → PrimaryScreenPercentageMethod = TemporalUpscale
否则                                            → SpatialUpscale
```

而 ASR 的注册条件（`ArmASR.cpp:884`）要求 `PrimaryScreenPercentageMethod == TemporalUpscale`。
**这意味着"一套配置测所有超分"是错的**——切换插件时必须同步调整 `r.TemporalAA.Upsampling`，
否则会把「插件没被调用」误判成「插件画质差」。

**仲裁器分工**：`r.Mobile.Upscaler`（0=None 1=SGSR 2=ASR 3=ANF 4=NSS）只负责互斥启停各插件 Enable CVar
（`UpscalerArbiterModule.cpp:28-49`），不负责上采样路径与渲染比例，因此切换时需配套设置
`r.TemporalAA.Upsampling` 与 `r.ScreenPercentage`。

## ⑥ 输出分辨率 vs 渲染像素

问题：把 3D buffer 降到 1424×720 跑 TAA 100%，是否比 2136×1080 下跑 50% 超分更省？

| 配置 | 渲染像素 | 到屏幕的最后一步 | GPU Time | 画质 |
|---|---|---|---|---|
| TAA 100% @1424×720 | 0.92 M | 1424 → 系统 1.5× **双线性放大** | 7.40 ms（30 次） | 细节损失最大 |
| SGSR 50% @2136×1080 | 1.07 M | 超分到**原生** | 7.28 ms | −8.2% |
| TAAU 50% @2136×1080 | 1.07 M | 超分到**原生** | 7.49 ms | −22.7% |

**结论：低分辨率 TAA 没有性能优势**（7.40 vs 7.28 持平），且最后一步是系统双线性放大，画质差一档。

**机理**：GPU 时间由「渲染像素 + 固定 pass 开销」决定。实测约 **5.5ms 是固定开销**：
像素从 2.31M（CSF=1.5）降到 0.09M（CSF=1.0 + SP=10）共 25 倍，GPU 时间只从 8.24 降到 5.80。
所以「降分辨率省 GPU」的收益远小于直觉。

## ⑦ 已知问题与注意事项

| 问题 | 说明 |
|---|---|
| 大厅 CPU-bound | Game Thread ~14.8ms，GPU 收益被压缩；真实收益需 GPU-bound 场景验证 |
| 帧率受 60Hz 限制 | 三层：`rhi.SyncInterval` / present mode FIFO / SurfaceFlinger 60Hz |
| ANF 动态表现未验证 | 本组为静态画质，鬼影/闪烁需录屏评估 |
| 旧 1424×720 数据已作废 | 早期数据受系统 1.5× 放大污染 + ASR/ANF 上采样路径错误，结论以本文为准 |
| ASR 锐化无效 | Sharpness 0→1.0 对 Laplacian 无实质提升 |

## ⑧ 截图索引

| 分组 | 文件 |
|---|---|
| 基线 | `01_taa_100.png` / `02_taa_50.png` |
| SGSR 四档 | `03_sgsr_q0.png` ~ `03_sgsr_q3.png` |
| ASR 渲染比例 | `06_asr_sp80/6667/588/50.png` |
| ASR Shader 质量 | `04_asr_q1.png` ~ `04_asr_q4.png` |
| ANF | `05_anf.png` |
| TAAU 各档 | `taau/taa_100.png` / `taau_80/6667/588/50.png` |
| 五方案并排 | `native1080/_final_five.png` |
| GPU 面板 | `native1080/gpu_panels_1080.png` |

图片目录：`S1Game-移动端超分四方案对比-assets/`（与本文同目录）。

## ⑨ 相关文档

- `UE-Android-stat-unit-GPU-Time-校准-帧率耦合与CmdBuffer计时` —— GPU Time 指标本身的校准方法
  （默认口径与帧率耦合、`r.Vulkan.UseCmdBufferTimingForGPUTime` 修正、三层帧率限制、40 次采样方法）

---
生成于 2026-11-24 · 数据来源：S1Game Development / Vulkan / 荣耀 BRM-AN00 实机采集
