#!/usr/bin/env python3
"""Put in win11-sim/ and run once: python update.py  (originals go to _backup/)."""
import json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if not (ROOT / "js/state.js").exists():
    ROOT = ROOT / "win11-sim"
BACKUP = ROOT / "_backup"
out = {}


def read(rel):
    return out[rel] if rel in out else (ROOT / rel).read_text(encoding="utf-8")


def fail(msg):
    sys.exit(msg + "  Nothing was changed.")


def sub(rel, old, new):
    s = read(rel)
    if old not in s:
        fail(f"{rel}: expected text not found: {old.strip()[:60]!r}.")
    out[rel] = s.replace(old, new, 1)


def between(rel, start, end, new):
    s = read(rel)
    a = s.find(start)
    b = s.find(end, a + 1)
    if a < 0 or b < 0:
        fail(f"{rel}: section not found: {start.strip()[:60]!r}.")
    out[rel] = s[:a] + new + s[b:]


# ---------------- full replacements ----------------
MAIN_JS = r'''import { mountWindows11LoginGate } from './auth.js';
import { loadState, saveState, resetState, getState, setStateUser } from './state.js';
import { openSecurityScreen, closeSecurityScreen } from './security-overlay.js';
import { openApp, renderShell, renderMissions } from './apps/utilities.js';

const loadJson = async (path) => (await fetch(path)).json();

async function boot() {
  const [tasksConfig, printersConfig, vfsSeed] = await Promise.all(
    ['tasks', 'printers', 'vfs-seed'].map((n) => loadJson(`./data/${n}.json`))
  );

  mountWindows11LoginGate((session) => {
    setStateUser(session.adminNo);
    loadState(vfsSeed);
    getState().studentSession = session;
    window.__SIM__ = { tasksConfig, printersConfig, openApp, resetState, getState, session };
    renderShell(tasksConfig, printersConfig);
    renderMissions(tasksConfig);
    saveState();

    window.addEventListener('keydown', (e) => {
      if ((e.ctrlKey && e.altKey && (e.key === 'Delete' || e.key === 'End')) || (e.altKey && e.shiftKey && e.key === 'Delete')) {
        e.preventDefault();
        openSecurityScreen(tasksConfig);
      } else if (e.ctrlKey && e.shiftKey && e.key === 'Escape') {
        e.preventDefault();
        openApp('taskmgr', { tasksConfig });
      } else if (e.key === 'Escape') {
        closeSecurityScreen();
      }
    });
  });
}

boot();
'''

AUTH_JS = r'''const SESSION_KEY = 'win11_sim_active_session_v3';

export function getActiveSession() {
  try { return JSON.parse(sessionStorage.getItem(SESSION_KEY) || 'null'); } catch { return null; }
}

export function clearActiveSession() {
  sessionStorage.removeItem(SESSION_KEY);
}

export function mountWindows11LoginGate(onReady) {
  const existing = getActiveSession();
  if (existing?.adminNo) return onReady(existing);

  const field = 'padding:10px;border-radius:8px;border:1px solid #475569;background:#020617;color:#fff;';
  const overlay = document.createElement('div');
  overlay.style.cssText = 'position:fixed;inset:0;z-index:100000;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#f8fafc;';
  overlay.innerHTML = `
    <form style="width:min(400px,92vw);display:flex;flex-direction:column;gap:10px;font-size:13px;">
      <div style="font-size:20px;font-weight:600;">Windows 11 Sign-In</div>
      <input name="adminNo" pattern="[0-9]{5}" maxlength="5" required placeholder="5-digit Admin No" style="${field}" />
      <input name="password" type="password" required placeholder="Password" style="${field}" />
      <input name="workstation" required placeholder="PC name, e.g. LAB-PC-01" style="${field}" />
      <div data-reset style="display:none;flex-direction:column;gap:10px;">
        <div>New password needed: 8+ characters with upper case, lower case, a number and a symbol.</div>
        <input name="newPassword" type="password" placeholder="New password" style="${field}" />
        <input name="confirm" type="password" placeholder="Confirm new password" style="${field}" />
      </div>
      <div data-msg style="color:#fca5a5;min-height:18px;"></div>
      <button type="submit" style="padding:10px;border:0;border-radius:8px;background:#0067c0;color:#fff;">Sign in</button>
      <a href="./teacher-monitor.html" style="color:#93c5fd;">Teacher dashboard</a>
    </form>`;
  document.body.appendChild(overlay);

  const form = overlay.querySelector('form');
  form.elements.workstation.value = localStorage.getItem('win11_sim_pc') || '';
  const say = (t) => { overlay.querySelector('[data-msg]').textContent = t; };

  form.onsubmit = async (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(form));
    if (d.newPassword !== d.confirm) return say('Passwords do not match.');
    let res;
    try {
      res = await (await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(d)
      })).json();
    } catch {
      return say('Cannot reach the lab server. Start it with start.bat.');
    }
    if (res.mustReset) {
      overlay.querySelector('[data-reset]').style.display = 'flex';
      return say('Choose a new password.');
    }
    if (!res.ok) return say(res.error || 'Sign-in failed.');
    const workstation = d.workstation.trim().toUpperCase();
    localStorage.setItem('win11_sim_pc', workstation);
    const session = { ...res.student, role: 'learner', workstation, loginAt: new Date().toISOString() };
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
    overlay.remove();
    onReady(session);
  };
}
'''

