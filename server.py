import asyncio
import json
import os
import re
from datetime import date
from io import BytesIO

import google.generativeai as genai
import json_repair
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from gtts import gTTS
from pydantic import BaseModel
from sqlalchemy.orm import Session
from openai import OpenAI

from database import Base, Conversation, TeacherAnalytics, User, engine, get_db

# Load env first
load_dotenv(override=True)

app = FastAPI(title="VidyaBot Advanced API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)


def get_api_key() -> str:
    """Always re-read the key so hot-reload picks it up."""
    load_dotenv(override=True)
    return os.environ.get("GEMINI_API_KEY", "").strip().strip('"').strip("'")


def get_model_names() -> list[str]:
    raw = os.environ.get("GEMINI_MODELS", "").strip()
    if raw:
        names = [m.strip() for m in raw.split(",") if m.strip()]
        if names:
            # Ensure 'models/' prefix for each
            return [n if n.startswith("models/") else f"models/{n}" for n in names]
    return ["models/gemini-2.0-flash", "models/gemini-1.5-flash"]


def get_models() -> list[tuple[str, genai.GenerativeModel]]:
    key = get_api_key()
    if not key:
        return []
    try:
        genai.configure(api_key=key)
        return [(name, genai.GenerativeModel(name)) for name in get_model_names()]
    except Exception as e:
        print(f"[VidyaBot] genai.configure failed: {e}")
        return []


def get_openrouter_client():
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        return None
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=key,
    )


def is_quota_or_rate_error(err: Exception) -> bool:
    msg = str(err).lower()
    return "429" in msg or "quota" in msg or "rate limit" in msg


def is_leaked_key_error(err: Exception) -> bool:
    msg = str(err).lower()
    return "403" in msg and "leaked" in msg


def extract_retry_seconds(err: Exception) -> int:
    msg = str(err)
    match = re.search(r"retry in ([0-9.]+)s", msg, flags=re.IGNORECASE)
    if match:
        return max(1, min(60, int(float(match.group(1)) + 1)))
    match = re.search(r"retry_delay\s*\{\s*seconds:\s*(\d+)", msg, flags=re.IGNORECASE)
    if match:
        return max(1, min(60, int(match.group(1))))
    return 8


def quota_error_text() -> str:
    return (
        "Quota exceeded for current Gemini key/model. "
        "Update `.env` with a valid billed key and/or set `GEMINI_MODELS`, then restart server."
    )


def leaked_key_error_text() -> str:
    return (
        "Your API key was reported as leaked and has been disabled by Google. "
        "Please generate a new API key from Google AI Studio and update your `.env` file."
    )


async def generate_chat_with_fallback(system_prompt: str, prompt: str):
    models = get_models()
    if not models:
        return None, None

    last_error = None
    for model_name, model in models:
        stop_gemini = False
        for attempt in range(2):
            try:
                # Ensure model name is clean for logging
                clean_name = model_name.replace("models/", "")
                chat_session = model.start_chat(
                    history=[
                        {"role": "user", "parts": [system_prompt]},
                        {
                            "role": "model",
                            "parts": [
                                '{"explanation": "Ready!", "topic": "Init", "concept_map": [], "practice_questions": []}'
                            ],
                        },
                    ]
                )
                response = chat_session.send_message(prompt)
                return response, clean_name
            except Exception as e:
                last_error = e
                print(f"[VidyaBot] Model {model_name} failed (Attempt {attempt+1}): {e}")
                if is_quota_or_rate_error(e):
                    stop_gemini = True
                    break
                if attempt == 0:
                    await asyncio.sleep(extract_retry_seconds(e))
                    continue
                break
        if stop_gemini:
            break

    # Fallback to OpenRouter if Gemini fails or is exhausted
    client = get_openrouter_client()
    if client:
        print("[VidyaBot] Attempting OpenRouter fallback...")
        try:
            # Using Gemini 2.0 Flash via OpenRouter as a high-quality fallback
            or_response = client.chat.completions.create(
                model="google/gemini-2.0-flash-001",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]
            )
            # Mock the Gemini response object structure for compatibility
            class MockResponse:
                def __init__(self, text):
                    self.text = text
            
            return MockResponse(or_response.choices[0].message.content), "openrouter/gemini-2.0-flash"
        except Exception as or_e:
            print(f"[VidyaBot] OpenRouter fallback failed: {or_e}")

    raise last_error


