import requests
import json

url = "http://127.0.0.1:8000/api/chat"
payload = {
    "message": "What is Photosynthesis?",
    "username": "test_user",
    "language": "hinglish"
}
headers = {
    "Content-Type": "application/json"
}

try:
    print(f"Sending request to {url}...")
    response = requests.post(url, json=payload, headers=headers, timeout=30)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")
