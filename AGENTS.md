# 《灵海仙渔》（Buyu） AI 协作、全栈工程规范与必装游戏开发 Skills 总纲

> `CLAUDE.md` 通过 `@AGENTS.md` 单行导入本文件，Gemini / Codex / Claude Code / Antigravity / Copilot 共同遵守。换新电脑或新开会话直接以本文件、`README.md` 与 `HANDOFF_PROGRESS.md` 为唯一工程准绳。

- **技术栈**：Unity 7000 客户端（3 大运行时底座 + 统一 `IPlatformService`，一端三风格 + 横屏/竖屏两套独立 UI 与独立锚点架构）+ Go 1.24 权威多人实时捕鱼战斗服（`buyu-fishing-server`）+ 纯净上游平台服底座（`buyu-server`，Fork 自 `luyuan-cpp/xuanming-server-mmo`）+ Git LFS 美术资产仓（`buyu-image`）
- **核心品类**：跨端多人实时联机休闲捕鱼、仙海首领共斗、90 秒极速爽局与 6 位码创意工坊

---

## 1. 红线与优先级（强制）

1. **优先级**：`本轮用户显式指令 > 本仓规范（AGENTS.md / README.md / HANDOFF_PROGRESS.md） > 全局良心商业化与零拒审红线 > 外部 GameDev Skills`。
2. **玩家体验四条硬红线（「不肝、不氪、不像上班、随时玩」，写入服务端启动硬校验）**：
   - **不像上班（绝不逼打卡）**：绝不做定点领体力、强制每日一条龙、错过血亏的限时日常、滚服战力榜逼氪；休闲目标全部采用周池化（UTC+8 周一 05:00 刷新）。
   - **不氪（零 Pay-to-Win · 永久禁付费抽卡）**：绝不卖数值（商城/外观/宠物/组合包/手记/权益硬约束 `combat_bonus == 0`），**永久不做任何形式的付费抽卡与概率盲盒（含数值抽卡与外观盲盒）**；免费或买断玩家靠正常游玩即可体验全部核心玩法与完整流派。
   - **不肝（随时玩、随时停）**：单局节奏紧凑可控（标准随进随退桌 / 90 秒极速爆金高潮局 / 3 轮公平晋级赛，单人支持暂存续局与 AI 护法秒陪玩、真人入桌秒让座），无体力卡死，长时间不上线回来也不掉队。
   - **无痛成长与过审零风险**：局外成长与 5 卷永不过期手记进度随正常游玩自然积累；国内无版号小游戏（`-channel-mode=cn_no_isbn_minigame`）物理隐藏真钱内购与赠礼，激励视频默认关闭并按端门控。
3. **版本安全、防掉盘即推与相对路径铁律**：
   - 动手前先看 `git status -sb`，严禁覆盖或回退既有未提交改动；禁止 `force push` 或破坏性 `reset --hard`。
   - **每完成一个独立功能、修复、图片/UI/模型产出或文档更新并验证通过后，必须立即执行正常的 `git add`、`git commit` 与 `git push`**（先提交并推送子模块、确认 `git lfs status` 实图 100% 推上远端无残留，再更新并推送主控仓 submodule 指针，核验远端 `origin/main` SHA 回执）。
   - 仓内代码、脚本、配置、`.gitmodules`（`../<repo>.git`）与 `.generation.json` 回执**一律使用仓库相对路径**，严禁写死本机盘符/用户名，严禁提交任何明文 API Key。

---

## 2. 十维全栈工程与产品落地硬规范

### 2.1 仓库拓扑、Submodule 与 Git LFS 瘦身
- 主控父仓 `buyu` 统一纳管 4 个独立子模块：`buyu-image`（Git LFS 美术与三风格横竖屏资源）、`buyu-client`（Unity 跨全端客户端）、`buyu-fishing-server`（独立多人实时捕鱼战斗服）、`buyu-server`（纯净上游 `xuanming-server-mmo` Fork，保留 `upstream` 零冲突同步链路，零修改上游原文件）。
- 设计源图（`designs/`）与正式运行时资产（`assets/`）物理隔离；WebGL / 小游戏出包时剥离 `StreamingAssets/BuyuArt` 至 CDN 目录并按 `-GameTheme` / `-Orientation` 标志裁剪，确保单风格小游戏首包严格 **≤ 4 MiB** 且运行时画质无损。