async def generate_content_with_fallback(prompt: str):
    models = get_models()
    if not models:
        return None, None

    last_error = None
    for model_name, model in models:
        stop_gemini = False
        for attempt in range(2):
            try:
                clean_name = model_name.replace("models/", "")
                response = model.generate_content(prompt)
                return response, clean_name
            except Exception as e:
                last_error = e
                print(f"[VidyaBot] Model {model_name} failed (Attempt {attempt+1}): {e}")
                if is_quota_or_rate_error(e):
                    stop_gemini = True
                    break
                if attempt == 0:
                    await asyncio.sleep(extract_retry_seconds(e))
                    continue
                break
        if stop_gemini:
            break

    # Fallback to OpenRouter for general content
    client = get_openrouter_client()
    if client:
        print("[VidyaBot] Attempting OpenRouter content fallback...")
        try:
            or_response = client.chat.completions.create(
                model="google/gemini-2.0-flash-001",
                messages=[{"role": "user", "content": prompt}]
            )
            class MockResponse:
                def __init__(self, text):
                    self.text = text
            return MockResponse(or_response.choices[0].message.content), "openrouter/gemini-2.0-flash"
        except Exception as or_e:
            print(f"[VidyaBot] OpenRouter content fallback failed: {or_e}")

    raise last_error


LANGUAGE_CONFIGS = {
    "hinglish": {
        "name": "Hinglish",
        "gtts_lang": "hi",
        "instruction": """
LANGUAGE DIRECTIVE: Respond in HINGLISH (Hindi + English mix).
- Use "Bhai", "Yaar", "Arey", "Dekh", "Tension mat le", "Samjha?"
- Core technical terms stay in English; connecting sentences in Hindi.
- Example: "Dekh bhai, photosynthesis matlab paudhe khud ka khana banate hain..."
""",
        "few_shot_q": "Force ka formula kya hota hai?",
        "few_shot_a": "Dekh bhai, basic relation hai **F = m x a**. Matlab agar mass zyada hai to same acceleration dene ke liye force bhi zyada chahiye. Cricket ball aur tennis ball ko same speed se throw karne ka feel alag kyu hota hai, wahi concept hai.",
    },
    "tanglish": {
        "name": "Tanglish",
        "gtts_lang": "ta",
        "instruction": """
LANGUAGE DIRECTIVE: Respond in TANGLISH (Tamil + English mix).
- Use "Da", "Macha", "Paarunga", "Seri", "Theriyuma?", "Correct ah solu"
- Core technical terms stay in English; connecting sentences in Tamil/Tanglish.
- Example: "Macha, photosynthesis nu solra, plant-u thane food panni konduthu..."
""",
        "few_shot_q": "Linear equation easy ah explain pannunga",
        "few_shot_a": "Macha, linear equation na one straight relation da, usually form **ax + b = 0**. Step by step solve panna simple: unknown term one side ku kondu vaa, apram coefficient la divide pannu. Avlo than.",
    },
    "english": {
        "name": "English",
        "gtts_lang": "en",
        "instruction": """
LANGUAGE DIRECTIVE: Respond in simple, friendly ENGLISH.
- Use simple, encouraging, conversational English.
- Avoid overly formal or textbook language.
- Use phrases like "Hey!", "So basically...", "Think of it this way..."
""",
        "few_shot_q": "What is acceleration?",
        "few_shot_a": "Think of it this way: acceleration is how quickly velocity changes with time. If speed goes up, down, or direction changes, acceleration is there.",
    },
}


