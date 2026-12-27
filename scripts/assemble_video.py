"""Une los segmentos en una sola película, añade el audio original y la verifica."""
import argparse
import json
import subprocess
from pathlib import Path

from _common import ROOT, argv


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries",
                          "stream=codec_type,width,height,r_frame_rate,nb_read_packets:format=duration",
                          "-of", "json", str(path)], check=True, capture_output=True, text=True)
    return json.loads(out.stdout)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--segmentos", default=str(ROOT / "build/render"))
    p.add_argument("--salida", default=str(ROOT / "build/INTROSPECTIVO.mp4"))
    p.add_argument("--lotes", type=int, help="número esperado de segmentos")
    a = p.parse_args(argv())
    cfg = json.loads((ROOT / "config/project_config.json").read_text(encoding="utf-8"))
    summary = json.loads((ROOT / "build/resumen_construccion.json").read_text(encoding="utf-8"))
    segments = sorted(Path(a.segmentos).rglob("segmento_*.mp4"))
    if not segments or (a.lotes and len(segments) != a.lotes):
        raise SystemExit(f"Faltan segmentos: hay {len(segments)}, se esperaban {a.lotes or '>0'}.")
    listing = Path(a.segmentos) / "lista.txt"
    listing.write_text("".join(f"file '{s.resolve()}'\n" for s in segments), encoding="utf-8")
    audio = ["-i", str(ROOT / cfg["audio"])]
    delay = int(cfg["preroll_segundos"] * 1000)
    filters = ["-af", f"adelay={delay}:all=1"] if delay else []
    out = Path(a.salida)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                    *audio, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", *filters, "-c:a", "aac",
                    "-b:a", "320k", "-movflags", "+faststart", str(out)], check=True)
    info = probe(out)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    count = int(video["nb_read_packets"])
    errors = []
    if count != summary["fotogramas"]:
        errors.append(f"fotogramas {count} != {summary['fotogramas']}")
    if video["r_frame_rate"] != "24/1":
        errors.append(f"cadencia {video['r_frame_rate']}")
    if not any(s["codec_type"] == "audio" for s in info["streams"]):
        errors.append("sin pista de audio")
    if float(info["format"]["duration"]) < summary["duracion_audio"] - 0.05:
        errors.append("la película es más corta que la canción")
    if errors:
        raise SystemExit("Verificación fallida: " + "; ".join(errors))
    print(f"OK: {out.name} {video['width']}x{video['height']} 24 FPS, {count} fotogramas, "
          f"{float(info['format']['duration']):.2f} s")


main()
