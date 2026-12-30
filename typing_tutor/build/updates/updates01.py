#!/usr/bin/env python3
"""
update1.py — Apply Battle Mode upgrades (1–5) to TypeCraft LAN.
Run from the root folder (same folder as lan_server.py and index.html):
    python update1.py

Automatically creates a backup in ./backup_before_update1/ before editing.
"""

import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(ROOT, "backup_before_update1")


def backup_file(rel_path):
    src = os.path.join(ROOT, rel_path)
    if os.path.isfile(src):
        dst = os.path.join(BACKUP_DIR, rel_path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        print(f"  [BACKUP] {rel_path}")


def patch_css():
    rel = os.path.join("css", "styles.css")
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]   {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "opponent-cursor" in content and "bracket-grid" in content:
        print(f"  [OK]     {rel} already contains Battle Mode styles")
        return

    backup_file(rel)
    addition = """
/* === Battle Mode Upgrades (update1.py) === */
.battle-lanes { display: flex; flex-direction: column; gap: 0.75rem; }
.battle-lane { background: var(--bg-subtle); border: 1px solid var(--border-light); border-radius: var(--radius-md); padding: 0.85rem 1rem; }
.online-row { display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; padding: 0.65rem 0.85rem; border: 1px solid var(--border-light); border-radius: var(--radius-md); background: var(--bg-surface); }

/* Ghost Car / Opponent Pace Indicator */
.char.opponent-cursor { box-shadow: inset 0 -3px 0 #f59e0b; background: rgba(245, 158, 11, 0.22); }
.combo-pill { display: inline-flex; align-items: center; gap: 0.25rem; padding: 0.15rem 0.5rem; border-radius: var(--radius-full); font-size: 0.72rem; font-weight: 800; background: #fef3c7; color: #b45309; }
.floor-warn { background: var(--danger-bg); color: var(--danger-text); }

/* Tournament Bracket (Knockout) */
.bracket-grid { display: flex; gap: 1rem; overflow-x: auto; padding: 0.5rem 0; }
.bracket-round { min-width: 210px; display: flex; flex-direction: column; gap: 0.75rem; justify-content: space-around; }
.bracket-match { background: var(--bg-subtle); border: 1px solid var(--border); border-radius: var(--radius-md); padding: 0.55rem; display: flex; flex-direction: column; gap: 0.35rem; }
.bracket-player { display: flex; justify-content: space-between; align-items: center; padding: 0.3rem 0.5rem; border-radius: var(--radius-sm); background: var(--bg-surface); font-size: 0.8rem; cursor: pointer; }
.bracket-player.winner { background: var(--success-bg); color: var(--success-text); font-weight: 700; }
"""
    with open(path, "a", encoding="utf-8") as f:
        f.write(addition)
    print(f"  [UPDATED] {rel}")


def patch_index_html():
    rel = "index.html"
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]   {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "tournamentBracketView" in content and "battleComboPill" in content:
        print(f"  [OK]     {rel} already contains Battle Mode markup")
        return

    backup_file(rel)
    changed = False

    # Add Tournament Bracket section inside Battle Lobby card if missing
    if "tournamentBracketView" not in content:
        marker = '<p class="text-xs text-muted">Accuracy Floor:'
        alt_marker = 'id="battleDurationSelect"'
        bracket_html = """
        <!-- Class Tournament Bracket (Knockout) -->
        <div style="margin-top: 1.25rem; padding-top: 1.25rem; border-top: 1px solid var(--border-light);">
          <div class="flex-between" style="margin-bottom: 0.65rem;">
            <div>
              <h3>🏆 Class Tournament Bracket (Knockout)</h3>
              <p class="text-xs text-muted">Quick 4- or 8-learner bracket for the projector screen. Click a learner to advance them.</p>
            </div>
            <div class="flex-gap">
              <button class="btn btn-primary btn-sm" onclick="generateTournamentBracket(4)">+ 4-Learner Bracket</button>
              <button class="btn btn-primary btn-sm" onclick="generateTournamentBracket(8)">+ 8-Learner Bracket</button>
              <button class="btn btn-secondary btn-sm" onclick="clearTournamentBracket()">Clear</button>
            </div>
          </div>
          <div id="tournamentBracketView" class="bracket-grid"></div>
        </div>
"""
        if marker in content:
            idx = content.find("</div>", content.find(marker))
            if idx != -1:
                insert_at = content.find("</div>", idx + 6)
                if insert_at != -1:
                    content = content[:insert_at] + bracket_html + content[insert_at:]
                    changed = True
        elif alt_marker in content:
            idx = content.find("</div>", content.find(alt_marker))
            if idx != -1:
                content = content[:idx + 6] + bracket_html + content[idx + 6:]
                changed = True

    # Add Combo Pill & Rematch button to Battle Arena header if missing
    if "battleComboPill" not in content and 'id="battleTimerBadge"' in content:
        target = '<span class="badge badge-blue font-mono" id="battleTimerBadge"'
        addition = '<span class="combo-pill" id="battleComboPill">🔥 0 Streak (1.0×)</span>\n            '
        content = content.replace(target, addition + target, 1)
        changed = True

    if "btnBattleRematch" not in content and "leaveBattleArena()" in content:
        target = '<button class="btn btn-secondary btn-sm" onclick="leaveBattleArena()">'
        addition = '<button class="btn btn-primary btn-sm" id="btnBattleRematch" style="display:none;" onclick="requestBattleRematch()">↻ Rematch (Best of 3)</button>\n            '
        content = content.replace(target, addition + target, 1)
        changed = True

    # Add badge slots to P1 & P2 score readouts if missing
    if "battleP1Badges" not in content and 'id="battleP1Score"' in content:
        content = content.replace('id="battleP1Score" style="color:var(--primary);">0</strong>', 'id="battleP1Score" style="color:var(--primary);">0</strong> <span id="battleP1Badges"></span>', 1)
        changed = True
    if "battleP2Badges" not in content and 'id="battleP2Score"' in content:
        content = content.replace('id="battleP2Score" style="color:var(--primary);">0</strong>', 'id="battleP2Score" style="color:var(--primary);">0</strong> <span id="battleP2Badges"></span>', 1)
        changed = True

    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [UPDATED] {rel}")
    else:
        print(f"  [SKIP]   {rel} — could not locate expected insertion markers")


def patch_app_js():
    rel = os.path.join("js", "app.js")
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path):
        print(f"  [SKIP]   {rel} not found")
        return

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if "generateTournamentBracket" in content and "requestBattleRematch" in content:
        print(f"  [OK]     {rel} already contains Battle Mode upgrade functions")
        return

    backup_file(rel)

    js_addition = """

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
"""
    with open(path, "a", encoding="utf-8") as f:
        f.write(js_addition)
    print(f"  [UPDATED] {rel}")


def main():
    print("=" * 60)
    print("  TypeCraft LAN — Applying Battle Mode Updates (update1.py)")
    print("=" * 60)
    patch_css()
    patch_index_html()
    patch_app_js()
    print("-" * 60)
    print("  Done! Backups saved to:", BACKUP_DIR)
    print("  Restart `python lan_server.py` and refresh your browser.")
    print("=" * 60)


if __name__ == "__main__":
    main()