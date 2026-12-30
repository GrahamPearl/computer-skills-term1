#!/usr/bin/env python3
"""
TypeCraft LAN — Zero-Dependency School Typing Tutor Server
Run on the teacher's computer with:  python lan_server.py
Requires only Python 3 standard library (no pip install, no internet).
"""

import json
import os
import socket
import threading
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

PORT = 8080
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_FILE = os.path.join(BASE_DIR, "typing_tutor_offline.html")
DATA_FILE = os.path.join(BASE_DIR, "typecraft_data.json")

lock = threading.Lock()


def get_lan_ip():
    """Best-effort detection of this computer's LAN IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "forcedSession" not in data:
                    data["forcedSession"] = {"active": False}
                return data
        except Exception as e:
            print(f"[WARN] Could not read {DATA_FILE}: {e}")
    return None


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


class TypeCraftHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Keep console output clean and readable for teachers
        pass

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path

        if path in ("/", "/index.html", "/typing_tutor_offline.html"):
            if not os.path.exists(HTML_FILE):
                self._send_json({"error": "typing_tutor_offline.html not found next to lan_server.py"}, 404)
                return
            with open(HTML_FILE, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/api/state":
            with lock:
                data = load_data()
                server_now_ms = int(time.time() * 1000)
                if data is None:
                    self._send_json({"initialized": False, "serverNowMs": server_now_ms})
                else:
                    # Auto-deactivate expired forced session
                    fs = data.get("forcedSession", {"active": False})
                    if fs.get("active") and fs.get("endsAtMs", 0) <= server_now_ms:
                        fs["active"] = False
                        data["forcedSession"] = fs
                        save_data(data)
                    self._send_json({
                        "initialized": True,
                        "serverNowMs": server_now_ms,
                        "data": data,
                    })
            return

        if path == "/api/session":
            with lock:
                data = load_data() or {}
                server_now_ms = int(time.time() * 1000)
                fs = data.get("forcedSession", {"active": False})
                if fs.get("active") and fs.get("endsAtMs", 0) <= server_now_ms:
                    fs["active"] = False
                    data["forcedSession"] = fs
                    save_data(data)
                self._send_json({"serverNowMs": server_now_ms, "forcedSession": fs})
            return

        self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path

        try:
            body = self._read_json()
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        if path == "/api/sync":
            # Full state save from Teacher Portal (or initial seed)
            with lock:
                existing = load_data() or {}
                if "forcedSession" not in body and "forcedSession" in existing:
                    body["forcedSession"] = existing["forcedSession"]
                save_data(body)
            self._send_json({"ok": True, "serverNowMs": int(time.time() * 1000)})
            return

        if path == "/api/results":
            # Learner submits a single completed typing result
            record = body.get("result")
            if not record:
                self._send_json({"error": "Missing result"}, 400)
                return
            with lock:
                data = load_data()
                if data is None:
                    self._send_json({"error": "Server not initialized"}, 409)
                    return
                data.setdefault("results", []).insert(0, record)
                save_data(data)
            self._send_json({"ok": True, "id": record.get("id")})
            return

        if path == "/api/session/start":
            # Teacher starts a forced synchronized typing activity
            activity_id = body.get("activityId")
            duration_sec = int(body.get("durationSec", 60))
            target_class = body.get("targetClass", "ALL")
            lead_in_sec = int(body.get("leadInSec", 5))
            now_ms = int(time.time() * 1000)
            starts_at_ms = now_ms + (lead_in_sec * 1000)
            ends_at_ms = starts_at_ms + (duration_sec * 1000)

            with lock:
                data = load_data()
                if data is None:
                    self._send_json({"error": "Server not initialized"}, 409)
                    return
                activity = next((a for a in data.get("lessons", []) if a["id"] == activity_id), None)
                if not activity:
                    self._send_json({"error": "Activity not found"}, 404)
                    return
                fs = {
                    "id": f"fs-{now_ms}",
                    "active": True,
                    "activityId": activity_id,
                    "activityTitle": activity["title"],
                    "durationSec": duration_sec,
                    "targetClass": target_class,
                    "startsAtMs": starts_at_ms,
                    "endsAtMs": ends_at_ms,
                }
                data["forcedSession"] = fs
                save_data(data)
            self._send_json({"ok": True, "serverNowMs": now_ms, "forcedSession": fs})
            return

        if path == "/api/session/stop":
            with lock:
                data = load_data()
                if data is None:
                    self._send_json({"error": "Server not initialized"}, 409)
                    return
                data["forcedSession"] = {"active": False}
                save_data(data)
            self._send_json({"ok": True, "serverNowMs": int(time.time() * 1000)})
            return

        self._send_json({"error": "Not found"}, 404)


if __name__ == "__main__":
    lan_ip = get_lan_ip()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), TypeCraftHandler)
    print("=" * 62)
    print("  TypeCraft LAN — School Typing Tutor Central Server")
    print("=" * 62)
    print(f"  Teacher computer : http://localhost:{PORT}")
    print(f"  Learner computers: http://{lan_ip}:{PORT}")
    print(f"  Data stored in   : {DATA_FILE}")
    print("  Press Ctrl+C to stop the server.")
    print("=" * 62)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")