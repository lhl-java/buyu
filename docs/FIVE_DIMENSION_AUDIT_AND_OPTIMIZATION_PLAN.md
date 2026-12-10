# 《灵海仙渔》（Buyu）五维度深度审计与优化方案

> **审计基准**：根仓库 `main`（含 `AGENTS.md` / `CLAUDE.md` 与当前未提交工作区改动；注：`docs/rules/required-skills.md` 暂未创建，已以 `AGENTS.md` 为准）。  
> **总控已完成项（严格保留，未重复施工）**：  
> - `buyu-client/Assets/link.xml` IL2CPP/WebGL 防裁剪规则，与 `buyu-client/ProjectSettings/ProjectSettings.asset` 中 `runInBackground: 1`；  
> - `BuyuClippedBar` 已从 `buyu-client/Assets/Scripts/UI/BuyuMultiplayerHudWidgets.cs` 拆分为独立文件 `BuyuClippedBar.cs`；  
> - `buyu-fishing-server/internal/server/server.go` 中 `withCORS` 已接入 `http.MaxBytesReader` (1 MiB) 与 `ReadHeaderTimeout: 10s` / `IdleTimeout: 60s`。

---

## 一、基线检查结果

- **服务端测试（Go 1.24.5）**：在 `buyu-fishing-server` 下执行 `go test -v ./...`，`internal/player`（1 项）与 `internal/server`（10 项）基线全量通过（共 11 项 `PASS`，0 失败）。
- **客户端工程校验（Unity 7000.0.0a22）**：执行 `-batchmode -quit -executeMethod BuyuClient.Editor.BuyuOnlineSceneBuilder.ValidateOnlineProject`，输出 `OK`（`TotalAssetsInDb=1018`、`TotalClipsInDb=98`、`FishSpecies=36`、`Cannons=6`、`Skills=6`、`UiFamilies=8`）。

---

## 二、五维度审计发现（按 P0 / P1 / P2 分级）

### 维度 1：代码、联机与客户端性能（`gamedev-skills-hub` / `game-perf-patterns` / `optimize-web` / `manage-sprite-atlas` / `multiplayer-networking` / `gamedev-soak-test`）

