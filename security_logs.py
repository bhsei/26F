import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path


def write_security_event(directory, event, actor_id=None,
                         request_id=None, outcome="success", now=None):
    now = now or datetime.now(timezone.utc)
    now = now.astimezone(timezone.utc)

    for value in (event, outcome):
        if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,64}", value):
            raise ValueError("Invalid security event label.")

    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)

    filename = root / f"security-{now.date().isoformat()}.log"

    record = {
        "timestamp": now.isoformat(),
        "event": event,
        "actor_id": actor_id if type(actor_id) is int else None,
        "request_id": request_id if type(request_id) is int else None,
        "outcome": outcome,
    }

    with filename.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record) + "\n")


def cleanup_security_logs(directory, *, apply=False, now=None):
    now = now or datetime.now(timezone.utc)
    cutoff = now.astimezone(timezone.utc).date() - timedelta(days=90)
    root = Path(directory)

    if not root.exists():
        return 0

    expired = []

    for file in root.iterdir():
        if file.is_symlink() or not file.is_file():
            continue

        match = re.fullmatch(r"security-(\d{4}-\d{2}-\d{2})\.log", file.name)

        if not match:
            continue

        try:
            day = datetime.strptime(match.group(1), "%Y-%m-%d").date()
        except ValueError:
            continue

        if day < cutoff:
            expired.append(file)

    if apply:
        for file in expired:
            file.unlink()

    return len(expired)
