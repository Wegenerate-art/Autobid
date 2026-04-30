import json
import os
from datetime import datetime, timezone
from pathlib import Path


REPAIR_PACKET_DIR = Path(os.getenv("REPAIR_PACKET_DIR", "/data/repair-packets"))


def write_repair_packet(component: str, error: str, context: dict | None = None) -> str:
    REPAIR_PACKET_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = REPAIR_PACKET_DIR / f"{timestamp}-{component}.json"
    packet = {
        "component": component,
        "error": error,
        "context": context or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
        "instruction": "Review this packet, reproduce locally, add tests, and open a human-reviewed PR.",
    }
    path.write_text(json.dumps(packet, indent=2), encoding="utf-8")
    return str(path)
