"""Multi-user assignment book (RF-14, RNF-01).

Each member sees only their own node and share. Cross-user assignments
are configurable and blockable by rule, without reprogramming.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Assignment:
    node_id: str
    user_id: str
    fraction: float
    cycle: str
    from_user_id: str | None = None


@dataclass
class AssignmentBook:
    allow_cross_user: bool = False
    assignments: list = field(default_factory=list)
    audit: list = field(default_factory=list)

    def assign(self, node_id: str, user_id: str, fraction: float,
               cycle: str, from_user_id: str | None = None) -> Assignment:
        if not 0.0 < fraction <= 1.0:
            raise ValueError("fraction out of range")
        if from_user_id and from_user_id != user_id \
                and not self.allow_cross_user:
            raise PermissionError(
                "cross-user assignments blocked by configuration")
        entry = Assignment(node_id, user_id, fraction, cycle, from_user_id)
        self.assignments.append(entry)
        self.audit.append({
            "node": node_id, "user": user_id, "fraction": fraction,
            "cycle": cycle, "from_user": from_user_id,
        })
        return entry

    def member_view(self, user_id: str) -> list[dict]:
        """Only this member's assignments. No cross-member data (P-80)."""
        return [
            {"node": a.node_id, "fraction": a.fraction, "cycle": a.cycle}
            for a in self.assignments if a.user_id == user_id
        ]

    def operator_view(self) -> list[dict]:
        return list(self.audit)
