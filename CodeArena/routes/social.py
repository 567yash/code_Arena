"""Friend discovery and safe request lifecycle."""
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from database import fetch_all, fetch_one, execute
from services.avatar_service import users_avatars

social_bp = Blueprint("social", __name__)


@social_bp.get("/friends")
@login_required
def friends_page():
    users = fetch_all("SELECT u.id,u.username,u.name AS full_name,s.total_xp,s.player_rank AS rank_name FROM friends f JOIN users u ON u.id=IF(f.sender_id=%s,f.receiver_id,f.sender_id) JOIN user_stats s ON s.user_id=u.id WHERE (f.sender_id=%s OR f.receiver_id=%s) AND f.status='Accepted' ORDER BY u.username", (current_user.id,current_user.id,current_user.id))
    incoming = fetch_all("SELECT f.id,u.username,u.name AS full_name,s.total_xp FROM friends f JOIN users u ON u.id=f.sender_id JOIN user_stats s ON s.user_id=u.id WHERE f.receiver_id=%s AND f.status='Pending' ORDER BY f.created_at DESC", (current_user.id,))
    outgoing = fetch_all("SELECT f.id,u.username,u.name AS full_name FROM friends f JOIN users u ON u.id=f.receiver_id WHERE f.sender_id=%s AND f.status='Pending' ORDER BY f.created_at DESC", (current_user.id,))
    q = request.args.get("q", "").strip()[:40]
    results = []
    if q:
        results = fetch_all("SELECT u.id,u.username,u.name AS full_name,s.total_xp FROM users u JOIN user_stats s ON s.user_id=u.id WHERE u.id<>%s AND (u.username LIKE %s OR u.name LIKE %s) ORDER BY u.username LIMIT 20", (current_user.id, f"%{q}%", f"%{q}%"))
    avatar_map = users_avatars([row["id"] for row in users + incoming + outgoing + results])
    for row in users + incoming + outgoing + results:
        row["avatar"] = avatar_map.get(row["id"], "fox")
    return render_template("generic.html", title="Friends", eyebrow="YOUR NETWORK", page_type="friends", friends=users, incoming=incoming, outgoing=outgoing, results=results, query=q)


@social_bp.post("/api/friends/request")
@login_required
def friend_request():
    data = request.get_json(silent=True) or {}
    target = data.get("user_id")
    if not str(target).isdigit() or int(target) == int(current_user.id):
        return jsonify({"ok":False,"error":"Choose another registered player."}), 400
    target = int(target)
    if not fetch_one("SELECT id FROM users WHERE id=%s", (target,)):
        return jsonify({"ok":False,"error":"Player not found."}), 404
    existing = fetch_one("SELECT id,status,sender_id,receiver_id FROM friends WHERE (sender_id=%s AND receiver_id=%s) OR (sender_id=%s AND receiver_id=%s)", (current_user.id,target,target,current_user.id))
    if existing:
        if existing["status"].lower() == "pending" and existing["sender_id"] == target and existing["receiver_id"] == int(current_user.id):
            execute("UPDATE friends SET status='Accepted' WHERE id=%s", (existing["id"],))
            return jsonify({"ok":True,"status":"accepted"})
        return jsonify({"ok":False,"error":"A request or friendship already exists."}), 409
    execute("INSERT INTO friends(sender_id,receiver_id,status) VALUES(%s,%s,'Pending')", (current_user.id,target))
    return jsonify({"ok":True,"status":"pending"})


@social_bp.post("/api/friends/<int:friend_id>/<action>")
@login_required
def friend_action(friend_id, action):
    if action not in ("accept","reject","cancel","remove"):
        return jsonify({"ok":False,"error":"Unsupported action."}), 400
    row = fetch_one("SELECT sender_id,receiver_id,status FROM friends WHERE id=%s", (friend_id,))
    if not row:
        return jsonify({"ok":False,"error":"Request not found."}), 404
    me = int(current_user.id)
    if action in ("accept","reject"):
        if row["receiver_id"] != me or row["status"].lower() != "pending":
            return jsonify({"ok":False,"error":"Only the recipient can respond to a pending request."}), 403
        execute("UPDATE friends SET status=%s WHERE id=%s", ("Accepted" if action == "accept" else "Rejected", friend_id))
    elif action == "cancel":
        if row["sender_id"] != me or row["status"].lower() != "pending":
            return jsonify({"ok":False,"error":"Only the requester can cancel a pending request."}), 403
        execute("DELETE FROM friends WHERE id=%s", (friend_id,))
    else:
        if me not in (row["sender_id"],row["receiver_id"]) or row["status"].lower() != "accepted":
            return jsonify({"ok":False,"error":"Friendship not found."}), 403
        execute("DELETE FROM friends WHERE id=%s", (friend_id,))
    return jsonify({"ok":True})

