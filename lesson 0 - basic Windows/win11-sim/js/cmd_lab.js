import { getState, saveState } from './state.js';
import { getFolderChildren, isDriveAvailable } from './vfs.js';
import { openApp } from './apps/utilities.js';

export function renderCmdLab(win, body) {
  win.opts.cwd = win.opts.cwd || ['C:', 'Users', 'Learner', 'Documents'];
  const label = () => (win.opts.cwd.length > 1 ? win.opts.cwd.join('\\') : `${win.opts.cwd[0]}\\`) + '>';

  body.innerHTML = `
    <div style="background:#0c0c0c;color:#e5e7eb;font-family:Consolas,monospace;font-size:12px;padding:12px;height:100%;display:flex;flex-direction:column;gap:8px;">
      <div data-log class="scroll-thin" style="flex:1;overflow:auto;white-space:pre-wrap;">Microsoft Windows [Version 11 Sim]
Type help for commands.</div>
      <form style="display:flex;gap:6px;">
        <span data-prompt style="color:#93c5fd;"></span>
        <input autocomplete="off" spellcheck="false" style="flex:1;background:transparent;color:#fff;border:0;outline:none;font-family:inherit;" />
      </form>
    </div>`;

  const log = body.querySelector('[data-log]');
  const promptEl = body.querySelector('[data-prompt]');
  const input = body.querySelector('input');
  const print = (t) => { log.textContent += `\n${t}`; log.scrollTop = log.scrollHeight; };
  const find = (dir, name, type) => Object.entries(getFolderChildren(dir) || {})
    .find(([k, v]) => v.type === type && k.toLowerCase() === name.toLowerCase());

  const changeDir = (target) => {
    let dir = [...win.opts.cwd];
    if (/^[a-z]:/i.test(target)) dir = [target.slice(0, 2).toUpperCase()];
    else if (/^[\\/]/.test(target)) dir = [dir[0]];
    const state = isDriveAvailable(dir[0]);
    if (!state.ok) return print(state.reason);
    for (const part of target.replace(/^[a-z]:/i, '').split(/[\\/]+/).filter(Boolean)) {
      if (part === '..') { if (dir.length > 1) dir.pop(); continue; }
      if (part === '.') continue;
      const hit = find(dir, part, 'folder');
      if (!hit) return print('The system cannot find the path specified.');
      dir.push(hit[0]);
    }
    win.opts.cwd = dir;
  };

  const run = (line) => {
    const s = getState();
    const online = Boolean(s.settings.wifi);
    print(`${label()} ${line}`);
    const [first, ...args] = line.replace(/^cd(?=[.\\])/i, 'cd ').split(/\s+/);
    const cmd = first.toLowerCase();
    const arg = args.join(' ').replace(/"/g, '');
    s.cmdTelemetry = s.cmdTelemetry || { history: [], commandsUsed: [] };
    s.cmdTelemetry.history.push(line);
    if (!s.cmdTelemetry.commandsUsed.includes(cmd)) s.cmdTelemetry.commandsUsed.push(cmd);

    if (cmd === 'help') print('help, cls, dir, cd, s:, echo, type, whoami, hostname, ipconfig, ping, tracert, net use, taskmgr, calc, notepad');
    else if (cmd === 'cls') log.textContent = '';
    else if (cmd === 'echo') print(arg);
    else if (cmd === 'whoami') print(`desktop-lab\\${s.studentSession?.adminNo || 'learner'}`);
    else if (cmd === 'hostname') print(s.studentSession?.workstation || 'LAB-PC');
    else if (/^[a-z]:$/.test(cmd)) changeDir(cmd);
    else if (cmd === 'cd') arg ? changeDir(arg) : print(label().slice(0, -1));
    else if (cmd === 'dir') {
      const state = isDriveAvailable(win.opts.cwd[0]);
      const items = Object.entries(getFolderChildren(win.opts.cwd) || {});
      print(state.ok ? items.map(([n, v]) => `${v.type === 'folder' ? '<DIR>' : '     '}  ${n}`).join('\n') || '(empty)' : state.reason);
    } else if (cmd === 'type') {
      const hit = isDriveAvailable(win.opts.cwd[0]).ok && find(win.opts.cwd, arg, 'file');
      print(hit ? hit[1].content || '' : 'The system cannot find the file specified.');
    } else if (cmd === 'ipconfig') {
      print(online
        ? 'Wireless LAN adapter Wi-Fi:\n   IPv4 Address . . . : 192.168.10.42\n   Subnet Mask  . . . : 255.255.255.0\n   Default Gateway  . : 192.168.10.1'
        : 'Wireless LAN adapter Wi-Fi:\n   Media State  . . . : Media disconnected');
    } else if (cmd === 'ping') {
      const host = args[0] || 'moodle.hhs.co.za';
      print(online
        ? `Pinging ${host} with 32 bytes of data:\nReply from 198.51.100.24: bytes=32 time=14ms TTL=56\nPackets: Sent = 4, Received = 4, Lost = 0 (0% loss)`
        : `Ping request could not find host ${host}.`);
    } else if (cmd === 'tracert') {
      const host = args[0] || 'www.google.com';
      print(online
        ? `Tracing route to ${host}\n  1   1 ms  192.168.10.1\n  2  11 ms  10.200.0.1\n  3  16 ms  ${host}\nTrace complete.`
        : `Unable to resolve target system name ${host}.`);
    } else if (cmd === 'net' && arg.toLowerCase() === 'use') {
      print(online ? 'OK    S:    \\\\labserver\\shared' : 'Disconnected    S:    \\\\labserver\\shared');
    } else if (['taskmgr', 'calc', 'notepad'].includes(cmd)) {
      openApp(cmd);
    } else print(`'${cmd}' is not recognized as an internal or external command.`);

    promptEl.textContent = label();
    saveState();
  };

  promptEl.textContent = label();
  body.querySelector('form').onsubmit = (e) => {
    e.preventDefault();
    const line = input.value.trim();
    input.value = '';
    if (line) run(line);
  };
  setTimeout(() => input.focus(), 0);
}
