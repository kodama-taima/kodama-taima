"""Demo application: the chained story (RF-12/13/15).

Telemetry detects a deviation -> photo evidence -> visual triage ->
cited sources via connector -> deterministic rule proposes -> human
approves -> system verifies. 100% synthetic, declared. The Ugliest
Sweater mode is presentation only; professional is the default.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .assignments import AssignmentBook
from .connectors import BoxConnector, DeepgramConnector, PineconeConnector
from .simulator import INJECTIONS, healthy, inject
from .supervisor import Supervisor
from .vision import triage

TS = "2026-12-28T18:00:00"
PHOTO_BY_DEVIATION = {
    "humidity_high": "white_powder_patches",
    "vpd_sustained": "clawed_leaf_tips",
}


@dataclass
class DemoApp:
    supervisor: Supervisor = field(default_factory=Supervisor)
    pinecone: PineconeConnector = field(default_factory=PineconeConnector)
    box: BoxConnector = field(default_factory=BoxConnector)
    deepgram: DeepgramConnector = field(default_factory=DeepgramConnector)
    book: AssignmentBook = field(default_factory=AssignmentBook)
    mode: str = "professional"  # sweater is opt-in, never default (P-73)
    synthetic: bool = True

    def __post_init__(self):
        self.book.assign("node-synthetic-1", "member-a", 1.0, "cycle-demo")
        self.book.assign("node-synthetic-2", "member-b", 1.0, "cycle-demo")

    # -- presentation only (RF-13) --------------------------------------
    def set_mode(self, mode: str) -> str:
        if mode not in ("professional", "sweater"):
            raise ValueError(mode)
        self.mode = mode
        return self.mode

    # -- chained story ---------------------------------------------------
    def inject_deviation(self, code: str) -> dict:
        if code not in INJECTIONS:
            raise ValueError(code)
        telemetry = inject(code)
        incidents = self.supervisor.ingest(telemetry)
        incident = incidents[0] if incidents else None
        photo = triage(PHOTO_BY_DEVIATION.get(code), photo_quality=0.85)
        explanation = self.pinecone.explain(code)
        evidence = self.box.store_evidence(
            f"evidence-{code}.json",
            f"synthetic evidence for {code}; incident "
            f"{incident.id if incident else 'none'}")
        voice = self.deepgram.speak(self.member_status("member-a"))
        return {
            "synthetic": True,
            "mode": self.mode,
            "deviation": code,
            "incident": None if incident is None else {
                "id": incident.id, "code": incident.code,
                "action": incident.action, "delicate": incident.delicate,
                "status": incident.status, "evidence": incident.evidence,
            },
            "photo_triage": photo,
            "explanation": explanation,
            "evidence_store": evidence,
            "voice": voice,
            "ledger_ok": self.supervisor.ledger.verify()[0],
        }

    def approve_and_verify(self, incident_id: int) -> dict:
        sup = self.supervisor
        sup.approve(incident_id, TS, "operator")
        sup.execute(incident_id, TS)
        # Verification reads fresh (synthetic) telemetry: back to healthy.
        recovered = healthy()
        ok = not sup.ingest(recovered)
        sup.verify(incident_id, TS, ok=ok)
        return {"incident": incident_id, "verified": ok,
                "ledger_ok": sup.ledger.verify()[0],
                "ledger_entries": len(sup.ledger.entries)}

    # -- experience (RF-15) ---------------------------------------------
    def member_status(self, user_id: str) -> str:
        mine = {a["node"] for a in self.book.member_view(user_id)}
        open_inc = [i for i in self.supervisor.incidents
                    if i.node_id in mine and i.status in ("open", "proposed")]
        if not open_inc:
            return "Todo bien. Tu planta esta tranquila."
        return ("Necesito tu ayuda con esto: detecte algo fuera de lo "
                "normal y ya tengo una propuesta lista para tu aprobacion.")

    def operator_board(self) -> dict:
        return {
            "mode": self.mode,
            "synthetic": True,
            "kill_switch": self.supervisor.kill_switch,
            "incidents": [
                {"id": i.id, "node": i.node_id, "code": i.code,
                 "status": i.status, "action": i.action}
                for i in self.supervisor.incidents
            ],
            "ledger_entries": len(self.supervisor.ledger.entries),
            "ledger_ok": self.supervisor.ledger.verify()[0],
            "assignments": self.book.operator_view(),
        }