### 2.2 服务端解耦架构（平台服跟进上游 + 独立多人战斗服）
- **本游戏是跨端多人实时联机游戏**，完全不依赖 `xuanming-server-mmo` 内的回合制战斗服；全部实时房间、弹道/鱼潮同步、同桌合体绝招、双脑拟人 PVE 与局外接口由独立 Go 服务 `buyu-fishing-server` 承载，通过 `internal/platform.Bridge`（建房、鉴权/重连票据、幂等结算回调）与平台服轻量解耦对接。
- 全量 HTTP 接口内置 WebGL / 小游戏 **CORS 预检放行**（`OPTIONS 204`，放行 `Authorization, X-Session-Token, X-Internal-Key, X-Client-Request-Id`），所有响应同步输出兼容 Unity `JsonUtility` 的**扁平数组字段**（绝不只返回动态 `map`）。

### 2.3 全主流热门平台 Unity 客户端（3 大运行时底座 + `IPlatformService`）
- 登录、账号票据、好友邀请、6 位房间/挑衅/模板码直达、支付、自愿激励视频、云存档与上报统一收口至 `IPlatformService`，核心玩法与联机逻辑零平台耦合：
  1. **PC / 桌面端底座（Windows / macOS）**：Steam（含 Steam Deck 16:10）、WeGame、Epic、TapTap PC、itch.io；支持键鼠 + 手柄双输入与宽屏安全区。
  2. **原生移动端底座（Android / iOS / HarmonyOS NEXT）**：TapTap、好游快爆、B 站、4399、App Store、Google Play、国内主流应用商店与鸿蒙原生；适配横/竖屏触控、异形屏/折叠屏安全区、ASTC 压缩与分包热更。
  3. **WebGL / WASM 小游戏与网页底座**：国内（微信 `wx.*`、抖音 `tt.*`、快手、QQ、B 站、支付宝、快游戏）与海外（Discord Activities、YouTube Playables、Poki、CrazyGames、Telegram Mini Apps）；**严禁裸 TCP，统一走 WSS / HTTPS**，JS 桥接层自动识别各小游戏 Socket，美术走 CDN 远端分包，首包 ≤ 4 MiB。
  4. **主机平台预留**：Switch（含 Switch 2）、PS5、Xbox Series X|S；场景完整挂载 `EventSystem` 与输入适配层，支持纯手柄 UI 焦点导航。

### 2.4 一端三风格架构 + 无图先重做定稿 + 横屏/竖屏两套独立 UI：UI + 角色 + 地图三版本可切换与构建物理裁剪
- **核心契约**：玩法逻辑、数值、鱼道 Bezier 曲线、炮台逻辑原点/碰撞框、联机协议 **100% 同一套**，不同画风与横竖屏客户端可无缝同桌联机；一套代码支持开发期运行时热切换与打包期按标志物理裁剪产出 3 套风格成品包：
  1. **`dao_q`（道家 Q 版国风）**：明快雅致道家 Q 版角色/护法/灵宠、朱砂/鎏金/青玉/宣纸雕花 UI、国风仙山龙宫海域地图。
  2. **`coc_cartoon`（欧美明亮奇幻卡通风）**：高饱和明亮日景、欧美粗轮廓大头 Q 比例原创角色/伴宠、厚涂暖木/石砖/草地海湾地图与强触感立体圆角木石金属 UI（**100% 原创美术，零侵权**）。
  3. **`native`（深海琉璃珊瑚幻海原生捕鱼风）**：与前两套形成鲜明视觉反差的第三套原创海洋奇幻风格——阳光透射浅海折射、珍珠母贝与珊瑚琉璃雕饰 UI、晶莹海洋精灵角色与梦幻海底水晶珊瑚宫地图（柔和日景透光、零刺眼光污染）。
