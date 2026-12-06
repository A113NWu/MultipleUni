# MultipleUni

MultipleUni 是一套可自托管的个人服务器：每台服务器拥有独立的网盘区域和聊天记录，并可通过邀请与其他 MultipleUni 服务器组成去中心化联邦。

- **独立网盘**：每个用户在自己的服务器上拥有独立目录，网页端与原生客户端共享同一份文件
- **统一聊天室**：本机消息与联邦消息显示在同一个聊天室，远端消息会标注来源服务器；Aize 仍只在本机参与
- **去中心化联邦**：管理员用邀请码把服务器互联，聊天消息自动转发；转发时优先选择实测延迟最低的节点，失败会自动换下一快的节点
- **原生 Android 客户端**：Kotlin + Jetpack Compose，直接调用服务器 API，不再套壳网页
- 同时保留门户首页、社交动态、活动中心、摄影大赛、爱发电赞助与 PWA 移动版

服务端使用纯 Python 标准库，不依赖 Web 框架；前端使用原生 HTML/CSS/JS。

## 目录

```
portal/             门户、API、联邦与网盘后端
  app.py            路由与反向代理
  ui.py             网页模板
  cloud.py          原生网盘（列表/上传/下载/建目录/删除）
  federation.py     联邦节点身份、邀请入网、消息转发
  social.py         社交动态
  chatroom.py       本机聊天室
  activities.py     活动中心
  contest.py        摄影大赛
  users.py          账号、赞助与配额
  power.py          服务唤醒
portal.example.json 门户配置样例（复制到 data/portal.json 后修改）
android/            Android 原生客户端（Kotlin + Compose）
systemd/user/       systemd 用户服务单元
scripts/            安装、部署与初始化脚本
data/               运行期数据（不入库）
```

## 部署

```bash
# 1. 初始化配置
cp portal.example.json data/portal.json

# 2. 生成管理员密码哈希，填入 data/portal.json 的 admin_pwhash
cd portal
python3 -c "import config as C; print(C.hash_password('你的密码'))"

# 3. 生成会话密钥，填入 data/portal.json 的 secret
python3 -c "import secrets; print(secrets.token_hex(32))"

# 4. 安装依赖并启动
bash scripts/deploy.sh
```

默认监听 `0.0.0.0:8081`。FileBrowser 监听 `127.0.0.1:8090`，Humanaize 面板默认 `127.0.0.1:8082`。

## 配置

`data/portal.json` 主要字段：

| 字段 | 说明 |
| --- | --- |
| `secret` | 会话签名与下载链接密钥，务必替换 |
| `admin_pwhash` | 管理员密码哈希 |
| `modules.*` | 各模块上线与公开访问开关 |
| `upstream.chat/cloud` | 上游服务地址 |
| `federation.enabled` | 是否启用联邦转发与联邦页面 |
| `federation.name` | 本节点在联邦中显示的名称，留空使用站点标题 |
| `federation.public_url` | 本节点对外地址，例如 `https://uni.example.com`；留空则从请求 Host 推断 |
| `afdian_user_id` / `afdian_token` | 爱发电自动发放凭据，留空不启用 |
| `aize_social_enabled` | 是否允许 Aize 自主社交 |
| `aize_feeds` | Aize 冲浪用 RSS/Atom 信息源列表 |

## 网盘

原生网盘与 FileBrowser 共用 `data/files/users/u<uid>`：

- 管理员使用 `data/files` 根目录
- 普通用户使用独立目录，配额按用户计算（默认 1GB，赞助后 2GB）
- 原生 API：`/cloud-api/list`、`/cloud-api/upload`、`/cloud-api/mkdir`、`/cloud-api/delete`、`/cloud-api/rename`
- 下载使用带签名与有效期的临时链接，可直接交给系统浏览器或下载器

## 去中心化联邦

每台服务器首次启动时会生成自己的节点身份，保存在 `data/federation/`。

1. 管理员在「联邦」页面点击「生成邀请码」
2. 把邀请码发给另一台服务器的管理员
3. 对方在自己的「联邦」页面点击「用邀请码加入」，粘贴邀请码
4. 双方建立双向连接，之后在聊天室发送的消息会自动进入联邦

转发算法：

- 每次心跳测量到各节点的 RTT，并用指数移动平均平滑延迟
- 发送消息时优先选择延迟最低的在线节点作为主转发节点
- 主节点把消息继续交给它自己最快的下一跳；其余直连节点只接收、不重复广播
- 主节点不可达时自动尝试下一快的节点；漏掉的消息可以通过「同步消息」补回

设计要点：

- 邀请码 7 天内有效且只能使用一次
- 节点之间使用邀请派生的共享密钥认证，没有中心服务器
- 消息带来源节点与唯一 ID，重复消息会被丢弃，并支持多跳转发
- 聊天记录保存在各自服务器，网盘不会因为加入联邦而被其他服务器访问
- 每个节点的地址与密钥只保存在本地 `data/federation/` 中

## Android 客户端

`android/` 是 Kotlin + Jetpack Compose 原生客户端，包名 `com.multipleuni.app`。

- 首次启动填写服务器地址，之后可在「我的」里切换
- 原生实现登录、统一聊天室、网盘浏览/上传/下载/建目录/删除
- 联邦页负责邀请码生成、入网、同步、节点延迟与最快转发节点展示
- 需要 Android 7.0（API 24）及以上

本地构建：

```bash
cd android
gradle assembleDebug
# 产物：app/build/outputs/apk/debug/app-debug.apk
```

或推送代码后由 GitHub Actions（`.github/workflows/android.yml`）自动构建并上传 APK。

## 安全说明

- `data/` 内含账号哈希、会话密钥、FileBrowser 数据库、联邦身份与用户文件，已在 `.gitignore` 中排除
- 公网部署请务必修改默认密码与 `secret`，并建议通过 HTTPS 反向代理访问
- 联邦邀请码等同于入网凭证，请只通过可信渠道发送
- 门户仅适合个人/小范围使用，未做完整多租户隔离与审计

## License

MIT
