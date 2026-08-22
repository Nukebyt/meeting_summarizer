"""FastAPI backend wiring together transcription, summarization, and storage.

Run with:
    ./venv/bin/uvicorn main:app --port 8001
"""

from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

import db
from summarize import summarize
from transcribe import SUPPORTED_EXTENSIONS, transcribe

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

WHISPER_MODEL_SIZE = "small"
OLLAMA_MODEL = "llama3.1:8b"

db.init_db()
app = FastAPI(title="Meeting Summarizer")


class ActionItem(BaseModel):
    task: str
    owner: str | None
    deadline: str | None


class MeetingSummary(BaseModel):
    id: int
    filename: str
    uploaded_at: str
    status: str


class MeetingDetail(MeetingSummary):
    transcript: str | None
    summary: str | None
    key_decisions: list[str]
    action_items: list[ActionItem]


@app.post("/upload", response_model=MeetingDetail)
def upload_meeting(file: UploadFile = File(...)):
    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    meeting_id = db.create_meeting(file.filename)
    saved_path = UPLOAD_DIR / f"{meeting_id}{ext}"
    with open(saved_path, "wb") as f:
        f.write(file.file.read())

    try:
        transcript = transcribe(str(saved_path), WHISPER_MODEL_SIZE)
        db.update_meeting(meeting_id, transcript=transcript)

        result = summarize(transcript, OLLAMA_MODEL)
        db.update_meeting(
            meeting_id,
            summary=result["summary"],
            key_decisions=result["key_decisions"],
            action_items=result["action_items"],
            status="done",
        )
    except Exception as e:
        db.update_meeting(meeting_id, status="failed")
        raise HTTPException(status_code=500, detail=f"Processing failed: {e}")

    return db.get_meeting(meeting_id)


@app.get("/meetings", response_model=list[MeetingSummary])
def list_meetings():
    return db.list_meetings()


@app.get("/meetings/{meeting_id}", response_model=MeetingDetail)
def get_meeting(meeting_id: int):
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@app.delete("/meetings/{meeting_id}", status_code=204)
def delete_meeting(meeting_id: int):
    if db.get_meeting(meeting_id) is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    db.delete_meeting(meeting_id)
    for f in UPLOAD_DIR.glob(f"{meeting_id}.*"):
        f.unlink(missing_ok=True)
