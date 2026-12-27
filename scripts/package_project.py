"""Crea el ZIP de producción con el proyecto generado y la película (si existe)."""
import zipfile

from _common import ROOT

out = ROOT / "build/DROWZY_JG_INTROSPECTIVO_PRODUCCION.zip"
wanted = [p for d in ("input", "config", "data", "src", "scripts", "documentation", "tests", ".github")
          for p in (ROOT / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
wanted += [p for p in (ROOT / "build").glob("*") if p.is_file() and p != out]
wanted += [p for p in (ROOT / "README.md", ROOT / "requirements.txt") if p.exists()]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as z:
    for path in wanted:
        z.write(path, path.relative_to(ROOT))
print(f"{out.name}: {len(wanted)} archivos, {out.stat().st_size / 1e6:.1f} MB")
