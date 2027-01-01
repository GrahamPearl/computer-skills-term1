import { renderSimulatedBrowser } from './browser_lab.js';
import { renderCmdLab } from '../cmd_lab.js';
import {
  getState,
  saveState,
  resetState,
  subscribeState,
  signInOneDrive,
  signOutOneDrive,
  updatePassword,
  applyScenarioOverrides,
  toggleUsb
} from '../state.js';

import { getNode, writeFile, listSaveTargets } from '../vfs.js';
import { openSecurityScreen } from '../security-overlay.js';
import { renderExplorer } from './explorer.js';
import { renderWord } from './word.js';
import { renderOneDrive, quickSaveToOneDrive } from './onedrive.js';
import { renderTaskManager } from './taskmgr.js';

const WALLPAPERS = [
  'linear-gradient(135deg, #1b4d89 0%, #3a86ff 45%, #8ecae6 100%)',
  'linear-gradient(135deg, #2b2d42 0%, #4f5d75 50%, #ef8354 100%)',
  'linear-gradient(135deg, #0f5132 0%, #198754 50%, #a3cfbb 100%)',
  'linear-gradient(135deg, #4a148c 0%, #7b1fa2 50%, #e1bee7 100%)'
];

const APP_META = {
  explorer: { title: 'File Explorer', icon: '📁', w: 800, h: 500 },
  word: { title: 'Microsoft Word', icon: '📘', w: 740, h: 540 },
  excel: { title: 'Microsoft Excel', icon: '📗', w: 680, h: 440 },
  notepad: { title: 'Notepad', icon: '📝', w: 520, h: 380 },
  calc: { title: 'Calculator', icon: '🧮', w: 310, h: 410 },
  settings: { title: 'Settings', icon: '⚙️', w: 720, h: 470 },
  onedrive: { title: 'OneDrive', icon: '☁️', w: 660, h: 450 },
  taskmgr: { title: 'Task Manager', icon: '📊', w: 640, h: 400 },
  edge: { title: 'Microsoft Edge (Lab)', icon: '🌐', w: 740, h: 480 },
  snip: { title: 'Snipping Tool', icon: '✂️', w: 540, h: 420 },
  sticky: { title: 'Sticky Notes', icon: '🟨', w: 340, h: 320 },
  cmd: { title: 'Command Prompt / Run', icon: '⬛', w: 620, h: 390 },
  chrome: { title: 'Google Chrome', icon: '🟢', w: 760, h: 500 },
  printqueue: { title: 'Print Queue', icon: '🖨️', w: 600, h: 380 }
};