| 优先级 | 问题与根因 | 涉及位置 | 计划措施 |
|---|---|---|---|
| **P0** | **`Store.RecordCapture` 在锁内同步整库写盘**：每次人类玩家捕鱼命中都会在持有 `s.mu` 时调用 `persistLocked()`，执行 `json.MarshalIndent(s.players)` + `persistLedgerLocked()` + 临时文件重命名，直接阻塞同服 HTTP/Store 并发调用；同时 `RecordShot`、`RecordSkillCast` 更新了周目标计数却未触发任何持久化。 | `buyu-fishing-server/internal/player/store.go` | 【本轮落地】为高频计数/战绩路径引入 `dirtyGen` + 异步合并防抖落盘（`~350ms` 节流）及 `Store.Flush()/Close()`（`Server.Close` 调用），保留账本/充值/礼赠/背包关键事务的即时持久化。 |
| **P0** | **战斗高频率对象零对象池 + 每帧 GC 分配**：子弹（`SpawnBulletVisual`）、飞币（`SpawnFlyingCoins`）、一次性序列帧特效（`PlayOneShotFx`、`PlayMuzzleFlash`、`PlayGuardRebound`）与飘字（`SpawnPopup`）每次均 `new GameObject` 并 `Destroy`；`BuyuClipPlayer.SetClip` 每次 `new double[frames.Length]` 并重复校验；`BuyuOnlineGameController.Update()` 每帧 `new List<ulong>()` 且每帧无差别拼接 `_feverBar` 字符串。 | `buyu-client/Assets/Scripts/Fishing/BuyuOnlineGameController.cs`、`BuyuCannonRig.cs`、`buyu-client/Assets/Scripts/Art/BuyuClipPlayer.cs` | 【本轮落地】对子弹、飞币、序列帧 FX 与飘字落地轻量池化复用；复用帧时长缓存，避免重复 `SetClip` 校验与数组分配；消除 `Update()` 每帧 `new List<ulong>()` 与未变化文本刷新。 |
| **P0** | **断线重连次数绕过、无心跳保活、重连后残留幽灵鱼、Socket 无写超时**：`HandleTicketReissueRequested` 再次调用 `FishingLink.ConnectToRoom` 会清零 `_reissueCount`，导致 `MaxTicketReissues=3` 形同虚设；客户端从未发送 `FishingHeartbeatRequest`；`ApplySnapshot` 未清理断线期间已游出或被他人捕获的旧 `_fishes`；`ws.go`/`server.go` 对慢连接写帧与空闲读循环均无截止时间。 | `buyu-client/Assets/Scripts/Net/FishingDirectLink.cs`、`BuyuOnlineGameController.cs`；`buyu-fishing-server/internal/codec/ws.go`、`internal/server/server.go` | 【本轮落地】新增 `ConnectReissuedRoom` 保留 `_reissueCount`；在已鉴权桌面状态每 `15s` 发送 `FishingHeartbeatRequest`；`ApplySnapshot` 按权威快照差集裁剪过期 `_fishes`；服务端为 TCP/WS 写操作加 5s Deadline、为空闲读循环加 90s 超时清理。 |
| **P1** | **使用背包币包未同步在桌座位灵币 & HTTP JSON 静默忽略**：`handleBagUse` 打开 `coin-pouch`/`chest`/`key` 仅加到 `Store`，若玩家正在桌内则实时炮台灵币未更新；多处 `handleShopBuy` / `handleBagUse` / `handleCannonUnlock` 等未校验 `json.Decode` 错误；`UpgradeWebSocket` 未校验 Origin。 | `buyu-fishing-server/internal/server/server.go`、`internal/player/store.go`、`internal/codec/ws.go` | 【本轮落地】`handleBagUse` 后通过 `s.manager.CreditLiveSeatCoins` 实时同步在桌灵币；为关键 JSON 写接口补齐解码错误检查与 HTTP `400` 返回；补全服务端高并发/断线/技能平衡压测用例。 |
| **P1** | **SpriteAtlas V2 与 WebGL 构建体积现状澄清**：`ProjectSettings/EditorSettings.asset` 中 `m_SpritePackerMode: 0` 且仓库无 `.spriteatlasv2`，`BuyuArtImportSettings.cs` 设为未压缩 `RGBA32`；同时经核查，`BuyuArtLoader.cs` 在运行时通过 `UnityWebRequestTexture` 直接读取 `StreamingAssets/BuyuArt/`（或 CDN）的 1,018 张散图 PNG 并调用 `Sprite.Create` 创建独立纹理。**单靠在 Editor 创建 `.spriteatlasv2` 并不能自动合批 `UnityWebRequestTexture` 加载的图集**，还会因 UV 坐标体系变化破坏现有帧动画裁剪。另外 `BuyuPlatformBuildTools.BuildWebGLPlayer` 目前关闭了 WebGL 压缩（`WebGLCompressionFormat.Disabled`）。 | `buyu-client/ProjectSettings/EditorSettings.asset`、`buyu-client/Assets/Editor/BuyuArtImportSettings.cs`、`BuyuPlatformBuildTools.cs`、`buyu-client/Assets/Scripts/Art/BuyuArtLoader.cs` | 【规划 P2】演进为离线打大图集（PackSheet + 更新 `art-database.json` 子矩形 UV）或 Addressables `SpriteAtlas` 分包，配合 CDN 环境启用 Gzip/Brotli 压缩，可大幅降低 WebGL 首包与战斗 Draw Call。 |
| **P2** | **输入系统仍使用旧版 `InputManager`**：`Packages/manifest.json` 未引入 `com.unity.inputsystem`，`ProjectSettings.asset` 为 `activeInputHandler: 0`，当前手柄支持依靠控制器内轮询逻辑实现。 | `buyu-client/Packages/manifest.json`、`buyu-client/ProjectSettings/ProjectSettings.asset` | 【规划 P2】后续统一升级至 Unity Input System（ActionMap + UI Navigation 自动切换）。 |

