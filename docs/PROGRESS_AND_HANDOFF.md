# 《灵海仙渔》全栈研发进度与换电脑无缝接续指南

> 本仓库全部代码、脚本、配置、子模块地址（`../<repo>.git`）与图片 `.generation.json` 来源回执均采用**仓库相对路径**，不包含任何本机盘符、用户名或明文 API Key。

## 一、换新电脑一键接续步骤

### 1. 基础环境依赖
- **Git + Git LFS**（`git lfs install`）
- **Go 1.24+**（用于独立多人捕鱼战斗服 `buyu-fishing-server`）
- **Unity 7000.0.0a22**（已在 `7000.0.0a22 (dbac4d68c4de)` 实机通过 `ValidateOnlineProject` 全量导入、场景构建与精灵校验）
- **Python 3.10+ + Pillow**（用于 `scripts/sync-art-database.py` 资产目录合库）
- **protoc + protoc-gen-go**（仅修改 `fishing.proto` 时需要）

### 2. 拉取主控仓与全部 4 个 Submodule（含 `buyu-image` 全部 2,140 个 Git LFS 资产）
```powershell
git lfs install
git clone https://github.com/lhl-java/buyu.git
cd buyu
# 推荐：一键同步全部 4 个子模块、配置 buyu-server upstream 并拉取全部 Git LFS 实图与字体
.\scripts\init-workspace.ps1
```
> 若已使用 `git clone --recurse-submodules https://github.com/lhl-java/buyu.git` 克隆，请务必再执行 `git submodule foreach --recursive git lfs pull`（根目录直接执行 `git lfs pull` 不会拉取子模块 `buyu-image` 里的 LFS 美术与字体）。
> 若仅需开发服务端、无需立即下载设计源图，可运行 `.\scripts\init-workspace.ps1 -RuntimeArtOnly`。
> 提示：若新机推送多账号 GitHub 仓库，请先用 `gh auth login` 登录 `lhl-java` 并确保 `gh auth switch -u lhl-java`。

### 3. 一键启动独立多人捕鱼战斗服 & 联调测试
```powershell
# 运行服务端全量自动化集成测试（含 4 大新玩法、外部平台桥接、票据续签与幂等结算）
cd buyu-fishing-server
go test -v ./...

# 一键启动独立战斗服（HTTP :8081 / Native TCP :19100 / WebSocket :19101/ws；若 Windows Hyper-V 保留默认端口会自动避让并由 HTTP 动态下发端口）
# 默认以 -dev 本地模式启动；生产部署加 -Production 并先设置 BUYU_TICKET_SECRET / BUYU_INTERNAL_KEY 环境变量（缺失即拒绝启动，见 buyu-fishing-server/README.md）
cd ..
.\scripts\start-buyu-server.ps1

# 一键打开 Unity 7000.0.0a22 客户端工程（支持自动查找本机安装路径或通过 UNITY_EDITOR_PATH 指定）
.\scripts\open-unity-client.bat

# 本地多开联机（先在 Unity 菜单执行 Buyu -> Build -> Build Windows 64-bit Standalone Client 生成 dist/win64/BuyuClient.exe）
.\scripts\launch-3-clients.bat
# 本地 WebGL 测试（先在 Unity 菜单执行 Buyu -> Build -> Build WebGL Client 生成 dist/webgl 与 dist/cdn/BuyuArt）
python .\scripts\serve-webgl-local.py --port 8088
```

> **字体与运行时美术说明**：`buyu-client/Assets/Resources/Buyu/Fonts/` 与 `Assets/StreamingAssets/BuyuArt/` 均为 `.gitignore` 忽略目录，源文件统一保存在 `buyu-image/buyu-image/assets/`（Git LFS）。Unity Editor 下通过 UPM 相对路径 `file:../../buyu-image/buyu-image/assets` 直读；打 PC/移动/WebGL 包时由菜单 `Buyu -> Build Prep` / `Buyu -> Build` 自动从 `buyu-image` 拷贝生成。

