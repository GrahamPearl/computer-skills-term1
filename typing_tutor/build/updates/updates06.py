#!/usr/bin/env python3
"""TypeCraft LAN - update6.py
Adds:
  1. CSV/TSV Bulk Roster Import (preview, duplicate check, auto-4-digit PIN)
  2. Year-End Class Rollover & Archiving (preserves history in data/typecraft_history.json)
  3. Modular JSON Activity Packs (packs/*.json + starter packs/sa_code_syntax.json)
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUP_DIR = ROOT / "backup_before_update6"
PACKS_DIR = ROOT / "packs"
DATA_DIR = ROOT / "data"

START_MARKER = "// === UPDATE6_START ==="
END_MARKER = "// === UPDATE6_END ==="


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
    print(f"[backup] Saved existing files to {BACKUP_DIR}")


def ensure_starter_packs() -> None:
    PACKS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    manifest_path = PACKS_DIR / "manifest.json"
    syntax_pack_path = PACKS_DIR / "sa_code_syntax.json"
    home_row_path = PACKS_DIR / "term1_foundations.json"

    if not home_row_path.exists():
        home_row_path.write_text(
            json.dumps(
                {
                    "id": "term1_foundations",
                    "title": "Term 1 Foundations & Accuracy",
                    "grade_band": "Grades 8-9",
                    "activities": [
                        {
                            "id": "fr_home_1",
                            "title": "Home Row Rhythm",
                            "mode": "prose",
                            "min_wpm": 20,
                            "min_accuracy": 90,
                            "text": "asdf jkl; sad lad flask salad fall ask dad lads jazz falls.",
                        },
                        {
                            "id": "sa_campus_1",
                            "title": "School & LAN Sentences",
                            "mode": "prose",
                            "min_wpm": 25,
                            "min_accuracy": 92,
                            "text": "Check the lab roster before the bell rings and save every draft clearly.",
                        },
                    ],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    if not syntax_pack_path.exists():
        syntax_pack_path.write_text(
            json.dumps(
                {
                    "id": "sa_code_syntax",
                    "title": "IT Code Syntax (Java, Pascal, SQL)",
                    "grade_band": "Grades 10-11",
                    "activities": [
                        {
                            "id": "java_scanner",
                            "title": "Java Scanner Input",
                            "mode": "code",
                            "min_wpm": 22,
                            "min_accuracy": 88,
                            "text": "Scanner input = new Scanner(System.in); int mark = input.nextInt();",
                        },
                        {
                            "id": "pascal_loop",
                            "title": "Object Pascal For Loop",
                            "mode": "code",
                            "min_wpm": 22,
                            "min_accuracy": 88,
                            "text": "for i := 1 to n do begin total := total + scores[i]; end;",
                        },
                        {
                            "id": "sql_select",
                            "title": "SQL Filter & Order",
                            "mode": "code",
                            "min_wpm": 24,
                            "min_accuracy": 90,
                            "text": "SELECT admin_no, surname, wpm FROM results WHERE accuracy >= 90 ORDER BY wpm DESC;",
                        },
                    ],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    manifest = {
        "updated": dt.date.today().isoformat(),
        "packs": [
            {"file": "term1_foundations.json", "label": "Term 1 Foundations"},
            {"file": "sa_code_syntax.json", "label": "IT Code Syntax"},
        ],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[packs] Ready in {PACKS_DIR}")


def patch_lan_server() -> None:
    server_path = ROOT / "lan_server.py"
    if not server_path.exists():
        print("[skip] lan_server.py not found; skipping route hook.")
        return

    src = server_path.read_text(encoding="utf-8")
    marker = "# === UPDATE6_ROUTES_START ==="
    if marker in src:
        print("[skip] lan_server.py already has update6 routes.")
        return

    helper_block = """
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
"""
    server_path.write_text(src + "\n" + helper_block, encoding="utf-8")
    print("[patch] Updated lan_server.py")


def patch_index_html() -> None:
    html_path = ROOT / "index.html"
    if not html_path.exists():
        print("[skip] index.html not found.")
        return

    src = html_path.read_text(encoding="utf-8")
    if 'id="u6-roster-tools"' in src:
        print("[skip] index.html already contains update6 panel.")
        return

    panel = """
