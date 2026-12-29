"""Increment 2/3 tests, mapped to spec plan 04 (P-50..P-83)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kodamataima.app import DemoApp
from kodamataima.assignments import AssignmentBook
from kodamataima.connectors import (BoxConnector, DeepgramConnector,
                                    PineconeConnector, scan_for_secrets)
from kodamataima.knowledge import KnowledgeBase, Source
from kodamataima.simulator import INJECTIONS
from kodamataima.vision import triage


class TestKnowledge(unittest.TestCase):
    def test_p50_cited_answer(self):
        result = KnowledgeBase.synthetic().explain("humidity_high")
        self.assertFalse(result["abstained"])
        self.assertTrue(result["citations"])
        cite = result["citations"][0]
        self.assertTrue(cite["source"] and cite["date"]
                        and cite["confidence"] > 0)

    def test_p51_abstention_without_source(self):
        result = KnowledgeBase.synthetic().explain("unknown")
        self.assertTrue(result["abstained"])
        self.assertEqual(result["citations"], [])

    def test_p52_contradictory_sources_shown(self):
        kb = KnowledgeBase()
        kb.add(Source("a", "A", "Raise humidity.", "synthetic", "2026-12-28",
                      0.7, ("topic",), "supports"))
        kb.add(Source("b", "B", "Lower humidity.", "synthetic", "2026-12-28",
                      0.7, ("topic",), "opposes"))
        result = kb.explain("topic")
        self.assertTrue(result["conflict"])
        self.assertEqual(len(result["citations"]), 2)

    def test_p53_no_provenance_no_index(self):
        kb = KnowledgeBase()
        self.assertFalse(kb.add(Source(
            "x", "X", "text", "", "2026-12-28", 0.5, ("t",))))

    def test_p54_duplicates_by_hash(self):
        kb = KnowledgeBase()
        s = Source("a", "A", "Same text.", "synthetic", "2026-12-28",
                   0.7, ("t",))
        copy = Source("b", "B", "same   TEXT.", "synthetic", "2026-12-28",
                      0.7, ("t",))
        self.assertTrue(kb.add(s))
        self.assertFalse(kb.add(copy))
        self.assertEqual(len(kb.sources), 1)


class TestConnectors(unittest.TestCase):
    def test_p55_no_secrets_in_code_or_output(self):
        root = Path(__file__).resolve().parents[1]
        for path in root.rglob("*.py"):
            self.assertEqual(scan_for_secrets(path.read_text()), [], path)
        app = DemoApp()
        self.assertEqual(scan_for_secrets(str(app.inject_deviation(
            "humidity_high"))), [])

    def test_p56_pinecone_down_abstains_rules_govern(self):
        conn = PineconeConnector(simulated_down=True)
        result = conn.explain("humidity_high")
        self.assertTrue(result["abstained"])
        self.assertIn("rules still govern", result["reason"])

    def test_p57_box_down_local_pending_upload(self):
        conn = BoxConnector(simulated_down=True)
        result = conn.store_evidence("ev.json", "synthetic")
        self.assertEqual(result["stored"], "local")
        self.assertTrue(result["pending_upload"])
        self.assertEqual(conn.fetch_source("ev.json")["from"], "local_cache")

    def test_p58_deepgram_down_text_complete(self):
        conn = DeepgramConnector(simulated_down=True)
        self.assertEqual(conn.speak("Todo bien")["channel"], "text")
        self.assertEqual(conn.transcribe("audio")["channel"], "text")


class TestVision(unittest.TestCase):
    def test_p60_differentials_with_uncertainty(self):
        result = triage("yellowing_lower_leaves", 0.9)
        self.assertTrue(result["differentials"])
        self.assertIn(result["uncertainty"], ("low", "medium"))
        self.assertFalse(result["definitive_diagnosis"])

    def test_p61_ambiguous_photo_high_uncertainty(self):
        result = triage(None, 0.2)
        self.assertEqual(result["uncertainty"], "high")
        self.assertTrue(result["needs_better_photo"])

    def test_p62_photo_sensor_conflict_declared(self):
        result = triage("white_powder_patches", 0.9, sensor_conflict=True)
        self.assertTrue(result["sensor_conflict"])
        self.assertEqual(result["uncertainty"], "high")

    def test_p63_never_definitive_or_delicate(self):
        for symptom in ("yellowing_lower_leaves", "white_powder_patches",
                        "clawed_leaf_tips", None):
            result = triage(symptom, 0.95)
            self.assertFalse(result["definitive_diagnosis"])
            self.assertFalse(result["delicate_action_allowed"])
            self.assertTrue(result["requires_human_confirmation"])


class TestSweaterAndStory(unittest.TestCase):
    def test_p73_professional_by_default(self):
        self.assertEqual(DemoApp().mode, "professional")

    def test_p70_p71_sweater_presentation_only(self):
        app = DemoApp()
        app.inject_deviation("humidity_high")
        before = (len(app.supervisor.incidents),
                  len(app.supervisor.ledger.entries),
                  app.supervisor.ledger.verify())
        app.set_mode("sweater")
        app.set_mode("professional")
        after = (len(app.supervisor.incidents),
                 len(app.supervisor.ledger.entries),
                 app.supervisor.ledger.verify())
        self.assertEqual(before, after)

    def test_p72_full_cycle_in_sweater_mode(self):
        app = DemoApp()
        app.set_mode("sweater")
        result = app.inject_deviation("extractor_dead")
        self.assertEqual(result["mode"], "sweater")
        self.assertTrue(result["incident"]["action"])
        verified = app.approve_and_verify(result["incident"]["id"])
        self.assertTrue(verified["verified"])
        self.assertTrue(verified["ledger_ok"])

    def test_chained_story_every_deviation(self):
        for code in INJECTIONS:
            app = DemoApp()
            result = app.inject_deviation(code)
            self.assertTrue(result["synthetic"], code)
            self.assertTrue(result["ledger_ok"], code)
            self.assertIn("photo_triage", result)
            self.assertIn("explanation", result)


class TestPrivacyAssignments(unittest.TestCase):
    def test_p80_member_view_isolated(self):
        app = DemoApp()
        view = app.book.member_view("member-a")
        self.assertEqual([v["node"] for v in view], ["node-synthetic-1"])
        self.assertNotIn("member-b", str(view))

    def test_p81_demo_package_synthetic_only(self):
        app = DemoApp()
        self.assertTrue(app.synthetic)
        self.assertTrue(app.operator_board()["synthetic"])
        root = Path(__file__).resolve().parents[1]
        banned = ("ame" "gakure", "grow" "doc", "cofe" "pris")
        for path in list(root.rglob("*.py")) + list(root.rglob("*.md")):
            text = path.read_text().lower()
            for term in banned:
                self.assertNotIn(term, text, f"{term} in {path}")

    def test_p82_cross_user_blocked_by_config(self):
        book = AssignmentBook(allow_cross_user=False)
        with self.assertRaises(PermissionError):
            book.assign("n1", "user-b", 0.5, "cycle-1", from_user_id="user-a")

    def test_p83_cross_user_allowed_auditable(self):
        book = AssignmentBook(allow_cross_user=True)
        book.assign("n1", "user-b", 0.5, "cycle-1", from_user_id="user-a")
        self.assertEqual(book.operator_view()[0]["from_user"], "user-a")
        self.assertEqual(book.member_view("user-b")[0]["fraction"], 0.5)


if __name__ == "__main__":
    unittest.main()
