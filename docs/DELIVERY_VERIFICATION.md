# 灵海仙渔联机与分包验收记录

## 当前结论

本地联机链路可复现。WebGL 的 4 MiB 门槛未通过，暂存测试包，不向生产发布。工程由 Codex 接手，本轮没有调用 Gemini。游戏军师的可选提供方与工程工具分开管理。

| 检查 | 本轮结果 | 仍需确认 |
|---|---|---|
| 仓库 | 父仓和 4 个相对子模块在位，平台服的 upstream 指向 luyuan-cpp/xuanming-server-mmo，未改平台服原文件 | 跨服部署、进行中的房间恢复与真实平台回调 |
| Go 战斗服 | 全量单测、go vet、go mod verify 通过。四客户端 WebSocket 并发用例连续通过 10 轮 | 外网弱网重连和长时间压力测试 |
| 分包 | 本地 HTTP 验证 12 包、71 块、1,217 张原始 PNG。锁定 native 竖屏时本地文件验收为 4 包、68 块、1,182 张 | 第三方 CDN、弱网和设备存储配额 |
| Unity | 7000.0.0b2 的临时项目实编 WebGL，默认 dao_q，双朝向。项目原版本的本机安装缺 WebGL 模块，原项目未升级 | 其余 5 种风格与朝向组合的独立实编、手柄、安全区、移动端与真实小游戏 |
| Chrome | 空浏览器配置启动，完成登录、点进大厅、选择灵珊瑚礁、确认、最后一轮收到 5 个 WebSocket 数据帧。桌面画布及页脚在 1024×640、1600×720、1280×720 三种窗口均未越界。资源请求数 50 → 50 → 51 → 58。逐阶段比对清单，无重复、遗漏、越区或 404 | 此次为本机 HTTP/WS 和开发服。公网要求 HTTPS/WSS |
| PlayMode | 使用真实确认和取消控件测试取消、下载中止、确认进入、二次免弹、从磁盘恢复、切换到 native、坏块拒绝及重试。四步引导事件完成、重温、跳过通过 | 测试使用隔离目录和本地资源。引导采用事件驱动测试，未计时验证真人 45 秒。编辑器的 Search.IndexationOnStartup 报错单列记录 |
| 美术 | 检查了现有三套竖屏底栏，六份布局分别落地 9 组图标和文字锚点。竖屏五个槽位和四个浮动入口分开，港口背景保持比例。默认风格构建产出两组 SpriteAtlas V2 | 缺独立下载弹窗定稿，当前使用原有确认控件。远端热切仍部分依赖 PNG，尚缺全图集、全界面 1:1 对照、宽屏与真机验证 |

## 包体和进服流量

本轮最终浏览器目录 **19,498,360 字节（18.595 MiB）**。其中 Brotli 压缩后 WASM 为 7,974,465 字节，数据文件为 11,403,786 字节。加载画面改用原始 PNG 字节，按需解码，避免 302×81 进度条被导入成 256×64。前一版正确运行的目录为 20,911,103 字节。首包计入启动代码、字体、载入画面、默认图集、HTML 和模板。单个 CDN 块上限与首包上限独立核验。

| 默认 dao_q 资源 | 传输字节上限（不含清单） | 触发点 |
|---|---:|---|
| 仙港与青澜浅海 | 179,694,838 | 首次启动 |
| 灵珊瑚礁 | 27,530,104 | 首次同意进入 |
| 玄渊深海 | 56,313,688 | 首次同意进入 |
| 东海龙宫 | 59,765,715 | 首次同意进入 |

命中相同 SHA-256 的块复用缓存，弹窗只显示缺失体积。首轮只引用当前风格主城，但默认主城仍有约 171.37 MiB，包含图鉴、共用 UI、场景和新手鱼群。后续应单列首屏必需资产并实测首次交互时间。WASM 单项仍超过预算，需在目标小游戏运行环境核实引擎分发和裁剪方案。把必要的启动文件挪到 CDN 或只统计加载页都不能算达标。

## 玩家为什么会再叫一个朋友