### 4. 配置两级 AI 生图脚本（仅在需要 AI 补图时，严禁明文 Key 进仓）
随仓已内置零密钥跨平台脚本 `./tools/Invoke-ImageApi.ps1` 与 `./tools/Manage-Keys.ps1`（默认锁定 `gpt-image-2.6-sunburst` + `quality: "max"`，自动两级兜底）：
- **方式 A（第一顺位：OpenAI API Key）**：在 Windows 上运行 `.\tools\Manage-Keys.ps1 -Action Set -Slot 1 -Label "<label>"` 加密写入本机仓外 `%LOCALAPPDATA%\DaoGameImageApi\keys.dpapi.json` 并用 `-Action Check` 验证，或跨平台设置 `$env:OPENAI_API_KEY`。
- **方式 B（第二顺位：本机 Codex 账号自动接管）**：若未配 API Key 或额度耗尽，只需在本机执行一次 `codex login`，脚本会自动调用本机 `codex exec` 生成并校验 PNG + `.generation.json` 回执。
- **严禁将任何明文 Key 写入 Git 仓库。**

### 5. 零冲突同步上游平台服修复（`xuanming-server-mmo`）
```powershell
.\scripts\sync-upstream-server.ps1 -PreviewOnly
.\scripts\sync-upstream-server.ps1
```

---

## 二、当前已完成功能与资产总览

### 1. 仓库拓扑与当前锁定提交（2026-12-27 换机前全量核验）
- `lhl-java/buyu`（`main`）：总控父仓，统一锁定 4 个 submodule、文档与跨端脚本。
- `lhl-java/buyu-image`（`28cbc5f`）：Git LFS 瘦身完成（**2,140 个 LFS 资产含字体已全部推至远端**），设计源图（`designs/`）与正式运行时（`assets/`）彻底分离；含 1:1 `table-hud-v2` 渔桌 HUD/弹窗/大厅卡壳、`LXGWWenKaiLite` 字体与 90 分美术品质门禁。
- `lhl-java/buyu-server`（`921f7e89c`）：`luyuan-cpp/xuanming-server-mmo` 纯净 Fork（零冲突跟进上游最新；23 个 C++ `third_party/*` 子模块默认不初始化，独立捕鱼服完全不依赖）。
- `lhl-java/buyu-fishing-server`（`450284f`）：完全独立的 Go 1.24 多人实时捕鱼战斗服 + 局外接口 + `XuanmingHTTPBridge` 平台解耦接口 + 良心商业化（`combat_bonus == 0` 硬校验、永久禁付费抽卡/盲盒）+ 公平晋级大奖赛 + 五维审计优化（`19fce1d`）+ P0 安全与经济漏洞收口（`450284f`：Session Token 鉴权、生产 fail-closed 环境变量强校验、支付收据防重放、钱包与高倍技能/RTP 漏洞封堵）。
- `lhl-java/buyu-client`（`6282131`）：Unity `7000.0.0a22 (dbac4d68c4de)` + URP `17.7.0` 跨全平台客户端，已完成五维审计优化（`1f79339`）、全接口服务端 Session Token 透传（`0d39440`）与 WebGL 依赖/查询参数鉴权隔离及构建配置修复（`6282131`），覆盖 PC、原生移动端、国内小游戏与海外网页小游戏，并预留主机手柄焦点导航。
- 完整架构与良心商业化设计规范见 `docs/FAIR_MONETIZATION_AND_ARCHITECTURE.md`，五维审计详情见 `docs/FIVE_DIMENSION_AUDIT_AND_OPTIMIZATION_PLAN.md`。

### 2. 已全量接入的运行时美术资产（`1,100` 张独立 PNG / `1,014` 静态资产 / `98` 套动画，零缺失）
- 基础套件（924 PNG / 89 动画）：31 屏完整 UI、4 大海域、36 规范鱼种、6 炮、6 技能、3 海域 Boss、道童动画。
- `multiplayer-v1`（112 PNG / 7 动画）：鱼潮/Boss 横幅、Boss 血条、狂暴蓄力条、爆金转环+艺术字、6 炮专属弹丸、三档渔网、冰封霜框、6 战术表情与聊天气泡、座位光环/空座/断线/房主标、Boss 怒态循环。
- `multiplayer-v2` & `guardian-classics-v2`（36 PNG / 1 动画）：3 种功能鱼底环、紫电光束、合击铭牌、Boss 反击预警与 8 帧灵盾反震、9 位古典护法名将（关羽/诸葛亮/赵云/鲁智深/林冲/武松/孙悟空/猪八戒/哪吒）全身+头像+4 枚神通图标。
- `multiplayer-v3`（18 PNG / 1 动画）：三界阵营羁绊徽章（3）、贯海仙剑飞行体+8 帧终爆、新春 8 格大转盘 3 层底图+同桌红包、60 秒渔王竞速积分条+金冠。
- `spring-festival-v1`（4 PNG，`gpt-image-2.6-sunburst / max`）：启动页与仙港大厅春节顶部挂饰边条、贯海仙剑专属按钮（常态/按下态）、同桌庆典通用横幅底板，全部附带 `.generation.json` 逐图来源回执。
- `monetization-v1`（3 PNG，`gpt-image-2.6-sunburst / max`）：永久免广告特权卡玉牌图标、永不过期游历通行证徽章、中心全透明镂空的招财金元宝头像框，全部附带相对路径 `.generation.json` 来源回执。
- `tournament-v1`（3 PNG，`gpt-image-2.6-sunburst / max`）：公平晋级大奖赛金杯图标、鲤鱼跃龙门晋级玉印徽章、总冠军荣耀龙纹冠冕纹章，全部附带相对路径 `.generation.json` 来源回执。

