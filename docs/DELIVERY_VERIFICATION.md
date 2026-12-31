# 灵海仙渔联机与分包验收记录

## 当前结论

本地联机链路可复现。WebGL 的 4 MiB 门槛未通过，暂存测试包，不向生产发布。工程由 Codex 接手，本轮没有调用 Gemini。游戏军师的可选提供方与工程工具分开管理。

| 检查 | 本轮结果 | 仍需确认 |
|---|---|---|
| 仓库 | 父仓和 4 个相对子模块在位，平台服的 upstream 指向 luyuan-cpp/xuanming-server-mmo，未改平台服原文件 | 跨服部署、进行中的房间恢复与真实平台回调 |
| Go 战斗服 | 全量单测、go vet、go mod verify 通过。四客户端 WebSocket 并发用例连续通过 10 轮 | 外网弱网重连和长时间压力测试 |
| 分包 | 本地 HTTP 验证 15 包、71 块、1,215 张原始 PNG。另有两张仅随播放器提供。三风格各锁定横屏和竖屏，共 6 组本地文件逐图核对通过。每组 5 包、67 至 68 块、1,164 至 1,180 张 | 第三方 CDN、弱网和设备存储配额 |
| Unity | 7000.0.0b2 的临时项目实编 WebGL，默认 dao_q，双朝向。项目原版本的本机安装缺 WebGL 模块，原项目未升级 | 其余 5 种风格与朝向组合的独立实编、手柄、安全区、移动端与真实小游戏 |
| Chrome | 四次独立空缓存启动，完成登录、进入大厅、选择海域、确认和接收 WebSocket 数据帧。桌面画布及页脚在 1024×640、1600×720、1280×720 三种窗口均未越界。从启动到大厅均为 26 个远端美术请求，确认前只有 27 个。逐阶段比对清单，无重复、遗漏、越区或 404 | 此次为本机 HTTP/WS 和开发服。公网要求 HTTPS/WSS |
| PlayMode | 验证主城 36 种鱼图鉴仅载预览帧，四海域分别挂载 19、22、23、17 种鱼的完整动画。使用实际控件测试取消、下载中止、确认进入、二次免弹、从磁盘恢复、切换到 native、坏块拒绝及重试。四步引导事件完成、重温、跳过通过。仅保留 45 秒互动引导。普通战报不显示挑衅码，贯海仙剑发射和合击成功才触发相应的最后一步事件 | 测试使用隔离目录和本地资源。引导采用事件驱动测试，未计时验证真人 45 秒。编辑器的 Search.IndexationOnStartup 报错单列记录 |
| 美术 | 检查了现有三套竖屏底栏，六份布局分别落地 9 组图标和文字锚点。竖屏五个槽位和四个浮动入口分开，港口背景保持比例。默认风格构建产出两组 SpriteAtlas V2 | 缺独立下载弹窗定稿，当前使用原有确认控件。远端热切仍部分依赖 PNG，尚缺全图集、全界面 1:1 对照、宽屏与真机验证 |

## 可独立运行的网页练习包

在临时 Unity 7000.0.0b2 工程实编 `dao_q` 双朝向，使用已有 1920×1080 横屏加载图和原布局。下列两个目录有重叠，不能重复相加。

| 本机产物 | 体积 | 范围 |
|---|---|---|
| `dist/practice-dao_q/` 和客户端 `Builds/WebGL-Practice/` | 4,071,110 字节（3.883 MiB） | 每个副本包含全部网页脚本、样式、字体、原图、进度条和模板静态资源。无需引擎和后端可练六发连中 |
| 完整目录里的 `Build/` | 14,972,474 字节（14.279 MiB） | 玩家点击进入仙港后才请求四个文件。WASM 7,450,056 字节，数据 7,422,943 字节 |
| `dist/webgl-dao_q/` 和客户端 `Builds/WebGL/` | 19,043,584 字节（18.161 MiB） | 每个副本包含上述两部分。进入 Unity 的全部代码与本地数据仍超限，禁止发布 |

