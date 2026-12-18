# 《灵海仙渔》多人联机全栈架构与良心商业化设计规范

> 本文档完整沉淀《灵海仙渔》的仓库拓扑、服务端解耦架构、全平台 Unity 客户端底座、玩家体验四条硬红线与按端分层良心商业化落地方案。仓内一律使用相对路径，不包含任何本机盘符、用户名或明文 API Key。

---

## 一、仓库拓扑与 Git LFS 瘦身

| 仓库 | 角色 | 说明 |
| --- | --- | --- |
| `buyu`（主控仓） | Umbrella 父仓 | 统一锁定 4 个相对路径 Submodule（`../<repo>.git`）及编排脚本（`scripts/`）与架构/接续文档（`docs/`） |
| `buyu-image` | 美术与 LFS 资产仓 | 设计源图（`designs/`）与正式运行图（`assets/`）彻底分离；当前纳管 `1,100` 张独立运行时 PNG（`1,014` 静态资产 + `98` 套动画），全部 AI 新增图均附带相对路径 `.generation.json` 来源回执 |
| `buyu-server` | 局外平台服（纯净 Fork） | Fork 自 `luyuan-cpp/xuanming-server-mmo` 并保留 `upstream` 上游同步链路，零修改上游原文件，通过 `scripts/sync-upstream-server.ps1` 零冲突快进跟进上游修复 |
| `buyu-fishing-server` | 独立多人实时战斗服 | 独立 Go 1.24 实时捕鱼战斗服 + 局外接口 + 公平晋级大奖赛 + 良心商业化模块，彻底脱离原 MMO 回合制战斗服，通过 `XuanmingHTTPBridge`（建房/票据/幂等结算）与平台服解耦对接 |
| `buyu-client` | 跨全端 Unity 客户端 | 3 大运行时底座 + 统一 `IPlatformService` 平台适配层，覆盖 PC / 移动端 / 国内外小游戏与网页 / 主机预留 |

---

## 二、服务端架构评估与接口规范

1. **架构可行性结论**：**纯净上游 Fork + 独立专属战斗服**是最优解。
   - 上游 `xuanming-server-mmo` 持续高频演进（目前已多次实测 `merge --ff-only upstream/main` 零冲突跟进），保持 `buyu-server` 零侵入即可无痛继承所有基础架构与严重 Bug 修复。
   - 多人实时捕鱼是高频帧同步/弹道/鱼潮/Boss 共斗场景，独立 Go 服务 `buyu-fishing-server` 同时开放 HTTP (`:8081`)、原生 TCP (`:19100`) 与二进制 WebSocket (`:19101/ws`)，互不牵绊。
2. **WebGL / 小游戏兼容契约**：
   - 全量 HTTP 接口内置 `withCORS` 中间件，默认放行 `OPTIONS` 预检请求（HTTP 204）与 `Content-Type, Authorization, X-Internal-Key, X-Requested-With` 头。
   - `Profile` 响应在保留 `map` 兼容老客户端的同时，由 `cloneProfile` 统一生成排序稳定的 **Unity `JsonUtility` 扁平数组字段**：`bag_list`、`encyclopedia_list`、`equipped_cosmetic_list`、`entitlement_list`。

---

## 三、全平台 Unity 客户端底座（3 底座 + 1 适配层）

统一收口至 `Assets/Scripts/Platform/IPlatformService.cs`，涵盖登录票据、好友同桌邀请、成就、云存档、震动、小游戏胶囊安全区、自愿激励视频广告与渠道权益验证：

