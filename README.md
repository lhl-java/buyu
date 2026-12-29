# 灵海仙渔 (`lhl-java/buyu`) · 全平台多人联机捕鱼 & 一端三风格（横竖屏独立 UI）总控仓库

本仓库作为总控父仓，通过 4 个独立相对路径 Git Submodule（`../<repo>.git`）彻底解耦 **Git LFS 美术与三风格横竖屏资产、Unity 跨全平台客户端、独立多人实时捕鱼战斗服、纯净上游平台服底座**，支持跨端同桌联机、一端三风格（`dao_q` / `coc_cartoon` / `native`）与横屏/竖屏两套独立 UI（每 UI 各自显式锚点契约）、Unity `SpriteAtlas V2` 图集 Icon 模式、快慢双脑拟人 PVE（含最新免费大模型免重启热换）、零说教 45 秒互动引导与零 Pay-to-Win 良心商业化体系。

---

## 一、仓库拓扑与 Git LFS 瘦身

```text
buyu/                        # 主控父仓：规范文档、跨端构建/备份/联调脚本、生产编排模板、蒙特卡洛仿真
├── buyu-image/              # submodule -> ../buyu-image.git (Git LFS 美术仓：designs/ 与 assets/ 分离 + themes/<theme>/{ui/landscape,ui/portrait,characters,maps})
├── buyu-client/             # submodule -> ../buyu-client.git (Unity 7000：3 大底座 + IPlatformService + 一端三风格 + 横竖屏独立锚点 UI + SpriteAtlas V2)
├── buyu-fishing-server/     # submodule -> ../buyu-fishing-server.git (独立 Go 1.24 多人实时捕鱼服：双脑 PVE + 6位码工坊/合体/极速局 + 渠道验单限流)
├── buyu-server/             # submodule -> ../buyu-server.git (纯净上游 xuanming-server-mmo Fork：保留 upstream 零冲突同步底座修复)
├── deploy/                  # 公网生产部署加固模板（Nginx/Caddy HTTPS+WSS、Docker Compose、systemd、.env.production.example）
├── docs/                    # 架构/良心商业化规范、10,000 局蒙特卡洛平衡报告、90 分视觉与五维审计评分卡
├── scripts/                 # 新机初始化、一端三风格/横竖屏 WebGL/Win64 批处理构建、本地 CDN 预览、自动备份恢复、一键推送脚本
└── tools/                   # 跨平台无密钥本地 Codex CLI 最高画质生图脚本 (Invoke-ImageApi.ps1 -ForceCodexFallback)
```

---

## 二、核心架构与「凭什么玩我们」差异化亮点

### 1. 服务端解耦架构（纯净上游平台服 + 独立多人实时战斗服）
- **平台服（`buyu-server`）**：Fork 自 `luyuan-cpp/xuanming-server-mmo` 并保留 `upstream`，零修改上游原文件，随时 `.\scripts\sync-upstream-server.ps1` 零冲突快进修复。
- **独立多人捕鱼战斗服（`buyu-fishing-server`）**：完全不依赖原 MMO 回合制战斗服，独立暴露 HTTP (`:8081`)、原生 TCP (`:19100`) 与二进制 WebSocket (`:19101/ws`)，通过 `internal/platform.Bridge`（建房、票据鉴权/重连、幂等结算回调）轻量对接；全量 HTTP 接口内置 WebGL/小游戏 **CORS 预检放行** 与兼容 Unity `JsonUtility` 的**扁平数组字段**。

### 2. 全主流热门平台 Unity 客户端（3 大运行时底座 + `IPlatformService`）
1. **PC / 桌面端底座（Windows / macOS）**：Steam（含 Steam Deck 16:10）、WeGame、Epic Games Store、TapTap PC、itch.io（键鼠 + 手柄双输入）。
2. **原生移动端底座（Android / iOS / HarmonyOS NEXT）**：TapTap、好游快爆、B 站、4399、App Store、Google Play、国内应用商店与鸿蒙原生（横/竖屏触控、异形屏/折叠屏安全区、ASTC 压缩）。
3. **WebGL / WASM 小游戏与网页底座**：微信 `wx.*`、抖音 `tt.*`、快手、QQ、B 站、支付宝、快游戏及 Discord Activities、YouTube Playables、Poki、CrazyGames、Telegram Mini Apps（全走 **WSS / HTTPS**，远端 CDN 分包，单风格首包 **≤ 4 MiB**）。
4. **主机平台预留**：Nintendo Switch（含 Switch 2）、PS5、Xbox Series X|S（完整挂载 `EventSystem` 与纯手柄焦点导航）。

