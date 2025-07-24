# backend/db.py
import sqlite3

def create_connection():
    conn = sqlite3.connect("cv_metadata.db", check_same_thread=False)
    return conn

conn = create_connection()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS cv_metadata (
    cv_title TEXT PRIMARY KEY,
    cv_id TEXT,
    name TEXT,
    job_title TEXT,
    email TEXT,
    phone_number TEXT,
    linkedin TEXT,
    profile_summary TEXT
)
""")

conn.commit()