let windows = [];
let topZ = 100;
let sessionStart = Date.now();
let currentTasksConfig = null;
let selectedDesktopIcon = null;
let dragWinState = null;

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function toast(message) {
  const container = document.getElementById('toast-container');
  if (!container) return;
  const el = document.createElement('div');
  el.className = 'mica';
  el.style.cssText = 'padding:10px 14px;border-radius:8px;font-size:12px;border-left:4px solid var(--accent);max-width:340px;';
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

function triggerDownload(filename, content, mime = 'text/plain;charset=utf-8') {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const KEEP_CONTENT = ['cmd', 'notepad', 'excel', 'sticky', 'snip', 'calc'];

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

export const registerRefreshHook = {
  refreshAll: () => {
    refreshAllWindows();
    renderMissions(currentTasksConfig);
    updateTaskbarStatus();
  }
};

function fileExistsInDrive(driveKey, filename) {
  const root = getNode([driveKey]);
  const walk = (node) => {
    if (!node || !node.children) return false;
    for (const [k, v] of Object.entries(node.children)) {
      if (k === filename && v.type === 'file') return true;
      if (v.type === 'folder' && walk(v)) return true;
    }
    return false;
  };
  return walk(root);
}

export function evaluateMissions(tasksConfig = currentTasksConfig) {
  const s = getState();
  const missions = tasksConfig?.missions || [];
  return missions.map((m) => {
    const rule = m.rule || {};
    let done = false;
    if (rule.type === 'fileExists') {
      done = fileExistsInDrive(rule.drive || 'F:', rule.filename);
    } else if (rule.type === 'onedriveFileExists') {
      done = Boolean(s.onedrive?.files && s.onedrive.files[rule.filename]);
    } else if (rule.type === 'counterMin') {
      done = Number(s[rule.field] || 0) >= Number(rule.min || 1);
    } else if (rule.type === 'browserVisited') {
      const urls = s.browserTelemetry?.visitedUrls || [];
      done = urls.some((u) => u.includes(rule.urlContains || ''));
    } else if (rule.type === 'browserFlow') {
      const tel = s.browserTelemetry || {};
      const urls = tel.visitedUrls || [];
      const queries = tel.searchQueries || [];
      const clicks = tel.clickedLinks || [];
      done =
        urls.some((u) => u.includes('google.com')) &&
        queries.some((q) => q.includes('ms teams') || q.includes('teams')) &&
        clicks.includes('https://www.microsoft.com/en-us/microsoft-teams/log-in');
    } else if (rule.type === 'chromeGuardrail') {
      const tel = s.browserTelemetry || {};
      done = Boolean(tel.chromeOpened && tel.chromeOnboardingDone && !tel.chromeSignedIn && !tel.chromeSetDefault);
    } else if (rule.type === 'cmdCommandsRequired') {
      const used = (s.cmdTelemetry?.commandsUsed || []).map((c) => c.toLowerCase());
      const req = (rule.commands || []).map((c) => c.toLowerCase());
      done = req.every((c) => used.includes(c));
    } else if (rule.type === 'cmdBasicOps') {
      const used = (s.cmdTelemetry?.commandsUsed || []).map((c) => c.toLowerCase());
      done = ['dir', 'cd', 'echo'].every((c) => used.includes(c)) && (used.includes('cls') || used.includes('type'));
    } else if (rule.type === 'telemetry') {
      done = Boolean(s.browserTelemetry?.[rule.field]);
    } else if (rule.type === 'flag') {
      done = Boolean(s.onedrive?.[rule.field] ?? s[rule.field]);
    }
    return { id: m.id, title: m.title, done };
  });
}

export function renderMissions(tasksConfig = currentTasksConfig) {
  currentTasksConfig = tasksConfig || currentTasksConfig;
  const panel = document.getElementById('missions-panel');
  if (!panel) return;
  const results = evaluateMissions(currentTasksConfig);
  const completed = results.filter((r) => r.done).length;
  const scenarios = currentTasksConfig?.scenarios || [];
  const activeScenarioId = getState().settings?.activeScenarioId || '';

  panel.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
      <strong>🎯 Lab Missions (${completed}/${results.length})</strong>
      <div style="display:flex;gap:4px;">
        <button type="button" class="btn" id="sim-export-json" title="Export JSON">JSON</button>
        <button type="button" class="btn" id="sim-export-csv" title="Export CSV">CSV</button>
        <button type="button" class="btn btn-danger" id="sim-reset" title="Reset">Reset</button>
      </div>
    </div>

    ${scenarios.length ? `
      <div style="display:flex;gap:4px;margin-bottom:8px;align-items:center;">
        <select id="sim-scenario-select" aria-label="Teacher scenario" style="flex:1;padding:5px 6px;border-radius:6px;border:1px solid var(--border-color);background:var(--bg-surface);color:var(--text-primary);font-size:11px;">
          <option value="">Teacher drill: None</option>
          ${scenarios.map((sc) => `
            <option value="${escapeHtml(sc.id)}" ${sc.id === activeScenarioId ? 'selected' : ''}>
              ${escapeHtml(sc.label || sc.id)}
            </option>
          `).join('')}
        </select>
        <button type="button" class="btn btn-primary" id="sim-scenario-apply" style="padding:5px 8px;font-size:11px;">Apply</button>
      </div>
    ` : ''}

    <div class="scroll-thin" style="max-height:220px;overflow:auto;display:flex;flex-direction:column;gap:6px;">
      ${results.map((r) => `
        <div style="padding:7px 8px;border-radius:7px;background:${r.done ? 'rgba(15,123,15,0.14)' : 'rgba(128,128,128,0.09)'};display:flex;gap:6px;align-items:flex-start;">
          <span>${r.done ? '✅' : '⬜'}</span>
          <span style="${r.done ? 'text-decoration:line-through;opacity:0.8;' : ''}">${escapeHtml(r.title)}</span>
        </div>
      `).join('')}
    </div>
  `;

  const applyBtn = panel.querySelector('#sim-scenario-apply');
  if (applyBtn) {
    applyBtn.onclick = () => {
      const sel = panel.querySelector('#sim-scenario-select');
      const chosen = scenarios.find((sc) => sc.id === sel?.value);
      if (!chosen) {
        getState().settings.activeScenarioId = '';
        getState().settings.printerOverrides = {};
        saveState();
        toast('Cleared active teacher scenario.');
        return;
      }
      getState().settings.activeScenarioId = chosen.id;
      applyScenarioOverrides(chosen);
      toast(`Applied drill: ${chosen.label || chosen.id}`);
      if (chosen.spawnFrozenApp) {
        openApp('taskmgr', { tasksConfig: currentTasksConfig });
      }
    };
  }

  panel.querySelector('#sim-export-json').onclick = () => {
    const s = getState();
    const report = {
      exportedAt: new Date().toISOString(),
      elapsedSeconds: Math.round((Date.now() - sessionStart) / 1000),
      account: s.onedrive.accountEmail,
      metrics: {
        printedPdfCount: s.printedPdfCount || 0,
        printedPhysicalCount: s.printedPhysicalCount || 0,
        tasksKilled: s.tasksKilled || 0,
        passwordChanged: Boolean(s.onedrive.passwordChanged)
      },
      missions: results
    };
    triggerDownload('win11_sim_report.json', JSON.stringify({ ...identity(), ...report }, null, 2), 'application/json');
    toast('Exported JSON grading report.');
  };

  panel.querySelector('#sim-export-csv').onclick = () => {
    const s = getState();
    const rows = [
      ['mission_id', 'title', 'completed', 'account', 'pdf_exports', 'physical_prints', 'tasks_killed'],
      ...results.map((r) => [
        r.id,
        `"${r.title.replace(/"/g, '""')}"`,
        r.done ? 'TRUE' : 'FALSE',
        s.onedrive.accountEmail,
        s.printedPdfCount || 0,
        s.printedPhysicalCount || 0,
        s.tasksKilled || 0
      ])
    ];
    triggerDownload('win11_sim_report.csv', rows.map((row) => row.join(',')).join('\n'), 'text/csv');
    toast('Exported CSV grading report.');
  };

  panel.querySelector('#sim-reset').onclick = () => {
    if (!confirm('Reset simulator files, OneDrive state, and counters?')) return;
    resetState();
    sessionStart = Date.now();
    windows.forEach((w) => document.getElementById(`win-${w.id}`)?.remove());
    windows = [];
    toast('Simulator reset.');
  };
}

