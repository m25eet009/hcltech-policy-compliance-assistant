import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any

AUDIT_FILE = Path("logs/audit.jsonl")

def log_interaction(user_role: str, mode: str, question: str, retrieved_chunks: List[Dict[str, Any]], response: Dict[str, Any]) -> str:
    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
    event_id = str(uuid.uuid4())[:8]
    safe_chunks = [
        {
            "chunk_id": c["chunk_id"],
            "doc_title": c["metadata"].get("doc_title"),
            "version": c["metadata"].get("version"),
            "section": c["metadata"].get("section"),
            "score": c.get("score"),
            "excerpt": c["text"][:220] + ("..." if len(c["text"]) > 220 else ""),
        }
        for c in retrieved_chunks
    ]
    record = {
        "event_id": event_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_role": user_role,
        "mode": mode,
        "question": question,
        "retrieved_chunks": safe_chunks,
        "answer": response.get("answer"),
        "citations": response.get("citations", []),
        "abstained": response.get("abstained", False),
        "warnings": response.get("warnings", []),
        "feedback": None,
    }
    with AUDIT_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return event_id

def record_feedback(event_id: str, rating: str) -> bool:
    if not AUDIT_FILE.exists():
        return False
    lines = AUDIT_FILE.read_text(encoding="utf-8").splitlines()
    updated = False
    new_lines = []
    for line in lines:
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("event_id") == event_id:
            rec["feedback"] = rating
            updated = True
        new_lines.append(json.dumps(rec, ensure_ascii=False))
    if updated:
        AUDIT_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    return updated

def load_audit_logs(viewer_role: str = "Auditor") -> List[Dict[str, Any]]:
    if not AUDIT_FILE.exists():
        return []
    logs = []
    for line in AUDIT_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            if viewer_role == "Employee" and rec.get("user_role") != "Employee":
                continue
            logs.append(rec)
    return list(reversed(logs))
