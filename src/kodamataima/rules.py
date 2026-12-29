"""Deterministic rule engine. Rules decide; language models only explain."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace


def vpd_kpa(temp_c: float, rh_percent: float) -> float:
    """Air vapour-pressure deficit in kPa (Tetens saturation formula)."""
    if not 0.0 <= rh_percent <= 100.0:
        raise ValueError("rh_percent out of range")
    svp = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    return round(svp * (1.0 - rh_percent / 100.0), 4)


@dataclass(frozen=True)
class StageRange:
    temp_min: float
    temp_max: float
    rh_min: float
    rh_max: float
    vpd_min: float
    vpd_max: float


DEFAULT_STAGES = {
    "vegetative": StageRange(22.0, 28.0, 50.0, 70.0, 0.8, 1.2),
    "flowering": StageRange(20.0, 26.0, 45.0, 60.0, 1.0, 1.5),
    # Late flowering: low humidity against botrytis (spec RF-06).
    "late_flowering": StageRange(18.0, 24.0, 40.0, 50.0, 1.2, 1.6),
}


@dataclass(frozen=True)
class RuleSet:
    """Versioned thresholds. Changing one creates a new version (P-03)."""

    version: int = 1
    light_start_hour: int = 6
    light_hours: int = 18  # 18/6 photoperiod, autoflowering (RF-06)
    stages: tuple = tuple(sorted(DEFAULT_STAGES.items()))
    sensor_stale_minutes: float = 10.0
    vpd_sustained_minutes: float = 30.0
    anomalous_factor: float = 1.5
    irrigation_max_ml: int = 500

    def stage(self, name: str) -> StageRange:
        return dict(self.stages)[name]

    def with_stage_range(self, name: str, new_range: StageRange) -> "RuleSet":
        stages = dict(self.stages)
        stages[name] = new_range
        return replace(
            self, version=self.version + 1, stages=tuple(sorted(stages.items()))
        )

    def lamp_on_at(self, hour: int) -> bool:
        return ((hour - self.light_start_hour) % 24) < self.light_hours


# Plug map (RF-02): explicit, persistent, one appliance per plug.
PLUG_MAP = {1: "lamp", 2: "extractor", 3: "fan", 4: "reserve_irrigation"}
NOMINAL_WATTS = {"lamp": 150.0, "extractor": 45.0, "fan": 20.0,
                 "reserve_irrigation": 15.0}
# Staggered restart delays after an outage: never all loads at once (RF-05).
RESTART_DELAY_S = {1: 0, 2: 30, 3: 60, 4: 120}


def safe_state_at(hour: int, rules: RuleSet) -> dict:
    """Desired plug states dictated by schedule for that hour (RF-05)."""
    return {
        1: rules.lamp_on_at(hour),
        2: True,   # extraction always governed on
        3: True,   # internal fan always governed on
        4: False,  # irrigation/reserve never auto-on after outage
    }


def restart_plan(hour: int, rules: RuleSet) -> list:
    """Ordered (delay_s, plug, appliance, on) steps, staggered (P-05)."""
    state = safe_state_at(hour, rules)
    return [
        (RESTART_DELAY_S[p], p, PLUG_MAP[p], state[p])
        for p in sorted(state, key=lambda p: RESTART_DELAY_S[p])
    ]
