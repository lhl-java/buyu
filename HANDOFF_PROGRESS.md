# 《灵海仙渔》（Buyu）全栈研发进度、十维规范与换电脑无缝接续总表

> 本文件（`HANDOFF_PROGRESS.md`）与 [AGENTS.md](AGENTS.md)、[README.md](README.md) 随仓实时同步维护。全仓代码、配置、脚本、Submodule URL（`../<repo>.git`）与图片 `.generation.json` 回执**一律采用仓库相对路径**，零本机盘符、零明文 API Key。换任意新电脑执行 `git clone --recurse-submodules https://github.com/lhl-java/buyu.git` + `.\scripts\init-workspace.ps1` + `codex login` 即可 100% 无缝接续开发。

---

## 一、十维全栈规范落地矩阵（核实跳过已完成项 + 增量闭环跟踪）

| 章节 | 核心要求 | 当前状态与代码/资产落点 |
|---|---|---|
| **一、仓库与 Submodule + LFS 瘦身** | `lhl-java` 主控仓 + 4 子模块（`buyu-image` / `buyu-client` / `buyu-fishing-server` / `buyu-server`），`designs/` 与 `assets/` 分离，小游戏首包 ≤ 4 MiB | **已完成并持续守护**：4 个子模块全部就绪，LFS 实图对象 100% 同步远端；WebGL 构建剥离 `StreamingAssets/BuyuArt` 至 `dist/cdn/BuyuArt` 并按 `-GameTheme` / `-Orientation` 裁剪 |
| **二、服务端解耦架构** | `buyu-server` 纯净 Fork `xuanming-server-mmo` 保 `upstream`；独立多人实时战斗服 `buyu-fishing-server`；CORS 放行 + Unity `JsonUtility` 扁平数组 | **已完成**：`buyu-server` 零侵入改动；`buyu-fishing-server` 支持 TCP + WS + HTTP + `XuanmingHTTPBridge` + 全接口 CORS + 扁平数组序列化 |
| **三、全主流平台 Unity 客户端** | PC / 原生移动（含鸿蒙） / WebGL 小游戏（微信/抖音/海外网页全 WSS） / 主机预留 + `IPlatformService` + `EventSystem` | **已完成**：`IPlatformService` + 4 套平台实现 + `BuyuWebSocket.jslib` / `BuyuPlatformBridge.jslib` + `BuyuSafeAreaFitter` + `BuyuInputAdapter` + 手柄焦点恢复 |
| **四、一端三风格 + 无图先定稿 + 横竖屏两套 UI** | `dao_q` / `coc_cartoon` / `native` 三套角色+地图+横屏/竖屏两套独立 UI 预览母图（本地 Codex `max` 先补齐定稿）→ 同源切图 → `ThemeManifest` / `IThemeAssetResolver` → 2D 分层骨骼换装 → `-GameTheme` & `-Orientation` 构建物理裁剪 | **本轮核心交付**：`buyu-image/buyu-image/assets/themes/{dao_q,coc_cartoon,native}/{ui/landscape,ui/portrait,characters,maps}` + `BuyuThemeManager` + `BuyuSkeletalCharacterRig` + 构建物理裁剪 |
| **五、良心商业化 V2 + 0 数值伴宠** | 四条硬红线（`combat_bonus == 0`、永久禁抽卡、零打卡、无版号小游戏隐藏内购）、0 数值陪伴灵宠（送免费默认宠）、1 局试穿自动回收、8.5 折缺口补齐包（带报价校验）、赠礼退款位图硬闸、5 卷永不过期手记 | **在 V2 基础上补齐升级**：新增 0 数值陪伴灵宠体系（默认免费「灵汐小玄龟」+ 冲流水伴宠）、1 局试穿/试带结算自动回收、8.5 折缺口报价校验与赠礼退款位图硬闸 |
| **六、原版 100% 对齐 + 3 大杀手锏 + 45 秒引导 + 双脑 PVE** | 原版街机捕鱼 100% 对齐；① 6 位码开黑 + 四海龙魂合击阵（单人伴宠对等触发）、② 双脑 PVE + 6 位码自定义规则工坊、③ 90 秒极速高潮局 + 6 位同图挑衅码；45 秒非阻断可跳过新手引导；免费大模型 `auto` 热换 + 防过时突变拦截器 | **在既有齐备基础上全面落地**：新增 `slow_brain_llm.go` + `config/free_llm_providers.json`、自定义 PVE 工坊模板 6 位码、全桌龙魂合击阵、90 秒极速高潮局 & 6 位同种子挑衅码、45 秒 4 步可跳过互动引导 |
| **七、上线交付四项硬门槛** | `-GameTheme` / `-Orientation` 批处理实编 WebGL ≤ 4 MiB & CDN 零 404；`GAME_AUTH_MODE`/`GAME_PAY_MODE` 真实渠道鉴权/验单/激励视频回调；HTTPS/WSS 反代 + 多后端存储备份 + IP/账号令牌桶限流审计 | **本轮核心交付**：`scripts/build-unity-theme.ps1` + WebGL 实编核验、`channel_auth_pay.go`、`ratelimit_audit.go`、`deploy/` 生产模板与 `scripts/backup-data.ps1` / `restore-data.ps1` |
| **八、横竖屏独立锚点 + `SpriteAtlas V2` + 5 维优化** | 安装 `xuanming-ui-1to1-fidelity` & `manage-sprite-atlas`；横屏 `1920×1080` 与竖屏 `1080×1920` 独立布局且每 UI 各自显式配置 `anchorMin/anchorMax/pivot`；启用 `SpritePackerMode.SpriteAtlasV2` 共用图标图集（`Padding>=4`、禁旋转、禁 Tight、关 Mipmap）；`scale=1.000` 横竖屏实机对照；10,000 局蒙特卡洛仿真 | **本轮核心交付**：五端同步 `xuanming-ui-1to1-fidelity`、`BuyuOrientationLayoutController.cs` + `BuyuSpriteAtlasPrebuildGenerator.cs` + `BuyuSpriteAtlasRegistry.cs`、三风格横竖屏 1:1 实机截屏对照与 10,000 局蒙特卡洛仿真更新 |
| **九、模型分工与本地 Codex 生图** | Gemini 负责全栈代码/接线/编译/测试；原 OpenAI Key 已删除，2D 生图统一走本机已登录 Codex（`gpt-image-2.6-sunburst` + `max`，`-ForceCodexFallback`），诚实汇报四项来源 | **严格执行**：本机 `OpenAI.Codex` CLI 已验证登录就绪，全部新增美术资产附 `.generation.json` 相对路径回执 |
| **十、规范落盘 `.md` + 每步 Commit & Push** | 同步维护 `AGENTS.md`、`README.md`、`HANDOFF_PROGRESS.md`；每完成独立里程碑先推子模块（校验 Git LFS）再推主控仓并核验远端 SHA | **严格执行** |