1. **PC / 桌面端底座（`DesktopPlatformService`）**：Steam（含 Steam Deck 16:10）/ WeGame / Epic / TapTap PC / itch.io；键鼠 + 手柄双输入；`BuyToPlayPlusDlc` 零广告模式。
2. **原生移动端底座（`MobilePlatformService`）**：Android / iOS / HarmonyOS NEXT（TapTap / 好游快爆 / B 站 / 4399 / App Store / Google Play / 国内应用商店）；触控 + 刘海安全区 + ASTC 压缩预设（`BuyuPlatformBuildTools.ConfigureMobileAstcPreset`）。
3. **WebGL / WASM 小游戏与网页底座（`WebMiniGamePlatformService` + `BuyuWebSocket.jslib` + `BuyuPlatformBridge.jslib`）**：自动识别 `wx`（微信）/ `tt`（抖音）/ `ks`（快手）/ `qq` / `bl` / `my` / `qg` 及海外 Discord Activities / YouTube Playables / Poki / CrazyGames / Telegram Mini Apps；全走 WSS/HTTPS，采用分层按需预加载与远端 CDN 导出瘦身（`ExportRemoteCdnArtForWebGLAndWeChat`）。
4. **主机平台预留（`ConsolePlatformService`）**：Switch / Switch 2 / PS5 / Xbox Series X|S；`BuyuOnlineSceneBuilder` 场景构建期直接挂载 `EventSystem` + `StandaloneInputModule`，所有弹窗开启时自动聚焦首个可交互 `Selectable` 控件，支持纯手柄焦点导航。

---

## 四、玩家体验四条硬红线与良心商业化落地（「不肝、不氪、不像上班、随时玩」）

### 1. 四条体验硬红线（已写入服务端启动期硬校验）
- **校验函数**：`player.ValidateEthicalMonetizationInvariants()` 在 `server.New(...)` 启动时强制执行，任何违背将直接拒绝启动并在单元测试中报错：
  - `pay_to_win == false`、`gacha_for_stats == false`、`forced_interstitials == false`、`stamina_lock == false`、`season_wipe_pass == false`
  - **商城 / 纯外观 / 组合包 / 权益礼包数据模型全部硬约束 `combat_bonus == 0`**。
- **永久禁抽卡决策（禁止所有付费抽卡与概率盲盒）**：以后**绝不做任何形式的付费抽卡、十连池、概率开箱或盲盒**（既不做数值/炮台/护法抽卡，也不做纯外观概率盲盒）。所有付费外观一律采用明码标价直购、1 小时免费试穿、8 折组合包或四选一自选匣；如需“开奖/选牌爽感”，仅允许**零付费、离局清零**的局内免费玩法（如局内免费 8 格新春大转盘、局内免费三选一临时词条）。
- **不像上班**：彻底清零“每日逼打卡”措辞，改为「本周轻松目标（每周一 05:00 刷新）」与「七日迎新见面礼（累计不断签）」；无体力卡死限制，灵币低于 `500` 时提供每周 21 次免费灵泉救济池（`+3,000`）；36 种灵鱼图鉴额外附带 12/24/36 种免费 0 数值收集里程碑外观。
- **不肝、随时玩**：单局随进随退，独行玩家自动触发冷启动 AI 古典名将陪玩（真人进桌秒让座）；公平 3 轮淘汰晋级大奖赛 3~4 分钟一届、统一发放 `10,000` 免费公平筹码，6 阶仙渔段位永不清零、永不掉段。

