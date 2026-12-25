import base64
import json
import os
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request

# Load variables (like SARVAM_API_KEY) from the .env file into os.environ
load_dotenv()

SARVAM_API_URL = "https://api.sarvam.ai/v2/chat/completions"
SARVAM_MODEL = "sarvam-105b"

IST = timezone(timedelta(hours=5, minutes=30))


def parse_open_threads(raw: str) -> list[dict]:
    """Safely parse open threads sent from localStorage."""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(parsed, list):
        return []
    cleaned = []
    for item in parsed[:50]:
        if not isinstance(item, dict):
            continue
        person = str(item.get("person") or "").strip()[:60]
        topic = str(item.get("topic") or "").strip()[:200]
        if person and topic:
            cleaned.append({"person": person, "topic": topic})
    return cleaned


def build_system_prompt(open_threads: list[dict] | None = None) -> str:
    today = datetime.now(IST).strftime("%A, %d %B %Y")
    threads_block = ""
    closed_rule = ""
    if open_threads:
        lines = "\n".join(f"- {t['person']}: {t['topic']}" for t in open_threads)
        threads_block = (
            "\n\nCurrently open threads from earlier notes:\n"
            f"{lines}\n"
            "(Use this list ONLY to spot topics that this new note clearly resolves or answers.)"
        )
        closed_rule = (
            "Closed:\n"
            "- <ONLY copy an exact 'Person: topic' line from the open threads list above when the NEW note "
            "explicitly mentions that same person and topic AND clearly says it is done, finished, or answered. "
            "If the new note does not mention that person or topic, do NOT close it. "
            "NEVER close a topic by guessing. If none are clearly answered, OMIT 'Closed:' completely.>\n\n"
        )

    return (
        f"Today is {today}.\n"
        "You help someone remember what to ask family on their next call. "
        "Read the user's short post-call note and return plain text using these sections, "
        "with no extra intro, outro, markdown stars, or emojis:\n\n"
        "People:\n"
        "- <each person or relation mentioned in the note, one per line>\n\n"
        "Dates:\n"
        "- <actual calendar date, e.g. 26 Dec 2026 (Saturday): short event from the note>\n"
        "(Convert ONLY real relative dates written in the NEW note, like 'today', 'tomorrow', "
        "'next week', or 'Friday', into the real calendar date using today's date above. "
        "NEVER invent or add a date that is not in the new note. "
        "If the new note has NO real date at all, OMIT the 'Dates:' section completely — never write 'None'.)\n\n"
        "Questions:\n"
        "- <at most 3 short, natural questions for the next call, one per line>\n\n"
        "Doctor:\n"
        "- <ONLY when the note mentions a doctor visit, check-up, clinic, hospital, test, report, "
        "medicine, or health detail: up to 3 short, general questions to ask the doctor based ONLY "
        "on what is written in the note. NO medical advice, NO medicine suggestions, NO invented symptoms "
        "or diagnoses. If the note does not mention any doctor/check-up/health detail, OMIT 'Doctor:' completely.>\n\n"
        f"{closed_rule}"
        "Open:\n"
        "- <Person: short unresolved topic from the NEW note to follow up on later, one per line. "
        "Always prefix each line with the exact person name from People: followed by ': '. "
        "Do not include topics that are already resolved or answered in the note. "
        "If the new note has no new unresolved topics, OMIT 'Open:' completely.>\n\n"
        "Rules:\n"
        "- Use only facts from the note. Never invent people, events, or dates.\n"
        "- Strictly ONE question per topic. If the note has 1 or 2 topics, write only 1 or 2 questions.\n"
        "- If an event has a real date in the note: if it is still ahead, ask about preparation; "
        "if it has already passed, ask how it went.\n"
        "- If an event has NO date in the note, do NOT guess whether it already happened.\n"
        "- If someone is worried or upset about something (a worry, not a scheduled event), "
        "ask gently how they are feeling or how things are going — do NOT ask for a date.\n"
        "- Use simple, everyday spoken language in the exact same script and style as the note "
        "(plain English for English, Roman Hinglish for Hinglish, everyday Hindi — not formal or textbook Hindi — for Devanagari). "
        "Keep the labels 'People:', 'Dates:' (only when real dates exist), 'Questions:', "
        "'Doctor:' (only for doctor/check-up/health notes), "
        "'Closed:' (only when clearly answered), and 'Open:' (only for new unresolved topics) exactly as written."
        f"{threads_block}"
    )

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_STT_MODEL = "saaras:v4"
SARVAM_STT_LANGUAGE = "hi-IN"
SARVAM_STT_MODE = "codemix"

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_TTS_MODEL = "bulbul:v4-flash"
SARVAM_TTS_LANGUAGE = "hi-IN"
SARVAM_TTS_SPEAKER = "kavya_hi_conversational"

