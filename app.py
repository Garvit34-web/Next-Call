import os

import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request

# Load variables (like SARVAM_API_KEY) from the .env file into os.environ
load_dotenv()

SARVAM_API_URL = "https://api.sarvam.ai/v2/chat/completions"
SARVAM_MODEL = "sarvam-105b"

app = Flask(__name__)


def ask_sarvam(user_text: str) -> str:
    """Send user text to Sarvam 105B from the server and return the reply."""
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        raise RuntimeError(
            "SARVAM_API_KEY is missing. Add it to your .env file and restart the app."
        )

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "model": SARVAM_MODEL,
        "messages": [{"role": "user", "content": user_text}],
        "max_tokens": 2048,
    }

    response = requests.post(
        SARVAM_API_URL,
        headers=headers,
        json=payload,
        timeout=60,
    )

    if not response.ok:
        raise RuntimeError(
            f"Sarvam API returned status {response.status_code}: {response.text}"
        )

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("Sarvam API returned no reply choices.")

    message = choices[0].get("message") or {}
    content = (message.get("content") or "").strip()
    if not content:
        raise RuntimeError("Sarvam API returned an empty reply.")

    return content


@app.route("/", methods=["GET", "POST"])
def home():
    user_text = ""
    reply = ""
    error = ""

    if request.method == "POST":
        user_text = (request.form.get("user_text") or "").strip()
        if not user_text:
            error = "Please type something first."
        else:
            try:
                reply = ask_sarvam(user_text)
            except requests.RequestException as exc:
                error = f"Could not reach the Sarvam API: {exc}"
            except RuntimeError as exc:
                error = str(exc)

    return render_template(
        "index.html",
        user_text=user_text,
        reply=reply,
        error=error,
    )


if __name__ == "__main__":
    app.run(debug=False)
