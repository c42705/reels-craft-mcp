---
name: reel-talking-head
description: Convierte un video raw de persona hablando (.MOV/.MP4) en un reel 9:16 editable. Usar cuando el usuario tenga un video grabado y quiera cortar silencios, limpiar voz a -14 LUFS, subtitular y montar el .fcproj con B-roll, gráficos y música. Requiere pasar por el router reels-craft (G0/G1). No usar para texto/idea (ver reel-from-text) ni solo para texto detrás (ver reel-hook-behind).
---

# Raw → Reel (persona hablando)

Requiere el plan aprobado por el usuario (router `reels-craft`, G1).

## Herramientas permitidas

`init_project`, `get_project_manifest`, `probe_media`, `auto_cut_raw`, `analyze_source`, `transcribe_media`, `correct_transcript`,
`save_edit_plan`, `preflight_check`, `approve_edit_plan`, `build_graphics`, `assemble_reel`,
`export_reel`, `qa_report`, `set_music`, `add_credit`, `search_broll`, `auto_reframe_9x16`, `voice_enhance_lufs`;
solo con beats 3D: `scene3d_catalog`, `scene3d_stills`, `scene3d_render`.

## Pasos

1. **Corta y alinea (antes de planificar beats):**
   - `auto_cut_raw` con `mediaPath`, `language="auto"` y `projectDir`. Devuelve `segments` (intervalos `[sourceStart, sourceEnd]`), `retakes`, `fillers`, `words`, `cues` y `languageWarning`.
   - Revisa `languageWarning`: si el idioma detectado no es el esperado, regenera con `language=<código>` o pregunta.
   - `analyze_source` con `projectDir`: detecta con YuNet (local) si hay una persona en pantalla y recomienda `reframe`, `fit` o `auto`.
2. **Revisa la transcripción:** lee el texto de `segments` y corrige nombres propios y términos mal oídos con `correct_transcript` (`corrections=[{heard, correct}]`). Si no sabes qué se dijo, pregunta.
3. **Planifica beats sobre los límites de los cortes:**
   - Cada beat debe empezar/terminar en un límite de `segments` (no a mitad de un segmento).
   - Fija `framing` y `personality` en el plan según el guion y el resultado de `analyze_source` (ver "Encuadre y personalidad" en `reels-craft`). No recortes por defecto.
   - Las tomas descartadas (`retakes`) van solas a `V4_alt` al montar. El primer beat es el `hook`.
4. **G1 (router):** `save_edit_plan` → `preflight_check` → muestra la tabla → espera aprobación → `approve_edit_plan`.
5. **Gráficos:** `build_graphics` (crea `.ecproj` + render alfa para cada `graphic` del plan).
   - Si el plan tiene beats 3D: `scene3d_render` con `mode="final"` (recorta a la persona, dibuja las capas y crea su sonido). Ver "Escenas 3D" en `reels-craft`.
6. **Montaje:** `assemble_reel` (A-roll en `V1` + voz enlazada en `A1`, B-roll en `V2`, gráficos en `V3`, `V4_alt` deshabilitada, SFX en `A2`, música en `A3`, captions en `C1`).
7. **Exportar y revisar:** `export_reel` (`kind="preview"`) → `qa_report` → mira `09_review/hoja_contactos.png` con visión y `informe.md`.

## Notas

- `auto_cut_raw` normaliza la voz a `-14 LUFS` (`voiceCleanFullPath`) alineada 1:1 con la fuente; los clips de `A1` usan los mismos `in/out` que `V1` y quedan enlazados.
- No sobrescribas ediciones manuales: `assemble_reel` se niega salvo `overwriteEdited=true` con confirmación explícita del usuario.