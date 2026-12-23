"""Room-based 1v1 and 2v2 battles with persistent state and server grading."""
from flask import Blueprint, render_template, request, jsonify, url_for
from flask_login import login_required, current_user
from database import connection, fetch_one, fetch_all
from services.battle_service import create_room, join_room, room_state, ready, record_battle_submission
from services.evaluation import evaluate
from services.python_runner import RunnerUnavailable

battles_bp = Blueprint("battles", __name__)


@battles_bp.get("/battles")
@login_required
def battle_lobby():
    recent = fetch_all("SELECT m.room_code,m.match_type,LOWER(m.status) AS status,m.created_at,l.title,CASE WHEN mp.side='A' THEN 1 ELSE 2 END AS team_number,m.winner_side AS winner_team FROM match_players mp JOIN matches m ON m.id=mp.match_id JOIN problems p ON p.id=m.problem_id JOIN levels l ON l.id=p.level_id WHERE mp.user_id=%s ORDER BY m.created_at DESC LIMIT 8", (current_user.id,))
    return render_template("generic.html", title="Coding battles", eyebrow="LIVE ARENA", page_type="battles", recent=recent)


@battles_bp.get("/battle/<room_code>")
@login_required
def battle_room(room_code):
    try:
        data = room_state(room_code, int(current_user.id))
    except (ValueError, PermissionError) as exc:
        return render_template("generic.html", title="Battle room", eyebrow="ARENA", page_type="room_error", message=str(exc)), 404
    problem = fetch_one("SELECT description AS statement,input_format,output_format,constraints_text,starter_code FROM problems WHERE id=%s", (data["match"]["problem_id"],))
    return render_template("battle.html", room=room_code.upper(), battle=data["match"], players=data["players"], problem=problem)


@battles_bp.post("/api/battles")
@login_required
def create_battle():
    data = request.get_json(silent=True) or {}
    try:
        code = create_room(int(current_user.id), data.get("match_type", "1v1"))
        return jsonify({"ok":True,"room_code":code,"url":url_for("battles.battle_room",room_code=code)})
    except ValueError as exc:
        return jsonify({"ok":False,"error":str(exc)}),400
    except Exception:
        return jsonify({"ok":False,"error":"A battle room could not be created."}),503


@battles_bp.post("/api/battles/join")
@login_required
def join_battle():
    code = ((request.get_json(silent=True) or {}).get("room_code", "")).strip().upper()
    if len(code) != 8: return jsonify({"ok":False,"error":"Enter the eight-character room code."}),400
    try:
        join_room(int(current_user.id),code)
        return jsonify({"ok":True,"url":url_for("battles.battle_room",room_code=code)})
    except ValueError as exc:
        return jsonify({"ok":False,"error":str(exc)}),410 if "expired" in str(exc).lower() else 400
    except PermissionError as exc:
        return jsonify({"ok":False,"error":str(exc)}),403
    except Exception:
        return jsonify({"ok":False,"error":"The room could not be joined."}),503


@battles_bp.get("/api/battles/<room_code>/state")
@login_required
def battle_state(room_code):
    try:
        data = room_state(room_code,int(current_user.id))
        return jsonify({"ok":True,**data})
    except PermissionError as exc:
        return jsonify({"ok":False,"error":str(exc)}),403
    except ValueError as exc:
        return jsonify({"ok":False,"error":str(exc)}),404


@battles_bp.post("/api/battles/<room_code>/ready")
@login_required
def battle_ready(room_code):
    try:
        started=ready(int(current_user.id),room_code)
        return jsonify({"ok":True,"started":started})
    except PermissionError as exc: return jsonify({"ok":False,"error":str(exc)}),403
    except ValueError as exc: return jsonify({"ok":False,"error":str(exc)}),400


@battles_bp.post("/api/battles/<room_code>/submit")
@login_required
def battle_submit(room_code):
    data=request.get_json(silent=True) or {}
    code=data.get("code","")
    if not isinstance(code,str) or len(code)>50000: return jsonify({"ok":False,"error":"Code is too large or invalid."}),400
    try:
        match=fetch_one("SELECT id,problem_id FROM matches WHERE room_code=%s AND status='active'",(room_code.upper(),))
        if not match: return jsonify({"ok":False,"error":"This match is not active."}),403
        result=evaluate(match["problem_id"],code)
        score, completed=record_battle_submission(int(current_user.id),code,room_code,result)
        return jsonify({"ok":True,"accepted":result["accepted"],"passed":result["passed"],"total":result["total"],"score":score,"completed":completed})
    except RunnerUnavailable as exc: return jsonify({"ok":False,"error":str(exc)}),503
    except PermissionError as exc: return jsonify({"ok":False,"error":str(exc)}),403
    except Exception: return jsonify({"ok":False,"error":"Battle submission could not be recorded."}),503


