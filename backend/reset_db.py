import sqlite3
import os
from datetime import datetime

# 1. SETUP PATHS
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "flowtalk.db")
RECORDINGS_DIR = os.path.join(BASE_DIR, "data", "recordings")

print(f"♻️  Resetting database at: {DB_PATH}")
print(f"📂 Scanning recordings in: {RECORDINGS_DIR}")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# 2. WIPE AND REBUILD TABLE
cursor.execute("DROP TABLE IF EXISTS sessions")

cursor.execute("""
CREATE TABLE sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT,
    date TEXT,
    timestamp TEXT,
    filename TEXT,
    audio_path TEXT,
    
    -- NEW COLUMNS REQUIRED BY REALTIME_DETECT.PY --
    prediction TEXT,
    confidence REAL,
    
    -- COLUMNS REQUIRED BY DASHBOARD --
    status TEXT DEFAULT 'Pending',
    analysis_report TEXT
)
""")

# 3. SCAN FOLDER AND INSERT REAL FILES (Recovering old recordings)
if os.path.exists(RECORDINGS_DIR):
    files = [f for f in os.listdir(RECORDINGS_DIR) if f.endswith('.wav')]
    
    if not files:
        print("⚠️ No .wav files found in data/recordings!")
    
    for filename in files:
        # Generate clean data from the filename or file stats
        try:
            # Assuming filename format: patient_001_20251203_211323.wav
            parts = filename.split('_')
            if len(parts) >= 2:
                patient_id = parts[0] + "_" + parts[1]
            else:
                patient_id = "unknown_patient"
        except:
            patient_id = "unknown_patient"
        
        # Get real file creation time
        file_path = os.path.join(RECORDINGS_DIR, filename)
        creation_time = os.path.getctime(file_path)
        formatted_date = datetime.fromtimestamp(creation_time).strftime('%Y-%m-%d %H:%M:%S')

        print(f"   -> Recovering: {filename} (Patient: {patient_id})")

        # We insert NULL for 'prediction' and 'confidence' because these are old files
        cursor.execute("""
        INSERT INTO sessions (patient_id, date, timestamp, filename, audio_path, status, analysis_report, prediction, confidence)
        VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, NULL)
        """, (patient_id, formatted_date, formatted_date, filename, file_path, "Pending"))

    conn.commit()
    print(f"✅ Successfully added {len(files)} recordings to the database.")

else:
    print(f"❌ Error: The folder {RECORDINGS_DIR} does not exist.")

conn.close()