- **2D / 2.5D 骨骼动画与 3D 模型换肤策略**：
  - **2D / 2.5D 角色/伴宠/护法**：优先采用 **2D 分层部件骨骼绑定（Spine 2D / Unity 2D Animation `SpriteSkin` / 多骨骼关节 `BuyuSkeletalCharacterRig`）**，一套骨骼与动作状态机复用三套风格皮肤与纯外观换装，脚底/底座根点 Pivot 100% 一致。
  - **3D 模型策略**：如需新建 3D 资产优先检测调用本机已安装的 **Tripo**；三风格切换时，现有 3D 模型 UV/结构支持直接换贴图/材质球（Material/Texture Swap）的直接换贴图复用骨骼碰撞，硬换会穿帮变丑的保持原样不强行硬换。
- **硬前置门禁：无原画/无 UI 预览图必须先重做定稿，且横屏/竖屏 UI 两套独立制作**：
  - 三套风格归档于 `buyu-image/buyu-image/assets/themes/<dao_q|coc_cartoon|native>/{ui/landscape, ui/portrait, characters, maps}/`（及 `designs/themes/<theme>/`）；
  - **严禁无图盲拼或横屏硬缩充当竖屏！** 凡缺失角色/地图原画或横/竖屏 UI 预览母图（或原图平淡粗糙）的模块，必须先用本机已登录 Codex（`gpt-image-2.6-sunburst` + `max`）把 3 套风格的角色/地图原画与 **「横屏版 (`1920×1080` / 弹窗 `1680×944`) + 竖屏版 (`1080×1920` / 弹窗 `960×1568`) 两套独立 UI 预览母图」**（主界面/核心弹窗/局内 HUD/结算）全部重做补齐定稿，后续切图、图集、骨骼与装配严格以定稿母图为唯一基准推进。
- **逻辑键解耦与 `-GameTheme` / `-Orientation` 物理裁剪**：客户端严禁写死风格路径，统一经 `ThemeManifest` / `IThemeAssetResolver` 按逻辑键（`ui/<panel>`、`icon/<key>`、`character/<id>`、`map/<stage>`）与当前横/竖屏朝向映射至对应 `SpriteAtlas V2`、骨骼皮肤与 `layout.landscape.json` / `layout.portrait.json`；构建脚本支持 `-GameTheme dao_q | coc_cartoon | native | all` 与 `-Orientation landscape | portrait | both`（及编译宏 `GAME_THEME_*` / `GAME_ORIENTATION_*`），单风格/单朝向出包物理剔除其余风格资源，保证单包小游戏首包 ≤ 4 MiB。

### 2.5 高转化良心商业化体系（0 数值 · 强情感陪伴）
- **按端分层**：PC/主机走低价买断 +「房主买断、全队共享游玩」DLC 与创始支持者包；小游戏/网页走周池 35 次按需自愿激励视频 + 一次性低价「永久免广告特权卡」（买断秒跳广告直领）。
- **0 数值陪伴宠物 + 纯外观转化三板斧**：
  - 全员免费赠送默认陪伴灵宠（`pet_default_xuangui` 灵汐小玄龟）保证 100% 公平，付费陪伴灵宠与主题皮肤主打同屏炮台陪伴、高光欢呼动作、房间座位与结算战绩卡同框（`combat_bonus == 0`）；
  - **三板斧**：① **1 局免费试穿/试带**（结算/离桌自动回收直推收藏，绝不授永久权，兼容 1 小时试穿）；② **Steam 式缺口 8.5 折套装/礼盒补齐包**（自动扣减已拥有单品 + 强制校验 `expected_price` / `quote_signature` 报价防并发错买）；③ **好友纯外观赠礼**（带黑卡退款位图 `revoked_gift_bitmap` 精准回收硬闸，绝不伤及正常灵币）。
- **5 卷「永不过期」游历手记书架 & 同桌社交庆典**：多卷 0 消耗自由切换、先玩后买永不清零；同桌一人装备共享主题或燃放庆典烟花全队共享氛围（设个人周上限防挂机）。

