import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv(override=True)
key = os.environ.get("OPENROUTER_API_KEY", "").strip()
print(f"Key: {key[:10]}...")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=key,
)

try:
    print("Sending OpenRouter test message...")
    response = client.chat.completions.create(
        model="google/gemini-2.0-flash-001",
        messages=[{"role": "user", "content": "Say hello"}]
    )
    print(f"Response: {response.choices[0].message.content}")
except Exception as e:
    print(f"Error: {e}")
