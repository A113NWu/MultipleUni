# Home-Server

A113N 的个人服务器：门户首页、社交动态、聊天室、私有云盘、活动中心（铁路摄影大赛）、赞助配额，以及配套的 Android 客户端。

纯 Python 标准库实现门户与反向代理，不依赖 Web 框架；前端使用原生 HTML/CSS/JS。

## 功能

- **门户首页**：个人介绍、Humanaize 介绍、音乐播放器、各模块入口
- **社交动态**：Markdown 发帖（图片/文件上传、链接与图片渲染）、点赞、评论、关注；关注的人优先展示
- **聊天室**：文字 / 图片 / 文件 / 表情，@Aize 或让 Aize 主动参与
- **云盘**：内嵌 FileBrowser，按用户划分独立空间并注入 JWT
- **活动中心**：多活动管理；铁路摄影大赛支持投稿、投票与 AI 评审
- **赞助**：爱发电订单自动发放赞助等级与云盘扩容，未配置凭据时仅手动发放
- **Aize 自主社交**：定时抓取 RSS 信息源分享动态、评论点赞、主动去聊天室说话（默认关闭）
- **移动端**：`/m` 移动版页面（无首页介绍，默认社交动态），可安装为 PWA
- **Android 客户端**：WebView 容器，首次启动填写服务器地址

## 目录

```
portal/            门户与 API（app.py 路由，ui.py 页面，social/activities/contest/chatroom/users/power/afdian/aize）
portal.example.json 门户配置样例（复制到 data/portal.json 后修改）
systemd/user/      systemd 用户服务单元
scripts/           安装、部署、FileBrowser 初始化脚本
android/           Android 客户端（Gradle + WebView）
data/              运行期数据（不入库）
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

默认监听 `0.0.0.0:8081`。云盘上游 FileBrowser 监听 `127.0.0.1:8090`，Humanaize 面板默认 `127.0.0.1:8082`（被占用时自动探测 8083+）。

## 配置

`data/portal.json` 主要字段：

| 字段 | 说明 |
| --- | --- |
| `secret` | 会话签名密钥，务必替换 |
| `admin_pwhash` | 管理员密码哈希 |
| `modules.*` | 各模块上线与公开访问开关 |
| `upstream.chat/cloud` | 上游服务地址 |
| `afdian_user_id` / `afdian_token` | 爱发电自动发放凭据，留空不启用 |
| `aize_social_enabled` | 是否允许 Aize 自主社交 |
| `aize_feeds` | Aize 冲浪用 RSS/Atom 信息源列表 |

## Android 客户端

`android/` 为独立 Gradle 工程，使用系统 WebView 加载门户 `/m` 页面。

- 首次启动填写服务器地址（如 `http://192.168.1.10:8081`），之后可在右上角菜单修改
- 支持网页内图片/文件选择上传、返回键回退、外部链接跳浏览器
- 需要 Android 7.0（API 24）及以上

本地构建：

```bash
cd android
gradle assembleDebug
# 产物：app/build/outputs/apk/debug/app-debug.apk
```

或推送代码后由 GitHub Actions（`.github/workflows/android.yml`）自动构建并上传 APK 产物。

## 安全说明

- `data/` 内含账号哈希、会话密钥、FileBrowser 数据库与用户文件，已在 `.gitignore` 中排除
- 公网部署请务必修改默认密码与 `secret`，并建议通过 HTTPS 反向代理访问
- 门户仅适合个人/小范围使用，未做多租户隔离与审计

## License

MIT
