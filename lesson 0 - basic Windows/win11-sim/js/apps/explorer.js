import { getState, saveState, popUndo, pushUndo } from '../state.js';
import {
  isDriveAvailable,
  getFolderChildren,
  createFolder,
  transferEntry,
  deleteToRecycleBin,
  renameEntry,
  compressToZip,
  extractZip
} from '../vfs.js';
import { openApp, toast, registerRefreshHook } from './utilities.js';

const explorerSelection = new Map();
const explorerClipboard = { action: null, path: null, name: null };
let draggedEntry = null;

function pathKey(pathArr) {
  return JSON.stringify(pathArr || []);
}

function escapeAttr(val) {
  return String(val)
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function hideContextMenu() {
  document.getElementById('context-menu')?.classList.add('hidden');
}

function showContextMenu(x, y, items) {
  const menu = document.getElementById('context-menu');
  if (!menu) return;
  menu.innerHTML = items
    .map((it) => {
      if (it.divider) {
        return `<div style="height:1px;background:var(--border-color);margin:4px 0;"></div>`;
      }
      return `
        <button type="button" data-idx="${it.id}" style="
          width:100%;display:flex;justify-content:space-between;align-items:center;
          padding:6px 10px;border:0;border-radius:6px;background:transparent;
          color:${it.danger ? 'var(--danger)' : 'var(--text-primary)'};
          font-size:12px;cursor:pointer;text-align:left;
        ">
          <span>${escapeAttr(it.label)}</span>
          <span class="muted" style="font-size:10px;">${escapeAttr(it.shortcut || '')}</span>
        </button>
      `;
    })
    .join('');

  menu.style.left = `${Math.min(x, window.innerWidth - 210)}px`;
  menu.style.top = `${Math.min(y, window.innerHeight - 260)}px`;
  menu.classList.remove('hidden');

  items.forEach((it) => {
    if (it.divider) return;
    const btn = menu.querySelector(`[data-idx="${it.id}"]`);
    if (btn) {
      btn.onmouseenter = () => {
        btn.style.background = it.danger ? 'rgba(196,43,28,0.14)' : 'rgba(0,103,192,0.14)';
      };
      btn.onmouseleave = () => {
        btn.style.background = 'transparent';
      };
      btn.onclick = () => {
        hideContextMenu();
        it.onClick();
      };
    }
  });
}

function entryIcon(name, item) {
  if (item.type === 'folder') return '📁';
  if (item.app === 'zip' || name.toLowerCase().endsWith('.zip')) return '🗜️';
  if (item.app === 'word') return '📘';
  if (item.app === 'excel') return '📗';
  if (item.app === 'pdf') return '📕';
  return '📄';
}

export function renderExplorer(win, body) {
  const s = getState();
  const path = Array.isArray(win.opts.path) && win.opts.path.length
    ? win.opts.path
    : ['C:', 'Users', 'Learner', 'Documents'];
  win.opts.path = path;

  const isThisPC = path[0] === 'THIS_PC';
  const isRecycle = path[0] === 'RECYCLE_BIN';
  const driveCheck = !isThisPC && !isRecycle ? isDriveAvailable(path[0]) : { ok: true };
  const selected = explorerSelection.get(win.id) || null;

  const breadcrumb = isThisPC
    ? 'This PC'
    : isRecycle
      ? 'Recycle Bin'
      : ['This PC', ...path].join(' > ');

  let gridHtml = '';
  if (isThisPC) {
    gridHtml = `
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px;padding:14px;">
        ${Object.entries(s.vfs).map(([key, drive]) => {
          const avail = isDriveAvailable(key);
          const icon = drive.type === 'hdd' ? '💽' : drive.type === 'network' ? '🌐' : '🔌';
          return `
            <div class="exp-drive" data-drive="${key}" style="
              padding:12px;border:1px solid var(--border-color);border-radius:8px;
              display:flex;align-items:center;gap:10px;cursor:pointer;
              opacity:${avail.ok ? '1' : '0.55'};
            ">
              <div style="font-size:26px;">${icon}</div>
              <div>
                <div style="font-weight:600;">${escapeAttr(drive.label)}</div>
                <div class="muted" style="font-size:11px;">${avail.ok ? 'Available' : escapeAttr(avail.reason)}</div>
              </div>
            </div>
          `;
        }).join('')}
      </div>
    `;
  } else if (isRecycle) {
    gridHtml = s.recycleBin.length === 0
      ? `<div class="muted" style="padding:28px;text-align:center;">Recycle Bin is empty.</div>`
      : `
        <div style="padding:10px;display:flex;flex-direction:column;gap:6px;">
          ${s.recycleBin.map((entry, idx) => `
            <div style="display:flex;align-items:center;justify-content:space-between;padding:8px 10px;border:1px solid var(--border-color);border-radius:8px;">
              <div>
                <strong>${entry.type === 'folder' ? '📁' : '📄'} ${escapeAttr(entry.name)}</strong>
                <div class="muted" style="font-size:11px;">From: ${(entry.originPath || []).join('\\')}</div>
              </div>
              <button type="button" class="btn btn-primary" data-restore="${idx}">Restore</button>
            </div>
          `).join('')}
        </div>
      `;
  } else if (!driveCheck.ok) {
    gridHtml = `
      <div style="padding:32px;text-align:center;color:var(--danger);">
        <div style="font-weight:600;margin-bottom:6px;">${escapeAttr(driveCheck.reason)}</div>
        <div class="muted" style="font-size:11px;">Check Wi-Fi (for S:) or USB mount status (for F:) in Settings.</div>
      </div>
    `;
  } else {
    const children = getFolderChildren(path) || {};
    const entries = Object.entries(children);
    gridHtml = entries.length === 0
      ? `<div class="muted" style="padding:28px;text-align:center;">This folder is empty.</div>`
      : `
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(108px,1fr));gap:8px;padding:12px;">
          ${entries.map(([name, item]) => {
            const isSel = selected && selected.name === name && pathKey(selected.path) === pathKey(path);
            return `
              <div class="exp-item" data-name="${escapeAttr(name)}" draggable="true" style="
                padding:8px 6px;border-radius:8px;display:flex;flex-direction:column;align-items:center;gap:4px;
                cursor:pointer;text-align:center;
                background:${isSel ? 'rgba(0,103,192,0.16)' : 'transparent'};
                outline:${isSel ? '1px solid var(--accent)' : 'none'};
              ">
                <div style="font-size:30px;line-height:1;">${entryIcon(name, item)}</div>
                <div style="font-size:11px;word-break:break-word;line-height:1.25;">${escapeAttr(name)}</div>
                <div class="muted" style="font-size:10px;">${item.type === 'folder' ? 'Folder' : escapeAttr(item.size || '')}</div>
              </div>
            `;
          }).join('')}
        </div>
      `;
  }

  body.innerHTML = `
    <div style="display:flex;align-items:center;gap:6px;padding:6px 10px;border-bottom:1px solid var(--border-color);font-size:12px;flex-wrap:wrap;">
      <button type="button" class="btn" data-cmd="newfolder">+ New Folder</button>
      <button type="button" class="btn" data-cmd="copy">Copy</button>
      <button type="button" class="btn" data-cmd="cut">Cut</button>
      <button type="button" class="btn" data-cmd="paste">Paste</button>
      <button type="button" class="btn" data-cmd="zip">Compress to ZIP</button>
      <button type="button" class="btn" data-cmd="unzip">Extract All</button>
      <button type="button" class="btn" data-cmd="rename">Rename</button>
      <button type="button" class="btn" data-cmd="delete">Delete</button>
      <button type="button" class="btn" data-cmd="undo">↩ Undo</button>
    </div>

    <div style="display:flex;align-items:center;gap:8px;padding:6px 10px;border-bottom:1px solid var(--border-color);font-size:12px;">
      <button type="button" class="btn" data-cmd="up">↑</button>
      <div style="flex:1;padding:5px 9px;border-radius:6px;border:1px solid var(--border-color);background:rgba(128,128,128,0.08);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
        ${escapeAttr(breadcrumb)}
      </div>
    </div>

    <div style="display:flex;flex:1;overflow:hidden;font-size:12px;">
      <nav style="width:180px;border-right:1px solid var(--border-color);padding:8px;display:flex;flex-direction:column;gap:2px;overflow-y:auto;flex-shrink:0;" class="scroll-thin">
        <div class="muted" style="font-size:10px;font-weight:600;padding:4px 8px;">QUICK ACCESS</div>
        <button type="button" class="btn exp-nav" data-target='["C:","Users","Learner","Documents"]' style="justify-content:flex-start;border:0;background:transparent;">📄 Documents</button>
        <button type="button" class="btn exp-nav" data-target='["C:","Users","Learner","Desktop"]' style="justify-content:flex-start;border:0;background:transparent;">🖥️ Desktop</button>
        <button type="button" class="btn exp-nav" data-target='["C:","Users","Learner","Downloads"]' style="justify-content:flex-start;border:0;background:transparent;">⬇️ Downloads</button>
        <button type="button" class="btn exp-nav" data-target='["RECYCLE_BIN"]' style="justify-content:flex-start;border:0;background:transparent;">🗑️ Recycle Bin</button>

        <div class="muted" style="font-size:10px;font-weight:600;padding:10px 8px 4px;">DRIVES</div>
        <button type="button" class="btn exp-nav" data-target='["THIS_PC"]' style="justify-content:flex-start;border:0;background:transparent;">💻 This PC</button>
        <button type="button" class="btn exp-nav exp-drop" data-target='["C:"]' style="justify-content:flex-start;border:0;background:transparent;">💽 Local Disk (C:)</button>
        <button type="button" class="btn exp-nav exp-drop" data-target='["S:"]' style="justify-content:flex-start;border:0;background:transparent;">🌐 Shared (S:)</button>
        <button type="button" class="btn exp-nav exp-drop" data-target='["F:"]' style="justify-content:flex-start;border:0;background:transparent;">🔌 USB Drive (F:)</button>
      </nav>

      <div class="exp-canvas scroll-thin" style="flex:1;overflow:auto;">
        ${gridHtml}
      </div>
    </div>
  `;

  // Navigation buttons
  body.querySelectorAll('.exp-nav').forEach((btn) => {
    const target = JSON.parse(btn.dataset.target);
    btn.onclick = () => {
      win.opts.path = target;
      explorerSelection.delete(win.id);
      renderExplorer(win, body);
    };
  });

  // Sidebar drag-and-drop onto drives
  body.querySelectorAll('.exp-drop').forEach((btn) => {
    const dest = JSON.parse(btn.dataset.target);
    btn.ondragover = (e) => {
      e.preventDefault();
      btn.style.background = 'rgba(0,103,192,0.18)';
    };
    btn.ondragleave = () => {
      btn.style.background = 'transparent';
    };
    btn.ondrop = (e) => {
      e.preventDefault();
      btn.style.background = 'transparent';
      if (!draggedEntry) return;
      const mode = e.ctrlKey || draggedEntry.path[0] !== dest[0] ? 'copy' : 'move';
      const res = transferEntry(draggedEntry.path, draggedEntry.name, dest, mode);
      toast(res.ok ? `${mode === 'copy' ? 'Copied' : 'Moved'} "${draggedEntry.name}" to ${dest.join('\\')}` : res.error);
      draggedEntry = null;
      registerRefreshHook.refreshAll();
    };
  });

  // Command bar actions
  const runZip = (targetName) => {
    const name = targetName || selected?.name;
    if (!name) return toast('Select a file or folder to compress.');
    const res = compressToZip(path, name);
    toast(res.ok ? `Created archive "${res.zipName}"` : res.error);
    registerRefreshHook.refreshAll();
  };

  const runUnzip = (targetName) => {
    const name = targetName || selected?.name;
    if (!name) return toast('Select a .zip archive to extract.');
    const res = extractZip(path, name);
    toast(res.ok ? `Extracted to "${res.outName}"` : res.error);
    registerRefreshHook.refreshAll();
  };

  body.querySelector('[data-cmd="up"]').onclick = () => {
    if (path.length > 1 && !isThisPC && !isRecycle) {
      win.opts.path = path.slice(0, -1);
    } else {
      win.opts.path = ['THIS_PC'];
    }
    renderExplorer(win, body);
  };

  body.querySelector('[data-cmd="newfolder"]').onclick = () => {
    if (isThisPC || isRecycle) return toast('Open a drive or folder first.');
    const name = prompt('New folder name:', 'New Folder');
    if (!name) return;
    const res = createFolder(path, name);
    toast(res.ok ? `Created folder "${name}"` : res.error);
    registerRefreshHook.refreshAll();
  };

  body.querySelector('[data-cmd="copy"]').onclick = () => {
    if (!selected) return toast('Select an item to copy.');
    explorerClipboard.action = 'copy';
    explorerClipboard.path = [...selected.path];
    explorerClipboard.name = selected.name;
    toast(`Copied "${selected.name}"`);
  };

  body.querySelector('[data-cmd="cut"]').onclick = () => {
    if (!selected) return toast('Select an item to cut.');
    explorerClipboard.action = 'cut';
    explorerClipboard.path = [...selected.path];
    explorerClipboard.name = selected.name;
    toast(`Cut "${selected.name}"`);
  };

  body.querySelector('[data-cmd="paste"]').onclick = () => {
    if (!explorerClipboard.name || isThisPC || isRecycle) return toast('Clipboard is empty.');
    const res = transferEntry(explorerClipboard.path, explorerClipboard.name, path, explorerClipboard.action);
    if (!res.ok) return toast(res.error);
    if (explorerClipboard.action === 'cut') {
      explorerClipboard.action = null;
      explorerClipboard.path = null;
      explorerClipboard.name = null;
    }
    toast('Pasted item.');
    registerRefreshHook.refreshAll();
  };

  body.querySelector('[data-cmd="zip"]').onclick = () => runZip();
  body.querySelector('[data-cmd="unzip"]').onclick = () => runUnzip();

  body.querySelector('[data-cmd="delete"]').onclick = () => {
    if (!selected) return toast('Select an item to delete.');
    if (selected.path[0] !== 'C:' && !confirm(`Permanently delete "${selected.name}"? Network and USB files skip the Recycle Bin.`)) return;
    const res = deleteToRecycleBin(selected.path, selected.name);
    explorerSelection.delete(win.id);
    toast(res.ok ? (selected.path[0] === 'C:' ? `Moved "${selected.name}" to Recycle Bin.` : `Deleted "${selected.name}".`) : res.error);
    registerRefreshHook.refreshAll();
  };

  body.querySelector('[data-cmd="undo"]').onclick = () => {
    toast(popUndo() ? 'Undid last file operation.' : 'Nothing to undo.');
    registerRefreshHook.refreshAll();
  };

  body.querySelector('[data-cmd="rename"]').onclick = () => {
    if (!selected) return toast('Select an item to rename.');
    const next = prompt('Rename to:', selected.name);
    if (!next) return;
    const res = renameEntry(selected.path, selected.name, next);
    if (res.ok) explorerSelection.delete(win.id);
    toast(res.ok ? `Renamed to "${next.trim()}"` : res.error);
    registerRefreshHook.refreshAll();
  };

  body.tabIndex = 0;
  body.onkeydown = (e) => {
    const key = e.key.toLowerCase();
    const cmd = e.ctrlKey || e.metaKey
      ? { c: 'copy', x: 'cut', v: 'paste', z: 'undo' }[key]
      : { delete: 'delete', f2: 'rename' }[key];
    if (!cmd) return;
    e.preventDefault();
    body.querySelector(`[data-cmd="${cmd}"]`).click();
  };

  // Recycle Bin restore
  body.querySelectorAll('[data-restore]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.dataset.restore);
      const entry = s.recycleBin[idx];
      if (!entry) return;
      const dest = getFolderChildren(entry.originPath || ['C:', 'Users', 'Learner', 'Documents']);
      if (!dest) return toast('Original folder no longer exists.');
      pushUndo();
      dest[entry.name] = structuredClone(entry.item);
      s.recycleBin.splice(idx, 1);
      saveState();
      toast(`Restored "${entry.name}"`);
      registerRefreshHook.refreshAll();
    };
  });

  // This PC drive double-click
  body.querySelectorAll('.exp-drive').forEach((card) => {
    const key = card.dataset.drive;
    card.ondblclick = () => {
      win.opts.path = [key];
      renderExplorer(win, body);
    };
  });

  // File/folder events
  const children = !isThisPC && !isRecycle ? (getFolderChildren(path) || {}) : {};
  body.querySelectorAll('.exp-item').forEach((el) => {
    const name = el.dataset.name;
    const item = children[name];
    if (!item) return;

    el.onclick = (e) => {
      e.stopPropagation();
      explorerSelection.set(win.id, { path: [...path], name });
      renderExplorer(win, body);
    };

    el.ondblclick = (e) => {
      e.stopPropagation();
      if (item.type === 'folder') {
        win.opts.path = [...path, name];
        renderExplorer(win, body);
      } else if (item.app === 'zip' || name.toLowerCase().endsWith('.zip')) {
        runUnzip(name);
      } else {
        openApp(item.app || 'notepad', {
          filePath: [...path],
          fileName: name,
          content: item.content || '',
          readOnly: item.app === 'pdf'
        });
      }
    };

    el.ondragstart = () => {
      draggedEntry = { path: [...path], name };
    };

    if (item.type === 'folder') {
      el.ondragover = (e) => e.preventDefault();
      el.ondrop = (e) => {
        e.preventDefault();
        if (!draggedEntry) return;
        const dest = [...path, name];
        const mode = e.ctrlKey || draggedEntry.path[0] !== dest[0] ? 'copy' : 'move';
        const res = transferEntry(draggedEntry.path, draggedEntry.name, dest, mode);
        toast(res.ok ? `${mode === 'copy' ? 'Copied' : 'Moved'} "${draggedEntry.name}" into ${name}` : res.error);
        draggedEntry = null;
        registerRefreshHook.refreshAll();
      };
    }

    el.oncontextmenu = (e) => {
      e.preventDefault();
      e.stopPropagation();
      explorerSelection.set(win.id, { path: [...path], name });
      renderExplorer(win, body);

      const menuItems = [
        { id: 'open', label: 'Open', onClick: () => el.dispatchEvent(new MouseEvent('dblclick')) },
        { id: 'copy', label: 'Copy', shortcut: 'Ctrl+C', onClick: () => body.querySelector('[data-cmd="copy"]').click() },
        { id: 'cut', label: 'Cut', shortcut: 'Ctrl+X', onClick: () => body.querySelector('[data-cmd="cut"]').click() },
        { divider: true },
        { id: 'ren', label: 'Rename', shortcut: 'F2', onClick: () => body.querySelector('[data-cmd="rename"]').click() },
        { id: 'zip', label: 'Compress to ZIP file', onClick: () => runZip(name) }
      ];
      if (item.app === 'zip' || name.toLowerCase().endsWith('.zip')) {
        menuItems.push({ id: 'unzip', label: 'Extract All...', onClick: () => runUnzip(name) });
      }
      menuItems.push(
        { divider: true },
        { id: 'del', label: 'Delete', shortcut: 'Del', danger: true, onClick: () => body.querySelector('[data-cmd="delete"]').click() }
      );
      showContextMenu(e.clientX, e.clientY, menuItems);
    };
  });
}