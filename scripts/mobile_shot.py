"""Take a phone-size screenshot with Chrome DevTools emulation.

Usage:
    python scripts/mobile_shot.py http://127.0.0.1:8000/ shot.png [width] [height]

Windows Chrome cannot open a window narrower than 512 px, so the window is big
and the page is emulated at the requested viewport instead.
"""
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
PORT = 9222


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/"
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "mobile.png")
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 390
    height = int(sys.argv[4]) if len(sys.argv) > 4 else 844

    proc = subprocess.Popen(
        [CHROME, "--headless=new", "--disable-gpu", f"--remote-debugging-port={PORT}",
         "--user-data-dir=" + str(Path("data/_chrome_profile").resolve()), "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(40):
            try:
                pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                page = next(p for p in pages if p.get("type") == "page")
                ws_url = page["webSocketDebuggerUrl"]
                break
            except Exception:
                time.sleep(0.25)
        if not ws_url:
            raise SystemExit("Chrome debug port did not open")

        ws = websocket.create_connection(ws_url, timeout=30)
        counter = {"id": 0}

        def send(method, params=None):
            counter["id"] += 1
            msg_id = counter["id"]
            ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
            while True:
                reply = json.loads(ws.recv())
                if reply.get("id") == msg_id:
                    return reply.get("result", {})

        send("Emulation.setDeviceMetricsOverride",
             {"width": width, "height": height, "deviceScaleFactor": 2, "mobile": True})
        send("Page.enable")
        send("Page.navigate", {"url": url})
        time.sleep(3)
        size = send("Runtime.evaluate", {
            "expression": "JSON.stringify({w:innerWidth,sw:document.documentElement.scrollWidth})",
            "returnByValue": True})
        print("viewport:", size.get("result", {}).get("value"))
        shot = send("Page.captureScreenshot", {"format": "png"})
        out.write_bytes(base64.b64decode(shot["data"]))
        print("saved", out)
        ws.close()
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
