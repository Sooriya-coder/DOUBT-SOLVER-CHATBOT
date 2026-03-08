import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv(override=True)
key = os.environ.get("GEMINI_API_KEY", "").strip().strip('"').strip("'")
genai.configure(api_key=key)

try:
    print("Available models:")
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"- {m.name}")
except Exception as e:
    print(f"Error: {e}")