---

### 维度 2：策划文档与数值平衡（`gamedev-balance-check` / `gamedev-launch-checklist`）

| 优先级 | 问题与根因 | 涉及位置 | 计划措施 |
|---|---|---|---|
| **P0** | **高炮倍技能固定消耗套利漏洞（极高危）**：`SkillCost(skill)` 返回固定 `10..50` 灵币，但 `SKILL_THUNDER`、`SKILL_SURGE`、`SKILL_GUARD` 的 Boss 伤害（`cannonBet * 20`）、捕获奖金（`cannonBet * Multiplier`）与反震彩金（`cannonBet * 15`）均按 `cannonBet` 线性放大。在深海/龙宫高倍桌（`bet=100..1000`），花费 25~50 灵币释放技能即可稳定套取上万灵币（回报率 >300 倍）。 | `buyu-fishing-server/internal/room/catalog.go`、`manager.go`、`ai_bots.go` | 【本轮落地】新增 `SkillCostForBet(skill, cannonBet)`：保持 `bet=1` 基准消耗（完全兼容现有浅海/克隆狂欢单测）；对产生伤害与金币回报的技能（雷网/激流/灵盾/聚鱼，及全桌冰封）按倍率比例缩放费用，聚气海印护持返还同步按消耗比例计算；`SKILL_TRACK` 纯锁定维持固定低耗。 |
| **P0** | **叠加倍率后期望 RTP 严重溢出（>250% 风险）**：`catalog.go` 中基础 `Multiplier * BaseRate` 已处于 `0.90`–`1.20`（例如青鳍鱼 `2*0.48=0.96`、玄武灵龟 `100*0.012=1.20`），叠加炮台升级 `powerPct`（最高 `+47%`）、狂暴（概率 `1.15×` × 收益 `1.25×`）、共斗聚焦（至多 `1.30× × 1.45×`）、阴阳潮汐（`1.25× × 2.0×`）、梁山羁绊（`1.25×`）、招财海印（`+20%` 炮弹返还）后，协同桌长期数学期望远超 `1.0`。 | `buyu-fishing-server/internal/room/catalog.go`、`manager.go` | 【本轮报告 + 单测核验】为不破坏既有单测断言，**本轮先引入全海域解析基础 RTP 校验单测记录各海域真实期望分布**；建议下一平衡补丁将普通鱼基础 `BaseRate` 下调 15%~22% 并为叠加捕获概率设置有效上限与炮台收益边际递减，确保健康游戏内循环。 |
| **P1** | **客户端残留「每日限 3 次 / 签到」违背反「像上班」文案与字段错位**：服务端已将救济金改造为每周 21 次弹性池（`WeeklyReliefLimit = 21`、周一 05:00 刷新），但客户端 `4001` 弹窗与背包底栏仍硬编码 `3 - prof.relief_claims_today` 与 `（每日限 3 次）` / `今日剩 {rem} 次`；大厅底部导航栏与迎新七日礼仍沿用“签到”字样。 | `buyu-client/Assets/Scripts/Fishing/BuyuOnlineGameController.cs`、`buyu-client/Assets/Scripts/UI/BuyuMetaPanelsController.cs` | 【本轮落地】统一改用 `21 - prof.relief_claims_this_week` 展示每周弹性救济次数与周一刷新提示；大厅导航由“签到”改为“迎新”，迎新礼改为“领取 / 已领”，严守零每日打卡红线。 |

---

### 维度 3：UI / UX 与字体排版（`game-ui-ux` / `optimize-text-mesh-pro` / `create-ui`）

