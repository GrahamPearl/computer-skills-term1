import { getState, updatePassword, setLocked } from './state.js';
import { openApp, toast } from './apps/utilities.js';
import { clearActiveSession } from './auth.js';

export function openSecurityScreen(tasksConfig) {
  const el = document.getElementById('security-screen');
  const state = getState();
  el.classList.remove('hidden');
  el.innerHTML = `
    <div class="security-card">
      <h2>Windows Security</h2>
      <p>${state.onedrive.accountEmail} • Password ${state.onedrive.passwordChanged ? 'Updated' : 'Default'}</p>
      <div class="security-actions">
        <button data-act="lock">Lock</button>
        <button data-act="switch">Switch user</button>
        <button data-act="signout">Sign out</button>
        <button data-act="passwd">Change a password</button>
        <button data-act="taskmgr">Task Manager</button>
        <button data-act="cancel">Cancel</button>
      </div>
      <form id="sec-passwd-form" class="hidden">
        <input type="password" name="current" placeholder="Current password" required />
        <input type="password" name="next" placeholder="New password" required />
        <button type="submit">Update Password</button>
      </form>
    </div>
  `;

  el.querySelector('[data-act="cancel"]').onclick = closeSecurityScreen;
  el.querySelector('[data-act="taskmgr"]').onclick = () => {
    closeSecurityScreen();
    openApp('taskmgr', { tasksConfig });
  };
  el.querySelector('[data-act="lock"]').onclick = () => {
    setLocked(true);
    clearActiveSession();
    location.reload();
  };
  el.querySelectorAll('[data-act="switch"],[data-act="signout"]').forEach((b) => {
    b.onclick = () => { clearActiveSession(); location.reload(); };
  });
  el.querySelector('[data-act="passwd"]').onclick = () => {
    el.querySelector('#sec-passwd-form').classList.toggle('hidden');
  };
  el.querySelector('#sec-passwd-form').onsubmit = (ev) => {
    ev.preventDefault();
    const fd = new FormData(ev.target);
    const ok = updatePassword(String(fd.get('current')), String(fd.get('next')));
    toast(ok ? 'Password changed and synced to OneDrive profile.' : 'Current password did not match.');
    if (ok) closeSecurityScreen();
  };
}

export function closeSecurityScreen() {
  document.getElementById('security-screen')?.classList.add('hidden');
}