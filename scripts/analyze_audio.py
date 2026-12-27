"""Vuelve a medir el audio y regenera data/timing_map.json (opcional)."""
import argparse
import json

from _common import ROOT, argv
from drowzy.audio_analysis import analyze

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--modelos", default=str(ROOT / ".modelos"))
a = p.parse_args(argv())
cfg = json.loads((ROOT / "config/project_config.json").read_text(encoding="utf-8"))
data = analyze(ROOT / cfg["audio"], a.modelos, ROOT / cfg["mapa_tiempos"], cfg["fps"])
print(f"Duración {data['duration']} s, {data['bpm']} BPM, {len(data['visemes'])} visemas, "
      f"{len(data['cues'])} momentos de metáforas.")
