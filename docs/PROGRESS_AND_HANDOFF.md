# 《灵海仙渔》全栈研发进度与换电脑无缝接续指南

> 本仓库全部代码、脚本、配置、子模块地址（`../<repo>.git`）与图片 `.generation.json` 来源回执均采用**仓库相对路径**，不包含任何本机盘符、用户名或明文 API Key。

## 一、换新电脑一键接续步骤

### 1. 基础环境依赖
- **Git + Git LFS**（`git lfs install`）
- **Go 1.24+**（用于独立多人捕鱼战斗服 `buyu-fishing-server`）
- **Unity 6000.x+**（推荐 `6000.6.0f1` 及以上，用于 `buyu-client`）
- **Python 3.10+ + Pillow**（用于 `scripts/sync-art-database.py` 资产目录合库）
- **protoc + protoc-gen-go**（仅修改 `fishing.proto` 时需要）

### 2. 拉取主控仓与全部 4 个 Submodule
```powershell
git clone --recurse-submodules https://github.com/lhl-java/buyu.git
cd buyu
git lfs pull
```
> 若仅需开发服务端、无需立即下载大美术源图，也可运行 `.\scripts\init-workspace.ps1`。

### 3. 一键启动独立多人捕鱼战斗服 & 联调测试
```powershell
# 运行服务端全量自动化集成测试（含 4 大新玩法、外部平台桥接、票据续签与幂等结算）
cd buyu-fishing-server
go test -v ./...

# 一键启动独立战斗服（HTTP :8081 / Native TCP :19100 / WebSocket :19101/ws）
cd ..
.\scripts\start-buyu-server.ps1
```

### 4. 配置本机多 Key OpenAI 生图脚本（仅在需要 AI 补图时，不入仓）
将加密密钥库放在本机仓外目录 `%LOCALAPPDATA%\DaoGameImageApi\`，通过 `Manage-Keys.ps1 -Action Set -Slot <N> -Label "<label>"` 写入并用 `-Action Check` 验证（默认锁定 `gpt-image-2.6-sunburst` + `quality: "max"`）。**严禁将任何明文 Key 写入 Git 仓库。**

### 5. 零冲突同步上游平台服修复（`xuanming-server-mmo`）
```powershell
.\scripts\sync-upstream-server.ps1 -PreviewOnly
.\scripts\sync-upstream-server.ps1
```

---

## 二、当前已完成功能与资产总览

### 1. 仓库拓扑与 LFS 瘦身
- `lhl-java/buyu`：总控父仓，统一锁定 4 个 submodule 及跨端工具脚本。
- `lhl-java/buyu-image`：Git LFS 瘦身完成（对象包约 `8.4 MiB`），设计源图（`designs/`）与正式运行时（`assets/`）彻底分离。
- `lhl-java/buyu-server`：`luyuan-cpp/xuanming-server-mmo` 纯净 Fork（已零冲突快进至最新 `df276cfb`）。
- `lhl-java/buyu-fishing-server`：完全独立的 Go 1.24 多人实时捕鱼战斗服 + 局外接口 + `XuanmingHTTPBridge` 平台解耦接口。
- `lhl-java/buyu-client`：Unity 跨全平台客户端，**3 大运行时底座 + `IPlatformService` 平台适配层**，支持 PC（Steam/Steam Deck/WeGame/Epic/TapTap PC/itch.io）、原生移动端（Android/iOS/鸿蒙 + ASTC）、国内全小游戏（微信 `wx`/抖音 `tt`/快手 `ks`/QQ/B站/支付宝/快游戏）与海外网页小游戏（Discord Activities/YouTube Playables/Poki/CrazyGames/Telegram Mini Apps），并预留 Switch/PS5/Xbox 手柄输入。

### 2. 已全量接入的运行时美术资产（`1,094` 张独立 PNG / `1,008` 静态资产 / `98` 套动画，零缺失）
- 基础套件（924 PNG / 89 动画）：31 屏完整 UI、4 大海域、36 规范鱼种、6 炮、6 技能、3 海域 Boss、道童动画。
- `multiplayer-v1`（112 PNG / 7 动画）：鱼潮/Boss 横幅、Boss 血条、狂暴蓄力条、爆金转环+艺术字、6 炮专属弹丸、三档渔网、冰封霜框、6 战术表情与聊天气泡、座位光环/空座/断线/房主标、Boss 怒态循环。
- `multiplayer-v2` & `guardian-classics-v2`（36 PNG / 1 动画）：3 种功能鱼底环、紫电光束、合击铭牌、Boss 反击预警与 8 帧灵盾反震、9 位古典护法名将（关羽/诸葛亮/赵云/鲁智深/林冲/武松/孙悟空/猪八戒/哪吒）全身+头像+4 枚神通图标。
- `multiplayer-v3`（18 PNG / 1 动画）：三界阵营羁绊徽章（3）、贯海仙剑飞行体+8 帧终爆、新春 8 格大转盘 3 层底图+同桌红包、60 秒渔王竞速积分条+金冠。
- `spring-festival-v1`（4 PNG，`gpt-image-2.6-sunburst / max`）：启动页与仙港大厅春节顶部挂饰边条、贯海仙剑专属按钮（常态/按下态）、同桌庆典通用横幅底板，全部附带 `.generation.json` 逐图来源回执。

### 3. 冷启动陪玩与防卡死收口机制
- **同桌 AI 道友自动补位（真人进桌秒让座）**：房间仅 1 位真人时自动补位 2 名古典护法名将 AI 道友（首位优先匹配真人同阵营直接激活三界阵营羁绊），陪打 Boss 触发合击、参与 60 秒竞速、发表情，房间列表仍只计真人人数；一旦第 2 位真人入桌，AI 立刻让座退场。
- **每日灵泉救济金（`POST /api/player/relief`）**：灵币 `< 500` 时每日可免费领取 3 次 `+3,000` 灵币，领取后同步入账至在桌实时座位与持久存档，在渔桌灵币不足弹窗及背包底部均可一键领取。
