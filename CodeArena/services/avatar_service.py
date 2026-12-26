"""Default gaming avatar collection and per-user avatar preferences."""
from mysql.connector import errors as mysql_errors

from database import connection, fetch_all, fetch_one

DEFAULT_AVATAR = "fox"
AVATAR_URL_PREFIX = "/static/images/avatars"

AVATARS = [
    {"id": "fox", "label": "Fox"},
    {"id": "panda", "label": "Panda"},
    {"id": "tiger", "label": "Tiger"},
    {"id": "lion", "label": "Lion"},
    {"id": "wolf", "label": "Wolf"},
    {"id": "penguin", "label": "Penguin"},
    {"id": "owl", "label": "Owl"},
    {"id": "dragon", "label": "Dragon"},
    {"id": "coding-robot", "label": "Coding Robot"},
    {"id": "pixel-alien", "label": "Pixel Alien"},
    {"id": "code-ninja", "label": "Code Ninja"},
    {"id": "developer", "label": "Developer"},
    {"id": "python-snake", "label": "Python Snake"},
    {"id": "rocket", "label": "Rocket"},
    {"id": "astronaut", "label": "Astronaut"},
    {"id": "lightning-warrior", "label": "Lightning Warrior"},
]

AVATAR_LABELS = {avatar["id"] for avatar in AVATARS}


def available_avatars():
    return list(AVATARS)


def avatar_url(name):
    if name not in AVATAR_LABELS:
        name = DEFAULT_AVATAR
    return f"{AVATAR_URL_PREFIX}/{name}.svg"


def _valid_name(name):
    return name if name in AVATAR_LABELS else DEFAULT_AVATAR


def user_avatar(user_id):
    if not user_id:
        return DEFAULT_AVATAR
    try:
        row = fetch_one("SELECT default_avatar FROM user_preferences WHERE user_id=%s", (int(user_id),))
    except mysql_errors.DatabaseError as exc:
        if getattr(exc, "errno", None) in (1146, 1054):
            return DEFAULT_AVATAR
        raise
    return _valid_name(row["default_avatar"]) if row else DEFAULT_AVATAR


def users_avatars(user_ids):
    ids = [int(uid) for uid in user_ids if uid]
    result = {uid: DEFAULT_AVATAR for uid in ids}
    if not ids:
        return result
    try:
        placeholders = ",".join(["%s"] * len(ids))
        rows = fetch_all(
            "SELECT user_id, default_avatar FROM user_preferences WHERE user_id IN (%s)" % placeholders,
            tuple(ids),
        )
    except mysql_errors.DatabaseError as exc:
        if getattr(exc, "errno", None) in (1146, 1054):
            return result
        raise
    for row in rows:
        result[int(row["user_id"])] = _valid_name(row["default_avatar"])
    return result


def save_user_avatar(user_id, name):
    name = _valid_name(name)
    with connection(commit=True) as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO user_preferences (user_id, default_avatar)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE default_avatar = VALUES(default_avatar), updated_at = CURRENT_TIMESTAMP
                """,
                (int(user_id), name),
            )
        finally:
            cur.close()