CMD_JS = r'''import { getState, saveState } from './state.js';
import { getFolderChildren, isDriveAvailable } from './vfs.js';
import { openApp } from './apps/utilities.js';

export function renderCmdLab(win, body) {
  win.opts.cwd = win.opts.cwd || ['C:', 'Users', 'Learner', 'Documents'];
  const label = () => (win.opts.cwd.length > 1 ? win.opts.cwd.join('\\') : `${win.opts.cwd[0]}\\`) + '>';

  body.innerHTML = `
    <div style="background:#0c0c0c;color:#e5e7eb;font-family:Consolas,monospace;font-size:12px;padding:12px;height:100%;display:flex;flex-direction:column;gap:8px;">
      <div data-log class="scroll-thin" style="flex:1;overflow:auto;white-space:pre-wrap;">Microsoft Windows [Version 11 Sim]
Type help for commands.</div>
      <form style="display:flex;gap:6px;">
        <span data-prompt style="color:#93c5fd;"></span>
        <input autocomplete="off" spellcheck="false" style="flex:1;background:transparent;color:#fff;border:0;outline:none;font-family:inherit;" />
      </form>
    </div>`;

  const log = body.querySelector('[data-log]');
  const promptEl = body.querySelector('[data-prompt]');
  const input = body.querySelector('input');
  const print = (t) => { log.textContent += `\n${t}`; log.scrollTop = log.scrollHeight; };
  const find = (dir, name, type) => Object.entries(getFolderChildren(dir) || {})
    .find(([k, v]) => v.type === type && k.toLowerCase() === name.toLowerCase());

  const changeDir = (target) => {
    let dir = [...win.opts.cwd];
    if (/^[a-z]:/i.test(target)) dir = [target.slice(0, 2).toUpperCase()];
    else if (/^[\\/]/.test(target)) dir = [dir[0]];
    const state = isDriveAvailable(dir[0]);
    if (!state.ok) return print(state.reason);
    for (const part of target.replace(/^[a-z]:/i, '').split(/[\\/]+/).filter(Boolean)) {
      if (part === '..') { if (dir.length > 1) dir.pop(); continue; }
      if (part === '.') continue;
      const hit = find(dir, part, 'folder');
      if (!hit) return print('The system cannot find the path specified.');
      dir.push(hit[0]);
    }
    win.opts.cwd = dir;
  };

  const run = (line) => {
    const s = getState();
    const online = Boolean(s.settings.wifi);
    print(`${label()} ${line}`);
    const [first, ...args] = line.replace(/^cd(?=[.\\])/i, 'cd ').split(/\s+/);
    const cmd = first.toLowerCase();
    const arg = args.join(' ').replace(/"/g, '');
    s.cmdTelemetry = s.cmdTelemetry || { history: [], commandsUsed: [] };
    s.cmdTelemetry.history.push(line);
    if (!s.cmdTelemetry.commandsUsed.includes(cmd)) s.cmdTelemetry.commandsUsed.push(cmd);

    if (cmd === 'help') print('help, cls, dir, cd, s:, echo, type, whoami, hostname, ipconfig, ping, tracert, net use, taskmgr, calc, notepad');
    else if (cmd === 'cls') log.textContent = '';
    else if (cmd === 'echo') print(arg);
    else if (cmd === 'whoami') print(`desktop-lab\\${s.studentSession?.adminNo || 'learner'}`);
    else if (cmd === 'hostname') print(s.studentSession?.workstation || 'LAB-PC');
    else if (/^[a-z]:$/.test(cmd)) changeDir(cmd);
    else if (cmd === 'cd') arg ? changeDir(arg) : print(label().slice(0, -1));
    else if (cmd === 'dir') {
      const state = isDriveAvailable(win.opts.cwd[0]);
      const items = Object.entries(getFolderChildren(win.opts.cwd) || {});
      print(state.ok ? items.map(([n, v]) => `${v.type === 'folder' ? '<DIR>' : '     '}  ${n}`).join('\n') || '(empty)' : state.reason);
    } else if (cmd === 'type') {
      const hit = isDriveAvailable(win.opts.cwd[0]).ok && find(win.opts.cwd, arg, 'file');
      print(hit ? hit[1].content || '' : 'The system cannot find the file specified.');
    } else if (cmd === 'ipconfig') {
      print(online
        ? 'Wireless LAN adapter Wi-Fi:\n   IPv4 Address . . . : 192.168.10.42\n   Subnet Mask  . . . : 255.255.255.0\n   Default Gateway  . : 192.168.10.1'
        : 'Wireless LAN adapter Wi-Fi:\n   Media State  . . . : Media disconnected');
    } else if (cmd === 'ping') {
      const host = args[0] || 'moodle.hhs.co.za';
      print(online
        ? `Pinging ${host} with 32 bytes of data:\nReply from 198.51.100.24: bytes=32 time=14ms TTL=56\nPackets: Sent = 4, Received = 4, Lost = 0 (0% loss)`
        : `Ping request could not find host ${host}.`);
    } else if (cmd === 'tracert') {
      const host = args[0] || 'www.google.com';
      print(online
        ? `Tracing route to ${host}\n  1   1 ms  192.168.10.1\n  2  11 ms  10.200.0.1\n  3  16 ms  ${host}\nTrace complete.`
        : `Unable to resolve target system name ${host}.`);
    } else if (cmd === 'net' && arg.toLowerCase() === 'use') {
      print(online ? 'OK    S:    \\\\labserver\\shared' : 'Disconnected    S:    \\\\labserver\\shared');
    } else if (['taskmgr', 'calc', 'notepad'].includes(cmd)) {
      openApp(cmd);
    } else print(`'${cmd}' is not recognized as an internal or external command.`);

    promptEl.textContent = label();
    saveState();
  };

  promptEl.textContent = label();
  body.querySelector('form').onsubmit = (e) => {
    e.preventDefault();
    const line = input.value.trim();
    input.value = '';
    if (line) run(line);
  };
  setTimeout(() => input.focus(), 0);
}
'''

