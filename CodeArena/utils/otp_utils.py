import secrets
from datetime import datetime, timedelta
import hmac
import hashlib
from database import execute, fetch_one
import os

SECRET_KEY = os.getenv("OTP_SECRET_KEY") or os.getenv("SECRET_KEY", "dev_secret_key_change_me")


def generate_otp():
    return "".join([str(secrets.randbelow(10)) for _ in range(6)])


def get_hmac(data):
    return hmac.new(SECRET_KEY.encode(), str(data).encode(), hashlib.sha256).hexdigest()


def create_pending_registration(email, data, otp):
    email = (email or "").strip().lower()
    # Store OTP with a limited lifespan
    expires_at = datetime.now() + timedelta(minutes=5)
    hashed_otp = get_hmac(otp)
    # Clear expired rows and any existing row for this email
    execute("DELETE FROM temp_registrations WHERE expires_at < NOW() OR LOWER(email) = %s", (email,))
    # Store
    import json
    execute(
        "INSERT INTO temp_registrations (email, registration_data, otp_hash, expires_at) VALUES (%s, %s, %s, %s)",
        (email, json.dumps(data), hashed_otp, expires_at),
    )


def delete_pending_registration(email):
    email = (email or "").strip().lower()
    execute("DELETE FROM temp_registrations WHERE LOWER(email) = %s", (email,))


def verify_otp_logic(email, user_otp):
    email = (email or "").strip().lower()
    user_otp = str(user_otp or "").strip()
    if not email or not user_otp:
        return False, "Email and verification code are required."

    row = fetch_one(
        "SELECT registration_data, otp_hash, expires_at, attempts FROM temp_registrations WHERE LOWER(email) = %s",
        (email,),
    )
    if not row:
        return False, "OTP session expired or not found."

    if datetime.now() > row["expires_at"]:
        execute("DELETE FROM temp_registrations WHERE LOWER(email) = %s", (email,))
        return False, "Your OTP has expired. Please request a new one."

    if row["attempts"] >= 5:
        return False, "Maximum attempts reached. Request a new OTP."

    if not hmac.compare_digest(get_hmac(user_otp), row["otp_hash"]):
        execute("UPDATE temp_registrations SET attempts = attempts + 1 WHERE LOWER(email) = %s", (email,))
        return False, "Invalid verification code. Please try again."

    return True, row["registration_data"]
