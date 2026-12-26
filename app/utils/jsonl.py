"""Spill-to-disk helpers.

Temporal records every activity input/output in workflow history and enforces a
payload size limit, so ingestion stages pass *file paths* between each other and
keep the bulky content in jsonl files on disk (the "claim-check" pattern).
"""
import json
from pathlib import Path
from typing import Any


def staging_dir(upload_path: Path) -> Path:
    """Return (creating if needed) the staging dir next to an uploaded file."""
    directory = upload_path.parent / "staging"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def spill_path(upload_path: Path, filename: str, stage: str) -> Path:
    """Build the jsonl path for a given processing stage (parsed, chunks, ...)."""
    stem = Path(filename).stem
    return staging_dir(upload_path) / f"{stem}.{stage}.jsonl"


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> int:
    """Write records as one JSON object per line. Returns the count written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    return count


def read_jsonl_batch(path: Path, offset: int, limit: int) -> list[dict[str, Any]]:
    """Read up to `limit` records starting at line `offset` (0-indexed)."""
    if limit <= 0:
        return []
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle):
            if line_number < offset:
                continue
            if len(records) >= limit:
                break
            text = line.strip()
            if text:
                records.append(json.loads(text))
    return records


def count_jsonl_lines(path: Path) -> int:
    """Count non-empty lines in a jsonl file."""
    with path.open(encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())
