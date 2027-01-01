import { mountWindows11LoginGate } from './auth.js';
import { loadState, saveState, resetState, getState } from './state.js';
import { openSecurityScreen, closeSecurityScreen } from './security-overlay.js';
import { openApp, renderShell, renderMissions } from './apps/utilities.js';

async function loadJson(path) {
  const res = await fetch(path);
  return res.json();
}

async function boot() {
  const [tasksConfig, printersConfig, vfsSeed] = await Promise.all([
    loadJson('./data/tasks.json'),
    loadJson('./data/printers.json'),
    loadJson('./data/vfs-seed.json')
  ]);

  loadState(vfsSeed);
  window.__SIM__ = { tasksConfig, printersConfig, openApp, resetState, getState };

  renderShell(tasksConfig, printersConfig);
  renderMissions(tasksConfig);
  saveState();

  window.addEventListener('keydown', (e) => {
    const isSecShortcut =
      (e.ctrlKey && e.altKey && (e.key === 'Delete' || e.key === 'End')) ||
      (e.altKey && e.shiftKey && e.key === 'Delete');
    if (isSecShortcut) {
      e.preventDefault();
      openSecurityScreen(tasksConfig);
    } else if (e.ctrlKey && e.shiftKey && e.key === 'Escape') {
      e.preventDefault();
      openApp('taskmgr', { tasksConfig });
    } else if (e.key === 'Escape') {
      closeSecurityScreen();
    }
  });
}

boot();