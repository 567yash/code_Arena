# CodeArena — Complete Project Guide

> **Learn. Code. Compete. Conquer.**
> A fresher-friendly, interview-ready architectural and code guide based on the actual **CodeArena** implementation.

---

## 1. Architecture Overview

CodeArena is a **Flask 3.1.3** web application using the **Application Factory + Blueprints** pattern, backed by **MySQL 8 (InnoDB)** for persistence, **Flask-SocketIO** for realtime battle room events, and **two isolated Python execution engines**:

1. **Browser Practice (Pyodide Web Worker):** Runs student Python code inside the browser (`static/js/python-worker.js`) for instant feedback. It does **not** award XP or decide battle winners.
2. **Server Grading (`wasi-python` via Wasmtime):** Authoritative grading in `services/python_runner.py`. Student code runs inside a sandboxed CPython WASI guest with no host filesystem/network access, capped at **128 MB RAM**, **64 KB stdout**, **fuel limit (`WASI_FUEL`)**, and a wall-clock timeout.

```text
Browser (Jinja2 HTML + Tailwind CSS + JS + Pyodide Worker)
   │
   ├── HTTP / JSON + CSRF Token ──► Flask (app.py)
   │                                  ├── auth_bp    (/register, /login, /verify-otp, /logout)
   │                                  ├── pages_bp   (/, /dashboard, /learning, /leaderboard, /achievements, /history, /profile, /settings)
   │                                  ├── coding_bp  (/learn/<id>, /api/run, /api/submit, /api/draft, /api/timer, /api/brain-game)
   │                                  ├── social_bp  (/friends, /api/friends/*)
   │                                  ├── battles_bp (/battles, /battle/<code>, /api/battles/*, /api/teams/*)
   │                                  └── admin_bp   (/admin/*)
   │
   ├── WebSocket (Flask-SocketIO) ─► sockets/battle_events.py (subscribe_battle, battle_ready)
   │
   └── Services Layer (services/) ──► database.py (Thread-safe MySQLConnectionPool) ──► MySQL 8
                                  └── python_runner.py (wasi-python / Wasmtime sandbox)
```

---

## 2. Folder Structure

| Path | Purpose |
| :--- | :--- |
| `app.py` | Application factory (`create_app`), blueprint registration, SocketIO setup, CLI commands (`init-db`, `create-admin`), error handlers. |
| `config.py` | Loads `.env` and exposes `Config` class (DB credentials, `SECRET_KEY`, cookie flags, `WASI_FUEL`, max upload size). |
| `database.py` | Pooled MySQL layer (`_connection_pool`, `connection`, `fetch_all`, `fetch_one`, `execute`, `transaction`, `reset_pool`). |
| `routes/auth.py` | `User` model for Flask-Login, `/register`, `/verify-otp`, `/login` (with IP rate limiting), POST-only `/logout`. |
| `routes/pages.py` | Public landing page and authenticated dashboard, learning, leaderboard, achievements, history, profile, avatar, settings. |
| `routes/coding.py` | Learning workspace, WASI self-test, draft saving, Run/Submit APIs, session timer pause, Brain Game endpoints. |
| `routes/social.py` | Friends page, search, request creation, accept/reject/cancel/remove lifecycle. |
| `routes/battles.py` | 1v1 and 2v2 battle lobby, room view, REST APIs for create/join/state/ready/submit/invite, team create/join. |
| `routes/admin.py` | Admin-only (`@admin_required`) overview, user search, challenge editing, submissions, and battles views. |
| `services/auth_service.py` | Registration field validation and atomic user initialization (`users`, `user_stats`, 30 `user_progress` rows). |
| `services/avatar_service.py` | 16 SVG avatar definitions and safe per-user avatar preference lookups/updates. |
| `services/battle_service.py` | Room code generation, overdue sweeping, team checks, room join/start, battle submission scoring, and match finalization. |
| `services/evaluation.py` | Normalized output comparison across 5 test cases, progression/XP updates, and Brain Game unlock checks. |
| `services/python_runner.py` | Sandboxed CPython WASI runner using `wasi-python` and `wasmtime`. |
| `services/scoring.py` | Pure functions: `time_bonus()` (up to 20% bonus, 1% floor) and `rank_for()`. |
| `services/achievement_service.py` | Calculates progress across 11 achievement codes and writes unlock notifications. |
| `services/setup_service.py` | Idempotent schema bootstrapper from `sql/database.sql` + `user_preferences` check. |
| `services/timer_service.py` | Persistent DB-backed challenge timers (`challenge_timers`). |
| `services/catalog.py` | Authored source data for 6 difficulties, 30 Python challenges, 150 test cases, 90 Brain Games. |
| `sockets/battle_events.py` | Authenticated SocketIO events (`subscribe_battle`, `battle_ready`). |
| `utils/otp_utils.py` | 6-digit CSPRNG OTP generation, HMAC-SHA256 hashing, constant-time verification, 5-attempt/5-min expiry. |
| `utils/email_utils.py` | SMTP TLS email sender for OTP verification. |
| `sql/database.sql` | Non-destructive MySQL 8 DDL and idempotent `INSERT IGNORE` seed data. |
| `sql/migration_otp.py` | Standalone script to create `temp_registrations` for OTP flow. |
| `setup_local.py` | Local `.env` secret generator and runtime/MySQL verification script. |
| `scripts_generate_seed.py` | Regenerates SQL seed statements from `services/catalog.py`. |
| `tests/` | `unittest` suite validating catalog, reference solutions, registration, scoring, schema, room codes, and WASI sandbox. |