function applyVisualSettings() {
  const s = getState();
  document.body.classList.toggle('dark-mode', Boolean(s.settings.darkMode));
  document.body.style.setProperty('--wallpaper', WALLPAPERS[s.settings.wallpaper] || WALLPAPERS[0]);

  const nightEl = document.getElementById('night-light-overlay');
  if (nightEl) nightEl.style.display = s.settings.nightLight ? 'block' : 'none';

  const brightEl = document.getElementById('brightness-overlay');
  if (brightEl) {
    const b = Number(s.settings.brightness ?? 100);
    brightEl.style.opacity = String(Math.max(0, (100 - b) / 140));
  }
}

function updateTaskbarStatus() {
  const s = getState();
  const wifiBtn = document.getElementById('tb-wifi');
  const usbBtn = document.getElementById('tb-usb');
  const pqBtn = document.getElementById('tb-queue');
  const clockEl = document.getElementById('tb-clock');

  if (wifiBtn) wifiBtn.textContent = s.settings.wifi ? '📶' : '🚫';
  if (usbBtn) usbBtn.style.opacity = s.vfs['F:']?.mounted ? '1' : '0.35';
  if (pqBtn) {
    const count = (s.printJobs || []).length;
    pqBtn.classList.toggle('hidden', count === 0);
    pqBtn.textContent = `🖨️ ${count}`;
  }
  if (clockEl) {
    const now = new Date();
    clockEl.innerHTML = `<div>${now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</div><div class="muted" style="font-size:10px;">${now.toLocaleDateString()}</div>`;
  }
}

function renderDesktop() {
  const desktop = document.getElementById('desktop');
  if (!desktop) return;
  const icons = [
    ['explorer', 'This PC', '💻', { path: ['THIS_PC'] }],
    ['word', 'Word', '📘', {}],
    ['excel', 'Excel', '📗', {}],
    ['onedrive', 'OneDrive', '☁️', {}],
    ['edge', 'Edge', '🌐', {}],
    ['snip', 'Snipping Tool', '✂️', {}],
    ['sticky', 'Sticky Notes', '🟨', {}],
    ['cmd', 'CMD / Run', '⬛', {}],
    ['chrome', 'Chrome', '🟢', {}],
    ['taskmgr', 'Task Manager', '📊', {}],
    ['notepad', 'Notepad', '📝', {}],
    ['calc', 'Calculator', '🧮', {}],
    ['settings', 'Settings', '⚙️', {}]
  ];

  desktop.innerHTML = icons.map(([app, label, icon]) => `
    <div class="desktop-icon ${selectedDesktopIcon === app ? 'selected' : ''}" data-app="${app}">
      <div style="font-size:30px;line-height:1;">${icon}</div>
      <div>${escapeHtml(label)}</div>
    </div>
  `).join('');

  desktop.onclick = () => {
    selectedDesktopIcon = null;
    document.getElementById('start-menu')?.classList.add('hidden');
    document.getElementById('context-menu')?.classList.add('hidden');
    renderDesktop();
  };

  desktop.querySelectorAll('.desktop-icon').forEach((el) => {
    const app = el.dataset.app;
    el.onclick = (e) => {
      e.stopPropagation();
      selectedDesktopIcon = app;
      renderDesktop();
    };
    el.ondblclick = (e) => {
      e.stopPropagation();
      openApp(app, app === 'explorer' ? { path: ['THIS_PC'] } : {});
    };
  });
}