### 2. 按端分层的良心变现体系（V2 升级已落地）
| 平台层 | 变现策略 | 已落地接口与 UI |
| --- | --- | --- |
| **PC / 主机端（Steam / WeGame）** | 低价买断本体 + 0 数值「一人买断全桌共享主题」内容/支持者 DLC（零广告） | `dlc_spring_palace_pack`、`dlc_classics_wardrobe`、`dlc_host_party_pack`（东海开黑支持者包，房主带 3 名免费好友共享龙宫盛宴主题）；`-channel-mode=steam_pc` 自动关闭广告位；`POST /api/monetization/unlock-entitlement` |
| **小游戏 / 网页端（无版号合规隔离）** | 零强制插屏；仅提供周池 35 次（UTC+8 周一 05:00，零日清打卡）的 3 大按需自愿激励视频 + 一次性「永久免广告特权卡」；国内无版号期可通过 `-channel-mode=cn_no_isbn_minigame` 物理隐藏真钱内购与赠礼 | `POST /api/monetization/voluntary-ad-reward` 支持 `harbor_bonus`（+1,500 灵币）、`cosmetic_trial_1h`（指定纯外观 1 小时试穿）、`relief_double`（+3,000 灵币）；`ad_free_forever` 全部直接 `ad_skipped: true` 秒领 |
| **全平台长期营收（高曝光纯外观 + 先试后买 + 节庆自选匣）** | 15 件明码标价 0 数值高曝光纯外观（含贯海仙剑大招换肤、元宝雨/青玉弹道、斩龙全桌横幅、名著拜年语音包、脆玉古筝爆金音效包、双全桌共享主题）+ 4 套 8 折自动折减组合包 + 1 小时免费试穿种草 + 定时无值守四选一节庆自选匣 | `POST /api/monetization/start-trial`（永不授永久权、实机全桌可见）；`POST /api/monetization/buy-choice-box`（服务端时间窗裁决，直授免开箱）；`POST /api/monetization/buy-bundle` |
| **5 卷「永不绝版」游历手记书架** | 5 本独立主题卷宗（新春招财 / 三国水战 / 梁山聚义 / 大圣闹海 / 东海龙宫）永不下架、0 消耗自由切换在研卷宗、单卷满点自动顺延下一未满卷宗、支持好友互赠典藏轨与渠道退款精准回收 | `POST /api/monetization/select-pass`、`POST /api/monetization/unlock-pass-book`、`POST /api/monetization/claim-pass`、`POST /api/monetization/gift-cosmetic`、`POST /api/monetization/revoke-gift` |
| **零每日打卡「仙渔轻享卡」（月/季卡）** | 30 天月卡 / 90 天季享卡（最多叠加 180 天），绝不拆成每天上线领！开卡一次性直赠灵玉与纪念外观 + 每周 3 次全衣柜 1 小时随心试穿 + 开黑房主自选主题权 | `POST /api/monetization/buy-light-card`（`light_card_monthly` / `light_card_quarterly`） |
| **「同桌请客 / 财神烟花」情绪复购耗材** | 3 款 0 数值 4 人渔桌欢庆耗材（天海祈福灵灯 / 财神元宝烟花 / 仙港请茶席），一人燃放全桌共享满屏演出并派发可点击喜气红包；同桌领红包设个人每周 12,000 灵币软顶防蹲点挂机 | `POST /api/monetization/table-celebrate` + 房间实时广播 `FishingEmoteBroadcast(celebrate:*)` & `FishingFortuneWheelBroadcast(WinSliceIndex=255)` + `FishingRedPacketClaimRequest` |
| **多人同桌社交视觉共享 & 裂变** | 房内任一队友佩戴或 1 小时试用「新春聚宝海宴 / 东海龙宫盛宴」主题，全桌 4 人通过 `shared_room_theme_id` 自动共享视觉氛围；支持「好友私密桌」+ `?room_id=` / 微信 `query.room_id` 链接直达入桌 + 房主/轻享卡/DLC 局内一键切换全桌主题；战后提供趣味头衔战报一键复制拉好友开黑 | `FishingTableSnapshot.shared_room_theme_id` + `POST /api/fishing/room-theme` + `private_room`/`allow_bots` + `BuyuPlatformBridge.jslib` 直达参数 + 客户端趣味战报卡 + 新手 60 秒破冰引导 |
| **商业化工程防双扣 & 撤单合规** | 所有购买/解锁接口支持 `client_request_id` 幂等重放防双扣，生产环境可通过 `-require-receipt` 强制核验平台支付票据（Steam/Apple/Google/微信米大师/抖音），并支持 `TX_PAYMENT_REVERSAL` 撤单干净回收对应权益且绝不扣损正常灵币 | `internal/player/payment_and_codex.go` + `POST /api/monetization/payment-reversal` + `-require-receipt` |
