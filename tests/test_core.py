"""Increment 1 tests, mapped to spec plan 04 (P-xx). Synthetic data only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kodamataima.ledger import Ledger
from kodamataima.node import detect_deviations
from kodamataima.rules import (PLUG_MAP, RuleSet, StageRange, restart_plan,
                               safe_state_at, vpd_kpa)
from kodamataima.simulator import INJECTIONS, healthy, inject
from kodamataima.supervisor import EdgeNode, Supervisor

TS = "2026-12-28T18:00:00"


class TestRules(unittest.TestCase):
    def test_p01_vpd_known_values(self):
        self.assertAlmostEqual(vpd_kpa(25.0, 50.0), 1.5839, places=3)
        self.assertEqual(vpd_kpa(25.0, 100.0), 0.0)

    def test_p02_determinism(self):
        rules = RuleSet()
        t = inject("humidity_high")
        a = [(d.code, d.evidence) for d in detect_deviations(t, rules)]
        b = [(d.code, d.evidence) for d in detect_deviations(t, rules)]
        self.assertEqual(a, b)

    def test_p03_threshold_change_new_version(self):
        rules = RuleSet()
        new = rules.with_stage_range(
            "flowering", StageRange(20, 26, 45, 55, 1.0, 1.5))
        self.assertEqual(new.version, rules.version + 1)
        self.assertEqual(rules.stage("flowering").rh_max, 60.0)
        self.assertEqual(new.stage("flowering").rh_max, 55.0)

    def test_p04_photoperiod_18_6(self):
        rules = RuleSet()
        on = [h for h in range(24) if rules.lamp_on_at(h)]
        self.assertEqual(len(on), 18)

    def test_p05_safe_state_after_outage(self):
        rules = RuleSet()
        plan = restart_plan(hour=18, rules=rules)
        delays = [p[0] for p in plan]
        self.assertEqual(delays, sorted(delays))
        self.assertEqual(len(set(delays)), 4)  # never simultaneous
        self.assertEqual(safe_state_at(2, rules)[1], False)  # dark period
        self.assertEqual(safe_state_at(18, rules)[4], False)  # irrigation off

    def test_p06_plug_map_attribution(self):
        self.assertEqual(PLUG_MAP, {1: "lamp", 2: "extractor", 3: "fan",
                                    4: "reserve_irrigation"})
        devs = detect_deviations(inject("extractor_dead"), RuleSet())
        self.assertEqual(devs[0].evidence["appliance"], "extractor")


class TestDeviations(unittest.TestCase):
    def test_p10_to_p16_each_injection_detected(self):
        expected = {
            "humidity_high": "humidity_high",
            "extractor_dead": "extractor_dead",
            "lamp_dead": "lamp_dead",
            "sensor_stale": "sensor_stale",
            "anomalous_consumption": "anomalous_consumption",
            "vpd_sustained": "vpd_sustained",
            "unknown": "unknown",
        }
        for code in INJECTIONS:
            codes = [d.code for d in detect_deviations(inject(code), RuleSet())]
            self.assertIn(expected[code], codes, code)

    def test_healthy_no_deviations(self):
        self.assertEqual(detect_deviations(healthy(), RuleSet()), [])

    def test_no_duplicate_open_incidents(self):
        sup = Supervisor()
        sup.ingest(inject("humidity_high"))
        sup.ingest(inject("humidity_high"))
        self.assertEqual(len(sup.incidents), 1)

    def test_p16_unknown_no_invented_action(self):
        sup = Supervisor()
        inc = sup.ingest(inject("unknown"))[0]
        self.assertIsNone(inc.action)
        with self.assertRaises(RuntimeError):
            sup.execute(inc.id, TS)


class TestApprovalKillSwitch(unittest.TestCase):
    def _incident(self):
        sup = Supervisor()
        inc = sup.ingest(inject("extractor_dead"))[0]
        return sup, inc

    def test_p20_delicate_without_approval_not_executed(self):
        sup, inc = self._incident()
        with self.assertRaises(RuntimeError):
            sup.execute(inc.id, TS)
        self.assertEqual(inc.status, "proposed")

    def test_p21_rejection_no_state_change(self):
        sup, inc = self._incident()
        sup.reject(inc.id, TS, "operator")
        self.assertEqual(inc.status, "rejected")
        kinds = [e["kind"] for e in sup.ledger.entries]
        self.assertIn("rejection", kinds)

    def test_p22_approval_executes_and_verifies(self):
        sup, inc = self._incident()
        sup.approve(inc.id, TS, "operator")
        sup.execute(inc.id, TS)
        sup.verify(inc.id, TS, ok=True)
        self.assertEqual(inc.status, "verified")
        self.assertEqual(sup.ledger.verify(), (True, None))

    def test_p23_p24_kill_switch_blocks_approval(self):
        sup, inc = self._incident()
        sup.activate_kill_switch(TS, "operator")
        self.assertFalse(sup.governed_outputs_on)
        with self.assertRaises(RuntimeError):
            sup.approve(inc.id, TS, "operator")

    def test_p25_reactivation_human_only_restores_schedule(self):
        sup, _ = self._incident()
        sup.activate_kill_switch(TS, "operator")
        with self.assertRaises(RuntimeError):
            sup.deactivate_kill_switch(TS, "", hour=18)
        state = sup.deactivate_kill_switch(TS, "operator", hour=18)
        self.assertTrue(state[1])
        self.assertFalse(sup.kill_switch)


class TestLedger(unittest.TestCase):
    def _ledger(self):
        led = Ledger()
        for i in range(4):
            led.append(TS, "reading", {"i": i})
        return led

    def test_p30_intact_chain(self):
        self.assertEqual(self._ledger().verify(), (True, None))

    def test_p31_altered_entry_detected(self):
        led = self._ledger()
        led.entries[1]["payload"]["i"] = 999
        ok, broken = led.verify()
        self.assertFalse(ok)
        self.assertEqual(broken, 2)

    def test_p32_deleted_entry_detected(self):
        led = self._ledger()
        del led.entries[1]
        self.assertFalse(led.verify()[0])

    def test_p33_reordered_entries_detected(self):
        led = self._ledger()
        led.entries[1], led.entries[2] = led.entries[2], led.entries[1]
        self.assertFalse(led.verify()[0])


class TestOfflineEdge(unittest.TestCase):
    def test_p40_p41_offline_schedule_continues(self):
        edge = EdgeNode("node-synthetic-1", online=False)
        self.assertTrue(edge.schedule_state(18)[1])
        self.assertFalse(edge.schedule_state(2)[1])

    def test_p42_reconnect_sync_no_duplicates(self):
        edge = EdgeNode("node-synthetic-1", online=False)
        edge.record("r1", {"rh": 50})
        edge.record("r2", {"rh": 51})
        self.assertEqual(edge.sync(), [])
        edge.online = True
        self.assertEqual([r["id"] for r in edge.sync()], ["r1", "r2"])
        edge.record("r1", {"rh": 50})
        self.assertEqual(edge.sync(), [])  # already synced id dropped

    def test_p43_no_blind_approval_offline(self):
        self.assertFalse(EdgeNode("n", online=False).delicate_approval_allowed())
        self.assertTrue(EdgeNode("n", online=True).delicate_approval_allowed())


class TestIrrigation(unittest.TestCase):
    def test_p59_manual_assisted_default(self):
        sup = Supervisor()
        self.assertEqual(sup.irrigation_mode("n1"), "manual_assisted")
        self.assertFalse(sup.irrigation_event("n1", 200, leak=False)["allowed"])
        sup.enable_auto_irrigation("n1", TS, "operator")
        self.assertTrue(sup.irrigation_event("n1", 200, leak=False)["allowed"])
        self.assertFalse(sup.irrigation_event("n1", 9999, leak=False)["allowed"])
        self.assertFalse(sup.irrigation_event("n1", 200, leak=True)["allowed"])


if __name__ == "__main__":
    unittest.main()
