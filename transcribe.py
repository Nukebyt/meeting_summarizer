"""Standalone script: transcribe a local audio file using faster-whisper (runs locally, no API key).

Usage:
    python transcribe.py path/to/meeting.mp3
    python transcribe.py path/to/meeting.mp3 --output transcript.txt --model small
"""

import argparse
import os
import sys
from functools import lru_cache

from faster_whisper import WhisperModel

SUPPORTED_EXTENSIONS = {".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".wav", ".webm", ".ogg", ".flac"}
LARGE_FILE_WARNING_BYTES = 200 * 1024 * 1024  # local model has no hard limit, just a slowness warning
MODEL_SIZES = {"tiny", "base", "small", "medium", "large-v3"}


def validate_audio_file(path: str) -> None:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"No such file: {path}")

    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported format '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    size = os.path.getsize(path)
    if size > LARGE_FILE_WARNING_BYTES:
        print(
            f"Warning: file is {size / 1_000_000:.0f}MB — transcription may take a while on CPU.",
            file=sys.stderr,
        )


@lru_cache(maxsize=None)
def _get_model(model_size: str) -> WhisperModel:
    return WhisperModel(model_size, device="cpu", compute_type="int8")


def transcribe(audio_path: str, model_size: str) -> str:
    model = _get_model(model_size)
    segments, _info = model.transcribe(audio_path)
    return " ".join(segment.text.strip() for segment in segments)


def main() -> int:
    parser = argparse.ArgumentParser(description="Transcribe an audio file locally with faster-whisper.")
    parser.add_argument("audio_path", help="Path to a local audio file (mp3/wav/m4a/etc.)")
    parser.add_argument(
        "--output", "-o",
        help="Where to save the transcript (default: <audio_filename>.txt)",
    )
    parser.add_argument(
        "--model", "-m",
        default="base",
        choices=sorted(MODEL_SIZES),
        help="Whisper model size: tiny/base/small/medium/large-v3 (default: base). "
             "Bigger = more accurate but slower.",
    )
    args = parser.parse_args()

    try:
        validate_audio_file(args.audio_path)
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    output_path = args.output or os.path.splitext(args.audio_path)[0] + ".txt"

    print(f"Loading '{args.model}' model (first run downloads it, may take a minute)...")
    print(f"Transcribing {args.audio_path} ...")
    try:
        transcript = transcribe(args.audio_path, args.model)
    except Exception as e:
        print(f"Error: transcription failed: {e}", file=sys.stderr)
        return 1

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(transcript)

    print(f"Transcript saved to {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
