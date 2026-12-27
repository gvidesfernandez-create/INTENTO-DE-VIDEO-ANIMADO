"""Renderiza el .blend: película completa, previa ligera o una imagen por plano.

  completo : 1920x1080 con las muestras de config/render_config.json
  previa   : 25 % de tamaño, pocas muestras, para revisar movimiento y ritmo
  hojas    : una imagen central de cada plano, reunidas en una hoja de contactos
"""
import argparse
import json
import math
import shutil
import subprocess
import time
from pathlib import Path

import bpy

from _common import ROOT, argv
from drowzy.build import apply_quality
from drowzy.plan import chunk_range


def encode(frames, out, step, count, crf):
    seq = out.parent / f"_seq_{out.stem}"
    shutil.rmtree(seq, ignore_errors=True)
    seq.mkdir(parents=True)
    for i, path in enumerate(frames):
        shutil.copyfile(path, seq / f"{i:06d}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", f"24/{step}", "-i",
                    str(seq / "%06d.png"), "-vf", "fps=24,scale=trunc(iw/2)*2:trunc(ih/2)*2,"
                    "format=yuv420p", "-frames:v", str(count), "-c:v", "libx264", "-preset",
                    "medium", "-crf", str(crf), str(out)], check=True)
    shutil.rmtree(seq)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blend", default=str(ROOT / "build/INTROSPECTIVO.blend"))
    p.add_argument("--modo", choices=["completo", "previa", "hojas"], default="completo")
    p.add_argument("--salida", default=str(ROOT / "build/render"))
    p.add_argument("--lote", type=int, default=0)
    p.add_argument("--lotes", type=int, default=1)
    p.add_argument("--calidad", choices=["rapida", "alta", "maxima"])
    p.add_argument("--muestras", type=int)
    p.add_argument("--escala", type=int)
    p.add_argument("--cadencia", type=int, choices=[1, 2, 3, 4])
    p.add_argument("--planos", help="solo en modo hojas: ids separados por comas")
    a = p.parse_args(argv())
    rc = json.loads((ROOT / "config/render_config.json").read_text(encoding="utf-8"))
    out = Path(a.salida).resolve()
    out.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(Path(a.blend).resolve()))
    scene = bpy.context.scene
    quality = a.calidad or (rc["calidad"] if a.modo == "completo" else "rapida")
    apply_quality(scene, rc, quality)
    samples = a.muestras
    if samples:
        if scene.render.engine == "CYCLES":
            scene.cycles.samples = samples
        else:
            scene.eevee.taa_render_samples = samples
    defaults = {"completo": (100, rc["cadencia"]), "previa": (25, 4), "hojas": (25, 1)}[a.modo]
    scene.render.resolution_percentage = a.escala or defaults[0]
    step = a.cadencia or defaults[1]
    markers = sorted(scene.timeline_markers, key=lambda m: m.frame)

    def render(frame, path):
        scene.frame_set(frame)
        scene.camera = [m for m in markers if m.frame <= frame][-1].camera
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    if a.modo == "hojas":
        ends = [m.frame for m in markers[1:]] + [scene.frame_end + 1]
        wanted = set(a.planos.split(",")) if a.planos else None
        files = []
        for m, end in zip(markers, ends):
            ident = m.name.split()[0]
            if wanted and ident not in wanted:
                continue
            frame = m.frame + int((end - m.frame) * (0.72 if ident == "31" else 0.55))
            path = out / f"plano_{len(files):03d}_{ident}.png"
            t = time.time()
            render(frame, path)
            print(f"plano {ident}: fotograma {frame}, {time.time() - t:.1f} s", flush=True)
            files.append(path)
        seq = out / "_hoja"
        seq.mkdir(exist_ok=True)
        for i, path in enumerate(files):
            shutil.copyfile(path, seq / f"{i:03d}.png")
        rows = math.ceil(len(files) / 5)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", str(seq / "%03d.png"),
                        "-vf", f"scale=480:270,tile=5x{rows}:padding=4", "-frames:v", "1",
                        str(out / "hoja_de_contactos.png")], check=True)
        shutil.rmtree(seq)
        return

    first, last = chunk_range(scene.frame_end, step, a.lote, a.lotes)
    folder = out / "fotogramas"
    frames, started = [], time.time()
    todo = list(range(first, last + 1, step))
    for n, f in enumerate(todo, 1):
        path = folder / f"f_{f:06d}.png"
        if not path.exists():
            render(f, path)
        frames.append(path)
        if n % 10 == 0 or n == len(todo):
            rate = (time.time() - started) / n
            print(f"lote {a.lote}: {n}/{len(todo)} imágenes, {rate:.1f} s cada una, "
                  f"faltan {rate * (len(todo) - n) / 60:.0f} min", flush=True)
    encode(frames, out / f"segmento_{a.lote:04d}.mp4", step, last - first + 1, rc["crf_segmentos"])


main()
