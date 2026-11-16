#!/usr/bin/env python3
"""诊断辅助：登录后逐页导航，打印页面实际发出的 /api 请求（URL + 状态 + 响应字节）
以及关键 DOM 状态。用于区分「接口没数据」和「前端取数姿势不对」——单看截图分不出来。

用法：
    back/.venv/bin/python probe_requests.py --username admin --password '***' \
        /finance/ledger /stats
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shoot_pages import (  # noqa: E402
    CHROME, LOGIN_JS, SETTLE_JS, Tab, free_port, new_tab, wait_devtools,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://dev-mall.top66.net")
    ap.add_argument("--username", default="admin")
    ap.add_argument("--password", required=True)
    ap.add_argument("--basename", default="/admin")
    ap.add_argument("--login-path", default="/login")
    ap.add_argument("--wait", type=int, default=30000)
    ap.add_argument("--filter", default="/api/", help="只打印 URL 含此子串的请求")
    ap.add_argument("paths", nargs="+")
    args = ap.parse_args()

    out_dir = "/tmp/probe_profile"
    os.makedirs(out_dir, exist_ok=True)
    port = free_port()
    proc = subprocess.Popen(
        [CHROME, f"--remote-debugging-port={port}", f"--user-data-dir={out_dir}",
         "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         "--window-size=1440,900", "--hide-scrollbars", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tab = None
    responses = {}
    try:
        if not wait_devtools(port):
            sys.exit("devtools endpoint never came up")
        tab = new_tab(port, "about:blank")
        tab.call("Page.enable")
        tab.call("Runtime.enable")
        tab.call("Network.enable")

        # 累积 Network 事件：requestWillBeSent 记 requestId->url，响应事件补状态码
        def drain():
            while True:
                try:
                    tab.ws.settimeout(0)
                    try:
                        msg = json.loads(tab.ws.recv())
                    except Exception:
                        break
                finally:
                    tab.ws.settimeout(120)
                m = msg.get("method")
                p = msg.get("params") or {}
                if m == "Network.requestWillBeSent":
                    responses[p["requestId"]] = {"url": p["request"]["url"], "status": None}
                elif m == "Network.responseReceived":
                    r = responses.get(p["requestId"])
                    if r:
                        r["status"] = p["response"].get("status")
                        r["type"] = p["response"].get("mimeType")
                elif m == "Network.loadingFinished":
                    r = responses.get(p["requestId"])
                    if r:
                        r["bytes"] = p.get("encodedDataLength")

        # tab.call 会吞掉非当前 id 的事件，所以这里用底层 recv 循环前先手动读干净
        original_call = tab.call

        def call_keep(method, **params):
            # 先读干积压事件（call 内部会丢弃不匹配的），再执行
            drain()
            return original_call(method, **params)

        tab.call = call_keep

        tab.call("Page.navigate", url=args.base + args.basename + args.login_path)
        deadline = time.time() + 90
        while time.time() < deadline:
            if (tab.js("return document.querySelectorAll('input').length") or 0) >= 2:
                break
            time.sleep(2)
        tab.js(LOGIN_JS % (json.dumps(args.username), json.dumps(args.password)))
        gone = time.time() + 30
        while time.time() < gone and "/login" in (tab.js("return location.pathname") or ""):
            time.sleep(1)
        print("after login at", tab.js("return location.pathname"), flush=True)

        for path in args.paths:
            url = args.base + args.basename + path
            responses.clear()
            tab.call("Page.navigate", url=url)
            settle_deadline = time.time() + args.wait / 1000.0
            while time.time() < settle_deadline:
                drain()
                time.sleep(1.0)
            st = json.loads(tab.js(SETTLE_JS % args.wait))
            print(f"\n===== {path} =====")
            print("DOM:", json.dumps(st, ensure_ascii=False))
            for info in responses.values():
                if args.filter not in info["url"]:
                    continue
                print(f"  {info.get('status')} {info.get('bytes', '?')}B  {info['url']}")
        tab.call("Page.navigate", url="about:blank")
    finally:
        if tab:
            tab.close()
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