### 3. 一端三风格 + 无图先重做定稿 + 横屏/竖屏两套独立 UI（每 UI 独立锚点）+ `SpriteAtlas V2`
- **玩法/数值/鱼道逻辑坐标/碰撞判定/联机协议 100% 同一套**，不同画风与横竖屏客户端无缝同桌开黑：
  - **`dao_q`（道家 Q 版国风）**：朱砂/鎏金/青玉/宣纸雕花 UI、道家 Q 版护法与灵宠、仙山龙宫海域；
  - **`coc_cartoon`（欧美明亮奇幻卡通风）**：高饱和明亮日景、粗轮廓大头 Q 比例原创奇幻角色、暖木石砖海湾与强触感立体木石金属 UI（100% 原创零侵权）；
  - **`native`（深海琉璃珊瑚幻海原生风）**：明亮阳光海底透光、珍珠母贝与珊瑚琉璃雕饰 UI、晶莹海洋精灵伴宠与海底水晶珊瑚宫地图。
- **硬前置门禁：无图先重做定稿 + 横屏（`1920×1080`）与竖屏（`1080×1920`）两套独立 UI**：
  - 凡缺失角色/地图原画或横/竖屏 UI 预览母图（主界面/核心弹窗/局内 HUD/结算）的模块，先由本机已登录 Codex（`gpt-image-2.6-sunburst` + `max`）重做定稿，再严格在定稿母图基础上同源剥离 `shell_empty.png`（静态区 `max_diff == 0`）、Lanczos3 预缩切片及独立 `layout.landscape.json` / `layout.portrait.json`。
  - **每 UI 各自显式定锚点（Per-UI Anchor Contract）**：全屏遮罩 `Stretch-Full`、顶栏 `Top-Center/Top-Stretch`（避让刘海与胶囊）、角落控件 `Top-Left/Top-Right`、底栏/炮台/技能条 `Bottom-Left/Bottom-Right/Bottom-Stretch`（避让底部 HomeBar）、浮动弹窗主容器 `Middle-Center`（内部左上 `(0,1)` 整数落位）。
  - **共用 `SpriteAtlas V2` 图集 Icon 模式 + 构建标志物理裁剪**：横竖屏共用同风格的 `Atlas_UI_Common_<theme>.spriteatlasv2` 与 `Atlas_Icons_<theme>.spriteatlasv2`（`Padding >= 4px`、禁旋转、禁 Tight Packing、关 Mipmap），支持 `-GameTheme dao_q|coc_cartoon|native|all` 与 `-Orientation landscape|portrait|both` 物理裁剪出包（首包 ≤ 4 MiB）。

### 4. 原版 100% 玩法对齐 + 「凭什么玩我们」三大独创杀手锏 + 45 秒互动引导 + 双脑 PVE
- **原版/街机精华 100% 对齐**：4 大海域、36 灵鱼、3 大 Boss（破绽+震波反击）、6 炮台、6 主动仙法、狂暴、贯海仙剑、紫电连锁/灵爆/金鱼、五大编队鱼潮、一网打尽、青龙蓄能激光炮、玄涡黑洞蟹、局内免费三选一词条、龙宫三层砸金蛋、3 轮公平淘汰晋级大奖赛、每周奇趣轮换。
- **三大独创杀手锏玩法**：
  1. **跨端 6 位码秒开黑 +「四海龙魂合击阵」多人协同合体绝招**（单人局由免费默认陪伴灵宠 + AI 护法对等触发 `1+1>3` 满屏清场高光演出）；
  2. **活人感快慢双脑 PVE + 玩家自创 6 位码整活规则工坊**（自定义 AI 性格、鱼潮节奏、Boss 频率、超武倍率与大模型军师开关，生成 **6 位工坊码** 一键建房挑战）；
  3. **90 秒「极速爆金高潮局（Blitz Climax）」 & 结算「6 位同图挑衅码（Seed Duel）」**（开局即高潮，结算生成 **6 位同种子挑衅码** 让好友一键复刻同鱼潮对决）。