### 3. 冷启动陪玩、防卡死收口、良心商业化与公平晋级大奖赛（「不肝、不氪、不像上班、随时玩」）
- **多人公平晋级大奖赛 & 永久段位晋升（`/api/tournament/*` + `MSG_FISHING_TOURNAMENT_UPDATE`）**：
  - 3 档随时报名秒开杯赛（`青澜新秀晋级杯 [免费]` / `新春招财大奖赛` / `东海龙王大师杯`），全员发放等额免费赛场筹码（`10,000~12,000`），不扣主灵币、零数值碾压；支持真人同桌匹配与 AI 名将补位。
  - 真实 3 轮淘汰晋级：`第 1 轮海选 (4进2)` → `第 2 轮半决赛 (4进2)` → `第 3 轮东海龙宫 Boss 巅峰决赛`，晋级自动无缝切换更高海域并保留 15% 上轮领先底分，止步亦发放保底奖励与段位积分。
  - 6 阶永久仙渔段位（`灵海新秀 → 碧波钓客 → 蓬莱捕手 → 四海宗师 → 龙宫魁首 → 灵海渔圣`）永不清零、永不掉段，升段自动发放贺礼邮件，并接入排行榜第 4 页签「赛事段位榜」。
- **同桌 AI 道友自动补位（真人进桌秒让座）**：房间仅 1 位真人时自动补位 2 名古典护法名将 AI 道友（首位优先匹配真人同阵营直接激活三界阵营羁绊），陪打 Boss 触发合击、参与 60 秒竞速、发表情，房间列表仍只计真人人数；一旦第 2 位真人入桌，AI 立刻让座退场。
- **防卡死周池化灵泉救济金（`POST /api/player/relief`）与本周轻松目标**：彻底清除所有“每日打卡/今日任务”措辞——4 项休闲目标统一改为「本周轻松目标」（UTC+8 周一 05:00 刷新），灵币 `< 500` 时提供每周 21 次免费灵泉救济（`+3,000` 灵币，同步入账至在桌实时座位与持久存档），随时开玩零焦虑。
- **零 Pay-to-Win 良心商业化 V2 体系（参照 `xuanming` V2 总纲落地，`/api/monetization/*` + `IPlatformService`）**：
  - **四条硬红线 & 渠道合规隔离**：服务端启动硬校验全部 7 类商品 `combat_bonus == 0`；支持 `-channel-mode=cn_no_isbn_minigame`（物理隐藏真钱内购与赠礼，仅留合规 IAA）与 `steam_pc`（纯净零广告 + 支持者 DLC）。
  - **5 卷永不绝版游历手记书架**：新春招财 / 三国水战 / 梁山聚义 / 大圣闹海 / 东海龙宫 5 卷永不下架，0 消耗切换在研卷宗，满卷自动顺延下一卷，支持好友赠卷与渠道退款回收（`/api/monetization/revoke-gift`）。
  - **高曝光纯外观 + 1 小时免费试穿 + 定时四选一节庆自选匣**：扩充至 15 件高曝光零数值外观（贯海仙剑大招换肤、弹道与元宝雨、斩龙全桌横幅、名著拜年语音包、脆玉古筝爆金音效包、双全桌共享主题）与 4 套 8 折自动折减组合包；全未拥有外观支持 1 小时实机免费试穿（永不授永久权）；支持无值守定时四选一自选匣。
  - **零每日打卡轻享月/季卡 & 同桌请客财神烟花**：30 天月卡 / 90 天季享卡（最多叠加 180 天，开卡一次直赠 + 每周 3 次随心试穿，绝无每日领奖）；4 人渔桌一键燃放天海灵灯 / 财神烟花 / 仙港茶席，全桌满屏演出 + 可抢喜气红包（设个人周领 12,000 绑定上限防挂机）。
  - **周池化 35 次按需自愿激励视频**：彻底替代日清打卡，提供仙港福礼 / 衣柜续试 1 小时 / 灵泉加码 3 个爽点，持「永久免广告特权卡」全部秒跳广告直领。
