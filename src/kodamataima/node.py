"""Node model, telemetry and deterministic deviation detection (RF-01/02/07)."""
from __future__ import annotations

from dataclasses import dataclass, field

from .rules import NOMINAL_WATTS, PLUG_MAP, RuleSet, vpd_kpa


@dataclass
class PlugReading:
    on: bool
    watts: float


@dataclass
class Telemetry:
    node_id: str
    ts: str
    hour: int
    stage: str
    temp_c: float
    rh_percent: float
    plugs: dict  # plug_id -> PlugReading
    sensor_age_minutes: float = 0.0
    vpd_out_minutes: float = 0.0
    unknown_anomaly: bool = False

    @property
    def vpd(self) -> float:
        return vpd_kpa(self.temp_c, self.rh_percent)

    def appliance(self, plug_id: int) -> str:
        return PLUG_MAP[plug_id]


@dataclass
class Deviation:
    code: str
    node_id: str
    evidence: dict = field(default_factory=dict)


def detect_deviations(t: Telemetry, rules: RuleSet) -> list[Deviation]:
    """Pure function: same telemetry + same rules = same deviations (RNF-05)."""
    found: list[Deviation] = []
    rng = rules.stage(t.stage)

    if t.sensor_age_minutes > rules.sensor_stale_minutes:
        found.append(Deviation("sensor_stale", t.node_id, {
            "sensor_age_minutes": t.sensor_age_minutes,
            "limit_minutes": rules.sensor_stale_minutes,
            "automation_frozen": True,
        }))

    if t.rh_percent > rng.rh_max:
        found.append(Deviation("humidity_high", t.node_id, {
            "rh_percent": t.rh_percent, "rh_max": rng.rh_max, "stage": t.stage,
        }))

    lamp = t.plugs.get(1)
    if rules.lamp_on_at(t.hour) and lamp is not None and lamp.watts == 0.0:
        found.append(Deviation("lamp_dead", t.node_id, {
            "plug": 1, "appliance": "lamp", "scheduled_on": True, "watts": 0.0,
        }))

    extractor = t.plugs.get(2)
    if extractor is not None and extractor.on and extractor.watts == 0.0:
        found.append(Deviation("extractor_dead", t.node_id, {
            "plug": 2, "appliance": "extractor", "scheduled_on": True,
            "watts": 0.0,
        }))

    for plug_id, reading in sorted(t.plugs.items()):
        appliance = PLUG_MAP[plug_id]
        nominal = NOMINAL_WATTS[appliance]
        if reading.on and reading.watts > nominal * rules.anomalous_factor:
            found.append(Deviation("anomalous_consumption", t.node_id, {
                "plug": plug_id, "appliance": appliance,
                "watts": reading.watts, "nominal_watts": nominal,
            }))

    if (t.vpd < rng.vpd_min or t.vpd > rng.vpd_max) and \
            t.vpd_out_minutes >= rules.vpd_sustained_minutes:
        found.append(Deviation("vpd_sustained", t.node_id, {
            "vpd_kpa": t.vpd, "vpd_min": rng.vpd_min, "vpd_max": rng.vpd_max,
            "out_minutes": t.vpd_out_minutes, "stage": t.stage,
        }))

    if t.unknown_anomaly:
        # Declared unknown: no invented diagnosis, no invented action (P-16).
        found.append(Deviation("unknown", t.node_id, {"catalogued": False}))

    return found