function toggleStartMenu() {
  const menu = document.getElementById('start-menu');
  if (!menu) return;
  menu.classList.toggle('hidden');
  if (menu.classList.contains('hidden')) return;

  const apps = Object.entries(APP_META);
  menu.innerHTML = `
    <input id="start-filter" type="text" placeholder="Search apps or tools..." style="width:100%;padding:8px 12px;border-radius:999px;border:1px solid var(--border-color);margin-bottom:12px;" />
    <div id="start-grid" style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;max-height:260px;overflow:auto;" class="scroll-thin"></div>
  `;

  const paint = (q = '') => {
    const grid = menu.querySelector('#start-grid');
    const filtered = apps.filter(([, meta]) => meta.title.toLowerCase().includes(q.toLowerCase()));
    grid.innerHTML = filtered.map(([key, meta]) => `
      <button type="button" class="btn" data-open="${key}" style="display:flex;flex-direction:column;align-items:center;gap:4px;padding:10px;">
        <span style="font-size:22px;">${meta.icon}</span>
        <span style="font-size:11px;">${escapeHtml(meta.title)}</span>
      </button>
    `).join('');
    grid.querySelectorAll('[data-open]').forEach((b) => {
      b.onclick = () => {
        menu.classList.add('hidden');
        openApp(b.dataset.open);
      };
    });
  };

  paint('');
  menu.querySelector('#start-filter').oninput = (e) => paint(e.target.value);
}

function renderTaskbar() {
  const tb = document.getElementById('taskbar');
  if (!tb) return;
  tb.innerHTML = `
    <div style="display:flex;align-items:center;gap:6px;">
      <button type="button" class="btn" id="tb-start" title="Start">⊞</button>
      <button type="button" class="btn" data-tb="explorer" title="File Explorer">📁</button>
      <button type="button" class="btn" data-tb="word" title="Word">📘</button>
      <button type="button" class="btn" data-tb="onedrive" title="OneDrive">☁️</button>
      <button type="button" class="btn" data-tb="edge" title="Edge">🌐</button>
      <button type="button" class="btn" data-tb="snip" title="Snipping Tool">✂️</button>
      <button type="button" class="btn" data-tb="cmd" title="CMD / Run">⬛</button>
      <button type="button" class="btn" data-tb="settings" title="Settings">⚙️</button>
    </div>
    <div style="display:flex;align-items:center;gap:8px;font-size:12px;">
      <button type="button" class="btn" id="tb-cad" title="Simulated Ctrl+Alt+Del">Ctrl+Alt+Del</button>
      <button type="button" class="btn hidden" id="tb-queue" title="Print Queue">🖨️</button>
      <button type="button" class="btn" id="tb-usb" title="Toggle USB (F:)">🔌</button>
      <button type="button" class="btn" id="tb-wifi" title="Network">📶</button>
      <div id="tb-clock" style="text-align:right;line-height:1.15;"></div>
    </div>
  `;

  tb.querySelector('#tb-start').onclick = toggleStartMenu;
  tb.querySelectorAll('[data-tb]').forEach((b) => {
    b.onclick = () => openApp(b.dataset.tb);
  });
  tb.querySelector('#tb-cad').onclick = () => openSecurityScreen(currentTasksConfig);
  tb.querySelector('#tb-usb').onclick = () => {
    toast(toggleUsb() ? 'USB Drive (F:) connected.' : 'USB Drive (F:) safely ejected.');
  };
  tb.querySelector('#tb-wifi').onclick = () => openApp('settings', { tab: 'network' });
  tb.querySelector('#tb-queue').onclick = () => openApp('printqueue');
  updateTaskbarStatus();
}

