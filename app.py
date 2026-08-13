# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import re
import threading
import time

import gradio as gr


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in ("", "0", "false", "no", "off")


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
    "log": "[SYSTEM] Hugging Face Gradio app is online.\n[SYSTEM] Launch adapter is disabled until LAUNCH_ENABLED=1.\n",
}


def valid_phone(phone: str) -> str | None:
    phone = re.sub(r"\s+", "", phone or "")
    if not re.fullmatch(r"\d{7,15}", phone):
        return None
    return phone


def add_log(line: str) -> None:
    with LOCK:
        STATE["log"] += line
        STATE["log"] = STATE["log"][-100000:]


def send_sms(phone: str) -> None:
    if not LAUNCH_ENABLED:
        time.sleep(0.4)
        add_log("[DRY-RUN] Launch adapter disabled. No SMS provider was called.\n")
        return
    raise RuntimeError("SMS provider adapter is not configured.")


def status_text() -> tuple[str, str]:
    with LOCK:
        status = "RUNNING" if STATE["running"] else "STANDBY"
        return status, STATE["log"]


def start(phone: str) -> tuple[str, str]:
    phone = valid_phone(phone)
    if not phone:
        return "STANDBY", "手机号格式不正确，请输入 7-15 位数字。\n" + STATE["log"]
    if not PHONE_ALLOWLIST:
        return "STANDBY", "请先配置 PHONE_ALLOWLIST，再进行测试。\n" + STATE["log"]
    if PHONE_ALLOWLIST and phone not in PHONE_ALLOWLIST:
        return "STANDBY", "该手机号不在 PHONE_ALLOWLIST 白名单内。\n" + STATE["log"]

    with LOCK:
        if STATE["running"]:
            return "RUNNING", "已有任务在运行。\n" + STATE["log"]
        now = time.time()
        wait = RATE_LIMIT_SECONDS - (now - float(STATE["last_sent_at"] or 0))
        if wait > 0:
            return "STANDBY", f"请求过快，请 {int(wait) + 1} 秒后再试。\n" + STATE["log"]
        STATE.update(running=True, phone=phone, started_at=now, log=f"[START] {time.strftime('%H:%M:%S')} target: {phone}\n")

    try:
        send_sms(phone)
        add_log("[DONE] Request finished.\n")
    except Exception as exc:
        add_log(f"[ERROR] {exc}\n")
    finally:
        with LOCK:
            STATE["running"] = False
            STATE["last_sent_at"] = time.time()
    return status_text()


def clear_log() -> tuple[str, str]:
    with LOCK:
        STATE["log"] = "[SYSTEM] Log cleared.\n"
    return status_text()


with gr.Blocks(title="SMS Notify Site") as demo:
    gr.Markdown("# SMS Notify Site")
    gr.Markdown("Web control panel | single request | dry-run by default")
    with gr.Row():
        phone = gr.Textbox(label="手机号", placeholder="请输入手机号", max_lines=1)
    with gr.Row():
        send_btn = gr.Button("发送", variant="primary")
        clear_btn = gr.Button("清空日志")
    status = gr.Textbox(label="状态", value="STANDBY", interactive=False)
    log = gr.Textbox(label="实时日志", value=STATE["log"], lines=18, interactive=False)

    send_btn.click(start, inputs=phone, outputs=[status, log])
    clear_btn.click(clear_log, outputs=[status, log])


if __name__ == "__main__":
    auth = (AUTH_USER, AUTH_PASSWORD) if AUTH_PASSWORD else None
    demo.launch(server_name="0.0.0.0", server_port=7860, auth=auth, inbrowser=False)
