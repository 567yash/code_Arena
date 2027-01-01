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

        # Check duplicate email or username before sending OTP
        existing = fetch_one(
            "SELECT id FROM users WHERE LOWER(email)=LOWER(%s) OR LOWER(username)=LOWER(%s) LIMIT 1",
            (data["email"], data["username"]),
        )
        if existing:
            return render_template(
                "auth.html",
                mode="register",
                values=data,
                errors={"form": "That email or username is already registered."},
            ), 400

        # OTP Flow
        from utils.otp_utils import generate_otp, create_pending_registration
        from utils.email_utils import send_otp_email

        otp = generate_otp()
        reg_data = {
            "name": data["full_name"],
            "username": data["username"],
            "email": data["email"],
            "password": password,
        }
        create_pending_registration(data["email"], reg_data, otp)
        try:
            send_otp_email(data["email"], otp)
            return render_template("auth.html", mode="register", values=data, errors={}, otp_required=True)
        except Exception:
            return render_template(
                "auth.html",
                mode="register",
                values=data,
                errors={"form": "Unable to send verification email. Please try again."},
            ), 500
    return render_template("auth.html", mode="register", values={}, errors={})


@auth_bp.route("/verify-otp", methods=["POST"])
def verify_otp():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    otp = str(payload.get("otp") or "").strip()
    if not email or not otp:
        return {"status": "error", "message": "Email and verification code are required."}, 400

    from utils.otp_utils import verify_otp_logic, delete_pending_registration
    import json

    success, result = verify_otp_logic(email, otp)
    if not success:
        return {"status": "error", "message": result}, 400

    data = json.loads(result)
    try:
        register_user(data["name"], data["username"], data["email"], data["password"])
        delete_pending_registration(email)
        return {"status": "success", "message": "Email verified successfully! Account created."}
    except ValueError as e:
        delete_pending_registration(email)
        return {"status": "error", "message": str(e)}, 400
    except Exception:
        return {"status": "error", "message": "Unable to complete registration. Please try again."}, 500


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
