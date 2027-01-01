"""Persistent battle room lifecycle for the existing CodeArena MySQL schema."""
import secrets
import string
from database import connection, fetch_one, fetch_all

ALPHABET = string.ascii_uppercase + "23456789"


def room_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def sweep_overdue():
    """Expire abandoned waiting rooms and finalize active matches whose clock ended."""
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("UPDATE matches SET status='Cancelled' WHERE status='Waiting' AND created_at<=DATE_SUB(UTC_TIMESTAMP(),INTERVAL 5 MINUTE)")
        cur.execute("SELECT id,match_type FROM matches WHERE status='Active' AND end_time IS NOT NULL AND end_time<=UTC_TIMESTAMP() FOR UPDATE")
        for match in cur.fetchall():
            finalize(cur, match["id"], match["match_type"])
        cur.close()


def _team_for_user(cur, user_id, creator_only=False):
    cur.execute("SELECT t.id,t.created_by FROM teams t JOIN team_members tm ON tm.team_id=t.id WHERE tm.user_id=%s ORDER BY t.id DESC LIMIT 1 FOR UPDATE", (user_id,))
    team = cur.fetchone()
    if not team or (creator_only and int(team["created_by"]) != int(user_id)):
        return None
    cur.execute("SELECT user_id FROM team_members WHERE team_id=%s ORDER BY user_id FOR UPDATE", (team["id"],))
    members = [int(row["user_id"]) for row in cur.fetchall()]
    if len(members) != 2:
        return None
    return int(team["id"]), members


def _start_if_full(cur, match_id, match_type, problem_id):
    capacity = 2 if match_type == "1v1" else 4
    cur.execute("SELECT COUNT(*) AS n FROM match_players WHERE match_id=%s", (match_id,))
    if int(cur.fetchone()["n"]) < capacity:
        return False
    cur.execute("SELECT l.time_limit FROM problems p JOIN levels l ON l.id=p.level_id WHERE p.id=%s", (problem_id,))
    problem = cur.fetchone()
    seconds = max(1, int(problem["time_limit"] or 300)) if problem else 300
    cur.execute("UPDATE matches SET status='Active',start_time=UTC_TIMESTAMP(),end_time=DATE_ADD(UTC_TIMESTAMP(),INTERVAL %s SECOND) WHERE id=%s AND status='Waiting'", (seconds, match_id))
    return cur.rowcount == 1


def create_room(user_id, match_type):
    if match_type not in ("1v1", "2v2"):
        raise ValueError("Choose a 1v1 or 2v2 room.")
    sweep_overdue()
    team = None
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        if match_type == "2v2":
            team = _team_for_user(cur, user_id, creator_only=True)
            if not team:
                raise ValueError("A 2v2 room requires a complete two-player team that you created.")
        cur.execute("SELECT id FROM problems ORDER BY RAND() LIMIT 1")
        problem = cur.fetchone()
        if not problem:
            raise RuntimeError("No challenges are available.")
        code = room_code()
        cur.execute("SELECT id FROM matches WHERE room_code=%s", (code,))
        while cur.fetchone():
            code = room_code()
            cur.execute("SELECT id FROM matches WHERE room_code=%s", (code,))
        cur.execute("INSERT INTO matches(room_code,match_type,problem_id,status) VALUES(%s,%s,%s,'Waiting')", (code, match_type, problem["id"]))
        match_id = cur.lastrowid
        if match_type == "1v1":
            cur.execute("INSERT INTO match_players(match_id,user_id,side,score,attempts,result) VALUES(%s,%s,'A',0,0,'Pending')", (match_id, user_id))
        else:
            team_id, members = team
            cur.executemany("INSERT INTO match_players(match_id,user_id,team_id,side,score,attempts,result) VALUES(%s,%s,%s,'A',0,0,'Pending')", [(match_id, member, team_id) for member in members])
        return code