### 2.6 原版 100% 玩法对齐 + 「凭什么玩我们」三大独创杀手锏 + 45 秒互动引导 + 快慢双脑 PVE
1. **原版/参考玩法 100% 完整对齐**：完整对齐并实测跑通 4 大海域、36 灵鱼、3 大海域 Boss（破绽暴露 + 震波反击预警）、6 炮台解锁升级、6 主动仙法（冰封/雷网/聚鱼/追踪/护持/激流）、狂暴蓄力、贯海仙剑、紫电连锁/灵爆清场/招财金鱼、五大编队鱼潮、一网打尽同种圈鱼、青龙蓄能激光炮、玄涡黑洞蟹、局内免费三选一仙缘词条、龙宫三层砸金蛋、公平 3 轮淘汰晋级大奖赛与周轮换奇趣模式。
2. **「凭什么玩我们」三大独创杀手锏玩法（拒绝平庸换皮）**：
   - **① 跨端 6 位码秒开黑 +「四海龙魂合击阵」多人协同合体绝招**：队友（单人局由免费陪伴灵宠 + AI 护法对等协同）在连携窗口内集火/施法充满全桌共鸣槽，触发「1+1>3」满屏四海龙魂合体清场高光演出与合体头衔，天然适配 15 秒短视频裂变。
   - **② 活人感快慢双脑拟人 PVE + 玩家自创 6 位码整活规则工坊**：支持玩家/主播自定义 AI 性格、鱼潮节奏、Boss 狂暴频率、超武倍率、免费大模型军师开关与趣味彩蛋规则，服务端安全上下界校验防刷，生成 **6 位工坊码** 一键建房开黑挑战。
   - **③ 90 秒「极速爆金高潮局（Blitz Climax）」 & 结算「6 位同图挑衅码（Seed Duel）」**：开局即高潮 90 秒极速爽局；每局结算生成 **6 位同种子挑衅码**，好友一键复刻完全相同随机种子鱼潮与配置正面比拼得分。
3. **零说教、可跳过的 45 秒首局互动新手引导**：严禁灰屏锁死连弹文字！首局实操采用**非阻断气泡 + 目标高亮箭头** 45 秒教会 4 步核心闭环（① 开火爆金反馈 → ② Boss 预警开护持反震 → ③ 免费词条/海印选择与灵泉防卡手 → ④ 贯海仙剑/全桌龙魂合体爽点），全程常驻 **「老玩家跳过引导」** 按钮，完成后持久化至服务端存档与云存档永不复弹，并支持在设置页随时重温。
4. **快慢双脑拟人 PVE + 最新最强免费大模型免重启热换 + 防过时拦截器**：
   - **本地快脑（150ms Utility AI + 轻状态机）**：二次贝塞尔提前量、角速度转向限制、注意力惯性、450~1500ms 拟人反应延迟、多性格倾向与可反制破绽窗口。
   - **异步慢脑（非阻塞协程 + `config/free_llm_providers.json`）**：只下达未来 15~18 秒宏观战术方针与贴合战局的名将台词，绝不阻塞战斗 Tick；按延迟与智能度级联 **Groq / Cerebras / Google Gemini Flash / OpenRouter `:free` / 硅基流动 / 智谱 GLM-Flash / 本地 Ollama**（零明文 Key）；支持 `model: "auto"` 定时查询 `/v1/models` 自动升级最新最强免费模型（强制校验 `:free`/免费白名单后缀，剥离 `<think>` 与 Markdown 围栏）、支持文件 `mtime` 免重启热重载、单源 HTTP 429 自动冷却切下一源；**强制经「过时 & 局势突变拦截器」以实时战场快照复核纠偏**，无 Key 或全源冷却时 0ms 回退本地启发式军师。

