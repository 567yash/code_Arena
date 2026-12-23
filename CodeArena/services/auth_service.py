"""Account validation and initialization."""
import re
from werkzeug.security import generate_password_hash
from database import connection


def validate_registration(name, username, email, password, confirm):
    errors = {}
    if not name or len(name.strip()) < 2 or len(name) > 100:
        errors["full_name"] = "Enter your name (2 to 100 characters)."
    if not re.fullmatch(r"[A-Za-z0-9_]{3,50}", username or ""):
        errors["username"] = "Use 3–50 letters, numbers or underscores."
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email or "") or len(email) > 150:
        errors["email"] = "Enter a valid email address."
    if len(password or "") < 10:
        errors["password"] = "Use at least 10 characters."
    if password != confirm:
        errors["confirm_password"] = "Passwords do not match."
    return errors


def register_user(name, username, email, password):
    with connection(commit=True) as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute("SELECT id FROM users WHERE LOWER(email)=LOWER(%s) OR LOWER(username)=LOWER(%s) LIMIT 1", (email, username))
            if cur.fetchone():
                raise ValueError("That email or username is already registered.")
            cur.execute("SELECT id FROM levels WHERE level_number=1")
            level_one = cur.fetchone()
            if not level_one:
                raise RuntimeError("The codearena database has no Level 1 record.")
            level_one_id = int(level_one["id"])
            cur.execute("SELECT id,level_number FROM levels ORDER BY level_number")
            levels = cur.fetchall()
            if len(levels) != 30 or [int(row["level_number"]) for row in levels] != list(range(1, 31)):
                raise RuntimeError("Registration requires the existing Level 1 through Level 30 records.")

            cur.execute("INSERT INTO users(name,username,email,password_hash,role) VALUES(%s,%s,%s,%s,'user')",
                        (name.strip(), username.strip(), email.strip().lower(), generate_password_hash(password)))
            user_id = cur.lastrowid
            cur.execute("INSERT INTO user_stats(user_id,current_level,total_xp,player_rank,wins,losses,draws) VALUES(%s,%s,0,'Bronze',0,0,0)",
                        (user_id, level_one_id))
            cur.executemany("INSERT INTO user_progress(user_id,level_id,status) VALUES(%s,%s,%s)", [
                (user_id, int(level["id"]), "Unlocked" if int(level["level_number"]) == 1 else "Locked")
                for level in levels
            ])
            return user_id
        finally:
            cur.close()

