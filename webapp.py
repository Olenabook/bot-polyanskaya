"""Магічний застосунок (Telegram Mini App): маленький веб-сервер поруч із ботом.
Віддає webapp/index.html, дані /data.js (зібрані з texts.py) і картинки з images/.
Посилання на застосунок: Railway → Settings → Networking → «Generate Domain» (змінна RAILWAY_PUBLIC_DOMAIN
з'являється сама) або змінна WEBAPP_URL."""
import json
import logging
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import texts as T

log = logging.getLogger("webapp")
HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".mp4": "video/mp4"}


def url():
    u = os.environ.get("WEBAPP_URL", "").strip()
    if not u and os.environ.get("RAILWAY_PUBLIC_DOMAIN"):
        u = "https://" + os.environ["RAILWAY_PUBLIC_DOMAIN"].strip()
    if not u:
        u = getattr(T, "APP_URL", "")  # запасна адреса з texts.py
    return u.rstrip("/") + "/" if u.startswith("https://") else ""


def data_js(bot_username):
    prods = {}
    for k, (name, desc) in T.PRODUCTS.items():
        m = re.search(r"·\s*(.+)$", name)
        desc = re.sub(r"\n*\s*Щоб (замовити|записатися)[^\n]*$", "", desc).strip()
        desc = re.sub(r"^<b>[^<]*</b>\n+", "", desc).replace("<blockquote expandable>", "<blockquote>")
        prods[k] = {"title": re.sub(r"\s*·.*$", "", name), "price": m.group(1).strip() if m else "",
                    "desc": desc, "photo": T.PRODUCT_PHOTOS.get(k, "")}
    groups = getattr(T, "PRODUCT_GROUPS", {})
    order = [x for k in getattr(T, "PRODUCTS_MENU", list(T.PRODUCTS)) for x in (groups[k][2] if k in groups else [k])]
    data = dict(T.APP, bot=bot_username, products=prods, all=order)
    return ("window.APP=" + json.dumps(data, ensure_ascii=False) + ";").encode()


def start(bot_username):
    port = int(os.environ.get("PORT", "") or (8080 if os.environ.get("RAILWAY_ENVIRONMENT") else 0))
    if not port:
        log.info("PORT не задано: застосунок не запускаю")
        return
    js = data_js(bot_username)

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/", "/index.html"):
                return self.file(os.path.join(HERE, "webapp", "index.html"), "text/html; charset=utf-8")
            if path == "/data.js":
                return self.send(js, "application/javascript; charset=utf-8")
            if path.startswith("/images/"):
                f = os.path.realpath(os.path.join(HERE, path.lstrip("/")))
                if f.startswith(os.path.join(HERE, "images") + os.sep) and os.path.isfile(f):
                    return self.file(f, TYPES.get(os.path.splitext(f)[1].lower(), "application/octet-stream"), 86400)
            self.send(b"not found", "text/plain", code=404)

        def file(self, f, ctype, cache=60):
            with open(f, "rb") as fh:
                self.send(fh.read(), ctype, cache=cache)

        def send(self, body, ctype, code=200, cache=60):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", f"public, max-age={cache}")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("0.0.0.0", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log.info("Застосунок працює на порту %s", port)
