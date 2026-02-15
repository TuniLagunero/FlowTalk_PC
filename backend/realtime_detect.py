import os
import queue
import torch
import sounddevice as sd
import numpy as np
import transformers
import torch.nn as nn
import soundfile as sf
from datetime import datetime
import sys

# --- DATABASE IMPORT ---
# Ensure we can find database.py even if running from different folder
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from database import log_session
except ImportError:
    print("⚠️ WARNING: database.py not found. Database logging disabled.")
    def log_session(*args): pass

# --- CONFIG ---
CUSTOM_MODEL_PATH = "models/wav2vec2-stutter-best.pth"
BASE_MODEL_NAME = "facebook/wav2vec2-base"
SAMPLE_RATE = 16000
CHUNK_SEC = 300 # 5 Minutes
PATIENT_ID = "patient_001"

# Folder setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_DIR = os.path.join(BASE_DIR, "data", "recordings")
os.makedirs(SAVE_DIR, exist_ok=True)

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"⚙️  Running on: {DEVICE}")

# --- MODEL DEFINITION ---
class Wav2VecClassifier(nn.Module):
    def __init__(self, hidden_dim=768, intermediate_dim=256, output_dim=2):
        super().__init__()
        self.wav2vec = transformers.Wav2Vec2Model.from_pretrained(BASE_MODEL_NAME)
        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim, intermediate_dim),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(intermediate_dim, output_dim)
        )
    def forward(self, x):
        encoder_output = self.wav2vec(x).last_hidden_state
        pooled = encoder_output.mean(dim=1)
        return self.classifier(pooled)

# --- LOAD MODEL ---
model = Wav2VecClassifier().to(DEVICE)
if os.path.exists(CUSTOM_MODEL_PATH):
    print(f"✅ Loading custom model from: {CUSTOM_MODEL_PATH}")
    model.load_state_dict(torch.load(CUSTOM_MODEL_PATH, map_location=DEVICE))
else:
    print("ℹ️  Running with Base Model (Pipeline Test Only)")
model.eval()

processor = transformers.Wav2Vec2FeatureExtractor.from_pretrained(BASE_MODEL_NAME)
q = queue.Queue()

# --- AUDIO CALLBACK ---
def audio_callback(indata, frames, time, status):
    if status: print(status)
    q.put(indata.copy())

# --- PROCESSING FUNCTION ---
def process_stream():
    print(f"🎤 Recording Session for {PATIENT_ID}...")
    print("   (Press Ctrl+C to Stop and Save)")
    
    # Store all audio chunks here to save ONE big file at the end
    full_session_audio = []
    
    # Stats for the final log
    stutter_count = 0
    total_chunks = 0
    
    buffer = np.array([], dtype=np.float32)

    try:
        with sd.InputStream(callback=audio_callback, channels=1, samplerate=SAMPLE_RATE):
            while True:
                indata = q.get().squeeze().astype(np.float32)
                buffer = np.concatenate((buffer, indata))
                
                # Check if we have enough for a prediction chunk (2 seconds)
                chunk_samples = SAMPLE_RATE * CHUNK_SEC
                
                if len(buffer) >= chunk_samples:
                    # Extract the chunk
                    chunk = buffer[:chunk_samples]
                    buffer = buffer[chunk_samples:] # Keep the rest
                    
                    # 1. Add to full recording
                    full_session_audio.append(chunk)
                    
                    # 2. Run Real-Time Inference (For Feedback Only)
                    inputs = processor(chunk, sampling_rate=SAMPLE_RATE, return_tensors="pt", padding=True)
                    with torch.no_grad():
                        outputs = model(inputs.input_values.to(DEVICE))
                        probs = torch.softmax(outputs, dim=-1)
                        pred_index = torch.argmax(probs, dim=-1).item()
                        confidence = float(torch.max(probs).cpu())

                    is_stutter = (pred_index == 1)
                    if is_stutter: 
                        stutter_count += 1
                        print(f"🔴 Stutter Detected! ({confidence:.2f})")
                        # TODO: Trigger GPIO Vibration here
                    else:
                        print(f"🟢 Fluent ({confidence:.2f})")
                    
                    total_chunks += 1

    except KeyboardInterrupt:
        print("\n\n🛑 Stopping Session...")
        
        # --- SAVE THE FULL FILE ---
        if len(full_session_audio) > 0:
            # Combine all chunks into one array
            complete_audio = np.concatenate(full_session_audio)
            
            # Generate Filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{PATIENT_ID}_{timestamp}.wav"
            filepath = os.path.join(SAVE_DIR, filename)
            
            # Write WAV file
            sf.write(filepath, complete_audio, SAMPLE_RATE)
            print(f"💾 Audio Saved: {filepath}")
            
            # --- LOG TO DATABASE ONCE ---
            # Determine overall session status based on chunks
            final_verdict = "Stutter Detected" if stutter_count > 0 else "Fluent Session"
            avg_confidence = 0.95 # Placeholder or calculate real average
            
            log_session(PATIENT_ID, filepath, final_verdict, avg_confidence)
            print("📝 Session Logged to Database.")
            
        else:
            print("⚠️ Recording too short, nothing saved.")

if __name__ == "__main__":
    process_stream()