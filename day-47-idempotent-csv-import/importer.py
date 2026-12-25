"""Idempotent CSV importer with schema validation and quarantine.

Re-running an import must never double-apply rows: every accepted row is
keyed by a SHA-256 of its canonical content in a JSON state file, and the
state file is replaced atomically (write temp + os.replace) so a crash
mid-import cannot leave a torn ledger. Rows that fail validation are not
silently dropped; they land in a quarantine report with the reason.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
REQUIRED = ("external_id", "name", "email", "amount")


@dataclass
class Report:
    accepted: int = 0
    duplicates: int = 0
    quarantined: list[dict] = field(default_factory=list)

    def summary(self) -> str:
        return (f"accepted={self.accepted} duplicates={self.duplicates} "
                f"quarantined={len(self.quarantined)}")


def row_key(row: dict) -> str:
    canonical = "\x1f".join((row.get(k) or "").strip() for k in REQUIRED)
    return hashlib.sha256(canonical.encode()).hexdigest()


def validate(row: dict) -> str | None:
    for key in REQUIRED:
        if not (row.get(key) or "").strip():
            return f"missing {key}"
    if not EMAIL_RE.match(row["email"].strip()):
        return "invalid email"
    try:
        amount = float(row["amount"])
    except ValueError:
        return "amount is not a number"
    if amount < 0:
        return "amount is negative"
    return None


def load_state(path: Path) -> set[str]:
    if not path.exists():
        return set()
    data = json.loads(path.read_text())
    if not isinstance(data, list):
        raise ValueError(f"corrupt state file: {path}")
    return set(data)


def save_state(path: Path, keys: set[str]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(sorted(keys), indent=1))
    os.replace(tmp, path)  # atomic on POSIX and Windows


def import_csv(csv_path: Path, state_path: Path) -> Report:
    seen = load_state(state_path)
    report = Report()
    with csv_path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [k for k in REQUIRED if k not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"CSV missing columns: {', '.join(missing)}")
        for line_no, row in enumerate(reader, start=2):
            reason = validate(row)
            if reason:
                report.quarantined.append({"line": line_no, "reason": reason})
                continue
            key = row_key(row)
            if key in seen:
                report.duplicates += 1
                continue
            seen.add(key)
            report.accepted += 1
    save_state(state_path, seen)
    return report


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: importer.py <file.csv> <state.json>", file=sys.stderr)
        raise SystemExit(2)
    result = import_csv(Path(sys.argv[1]), Path(sys.argv[2]))
    print(result.summary())
    for item in result.quarantined:
        print(f"  quarantine line {item['line']}: {item['reason']}")
