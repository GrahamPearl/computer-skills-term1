#!/usr/bin/env python3
"""TypeCraft LAN - update7.py
Implements School-Wide LAN Reliability & Admin Operations with cross-platform
(Linux + Windows) permission diagnostics:
  1. Permissions & Writable-Directory Audit (POSIX mode/owner + Windows icacls/probe)
  2. Snapshot Backup & Retention Rotation (backups/snapshots/*.zip)
  3. Learner PIN Reset & Admin Anti-Lockout Log
  4. LAN Connection Status Indicator & Offline Queue Sync
"""

from __future__ import annotations

import datetime as dt
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUP_DIR = ROOT / "backup_before_update7"
DATA_DIR = ROOT / "data"
WALLPAPERS_DIR = ROOT / "wallpapers"
AVATARS_DIR = ROOT / "avatars"
PACKS_DIR = ROOT / "packs"
SNAPSHOT_DIR = ROOT / "backups" / "snapshots"

START_MARKER = "// === UPDATE7_START ==="
END_MARKER = "// === UPDATE7_END ==="


def backup_files() -> None:
    targets = [
        ROOT / "index.html",
        ROOT / "js" / "app.js",
        ROOT / "css" / "styles.css",
        ROOT / "lan_server.py",
    ]
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for src in targets:
        if src.exists():
            dst = BACKUP_DIR / src.relative_to(ROOT)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    print(f"[backup] Saved pre-update7 files to {BACKUP_DIR}")


