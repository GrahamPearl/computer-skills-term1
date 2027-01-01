/* TypeCraft LAN — Modular Application Logic (Avatars, Battle Mode, Forced Sessions) */
const STORAGE_KEY = 'typecraft_lan_v2';
const DEFAULT_TEACHER_PIN = '1234';

const DEFAULT_CLASSES = ['Grade 3A', 'Grade 3B', 'Grade 4A', 'Grade 4B', 'Grade 5A', 'Grade 5B', 'Grade 6A', 'Grade 6B', 'Grade 7A', 'Grade 7B'];
// , 'Grade 8A', 'Grade 8B', 'Grade 9A', 'Grade 9B', 'Grade 10A', 'Grade 10B', 'Grade 11A', 'Grade 11B', 'Grade 12A', 'Grade 12B'
const DEFAULT_LESSONS = [];
const DEFAULT_STUDENTS = [];
const DEFAULT_RESULTS = [];

let teacherUnlocked = false;
let signedInLearner = null;
let availableAvatars = [];
let visiblePins = new Set();
let lbSort = { key: 'wpm', dir: 'desc' };

let lanMode = false;
let serverTimeOffsetMs = 0;
let activeForcedSession = null;
let forcedSessionHandledId = null;
let forcedPollInterval = null;
let forcedTickInterval = null;

// Battle Mode state
let lobbyPollInterval = null;
let currentBattle = null;
let battleTickInterval = null;
let battleStartMs = null;

let selectedDurationMinutes = 1;
let timerSecondsLeft = 60;
let timerInterval = null;
let testStarted = false;
let testFinished = false;
let currentLesson = null;
let startTimeMs = null;

let appData = loadAppData();

function loadAppData() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.classes) && Array.isArray(parsed.lessons) && Array.isArray(parsed.students) && Array.isArray(parsed.results)) {
        if (!parsed.teacherPin) parsed.teacherPin = DEFAULT_TEACHER_PIN;
        return parsed;
      }
    }
  } catch (e) {}
  return {
    teacherPin: DEFAULT_TEACHER_PIN,
    classes: [...DEFAULT_CLASSES],
    lessons: JSON.parse(JSON.stringify(DEFAULT_LESSONS)),
    students: JSON.parse(JSON.stringify(DEFAULT_STUDENTS)),
    results: JSON.parse(JSON.stringify(DEFAULT_RESULTS))
  };
}

function saveAppData(data = appData) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(data)); } catch (e) {}
  if (lanMode) {
    fetch('/api/sync', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }).catch(() => {});
  }
}

function getInitials(name) {
  const parts = String(name || '?').trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function renderAvatarHtml(name, avatarUrl, sizeClass = '') {
  if (avatarUrl) {
    return `<img class="avatar ${sizeClass}" src="${escapeHtml(avatarUrl)}" alt="${escapeHtml(name)}" onerror="this.outerHTML='<span class=\\'avatar ${sizeClass}\\'>${getInitials(name)}</span>'">`;
  }
  return `<span class="avatar ${sizeClass}">${escapeHtml(getInitials(name))}</span>`;
}

async function initLanConnection() {
  const badge = document.getElementById('lanStatusBadge');
  const modeText = document.getElementById('teacherLanModeText');
  try {
    const res = await fetch('/api/state', { cache: 'no-store' });
    if (!res.ok) throw new Error('No LAN API');
    const payload = await res.json();
    lanMode = true;
    serverTimeOffsetMs = (payload.serverNowMs || Date.now()) - Date.now();
    availableAvatars = payload.avatars || [];

    if (payload.initialized && payload.data) {
      appData = payload.data;
      if (!appData.teacherPin) appData.teacherPin = DEFAULT_TEACHER_PIN;
      localStorage.setItem(STORAGE_KEY, JSON.stringify(appData));
    } else {
      await fetch('/api/sync', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(appData) });
    }

    if (badge) { badge.textContent = 'LAN Connected'; badge.style.background = 'var(--primary-light)'; badge.style.color = 'var(--primary-text)'; }
    if (modeText) modeText.innerHTML = '✅ Connected to central server (<strong>' + escapeHtml(location.origin) + '</strong>).';

    populateArenaDropdowns();
    populateLeaderboardFilters();
    renderLeaderboard();
    populateForcedSessionControls();
    applyForcedSessionState(payload.data?.forcedSession || { active: false });

    if (!forcedPollInterval) forcedPollInterval = setInterval(pollForcedSession, 2000);
    if (!lobbyPollInterval) lobbyPollInterval = setInterval(syncPresenceAndBattleLobby, 2000);
  } catch (e) {
    lanMode = false;
    if (badge) badge.textContent = 'Standalone Offline';
    if (modeText) modeText.textContent = 'Run lan_server.py on the teacher PC to enable multi-PC sync, Forced Sessions, and Battle Mode.';
  }
}

async function openAvatarPicker() {
  if (!signedInLearner) return;
  if (lanMode) {
    try {
      const res = await fetch('/api/avatars', { cache: 'no-store' });
      const data = await res.json();
      availableAvatars = data.avatars || [];
    } catch (e) {}
  }
  const grid = document.getElementById('avatarGrid');
  if (availableAvatars.length === 0) {
    grid.innerHTML = `<div class="text-sm text-muted" style="grid-column: 1 / -1; text-align:center; padding: 1.5rem;">No images found in the <code>avatars/</code> folder yet. Your initials will be used by default!</div>`;
  } else {
    grid.innerHTML = availableAvatars.map(av => {
      const selected = signedInLearner.avatar === av.url ? 'selected' : '';
      return `
        <div class="avatar-option ${selected}" onclick="selectLearnerAvatar('${escapeHtml(av.url)}')">
          <img src="${escapeHtml(av.url)}" alt="${escapeHtml(av.label)}">
          <div class="text-xs">${escapeHtml(av.label)}</div>
        </div>
      `;
    }).join('');
  }
  document.getElementById('avatarModal').classList.add('open');
}

function closeAvatarModal() { document.getElementById('avatarModal').classList.remove('open'); }

function selectLearnerAvatar(url) {
  if (!signedInLearner) return;
  signedInLearner.avatar = url;
  const idx = appData.students.findIndex(s => s.id === signedInLearner.id);
  if (idx !== -1) appData.students[idx].avatar = url;
  saveAppData();
  updateArenaAuthUI();
  renderLeaderboard();
  closeAvatarModal();
  showToast(url ? 'Avatar updated!' : 'Avatar reset to initials.');
}

async function syncPresenceAndBattleLobby() {
  if (!lanMode) return;
  if (signedInLearner) {
    fetch('/api/presence', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ student: signedInLearner, status: currentBattle && currentBattle.status === 'active' ? 'in_battle' : 'idle' })
    }).catch(() => {});
  }
  try {
    const res = await fetch('/api/battle/lobby', { cache: 'no-store' });
    if (!res.ok) return;
    const payload = await res.json();
    serverTimeOffsetMs = (payload.serverNowMs || Date.now()) - Date.now();
    renderBattleLobby(payload.online || [], payload.battles || []);
  } catch (e) {}
}

function refreshBattleLobby() { syncPresenceAndBattleLobby(); }

function renderBattleLobby(onlineList, battlesList) {
  const actSel = document.getElementById('battleActivitySelect');
  if (actSel && actSel.options.length === 0) {
    actSel.innerHTML = appData.lessons.map(l => `<option value="${l.id}">${escapeHtml(l.title)}</option>`).join('');
  }

  const listEl = document.getElementById('onlineLearnersList');
  if (!listEl) return;
  const others = onlineList.filter(o => !signedInLearner || o.id !== signedInLearner.id);
  if (others.length === 0) {
    listEl.innerHTML = `<div class="text-sm text-muted" style="padding: 1rem; text-align:center; background:var(--bg-subtle); border-radius:var(--radius-md);">No other learners online right now. Ask a classmate to sign in!</div>`;
  } else {
    listEl.innerHTML = others.map(o => `
      <div class="online-row">
        <div class="flex-gap">
          ${renderAvatarHtml(o.name, o.avatar, 'avatar-sm')}
          <div><strong>${escapeHtml(o.name)}</strong> <span class="text-xs text-muted">(${escapeHtml(o.className)})</span></div>
        </div>
        <button class="btn btn-primary btn-sm" ${o.status === 'in_battle' || !signedInLearner ? 'disabled' : ''} onclick="sendBattleChallenge('${o.id}')">
          ${o.status === 'in_battle' ? 'In Battle' : '⚔️ Challenge'}
        </button>
      </div>
    `).join('');
  }

  if (!signedInLearner) return;
  const incoming = battlesList.find(b => b.status === 'pending' && b.p2.id === signedInLearner.id);
  const incBox = document.getElementById('battleIncomingBox');
  if (incoming) {
    incBox.style.display = 'block';
    incBox.innerHTML = `
      <div class="flex-between">
        <div><strong>⚔️ Challenge from ${escapeHtml(incoming.p1.name)}!</strong> Passage: ${escapeHtml(incoming.activityTitle)} (${Math.round(incoming.durationSec / 60)} min)</div>
        <div class="flex-gap">
          <button class="btn btn-success btn-sm" onclick="respondToBattle('${incoming.id}', true)">Accept</button>
          <button class="btn btn-danger btn-sm" onclick="respondToBattle('${incoming.id}', false)">Decline</button>
        </div>
      </div>`;
  } else {
    incBox.style.display = 'none';
  }

  const myActive = battlesList.find(b => (b.status === 'active' || b.status === 'finished') && (b.p1.id === signedInLearner.id || b.p2.id === signedInLearner.id));
  if (myActive && (!currentBattle || currentBattle.id === myActive.id)) {
    currentBattle = myActive;
    showBattleArena(myActive);
  }
}

