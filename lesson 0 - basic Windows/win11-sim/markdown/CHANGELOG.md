# Changelog

## [1.0.0] - 2027-01-01
### Added
- Moodle practice log-in, download and assignment submission.
- Missions for S: saving, printing, rename, ZIP, USB eject, screen lock and Moodle (19 total).
- Rename, keyboard shortcuts, Save in Notepad and Excel.
- Automatic progress upload; Teacher, Learner and Admin PDF guides.

### Changed
- Sign-in and password changes are handled by the server.
- Learner work is stored per Admin No; Admin Nos are 5 digits.
- USB and network deletions are permanent, as in Windows.

### Fixed
- Sign-in screen not appearing; old roster unable to log in.
- CMD output vanishing; `ipconfig` and `whoami`.
- Typing and unsaved work being wiped on refresh.
- Exported PDFs opening blank; Cut not moving; folder-into-itself data loss.

### Security
- Roster and scripts are no longer downloadable from the server.

### Removed
- `update1.py` to `update3.py`, `js/sim-bundle.js`, `data/utilities.js`.

## Pre-release
- Single-file prototype (`trainer0.html`), then a modular rebuild.
- Admin No sign-in, teacher monitor, browser and CMD tasks, password reset and roster editing.
