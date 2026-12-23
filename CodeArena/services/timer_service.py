"""Persistent self-learning clocks. Page exit pauses; challenge time never blocks editing."""
from datetime import datetime, timezone
from database import connection, fetch_one


def start_or_resume(user_id, problem_id, total_seconds):
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT remaining_seconds,started_at FROM challenge_timers WHERE user_id=%s AND problem_id=%s FOR UPDATE", (user_id, problem_id))
        row = cur.fetchone()
        if not row:
            cur.execute("INSERT INTO challenge_timers(user_id,problem_id,remaining_seconds,started_at) VALUES(%s,%s,%s,UTC_TIMESTAMP())", (user_id, problem_id, total_seconds))
            return total_seconds
        remain = int(row["remaining_seconds"])
        if row["started_at"]:
            started = row["started_at"]
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            remain = max(0, remain - int((datetime.now(timezone.utc) - started).total_seconds()))
        cur.execute("UPDATE challenge_timers SET remaining_seconds=%s,started_at=UTC_TIMESTAMP() WHERE user_id=%s AND problem_id=%s", (remain, user_id, problem_id))
        return remain


def pause(user_id, problem_id):
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT remaining_seconds,started_at FROM challenge_timers WHERE user_id=%s AND problem_id=%s FOR UPDATE", (user_id, problem_id))
        row = cur.fetchone()
        if not row or not row["started_at"]:
            return int(row["remaining_seconds"]) if row else None
        started = row["started_at"]
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        remain = max(0, int(row["remaining_seconds"]) - int((datetime.now(timezone.utc) - started).total_seconds()))
        cur.execute("UPDATE challenge_timers SET remaining_seconds=%s,started_at=NULL WHERE user_id=%s AND problem_id=%s", (remain, user_id, problem_id))
        return remain


def remaining(user_id, problem_id):
    row = fetch_one("SELECT remaining_seconds,started_at FROM challenge_timers WHERE user_id=%s AND problem_id=%s", (user_id, problem_id))
    if not row:
        return None
    remain = int(row["remaining_seconds"])
    if row["started_at"]:
        started = row["started_at"]
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        remain = max(0, remain - int((datetime.now(timezone.utc) - started).total_seconds()))
    return remain

