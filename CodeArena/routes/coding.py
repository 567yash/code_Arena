"""Learning editor, drafts, backend evaluation and Brain Game endpoints."""
import time
from flask import Blueprint, render_template, request, jsonify, abort, session
from flask_login import login_required, current_user
from database import fetch_one, fetch_all, execute, connection
from services.evaluation import evaluate, record_submission
from services.python_runner import run_python, RunnerUnavailable, StudentRuntimeError, StudentTimeout

coding_bp = Blueprint("coding", __name__)
MAX_CODE = 50000


def _error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


@coding_bp.get("/api/interpreter/self-test")
@login_required
def interpreter_self_test():
    try:
        output = run_python('a, b = map(int, input().split())\nprint(a + b)', '10 20')
        if output.strip() != "30":
            return jsonify({"ok":False,"error":"CPython WASI self-test returned an unexpected result."}),503
        return jsonify({"ok":True,"output":output})
    except RunnerUnavailable as exc:
        return _error(str(exc),503)
    except Exception:
        return _error("CPython WASI self-test failed.",503)


@coding_bp.get("/learn/<int:problem_id>")
@login_required
def workspace(problem_id):
    row = fetch_one("SELECT p.id,p.description AS statement,p.input_format,p.output_format,p.constraints_text,p.starter_code,p.max_points AS base_xp,l.id AS level_id,l.level_number,l.title,l.time_limit AS time_limit_seconds,l.difficulty,up.status FROM problems p JOIN levels l ON l.id=p.level_id JOIN user_progress up ON up.level_id=l.id AND up.user_id=%s WHERE p.id=%s", (current_user.id, problem_id))
    if not row:
        abort(404)
    if row["status"].lower() == "locked":
        abort(403)
    visible = fetch_all("SELECT input_data AS stdin,expected_output FROM test_cases WHERE problem_id=%s AND is_hidden=0 ORDER BY id", (problem_id,))
    timers = session.setdefault("codearena_timers", {})
    timer_key = str(problem_id)
    timer = timers.get(timer_key)
    if timer and timer.get("started_at"):
        seconds = max(0, int(timer["remaining_seconds"] - (time.time() - timer["started_at"])))
    else:
        seconds = int(timer["remaining_seconds"]) if timer else int(row["time_limit_seconds"] or 300)
    timers[timer_key] = {"remaining_seconds": seconds, "started_at": time.time()}
    session.modified = True
    try:
        selftest = run_python('a, b = map(int, input().split())\nprint(a + b)', '10 20')
        ready, runtime_note = selftest.strip() == "30", "CPython WASI self-test passed" if selftest.strip() == "30" else "WASI self-test returned an unexpected result"
    except RunnerUnavailable as exc:
        ready, runtime_note = False, str(exc)
    except Exception as exc:
        ready, runtime_note = False, "CPython WASI self-test failed: " + str(exc)[:220]
    return render_template("editor.html", problem=row, code=row["starter_code"],
                           visible=visible, seconds=seconds, server_ready=ready, runtime_note=runtime_note)


@coding_bp.post("/api/draft/<int:problem_id>")
@login_required
def save_draft(problem_id):
    code = request.json.get("code", "") if request.is_json else ""
    if not isinstance(code, str) or len(code) > MAX_CODE:
        return _error("Draft is too large or invalid.")
    if not fetch_one("SELECT id FROM problems WHERE id=%s", (problem_id,)):
        return _error("Challenge not found.", 404)
    execute("INSERT INTO code_drafts(user_id,problem_id,code) VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE code=VALUES(code)", (current_user.id, problem_id, code))
    return jsonify({"ok": True})


@coding_bp.post("/api/run/<int:problem_id>")
@login_required
def run_code(problem_id):
    data = request.get_json(silent=True) or {}
    code, stdin = data.get("code", ""), data.get("stdin", "")
    if not isinstance(code, str) or len(code) > MAX_CODE or not isinstance(stdin, str) or len(stdin) > 20000:
        return _error("Code or input is too large or invalid.")
    row = fetch_one("SELECT up.status FROM user_progress up JOIN problems p ON p.level_id=up.level_id WHERE up.user_id=%s AND p.id=%s", (current_user.id, problem_id))
    if not row or row["status"].lower() == "locked":
        return _error("This challenge is locked.", 403)
    try:
        custom = run_python(code, stdin)
        judged = evaluate(problem_id, code)
        return jsonify({"ok": True, "output": custom[:65536], "accepted": judged["accepted"], "passed": judged["passed"], "total": judged["total"],
                        "results": [{k: r[k] for k in ("passed", "visible", "input", "expected", "actual") if k in r} for r in judged["results"] if r["visible"]]})
    except RunnerUnavailable as exc:
        return _error(str(exc), 503)
    except StudentTimeout as exc:
        return jsonify({"ok": False, "runtime_error": True, "error": str(exc)}), 422
    except StudentRuntimeError as exc:
        return jsonify({"ok": False, "runtime_error": True, "error": str(exc)}), 422
    except Exception:
        return _error("Evaluation service could not complete the run.", 503)


