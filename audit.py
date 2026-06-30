import json
from datetime import datetime, timezone

AUDIT_LOG_PATH = "audit_log.jsonl"


def get_log() -> str:
    try:
        with open(AUDIT_LOG_PATH) as f:
            entries = [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        entries = []
    return json.dumps({"entries": entries}, indent=2)


def get_current_status(content_id: str) -> str | None:
    """Return the latest status for a content_id by scanning all events."""
    status = None
    try:
        with open(AUDIT_LOG_PATH) as f:
            for line in f:
                if line.strip():
                    entry = json.loads(line)
                    if entry.get("content_id") == content_id:
                        status = entry.get("status", status)
    except FileNotFoundError:
        pass
    return status


def find_entry(content_id: str) -> dict | None:
    try:
        with open(AUDIT_LOG_PATH) as f:
            for line in f:
                if line.strip():
                    entry = json.loads(line)
                    if entry.get("content_id") == content_id and entry.get("event") == "classified":
                        return entry
    except FileNotFoundError:
        pass
    return None


def write_appeal_entry(
    appeal_id: str,
    content_id: str,
    creator_reasoning: str,
    notes: str | None,
    original_label: str,
) -> None:
    entry = {
        "event": "appeal",
        "appeal_id": appeal_id,
        "content_id": content_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "creator_reasoning": creator_reasoning,
        "notes": notes,
        "original_label": original_label,
        "status": "under_review",
    }
    with open(AUDIT_LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")


def write_audit_entry(
    content_id: str,
    creator_id: str | None,
    label: str,
    confidence: float,
    llm_score: float,
    style_score: float,
    status: str,
) -> None:
    entry = {
        "event": "classified",
        "content_id": content_id,
        "creator_id": creator_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "attribution": label,
        "signals": {
            "llm_score": llm_score,
            "style_score": style_score,
        },
        "confidence": confidence,
        "status": status,
    }
    with open(AUDIT_LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")
