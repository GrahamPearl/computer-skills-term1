import { getState, saveState } from './state.js';
import { getFolderChildren } from './vfs.js';
import { openApp, registerRefreshHook } from './apps/utilities.js';

function ensureCmdTelemetry(state) {
  state.cmdTelemetry = state.cmdTelemetry || {
    history: [],
    commandsUsed: [],
  };
  return state.cmdTelemetry;
}

export function renderCmdLab(win, body) {
  const s = getState();
  const tel = ensureCmdTelemetry(s);
  win.opts.cwd = win.opts.cwd || ['C:', 'Users', 'Learner', 'Documents'];

  const promptLabel = () => `${win.opts.cwd.join('\\')}>`;

  body.innerHTML = `
    <div style="background:#0c0c0c;color:#e5e7eb;font-family:Consolas,monospace;font-size:12px;padding:12px;height:100%;display:flex;flex-direction:column;gap:8px;">
      <div id="cmd-log" class="scroll-thin" style="flex:1;overflow:auto;white-space:pre-wrap;line-height:1.45;">Microsoft Windows [Version 11.0.26100 Sim]
Try: ipconfig, ping moodle.hhs.co.za, tracert www.google.com, dir, cd, echo, type, cls, help
</div>
      <form id="cmd-entry-form" style="display:flex;align-items:center;gap:6px;">
        <span id="cmd-prompt" style="color:#93c5fd;">${promptLabel()}</span>
        <input id="cmd-input" autocomplete="off" spellcheck="false" style="flex:1;background:transparent;color:#fff;border:0;outline:none;font-family:inherit;font-size:12px;" autofocus />
      </form>
    </div>
  `;

  const log = body.querySelector('#cmd-log');
  const promptEl = body.querySelector('#cmd-prompt');
  const input = body.querySelector('#cmd-input');

  const append = (text) => {
    log.textContent += `
${text}`;
    log.scrollTop = log.scrollHeight;
  };

  const runCommand = (rawLine) => {
    const line = rawLine.trim();
    if (!line) return;
    append(`${promptLabel()} ${line}`);

    const parts = line.split(/\s+/);
    const cmd = parts[0].toLowerCase();
    const args = parts.slice(1);

    tel.history.push(line);
    if (!tel.commandsUsed.includes(cmd)) tel.commandsUsed.push(cmd);

    const online = Boolean(s.settings?.wifi);

    if (cmd === 'help') {
      append('Available: help, cls, dir, cd, echo, type, whoami, ipconfig, ping <host>, tracert <host>, taskmgr, calc, notepad');
    } else if (cmd === 'cls') {
      log.textContent = '';
    } else if (cmd === 'whoami') {
      append(`desktop-lab\${(s.studentSession?.adminNo || 'learner').toLowerCase()}`);
    } else if (cmd === 'echo') {
      append(args.join(' '));
    } else if (cmd === 'dir') {
      const children = getFolderChildren(win.opts.cwd);
      if (!children) {
        append('The system cannot find the path specified.');
      } else {
        const names = Object.entries(children);
        append(` Directory of ${win.opts.cwd.join('\\')}
` + (names.length ? names.map(([n, v]) => `  ${v.type === 'folder' ? '<DIR>' : 'FILE '}  ${n}`).join('\n') : '  (empty)'));
      }
    } else if (cmd === 'cd') {
      const target = args.join(' ');
      if (!target) {
        append(win.opts.cwd.join('\\'));
      } else if (target === '..') {
        if (win.opts.cwd.length > 1) win.opts.cwd = win.opts.cwd.slice(0, -1);
      } else {
        const children = getFolderChildren(win.opts.cwd) || {};
        const match = Object.keys(children).find((k) => k.toLowerCase() === target.toLowerCase() && children[k].type === 'folder');
        if (match) win.opts.cwd = [...win.opts.cwd, match];
        else append('The system cannot find the path specified.');
      }
      promptEl.textContent = promptLabel();
    } else if (cmd === 'type') {
      const target = args.join(' ');
      const children = getFolderChildren(win.opts.cwd) || {};
      const match = Object.keys(children).find((k) => k.toLowerCase() === target.toLowerCase() && children[k].type === 'file');
      if (!match) append('The system cannot find the file specified.');
      else append(String(children[match].content || ''));
    } else if (cmd === 'ipconfig') {
      if (!online) {
        append(`Windows IP Configuration

Ethernet adapter Ethernet0:
   Media State . . . . . . . . . . : Media disconnected');
      } else {
        append('Windows IP Configuration

Wireless LAN adapter Wi-Fi:
   Connection-specific DNS Suffix  . : hhs.co.za
   IPv4 Address. . . . . . . . . . . : 192.168.10.42
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : 192.168.10.1`);
      }
    } else if (cmd === 'ping') {
      const host = args[0] || 'moodle.hhs.co.za';
      if (!online) {
        append(`Ping request could not find host ${host}. Please check your network connection.`);
      } else {
        append(`Pinging ${host} [198.51.100.24] with 32 bytes of data:
Reply from 198.51.100.24: bytes=32 time=14ms TTL=56
Reply from 198.51.100.24: bytes=32 time=15ms TTL=56
Ping statistics for ${host}: Packets: Sent = 4, Received = 4, Lost = 0 (0% loss).`);
      }
    } else if (cmd === 'tracert') {
      const host = args[0] || 'www.google.com';
      if (!online) {
        append(`Unable to resolve target system name ${host}.`);
      } else {
        append(`Tracing route to ${host} [142.250.190.78] over a maximum of 30 hops:
  1    2 ms    2 ms    1 ms  lab-gw.hhs.co.za [192.168.10.1]
  2   11 ms   10 ms   12 ms  isp-edge.za [10.200.0.1]
  3   16 ms   15 ms   16 ms  ${host} [142.250.190.78]
Trace complete.`);
      }
    } else if (cmd === 'taskmgr') {
      openApp('taskmgr');
      append('Launching Task Manager...');
    } else if (cmd === 'calc') {
      openApp('calc');
      append('Launching Calculator...');
    } else if (cmd === 'notepad') {
      openApp('notepad');
      append('Launching Notepad...');
    } else {
      append(`'${cmd}' is not recognized as an internal or external command.`);
    }

    saveState();
    registerRefreshHook.refreshAll();
  };

  body.querySelector('#cmd-entry-form').onsubmit = (e) => {
    e.preventDefault();
    const val = input.value;
    input.value = '';
    runCommand(val);
  };
}