def join_room(user_id, code):
    sweep_overdue()
    code = code.upper()
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id,match_type,problem_id,status FROM matches WHERE room_code=%s FOR UPDATE", (code,))
        match = cur.fetchone()
        if not match:
            raise ValueError("Room code was not found.")
        status = match["status"].lower()
        if status == "cancelled":
            raise ValueError("This room expired because the required players did not join within five minutes.")
        cur.execute("SELECT id FROM match_players WHERE match_id=%s AND user_id=%s", (match["id"], user_id))
        if cur.fetchone():
            return match["id"]
        if status != "waiting":
            raise ValueError("This match has already started or finished.")
        if match["match_type"] == "2v2":
            team = _team_for_user(cur, user_id)
            if not team:
                raise ValueError("A 2v2 room requires you to join a complete two-player team first.")
            team_id, members = team
            cur.execute("SELECT DISTINCT team_id FROM match_players WHERE match_id=%s AND side='A' AND team_id IS NOT NULL", (match["id"],))
            side_a = {int(row["team_id"]) for row in cur.fetchall()}
            cur.execute("SELECT DISTINCT team_id FROM match_players WHERE match_id=%s AND side='B' AND team_id IS NOT NULL", (match["id"],))
            side_b = {int(row["team_id"]) for row in cur.fetchall()}
            if team_id in side_a:
                raise ValueError("Your team already owns this room.")
            if side_b and team_id not in side_b:
                raise ValueError("The opposing team is already set for this room.")
            if not side_b:
                cur.executemany("INSERT INTO match_players(match_id,user_id,team_id,side,score,attempts,result) VALUES(%s,%s,%s,'B',0,0,'Pending')", [(match["id"], member, team_id) for member in members])
        else:
            cur.execute("SELECT COUNT(*) AS n FROM match_players WHERE match_id=%s", (match["id"],))
            if int(cur.fetchone()["n"]) >= 2:
                raise ValueError("This room is full.")
            cur.execute("INSERT INTO match_players(match_id,user_id,side,score,attempts,result) VALUES(%s,%s,'B',0,0,'Pending')", (match["id"], user_id))
        _start_if_full(cur, match["id"], match["match_type"], match["problem_id"])
        return match["id"]


def room_state(code, user_id):
    sweep_overdue()
    match = fetch_one("SELECT m.id,m.room_code,m.match_type,m.status,m.problem_id,m.start_time AS started_at,m.end_time AS ends_at,m.winner_side AS winner_team,p.title FROM matches m JOIN problems p ON p.id=m.problem_id WHERE m.room_code=%s", (code.upper(),))
    if not match:
        raise ValueError("Room code was not found.")
    players = fetch_all("SELECT u.id,u.username,mp.side,CASE WHEN mp.side='A' THEN 1 ELSE 2 END AS team_number,IF(m.status IN ('Active','Completed'),1,0) AS ready,mp.score,IF(mp.result='Pending',NULL,m.end_time) AS completed_at FROM match_players mp JOIN users u ON u.id=mp.user_id JOIN matches m ON m.id=mp.match_id WHERE mp.match_id=%s ORDER BY mp.side,u.username", (match["id"],))
    if not any(int(player["id"]) == int(user_id) for player in players):
        raise PermissionError("You are not a participant in this room.")
    return {"match": match, "players": players}


def ready(user_id, code):
    sweep_overdue()
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id,match_type,problem_id,status FROM matches WHERE room_code=%s FOR UPDATE", (code.upper(),))
        match = cur.fetchone()
        if not match:
            raise ValueError("Room code was not found.")
        cur.execute("SELECT id FROM match_players WHERE match_id=%s AND user_id=%s", (match["id"], user_id))
        if not cur.fetchone():
            raise PermissionError("Join the room before marking ready.")
        if match["status"].lower() == "active":
            return True
        if match["status"].lower() != "waiting":
            raise ValueError("This match is not waiting for players.")
        return _start_if_full(cur, match["id"], match["match_type"], match["problem_id"])