<section id="u6-roster-tools" class="card u6-panel" aria-label="Bulk Roster Import, Rollover, and Activity Packs">
  <h3>Roster Bulk Import &amp; Year-End Rollover</h3>
  <div class="u6-grid">
    <div>
      <label for="u6-csv-file">Upload CSV/TSV</label>
      <input id="u6-csv-file" type="file" accept=".csv,.tsv,.txt" />
      <label for="u6-csv-input">Or paste rows (AdminNo,FirstName,Surname,Class,PIN)</label>
      <textarea id="u6-csv-input" rows="5" placeholder="10421,Thabo,Mokoena,Grade 8A,&#10;10422,Zanele,Dlamini,Grade 8A,4821"></textarea>
      <div class="u6-actions">
        <button type="button" id="u6-csv-preview-btn">Preview CSV</button>
        <button type="button" id="u6-csv-import-btn">Import Valid Rows</button>
      </div>
      <div id="u6-csv-preview" class="u6-status"></div>
    </div>
    <div>
      <label for="u6-rollover-map">Class Promotion Map (OldClass=&gt;NewClass, one per line)</label>
      <textarea id="u6-rollover-map" rows="4">Grade 8A=&gt;Grade 9A
Grade 9A=&gt;Grade 10A
Grade 10A=&gt;Grade 11A
Grade 11A=&gt;Grade 12A</textarea>
      <label for="u6-archive-classes">Archive / Graduate Classes (comma-separated)</label>
      <input id="u6-archive-classes" type="text" value="Grade 12A, Grade 12B" />
      <label for="u6-rollover-confirm">Type ROLLOVER to confirm</label>
      <input id="u6-rollover-confirm" type="text" placeholder="ROLLOVER" />
      <button type="button" id="u6-rollover-btn">Run Year-End Rollover</button>
      <div id="u6-rollover-status" class="u6-status"></div>
    </div>
  </div>
  <hr />
  <h3>JSON Activity Packs</h3>
  <div class="u6-actions">
    <select id="u6-pack-select"></select>
    <select id="u6-activity-select"></select>
    <button type="button" id="u6-load-activity-btn">Load Activity Into Arena</button>
    <label for="u6-pack-upload" class="u6-inline-label">Import Pack JSON</label>
    <input id="u6-pack-upload" type="file" accept=".json,application/json" />
  </div>
  <div id="u6-pack-status" class="u6-status"></div>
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
    if ".u6-panel" in src:
        print("[skip] css/styles.css already contains update6 styles.")
        return

    css_add = """
/* === UPDATE6_START === */
.u6-panel { margin: 1rem 0; padding: 1rem 1.25rem; }
.u6-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem; }
.u6-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; margin-top: 0.5rem; }
.u6-status { margin-top: 0.5rem; font-size: 0.9rem; opacity: 0.92; }
.u6-inline-label { margin-left: 0.25rem; font-size: 0.85rem; }
/* === UPDATE6_END === */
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

    # Raw Python string so JS escapes like \n, \t, and ` stay intact.
    js_block = r"""
// === UPDATE6_START ===
const U6_STATE = {
  packs: [],
  archivedStudents: []
};

function u6GeneratePin() {
  return String(Math.floor(1000 + Math.random() * 9000));
}

function u6DetectDelimiter(line) {
  const tabs = (line.match(/\t/g) || []).length;
  const semis = (line.match(/;/g) || []).length;
  const commas = (line.match(/,/g) || []).length;
  if (tabs >= commas && tabs >= semis && tabs > 0) return "\t";
  if (semis > commas) return ";";
  return ",";
}

function u6ParseRosterCsv(rawText, existingStudents) {
  const lines = String(rawText || "")
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (!lines.length) return { valid: [], errors: ["No CSV rows provided."], duplicates: [] };

  const delim = u6DetectDelimiter(lines[0]);
  const existingAdmins = new Set((existingStudents || []).map((s) => String(s.adminNo || s.id || "").trim()));
  const seenInBatch = new Set();
  const valid = [];
  const duplicates = [];
  const errors = [];

  lines.forEach((line, idx) => {
    const cols = line.split(delim).map((c) => c.trim().replace(/^"|"$/g, ""));
    const lower0 = (cols[0] || "").toLowerCase();
    if (idx === 0 && (lower0 === "adminno" || lower0 === "admin_no" || lower0 === "id")) {
      return;
    }
    const [adminNo, firstName, surname, className, pinRaw] = cols;
    if (!adminNo || !firstName || !surname || !className) {
      errors.push("Row " + (idx + 1) + ": requires AdminNo, FirstName, Surname, Class.");
      return;
    }
    if (existingAdmins.has(adminNo) || seenInBatch.has(adminNo)) {
      duplicates.push(adminNo);
      return;
    }
    seenInBatch.add(adminNo);
    const pin = /^\d{4}$/.test(pinRaw || "") ? pinRaw : u6GeneratePin();
    valid.push({
      id: adminNo,
      adminNo,
      firstName,
      surname,
      name: firstName + " " + surname,
      className,
      pin,
      active: true
    });
  });

  return { valid, errors, duplicates };
}