### 2.7 上线交付四项硬门槛
1. **实机与 WebGL 真实出包验收**：提供支持 `-GameTheme dao_q|coc_cartoon|native|all` 与 `-Orientation landscape|portrait|both` 的批处理构建脚本，实编验证 `WebGL` 首包 ≤ 4 MiB 且远端资源加载零 404，所有新界面/横竖屏锚点/引导/手感在 Unity 实跑验收。
2. **真实渠道 SDK 预留与服务端验单闭环**：通过 `GAME_AUTH_MODE=sandbox|prod` 与 `GAME_PAY_MODE=sandbox|prod` 落地微信 `jscode2session` / 抖音 `code2Session` / Steam `ISteamUserAuth` / Apple & Google 登录鉴权、支付下单与异步回调验签（幂等防重放 + 补单 + 退款回滚）、激励视频服务端回调与永久免广卡核验。
3. **公网生产部署加固**：沉淀 HTTPS/WSS Nginx & Caddy 反代、Docker Compose / systemd 编排模板、可插拔持久化（JSON / SQLite WAL / PostgreSQL-MySQL 抽象）与定时备份恢复脚本、HTTP + WebSocket IP/账号令牌桶限流、并发连接与包体上限、防重放及结构化审计日志。
4. **全链路自动化单测与 E2E 联调**：Go 全量单测、Python 10,000 局蒙特卡洛平衡仿真、Unity 编译与横/竖屏双端 PlayMode 1:1 实机截屏硬核验全绿。

### 2.8 横竖屏独立 UI + 每 UI 显式锚点契约 + Unity 1:1 `xuanming-ui-1to1-fidelity` 与 `SpriteAtlas V2` 图集 Icon 模式
- 必装并严格执行 **`xuanming-ui-1to1-fidelity`** 与 **`manage-sprite-atlas`** Skill：
  - **阶段 A（横/竖屏独立母图定稿）**：本机 Codex `gpt-image-2.6-sunburst` (`max`) 分别产出横屏母图（全屏 `1920×1080`、弹窗 `1680×944` 透明底四角 `alpha == 0`）与竖屏母图（全屏 `1080×1920`、弹窗 `960×1568` 透明底四角 `alpha == 0`），针对单手触控、刘海屏、底部 HomeBar 与小游戏右上角胶囊独立排版。
  - **阶段 B（同源三件套直切 + Per-UI 显式锚点契约）**：严禁另画空框！从同一定稿 `master_approved.png` 原位剥离 `shell_empty.png`（严格泛洪+内缩 2px 清字，静态外框与母图 `max_diff == 0`）、`slices/*.png` 与 Lanczos3 离线预缩 `1x/2x` Icon（清理 `alpha <= 3` 脏点），输出 `layout.landscape.json` / `layout.portrait.json` 与真字体 `qa_composite.png`；**每个 UI 根节点、HUD 挂件与控件必须单独声明 `anchorMin`、`anchorMax`、`pivot` 与 `safeAreaScope`**（全屏遮罩 `Stretch-Full`、顶栏 `Top-Center/Top-Stretch` 避让胶囊、角标 `Top-Left/Top-Right`、底栏 `Bottom-Left/Bottom-Right/Bottom-Stretch` 避让 HomeBar、浮动弹窗主容器 `Middle-Center` 内部左上 `(0,1)` 整数落位）。
  - **阶段 C（`SpriteAtlas V2` 图集 Icon 复用 + `scale = 1.000` 双朝向装配）**：启用 `SpritePackerMode.SpriteAtlasV2`，经 `IPreprocessBuildWithReport` 按风格生成横竖屏共用的 `Atlas_UI_Common_<theme>.spriteatlasv2` 与 `Atlas_Icons_<theme>.spriteatlasv2`（强制 **`Padding >= 4px`、`Allow Rotation = Off`、`Tight Packing = Off`、关 Mipmap、sRGB、ASTC/WebGL 压缩**，超大底壳不塞小图标图集），运行时统一经 `SpriteAtlas.GetSprite(key)` 读取；横屏（`1920×1080`, `scale=1.000`）与竖屏（`1080×1920`, `scale=1.000`）分别输出实机截屏与预览母图并排对照（含 21:9 宽屏与 9:19.5 全面屏锚点核验）。

