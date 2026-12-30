#!/usr/bin/env python3
"""
update3.py — Add full Class Performance History (stored on the teacher's PC),
12-month automatic retention, searchable Teacher Portal history tab,
Export/Import history JSON, and confirmation-protected Clear History.

Run from the root folder (same folder as lan_server.py and index.html):
    python update3.py

Automatically creates a backup in ./backup_before_update3/ before editing.
"""

import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(ROOT, "backup_before_update3")


def backup_file(rel_path):
    src = os.path.join(ROOT, rel_path)
    if os.path.isfile(src):
        dst = os.path.join(BACKUP_DIR, rel_path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        print(f"  [BACKUP]  {rel_path}")


def patch_lan_server():
    rel = "lan_server.py"
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]    {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "/api/history" in content:
        print(f"  [OK]      {rel} already supports /api/history")
        return

    backup_file(rel)

    # Add HISTORY_FILE constant
    content = content.replace(
        'DATA_FILE = os.path.join(DATA_DIR, "typecraft_data.json")',
        'DATA_FILE = os.path.join(DATA_DIR, "typecraft_data.json")\nHISTORY_FILE = os.path.join(DATA_DIR, "typecraft_history.json")\nRETENTION_MS = 365 * 24 * 60 * 60 * 1000  # 12 months'
    )

    # Add history helper functions
    helpers = '''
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
'''
    content = content.replace("def load_data():", helpers + "\n\ndef load_data():")

    # Add GET /api/history route
    get_route = '''
        # API: Full Class History (12-month retention)
        if path == "/api/history":
            with lock:
                records = load_history()
                self._send_json({"history": records, "count": len(records)})
            return
'''
    content = content.replace('# API: Avatars list', get_route + '\n        # API: Avatars list')

    # Mirror every saved result into typecraft_history.json
    content = content.replace(
        'data.setdefault("results", []).insert(0, record)\n                save_data(data)',
        'data.setdefault("results", []).insert(0, record)\n                save_data(data)\n                record.setdefault("recordedAtMs", int(time.time() * 1000))\n                hist = load_history()\n                hist.insert(0, record)\n                save_history(hist)'
    )

    # Add POST /api/history/import and /api/history/clear routes
    post_routes = '''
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
'''
    content = content.replace(
        'if path == "/api/results":',
        post_routes + '\n        if path == "/api/results":'
    )

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  [UPDATED] {rel}")


def patch_index_html():
    rel = "index.html"
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]    {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "panelHistory" in content:
        print(f"  [OK]      {rel} already contains Class History panel")
        return

    backup_file(rel)

    # Add sub-tab button inside Teacher Portal
    tab_btn = '<button class="sub-tab-btn" data-panel="panelHistory" onclick="switchTeacherTab(\'panelHistory\'); loadClassHistory();">📜 Class History</button>\n          '
    content = content.replace(
        '<button class="sub-tab-btn" data-panel="panelData"',
        tab_btn + '<button class="sub-tab-btn" data-panel="panelData"'
    )

    # Add panelHistory markup before panelData
    panel_html = """
        <div id="panelHistory" class="teacher-panel">
          <div class="flex-between" style="margin-bottom: 1rem;">
            <div>
              <h3>📜 Full Class Performance History</h3>
              <p class="text-xs text-muted">All completed tasks stored on the teacher's computer. Automatically retained for <strong>12 months</strong> unless cleared manually.</p>
            </div>
            <div class="flex-gap">
              <button type="button" class="btn btn-success btn-sm" onclick="exportClassHistoryJSON()">⬇ Export History</button>
              <label class="btn btn-secondary btn-sm" style="cursor:pointer;">
                ⬆ Import History
                <input type="file" accept=".json,application/json" style="display:none;" onchange="importClassHistoryJSON(event)">
              </label>
              <button type="button" class="btn btn-danger btn-sm" onclick="openClearHistoryModal()">🗑 Clear History</button>
            </div>
          </div>
          <div class="flex-gap" style="margin-bottom: 0.75rem;">
            <input type="text" id="historySearchInput" class="form-control" style="max-width: 280px;" placeholder="Search learner, Admin No., activity..." oninput="renderClassHistory()">
            <select id="historyClassFilter" class="form-control" style="max-width: 170px;" onchange="renderClassHistory()">
              <option value="ALL">All Classes</option>
            </select>
            <span class="badge badge-blue" id="historyCountBadge">0 records</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Learner</th>
                  <th>Admin No.</th>
                  <th>Class</th>
                  <th>Activity</th>
                  <th>Duration</th>
                  <th>WPM</th>
                  <th>Accuracy</th>
                  <th>Errors</th>
                </tr>
              </thead>
              <tbody id="classHistoryTableBody"></tbody>
            </table>
          </div>
        </div>
"""
    content = content.replace('<div id="panelData" class="teacher-panel">', panel_html + '\n        <div id="panelData" class="teacher-panel">')

    # Add Clear History Confirmation Modal
    clear_modal = """
  <!-- Clear History Confirmation Modal -->
  <div class="modal-backdrop" id="clearHistoryModal">
    <div class="modal" style="max-width: 420px;">
      <div class="modal-header">
        <div style="font-size: 2rem; margin-bottom: 0.25rem;">⚠️</div>
        <h3>Clear All Class History?</h3>
        <p class="text-sm text-muted">This permanently removes all completed task records on the teacher's computer. Type <strong>CLEAR HISTORY</strong> to confirm.</p>
      </div>
      <form onsubmit="confirmClearHistory(event)">
        <div style="margin-bottom: 0.75rem;">
          <input type="text" id="clearHistoryConfirmInput" class="form-control font-mono" placeholder="CLEAR HISTORY" required style="text-align:center;">
        </div>
        <div id="clearHistoryError" class="text-xs" style="color: var(--danger); margin-bottom: 0.75rem; display: none; text-align:center;">Please type exactly: CLEAR HISTORY</div>
        <div class="flex-gap" style="justify-content: flex-end;">
          <button type="button" class="btn btn-secondary" onclick="closeClearHistoryModal()">Cancel</button>
          <button type="submit" class="btn btn-danger">Permanently Clear</button>
        </div>
      </form>
    </div>
  </div>
"""
    content = content.replace("</body>", clear_modal + "\n</body>")

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  [UPDATED] {rel}")


def patch_app_js():
    rel = os.path.join("js", "app.js")
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]    {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "loadClassHistory" in content:
        print(f"  [OK]      {rel} already contains Class History logic")
        return

    backup_file(rel)

    addition = """

/* === Class History, 12-Month Retention, Export/Import & Clear (update3.py) === */
let classHistoryRecords = [];

async function loadClassHistory() {
  if (lanMode) {
    try {
      const res = await fetch('/api/history', { cache: 'no-store' });
      const payload = await res.json();
      classHistoryRecords = payload.history || [];
    } catch (e) {
      classHistoryRecords = [...(appData.results || [])];
    }
  } else {
    const cutoff = Date.now() - (365 * 24 * 60 * 60 * 1000);
    classHistoryRecords = (appData.results || []).filter(r => !r.recordedAtMs || r.recordedAtMs >= cutoff);
  }
  const cf = document.getElementById('historyClassFilter');
  if (cf) {
    const prev = cf.value;
    cf.innerHTML = '<option value="ALL">All Classes</option>' + appData.classes.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    if (prev && [...cf.options].some(o => o.value === prev)) cf.value = prev;
  }
  renderClassHistory();
}

function renderClassHistory() {
  const tbody = document.getElementById('classHistoryTableBody');
  if (!tbody) return;
  const q = (document.getElementById('historySearchInput')?.value || '').trim().toLowerCase();
  const cf = document.getElementById('historyClassFilter')?.value || 'ALL';
  const rows = classHistoryRecords.filter(r => {
    if (cf !== 'ALL' && r.className !== cf) return false;
    if (!q) return true;
    return [r.studentName, r.adminNo, r.className, r.activityTitle, r.timestamp].some(v => String(v || '').toLowerCase().includes(q));
  });
  const badge = document.getElementById('historyCountBadge');
  if (badge) badge.textContent = `${rows.length} / ${classHistoryRecords.length} records`;
  if (rows.length === 0) {
    tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; padding:1.5rem; color:var(--text-muted);">No matching history records found.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map(r => `
    <tr>
      <td class="text-xs text-muted">${escapeHtml(r.timestamp || '')}</td>
      <td><strong>${escapeHtml(r.studentName || '')}</strong></td>
      <td class="font-mono text-xs">${escapeHtml(r.adminNo || '')}</td>
      <td><span class="badge badge-gray">${escapeHtml(r.className || '')}</span></td>
      <td>${escapeHtml(r.activityTitle || '')}</td>
      <td>${Math.round((r.durationSec || 60) / 60)} min</td>
      <td><strong style="color:var(--primary);">${r.wpm ?? 0}</strong></td>
      <td>${r.accuracy ?? 0}%</td>
      <td>${r.errors ?? 0}</td>
    </tr>
  `).join('');
}

function exportClassHistoryJSON() {
  const blob = new Blob([JSON.stringify(classHistoryRecords, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `typecraft_class_history_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('Class history exported!');
}

function importClassHistoryJSON(e) {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = async ev => {
    try {
      const parsed = JSON.parse(ev.target.result);
      if (!Array.isArray(parsed)) { showToast('Invalid history JSON file.'); return; }
      if (lanMode) {
        const res = await fetch('/api/history/import', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ history: parsed })
        });
        const payload = await res.json();
        if (payload.ok) {
          showToast(`Imported! Total records: ${payload.count}`);
          await loadClassHistory();
        }
      } else {
        appData.results = parsed;
        saveAppData();
        await loadClassHistory();
        showToast('History imported locally.');
      }
    } catch (err) {
      showToast('Could not parse JSON file.');
    }
  };
  reader.readAsText(file);
  e.target.value = '';
}

function openClearHistoryModal() {
  document.getElementById('clearHistoryConfirmInput').value = '';
  document.getElementById('clearHistoryError').style.display = 'none';
  document.getElementById('clearHistoryModal').classList.add('open');
}

function closeClearHistoryModal() {
  document.getElementById('clearHistoryModal').classList.remove('open');
}

async function confirmClearHistory(e) {
  e.preventDefault();
  const txt = document.getElementById('clearHistoryConfirmInput').value.trim();
  const err = document.getElementById('clearHistoryError');
  if (txt !== 'CLEAR HISTORY') {
    err.style.display = 'block';
    return;
  }
  err.style.display = 'none';
  if (lanMode) {
    const res = await fetch('/api/history/clear', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirmText: txt })
    });
    if (!res.ok) { showToast('Failed to clear history on server.'); return; }
  }
  appData.results = [];
  classHistoryRecords = [];
  saveAppData();
  renderClassHistory();
  renderLeaderboard();
  closeClearHistoryModal();
  showToast('All class history cleared.');
}
"""
    with open(path, "a", encoding="utf-8") as f:
        f.write(addition)
    print(f"  [UPDATED] {rel}")


def main():
    print("=" * 62)
    print("  TypeCraft LAN — Applying update3.py")
    print("=" * 62)
    patch_lan_server()
    patch_index_html()
    patch_app_js()
    print("-" * 62)
    print("  Done! Backups saved to:", BACKUP_DIR)
    print("  History file          : data/typecraft_history.json (12-month retention)")
    print("  Restart `python lan_server.py` and refresh your browser.")
    print("=" * 62)


if __name__ == "__main__":
    main()