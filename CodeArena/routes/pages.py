"""Public and signed-in product pages."""
from flask import Blueprint, render_template, request, flash, current_app, session, jsonify
from flask_login import login_required, current_user
from werkzeug.security import check_password_hash
from database import fetch_all, fetch_one, execute
from datetime import timedelta
from services.avatar_service import DEFAULT_AVATAR, avatar_url, available_avatars, save_user_avatar, user_avatar, users_avatars

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def landing():
    return render_template("landing.html")


def stats_for(uid):
    return fetch_one("SELECT s.current_level,s.total_xp,s.player_rank AS rank_name,'#CD7F32' AS rank_color, (SELECT COUNT(*) FROM user_progress up WHERE up.user_id=s.user_id AND up.status='Completed') AS problems_solved, (s.wins+s.losses+s.draws) AS battles_played,s.wins AS battle_wins,s.losses AS battle_losses,s.draws AS battle_draws,NULL AS next_rank_xp FROM user_stats s WHERE s.user_id=%s", (uid,))


@pages_bp.get("/dashboard")
@login_required
def dashboard():
    try:
        stats = stats_for(current_user.id)
        progress = fetch_all("SELECT up.status,COUNT(*) AS n FROM user_progress up WHERE up.user_id=%s GROUP BY up.status", (current_user.id,))
        categories = fetch_all("SELECT l.difficulty AS name,COUNT(l.id) AS total,SUM(up.status='Completed') AS completed FROM levels l LEFT JOIN user_progress up ON up.level_id=l.id AND up.user_id=%s GROUP BY l.difficulty ORDER BY MIN(l.level_number)", (current_user.id,))
        recent = fetch_all("SELECT s.id,IF(s.status='Accepted','accepted','wrong_answer') AS status,s.passed_test_cases AS passed_cases,s.total_test_cases AS total_cases,s.submitted_at AS created_at,COALESCE(p.title,l.title) AS title FROM submissions s JOIN problems p ON p.id=s.problem_id JOIN levels l ON l.id=p.level_id WHERE s.user_id=%s ORDER BY s.submitted_at DESC LIMIT 5", (current_user.id,))
        today = fetch_one("SELECT UTC_DATE() AS today")["today"]
        activity_rows = fetch_all("SELECT DATE(submitted_at) AS day,COUNT(*) AS submissions FROM submissions WHERE user_id=%s AND submitted_at>=DATE_SUB(UTC_DATE(),INTERVAL 6 DAY) GROUP BY DATE(submitted_at)", (current_user.id,))
        counts = {str(row["day"]): int(row["submissions"]) for row in activity_rows}
        days = [today-timedelta(days=offset) for offset in range(6,-1,-1)]
        activity = {"labels":[day.strftime("%a") for day in days],"values":[counts.get(day.isoformat(),0) for day in days]}
        return render_template("dashboard.html", stats=stats, recent=recent, progress=progress, categories=categories, activity=activity)
    except Exception:
        current_app.logger.exception("Dashboard query failed for the active account")
        return render_template("setup_needed.html"), 503


@pages_bp.get("/learning")
@login_required
def learning():
    try:
        categories = fetch_all("SELECT l.difficulty AS name,COUNT(*) AS total,SUM(UPPER(up.status)='COMPLETED') AS completed,CEIL(MAX(l.time_limit)/60) AS time_limit_minutes,MIN(l.level_number) AS first_level FROM levels l LEFT JOIN user_progress up ON up.level_id=l.id AND up.user_id=%s GROUP BY l.difficulty ORDER BY first_level", (current_user.id,))
        if not categories:
            return render_template("setup_needed.html"), 503
        for index, category in enumerate(categories, 1):
            category["id"] = index
        selected = max(1, min(len(categories), request.args.get("difficulty", 1, type=int)))
        difficulty = categories[selected - 1]["name"]
        challenges = fetch_all("SELECT l.id,l.level_number,l.title,l.time_limit AS time_limit_seconds,p.id AS problem_id,COALESCE(p.max_points,0) AS base_xp,l.difficulty,CASE WHEN UPPER(up.status)='COMPLETED' THEN 'completed' WHEN UPPER(up.status)='UNLOCKED' THEN 'available' ELSE 'locked' END AS status FROM levels l JOIN problems p ON p.level_id=l.id JOIN user_progress up ON up.level_id=l.id AND up.user_id=%s WHERE l.difficulty=%s ORDER BY l.level_number", (current_user.id, difficulty))
        return render_template("learning.html", categories=categories, challenges=challenges, selected=selected)
    except Exception:
        current_app.logger.exception("Learning page query failed for the active account")
        return render_template("setup_needed.html"), 503


@pages_bp.get("/leaderboard")
@login_required
def leaderboard():
    scope = request.args.get("scope", "overall")
    if scope not in ("overall", "learning", "battles", "friends"):
        scope = "overall"
    select = "SELECT u.id,u.username,s.total_xp,s.player_rank AS rank_name,'#CD7F32' AS rank_color,(SELECT COUNT(*) FROM user_progress up WHERE up.user_id=u.id AND UPPER(up.status)='COMPLETED') AS problems_solved,s.wins AS battle_wins,(s.wins+s.losses+s.draws) AS battles_played FROM users u JOIN user_stats s ON s.user_id=u.id"
    if scope == "friends":
        sql = select + " WHERE u.id=%s OR u.id IN (SELECT IF(sender_id=%s,receiver_id,sender_id) FROM friends WHERE status='Accepted' AND (sender_id=%s OR receiver_id=%s)) ORDER BY s.total_xp DESC,u.username"
        params = (current_user.id, current_user.id, current_user.id, current_user.id)
    elif scope == "battles":
        sql = select + " ORDER BY s.wins DESC,s.total_xp DESC LIMIT 100"
        params = ()
    else:
        sql = select + (" ORDER BY problems_solved DESC,s.total_xp DESC" if scope == "learning" else " ORDER BY s.total_xp DESC,problems_solved DESC") + " LIMIT 100"
        params = ()
    rows = fetch_all(sql, params)
    avatars = users_avatars([row["id"] for row in rows])
    for i, row in enumerate(rows, 1):
        row["position"] = i
        row["avatar"] = avatars.get(row["id"], "fox")
    return render_template("generic.html", title="Leaderboard", eyebrow="THE ARENA", rows=rows, scope=scope, page_type="leaderboard")


