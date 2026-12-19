"""OPTIONAL HTML mission-control UI (the official UI is the Streamlit app: `streamlit run app.py`).

Run:  python ui/server.py   (opens http://127.0.0.1:8050)

A tiny JSON API over src/ui_core.py (the same functions app.py uses) + the static page in ui/.
Standard library only (http.server): five endpoints need no framework.
"""
import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UI = Path(__file__).resolve().parent
sys.path.insert(0, str(UI.parent / "src"))

import ui_core   # noqa: E402
from config import load_params   # noqa: E402

PORT = 8050
STATIC = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "application/javascript")}
ROUTES = {"/api/instance": lambda _b: ui_core.instance_info(), "/api/plan": ui_core.run_plan,
          "/api/game": ui_core.run_game_trace, "/api/rival": ui_core.rival_nodes, "/api/llm": ui_core.run_llm}
LOCK = threading.Lock()          # one computation at a time: Contexts and their plan caches are shared


class Handler(BaseHTTPRequestHandler):
    """Static files for GET, JSON API for POST (and GET /api/instance)."""

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, default=list).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _api(self, path, body):
        try:
            with LOCK:
                self._send(200, ROUTES[path](body))
        except Exception as e:                  # show the real error in the UI instead of a silent failure
            self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ROUTES:
            return self._api(path, {})
        if path in STATIC:                      # whitelist only: no file-system paths from the URL
            name, ctype = STATIC[path]
            return self._send(200, (UI / name).read_bytes(), ctype)
        self._send(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in ROUTES:
            return self._send(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "body must be JSON"})
        self._api(path, body)

    def log_message(self, *args):               # keep the console quiet
        pass


if __name__ == "__main__":
    print(load_params()["stamp"])
    url = f"http://127.0.0.1:{PORT}"
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Optional HTML UI running at {url}  (Ctrl+C to stop). The official UI is: streamlit run app.py")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
