#!/usr/bin/env python3
"""
产品原型中心 — 反向代理
入口 :8000，转发 /resources → :8771, /features → :8772
"""
import os, sys, subprocess, time, threading
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from http.server import HTTPServer, BaseHTTPRequestHandler

BASE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", 8000))
RES_PORT = 8771
FEAT_PORT = 8772

# Start sub-apps
for name, port, label in [("resources", RES_PORT, "资源集"), ("features", FEAT_PORT, "功能库")]:
    subprocess.Popen(
        [sys.executable, "main.py"],
        cwd=os.path.join(BASE, name),
        env={**os.environ, "PORT": str(port)},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"[{label}] :{port}")
time.sleep(2)

LANDING = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><title>产品原型中心</title><style>*{margin:0;padding:0;box-sizing:border-box}body{font-family:-apple-system,'PingFang SC',sans-serif;background:#0f1117;color:#e4e6f0;display:flex;align-items:center;justify-content:center;height:100vh;flex-direction:column;gap:24px}.cards{display:flex;gap:24px}.card{background:#161822;border:1px solid #2a2d3a;border-radius:16px;padding:40px 48px;text-align:center;transition:all .2s;text-decoration:none;min-width:240px}.card:hover{border-color:#818cf8;transform:translateY(-4px);box-shadow:0 8px 32px rgba(0,0,0,.5)}.card .icon{font-size:48px;margin-bottom:16px}.card h2{font-size:22px;color:#e4e6f0;margin-bottom:8px}.card p{font-size:14px;color:#8b8fa8}h1{font-size:28px;color:#e4e6f0;margin-bottom:8px}</style></head><body><h1>🚀 产品原型中心</h1><div class="cards"><a class="card" href="/resources/"><div class="icon">📦</div><h2>资源集</h2><p>Resource Set Manager</p></a><a class="card" href="/features/"><div class="icon">🏦</div><h2>手机银行功能库</h2><p>Feature Library</p></a></div></body></html>"""

def proxy(target_port, prefix, path, method, query="", body=None, req_headers=None):
    url = f"http://127.0.0.1:{target_port}/{path}"
    if query:
        url += f"?{query}"
    req = Request(url, data=body, method=method)
    if req_headers:
        for k, v in req_headers:
            if k.lower() not in ("host", "content-length", "connection"):
                req.add_header(k, v)
    try:
        with urlopen(req, timeout=30) as r:
            data = r.read()
            ct = r.headers.get("Content-Type", "")
            # Rewrite absolute paths in HTML
            if "text/html" in ct:
                text = data.decode("utf-8", errors="replace")
                # API paths with trailing slash: "/api/" → "/prefix/api/"
                text = text.replace('"/api/', f'"{prefix}/api/')
                text = text.replace("'/api/", f"'{prefix}/api/")
                # API paths without trailing slash: '/api' → '/prefix/api'
                text = text.replace('"/api"', f'"{prefix}/api"')
                text = text.replace("'/api'", f"'{prefix}/api'")
                # Upload paths
                text = text.replace('"/uploads/', f'"{prefix}/uploads/')
                data = text.encode("utf-8")
            return r.status, data, {k: v for k, v in r.headers.items() if k.lower() != "transfer-encoding"}
    except HTTPError as e:
        return e.code, e.read(), {}
    except URLError as e:
        return 502, f"Service unavailable: {e.reason}".encode(), {}

class ProxyHandler(BaseHTTPRequestHandler):
    def do_request(self):
        path = self.path
        # Determine target
        if path.startswith("/resources") or path.startswith("/resources/"):
            target, prefix = RES_PORT, "/resources"
            subpath = path[len("/resources"):] or "/"
            if subpath.startswith("/"): subpath = subpath[1:]
        elif path.startswith("/features") or path.startswith("/features/"):
            target, prefix = FEAT_PORT, "/features"
            subpath = path[len("/features"):] or "/"
            if subpath.startswith("/"): subpath = subpath[1:]
        elif path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(LANDING.encode())
            return
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not Found")
            return

        body = None
        length = int(self.headers.get("Content-Length", 0))
        if length > 0:
            body = self.rfile.read(length)

        status, data, resp_headers = proxy(target, prefix, subpath, self.command,
                                           query=self.path.split("?")[1] if "?" in self.path else "",
                                           body=body, req_headers=self.headers.items())

        self.send_response(status)
        for k, v in resp_headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_request
    do_POST = do_request
    do_PUT = do_request
    do_DELETE = do_request
    do_PATCH = do_request

    def log_message(self, *args):
        pass  # suppress logs

if __name__ == "__main__":
    print(f"[Home] :{PORT}")
    httpd = HTTPServer(("0.0.0.0", PORT), ProxyHandler)
    httpd.serve_forever()
