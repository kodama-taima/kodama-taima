"""Cited knowledge layer (RF-08, RNF-08).

Explanations carry source, date and confidence — or the agent abstains.
Sources without provenance never enter the index. Duplicates are removed
by content hash, so copies never count as independent corroboration.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


@dataclass
class Source:
    id: str
    title: str
    text: str
    provenance: str
    date: str
    confidence: float
    topics: tuple
    stance: str = "supports"  # supports | opposes (for conflict surfacing)

    @property
    def content_hash(self) -> str:
        normalized = " ".join(self.text.lower().split())
        return hashlib.sha512(normalized.encode()).hexdigest()

    def citation(self) -> dict:
        return {"source": self.title, "provenance": self.provenance,
                "date": self.date, "confidence": self.confidence}


def synthetic_corpus() -> list[Source]:
    """100% synthetic demo sources, declared as such (RNF-06)."""
    prov = "synthetic demo corpus v1 (declared synthetic)"
    return [
        Source("syn-humidity", "Synthetic note: late-flower humidity",
               "Sustained high relative humidity in late flowering raises "
               "botrytis risk; keep 40-50% RH and strong extraction.",
               prov, "2026-12-28", 0.8, ("humidity_high", "botrytis")),
        Source("syn-extractor", "Synthetic note: extractor failure",
               "An extractor scheduled on but drawing zero watts has failed "
               "or lost power; check plug, fuse and motor before restarting.",
               prov, "2026-12-28", 0.85, ("extractor_dead",)),
        Source("syn-filter", "Synthetic note: clogged carbon filter",
               "Extractor consumption well above nominal suggests a clogged "
               "carbon filter or blocked duct; inspect before raising speed.",
               prov, "2026-12-28", 0.75, ("anomalous_consumption",)),
        Source("syn-lamp", "Synthetic note: lamp did not start",
               "A lamp scheduled on with zero consumption did not strike; "
               "verify timer, plug mapping and driver in that order.",
               prov, "2026-12-28", 0.85, ("lamp_dead",)),
        Source("syn-sensor", "Synthetic note: stale sensor",
               "When sensor readings go stale, freeze automation and alert; "
               "never decide on data whose age is unknown.",
               prov, "2026-12-28", 0.9, ("sensor_stale",)),
        Source("syn-vpd", "Synthetic note: sustained VPD out of range",
               "VPD outside the stage range for a sustained period stresses "
               "transpiration; adjust temperature or humidity gradually.",
               prov, "2026-12-28", 0.8, ("vpd_sustained",)),
        Source("syn-irrigation", "Synthetic note: assisted irrigation",
               "Manual-assisted irrigation with reminders and verification "
               "is the default; automation is opt-in per node with limits.",
               prov, "2026-12-28", 0.8, ("irrigation",)),
    ]


@dataclass
class KnowledgeBase:
    sources: list = field(default_factory=list)
    _hashes: set = field(default_factory=set)

    def add(self, source: Source) -> bool:
        """False when rejected: no provenance (P-53) or duplicate (P-54)."""
        if not source.provenance or not source.date:
            return False
        if source.content_hash in self._hashes:
            return False
        self._hashes.add(source.content_hash)
        self.sources.append(source)
        return True

    @classmethod
    def synthetic(cls) -> "KnowledgeBase":
        kb = cls()
        for s in synthetic_corpus():
            kb.add(s)
        return kb

    def search(self, topic: str) -> list[Source]:
        return [s for s in self.sources if topic in s.topics]

    def explain(self, topic: str) -> dict:
        """Cited answer, declared conflict, or declared abstention."""
        hits = self.search(topic)
        if not hits:
            return {"abstained": True, "topic": topic,
                    "reason": "no source backs an answer; abstaining",
                    "citations": []}
        stances = {s.stance for s in hits}
        citations = [s.citation() for s in hits]
        if len(stances) > 1:
            return {"abstained": False, "conflict": True, "topic": topic,
                    "answer": "Sources disagree; showing the conflict "
                              "instead of choosing silently.",
                    "citations": citations}
        return {"abstained": False, "conflict": False, "topic": topic,
                "answer": hits[0].text, "citations": citations}