SERVER_PY = r'''#!/usr/bin/env python3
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
'''

START_BAT = '''@echo off
cd /d "%~dp0"
start "" "http://localhost:8080/"
where py >nul 2>nul
if %errorlevel%==0 (py server.py --serve 8080) else (python server.py --serve 8080)
pause
'''


# ---------------- patches ----------------
def patch_state():
    f = "js/state.js"
    sub(f, "let undoStack = [];", "let undoStack = [];\nlet storageKey = STORAGE_KEY;\nexport function setStateUser(id) { storageKey = `${STORAGE_KEY}_${id}`; }")
    sub(f, "localStorage.getItem(STORAGE_KEY)", "localStorage.getItem(storageKey)")
    sub(f, "localStorage.setItem(STORAGE_KEY,", "localStorage.setItem(storageKey,")
    sub(f, "  state = buildDefaultState(seedCache || {});\n  saveState();",
        "  const who = state?.studentSession;\n  state = buildDefaultState(seedCache || {});\n  state.studentSession = who;\n  saveState();")
    sub(f, "JSON.stringify(getState().vfs)", "JSON.stringify([getState().vfs, getState().recycleBin])")
    sub(f, "getState().vfs = JSON.parse(undoStack.pop());", "[getState().vfs, getState().recycleBin] = JSON.parse(undoStack.pop());")
    sub(f, "  getState().locked = Boolean(locked);\n",
        "  getState().locked = Boolean(locked);\n  if (locked) getState().lockCount = (getState().lockCount || 0) + 1;\n")
    out[f] = read(f) + r'''
export function toggleUsb() {
  const s = getState();
  s.vfs['F:'].mounted = !s.vfs['F:'].mounted;
  if (!s.vfs['F:'].mounted) s.usbEjectCount = (s.usbEjectCount || 0) + 1;
  saveState();
  return s.vfs['F:'].mounted;
}
'''


