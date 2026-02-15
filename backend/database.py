import sqlite3
import os
from datetime import datetime

# 1. USE ABSOLUTE PATHS
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "flowtalk.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """
    Creates the table with the FULL schema needed by the Dashboard + Gemini.
    """
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id TEXT,
        date TEXT,
        timestamp TEXT,
        filename TEXT,
        audio_path TEXT,
        prediction TEXT,
        confidence REAL,
        status TEXT DEFAULT 'Pending',
        analysis_report TEXT,
        therapist_notes TEXT
    )''')
    conn.commit()
    conn.close()
    
    # Run the upgrade check immediately after initialization
    upgrade_db()

def upgrade_db():
    """
    Schema Migration: Checks if existing DB is missing columns and adds them.
    This prevents the 'CREATE TABLE IF NOT EXISTS' trap.
    """
    if not os.path.exists(DB_PATH):
        return

    conn = get_db_connection()
    c = conn.cursor()
    
    # Get current columns from the physical database
    c.execute("PRAGMA table_info(sessions)")
    existing_columns = [row["name"] for row in c.fetchall()]
    
    # Check for missing columns and patch the database dynamically
    if "therapist_notes" not in existing_columns:
        print("⚠️ Upgrading database schema: Adding 'therapist_notes' column...")
        c.execute("ALTER TABLE sessions ADD COLUMN therapist_notes TEXT")
        
    conn.commit()
    conn.close()

def log_session(patient_id, audio_path, prediction, confidence):
    """
    Logs a new recording in real-time so the Dashboard sees it immediately.
    """
    if not os.path.exists(DB_PATH):
        init_db()
    else:
        # Always run upgrade check on boot just in case
        upgrade_db()

    conn = get_db_connection()
    c = conn.cursor()
    
    filename = os.path.basename(audio_path)
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S') 
    
    print(f"📝 Logging to DB: {filename} | {prediction}")

    try:
        c.execute("""
            INSERT INTO sessions 
            (patient_id, date, timestamp, filename, audio_path, prediction, confidence, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (patient_id, timestamp, timestamp, filename, audio_path, prediction, confidence, "Pending"))
        
        conn.commit()
        print("✅ Database Logged Successfully")
        
    except Exception as e:
        print(f"❌ Database Error: {e}")
    finally:
        conn.close()

# If run directly, initialize and upgrade
if __name__ == "__main__":
    init_db()
    print("Database checked and initialized.")