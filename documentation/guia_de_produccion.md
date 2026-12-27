# Guía de producción

## Cambiar planos

Cada línea de `config/shots.json` es un plano:

| Campo | Significado |
|---|---|
| `t` | Segundo de la canción en que empieza. El corte se ajusta al pulso si está a menos de 0,22 s. |
| `ajustar` | `false` para respetar `t` exacto. |
| `set` | `camerino`, `pasillo`, `teatro` o una microescena. |
| `camara` | Posición inicial y final: `[x, y, z, objetivo x, y, z, focal en mm]`, en metros desde el centro del espacio. |
| `f` | Diafragma: cuanto menor, más desenfoque. |
| `accion`, `en` | Qué hace Drowzy y dónde se coloca `[x, y, giro en grados]`. |
| `espera` | Parte del plano (0–1) con la cámara quieta antes de moverse. |
| `transicion`, `fundido_entrada`, `fundido_salida` | Fundidos. |

Los planos 05, 07, 09, 13, 14 y 31 marcan acciones (aguja, micrófono, soporte, gorra, cambio
de mano y cortinas): se pueden mover en el tiempo, pero no borrar.

`preroll_segundos` en `project_config.json` añade un prólogo sin sonido antes de la canción y
reparte en él los planos anteriores a la voz. La canción no se corta. Con 8 s construye y
valida; no se ha renderizado.

## Animación

- Las poses se escriben a 12 por segundo; la cámara se mueve a 24.
- Brazos y piernas usan IK; columna, cuello, cabeza y dedos, FK.
- El micrófono es un objeto propio y las manos lo siguen con las restricciones `agarre` y
  `agarre_giro`, cuya influencia está animada.
- En el `.blend` hay acciones reutilizables de la armadura (`Drowzy_Caminata`,
  `Drowzy_Ajuste_Gorra`, `Drowzy_Cambio_Microfono`, etc.).
- La lógica de cada acción está en `src/drowzy/animation.py` (funciones `act_…`).

## Cambiar la canción

`scripts/analyze_audio.py` (dependencias en `requirements-analysis.txt`; descarga unos 170 MB
de modelos) vuelve a medir duración, pulso, voz y momentos de las metáforas. Después hay que
revisar a mano los tiempos de `shots.json`.

## Decisiones respecto al encargo original

- **Sin boca ni sincronía labial**, por petición posterior del artista.
- **Apertura rápida.** La voz entra a los 9,5 s, así que los planos 01–07 comparten ese tiempo.
- **Microescenas en el orden en que suenan**, no en la numeración del storyboard. El muro va
  hacia el segundo 31 y la bocina hacia el 103.
- **La entrada al teatro (06) va antes del DJ (05)**, para pasar de la aguja al micrófono.
- Se añadieron planos de interpretación entre metáforas y microescenas para la tormenta, los
  mundos, la página, la introspección, el grupo, el equilibrio, el futuro, el interior y las alas.
- **Motor EEVEE** por software en lugar de Cycles: se ve muy parecido y es varias veces más
  rápido sin GPU. Cycles sigue disponible como `maxima`.
- El storyboard y la hoja de personaje van dentro del `.blend` solo como referencia oculta.
- El modelo es una interpretación generada por código de la hoja de personaje, no una
  escultura idéntica. El público y las figuras pequeñas son más sencillos que Drowzy.

## Control de calidad

`scripts/validate_project.py --blend …` comprueba huesos e IK, que la malla se deforme al
mover el rig, cámaras y marcadores, audio e imágenes empaquetados, referencias excluidas y, en
todo el timeline, manos fuera de alcance, saltos de codo, manos o micrófono dentro de la cabeza.

No comprueba el gusto, el ritmo ni las intersecciones de ropa. Para eso, mira la producción en
modo `previa` antes de lanzar la completa.
