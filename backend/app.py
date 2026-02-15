import os
import sqlite3
import json
import csv
import io
import wave
import contextlib
from flask import Flask, jsonify, request, send_from_directory, make_response
from flask_cors import CORS
from dotenv import load_dotenv
import google.generativeai as genai

# --- CONFIGURATION ---
app = Flask(__name__)
# CORS allows all origins. This is necessary for Ngrok tunneling.
CORS(app, resources={r"/*": {"origins": "*"}})

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Paths 
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "flowtalk.db")
RECORDINGS_DIR = os.path.join(BASE_DIR, "data", "recordings")

# --- DATABASE HELPER ---
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_audio_duration(file_path):
    """Helper function to calculate accurate audio duration locally."""
    with contextlib.closing(wave.open(file_path, 'r')) as f:
        frames = f.getnframes()
        rate = f.getframerate()
        return frames / float(rate)

# --- ROUTES ---

@app.route('/api/sessions', methods=['GET'])
def get_sessions():
    """1. Reads flowtalk.db to populate the Sidebar."""
    if not os.path.exists(DB_PATH):
        return jsonify([])
    
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM sessions ORDER BY timestamp DESC")
    rows = c.fetchall()
    conn.close()
    
    sessions = []
    for row in rows:
        db_status = row["status"] if row["status"] else "Pending"
        sessions.append({
            "id": row["id"],
            "patient_id": row["patient_id"],
            "date": row["date"] if "date" in row.keys() else row["timestamp"], 
            "filename": row["filename"], 
            "status": db_status,
            "prediction": row["prediction"] if "prediction" in row.keys() else None,
            "confidence": row["confidence"] if "confidence" in row.keys() else None
        })
    return jsonify(sessions)

@app.route('/api/analyze', methods=['POST'])
def analyze_session():
    """2. Sends audio to Gemini AND SAVES the result to DB."""
    data = request.json
    filename = data.get('filename')
    file_path = os.path.join(RECORDINGS_DIR, filename)
    
    if not os.path.exists(file_path):
        return jsonify({"error": f"File not found: {filename}"}), 404

    print(f"⚡ Analyzing file: {filename}...")
    
    try:
        # Calculate EXACT duration for accurate WPM calculation
        duration_seconds = get_audio_duration(file_path)
        duration_minutes = duration_seconds / 60.0

        # Upload to Gemini
        audio_file = genai.upload_file(path=file_path)
        
        # Pass the calculated time into the prompt so WPM math works
        prompt = f"""
        Act as a Speech Pathologist. Analyze this audio for stuttering.
        The total audio duration is {duration_minutes:.2f} minutes.
        
        Listen carefully and extract the following clinical metrics based on strict clinical definitions:
        1. Blocks: Instances where airflow or phonation is halted completely (silent struggle).
        2. Repetitions: Instances where a sound, syllable, or single-syllable word is repeated 3 or more times.
        3. Prolongations: Instances where a consonant or vowel sound is unnaturally stretched out for more than 1 second.
        4. Longest Block Duration: Identify the single longest block and estimate its duration in seconds.
        5. Words Per Minute (WPM): Count the total intended words spoken and divide by {duration_minutes:.2f}.
        6. Fluency Score: A percentage (0-100) representing the proportion of intended syllables spoken fluently.
        """
        
        # FORCE structured output. Do NOT rely on Regex.
        model = genai.GenerativeModel(
            model_name='gemini-2.5-flash',
            generation_config={
                "response_mime_type": "application/json",
                "response_schema": {
                    "type": "OBJECT",
                    "properties": {
                        "fluency_score": {"type": "INTEGER"},
                        "blocks": {"type": "INTEGER"},
                        "repetitions": {"type": "INTEGER"},
                        "prolongations": {"type": "INTEGER"},
                        "speaking_rate": {"type": "INTEGER", "description": "Estimated WPM"},
                        "longest_block_duration": {"type": "NUMBER"},
                        "clinical_note": {"type": "STRING"},
                        "timestamps": {
                            "type": "ARRAY",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "start": {"type": "NUMBER"},
                                    "end": {"type": "NUMBER"},
                                    "type": {"type": "STRING"}
                                }
                            }
                        }
                    },
                    "required": ["fluency_score", "blocks", "repetitions", "prolongations", "speaking_rate", "longest_block_duration", "clinical_note", "timestamps"]
                }
            }
        )
        
        response = model.generate_content([prompt, audio_file])
        
        clean_json = response.text
        json_data = json.loads(clean_json) 
        
        conn = get_db_connection()
        c = conn.cursor()
        
        c.execute("""
            UPDATE sessions 
            SET status = ?, analysis_report = ? 
            WHERE filename = ?
        """, ("Analyzed", clean_json, filename))
        
        conn.commit()
        conn.close()
        
        print("✅ Analysis Saved to Database!")
        return jsonify({"status": "success", "data": json_data})
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return jsonify({"error": str(e), "raw_response": response.text if 'response' in locals() else "No response"}), 500

