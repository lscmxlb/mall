#!/usr/bin/env python3
"""Capture full-page PNGs of the deployed admin SPA via headless Chrome + CDP.

Why this exists: the Qoder in-app browser surface is not always visible, so its
screenshot tool refuses to run (NATIVE_BROWSER_VIEWPORT_UNAVAILABLE).  Chrome's
CDP works headless, and the admin SPA authenticates with the Django ``sessionid``
cookie (apiClient.ts uses ``xhr.withCredentials``), so a real login through the
app's own /admin/login form gives every later navigation an authenticated
session -- no localStorage guessing needed.

Usage:
    /path/to/back/.venv/bin/python shoot_pages.py \
        --base https://dev-mall.top66.net \
        --username admin --password '...' \
        --out-dir screenshots /products /orders /payables

URLs are router paths (no /admin prefix); the script adds the basename.
Each page waits until antd's spinner is gone and a table/empty-state is present,
so the PNG shows rendered data instead of a loading spinner.
"""
import argparse
import base64
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
_js_id = [1]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Tab:
    """Minimal CDP client over a single page target."""

    def __init__(self, ws_url):
        import websocket
        self.ws = websocket.create_connection(ws_url, timeout=120)

    def call(self, method, **params):
        _js_id[0] += 1
        mid = _js_id[0]
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expression):
        # async IIFE：脚本里可以直接写 return / await
        out = self.call("Runtime.evaluate", expression=f"(async () => {{ {expression} }})()",
                        returnByValue=True, awaitPromise=True)
        res = out.get("result", {})
        if out.get("exceptionDetails"):
            raise RuntimeError(out["exceptionDetails"]["text"])
        return res.get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def wait_devtools(port, timeout=40):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2).read()
            return True
        except Exception:
            time.sleep(0.5)
    return False


def new_tab(port, url):
    # 新版 Chrome 的 /json/new 只接受 PUT
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?{urllib.parse.quote(url, safe='')}", method="PUT")
    urllib.request.urlopen(req, timeout=15).read()
    time.sleep(1.5)
    tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=10).read())
    page = [t for t in tabs if t.get("type") == "page"]
    if not page:
        raise RuntimeError("no page target")
    return Tab(page[0]["webSocketDebuggerUrl"])


LOGIN_JS = """
const set = (el, v) => {
  const proto = Object.getPrototypeOf(el);
  const d = Object.getOwnPropertyDescriptor(proto, 'value');
  d.set.call(el, v);
  el.dispatchEvent(new Event('input', {bubbles: true}));
};
const inputs = [...document.querySelectorAll('input')];
const u = inputs.find(i => i.type === 'text' || i.name?.includes('user') || i.name?.includes('account'));
const p = inputs.find(i => i.type === 'password');
if (!u || !p) return JSON.stringify({error: 'login form not ready', inputs: inputs.length});
set(u, %s); set(p, %s);
await new Promise(r => setTimeout(r, 300));
const btn = [...document.querySelectorAll('button')].find(b => /登录|登 录|Login|Sign/.test(b.innerText));
if (!btn) return JSON.stringify({error: 'submit button not found'});
btn.click();
return JSON.stringify({clicked: true});
"""

# 等到：转圈消失 且 出现「真实数据行」（不是 antd 的 No data 占位行）
# 注意 `.ant-empty` 不能当就绪信号：像 /finance/ledger 这种「余额表 + 明细表」双表页，
# 明细表在余额表还在取数时就已经渲染出空状态了，按 .ant-empty 判就绪会提前出图，
# 截到整页 No data 的假象（曾据此误判总账查询是缺陷）。
SETTLE_JS = """
const deadline = Date.now() + %d;
const realRows = () => document.querySelectorAll(
  '.ant-table-tbody tr:not(.ant-table-placeholder)').length;
while (Date.now() < deadline) {
  const spin = document.querySelector('.ant-spin-dot, .ant-skeleton');
  if (!spin && realRows() > 0) break;
  await new Promise(r => setTimeout(r, 400));
}
// 再给异步取数一个收尾窗口，避免截到「刚出表头、数据还没回填」的中间帧
await new Promise(r => setTimeout(r, 2500));
return JSON.stringify({
  path: location.pathname,
  spin: !!document.querySelector('.ant-spin-dot'),
  rows: realRows(),
  cards: document.querySelectorAll('.ant-card').length,
  empty: !!document.querySelector('.ant-empty'),
  title: document.querySelector('h1,h2,h3,.ant-page-header-heading-title')?.innerText || document.title,
});
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://dev-mall.top66.net")
    ap.add_argument("--username", default="")
    ap.add_argument("--password", default="")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--window", default="1440,900")
    ap.add_argument("--wait", type=int, default=20000, help="per-page settle budget (ms)")
    ap.add_argument("--basename", default="/admin",
                    help="deployed SPA basename; use /h5 for the buyer H5 end")
    ap.add_argument("--no-login", action="store_true",
                    help="skip the login flow (public pages)")
    ap.add_argument("--prefix", default="")
    ap.add_argument("--login-path", default="/login",
                    help="SPA login route; use /platform/login for the platform console")
    ap.add_argument("paths", nargs="+", help="router paths without the /admin basename")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    port = free_port()
    profile = os.path.join(args.out_dir, "_chrome_profile")
    proc = subprocess.Popen(
        [CHROME, f"--remote-debugging-port={port}", f"--user-data-dir={profile}",
         "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         f"--window-size={args.window}", "--hide-scrollbars", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tab = None
    try:
        if not wait_devtools(port):
            sys.exit("devtools endpoint never came up")
        tab = new_tab(port, "about:blank")
        tab.call("Page.enable")
        tab.call("Runtime.enable")
        tab.call("Network.enable")

        # 1) 走应用自己的登录表单，拿到真实 sessionid cookie + RBAC localStorage
        #    2 核共享机上首屏 JS 要 10~20s，这里轮询等表单真正出现
        if not args.no_login:
            tab.call("Page.navigate", url=args.base + args.basename + args.login_path)
            deadline = time.time() + 90
            n = 0
            while time.time() < deadline:
                n = tab.js("return document.querySelectorAll('input').length") or 0
                if n >= 2:
                    break
                time.sleep(2)
            print("login inputs:", n)
            for _ in range(3):
                print("login form:", tab.js(LOGIN_JS % (json.dumps(args.username), json.dumps(args.password))))
                gone = time.time() + 25
                while time.time() < gone and "/login" in (tab.js("return location.pathname") or ""):
                    time.sleep(1)
                if "/login" not in (tab.js("return location.pathname") or ""):
                    break
                time.sleep(3)
            print("after login at", tab.js("return location.pathname"))

        # 2) 逐页导航并截图
        for path in args.paths:
            url = args.base + args.basename + path if path.startswith("/") else args.base + args.basename + "/" + path
            tab.call("Page.navigate", url=url)
            time.sleep(2.5)
            state = json.loads(tab.js(SETTLE_JS % args.wait))
            shot = tab.call("Page.captureScreenshot", format="png", captureBeyondViewport=True)
            name = path.strip("/").replace("/", "_") or "home"
            out = os.path.join(args.out_dir, f"{args.prefix}{name}.png")
            with open(out, "wb") as f:
                f.write(base64.b64decode(shot["data"]))
            print(f"saved {os.path.basename(out):<34} rows={state['rows']:<3} "
                  f"cards={state['cards']:<3} empty={state['empty']} spin={state['spin']} :: {state['title'][:28]}")
    finally:
        if tab:
            tab.close()
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