async function sendBattleChallenge(opponentId) {
  if (!signedInLearner) { showToast('Sign in first to battle.'); return; }
  const activityId = document.getElementById('battleActivitySelect').value;
  const durationSec = Number(document.getElementById('battleDurationSelect').value);
  const res = await fetch('/api/battle/challenge', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ challenger: signedInLearner, opponentId, activityId, durationSec })
  });
  const payload = await res.json();
  if (payload.ok) {
    currentBattle = payload.battle;
    showToast('Challenge sent! Waiting for opponent...');
  } else {
    showToast(payload.error || 'Could not send challenge.');
  }
}

async function respondToBattle(battleId, accept) {
  const res = await fetch('/api/battle/respond', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ battleId, accept })
  });
  const payload = await res.json();
  if (payload.ok && accept) {
    currentBattle = payload.battle;
    showBattleArena(payload.battle);
  }
}

function showBattleArena(b) {
  document.getElementById('battleLobbyCard').style.display = 'none';
  document.getElementById('battleArenaCard').style.display = 'block';
  document.getElementById('battleMatchTitle').textContent = `⚔️ ${b.activityTitle}`;
  document.getElementById('battleP1Identity').innerHTML = `${renderAvatarHtml(b.p1.name, b.p1.avatar, 'avatar-sm')} <strong>${escapeHtml(b.p1.name)}</strong>`;
  document.getElementById('battleP2Identity').innerHTML = `${renderAvatarHtml(b.p2.name, b.p2.avatar, 'avatar-sm')} <strong>${escapeHtml(b.p2.name)}</strong>`;
  document.getElementById('battleP1Wpm').textContent = b.p1.wpm;
  document.getElementById('battleP1Acc').textContent = b.p1.accuracy + '%';
  document.getElementById('battleP1Score').textContent = b.p1.score;
  document.getElementById('battleP1Bar').style.width = b.p1.progress + '%';
  document.getElementById('battleP2Wpm').textContent = b.p2.wpm;
  document.getElementById('battleP2Acc').textContent = b.p2.accuracy + '%';
  document.getElementById('battleP2Score').textContent = b.p2.score;
  document.getElementById('battleP2Bar').style.width = b.p2.progress + '%';

  const input = document.getElementById('battleHiddenInput');
  renderBattleText(b.text, input.value);

  const now = Date.now() + serverTimeOffsetMs;
  if (b.status === 'finished') {
    input.disabled = true;
    const winText = b.winnerId === 'TIE' ? "It's a Tie!" : (b.winnerId === b.p1.id ? `Winner: ${b.p1.name}!` : `Winner: ${b.p2.name}!`);
    document.getElementById('battleStatusLine').textContent = `Battle Finished — ${winText}`;
    document.getElementById('battleTimerBadge').textContent = 'DONE';
    return;
  }

  if (now < b.startsAtMs) {
    input.disabled = true;
    const wait = Math.ceil((b.startsAtMs - now) / 1000);
    document.getElementById('battleStatusLine').textContent = `Starting in ${wait}s...`;
    document.getElementById('battleTimerBadge').textContent = `-${wait}s`;
  } else {
    input.disabled = false;
    if (!battleStartMs) battleStartMs = b.startsAtMs;
    const left = Math.max(0, Math.ceil((b.endsAtMs - now) / 1000));
    const m = Math.floor(left / 60), s = left % 60;
    document.getElementById('battleTimerBadge').textContent = `${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;
    document.getElementById('battleStatusLine').textContent = 'TYPE NOW!';
  }
}

function focusBattleInput() { document.getElementById('battleHiddenInput').focus(); }
function leaveBattleArena() {
  currentBattle = null;
  battleStartMs = null;
  document.getElementById('battleHiddenInput').value = '';
  document.getElementById('battleArenaCard').style.display = 'none';
  document.getElementById('battleLobbyCard').style.display = 'block';
}

function renderBattleText(target, typed) {
  let html = '';
  for (let i = 0; i < target.length; i++) {
    let cls = 'char';
    if (i < typed.length) cls += typed[i] === target[i] ? ' correct' : ' incorrect';
    else if (i === typed.length) cls += ' current';
    html += `<span class="${cls}">${escapeHtml(target[i])}</span>`;
  }
  document.getElementById('battleTextDisplay').innerHTML = html;
}

document.getElementById('battleHiddenInput').addEventListener('input', () => {
  if (!currentBattle || currentBattle.status !== 'active' || !signedInLearner) return;
  const typed = document.getElementById('battleHiddenInput').value;
  const target = currentBattle.text;
  let correct = 0, errors = 0;
  for (let i = 0; i < typed.length; i++) {
    if (typed[i] === target[i]) correct++; else errors++;
  }
  const mins = Math.max(((Date.now() + serverTimeOffsetMs) - currentBattle.startsAtMs) / 60000, 1/60);
  const wpm = Math.max(0, Math.round((correct / 5) / mins));
  const accuracy = typed.length > 0 ? Math.round((correct / typed.length) * 100) : 100;
  const progress = Math.min(100, (typed.length / target.length) * 100);
  const finished = typed.length >= target.length;
  renderBattleText(target, typed);
  fetch('/api/battle/progress', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ battleId: currentBattle.id, studentId: signedInLearner.id, wpm, accuracy, errors, progress, finished })
  }).catch(() => {});
});

/* Standard Navigation & Helpers */
function handleTeacherTabClick() {
  if (teacherUnlocked) switchView('teacherView');
  else {
    document.getElementById('pinErrorMsg').style.display = 'none';
    document.getElementById('teacherPinInput').value = '';
    document.getElementById('pinModal').classList.add('open');
  }
}

function switchView(viewId) {
  if (viewId === 'teacherView' && !teacherUnlocked) { handleTeacherTabClick(); return; }
  document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.toggle('active', btn.dataset.view === viewId));
  document.querySelectorAll('.view-section').forEach(sec => sec.classList.toggle('active', sec.id === viewId));
  if (viewId === 'leaderboardView') { populateLeaderboardFilters(); renderLeaderboard(); }
  else if (viewId === 'teacherView') { renderTeacherClasses(); renderTeacherLessons(); renderTeacherStudents(); populateForcedSessionControls(); }
  else if (viewId === 'arenaView') { populateArenaDropdowns(); }
  else if (viewId === 'battleView') { syncPresenceAndBattleLobby(); }
}

function formatNow() {
  const d = new Date(), p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}
let toastTimer = null;
function showToast(msg) {
  const t = document.getElementById('toastMsg');
  if (!t) return;
  t.textContent = msg; t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), 2800);
}
function escapeHtml(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function generateRandomPin() { return String(Math.floor(1000 + Math.random() * 9000)); }

function closePinModal() { document.getElementById('pinModal').classList.remove('open'); }
function verifyTeacherPin(e) {
  e.preventDefault();
  if (document.getElementById('teacherPinInput').value.trim() === (appData.teacherPin || DEFAULT_TEACHER_PIN)) {
    teacherUnlocked = true; closePinModal(); switchView('teacherView'); showToast('Teacher Portal unlocked');
  } else document.getElementById('pinErrorMsg').style.display = 'block';
}
function changeTeacherPin(e) {
  e.preventDefault();
  appData.teacherPin = document.getElementById('newTeacherPinInput').value.trim();
  saveAppData(); document.getElementById('newTeacherPinInput').value = ''; showToast('PIN updated');
}
function lockTeacherPortal() { teacherUnlocked = false; switchView('arenaView'); }
function switchTeacherTab(panelId) {
  document.querySelectorAll('.sub-tab-btn').forEach(b => b.classList.toggle('active', b.dataset.panel === panelId));
  document.querySelectorAll('.teacher-panel').forEach(p => p.classList.toggle('active', p.id === panelId));
}

function populateArenaDropdowns() {
  const cSel = document.getElementById('arenaClassSelect');
  cSel.innerHTML = appData.classes.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
  populateArenaStudentsForClass();
  const lSel = document.getElementById('arenaLessonSelect');
  lSel.innerHTML = appData.lessons.map(l => `<option value="${l.id}">${escapeHtml(l.title)}</option>`).join('');
  loadSelectedLesson();
  updateArenaAuthUI();
}
function populateArenaStudentsForClass() {
  const cls = document.getElementById('arenaClassSelect').value;
  const sSel = document.getElementById('arenaStudentSelect');
  const filtered = appData.students.filter(s => s.className === cls);
  sSel.innerHTML = filtered.length ? filtered.map(s => `<option value="${s.id}">${escapeHtml(s.name)} (${escapeHtml(s.adminNo)})</option>`).join('') : '<option value="">No learners</option>';
}
function signInLearner() {
  const sid = document.getElementById('arenaStudentSelect').value;
  const pin = document.getElementById('arenaPinInput').value.trim();
  const stu = appData.students.find(s => s.id === sid);
  if (!stu || stu.pin !== pin) { document.getElementById('arenaPinError').style.display = 'block'; return; }
  document.getElementById('arenaPinError').style.display = 'none';
  signedInLearner = stu;
  document.getElementById('arenaPinInput').value = '';
  updateArenaAuthUI();
  showToast(`Signed in as ${stu.name}`);
}
function signOutLearner() { signedInLearner = null; restartActivity(); updateArenaAuthUI(); }
function updateArenaAuthUI() {
  const banner = document.getElementById('arenaAuthBanner');
  if (signedInLearner) {
    banner.classList.remove('signed-out');
    document.getElementById('arenaAvatarSlot').innerHTML = renderAvatarHtml(signedInLearner.name, signedInLearner.avatar);
    document.getElementById('arenaAuthStatus').textContent = `${signedInLearner.name} (${signedInLearner.adminNo}) — ${signedInLearner.className}`;
    document.getElementById('arenaAuthHint').textContent = 'Ready to type or enter Battle Mode.';
    document.getElementById('btnArenaSignOut').style.display = 'inline-flex';
    document.getElementById('btnChooseAvatar').style.display = 'inline-flex';
    document.getElementById('arenaLoginRow').style.display = 'none';
  } else {
    banner.classList.add('signed-out');
    document.getElementById('arenaAvatarSlot').innerHTML = '';
    document.getElementById('arenaAuthStatus').textContent = 'Not signed in.';
    document.getElementById('arenaAuthHint').textContent = 'Select your class, name (Admin No.), and enter your 4-digit PIN.';
    document.getElementById('btnArenaSignOut').style.display = 'none';
    document.getElementById('btnChooseAvatar').style.display = 'none';
    document.getElementById('arenaLoginRow').style.display = 'grid';
  }
}

function setDuration(m) {
  selectedDurationMinutes = m;
  document.querySelectorAll('.duration-pill').forEach(b => b.classList.toggle('active', Number(b.dataset.minutes) === m));
  restartActivity();
}
function loadSelectedLesson() {
  const id = document.getElementById('arenaLessonSelect').value;
  currentLesson = appData.lessons.find(l => l.id === id) || appData.lessons[0];
  if (currentLesson) document.getElementById('lessonMetaBadge').textContent = `${currentLesson.category} • ${currentLesson.difficulty}`;
  restartActivity();
}
function nextLesson() {
  const sel = document.getElementById('arenaLessonSelect');
  if (sel.options.length) { sel.selectedIndex = (sel.selectedIndex + 1) % sel.options.length; loadSelectedLesson(); }
}
function restartActivity() {
  clearInterval(timerInterval); timerInterval = null; testStarted = false; testFinished = false; startTimeMs = null;
  timerSecondsLeft = selectedDurationMinutes * 60;
  const input = document.getElementById('hiddenTypingInput'); input.value = ''; input.disabled = false;
  updateTimerUI();
  document.getElementById('liveWpm').textContent = '0';
  document.getElementById('liveAccuracy').textContent = '100%';
  document.getElementById('liveChars').textContent = '0';
  document.getElementById('liveErrors').textContent = '0';
  document.getElementById('typingProgressBar').style.width = '0%';
  renderPassageCharacters('');
}
function focusTypingInput() {
  if (!signedInLearner) { showToast('Sign in with your 4-digit PIN first.'); return; }
  document.getElementById('hiddenTypingInput').focus();
  document.getElementById('typingWrapper').classList.add('focused');
}
function updateTimerUI() {
  const m = Math.floor(timerSecondsLeft / 60), s = timerSecondsLeft % 60;
  document.getElementById('liveTimer').textContent = `${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;
}
function renderPassageCharacters(typed) {
  const text = currentLesson ? currentLesson.text : '';
  let html = '';
  for (let i = 0; i < text.length; i++) {
    let cls = 'char';
    if (i < typed.length) cls += typed[i] === text[i] ? ' correct' : ' incorrect';
    else if (i === typed.length && !testFinished) cls += ' current';
    html += `<span class="${cls}">${escapeHtml(text[i])}</span>`;
  }
  document.getElementById('typingTextDisplay').innerHTML = html;
}
function startTimer() {
  if (testStarted) return;
  testStarted = true; startTimeMs = Date.now();
  timerInterval = setInterval(() => {
    timerSecondsLeft--; updateTimerUI(); updateLiveStats();
    if (timerSecondsLeft <= 0) finishActivity();
  }, 1000);
}
function updateLiveStats() {
  const typed = document.getElementById('hiddenTypingInput').value;
  const target = currentLesson ? currentLesson.text : '';
  let correct = 0, errors = 0;
  for (let i = 0; i < typed.length; i++) if (typed[i] === target[i]) correct++; else errors++;
  const mins = startTimeMs ? Math.max((Date.now() - startTimeMs) / 60000, 1/60) : 1/60;
  document.getElementById('liveWpm').textContent = Math.max(0, Math.round((correct / 5) / mins));
  document.getElementById('liveAccuracy').textContent = (typed.length ? Math.round((correct / typed.length) * 100) : 100) + '%';
  document.getElementById('liveChars').textContent = typed.length;
  document.getElementById('liveErrors').textContent = errors;
  document.getElementById('typingProgressBar').style.width = Math.min(100, (typed.length / Math.max(1, target.length)) * 100) + '%';
}
function finishActivity() {
  if (testFinished) return;
  testFinished = true; clearInterval(timerInterval); timerInterval = null;
  const input = document.getElementById('hiddenTypingInput'); input.disabled = true;
  const typed = input.value, target = currentLesson.text;
  let correct = 0, errors = 0;
  for (let i = 0; i < typed.length; i++) if (typed[i] === target[i]) correct++; else errors++;
  const mins = startTimeMs ? Math.max((Date.now() - startTimeMs) / 60000, 1/60) : 1/60;
  const wpm = Math.max(0, Math.round((correct / 5) / mins));
  const rawWpm = Math.round((typed.length / 5) / mins);
  const accuracy = typed.length ? Math.round((correct / typed.length) * 100) : 100;
  const record = {
    id: 'res-' + Date.now(), studentId: signedInLearner.id, studentName: signedInLearner.name,
    adminNo: signedInLearner.adminNo, className: signedInLearner.className, avatar: signedInLearner.avatar || '',
    activityId: currentLesson.id, activityTitle: currentLesson.title, durationSec: selectedDurationMinutes * 60,
    wpm, accuracy, errors, correctChars: correct, totalChars: typed.length, timestamp: formatNow()
  };
  appData.results.unshift(record); saveAppData();
  if (lanMode) fetch('/api/results', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ result: record }) }).catch(() => {});
  document.getElementById('resFinalWpm').textContent = wpm;
  document.getElementById('resAccuracy').textContent = accuracy + '%';
  document.getElementById('resRawWpm').textContent = rawWpm;
  document.getElementById('resChars').textContent = typed.length;
  document.getElementById('resErrors').textContent = errors;
  document.getElementById('completionModal').classList.add('open');
}
function closeCompletionModal() { document.getElementById('completionModal').classList.remove('open'); }
document.getElementById('hiddenTypingInput').addEventListener('input', e => {
  if (testFinished || !currentLesson) return;
  if (!testStarted && e.target.value.length > 0) startTimer();
  renderPassageCharacters(e.target.value); updateLiveStats();
  if (e.target.value.length >= currentLesson.text.length) finishActivity();
});

