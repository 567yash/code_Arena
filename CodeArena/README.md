# CodeArena

**Learn. Code. Compete. Conquer.** CodeArena is a Flask and MySQL Python learning platform with progressive challenges, saved drafts, verified evaluation hooks, social features, and persistent battle rooms.

## Requirements

- Windows 10/11
- Python 3.11 or newer
- Node.js 20 or newer and npm
- MySQL 8.0 or newer, running locally or on a database host you control
- A compatible CPython WASI sandbox for authoritative grading (included as a Python dependency; browser practice uses Pyodide)

No Docker, SQLite, execution API or default administrator account is used.

## Quick start

1. Install the requirements above and make sure the MySQL server is running.
2. Run `start_project.bat` from Explorer or a terminal. It creates `.venv`, installs Python and frontend dependencies, builds Tailwind, generates a local Flask secret and runs the non-destructive schema initializer.
3. The first launch creates `.env` from `.env.example`. Set `DB_USER` and `DB_PASSWORD` there. If initialization stopped because the database was not configured, update `.env` and run `start_project.bat` again.
4. Open <http://127.0.0.1:5000>, register a player account and sign in.
5. For an administrator, run `.venv\Scripts\python -m flask --app app create-admin`. The command prompts for account details and a password; no admin credentials are shipped.

Manual commands from the project folder:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
npm install
npm run build:css
python setup_local.py ensure-env
flask --app app init-db
python app.py
```

The SQL file uses `CREATE DATABASE IF NOT EXISTS`, `CREATE TABLE IF NOT EXISTS`, and idempotent seed inserts. It does not drop existing data. Set the MySQL connection fields in `.env`; never commit `.env`.

## Python execution

The editor loads a real Pyodide interpreter in a dedicated Web Worker and runs an actual `input()`/`print()` self-test before showing **Python Ready**. Browser execution is practice feedback only; browser results do not award XP or determine battle winners.

Official evaluation uses the pinned `wasi-python` CPython WASI distribution hosted by Wasmtime. Its guest starts without host files or network access; CodeArena caps memory, fuel, output and execution deadline. If runtime setup fails, official Run Code tests, submission scoring and battle scoring return a clear unavailable response and do not consume attempts or award points. CodeArena does not fall back to executing submissions in the Flask host process.

Pyodide is pinned to 314.0.8, currently served by its documented CDN path. Its assets and CodeMirror modules require a network connection on first use. If CodeMirror assets fail, the native editable textarea stays available. Tailwind and DaisyUI are included in npm dependencies and a local stylesheet is built by `npm run build:css`.

## Features

- Flask application factory and blueprints, Flask-Login sessions, CSRF-protected forms and actions, password hashing, server-side validation and an interactive admin creation command.
- MySQL/InnoDB schema with 28 relational tables, foreign keys and indexes.
- Six difficulty tiers, 30 authored Python challenge statements, 30 lessons, 150 test cases (30 visible and 120 hidden), 90 scenario Brain Games and 360 options.
- Progressive learning access, saved per-challenge drafts, persistent self-learning timers, one-time completion XP and rank/achievement records.
- Friend requests, searchable player cards and persistent 1v1/2v2 room flows. Socket.IO room updates are backed by REST state polling for reconnect recovery. Five-minute waiting-room and active-match expiration are recovered from database timestamps on the next room operation.
- Admin views for users, challenges, submissions and rooms. Challenge archival/editing and user activation are available; broader lesson/test-case/achievement CRUD is still an extension point.

## Tests and runtime checks

```powershell
python -m unittest discover -s tests -v
python setup_local.py verify
```

The unit suite checks all 150 authored expected outputs against local trusted reference implementations, exact educational row counts, registration validation, scoring boundaries, WASI execution, standard input, wrong answers, runtime errors and execution limits. Database integration and two/four-browser battle behavior require a configured MySQL instance and are not simulated by those unit tests.

## Schema and important paths

- `app.py` â€“ application factory and command registration
- `routes/` â€“ auth, product pages, coding APIs, social, battle and admin endpoints
- `services/` â€“ database setup, evaluation, Wasmtime integration, scoring, timers and progression
- `services/catalog.py` â€“ authored challenge and Brain Game content source
- `sql/database.sql` â€“ full MySQL DDL and educational seed data
- `static/js/python-worker.js` â€“ isolated browser Pyodide worker
- `tests/` â€“ catalog/reference, security validation, scoring and runtime checks

Run with `python app.py`; default local URL is <http://127.0.0.1:5000>.
