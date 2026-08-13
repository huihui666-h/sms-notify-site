# -*- coding: utf-8 -*-
from __future__ import annotations

import base64
import hmac
import json
import os
import re
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in ("", "0", "false", "no", "off")


HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT") or os.environ.get("SMS_SITE_PORT") or "8088")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").strip().rstrip("/")
AUTH_USER = os.environ.get("AUTH_USER", "admin")
AUTH_PASSWORD = os.environ.get("AUTH_PASSWORD", "change-me")
LAUNCH_ENABLED = env_bool("LAUNCH_ENABLED", False)
RATE_LIMIT_SECONDS = int(os.environ.get("RATE_LIMIT_SECONDS", "60"))
PHONE_ALLOWLIST = {p.strip() for p in os.environ.get("PHONE_ALLOWLIST", "").split(",") if p.strip()}

LOCK = threading.RLock()
STATE = {
    "running": False,
    "phone": "",
    "started_at": None,
    "last_sent_at": 0.0,
    "log": "[SYSTEM] Web site is online.\n[SYSTEM] Launch adapter is disabled until LAUNCH_ENABLED=1.\n",
    "exit_code": None,
}

HTML = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>短信通知后台</title><style>
:root{--bg:#101418;--panel:#171d23;--line:#2a333c;--text:#edf3f7;--muted:#9baab6;--accent:#4fb4ff;--ok:#59d68b;--bad:#ff6d87}*{box-sizing:border-box}body{margin:0;background:#101418;color:var(--text);font-family:Arial,"Microsoft YaHei UI",sans-serif}.wrap{max-width:780px;margin:0 auto;padding:20px}header{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;margin:14px 0 18px}h1{font-size:30px;margin:0}.sub{color:var(--muted);font-size:13px}.card{border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:16px;margin:12px 0}.status{display:flex;justify-content:space-between;color:var(--muted);font:700 14px Consolas,monospace}.on{color:var(--ok)}.off{color:var(--muted)}label{display:block;margin-bottom:8px;font-weight:700}input{width:100%;height:52px;border:1px solid #3a4853;border-radius:6px;background:#0c1116;color:var(--text);font:700 20px Consolas;text-align:center;outline:none}.row{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}button{height:48px;border:1px solid #40505f;border-radius:6px;background:#202a33;color:#fff;font-size:16px;font-weight:800}.primary{border-color:var(--accent);background:#15344f}.danger{border-color:var(--bad);background:#4b1823}.clear{width:100%;height:40px;margin-top:10px;font-size:14px}.hint{color:var(--muted);font-size:13px;line-height:1.6}.url{color:var(--accent);word-break:break-all}.log{height:44vh;min-height:280px;overflow:auto;background:#0c1116;border:1px solid #28333d;border-radius:6px;color:#b9f7ca;padding:12px;white-space:pre-wrap;font:13px/1.45 Consolas,"Microsoft YaHei UI",monospace}button:disabled{opacity:.45}@media(max-width:520px){header{display:block}h1{font-size:25px}.row{grid-template-columns:1fr}}
</style></head><body><div class="wrap"><header><div><h1>短信通知后台</h1><div class="sub">Web 控制台 | 单条触发 | 实时日志</div></div><div class="sub" id="mode">加载中</div></header><div class="card"><div class="status"><span>状态：<b id="st" class="off">STANDBY</b></span><span id="tm">00:00</span></div></div><div class="card"><label>手机号</label><input id="phone" inputmode="numeric" placeholder="请输入手机号" maxlength="15"><div class="row"><button id="start" class="primary">发送</button><button id="stop" class="danger">停止</button></div><button id="clear" class="clear">清空日志</button><p class="hint">上线后建议配置 HTTPS、登录密码、手机号白名单和服务商凭证。</p></div><div class="card"><b>实时日志</b><pre id="log" class="log"></pre></div><div class="card hint">访问地址：<div id="urls" class="url">加载中...</div></div></div><script>
const $=id=>document.getElementById(id);let started=null;function fmt(s){s=Math.max(0,Math.floor(s));return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')}async function api(p,o={}){let r=await fetch(p,{headers:{'Content-Type':'application/json'},...o});let j=await r.json();if(!r.ok||j.ok===false)throw new Error(j.error||'请求失败');return j}async function refresh(){try{let s=await api('/api/status');started=s.started_at;$('mode').textContent=s.launch_enabled?'adapter enabled':'adapter disabled';$('st').textContent=s.running?'RUNNING':'STANDBY';$('st').className=s.running?'on':'off';$('start').disabled=s.running;$('stop').disabled=!s.running;$('log').textContent=s.log||'';$('log').scrollTop=$('log').scrollHeight}catch(e){$('st').textContent='OFFLINE'}}async function info(){let i=await api('/api/info');$('urls').innerHTML=i.urls.join('<br>')} $('start').onclick=async()=>{try{await api('/api/start',{method:'POST',body:JSON.stringify({phone:$('phone').value})});refresh()}catch(e){alert(e.message)}};$('stop').onclick=async()=>{try{await api('/api/stop',{method:'POST',body:'{}'});refresh()}catch(e){alert(e.message)}};$('clear').onclick=async()=>{await api('/api/clear',{method:'POST',body:'{}'});refresh()};setInterval(()=>{$('tm').textContent=started?fmt(Date.now()/1000-started):'00:00'},500);setInterval(refresh,1000);info();refresh();
</script></body></html>"""


def add_log(line: str) -> None:
    with LOCK:
        STATE["log"] += line
        STATE["log"] = STATE["log"][-100000:]


def valid_phone(phone: str) -> str | None:
    phone = re.sub(r"\s+", "", phone or "")
    if not re.fullmatch(r"\d{7,15}", phone):
        return None
    return phone


def send_sms(phone: str) -> None:
    """Provider adapter.

    Keep website deployment stable here. Later, connect a legitimate SMS vendor
    SDK/API in this function and read its credentials from environment variables.
    """
    if not LAUNCH_ENABLED:
        time.sleep(0.4)
        add_log("[DRY-RUN] Launch adapter disabled. No SMS provider was called.\n")
        return
    raise RuntimeError("SMS provider adapter is not configured.")


def start(phone: str) -> tuple[bool, str]:
    phone = valid_phone(phone)
    if not phone:
        return False, "手机号格式不正确，请输入 7-15 位数字。"
    if PHONE_ALLOWLIST and phone not in PHONE_ALLOWLIST:
        return False, "该手机号不在 PHONE_ALLOWLIST 白名单内。"
    with LOCK:
        if STATE["running"]:
            return False, "已有任务在运行。"
        now = time.time()
        wait = RATE_LIMIT_SECONDS - (now - float(STATE["last_sent_at"] or 0))
        if wait > 0:
            return False, f"请求过快，请 {int(wait) + 1} 秒后再试。"
        STATE.update(running=True, phone=phone, started_at=now, exit_code=None, log=f"[START] {time.strftime('%H:%M:%S')} target: {phone}\n")

    def worker() -> None:
        code = 0
        try:
            send_sms(phone)
            add_log("[DONE] Request finished.\n")
        except Exception as exc:
            code = 1
            add_log(f"[ERROR] {exc}\n")
        finally:
            with LOCK:
                STATE["running"] = False
                STATE["last_sent_at"] = time.time()
                STATE["exit_code"] = code

    threading.Thread(target=worker, daemon=True).start()
    return True, "ok"


def stop() -> tuple[bool, str]:
    with LOCK:
        if not STATE["running"]:
            return True, "当前没有运行中任务。"
    return False, "当前适配器不支持中断正在执行的服务商请求。"


def local_urls() -> list[str]:
    if PUBLIC_URL:
        return [PUBLIC_URL]
    urls = [f"http://127.0.0.1:{PORT}/"]
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if not ip.startswith("127."):
            urls.append(f"http://{ip}:{PORT}/")
    except Exception:
        pass
    return urls


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def authed(self) -> bool:
        if not AUTH_PASSWORD:
            return True
        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False
        try:
            decoded = base64.b64decode(header[6:]).decode("utf-8")
        except Exception:
            return False
        expected = f"{AUTH_USER}:{AUTH_PASSWORD}"
        return hmac.compare_digest(decoded, expected)

    def require_auth(self) -> bool:
        if self.authed():
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="sms-site"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def send_json(self, data: dict, code: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def read_body(self) -> dict:
        size = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(size) if size else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/healthz":
            self.send_json({"ok": True})
            return
        if not self.require_auth():
            return
        if path == "/":
            raw = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        if path == "/api/status":
            with LOCK:
                self.send_json({"ok": True, **STATE, "launch_enabled": LAUNCH_ENABLED})
            return
        if path == "/api/info":
            self.send_json({"ok": True, "urls": local_urls()})
            return
        self.send_json({"ok": False, "error": "not found"}, 404)

    def do_POST(self) -> None:
        if not self.require_auth():
            return
        path = urlparse(self.path).path
        body = self.read_body()
        if path == "/api/start":
            ok, msg = start(str(body.get("phone") or ""))
            self.send_json({"ok": ok, "error": None if ok else msg}, 200 if ok else 400)
            return
        if path == "/api/stop":
            ok, msg = stop()
            self.send_json({"ok": ok, "error": None if ok else msg}, 200 if ok else 400)
            return
        if path == "/api/clear":
            with LOCK:
                STATE["log"] = "[SYSTEM] Log cleared.\n"
            self.send_json({"ok": True})
            return
        self.send_json({"ok": False, "error": "not found"}, 404)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("Listening on:", ", ".join(local_urls()), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