@pages_bp.get("/achievements")
@login_required
def achievements():
    stats = fetch_one("SELECT wins FROM user_stats WHERE user_id=%s", (current_user.id,)) or {"wins": 0}
    completed = fetch_one("SELECT COUNT(*) AS n FROM user_progress WHERE user_id=%s AND UPPER(status)='COMPLETED'", (current_user.id,))["n"]
    accepted = fetch_one("SELECT COUNT(*) AS n FROM submissions WHERE user_id=%s AND UPPER(status)='ACCEPTED'", (current_user.id,))["n"]
    brain_wins = fetch_one("SELECT COUNT(*) AS n FROM mind_game_attempts WHERE user_id=%s AND is_correct=1", (current_user.id,))["n"]
    team_wins = fetch_one("SELECT COUNT(*) AS n FROM match_players mp JOIN matches m ON m.id=mp.match_id WHERE mp.user_id=%s AND m.match_type='2v2' AND mp.result='Win'", (current_user.id,))["n"]
    rows = fetch_all("SELECT a.id,a.title,a.description,a.required_value AS threshold,a.title AS icon,ua.earned_at AS unlocked_at FROM achievements a LEFT JOIN user_achievements ua ON ua.achievement_id=a.id AND ua.user_id=%s ORDER BY (ua.earned_at IS NULL),a.id", (current_user.id,))
    for row in rows:
        title = row["title"].lower()
        value = int(accepted if title == "first code" else completed)
        if "mind" in title:
            value = int(brain_wins)
        elif "team" in title:
            value = int(team_wins)
        elif "battle" in title or "victory" in title:
            value = int(stats["wins"])
        row["progress"] = min(int(row["threshold"] or 1), value)
    return render_template("generic.html", title="Achievements", eyebrow="MILESTONES", rows=rows, page_type="achievements")


@pages_bp.get("/history")
@login_required
def history():
    page = max(request.args.get("page", 1, type=int), 1)
    rows = fetch_all("SELECT s.id,LOWER(REPLACE(s.status,' ','_')) AS status,s.passed_test_cases AS passed_cases,s.total_test_cases AS total_cases,s.attempt_number,s.points AS xp_awarded,s.submitted_at AS created_at,l.title FROM submissions s JOIN problems p ON p.id=s.problem_id JOIN levels l ON l.id=p.level_id WHERE s.user_id=%s ORDER BY s.submitted_at DESC LIMIT 20 OFFSET %s", (current_user.id, (page-1)*20))
    return render_template("generic.html", title="Submission history", eyebrow="YOUR ACTIVITY", rows=rows, page_type="history", page=page)


@pages_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    message = None
    if request.method == "POST":
        current = fetch_one("SELECT password_hash FROM users WHERE id=%s", (current_user.id,))
        if not current or not check_password_hash(current["password_hash"], request.form.get("current_password", "")):
            message = "Current password did not match."
        else:
            name, username, email = (request.form.get(k, "").strip() for k in ("full_name", "username", "email"))
            if len(name) < 2 or not username or not email:
                message = "Complete each profile field."
            else:
                try:
                    execute("UPDATE users SET name=%s,username=%s,email=%s WHERE id=%s", (name, username, email.lower(), current_user.id))
                    message = "Profile saved."
                except Exception:
                    message = "That username or email is already in use."
    row = fetch_one("SELECT u.name AS full_name,u.username,u.email,u.created_at,s.current_level,s.total_xp,s.player_rank AS rank_name,s.wins,s.wins AS battle_wins,s.losses,s.draws,(SELECT COUNT(*) FROM user_progress up WHERE up.user_id=u.id AND UPPER(up.status)='COMPLETED') AS problems_solved FROM users u JOIN user_stats s ON s.user_id=u.id WHERE u.id=%s", (current_user.id,))
    if row:
        row["avatar"] = user_avatar(current_user.id)
    return render_template("generic.html", title="Your profile", eyebrow="PLAYER CARD", page_type="profile", profile=row, message=message)


@pages_bp.post("/profile/avatar")
@login_required
def profile_avatar():
    data = request.get_json(silent=True) or {}
    name = str(data.get("avatar", DEFAULT_AVATAR)).strip()
    if name not in {avatar["id"] for avatar in available_avatars()}:
        return jsonify({"ok": False, "error": "Unknown avatar."}), 400
    save_user_avatar(current_user.id, name)
    return jsonify({"ok": True, "avatar": name, "url": avatar_url(name)})


@pages_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        size = max(12, min(24, request.form.get("font_size", 16, type=int)))
        sound, notices = request.form.get("sound") == "on", request.form.get("notifications") == "on"
        session["codearena_preferences"] = {"editor_font_size": size, "sound_enabled": sound, "notifications_enabled": notices}
        flash("Preferences saved.", "success")
    row = session.get("codearena_preferences", {"editor_font_size": 16, "sound_enabled": True, "notifications_enabled": True})
    return render_template("generic.html", title="Settings", eyebrow="PREFERENCES", page_type="settings", prefs=row)

