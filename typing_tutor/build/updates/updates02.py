#!/usr/bin/env python3
"""
update2.py — Apply clean-start roster, first-time admin setup, full learner edit/delete,
and background wallpaper + separate learner/admin CSS themes to TypeCraft LAN.

Run from the root folder (same folder as lan_server.py and index.html):
    python update2.py

Automatically creates a backup in ./backup_before_update2/ before editing.
"""

import os
import re
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(ROOT, "backup_before_update2")
WALLPAPERS_DIR = os.path.join(ROOT, "wallpapers")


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

    if "/api/wallpapers" in content:
        print(f"  [OK]      {rel} already supports wallpapers")
        return

    backup_file(rel)

    # Ensure wallpapers/ is allowed in static prefixes
    content = content.replace(
        'STATIC_ALLOWED_PREFIXES = ("/css/", "/js/", "/icons/", "/images/", "/avatars/")',
        'STATIC_ALLOWED_PREFIXES = ("/css/", "/js/", "/icons/", "/images/", "/avatars/", "/wallpapers/")'
    )

    # Add WALLPAPERS_DIR and create it in ensure_directories()
    content = content.replace(
        'AVATARS_DIR = os.path.join(BASE_DIR, "avatars")',
        'AVATARS_DIR = os.path.join(BASE_DIR, "avatars")\nWALLPAPERS_DIR = os.path.join(BASE_DIR, "wallpapers")'
    )
    content = content.replace(
        'os.makedirs(AVATARS_DIR, exist_ok=True)',
        'os.makedirs(AVATARS_DIR, exist_ok=True)\n    os.makedirs(WALLPAPERS_DIR, exist_ok=True)'
    )

    # Add list_wallpapers helper
    helper = '''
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
'''
    content = content.replace("def load_data():", helper + "\n\ndef load_data():")

    # Add GET /api/wallpapers route
    route = '''
        # API: Wallpapers list
        if path == "/api/wallpapers":
            self._send_json({"wallpapers": list_wallpapers()})
            return
'''
    content = content.replace('# API: Avatars list', route + '\n        # API: Avatars list')

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  [UPDATED] {rel}")


