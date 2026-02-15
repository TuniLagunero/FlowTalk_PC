import google.generativeai as genai
import os

# --- PASTE YOUR NEW KEY HERE CAREFULLY ---
API_KEY = "AIzaSyD2qi6FgtsOyOXIXw3ea6EImncM-InGO5I" 
# -----------------------------------------

print(f"DEBUG: Key is {len(API_KEY)} characters long.")
print(f"DEBUG: First 5 characters: '{API_KEY[:5]}'")
print(f"DEBUG: Last 5 characters:  '{API_KEY[-5:]}'")

genai.configure(api_key=API_KEY)

print("🔍 Checking available models...")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f" - {m.name}")
except Exception as e:
    print(f"❌ Error: {e}")