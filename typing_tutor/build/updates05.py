#!/usr/bin/env python3
"""
updates5.py — Implement Phase 3 (Per-Key Error Heatmap & Targeted Drills)
and Phase 4 (Printable Individual Report Cards with compact PDF output)
in TypeCraft LAN.

Run from the root folder (same folder as lan_server.py and index.html):
    python updates5.py

Automatically creates a backup in ./backup_before_updates5/ before editing.
"""

import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(ROOT, "backup_before_updates5")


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

    if "heatmap-card" in content and "report-card-sheet" in content:
        print(f"  [OK]      {rel} already contains Phase 3 & 4 styles")
        return

    backup_file(rel)
    addition = """
/* === Phase 3: Per-Key Error Heatmap & Phase 4: Report Cards (updates5.py) === */
.heatmap-card {
  margin-top: 1.25rem;
  background: var(--bg-surface);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  padding: 1rem;
}

.heatmap-legend {
  display: flex;
  gap: 0.75rem;
  align-items: center;
  flex-wrap: wrap;
  font-size: 0.75rem;
  color: var(--text-secondary);
}

.heatmap-swatch {
  display: inline-block;
  width: 12px;
  height: 12px;
  border-radius: 3px;
  margin-right: 0.25rem;
  vertical-align: -2px;
}

.report-card-sheet {
  background: #ffffff;
  color: #0f172a;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.25rem;
}

.report-kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0.6rem;
  margin: 0.85rem 0;
}

.report-kpi {
  border: 1px solid var(--border-light);
  border-radius: var(--radius-sm);
  padding: 0.6rem;
  text-align: center;
  background: var(--bg-subtle);
}

@media print {
  body * { visibility: hidden; }
  #reportCardModal.open,
  #reportCardModal.open .modal,
  #reportCardModal.open .report-card-sheet,
  #reportCardModal.open .report-card-sheet * {
    visibility: visible;
  }
  #reportCardModal.open {
    position: static;
    background: none;
    padding: 0;
  }
  #reportCardModal.open .modal {
    box-shadow: none;
    max-width: 100%;
    padding: 0;
  }
  .no-print { display: none !important; }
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

    if "heatmapContainer" in content and "reportCardModal" in content:
        print(f"  [OK]      {rel} already contains Phase 3 & 4 markup")
        return

    backup_file(rel)

    # Add Heatmap & Targeted Drill card inside panelAnalytics
    heatmap_html = """
          <div class="heatmap-card">
            <div class="flex-between" style="margin-bottom: 0.65rem;">
              <div>
                <h3>🔥 Per-Key Error Heatmap &amp; Targeted Drills</h3>
                <p class="text-xs text-muted" id="heatmapSummaryText">Select a learner above to inspect missed keys and generate a 1-minute drill.</p>
              </div>
              <div class="flex-gap">
                <button type="button" class="btn btn-primary btn-sm" onclick="practiceWeakKeysDrill()">🎯 Practice Weak Keys</button>
                <button type="button" class="btn btn-secondary btn-sm" onclick="openReportCardModal()">📄 Report Card / PDF</button>
              </div>
            </div>
            <div class="heatmap-legend" style="margin-bottom: 0.65rem;">
              <span><i class="heatmap-swatch" style="background:#dcfce7;border:1px solid #86efac;"></i>0 errors</span>
              <span><i class="heatmap-swatch" style="background:#fef08a;border:1px solid #facc15;"></i>1–2 errors</span>
              <span><i class="heatmap-swatch" style="background:#fed7aa;border:1px solid #fb923c;"></i>3–5 errors</span>
              <span><i class="heatmap-swatch" style="background:#fecaca;border:1px solid #f87171;"></i>6+ errors</span>
            </div>
            <div id="heatmapContainer"></div>
          </div>