def patch_vfs():
    f = "js/vfs.js"
    between(f, "  pushUndo();\n  dstChildren[name] = structuredClone", "  return { ok: true };", r'''  const move = mode === 'move' || mode === 'cut';
  const same = JSON.stringify(srcPath) === JSON.stringify(destPath);
  if (srcChildren[name].type === 'folder' && [...srcPath, name].every((p, i) => destPath[i] === p)) {
    return { ok: false, error: 'Cannot place a folder inside itself.' };
  }
  if (move && same) return { ok: true };
  pushUndo();
  dstChildren[freeName(dstChildren, name)] = structuredClone(srcChildren[name]);
  if (move) delete srcChildren[name];
  saveState();
''')
    sub(f, "  s.recycleBin.push({", "  if (folderPath[0] === 'C:') s.recycleBin.push({")
    out[f] = read(f) + r'''
function freeName(children, name) {
  if (!children[name]) return name;
  const dot = name.lastIndexOf('.');
  const [base, ext] = dot > 0 ? [name.slice(0, dot), name.slice(dot)] : [name, ''];
  let next = `${base} - Copy${ext}`;
  for (let i = 2; children[next]; i += 1) next = `${base} - Copy (${i})${ext}`;
  return next;
}

export function renameEntry(folderPath, name, nextName) {
  const children = getFolderChildren(folderPath);
  const clean = (nextName || '').trim();
  if (!children?.[name]) return { ok: false, error: 'Item not found.' };
  if (!clean || /[\\/:*?"<>|]/.test(clean)) return { ok: false, error: 'That name is not allowed.' };
  if (clean === name) return { ok: true };
  if (children[clean]) return { ok: false, error: 'That name already exists.' };
  pushUndo();
  children[clean] = children[name];
  delete children[name];
  saveState();
  return { ok: true };
}
'''


UTIL_HELPERS = r'''function saveAs(win, fallback, app, content, choose) {
  let path = win.opts.filePath;
  let name = win.opts.fileName;
  if (choose || !path || !name) {
    const targets = listSaveTargets();
    const pick = prompt(`Save where? Type a number:\n${targets.map((t, i) => `${i + 1}. ${t.label}${t.disabled ? ' [Unavailable]' : ''}`).join('\n')}`, '1');
    if (!pick) return;
    const target = targets[Number(pick) - 1];
    if (!target || target.disabled) return toast('Invalid or unavailable destination.');
    name = prompt('File name:', name || fallback);
    if (!name) return;
    if (target.id === 'onedrive') return quickSaveToOneDrive(name, { type: 'file', app, content, size: '4 KB' });
    path = target.path;
  }
  const res = writeFile(path, name, { app, content });
  if (!res.ok) return toast(res.error);
  Object.assign(win.opts, { filePath: path, fileName: name, content });
  toast(`Saved "${name}" to ${path.join('\\')}`);
}

const saveBar = '<div style="display:flex;gap:6px;padding:6px;"><button type="button" class="btn" data-save>Save</button><button type="button" class="btn" data-saveas>Save As...</button></div>';

function wireSave(win, body, fallback, app, getContent) {
  body.querySelector('[data-save]').onclick = () => saveAs(win, fallback, app, getContent());
  body.querySelector('[data-saveas]').onclick = () => saveAs(win, fallback, app, getContent(), true);
  body.onkeydown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      saveAs(win, fallback, app, getContent());
    }
  };
}

function renderExcel(win, body) {
  let rows;
  try { rows = JSON.parse(win.opts.content); } catch { rows = [['', '', ''], ['', '', ''], ['', '', '']]; }
  body.innerHTML = `${saveBar}
    <div style="overflow:auto;padding:10px;font-size:12px;"><table style="width:100%;border-collapse:collapse;">
      ${rows.map((r) => `<tr>${r.map((c) => `<td style="border:1px solid var(--border-color);padding:4px;"><input value="${escapeHtml(c)}" style="width:100%;border:0;background:transparent;" /></td>`).join('')}</tr>`).join('')}
    </table></div>`;
  wireSave(win, body, 'Book1.xlsx', 'excel', () => JSON.stringify(
    [...body.querySelectorAll('tr')].map((tr) => [...tr.querySelectorAll('input')].map((i) => i.value))
  ));
}

function renderNotepad(win, body) {
  body.innerHTML = `${saveBar}<textarea style="flex:1;border:0;padding:12px;font-family:Consolas,monospace;font-size:12px;resize:none;outline:none;">${escapeHtml(win.opts.content || '')}</textarea>`;
  const area = body.querySelector('textarea');
  area.oninput = () => { win.opts.content = area.value; };
  wireSave(win, body, 'Untitled.txt', 'notepad', () => area.value);
}

'''