function populateLeaderboardFilters() {
  document.getElementById('lbFilterClass').innerHTML = '<option value="ALL">All Classes</option>' + appData.classes.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
  document.getElementById('lbFilterLesson').innerHTML = '<option value="ALL">All Activities</option>' + appData.lessons.map(l => `<option value="${l.id}">${escapeHtml(l.title)}</option>`).join('');
}
function sortLeaderboard(key) {
  lbSort.dir = lbSort.key === key && lbSort.dir === 'desc' ? 'asc' : 'desc'; lbSort.key = key; renderLeaderboard();
}
function renderLeaderboard() {
  const cf = document.getElementById('lbFilterClass').value, lf = document.getElementById('lbFilterLesson').value, df = document.getElementById('lbFilterDuration').value;
  const rows = appData.results.filter(r => (cf === 'ALL' || r.className === cf) && (lf === 'ALL' || r.activityId === lf) && (df === 'ALL' || String(Math.round(r.durationSec / 60)) === df));
  rows.sort((a, b) => typeof a[lbSort.key] === 'string' ? (lbSort.dir === 'asc' ? a[lbSort.key].localeCompare(b[lbSort.key]) : b[lbSort.key].localeCompare(a[lbSort.key])) : (lbSort.dir === 'asc' ? a[lbSort.key] - b[lbSort.key] : b[lbSort.key] - a[lbSort.key]));
  document.getElementById('lbTotalTests').textContent = rows.length;
  document.getElementById('lbTopWpm').textContent = rows.length ? Math.max(...rows.map(r => r.wpm)) : 0;
  document.getElementById('lbAvgWpm').textContent = rows.length ? Math.round(rows.reduce((s, r) => s + r.wpm, 0) / rows.length) : 0;
  document.getElementById('lbAvgAcc').textContent = rows.length ? Math.round(rows.reduce((s, r) => s + r.accuracy, 0) / rows.length) + '%' : '0%';
  document.getElementById('leaderboardTableBody').innerHTML = rows.map((r, i) => {
    const stu = appData.students.find(s => s.id === r.studentId);
    const avUrl = (stu && stu.avatar) || r.avatar || '';
    const rk = i < 3 ? `<span class="rank-badge rank-${i+1}">${i+1}</span>` : `${i+1}`;
    return `<tr><td>${rk}</td><td><div class="flex-gap">${renderAvatarHtml(r.studentName, avUrl, 'avatar-sm')}<strong>${escapeHtml(r.studentName)}</strong></div></td><td class="font-mono text-xs">${escapeHtml(r.adminNo)}</td><td><span class="badge badge-gray">${escapeHtml(r.className)}</span></td><td>${escapeHtml(r.activityTitle)}</td><td>${Math.round(r.durationSec/60)} min</td><td><strong>${r.wpm}</strong></td><td>${r.accuracy}%</td><td>${r.errors}</td><td class="text-xs text-muted">${escapeHtml(r.timestamp)}</td></tr>`;
  }).join('') || '<tr><td colspan="10" style="text-align:center; padding:2rem;">No results yet.</td></tr>';
}

