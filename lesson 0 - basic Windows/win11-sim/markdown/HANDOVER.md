# Handover

## Purpose
Train learners in Windows utilities and school tasks: Moodle (http://moodle.hhs.co.za), printing to printer or PDF, saving to `S:\`.

## Layout
| Path | Role |
|---|---|
| `index.html`, `css/` | Shell and theme |
| `js/main.js`, `js/auth.js` | Boot and sign-in |
| `js/state.js`, `js/vfs.js` | Saved state and simulated drives |
| `js/apps/utilities.js` | Windows, desktop, taskbar, missions, small apps, progress upload |
| `js/apps/` (others) | Explorer, Word, OneDrive, Task Manager, browsers |
| `js/cmd_lab.js`, `js/security-overlay.js` | CMD and Ctrl+Alt+Del screen |
| `data/` | Missions, printers, starting files, roster |
| `server.py` | Static files and API |
| `teacher-monitor.html` | Teacher dashboard |

## API
| Route | Access |
|---|---|
| `POST /api/login` | Learner password; also sets a new password |
| `POST /api/submissions` | Open (known Admin No only) |
| `GET /api/submissions`, `GET`/`POST /api/roster` | `X-Teacher-Password` header |

Static files are allow-listed by `PUBLIC` in `server.py`. Add new file types or data files there, or they return 404.

## Browser storage
- Learner work: `localStorage` `win11_sim_modular_state_v1_<adminNo>`
- PC name: `localStorage` `win11_sim_pc`
- Sessions: `sessionStorage` `win11_sim_active_session_v3`, `win11_sim_teacher_key`

## Making changes
- **Mission:** add to `data/tasks.json`. Rule types: `fileExists`, `onedriveFileExists`, `counterMin`, `flag`, `telemetry`, `browserVisited`, `browserFlow`, `chromeGuardrail`, `cmdCommandsRequired`, `cmdBasicOps`. A new type goes in `evaluateMissions()`. Update the learner PDF and counts.
- **App:** add to `APP_META`, `renderAppBody()` and `renderDesktop()`.
- **Re-rendering:** `saveState()` redraws open windows. Add apps holding unsaved input to `KEEP_CONTENT`.
- **Delivery:** changes are supplied as Python update scripts. The 1.0.0 `update.py` is already applied and refuses to run while `_backup/` exists; a new script needs its own backup folder name. Do not rerun `update1.py` to `update3.py`.

## Known limits
- Plain-text passwords, no HTTPS, no sign-in rate limit.
- Progress uploads are not authenticated and can be forged; mission checks run in the browser.
- The teacher dashboard does not escape names: import only trusted CSV files.
- Work stays on one PC; the latest upload overwrites that learner's earlier one.
- Dashboard saves replace the whole roster: one editor at a time, refresh before resetting a password.
- `S:`, Moodle, OneDrive and printers are simulations.

## Testing status
- 1.0.0 update reported working by the project owner.
- No automated tests. Ubuntu commands in the Admin PDF are not yet verified on a server.

## Suggested next steps
1. Hash passwords and authenticate progress uploads.
2. Escape dashboard output.
3. Add Playwright tests for sign-in and missions.
4. Choose a licence.
