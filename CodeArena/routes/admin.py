"""Administrator-only product management surfaces; hashes are never selected or rendered."""
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from database import fetch_all, fetch_one, execute

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin: abort(403)
        return view(*args, **kwargs)
    return wrapped


@admin_bp.get("")
@admin_required
def dashboard():
    counts = {
        "users": fetch_one("SELECT COUNT(*) AS n FROM users WHERE role='user'")["n"],
        "levels": fetch_one("SELECT COUNT(*) AS n FROM levels")["n"],
        "submissions": fetch_one("SELECT COUNT(*) AS n FROM submissions")["n"],
        "accepted": fetch_one("SELECT COUNT(*) AS n FROM submissions WHERE status='Accepted'")["n"],
        "active": fetch_one("SELECT COUNT(*) AS n FROM matches WHERE status='Active'")["n"],
        "completed": fetch_one("SELECT COUNT(*) AS n FROM matches WHERE status='Completed'")["n"],
    }
    latest = fetch_all("SELECT id,username,email,role,1 AS is_active,created_at FROM users ORDER BY created_at DESC LIMIT 8")
    return render_template("admin.html", page_type="overview", counts=counts, users=latest, title="Administration")


@admin_bp.get("/users")
@admin_required
def users():
    q=request.args.get("q","").strip()[:60]
    rows=fetch_all("SELECT id,name AS full_name,username,email,role,1 AS is_active,created_at FROM users WHERE username LIKE %s OR email LIKE %s OR name LIKE %s ORDER BY created_at DESC LIMIT 100",(f"%{q}%",f"%{q}%",f"%{q}%"))
    return render_template("admin.html",page_type="users",users=rows,title="Manage users",query=q)


@admin_bp.post("/users/<int:user_id>/toggle")
@admin_required
def toggle_user(user_id):
    flash("Account activation controls are unavailable in this database schema; no account data was changed.","error")
    return redirect(url_for("admin.users"))


@admin_bp.route("/content",methods=["GET","POST"])
@admin_required
def content():
    if request.method=="POST":
        pid=request.form.get("problem_id",type=int)
        action=request.form.get("action")
        if action in ("archive", "restore"):
            flash("Challenge archive controls are unavailable in this database schema; no challenge data was changed.","error")
        elif action=="update":
            title=request.form.get("title","").strip(); statement=request.form.get("statement","").strip()
            if not title or not statement: flash("Title and problem statement are required.","error")
            else:
                problem=fetch_one("SELECT level_id FROM problems WHERE id=%s",(pid,))
                if problem:
                    execute("UPDATE levels SET title=%s WHERE id=%s",(title,problem["level_id"]))
                    execute("UPDATE problems SET description=%s WHERE id=%s",(statement,pid))
                    flash("Challenge saved.","success")
                else:
                    flash("Challenge not found.","error")
        return redirect(url_for("admin.content"))
    rows=fetch_all("SELECT l.id,p.id AS problem_id,l.title,p.max_points AS base_xp,l.time_limit AS time_limit_seconds,1 AS is_active,l.difficulty,p.description AS statement FROM levels l JOIN problems p ON p.level_id=l.id ORDER BY l.level_number")
    return render_template("admin.html",page_type="content",levels=rows,title="Manage challenges")


@admin_bp.get("/submissions")
@admin_required
def submissions():
    rows=fetch_all("SELECT s.id,u.username,l.title,LOWER(REPLACE(s.status,' ','_')) AS status,s.passed_test_cases AS passed_cases,s.total_test_cases AS total_cases,s.attempt_number,s.submitted_at AS created_at FROM submissions s JOIN users u ON u.id=s.user_id JOIN problems p ON p.id=s.problem_id JOIN levels l ON l.id=p.level_id ORDER BY s.submitted_at DESC LIMIT 100")
    return render_template("admin.html",page_type="submissions",submissions=rows,title="Submissions")


@admin_bp.get("/battles")
@admin_required
def battles():
    rows=fetch_all("SELECT m.room_code,m.match_type,LOWER(m.status) AS status,p.title,m.created_at,m.winner_side AS winner_team FROM matches m JOIN problems p ON p.id=m.problem_id ORDER BY m.created_at DESC LIMIT 100")
    return render_template("admin.html",page_type="battles",battles=rows,title="Battles")