function renderTeacherClasses() {
  document.getElementById('classesCount').textContent = appData.classes.length;
  document.getElementById('teacherClassesTableBody').innerHTML = appData.classes.map(c => `<tr><td><strong>${escapeHtml(c)}</strong></td><td>${appData.students.filter(s => s.className === c).length}</td><td><button class="btn btn-danger btn-sm" onclick="appData.classes=appData.classes.filter(x=>x!=='${escapeHtml(c)}');saveAppData();renderTeacherClasses();">Delete</button></td></tr>`).join('');
}
function addClass(e) { e.preventDefault(); const n = document.getElementById('newClassNameInput').value.trim(); if (n && !appData.classes.includes(n)) { appData.classes.push(n); saveAppData(); renderTeacherClasses(); } e.target.reset(); }
function renderTeacherLessons() {
  document.getElementById('lessonsCount').textContent = appData.lessons.length;
  document.getElementById('teacherLessonsList').innerHTML = appData.lessons.map(l => `<div style="border:1px solid var(--border-light);padding:0.75rem;border-radius:var(--radius-md);"><strong>${escapeHtml(l.title)}</strong><div class="text-xs text-muted">${escapeHtml(l.text.slice(0,80))}...</div></div>`).join('');
}
function saveLesson(e) {
  e.preventDefault();
  appData.lessons.push({ id: 'act-' + Date.now(), title: document.getElementById('lessonTitleInput').value.trim(), category: document.getElementById('lessonCategoryInput').value, difficulty: document.getElementById('lessonDifficultyInput').value, defaultDuration: Number(document.getElementById('lessonDurationInput').value), text: document.getElementById('lessonTextInput').value.trim() });
  saveAppData(); renderTeacherLessons(); e.target.reset(); showToast('Activity saved');
}
function resetLessonForm() { document.getElementById('lessonForm').reset(); }
function updateActivityEditorStats() {
  const t = document.getElementById('lessonTextInput').value;
  document.getElementById('editorStatsBar').textContent = `${t.length} characters • ${t.trim() ? t.trim().split(/\s+/).length : 0} words`;
}
function renderTeacherStudents() {
  document.getElementById('studentsCount').textContent = appData.students.length;
  document.getElementById('teacherStudentsTableBody').innerHTML = appData.students.map(s => `<tr><td class="font-mono text-xs">${escapeHtml(s.adminNo)}</td><td><div class="flex-gap">${renderAvatarHtml(s.name, s.avatar, 'avatar-sm')}<strong>${escapeHtml(s.name)}</strong></div></td><td>${escapeHtml(s.className)}</td><td class="font-mono">${escapeHtml(s.pin)}</td><td>${appData.results.filter(r=>r.studentId===s.id).length}</td><td>—</td><td><button class="btn btn-danger btn-sm" onclick="appData.students=appData.students.filter(x=>x.id!=='${s.id}');saveAppData();renderTeacherStudents();">Delete</button></td></tr>`).join('');
}
function openAddLearnerModal() {
  document.getElementById('modalLearnerPin').value = generateRandomPin();
  document.getElementById('modalLearnerClass').innerHTML = appData.classes.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
  document.getElementById('learnerModal').classList.add('open');
}
function closeLearnerModal() { document.getElementById('learnerModal').classList.remove('open'); }
function saveLearnerForm(e) {
  e.preventDefault();
  appData.students.push({ id: 'stu-' + Date.now(), name: document.getElementById('modalLearnerName').value.trim(), adminNo: document.getElementById('modalLearnerAdminNo').value.trim(), className: document.getElementById('modalLearnerClass').value, pin: document.getElementById('modalLearnerPin').value.trim(), avatar: '' });
  saveAppData(); closeLearnerModal(); renderTeacherStudents(); showToast('Learner added');
}
function populateForcedSessionControls() {
  document.getElementById('forcedActivitySelect').innerHTML = appData.lessons.map(l => `<option value="${l.id}">${escapeHtml(l.title)}</option>`).join('');
  document.getElementById('forcedClassSelect').innerHTML = '<option value="ALL">All Classes</option>' + appData.classes.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
}
async function pollForcedSession() {
  if (!lanMode) return;
  try {
    const r = await fetch('/api/session', { cache: 'no-store' });
    const p = await r.json();
    serverTimeOffsetMs = (p.serverNowMs || Date.now()) - Date.now();
    applyForcedSessionState(p.forcedSession || { active: false });
  } catch (e) {}
}
async function startForcedSession() {
  if (!lanMode) return;
  await fetch('/api/session/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ activityId: document.getElementById('forcedActivitySelect').value, durationSec: Number(document.getElementById('forcedDurationSelect').value), targetClass: document.getElementById('forcedClassSelect').value, leadInSec: 5 }) });
  showToast('Forced session started!');
}
async function stopForcedSession() { if (lanMode) { await fetch('/api/session/stop', { method: 'POST' }); showToast('Forced session stopped.'); } }
function applyForcedSessionState(fs) {
  activeForcedSession = fs && fs.active ? fs : null;
  document.getElementById('forcedSessionBanner').style.display = activeForcedSession ? 'flex' : 'none';
}
function exportResultsCSV() { showToast('CSV export ready in Teacher Portal'); }
function exportRosterCSV() { showToast('Roster CSV export ready'); }
function exportBackupJSON() { showToast('JSON backup ready'); }
function toggleKeyboard() { document.getElementById('keyboardCard').classList.toggle('visible', document.getElementById('toggleKeyboardHint').checked); }

window.addEventListener('DOMContentLoaded', () => {
  populateArenaDropdowns();
  populateLeaderboardFilters();
  renderLeaderboard();
  initLanConnection();
});

/* === Battle Mode Upgrades (update1.py) === */
async function requestBattleRematch() {
  if (!currentBattle || !signedInLearner) return;
  const oppId = currentBattle.p1.id === signedInLearner.id ? currentBattle.p2.id : currentBattle.p1.id;
  await fetch('/api/battle/challenge', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      challenger: signedInLearner,
      opponentId: oppId,
      activityId: currentBattle.activityId,
      durationSec: currentBattle.durationSec,
      seriesId: currentBattle.seriesId
    })
  });
  showToast('Best-of-3 Rematch challenge sent!');
}

async function generateTournamentBracket(size) {
  const pool = [...appData.students].slice(0, size);
  if (pool.length < 2) { showToast('Need at least 2 learners to build a bracket.'); return; }
  const res = await fetch('/api/battle/tournament', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action: 'create', players: pool })
  });
  const payload = await res.json();
  if (payload.ok) renderTournamentBracket(payload.tournament);
}

async function clearTournamentBracket() {
  await fetch('/api/battle/tournament', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action: 'clear' })
  });
  renderTournamentBracket(null);
}

async function advanceTournamentMatch(rIdx, mIdx, winnerId) {
  const res = await fetch('/api/battle/tournament', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action: 'advance', roundIndex: rIdx, matchIndex: mIdx, winnerId })
  });
  const payload = await res.json();
  if (payload.ok) renderTournamentBracket(payload.tournament);
}

