"""Runs the worker on :4322 (vite preview proxies /api there) and the Claude connector on :4323/mcp, in one process
so both share the warm collections, plus the web reminders (reminders.py). Locally: PYTHONPATH=src uv run python web-api/dev.py. On the server
(web-api/muisti.service) MUISTI_BIND puts both on the Docker bridge, where the Caddy in front reaches them."""
import os
import threading
from http.server import ThreadingHTTPServer

import uvicorn

from worker import handler
import reminders  # noqa: E402  after worker: it sets up muisti's paths

HOST = os.environ.get("MUISTI_BIND", "127.0.0.1")
threading.Thread(target=ThreadingHTTPServer((HOST, 4322), handler).serve_forever, daemon=True).start()
threading.Thread(target=reminders.loop, daemon=True).start()  # web push reminders (needs the keys, see reminders.py)
uvicorn.run("connector:app", host=HOST, port=4323)
