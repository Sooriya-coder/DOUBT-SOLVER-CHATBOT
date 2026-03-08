import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv(override=True)
key = os.environ.get("GEMINI_API_KEY", "").strip().strip('"').strip("'")
print(f"Key: {key[:10]}...")

try:
    genai.configure(api_key=key)
    model = genai.GenerativeModel("gemini-2.0-flash")
    print("Sending test message...")
    response = model.generate_content("Say hello")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")