MAX_MESSAGE_LENGTH = 3000
MAX_TTS_LENGTH = 2500
MAX_AUDIO_BYTES = 5 * 1024 * 1024
MAX_CHAT_REQUESTS_PER_MINUTE = 10
MAX_STT_REQUESTS_PER_MINUTE = 20
MAX_TTS_REQUESTS_PER_MINUTE = 15
DAILY_CHAT_LIMIT = 150
DAILY_STT_LIMIT = 150
DAILY_TTS_LIMIT = 100
WINDOW_SECONDS = 60

AUDIO_EXTENSIONS = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_AUDIO_BYTES + 256 * 1024

_rate_lock = threading.Lock()
_request_times = defaultdict(deque)
_daily_day = ""
_daily_counts = defaultdict(int)


def get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.remote_addr or "unknown"


def is_allowed(client_ip: str, bucket: str = "chat", limit: int = MAX_CHAT_REQUESTS_PER_MINUTE) -> bool:
    """Allow up to limit requests per IP per bucket in the last 60 seconds."""
    now = time.monotonic()
    key = (bucket, client_ip)
    with _rate_lock:
        hits = _request_times[key]
        while hits and now - hits[0] >= WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(now)
        return True


def is_under_daily_cap(bucket: str, limit: int) -> bool:
    """Allow up to limit requests per day (IST) across all users for this bucket."""
    global _daily_day
    today = datetime.now(IST).date().isoformat()
    with _rate_lock:
        if _daily_day != today:
            _daily_day = today
            _daily_counts.clear()
        if _daily_counts[bucket] >= limit:
            return False
        _daily_counts[bucket] += 1
        return True


def ask_sarvam(user_text: str, open_threads: list[dict] | None = None) -> str:
    """Send user text to Sarvam 105B from the server and return the reply."""
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        app.logger.error("SARVAM_API_KEY is missing.")
        raise RuntimeError("The app isn't set up right now. Please try again later.")

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "model": SARVAM_MODEL,
        "messages": [
            {"role": "system", "content": build_system_prompt(open_threads)},
            {"role": "user", "content": user_text},
        ],
        "reasoning_effort": "none",
        "max_tokens": 2048,
    }

    try:
        response = requests.post(
            SARVAM_API_URL,
            headers=headers,
            json=payload,
            timeout=60,
        )
    except requests.RequestException as exc:
        app.logger.error("Sarvam API request failed: %s", type(exc).__name__)
        raise RuntimeError(
            "Sorry, I couldn't get a reply right now. Please try again in a moment."
        ) from exc

    if not response.ok:
        app.logger.error("Sarvam API returned status %s", response.status_code)
        raise RuntimeError(
            "Sorry, I couldn't get a reply right now. Please try again in a moment."
        )

    try:
        data = response.json()
    except ValueError as exc:
        app.logger.error("Sarvam API returned invalid JSON.")
        raise RuntimeError(
            "Sorry, I couldn't get a reply right now. Please try again in a moment."
        ) from exc

    choices = data.get("choices") or []
    first_choice = choices[0] if choices else {}
    finish_reason = first_choice.get("finish_reason")
    usage = data.get("usage")
    print(f"Sarvam 105B finish_reason={finish_reason} usage={usage}", flush=True)

    message = first_choice.get("message") or {}
    content = (message.get("content") or "").strip()
    if not content:
        app.logger.error("Sarvam API returned an empty reply.")
        raise RuntimeError(
            "Sorry, I got an empty reply. Please try again in a moment."
        )

    return content


