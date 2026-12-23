"""Registration, login and POST-only logout."""
from collections import defaultdict, deque
from time import time
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import UserMixin, login_user, logout_user, current_user
from werkzeug.security import check_password_hash
from database import fetch_one
from services.auth_service import validate_registration, register_user

auth_bp = Blueprint("auth", __name__)
_failures = defaultdict(deque)


class User(UserMixin):
    def __init__(self, row):
        self.id = str(row["id"])
        self.username = row["username"]
        self.full_name = row["full_name"]
        self.email = row["email"]
        self.role = row["role"]

    @property
    def is_admin(self):
        return self.role == "admin"

    @staticmethod
    def get(user_id):
        row = fetch_one("SELECT id,username,name AS full_name,email,role FROM users WHERE id=%s", (user_id,))
        return User(row) if row else None


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("pages.dashboard"))
    if request.method == "POST":
        data = {k: request.form.get(k, "").strip() for k in ("full_name", "username", "email")}
        password, confirm = request.form.get("password", ""), request.form.get("confirm_password", "")
        errors = validate_registration(data["full_name"], data["username"], data["email"], password, confirm)
        if errors:
            return render_template("auth.html", mode="register", values=data, errors=errors), 400
        try:
            register_user(data["full_name"], data["username"], data["email"], password)
            flash("Your CodeArena account is ready. Sign in to begin.", "success")
            return redirect(url_for("auth.login"))
        except ValueError as exc:
            return render_template("auth.html", mode="register", values=data, errors={"form": str(exc)}), 409
        except Exception as exc:
            current_app.logger.exception(
                "Registration failed (exception_type=%s, mysql_errno=%s, sqlstate=%s)",
                type(exc).__name__, getattr(exc, "errno", None), getattr(exc, "sqlstate", None),
            )
            return render_template("auth.html", mode="register", values=data, errors={"form": "Registration is temporarily unavailable. Check database setup and try again."}), 503
    return render_template("auth.html", mode="register", values={}, errors={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.is_admin else "pages.dashboard"))
    error = None
    if request.method == "POST":
        key = request.remote_addr or "unknown"
        now = time()
        while _failures[key] and now - _failures[key][0] > 300:
            _failures[key].popleft()
        if len(_failures[key]) >= 10:
            error = "Too many sign-in attempts. Wait five minutes and try again."
        else:
            identity = request.form.get("identity", "").strip()
            row = fetch_one("SELECT id,username,name AS full_name,email,password_hash,role FROM users WHERE LOWER(email)=LOWER(%s) OR LOWER(username)=LOWER(%s) LIMIT 1", (identity, identity))
            if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
                _failures[key].clear()
                login_user(User(row), remember=request.form.get("remember") == "on", fresh=True)
                return redirect(url_for("admin.dashboard" if row["role"] == "admin" else "pages.dashboard"))
            _failures[key].append(now)
            error = "The username/email or password is incorrect."
    return render_template("auth.html", mode="login", values={}, errors={"form": error} if error else {})


@auth_bp.post("/logout")
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("pages.landing"))