function renderTournamentBracket(t) {
  const el = document.getElementById('tournamentBracketView');
  if (!el) return;
  if (!t) {
    el.innerHTML = '<div class="text-xs text-muted">No active tournament bracket. Click a button above to generate one.</div>';
    return;
  }
  el.innerHTML = t.rounds.map((r, rIdx) => `
    <div class="bracket-round">
      <div class="stat-label" style="text-align:center;">${escapeHtml(r.name)}</div>
      ${r.matches.map((m, mIdx) => {
        const p1 = m.p1 || { id: '', name: 'TBD' };
        const p2 = m.p2 || { id: '', name: 'TBD' };
        return `<div class="bracket-match">
          <div class="bracket-player ${m.winnerId === p1.id && p1.id ? 'winner' : ''}" onclick="${p1.id ? `advanceTournamentMatch(${rIdx},${mIdx},'${p1.id}')` : ''}">${escapeHtml(p1.name)}</div>
          <div class="bracket-player ${m.winnerId === p2.id && p2.id ? 'winner' : ''}" onclick="${p2.id ? `advanceTournamentMatch(${rIdx},${mIdx},'${p2.id}')` : ''}">${escapeHtml(p2.name)}</div>
        </div>`;
      }).join('')}
    </div>
  `).join('') + (t.champion ? `<div class="bracket-round"><div class="stat-label" style="text-align:center;">👑 Champion</div><div class="bracket-match" style="text-align:center;font-weight:800;background:var(--warning-bg);">${escapeHtml(t.champion.name)}</div></div>` : '');
}


/* === Admin First-Time Setup, Full Learner Edit/Delete & Wallpapers (update2.py) === */
function applyRoleTheme(isAdmin) {
  document.body.classList.toggle('theme-admin', !!isAdmin);
  document.body.classList.toggle('theme-learner', !isAdmin);
}

function applySavedWallpaper() {
  const url = (appData && appData.wallpaper) || '';
  if (url) {
    document.body.style.backgroundImage = `url('${url}')`;
    document.body.classList.add('has-wallpaper');
  } else {
    document.body.style.backgroundImage = '';
    document.body.classList.remove('has-wallpaper');
  }
}

function setWallpaper(url) {
  appData.wallpaper = url || '';
  saveAppData();
  applySavedWallpaper();
  loadWallpapers();
  showToast(url ? 'Wallpaper applied!' : 'Wallpaper cleared.');
}

function handleWallpaperUpload(e) {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = ev => {
    setWallpaper(ev.target.result);
  };
  reader.readAsDataURL(file);
  e.target.value = '';
}

async function loadWallpapers() {
  const grid = document.getElementById('wallpaperGrid');
  if (!grid) return;
  let items = [];
  if (lanMode) {
    try {
      const res = await fetch('/api/wallpapers', { cache: 'no-store' });
      const data = await res.json();
      items = data.wallpapers || [];
    } catch (e) {}
  }
  if (items.length === 0) {
    grid.innerHTML = '<div class="text-xs text-muted" style="grid-column:1/-1;">No images in <code>wallpapers/</code> yet. Use Upload Wallpaper above or drop images into the folder.</div>';
    return;
  }
  grid.innerHTML = items.map(w => `
    <div class="wallpaper-thumb ${appData.wallpaper === w.url ? 'selected' : ''}" onclick="setWallpaper('${escapeHtml(w.url)}')">
      <img src="${escapeHtml(w.url)}" alt="${escapeHtml(w.label)}">
      <div class="text-xs" style="padding:0.25rem;">${escapeHtml(w.label)}</div>
    </div>
  `).join('');
}

function completeAdminSetup(e) {
  e.preventDefault();
  const p1 = document.getElementById('setupAdminPass').value.trim();
  const p2 = document.getElementById('setupAdminPassConfirm').value.trim();
  const err = document.getElementById('setupAdminError');
  if (p1.length < 4 || p1 !== p2) {
    err.style.display = 'block';
    return;
  }
  err.style.display = 'none';
  appData.teacherPin = p1;
  saveAppData();
  document.getElementById('adminSetupModal').classList.remove('open');
  teacherUnlocked = true;
  applyRoleTheme(true);
  switchView('teacherView');
  loadWallpapers();
  showToast('Admin password saved!');
}

const _origHandleTeacherTabClick = handleTeacherTabClick;
handleTeacherTabClick = function() {
  if (!appData.teacherPin) {
    document.getElementById('setupAdminPass').value = '';
    document.getElementById('setupAdminPassConfirm').value = '';
    document.getElementById('setupAdminError').style.display = 'none';
    document.getElementById('adminSetupModal').classList.add('open');
    return;
  }
  _origHandleTeacherTabClick();
};

const _origSwitchView = switchView;
switchView = function(viewId) {
  applyRoleTheme(viewId === 'teacherView');
  _origSwitchView(viewId);
  if (viewId === 'teacherView') {
    loadWallpapers();
  }
};

function openEditLearnerModal(id) {
  const s = appData.students.find(item => item.id === id);
  if (!s) return;
  document.getElementById('learnerModalTitle').textContent = 'Edit Learner';
  document.getElementById('editLearnerId').value = s.id;
  document.getElementById('modalLearnerName').value = s.name;
  document.getElementById('modalLearnerAdminNo').value = s.adminNo;
  document.getElementById('modalLearnerPin').value = s.pin;
  document.getElementById('modalLearnerClass').innerHTML = appData.classes.map(c => `<option value="${escapeHtml(c)}" ${c === s.className ? 'selected' : ''}>${escapeHtml(c)}</option>`).join('');
  document.getElementById('learnerModal').classList.add('open');
}

window.addEventListener('DOMContentLoaded', () => {
  applySavedWallpaper();
  applyRoleTheme(false);
});


/* === Class History, 12-Month Retention, Export/Import & Clear (update3.py) === */
let classHistoryRecords = [];

async function loadClassHistory() {
  if (lanMode) {
    try {
      const res = await fetch('/api/history', { cache: 'no-store' });
      const payload = await res.json();
      classHistoryRecords = payload.history || [];
    } catch (e) {
      classHistoryRecords = [...(appData.results || [])];
    }
  } else {
    const cutoff = Date.now() - (365 * 24 * 60 * 60 * 1000);
    classHistoryRecords = (appData.results || []).filter(r => !r.recordedAtMs || r.recordedAtMs >= cutoff);
  }
  const cf = document.getElementById('historyClassFilter');
  if (cf) {
    const prev = cf.value;
    cf.innerHTML = '<option value="ALL">All Classes</option>' + appData.classes.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
    if (prev && [...cf.options].some(o => o.value === prev)) cf.value = prev;
  }
  renderClassHistory();
}

function renderClassHistory() {
  const tbody = document.getElementById('classHistoryTableBody');
  if (!tbody) return;
  const q = (document.getElementById('historySearchInput')?.value || '').trim().toLowerCase();
  const cf = document.getElementById('historyClassFilter')?.value || 'ALL';
  const rows = classHistoryRecords.filter(r => {
    if (cf !== 'ALL' && r.className !== cf) return false;
    if (!q) return true;
    return [r.studentName, r.adminNo, r.className, r.activityTitle, r.timestamp].some(v => String(v || '').toLowerCase().includes(q));
  });
  const badge = document.getElementById('historyCountBadge');
  if (badge) badge.textContent = `${rows.length} / ${classHistoryRecords.length} records`;
  if (rows.length === 0) {
    tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; padding:1.5rem; color:var(--text-muted);">No matching history records found.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map(r => `
    <tr>
      <td class="text-xs text-muted">${escapeHtml(r.timestamp || '')}</td>
      <td><strong>${escapeHtml(r.studentName || '')}</strong></td>
      <td class="font-mono text-xs">${escapeHtml(r.adminNo || '')}</td>
      <td><span class="badge badge-gray">${escapeHtml(r.className || '')}</span></td>
      <td>${escapeHtml(r.activityTitle || '')}</td>
      <td>${Math.round((r.durationSec || 60) / 60)} min</td>
      <td><strong style="color:var(--primary);">${r.wpm ?? 0}</strong></td>
      <td>${r.accuracy ?? 0}%</td>
      <td>${r.errors ?? 0}</td>
    </tr>
  `).join('');
}

function exportClassHistoryJSON() {
  const blob = new Blob([JSON.stringify(classHistoryRecords, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `typecraft_class_history_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('Class history exported!');
}

function importClassHistoryJSON(e) {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = async ev => {
    try {
      const parsed = JSON.parse(ev.target.result);
      if (!Array.isArray(parsed)) { showToast('Invalid history JSON file.'); return; }
      if (lanMode) {
        const res = await fetch('/api/history/import', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ history: parsed })
        });
        const payload = await res.json();
        if (payload.ok) {
          showToast(`Imported! Total records: ${payload.count}`);
          await loadClassHistory();
        }
      } else {
        appData.results = parsed;
        saveAppData();
        await loadClassHistory();
        showToast('History imported locally.');
      }
    } catch (err) {
      showToast('Could not parse JSON file.');
    }
  };
  reader.readAsText(file);
  e.target.value = '';
}

function openClearHistoryModal() {
  document.getElementById('clearHistoryConfirmInput').value = '';
  document.getElementById('clearHistoryError').style.display = 'none';
  document.getElementById('clearHistoryModal').classList.add('open');
}

function closeClearHistoryModal() {
  document.getElementById('clearHistoryModal').classList.remove('open');
}

