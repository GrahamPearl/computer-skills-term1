# Windows 11 Lab Simulator

Browser-based practice environment for school learners: File Explorer, S: drive and USB, printing and PDF, Word, Excel, Notepad, OneDrive, Moodle, browsers, CMD, Task Manager and security screen. 19 guided missions and a teacher dashboard.

Everything is simulated. Not affiliated with or endorsed by Microsoft or Moodle.

## Quick start
Needs Python 3.8+ and a modern browser.

```bash
cp data/roster.sample.json data/roster.json   # then change the teacher password
python3 server.py --serve 8080                # Windows: start.bat
```

- Learners: `http://SERVER-IP:8080/`
- Teacher: `http://SERVER-IP:8080/teacher-monitor.html`

A new learner's password is `password`; a new one must be set at first sign-in.

## Documentation
- [Teacher guide](docs/Teacher_How_to_Use.pdf)
- [Learner tasks](docs/Learner_Task_Instructions.pdf)
- [Ubuntu deployment](docs/Admin_Ubuntu_Setup.pdf)
- [Developer handover](HANDOVER.md)
- [Changelog](CHANGELOG.md)

## Security
For a trusted school LAN only. Passwords are stored as plain text and sent over HTTP. Use practice passwords, never expose the server to the internet, and never commit `data/roster.json` or `submissions/`.

## Licence
Not yet chosen.