REPORT_JS = r'''const KEEP_CONTENT = ['cmd', 'notepad', 'excel', 'sticky', 'snip', 'calc'];

function refreshAllWindows() {
  windows.forEach((w) => {
    const body = document.getElementById(`body-${w.id}`);
    const typing = body?.contains(document.activeElement) && document.activeElement.matches('input,textarea,select');
    if (body && !typing && !KEEP_CONTENT.includes(w.appType)) renderAppBody(w, body);
  });
}

function identity() {
  const u = getState().studentSession || {};
  return { adminNo: u.adminNo, studentName: u.fullName, workstation: u.workstation, assignedPc: u.assignedPc };
}

let lastSent = '';
let sendTimer;
function submitProgress() {
  clearTimeout(sendTimer);
  sendTimer = setTimeout(() => {
    const s = getState();
    const missions = evaluateMissions();
    const key = JSON.stringify(missions);
    if (!missions.some((m) => m.done) || key === lastSent) return;
    fetch('/api/submissions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...identity(),
        exportedAt: new Date().toISOString(),
        missions,
        metrics: { printedPdfCount: s.printedPdfCount || 0, tasksKilled: s.tasksKilled || 0, passwordChanged: Boolean(s.onedrive.passwordChanged) }
      })
    }).then((r) => { if (r.ok) lastSent = key; }).catch(() => {});
  }, 1000);
}

'''


def patch_utilities():
    f = "js/apps/utilities.js"
    sub(f, "  applyScenarioOverrides\n} from '../state.js';", "  applyScenarioOverrides,\n  toggleUsb\n} from '../state.js';")
    sub(f, "import { getNode, writeFile } from '../vfs.js';", "import { getNode, writeFile, listSaveTargets } from '../vfs.js';")
    sub(f, "import { renderOneDrive } from './onedrive.js';", "import { renderOneDrive, quickSaveToOneDrive } from './onedrive.js';")
    between(f, "function refreshAllWindows() {", "export const registerRefreshHook", REPORT_JS)
    sub(f, "    } else if (rule.type === 'flag') {",
        "    } else if (rule.type === 'telemetry') {\n      done = Boolean(s.browserTelemetry?.[rule.field]);\n    } else if (rule.type === 'flag') {")
    sub(f, "u.includes('www.google.com')", "u.includes('google.com')")
    sub(f, "JSON.stringify(report, null, 2)", "JSON.stringify({ ...identity(), ...report }, null, 2)")
    sub(f, "    ['taskmgr', 'Task Manager', '📊', {}],\n",
        "    ['taskmgr', 'Task Manager', '📊', {}],\n    ['notepad', 'Notepad', '📝', {}],\n    ['calc', 'Calculator', '🧮', {}],\n")
    sub(f, "export function openApp(appType, opts = {}) {\n",
        "export function openApp(appType, opts = {}) {\n  if (appType === 'pdf') { appType = 'word'; opts = { ...opts, readOnly: true }; }\n")
    sub(f, "    const s = getState();\n    s.vfs['F:'].mounted = !s.vfs['F:'].mounted;\n    saveState();\n    toast(s.vfs['F:'].mounted ?",
        "    toast(toggleUsb() ?")
    sub(f, "    s.vfs['F:'].mounted = !s.vfs['F:'].mounted;\n    saveState();\n    renderSettings(win, body);",
        "    toggleUsb();\n    renderSettings(win, body);")
    sub(f, "s.settings.brightness = Number(e.target.value); saveState();",
        "s.settings.brightness = Number(e.target.value); e.target.previousElementSibling.textContent = `Brightness (${e.target.value}%)`; saveState();")
    sub(f, "else signInOneDrive(s.onedrive.accountEmail, 'Pass123!');", "else openApp('onedrive');")
    sub(f, "'Sign in (Pass123!)'", "'Sign in'")
    between(f, "function renderExcel(win, body) {", "function renderCalc(win, body) {", UTIL_HELPERS)
    sub(f, "  currentTasksConfig = tasksConfig;\n  renderDesktop();",
        "  currentTasksConfig = tasksConfig;\n  document.addEventListener('click', (e) => {\n    const menu = document.getElementById('context-menu');\n    if (menu && !menu.contains(e.target)) menu.classList.add('hidden');\n  });\n  renderDesktop();")
    sub(f, "    refreshAllWindows();\n  });\n\n  applyVisualSettings();",
        "    refreshAllWindows();\n    submitProgress();\n  });\n\n  applyVisualSettings();")


