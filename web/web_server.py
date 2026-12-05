# -*- coding: utf-8 -*-
"""万能视频下载器 · 网页版 v1.0
用法：电脑上运行 `python web_server.py`（或双击 run.bat），手机连同一 Wi-Fi，
浏览器打开 http://<电脑局域网IP>:8000，粘贴链接、选格式、开始下载，
下完点“下载到手机”保存到手机 Download 目录。

下载由电脑端 yt-dlp 完成；MP3 转码需要 ffmpeg（run.bat 会装 imageio-ffmpeg 兜底，
或用系统已装的 ffmpeg）。
只在家庭局域网内使用，不要暴露到公网。
"""
import json
import mimetypes
import os
import re
import shutil
import socket
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

try:
    import yt_dlp
    HAVE_YTDLP = True
except Exception:
    yt_dlp = None
    HAVE_YTDLP = False


def find_ffmpeg():
    """返回 ffmpeg 所在目录（系统 ffmpeg 优先，其次 imageio-ffmpeg），找不到返回 None。"""
    p = shutil.which("ffmpeg")
    if p:
        return os.path.dirname(p)
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return os.path.dirname(exe)
    except Exception:
        pass
    return None


FFMPEG_DIR = find_ffmpeg()

TASKS = {}
TASKS_LOCK = threading.Lock()
_counter = [0]
URL_RE = re.compile(r"https?://[^\s\"'<>]+")

# ---------------- 任务 ----------------

def new_task_id():
    with TASKS_LOCK:
        _counter[0] += 1
        return "t%d" % _counter[0]


def set_task(tid, **kw):
    with TASKS_LOCK:
        TASKS.setdefault(tid, {}).update(kw)


def extract_url(text):
    """从粘贴的分享文案里取出第一个链接。"""
    m = URL_RE.search(text or "")
    return m.group(0) if m else ""


def download_worker(tid, url, fmt):
    set_task(tid, status="正在解析...", progress=0.0, busy=True, done=False)
    if not HAVE_YTDLP:
        set_task(tid, busy=False, done=True, success=False,
                 error="电脑上没装 yt-dlp，请先运行 run.bat（会自动安装）")
        return

    def hook(d):
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            got = d.get("downloaded_bytes") or 0
            p = (got / total) if total > 0 else 0
            set_task(tid, progress=p,
                     status=("下载中 %.1f%%" % (p * 100)) if total > 0 else "下载中...")
        elif d.get("status") == "finished":
            set_task(tid, status="下载完成，正在处理...")

    opts = {
        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "socket_timeout": 25, "retries": 2,
        "progress_hooks": [hook],
    }
    if FFMPEG_DIR:
        opts["ffmpeg_location"] = FFMPEG_DIR
    if fmt == "MP3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                   "preferredcodec": "mp3",
                                   "preferredquality": "192"}]
    else:
        opts["format"] = "best[height<=1080]/best"

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            fname = ydl.prepare_filename(info)
            if fmt == "MP3":
                fname = os.path.splitext(fname)[0] + ".mp3"
        if not fname or not os.path.exists(fname):
            files = [os.path.join(DOWNLOAD_DIR, f) for f in os.listdir(DOWNLOAD_DIR)]
            files = [f for f in files if os.path.isfile(f)]
            fname = max(files, key=os.path.getmtime) if files else ""
        if not fname or not os.path.exists(fname):
            raise RuntimeError("下载完成但找不到文件")
        set_task(tid, busy=False, done=True, success=True,
                 file=os.path.basename(fname), progress=1.0, status="下载完成")
    except Exception as e:
        msg = str(e)
        if "ffmpeg" in msg.lower() or "ffprobe" in msg.lower():
            msg = "转 MP3 需要 ffmpeg：请运行 run.bat 安装，或检查 ffmpeg 是否可用（" + msg[:80] + "）"
        set_task(tid, busy=False, done=True, success=False,
                 error=msg[:200], status="下载失败")


# ---------------- 页面 ----------------

PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<title>万能视频下载器</title>
<style>
  * { box-sizing: border-box; }
  body { margin:0; font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif; background:#f4f6fa; color:#222; }
  .wrap { max-width: 560px; margin: 0 auto; padding: 18px 14px 40px; }
  h1 { font-size: 22px; text-align:center; color:#1e50c8; margin: 6px 0 18px; }
  .card { background:#fff; border-radius:14px; padding:16px; box-shadow:0 2px 10px rgba(0,0,0,.06); margin-bottom:14px; }
  label { display:block; font-size:14px; color:#555; margin-bottom:6px; }
  textarea { width:100%; min-height:86px; font-size:16px; padding:12px; border:1.5px solid #d5dbe7; border-radius:10px; resize:vertical; }
  .fmt { display:flex; gap:10px; margin-top:12px; }
  .fmt button { flex:1; padding:13px 0; font-size:16px; border-radius:10px; border:1.5px solid #d5dbe7; background:#fff; color:#333; }
  .fmt button.on { border-color:#2f6df6; background:#eaf1ff; color:#1e50c8; font-weight:700; }
  #go { width:100%; margin-top:14px; padding:15px 0; font-size:18px; font-weight:700; color:#fff; background:#2f6df6; border:none; border-radius:12px; }
  #go:disabled { background:#9db6ec; }
  .bar { height:10px; background:#e6eaf2; border-radius:6px; overflow:hidden; margin-top:12px; display:none; }
  .bar > div { height:100%; width:0; background:#2f6df6; }
  #status { font-size:14px; color:#666; margin-top:8px; min-height:20px; }
  #dl { display:none; margin-top:12px; text-align:center; }
  #dl a { display:block; padding:15px 0; font-size:18px; font-weight:700; color:#fff; background:#0a9d58; border-radius:12px; text-decoration:none; }
  #dl .fname { font-size:13px; color:#666; margin-top:8px; word-break:break-all; }
  .files { font-size:14px; }
  .files a { display:block; padding:10px 4px; border-bottom:1px solid #eee; color:#1e50c8; text-decoration:none; word-break:break-all; }
  .hint { font-size:12px; color:#999; text-align:center; margin-top:6px; }
</style>
</head>
<body>
<div class="wrap">
  <h1>万能视频下载器</h1>
  <div class="card">
    <label>视频链接 / 分享文案</label>
    <textarea id="url" placeholder="粘贴抖音 / YouTube / Facebook 等链接或分享文案..."></textarea>
    <div class="fmt">
      <button id="fMP4" class="on" onclick="setFmt('MP4')">MP4 视频</button>
      <button id="fMP3" onclick="setFmt('MP3')">仅 MP3 音频</button>
    </div>
    <button id="go" onclick="start()">▶ 开始下载</button>
    <div class="bar" id="barwrap"><div id="bar"></div></div>
    <div id="status">准备就绪</div>
    <div id="dl"><a id="dllink" href="#" download>⬇ 下载到手机</a><div class="fname" id="fname"></div></div>
  </div>
  <div class="card">
    <label>最近下载（点一下保存到手机）</label>
    <div class="files" id="files">加载中...</div>
  </div>
  <div class="hint">手机和电脑需连同一 Wi-Fi · 下载由电脑完成，文件从电脑传到手机</div>
</div>
<script>
var fmt = 'MP4', timer = null;
function setFmt(f){ fmt=f; document.getElementById('fMP4').className = f==='MP4'?'on':''; document.getElementById('fMP3').className = f==='MP3'?'on':''; }
function setStatus(t){ document.getElementById('status').textContent = t; }
function start(){
  var url = document.getElementById('url').value.trim();
  if(!url){ setStatus('请先粘贴链接'); return; }
  document.getElementById('go').disabled = true;
  document.getElementById('dl').style.display = 'none';
  document.getElementById('barwrap').style.display = 'block';
  document.getElementById('bar').style.width = '0';
  setStatus('正在提交...');
  fetch('/api/download', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({url:url, format:fmt})})
    .then(function(r){ return r.json(); })
    .then(function(d){
      if(!d.ok){ setStatus('提交失败：' + (d.error||'')); document.getElementById('go').disabled=false; return; }
      poll(d.id);
    })
    .catch(function(e){ setStatus('连接服务器失败：' + e.message); document.getElementById('go').disabled=false; });
}
function poll(id){
  if(timer) clearInterval(timer);
  timer = setInterval(function(){
    fetch('/api/status?id=' + encodeURIComponent(id))
      .then(function(r){ return r.json(); })
      .then(function(s){
        document.getElementById('bar').style.width = Math.round((s.progress||0)*100) + '%';
        setStatus(s.status || (s.busy ? '下载中...' : ''));
        if(s.done){
          clearInterval(timer); timer=null;
          document.getElementById('go').disabled=false;
          if(s.success && s.file){
            setStatus('下载完成');
            var a = document.getElementById('dllink');
            a.href = '/files/' + encodeURIComponent(s.file);
            a.setAttribute('download', s.file);
            document.getElementById('fname').textContent = s.file;
            document.getElementById('dl').style.display = 'block';
            loadFiles();
            a.click();
          } else {
            setStatus('下载失败：' + (s.error||''));
          }
        }
      })
      .catch(function(){});
  }, 1000);
}
function humanSize(n){
  if(n > 1048576) return (n/1048576).toFixed(1) + ' MB';
  if(n > 1024) return Math.round(n/1024) + ' KB';
  return n + ' B';
}
function loadFiles(){
  fetch('/api/files').then(function(r){ return r.json(); }).then(function(d){
    var box = document.getElementById('files');
    if(!d.files || !d.files.length){ box.textContent = '暂无下载记录'; return; }
    box.innerHTML = '';
    d.files.forEach(function(f){
      var a = document.createElement('a');
      a.href = '/files/' + encodeURIComponent(f.name);
      a.setAttribute('download', f.name);
      a.textContent = f.name + '（' + humanSize(f.size) + '）';
      box.appendChild(a);
    });
  });
}
loadFiles();
</script>
</body>
</html>
"""

# ---------------- HTTP ----------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send_json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if path == "/":
            data = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif path == "/api/status":
            tid = (qs.get("id") or [""])[0]
            with TASKS_LOCK:
                t = dict(TASKS.get(tid, {}))
            if not t:
                return self._send_json({"ok": False, "error": "任务不存在"}, 404)
            t.setdefault("ok", True)
            self._send_json(t)
        elif path == "/api/files":
            items = []
            for name in sorted(os.listdir(DOWNLOAD_DIR),
                               key=lambda n: os.path.getmtime(os.path.join(DOWNLOAD_DIR, n)),
                               reverse=True):
                full = os.path.join(DOWNLOAD_DIR, name)
                if os.path.isfile(full):
                    items.append({"name": name, "size": os.path.getsize(full)})
            self._send_json({"ok": True, "files": items[:30]})
        elif path.startswith("/files/"):
            name = urllib.parse.unquote(path[len("/files/"):])
            full = os.path.realpath(os.path.join(DOWNLOAD_DIR, name))
            if not full.startswith(os.path.realpath(DOWNLOAD_DIR) + os.sep) \
                    or not os.path.isfile(full):
                return self._send_json({"ok": False, "error": "文件不存在"}, 404)
            ctype, _ = mimetypes.guess_type(full)
            size = os.path.getsize(full)
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(size))
            disp = "attachment; filename*=UTF-8''%s" % urllib.parse.quote(os.path.basename(full))
            self.send_header("Content-Disposition", disp)
            self.end_headers()
            with open(full, "rb") as f:
                while True:
                    chunk = f.read(1024 * 256)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        else:
            self._send_json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/api/download":
            return self._send_json({"ok": False, "error": "not found"}, 404)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception:
            return self._send_json({"ok": False, "error": "请求格式不对"}, 400)
        url = extract_url(body.get("url", ""))
        if not url:
            return self._send_json({"ok": False, "error": "没找到有效链接，请粘贴完整链接"}, 400)
        fmt = body.get("format", "MP4")
        if fmt not in ("MP4", "MP3"):
            fmt = "MP4"
        if not HAVE_YTDLP:
            return self._send_json({"ok": False, "error": "电脑上没装 yt-dlp，请先运行 run.bat（会自动安装）"})
        if fmt == "MP3" and not FFMPEG_DIR:
            return self._send_json({"ok": False, "error": "转 MP3 需要 ffmpeg，请先运行 run.bat（会自动安装）"})
        tid = new_task_id()
        set_task(tid, status="已提交", progress=0.0, busy=True, done=False)
        threading.Thread(target=download_worker, args=(tid, url, fmt), daemon=True).start()
        self._send_json({"ok": True, "id": tid})


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("万能视频下载器 · 网页版 已启动")
    print("手机浏览器打开：http://%s:%d" % (lan_ip(), PORT))
    print("本机打开：http://127.0.0.1:%d" % PORT)
    print("文件保存在：%s" % DOWNLOAD_DIR)
    print("按 Ctrl+C 停止")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