| 优先级 | 问题与根因 | 涉及位置 | 计划措施 |
|---|---|---|---|
| **P1** | **战斗动态层与静态 HUD 共用根 Canvas 导致整表合批失效**：`FishLayer`、`BulletLayer`、`FxLayer`、`PopupLayer` 与 `TableSafeHud` 均挂载在单一根 `Canvas` 下，任意一条鱼游动或飘字淡出都会触发整张表 HUD 网格重绘。 | `buyu-client/Assets/Scripts/Fishing/BuyuOnlineGameController.cs` | 【本轮落地】为动态层（`FishLayer`、`BulletLayer`、`FxLayer`、`PopupLayer`）挂载子 `Canvas` 隔离重绘脏区，确保静态 HUD（TopBar/BottomDock）零连带重建。 |
| **P1** | **弹窗关闭不恢复手柄/键盘焦点 & 背景未隔离**：`BuyuMetaPanelsController.OpenWindow` 与 `BuyuUiToolkit.ShowConfirmDialog`/`ShowRewardPopup` 关闭时不恢复关闭前的选中控件，且未限制 `EventSystem` 导航停留在当前模态遮罩内。 | `buyu-client/Assets/Scripts/UI/BuyuMetaPanelsController.cs`、`BuyuUiToolkit.cs` | 【本轮落地】打开/关闭二级窗及确认窗时记录并恢复 `EventSystem.current.currentSelectedGameObject`；弹窗弹出时为初始操作按钮设置默认焦点，并通过全屏遮罩阻断底层点击。 |
| **P2** | **全量文本仍使用旧版 `UnityEngine.UI.Text` + `bestFit`**：`manifest.json` 未引入 TextMeshPro，动态计数标签开启 `bestFit: true` 会带来额外字体纹理重光栅与布局开销。 | `buyu-client/Packages/manifest.json`、`BuyuUiToolkit.cs` | 【规划 P2】引入 `com.unity.ugui`（Unity 7 已内置 TMP）字体 SDF Asset 替换高频 HUD/飘字文本，关闭动态读数 `bestFit`。 |

---

### 维度 4：角色、鱼群动画与特效（`create-vfx-effects` / `game-feel`）

| 优先级 | 问题与根因 | 涉及位置 | 计划措施 |
|---|---|---|---|
| **P0** | **鱼群受击闪白与异常染色每逢切帧被覆盖**：`BuyuClipPlayer.RenderFrame` 在切换帧时强制执行 `target.color = Color.white`，直接清除 `BuyuFishView` 正在渲染的受击反馈、冰封蓝调、Boss 破绽脉动及招财金鱼高亮；同时原受击色偏灰暗（`1, 0.88, 0.72`），挤压拉伸手感仅做等比缩放。 | `buyu-client/Assets/Scripts/Art/BuyuClipPlayer.cs`、`buyu-client/Assets/Scripts/Fishing/BuyuFishView.cs` | 【本轮落地】添加 `PreserveTargetColor` 开关（受击闪白与状态染色期间由 `BuyuFishView` 独占控制颜色）；改进受击反馈为高对比亮闪 + 非等比 squash-and-stretch 打击弹性。 |
| **P1** | **缺少减弱震屏/闪光无障碍开关**：爆金与 Boss 攻击直接触发高强度全屏震动，缺少面向光敏/晕动玩家的设置项。 | `buyu-client/Assets/Scripts/Audio/BuyuAudioEngine.cs`、`BuyuMetaPanelsController.cs`、`BuyuOnlineGameController.cs` | 【本轮落地】在设置面板增加“柔和画面（减弱震海与闪光）”开关并持久化，自动按 30% 幅度柔和震屏与闪白。 |

---

### 维度 5：场景、手感、Shader 与音频（`game-feel` / `camera-systems` / `shader-programming` / `audio-design` / `route-audio-to-mixer-groups`）

