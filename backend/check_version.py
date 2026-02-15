import google.generativeai as genai
try:
    s = genai.types.Schema
    print("SUCCESS: genai.types.Schema exists")
except AttributeError:
    print("FAILURE: genai.types.Schema does NOT exist")
