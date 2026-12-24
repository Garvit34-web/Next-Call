# Next Call

A small web app built for a Sarvam hackathon. Later steps will turn short post-call notes into reminders of what to ask family next time.

Right now this is step 1: a page with one text box and one button that sends your text to the `sarvam-105b` model from the server and shows the reply.

## Setup

1. Create a `.env` file in this folder with your Sarvam API key:
   ```
   SARVAM_API_KEY=your_key_here
   ```
2. Install the Python packages in a virtual environment (using `uv`):
   ```powershell
   uv venv .venv --python 3.12
   uv pip install -r requirements.txt
   ```

## Run

```powershell
.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000` in your browser.