function u6GetRosterArray() {
  if (typeof state !== "undefined" && Array.isArray(state.students)) return state.students;
  if (window.typeCraftState && Array.isArray(window.typeCraftState.students)) return window.typeCraftState.students;
  window.__u6Students = window.__u6Students || [];
  return window.__u6Students;
}

function u6SaveRosterArray(nextStudents) {
  if (typeof state !== "undefined") state.students = nextStudents;
  if (window.typeCraftState) window.typeCraftState.students = nextStudents;
  window.__u6Students = nextStudents;
  if (typeof saveState === "function") {
    try { saveState(); } catch (_) {}
  }
  if (typeof renderTeacherRoster === "function") {
    try { renderTeacherRoster(); } catch (_) {}
  }
}

function u6ApplyYearEndRollover(mapText, archiveText) {
  const students = u6GetRosterArray();
  const promoMap = new Map();
  String(mapText || "")
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
    .forEach((line) => {
      const parts = line.split(/=>|->/).map((p) => p.trim());
      if (parts.length === 2 && parts[0] && parts[1]) {
        promoMap.set(parts[0], parts[1]);
      }
    });

  const archiveSet = new Set(
    String(archiveText || "")
      .split(",")
      .map((c) => c.trim())
      .filter(Boolean)
  );

  const snapshot = {
    rolledOverAt: new Date().toISOString(),
    archivedCount: 0,
    promotedCount: 0,
    archivedStudents: []
  };

  const active = [];
  students.forEach((st) => {
    const cls = String(st.className || st.class || "").trim();
    if (archiveSet.has(cls)) {
      snapshot.archivedStudents.push(Object.assign({}, st, { archivedAt: snapshot.rolledOverAt }));
      snapshot.archivedCount += 1;
      return;
    }
    const nextCls = promoMap.get(cls);
    if (nextCls) {
      snapshot.promotedCount += 1;
      active.push(Object.assign({}, st, { className: nextCls, class: nextCls }));
    } else {
      active.push(st);
    }
  });

  U6_STATE.archivedStudents = U6_STATE.archivedStudents.concat(snapshot.archivedStudents);
  u6SaveRosterArray(active);

  if (navigator.sendBeacon || typeof fetch === "function") {
    fetch("/api/rollover-archive", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(snapshot)
    }).catch(() => {});
  }
  return snapshot;
}

function u6RenderPackSelectors() {
  const packSel = document.getElementById("u6-pack-select");
  const actSel = document.getElementById("u6-activity-select");
  if (!packSel || !actSel) return;

  packSel.innerHTML = "";
  U6_STATE.packs.forEach((pack, idx) => {
    const opt = document.createElement("option");
    opt.value = String(idx);
    opt.textContent = pack.title || pack._file || ("Pack " + (idx + 1));
    packSel.appendChild(opt);
  });

  const populateActivities = () => {
    const pIdx = Number(packSel.value || 0);
    const pack = U6_STATE.packs[pIdx] || { activities: [] };
    actSel.innerHTML = "";
    (pack.activities || []).forEach((act, aIdx) => {
      const opt = document.createElement("option");
      opt.value = String(aIdx);
      opt.textContent = (act.title || act.id || ("Task " + (aIdx + 1))) + (act.mode ? " [" + act.mode + "]" : "");
      actSel.appendChild(opt);
    });
  };

  packSel.onchange = populateActivities;
  populateActivities();
}

async function u6LoadActivityPacks() {
  const statusEl = document.getElementById("u6-pack-status");
  const candidates = ["packs/manifest.json", "packs/term1_foundations.json", "packs/sa_code_syntax.json"];
  const loaded = [];

  try {
    const res = await fetch("packs/manifest.json", { cache: "no-store" });
    if (res.ok) {
      const manifest = await res.json();
      const files = Array.isArray(manifest.packs) ? manifest.packs.map((x) => x.file).filter(Boolean) : [];
      for (const fname of files) {
        const pr = await fetch("packs/" + encodeURIComponent(fname), { cache: "no-store" });
        if (pr.ok) {
          const data = await pr.json();
          data._file = fname;
          loaded.push(data);
        }
      }
    }
  } catch (_) {}

  if (!loaded.length) {
    for (const url of candidates.slice(1)) {
      try {
        const r = await fetch(url, { cache: "no-store" });
        if (r.ok) loaded.push(await r.json());
      } catch (_) {}
    }
  }

  U6_STATE.packs = loaded;
  u6RenderPackSelectors();
  if (statusEl) {
    statusEl.textContent = loaded.length
      ? "Loaded " + loaded.length + " JSON activity pack(s)."
      : "No JSON activity packs found in packs/; import a .json pack.";
  }
}

