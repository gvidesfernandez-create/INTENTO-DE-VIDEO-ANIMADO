# Drowzy JG · LIBRETO ABSTRACTO · 1. INTROSPECTIVO

Proyecto que construye con Blender la presentación musical animada en plastilina y la
renderiza en GitHub Actions: 1920×1080, 24 FPS, 170,92 s (4103 fotogramas), 49 planos.

## 1. Súbelo a GitHub

1. Extrae el ZIP.
2. Crea un repositorio nuevo.
3. Sube **el contenido** de la carpeta `DROWZY-JG-INTROSPECTIVO` a la raíz del repositorio,
   no la carpeta en sí. Si `.github` no queda en la raíz, Actions no verá nada.
4. Comprueba que la carpeta `.github` aparece en el repositorio. Es una carpeta oculta y al
   arrastrar archivos desde el explorador puede quedarse fuera. Con GitHub Desktop o `git`
   se sube siempre.

El audio pesa 18,5 MB, así que cabe en la subida web (límite de 25 MB por archivo).

### ¿Público o privado?

| | Público | Privado (plan gratuito) |
|---|---|---|
| Runner estándar | 4 vCPU | 2 vCPU |
| Minutos | sin límite | 2000 al mes; después se cobran |
| Tu canción y tus referencias | cualquiera puede verlas | solo tú |

La película completa necesita mucho más que 2000 minutos de runner privado (ver «Cuánto tarda»).

## 2. Ejecútalo

Abre la pestaña **Actions**, elige un workflow y pulsa **Run workflow**.

| Orden | Workflow | Qué hace | Qué descargas |
|---|---|---|---|
| 1 | `1 · Validar proyecto` | Revisa archivos, audio, planos y código. Se lanza solo al subir cambios. | — |
| 2 | `2 · Construir proyecto y hoja de planos` | Genera el `.blend`, comprueba rig y movimiento y renderiza una imagen de cada plano. | `hoja-de-planos`, `proyecto-blender` |
| 3 | `3 · Producir la película` con `modo = previa` | Toda la película en pequeño y con 6 imágenes por segundo, para revisar ritmo y movimiento. | `pelicula-mp4` |
| 4 | `3 · Producir la película` con `modo = completo` | La película final. | `pelicula-mp4`, `zip-de-produccion` |

No te saltes el paso 3: la animación se ha revisado con imágenes fijas y mediciones, nunca
reproducida en movimiento.

Los resultados (*artifacts*) están al final de la página de cada ejecución. El MP4 es
`pelicula-mp4`; el ZIP con el `.blend`, la película y todo el proyecto es `zip-de-produccion`.

### Opciones de producción

- `calidad`: `alta` (EEVEE, por defecto), `maxima` (Cycles: luz y sombras más realistas, varias
  veces más lento; no se ha medido la película con este perfil) o `rapida` (borrador).
- `cadencia`: `1` renderiza los 24 fotogramas de cada segundo. `2` renderiza 12 y repite cada
  uno: aspecto stop motion más marcado y la mitad de tiempo.
- `lotes`: en `0` se calcula solo. El render se reparte para que ningún trabajo llegue al
  límite de 6 horas.

Si falla algún lote, usa **Re-run failed jobs**: solo repite esos y después monta la película.

### Cuánto tarda

Medido en un solo núcleo, una imagen de 1920×1080 en calidad `alta` tarda unos 164 s.
En un runner de 4 vCPU se **estiman** 1–1,5 minutos por imagen: con cadencia 1, entre 70 y
100 horas de runner, repartidas en 20 trabajos a la vez, unas 4–6 horas de espera. Con
cadencia 2, aproximadamente la mitad. No se ha medido en GitHub.

En un repositorio privado los runners tienen la mitad de núcleos: el consumo es mayor, supera
los minutos gratuitos y el almacenamiento de *artifacts* gratuito puede quedarse corto.

## 3. Qué hay dentro

```
input/          audio, hoja de personaje y storyboard originales
data/           timing_map.json: duración, pulso, frases vocales y metáforas medidas en el audio
config/         shots.json (guion técnico), project_config.json, render_config.json
src/drowzy/     modelo, rig, animación, escenarios, público, microescenas, montaje
scripts/        construir, validar, renderizar, montar y empaquetar
tests/          pruebas sin Blender
.github/        los tres workflows y la preparación del entorno
documentation/  cómo editar la película y qué decisiones se tomaron
```

Versiones: Blender **5.2.5 LTS** (paquete `bpy` de PyPI), Python 3.13, FFmpeg de Ubuntu 24.04.
No usa credenciales ni GitHub Secrets.

### Cómo se construye

`scripts/build_project.py` parte de una escena vacía y crea, en orden: referencias ocultas,
personaje y armadura, micrófono, camerino, pasillo, teatro, público, DJ, las 14 microescenas,
luces, aura y rótulo; después anima cada plano, coloca las cámaras con sus marcadores,
añade las transiciones y el audio empaquetado y guarda `build/INTROSPECTIVO.blend`.

El render produce segmentos H.264, `scripts/assemble_video.py` los une, añade el audio
original en AAC a 320 kb/s y verifica fotogramas, cadencia, duración y pista de sonido.

### Boca y sincronía labial

El personaje **no tiene boca**, por decisión del artista; al interpretar, el micrófono cubre
la zona baja del rostro. El paquete no incluye la letra transcrita.

Para recuperar la boca, pon `"boca": true` en `config/project_config.json`. Se activan 11
formas de boca animadas con los sonidos detectados en la voz aislada (no usa texto). Esa
opción construye y pasa la validación, pero no se ha revisado visualmente con esta versión.

## 4. Abrir y editar en Blender

Descarga `proyecto-blender` y abre `INTROSPECTIVO.blend` con Blender 5.2 LTS. El audio va
dentro del archivo. Cada plano tiene un marcador con su cámara: pulsa reproducir en la línea
de tiempo para verlo. Los cambios hechos a mano se pierden si vuelves a construir; para que
queden, edita `config/shots.json` (ver `documentation/guia_de_produccion.md`).

## 5. Ejecutarlo en tu ordenador (opcional)

Con Python 3.13 y FFmpeg instalados:

```
pip install -r requirements.txt
python scripts/build_project.py
python scripts/validate_project.py --blend build/INTROSPECTIVO.blend
python scripts/render_project.py --modo hojas
```

En Linux sin pantalla, antepón `xvfb-run -a` al último comando.
