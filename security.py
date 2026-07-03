"""Private deployment security for English Notebook."""

from __future__ import annotations

import os
import secrets
import time
from collections import defaultdict

from flask import jsonify, redirect, request, session, url_for

APP_PASSWORD = os.environ.get("APP_PASSWORD", "").strip()
APP_SECRET_KEY = os.environ.get("APP_SECRET_KEY", "").strip()
COACH_RATE_LIMIT = int(os.environ.get("COACH_RATE_LIMIT_PER_MIN", "15"))
PUBLIC_PATHS = {"/health", "/login"}
_rate_buckets: dict[str, list[float]] = defaultdict(list)


def is_enabled() -> bool:
    return bool(APP_PASSWORD)


def init_app(app) -> None:
    secret = APP_SECRET_KEY or secrets.token_hex(32)
    app.config["SECRET_KEY"] = secret
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = os.environ.get("FLASK_SECURE_COOKIE", "1") == "1"

    @app.before_request
    def _require_login():
        if not is_enabled():
            return None
        path = request.path
        if path in PUBLIC_PATHS or path.startswith("/static/"):
            return None
        if session.get("authenticated"):
            return None
        if path.startswith("/api/"):
            return jsonify({"error": "Unauthorized"}), 401
        return redirect(url_for("login_page"))

    @app.after_request
    def _security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


def check_coach_rate_limit() -> str | None:
    if not is_enabled():
        return None
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    now = time.time()
    window = _rate_buckets[ip]
    _rate_buckets[ip] = [t for t in window if now - t < 60]
    if len(_rate_buckets[ip]) >= COACH_RATE_LIMIT:
        return "Too many requests. Please wait a minute."
    _rate_buckets[ip].append(now)
    return None


LOGIN_HTML = """<!DOCTYPE html>
<html lang="zh-Hant"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Login — English Notebook</title>
<style>
body{font-family:system-ui,sans-serif;background:#E9E7DF;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0}
.card{background:#FCFBF7;border:1px solid #DAD7CC;border-radius:12px;padding:28px;width:min(360px,92vw);box-shadow:0 8px 24px rgba(0,0,0,.06)}
h1{font-size:20px;margin:0 0 8px;color:#24251E}
p{font-size:13px;color:#75746A;margin:0 0 18px}
input{width:100%;padding:12px;border:1px solid #DAD7CC;border-radius:8px;font-size:16px;box-sizing:border-box}
button{margin-top:14px;width:100%;padding:12px;border:none;border-radius:8px;background:#2E7A55;color:#fff;font-size:15px;cursor:pointer}
.err{color:#BD4435;font-size:13px;margin-top:10px}
</style></head><body>
<div class="card">
  <h1>My English Notebook</h1>
  <p>私人網站，請輸入存取密碼</p>
  <form method="post">
    <input type="password" name="password" placeholder="Access password" autocomplete="current-password" required>
    <button type="submit">進入</button>
    {% if error %}<div class="err">{{ error }}</div>{% endif %}
  </form>
</div></body></html>"""