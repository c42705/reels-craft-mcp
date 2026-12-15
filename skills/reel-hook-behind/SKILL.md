---
name: reel-hook-behind
description: Crea el hook con texto animado detrás de la persona hablante, con canal alfa real (sin pantalla verde). Usar cuando el usuario quiera un título grande detrás del sujeto en un tramo del video. Requiere pasar por el router reels-craft (G0/G1). El recorte y el texto se integran vía EffectCraft (render alfa) y FilmCraft (V3).
---

# Hook: texto detrás de la persona

El texto queda detrás de la persona usando recorte RGBA neuronal (`person_cutout_alpha`).

## Herramientas permitidas

`init_project`, `get_project_manifest`, `save_edit_plan`, `preflight_check`, `approve_edit_plan`,
`person_cutout_alpha`, `build_graphics`, `assemble_reel`, `export_reel`, `qa_report`, `refresh_graphic_render`.

## Pasos

1. **Elige un rango continuo de la fuente** (sin cortes internos) para el hook, y sobre un único segmento sin cortar.
2. **Recorta la persona:**
   - `person_cutout_alpha` con `mediaPath`, `inSec`, `outSec` y `projectDir`.
   - Anota `pngSequenceFirstFrame` (PNG RGBA) y `headBand.topRatio` (altura de la coronilla).
3. **Planifica el beat:** en el `plan`, crea un beat `hook` cuyo `graphic` usa la plantilla `text_behind`:
   - `template: "text_behind"`, `params: {"text": "...", "cutoutFirstFrame": "<ruta del PNG>", "headTop": <headBand.topRatio>}`.
   - `start`/`end` van en tiempo de **timeline** e `inSec`/`outSec` en tiempo de la **fuente**. Deben cubrir el mismo instante y durar lo mismo, dentro de un único segmento `s` del manifiesto: `inSec = s.sourceStart + (start - s.start)`.
4. **G1 (router):** `save_edit_plan` → `preflight_check` → aprobación → `approve_edit_plan`.
5. **Construir:** `build_graphics` — crea el `.ecproj` (texto + persona recortada encima) y el render ProRes 4444 alfa.
6. **Montar:** `assemble_reel` coloca el render en `V3`; el fondo original sale de `V1`, así la corrección de color de `V1` sigue aplicando.
7. **Revisar:** `export_reel` (`kind="preview"`) → `qa_report` → mira `09_review/hoja_contactos.png` con visión.

## Notas

- El render incluye solo las capas sobre el fondo (texto + persona) con alfa; no incluye el fondo original.
- Si el usuario edita el `.ecproj`, ejecuta `refresh_graphic_render` con `graphicId` para re-renderizar `vNNN+1` y re-vincular en `V3` conservando posición y duración.
- Si alguien mueve el corte de `V1` bajo el hook, el recorte deja de coincidir y `qa_report` **no** lo detecta: repite el recorte y el gráfico.