function renderAppBody(win, body) {
  if (win.appType === 'explorer') return renderExplorer(win, body);
  if (win.appType === 'word') return renderWord(win, body);
  if (win.appType === 'onedrive') return renderOneDrive(win, body);
  if (win.appType === 'taskmgr') return renderTaskManager(win, body);
  if (win.appType === 'edge') return renderSimulatedBrowser(win, body, 'edge');
  if (win.appType === 'chrome') return renderSimulatedBrowser(win, body, 'chrome');
  if (win.appType === 'snip') return renderSnippingTool(win, body);
  if (win.appType === 'sticky') return renderStickyNotes(win, body);
  if (win.appType === 'cmd') return renderCmdLab(win, body);
  if (win.appType === 'excel') return renderExcel(win, body);
  if (win.appType === 'notepad') return renderNotepad(win, body);
  if (win.appType === 'calc') return renderCalc(win, body);
  if (win.appType === 'settings') return renderSettings(win, body);
  if (win.appType === 'printqueue') return renderPrintQueue(win, body);
}

export function openApp(appType, opts = {}) {
  if (appType === 'pdf') { appType = 'word'; opts = { ...opts, readOnly: true }; }
  const meta = APP_META[appType] || APP_META.notepad;
  const id = `win_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
  const offset = (windows.length % 7) * 22;
  const win = {
    id,
    appType,
    title: opts.fileName ? `${opts.fileName} — ${meta.title}` : meta.title,
    icon: meta.icon,
    x: Math.min(window.innerWidth - meta.w - 20, Math.max(16, 70 + offset)),
    y: Math.min(window.innerHeight - meta.h - 68, Math.max(14, 34 + offset)),
    w: meta.w,
    h: meta.h,
    z: ++topZ,
    maximized: false,
    opts: { ...opts }
  };
  windows.push(win);

  const layer = document.getElementById('windows-layer');
  const frame = document.createElement('div');
  frame.id = `win-${win.id}`;
  frame.className = 'win-frame mica';
  frame.style.cssText = `left:${win.x}px;top:${win.y}px;width:${win.w}px;height:${win.h}px;z-index:${win.z};`;
  frame.onmousedown = () => {
    win.z = ++topZ;
    frame.style.zIndex = String(win.z);
  };

  frame.innerHTML = `
    <div class="win-titlebar">
      <span>${win.icon} ${escapeHtml(win.title)}</span>
      <div class="win-controls">
        <button type="button" class="win-btn max">□</button>
        <button type="button" class="win-btn close">✕</button>
      </div>
    </div>
    <div id="body-${win.id}" class="win-body"></div>
  `;

  layer.appendChild(frame);

  frame.querySelector('.win-btn.close').onclick = () => {
    windows = windows.filter((x) => x.id !== win.id);
    frame.remove();
  };

  frame.querySelector('.win-btn.max').onclick = () => {
    win.maximized = !win.maximized;
    if (win.maximized) {
      frame.style.cssText = `left:0;top:0;width:100vw;height:calc(100vh - 48px);border-radius:0;z-index:${++topZ};`;
    } else {
      frame.style.cssText = `left:${win.x}px;top:${win.y}px;width:${win.w}px;height:${win.h}px;border-radius:var(--radius-window);z-index:${++topZ};`;
    }
  };

  frame.querySelector('.win-titlebar').onmousedown = (e) => {
    if (e.target.closest('.win-btn') || win.maximized) return;
    dragWinState = { id: win.id, sx: e.clientX, sy: e.clientY, ox: win.x, oy: win.y };
  };

  renderAppBody(win, frame.querySelector(`#body-${win.id}`));
  return win;
}