入口图与进度条按仓库哈希检查，通过浏览器桥传给 Unity，一次下载、两处使用。原有 36 种鱼、四大海域、图集和字体仍在，单独的练习分数只存于当前页面，不写入钱包、引导进度或战报。仙港 CDN 块流量另计。运行环境需要 HTTPS 或本机回环地址，使用支持 Web Crypto 和 Brotli 的浏览器，此模式未验证小游戏平台。

在仓库根目录执行下列命令。第一条保留完整包的 4 MiB 硬检查，超限时返回失败并保留本地构建。默认不传 `-Practice` 时沿用 Unity 直接启动。竖屏锁定构建不启用横屏练习入口。

```powershell
.\scripts\build-unity-theme.ps1 -Target WebGL -DefaultTheme dao_q -Orientation both -Practice
python -B scripts/check_webgl_practice.py --theme dao_q
python -B scripts/check_webgl_local.py --theme dao_q --sea coral
```

独立测试仅挂载练习目录，首次载入即断网。1920×1080、1280×800、844×390 三种窗口触控连中、损坏文件拒绝和重试恢复均通过。完整包另测空缓存启动、脱靶清零、进入前无引擎或登录流量、点击后 PNG 复用和灵珊瑚礁联机。本机好友挑战样本中，练习首次可操作耗时 0.179 秒，进入仙港前 Chrome 观测到的响应体为 4,059,988 字节。全目录统计还计入未请求的模板文件。只分开这两段无法令完整 Unity 目录达标。

在 1280×720 Chrome 截图中，对照上一版直启包，最新分段构建进入 Unity 后的启动画面 RGB 逐像素差为 0。大厅和灵珊瑚礁下载确认截图只在账号编号位置存在差异，位于 x=233 至 267、y=28 至 39。两张启动图原文件校验相同。仍须分别验收其他界面、设备和风格。

## 包体和进服流量

上轮未分段版本 **18,976,289 字节（18.097 MiB）**。Unity 7000.0.0b2 由 BuildTimes 切至 DiskSizeLTO，Brotli 压缩后 WASM 从 7,974,465 降至 7,453,400 字节，数据文件为 11,402,761 字节。加载画面改用原始 PNG 字节，按需解码，避免 302×81 进度条被导入成 256×64。更早一次实编为 19,498,360 字节。首包计入启动代码、字体、载入画面、默认图集、HTML 和模板。单个 CDN 块上限与首包上限独立核验。

| 默认 dao_q 资源 | 空缓存新增块字节数 | 浏览器累计美术请求数 | 触发点 |
|---|---:|---:|---|
| 仙港 | 86,160,298 | 26 | 启动 |
| 青澜浅海 | 85,595,283 | 50 | 首次同意进入 |
| 灵珊瑚礁 | 98,041,622 | 53 | 首次同意进入 |
| 玄渊深海 | 99,601,091 | 53 | 首次同意进入 |
| 东海龙宫 | 83,368,603 | 49 | 首次同意进入 |

分段构建从点击进入仙港到登录成功，按上表海域顺序实测 5.907、7.521、8.452、7.991 秒，不含练习停留时间。仅为本机 HTTP 样本，不能代表公网速度。每个海域均从只加载仙港的浏览器独立进入。块字节数不含清单和 HTTP 头。首次远端美术从 179,694,838 字节降到 86,160,298 字节，减少 52.05%。远端主城仍包括常用界面、图鉴首帧、角色和炮台。载入图和进度条只随播放器提供，未降低 PNG 画质。

海域编号 0 对应仙港，1 至 4 保留战斗服原编号。按 Go 海域目录生成鱼种和首领清单，离线练习也按当前海域出鱼。首次入桌增加一次对应海域确认，跨海域共用的块按 SHA-256 复用。PlayMode 依次进入珊瑚、深海、浅海和龙宫，后两次分别只需新增 17,037,584 和 14,994,742 字节。切换 native 主城只新增 8,099,453 字节。编辑器分包模式禁止回退到工程源图，避免掩盖资源缺失。

WASM 单项仍超过预算，需在目标小游戏运行环境核实引擎分发和裁剪方案。把必要的启动文件挪到 CDN 或只统计加载页都不能算达标。

