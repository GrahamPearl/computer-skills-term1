#!/usr/bin/env python3
"""Lab server: python server.py --serve 8080"""
import argparse, datetime as dt, functools, hmac, http.server, json, re, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROSTER = ROOT / "data" / "roster.json"
SUBS = ROOT / "submissions"
PUBLIC = re.compile(r"\.|index\.html|teacher-monitor\.html|css/[\w.-]+\.css|js/[\w./-]+\.js|data/(tasks|printers|vfs-seed)\.json")
LOCK = threading.Lock()


def load():
    return json.loads(ROSTER.read_text(encoding="utf-8"))


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


def strong(p):
    return len(p) >= 8 and all(re.search(r, p) for r in ("[A-Z]", "[a-z]", r"\d", "[^A-Za-z0-9]"))


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def reply(self, data, code=200):
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def teacher(self):
        want = load().get("teacher", {}).get("password", "")
        got = self.headers.get("X-Teacher-Password", "")
        return bool(want) and hmac.compare_digest(got.encode(), want.encode())

    def send_head(self):
        try:
            rel = Path(self.translate_path(self.path)).relative_to(ROOT).as_posix()
        except ValueError:
            rel = ""
        if not PUBLIC.fullmatch(rel):
            self.send_error(404)
            return None
        return super().send_head()

    def do_GET(self):
        route = self.path.split("?")[0]
        if route not in ("/api/roster", "/api/submissions"):
            return super().do_GET()
        if not self.teacher():
            return self.reply({"error": "Teacher sign-in required"}, 401)
        if route == "/api/roster":
            return self.reply(load())
        return self.reply([json.loads(p.read_text(encoding="utf-8")) for p in sorted(SUBS.glob("*.json"))])

    def do_POST(self):
        route = self.path.split("?")[0]
        try:
            size = int(self.headers.get("Content-Length", 0))
            assert 0 < size < 1_000_000
            data = json.loads(self.rfile.read(size))
            assert isinstance(data, dict)
        except Exception:
            return self.reply({"error": "Bad request"}, 400)
        with LOCK:
            if route == "/api/login":
                return self.login(data)
            if route == "/api/submissions":
                no = str(data.get("adminNo", ""))
                if not any(s["adminNo"] == no for s in load()["students"]) or not re.fullmatch(r"\d{5}", no):
                    return self.reply({"error": "Unknown learner"}, 400)
                SUBS.mkdir(exist_ok=True)
                save(SUBS / f"{no}.json", data)
                return self.reply({"ok": True}, 201)
            if route == "/api/roster":
                if not self.teacher():
                    return self.reply({"error": "Teacher sign-in required"}, 401)
                if not isinstance(data.get("students"), list):
                    return self.reply({"error": "Bad roster"}, 400)
                old = {s["adminNo"]: s for s in load()["students"]}
                for s in data["students"]:
                    prev = old.get(s.get("adminNo"))
                    # keep a learner's newer password over a stale dashboard copy
                    if prev and (prev.get("passwordUpdatedAt") or "") > (s.get("passwordUpdatedAt") or ""):
                        for k in ("password", "mustResetPassword", "passwordUpdatedAt"):
                            s[k] = prev.get(k)
                save(ROSTER, data)
                return self.reply({"ok": True})
        return self.reply({"error": "Not found"}, 404)

    def login(self, d):
        roster = load()
        st = next((s for s in roster["students"] if s["adminNo"] == str(d.get("adminNo"))), None)
        pwd, new = str(d.get("password", "")), str(d.get("newPassword", ""))
        if not st or st.get("password") != pwd:
            return self.reply({"error": "Wrong Admin No or password."}, 401)
        if st.get("mustResetPassword") or pwd == "password":
            if not new:
                return self.reply({"mustReset": True})
            if not strong(new):
                return self.reply({"error": "New password does not meet the rules."}, 400)
            st.update(password=new, mustResetPassword=False, passwordUpdatedAt=dt.datetime.now(dt.timezone.utc).isoformat())
            save(ROSTER, roster)
        keys = ("adminNo", "fullName", "className", "assignedPc")
        return self.reply({"ok": True, "student": {k: st.get(k, "") for k in keys}})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", type=int, default=8080, metavar="PORT")
    port = ap.parse_args().serve
    handler = functools.partial(Handler, directory=str(ROOT))
    print(f"Serving on http://localhost:{port}/  (teacher: /teacher-monitor.html)")
    http.server.ThreadingHTTPServer(("0.0.0.0", port), handler).serve_forever()
