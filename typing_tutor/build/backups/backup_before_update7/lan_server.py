#!/usr/bin/env python3
"""
TypeCraft LAN — Zero-Dependency School Typing Tutor Server (Modular Edition)
Run on the teacher's computer with:  python lan_server.py
Requires only Python 3 standard library (no pip install, no internet).
"""

import json
import mimetypes
import os
import socket
import threading
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, unquote

PORT = 8080
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
AVATARS_DIR = os.path.join(BASE_DIR, "avatars")
WALLPAPERS_DIR = os.path.join(BASE_DIR, "wallpapers")
DATA_FILE = os.path.join(DATA_DIR, "typecraft_data.json")
HISTORY_FILE = os.path.join(DATA_DIR, "typecraft_history.json")
RETENTION_MS = 365 * 24 * 60 * 60 * 1000  # 12 months
LEGACY_DATA_FILE = os.path.join(BASE_DIR, "typecraft_data.json")

lock = threading.Lock()

# In-memory real-time presence & battle state (resets cleanly on server restart)
online_learners = {}   # studentId -> {id, name, adminNo, className, avatar, lastSeenMs, status}
active_battles = {}    # battleId -> {id, activityId, activityTitle, text, durationSec, status, p1, p2, startsAtMs, endsAtMs, ...}

ALLOWED_AVATAR_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}
STATIC_ALLOWED_PREFIXES = ("/css/", "/js/", "/icons/", "/images/", "/avatars/", "/wallpapers/")


def ensure_directories():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(AVATARS_DIR, exist_ok=True)
    os.makedirs(WALLPAPERS_DIR, exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "css"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "js"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "icons"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "images"), exist_ok=True)

    # Migrate legacy data file if present
    if not os.path.exists(DATA_FILE) and os.path.exists(LEGACY_DATA_FILE):
        try:
            with open(LEGACY_DATA_FILE, "r", encoding="utf-8") as src:
                content = src.read()
            with open(DATA_FILE, "w", encoding="utf-8") as dst:
                dst.write(content)
        except Exception as e:
            print(f"[WARN] Could not migrate legacy data file: {e}")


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


def list_avatars():
    """Scan the teacher-updatable avatars/ folder for image files."""
    if not os.path.isdir(AVATARS_DIR):
        return []
    files = []
    for name in sorted(os.listdir(AVATARS_DIR)):
        ext = os.path.splitext(name)[1].lower()
        if ext in ALLOWED_AVATAR_EXTS and os.path.isfile(os.path.join(AVATARS_DIR, name)):
            files.append({
                "filename": name,
                "url": f"/avatars/{name}",
                "label": os.path.splitext(name)[0].replace("_", " ").replace("-", " ").title()
            })
    return files



def list_wallpapers():
    """Scan the wallpapers/ folder for background theme images."""
    if not os.path.isdir(WALLPAPERS_DIR):
        return []
    files = []
    for name in sorted(os.listdir(WALLPAPERS_DIR)):
        ext = os.path.splitext(name)[1].lower()
        if ext in ALLOWED_AVATAR_EXTS and os.path.isfile(os.path.join(WALLPAPERS_DIR, name)):
            files.append({
                "filename": name,
                "url": f"/wallpapers/{name}",
                "label": os.path.splitext(name)[0].replace("_", " ").replace("-", " ").title()
            })
    return files



def prune_history_12m(records):
    """Retain only history records from the last 12 months."""
    cutoff_ms = int(time.time() * 1000) - RETENTION_MS
    kept = []
    for r in records:
        ts = r.get("recordedAtMs")
        if ts is None:
            kept.append(r)
        elif int(ts) >= cutoff_ms:
            kept.append(r)
    return kept


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                records = json.load(f)
                if isinstance(records, list):
                    pruned = prune_history_12m(records)
                    if len(pruned) != len(records):
                        save_history(pruned)
                    return pruned
        except Exception as e:
            print(f"[WARN] Could not read {HISTORY_FILE}: {e}")
    return []