@coding_bp.post("/api/submit/<int:problem_id>")
@login_required
def submit_code(problem_id):
    data = request.get_json(silent=True) or {}
    code = data.get("code", "")
    if not isinstance(code, str) or len(code) > MAX_CODE:
        return _error("Code is too large or invalid.")
    row = fetch_one("SELECT up.status FROM user_progress up JOIN problems p ON p.level_id=up.level_id WHERE up.user_id=%s AND p.id=%s", (current_user.id, problem_id))
    if not row or row["status"].lower() == "locked":
        return _error("This challenge is locked.", 403)
    try:
        result = evaluate(problem_id, code)
        recorded = record_submission(int(current_user.id), problem_id, code, result)
        return jsonify({"ok": True, "accepted": result["accepted"], "passed": result["passed"], "total": result["total"],
                        "status": recorded["status"], "attempt": recorded["attempt"], "xp_awarded": recorded["xp_awarded"],
                        "brain_game_id": recorded["brain_game_id"], "results": [{k: r[k] for k in ("passed", "visible", "input", "expected", "actual") if k in r} for r in result["results"] if r["visible"]]})
    except RunnerUnavailable as exc:
        return _error(str(exc), 503)
    except (StudentRuntimeError, StudentTimeout) as exc:
        return jsonify({"ok": False, "runtime_error": True, "error": str(exc)}), 422
    except ValueError as exc:
        return _error(str(exc), 403)
    except Exception:
        return _error("Submission could not be recorded. No attempt or XP was consumed.", 503)


@coding_bp.post("/api/timer/<int:problem_id>/pause")
@login_required
def pause_timer(problem_id):
    timers = session.get("codearena_timers", {})
    timer = timers.get(str(problem_id))
    if not timer:
        return jsonify({"ok": True, "remaining": None})
    remaining_seconds = int(timer["remaining_seconds"])
    if timer.get("started_at"):
        remaining_seconds = max(0, int(remaining_seconds - (time.time() - timer["started_at"])))
    timer["remaining_seconds"] = remaining_seconds
    timer["started_at"] = None
    timers[str(problem_id)] = timer
    session["codearena_timers"] = timers
    return jsonify({"ok": True, "remaining": remaining_seconds})


@coding_bp.get("/api/brain-game/<int:game_id>")
@login_required
def brain_question(game_id):
    prior = fetch_one("SELECT id FROM mind_game_attempts WHERE user_id=%s AND mind_game_id=%s", (current_user.id, game_id))
    if prior:
        return _error("This Brain Game was already attempted.", 409)
    row = fetch_one("SELECT g.id,g.question,g.problem_id FROM mind_games g WHERE g.id=%s AND (SELECT COUNT(*) FROM submissions WHERE user_id=%s AND problem_id=g.problem_id AND status IN ('wrong_answer','runtime_error','time_limit'))>=5", (game_id, current_user.id))
    if not row:
        return _error("Brain Game is not available yet.", 403)
    options = fetch_all("SELECT id,option_text FROM mind_game_options WHERE mind_game_id=%s ORDER BY option_number", (game_id,))
    return jsonify({"ok": True, "question": row["question"], "problem_id": row["problem_id"], "options": options})


@coding_bp.post("/api/brain-game/<int:game_id>/answer")
@login_required
def brain_answer(game_id):
    data = request.get_json(silent=True) or {}
    selected = data.get("option_id")
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT g.problem_id,g.explanation,o.is_correct FROM mind_games g JOIN mind_game_options o ON o.mind_game_id=g.id WHERE g.id=%s AND o.id=%s AND (SELECT COUNT(*) FROM submissions WHERE user_id=%s AND problem_id=g.problem_id AND status IN ('wrong_answer','runtime_error','time_limit'))>=5", (game_id, selected, current_user.id))
        row = cur.fetchone()
        if not row:
            return _error("Choose one of the listed answers.")
        cur.execute("SELECT COUNT(*) AS n FROM submissions WHERE user_id=%s AND problem_id=%s AND status IN ('wrong_answer','runtime_error','time_limit')", (current_user.id, row["problem_id"]))
        if cur.fetchone()["n"] < 5:
            return _error("Brain Game is not available yet.", 403)
        try:
            cur.execute("INSERT INTO mind_game_attempts(user_id,mind_game_id,selected_option_id,is_correct,bonus_awarded) VALUES(%s,%s,%s,%s,%s)", (current_user.id, game_id, selected, row["is_correct"], row["is_correct"]))
        except Exception:
            return _error("This Brain Game was already attempted.", 409)
        if row["is_correct"]:
            cur.execute("INSERT INTO rewards(user_id,problem_id,reward_type,source_key,xp_amount,seconds_amount) VALUES(%s,%s,'brain_game',%s,10,10)", (current_user.id, row["problem_id"], f'game-{game_id}'))
            cur.execute("INSERT INTO xp_transactions(user_id,amount,reason,source_key) VALUES(%s,10,'brain_game',%s)", (current_user.id, f'game-{game_id}'))
            cur.execute("UPDATE user_stats SET total_xp=total_xp+10 WHERE user_id=%s", (current_user.id,))
            cur.execute("SELECT remaining_seconds,started_at FROM challenge_timers WHERE user_id=%s AND problem_id=%s FOR UPDATE", (current_user.id, row["problem_id"]))
            timer=cur.fetchone()
            if timer:
                import datetime
                remain=int(timer["remaining_seconds"])
                if timer["started_at"]:
                    started=timer["started_at"]
                    if started.tzinfo is None: started=started.replace(tzinfo=datetime.timezone.utc)
                    remain=max(0,remain-int((datetime.datetime.now(datetime.timezone.utc)-started).total_seconds()))
                cur.execute("UPDATE challenge_timers SET remaining_seconds=%s,started_at=IF(started_at IS NULL,NULL,UTC_TIMESTAMP()) WHERE user_id=%s AND problem_id=%s", (remain+10,current_user.id,row["problem_id"]))
            from services.achievement_service import refresh_achievements
            refresh_achievements(cur, int(current_user.id))
        return jsonify({"ok": True, "correct": bool(row["is_correct"]), "explanation": row["explanation"], "bonus_xp": 10 if row["is_correct"] else 0, "bonus_seconds": 10 if row["is_correct"] else 0})

