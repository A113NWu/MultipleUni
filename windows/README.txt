MultipleUni Windows 桌面客户端
================================

MultipleUni 是一款轻量的 Windows 桌面客户端（基于 WebView2），可直接打开 MultipleUni 门户网站，支持网页端全部功能。

一、使用方法
------------
1. 双击 MultipleUni-Setup.exe 安装包，按安装向导完成安装。
2. 从开始菜单或桌面快捷方式启动 MultipleUni。
3. 首次启动默认连接公共服务器：https://a113ntechnology.us.ci

系统要求：Windows 10 / 11（64 位）。Windows 11 已自带 WebView2 运行时；
Windows 10 如提示缺少 WebView2，请从微软官网安装 “Microsoft Edge WebView2 Runtime”。

二、切换服务器地址
------------------
可以通过以下任意一种方式指定或切换服务器：

1. 菜单切换（推荐）：点击窗口菜单「MultipleUni」→「切换服务器地址…」，
   输入服务器地址后点击「保存并连接」。例如：
   - 公共服务器：https://a113ntechnology.us.ci
   - 局域网服务器：http://192.168.1.10:8081
   未填写协议时会自动判断：域名默认使用 https，局域网 / 本机地址默认使用 http。

2. 配置文件：编辑 %APPDATA%\MultipleUni\config.json，修改 server_url 字段后重启程序：
   {
     "server_url": "http://192.168.1.10:8081"
   }

3. 命令行参数（仅本次生效，不写入配置）：
   MultipleUni.exe http://192.168.1.10:8081

4. 环境变量（仅本次生效，不写入配置）：
   set MULTIPLEUNI_URL=http://192.168.1.10:8081
   MultipleUni.exe

菜单切换的地址会自动保存，下次启动时继续使用。

三、菜单功能
------------
- 返回首页：打开当前服务器的首页
- 打开下载中心：打开当前服务器的 /download 页面
- 重新加载：刷新当前页面（快捷键 Ctrl+R）
- 切换服务器地址…：修改并保存服务器地址
- 退出：关闭应用（快捷键 Ctrl+Q）

四、其他说明
------------
- 窗口大小、位置和最大化状态会自动保存。
- 服务器无法连接时会显示离线页面并自动重试，也可以点击「立即重试」或「切换服务器地址」。
- 下载的文件默认保存到系统「下载」文件夹。
- 网页中需要新窗口打开的链接会在系统默认浏览器中打开。