### 2.9 模型分工与本地已登录 Codex 作图规范（原 OpenAI API Key 已删除）
- **代码与工程（Gemini）**：架构、协议、Go 服务端、Unity 客户端、`SpriteAtlas V2` / 横竖屏独立锚点 / 2D 骨骼 / 3D 贴图接线、编译与自动化测试全部由 Gemini 完成。
- **2D UI / 角色 / 地图作图（统一走本机已登录 Codex CLI，锁定 `gpt-image-2.6-sunburst` + `max`）**：
  - 原 OpenAI API Key 已删除，不再依赖任何外部明文或环境变量 OpenAI API Key；统一通过 `./tools/Invoke-ImageApi.ps1 -ForceCodexFallback`（底层调用本机已登录 `codex exec --enable image_generation`，锁定 `gpt-image-2.6-sunburst` + `quality: "max"`）生成并自动校验 PNG 透明通道、四角 `alpha == 0` 与落盘相对路径 `.generation.json` 回执；换新电脑只需执行一次 `codex login` 即可无缝续接。
  - **每次作图必须诚实汇报四项来源**：① 实际生成通道（`本地已登录 Codex 账号 · local_codex_cli`）；② 实际调用模型与画质规格（`gpt-image-2.6-sunburst / max`）；③ 实际传入参考图路径（如有）；④ 成图与 `.generation.json` 相对路径。
  - **最终降级兜底**：仅当本机 `codex` 未安装/未登录或调用失败时，立即停止生图并贴出纯功能中文作图需求正文交手动 Codex 窗口（Codex 只作图切图，不碰代码协议）。

---

## 3. 成品标杆四大品质门禁与 5 维度优先调用 GameDev Skills

> 所有 38 仓游戏开发 Skills + `xuanming-ui-1to1-fidelity` 已统一安装至 **Codex (`~/.codex/skills`)、Claude Code (`~/.claude/skills`)、Antigravity (`~/.gemini/config/skills`)、Copilot (`~/.copilot/skills`) 与 `~/.agents/skills`**（全量仓库缓存位于 `~/.agents/gamedev-skills-repos/`，跨仓检索优先调用 **`gamedev-skills-hub`**）。

| 优化维度 / 门禁 | 强制绑定 Skills | 核心核查与必交过关证据 |
|---|---|---|
| **① 代码、联机、性能与安全** | `claude-code-game-studios`、`unity-csharp-scripting`、`unity-build-pipeline`、`optimize-web`、`multiplayer-networking`、`game-arch-patterns`、`game-perf-patterns`、`gamedev-security-audit`、`gamedev-perf-profile`、`gamedev-soak-test` | GC 热路径零分配、对象池、`SpriteAtlas V2` 合批、WebGL ≤ 4 MiB 首包与 IL2CPP 裁剪、令牌桶限流防重放、断线重连与并发 Soak 测试通过 |
| **② 策划、特色玩法与数值平衡** | `gamedev-balance-check`、`roguelike`、`level-design`、`procedural-gen`、`ai-behavior-trees-utility-ai`、`game-ai`、`gamedev-launch-checklist` | 原版 100% 对齐清单、3 大独创杀手锏实装、快慢双脑 PVE + 免费大模型热换拦截单测、**Python 5,000–10,000 局蒙特卡洛仿真报告落盘 `docs/`**（主流流派差 ≤ 8%，`combat_bonus == 0`） |
| **③ UI / UX、三风格横竖屏与排版** | `xuanming-ui-1to1-fidelity`、`manage-sprite-atlas`、`game-ui-workflow`（8 件套）、`game-ui-ux`、`ui-ux-pro-max`、`create-ui`、`optimize-text-mesh-pro` | 三套风格（`dao_q`/`coc_cartoon`/`native`）横屏+竖屏独立母图 + 同源切图 + 每 UI 独立锚点契约 + `SpriteAtlas V2` Icon 模式 + `scale=1.000` 实机截屏并排对照 + 安全区/胶囊避让 + 手柄焦点导航 + 内置 CJK 字体零缺字 |
| **④ 角色、2D 骨骼动画与特效** | `spine-animation-ai`、`unity-animation`、`sprite-gen`、`sprite-editor`、`manage-sprite-atlas`、`pixelfx`、`create-vfx-effects`、`create-game-assets` | 2D 分层骨骼一套动作多风格换装（3D 按需本地 Tripo / 贴图替换）、核心动作 **4 段节奏**（前摇→挤压拉伸爆发→30–60ms 顿帧→收招）与 **受击三连击**（闪白+物理弹性+命中特效+TMP 跳字） |
| **⑤ 场景、手感、相机与音频** | `dream-loop`、`craft-game-floors`、`game-feel`、`camera-systems`、`shader-programming`、`audio-design`、`optimize-audio`、`route-audio-to-mixer-groups`、`input-systems` | `.dream-loop/target.png` **三层明暗/饱和度分离** + 水波焦散 Shader + 温暖接触微投影 + `trauma^2` 独立世界层震屏 + 3–5% 随机音高 + `AudioMixer` 分贝总线与 `-8.4 dB` 爆发 Ducking |