async function confirmClearHistory(e) {
  e.preventDefault();
  const txt = document.getElementById('clearHistoryConfirmInput').value.trim();
  const err = document.getElementById('clearHistoryError');
  if (txt !== 'CLEAR HISTORY') {
    err.style.display = 'block';
    return;
  }
  err.style.display = 'none';
  if (lanMode) {
    const res = await fetch('/api/history/clear', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirmText: txt })
    });
    if (!res.ok) { showToast('Failed to clear history on server.'); return; }
  }
  appData.results = [];
  classHistoryRecords = [];
  saveAppData();
  renderClassHistory();
  renderLeaderboard();
  closeClearHistoryModal();
  showToast('All class history cleared.');
}


/* === Teacher Monitoring & Analytics — Phase 1 & 2 (update4.py) === */
function getBenchmarks() {
  if (!appData.benchmarks) appData.benchmarks = { targetWpm: 25, targetAcc: 92 };
  return appData.benchmarks;
}

function saveBenchmarks() {
  const targetWpm = Math.max(5, Number(document.getElementById('benchWpmInput')?.value || 25));
  const targetAcc = Math.min(100, Math.max(50, Number(document.getElementById('benchAccInput')?.value || 92)));
  appData.benchmarks = { targetWpm, targetAcc };
  saveAppData();
  renderTeacherAnalytics();
  showToast('Benchmarks saved!');
}

async function refreshLiveDashboard() {
  const grid = document.getElementById('liveClassroomGrid');
  if (!grid) return;
  if (!lanMode) {
    grid.innerHTML = '<div class="text-xs text-muted">Start <code>lan_server.py</code> to monitor live connected learners.</div>';
    return;
  }
  try {
    const res = await fetch('/api/battle/lobby', { cache: 'no-store' });
    const payload = await res.json();
    const online = payload.online || [];
    if (online.length === 0) {
      grid.innerHTML = '<div class="text-xs text-muted">No learners currently connected.</div>';
      return;
    }
    grid.innerHTML = online.map(o => {
      const st = o.status === 'in_battle' ? 'In Battle' : 'Active / Ready';
      const dotCls = o.status === 'in_battle' ? 'in_battle' : 'idle';
      return `<div class="live-learner-card">
        <div class="flex-between">
          <strong>${escapeHtml(o.name)}</strong>
          <span class="text-xs"><span class="status-dot ${dotCls}"></span>${st}</span>
        </div>
        <div class="text-xs text-muted">${escapeHtml(o.adminNo || '—')} • ${escapeHtml(o.className || '—')}</div>
      </div>`;
    }).join('');
  } catch (e) {
    grid.innerHTML = '<div class="text-xs text-muted">Could not reach LAN server.</div>';
  }
}

function getAllResultsForAnalytics() {
  return (typeof classHistoryRecords !== 'undefined' && classHistoryRecords.length > 0)
    ? classHistoryRecords
    : (appData.results || []);
}

function renderTeacherAnalytics() {
  const bench = getBenchmarks();
  const wpmIn = document.getElementById('benchWpmInput');
  const accIn = document.getElementById('benchAccInput');
  if (wpmIn) wpmIn.value = bench.targetWpm;
  if (accIn) accIn.value = bench.targetAcc;

  const allRes = getAllResultsForAnalytics();
  const nowMs = Date.now();
  const fourteenDaysMs = 14 * 24 * 60 * 60 * 1000;

  let above = 0, onTrack = 0, developing = 0, support = 0;
  const flags = [];

  (appData.students || []).forEach(s => {
    const sr = allRes.filter(r => r.studentId === s.id).sort((a, b) => (a.recordedAtMs || 0) - (b.recordedAtMs || 0));
    if (sr.length === 0) {
      support++;
      flags.push({ name: s.name, cls: s.className, tags: [{ text: 'No tests yet', kind: 'warn' }] });
      return;
    }
    const avgWpm = Math.round(sr.reduce((t, r) => t + (r.wpm || 0), 0) / sr.length);
    const avgAcc = Math.round(sr.reduce((t, r) => t + (r.accuracy || 0), 0) / sr.length);
    if (avgWpm >= bench.targetWpm * 1.15 && avgAcc >= bench.targetAcc) above++;
    else if (avgWpm >= bench.targetWpm && avgAcc >= bench.targetAcc - 3) onTrack++;
    else if (avgWpm >= bench.targetWpm * 0.75) developing++;
    else support++;

    const stuTags = [];
    if (avgAcc < 85) stuTags.push({ text: `Low Acc (${avgAcc}%)`, kind: 'danger' });
    if (sr.length >= 4) {
      const last = sr[sr.length - 1].wpm || 0;
      const prevAvg = sr.slice(0, -1).reduce((t, r) => t + (r.wpm || 0), 0) / (sr.length - 1);
      if (last <= prevAvg - 1) stuTags.push({ text: 'No WPM growth', kind: 'warn' });
    }
    const lastMs = sr[sr.length - 1].recordedAtMs || 0;
    if (lastMs && (nowMs - lastMs) > fourteenDaysMs) {
      stuTags.push({ text: 'Inactive 14d+', kind: 'warn' });
    }
    if (stuTags.length > 0) flags.push({ name: s.name, cls: s.className, tags: stuTags });
  });

  const bar = document.getElementById('benchmarkSummaryBar');
  if (bar) {
    bar.innerHTML = `
      <span class="flag-pill ok">Above Target: ${above}</span>
      <span class="flag-pill ok" style="background:var(--primary-light);color:var(--primary-text);">On Track: ${onTrack}</span>
      <span class="flag-pill warn">Developing: ${developing}</span>
      <span class="flag-pill">Needs Support: ${support}</span>
    `;
  }

  const flagEl = document.getElementById('needsAttentionList');
  if (flagEl) {
    if (flags.length === 0) {
      flagEl.innerHTML = '<div class="text-xs text-muted">✅ All learners are on track — no at-risk flags!</div>';
    } else {
      flagEl.innerHTML = flags.map(f => `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.25rem; background:var(--bg-surface); padding:0.45rem 0.65rem; border-radius:var(--radius-sm); border:1px solid var(--border-light);">
          <span class="text-sm"><strong>${escapeHtml(f.name)}</strong> <span class="text-xs text-muted">(${escapeHtml(f.cls)})</span></span>
          <div>${f.tags.map(t => `<span class="flag-pill ${t.kind === 'warn' ? 'warn' : ''}">${escapeHtml(t.text)}</span>`).join('')}</div>
        </div>
      `).join('');
    }
  }

  const sel = document.getElementById('analyticsLearnerSelect');
  if (sel) {
    const prev = sel.value;
    sel.innerHTML = (appData.students || []).map(s => `<option value="${s.id}">${escapeHtml(s.name)} (${escapeHtml(s.className)})</option>`).join('');
    if (prev && [...sel.options].some(o => o.value === prev)) sel.value = prev;
  }
  renderGrowthChart();
}

function renderGrowthChart() {
  const container = document.getElementById('growthChartContainer');
  const sel = document.getElementById('analyticsLearnerSelect');
  if (!container || !sel || !sel.value) {
    if (container) container.innerHTML = '<div class="text-xs text-muted" style="padding:1rem;">Add learners and complete sessions to view growth charts.</div>';
    return;
  }
  const allRes = getAllResultsForAnalytics();
  const pts = allRes
    .filter(r => r.studentId === sel.value)
    .sort((a, b) => (a.recordedAtMs || 0) - (b.recordedAtMs || 0));

  if (pts.length === 0) {
    container.innerHTML = '<div class="text-xs text-muted" style="padding:1rem;">No completed sessions for this learner yet.</div>';
    return;
  }

  const W = 680, H = 200, padL = 42, padR = 20, padT = 18, padB = 28;
  const maxVal = Math.max(100, ...pts.map(p => p.wpm || 0));
  const xStep = pts.length > 1 ? (W - padL - padR) / (pts.length - 1) : 0;
  const xAt = i => pts.length > 1 ? padL + i * xStep : (W / 2);
  const yAt = v => H - padB - ((v / maxVal) * (H - padT - padB));

  const wpmLine = pts.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.wpm || 0).toFixed(1)}`).join(' ');
  const accLine = pts.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.accuracy || 0).toFixed(1)}`).join(' ');

  const gridLines = [0, 25, 50, 75, 100].map(v => {
    const y = yAt(v);
    return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="4,4"/>
            <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#64748b">${v}</text>`;
  }).join('');

  const wpmDots = pts.map((p, i) => `<circle cx="${xAt(i)}" cy="${yAt(p.wpm || 0)}" r="4" fill="#2563eb"><title>Session ${i + 1}: ${p.wpm} WPM</title></circle>`).join('');
  const accDots = pts.map((p, i) => `<circle cx="${xAt(i)}" cy="${yAt(p.accuracy || 0)}" r="3.5" fill="#16a34a"><title>Session ${i + 1}: ${p.accuracy}% Acc</title></circle>`).join('');

  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%; max-width:${W}px; height:auto; display:block;">
      ${gridLines}
      <polyline fill="none" stroke="#16a34a" stroke-width="2.2" points="${accLine}"/>
      <polyline fill="none" stroke="#2563eb" stroke-width="2.8" points="${wpmLine}"/>
      ${accDots}
      ${wpmDots}
      <text x="${padL}" y="${H - 6}" font-size="10" fill="#64748b">Oldest (${pts.length} sessions)</text>
      <text x="${W - padR}" y="${H - 6}" text-anchor="end" font-size="10" fill="#64748b">Latest</text>
    </svg>
    <div class="flex-gap text-xs" style="margin-top:0.35rem;">
      <span style="color:#2563eb; font-weight:700;">● WPM</span>
      <span style="color:#16a34a; font-weight:700;">● Accuracy %</span>
    </div>
  `;
}

// Auto-refresh Live Classroom Dashboard while in Live Session tab
setInterval(() => {
  const panel = document.getElementById('panelLiveSession');
  if (panel && panel.classList.contains('active') && teacherUnlocked) {
    refreshLiveDashboard();
  }
}, 3000);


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
  return String(str || '').replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');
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
    `5 0 obj << /Length ${stream.length} >> stream
