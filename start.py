#!/usr/bin/env python3
"""
产品原型中心 — 同时启动资源集(:8767) + 功能库(:8768) + 首页(:8000)
"""
import subprocess, sys, os, time, threading

BASE = os.path.dirname(os.path.abspath(__file__))

def start_app(name, port, script):
    proc = subprocess.Popen(
        [sys.executable, script],
        cwd=os.path.join(BASE, name),
        env={**os.environ, "PORT": str(port)},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True
    )
    print(f"[{name}] Started on port {port} (PID {proc.pid})")
    return proc

procs = [
    start_app("resources", 8767, "main.py"),
    start_app("features", 8768, "main.py"),
]

# Simple landing page
from http.server import HTTPServer, BaseHTTPRequestHandler

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>产品原型中心</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,'PingFang SC',sans-serif;background:#0f1117;color:#e4e6f0;display:flex;align-items:center;justify-content:center;height:100vh}
.cards{display:flex;gap:24px}
.card{background:#161822;border:1px solid #2a2d3a;border-radius:16px;padding:40px 48px;text-align:center;cursor:pointer;transition:all .2s;text-decoration:none;min-width:240px}
.card:hover{border-color:#818cf8;transform:translateY(-4px);box-shadow:0 8px 32px rgba(0,0,0,.5)}
.card .icon{font-size:48px;margin-bottom:16px}
.card h2{font-size:22px;color:#e4e6f0;margin-bottom:8px}
.card p{font-size:14px;color:#8b8fa8}
</style></head>
<body>
<div class="cards">
<a class="card" href="http://""" + os.environ.get("RAILWAY_PUBLIC_DOMAIN", "localhost") + """:8767"><div class="icon">📦</div><h2>资源集</h2><p>Resource Set Manager</p></a>
<a class="card" href="http://""" + os.environ.get("RAILWAY_PUBLIC_DOMAIN", "localhost") + """:8768"><div class="icon">🏦</div><h2>手机银行功能库</h2><p>Feature Library</p></a>
</div></body></html>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML.encode())
    def log_message(self, *args): pass

print("[Home] Starting on port 8000...")
httpd = HTTPServer(("0.0.0.0", 8000), Handler)
httpd.serve_forever()
