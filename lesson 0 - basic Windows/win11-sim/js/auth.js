const SESSION_KEY = 'win11_sim_active_session_v3';

export function getActiveSession() {
  try { return JSON.parse(sessionStorage.getItem(SESSION_KEY) || 'null'); } catch { return null; }
}

export function clearActiveSession() {
  sessionStorage.removeItem(SESSION_KEY);
}

export function mountWindows11LoginGate(onReady) {
  const existing = getActiveSession();
  if (existing?.adminNo) return onReady(existing);

  const field = 'padding:10px;border-radius:8px;border:1px solid #475569;background:#020617;color:#fff;';
  const overlay = document.createElement('div');
  overlay.style.cssText = 'position:fixed;inset:0;z-index:100000;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#f8fafc;';
  overlay.innerHTML = `
    <form style="width:min(400px,92vw);display:flex;flex-direction:column;gap:10px;font-size:13px;">
      <div style="font-size:20px;font-weight:600;">Windows 11 Sign-In</div>
      <input name="adminNo" pattern="[0-9]{5}" maxlength="5" required placeholder="5-digit Admin No" style="${field}" />
      <input name="password" type="password" required placeholder="Password" style="${field}" />
      <input name="workstation" required placeholder="PC name, e.g. LAB-PC-01" style="${field}" />
      <div data-reset style="display:none;flex-direction:column;gap:10px;">
        <div>New password needed: 8+ characters with upper case, lower case, a number and a symbol.</div>
        <input name="newPassword" type="password" placeholder="New password" style="${field}" />
        <input name="confirm" type="password" placeholder="Confirm new password" style="${field}" />
      </div>
      <div data-msg style="color:#fca5a5;min-height:18px;"></div>
      <button type="submit" style="padding:10px;border:0;border-radius:8px;background:#0067c0;color:#fff;">Sign in</button>
      <a href="./teacher-monitor.html" style="color:#93c5fd;">Teacher dashboard</a>
    </form>`;
  document.body.appendChild(overlay);

  const form = overlay.querySelector('form');
  form.elements.workstation.value = localStorage.getItem('win11_sim_pc') || '';
  const say = (t) => { overlay.querySelector('[data-msg]').textContent = t; };

  form.onsubmit = async (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(form));
    if (d.newPassword !== d.confirm) return say('Passwords do not match.');
    let res;
    try {
      res = await (await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(d)
      })).json();
    } catch {
      return say('Cannot reach the lab server. Start it with start.bat.');
    }
    if (res.mustReset) {
      overlay.querySelector('[data-reset]').style.display = 'flex';
      return say('Choose a new password.');
    }
    if (!res.ok) return say(res.error || 'Sign-in failed.');
    const workstation = d.workstation.trim().toUpperCase();
    localStorage.setItem('win11_sim_pc', workstation);
    const session = { ...res.student, role: 'learner', workstation, loginAt: new Date().toISOString() };
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
    overlay.remove();
    onReady(session);
  };
}