def _windows_icacls_summary(path: Path) -> str:
    if os.name != "nt":
        return ""
    icacls = shutil.which("icacls")
    if not icacls:
        return "icacls not found in PATH"
    try:
        proc = subprocess.run(
            [icacls, str(path)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        lines = [ln.strip() for ln in (proc.stdout or proc.stderr).splitlines() if ln.strip()]
        return " | ".join(lines[:3])
    except Exception as exc:
        return f"icacls error: {exc}"


def _probe_writable(directory: Path) -> tuple[bool, str]:
    probe = directory / f".u7_write_probe_{os.getpid()}.tmp"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True, "write+unlink verified"
    except Exception as exc:
        return False, f"write probe failed: {exc}"


def audit_permissions() -> dict:
    """Audit critical folders on both Linux (POSIX) and Windows (NTFS/LAN)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    WALLPAPERS_DIR.mkdir(parents=True, exist_ok=True)
    AVATARS_DIR.mkdir(parents=True, exist_ok=True)
    PACKS_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    is_windows = os.name == "nt" or platform.system().lower().startswith("win")
    target_dirs = [ROOT, DATA_DIR, WALLPAPERS_DIR, AVATARS_DIR, PACKS_DIR, SNAPSHOT_DIR]
    entries = []

    for d in target_dirs:
        st = d.stat()
        readable = os.access(d, os.R_OK)
        writable_access = os.access(d, os.W_OK)
        executable = os.access(d, os.X_OK)
        probe_ok, probe_msg = _probe_writable(d)

        item = {
            "path": str(d),
            "exists": d.exists(),
            "readable": readable,
            "writable_access": writable_access,
            "executable": executable,
            "probe_writable": probe_ok,
            "probe_detail": probe_msg,
        }

        if not is_windows:
            mode_oct = oct(stat.S_IMODE(st.st_mode))
            try:
                import pwd, grp  # type: ignore
                owner = pwd.getpwuid(st.st_uid).pw_name
                group = grp.getgrgid(st.st_gid).gr_name
            except Exception:
                owner = str(st.st_uid)
                group = str(st.st_gid)
            item["platform"] = "linux"
            item["mode"] = mode_oct
            item["owner"] = owner
            item["group"] = group
            if owner != "www-data" or group != "www-data":
                item["remediation"] = f"sudo chown -R www-data:www-data {d}"
        else:
            item["platform"] = "windows"
            item["icacls"] = _windows_icacls_summary(d)
            if not probe_ok:
                item["remediation"] = f'icacls "{d}" /grant Users:(OI)(CI)M'

        entries.append(item)

    report = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "os_name": platform.system(),
        "os_release": platform.release(),
        "python_version": sys.version.split()[0],
        "entries": entries,
    }

    report_path = DATA_DIR / "permissions_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("[permissions] Cross-platform directory report:")
    for e in entries:
        if e["platform"] == "linux":
            print(
                f"  - {e['path']} | owner={e['owner']}:{e['group']} mode={e['mode']} "
                f"| writable={e['probe_writable']}"
            )
        else:
            print(f"  - {e['path']} | writable={e['probe_writable']} | {e.get('icacls', '')}")
        if "remediation" in e:
            print(f"    hint: {e['remediation']}")
    print(f"[permissions] Wrote {report_path}")
    return report


def create_snapshot(retention_count: int = 14) -> Path:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    archive_path = SNAPSHOT_DIR / f"typecraft_backup_{stamp}.zip"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for folder in (DATA_DIR, WALLPAPERS_DIR, PACKS_DIR):
            if not folder.exists():
                continue
            for file_path in folder.rglob("*"):
                if file_path.is_file() and file_path.name != "permissions_report.json":
                    zf.write(file_path, arcname=str(file_path.relative_to(ROOT)))

    snapshots = sorted(SNAPSHOT_DIR.glob("typecraft_backup_*.zip"))
    if retention_count > 0 and len(snapshots) > retention_count:
        for old in snapshots[: len(snapshots) - retention_count]:
            old.unlink(missing_ok=True)

    print(f"[snapshot] Created {archive_path.name} (retaining up to {retention_count})")
    return archive_path


def patch_lan_server() -> None:
    server_path = ROOT / "lan_server.py"
    if not server_path.exists():
        print("[skip] lan_server.py not found; skipping server helpers.")
        return

    src = server_path.read_text(encoding="utf-8")
    marker = "# === UPDATE7_OPS_START ==="
    if marker in src:
        print("[skip] lan_server.py already contains update7 helpers.")
        return

    ops_block = """
# === UPDATE7_OPS_START ===
def u7_load_lockout_log(base_dir: Path) -> dict:
    p = base_dir / "data" / "admin_lockout.json"
    if not p.exists():
        return {"attempts": [], "locked_until": None}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"attempts": [], "locked_until": None}

def u7_record_admin_failure(base_dir: Path, actor: str = "teacher", max_fails: int = 5, cooldown_sec: int = 300) -> dict:
    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    log = u7_load_lockout_log(base_dir)
    now = dt.datetime.now(dt.timezone.utc)
    attempts = [t for t in log.get("attempts", []) if isinstance(t, dict)]
    attempts.append({"at": now.isoformat(), "actor": actor})
    attempts = attempts[-25:]
    recent = [
        a for a in attempts
        if (now - dt.datetime.fromisoformat(a["at"])).total_seconds() <= cooldown_sec
    ]
    locked_until = None
    if len(recent) >= max_fails:
        locked_until = (now + dt.timedelta(seconds=cooldown_sec)).isoformat()
    payload = {"attempts": attempts, "locked_until": locked_until}
    (data_dir / "admin_lockout.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
# === UPDATE7_OPS_END ===
"""
    server_path.write_text(src + "\n" + ops_block, encoding="utf-8")
    print("[patch] Updated lan_server.py")


def patch_index_html() -> None:
    html_path = ROOT / "index.html"
    if not html_path.exists():
        print("[skip] index.html not found.")
        return

    src = html_path.read_text(encoding="utf-8")
    if 'id="u7-ops-panel"' in src:
        print("[skip] index.html already contains update7 panel.")
        return

    pill = '<span id="u7-conn-pill" class="u7-pill u7-pill-ok" aria-live="polite">LAN Connected</span>'
    panel = f"""
<section id="u7-ops-panel" class="card u7-panel" aria-label="LAN Reliability and Admin Operations">
  <div class="u7-header">
    <h3>LAN Reliability &amp; Admin Operations</h3>
    {pill}
  </div>
  <div class="u7-grid">
    <div>
      <h4>Cross-Platform Permissions Audit</h4>
      <p class="u7-muted">Inspects Linux (POSIX owner/mode) and Windows (NTFS probe/icacls) for data, wallpapers, and packs.</p>
      <div class="u7-actions">
        <button type="button" id="u7-load-perms-btn">Refresh Permissions Report</button>
      </div>
      <pre id="u7-perms-output" class="u7-pre">Loading permissions_report.json...</pre>
    </div>
    <div>
      <h4>Learner PIN Reset &amp; Offline Queue</h4>
      <label for="u7-pin-admin">Admin No.</label>
      <input id="u7-pin-admin" type="text" placeholder="e.g. 10421" />
      <label for="u7-pin-value">New 4-Digit PIN (blank = auto)</label>
      <input id="u7-pin-value" type="text" maxlength="4" placeholder="4821" />
      <div class="u7-actions">
        <button type="button" id="u7-reset-pin-btn">Reset Learner PIN</button>
        <button type="button" id="u7-flush-queue-btn">Flush Offline Queue</button>
      </div>
      <div id="u7-ops-status" class="u7-status"></div>
    </div>
  </div>
</section>
"""
    if "</body>" in src:
        src = src.replace("</body>", panel + "\n</body>", 1)
    else:
        src = src + "\n" + panel
    html_path.write_text(src, encoding="utf-8")
    print("[patch] Updated index.html")


def patch_styles_css() -> None:
    css_path = ROOT / "css" / "styles.css"
    if not css_path.exists():
        print("[skip] css/styles.css not found.")
        return

    src = css_path.read_text(encoding="utf-8")
    if ".u7-panel" in src:
        print("[skip] css/styles.css already contains update7 styles.")
        return

    css_add = """
/* === UPDATE7_START === */
.u7-panel { margin: 1rem 0; padding: 1rem 1.25rem; }
.u7-header { display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap; }
.u7-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 1rem; margin-top: 0.75rem; }
.u7-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.5rem; }
.u7-muted { font-size: 0.88rem; opacity: 0.85; }
.u7-pre { max-height: 220px; overflow: auto; font-size: 0.8rem; padding: 0.6rem; border-radius: 6px; background: rgba(15, 23, 42, 0.75); color: #e2e8f0; }
.u7-status { margin-top: 0.5rem; font-size: 0.9rem; }
.u7-pill { padding: 0.25rem 0.65rem; border-radius: 999px; font-size: 0.8rem; font-weight: 600; }
.u7-pill-ok { background: #14532d; color: #bbf7d0; }
.u7-pill-warn { background: #78350f; color: #fde68a; }
/* === UPDATE7_END === */
"""
    css_path.write_text(src + "\n" + css_add, encoding="utf-8")
    print("[patch] Updated css/styles.css")


def patch_app_js() -> None:
    js_path = ROOT / "js" / "app.js"
    if not js_path.exists():
        print("[skip] js/app.js not found.")
        return

    src = js_path.read_text(encoding="utf-8")
    if START_MARKER in src and END_MARKER in src:
        pre = src.split(START_MARKER, 1)[0]
        post = src.split(END_MARKER, 1)[1]
        src = pre + post

    js_block = r"""
// === UPDATE7_START ===
const U7_QUEUE_KEY = "typecraft_u7_offline_queue_v1";
const U7_LOCKOUT_KEY = "typecraft_u7_lockout_v1";

function u7ReadQueue() {
  try {
    const raw = localStorage.getItem(U7_QUEUE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function u7WriteQueue(items) {
  try {
    localStorage.setItem(U7_QUEUE_KEY, JSON.stringify(items.slice(-200)));
  } catch (_) {}
}

function u7EnqueueResult(payload) {
  const q = u7ReadQueue();
  q.push({ queuedAt: new Date().toISOString(), payload });
  u7WriteQueue(q);
  u7UpdateConnPill();
}

function u7UpdateConnPill(onlineOverride) {
  const pill = document.getElementById("u7-conn-pill");
  if (!pill) return;
  const online = typeof onlineOverride === "boolean" ? onlineOverride : navigator.onLine !== false;
  const queued = u7ReadQueue().length;
  if (online && queued === 0) {
    pill.textContent = "LAN Connected";
    pill.className = "u7-pill u7-pill-ok";
  } else if (online && queued > 0) {
    pill.textContent = "LAN Connected (" + queued + " queued)";
    pill.className = "u7-pill u7-pill-warn";
  } else {
    pill.textContent = "Offline - Queued (" + queued + ")";
    pill.className = "u7-pill u7-pill-warn";
  }
}

async function u7FlushQueue() {
  const statusEl = document.getElementById("u7-ops-status");
  const q = u7ReadQueue();
  if (!q.length) {
    if (statusEl) statusEl.textContent = "Offline queue is already empty.";
    u7UpdateConnPill(true);
    return;
  }
  const remaining = [];
  let flushed = 0;
  for (const item of q) {
    try {
      const res = await fetch("/api/history", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(item.payload)
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      flushed += 1;
    } catch (_) {
      remaining.push(item);
    }
  }
  u7WriteQueue(remaining);
  u7UpdateConnPill(remaining.length === 0);
  if (statusEl) {
    statusEl.textContent = "Flushed " + flushed + " item(s); " + remaining.length + " remaining.";
  }
}

function u7ResetLearnerPin(adminNo, explicitPin) {
  const cleanAdmin = String(adminNo || "").trim();
  if (!cleanAdmin) return { ok: false, message: "Enter an Admin No." };
  const pin = /^\d{4}$/.test(String(explicitPin || "").trim())
    ? String(explicitPin).trim()
    : String(Math.floor(1000 + Math.random() * 9000));

  const rosters = [];
  if (typeof state !== "undefined" && Array.isArray(state.students)) rosters.push(state.students);
  if (window.typeCraftState && Array.isArray(window.typeCraftState.students)) rosters.push(window.typeCraftState.students);
  if (Array.isArray(window.__u6Students)) rosters.push(window.__u6Students);

  let updated = 0;
  rosters.forEach((arr) => {
    arr.forEach((st) => {
      const id = String(st.adminNo || st.id || "").trim();
      if (id === cleanAdmin) {
        st.pin = pin;
        updated += 1;
      }
    });
  });

  if (typeof saveState === "function") {
    try { saveState(); } catch (_) {}
  }
  return { ok: true, pin, updated, message: "PIN for " + cleanAdmin + " set to " + pin + "." };
}

function u7RecordAdminFailure(actor) {
  const cooldownMs = 5 * 60 * 1000;
  const maxFails = 5;
  let rec = { fails: [], lockedUntil: 0 };
  try {
    rec = JSON.parse(localStorage.getItem(U7_LOCKOUT_KEY) || "null") || rec;
  } catch (_) {}
  const now = Date.now();
  const recent = (rec.fails || []).filter((t) => now - t <= cooldownMs);
  recent.push(now);
  const lockedUntil = recent.length >= maxFails ? now + cooldownMs : (rec.lockedUntil || 0);
  const next = { fails: recent, lockedUntil, actor: actor || "teacher" };
  try { localStorage.setItem(U7_LOCKOUT_KEY, JSON.stringify(next)); } catch (_) {}
  return next;
}

async function u7LoadPermissionsReport() {
  const out = document.getElementById("u7-perms-output");
  if (!out) return;
  try {
    const res = await fetch("data/permissions_report.json", { cache: "no-store" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    const data = await res.json();
    const lines = (data.entries || []).map((e) => {
      const base = e.platform === "linux"
        ? e.path + " [" + e.owner + ":" + e.group + " " + e.mode + "]"
        : e.path + " [windows]";
      return base + " writable=" + e.probe_writable + (e.remediation ? " -> " + e.remediation : "");
    });
    out.textContent = "OS: " + data.os_name + " " + data.os_release + "\n" + lines.join("\n");
  } catch (err) {
    out.textContent = "Could not load data/permissions_report.json (" + err.message + "). Run update7.py.";
  }
}

function u7InitUpdate7() {
  window.u7EnqueueResult = u7EnqueueResult;
  window.u7RecordAdminFailure = u7RecordAdminFailure;

  const permBtn = document.getElementById("u7-load-perms-btn");
  if (permBtn) permBtn.addEventListener("click", u7LoadPermissionsReport);

  const resetBtn = document.getElementById("u7-reset-pin-btn");
  const statusEl = document.getElementById("u7-ops-status");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      const adm = (document.getElementById("u7-pin-admin") || {}).value || "";
      const pinVal = (document.getElementById("u7-pin-value") || {}).value || "";
      const res = u7ResetLearnerPin(adm, pinVal);
      if (statusEl) statusEl.textContent = res.message;
    });
  }

  const flushBtn = document.getElementById("u7-flush-queue-btn");
  if (flushBtn) flushBtn.addEventListener("click", u7FlushQueue);

  window.addEventListener("online", () => {
    u7UpdateConnPill(true);
    u7FlushQueue();
  });
  window.addEventListener("offline", () => u7UpdateConnPill(false));

  u7UpdateConnPill();
  u7LoadPermissionsReport();
  if (navigator.onLine !== false && u7ReadQueue().length > 0) {
    u7FlushQueue();
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", u7InitUpdate7);
} else {
  u7InitUpdate7();
}
// === UPDATE7_END ===
"""

    js_path.write_text(src + "\n" + js_block.lstrip("\n"), encoding="utf-8")
    print("[patch] Updated js/app.js")


def verify_js() -> None:
    js_path = ROOT / "js" / "app.js"
    if not js_path.exists():
        return
    try:
        proc = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"node --check failed:\n{proc.stderr}")
        print("[verify] node --check passed for js/app.js")
    except FileNotFoundError:
        print("[verify] node not in PATH; skipped syntax check.")


def main() -> None:
    backup_files()
    audit_permissions()
    create_snapshot(retention_count=14)
    patch_lan_server()
    patch_index_html()
    patch_styles_css()
    patch_app_js()
    verify_js()
    print("[done] update7.py completed.")


if __name__ == "__main__":
    main()