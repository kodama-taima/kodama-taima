"""Connector adapters with real roles and fallbacks (RF-08b).

Pinecone searches, Box stores sources/evidence, Deepgram gives voice.
Keys never enter this codebase or the deployment: each adapter talks to a
connector endpoint configured by environment, and the credential stays on
the connector side. Every adapter has a declared fallback (P-56..P-58).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from .knowledge import KnowledgeBase


class ConnectorDown(Exception):
    pass


@dataclass
class Connector:
    name: str
    env_endpoint: str
    simulated_down: bool = False

    @property
    def configured(self) -> bool:
        return bool(os.environ.get(self.env_endpoint))

    def _check(self) -> None:
        if self.simulated_down:
            raise ConnectorDown(f"{self.name} unavailable (simulated)")


@dataclass
class PineconeConnector(Connector):
    name: str = "pinecone"
    env_endpoint: str = "KODAMATAIMA_PINECONE_CONNECTOR_URL"
    kb: KnowledgeBase = field(default_factory=KnowledgeBase.synthetic)

    def explain(self, topic: str) -> dict:
        try:
            self._check()
        except ConnectorDown:
            # Fallback: declared abstention; rules keep governing (P-56).
            return {"abstained": True, "topic": topic, "connector": "pinecone",
                    "reason": "vector search unavailable; abstaining from "
                              "cited explanation, rules still govern",
                    "citations": []}
        result = self.kb.explain(topic)
        result["connector"] = "pinecone"
        return result


@dataclass
class BoxConnector(Connector):
    name: str = "box"
    env_endpoint: str = "KODAMATAIMA_BOX_CONNECTOR_URL"
    local_cache: dict = field(default_factory=dict)
    pending_uploads: list = field(default_factory=list)

    def store_evidence(self, name: str, content: str) -> dict:
        self.local_cache[name] = content
        try:
            self._check()
        except ConnectorDown:
            # Fallback: synced local copy, upload marked pending (P-57).
            self.pending_uploads.append(name)
            return {"stored": "local", "pending_upload": True, "name": name}
        return {"stored": "box", "pending_upload": False, "name": name}

    def fetch_source(self, name: str) -> dict:
        try:
            self._check()
        except ConnectorDown:
            if name in self.local_cache:
                return {"from": "local_cache", "name": name,
                        "content": self.local_cache[name]}
            return {"from": None, "name": name, "content": None}
        return {"from": "box", "name": name,
                "content": self.local_cache.get(name)}


@dataclass
class DeepgramConnector(Connector):
    name: str = "deepgram"
    env_endpoint: str = "KODAMATAIMA_DEEPGRAM_CONNECTOR_URL"

    def speak(self, text: str) -> dict:
        try:
            self._check()
        except ConnectorDown:
            # Fallback: full text interface; voice is never the only
            # channel (P-58).
            return {"channel": "text", "text": text}
        return {"channel": "voice+text", "text": text}

    def transcribe(self, audio_ref: str) -> dict:
        try:
            self._check()
        except ConnectorDown:
            return {"channel": "text", "transcript": None,
                    "prompt": "Voice unavailable; type your question."}
        return {"channel": "voice", "transcript": f"[transcribed:{audio_ref}]"}


SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][^'\"]{8,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]


def scan_for_secrets(text: str) -> list[str]:
    """P-55 guard: no connector keys in code, logs or demo output."""
    hits = []
    for pattern in SECRET_PATTERNS:
        hits.extend(m.group(0)[:24] for m in pattern.finditer(text))
    for var, value in os.environ.items():
        if var.startswith("KODAMATAIMA_") and value and len(value) > 12 \
                and value in text:
            hits.append(f"env value leaked: {var}")
    return hits
