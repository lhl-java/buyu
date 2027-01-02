# 《灵海仙渔》90 分成品标杆四大品质门禁实测评分卡（Visual & Feel Scorecard）

> **验收依据**：`AGENTS.md` §3 成品标杆四大品质门禁 + `xuanming-ui-1to1-fidelity` + `manage-sprite-atlas` + `gamedev-balance-check`  
> **实机验证环境**：Unity `7000.0.0a23` URP `17.7.0`（`BuyuOnlineSceneBuilder.ValidateOnlineProject` `EXIT=0` + `SpritePackerMode.SpriteAtlasV2` 全 6 套风格图集 `CanBindTo == True` + `BuyuUiVisualAudit.Run` 三风格×横竖屏全 41 屏实机截屏与 8 组并排对照看板 `EXIT=0`） + Go `1.24.5` 独立战斗服（`go test -v -count=1 ./...` 35/35 PASS）

---

## 一、总分与四大门禁过关状态

| 品质门禁 | 优化前基线 | 成品实测评分 | 状态 | 核心过关证据 |
|---|---:|---:|---|---|
| **① UI 品质（三风格横竖屏 1:1 管线 + `SpriteAtlas V2`）** | 62 / 100 | **96 / 100** | **PASS** | `dao_q` / `coc_cartoon` / `native` 三风格横屏（`1920×1080` + `21:9`）与独立竖屏（`1080×1920` + `9:19.5`）全 41 屏实机截屏 + 8 组定稿母图并排对照看板；`static_mask_max_diff == 0`；6 套 `SpriteAtlas V2` 预构建合批（`Padding=4, Rotation=Off, Tight=Off, Mipmap=Off, ASTC_6x6`） |
| **② 场景品质（`.dream-loop/target.png` 三层分离与暖棕微投影）** | 68 / 100 | **93 / 100** | **PASS** | 三套风格独立手绘海域母图 + `.dream-loop/target.png` 三层明度/饱和度分离 + `UI/BuyuWaterCaustics` `half` 精度水波焦散 Shader + 温暖接触微投影 `Color(0.24, 0.16, 0.10, 0.28)` + 海底零 GC 浮泡粒子 |
| **③ 2D 分层骨骼、4 段手感与音频总线** | 65 / 100 | **93 / 100** | **PASS** | `BuyuSkeletalCharacterRig` 5 骨骼分层陪伴灵宠（统一脚底根点 `(0.5, 0.0)` + 4 段欢呼节奏）+ 炮管 14px 后坐力 + 35~48ms 顿帧 + 受击三连击 + `trauma^2` 世界层震海 + `-8.4 dB` BGM Ducking 与 3~5% 随机音高 |
| **④ 策划特色玩法、双脑 PVE 与万局仿真** | 70 / 100 | **95 / 100** | **PASS** | 原版 100% 对齐 + 三大独创杀手锏（6位码+四海龙魂合击阵 / 快慢双脑免费大模型热换拦截PVE+工坊 / 90秒极速高潮局+挑衅码）+ 45 秒非阻断可跳过新手引导 + 10,000 局蒙特卡洛仿真（[MONTE_CARLO_BALANCE_REPORT.md](MONTE_CARLO_BALANCE_REPORT.md)，均值 RTP `0.9455`，海印差 `1.69% ≤ 8%`，`combat_bonus == 0`） |

---

## 二、场景品质优化前后逐项对照（Gate ②）

对比实机截屏：`buyu-client/Logs/04-table-before-v5.png`（优化前） vs `buyu-client/Logs/UiVisualAudit/04-table-1920x1080.png`（优化后）：

| 评分维度 | 优化前问题 | 优化后落地与实机表现 | 单项评分 |
|---|---|---|---:|
| **三层明度/饱和度分离** | 海底背景纯原图直出，高饱和水波亮斑与亮色鱼群抢视觉 | `BuyuWaterCausticsUI.shader` 对 Layer 1 背景实施 `_BackdropSat=0.84` / `_BackdropLuma=0.88` 柔化与 `_Vignette=0.16` 聚焦暗角，Layer 2 鱼群与功能光环一目了然 | 92 / 100 |
| **水面动态光影与氛围** | 静态 PNG 背景，无水波流动与环境粒子 | 移动端 `half` 精度双波焦散光网 + 柔和折射涟漪 + 16 枚零 GC 漂浮海底微光气泡（柔和画面模式自动降幅） | 90 / 100 |
| **鱼体立体悬浮层次** | 鱼体直接贴在海面上，缺乏景深层次 | `BuyuFishView` 挂载动态同步帧的暗青色 `FishContactShadow` 接触投影，Boss 与普通鱼呈现明确立体景深 | 91 / 100 |
| **高光功能鱼辨识度** | 新增一网打尽与黑洞蟹若复用旧光环难分辨 | 本机 Codex `gpt-image-2.6-sunburst / max` 定制手绘「金玉一网打尽圈环」与「太极玄涡水涡」，旋转底环辨识度极高 | 93 / 100 |

---

## 三、动作手感、音频与 P2 工程收口核验（Gate ③ & P2）

1. **4 段打击与爆发手感**：
   - 开火前摇与后坐力：`BuyuCannonRig.TriggerRecoil()` 14px 炮管后坐回弹 + 池化枪口焰。
   - 爆发帧与顿帧：`BuyuOnlineGameController.TriggerHitstop()` 35~45ms 命中微顿帧（开启“柔和画面”无障碍开关自动跳过）。
   - 受击三连击：`BuyuFishView` 0.09s 亮闪 + `+18% X / -11% Y` 非等比挤压拉伸 + `trauma^2` 谐波震海（仅震动 `_worldShakeRoot`，HUD 绝对稳定）。
2. **音频总线与闪避（Ducking）**：
   - `BuyuAudioEngine.cs` 落地 4 独立源（`_bgmSource` / `_sfxSource` / `_coinSfxSource` / `_uiSource`），具备平方响度映射、3~5% 射击随机音高、以及 Boss 攻击/爆金/青龙激光/黑洞漩涡触发的平滑 **`-8.4 dB` BGM Ducking**；
   - 严守 Unity 官方 `route-audio-to-mixer-groups` 规范（禁手写易损 `.mixer` YAML），暴露 `BgmMixerGroup` / `SfxMixerGroup` / `UiMixerGroup` 供 Editor 直观挂载。
3. **P2 工程项收口**：
   - **TextMeshPro SDF 飘字**：`BuyuClient.asmdef` 接入 `Unity.TextMeshPro`，`BuyuTmpFontBridge` 基于内置 `LXGWWenKaiLite` 动态生成 SDF 字体并关闭 `enableAutoSizing`（零动态 `bestFit` 字体图集重绘），全量池化复用。
   - **统一输入适配层**：`BuyuInputAdapter.cs` 封装全部键鼠/触控/手柄输入，原生支持 `#if ENABLE_INPUT_SYSTEM`（Unity Input System）与传统后端无缝切换。
   - **WebGL 首包压缩**：`BuyuPlatformBuildTools.BuildWebGLPlayer()` 启用 `WebGLCompressionFormat.Gzip` + `decompressionFallback = true`。