## 玩家为什么会再叫一个朋友

[捕鱼炸翻天的 Steam 介绍](https://store.steampowered.com/app/1417940/?l=schinese)已有多人同桌和特色炮台，[捕鱼大咖的商店介绍](https://apps.apple.com/cn/app/id1561105019)也把主题首领作为卖点。两项都不宜单独作为本作的选择理由。这里的产品假设是让玩家既能和朋友合力打出一次高光，也能把同一局发回去较量。是否促进分享需要真实玩家数据。

- **一起破局**。集火和施法积累同桌共鸣。极速局开场 65% 共鸣、激光就绪、首领暴露，首个 30 秒内有机会共同发动龙魂合击。单人搭档和零加成伴宠保留参与机会。尚未做短视频转化测试。
- **换规则再约一局**。六位工坊码绑定海域和规则。鱼潮速度影响普通鱼与编队的行进时长，首领频率影响连续反击间隔，超武倍率改变激光和玄涡覆盖范围。金鱼、双玄涡、镜像路径已进战斗逻辑。试验局用独立筹码，限制常规钱包、战利品和背包道具的进出。自定义模板和挑衅码随战斗服存档恢复。临时房间码仅在原房间存续期间有效。
- **同一张海图比操作**。六位挑衅码复用极速局种子和海域。开局后每五秒安排一批，25、55、80 秒切换编队，30、60 秒追加首领。测试用两种战斗随机消耗、不同存鱼量及迟到的服务器时钟核对全部 18 批鱼潮。玩家主动技能、得分和临场选择各自生效。早退和挂机不发休闲奖励，12 个并发结算重试只入账一次。

未指定独立的原版仓库和基准版本。当前核对依据为本项目原创规则与测试，尚无外部版本逐项实测结论。代码覆盖海域、鱼种、炮台、技能和编队的目录，另有首领、特殊鱼、词条、金蛋、晋级赛、周轮换等测试。具体对照可从 `buyu-fishing-server/internal/room` 和 `internal/server` 的测试文件继续。

## 六位码的保存和恢复

战斗服配置了 `-save` 后，工坊码 WK、挑衅码 PK 按首个随机字符分成最多 32 份快照，默认落在 `buyu-fishing-server/data/players.json.shares-*.wal.json`。启动时先验校验和、版本和记录，再开放监听。新码写入成功后才可见，保存失败不会派发本次奖励。RM 房间码不落盘。空存档路径仍用于纯内存测试。

备份和恢复时同时保留玩家存档、账本及所有分享码快照。请先停服，在空数据目录恢复同一批备份，防止混入其他批次的文件。本机实测使用 `scripts/backup-data.ps1` 和 `scripts/restore-data.ps1` 在隔离目录复制了玩家文件、账本和两份分享快照。新进程读出的工坊模板、同图种子、海域和目标分数全部相符。现阶段限单进程本地文件存储。多节点写入、运行中的对局以及断电时钱包与分享码之间的跨文件事务仍未验证。

`internal/server/share_restart_test.go` 重启本地服务，验证工坊开桌、同图种子、海域和目标分数，损坏的快照会阻止启动。`internal/room/share_archive_test.go` 验证 48 个并发工坊保存、写入失败和恢复后重试。上述用例与极速结算及鱼潮重放测试各通过 5 轮，Go 全量单测、vet 与模块校验通过。

## 分享与入桌验证

已在本机测试服用新包复跑四个海域、工坊、极速开局和好友同图挑战，共七条独立 Chrome 路径。旧版客户端在弹出下载确认前就发出了 `join-code`。更新后，输入六位码先向 `/api/fishing/preview-code` 查询海域，预览不会占位或创建倒计时。校验成功后再申请加入，PK 挑战返回 90 秒时长。直开极速局同样等待资源就绪。工坊保存失败不再复制固定码，离线练习和普通战报不会伪造挑战。客户端需要配套新战斗服。

| 入口 | 下载确认前 | 本次实测 |
|---|---|---|
| 新建工坊 | 保存模板并查询海域 | 以本次创建的 WK 码进入对应海域，收到 WebSocket 数据 |
| 极速局 | 无开局请求 | 确认后开局，收到 90 秒配置和 WebSocket 数据 |
| 好友挑战 | 只查询海域 | 从独立座位的服务器结算取得 PK 码，浏览器输入后进入同图局，等待实际 90 秒及新一轮结算，核对房间、出题人和新码 |

测试服使用临时存档和随机端口，未使用外部模型。在临时战斗服完整跑完一次同图挑战，收到 1,221 个 WebSocket 数据帧。仅按一次开火，出题目标 100 分，实际 100 分。服务端休闲奖励 1,800 灵币，钱包从 20,000 变为 21,800。这是流程测试，不能用于判断玩家收益。客户端按相同房间号接收本次得分、对手目标和休闲奖励，普通战报保持原样。PlayMode 使用不同于局内筹码的 1,800 和 2,600 灵币检查平分和胜出的显示。先升级战斗服，再部署客户端。

## WebGL 反代联调

战斗服参数 `-ws` 控制内部监听，`-public-ws-port` 控制客户端拿到的端口。后者为 0 时保留监听端口。标准桌、晋级赛、工坊和极速挑战共用这项设置。生产示例将 `-host` 设为 `PUBLIC_HOST`，配合 `-ws-tls=true -public-ws-port=443`，由代理将 `/ws` 转发到本机 19101。Compose 使用 `--env-file deploy/.env.production` 读取替换变量。需自行配置域名与证书。HTTPS 页面将网关固定到当前源，邀请参数和片段保留。本机 HTTP 测试仍可指定临时端口。

[部署模板](../deploy/)使用同一套目录。完整构建放到模板的 `webgl` 根目录，配套 CDN 内容放到 `cdn/BuyuArt`。Nginx 配置包含在 http 上下文并引入标准 mime.types。两套模板同时提供 `/StreamingAssets/BuyuArt/` 和 `/BuyuArt/`。目录清单重新校验，带内容哈希的块使用长期缓存。程序文件以已有 Brotli 格式返回，WASM 类型为 `application/wasm`。

本机使用 Nginx 1.30.9 和 Caddy 2.11.9，在回环端口以临时证书验证首页、三种压缩文件的 MIME 和原始字节、两条 CDN 路径、缓存、缺失文件 404、健康检查、HTTPS 登录入桌、WSS 升级 101。证书只在测试进程内受信任。该项验证到握手为止，实际战斗数据帧由本机 Chrome HTTP/WS 用例检验。Docker Compose 仅检查配置解析。尚未验证公网证书、线上缓存和实际设备网络。

本地复跑需可执行的代理程序与 OpenSSL。可用 `OPENSSL_EXE` 指定后者。按实际安装位置设置示例中的代理路径。

```powershell
python -B scripts/check_webgl_local.py --theme dao_q --proxy $env:NGINX_EXE
python -B scripts/check_webgl_local.py --theme dao_q --proxy $env:CADDY_EXE
```

## 渠道和五维验收缺口

- **联机与安全**。登录适配位置为 `buyu-fishing-server/internal/platform/channel_sdk.go`。使用 `GAME_AUTH_MODE` 和 `GAME_PAY_MODE` 切换 sandbox 或 prod。Apple 和 Google 接入 OIDC 验签、有效期、签发方及客户端标识校验，本地签发样本通过。参见 [Apple 验证指南](https://developer.apple.com/documentation/signinwithapple/verifying-a-user) 与 [Google ID token 校验](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)。在 `deploy/.env.production.example` 列明客户端标识和回调密钥名。通用签名回调和沙箱不能代替微信、抖音、Steam、苹果、谷歌的真实支付下单、补单、退款及广告回调联调。生产还需确认账户唯一映射、域名证书和持久化，当前文件存储及 SQL 表定义不足以证明多数据库投产。
- **数值**。[万局明细](MONTE_CARLO_BALANCE_REPORT.md)已用相同随机种子复跑，与仓内 JSON 全字段一致，万局平均 RTP 为 0.9455。海印和阵营极差分别为 1.69、1.32 个百分点，净损失超过 80 发的局占 18.97%。商品零战力条件由 Go 校验。PVE 已跑本地热更新、降级和过时指令单测，未使用外部模型额度，无法验证各家当前模型能力和免费配额。
- **界面与字体**。Chrome 有 ASTC6×6 纹理解压回退警告，尚需核算内存和图集压缩。真实浏览器截图与 PlayMode 截图分别在 `logs/webgl-*.png`、`logs/{shallow,deep,palace,duel,workshop,blitz}/webgl-*.png`、`logs/lobby-*.png` 和 `logs/coral-confirm.png`。临时构建按源码和资源文本对子集字体裁剪，外部昵称的完整字库覆盖、战斗提示和超宽屏仍需检查。
- **角色与动效**。未新建 3D 模型或更换骨骼。原画、分层角色和换装仍需按已确认母图逐套验证。参见[下载弹窗手工作图正文](ART_DOWNLOAD_MODAL.md)。
- **场景与声音**。本轮浏览器以静音启动。尚缺设备帧耗时、图集合批、音频总线、震屏与三层明暗对照的实测证据。

## 复现方式

使用 Python 3.10+、Git LFS、Go 1.24+、Chrome 和 Unity 7000。WebGL 需要对应的 Build Support。PowerShell 可通过环境变量 `UNITY_EDITOR_PATH` 指定编辑器。默认脚本以当前受 Git 管理的文件创建临时项目。交接工作树有未提交的场景、UI 和美术改动，本次可运行包使用隔离的已提交美术和对应客户端源文件，另验证过工作树打包预处理。旧构建脚本在本地 `tmp/buyu-check/previous-build-unity-theme.ps1` 留有备份。

```powershell
python -m pip install pillow fonttools playwright
pwsh -NoProfile -File scripts/install-gamedev-skills.ps1 -CheckOnly -AllHosts
python -B scripts/build_city_packs.py --out tmp/qa-content
python -B scripts/verify_city_packs.py tmp/qa-content
.\scripts\build-unity-theme.ps1 -DefaultTheme dao_q -Orientation both -PlayMode
.\scripts\build-unity-theme.ps1 -DefaultTheme dao_q -Orientation both -Target WebGL
```

超过 4 MiB 时第二条构建命令以失败结束，保留本地测试目录和尺寸信息。配置入口为 `config/theme_build_config.json`。`-GameTheme` 是 `-DefaultTheme` 的兼容别名，`all` 使用配置默认风格。`-Locked` 只导出当前风格。`cdn_base_url` 为空时采用同源路径，分包文件与客户端 bootstrap 必须同批发布。

本机构建完成后，在父仓运行 `python -B scripts/check_webgl_local.py --theme dao_q`。此命令需要 Python Playwright、Chrome 和 Go，先验 HTTP 清单及源图，再用四个全新的浏览器配置逐一入桌。可加 `--sea shallow|coral|deep|palace` 选择单个海域。Go 测试通过临时 overlay 加载联调入口，仅绑定本机随机端口，独立存档，关闭外部军师密钥和本地模型。比对其他隔离项目时用 `--source` 指向与构建一致的美术和客户端工作区。

另外三条用户路径可单独验收，好友挑战需要实际等待一局。运行前请先构建与服务端配套的客户端。

```powershell
python -B scripts/check_webgl_local.py --route workshop
python -B scripts/check_webgl_local.py --route blitz
python -B scripts/check_webgl_local.py --route duel
```

也可在三个终端分别执行以下命令。若本地端口有变，按服务日志给测试脚本传入实际端口。

```powershell
.\scripts\start-buyu-server.ps1
python -B scripts/serve-webgl-local.py --theme dao_q --port 8088
python -B scripts/check_webgl_boot.py --base http://127.0.0.1:8088 --server http://127.0.0.1:8081 --coral
```

本机 Windows 应用控制曾阻止新编译的临时独立测试程序启动。浏览器联调通过 Go 集成测试启动当前服务，监听本地随机端口，使用临时存档并在测试后关闭服务。未修改系统应用控制策略。