/* --- Additional Utilities --- */
function renderEdge(win, body) {
  body.innerHTML = `
    <div style="display:flex;gap:6px;padding:8px;border-bottom:1px solid var(--border-color);font-size:12px;">
      <input id="edge-url" value="https://portal.school.edu.za/handouts" style="flex:1;padding:6px 10px;border-radius:999px;border:1px solid var(--border-color);" />
      <button type="button" class="btn btn-primary" id="edge-go">Go</button>
    </div>
    <div style="padding:18px;font-size:13px;display:flex;flex-direction:column;gap:12px;">
      <div style="font-size:18px;font-weight:600;">School Portal — Simulated Downloads</div>
      <div class="muted">Download files to <code>C:\\Users\\Learner\\Downloads</code>, then move them in File Explorer to <code>S:</code> or <code>F:</code>.</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn btn-primary" id="dl-syllabus">⬇️ Download Syllabus_2027.docx</button>
        <button type="button" class="btn" id="dl-data">⬇️ Download Marks_Sample.xlsx</button>
        <button type="button" class="btn" id="open-dl">Open Downloads Folder</button>
      </div>
    </div>
  `;
  body.querySelector('#edge-go').onclick = () => toast(`Loaded ${body.querySelector('#edge-url').value}`);
  body.querySelector('#dl-syllabus').onclick = () => {
    const res = writeFile(['C:', 'Users', 'Learner', 'Downloads'], 'Syllabus_2027.docx', {
      type: 'file', app: 'word', size: '16 KB', content: '2027 Practical Assessment Syllabus.'
    });
    toast(res.ok ? 'Downloaded Syllabus_2027.docx to Downloads.' : res.error);
  };
  body.querySelector('#dl-data').onclick = () => {
    const res = writeFile(['C:', 'Users', 'Learner', 'Downloads'], 'Marks_Sample.xlsx', {
      type: 'file', app: 'excel', size: '14 KB', content: '[["Learner","Score"],["A01","82"],["A02","91"]]'
    });
    toast(res.ok ? 'Downloaded Marks_Sample.xlsx to Downloads.' : res.error);
  };
  body.querySelector('#open-dl').onclick = () => openApp('explorer', { path: ['C:', 'Users', 'Learner', 'Downloads'] });
}

function renderSnippingTool(win, body) {
  body.innerHTML = `
    <div style="padding:12px;display:flex;flex-direction:column;gap:10px;font-size:12px;height:100%;">
      <div style="display:flex;gap:8px;align-items:center;">
        <button type="button" class="btn btn-primary" id="snip-new">New Snip</button>
        <button type="button" class="btn" id="snip-save">Save to Documents</button>
      </div>
      <textarea id="snip-note" style="flex:1;padding:12px;border-radius:8px;border:1px solid var(--border-color);font-family:monospace;" placeholder="Simulated screen capture notes or error screenshot summary..."></textarea>
    </div>
  `;
  body.querySelector('#snip-new').onclick = () => {
    const s = getState();
    body.querySelector('#snip-note').value = `Snip @ ${new Date().toLocaleTimeString()}\nWi-Fi: ${s.settings.wifi ? 'On' : 'Off'} | USB F: ${s.vfs['F:'].mounted ? 'Mounted' : 'Ejected'} | OneDrive: ${s.onedrive.signedIn ? s.onedrive.accountEmail : 'Signed out'}`;
  };
  body.querySelector('#snip-save').onclick = () => {
    const name = `Snip_${Date.now().toString().slice(-4)}.txt`;
    const res = writeFile(['C:', 'Users', 'Learner', 'Documents'], name, {
      type: 'file', app: 'notepad', size: '4 KB', content: body.querySelector('#snip-note').value
    });
    toast(res.ok ? `Saved ${name} to Documents.` : res.error);
  };
}

function renderStickyNotes(win, body) {
  const s = getState();
  body.innerHTML = `
    <textarea style="flex:1;border:0;padding:14px;background:#fff3a8;color:#222;font-size:13px;resize:none;outline:none;">${escapeHtml(s.stickyNote || '• Check S: drive before saving\n• Safely eject F: USB\n• Ctrl+Alt+Del for Task Manager')}</textarea>
  `;
  body.querySelector('textarea').oninput = (e) => {
    s.stickyNote = e.target.value;
    saveState();
  };
}

function renderCmd(win, body) {
  body.innerHTML = `
    <div style="background:#111;color:#d6ffd6;font-family:Consolas,monospace;font-size:12px;padding:12px;height:100%;display:flex;flex-direction:column;gap:8px;">
      <div id="cmd-out" class="scroll-thin" style="flex:1;overflow:auto;white-space:pre-wrap;">Microsoft Windows [Sim 11.0]\nType "help" for commands (taskmgr, calc, notepad, ipconfig, clear).\n</div>
      <form id="cmd-form" style="display:flex;gap:6px;">
        <span>C:\\Users\\Learner&gt;</span>
        <input id="cmd-in" style="flex:1;background:transparent;color:#fff;border:0;outline:none;font-family:inherit;" autofocus />
      </form>
    </div>
  `;
  const out = body.querySelector('#cmd-out');
  body.querySelector('#cmd-form').onsubmit = (e) => {
    e.preventDefault();
    const inp = body.querySelector('#cmd-in');
    const cmd = inp.value.trim().toLowerCase();
    inp.value = '';
    if (!cmd) return;
    if (cmd === 'help') out.textContent += '\nCommands: help, ipconfig, taskmgr, calc, notepad, clear';
    else if (cmd === 'ipconfig') out.textContent += `\nEthernet/Wi-Fi: ${getState().settings.wifi ? '192.168.10.42 (S: Mapped)' : 'Media disconnected'}`;
    else if (cmd === 'taskmgr') openApp('taskmgr');
    else if (cmd === 'calc') openApp('calc');
    else if (cmd === 'notepad') openApp('notepad');
    else if (cmd === 'clear') out.textContent = '';
    else out.textContent += `\n'${cmd}' is not recognized.`;
    out.scrollTop = out.scrollHeight;
  };
}