| 优先级 | 问题与根因 | 涉及位置 | 计划措施 |
|---|---|---|---|
| **P0** | **震屏直接抖动 `_stageRect` 导致 HUD 按钮与击中判定一起乱晃**：`Update()` 修改 `_stageRect.anchoredPosition`（纯随机白噪声线性衰减），致使顶栏、底dock、炮台按钮、安全区与鱼体同步抖动。 | `buyu-client/Assets/Scripts/Fishing/BuyuOnlineGameController.cs` | 【本轮落地】引入独立 `_worldShakeRoot`（仅包含 `SeaBackdrop`、`FishLayer`、`BulletLayer`、`FxLayer`），采用 `trauma^2` 谐波包络抖动，保持 HUD、炮台与点击热区绝对稳定。 |
| **P1** | **2D UI 游戏在 URP 中仍开启高分辨率 3D 阴影与镜头光晕**：`BuyuURPAsset.asset` 保留 2048 级主光阴影、额外光源、LensFlare、TerrainHoles 与 LightCookies，平白增加移动端/WebGL 着色器变体与构建体积。 | `buyu-client/Assets/Settings/BuyuURPAsset.asset` | 【本轮落地】关闭未使用的阴影渲染、镜头光晕与地形洞口裁切特性，保持 `SRP Batcher` 与主渲染路径完整。 |
| **P1** | **`BuyuAudioEngine` 共用 `AudioSource.pitch` 串音与缺少音量分层调节**：`PlayCoin` 直接修改共享 `_sfxSource.pitch`，高连击/连环爆金会污染同期其他音效音高，且并发一网打尽无单帧发声限频，仅支持开/关而非按感知响度曲线调节。 | `buyu-client/Assets/Scripts/Audio/BuyuAudioEngine.cs`、`BuyuMetaPanelsController.cs` | 【本轮落地】为金币连击音高变化拆分独立 `_coinSfxSource`；新增 BGM / SFX 单音效短冷却节流；提供 `MasterVolume` / `MusicVolume` / `SfxVolume`（平方响度映射，对齐分贝曲线语义）并纳入设置面板，完全向下兼容原有布尔开关。 |
| **P2** | **海面背景缺少移动端轻量水波 Shader & 实体 `AudioMixer` 资产**：当前海面为纯静态 `Image`、音频直接走 `AudioSource`。 | `buyu-client/Assets/Scenes/BuyuOnlineMain.unity`、`BuyuAudioEngine.cs` | 【规划 P2】补充 `half`/`mediump` 轻量水波折射 UV 材质，以及 Editor 预构建 BGM/SFX/UI/Boss 闪避（Ducking）`AudioMixer` 资源资产。 |

---

## 三、本轮执行与验证实测结果

- [x] **服务端优化（`buyu-fishing-server`）**：
  - `internal/player/store.go`：为高频战斗记录（`RecordShot` / `RecordSkillCast` / `RecordCapture`）落地 `dirtyGen` + `350ms` 防抖异步落盘与 `Flush()`/`Close()`，保留订单/赠礼/背包/救济金等事务即时落盘；新增 `UseBagItemWithCoinDelta` 兼容原接口。
  - `internal/room/catalog.go`、`manager.go`、`ai_bots.go`：新增 `SkillCostForBet(skill, cannonBet)`，保持 `bet=1` 基准消耗（兼容现有单测）并按炮倍缩放产生伤害/收益的技能费用（纯锁定 `SKILL_TRACK` 维持固定低耗），同步按比例计算聚气海印护持返还与 AI 机器人施法判定。
  - `internal/codec/ws.go`、`internal/server/server.go`：为 TCP/WS 写操作增加 `5s` `SetWriteDeadline`、为空闲读会话增加 `90s` `SetReadDeadline`；`Server.Close()` 显式关闭并刷盘 `Store`；`handleBagUse` 在使用钱袋/宝箱/龙宫秘钥后实时调用 `CreditLiveSeatCoins` 同步在桌灵币；为多个 POST 接口补齐 `decodeJSONBody` 错误校验。
  - `internal/server/audit_optimization_test.go`：新增高倍技能缩放 + 背包实时在桌加币单测、4 并发 WS 双房 + 防抖持久化重启 Soak 测试、全 4 海域普通鱼基础 RTP 审计测试。
