#!/usr/bin/env python3
"""
update4.py — Implement Phase 1 & Phase 2 Teacher Monitoring & Analytics in TypeCraft LAN:
  - Phase 1: Live Classroom Dashboard (connected learners) + "Needs Attention" Flags
  - Phase 2: Offline SVG Growth Charts (WPM & Accuracy over time) + Class Benchmarks

Run from the root folder (same folder as lan_server.py and index.html):
    python update4.py

Automatically creates a backup in ./backup_before_update4/ before editing.
"""

import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(ROOT, "backup_before_update4")


def backup_file(rel_path):
    src = os.path.join(ROOT, rel_path)
    if os.path.isfile(src):
        dst = os.path.join(BACKUP_DIR, rel_path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        print(f"  [BACKUP]  {rel_path}")


def patch_css():
    rel = os.path.join("css", "styles.css")
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]    {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "monitoring-grid" in content:
        print(f"  [OK]      {rel} already contains monitoring styles")
        return

    backup_file(rel)
    addition = """
/* === Teacher Monitoring & Analytics — Phase 1 & 2 (update4.py) === */
.monitoring-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 0.75rem;
  margin-top: 0.65rem;
}

.live-learner-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  padding: 0.75rem 0.9rem;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.status-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 0.35rem;
}
.status-dot.idle { background: #16a34a; }
.status-dot.in_battle { background: #d97706; }

.flag-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  padding: 0.14rem 0.48rem;
  border-radius: var(--radius-full);
  font-size: 0.7rem;
  font-weight: 700;
  background: var(--danger-bg);
  color: var(--danger-text);
  margin: 0.1rem 0.2rem 0.1rem 0;
}
.flag-pill.warn { background: var(--warning-bg); color: var(--warning-text); }
.flag-pill.ok { background: var(--success-bg); color: var(--success-text); }

.chart-box {
  background: var(--bg-surface);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  padding: 0.9rem;
  overflow-x: auto;
}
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

    if "panelAnalytics" in content:
        print(f"  [OK]      {rel} already contains Analytics & Monitoring panel")
        return

    backup_file(rel)

    # Add Analytics sub-tab button in Teacher Portal
    tab_btn = '<button class="sub-tab-btn" data-panel="panelAnalytics" onclick="switchTeacherTab(\'panelAnalytics\'); renderTeacherAnalytics();">📈 Analytics</button>\n          '
    content = content.replace(
        '<button class="sub-tab-btn" data-panel="panelHistory"',
        tab_btn + '<button class="sub-tab-btn" data-panel="panelHistory"'
    )
    if 'data-panel="panelAnalytics"' not in content:
        content = content.replace(
            '<button class="sub-tab-btn" data-panel="panelData"',
            tab_btn + '<button class="sub-tab-btn" data-panel="panelData"'
        )

    # Add Live Classroom Dashboard inside panelLiveSession
    live_dash = """
          <div style="margin-top: 1.25rem; padding-top: 1rem; border-top: 1px solid var(--border-light);">
            <div class="flex-between">
              <h3>🖥️ Live Classroom Dashboard</h3>
              <button type="button" class="btn btn-secondary btn-sm" onclick="refreshLiveDashboard()">↻ Refresh</button>
            </div>
            <div id="liveClassroomGrid" class="monitoring-grid">
              <div class="text-xs text-muted">No learners currently connected.</div>
            </div>
          </div>
"""
    live_marker = '<div id="panelLiveSession" class="teacher-panel">'
    idx = content.find(live_marker)
    if idx != -1:
        next_panel = content.find('<div id="panelHistory"', idx)
        if next_panel == -1:
            next_panel = content.find('<div id="panelData"', idx)
        if next_panel != -1:
            insert_at = content.rfind("</div>", idx, next_panel)
            if insert_at != -1:
                content = content[:insert_at] + live_dash + content[insert_at:]

    # Add Analytics & Monitoring panel (Phase 1 Flags + Phase 2 Growth Chart & Benchmarks)
    analytics_panel = """
        <div id="panelAnalytics" class="teacher-panel">
          <div class="grid-2" style="align-items: start; margin-bottom: 1.25rem;">
            <div style="background: var(--bg-subtle); padding: 1rem; border-radius: var(--radius-md); border: 1px solid var(--border-light);">
              <h3 style="margin-bottom: 0.45rem;">🎯 Grade-Level Skill Benchmarks</h3>
              <p class="text-xs text-muted" style="margin-bottom: 0.75rem;">Set target WPM and accuracy to classify class readiness automatically.</p>
              <div class="flex-gap">
                <div>
                  <label class="form-label" for="benchWpmInput">Target WPM</label>
                  <input type="number" id="benchWpmInput" class="form-control font-mono" style="width: 100px;" min="5" max="150" value="25">
                </div>
                <div>
                  <label class="form-label" for="benchAccInput">Target Acc %</label>
                  <input type="number" id="benchAccInput" class="form-control font-mono" style="width: 100px;" min="50" max="100" value="92">
                </div>
                <button type="button" class="btn btn-primary btn-sm" style="margin-top: 1.15rem;" onclick="saveBenchmarks()">Save Targets</button>
              </div>
              <div id="benchmarkSummaryBar" class="flex-gap" style="margin-top: 0.85rem;"></div>
            </div>

            <div style="background: var(--bg-subtle); padding: 1rem; border-radius: var(--radius-md); border: 1px solid var(--border-light);">
              <h3 style="margin-bottom: 0.45rem;">🚩 Needs Attention (At-Risk Flags)</h3>
              <p class="text-xs text-muted" style="margin-bottom: 0.65rem;">Automatically highlights learners with avg accuracy &lt; 85%, stalled progress, or 14+ days inactive.</p>
              <div id="needsAttentionList" style="display:flex; flex-direction:column; gap:0.45rem; max-height: 185px; overflow-y:auto;"></div>
            </div>
          </div>

          <div class="chart-box">
            <div class="flex-between" style="margin-bottom: 0.65rem;">
              <div>
                <h3>📈 Learner Growth Chart (Offline SVG)</h3>
                <p class="text-xs text-muted">Select a learner to plot WPM (blue) and Accuracy % (green) across their completed sessions.</p>
              </div>
              <select id="analyticsLearnerSelect" class="form-control" style="max-width: 260px;" onchange="renderGrowthChart()"></select>
            </div>
            <div id="growthChartContainer" style="min-height: 190px;"></div>
          </div>
        </div>
"""
    if '<div id="panelHistory"' in content:
        content = content.replace('<div id="panelHistory" class="teacher-panel">', analytics_panel + '\n        <div id="panelHistory" class="teacher-panel">')
    else:
        content = content.replace('<div id="panelData" class="teacher-panel">', analytics_panel + '\n        <div id="panelData" class="teacher-panel">')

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

    if "renderTeacherAnalytics" in content:
        print(f"  [OK]      {rel} already contains Teacher Monitoring analytics")
        return

    backup_file(rel)

    addition = """

/* === Teacher Monitoring & Analytics — Phase 1 & 2 (update4.py) === */
function getBenchmarks() {
  if (!appData.benchmarks) appData.benchmarks = { targetWpm: 25, targetAcc: 92 };
  return appData.benchmarks;
}

function saveBenchmarks() {
  const targetWpm = Math.max(5, Number(document.getElementById('benchWpmInput')?.value || 25));
  const targetAcc = Math.min(100, Math.max(50, Number(document.getElementById('benchAccInput')?.value || 92)));
  appData.benchmarks = { targetWpm, targetAcc };
  saveAppData();
  renderTeacherAnalytics();
  showToast('Benchmarks saved!');
}

async function refreshLiveDashboard() {
  const grid = document.getElementById('liveClassroomGrid');
  if (!grid) return;
  if (!lanMode) {
    grid.innerHTML = '<div class="text-xs text-muted">Start <code>lan_server.py</code> to monitor live connected learners.</div>';
    return;
  }
  try {
    const res = await fetch('/api/battle/lobby', { cache: 'no-store' });
    const payload = await res.json();
    const online = payload.online || [];
    if (online.length === 0) {
      grid.innerHTML = '<div class="text-xs text-muted">No learners currently connected.</div>';
      return;
    }
    grid.innerHTML = online.map(o => {
      const st = o.status === 'in_battle' ? 'In Battle' : 'Active / Ready';
      const dotCls = o.status === 'in_battle' ? 'in_battle' : 'idle';
      return `<div class="live-learner-card">
        <div class="flex-between">
          <strong>${escapeHtml(o.name)}</strong>
          <span class="text-xs"><span class="status-dot ${dotCls}"></span>${st}</span>
        </div>
        <div class="text-xs text-muted">${escapeHtml(o.adminNo || '—')} • ${escapeHtml(o.className || '—')}</div>
      </div>`;
    }).join('');
  } catch (e) {
    grid.innerHTML = '<div class="text-xs text-muted">Could not reach LAN server.</div>';
  }
}

function getAllResultsForAnalytics() {
  return (typeof classHistoryRecords !== 'undefined' && classHistoryRecords.length > 0)
    ? classHistoryRecords
    : (appData.results || []);
}

function renderTeacherAnalytics() {
  const bench = getBenchmarks();
  const wpmIn = document.getElementById('benchWpmInput');
  const accIn = document.getElementById('benchAccInput');
  if (wpmIn) wpmIn.value = bench.targetWpm;
  if (accIn) accIn.value = bench.targetAcc;

  const allRes = getAllResultsForAnalytics();
  const nowMs = Date.now();
  const fourteenDaysMs = 14 * 24 * 60 * 60 * 1000;

  let above = 0, onTrack = 0, developing = 0, support = 0;
  const flags = [];

  (appData.students || []).forEach(s => {
    const sr = allRes.filter(r => r.studentId === s.id).sort((a, b) => (a.recordedAtMs || 0) - (b.recordedAtMs || 0));
    if (sr.length === 0) {
      support++;
      flags.push({ name: s.name, cls: s.className, tags: [{ text: 'No tests yet', kind: 'warn' }] });
      return;
    }
    const avgWpm = Math.round(sr.reduce((t, r) => t + (r.wpm || 0), 0) / sr.length);
    const avgAcc = Math.round(sr.reduce((t, r) => t + (r.accuracy || 0), 0) / sr.length);
    if (avgWpm >= bench.targetWpm * 1.15 && avgAcc >= bench.targetAcc) above++;
    else if (avgWpm >= bench.targetWpm && avgAcc >= bench.targetAcc - 3) onTrack++;
    else if (avgWpm >= bench.targetWpm * 0.75) developing++;
    else support++;

    const stuTags = [];
    if (avgAcc < 85) stuTags.push({ text: `Low Acc (${avgAcc}%)`, kind: 'danger' });
    if (sr.length >= 4) {
      const last = sr[sr.length - 1].wpm || 0;
      const prevAvg = sr.slice(0, -1).reduce((t, r) => t + (r.wpm || 0), 0) / (sr.length - 1);
      if (last <= prevAvg - 1) stuTags.push({ text: 'No WPM growth', kind: 'warn' });
    }
    const lastMs = sr[sr.length - 1].recordedAtMs || 0;
    if (lastMs && (nowMs - lastMs) > fourteenDaysMs) {
      stuTags.push({ text: 'Inactive 14d+', kind: 'warn' });
    }
    if (stuTags.length > 0) flags.push({ name: s.name, cls: s.className, tags: stuTags });
  });

  const bar = document.getElementById('benchmarkSummaryBar');
  if (bar) {
    bar.innerHTML = `
      <span class="flag-pill ok">Above Target: ${above}</span>
      <span class="flag-pill ok" style="background:var(--primary-light);color:var(--primary-text);">On Track: ${onTrack}</span>
      <span class="flag-pill warn">Developing: ${developing}</span>
      <span class="flag-pill">Needs Support: ${support}</span>
    `;
  }

  const flagEl = document.getElementById('needsAttentionList');
  if (flagEl) {
    if (flags.length === 0) {
      flagEl.innerHTML = '<div class="text-xs text-muted">✅ All learners are on track — no at-risk flags!</div>';
    } else {
      flagEl.innerHTML = flags.map(f => `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.25rem; background:var(--bg-surface); padding:0.45rem 0.65rem; border-radius:var(--radius-sm); border:1px solid var(--border-light);">
          <span class="text-sm"><strong>${escapeHtml(f.name)}</strong> <span class="text-xs text-muted">(${escapeHtml(f.cls)})</span></span>
          <div>${f.tags.map(t => `<span class="flag-pill ${t.kind === 'warn' ? 'warn' : ''}">${escapeHtml(t.text)}</span>`).join('')}</div>
        </div>
      `).join('');
    }
  }

  const sel = document.getElementById('analyticsLearnerSelect');
  if (sel) {
    const prev = sel.value;
    sel.innerHTML = (appData.students || []).map(s => `<option value="${s.id}">${escapeHtml(s.name)} (${escapeHtml(s.className)})</option>`).join('');
    if (prev && [...sel.options].some(o => o.value === prev)) sel.value = prev;
  }
  renderGrowthChart();
}

function renderGrowthChart() {
  const container = document.getElementById('growthChartContainer');
  const sel = document.getElementById('analyticsLearnerSelect');
  if (!container || !sel || !sel.value) {
    if (container) container.innerHTML = '<div class="text-xs text-muted" style="padding:1rem;">Add learners and complete sessions to view growth charts.</div>';
    return;
  }
  const allRes = getAllResultsForAnalytics();
  const pts = allRes
    .filter(r => r.studentId === sel.value)
    .sort((a, b) => (a.recordedAtMs || 0) - (b.recordedAtMs || 0));

  if (pts.length === 0) {
    container.innerHTML = '<div class="text-xs text-muted" style="padding:1rem;">No completed sessions for this learner yet.</div>';
    return;
  }

  const W = 680, H = 200, padL = 42, padR = 20, padT = 18, padB = 28;
  const maxVal = Math.max(100, ...pts.map(p => p.wpm || 0));
  const xStep = pts.length > 1 ? (W - padL - padR) / (pts.length - 1) : 0;
  const xAt = i => pts.length > 1 ? padL + i * xStep : (W / 2);
  const yAt = v => H - padB - ((v / maxVal) * (H - padT - padB));

  const wpmLine = pts.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.wpm || 0).toFixed(1)}`).join(' ');
  const accLine = pts.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.accuracy || 0).toFixed(1)}`).join(' ');

  const gridLines = [0, 25, 50, 75, 100].map(v => {
    const y = yAt(v);
    return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="4,4"/>
            <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#64748b">${v}</text>`;
  }).join('');

  const wpmDots = pts.map((p, i) => `<circle cx="${xAt(i)}" cy="${yAt(p.wpm || 0)}" r="4" fill="#2563eb"><title>Session ${i + 1}: ${p.wpm} WPM</title></circle>`).join('');
  const accDots = pts.map((p, i) => `<circle cx="${xAt(i)}" cy="${yAt(p.accuracy || 0)}" r="3.5" fill="#16a34a"><title>Session ${i + 1}: ${p.accuracy}% Acc</title></circle>`).join('');

  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%; max-width:${W}px; height:auto; display:block;">
      ${gridLines}
      <polyline fill="none" stroke="#16a34a" stroke-width="2.2" points="${accLine}"/>
      <polyline fill="none" stroke="#2563eb" stroke-width="2.8" points="${wpmLine}"/>
      ${accDots}
      ${wpmDots}
      <text x="${padL}" y="${H - 6}" font-size="10" fill="#64748b">Oldest (${pts.length} sessions)</text>
      <text x="${W - padR}" y="${H - 6}" text-anchor="end" font-size="10" fill="#64748b">Latest</text>
    </svg>
    <div class="flex-gap text-xs" style="margin-top:0.35rem;">
      <span style="color:#2563eb; font-weight:700;">● WPM</span>
      <span style="color:#16a34a; font-weight:700;">● Accuracy %</span>
    </div>
  `;
}

// Auto-refresh Live Classroom Dashboard while in Live Session tab
setInterval(() => {
  const panel = document.getElementById('panelLiveSession');
  if (panel && panel.classList.contains('active') && teacherUnlocked) {
    refreshLiveDashboard();
  }
}, 3000);
"""
    with open(path, "a", encoding="utf-8") as f:
        f.write(addition)
    print(f"  [UPDATED] {rel}")


def main():
    print("=" * 62)
    print("  TypeCraft LAN — Applying update4.py (Phase 1 & 2 Monitoring)")
    print("=" * 62)
    patch_css()
    patch_index_html()
    patch_app_js()
    print("-" * 62)
    print("  Done! Backups saved to:", BACKUP_DIR)
    print("  Restart `python lan_server.py` and refresh your browser.")
    print("=" * 62)


if __name__ == "__main__":
    main()