[捕鱼炸翻天的 Steam 介绍](https://store.steampowered.com/app/1417940/?l=schinese)已有多人同桌和特色炮台，[捕鱼大咖的商店介绍](https://apps.apple.com/cn/app/id1561105019)也把主题首领作为卖点。两项都不宜单独作为本作的选择理由。这里的产品假设是让玩家既能和朋友合力打出一次高光，也能把同一局发回去较量。是否促进分享需要真实玩家数据。

- **一起破局**。集火和施法积累同桌共鸣。极速局开场 65% 共鸣、激光就绪、首领暴露，首个 30 秒内有机会共同发动龙魂合击。单人搭档和零加成伴宠保留参与机会。尚未做短视频转化测试。
- **换规则再约一局**。六位工坊码绑定海域和规则。鱼潮速度影响普通鱼与编队的行进时长，首领频率影响连续反击间隔，超武倍率改变激光和玄涡覆盖范围。金鱼、双玄涡、镜像路径已进战斗逻辑。试验局用独立筹码，限制常规钱包、战利品和背包道具的进出。自定义模板和挑衅码随战斗服存档恢复。临时房间码仅在原房间存续期间有效。
- **同一张海图比操作**。六位挑衅码复用极速局种子和海域。开局后每五秒安排一批，25、55、80 秒切换编队，30、60 秒追加首领。测试用两种战斗随机消耗、不同存鱼量及迟到的服务器时钟核对全部 18 批鱼潮。玩家主动技能、得分和临场选择各自生效。早退和挂机不发休闲奖励，12 个并发结算重试只入账一次。

未指定独立的原版仓库和基准版本。当前核对依据为本项目原创规则与测试，尚无外部版本逐项实测结论。代码覆盖海域、鱼种、炮台、技能和编队的目录，另有首领、特殊鱼、词条、金蛋、晋级赛、周轮换等测试。具体对照可从 `buyu-fishing-server/internal/room` 和 `internal/server` 的测试文件继续。

## 六位码的保存和恢复

战斗服配置了 `-save` 后，工坊码 WK、挑衅码 PK 按首个随机字符分成最多 32 份快照，默认落在 `buyu-fishing-server/data/players.json.shares-*.wal.json`。启动时先验校验和、版本和记录，再开放监听。新码写入成功后才可见，保存失败不会派发本次奖励。RM 房间码不落盘。空存档路径仍用于纯内存测试。

备份和恢复时同时保留玩家存档、账本及所有分享码快照。请先停服，在空数据目录恢复同一批备份，防止混入其他批次的文件。当前实现适用于单进程本地文件存储。多节点写入、运行中的对局以及断电时钱包与分享码之间的跨文件事务仍未验证。

`internal/server/share_restart_test.go` 重启本地服务，验证工坊开桌、同图种子、海域和目标分数，损坏的快照会阻止启动。`internal/room/share_archive_test.go` 验证 48 个并发工坊保存、写入失败和恢复后重试。上述用例与极速结算及鱼潮重放测试各通过 5 轮，Go 全量单测、vet 与模块校验通过。

## 渠道和五维验收缺口

- **联机与安全**。登录适配位置为 `buyu-fishing-server/internal/platform/channel_sdk.go`。使用 `GAME_AUTH_MODE` 和 `GAME_PAY_MODE` 切换 sandbox 或 prod。Apple 和 Google 接入 OIDC 验签、有效期、签发方及客户端标识校验，本地签发样本通过。参见 [Apple 验证指南](https://developer.apple.com/documentation/signinwithapple/verifying-a-user) 与 [Google ID token 校验](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)。在 `deploy/.env.production.example` 列明客户端标识和回调密钥名。通用签名回调和沙箱不能代替微信、抖音、Steam、苹果、谷歌的真实支付下单、补单、退款及广告回调联调。生产还需确认账户唯一映射、域名证书和持久化，当前文件存储及 SQL 表定义不足以证明多数据库投产。
- **数值**。[万局明细](MONTE_CARLO_BALANCE_REPORT.md)与 JSON 一致，万局平均 RTP 为 0.9455。海印和阵营极差分别为 1.69、1.32 个百分点，净损失超过 80 发的局占 18.97%。商品零战力条件由 Go 校验。PVE 已跑本地热更新、降级和过时指令单测，未使用外部模型额度，无法验证各家当前模型能力和免费配额。
- **界面与字体**。Chrome 有 ASTC6×6 纹理解压回退警告，尚需核算内存和图集压缩。真实浏览器截图与 PlayMode 截图分别在 `logs/webgl-*.png`、`logs/lobby-*.png` 和 `logs/coral-confirm.png`。临时构建按源码和资源文本对子集字体裁剪，外部昵称的完整字库覆盖、战斗顶部提示的层叠和超宽屏仍需检查。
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

在三个终端分别执行以下命令。若本地端口有变，按服务日志给测试脚本传入实际端口。

```powershell
.\scripts\start-buyu-server.ps1
python -B scripts/serve-webgl-local.py --theme dao_q --port 8088
python -B scripts/check_webgl_boot.py --base http://127.0.0.1:8088 --server http://127.0.0.1:8081 --coral
```

本机 Windows 应用控制曾阻止新编译的临时独立测试程序启动。浏览器联调通过 Go 集成测试启动当前服务，监听本地随机端口，使用临时存档并在测试后关闭服务。未修改系统应用控制策略。
