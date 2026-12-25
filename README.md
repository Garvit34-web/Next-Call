# Next Call

Next Call helps you remember what to ask family on your next call. After a call, record or type a short note, and it pulls out who you talked about, any real dates mentioned, and a few short questions to ask next time.

Live link: https://next-call-bn9m.onrender.com/

> The free server goes to sleep when idle and takes about a minute to wake up on the first visit.

## What works

- **Voice or text notes:** Record up to 2 minutes in Hindi or Hinglish (split automatically into 25-second clips), or type up to 3,000 characters. You can edit the text before sending.
- **Follow-up reminders:** Shows **People**, **Dates** (only when a real date is in the note), and numbered **Questions** to ask next time.
- **Saved by person:** Reminders are saved separately under each person's name (or **Family** if no name is found) and shown as tabs. Sending a new note updates only the people it mentions, and **Delete** removes only the selected person.
- **Listen aloud:** Press **Listen** on a reminder to hear the questions read aloud in Hindi. If audio fails, the text stays on screen.
- **Privacy:** Reminders are saved only in your own browser (`localStorage`). There is no database and no login. The Sarvam API key stays on the server and is never sent to the browser.

## Sarvam products used

- **Saaras** (`saaras:v4`) — speech-to-text for Hindi and Hinglish voice clips (`hi-IN`, `codemix` mode).
- **Sarvam 105B** (`sarvam-105b`) — picks out people, dates, and short follow-up questions from your note.
- **Bulbul** (`bulbul:v4-flash`) — text-to-speech to read the reminder questions aloud in Hindi (`kavya_hi_conversational`).

## Run locally

1. Create a `.env` file in this folder with your Sarvam API key:
   ```
   SARVAM_API_KEY=your_key_here
   ```
2. Create a virtual environment and install the packages (using `uv`):
   ```powershell
   uv venv .venv --python 3.12
   uv pip install -r requirements.txt
   ```
3. Start the server:
   ```powershell
   .venv\Scripts\python.exe app.py
   ```
4. Open `http://127.0.0.1:5000` in your browser.
