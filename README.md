# VidyaBot - NCERT Doubt-Clearing Chatbot

A Hinglish/Tanglish AI Chatbot designed specifically for CBSE/NCERT students in India. Includes a premium smooth-glass frontend UI and a robust Python backend powered by Gemini API.

## Anti-Gravity Learning Simulation

This repo also includes an educational anti-gravity concept + simulation tool:

- Concept doc: [`ANTI_GRAVITY_CONCEPT.md`](/c:/chatbot/ANTI_GRAVITY_CONCEPT.md)
- Simulation code: [`anti_gravity_sim.py`](/c:/chatbot/anti_gravity_sim.py)

Run built-in examples:

```bash
python anti_gravity_sim.py --examples
```

Run a custom scenario:

```bash
python anti_gravity_sim.py --mass 2 --gravity 9.81 --force 25 --duration 5
```

## Setup Instructions

1. **Install Python 3.9+**
2. **Setup Virtual Environment (Optional but recommended)**
   ```pwsh
   python -m venv venv
   .\venv\Scripts\activate
   ```
3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```
4. **Set your Gemini API Key**
   Create a `.env` file in this directory and add:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
   You can get a free API key from [Google AI Studio](https://aistudio.google.com/).
5. **Run the Application**
   ```bash
   python server.py
   ```
6. **Open in Browser**
   Go to `http://127.0.0.1:8000` to chat with VidyaBot!
