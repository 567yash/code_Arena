import sys
import os

# Set up path to include CodeArena directory regardless of cwd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Mock app to use config
from flask import Flask
from config import Config
from database import execute

app = Flask(__name__)
app.config.from_object(Config)

def setup():
    sql = """CREATE TABLE IF NOT EXISTS temp_registrations (
        id INT AUTO_INCREMENT PRIMARY KEY,
        email VARCHAR(150) NOT NULL,
        registration_data JSON NOT NULL,
        otp_hash VARCHAR(64) NOT NULL,
        expires_at DATETIME NOT NULL,
        attempts INT DEFAULT 0,
        INDEX(email)
    );"""
    with app.app_context():
        execute(sql)
        print("Table created.")

if __name__ == '__main__':
    setup()