"""
    anchor = '<div id="growthChartContainer" style="min-height: 190px;"></div>\n          </div>\n        </div>'
    if anchor in content:
        content = content.replace(
            '<div id="growthChartContainer" style="min-height: 190px;"></div>\n          </div>',
            '<div id="growthChartContainer" style="min-height: 190px;"></div>\n          </div>\n' + heatmap_html,
            1
        )

    # Add Printable Report Card Modal
    if "reportCardModal" not in content:
        report_modal = """
  <!-- Printable Learner Report Card Modal (Compact PDF) -->
  <div class="modal-backdrop" id="reportCardModal">
    <div class="modal" style="max-width: 680px;">
      <div class="report-card-sheet" id="reportCardSheet">
        <div class="flex-between" style="border-bottom: 2px solid var(--primary); padding-bottom: 0.6rem; margin-bottom: 0.75rem;">
          <div>
            <h3 style="margin:0;">TypeCraft LAN — Learner Typing Report</h3>
            <div class="text-xs text-muted" id="rcMetaLine">Learner • Class • Admin No.</div>
          </div>
          <span class="badge badge-blue" id="rcBenchmarkBadge">On Track</span>
        </div>
        <div class="report-kpi-grid">
          <div class="report-kpi"><div class="stat-label">Sessions</div><div class="font-mono" style="font-size:1.25rem;font-weight:800;" id="rcSessions">0</div></div>
          <div class="report-kpi"><div class="stat-label">Avg WPM</div><div class="font-mono" style="font-size:1.25rem;font-weight:800;color:var(--primary);" id="rcAvgWpm">0</div></div>
          <div class="report-kpi"><div class="stat-label">Best WPM</div><div class="font-mono" style="font-size:1.25rem;font-weight:800;" id="rcBestWpm">0</div></div>
          <div class="report-kpi"><div class="stat-label">Avg Acc</div><div class="font-mono" style="font-size:1.25rem;font-weight:800;color:var(--success);" id="rcAvgAcc">0%</div></div>
        </div>
        <div class="text-xs" style="margin-bottom:0.65rem;"><strong>Weak Keys:</strong> <span id="rcWeakKeys" class="font-mono">—</span></div>
        <div style="margin-bottom:0.5rem;">
          <label class="form-label" for="rcTeacherComment">Teacher Comment</label>
          <textarea id="rcTeacherComment" class="form-control" style="min-height:64px;" placeholder="Add brief feedback for term reporting..."></textarea>
        </div>
      </div>
      <div class="flex-gap no-print" style="justify-content: flex-end; margin-top: 1rem;">
        <button type="button" class="btn btn-secondary btn-sm" onclick="closeReportCardModal()">Close</button>
        <button type="button" class="btn btn-secondary btn-sm" onclick="window.print()">🖨️ Print</button>
        <button type="button" class="btn btn-primary btn-sm" onclick="downloadCompactReportPDF()">⬇ Compact PDF</button>
      </div>
    </div>
  </div>
"""
        content = content.replace("</body>", report_modal + "\n</body>")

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

    if "renderKeyHeatmap" in content and "downloadCompactReportPDF" in content:
        print(f"  [OK]      {rel} already contains Phase 3 & 4 logic")
        return

    backup_file(rel)

    addition = """

/* === Phase 3: Per-Key Error Heatmap & Targeted Drills (updates5.py) === */
const HEATMAP_ROWS = [
  ['q','w','e','r','t','y','u','i','o','p'],
  ['a','s','d','f','g','h','j','k','l',';'],
  ['z','x','c','v','b','n','m',',','.','/']
];

function getLearnerKeyErrors(studentId) {
  if (!appData.keyErrors) appData.keyErrors = {};
  return appData.keyErrors[studentId] || {};
}

function recordMistypedKey(studentId, expectedChar) {
  if (!studentId || !expectedChar) return;
  const k = expectedChar === ' ' ? 'SPACE' : expectedChar.toLowerCase();
  if (!appData.keyErrors) appData.keyErrors = {};
  if (!appData.keyErrors[studentId]) appData.keyErrors[studentId] = {};
  appData.keyErrors[studentId][k] = (appData.keyErrors[studentId][k] || 0) + 1;
}

// Capture mistyped expected characters on Arena input
(function attachHeatmapTracker() {
  const inp = document.getElementById('hiddenTypingInput');
  if (!inp || inp.dataset.heatmapBound) return;
  inp.dataset.heatmapBound = '1';
  let prevLen = 0;
  inp.addEventListener('input', () => {
    const val = inp.value || '';
    if (val.length > prevLen && currentLesson && signedInLearner) {
      const idx = val.length - 1;
      const expected = currentLesson.text[idx];
      if (expected && val[idx] !== expected) {
        recordMistypedKey(signedInLearner.id, expected);
        saveAppData();
      }
    }
    prevLen = val.length;
  });
})();

function getTopWeakKeys(studentId, limit = 4) {
  const map = getLearnerKeyErrors(studentId);
  return Object.entries(map)
    .filter(([k]) => k !== 'SPACE' && /^[a-z;,./]$/.test(k))
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([k]) => k);
}

