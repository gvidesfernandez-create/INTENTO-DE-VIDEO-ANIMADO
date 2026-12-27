"""Comprueba el paquete. Sin argumentos no necesita Blender; con --blend revisa el .blend."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys

from _common import ROOT, argv
from drowzy.plan import SETS, load_config, resolve_shots

errors = []


def need(cond, message):
    if not cond:
        errors.append(message)


def check_files():
    cfg = load_config(ROOT)
    for key in ("audio", "personaje_referencia", "storyboard_referencia", "mapa_tiempos"):
        need((ROOT / cfg[key]).is_file() and (ROOT / cfg[key]).stat().st_size > 1000,
             f"Falta el recurso de entrada: {cfg[key]}")
    if errors:
        return cfg, None
    timing = json.loads((ROOT / cfg["mapa_tiempos"]).read_text(encoding="utf-8"))
    digest = hashlib.sha256((ROOT / cfg["audio"]).read_bytes()).hexdigest()
    need(digest == timing["audio_sha256"],
         "El audio no es el que se analizó: ejecuta scripts/analyze_audio.py")
    if shutil.which("ffprobe"):
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                              "csv=p=0", str(ROOT / cfg["audio"])], capture_output=True, text=True)
        need(out.returncode == 0 and abs(float(out.stdout) - timing["duration"]) < 0.05,
             "La duración del audio no coincide con el mapa de tiempos")
    return cfg, timing


def check_shots(cfg, timing):
    planos = cfg["planos"]
    ids = [s["id"] for s in planos]
    need(len(ids) == len(set(ids)), "Hay identificadores de plano repetidos")
    actions = set(re.findall(r"def act_(\w+)",
                             (ROOT / "src/drowzy/animation.py").read_text(encoding="utf-8")))
    for s in planos:
        need(s["set"] in SETS, f"Plano {s['id']}: espacio desconocido {s['set']}")
        need("accion" not in s or s["accion"] in actions, f"Plano {s['id']}: acción desconocida")
        need(len(s["camara"]) == 2 and all(len(c) == 7 for c in s["camara"]),
             f"Plano {s['id']}: la cámara necesita dos posiciones de 7 números")
    for name in ("07", "09", "13", "14", "05", "31"):
        need(name in ids, f"El plano {name} es necesario para el montaje")
    shots = resolve_shots(planos, timing, cfg["fps"], cfg["preroll_segundos"])
    need(all(b["f0"] == a["f1"] + 1 for a, b in zip(shots, shots[1:])), "El montaje tiene huecos")
    r = cfg["render"]
    need(r["calidad"] in r["calidades"] and r["cadencia"] in (1, 2, 3, 4),
         "config/render_config.json no es válido")
    need((r["ancho"], r["alto"], cfg["fps"]) == (1920, 1080, 24),
         "La entrega aprobada es 1920x1080 a 24 FPS")


def check_code():
    for path in list(ROOT.glob("src/**/*.py")) + list(ROOT.glob("scripts/*.py")):
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as e:
            errors.append(f"Error de sintaxis en {path.name}: {e}")
    workflows = list(ROOT.glob(".github/**/*.yml"))
    need(len(workflows) >= 4, "Faltan workflows en .github")
    for path in workflows:
        text = path.read_text(encoding="utf-8")
        for script in re.findall(r"scripts/\w+\.py", text):
            need((ROOT / script).is_file(), f"{path.name} llama a un script inexistente: {script}")
        try:
            import yaml
            yaml.safe_load(text)
        except ImportError:
            pass
        except Exception as e:  # sintaxis YAML
            errors.append(f"YAML no válido en {path.name}: {e}")


def check_blend(path, cfg):
    import bpy
    from drowzy import quality
    bpy.ops.wm.open_mainfile(filepath=str(path))
    summary = json.loads((ROOT / "build/resumen_construccion.json").read_text(encoding="utf-8"))
    errors.extend(quality.check_structure(len(summary["planos"]), cfg.get("boca", False)))
    errors.extend(quality.check_rig_deforms())
    shots = summary["planos"]
    problems = quality.check_motion(shots)
    for shot, frame, what, value in problems[:40]:
        errors.append(f"Plano {shot}, fotograma {frame}: {what} ({value:.3f} m)")


p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--blend")
a = p.parse_args(argv())
cfg, timing = check_files()
if timing:
    check_shots(cfg, timing)
check_code()
if a.blend and not errors:
    check_blend((ROOT / a.blend).resolve(), cfg)
if errors:
    print("VALIDACIÓN FALLIDA:")
    print("\n".join(f" - {e}" for e in errors))
    sys.exit(1)
print("VALIDACIÓN CORRECTA" + (" (incluye el .blend, el rig y el movimiento)" if a.blend else ""))
