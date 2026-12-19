"""Offline checks using only the public reader, events package and sample files."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pvz_control.trajectory import FrameRef, Recording, Writer

from fe_liangyi.review import compare, compare_lines, main, rhythm


SAMPLES = Path(os.getenv("PVZ_SAMPLE_DIR", Path(__file__).resolve().parents[2]
                         / "pvz-control" / "tests" / "fixtures" / "trajectory"))


class RecoveryReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = Recording.open(SAMPLES / "recovery.pvz")
        cls.report = rhythm(cls.record.branch("b1"))

    def test_wave_target_and_forecast_are_independent(self):
        by_wave = {w["wave"]: w for w in self.report["waves"]}
        for number, expected in [(2, (3192, 4731, 1539, -961, 5970, 1239)),
                                 (4, (7447, 9736, 2289, -211, 10050, 314))]:
            w = by_wave[number]
            self.assertEqual((w["start"]["tick"], w["end"]["tick"], w["length_cs"],
                              w["target_delta_cs"], w["predicted_end"], w["early_cs"]), expected)
        self.assertNotIn(5, by_wave)
        self.assertEqual([(e["data"]["before_tick"], e["tick"], e["data"]["before"],
                           e["data"]["after"]) for e in self.report["refresh_jumps"]],
                         [(4530, 4531, 1440, 200), (9535, 9536, 515, 200)])

    def test_shared_prefix_preserves_both_actions(self):
        actions = [e for e in self.report["pad_and_doom"] if e["tick"] == 4431]
        self.assertEqual([e["data"]["type"] for e in actions], [16, 15])
        self.assertNotEqual(actions[0]["evidence"], actions[1]["evidence"])

    def test_ice_cycles_use_observed_availability_and_instance_identity(self):
        ice = {entry["plant"]["tick"]: entry for entry in self.report["ice"]}
        white = ice[4696]
        self.assertIsNone(white["wait_cs"])  # Available at the first frame, exact start unknown.
        self.assertEqual((white["transform"]["tick"], white["effect"]["tick"],
                          white["effect_wave_start"]["data"]["wave"], white["offset_cs"]),
                         (5016, 5116, 3, 385))
        self.assertEqual(white["transform"]["data"]["id"], white["effect"]["data"]["id"])
        blue = ice[6976]
        self.assertEqual((blue["full"]["tick"], blue["usable"]["tick"], blue["wait_cs"]),
                         (6281, 6282, 694))
        event = blue["plant"]
        self.assertTrue(event["rule_version"])
        frames = [self.record.frame(FrameRef(**ref)) for ref in event["evidence"]]
        self.assertTrue(any(f.tick == 6976 and f.op == "commit.plant" for f in frames))

    def test_reject_parent_and_child_as_siblings(self):
        with self.assertRaisesRegex(ValueError, "同一父帧"):
            compare(self.record.branch("b0"), self.record.branch("b1"), 3749380103)


class HammerReview(unittest.TestCase):
    def test_require_distinct_siblings_and_existing_giant(self):
        record = Recording.open(SAMPLES / "hammer.pvz")
        keep, shovel = record.branch("keep"), record.branch("shovel")
        with self.assertRaisesRegex(ValueError, "同一父帧"):
            compare(keep, keep, 3749380103)
        with self.assertRaisesRegex(ValueError, "未观察到巨人"):
            compare(keep, shovel, 9876)

    def test_cli_same_parent_and_missing_evidence(self):
        output = StringIO()
        with redirect_stdout(output):
            main([str(SAMPLES / "hammer.pvz"), "--branch", "keep", "--compare", "shovel",
                  "--zombie", "3749380103", "--json"])
        report = json.loads(output.getvalue())
        self.assertEqual((report["parent_tick"], report["lane"], report["hp"]), (5306, 2, 20))
        keep, shovel = report["arms"]
        for arm in (keep, shovel):
            self.assertEqual(arm["end_tick"], 5436)
            observations = arm["observations"]
            hammer = observations["hammer_observed"]["events"][0]
            self.assertEqual((hammer["tick"], hammer["data"]["id"], hammer["data"]["at_start"]),
                             (5306, 3749380103, True))
            self.assertEqual(observations["death_observed"]["events"][0]["tick"], 5331)
            for kind in ("hammer_hit", "damage_source"):
                self.assertEqual(observations[kind]["status"], "not_collected")
        self.assertEqual([s["net_loss"] for s in keep["shells"]], [24])
        self.assertFalse(keep["removals"])
        self.assertFalse(shovel["shells"])
        self.assertEqual(shovel["removals"][0]["data"]["hp_before"], 3460)
        self.assertEqual(keep["shells"][0]["id"], shovel["removals"][0]["data"]["id"])


class WindowReview(unittest.TestCase):
    def test_card_wait_never_spans_missing_samples(self):
        card = dict(slot=1, type=14, imitator=-1, counter=0, limit=5000, usable=False)
        available = dict(card, usable=True)
        plant = dict(id=91, type=14, row=2, col=3, hp=300, crushed=False)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cards.pvz"
            with Writer(path, record_id="cards", build={"name": "test"}, root={"id": 1},
                        coverage={"state": ["plants", "cards"], "events": []}) as w:
                w.branch("sample")
                w.append("sample", "start", op="root",
                         frames=[dict(tick=1, state=dict(cards=[card], plants=[]))])
                rows = [dict(cards=[available], plants=[]), dict(plants=[]),
                        dict(cards=[available], plants=[])]
                w.append("sample", "run", op="advance", params={"ticks": len(rows)},
                         frames=[dict(tick=t, state=s) for t, s in enumerate(rows, 2)],
                         executed_ticks=len(rows))
                w.append("sample", "use", op="commit.plant", params=dict(slot=1, row=2, col=3),
                         frames=[dict(tick=4, state=dict(cards=[card], plants=[plant]))])
            report = rhythm(Recording.open(path).branch("sample"))
        self.assertEqual(report["gaps"][0]["data"]["fields"], ["cards"])
        self.assertIsNone(report["ice"][0]["wait_cs"])

    def test_report_unequal_windows_and_uncollected_plants(self):
        state = dict(zombies=[dict(id=11, type=23, lane=2, hp=500, state=70, freeze=0, slow=0)])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "arms.pvz"
            with Writer(path, record_id="arms", build={"name": "test"}, root={"id": 1},
                        coverage={"state": ["zombies"], "events": []}) as w:
                w.branch("root")
                parent = w.append("root", "start", op="root", frames=[dict(tick=1, state=state)])
                for name, count in (("short", 1), ("long", 2)):
                    w.branch(name, parent=parent)
                    w.append(name, name, op="advance", params={"ticks": count}, executed_ticks=count,
                             frames=[dict(tick=t+2, state=state) for t in range(count)])
            record = Recording.open(path)
            report = compare(record.branch("short"), record.branch("long"), 11)
        self.assertEqual([arm["end_tick"] for arm in report["arms"]], [2, 3])
        text = "\n".join(compare_lines(report))
        self.assertIn("观测时长不同", text)
        self.assertIn("壳损未知", text)

    def test_gap_and_custom_target(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "window.pvz"
            with Writer(path, record_id="window", build={"name": "test"}, root={"id": 1},
                        coverage={"state": ["wave", "refresh"], "events": []}) as w:
                w.branch("sample")
                w.append("sample", "start", op="root",
                         frames=[dict(tick=1, state=dict(wave=1, refresh=1))])
                rows = [dict(wave=2, refresh=50), {}, dict(wave=2, refresh=1),
                        dict(wave=3, refresh=5), dict(wave=3, refresh=1), dict(wave=4, refresh=3)]
                w.append("sample", "run", op="advance", params={"ticks": len(rows)},
                         frames=[dict(tick=t, state=s) for t, s in enumerate(rows, 2)],
                         executed_ticks=len(rows))
            report = rhythm(Recording.open(path).branch("sample"), target_cs=10)
        self.assertTrue(report["gaps"])
        self.assertEqual([(w["wave"], w["target_delta_cs"], w["early_cs"]) for w in report["waves"]],
                         [(3, -8, 3)])


if __name__ == "__main__":
    unittest.main()
