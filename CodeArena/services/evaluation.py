"""Test-case evaluation and persistent XP/progression updates."""
import time
from database import connection, fetch_all
from services.python_runner import run_python, RunnerUnavailable, StudentRuntimeError, StudentTimeout
from services.scoring import time_bonus


def norm(value):
    return "\n".join(line.rstrip() for line in value.strip().splitlines())


def evaluate(problem_id, code, include_visible=True):
    cases = fetch_all("SELECT id AS case_number,input_data AS stdin,expected_output,is_hidden FROM test_cases WHERE problem_id=%s ORDER BY id", (problem_id,))
    if len(cases) != 5:
        raise RunnerUnavailable("This challenge does not have its five configured test cases.")
    results = []
    for case in cases:
        started = time.perf_counter()
        try:
            actual = run_python(code, case["stdin"])
            passed = norm(actual) == norm(case["expected_output"])
            results.append({"passed": passed, "visible": not case["is_hidden"], "input": case["stdin"] if not case["is_hidden"] else None,
                            "expected": case["expected_output"] if not case["is_hidden"] else None,
                            "actual": actual if not case["is_hidden"] else None, "elapsed_ms": int((time.perf_counter()-started)*1000)})
        except (StudentRuntimeError, StudentTimeout) as exc:
            results.append({"passed": False, "visible": not case["is_hidden"], "input": case["stdin"] if not case["is_hidden"] else None,
                            "expected": case["expected_output"] if not case["is_hidden"] else None,
                            "actual": str(exc)[:4000] if not case["is_hidden"] else None, "elapsed_ms": int((time.perf_counter()-started)*1000), "runtime_error": True})
    return {"passed": sum(r["passed"] for r in results), "total": len(results), "results": results,
            "accepted": all(r["passed"] for r in results)}


def record_submission(user_id, problem_id, code, result):
    from services.achievement_service import refresh_achievements
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT p.base_xp,p.time_limit_seconds,up.status,up.attempts,ct.remaining_seconds,ct.started_at FROM problems p JOIN levels l ON l.id=p.level_id JOIN user_progress up ON up.level_id=l.id AND up.user_id=%s LEFT JOIN challenge_timers ct ON ct.user_id=%s AND ct.problem_id=p.id WHERE p.id=%s FOR UPDATE",
                    (user_id, user_id, problem_id))
        row = cur.fetchone()
        if not row:
            raise ValueError("Challenge not found or still locked.")
        if row["status"] == "locked":
            raise ValueError("This challenge is locked.")
        attempt = int(row["attempts"]) + 1
        award = 0
        if result["accepted"] and row["status"] != "completed":
            remain = int(row["remaining_seconds"] or 0)
            if row["started_at"]:
                import datetime
                start = row["started_at"]
                if start.tzinfo is None:
                    start = start.replace(tzinfo=datetime.timezone.utc)
                remain = max(0, remain - int((datetime.datetime.now(datetime.timezone.utc)-start).total_seconds()))
            award = int(row["base_xp"]) + time_bonus(int(row["base_xp"]), remain, int(row["time_limit_seconds"]))
            cur.execute("UPDATE user_progress SET status='completed',attempts=%s,completed_at=COALESCE(completed_at,UTC_TIMESTAMP()) WHERE user_id=%s AND level_id=%s", (attempt, user_id, problem_id))
            cur.execute("UPDATE user_progress SET status='available' WHERE user_id=%s AND level_id=%s AND status='locked'", (user_id, problem_id+1))
            cur.execute("INSERT INTO rewards(user_id,problem_id,reward_type,source_key,xp_amount) VALUES(%s,%s,'challenge',%s,%s)", (user_id, problem_id, f'level-{problem_id}', award))
            cur.execute("INSERT INTO xp_transactions(user_id,amount,reason,source_key) VALUES(%s,%s,'challenge',%s)", (user_id, award, f'level-{problem_id}'))
            cur.execute("UPDATE user_stats SET total_xp=total_xp+%s,problems_solved=problems_solved+1,current_level=LEAST(30,%s+1) WHERE user_id=%s", (award, problem_id, user_id))
        else:
            cur.execute("UPDATE user_progress SET attempts=%s,status=IF(status='available','in_progress',status) WHERE user_id=%s AND level_id=%s", (attempt, user_id, problem_id))
        status = 'accepted' if result["accepted"] else ('runtime_error' if any(r.get('runtime_error') for r in result['results']) else 'wrong_answer')
        cur.execute("INSERT INTO submissions(user_id,problem_id,code,status,passed_cases,total_cases,attempt_number,elapsed_ms,xp_awarded) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (user_id, problem_id, code, status, result["passed"], result["total"], attempt, sum(r["elapsed_ms"] for r in result["results"]), award))
        if award:
            refresh_achievements(cur, user_id)
        cur.execute("SELECT COUNT(*) AS n FROM submissions WHERE user_id=%s AND problem_id=%s AND status IN ('wrong_answer','runtime_error','time_limit')", (user_id, problem_id))
        failed = int(cur.fetchone()["n"])
        cur.execute("SELECT id FROM mind_games WHERE problem_id=%s ORDER BY variant", (problem_id,))
        games = cur.fetchall()
        brain_available = failed >= 5 and any(True for _ in games)
        if brain_available:
            for game in games:
                cur.execute("SELECT id FROM mind_game_attempts WHERE user_id=%s AND mind_game_id=%s", (user_id, game["id"]))
                if not cur.fetchone():
                    brain_id = game["id"]
                    break
            else:
                brain_id = None
        else:
            brain_id = None
        return {"attempt": attempt, "xp_awarded": award, "brain_game_id": brain_id, "status": status}

