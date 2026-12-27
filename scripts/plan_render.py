"""Calcula cuántos trabajos paralelos usará el render y los publica para GitHub Actions."""
import argparse
import json
import os

from _common import ROOT, argv
from drowzy.plan import load_config, lot_count

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--modo", choices=["completo", "previa"], default="completo")
p.add_argument("--calidad", choices=["rapida", "alta", "maxima"], default="alta")
p.add_argument("--cadencia", type=int, choices=[1, 2], default=1)
p.add_argument("--lotes", type=int, default=0, help="0 = automático")
a = p.parse_args(argv())
load_config(ROOT)
total = json.loads((ROOT / "build/resumen_construccion.json").read_text(encoding="utf-8"))["fotogramas"]
quality = "rapida" if a.modo == "previa" else a.calidad
step = 4 if a.modo == "previa" else a.cadencia
count = lot_count(a.modo, quality, a.lotes, total, step)
outputs = {"lotes": count, "matriz": json.dumps(list(range(count))), "calidad": quality,
           "cadencia": step}
if os.environ.get("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.writelines(f"{k}={v}\n" for k, v in outputs.items())
print(f"{total} fotogramas, {total // step} imágenes, {count} trabajos, calidad {quality}")
