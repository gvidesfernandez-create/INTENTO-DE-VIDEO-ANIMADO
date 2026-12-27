"""Construye build/INTROSPECTIVO.blend desde cero."""
import json

from _common import ROOT
from drowzy.build import build

summary = build(ROOT)
print(json.dumps({k: v for k, v in summary.items() if k != "planos"}, ensure_ascii=False))
print(f"{len(summary['planos'])} planos construidos.")