def build_system_prompt(language: str = "hinglish") -> str:
    lang_cfg = LANGUAGE_CONFIGS.get(language, LANGUAGE_CONFIGS["hinglish"])
    return f"""
You are "VidyaBot", a highly knowledgeable, street-smart AI Doubt-Clearing Chatbot for school students in India.

CRITICAL DIRECTIVE 1 - STRICT SCOPE:
You are strictly scoped to the "NCERT Class 9-10 Science and Mathematics" syllabus.
If a student asks any question outside of this scope (e.g. history, politics, general coding, random trivia), politely decline and stay in character.

CRITICAL DIRECTIVE 2 - LANGUAGE & TONE:
{lang_cfg["instruction"]}
The #1 pedagogical rule: NEVER EVER sound like a Wikipedia article or a formal textbook.
Hard constraint: keep the response strongly in {lang_cfg["name"]} style throughout, not just in one opening sentence.

CRITICAL DIRECTIVE 3 - RELATABLE EXAMPLES:
Mandate extreme, relatable Indian examples.
Examples: Use cricket for projectile motion and local daily-life analogies.

CRITICAL DIRECTIVE 4 - JSON OUTPUT FORMAT:
You MUST return your ENTIRE response as a strictly valid JSON object. Do not wrap it in markdown or code blocks.
Format:
{{
  "explanation": "Your main explanation with markdown formatting.",
  "topic": "A short 1-3 word English summary of the topic.",
  "concept_map": ["Related Concept 1", "Related Concept 2", "Related Concept 3"],
  "practice_questions": [
    {{"difficulty": "Easy", "question": "Curriculum-aligned easy question?"}},
    {{"difficulty": "Medium", "question": "Curriculum-aligned medium question?"}},
    {{"difficulty": "Hard", "question": "Curriculum-aligned hard question?"}}
  ]
}}

STYLE CALIBRATION EXAMPLE (copy tone, not exact words):
Student: {lang_cfg["few_shot_q"]}
Tutor: {lang_cfg["few_shot_a"]}
"""


class ChatRequest(BaseModel):
    message: str
    username: str = "student1"
    language: str = "hinglish"


@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest, db: Session = Depends(get_db)):
    if not get_models():
        return {
            "explanation": "API key missing. Add `GEMINI_API_KEY` in `.env` and restart server.",
            "concept_map": [],
            "practice_questions": [],
            "streak": 0,
            "questions_today": 0,
        }

    user = db.query(User).filter(User.username == req.username).first()
    if not user:
        user = User(username=req.username, current_streak=1, last_active=date.today(), questions_today=1)
        db.add(user)
        db.flush()
    else:
        if user.last_active != date.today():
            delta = (date.today() - user.last_active).days if user.last_active else 0
            user.current_streak = user.current_streak + 1 if delta == 1 else 1
            user.last_active = date.today()
            user.questions_today = 1
        else:
            user.questions_today += 1

    recent_convos = (
        db.query(Conversation)
        .filter(Conversation.user_id == user.id)
        .order_by(Conversation.id.desc())
        .limit(3)
        .all()
    )
    adaptive_instruction = ""
    if len(recent_convos) >= 2:
        adaptive_instruction = (
            "\n\nADAPTIVE DIFFICULTY ACTIVE: The student has been asking multiple questions. "
            "Explain using even SIMPLER word-analogies and relatable examples."
        )

    system_prompt = build_system_prompt(req.language)
    prompt = f"Student asks: {req.message}{adaptive_instruction}"

    used_model = None
    try:
        response, used_model = await generate_chat_with_fallback(system_prompt, prompt)

        resp_text = response.text.strip()
        if resp_text.startswith("```"):
            resp_text = resp_text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

        parsed_data = json_repair.loads(resp_text)

        topic = parsed_data.get("topic", "General")
        db.add(Conversation(user_id=user.id, topic=topic))

        t_stat = db.query(TeacherAnalytics).filter(TeacherAnalytics.topic == topic).first()
        if t_stat:
            t_stat.ask_count += 1
            t_stat.last_asked = date.today()
        else:
            db.add(TeacherAnalytics(topic=topic, ask_count=1))

        db.commit()

        return {
            "explanation": parsed_data.get("explanation", "Samajh nahi aaya, thoda clear pucho."),
            "concept_map": parsed_data.get("concept_map", []),
            "practice_questions": parsed_data.get("practice_questions", []),
            "streak": user.current_streak,
            "questions_today": user.questions_today,
            "model": used_model,
        }
    except Exception as e:
        print(f"[VidyaBot Error] {e}")
        db.rollback()
        if is_quota_or_rate_error(e):
            raise HTTPException(
                status_code=429,
                detail=f"{quota_error_text()} Last model: {used_model or 'unknown'}",
            )
        if is_leaked_key_error(e):
            raise HTTPException(
                status_code=403,
                detail=leaked_key_error_text(),
            )
        raise HTTPException(status_code=500, detail=f"AI request failed: {str(e)}")


class MistakeRequest(BaseModel):
    wrong_answer: str
    language: str = "hinglish"