def patch_explorer():
    f = "js/apps/explorer.js"
    sub(f, "  deleteToRecycleBin,\n", "  deleteToRecycleBin,\n  renameEntry,\n")
    sub(f, '<button type="button" class="btn" data-cmd="delete">',
        '<button type="button" class="btn" data-cmd="rename">Rename</button>\n      <button type="button" class="btn" data-cmd="delete">')
    sub(f, "    if (!selected) return toast('Select an item to delete.');\n",
        "    if (!selected) return toast('Select an item to delete.');\n    if (selected.path[0] !== 'C:' && !confirm(`Permanently delete \"${selected.name}\"? Network and USB files skip the Recycle Bin.`)) return;\n")
    sub(f, '`Moved "${selected.name}" to Recycle Bin.`',
        '(selected.path[0] === \'C:\' ? `Moved "${selected.name}" to Recycle Bin.` : `Deleted "${selected.name}".`)')
    sub(f, "  // Recycle Bin restore", r'''  body.querySelector('[data-cmd="rename"]').onclick = () => {
    if (!selected) return toast('Select an item to rename.');
    const next = prompt('Rename to:', selected.name);
    if (!next) return;
    const res = renameEntry(selected.path, selected.name, next);
    if (res.ok) explorerSelection.delete(win.id);
    toast(res.ok ? `Renamed to "${next.trim()}"` : res.error);
    registerRefreshHook.refreshAll();
  };

  body.tabIndex = 0;
  body.onkeydown = (e) => {
    const key = e.key.toLowerCase();
    const cmd = e.ctrlKey || e.metaKey
      ? { c: 'copy', x: 'cut', v: 'paste', z: 'undo' }[key]
      : { delete: 'delete', f2: 'rename' }[key];
    if (!cmd) return;
    e.preventDefault();
    body.querySelector(`[data-cmd="${cmd}"]`).click();
  };

  // Recycle Bin restore''')
    sub(f, "        { id: 'zip', label: 'Compress to ZIP file',",
        "        { id: 'ren', label: 'Rename', shortcut: 'F2', onClick: () => body.querySelector('[data-cmd=\"rename\"]').click() },\n        { id: 'zip', label: 'Compress to ZIP file',")


def patch_small():
    sub("js/apps/word.js", "  area.onkeydown = (e) => {\n",
        "  area.onkeydown = (e) => {\n    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {\n      e.preventDefault();\n      body.querySelector('[data-act=\"save\"]').click();\n      return;\n    }\n")
    sub("js/apps/onedrive.js", r">To C:\Docs</button>", r">To C:\\Docs</button>")
    f = "js/security-overlay.js"
    sub(f, "import { openApp, toast } from './apps/utilities.js';",
        "import { openApp, toast } from './apps/utilities.js';\nimport { clearActiveSession } from './auth.js';")
    sub(f, "    toast('Session locked (press Cancel/Unlock in overlay to resume)');",
        "    clearActiveSession();\n    location.reload();")
    sub(f, "  el.querySelector('[data-act=\"passwd\"]').onclick",
        "  el.querySelectorAll('[data-act=\"switch\"],[data-act=\"signout\"]').forEach((b) => {\n    b.onclick = () => { clearActiveSession(); location.reload(); };\n  });\n  el.querySelector('[data-act=\"passwd\"]').onclick")


MOODLE_JS = r'''const DOC_ROOT = ['C:', 'Users', 'Learner'];
const esc = (v) => String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');

function moodlePage(tel) {
  if (!tel.moodleUser) {
    return `<form id="md-login" style="max-width:320px;display:flex;flex-direction:column;gap:8px;">
      <strong style="font-size:18px;">HHS Moodle: Log in</strong>
      <div class="muted">Practice page. Do not type your real password.</div>
      <input name="user" required placeholder="Admin No" class="btn" />
      <input type="password" required placeholder="Any practice password" class="btn" />
      <button class="btn btn-primary">Log in</button>
    </form>`;
  }
  const pdfs = ['Documents', 'Downloads', 'Desktop']
    .flatMap((d) => Object.keys(getFolderChildren([...DOC_ROOT, d]) || {}))
    .filter((n) => n.toLowerCase().endsWith('.pdf'));
  return `<div style="max-width:520px;display:flex;flex-direction:column;gap:10px;">
    <strong style="font-size:18px;">HHS Moodle: Computer Skills</strong>
    <button type="button" class="btn" id="md-dl">Download Worksheet.docx</button>
    <strong>Assignment: submit your PDF</strong>
    <select id="md-file" class="btn">${pdfs.map((n) => `<option>${esc(n)}</option>`).join('') || '<option value="">No PDF yet: export one from Word</option>'}</select>
    <button type="button" class="btn btn-primary" id="md-submit">Submit assignment</button>
    ${tel.moodleSubmitted ? `<div>✅ Submitted: ${esc(tel.moodleSubmitted)}</div>` : ''}
  </div>`;
}

export function renderSimulatedBrowser('''

