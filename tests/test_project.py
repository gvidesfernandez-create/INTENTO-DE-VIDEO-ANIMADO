"""Pruebas del calendario de planos y del reparto del render (sin Blender)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from drowzy.plan import MAX_LOTS, chunk_range, load_config, lot_count, resolve_shots  # noqa: E402

CFG = load_config(ROOT)
TIMING = json.loads((ROOT / CFG["mapa_tiempos"]).read_text(encoding="utf-8"))


class Timeline(unittest.TestCase):
    def check(self, preroll):
        shots = resolve_shots(CFG["planos"], TIMING, 24, preroll)
        total = int(-(-(TIMING["duration"] + preroll) * 24 // 1))
        self.assertEqual(shots[0]["f0"], 1)
        self.assertEqual(shots[-1]["f1"], total)
        for a, b in zip(shots, shots[1:]):
            self.assertEqual(a["f1"] + 1, b["f0"], a["id"])
            self.assertLessEqual(a["f0"], a["f1"], a["id"])

    def test_full_song_is_covered(self):
        self.check(0.0)

    def test_optional_prologue(self):
        self.check(8.0)

    def test_first_words_start_on_voice(self):
        shot = next(s for s in resolve_shots(CFG["planos"], TIMING) if s["id"] == "08")
        voice = TIMING["vocal_phrases"][0][0]
        self.assertAlmostEqual((shot["f0"] - 1) / 24, voice, delta=0.1)


class RenderPlan(unittest.TestCase):
    def test_chunks_cover_every_frame_once(self):
        for total in (4103, 96, 7):
            for step in (1, 2, 4):
                for quality, count in (("alta", 0), ("maxima", 0), ("rapida", 5)):
                    n = lot_count("completo", quality, count, total, step)
                    self.assertLessEqual(n, MAX_LOTS)
                    ranges = [chunk_range(total, step, i, n) for i in range(n)]
                    self.assertEqual(ranges[0][0], 1)
                    self.assertEqual(ranges[-1][1], total)
                    for (_, end), (start, _) in zip(ranges, ranges[1:]):
                        self.assertEqual(end + 1, start)
                        self.assertEqual((start - 1) % step, 0)


class Timing(unittest.TestCase):
    def test_measurements_are_ordered(self):
        self.assertEqual(TIMING["beats"], sorted(TIMING["beats"]))
        self.assertEqual(len(TIMING["vocal_energy"]), TIMING["frames"])
        for start, end in TIMING["vocal_phrases"]:
            self.assertLess(start, end)
            self.assertLessEqual(end, TIMING["duration"] + 0.1)


if __name__ == "__main__":
    unittest.main()