---

## 4. 必装游戏开发专项 Skills 清单（38 仓全量 + Xuanming 专项）

- **来源仓库**：`https://github.com/luyuan-cpp/gamedev-agent-skills-list` 与 `https://github.com/luyuan-cpp/xuanming-ai-workspace`
- **换电脑一键核查补装**：运行主控工作区 `pwsh -NoProfile -File scripts/install-gamedev-skills.ps1` 自动同步全部 38 仓（96 项核心直装 + `gamedev-skills-hub`）及 `xuanming-ui-1to1-fidelity`、`xuanming-production-quality-gates`、`xuanming-2d-clarity-and-prop-fidelity`、`xuanming-2d-skeletal-8dir-pipeline`。

| 分类 | 仓库 |
|---|---|
| **一站式全流程 (5)** | `Donchitos/Claude-Code-Game-Studios`、`gamedev-skills/awesome-gamedev-agent-skills`、`htdt/godogen`、`nexu-io/opengame`、`OpenDCAI/GameFactory-3A` |
| **游戏 UI 专项 (5+1)** | `luyuan-cpp/xuanming-ai-workspace`（`xuanming-ui-1to1-fidelity`）、`guiguiyan930-source/game-ui-design-workflow`、`majidmanzarpour/threejs-game-skills`、`zimo-xiao-zheng/godot-ui-integration`、`winyunq/UnrealMotionGraphicsMCP`、`nextlevelbuilder/ui-ux-pro-max-skill` |
| **场景与 3D 资产 (6)** | `arjun988/blender-skills`、`EL4CTEO/blender-skills`、`scenario-labs/skills`、`achimala/dream-loop`、`sixtysevenlf/dsh-blender-plugin`、`viettranx/3dviz-pro-max` |
| **角色/动画/特效 (7)** | `GenielabsOpenSource/spine-animation-ai`、`aldegad/sprite-gen`、`patch-gg/pixelfx`、`xikhar/pixelcore`、`danielwh2/sprite-stacking`、`with-pebbly/aseprite-ai-artist`、`majidmanzarpour/blender-game-skills` |
| **客户端 & 引擎直连 (9)** | `Unity-Technologies/skills`（含 `manage-sprite-atlas` / `optimize-web` / `optimize-text-mesh-pro`）、`Unity-Technologies/unity-agent-plugin`、`IvanMurzak/Unity-MCP`、`Besty0728/Unity-Skills`、`EpicGames/unreal-engine-skills-for-claude-code-plugin`、`quodsoler/unreal-engine-skills`、`thedivergentai/Game-Dev-Agentic-Skills`、`jame581/GodotPrompter`、`op7418/guizang-game-skill` |
| **服务器与多人联机 (6)** | `FlameskyDexive/Legends-Of-Heroes`、`ShrugYu/game-client-to-server-reverse`、`HermeticOrmus/claude-code-game-development`、`colyseus/skill`、`sickn33/antigravity-awesome-skills`（按需检索禁盲装）、`alirezarezvani/claude-skills` |
