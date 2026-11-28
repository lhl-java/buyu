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
