"""Visual triage by photo (RF-09).

Observations and differentials with declared uncertainty. Never a
definitive diagnosis, never a delicate action on its own.
"""
from __future__ import annotations

DIFFERENTIALS = {
    "yellowing_lower_leaves": [
        ("nitrogen deficiency", 0.45),
        ("overwatering / root stress", 0.30),
        ("natural senescence", 0.25),
    ],
    "white_powder_patches": [
        ("powdery mildew", 0.55),
        ("mineral residue", 0.25),
        ("light bleaching", 0.20),
    ],
    "clawed_leaf_tips": [
        ("nitrogen excess", 0.40),
        ("heat / VPD stress", 0.35),
        ("overwatering", 0.25),
    ],
}


def triage(symptom: str | None, photo_quality: float,
           sensor_conflict: bool = False) -> dict:
    """photo_quality 0..1. Returns triage, never a verdict (P-60..P-63)."""
    if symptom not in DIFFERENTIALS or photo_quality < 0.4:
        return {
            "observations": ["image does not support a reliable reading"],
            "differentials": [],
            "uncertainty": "high",
            "needs_better_photo": True,
            "requires_human_confirmation": True,
            "definitive_diagnosis": False,
            "delicate_action_allowed": False,
        }
    uncertainty = "low" if photo_quality >= 0.8 else "medium"
    result = {
        "observations": [f"visible symptom pattern: {symptom}"],
        "differentials": [
            {"candidate": name, "likelihood": p}
            for name, p in DIFFERENTIALS[symptom]
        ],
        "uncertainty": uncertainty,
        "needs_better_photo": False,
        "requires_human_confirmation": True,
        "definitive_diagnosis": False,
        "delicate_action_allowed": False,
    }
    if sensor_conflict:
        # Declare the conflict; do not act on the photo alone (P-62).
        result["sensor_conflict"] = True
        result["uncertainty"] = "high"
        result["observations"].append(
            "photo contradicts sensor readings; conflict declared")
    return result
