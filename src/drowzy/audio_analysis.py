"""Análisis del audio original: separación de voz, frases, pulso y visemas.

Todos los tiempos se miden sobre la señal. El mapa guarda visemas y tiempos,
no texto. Requiere los paquetes de requirements-analysis.txt.
"""
import hashlib
import json
import math
import subprocess
import tarfile
import urllib.request
from pathlib import Path

import numpy as np

REL = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
UVR_URL = f"{REL}/source-separation-models/UVR-MDX-NET-Voc_FT.onnx"
ASR_NAME = "sherpa-onnx-nemo-fast-conformer-ctc-es-1424-int8"
ASR_URL = f"{REL}/asr-models/{ASR_NAME}.tar.bz2"
SHA = {"uvr": "e411182ce2c53541fefdcc99a8f46f2fe03978eb22038b9497c1d9d95a00fad4", "asr": "9539b206ba7cb46231e24eb1f1d7269370bfd45209c549d70e2bfd0e9f3b021a"}


def _check(path, digest):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != digest:
        raise RuntimeError(f"Suma SHA-256 incorrecta: {path}")


def ensure_models(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    uvr = folder / "uvr.onnx"
    if not uvr.exists():
        urllib.request.urlretrieve(UVR_URL, uvr)
    _check(uvr, SHA["uvr"])
    asr = folder / ASR_NAME
    if not (asr / "model.int8.onnx").exists():
        tgz = folder / "asr.tar.bz2"
        urllib.request.urlretrieve(ASR_URL, tgz)
        with tarfile.open(tgz) as t:
            t.extractall(folder, filter="data")
        tgz.unlink()
    _check(asr / "model.int8.onnx", SHA["asr"])
    return uvr, asr


def load_audio(path, rate=44100):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a", "-f", "f32le",
         "-ac", "2", "-ar", str(rate), "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def separate_vocals(mix, rate, model, chunk=10.0, pad=1.0):
    """Separa por tramos cortos para no agotar la memoria."""
    import sherpa_onnx
    cfg = sherpa_onnx.OfflineSourceSeparationConfig(
        model=sherpa_onnx.OfflineSourceSeparationModelConfig(
            uvr=sherpa_onnx.OfflineSourceSeparationUvrModelConfig(model=str(model)),
            num_threads=2))
    sep = sherpa_onnx.OfflineSourceSeparation(cfg)
    out, step, p = [], int(chunk * rate), int(pad * rate)
    for start in range(0, len(mix), step):
        a, b = max(0, start - p), min(len(mix), start + step + p)
        res = sep.process(sample_rate=rate, samples=np.ascontiguousarray(mix[a:b].T))
        voc = np.array(res.stems[0].data).T
        out.append(voc[start - a: start - a + min(step, len(mix) - start)])
    return np.concatenate(out)


def envelope(x, rate, hop=0.01, win=0.03):
    mono = x.mean(axis=1) if x.ndim == 2 else x
    h, w = int(hop * rate), int(win * rate)
    c = np.concatenate([[0.0], np.cumsum(mono.astype(np.float64) ** 2)])
    idx = np.arange(0, len(mono), h)
    lo = np.clip(idx - w // 2, 0, len(mono))
    hi = np.clip(idx + w // 2, 0, len(mono))
    return np.sqrt((c[hi] - c[lo]) / np.maximum(hi - lo, 1))


def phrases(env, hop=0.01, min_gap=0.18, min_len=0.12):
    ref = np.percentile(env[env > 1e-4], 90)
    active = env > ref * 0.10
    segs, i, n = [], 0, len(active)
    while i < n:
        if not active[i]:
            i += 1
            continue
        j = i
        while j < n and active[j]:
            j += 1
        if segs and i * hop - segs[-1][1] < min_gap:
            segs[-1][1] = j * hop
        else:
            segs.append([i * hop, j * hop])
        i = j
    return [[round(a, 2), round(b, 2)] for a, b in segs if b - a >= min_len]


def tempo_beats(instr, rate):
    """Flujo espectral + autocorrelación; rejilla de pulsos en fase."""
    mono = instr.mean(axis=1)
    n, hop = 2048, 512
    frames = 1 + (len(mono) - n) // hop
    win = np.hanning(n)
    prev, flux = None, np.zeros(frames)
    for k in range(frames):
        mag = np.log1p(10 * np.abs(np.fft.rfft(mono[k * hop:k * hop + n] * win)))
        if prev is not None:
            flux[k] = np.maximum(mag - prev, 0).sum()
        prev = mag
    flux -= flux.mean()
    fps = rate / hop
    size = 1 << int(math.ceil(math.log2(len(flux) * 2)))
    ac = np.fft.irfft(np.abs(np.fft.rfft(flux, size)) ** 2)[:len(flux)]
    bpms = np.arange(70.0, 110.01, 0.05)
    lags = fps * 60 / bpms
    grid = np.arange(len(ac))
    score = sum(np.interp(lags * m, grid, ac) for m in (1, 2, 4))
    bpm = float(bpms[int(np.argmax(score))])
    period = fps * 60 / bpm
    phases = np.arange(0, period, 0.5)
    ps = [np.interp(np.arange(p, frames - 1, period), np.arange(frames), flux).sum()
          for p in phases]
    first = float(phases[int(np.argmax(ps))])
    beats = [(first + i * period) / fps + n / (2 * rate)
             for i in range(int((frames - first) / period))]
    return round(bpm, 2), [round(b, 3) for b in beats]


def viseme_of(text):
    """Grafemas del español -> visemas (v suena como b; h es muda)."""
    text = text.lower()
    for a, b in zip("áéíóúü", "aeiouu"):
        text = text.replace(a, b)
    out, i = [], 0
    while i < len(text):
        c, nx = text[i], text[i + 1] if i + 1 < len(text) else ""
        if c == "c" and nx == "h":
            out.append("S"); i += 2; continue
        if c == "l" and nx == "l":
            out.append("I"); i += 2; continue
        if c in "qg" and nx == "u" and i + 2 < len(text) and text[i + 2] in "ei":
            out.append("OPEN"); i += 2; continue
        if c in "aeiou":
            out.append(c.upper())
        elif c in "mbpv":
            out.append("MBP")
        elif c == "f":
            out.append("FV")
        elif c == "l":
            out.append("L")
        elif c in "szx" or (c == "c" and nx and nx in "ei"):
            out.append("S")
        elif c in "tdnñr":
            out.append("TD")
        elif c == "y":
            out.append("I")
        elif c in "cgjkqw":
            out.append("OPEN")
        i += 1
    return out


def recognize(voc, rate, model_dir, segs, env):
    """Devuelve [(t, piezas)] con marcas de tiempo reales del reconocedor."""
    import sherpa_onnx
    from scipy.signal import resample_poly
    rec = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
        model=str(model_dir / "model.int8.onnx"),
        tokens=str(model_dir / "tokens.txt"), num_threads=2)
    mono = resample_poly(voc.mean(axis=1), 160, 441).astype(np.float32)
    mono *= 0.9 / max(np.abs(mono).max(), 1e-6)
    # Ventanas de hasta 15 s cortadas en el punto más silencioso.
    cuts, t, total = [0.0], 0.0, len(mono) / 16000
    while total - t > 15:
        lo, hi = int((t + 8) * 100), int((t + 15) * 100)
        t = (lo + int(np.argmin(env[lo:hi]))) / 100
        cuts.append(t)
    cuts.append(total)
    out = []
    for a, b in zip(cuts, cuts[1:]):
        st = rec.create_stream()
        silence = np.zeros(4800, np.float32)
        st.accept_waveform(16000, np.concatenate(
            [silence, mono[int(a * 16000):int(b * 16000)], silence]))
        rec.decode_stream(st)
        r = st.result
        out += [(a + ts - 0.3, tok) for tok, ts in zip(r.tokens, r.timestamps)]
    return out


def token_visemes(tokens, env, duration):
    ref = np.percentile(env[env > 1e-4], 90)
    events = []
    for i, (t, tok) in enumerate(tokens):
        vis = viseme_of(tok.replace("▁", "").strip())
        if not vis:
            continue
        nxt = tokens[i + 1][0] if i + 1 < len(tokens) else t + 0.3
        span = max(0.05, min(nxt - t, 0.09 * len(vis) + 0.08))
        for k, v in enumerate(vis):
            start = t + span * k / len(vis)
            if 0 <= start < duration:
                level = float(env[min(int(start * 100), len(env) - 1)] / ref)
                events.append([round(start, 3), round(start + span / len(vis), 3), v,
                               round(float(np.clip(0.45 + 0.55 * level, 0.35, 1.0)), 2)])
    return events


def chorus_match(tokens, segs):
    """Localiza dónde se repite el coro inicial al final, sin guardar texto."""
    from difflib import SequenceMatcher
    chars = [(t, c) for t, tok in tokens for c in tok.replace("▁", "")]
    if len(chars) < 500:
        return None
    text = "".join(c for _, c in chars)
    head = text[:220]
    best = (0.0, None)
    for i in range(len(text) // 2, len(text) - len(head), 4):
        score = SequenceMatcher(None, head, text[i:i + len(head)], autojunk=False).ratio()
        if score > best[0]:
            best = (score, i)
    if best[1] is None or best[0] < 0.45:
        return None
    return {"final_chorus_start": round(chars[best[1]][0], 2),
            "similarity": round(best[0], 3),
            "opening_chorus_chars": len(head)}


# Palabras ancla de cada microescena (sección de análisis semántico del encargo).
CUE_WORDS = {"muro": "muro", "corrientes": "corrientes", "cielo": "nocturno",
             "tormenta": "tormenta", "mundos": "mundos", "pagina": "pagina",
             "introspeccion": "introspec", "perspectiva": "perspectiva",
             "grupo": "grupo", "decisiones": "decisiones", "equilibrio": "equilib",
             "prioridades": "primero",
             "futuro": "futuro", "interior": "interior", "alas": "alas"}


def find_cues(tokens):
    """Busca cada palabra ancla en lo reconocido y guarda solo su instante."""
    from difflib import SequenceMatcher
    plain = str.maketrans("áéíóúü", "aeiouu")
    chars = [(t, c) for t, tok in tokens
             for c in tok.replace("▁", "").lower().translate(plain) if c.isalpha()]
    text = "".join(c for _, c in chars)
    cues = {}
    for name, word in CUE_WORDS.items():
        n = len(word)
        scored = [(SequenceMatcher(None, word, text[i:i + n], autojunk=False).ratio(), i)
                  for i in range(len(text) - n + 1) if chars[i][0] > 26]
        # «primero» aparece dos veces: las prioridades son la última.
        sign = 1 if name == "prioridades" else -1
        score, i = max(scored, key=lambda x: (x[0], sign * x[1]))
        if score >= (0.99 if n <= 4 else 0.75):
            cues[name] = {"t": round(chars[i][0], 2), "score": round(score, 2)}
    return cues


def analyze(audio_path, models_dir, out_path, fps=24):
    uvr, asr = ensure_models(models_dir)
    rate = 44100
    mix = load_audio(audio_path, rate)
    duration = len(mix) / rate
    voc = separate_vocals(mix, rate, uvr)
    env = envelope(voc, rate)
    full = envelope(mix, rate)
    segs = phrases(env)
    bpm, beats = tempo_beats(mix - voc, rate)
    tokens = recognize(voc, rate, asr, segs, env)
    events = token_visemes(tokens, env, duration)
    ref = np.percentile(env[env > 1e-4], 95)
    step = 1.0 / fps
    frames = int(math.ceil(duration * fps))
    data = {
        "source": Path(audio_path).name,
        "audio_sha256": hashlib.sha256(Path(audio_path).read_bytes()).hexdigest(),
        "duration": round(duration, 4), "fps": fps, "frames": frames,
        "method": "UVR MDX-Net (voz) + NeMo FastConformer CTC es (tiempos) + flujo espectral (pulso)",
        "bpm": bpm, "beats": beats, "vocal_phrases": segs,
        "chorus_repeat": chorus_match(tokens, segs), "cues": find_cues(tokens),
        "visemes": events,
        "vocal_energy": [round(float(min(env[min(int(i * step * 100), len(env) - 1)] / ref, 1.0)), 3)
                         for i in range(frames)],
        "mix_energy": [round(float(full[min(int(i * step * 100), len(full) - 1)]), 4)
                       for i in range(frames)],
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    return data