@battles_bp.post("/api/battles/<room_code>/invite")
@login_required
def invite_friend(room_code):
    data=request.get_json(silent=True) or {}
    target=data.get("user_id")
    if not str(target).isdigit(): return jsonify({"ok":False,"error":"Choose a friend."}),400
    match=fetch_one("SELECT m.id,m.status,m.match_type FROM matches m JOIN match_players mp ON mp.match_id=m.id WHERE m.room_code=%s AND mp.user_id=%s AND mp.side='A'",(room_code.upper(),current_user.id))
    friendship=fetch_one("SELECT id FROM friends WHERE status='Accepted' AND ((sender_id=%s AND receiver_id=%s) OR (sender_id=%s AND receiver_id=%s))",(current_user.id,target,target,current_user.id))
    if not match or match["status"].lower()!='waiting' or not friendship: return jsonify({"ok":False,"error":"Only a player in a waiting room can invite an accepted friend."}),403
    try:
        join_room(int(target),room_code.upper())
    except (ValueError, PermissionError) as exc:
        return jsonify({"ok":False,"error":str(exc)}),409
    except Exception:
        return jsonify({"ok":False,"error":"The friend could not be added to this room."}),503
    return jsonify({"ok":True,"room_code":room_code.upper()})


@battles_bp.post("/api/teams")
@login_required
def create_team():
    data=request.get_json(silent=True) or {}; name=(data.get("name","") or "").strip()
    if not 2<=len(name)<=60: return jsonify({"ok":False,"error":"Team name must be 2 to 60 characters."}),400
    try:
        with connection(commit=True) as conn:
            cur=conn.cursor(dictionary=True)
            cur.execute("SELECT team_id FROM team_members WHERE user_id=%s FOR UPDATE",(current_user.id,))
            if cur.fetchone():
                return jsonify({"ok":False,"error":"You already belong to a team."}),409
            cur.execute("INSERT INTO teams(team_name,created_by) VALUES(%s,%s)",(name,current_user.id)); tid=cur.lastrowid
            cur.execute("INSERT INTO team_members(team_id,user_id) VALUES(%s,%s)",(tid,current_user.id))
        return jsonify({"ok":True,"team_id":tid,"invite_code":str(tid)})
    except Exception: return jsonify({"ok":False,"error":"You already belong to a team or the team could not be created."}),409


@battles_bp.post("/api/teams/join")
@login_required
def join_team():
    code=((request.get_json(silent=True) or {}).get("invite_code","")).strip().upper()
    if not code.isdigit(): return jsonify({"ok":False,"error":"Enter the team ID shared by its captain."}),400
    try:
        with connection(commit=True) as conn:
            cur=conn.cursor(dictionary=True)
            cur.execute("SELECT id FROM teams WHERE id=%s FOR UPDATE",(int(code),))
            team=cur.fetchone()
            if not team: return jsonify({"ok":False,"error":"Team code was not found."}),404
            cur.execute("SELECT user_id FROM team_members WHERE team_id=%s AND user_id=%s",(team["id"],current_user.id))
            if cur.fetchone(): return jsonify({"ok":True,"team_id":team["id"],"already_member":True})
            cur.execute("SELECT COUNT(*) AS n FROM team_members WHERE team_id=%s",(team["id"],))
            if int(cur.fetchone()["n"])>=2: return jsonify({"ok":False,"error":"This team already has two members."}),409
            cur.execute("SELECT team_id FROM team_members WHERE user_id=%s",(current_user.id,))
            if cur.fetchone(): return jsonify({"ok":False,"error":"You already belong to a team."}),409
            cur.execute("INSERT INTO team_members(team_id,user_id) VALUES(%s,%s)",(team["id"],current_user.id))
        return jsonify({"ok":True,"team_id":team["id"]})
    except Exception: return jsonify({"ok":False,"error":"You already belong to a team or that team is full."}),409

