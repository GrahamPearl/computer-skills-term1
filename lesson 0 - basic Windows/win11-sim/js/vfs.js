import { getState, saveState, pushUndo } from './state.js';

export function isDriveAvailable(driveKey) {
  const s = getState();
  const drive = s.vfs[driveKey];
  if (!drive) return { ok: false, reason: 'Drive not found.' };
  if (driveKey === 'S:' && !s.settings.wifi) {
    return { ok: false, reason: 'Shared Network (S:) is offline because Wi-Fi is off.' };
  }
  if (driveKey === 'F:' && !drive.mounted) {
    return { ok: false, reason: 'USB Drive (F:) is safely ejected.' };
  }
  return { ok: true, reason: 'Ready' };
}

export function getNode(pathArr) {
  if (!Array.isArray(pathArr) || !pathArr.length) return null;
  const { vfs } = getState();
  let cur = vfs[pathArr[0]];
  if (!cur) return null;
  for (let i = 1; i < pathArr.length; i += 1) {
    if (!cur.children || !cur.children[pathArr[i]]) return null;
    cur = cur.children[pathArr[i]];
  }
  return cur;
}

export function getFolderChildren(pathArr) {
  const node = getNode(pathArr);
  return node && node.children ? node.children : null;
}

export function createFolder(parentPath, name) {
  const clean = (name || '').trim();
  if (!clean) return { ok: false, error: 'Folder name cannot be empty.' };
  const status = isDriveAvailable(parentPath[0]);
  if (!status.ok) return { ok: false, error: status.reason };
  const children = getFolderChildren(parentPath);
  if (!children) return { ok: false, error: 'Target folder does not exist.' };
  pushUndo();
  children[clean] = { type: 'folder', children: {} };
  saveState();
  return { ok: true };
}

export function writeFile(folderPath, filename, fileObj) {
  const status = isDriveAvailable(folderPath[0]);
  if (!status.ok) return { ok: false, error: status.reason };
  const children = getFolderChildren(folderPath);
  if (!children) return { ok: false, error: 'Destination folder not found.' };
  pushUndo();
  children[filename] = {
    type: 'file',
    app: fileObj.app || 'notepad',
    size: fileObj.size || `${Math.max(1, Math.ceil((fileObj.content || '').length / 40))} KB`,
    content: fileObj.content || ''
  };
  saveState();
  return { ok: true };
}

export function transferEntry(srcPath, name, destPath, mode = 'move') {
  const srcAvail = isDriveAvailable(srcPath[0]);
  const dstAvail = isDriveAvailable(destPath[0]);
  if (!srcAvail.ok) return { ok: false, error: srcAvail.reason };
  if (!dstAvail.ok) return { ok: false, error: dstAvail.reason };

  const srcChildren = getFolderChildren(srcPath);
  const dstChildren = getFolderChildren(destPath);
  if (!srcChildren || !srcChildren[name] || !dstChildren) {
    return { ok: false, error: 'Source or destination not found.' };
  }

  const move = mode === 'move' || mode === 'cut';
  const same = JSON.stringify(srcPath) === JSON.stringify(destPath);
  if (srcChildren[name].type === 'folder' && [...srcPath, name].every((p, i) => destPath[i] === p)) {
    return { ok: false, error: 'Cannot place a folder inside itself.' };
  }
  if (move && same) return { ok: true };
  pushUndo();
  dstChildren[freeName(dstChildren, name)] = structuredClone(srcChildren[name]);
  if (move) delete srcChildren[name];
  saveState();
  return { ok: true };
}

export function deleteToRecycleBin(folderPath, name) {
  const s = getState();
  const children = getFolderChildren(folderPath);
  if (!children || !children[name]) return { ok: false, error: 'Item not found.' };
  pushUndo();
  const item = children[name];
  if (folderPath[0] === 'C:') s.recycleBin.push({
    name,
    type: item.type,
    item: structuredClone(item),
    originPath: [...folderPath]
  });
  delete children[name];
  saveState();
  return { ok: true };
}

export function compressToZip(folderPath, name) {
  const children = getFolderChildren(folderPath);
  if (!children || !children[name]) return { ok: false, error: 'Select a file or folder first.' };
  const zipName = `${name.replace(/\.[^.]+$/, '')}.zip`;
  pushUndo();
  children[zipName] = {
    type: 'file',
    app: 'zip',
    size: '16 KB',
    content: JSON.stringify({
      archiveOf: name,
      entries: structuredClone(children[name]),
      createdAt: new Date().toISOString()
    })
  };
  saveState();
  return { ok: true, zipName };
}

export function extractZip(folderPath, zipName) {
  const children = getFolderChildren(folderPath);
  const zipNode = children && children[zipName];
  if (!zipNode || zipNode.app !== 'zip') return { ok: false, error: 'Not a ZIP archive.' };
  let parsed;
  try {
    parsed = JSON.parse(zipNode.content);
  } catch {
    return { ok: false, error: 'Corrupt simulated ZIP archive.' };
  }
  const outName = `Extracted_${parsed.archiveOf || zipName.replace(/\.zip$/i, '')}`;
  pushUndo();
  children[outName] = structuredClone(parsed.entries);
  saveState();
  return { ok: true, outName };
}

export function listSaveTargets() {
  const s = getState();
  const targets = [
    { id: 'c_docs', label: 'C:\\Users\\Learner\\Documents', path: ['C:', 'Users', 'Learner', 'Documents'] },
    { id: 'c_desk', label: 'C:\\Users\\Learner\\Desktop', path: ['C:', 'Users', 'Learner', 'Desktop'] },
    { id: 's_team', label: 'S:\\Team_Projects', path: ['S:', 'Team_Projects'], disabled: !s.settings.wifi },
    { id: 'f_usb', label: 'F:\\ (USB Drive)', path: ['F:'], disabled: !s.vfs['F:'].mounted },
    { id: 'onedrive', label: 'OneDrive (Cloud)', path: ['ONEDRIVE'], disabled: !s.onedrive.signedIn }
  ];
  return targets;
}
function freeName(children, name) {
  if (!children[name]) return name;
  const dot = name.lastIndexOf('.');
  const [base, ext] = dot > 0 ? [name.slice(0, dot), name.slice(dot)] : [name, ''];
  let next = `${base} - Copy${ext}`;
  for (let i = 2; children[next]; i += 1) next = `${base} - Copy (${i})${ext}`;
  return next;
}

export function renameEntry(folderPath, name, nextName) {
  const children = getFolderChildren(folderPath);
  const clean = (nextName || '').trim();
  if (!children?.[name]) return { ok: false, error: 'Item not found.' };
  if (!clean || /[\\/:*?"<>|]/.test(clean)) return { ok: false, error: 'That name is not allowed.' };
  if (clean === name) return { ok: true };
  if (children[clean]) return { ok: false, error: 'That name already exists.' };
  pushUndo();
  children[clean] = children[name];
  delete children[name];
  saveState();
  return { ok: true };
}
