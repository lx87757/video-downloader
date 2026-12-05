@echo off
title 万能视频下载器-网页版
python --version >nul 2>&1
if errorlevel 1 (
  echo 未找到 Python，请先安装 Python 3.10 以上版本，安装时勾选 Add to PATH
  pause
  exit /b 1
)
python -c "import yt_dlp" >nul 2>&1
if errorlevel 1 pip install yt-dlp
python -c "import imageio_ffmpeg" >nul 2>&1
if errorlevel 1 pip install imageio-ffmpeg
echo.
echo 正在启动服务器，启动后手机浏览器打开上面显示的地址即可下载
echo.
python -u web_server.py
pause