function heatmapFillForCount(cnt) {
  if (!cnt) return '#dcfce7';
  if (cnt <= 2) return '#fef08a';
  if (cnt <= 5) return '#fed7aa';
  return '#fecaca';
}

function renderKeyHeatmap() {
  const container = document.getElementById('heatmapContainer');
  const sel = document.getElementById('analyticsLearnerSelect');
  const summary = document.getElementById('heatmapSummaryText');
  if (!container) return;
  if (!sel || !sel.value) {
    container.innerHTML = '<div class="text-xs text-muted">No learner selected.</div>';
    return;
  }
  const errMap = getLearnerKeyErrors(sel.value);
  const weakKeys = getTopWeakKeys(sel.value, 4);
  if (summary) {
    summary.textContent = weakKeys.length
      ? `Top weak keys: ${weakKeys.map(k => k.toUpperCase()).join(', ')}`
      : 'No mistyped keys recorded yet for this learner.';
  }

  const keyW = 46, keyH = 38, gap = 6;
  const rects = [];
  HEATMAP_ROWS.forEach((row, rIdx) => {
    const rowOffset = rIdx * 14;
    row.forEach((k, cIdx) => {
      const cnt = errMap[k] || 0;
      const x = 10 + rowOffset + cIdx * (keyW + gap);
      const y = 10 + rIdx * (keyH + gap);
      rects.push(
        `<rect x="${x}" y="${y}" width="${keyW}" height="${keyH}" rx="6" fill="${heatmapFillForCount(cnt)}" stroke="#94a3b8" stroke-width="1"/>` +
        `<text x="${x + keyW / 2}" y="${y + 18}" text-anchor="middle" font-size="12" font-weight="700" fill="#0f172a">${k.toUpperCase()}</text>` +
        `<text x="${x + keyW / 2}" y="${y + 32}" text-anchor="middle" font-size="9" fill="#475569">${cnt}</text>`
      );
    });
  });

  const svgW = 10 + 10 * (keyW + gap) + 24;
  const svgH = 10 + 3 * (keyH + gap) + 8;
  container.innerHTML = `<svg viewBox="0 0 ${svgW} ${svgH}" style="width:100%;max-width:${svgW}px;height:auto;display:block;">${rects.join('')}</svg>`;
}

function practiceWeakKeysDrill() {
  const sel = document.getElementById('analyticsLearnerSelect');
  const sid = sel ? sel.value : (signedInLearner && signedInLearner.id);
  const keys = getTopWeakKeys(sid, 4);
  const pool = keys.length ? keys : ['f', 'j', 'k', 'd'];
  const tokens = [];
  for (let i = 0; i < 28; i++) {
    const a = pool[i % pool.length];
    const b = pool[(i + 1) % pool.length];
    tokens.push(i % 3 === 0 ? `${a}${b}${a}` : `${a}${b}`);
  }
  const drill = {
    id: 'drill-' + Date.now(),
    title: `Targeted Drill (${pool.map(k => k.toUpperCase()).join(' ')})`,
    category: 'Remedial Drill',
    difficulty: 'Adaptive',
    defaultDuration: 60,
    text: tokens.join(' ')
  };
  currentLesson = drill;
  selectedDurationMinutes = 1;
  document.querySelectorAll('.duration-pill').forEach(b => b.classList.toggle('active', Number(b.dataset.minutes) === 1));
  document.getElementById('lessonMetaBadge').textContent = `${drill.category} • ${drill.difficulty}`;
  switchView('arenaView');
  restartActivity();
  showToast('Loaded targeted weak-key drill!');
}

/* === Phase 4: Printable Individual Report Card & Compact PDF (updates5.py) === */
const _origRenderTeacherAnalytics_u5 = typeof renderTeacherAnalytics === 'function' ? renderTeacherAnalytics : null;
renderTeacherAnalytics = function() {
  if (_origRenderTeacherAnalytics_u5) _origRenderTeacherAnalytics_u5();
  renderKeyHeatmap();
};

const _origRenderGrowthChart_u5 = typeof renderGrowthChart === 'function' ? renderGrowthChart : null;
renderGrowthChart = function() {
  if (_origRenderGrowthChart_u5) _origRenderGrowthChart_u5();
  renderKeyHeatmap();
};

