import os
import threading
import time
from collections import defaultdict, deque

import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request

# Load variables (like SARVAM_API_KEY) from the .env file into os.environ
load_dotenv()

SARVAM_API_URL = "https://api.sarvam.ai/v2/chat/completions"
SARVAM_MODEL = "sarvam-105b"

MAX_MESSAGE_LENGTH = 500
MAX_REQUESTS_PER_MINUTE = 10
WINDOW_SECONDS = 60

app = Flask(__name__)

_rate_lock = threading.Lock()
_request_times = defaultdict(deque)


def get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.remote_addr or "unknown"


def is_allowed(client_ip: str) -> bool:
    """Allow up to MAX_REQUESTS_PER_MINUTE requests per IP in the last 60 seconds."""
    now = time.monotonic()
    with _rate_lock:
        hits = _request_times[client_ip]
        while hits and now - hits[0] >= WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= MAX_REQUESTS_PER_MINUTE:
            return False
        hits.append(now)
        return True


def ask_sarvam(user_text: str) -> str:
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
        "messages": [{"role": "user", "content": user_text}],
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
    message = (choices[0].get("message") or {}) if choices else {}
    content = (message.get("content") or "").strip()
    if not content:
        app.logger.error("Sarvam API returned an empty reply.")
        raise RuntimeError(
            "Sorry, I got an empty reply. Please try again in a moment."
        )

    return content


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
        elif not is_allowed(get_client_ip()):
            error = "You've sent a few messages in a row. Please wait a minute and try again."
            status = 429
        else:
            try:
                reply = ask_sarvam(user_text)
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