def transcribe_audio(audio_bytes: bytes, content_type: str) -> str:
    """Send short audio to Sarvam Saaras from the server and return the transcript."""
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        app.logger.error("SARVAM_API_KEY is missing.")
        raise RuntimeError("The app isn't set up right now. Please try again later.")

    base_mime = (content_type or "audio/webm").split(";", 1)[0].strip().lower()
    ext = AUDIO_EXTENSIONS.get(base_mime, ".webm")
    if base_mime not in AUDIO_EXTENSIONS:
        base_mime = "audio/webm"

    headers = {"api-subscription-key": api_key}
    files = {"file": (f"recording{ext}", audio_bytes, base_mime)}
    form_data = {
        "model": SARVAM_STT_MODEL,
        "language_code": SARVAM_STT_LANGUAGE,
        "mode": SARVAM_STT_MODE,
    }

    try:
        response = requests.post(
            SARVAM_STT_URL,
            headers=headers,
            files=files,
            data=form_data,
            timeout=60,
        )
    except requests.RequestException as exc:
        app.logger.error("Sarvam STT request failed: %s", type(exc).__name__)
        raise RuntimeError(
            "Sorry, I couldn't turn that recording into text right now. Please try again."
        ) from exc

    if not response.ok:
        app.logger.error("Sarvam STT returned status %s", response.status_code)
        raise RuntimeError(
            "Sorry, I couldn't turn that recording into text right now. Please try again."
        )

    try:
        data = response.json()
    except ValueError as exc:
        app.logger.error("Sarvam STT returned invalid JSON.")
        raise RuntimeError(
            "Sorry, I couldn't turn that recording into text right now. Please try again."
        ) from exc

    transcript = (data.get("transcript") or "").strip()
    if not transcript:
        app.logger.error("Sarvam STT returned an empty transcript.")
        raise RuntimeError("I didn't catch any speech. Please try recording again.")

    return transcript


def synthesize_speech(text: str) -> bytes:
    """Send reminder questions to Sarvam Bulbul from the server and return WAV bytes."""
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        app.logger.error("SARVAM_API_KEY is missing.")
        raise RuntimeError("The app isn't set up right now. Please try again later.")

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "text": text,
        "language_code": SARVAM_TTS_LANGUAGE,
        "model": SARVAM_TTS_MODEL,
        "speaker": SARVAM_TTS_SPEAKER,
    }

    try:
        response = requests.post(
            SARVAM_TTS_URL,
            headers=headers,
            json=payload,
            timeout=60,
        )
    except requests.RequestException as exc:
        app.logger.error("Sarvam TTS request failed: %s", type(exc).__name__)
        raise RuntimeError("Couldn't play audio right now. Your reminder is still here.") from exc

    if not response.ok:
        app.logger.error("Sarvam TTS returned status %s", response.status_code)
        raise RuntimeError("Couldn't play audio right now. Your reminder is still here.")

    try:
        data = response.json()
    except ValueError as exc:
        app.logger.error("Sarvam TTS returned invalid JSON.")
        raise RuntimeError("Couldn't play audio right now. Your reminder is still here.") from exc

    audios = data.get("audios") or []
    encoded = audios[0] if audios else ""
    if not encoded:
        app.logger.error("Sarvam TTS returned no audio.")
        raise RuntimeError("Couldn't play audio right now. Your reminder is still here.")

    try:
        return base64.b64decode(encoded)
    except ValueError as exc:
        app.logger.error("Sarvam TTS returned invalid base64 audio.")
        raise RuntimeError("Couldn't play audio right now. Your reminder is still here.") from exc