def record_battle_submission(user_id, code, room_code, result):
    sweep_overdue()
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT m.id,m.match_type,m.problem_id,m.status FROM matches m JOIN match_players mp ON mp.match_id=m.id AND mp.user_id=%s WHERE m.room_code=%s FOR UPDATE", (user_id, room_code.upper()))
        match = cur.fetchone()
        if not match or match["status"].lower() != "active":
            raise PermissionError("This match is not active for you.")
        attempt_row = fetch_one("SELECT COALESCE(MAX(attempt_number),0)+1 AS n FROM submissions WHERE user_id=%s AND match_id=%s", (user_id, match["id"]))
        attempt = int(attempt_row["n"])
        score = int(result["passed"]) * 20
        completed = bool(result["accepted"])
        status = "Accepted" if completed else ("Runtime Error" if any(test.get("runtime_error") for test in result["results"]) else "Wrong Answer")
        cur.execute("INSERT INTO submissions(user_id,problem_id,match_id,code,language,attempt_number,status,passed_test_cases,total_test_cases,points) VALUES(%s,%s,%s,%s,'python',%s,%s,%s,%s,%s)", (user_id, match["problem_id"], match["id"], code, attempt, status, int(result["passed"]), int(result["total"]), score))
        elapsed = max(1, sum(int(test.get("elapsed_ms", 0)) for test in result["results"]) // 1000)
        cur.execute("UPDATE match_players SET score=GREATEST(score,%s),attempts=attempts+1,completion_time=IF(%s=1,COALESCE(NULLIF(completion_time,0),%s),completion_time) WHERE match_id=%s AND user_id=%s", (score, int(completed), elapsed, match["id"], user_id))
        cur.execute("SELECT COUNT(*) AS total,SUM(EXISTS(SELECT 1 FROM submissions s WHERE s.match_id=mp.match_id AND s.user_id=mp.user_id AND s.status='Accepted')) AS done FROM match_players mp WHERE mp.match_id=%s", (match["id"],))
        row = cur.fetchone()
        if row and row["total"] and int(row["done"] or 0) == int(row["total"]):
            finalize(cur, match["id"], match["match_type"])
        return score, completed


def finalize(cur, match_id, match_type):
    """Record the winner and account totals using the existing match tables."""
    cur.execute("SELECT status FROM matches WHERE id=%s FOR UPDATE", (match_id,))
    row = cur.fetchone()
    if not row or row["status"].lower() != "active":
        return
    cur.execute("SELECT mp.side,SUM(mp.score) AS score,SUM(EXISTS(SELECT 1 FROM submissions s WHERE s.match_id=mp.match_id AND s.user_id=mp.user_id AND s.status='Accepted')) AS solved,MIN(CASE WHEN EXISTS(SELECT 1 FROM submissions s WHERE s.match_id=mp.match_id AND s.user_id=mp.user_id AND s.status='Accepted') THEN NULLIF(mp.completion_time,0) END) AS first_time FROM match_players mp WHERE mp.match_id=%s GROUP BY mp.side ORDER BY mp.side", (match_id,))
    sides = cur.fetchall()
    winner = "Draw"
    if len(sides) == 2:
        a, b = sides
        key_a = (int(a["solved"] or 0) > 0, int(a["score"] or 0), -(int(a["first_time"]) if a["first_time"] is not None else 10**9))
        key_b = (int(b["solved"] or 0) > 0, int(b["score"] or 0), -(int(b["first_time"]) if b["first_time"] is not None else 10**9))
        if key_a > key_b:
            winner = a["side"]
        elif key_b > key_a:
            winner = b["side"]
    cur.execute("UPDATE matches SET status='Completed',winner_side=%s,end_time=COALESCE(end_time,UTC_TIMESTAMP()) WHERE id=%s AND status='Active'", (winner, match_id))
    cur.execute("SELECT user_id,side FROM match_players WHERE match_id=%s", (match_id,))
    for player in cur.fetchall():
        side = player["side"]
        if winner == "Draw":
            cur.execute("UPDATE user_stats SET draws=draws+1 WHERE user_id=%s", (player["user_id"],))
            cur.execute("UPDATE match_players SET result='Draw' WHERE match_id=%s AND user_id=%s", (match_id, player["user_id"]))
        elif side == winner:
            cur.execute("UPDATE user_stats SET wins=wins+1,total_xp=total_xp+50 WHERE user_id=%s", (player["user_id"],))
            cur.execute("UPDATE match_players SET result='Win' WHERE match_id=%s AND user_id=%s", (match_id, player["user_id"]))
            cur.execute("INSERT INTO xp_transactions(user_id,source,source_reference,xp_amount) VALUES(%s,'battle',%s,50)", (player["user_id"], f"match-{match_id}"))
        else:
            cur.execute("UPDATE user_stats SET losses=losses+1,total_xp=total_xp+10 WHERE user_id=%s", (player["user_id"],))
            cur.execute("UPDATE match_players SET result='Loss' WHERE match_id=%s AND user_id=%s", (match_id, player["user_id"]))
            cur.execute("INSERT INTO xp_transactions(user_id,source,source_reference,xp_amount) VALUES(%s,'battle',%s,10)", (player["user_id"], f"match-{match_id}"))