${stream}
endstream endobj`
  ];
  let pdf = '%PDF-1.4\n';
  const offsets = [0];
  objects.forEach(obj => {
    offsets.push(pdf.length);
    pdf += obj + '\n';
  });
  const xrefPos = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objects.length; i++) {
    pdf += String(offsets[i]).padStart(10, '0') + ' 00000 n \n';
  }
  pdf += `trailer << /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF`;

  const blob = new Blob([pdf], { type: 'application/pdf' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `report_${d.stu.adminNo || 'learner'}.pdf`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('Compact PDF report downloaded!');
}

// === UPDATE6_START ===
const U6_STATE = {
  packs: [],
  archivedStudents: []
};

function u6GeneratePin() {
  return String(Math.floor(1000 + Math.random() * 9000));
}

function u6DetectDelimiter(line) {
  const tabs = (line.match(/\t/g) || []).length;
  const semis = (line.match(/;/g) || []).length;
  const commas = (line.match(/,/g) || []).length;
  if (tabs >= commas && tabs >= semis && tabs > 0) return "\t";
  if (semis > commas) return ";";
  return ",";
}

function u6ParseRosterCsv(rawText, existingStudents) {
  const lines = String(rawText || "")
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (!lines.length) return { valid: [], errors: ["No CSV rows provided."], duplicates: [] };

  const delim = u6DetectDelimiter(lines[0]);
  const existingAdmins = new Set((existingStudents || []).map((s) => String(s.adminNo || s.id || "").trim()));
  const seenInBatch = new Set();
  const valid = [];
  const duplicates = [];
  const errors = [];

  lines.forEach((line, idx) => {
    const cols = line.split(delim).map((c) => c.trim().replace(/^"|"$/g, ""));
    const lower0 = (cols[0] || "").toLowerCase();
    if (idx === 0 && (lower0 === "adminno" || lower0 === "admin_no" || lower0 === "id")) {
      return;
    }
    const [adminNo, firstName, surname, className, pinRaw] = cols;
    if (!adminNo || !firstName || !surname || !className) {
      errors.push("Row " + (idx + 1) + ": requires AdminNo, FirstName, Surname, Class.");
      return;
    }
    if (existingAdmins.has(adminNo) || seenInBatch.has(adminNo)) {
      duplicates.push(adminNo);
      return;
    }
    seenInBatch.add(adminNo);
    const pin = /^\d{4}$/.test(pinRaw || "") ? pinRaw : u6GeneratePin();
    valid.push({
      id: adminNo,
      adminNo,
      firstName,
      surname,
      name: firstName + " " + surname,
      className,
      pin,
      active: true
    });
  });

  return { valid, errors, duplicates };
}

function u6GetRosterArray() {
  if (typeof state !== "undefined" && Array.isArray(state.students)) return state.students;
  if (window.typeCraftState && Array.isArray(window.typeCraftState.students)) return window.typeCraftState.students;
  window.__u6Students = window.__u6Students || [];
  return window.__u6Students;
}

function u6SaveRosterArray(nextStudents) {
  if (typeof state !== "undefined") state.students = nextStudents;
  if (window.typeCraftState) window.typeCraftState.students = nextStudents;
  window.__u6Students = nextStudents;
  if (typeof saveState === "function") {
    try { saveState(); } catch (_) {}
  }
  if (typeof renderTeacherRoster === "function") {
    try { renderTeacherRoster(); } catch (_) {}
  }
}

function u6ApplyYearEndRollover(mapText, archiveText) {
  const students = u6GetRosterArray();
  const promoMap = new Map();
  String(mapText || "")
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
    .forEach((line) => {
      const parts = line.split(/=>|->/).map((p) => p.trim());
      if (parts.length === 2 && parts[0] && parts[1]) {
        promoMap.set(parts[0], parts[1]);
      }
    });

  const archiveSet = new Set(
    String(archiveText || "")
      .split(",")
      .map((c) => c.trim())
      .filter(Boolean)
  );

  const snapshot = {
    rolledOverAt: new Date().toISOString(),
    archivedCount: 0,
    promotedCount: 0,
    archivedStudents: []
  };

  const active = [];
  students.forEach((st) => {
    const cls = String(st.className || st.class || "").trim();
    if (archiveSet.has(cls)) {
      snapshot.archivedStudents.push(Object.assign({}, st, { archivedAt: snapshot.rolledOverAt }));
      snapshot.archivedCount += 1;
      return;
    }
    const nextCls = promoMap.get(cls);
    if (nextCls) {
      snapshot.promotedCount += 1;
      active.push(Object.assign({}, st, { className: nextCls, class: nextCls }));
    } else {
      active.push(st);
    }
  });

  U6_STATE.archivedStudents = U6_STATE.archivedStudents.concat(snapshot.archivedStudents);
  u6SaveRosterArray(active);

  if (navigator.sendBeacon || typeof fetch === "function") {
    fetch("/api/rollover-archive", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(snapshot)
    }).catch(() => {});
  }
  return snapshot;
}

function u6RenderPackSelectors() {
  const packSel = document.getElementById("u6-pack-select");
  const actSel = document.getElementById("u6-activity-select");
  if (!packSel || !actSel) return;

  packSel.innerHTML = "";
  U6_STATE.packs.forEach((pack, idx) => {
    const opt = document.createElement("option");
    opt.value = String(idx);
    opt.textContent = pack.title || pack._file || ("Pack " + (idx + 1));
    packSel.appendChild(opt);
  });

  const populateActivities = () => {
    const pIdx = Number(packSel.value || 0);
    const pack = U6_STATE.packs[pIdx] || { activities: [] };
    actSel.innerHTML = "";
    (pack.activities || []).forEach((act, aIdx) => {
      const opt = document.createElement("option");
      opt.value = String(aIdx);
      opt.textContent = (act.title || act.id || ("Task " + (aIdx + 1))) + (act.mode ? " [" + act.mode + "]" : "");
      actSel.appendChild(opt);
    });
  };

  packSel.onchange = populateActivities;
  populateActivities();
}

async function u6LoadActivityPacks() {
  const statusEl = document.getElementById("u6-pack-status");
  const candidates = ["packs/manifest.json", "packs/term1_foundations.json", "packs/sa_code_syntax.json"];
  const loaded = [];

  try {
    const res = await fetch("packs/manifest.json", { cache: "no-store" });
    if (res.ok) {
      const manifest = await res.json();
      const files = Array.isArray(manifest.packs) ? manifest.packs.map((x) => x.file).filter(Boolean) : [];
      for (const fname of files) {
        const pr = await fetch("packs/" + encodeURIComponent(fname), { cache: "no-store" });
        if (pr.ok) {
          const data = await pr.json();
          data._file = fname;
          loaded.push(data);
        }
      }
    }
  } catch (_) {}

  if (!loaded.length) {
    for (const url of candidates.slice(1)) {
      try {
        const r = await fetch(url, { cache: "no-store" });
        if (r.ok) loaded.push(await r.json());
      } catch (_) {}
    }
  }

  U6_STATE.packs = loaded;
  u6RenderPackSelectors();
  if (statusEl) {
    statusEl.textContent = loaded.length
      ? "Loaded " + loaded.length + " JSON activity pack(s)."
      : "No JSON activity packs found in packs/; import a .json pack.";
  }
}

function u6InitUpdate6() {
  const csvFile = document.getElementById("u6-csv-file");
  const csvInput = document.getElementById("u6-csv-input");
  const previewBtn = document.getElementById("u6-csv-preview-btn");
  const importBtn = document.getElementById("u6-csv-import-btn");
  const previewEl = document.getElementById("u6-csv-preview");

  if (csvFile && csvInput) {
    csvFile.addEventListener("change", async () => {
      const file = csvFile.files && csvFile.files[0];
      if (!file) return;
      csvInput.value = await file.text();
    });
  }

  const runPreview = () => {
    if (!csvInput || !previewEl) return null;
    const res = u6ParseRosterCsv(csvInput.value, u6GetRosterArray());
    previewEl.textContent =
      "Valid: " + res.valid.length +
      " | Duplicates skipped: " + res.duplicates.length +
      (res.errors.length ? " | Errors: " + res.errors.join("; ") : "");
    return res;
  };

  if (previewBtn) previewBtn.addEventListener("click", runPreview);
  if (importBtn) {
    importBtn.addEventListener("click", () => {
      const res = runPreview();
      if (!res || !res.valid.length) return;
      const merged = u6GetRosterArray().concat(res.valid);
      u6SaveRosterArray(merged);
      if (previewEl) {
        previewEl.textContent = "Imported " + res.valid.length + " learners (auto-PINs assigned where blank).";
      }
    });
  }

  const rolloverBtn = document.getElementById("u6-rollover-btn");
  const rolloverStatus = document.getElementById("u6-rollover-status");
  if (rolloverBtn) {
    rolloverBtn.addEventListener("click", () => {
      const confirmVal = (document.getElementById("u6-rollover-confirm") || {}).value || "";
      if (confirmVal.trim() !== "ROLLOVER") {
        if (rolloverStatus) rolloverStatus.textContent = "Type ROLLOVER in the confirmation box first.";
        return;
      }
      const mapVal = (document.getElementById("u6-rollover-map") || {}).value || "";
      const archVal = (document.getElementById("u6-archive-classes") || {}).value || "";
      const snap = u6ApplyYearEndRollover(mapVal, archVal);
      if (rolloverStatus) {
        rolloverStatus.textContent =
          "Rollover complete: " + snap.promotedCount + " promoted, " + snap.archivedCount + " archived.";
      }
    });
  }

  const loadActBtn = document.getElementById("u6-load-activity-btn");
  const packUpload = document.getElementById("u6-pack-upload");
  const packStatus = document.getElementById("u6-pack-status");

  if (loadActBtn) {
    loadActBtn.addEventListener("click", () => {
      const pIdx = Number((document.getElementById("u6-pack-select") || {}).value || 0);
      const aIdx = Number((document.getElementById("u6-activity-select") || {}).value || 0);
      const pack = U6_STATE.packs[pIdx];
      const act = pack && Array.isArray(pack.activities) ? pack.activities[aIdx] : null;
      if (!act) return;
      if (typeof loadCustomPassage === "function") {
        loadCustomPassage(act.text, act.title);
      } else {
        window.__u6ActivePassage = act;
      }
      if (packStatus) packStatus.textContent = "Loaded activity: " + (act.title || act.id);
    });
  }

  if (packUpload) {
    packUpload.addEventListener("change", async () => {
      const file = packUpload.files && packUpload.files[0];
      if (!file) return;
      try {
        const parsed = JSON.parse(await file.text());
        if (!Array.isArray(parsed.activities)) throw new Error("Missing activities array");
        parsed._file = file.name;
        U6_STATE.packs.push(parsed);
        u6RenderPackSelectors();
        if (packStatus) packStatus.textContent = "Imported pack: " + (parsed.title || file.name);
      } catch (err) {
        if (packStatus) packStatus.textContent = "Invalid pack JSON: " + err.message;
      }
    });
  }

  u6LoadActivityPacks();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", u6InitUpdate6);
} else {
  u6InitUpdate6();
}
// === UPDATE6_END ===

// === UPDATE7_START ===
const U7_QUEUE_KEY = "typecraft_u7_offline_queue_v1";
const U7_LOCKOUT_KEY = "typecraft_u7_lockout_v1";

function u7ReadQueue() {
  try {
    const raw = localStorage.getItem(U7_QUEUE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function u7WriteQueue(items) {
  try {
    localStorage.setItem(U7_QUEUE_KEY, JSON.stringify(items.slice(-200)));
  } catch (_) {}
}

function u7EnqueueResult(payload) {
  const q = u7ReadQueue();
  q.push({ queuedAt: new Date().toISOString(), payload });
  u7WriteQueue(q);
  u7UpdateConnPill();
}

function u7UpdateConnPill(onlineOverride) {
  const pill = document.getElementById("u7-conn-pill");
  if (!pill) return;
  const online = typeof onlineOverride === "boolean" ? onlineOverride : navigator.onLine !== false;
  const queued = u7ReadQueue().length;
  if (online && queued === 0) {
    pill.textContent = "LAN Connected";
    pill.className = "u7-pill u7-pill-ok";
  } else if (online && queued > 0) {
    pill.textContent = "LAN Connected (" + queued + " queued)";
    pill.className = "u7-pill u7-pill-warn";
  } else {
    pill.textContent = "Offline - Queued (" + queued + ")";
    pill.className = "u7-pill u7-pill-warn";
  }
}

async function u7FlushQueue() {
  const statusEl = document.getElementById("u7-ops-status");
  const q = u7ReadQueue();
  if (!q.length) {
    if (statusEl) statusEl.textContent = "Offline queue is already empty.";
    u7UpdateConnPill(true);
    return;
  }
  const remaining = [];
  let flushed = 0;
  for (const item of q) {
    try {
      const res = await fetch("/api/history", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(item.payload)
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      flushed += 1;
    } catch (_) {
      remaining.push(item);
    }
  }
  u7WriteQueue(remaining);
  u7UpdateConnPill(remaining.length === 0);
  if (statusEl) {
    statusEl.textContent = "Flushed " + flushed + " item(s); " + remaining.length + " remaining.";
  }
}

function u7ResetLearnerPin(adminNo, explicitPin) {
  const cleanAdmin = String(adminNo || "").trim();
  if (!cleanAdmin) return { ok: false, message: "Enter an Admin No." };
  const pin = /^\d{4}$/.test(String(explicitPin || "").trim())
    ? String(explicitPin).trim()
    : String(Math.floor(1000 + Math.random() * 9000));

  const rosters = [];
  if (typeof state !== "undefined" && Array.isArray(state.students)) rosters.push(state.students);
  if (window.typeCraftState && Array.isArray(window.typeCraftState.students)) rosters.push(window.typeCraftState.students);
  if (Array.isArray(window.__u6Students)) rosters.push(window.__u6Students);

  let updated = 0;
  rosters.forEach((arr) => {
    arr.forEach((st) => {
      const id = String(st.adminNo || st.id || "").trim();
      if (id === cleanAdmin) {
        st.pin = pin;
        updated += 1;
      }
    });
  });

  if (typeof saveState === "function") {
    try { saveState(); } catch (_) {}
  }
  return { ok: true, pin, updated, message: "PIN for " + cleanAdmin + " set to " + pin + "." };
}

function u7RecordAdminFailure(actor) {
  const cooldownMs = 5 * 60 * 1000;
  const maxFails = 5;
  let rec = { fails: [], lockedUntil: 0 };
  try {
    rec = JSON.parse(localStorage.getItem(U7_LOCKOUT_KEY) || "null") || rec;
  } catch (_) {}
  const now = Date.now();
  const recent = (rec.fails || []).filter((t) => now - t <= cooldownMs);
  recent.push(now);
  const lockedUntil = recent.length >= maxFails ? now + cooldownMs : (rec.lockedUntil || 0);
  const next = { fails: recent, lockedUntil, actor: actor || "teacher" };
  try { localStorage.setItem(U7_LOCKOUT_KEY, JSON.stringify(next)); } catch (_) {}
  return next;
}

async function u7LoadPermissionsReport() {
  const out = document.getElementById("u7-perms-output");
  if (!out) return;
  try {
    const res = await fetch("data/permissions_report.json", { cache: "no-store" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    const data = await res.json();
    const lines = (data.entries || []).map((e) => {
      const base = e.platform === "linux"
        ? e.path + " [" + e.owner + ":" + e.group + " " + e.mode + "]"
        : e.path + " [windows]";
      return base + " writable=" + e.probe_writable + (e.remediation ? " -> " + e.remediation : "");
    });
    out.textContent = "OS: " + data.os_name + " " + data.os_release + "\n" + lines.join("\n");
  } catch (err) {
    out.textContent = "Could not load data/permissions_report.json (" + err.message + "). Run update7.py.";
  }
}

function u7InitUpdate7() {
  window.u7EnqueueResult = u7EnqueueResult;
  window.u7RecordAdminFailure = u7RecordAdminFailure;

  const permBtn = document.getElementById("u7-load-perms-btn");
  if (permBtn) permBtn.addEventListener("click", u7LoadPermissionsReport);

  const resetBtn = document.getElementById("u7-reset-pin-btn");
  const statusEl = document.getElementById("u7-ops-status");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      const adm = (document.getElementById("u7-pin-admin") || {}).value || "";
      const pinVal = (document.getElementById("u7-pin-value") || {}).value || "";
      const res = u7ResetLearnerPin(adm, pinVal);
      if (statusEl) statusEl.textContent = res.message;
    });
  }

  const flushBtn = document.getElementById("u7-flush-queue-btn");
  if (flushBtn) flushBtn.addEventListener("click", u7FlushQueue);

  window.addEventListener("online", () => {
    u7UpdateConnPill(true);
    u7FlushQueue();
  });
  window.addEventListener("offline", () => u7UpdateConnPill(false));

  u7UpdateConnPill();
  u7LoadPermissionsReport();
  if (navigator.onLine !== false && u7ReadQueue().length > 0) {
    u7FlushQueue();
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", u7InitUpdate7);
} else {
  u7InitUpdate7();
}
// === UPDATE7_END ===
