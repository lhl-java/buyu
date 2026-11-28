# 《灵海仙渔》多人联机新增美术需求清单（给 Codex 制作）

> **沿用统一规范**：严格沿用 `buyu-image` 的**道家Q版参考体系**、真透明 RGBA PNG、固定画布整数平移注册（不按逐帧透明包围框缩放）、随包 Noto CJK 字体；所有需求均已核对现有 924 张运行 PNG，**无任何重复项**。

---

## P0 · 4人同屏核心差异化与反馈（最高优先级，直接影响联机可读性）

| 编号 | 资产名称 | 建议资源路径 / ID | 规格要求 | 接入用途 |
|---|---|---|---|---|
| **ART-M01** | **6 套炮台专属弹丸（6张）** | `assets/projectiles/bullet-{hulu,yunwen,lianhua,leizhen,hanjing,longyu}.png` | 128×128 真透明 PNG，统一朝上或注明 `headAnchor` + `artForward` | 目前 6 套炮台共用 1 张 `icons/bullet`，4 人同屏看不清谁射的什么炮：葫芦金丹弹、云纹灵弹、莲华光球、雷霆电球、玄冰寒晶、龙吟金龙弹 |
| **ART-M02** | **炮口发射灵光/焰闪 FX** | `assets/fx/fx-muzzle-flash/frame-00..05.png` | 6 帧 16FPS 单次，256×256 固定底心根点 `(0.5, 0.85)` | 挂在 6 套炮台已登记的 `muzzle` 子节点，开炮瞬间反馈 |
| **ART-M03** | **本机座位高亮光环 & “我”角标** | `assets/ornaments/seat-self-ring.png`、`assets/ui/hud/seat-tag-self.png` | 256×256 玉金仙阵光环 + 96×48 无字/徽记底标 | 4 人同屏一眼定位自己坐在哪一座（尤其支持上下 4 座） |
| **ART-M04** | **空座位“虚位以待”底盘** | `assets/ui/hud/seat-empty-pad.png` | 360×140 玉纹祥云占位底板（含透明边距，文字由客户端实时排版） | 替代当前代码里的临时 tooltip 占位，支持点击邀请好友入座 |
| **ART-M05** | **飞行金币/铜钱帧动画** | `assets/fx/fx-coin-fly/frame-00..07.png` | 8 帧 16FPS 循环，128×128 居中根点，旋转道家古铜钱/金元宝 | 捕鱼爆金后从鱼体飞向对应玩家炮台，是多人捕鱼最核心的爽感反馈 |

---

## P1 · Boss 共斗、技能氛围与多档鱼网（显著提升网游爽感）

| 编号 | 资产名称 | 建议资源路径 / ID | 规格要求 | 接入用途 |
|---|---|---|---|---|
| **ART-M06** | **Boss 来袭警示无字横幅** | `assets/ui/hud/boss-warning-banner.png` | 1200×240 金红祥云+龙鳞/道纹横幅底图（无字，文字由客户端实时排版） | 龙王(`35-longwang`) / 金龙锦鲤(`34-jinlongli`) / 玄海巨鲸(`36-xuanjing`) 进场全桌告警 |
| **ART-M07** | **Boss 专用血条框与头饰** | `assets/ui/hud/boss-hp-frame.png`、`assets/ui/hud/boss-hp-fill.png` | 520×64 九宫格或定宽金红血条底框 + 独立填充条 | 替换当前复用普通 `progress-track` 的临时 Boss 血条 |
| **ART-M08** | **冰封全屏结霜边框叠层** | `assets/ui/hud/freeze-screen-vignette.png` | 1920×1080 边缘玄冰霜纹、中心完全透明 | 任意玩家施放“冰封”技能时，同桌 4 人全屏同步结霜（替换当前纯色半透蓝遮罩） |
| **ART-M09** | **高阶鱼网特效（中/高 2 档）** | `assets/fx/fx-net-gold/`、`assets/fx/fx-net-dragon/` | 各 16 帧 16FPS 单次，对齐现有 `fx-net` 规范 | 目前只有 1 套通用 `fx-net`，按低/中/高炮倍自动升级网效 |
| **ART-M10** | **爆金连击大奖转环** | `assets/ui/hud/jackpot-ring.png` + 艺术数字 `assets/ui/numbers/gold-digits.png` | 512×512 金龙/八卦大奖圆盘底图 + `0-9, +, ×, ,` 等宽数字图集 | 捕中大鱼或 Boss 击杀时的全桌爆金播报与飘字 |

---

## P2 · 多人社交、组队同桌与状态细化

| 编号 | 资产名称 | 建议资源路径 / ID | 规格要求 | 接入用途 |
|---|---|---|---|---|
| **ART-M11** | **同桌快捷表情/喊话气泡（6个）** | `assets/emotes/emote-{focus-boss,nice,haha,thanks,hold-on,sweat}.png` + `assets/ui/hud/chat-bubble.png` | 160×160 Q版道童/小鱼表情 + 九宫格聊天气泡 | 4 人同桌一键互动（“集火龙王！”、“漂亮！”、“谢谢大佬”） |
| **ART-M12** | **联机状态小图标（3个）** | `assets/icons/offline-badge.png`、`assets/ornaments/leader-crown.png`、`assets/icons/invite-friend.png` | 128×128 与现有 `assets/icons/` 笔触统一 | 队友断线重连标记、组队房主玉冠、空位邀请好友按钮 |
| **ART-M13** | **3 位 Boss 怒态（rage）补齐** | `assets/animations/{34-jinlongli,35-longwang,36-xuanjing}/rage/frame-00..07.png` | 8 帧循环，对齐现有 `attack` 帧尺度和固定根点 | 现有库中 3 Boss 有 `swim/capture/attack`，半血狂暴共斗阶段可切 `rage` 动作 |
