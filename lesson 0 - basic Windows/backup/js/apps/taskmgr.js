import { getState, killTaskByPid, injectFrozenTask } from '../state.js';
import { toast } from './utilities.js';

export function renderTaskManager(win, body) {
  const s = getState();
  const rows = s.frozenProcesses || [];

  body.innerHTML = `
    <div style="display:flex;flex-direction:column;height:100%;font-size:12px;">
      <div style="display:flex;align-items:center;justify-content:space-between;padding:10px 14px;border-bottom:1px solid var(--border-color);">
        <div>
          <strong>Task Manager</strong>
          <span class="muted">• Tasks ended this session: ${s.tasksKilled || 0}</span>
        </div>
        <button class="btn" id="tm-spawn">+ Simulate Frozen App</button>
      </div>

      <div class="scroll-thin" style="flex:1;overflow:auto;padding:10px;">
        <table style="width:100%;border-collapse:collapse;">
          <thead>
            <tr style="text-align:left;border-bottom:1px solid var(--border-color);">
              <th style="padding:6px;">PID</th>
              <th style="padding:6px;">Process / App</th>
              <th style="padding:6px;">Status</th>
              <th style="padding:6px;">Memory</th>
              <th style="padding:6px;">Action</th>
            </tr>
          </thead>
          <tbody>
            ${rows.length === 0 ? `
              <tr><td colspan="5" class="muted" style="padding:18px;text-align:center;">No frozen tasks running.</td></tr>
            ` : rows.map((p) => `
              <tr style="border-bottom:1px solid var(--border-color);">
                <td style="padding:8px 6px;">${p.pid}</td>
                <td style="padding:8px 6px;font-weight:600;">${p.name}</td>
                <td style="padding:8px 6px;color:var(--danger);">${p.status}</td>
                <td style="padding:8px 6px;">${p.memoryMB} MB</td>
                <td style="padding:8px 6px;">
                  <button class="btn btn-danger" data-kill="${p.pid}">End task</button>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div>
    </div>
  `;

  body.querySelector('#tm-spawn').onclick = () => {
    injectFrozenTask('POWERPNT.EXE (Unresponsive Deck)');
    toast('Spawned a simulated frozen task.');
    renderTaskManager(win, body);
  };

  body.querySelectorAll('[data-kill]').forEach((btn) => {
    btn.onclick = () => {
      const pid = Number(btn.dataset.kill);
      if (killTaskByPid(pid)) {
        toast(`Ended task PID ${pid}. Mission counter updated.`);
        renderTaskManager(win, body);
      }
    };
  });
}