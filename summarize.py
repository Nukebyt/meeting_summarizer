"""Standalone script: summarize a meeting transcript using a local LLM via Ollama.

Requires Ollama running locally (ollama serve) with a model pulled, e.g.:
    ollama pull llama3.1:8b

Usage:
    python summarize.py path/to/transcript.txt
    python summarize.py path/to/transcript.txt --output summary.json --model llama3.1:8b
"""

import argparse
import json
import sys

import requests

OLLAMA_URL = "http://localhost:11434/api/generate"

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "key_decisions": {"type": "array", "items": {"type": "string"}},
        "action_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "task": {"type": "string"},
                    "owner": {"type": ["string", "null"]},
                    "deadline": {"type": ["string", "null"]},
                },
                "required": ["task", "owner", "deadline"],
            },
        },
    },
    "required": ["summary", "key_decisions", "action_items"],
}

PROMPT_TEMPLATE = """You are analyzing a meeting transcript. Extract a structured summary.

Rules:
- "summary": 2-4 sentences covering what the meeting was about and its outcome.
- "key_decisions": concrete decisions that were made. Skip this if nothing was actually decided.
- "action_items": concrete, specific tasks someone needs to do. Each task should be
  actionable (not a vague topic like "discuss budget" but a real task like "send the
  Q3 budget draft to finance"). Set "owner" to the person's name if the transcript
  names who is responsible, otherwise null. Set "deadline" to the stated date/timeframe
  if mentioned, otherwise null. Do not invent an owner or deadline that isn't in the text.

Transcript:
---
{transcript}
---
"""


def _clean_nullish(value):
    if isinstance(value, str) and value.strip().lower() in ("null", "none", "n/a", ""):
        return None
    return value


def summarize(transcript: str, model: str) -> dict:
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": model,
            "prompt": PROMPT_TEMPLATE.format(transcript=transcript),
            "format": RESPONSE_SCHEMA,
            "stream": False,
            "options": {"num_gpu": 0},
        },
        timeout=300,
    )
    response.raise_for_status()
    raw_output = response.json()["response"]
    if not raw_output.strip():
        raise RuntimeError(
            "Ollama returned an empty response — the model likely crashed or ran out of "
            "memory mid-generation. Check `journalctl -u ollama` for the underlying error."
        )
    result = json.loads(raw_output)

    for item in result.get("action_items", []):
        item["owner"] = _clean_nullish(item.get("owner"))
        item["deadline"] = _clean_nullish(item.get("deadline"))

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize a meeting transcript with a local LLM.")
    parser.add_argument("transcript_path", help="Path to a transcript text file")
    parser.add_argument(
        "--output", "-o",
        help="Where to save the summary JSON (default: <transcript_filename>_summary.json)",
    )
    parser.add_argument(
        "--model", "-m",
        default="llama3.1:8b",
        help="Ollama model to use (default: llama3.1:8b). Must already be pulled.",
    )
    args = parser.parse_args()

    try:
        with open(args.transcript_path, "r", encoding="utf-8") as f:
            transcript = f.read().strip()
    except FileNotFoundError:
        print(f"Error: No such file: {args.transcript_path}", file=sys.stderr)
        return 1

    if not transcript:
        print("Error: transcript file is empty.", file=sys.stderr)
        return 1

    output_path = args.output or args.transcript_path.rsplit(".", 1)[0] + "_summary.json"

    print(f"Summarizing with {args.model} (this can take a minute on CPU)...")
    try:
        result = summarize(transcript, args.model)
    except requests.exceptions.ConnectionError:
        print("Error: Could not reach Ollama at localhost:11434. Is 'ollama serve' running?", file=sys.stderr)
        return 1
    except requests.exceptions.Timeout:
        print("Error: Ollama took too long to respond (timeout).", file=sys.stderr)
        return 1
    except requests.exceptions.HTTPError as e:
        print(f"Error: Ollama returned an error: {e}", file=sys.stderr)
        return 1
    except json.JSONDecodeError:
        print("Error: Model did not return valid JSON. Try again or use a larger model.", file=sys.stderr)
        return 1

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print(f"Summary saved to {output_path}\n")
    print("Summary:", result["summary"])
    print("\nKey decisions:")
    for decision in result["key_decisions"]:
        print(f"  - {decision}")
    print("\nAction items:")
    for item in result["action_items"]:
        owner = item["owner"] or "unassigned"
        deadline = item["deadline"] or "no deadline"
        print(f"  - {item['task']} (owner: {owner}, deadline: {deadline})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