- **每周奇趣轮换局内 HUD、好友一键开黑私密桌与商业化工程收口**：
  - 完整收口 `rotation_v4` 服务端与客户端局内交互：客户端新增顶部轻量奇趣 HUD 条（`BuyuRotationHudBar`，实时展示万炮同源暗投倒计时、阴阳潮汐 30 秒翻倍倒计时、灵鲤护航血条波次、三界灵脉阵营比分条，并在 60 秒渔王竞速开启时自动错位零遮挡）与「万炮同源」10 秒暗投选炮+急律仙法弹窗（`BuyuCloneVoteModal`，直连 `FishingCloneVoteRequest`）；
  - 完整打通好友一键开黑闭环：支持创建不出现在公共列表、不自动拼路人的「好友私密桌」（`private_room` + 可选 `allow_bots`）；WebGL / 微信/抖音小游戏（`BuyuPlatformBridge.jslib`）与桌面端支持 `?room_id=XXXX` / `query.room_id` / `-room=` 启动直达入桌；支持房主/轻享卡/支持者 DLC 在桌内右侧一键实时切换全桌共享主题（`POST /api/fishing/room-theme` + `theme:*` 实时广播）；
  - 完成上线前商业化工程与图鉴收集收口：接入统一平台支付票据核验接口（`-require-receipt` 生产严格模式开关）+ `client_request_id` 幂等防双扣账本 + `POST /api/monetization/payment-reversal` 撤单无损回收接口；36 种灵鱼图鉴新增 12/24/36 种免费 0 数值收集外观里程碑（`POST /api/encyclopedia/milestone`）；
  - 服务端全链路 Go 集成测试全部通过，客户端与服务端 **187 处图标资源 ID 零缺失**，`BuyuClient`（0 警告 0 错误）与 `BuyuClient.Editor`（0 错误）均编译通过，并已在 **Unity 7000.0.0a22 真机 PlayMode 下完成 10 屏逐图视觉复检（`BuyuUiVisualAudit.Run` 零异常、16:9 与 21:9 零遮挡）**。

---

## 三、新电脑接续重点（下一步待推进项）

1. **90 分成品品质门禁打磨（见 `AGENTS.md` §2.5）**：
   - UI / 场景 / 动作手感 / 数值仿真四大门禁逐项落地（如补齐实机截屏与靶图对照、Python 5,000–10,000 局蒙特卡洛数值仿真报告落盘 `docs/`、4 段动作与 `AudioMixer` 总线核验）。
2. **五维审计 P2 规划项（见 `docs/FIVE_DIMENSION_AUDIT_AND_OPTIMIZATION_PLAN.md`）**：
   - 离线大图集 / Addressables `SpriteAtlas` 分包 + WebGL Gzip/Brotli 压缩优化首包与 Draw Call；
   - 高频 HUD/飘字升级 TextMeshPro SDF（去除动态读数 `bestFit`）；
   - 海面轻量水波 Shader 与实体 `AudioMixer` 资产（BGM/SFX/UI/Boss 闪避 Ducking）；
   - 旧版 `InputManager` 升级至 Unity Input System（ActionMap + 手柄自动切换）；
   - 普通鱼基础 `BaseRate` 平衡补丁（依据 `TestBalanceSpeciesRTPAudit` 与蒙特卡洛仿真结果调优叠加 RTP）。
3. **本机外置依赖（新电脑按需配置，不入 Git）**：
   - 38 仓 GameDev Agent Skills：从 `https://github.com/luyuan-cpp/gamedev-agent-skills-list` 安装到 `~/.agents/skills` / `~/.gemini/config/skills` 等；
   - AI 生图凭证：`.\tools\Manage-Keys.ps1` 配置 OpenAI Key 或执行 `codex login`；
   - 仅本地生成物（已 `.gitignore`，不入仓）：`dist/`（Win64/WebGL 构建包与 CDN 导出目录）、`logs/`、`buyu-fishing-server/data/`（本地测试玩家存档）。