@app.route('/recordings/<path:filename>')
def serve_audio(filename):
    return send_from_directory(RECORDINGS_DIR, filename)

@app.route('/api/session/<filename>', methods=['GET'])
def get_session_details(filename):
    """3. Returns status AND analysis data for a specific file to restore state."""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM sessions WHERE filename = ?", (filename,))
    row = c.fetchone()
    conn.close()

    if row is None:
        return jsonify({"error": "Session not found"}), 404

    analysis_data = None
    if row["analysis_report"]:
        try:
            analysis_data = json.loads(row["analysis_report"])
        except:
            analysis_data = None
            
    # Safely get therapist notes
    try:
        therapist_notes = row["therapist_notes"] if row["therapist_notes"] else ""
    except IndexError:
        therapist_notes = ""
            
    return jsonify({
        "id": row["id"],
        "filename": row["filename"],
        "status": row["status"],
        "analysis_data": analysis_data,
        "therapist_notes": therapist_notes
    })

@app.route('/api/save_note', methods=['POST'])
def save_therapist_note():
    """5. Saves therapist notes to the database (Local Save)."""
    data = request.json
    filename = data.get('filename')
    note = data.get('note', '')
    
    if not filename:
        return jsonify({"error": "Filename is required"}), 400
    
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute("""
        UPDATE sessions 
        SET therapist_notes = ? 
        WHERE filename = ?
    """, (note, filename))
    
    conn.commit()
    conn.close()
    
    print(f"📝 Saved therapist note for: {filename}")
    return jsonify({"status": "success", "message": "Note saved successfully"})

@app.route('/api/export/<filename>', methods=['GET'])
def export_session_json(filename):
    """4. Downloads the analysis report as a JSON or CSV file."""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT analysis_report FROM sessions WHERE filename = ?", (filename,))
    row = c.fetchone()
    conn.close()

    if row is None or not row["analysis_report"]:
         return jsonify({"error": "No analysis data found for this session"}), 404

    export_format = request.args.get('format', 'json')
    data = json.loads(row["analysis_report"])

    if export_format == 'csv':
        output = io.StringIO()
        writer = csv.writer(output)
        
        writer.writerow(['Fluency Score', 'Blocks Count', 'Repetitions Count', 'Prolongations Count', 'Speaking Rate (WPM)', 'Longest Block Duration (s)', 'Clinical Note', 'Event Type', 'Start Time', 'End Time'])
        
        score = data.get('fluency_score', '')
        blocks = data.get('blocks', 0)
        reps = data.get('repetitions', 0)
        prolongations = data.get('prolongations', 0)
        speaking_rate = data.get('speaking_rate', 0)
        longest_block = data.get('longest_block_duration', 0)
        note = data.get('clinical_note', '')
        
        timestamps = data.get('timestamps', [])
        
        if not timestamps:
            writer.writerow([score, blocks, reps, prolongations, speaking_rate, longest_block, note, 'N/A', '', ''])
        else:
            for t in timestamps:
                writer.writerow([
                    score, blocks, reps, prolongations, speaking_rate, longest_block, note, 
                    t.get('type', ''), t.get('start', ''), t.get('end', '')
                ])
                
        output.seek(0)
        response = make_response(output.getvalue())
        response.headers["Content-Disposition"] = f"attachment; filename={filename.rsplit('.', 1)[0]}_analysis.csv"
        response.headers["Content-type"] = "text/csv"
        return response

    return jsonify(data)

if __name__ == '__main__':
    print("🚀 FlowTalk Backend running on port 5000")
    app.run(host='0.0.0.0', debug=True, port=5000)