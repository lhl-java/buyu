# 灵海仙渔 (`lhl-java/buyu`) · 全 5 端多人联机捕鱼总控仓库

本仓库作为总控父仓，通过 4 个独立 Git Submodule 彻底解耦 **美术、全 5 端客户端、独立捕鱼战斗服、平台大厅底座**，实现多人在线跨端同桌联机，且上游底座合并修复 **0 冲突**。

## 仓库拓扑（全部位于 `lhl-java` 账号下）

```text
buyu/                        # 父仓库：版本快照、联调编排、脚本工具
├── buyu-image/              # submodule -> ../buyu-image.git (Git LFS 美术与 UI 资产，pack 仅 8 MiB)
├── buyu-client/             # submodule -> ../buyu-client.git (Unity 6000.6.0f1：PC + Android + iOS + WebGL + 微信小游戏)
├── buyu-fishing-server/     # submodule -> ../buyu-fishing-server.git (完全独立的多人捕鱼战斗服，不依赖 xuanming 的 battle/scene)
├── buyu-server/             # submodule -> ../buyu-server.git (纯净上游 xuanming-server-mmo Fork：仅平台大厅/账号/社交/账本底座)
├── docs/
│   └── CODEX_NEW_ART_BACKLOG.md # 给 Codex 的多人联机新增美术清单
└── scripts/
    ├── init-workspace.ps1       # 新机快速初始化（含按需 LFS 与浅克隆）
    ├── sync-proto.ps1           # 同步 buyu-fishing-server/proto/fishing -> Go & Unity C#
    ├── start-buyu-server.ps1    # 一键启动独立多人捕鱼战斗服
    ├── sync-upstream-server.ps1 # 从上游 xuanming-server-mmo 零冲突合并底座 Bug 修复
    └── push-all.ps1             # 按顺序推送全部子仓与父仓
```

## 全 5 端多人联机架构要点

- **完全独立的捕鱼战斗服（`buyu-fishing-server`）**：
  - 不依赖 `buyu-server`（`xuanming-server-mmo`）的 `cpp/nodes/battle`、`scene` 或 22 个 C++ 第三方子模块，独立编译与水平扩容。
  - 同时暴露原生 TCP (`:19100`) 与二进制 WebSocket (`:19101/ws`) + HTTP 选海/房间列表 (`:8081`)，PC / Android / iOS / WebGL / 微信小游戏玩家**实时跨端同桌 4 人联机**。
  - 通过 `internal/platform.Bridge`（生产走 `-platform-url` 接 `buyu-server` 账本/登录，开发默认内置内存账本）完成解耦对接。
- **纯净上游底座（`buyu-server`）**：保持上游 `xuanming-server-mmo` 零侵入改动，吃上游 Bug 修复 0 冲突。
- **全 5 端 Unity 6 客户端（`buyu-client`）**：
  - 统一 `BuyuWebSocket.jslib` 同时适配**微信小游戏 (`wx.connectSocket`)** 与 **标准 WebGL (`WebSocket`)**，PC/Android/iOS 支持原生 TCP 与 WebSocket 双栈。
  - `BuyuArtLoader` 支持 Editor UPM 直读 + 非 Editor 5 端（含 Android `jar:file://`、iOS、WebGL、微信小游戏 CDN）异步 `UnityWebRequestTexture` 预加载；内置 `BuyuSafeAreaFitter` 适配刘海屏与微信小游戏胶囊按钮；支持触屏与鼠标统一操作。

## 常用命令

```powershell
# 1. 一键启动独立多人捕鱼战斗服（支持 5 端跨端同桌）
.\scripts\start-buyu-server.ps1

# 2. 同步捕鱼 proto 到服务端 Go 与客户端 Unity C#
.\scripts\sync-proto.ps1

# 3. 零冲突同步上游 xuanming-server-mmo 修复
.\scripts\sync-upstream-server.ps1 -PreviewOnly
```

<!-- multiplatform-targets:start -->
## 全主流热门平台支持目标与 Unity 跨端规范

客户端统一采用 **Unity** 开发，按 **3 大运行时底座 + 1 层 `IPlatformService` 平台适配接口** 解耦设计，一套核心代码覆盖国内外主流热门平台：

1. **PC / 桌面端底座（Windows / macOS）**
   - 目标平台：**Steam（含 Steam Deck）**、**WeGame**、**Epic Games Store**、**TapTap PC**、**itch.io**。
   - 适配要点：原生键鼠 + 手柄双输入，预留 Steamworks 适配（票据登录、好友联机邀请、成就、云存档）及 16:9 / 16:10 宽屏安全区。
2. **原生移动端底座（Android / iOS / 鸿蒙）**
   - 目标平台：**TapTap**、**好游快爆**、**B 站游戏中心**、**4399**、**App Store（国区/海外）**、**Google Play**、国内主流安卓商店（华为/小米/OPPO/vivo/应用宝），以及 **鸿蒙原生（HarmonyOS NEXT）**。
   - 适配要点：触控虚拟摇杆与按钮手势、刘海屏/折叠屏安全区适配、ASTC 贴图压缩与分包热更。
3. **WebGL / WASM 小游戏与网页底座**
   - 国内小游戏：**微信小游戏（`wx.*`）**、**抖音小游戏（`tt.*`）**、**快手小游戏**、**QQ 小游戏**、**B 站小游戏**、**支付宝小游戏**、**手机厂商快游戏（华为/OPPO/vivo/小米）**。
   - 海外网页与社交小游戏：**Discord Activities**、**YouTube Playables**、**Poki**、**CrazyGames**、**Telegram Mini Apps**。
   - 适配要点：严禁使用裸 TCP Socket，统一走 **WSS / HTTPS**；JS 桥接层自动识别 `wx.connectSocket` / `tt.connectSocket` / `ks` / 标准 `WebSocket`；运行时美术与源图严格分离，走 Addressables / CDN 远端分包加载，严控首包体积与 WASM 内存上限。
4. **主机平台预留（后期移植）**
   - 目标平台：**Nintendo Switch（含 Switch 2）**、**PlayStation 5**、**Xbox Series X|S**。
   - 适配要点：首版即做好统一手柄映射与 UI 焦点导航抽象，避免强绑定纯鼠标操作。
5. **统一解耦红线**
   - 登录、账号票据、好友邀请、支付、广告、云存档与上报统一收口至 `IPlatformService` 适配层，核心玩法与联机同步逻辑零平台耦合。
<!-- multiplatform-targets:end -->