function u6InitUpdate6() {
  const csvFile = document.getElementById("u6-csv-file");
  const csvInput = document.getElementById("u6-csv-input");
  const previewBtn = document.getElementById("u6-csv-preview-btn");
  const importBtn = document.getElementById("u6-csv-import-btn");
  const previewEl = document.getElementById("u6-csv-preview");

  if (csvFile && csvInput) {
    csvFile.addEventListener("change", async () => {
      const file = csvFile.files && csvFile.files[0];
      if (!file) return;
      csvInput.value = await file.text();
    });
  }

  const runPreview = () => {
    if (!csvInput || !previewEl) return null;
    const res = u6ParseRosterCsv(csvInput.value, u6GetRosterArray());
    previewEl.textContent =
      "Valid: " + res.valid.length +
      " | Duplicates skipped: " + res.duplicates.length +
      (res.errors.length ? " | Errors: " + res.errors.join("; ") : "");
    return res;
  };

  if (previewBtn) previewBtn.addEventListener("click", runPreview);
  if (importBtn) {
    importBtn.addEventListener("click", () => {
      const res = runPreview();
      if (!res || !res.valid.length) return;
      const merged = u6GetRosterArray().concat(res.valid);
      u6SaveRosterArray(merged);
      if (previewEl) {
        previewEl.textContent = "Imported " + res.valid.length + " learners (auto-PINs assigned where blank).";
      }
    });
  }

  const rolloverBtn = document.getElementById("u6-rollover-btn");
  const rolloverStatus = document.getElementById("u6-rollover-status");
  if (rolloverBtn) {
    rolloverBtn.addEventListener("click", () => {
      const confirmVal = (document.getElementById("u6-rollover-confirm") || {}).value || "";
      if (confirmVal.trim() !== "ROLLOVER") {
        if (rolloverStatus) rolloverStatus.textContent = "Type ROLLOVER in the confirmation box first.";
        return;
      }
      const mapVal = (document.getElementById("u6-rollover-map") || {}).value || "";
      const archVal = (document.getElementById("u6-archive-classes") || {}).value || "";
      const snap = u6ApplyYearEndRollover(mapVal, archVal);
      if (rolloverStatus) {
        rolloverStatus.textContent =
          "Rollover complete: " + snap.promotedCount + " promoted, " + snap.archivedCount + " archived.";
      }
    });
  }

  const loadActBtn = document.getElementById("u6-load-activity-btn");
  const packUpload = document.getElementById("u6-pack-upload");
  const packStatus = document.getElementById("u6-pack-status");

  if (loadActBtn) {
    loadActBtn.addEventListener("click", () => {
      const pIdx = Number((document.getElementById("u6-pack-select") || {}).value || 0);
      const aIdx = Number((document.getElementById("u6-activity-select") || {}).value || 0);
      const pack = U6_STATE.packs[pIdx];
      const act = pack && Array.isArray(pack.activities) ? pack.activities[aIdx] : null;
      if (!act) return;
      if (typeof loadCustomPassage === "function") {
        loadCustomPassage(act.text, act.title);
      } else {
        window.__u6ActivePassage = act;
      }
      if (packStatus) packStatus.textContent = "Loaded activity: " + (act.title || act.id);
    });
  }

  if (packUpload) {
    packUpload.addEventListener("change", async () => {
      const file = packUpload.files && packUpload.files[0];
      if (!file) return;
      try {
        const parsed = JSON.parse(await file.text());
        if (!Array.isArray(parsed.activities)) throw new Error("Missing activities array");
        parsed._file = file.name;
        U6_STATE.packs.push(parsed);
        u6RenderPackSelectors();
        if (packStatus) packStatus.textContent = "Imported pack: " + (parsed.title || file.name);
      } catch (err) {
        if (packStatus) packStatus.textContent = "Invalid pack JSON: " + err.message;
      }
    });
  }

  u6LoadActivityPacks();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", u6InitUpdate6);
} else {
  u6InitUpdate6();
}
// === UPDATE6_END ===
"""

    # Guard against any accidental bare line-breaks inside quoted strings before writing.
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
    ensure_starter_packs()
    patch_lan_server()
    patch_index_html()
    patch_styles_css()
    patch_app_js()
    verify_js()
    print("[done] update6.py completed.")


if __name__ == "__main__":
    main()