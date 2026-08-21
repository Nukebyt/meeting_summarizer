# Meeting Summarizer

Turn a meeting recording into a transcript, a summary, and a list of concrete action items — fully offline, no API keys, no billing.

![Meeting Summarizer app](output.png)

## Problem

Meeting recordings pile up and nobody has time to re-listen to them for the two or three concrete follow-ups buried inside. This tool takes a local audio file and produces:

- A full text transcript
- A short summary of what was discussed
- The key decisions that were actually made
- A list of action items, each with an owner and deadline when the transcript states one

Everything runs on your own machine — no OpenAI/Anthropic API keys, no cloud billing, no audio ever leaves your computer.

## Architecture

```
┌──────────────┐      ┌─────────────┐      ┌──────────────────┐      ┌────────────┐
│  Streamlit   │ HTTP │   FastAPI   │      │  faster-whisper   │      │   Ollama   │
│  app.py      │ ───► │   main.py   │ ───► │  (ASR, in-process) │      │ (LLM, HTTP │
│  (frontend)  │      │  (backend)  │      └──────────────────┘      │  localhost)│
└──────────────┘      │             │ ─────────────────────────────► └────────────┘
                       │             │
                       │             │ ───► SQLite (meetings.db)
                       └─────────────┘
```

- **Frontend — `app.py` (Streamlit):** file upload, a Process button, and a results view (summary, key decisions, action items table, collapsible transcript). Talks to the backend only over HTTP — no direct DB or model access.
- **Backend — `main.py` (FastAPI):** exposes `POST /upload`, `GET /meetings`, `GET /meetings/{id}`. On upload, it saves the file, runs transcription, runs summarization, and persists the result — marking the record `failed` if any step throws.
- **ASR — `transcribe.py` (faster-whisper):** runs the Whisper speech-to-text model directly in-process on CPU. The loaded model is cached (`lru_cache`) so repeated requests don't reload weights from disk each time.
- **Summarization — `summarize.py` (Ollama):** sends the transcript to a local LLM (`llama3.1:8b`) running as a background service on `localhost:11434`, using Ollama's JSON-schema-constrained output so the model returns strictly-shaped JSON rather than free text you'd have to parse by hand.
- **Storage — `db.py` (SQLite):** one `meetings` table (id, filename, upload timestamp, transcript, summary, key_decisions, action_items, status). `status` moves through `processing → done` (or `failed`).

Each of `transcribe.py` and `summarize.py` also works as a standalone CLI script — useful for testing a single file without spinning up the whole stack.

## Setup

### 1. Prerequisites
- Python 3.10+
- [Ollama](https://ollama.com) installed and running (`ollama serve`), with a model pulled:
  ```
  ollama pull llama3.1:8b
  ```
- `ffmpeg` on your PATH (used by faster-whisper to decode audio)

### 2. Install
```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

### 3. Run
Two servers, in separate terminals:
```bash
# Terminal 1 — backend
./venv/bin/uvicorn main:app --port 8000

# Terminal 2 — frontend
./venv/bin/streamlit run app.py
```
Open **http://localhost:8501** in your browser.

No environment variables or API keys are required — everything (ASR and LLM) runs locally.

## Standalone scripts

Each pipeline stage also runs on its own, without the API or UI:

```bash
# Transcribe a single file
./venv/bin/python transcribe.py path/to/meeting.m4a --model small

# Summarize an existing transcript
./venv/bin/python summarize.py path/to/transcript.txt
```

## Sample output

Given a transcript like:

> "John will fix the login bug by Thursday. Sarah agreed to send the invite emails by Friday. We decided to expand the beta to 200 users."

The summarizer returns:

```json
{
  "summary": "The meeting discussed the launch, and the team made progress on the login bug and invite emails. The beta will expand to 200 users.",
  "key_decisions": [
    "Expand beta to 200 users"
  ],
  "action_items": [
    { "task": "Fix login bug", "owner": "John", "deadline": "Thursday" },
    { "task": "Send invite emails", "owner": "Sarah", "deadline": "Friday" }
  ]
}
```

## Known limitations

- CPU-only inference: transcription and summarization are noticeably slower than cloud APIs, especially on longer recordings.
- `/upload` processes synchronously — the request blocks until transcription + summarization finish (can be a minute or more).
- Local LLMs are weaker than GPT-4o/Claude at following instructions precisely; the summarization prompt was iterated on to keep JSON output reliable, but quality varies more than a hosted API.