MOODLE_WIRE = r'''  body.querySelector('#md-login')?.addEventListener('submit', (e) => {
    e.preventDefault();
    tel.moodleUser = new FormData(e.target).get('user');
    saveState();
    renderSimulatedBrowser(win, body, browserKind);
  });
  body.querySelector('#md-dl')?.addEventListener('click', () => {
    const res = writeFile([...DOC_ROOT, 'Downloads'], 'Worksheet.docx', { app: 'word', content: 'Worksheet\n\n1. Type your name.\n2. Save to S:\\Team_Projects.\n3. Export as PDF and submit on Moodle.' });
    if (res.ok) { tel.moodleDownloaded = true; saveState(); }
    toast(res.ok ? 'Saved Worksheet.docx to Downloads.' : res.error);
  });
  body.querySelector('#md-submit')?.addEventListener('click', () => {
    const file = body.querySelector('#md-file').value;
    if (!file) return toast('Export a PDF first.');
    tel.moodleSubmitted = file;
    saveState();
    renderSimulatedBrowser(win, body, browserKind);
  });

  body.querySelector('#sim-dl-guide')'''


def patch_browser():
    f = "js/apps/browser_lab.js"
    sub(f, "import { writeFile } from '../vfs.js';", "import { writeFile, getFolderChildren } from '../vfs.js';")
    sub(f, "export function renderSimulatedBrowser(", MOODLE_JS)
    sub(f, "return `https://${v}`;", "return v.startsWith('moodle.hhs.co.za') ? `http://${v}` : `https://${v}`;")
    between(f, "        ` : isMoodle ? `", "        ` : isGoogle ? `", "        ` : isMoodle ? `\n          ${moodlePage(tel)}\n")
    sub(f, "if (!tel.visitedUrls.includes(url))", "if (s.settings.wifi && !tel.visitedUrls.includes(url))")
    sub(f, "if (q) tel.searchQueries.push(q.toLowerCase());",
        "if (q) tel.searchQueries.push(q.toLowerCase());\n      if (!tel.visitedUrls.includes(opts.url)) tel.visitedUrls.push(opts.url);")
    sub(f, "  body.querySelector('#sim-dl-guide')", MOODLE_WIRE)


def patch_teacher():
    f = "teacher-monitor.html"
    between(f, "    async function loadStore() {", "    function persistLocal() {", r'''    let key = sessionStorage.getItem('win11_sim_teacher_key') || '';

    async function loadStore() {
      const headers = { 'X-Teacher-Password': key };
      const res = await fetch('/api/roster', { cache: 'no-store', headers });
      if (!res.ok) return false;
      store = await res.json();
      const subs = await (await fetch('/api/submissions', { cache: 'no-store', headers })).json();
      for (const sub of subs) {
        const st = store.students.find(x => String(x.adminNo) === String(sub.adminNo));
        if (!st) continue;
        const done = (sub.missions || []).filter(m => m.done).length;
        const total = (sub.missions || []).length || 1;
        st.performance = { completed: done, total, percent: Math.round((done / total) * 100), lastSeen: sub.exportedAt || '' };
      }
      return true;
    }

''')
    between(f, "    function persistLocal() {", "    function render() {", r'''    async function persistLocal() {
      const res = await fetch('/api/roster', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Teacher-Password': key }, body: JSON.stringify(store) });
      if (!res.ok) alert('Not saved. Check the server and sign in again.');
      return res.ok;
    }

''')
    sub(f, "mustResetPassword: existing ? existing.mustResetPassword : (f.password.value === 'password'),",
        "mustResetPassword: f.password.value === 'password' || Boolean(existing?.mustResetPassword && existing.password === f.password.value),")
    between(f, "    document.getElementById('save-server-btn').onclick", "    document.getElementById('export-csv-btn').onclick",
            "    document.getElementById('save-server-btn').onclick = async () => {\n      if (await persistLocal()) alert('Roster synced.');\n    };\n\n")
    sub(f, "sessionStorage.removeItem('win11_sim_teacher_auth');", "sessionStorage.removeItem('win11_sim_teacher_key');")
    between(f, "    document.getElementById('t-form').onsubmit", "  </script>", r'''    function showDash() {
      document.getElementById('auth-box').style.display = 'none';
      document.getElementById('dash-box').style.display = 'block';
      render();
    }

    document.getElementById('t-form').onsubmit = async (e) => {
      e.preventDefault();
      key = document.getElementById('t-pass').value;
      const ok = await loadStore();
      if (!ok || document.getElementById('t-user').value.trim() !== store.teacher.username) {
        document.getElementById('t-err').textContent = 'Invalid teacher credentials.';
        return;
      }
      sessionStorage.setItem('win11_sim_teacher_key', key);
      showDash();
    };

    (async () => { if (key && await loadStore()) showDash(); })();
''')