function saveAs(win, fallback, app, content, choose) {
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

function renderCalc(win, body) {
  let expr = win.opts.expr || '0';
  body.innerHTML = `
    <div style="padding:12px;display:flex;flex-direction:column;gap:8px;height:100%;">
      <div id="calc-out" style="padding:12px;border-radius:8px;background:rgba(128,128,128,0.12);text-align:right;font-size:22px;font-weight:600;">${escapeHtml(expr)}</div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;flex:1;">
        ${['7','8','9','/','4','5','6','*','1','2','3','-','C','0','=','+'].map((k) => `<button type="button" class="btn" data-k="${k}">${k}</button>`).join('')}
      </div>
    </div>
  `;
  const out = body.querySelector('#calc-out');
  body.querySelectorAll('[data-k]').forEach((b) => {
    b.onclick = () => {
      const k = b.dataset.k;
      if (k === 'C') expr = '0';
      else if (k === '=') {
        try { expr = String(Function(`"use strict";return (${expr})`)()); } catch { expr = 'Error'; }
      } else expr = expr === '0' || expr === 'Error' ? k : expr + k;
      win.opts.expr = expr;
      out.textContent = expr;
    };
  });
}

function renderSettings(win, body) {
  const s = getState();
  const tab = win.opts.tab || 'display';
  body.innerHTML = `
    <div style="display:flex;height:100%;font-size:12px;">
      <aside style="width:180px;border-right:1px solid var(--border-color);padding:8px;display:flex;flex-direction:column;gap:4px;">
        <button type="button" class="btn ${tab==='display'?'btn-primary':''}" data-tab="display">Display</button>
        <button type="button" class="btn ${tab==='personal'?'btn-primary':''}" data-tab="personal">Personalization</button>
        <button type="button" class="btn ${tab==='network'?'btn-primary':''}" data-tab="network">Network & S:</button>
        <button type="button" class="btn ${tab==='usb'?'btn-primary':''}" data-tab="usb">USB (F:)</button>
        <button type="button" class="btn ${tab==='account'?'btn-primary':''}" data-tab="account">Accounts & Password</button>
      </aside>
      <div style="flex:1;padding:18px;overflow:auto;display:flex;flex-direction:column;gap:12px;">
        ${tab === 'display' ? `
          <label style="display:flex;justify-content:space-between;"><span>Night Light</span><input type="checkbox" id="set-nl" ${s.settings.nightLight?'checked':''} /></label>
          <label style="display:flex;flex-direction:column;gap:4px;"><span>Brightness (${s.settings.brightness}%)</span><input type="range" min="30" max="100" id="set-br" value="${s.settings.brightness}" /></label>
        ` : tab === 'personal' ? `
          <label style="display:flex;justify-content:space-between;"><span>Dark Mode</span><input type="checkbox" id="set-dm" ${s.settings.darkMode?'checked':''} /></label>
          <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:8px;">
            ${WALLPAPERS.map((wp, i) => `<div data-wp="${i}" style="height:56px;border-radius:8px;cursor:pointer;background:${wp};border:${s.settings.wallpaper===i?'3px solid var(--accent)':'1px solid var(--border-color)'};"></div>`).join('')}
          </div>
        ` : tab === 'network' ? `
          <label style="display:flex;justify-content:space-between;"><span>Wi-Fi (controls S: Network Drive)</span><input type="checkbox" id="set-wifi" ${s.settings.wifi?'checked':''} /></label>
        ` : tab === 'usb' ? `
          <div>USB Drive (F:): <strong>${s.vfs['F:'].mounted ? 'Connected' : 'Ejected'}</strong></div>
          <button type="button" class="btn btn-primary" id="set-usb-btn">${s.vfs['F:'].mounted ? 'Safely Eject F:' : 'Reconnect F:'}</button>
        ` : `
          <div>OneDrive Account: <strong>${escapeHtml(s.onedrive.accountEmail)}</strong> (${s.onedrive.signedIn ? 'Signed in' : 'Signed out'})</div>
          <div style="display:flex;gap:8px;">
            <button type="button" class="btn btn-primary" id="set-od-toggle">${s.onedrive.signedIn ? 'Sign out' : 'Sign in'}</button>
          </div>
          <form id="set-pwd-form" style="display:flex;flex-direction:column;gap:8px;max-width:300px;">
            <input type="password" name="cur" placeholder="Current password" required style="padding:6px;border-radius:6px;border:1px solid var(--border-color);" />
            <input type="password" name="nxt" placeholder="New password (min 4)" required minlength="4" style="padding:6px;border-radius:6px;border:1px solid var(--border-color);" />
            <button type="submit" class="btn">Change Password</button>
          </form>
        `}
      </div>
    </div>
  `;

  body.querySelectorAll('[data-tab]').forEach((b) => {
    b.onclick = () => {
      win.opts.tab = b.dataset.tab;
      renderSettings(win, body);
    };
  });
  body.querySelector('#set-nl')?.addEventListener('change', (e) => { s.settings.nightLight = e.target.checked; saveState(); });
  body.querySelector('#set-br')?.addEventListener('input', (e) => { s.settings.brightness = Number(e.target.value); e.target.previousElementSibling.textContent = `Brightness (${e.target.value}%)`; saveState(); });
  body.querySelector('#set-dm')?.addEventListener('change', (e) => { s.settings.darkMode = e.target.checked; saveState(); });
  body.querySelectorAll('[data-wp]').forEach((d) => {
    d.onclick = () => { s.settings.wallpaper = Number(d.dataset.wp); saveState(); renderSettings(win, body); };
  });
  body.querySelector('#set-wifi')?.addEventListener('change', (e) => { s.settings.wifi = e.target.checked; saveState(); });
  body.querySelector('#set-usb-btn')?.addEventListener('click', () => {
    toggleUsb();
    renderSettings(win, body);
  });
  body.querySelector('#set-od-toggle')?.addEventListener('click', () => {
    if (s.onedrive.signedIn) signOutOneDrive();
    else openApp('onedrive');
    renderSettings(win, body);
  });
  body.querySelector('#set-pwd-form')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const ok = updatePassword(String(fd.get('cur')), String(fd.get('nxt')));
    toast(ok ? 'Password changed.' : 'Current password did not match.');
    if (ok) e.target.reset();
  });
}

