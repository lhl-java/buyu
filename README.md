# 灵海仙渔 (`lhl-java/buyu`) · 多人联机捕鱼总控仓库

本仓库作为总控父仓，通过 Git Submodule 统一锁定 **美术资产 + Unity 6 多人客户端 + 分布式多人服务端** 三端版本，并提供一键初始化、协议同步、上游服务端 Bug 修复合入与统一推送脚本。

## 仓库拓扑（全部位于 `lhl-java` 账号下）

```text
buyu/                        # 父仓库：版本快照、联调编排、脚本工具
├── buyu-image/              # submodule -> ../buyu-image.git (Git LFS 美术与 UI 资产)
├── buyu-client/             # submodule -> ../buyu-client.git (Unity 6000.6.0f1 双栈客户端)
├── buyu-server/             # submodule -> ../buyu-server.git (Fork 自 luyuan-cpp/xuanming-server-mmo)
└── scripts/
    ├── init-workspace.ps1       # 新机快速初始化（含按需 LFS 与浅克隆 C++ third_party）
    ├── sync-proto.ps1           # 同步 buyu-server/proto/fishing -> buyu-client C#
    ├── sync-upstream-server.ps1 # 从上游 xuanming-server-mmo 同步严重 Bug 修复
    └── push-all.ps1             # 按顺序推送子仓与父仓
```

## 多人联机架构要点

- **双连接模式**：
  1. **大厅连接（`gate`）**：复用 `xuanming-server-mmo` 现成的登录、选服、好友、组队拉人同桌、仙盟、聊天、排行榜、邮件、支付、防沉迷与异步落库（`currency` / `transaction_log` / `audit`）。
  2. **独立捕鱼战斗服（`cpp/nodes/fishing` + `go/buyu_match`）**：参考原仓 `cpp/nodes/battle` 范式独立新增，承担 4 人实时同屏渔场（鱼潮生成、开炮广播、碰撞/捕获/Boss 共斗权威结算、断线重连），不修改原 MMO `scene` / `battle` 玩法代码。
- **TCP + WebSocket 双栈**：原生 PC/移动端走 TCP（或 WS），微信/抖音小游戏（WebGL2）走二进制 WebSocket，统一复用 Muduo 线协议分帧。
- **零冲突同步上游**：捕鱼新增协议固定放在 `buyu-server/proto/fishing/`，消息号段预留 `50000+`；服务端不改写上游历史，随时通过 `scripts/sync-upstream-server.ps1` 合并或 `cherry-pick` 上游修复。

## 常用命令

```powershell
# 1. 新机拉取工作区（默认只拉 buyu-image 运行时美术，省流量）
.\scripts\init-workspace.ps1 -RuntimeArtOnly

# 2. 需要编译 C++ 服务端时再浅克隆 22 个 third_party 子模块
.\scripts\init-workspace.ps1 -InitServerThirdParty

# 3. 同步捕鱼 proto 到 Unity 客户端
.\scripts\sync-proto.ps1

# 4. 拉取上游 xuanming-server-mmo 的最新修复（预览 / 合并）
.\scripts\sync-upstream-server.ps1 -PreviewOnly
```
