import { mountWindows11LoginGate } from './auth.js';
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
