"""Give the online copy (Render) a XiaoZhi identity of its own, so that it can offer calls with XiaoZhi.

    .venv/bin/python scripts/xiaozhi_online.py

Shows a six-digit code to type in at xiaozhi.me, waits for it, then puts XIAOZHI_DEVICE=... into .env.render and on the
clipboard, to paste into the environment variables of the online copy. It is a secret: whoever has it can call as this device.
To end it, remove the device at xiaozhi.me."""
import asyncio
import base64
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from amo.xiaozhi import CONSOLE, Device  # noqa: E402

ENV = ROOT / ".env.render"


async def main() -> None:
    d, shown, end = Device(ROOT / "data" / "xiaozhi-online.json"), "", time.time() + 1200
    while not await d.check():
        if (code := d.wait.get("code")) and code != shown:
            shown = code
            print(f"\n  {CONSOLE}  ->  add a device  ->  {code}\n\nWaiting for it...", flush=True)
        for _ in range(8):
            if await d.confirm():
                break
            await asyncio.sleep(3)
        if time.time() > end:
            sys.exit("No code was typed in for 20 minutes. Run this again.")
    who = {k: d.d[k] for k in ("mac", "client", "key", "serial")}
    line = "XIAOZHI_DEVICE=" + base64.b64encode(json.dumps(who).encode()).decode()
    old = ENV.read_text() if ENV.exists() else ""
    ENV.write_text(re.sub(r"(?m)^XIAOZHI_DEVICE=.*\n?", "", old).rstrip("\n") + ("\n" if old else "") + line + "\n")
    ENV.chmod(0o600)
    try:
        subprocess.run(["pbcopy"], input=line.encode(), check=True)
        print("Added. The line XIAOZHI_DEVICE=... is on the clipboard and in .env.render: paste it into Render.")
    except (OSError, subprocess.CalledProcessError):
        print("Added. The line XIAOZHI_DEVICE=... is in .env.render: paste it into Render.")


asyncio.run(main())