- **零说教 45 秒首局互动引导**：非阻断气泡 + 目标高亮箭头 4 步教会核心闭环，全程常驻 **「老玩家跳过引导」**，持久化至服务端与云存档，设置页可随时重温。
- **快慢双脑拟人 PVE（最新免费大模型自动追踪热换 + 过时突变拦截器）**：150ms 本地 Utility AI 快脑 + 非阻塞异步协程慢脑（`config/free_llm_providers.json` 级联 Groq / Cerebras / Gemini Flash / OpenRouter `:free` / 硅基流动 / 智谱 GLM-Flash / 本地 Ollama，支持 `model: "auto"` 查询 `/v1/models`、`:free` 校验、`<think>` 剥离、文件 `mtime` 免重启热换、429 冷却切换、实时快照过时与战局突变拦截纠偏，无 Key 0ms 回退本地启发式军师）。

### 5. 良心商业化体系（「不肝、不氪、不像上班、随时玩」）
- **四条硬红线**：全商品硬约束 `combat_bonus == 0`、永久禁一切付费抽卡与概率盲盒、零强制插屏广告、零体力锁与每日打卡；国内无版号小游戏支持物理隐藏真钱内购与赠礼。
- **高情感转化纯外观组合**：全员送免费默认陪伴灵宠保证公平；付费 0 数值陪伴灵宠 + 主题皮肤支持 **① 1 局免费试穿/试带（结算自动回收直推收藏）**、**② Steam 式缺口 8.5 折礼盒补齐包（带报价校验防并发错买）**、**③ 好友赠礼（带黑卡退款位图精准回收硬闸）**，配合 5 卷永不过期游历手记书架、永久免广告卡、PC 房主全队共享 DLC 与同桌庆典烟花。

---

## 三、快速启动、三风格/横竖屏构建与生产部署命令

```powershell
# 1. 新电脑初始化全部 4 个子模块与 Git LFS 美术资产（首次作图前执行一次 codex login）
git lfs install
.\scripts\init-workspace.ps1

# 2. 运行服务端全量自动化单测 & 10,000 局 Python 蒙特卡洛平衡仿真
cd buyu-fishing-server; go test -v ./...; cd ..
python .\scripts\simulate_balance_mc.py

# 3. 一键启动独立多人捕鱼战斗服（本地沙箱 -dev；公网生产加 -Production 并配置环境变量）
.\scripts\start-buyu-server.ps1

# 4. 按指定风格与横/竖屏朝向物理裁剪并实编 WebGL 包（核验首包 <= 4 MiB）或 Windows 客户端
.\scripts\build-unity-theme.ps1 -GameTheme dao_q -Orientation landscape -Target WebGL
.\scripts\build-unity-theme.ps1 -GameTheme coc_cartoon -Orientation portrait -Target WebGL
.\scripts\build-unity-theme.ps1 -GameTheme native -Orientation both -Target WebGL

# 5. 本地启动 WebGL + 远端 CDN 联调预览服务（核验 0 处 404）
python .\scripts\serve-webgl-local.py --port 8088

# 6. 本机已登录 Codex 最高画质生图（原 OpenAI Key 已删除，锁定 gpt-image-2.6-sunburst + max）
.\tools\Invoke-ImageApi.ps1 -ForceCodexFallback -PromptFile <prompt.txt> -Output <out.png> -Size 1536x1024 -Background transparent
```

详细研发进度、提交回执与换机接续清单请查阅 [HANDOFF_PROGRESS.md](HANDOFF_PROGRESS.md) 与 [AGENTS.md](AGENTS.md)。
