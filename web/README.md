# 万能视频下载器 · 网页版 v1.0

手机浏览器打开就能下，不用装 APK。

电脑上跑一个下载服务（端口 8000），手机连同一 Wi-Fi，用浏览器打开
`http://<电脑局域网IP>:8000`，粘贴链接、选格式、开始下载，下完点“下载到手机”
保存到手机 Download 目录。

## 电脑上用

1. 安装 Python 3.10+（安装时勾选 Add to PATH）
2. 双击 `run.bat`（第一次会自动装 yt-dlp；转 MP3 还需要 ffmpeg，也会自动装）
3. 启动后会显示一个地址，例如 `http://192.168.1.100:8000`

也可以直接跑：`python web_server.py`（可加端口号，如 `python web_server.py 8001`）

## 手机上用

1. 手机和电脑连同一个 Wi-Fi
2. 手机浏览器打开上面那个地址
3. 粘贴抖音 / YouTube / Facebook 等链接或分享文案（带文字的分享文案也可以，会自动取里面的链接），选 MP4 视频或仅 MP3 音频
4. 点“开始下载”，下完点“下载到手机”

页面下方有“最近下载”，点一下就能重新保存到手机。

## 架构

- `web_server.py`：单文件服务，Python 标准库 `http.server`，无 Web 框架依赖
  - `GET /`：手机端页面（内嵌 HTML，移动端优先）
  - `POST /api/download`：`{url, format}`，建任务、后台线程下载，返回任务 id
  - `GET /api/status?id=...`：轮询进度（busy / progress / done / success / file / error）
  - `GET /api/files`：最近下载列表
  - `GET /files/<文件名>`：把成品传给手机（Content-Disposition 附件下载）
- 下载用 yt-dlp（电脑端），MP4 最高 1080p 单文件，MP3 用 FFmpegExtractAudio 转 192k
- 下载的文件保存在程序目录下的 `downloads/` 文件夹
- 只在家庭局域网内使用，不要暴露到公网

## 常见问题

- 手机打不开页面：先确认同一 Wi-Fi，再检查 Windows 防火墙是否放行 Python（或端口 8000）
- 提示没装 yt-dlp：运行 `run.bat`，或手动 `pip install yt-dlp`
- 转 MP3 失败：需要 ffmpeg，运行 `run.bat` 会装 imageio-ffmpeg 兜底，或自行安装系统 ffmpeg
- 电脑关掉或休眠后服务就停了，用之前先在电脑上运行 `run.bat`
