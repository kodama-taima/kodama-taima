"""Supervisor: incidents, proposals, human approval, kill switch (RF-07/10).

Delicate actions execute only after recorded human approval. With the
kill switch active, approval is impossible and governed outputs are cut.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .ledger import Ledger
from .node import Deviation, Telemetry, detect_deviations
from .rules import RuleSet, safe_state_at

# Deterministic proposal per deviation code. Unknown -> no action (P-16).
PROPOSALS = {
    "humidity_high": ("increase_extraction", False),
    "extractor_dead": ("restart_extractor_plug", True),
    "lamp_dead": ("restart_lamp_plug", True),
    "sensor_stale": ("freeze_automation_and_alert", False),
    "anomalous_consumption": ("inspect_filter_and_plug", True),
    "vpd_sustained": ("adjust_climate_setpoints", True),
    "unknown": (None, True),
}


@dataclass
class Incident:
    id: int
    node_id: str
    code: str
    evidence: dict
    action: str | None
    delicate: bool
    status: str = "open"  # open|proposed|approved|rejected|executed|verified


@dataclass
class Supervisor:
    rules: RuleSet = field(default_factory=RuleSet)
    ledger: Ledger = field(default_factory=Ledger)
    incidents: list = field(default_factory=list)
    kill_switch: bool = False
    governed_outputs_on: bool = True
    irrigation_auto: dict = field(default_factory=dict)  # node_id -> bool

    # -- detection ------------------------------------------------------
    def ingest(self, t: Telemetry) -> list[Incident]:
        """Open one incident per (node, code); never duplicate open ones."""
        opened = []
        for dev in detect_deviations(t, self.rules):
            if any(i.node_id == dev.node_id and i.code == dev.code
                   and i.status in ("open", "proposed", "approved")
                   for i in self.incidents):
                continue
            action, delicate = PROPOSALS[dev.code]
            inc = Incident(len(self.incidents) + 1, dev.node_id, dev.code,
                           dev.evidence, action, delicate,
                           "proposed" if action else "open")
            self.incidents.append(inc)
            self.ledger.append(t.ts, "deviation", {
                "incident": inc.id, "node": dev.node_id, "code": dev.code,
                "evidence": dev.evidence, "rules_version": self.rules.version,
            })
            if action:
                self.ledger.append(t.ts, "proposal", {
                    "incident": inc.id, "action": action, "delicate": delicate,
                })
            opened.append(inc)
        return opened

    def _get(self, incident_id: int) -> Incident:
        return self.incidents[incident_id - 1]

    # -- human gate -----------------------------------------------------
    def approve(self, incident_id: int, ts: str, human: str) -> Incident:
        if self.kill_switch:
            raise RuntimeError("kill switch active: approval impossible")
        inc = self._get(incident_id)
        if inc.status != "proposed" or inc.action is None:
            raise RuntimeError(f"incident {incident_id} is not awaiting approval")
        inc.status = "approved"
        self.ledger.append(ts, "approval",
                           {"incident": inc.id, "by": human})
        return inc

    def reject(self, incident_id: int, ts: str, human: str) -> Incident:
        inc = self._get(incident_id)
        inc.status = "rejected"
        self.ledger.append(ts, "rejection",
                           {"incident": inc.id, "by": human})
        return inc

    def execute(self, incident_id: int, ts: str) -> Incident:
        inc = self._get(incident_id)
        if self.kill_switch:
            raise RuntimeError("kill switch active: execution blocked")
        if inc.delicate and inc.status != "approved":
            raise RuntimeError("delicate action without recorded approval")
        if inc.action is None:
            raise RuntimeError("no action proposed for this incident")
        inc.status = "executed"
        self.ledger.append(ts, "execution",
                           {"incident": inc.id, "action": inc.action})
        return inc

    def verify(self, incident_id: int, ts: str, ok: bool) -> Incident:
        inc = self._get(incident_id)
        if inc.status != "executed":
            raise RuntimeError("only executed incidents can be verified")
        inc.status = "verified" if ok else "open"
        self.ledger.append(ts, "verification",
                           {"incident": inc.id, "ok": ok})
        return inc

    # -- kill switch ----------------------------------------------------
    def activate_kill_switch(self, ts: str, human: str) -> None:
        self.kill_switch = True
        self.governed_outputs_on = False
        self.ledger.append(ts, "kill_switch_on", {"by": human})

    def deactivate_kill_switch(self, ts: str, human: str, hour: int) -> dict:
        """Human-only reactivation; outputs return to schedule (P-25)."""
        if not human:
            raise RuntimeError("reactivation requires a human")
        self.kill_switch = False
        self.governed_outputs_on = True
        state = safe_state_at(hour, self.rules)
        self.ledger.append(ts, "kill_switch_off",
                           {"by": human, "restored_state": state})
        return state

    # -- irrigation: manual-assisted by default (RF-06, P-59) -----------
    def irrigation_mode(self, node_id: str) -> str:
        return "automatic" if self.irrigation_auto.get(node_id) else "manual_assisted"

    def enable_auto_irrigation(self, node_id: str, ts: str, human: str) -> None:
        self.irrigation_auto[node_id] = True
        self.ledger.append(ts, "irrigation_auto_enabled",
                           {"node": node_id, "by": human})

    def irrigation_event(self, node_id: str, ml: int, leak: bool) -> dict:
        if leak:
            return {"allowed": False, "reason": "leak_sensor_cutoff"}
        if ml > self.rules.irrigation_max_ml:
            return {"allowed": False, "reason": "volume_limit",
                    "max_ml": self.rules.irrigation_max_ml}
        if self.irrigation_mode(node_id) != "automatic":
            return {"allowed": False, "reason": "manual_assisted_default"}
        return {"allowed": True, "ml": ml}


@dataclass
class EdgeNode:
    """Offline-capable edge simulation (RF-03/04, P-40..P-43)."""

    node_id: str
    rules: RuleSet = field(default_factory=RuleSet)
    online: bool = True
    queue: list = field(default_factory=list)
    synced_ids: set = field(default_factory=set)

    def schedule_state(self, hour: int) -> dict:
        # Local rules run with or without internet / central agent.
        return safe_state_at(hour, self.rules)

    def record(self, record_id: str, payload: dict) -> None:
        self.queue.append({"id": record_id, "payload": payload})

    def sync(self) -> list:
        """Reconnect sync without duplicates or loss (P-42)."""
        if not self.online:
            return []
        sent = [r for r in self.queue if r["id"] not in self.synced_ids]
        self.synced_ids.update(r["id"] for r in sent)
        self.queue = []
        return sent

    def delicate_approval_allowed(self) -> bool:
        # No blind approval during an outage (P-43).
        return self.online
