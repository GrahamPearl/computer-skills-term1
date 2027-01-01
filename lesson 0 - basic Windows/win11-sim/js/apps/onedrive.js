import {
  getState,
  signInOneDrive,
  signOutOneDrive,
  updatePassword,
  saveFileToOneDrive
} from '../state.js';
import { writeFile } from '../vfs.js';
import { toast, openApp } from './utilities.js';

export function renderOneDrive(win, body) {
  const s = getState();
  const od = s.onedrive;

  if (!od.signedIn) {
    body.innerHTML = `
      <div style="padding:24px;max-width:420px;margin:auto;display:flex;flex-direction:column;gap:10px;font-size:12px;">
        <div style="font-size:18px;font-weight:600;">☁️ OneDrive Sign In</div>
        <div class="muted">Sign in to sync cloud files, save from Word, and manage your account password.</div>
        <form id="od-signin-form" style="display:flex;flex-direction:column;gap:8px;margin-top:6px;">
          <input name="email" type="email" value="${od.accountEmail}" required placeholder="School or Microsoft email" style="padding:8px;border-radius:6px;border:1px solid var(--border-color);" />
          <input name="password" type="password" required placeholder="Password (default: Pass123!)" style="padding:8px;border-radius:6px;border:1px solid var(--border-color);" />
          <button class="btn btn-primary" type="submit">Sign in</button>
        </form>
      </div>
    `;
    body.querySelector('#od-signin-form').onsubmit = (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const res = signInOneDrive(String(fd.get('email')), String(fd.get('password')));
      if (!res.ok) return toast(res.error);
      toast(`Signed in to OneDrive as ${getState().onedrive.accountEmail}`);
      renderOneDrive(win, body);
    };
    return;
  }

  const fileEntries = Object.entries(od.files || {});
  body.innerHTML = `
    <div style="display:flex;flex-direction:column;height:100%;font-size:12px;">
      <div style="display:flex;align-items:center;justify-content:space-between;padding:10px 14px;border-bottom:1px solid var(--border-color);">
        <div>
          <strong>☁️ OneDrive</strong> <span class="muted">• ${od.accountEmail}</span>
          <div class="muted" style="font-size:11px;">Last sync: ${od.lastSync || 'Just now'} • ${s.settings.wifi ? 'Online' : 'Offline (Queued)'}</div>
        </div>
        <div style="display:flex;gap:6px;">
          <button class="btn" data-act="pwd">Change Password</button>
          <button class="btn" data-act="signout">Sign out</button>
        </div>
      </div>

      <form id="od-pwd-form" class="hidden" style="display:flex;gap:6px;padding:10px 14px;border-bottom:1px solid var(--border-color);background:rgba(128,128,128,0.08);">
        <input name="current" type="password" required placeholder="Current password" style="padding:6px 8px;border-radius:6px;border:1px solid var(--border-color);" />
        <input name="next" type="password" required minlength="4" placeholder="New password" style="padding:6px 8px;border-radius:6px;border:1px solid var(--border-color);" />
        <button class="btn btn-primary" type="submit">Update</button>
      </form>

      <div class="scroll-thin" style="flex:1;overflow:auto;padding:12px;display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px;">
        ${fileEntries.length === 0 ? '<div class="muted">No files in OneDrive yet. Save from Word or download below.</div>' : fileEntries.map(([name, item]) => `
          <div style="padding:10px;border:1px solid var(--border-color);border-radius:8px;display:flex;flex-direction:column;gap:6px;">
            <div style="font-weight:600;word-break:break-all;">📄 ${name}</div>
            <div class="muted" style="font-size:11px;">${item.size || '12 KB'}</div>
            <div style="display:flex;gap:4px;">
              <button class="btn" data-open="${name}">Open</button>
              <button class="btn" data-dl="${name}">To C:\\Docs</button>
            </div>
          </div>
        `).join('')}
      </div>
    </div>
  `;

  body.querySelector('[data-act="signout"]').onclick = () => {
    signOutOneDrive();
    toast('Signed out of OneDrive.');
    renderOneDrive(win, body);
  };

  body.querySelector('[data-act="pwd"]').onclick = () => {
    body.querySelector('#od-pwd-form').classList.toggle('hidden');
  };

  body.querySelector('#od-pwd-form').onsubmit = (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const ok = updatePassword(String(fd.get('current')), String(fd.get('next')));
    toast(ok ? 'Password updated.' : 'Current password did not match.');
    if (ok) renderOneDrive(win, body);
  };

  body.querySelectorAll('[data-open]').forEach((btn) => {
    btn.onclick = () => {
      const name = btn.dataset.open;
      const item = getState().onedrive.files[name];
      openApp(item.app || 'word', { fileName: name, content: item.content, source: 'onedrive' });
    };
  });

  body.querySelectorAll('[data-dl]').forEach((btn) => {
    btn.onclick = () => {
      const name = btn.dataset.dl;
      const item = getState().onedrive.files[name];
      const res = writeFile(['C:', 'Users', 'Learner', 'Documents'], name, item);
      toast(res.ok ? `Downloaded "${name}" to C:\\Users\\Learner\\Documents` : res.error);
    };
  });
}

export function quickSaveToOneDrive(filename, fileObj) {
  const res = saveFileToOneDrive(filename, fileObj);
  if (!res.ok) {
    toast(res.error);
    openApp('onedrive');
    return false;
  }
  toast(`Saved "${filename}" to OneDrive.`);
  return true;
}