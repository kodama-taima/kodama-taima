"""Synthetic tent simulator with injectable deviations (RF-12).

100% synthetic data, declared as such. No real plants, people or places.
"""
from __future__ import annotations

import copy

from .node import PlugReading, Telemetry

SYNTHETIC = True


def healthy(node_id: str = "node-synthetic-1", ts: str = "2026-12-28T18:00:00",
            hour: int = 18) -> Telemetry:
    return Telemetry(
        node_id=node_id, ts=ts, hour=hour, stage="flowering",
        temp_c=24.0, rh_percent=50.0,
        plugs={1: PlugReading(True, 150.0), 2: PlugReading(True, 45.0),
               3: PlugReading(True, 20.0), 4: PlugReading(False, 0.0)},
    )


INJECTIONS = (
    "humidity_high", "extractor_dead", "lamp_dead", "sensor_stale",
    "anomalous_consumption", "vpd_sustained", "unknown",
)


def inject(code: str, base: Telemetry | None = None) -> Telemetry:
    t = copy.deepcopy(base or healthy())
    if code == "humidity_high":
        t.rh_percent = 85.0
    elif code == "extractor_dead":
        t.plugs[2] = PlugReading(True, 0.0)
    elif code == "lamp_dead":
        t.plugs[1] = PlugReading(True, 0.0)
    elif code == "sensor_stale":
        t.sensor_age_minutes = 45.0
    elif code == "anomalous_consumption":
        t.plugs[2] = PlugReading(True, 95.0)  # >1.5x nominal: clogged filter?
    elif code == "vpd_sustained":
        t.temp_c, t.rh_percent, t.vpd_out_minutes = 30.0, 35.0, 60.0
    elif code == "unknown":
        t.unknown_anomaly = True
    else:
        raise ValueError(f"unknown injection: {code}")
    return t
