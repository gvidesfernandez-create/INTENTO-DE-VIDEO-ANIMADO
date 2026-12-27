"""Calendario de planos y reparto del render. No necesita Blender."""
import bisect
import json
import math
from pathlib import Path

# Trabajos paralelos por defecto para que ninguno se acerque al límite de 6 horas.
AUTO_LOTS = {"rapida": 40, "alta": 96, "maxima": 256, "previa": 8}
MAX_LOTS = 256  # límite de una matriz de GitHub Actions
MICRO_SETS = ["muro", "corrientes", "cielo", "mundos", "pagina", "introspeccion", "perspectiva",
              "grupo", "decisiones", "equilibrio", "prioridades", "futuro", "interior", "alas"]
SETS = ["camerino", "pasillo", "teatro"] + MICRO_SETS


def load_config(root):
    root = Path(root)
    cfg = json.loads((root / "config/project_config.json").read_text(encoding="utf-8"))
    cfg["render"] = json.loads((root / "config/render_config.json").read_text(encoding="utf-8"))
    cfg["planos"] = json.loads((root / "config/shots.json").read_text(encoding="utf-8"))["planos"]
    return cfg


def total_frames(duration, fps, preroll=0.0):
    return int(math.ceil((duration + preroll) * fps - 1e-6))


def resolve_shots(planos, timing, fps=24, preroll=0.0):
    """Convierte segundos de canción en fotogramas; ajusta los cortes al pulso."""
    beats, first_voice = timing["beats"], timing["vocal_phrases"][0][0]
    frames = total_frames(timing["duration"], fps, preroll)
    shots = []
    for raw in planos:
        s = dict(raw)
        t = s["t"]
        if s.get("ajustar", True) and t > 0:
            i = bisect.bisect_left(beats, t)
            near = min(beats[max(0, i - 1):i + 1] or [t], key=lambda b: abs(b - t))
            if abs(near - t) < 0.22:
                t = near
        if preroll and t < first_voice:
            t = -preroll + t * (first_voice + preroll) / first_voice
        s["start"] = t
        s["f0"] = max(1, 1 + int(round((t + preroll) * fps)))
        s["chapter"], s["do"] = s["capitulo"], s.get("accion")
        if "en" in s:
            s["at"] = s["en"]
        shots.append(s)
    shots.sort(key=lambda s: s["f0"])
    shots[0]["f0"] = 1
    for a, b in zip(shots, shots[1:]):
        a["f1"] = b["f0"] - 1
    shots[-1]["f1"] = frames
    for s in shots:
        if s["f1"] < s["f0"]:
            raise ValueError(f"El plano {s['id']} queda sin duración; revisa config/shots.json")
    return shots


def chunk_range(total, step, index, count):
    """Fotogramas [primero, último] del lote, sin partir las parejas de la cadencia."""
    units = math.ceil(total / step)
    a, b = units * index // count, units * (index + 1) // count
    return 1 + a * step, min(total, b * step)


def lot_count(mode, quality, requested, total, step):
    wanted = requested or AUTO_LOTS["previa" if mode == "previa" else quality]
    return max(1, min(wanted, MAX_LOTS, math.ceil(total / step)))