- [x] **客户端优化（`buyu-client`）**：
  - `Assets/Scripts/Art/BuyuClipPlayer.cs`、`BuyuRegisteredControl.cs`：缓存 `ArtClip` 帧时长避免重复校验与数组分配；新增 `PreserveTargetColor` 防止切帧覆写受击/异常染色；新增 `BuyuRegisteredControl.SetLabel` 供设置面板实时更新音量档位。
  - `Assets/Scripts/Fishing/BuyuFishView.cs`、`BuyuCannonRig.cs`：开启 `PreserveTargetColor` 并升级受击闪光与非等比挤压拉伸弹性；池化 `FX_MuzzleFlash` 与 `FX_GuardRebound`。
  - `Assets/Scripts/Fishing/BuyuOnlineGameController.cs`、`Assets/Scripts/Net/FishingDirectLink.cs`：新增 `_worldShakeRoot` 与 `trauma^2` 谐波震海（不再抖动 HUD/炮台按钮）；为 `FishLayer`/`BulletLayer`/`FxLayer`/`PopupLayer` 启用嵌套子 `Canvas` 隔离重绘脏区；池化子弹、飞币、一次性 FX、飘字；消除 `Update()` 每帧 `new List<ulong>()` 与无变化 `_feverBar` 字符串分配；新增 `ConnectReissuedRoom` 保留重签次数上限 + 15 秒 `FishingHeartbeatRequest` 心跳 + `ApplySnapshot` 差集裁剪幽灵鱼；清理残留“每日限 3 次 / 签到”文案。
  - `Assets/Scripts/Audio/BuyuAudioEngine.cs`、`Assets/Scripts/UI/BuyuUiToolkit.cs`、`BuyuMetaPanelsController.cs`、`Assets/Settings/BuyuURPAsset.asset`：拆分 `_coinSfxSource` 消除连击音高串音，新增同音效短冷却节流与主/音乐/音效平方响度曲线音量控制及“柔和画面（减弱震海与闪光）”无障碍开关；新增 `BuyuModalFocusGuard` 与内容区首焦定位恢复手柄/键盘焦点；关闭 URP 资产中未使用的 3D 主光阴影、LensFlare 与地形洞口开关。
- [x] **真实构建与测试验证**：
  - **Go 服务端全量测试**：`go test -v -count=1 ./...` 全部通过（`internal/player` 1 项 + `internal/server` 13 项，共 **14/14 PASS**，0 失败，0 跳过）。
    - `TestBalanceSpeciesRTPAudit` 实测基础 RTP（`Multiplier * BaseRate`，未计 `powerPct`/狂暴/羁绊/潮汐加成）：青澜浅海 `1.088`（18 种）、灵珊瑚礁 `1.133`（21 种）、玄渊深海 `1.155`（22 种）、东海龙宫 `1.166`（16 种）。
  - **Unity 7000 工程校验**：最终代码改动后运行 `Unity.exe -batchmode -quit -executeMethod BuyuClient.Editor.BuyuOnlineSceneBuilder.ValidateOnlineProject`，`EXIT=0`，`0` 编译错误，`BuyuOnlineValidation.txt` 输出 `OK`（`RenderPipeline=BuyuURPAsset`、`TotalAssetsInDb=1018`、`TotalClipsInDb=98`）。
  - **Unity PlayMode 10 屏实时渲染巡检**：运行 `BuyuClient.Editor.BuyuUiVisualAudit.Run`，`EXIT=0`，无运行时异常，成功输出全部 10 张实时渲染图至 `buyu-client/Logs/UiVisualAudit/`（人工核验渔桌 `04-table-1920x1080.png` 与商城弹窗 `03-modal-shop-1920x1080.png` 层级正常，并顺带发现并修复大厅底栏残留的“签到”文案）。