---

## 3. Core Execution Flows

### A. Registration & Login
1. `POST /register` validates fields via `validate_registration()`.
2. Checks duplicate email/username in `users`.
3. Generates 6-digit OTP (`secrets.randbelow(10)`), hashes with HMAC-SHA256, stores in `temp_registrations` (5-min expiry), sends email via SMTP.
4. `POST /verify-otp` checks expiry, attempt limit (max 5), and `hmac.compare_digest()`. On success, calls `register_user()` which atomically inserts into `users`, `user_stats`, and 30 `user_progress` rows (Level 1 = `Unlocked`, Levels 2–30 = `Locked`).
5. `POST /login` enforces an in-memory per-IP rate limit (10 failures per 5 min), checks `check_password_hash()`, and creates a Flask-Login session.

### B. Coding Challenge Evaluation
1. `POST /api/run/<problem_id>` runs student code against custom `stdin` and all 5 test cases in WASI. Returns visible test case results only (hidden test cases stay secret).
2. `POST /api/submit/<problem_id>` evaluates all 5 test cases and calls `record_submission()` to record the attempt, award XP + `time_bonus`, unlock the next level, refresh achievements, and check Brain Game unlock (5+ failed submissions).

### C. Multiplayer Battles (1v1 & 2v2)
1. `POST /api/battles` creates a room with a unique 8-character uppercase alphanumeric code.
2. `POST /api/battles/join` joins an opponent (or opposing 2-player team) and automatically transitions room from `Waiting` to `Active` when full.
3. `POST /api/battles/<room_code>/submit` evaluates code in WASI, awards `passed * 20` points, and calls `finalize(cur, match_id, match_type)` when all players solve the problem or the clock expires (`sweep_overdue()`).
4. SocketIO (`sockets/battle_events.py`) broadcasts room updates, backed by REST polling (`/api/battles/<room_code>/state`) for reconnect recovery.

---

## 4. Known Issues & Critical Architectural Findings

1. **Dual-Schema Conflict (Critical — Requires Approval Before Changing):**
   - `sql/database.sql` defines **Schema A** (`users.full_name`, `user_stats.battle_wins`, `levels.difficulty_id`, `problems.statement`, `submissions.passed_cases`, `friends.requester_id`, `matches.winner_team`, etc.).
   - Most active routes (`auth.py`, `pages.py`, `social.py`, `battles.py`, `admin.py`) query **Schema B** (`users.name`, `user_stats.wins`, `levels.difficulty`, `problems.description`, `submissions.passed_test_cases`, `friends.sender_id`, `matches.winner_side`, etc.).
   - `services/evaluation.py`, `services/achievement_service.py`, `services/timer_service.py`, and Brain Game routes in `routes/coding.py` still query **Schema A**.
   - **Recommendation:** Choose one authoritative schema and align all SQL queries and `sql/database.sql` to it.
2. **Plaintext password in `temp_registrations`:** `routes/auth.py` stores the raw password in JSON before OTP verification. Coordinate with `register_user()` so only `password_hash` is persisted.
3. **Weak default OTP secret:** `utils/otp_utils.py` falls back to `"dev_secret_key_change_me"` if neither `OTP_SECRET_KEY` nor `SECRET_KEY` is set.
4. **Split timer storage:** `routes/coding.py` uses Flask `session` timers while `services/timer_service.py` uses the DB `challenge_timers` table.

---

## 5. Setup & Verification Commands

```powershell
# 1. Activate venv
.venv\Scripts\Activate.ps1

# 2. Run unit tests
python -m unittest discover -s tests -v

# 3. Verify WASI sandbox & MySQL connection
python setup_local.py verify

# 4. Initialize database (non-destructive)
flask --app app init-db

# 5. Create admin account interactively
flask --app app create-admin

# 6. Run app locally
python app.py
```

---

## 6. Technical Interview Preparation

- **Why use an Application Factory (`create_app`)?** Enables clean configuration swapping for testing, avoids circular imports, and separates extension creation from app binding.
- **Why double-checked locking in `database.py`?** Under threaded SocketIO (`async_mode="threading"`), two simultaneous first requests could race to create duplicate MySQL pools with the same `pool_name`. `threading.Lock()` prevents that race without locking every subsequent query.
- **Why WASI/Wasmtime instead of `exec()` or `subprocess`?** `exec()` runs untrusted code directly inside the Flask process (full RCE risk). WASI isolates execution with memory, CPU fuel, output, and timeout limits and zero host filesystem/network access.
- **Why separate browser Pyodide from server WASI?** Browser execution gives fast UX feedback without consuming server CPU, while server WASI is the tamper-proof source of truth for XP and battle winners.
- **Why use parameterized SQL queries (`%s`) everywhere?** Prevents SQL injection by separating SQL structure from user-supplied values at the MySQL driver level.
- **Why use `hmac.compare_digest()` for OTP verification?** Prevents timing side-channel attacks when comparing secret hashes.