function renderPrintQueue(win, body) {
  const s = getState();
  const jobs = s.printJobs || [];
  body.innerHTML = `
    <div style="padding:12px;display:flex;flex-direction:column;gap:8px;font-size:12px;height:100%;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong>Print Queue & History</strong>
        <button type="button" class="btn" id="pq-clear">Clear</button>
      </div>
      <div class="scroll-thin" style="flex:1;overflow:auto;display:flex;flex-direction:column;gap:6px;">
        ${jobs.length === 0 ? '<div class="muted">No print jobs recorded.</div>' : jobs.map((j) => `
          <div style="padding:8px 10px;border:1px solid var(--border-color);border-radius:8px;display:flex;justify-content:space-between;">
            <div><strong>${escapeHtml(j.doc)}</strong> (${j.copies}x)<div class="muted" style="font-size:11px;">${escapeHtml(j.printer)} • ${escapeHtml(j.time)}</div></div>
            <span>${escapeHtml(j.status)}</span>
          </div>
        `).join('')}
      </div>
    </div>
  `;
  body.querySelector('#pq-clear').onclick = () => {
    s.printJobs = [];
    saveState();
    renderPrintQueue(win, body);
  };
}

export function renderShell(tasksConfig) {
  currentTasksConfig = tasksConfig;
  document.addEventListener('click', (e) => {
    const menu = document.getElementById('context-menu');
    if (menu && !menu.contains(e.target)) menu.classList.add('hidden');
  });
  renderDesktop();
  renderTaskbar();
  renderMissions(tasksConfig);

  window.addEventListener('mousemove', (e) => {
    if (!dragWinState) return;
    const win = windows.find((w) => w.id === dragWinState.id);
    const el = document.getElementById(`win-${dragWinState.id}`);
    if (!win || !el) return;
    win.x = dragWinState.ox + (e.clientX - dragWinState.sx);
    win.y = Math.max(0, dragWinState.oy + (e.clientY - dragWinState.sy));
    el.style.left = `${win.x}px`;
    el.style.top = `${win.y}px`;
  });

  window.addEventListener('mouseup', () => {
    dragWinState = null;
  });

  subscribeState(() => {
    applyVisualSettings();
    updateTaskbarStatus();
    renderMissions(currentTasksConfig);
    refreshAllWindows();
    submitProgress();
  });

  applyVisualSettings();
}