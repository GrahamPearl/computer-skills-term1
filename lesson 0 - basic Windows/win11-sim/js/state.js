const STORAGE_KEY = 'win11_sim_modular_state_v1';
const listeners = new Set();

let state = null;
let seedCache = null;
let undoStack = [];
let storageKey = STORAGE_KEY;
export function setStateUser(id) { storageKey = `${STORAGE_KEY}_${id}`; }

function hashSecret(raw) {
  let h = 2166136261;
  for (let i = 0; i < raw.length; i += 1) {
    h ^= raw.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return `fnv1a_${(h >>> 0).toString(16)}`;
}

function buildDefaultState(seed = {}) {
  const drives = seed.drives || {
    'C:': {
      label: 'Local Disk (C:)',
      type: 'hdd',
      mounted: true,
      children: {
        Users: {
          type: 'folder',
          children: {
            Learner: {
              type: 'folder',
              children: {
                Documents: {
                  type: 'folder',
                  children: {
                    'Resume.docx': {
                      type: 'file',
                      app: 'word',
                      size: '18 KB',
                      content: 'Learner Resume\n\nSkills: Word, Excel, Drive Transfers, PDF Export.'
                    },
                    'Budget_2026.xlsx': {
                      type: 'file',
                      app: 'excel',
                      size: '24 KB',
                      content: JSON.stringify([['Item', 'Jan', 'Feb'], ['Lab Fee', '50', '50']])
                    }
                  }
                },
                Desktop: { type: 'folder', children: {} },
                Downloads: { type: 'folder', children: {} }
              }
            }
          }
        }
      }
    },
    'S:': {
      label: 'Shared Network (S:)',
      type: 'network',
      mounted: true,
      children: { Team_Projects: { type: 'folder', children: {} } }
    },
    'F:': {
      label: 'USB Drive (F:)',
      type: 'usb',
      mounted: true,
      children: {}
    }
  };

  return {
    vfs: structuredClone(drives),
    recycleBin: [],
    printJobs: [],
    printedPdfCount: 0,
    printedPhysicalCount: 0,
    tasksKilled: 0,
    frozenProcesses: [
      { pid: 4812, name: 'WINWORD.EXE (Lab Sample)', status: 'Not Responding', memoryMB: 312 }
    ],
    locked: false,
    onedrive: {
      signedIn: false,
      accountEmail: 'learner@school.edu.za',
      displayName: 'Learner Account',
      passwordHash: hashSecret('Pass123!'),
      passwordChanged: false,
      lastSync: null,
      files: {
        'Class_Notes.docx': {
          type: 'file',
          app: 'word',
          size: '11 KB',
          content: 'Synced OneDrive note from previous session.'
        }
      }
    },
    settings: {
      darkMode: false,
      nightLight: false,
      brightness: 100,
      wifi: true,
      wallpaper: 0,
      printerOverrides: {}
    }
  };
}

export function loadState(seed = {}) {
  seedCache = seed;
  try {
    const raw = localStorage.getItem(storageKey);
    state = raw ? { ...buildDefaultState(seed), ...JSON.parse(raw) } : buildDefaultState(seed);
  } catch {
    state = buildDefaultState(seed);
  }
  return state;
}

export function getState() {
  if (!state) state = buildDefaultState(seedCache || {});
  return state;
}

export function subscribeState(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function saveState() {
  try {
    localStorage.setItem(storageKey, JSON.stringify(state));
  } catch {
    // Ignore storage quota errors in restricted LAN profiles
  }
  listeners.forEach((fn) => fn(state));
}

export function resetState() {
  undoStack = [];
  const who = state?.studentSession;
  state = buildDefaultState(seedCache || {});
  state.studentSession = who;
  saveState();
  return state;
}

export function pushUndo() {
  undoStack.push(JSON.stringify([getState().vfs, getState().recycleBin]));
  if (undoStack.length > 25) undoStack.shift();
}

export function popUndo() {
  if (!undoStack.length) return false;
  [getState().vfs, getState().recycleBin] = JSON.parse(undoStack.pop());
  saveState();
  return true;
}

export function setLocked(locked) {
  getState().locked = Boolean(locked);
  if (locked) getState().lockCount = (getState().lockCount || 0) + 1;
  saveState();
}

export function signInOneDrive(email, password) {
  const od = getState().onedrive;
  const cleanEmail = (email || '').trim();
  if (!cleanEmail || !password) return { ok: false, error: 'Enter both email and password.' };
  if (od.passwordHash && hashSecret(password) !== od.passwordHash) {
    return { ok: false, error: 'Incorrect password for this account.' };
  }
  od.accountEmail = cleanEmail;
  od.signedIn = true;
  od.lastSync = new Date().toLocaleTimeString();
  saveState();
  return { ok: true };
}

export function signOutOneDrive() {
  const od = getState().onedrive;
  od.signedIn = false;
  saveState();
}

export function updatePassword(currentPassword, nextPassword) {
  const od = getState().onedrive;
  if (!nextPassword || nextPassword.length < 4) return false;
  if (od.passwordHash && hashSecret(currentPassword) !== od.passwordHash) return false;
  od.passwordHash = hashSecret(nextPassword);
  od.passwordChanged = true;
  od.lastSync = new Date().toLocaleTimeString();
  saveState();
  return true;
}

export function saveFileToOneDrive(filename, fileObj) {
  const od = getState().onedrive;
  if (!od.signedIn) return { ok: false, error: 'Sign in to OneDrive first.' };
  od.files[filename] = structuredClone(fileObj);
  od.lastSync = new Date().toLocaleTimeString();
  saveState();
  return { ok: true };
}

export function injectFrozenTask(name = 'EXCEL.EXE (Frozen Macro)', pid = null) {
  const s = getState();
  s.frozenProcesses.push({
    pid: pid || Math.floor(5000 + Math.random() * 4000),
    name,
    status: 'Not Responding',
    memoryMB: Math.floor(180 + Math.random() * 420)
  });
  saveState();
}

export function killTaskByPid(pid) {
  const s = getState();
  const idx = s.frozenProcesses.findIndex((p) => p.pid === pid);
  if (idx === -1) return false;
  s.frozenProcesses.splice(idx, 1);
  s.tasksKilled = (s.tasksKilled || 0) + 1;
  saveState();
  return true;
}

export function applyScenarioOverrides(scenario = {}) {
  const s = getState();
  if (scenario.printerOverride && typeof scenario.printerOverride === 'object') {
    s.settings.printerOverrides = {
      ...(s.settings.printerOverrides || {}),
      ...scenario.printerOverride
    };
  }
  if (scenario.spawnFrozenApp) {
    const labelMap = {
      word: 'WINWORD.EXE (Frozen Print Spool)',
      excel: 'EXCEL.EXE (Frozen Macro)',
      edge: 'msedge.exe (Unresponsive Tab)'
    };
    injectFrozenTask(labelMap[scenario.spawnFrozenApp] || `${String(scenario.spawnFrozenApp).toUpperCase()}.EXE (Not Responding)`);
  }
  saveState();
}
export function toggleUsb() {
  const s = getState();
  s.vfs['F:'].mounted = !s.vfs['F:'].mounted;
  if (!s.vfs['F:'].mounted) s.usbEjectCount = (s.usbEjectCount || 0) + 1;
  saveState();
  return s.vfs['F:'].mounted;
}