function buildReportCardData() {
  const sel = document.getElementById('analyticsLearnerSelect');
  const stu = (appData.students || []).find(s => s.id === (sel && sel.value)) || signedInLearner;
  if (!stu) return null;
  const allRes = getAllResultsForAnalytics().filter(r => r.studentId === stu.id);
  const sessions = allRes.length;
  const avgWpm = sessions ? Math.round(allRes.reduce((t, r) => t + (r.wpm || 0), 0) / sessions) : 0;
  const bestWpm = sessions ? Math.max(...allRes.map(r => r.wpm || 0)) : 0;
  const avgAcc = sessions ? Math.round(allRes.reduce((t, r) => t + (r.accuracy || 0), 0) / sessions) : 0;
  const bench = getBenchmarks();
  const status = avgWpm >= bench.targetWpm && avgAcc >= bench.targetAcc ? 'On Track' : 'Developing';
  const weakKeys = getTopWeakKeys(stu.id, 4).map(k => k.toUpperCase()).join(', ') || 'None';
  const comment = (document.getElementById('rcTeacherComment')?.value || '').trim();
  return { stu, sessions, avgWpm, bestWpm, avgAcc, status, weakKeys, comment };
}

function openReportCardModal() {
  const data = buildReportCardData();
  if (!data) { showToast('Select a learner first.'); return; }
  document.getElementById('rcMetaLine').textContent = `${data.stu.name} • ${data.stu.className} • Admin No: ${data.stu.adminNo}`;
  document.getElementById('rcBenchmarkBadge').textContent = data.status;
  document.getElementById('rcSessions').textContent = String(data.sessions);
  document.getElementById('rcAvgWpm').textContent = String(data.avgWpm);
  document.getElementById('rcBestWpm').textContent = String(data.bestWpm);
  document.getElementById('rcAvgAcc').textContent = `${data.avgAcc}%`;
  document.getElementById('rcWeakKeys').textContent = data.weakKeys;
  document.getElementById('reportCardModal').classList.add('open');
}

function closeReportCardModal() {
  document.getElementById('reportCardModal').classList.remove('open');
}

function pdfEscape(str) {
  return String(str || '').replace(/\\\\/g, '\\\\\\\\').replace(/\\(/g, '\\\\(').replace(/\\)/g, '\\\\)');
}

function downloadCompactReportPDF() {
  const d = buildReportCardData();
  if (!d) { showToast('Select a learner first.'); return; }
  const lines = [
    'TypeCraft LAN - Learner Typing Report Card',
    `Learner: ${d.stu.name} | Class: ${d.stu.className} | Admin No: ${d.stu.adminNo}`,
    `Status: ${d.status} | Sessions: ${d.sessions}`,
    `Avg WPM: ${d.avgWpm} | Best WPM: ${d.bestWpm} | Avg Accuracy: ${d.avgAcc}%`,
    `Weak Keys: ${d.weakKeys}`,
    `Comment: ${d.comment || 'Keep practicing accuracy daily.'}`
  ];
  let stream = 'BT /F1 12 Tf 40 740 Td 18 TL ';
  lines.forEach((line, idx) => {
    stream += (idx === 0 ? '/F1 15 Tf ' : '/F1 11 Tf ') + `(${pdfEscape(line)}) Tj T* `;
  });
  stream += 'ET';

  const objects = [
    '1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj',
    '2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj',
    '3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj',
    '4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj',
    `5 0 obj << /Length ${stream.length} >> stream\n${stream}\nendstream endobj`
  ];
  let pdf = '%PDF-1.4\\n';
  const offsets = [0];
  objects.forEach(obj => {
    offsets.push(pdf.length);
    pdf += obj + '\\n';
  });
  const xrefPos = pdf.length;
  pdf += `xref\\n0 ${objects.length + 1}\\n0000000000 65535 f \\n`;
  for (let i = 1; i <= objects.length; i++) {
    pdf += String(offsets[i]).padStart(10, '0') + ' 00000 n \\n';
  }
  pdf += `trailer << /Size ${objects.length + 1} /Root 1 0 R >>\\nstartxref\\n${xrefPos}\\n%%EOF`;

  const blob = new Blob([pdf], { type: 'application/pdf' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `report_${d.stu.adminNo || 'learner'}.pdf`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('Compact PDF report downloaded!');
}
"""
    with open(path, "a", encoding="utf-8") as f:
        f.write(addition)
    print(f"  [UPDATED] {rel}")


def main():
    print("=" * 62)
    print("  TypeCraft LAN — Applying updates5.py (Phase 3 & 4)")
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