---

## 二、原版 / 经典捕鱼核心机制 100% 对齐清单（零删减验证）

1. **海域与鱼种生态**：4 大渐进倍率海域（青澜浅海 `1-20×` / 灵珊瑚礁 `10-100×` / 玄渊深海 `50-500×` / 东海龙宫 `100-1000×`）、36 种二次贝塞尔曲线轨迹灵鱼、3 大海域首领 Boss（金龙锦鲤 / 龙王海龙 / 玄海巨鲸，含破绽高倍窗口与 2.5s 预警震波反击）。
2. **炮台、主动仙法与爆发体系**：6 款专属弹丸与 3/4 立体炮台（解锁 + 倍率升级）、6 大主动仙法（冰封全桌 / 雷网群伤 / 聚鱼奇门 / 锁定追踪 / 灵盾护持反震 / 激流连射，按炮倍公平缩放费用）、仙气蓄力狂暴态、满能量「贯海仙剑」全屏斩击。
3. **经典高爽感功能鱼与街机精华（零付费局内爽点）**：紫电连锁鱼、灵爆清场鱼、招财金鱼王、悬赏海捕鱼、一网打尽同种圈鱼、青龙蓄能激光炮免费超武箱、玄涡黑洞蟹、五大编队鱼潮（双龙戏珠 / 锦鲤长河 / 四海归心 / 龙门阵 / 金玉满堂）、局内免费三选一仙缘词条、龙宫三层砸金蛋彩蛋（首蛋必中、随时见好就收、40% 保底回礼）、新春 8 格转盘与 60 秒渔王竞速、公平 3 轮淘汰晋级大奖赛（4进2→4进2→决赛，6 阶永久不掉段位）、每周五行潮汐与 4 大奇趣轮换模式。

---

## 三、新电脑一键初始化与全栈联调指南

### 1. 基础环境依赖
- **Git + Git LFS**（`git lfs install`）
- **Go 1.24+**（编译与测试 `buyu-fishing-server`）
- **Unity 7000.0.0a22 / 7000.0.0a23**（含 WebGL Build Support 与 Windows Build Support）
- **Python 3.10+ + Pillow**（用于同源 1:1 切图 QA、资产合库 `scripts/sync-art-database.py`、10,000 局蒙特卡洛仿真 `scripts/simulate_balance_mc.py` 与本地 WebGL CDN 预览 `scripts/serve-webgl-local.py`）
- **本地 Codex CLI**（执行一次 `codex login` 即可无缝调用 `gpt-image-2.6-sunburst` + `max` 生图）
- **（可选）本地 Tripo**（仅当后续扩展新增 3D 网格资产时按需检测调用；当前 2D/2.5D 角色统一采用分层骨骼绑定）

### 2. 克隆、拉取 LFS 与启动验证
```powershell
git lfs install
git clone https://github.com/lhl-java/buyu.git
cd buyu
.\scripts\init-workspace.ps1

# 服务端测试与启动
cd buyu-fishing-server
go test -v ./...
cd ..
.\scripts\start-buyu-server.ps1

# 三风格 & 横/竖屏 WebGL 构建（自动核验首包 <= 4 MiB）
.\scripts\build-unity-theme.ps1 -GameTheme dao_q -Orientation landscape -Target WebGL
python .\scripts\serve-webgl-local.py --port 8088
```

> 历史迭代细节与早期资产清单同时保留于 [docs/PROGRESS_AND_HANDOFF.md](docs/PROGRESS_AND_HANDOFF.md)、[docs/FAIR_MONETIZATION_AND_ARCHITECTURE.md](docs/FAIR_MONETIZATION_AND_ARCHITECTURE.md)、[docs/FIVE_DIMENSION_AUDIT_AND_OPTIMIZATION_PLAN.md](docs/FIVE_DIMENSION_AUDIT_AND_OPTIMIZATION_PLAN.md)、[docs/MONTE_CARLO_BALANCE_REPORT.md](docs/MONTE_CARLO_BALANCE_REPORT.md) 与 [docs/VISUAL_SCORECARD_90PT.md](docs/VISUAL_SCORECARD_90PT.md)。