NEW_MISSIONS = [
    ("save_s", r"Save or copy Resume.docx to S:\Team_Projects", {"type": "fileExists", "drive": "S:", "filename": "Resume.docx"}),
    ("print_printer", "Print a Word document to a lab printer", {"type": "counterMin", "field": "printedPhysicalCount", "min": 1}),
    ("rename_file", "Rename Notes.txt to My_Notes.txt", {"type": "fileExists", "drive": "C:", "filename": "My_Notes.txt"}),
    ("zip_file", "Compress Resume.docx to a ZIP file", {"type": "fileExists", "drive": "C:", "filename": "Resume.zip"}),
    ("eject_usb", "Safely eject the USB drive (F:)", {"type": "counterMin", "field": "usbEjectCount", "min": 1}),
    ("lock_pc", "Lock the PC (Ctrl+Alt+Del, then Lock)", {"type": "counterMin", "field": "lockCount", "min": 1}),
    ("moodle_login", "Log in to Moodle (practice page)", {"type": "telemetry", "field": "moodleUser"}),
    ("moodle_download", "Download the worksheet from Moodle", {"type": "telemetry", "field": "moodleDownloaded"}),
    ("moodle_submit", "Submit a PDF assignment on Moodle", {"type": "telemetry", "field": "moodleSubmitted"}),
]


def patch_data():
    tasks = json.loads(read("data/tasks.json"))
    have = {m["id"] for m in tasks["missions"]}
    for m in tasks["missions"]:
        if m["id"] == "visit_moodle_hhs":
            m["title"] = "Open the browser and visit http://moodle.hhs.co.za"
    tasks["missions"] += [{"id": i, "title": t, "rule": r} for i, t, r in NEW_MISSIONS if i not in have]
    out["data/tasks.json"] = json.dumps(tasks, indent=2)

    roster = json.loads(read("data/roster.json"))
    seen, renamed = set(), []
    for s in roster["students"]:
        old = str(s.get("adminNo", ""))
        if not re.fullmatch(r"\d{5}", old):
            s["adminNo"] = re.sub(r"\D", "", old)[-5:].zfill(5)
            renamed.append(f"{old} -> {s['adminNo']}")
        if s["adminNo"] in seen:
            fail(f"roster.json: duplicate Admin No {s['adminNo']}; fix it first.")
        seen.add(s["adminNo"])
        name = s.pop("name", s["adminNo"])
        s.pop("pinOrPassword", None)
        s.setdefault("fullName", name)
        s.setdefault("className", "")
        s.setdefault("password", "password")
        s.setdefault("mustResetPassword", s["password"] == "password")
    roster.setdefault("teacher", {"username": "teacher", "password": "ChangeMe!2026"})
    out["data/roster.json"] = json.dumps(roster, indent=2)
    return renamed


def main():
    if BACKUP.exists():
        sys.exit("_backup/ exists: update already applied. Nothing was changed.")
    for step in (patch_state, patch_vfs, patch_utilities, patch_explorer, patch_small, patch_browser, patch_teacher):
        step()
    renamed = patch_data()
    out.update({"js/main.js": MAIN_JS, "js/auth.js": AUTH_JS, "js/cmd_lab.js": CMD_JS,
                "server.py": SERVER_PY, "start.bat": START_BAT})

    # every anchor matched: back up, then write
    BACKUP.mkdir()
    for rel, text in out.items():
        if (ROOT / rel).exists():
            (BACKUP / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, BACKUP / rel)
        (ROOT / rel).write_text(text, encoding="utf-8")
    # retire files that would undo these fixes or expose passwords
    for rel in ("update1.py", "update2.py", "update3.py", "js/sim-bundle.js", "data/utilities.js"):
        if (ROOT / rel).exists():
            (BACKUP / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(ROOT / rel), str(BACKUP / rel))
    print(f"Updated {len(out)} files. Start with start.bat.")
    if renamed:
        print("Admin Nos changed:", ", ".join(renamed), "(first password: password)")


if __name__ == "__main__":
    main()