def save_history(records):
    pruned = prune_history_12m(records)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(pruned, f, indent=2, ensure_ascii=False)
    return pruned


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


def prune_presence(now_ms):
    stale = [sid for sid, info in online_learners.items() if now_ms - info.get("lastSeenMs", 0) > 12000]
    for sid in stale:
        del online_learners[sid]


class TypeCraftHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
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

    def _send_file(self, full_path):
        if not os.path.isfile(full_path):
            self._send_json({"error": "File not found"}, 404)
            return
        mime, _ = mimetypes.guess_type(full_path)
        if not mime:
            mime = "application/octet-stream"
        if mime.startswith("text/") or mime in ("application/javascript", "application/json", "image/svg+xml"):
            mime += "; charset=utf-8"
        with open(full_path, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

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
        path = unquote(urlparse(self.path).path)

        # Serve main entry HTML (supports modular index.html or fallback single-file)
        if path in ("/", "/index.html"):
            index_path = os.path.join(BASE_DIR, "index.html")
            if os.path.isfile(index_path):
                self._send_file(index_path)
                return
            legacy_html = os.path.join(BASE_DIR, "typing_tutor_offline.html")
            self._send_file(legacy_html)
            return

        if path == "/typing_tutor_offline.html":
            self._send_file(os.path.join(BASE_DIR, "typing_tutor_offline.html"))
            return

        # Serve modular static assets safely
        if any(path.startswith(prefix) for prefix in STATIC_ALLOWED_PREFIXES):
            rel = path.lstrip("/")
            full_path = os.path.normpath(os.path.join(BASE_DIR, rel))
            if not full_path.startswith(BASE_DIR):
                self._send_json({"error": "Forbidden"}, 403)
                return
            self._send_file(full_path)
            return

        
        # API: Wallpapers list
        if path == "/api/wallpapers":
            self._send_json({"wallpapers": list_wallpapers()})
            return

        
        # API: Full Class History (12-month retention)
        if path == "/api/history":
            with lock:
                records = load_history()
                self._send_json({"history": records, "count": len(records)})
            return

        # API: Avatars list
        if path == "/api/avatars":
            self._send_json({"avatars": list_avatars()})
            return

        # API: Full application state
        if path == "/api/state":
            with lock:
                data = load_data()
                server_now_ms = int(time.time() * 1000)
                if data is None:
                    self._send_json({
                        "initialized": False,
                        "serverNowMs": server_now_ms,
                        "avatars": list_avatars()
                    })
                else:
                    fs = data.get("forcedSession", {"active": False})
                    if fs.get("active") and fs.get("endsAtMs", 0) <= server_now_ms:
                        fs["active"] = False
                        data["forcedSession"] = fs
                        save_data(data)
                    self._send_json({
                        "initialized": True,
                        "serverNowMs": server_now_ms,
                        "data": data,
                        "avatars": list_avatars()
                    })
            return

        # API: Forced session poll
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

        # API: Online learners & active battles for Battle Mode
        if path == "/api/battle/lobby":
            with lock:
                now_ms = int(time.time() * 1000)
                prune_presence(now_ms)
                battles_list = list(active_battles.values())
                self._send_json({
                    "serverNowMs": now_ms,
                    "online": list(online_learners.values()),
                    "battles": battles_list
                })
            return

        self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        try:
            body = self._read_json()
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        if path == "/api/sync":
            with lock:
                existing = load_data() or {}
                if "forcedSession" not in body and "forcedSession" in existing:
                    body["forcedSession"] = existing["forcedSession"]
                save_data(body)
            self._send_json({"ok": True, "serverNowMs": int(time.time() * 1000)})
            return

        
        # API: Import full class history (merges by id, applies 12-month retention)
        if path == "/api/history/import":
            incoming = body.get("history", [])
            if not isinstance(incoming, list):
                self._send_json({"error": "Invalid history format"}, 400)
                return
            with lock:
                existing = load_history()
                by_id = {r.get("id"): r for r in existing if r.get("id")}
                for r in incoming:
                    rid = r.get("id") or f"imp-{int(time.time()*1000)}-{len(by_id)}"
                    r["id"] = rid
                    r.setdefault("recordedAtMs", int(time.time() * 1000))
                    by_id[rid] = r
                merged = sorted(by_id.values(), key=lambda x: x.get("recordedAtMs", 0), reverse=True)
                saved = save_history(merged)
            self._send_json({"ok": True, "count": len(saved)})
            return

        # API: Clear all class history (requires confirmation text)
        if path == "/api/history/clear":
            if body.get("confirmText") != "CLEAR HISTORY":
                self._send_json({"error": "Confirmation text must be CLEAR HISTORY"}, 400)
                return
            with lock:
                save_history([])
                data = load_data()
                if data is not None:
                    data["results"] = []
                    save_data(data)
            self._send_json({"ok": True})
            return

        if path == "/api/results":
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
                record.setdefault("recordedAtMs", int(time.time() * 1000))
                hist = load_history()
                hist.insert(0, record)
                save_history(hist)
            self._send_json({"ok": True, "id": record.get("id")})
            return

        if path == "/api/session/start":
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

        # API: Presence heartbeat
        if path == "/api/presence":
            student = body.get("student")
            if not student or not student.get("id"):
                self._send_json({"error": "Missing student"}, 400)
                return
            with lock:
                now_ms = int(time.time() * 1000)
                prune_presence(now_ms)
                online_learners[student["id"]] = {
                    "id": student["id"],
                    "name": student.get("name", "Learner"),
                    "adminNo": student.get("adminNo", ""),
                    "className": student.get("className", ""),
                    "avatar": student.get("avatar", ""),
                    "status": body.get("status", "idle"),
                    "lastSeenMs": now_ms
                }
            self._send_json({"ok": True, "serverNowMs": now_ms})
            return

        # API: Battle Mode — Create Challenge
        if path == "/api/battle/challenge":
            challenger = body.get("challenger")
            opponent_id = body.get("opponentId")
            activity_id = body.get("activityId")
            duration_sec = int(body.get("durationSec", 60))
            if not challenger or not opponent_id or not activity_id:
                self._send_json({"error": "Missing battle parameters"}, 400)
                return
            with lock:
                now_ms = int(time.time() * 1000)
                data = load_data() or {}
                activity = next((a for a in data.get("lessons", []) if a["id"] == activity_id), None)
                opponent = online_learners.get(opponent_id)
                if not activity:
                    self._send_json({"error": "Activity not found"}, 404)
                    return
                if not opponent:
                    self._send_json({"error": "Opponent is not online"}, 404)
                    return
                battle_id = f"bat-{now_ms}"
                battle = {
                    "id": battle_id,
                    "status": "pending",  # pending -> active -> finished / declined
                    "activityId": activity_id,
                    "activityTitle": activity["title"],
                    "text": activity["text"],
                    "durationSec": duration_sec,
                    "startsAtMs": 0,
                    "endsAtMs": 0,
                    "createdAtMs": now_ms,
                    "p1": {
                        "id": challenger["id"],
                        "name": challenger["name"],
                        "adminNo": challenger.get("adminNo", ""),
                        "className": challenger.get("className", ""),
                        "avatar": challenger.get("avatar", ""),
                        "progress": 0,
                        "wpm": 0,
                        "accuracy": 100,
                        "errors": 0,
                        "score": 0,
                        "finished": False
                    },
                    "p2": {
                        "id": opponent["id"],
                        "name": opponent["name"],
                        "adminNo": opponent.get("adminNo", ""),
                        "className": opponent.get("className", ""),
                        "avatar": opponent.get("avatar", ""),
                        "progress": 0,
                        "wpm": 0,
                        "accuracy": 100,
                        "errors": 0,
                        "score": 0,
                        "finished": False
                    },
                    "winnerId": None
                }
                active_battles[battle_id] = battle
            self._send_json({"ok": True, "battle": battle})
            return

        # API: Battle Mode — Accept / Decline
        if path == "/api/battle/respond":
            battle_id = body.get("battleId")
            accept = bool(body.get("accept", False))
            with lock:
                battle = active_battles.get(battle_id)
                if not battle:
                    self._send_json({"error": "Battle not found"}, 404)
                    return
                now_ms = int(time.time() * 1000)
                if accept:
                    battle["status"] = "active"
                    battle["startsAtMs"] = now_ms + 4000
                    battle["endsAtMs"] = battle["startsAtMs"] + (battle["durationSec"] * 1000)
                else:
                    battle["status"] = "declined"
            self._send_json({"ok": True, "serverNowMs": int(time.time() * 1000), "battle": battle})
            return

        # API: Battle Mode — Live Progress Update
        if path == "/api/battle/progress":
            battle_id = body.get("battleId")
            student_id = body.get("studentId")
            with lock:
                battle = active_battles.get(battle_id)
                if not battle:
                    self._send_json({"error": "Battle not found"}, 404)
                    return
                now_ms = int(time.time() * 1000)
                player = battle["p1"] if battle["p1"]["id"] == student_id else (battle["p2"] if battle["p2"]["id"] == student_id else None)
                if not player:
                    self._send_json({"error": "Player not in battle"}, 403)
                    return

                wpm = int(body.get("wpm", 0))
                accuracy = int(body.get("accuracy", 100))
                errors = int(body.get("errors", 0))
                progress = float(body.get("progress", 0))
                finished = bool(body.get("finished", False))

                player["wpm"] = wpm
                player["accuracy"] = accuracy
                player["errors"] = errors
                player["progress"] = min(100.0, max(0.0, progress))
                # Balanced battle score formula: rewards speed × accuracy²
                player["score"] = int(round(wpm * (accuracy / 100.0) * (accuracy / 100.0) * 10))
                if finished:
                    player["finished"] = True

                if battle["status"] == "active" and (
                    (battle["p1"]["finished"] and battle["p2"]["finished"]) or
                    (battle["endsAtMs"] and now_ms >= battle["endsAtMs"])
                ):
                    battle["status"] = "finished"
                    s1 = battle["p1"]["score"]
                    s2 = battle["p2"]["score"]
                    if s1 > s2:
                        battle["winnerId"] = battle["p1"]["id"]
                    elif s2 > s1:
                        battle["winnerId"] = battle["p2"]["id"]
                    else:
                        battle["winnerId"] = "TIE"
            self._send_json({"ok": True, "serverNowMs": int(time.time() * 1000), "battle": battle})
            return

        self._send_json({"error": "Not found"}, 404)


if __name__ == "__main__":
    ensure_directories()
    lan_ip = get_lan_ip()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), TypeCraftHandler)
    print("=" * 66)
    print("  TypeCraft LAN — Modular School Typing Tutor Server")
    print("=" * 66)
    print(f"  Teacher computer : http://localhost:{PORT}")
    print(f"  Learner computers: http://{lan_ip}:{PORT}")
    print(f"  Avatars folder   : {AVATARS_DIR}")
    print(f"  Data stored in   : {DATA_FILE}")
    print("  Press Ctrl+C to stop the server.")
    print("=" * 66)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")

# === UPDATE6_ROUTES_START ===
def list_activity_packs(base_dir: Path) -> dict:
    packs_dir = base_dir / "packs"
    packs_dir.mkdir(parents=True, exist_ok=True)
    loaded = []
    for p in sorted(packs_dir.glob("*.json")):
        if p.name == "manifest.json":
            continue
        try:
            payload = json.loads(p.read_text(encoding="utf-8"))
            payload["_file"] = p.name
            loaded.append(payload)
        except Exception:
            continue
    return {"packs": loaded}

def archive_rollover_snapshot(base_dir: Path, payload: dict) -> Path:
    archives_dir = base_dir / "data" / "rollover_archives"
    archives_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = archives_dir / f"rollover_{stamp}.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out
# === UPDATE6_ROUTES_END ===
