"""The door of an online copy (AMO_ONLINE=1): one shared password in front of everything.

Whoever gets in can spend the owner's API credit and read the saved conversations, so an online
copy refuses to start without a password, unless AMO_OPEN=1 says that this is intended. On your own computer none of this is active."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import time
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qs

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse

COOKIE, DAYS, SHORTEST = "amo_pass", 30, 12

PAGE = """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Amo</title><style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f6f1e7;color:#4b4339;font:16px/1.6 system-ui,"PingFang SC",sans-serif}
form{width:min(300px,80vw);display:grid;gap:14px;text-align:center}h1{margin:0;font-weight:500}
input,button{font:inherit;padding:12px 16px;border-radius:24px;border:1px solid #d9cfbe;background:#fff;color:inherit}
button{background:#4b4339;color:#fff;border:0}p{margin:0;min-height:1.6em;color:#a8553f}</style>
<form method="post" action="/login"><h1>Amo</h1><label for="p">请输入密码 · Password</label>
<input id="p" name="password" type="password" autocomplete="current-password" required autofocus><button>进入</button><p role="alert">%s</p></form></html>"""


class Gate:
    def __init__(self, app, password: str):
        if len(password) < SHORTEST:
            raise RuntimeError(f"AMO_ONLINE=1 needs AMO_PASSWORD with at least {SHORTEST} characters")
        self.app = app
        self.password = password.encode()
        self.key = hashlib.sha256(b"amo-cookie:" + self.password).digest()  # a new password signs everyone out

    def _sign(self, until: str) -> str:
        return hmac.new(self.key, until.encode(), hashlib.sha256).hexdigest()

    def _known(self, scope) -> bool:
        cookies = SimpleCookie()
        try:
            for name, value in scope["headers"]:
                if name == b"cookie":
                    cookies.load(value.decode("latin-1"))
        except CookieError:
            return False
        until, _, mark = (cookies[COOKIE].value if COOKIE in cookies else "").partition(".")
        return (until.isascii() and until.isdigit() and hmac.compare_digest(mark.encode(), self._sign(until).encode())
                and int(until) > time.time())

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan" or self._known(scope):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            await receive()
            return await send({"type": "websocket.close", "code": 1008})
        await (await self._answer(Request(scope, receive)))(scope, receive, send)

    async def _answer(self, request: Request):
        path = request.url.path
        if path == "/healthz":
            return PlainTextResponse("ok")
        if path == "/login" and request.method == "POST":
            body = b""
            async for part in request.stream():
                body += part
                if len(body) > 2000:
                    return PlainTextResponse("too long", 413)
            given = parse_qs(body.decode("utf-8", "replace")).get("password", [""])[0]
            if not hmac.compare_digest(given.encode(), self.password):
                await asyncio.sleep(1)
                return HTMLResponse(PAGE % "密码不对，再试一次", 401)
            until = str(int(time.time()) + DAYS * 86400)
            answer = RedirectResponse("/", 303)
            answer.set_cookie(COOKIE, f"{until}.{self._sign(until)}", max_age=DAYS * 86400, httponly=True, secure=True, samesite="lax")
            return answer
        if path.startswith("/api/"):
            return JSONResponse({"detail": "请重新登录"}, 401)
        return HTMLResponse(PAGE % "", 200 if path in ("/", "/login") else 401, headers={"Cache-Control": "no-store"})