def patch_css():
    rel = os.path.join("css", "styles.css")
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]    {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "theme-admin" in content and "theme-learner" in content:
        print(f"  [OK]      {rel} already contains dual themes & wallpaper styles")
        return

    backup_file(rel)
    addition = """
/* === Wallpaper & Dual Theme Styles (update2.py) === */
body {
  background-size: cover;
  background-position: center;
  background-attachment: fixed;
  background-repeat: no-repeat;
  transition: background-color 0.25s ease;
}

body.theme-learner {
  --bg-page: #f0f9ff;
  --primary: #2563eb;
  --primary-hover: #1d4ed8;
  --primary-light: #dbeafe;
}

body.theme-admin {
  --bg-page: #1e293b;
  --primary: #7c3aed;
  --primary-hover: #6d28d9;
  --primary-light: #ede9fe;
}

body.has-wallpaper .card,
body.has-wallpaper .stat-box,
body.has-wallpaper .typing-wrapper,
body.has-wallpaper .app-header {
  background: rgba(255, 255, 255, 0.90);
  backdrop-filter: blur(8px);
}

.wallpaper-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 0.65rem;
  margin-top: 0.5rem;
}

.wallpaper-thumb {
  border: 2px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
  cursor: pointer;
  text-align: center;
  background: var(--bg-surface);
  transition: transform 0.15s, border-color 0.15s;
}

.wallpaper-thumb:hover { transform: translateY(-2px); border-color: var(--primary); }
.wallpaper-thumb.selected { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-light); }
.wallpaper-thumb img { width: 100%; height: 68px; object-fit: cover; display: block; }
"""
    with open(path, "a", encoding="utf-8") as f:
        f.write(addition)
    print(f"  [UPDATED] {rel}")


def patch_index_html():
    rel = "index.html"
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]    {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "adminSetupModal" in content and "wallpaperGrid" in content:
        print(f"  [OK]      {rel} already contains Admin Setup & Wallpaper UI")
        return

    backup_file(rel)

    # Set default learner theme class on body
    if 'class="theme-learner"' not in content:
        content = content.replace("<body>", '<body class="theme-learner">', 1)

    # Remove default PIN hint inside pinModal
    content = content.replace("Enter teacher PIN (default: <strong>1234</strong>)", "Enter your admin password.")

    # Add Wallpaper & Theme section to Teacher Portal Data panel
    if "wallpaperGrid" not in content and 'id="panelData"' in content:
        wp_html = """
        <div style="margin-top: 1.25rem; padding: 1rem; background: var(--bg-subtle); border-radius: var(--radius-md); border: 1px solid var(--border-light);">
          <h3 style="margin-bottom: 0.35rem;">🎨 Background Wallpaper & Themes</h3>
          <p class="text-xs text-muted" style="margin-bottom: 0.65rem;">Drop PNG/JPG/WebP images into the <code>wallpapers/</code> folder, or upload one from your computer. Separate themes apply automatically to Learner and Admin views.</p>
          <div class="flex-gap" style="margin-bottom: 0.65rem;">
            <label class="btn btn-secondary btn-sm" style="cursor:pointer;">
              ⬆ Upload Wallpaper
              <input type="file" accept="image/*" style="display:none;" onchange="handleWallpaperUpload(event)">
            </label>
            <button type="button" class="btn btn-secondary btn-sm" onclick="setWallpaper('')">Clear Wallpaper</button>
          </div>
          <div id="wallpaperGrid" class="wallpaper-grid"></div>
        </div>
"""
        marker = '<div id="panelData" class="teacher-panel">'
        idx = content.find(marker)
        if idx != -1:
            end_panel = content.find("</section>", idx)
            if end_panel != -1:
                insert_at = content.rfind("</div>", idx, end_panel)
                if insert_at != -1:
                    content = content[:insert_at] + wp_html + content[insert_at:]

    # Add First-Time Admin Setup Modal
    if "adminSetupModal" not in content:
        setup_modal = """
  <!-- First-Time Admin Setup Modal -->
  <div class="modal-backdrop" id="adminSetupModal">
    <div class="modal" style="max-width: 420px;">
      <div class="modal-header">
        <div style="font-size: 2rem; margin-bottom: 0.25rem;">🛡️</div>
        <h3>First-Time Admin Setup</h3>
        <p class="text-sm text-muted">Create your administrator password to protect the Teacher Portal.</p>
      </div>
      <form onsubmit="completeAdminSetup(event)">
        <div style="margin-bottom: 0.75rem;">
          <label class="form-label" for="setupAdminPass">New Admin Password</label>
          <input type="password" id="setupAdminPass" class="form-control font-mono" minlength="4" required placeholder="At least 4 characters">
        </div>
        <div style="margin-bottom: 1rem;">
          <label class="form-label" for="setupAdminPassConfirm">Confirm Password</label>
          <input type="password" id="setupAdminPassConfirm" class="form-control font-mono" minlength="4" required placeholder="Re-enter password">
        </div>
        <div id="setupAdminError" class="text-xs" style="color: var(--danger); margin-bottom: 0.75rem; display: none;">Passwords do not match.</div>
        <button type="submit" class="btn btn-primary" style="width: 100%;">Save Password &amp; Enter Portal</button>
      </form>
    </div>
  </div>
"""
        content = content.replace("</body>", setup_modal + "\n</body>")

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

    if "completeAdminSetup" in content and "loadWallpapers" in content:
        print(f"  [OK]      {rel} already contains Admin Setup & Wallpaper logic")
        return

    backup_file(rel)

    # Clear default classes & students (keep starter typing passages)
    content = re.sub(r"const DEFAULT_CLASSES = \[.*?\];", "const DEFAULT_CLASSES = [];", content, flags=re.S)
    content = re.sub(r"const DEFAULT_STUDENTS = \[.*?\];", "const DEFAULT_STUDENTS = [];", content, flags=re.S)
    content = re.sub(r"const DEFAULT_RESULTS = \[.*?\];", "const DEFAULT_RESULTS = [];", content, flags=re.S)

    # Remove hardcoded default PIN requirement
    content = content.replace("const DEFAULT_TEACHER_PIN = '1234';", "const DEFAULT_TEACHER_PIN = '';")

    addition = """

/* === Admin First-Time Setup, Full Learner Edit/Delete & Wallpapers (update2.py) === */
function applyRoleTheme(isAdmin) {
  document.body.classList.toggle('theme-admin', !!isAdmin);
  document.body.classList.toggle('theme-learner', !isAdmin);
}

function applySavedWallpaper() {
  const url = (appData && appData.wallpaper) || '';
  if (url) {
    document.body.style.backgroundImage = `url('${url}')`;
    document.body.classList.add('has-wallpaper');
  } else {
    document.body.style.backgroundImage = '';
    document.body.classList.remove('has-wallpaper');
  }
}

function setWallpaper(url) {
  appData.wallpaper = url || '';
  saveAppData();
  applySavedWallpaper();
  loadWallpapers();
  showToast(url ? 'Wallpaper applied!' : 'Wallpaper cleared.');
}

function handleWallpaperUpload(e) {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = ev => {
    setWallpaper(ev.target.result);
  };
  reader.readAsDataURL(file);
  e.target.value = '';
}

async function loadWallpapers() {
  const grid = document.getElementById('wallpaperGrid');
  if (!grid) return;
  let items = [];
  if (lanMode) {
    try {
      const res = await fetch('/api/wallpapers', { cache: 'no-store' });
      const data = await res.json();
      items = data.wallpapers || [];
    } catch (e) {}
  }
  if (items.length === 0) {
    grid.innerHTML = '<div class="text-xs text-muted" style="grid-column:1/-1;">No images in <code>wallpapers/</code> yet. Use Upload Wallpaper above or drop images into the folder.</div>';
    return;
  }
  grid.innerHTML = items.map(w => `
    <div class="wallpaper-thumb ${appData.wallpaper === w.url ? 'selected' : ''}" onclick="setWallpaper('${escapeHtml(w.url)}')">
      <img src="${escapeHtml(w.url)}" alt="${escapeHtml(w.label)}">
      <div class="text-xs" style="padding:0.25rem;">${escapeHtml(w.label)}</div>
    </div>
  `).join('');
}

function completeAdminSetup(e) {
  e.preventDefault();
  const p1 = document.getElementById('setupAdminPass').value.trim();
  const p2 = document.getElementById('setupAdminPassConfirm').value.trim();
  const err = document.getElementById('setupAdminError');
  if (p1.length < 4 || p1 !== p2) {
    err.style.display = 'block';
    return;
  }
  err.style.display = 'none';
  appData.teacherPin = p1;
  saveAppData();
  document.getElementById('adminSetupModal').classList.remove('open');
  teacherUnlocked = true;
  applyRoleTheme(true);
  switchView('teacherView');
  loadWallpapers();
  showToast('Admin password saved!');
}

const _origHandleTeacherTabClick = handleTeacherTabClick;
handleTeacherTabClick = function() {
  if (!appData.teacherPin) {
    document.getElementById('setupAdminPass').value = '';
    document.getElementById('setupAdminPassConfirm').value = '';
    document.getElementById('setupAdminError').style.display = 'none';
    document.getElementById('adminSetupModal').classList.add('open');
    return;
  }
  _origHandleTeacherTabClick();
};

const _origSwitchView = switchView;
switchView = function(viewId) {
  applyRoleTheme(viewId === 'teacherView');
  _origSwitchView(viewId);
  if (viewId === 'teacherView') {
    loadWallpapers();
  }
};

function openEditLearnerModal(id) {
  const s = appData.students.find(item => item.id === id);
  if (!s) return;
  document.getElementById('learnerModalTitle').textContent = 'Edit Learner';
  document.getElementById('editLearnerId').value = s.id;
  document.getElementById('modalLearnerName').value = s.name;
  document.getElementById('modalLearnerAdminNo').value = s.adminNo;
  document.getElementById('modalLearnerPin').value = s.pin;
  document.getElementById('modalLearnerClass').innerHTML = appData.classes.map(c => `<option value="${escapeHtml(c)}" ${c === s.className ? 'selected' : ''}>${escapeHtml(c)}</option>`).join('');
  document.getElementById('learnerModal').classList.add('open');
}

window.addEventListener('DOMContentLoaded', () => {
  applySavedWallpaper();
  applyRoleTheme(false);
});
"""
    with open(path, "a", encoding="utf-8") as f:
        f.write(addition)
    print(f"  [UPDATED] {rel}")


def main():
    os.makedirs(WALLPAPERS_DIR, exist_ok=True)
    print("=" * 62)
    print("  TypeCraft LAN — Applying update2.py")
    print("=" * 62)
    patch_lan_server()
    patch_css()
    patch_index_html()
    patch_app_js()
    print("-" * 62)
    print("  Done! Backups saved to:", BACKUP_DIR)
    print("  Wallpapers folder     :", WALLPAPERS_DIR)
    print("  Restart `python lan_server.py` and refresh your browser.")
    print("=" * 62)


if __name__ == "__main__":
    main()