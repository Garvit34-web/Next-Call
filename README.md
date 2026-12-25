# Next Call

Next Call helps you remember what to ask family on your next call. After a call, record or type a short note, and it pulls out who you talked about, any real dates mentioned, open topics to follow up on, and short questions to ask next time.

Live link: https://next-call-bn9m.onrender.com/

> The free server goes to sleep when idle and takes about a minute to wake up on the first visit.

## What works

- **Voice or text notes:** Record up to 2 minutes in Hindi or Hinglish (split automatically into 25-second clips and transcribed in order), type up to 3,000 characters, or click **Try an example** to load a sample Hinglish note. You can edit the text before sending. If one clip fails, the text from the other clips is kept.
- **Follow-up reminders:** Shows **People**, **Dates** (only when a real date is in the note), and numbered **Questions** to ask next time.
- **Saved by person:** Reminders are saved separately under each person's name (or **Family** if no name is found) as tabs, with a **last note** timestamp. A new note updates only the people it mentions, and **Delete** removes only the selected person.
- **Open threads:** Unresolved topics are kept per person. On new notes, clearly answered topics can be moved to **Done** (never guessed), and each open topic has its own **Done** button with a collapsible done history.
- **Before you call:** Shows only the selected person's open topics in large text, with the **Listen** button.
- **Listen aloud:** Press **Listen** to hear the questions (or open topics in **Before you call** mode) read aloud in Hindi. If audio fails, the text stays on screen.
- **History and Settings:** **History** keeps the latest 50 past notes newest first with date, people, questions, and per-entry delete. **Settings** lets you pick read-aloud speed (**Slow**, **Normal**, **Fast**) and **Clear all data** with a confirm step.
- **Installable app (PWA):** Includes a manifest, icons, and a service worker that caches only static assets (never API replies).
- **Artwork:** Five paintings rotate behind the page on refresh, and each new reminder note saves one as its header image (shown again on refresh and in **History**).

## Privacy

- Reminders, open threads, history, and settings are saved only in your own browser (`localStorage`). There is no database and no login.
- Voice recordings, note text, and reminder text passed to **Listen** are sent from the server to Sarvam to be processed.
- The Sarvam API key stays on the server in `.env` (or Render environment variables) and is never sent to the browser.

## Sarvam products used

- **Saaras** (`saaras:v4`) — speech-to-text for Hindi and Hinglish voice clips (`hi-IN`, `codemix` mode) via `POST https://api.sarvam.ai/speech-to-text`.
- **Sarvam 105B** (`sarvam-105b`) — picks out people, real dates, open/closed threads, and short follow-up questions via `POST https://api.sarvam.ai/v2/chat/completions`.
- **Bulbul** (`bulbul:v4-flash`) — text-to-speech in Hindi (`hi-IN`, speaker `kavya_hi_conversational`) via `POST https://api.sarvam.ai/text-to-speech`.

## Setup and run locally

1. Clone this repository and open the folder in a terminal.
2. Create a `.env` file in the project folder with your Sarvam API key:
   ```
   SARVAM_API_KEY=your_key_here
   ```
3. Create a virtual environment and install dependencies (using `uv`):
   ```powershell
   uv venv .venv --python 3.12
   uv pip install -r requirements.txt
   ```
4. Start the server:
   ```powershell
   .venv\Scripts\python.exe app.py
   ```
5. Open `http://127.0.0.1:5000` in your browser.

## Deploy on Render

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn app:app`
- **Environment variable:** `SARVAM_API_KEY`

## What's next

- **Care organizer:** a calmer way to keep track of ongoing family care notes, appointments, and follow-ups alongside each person's reminders.
