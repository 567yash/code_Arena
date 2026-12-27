import secrets
from datetime import datetime, timedelta
import hmac
import hashlib
from database import execute, fetch_one
import os

SECRET_KEY = os.getenv("SECRET_KEY", "dev_secret_key_change_me")

def generate_otp():
    return "".join([str(secrets.randbelow(10)) for _ in range(6)])

def get_hmac(data):
    return hmac.new(SECRET_KEY.encode(), data.encode(), hashlib.sha256).hexdigest()

def create_pending_registration(email, data, otp):
    # Store OTP with a limited lifespan
    expires_at = datetime.now() + timedelta(minutes=5)
    hashed_otp = get_hmac(otp)
    # Clear existing
    execute("DELETE FROM temp_registrations WHERE email = %s", (email,))
    # Store
    import json
    execute("INSERT INTO temp_registrations (email, registration_data, otp_hash, expires_at) VALUES (%s, %s, %s, %s)",
            (email, json.dumps(data), hashed_otp, expires_at))

def verify_otp_logic(email, user_otp):
    row = fetch_one("SELECT registration_data, otp_hash, expires_at, attempts FROM temp_registrations WHERE email = %s", (email,))
    if not row:
        return False, "OTP session expired or not found."
    
    if datetime.now() > row['expires_at']:
        execute("DELETE FROM temp_registrations WHERE email = %s", (email,))
        return False, "OTP has expired."

    if row['attempts'] >= 5:
        return False, "Maximum attempts reached. Request a new OTP."

    if not hmac.compare_digest(get_hmac(user_otp), row['otp_hash']):
        execute("UPDATE temp_registrations SET attempts = attempts + 1 WHERE email = %s", (email,))
        return False, "Invalid OTP."

    return True, row['registration_data']
