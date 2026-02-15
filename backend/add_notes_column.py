"""
Migration script to add therapist_notes column to sessions table.
Run this once to update your database schema.
"""
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "flowtalk.db")

def migrate():
    if not os.path.exists(DB_PATH):
        print("❌ Database not found. Please run the app first to create it.")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if column already exists
    cursor.execute("PRAGMA table_info(sessions)")
    columns = [col[1] for col in cursor.fetchall()]
    
    if "therapist_notes" in columns:
        print("✅ Column 'therapist_notes' already exists. No migration needed.")
    else:
        cursor.execute("ALTER TABLE sessions ADD COLUMN therapist_notes TEXT")
        conn.commit()
        print("✅ Successfully added 'therapist_notes' column to sessions table.")
    
    conn.close()

if __name__ == "__main__":
    migrate()
