"""SHA-512 hash-chained evidence ledger (RF-11).

Tampering, deletion or reordering breaks verification and is detected.
The ledger detects manipulation; it does not physically prevent it.
"""
from __future__ import annotations

import hashlib
import json


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


class Ledger:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def append(self, ts: str, kind: str, payload: dict) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        entry = {
            "seq": len(self.entries) + 1,
            "ts": ts,
            "kind": kind,
            "payload": payload,
            "prev": prev,
        }
        entry["hash"] = hashlib.sha512(_canonical(entry)).hexdigest()
        self.entries.append(entry)
        return entry

    def verify(self) -> tuple[bool, int | None]:
        """Return (ok, first_broken_seq)."""
        prev = "GENESIS"
        for expected_seq, entry in enumerate(self.entries, start=1):
            if entry.get("seq") != expected_seq or entry.get("prev") != prev:
                return False, expected_seq
            body = {k: entry[k] for k in ("seq", "ts", "kind", "payload", "prev")}
            if hashlib.sha512(_canonical(body)).hexdigest() != entry.get("hash"):
                return False, expected_seq
            prev = entry["hash"]
        return True, None