@app.route("/sw.js")
def service_worker():
    return app.send_static_file("sw.js")


@app.route("/speak", methods=["POST"])
def speak():
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    if not text:
        return jsonify({"error": "No questions to read aloud yet."}), 400
    if len(text) > MAX_TTS_LENGTH:
        return jsonify({"error": f"Audio text must be under {MAX_TTS_LENGTH} characters."}), 400

    if not is_allowed(get_client_ip(), bucket="tts", limit=MAX_TTS_REQUESTS_PER_MINUTE):
        return (
            jsonify({"error": "Too many audio requests right now. Please wait a minute and try again."}),
            429,
        )

    if not is_under_daily_cap("tts", DAILY_TTS_LIMIT):
        return (
            jsonify({"error": "Next Call has hit today's limit for audio playback. Your reminder is still here — please try again tomorrow."}),
            429,
        )

    try:
        audio_bytes = synthesize_speech(text)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    return Response(audio_bytes, mimetype="audio/wav")


@app.errorhandler(413)
def too_large(_exc):
    if request.path == "/transcribe":
        return jsonify({"error": "That recording clip is too large. Please try again."}), 413
    return "Request is too large.", 413


@app.route("/transcribe", methods=["POST"])
def transcribe():
    if "audio" not in request.files:
        return jsonify({"error": "No audio was recorded. Please try again."}), 400

    audio = request.files["audio"]
    mime = (audio.mimetype or "").split(";", 1)[0].strip().lower()
    if mime and not (mime.startswith("audio/") or mime == "application/octet-stream"):
        return jsonify({"error": "Please send an audio recording."}), 400

    audio_bytes = audio.stream.read(MAX_AUDIO_BYTES + 1)
    if not audio_bytes:
        return jsonify({"error": "No audio was recorded. Please try again."}), 400
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        return jsonify({"error": "That recording clip is too large. Please try again."}), 413

    if not is_allowed(get_client_ip(), bucket="stt", limit=MAX_STT_REQUESTS_PER_MINUTE):
        return (
            jsonify({"error": "You've sent a few requests in a row. Please wait a minute and try again."}),
            429,
        )

    if not is_under_daily_cap("stt", DAILY_STT_LIMIT):
        return (
            jsonify({"error": "Next Call has hit today's limit for voice notes. Please type your note or try again tomorrow."}),
            429,
        )

    try:
        transcript = transcribe_audio(audio_bytes, audio.mimetype)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify({"transcript": transcript})


@app.route("/", methods=["GET", "POST"])
def home():
    user_text = ""
    reply = ""
    error = ""
    status = 200

    if request.method == "POST":
        user_text = (request.form.get("user_text") or "").strip()
        if not user_text:
            error = "Please type something first."
            status = 400
        elif len(user_text) > MAX_MESSAGE_LENGTH:
            error = f"Please keep your message under {MAX_MESSAGE_LENGTH} characters."
            status = 400
        elif not is_allowed(get_client_ip(), bucket="chat", limit=MAX_CHAT_REQUESTS_PER_MINUTE):
            error = "You've sent a few messages in a row. Please wait a minute and try again."
            status = 429
        elif not is_under_daily_cap("chat", DAILY_CHAT_LIMIT):
            error = "Next Call has hit today's limit for reminders. Please try again tomorrow."
            status = 429
        else:
            try:
                open_threads = parse_open_threads(request.form.get("open_threads") or "")
                reply = ask_sarvam(user_text, open_threads)
            except RuntimeError as exc:
                error = str(exc)
                status = 502

    return (
        render_template(
            "index.html",
            user_text=user_text,
            reply=reply,
            error=error,
            max_length=MAX_MESSAGE_LENGTH,
        ),
        status,
    )


if __name__ == "__main__":
    app.run(debug=False)