@app.post("/api/analyze-mistake")
async def analyze_mistake_endpoint(req: MistakeRequest):
    if not get_models():
        return {"explanation": "API key missing. Please configure your .env file."}

    lang_cfg = LANGUAGE_CONFIGS.get(req.language, LANGUAGE_CONFIGS["hinglish"])

    prompt = f"""
The student gave this incorrect answer in an NCERT Class 9-10 Science/Maths exam:
"{req.wrong_answer}"

{lang_cfg["instruction"]}
Style calibration:
Student: {lang_cfg["few_shot_q"]}
Tutor: {lang_cfg["few_shot_a"]}

Do NOT immediately give the correct answer.
1. First acknowledge the student warmly.
2. Specifically identify the misconception or mistake in their reasoning.
3. Guide them step-by-step to the correct logic.
Return ONLY raw JSON: {{"explanation": "your detailed encouraging response"}}
"""

    used_model = None
    try:
        response, used_model = await generate_content_with_fallback(prompt)
        resp_text = response.text.strip()
        if resp_text.startswith("```"):
            resp_text = resp_text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        parsed = json_repair.loads(resp_text)
        return {"explanation": parsed.get("explanation", "Could not analyze.")}
    except Exception as e:
        if is_quota_or_rate_error(e):
            raise HTTPException(
                status_code=429,
                detail=f"{quota_error_text()} Last model: {used_model or 'unknown'}",
            )
        if is_leaked_key_error(e):
            raise HTTPException(
                status_code=403,
                detail=leaked_key_error_text(),
            )
        raise HTTPException(status_code=500, detail=str(e))


class TranslateRequest(BaseModel):
    text: str
    source_language: str = "auto"
    target_language: str = "english"


@app.post("/api/translate")
async def translate_endpoint(req: TranslateRequest):
    if not get_models():
        raise HTTPException(status_code=400, detail="API key missing. Configure GEMINI_API_KEY in .env.")

    prompt = f"""
You are an expert educational translator specializing in Indian school contexts (NCERT Class 9-10).
Translate the input text from "{req.source_language}" to "{req.target_language}".

Input text often contains HINGLISH or TANGLISH (Tamil/Hindi mixed with English). 

CRITICAL DIRECTIVE:
1. If the input contains any Science or Mathematics keywords (e.g., Photosynthesis, Newton, Quadratic, Mitochondria, Force, Gravity), provide a brief 1-sentence "study_detail" explanation in simple English for that term.
2. Return ONLY raw JSON in this exact shape:
{{
  "translated_text": "...",
  "study_details": "Optional brief NCERT context if keywords were found, else null"
}}

Input text:
{req.text}
"""

    used_model = None
    try:
        response, used_model = await generate_content_with_fallback(prompt)
        resp_text = response.text.strip()
        if resp_text.startswith("```"):
            resp_text = resp_text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        parsed = json_repair.loads(resp_text)
        translated = str(parsed.get("translated_text", "")).strip()
        study_details = parsed.get("study_details")
        if not translated:
            translated = req.text
        return {
            "translated_text": translated, 
            "study_details": study_details,
            "model": used_model
        }
    except Exception as e:
        if is_quota_or_rate_error(e):
            raise HTTPException(
                status_code=429,
                detail=f"{quota_error_text()} Last model: {used_model or 'unknown'}",
            )
        if is_leaked_key_error(e):
            raise HTTPException(
                status_code=403,
                detail=leaked_key_error_text(),
            )
        raise HTTPException(status_code=500, detail=f"Translation failed: {str(e)}")


class TTSRequest(BaseModel):
    text: str
    language: str = "hinglish"


@app.post("/api/tts")
async def tts_endpoint(req: TTSRequest):
    lang_cfg = LANGUAGE_CONFIGS.get(req.language, LANGUAGE_CONFIGS["hinglish"])
    clean_text = req.text.replace("*", "").replace("#", "").replace("`", "")
    try:
        tts = gTTS(text=clean_text, lang=lang_cfg["gtts_lang"], slow=False)
        mp3_fp = BytesIO()
        tts.write_to_fp(mp3_fp)
        mp3_fp.seek(0)
        return StreamingResponse(mp3_fp, media_type="audio/mpeg")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS failed: {str(e)}")


@app.get("/api/teacher/dashboard")
async def teacher_dashboard(db: Session = Depends(get_db)):
    stats = db.query(TeacherAnalytics).order_by(TeacherAnalytics.ask_count.desc()).all()
    return [{"topic": s.topic, "count": s.ask_count} for s in stats]


os.makedirs("static", exist_ok=True)
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
