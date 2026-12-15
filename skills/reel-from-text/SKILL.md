---
name: reel-from-text
description: Genera un reel 9:16 editable a partir de texto/idea (la IA inventa guion, voz TTS, visuales y motion graphics). Usar cuando el usuario quiera crear un reel desde un tema, idea o guion sin video grabado. Requiere pasar por el router reels-craft (G0/G1). No usar con video raw (ver reel-talking-head).
---

# Texto → Reel

La IA escribe el guion por beats, sintetiza la voz y monta los visuales.

## Herramientas permitidas

`init_project`, `get_project_manifest`, `save_edit_plan`, `preflight_check`, `approve_edit_plan`,
`synthesize_plan_voice`, `build_graphics`, `assemble_reel`, `export_reel`, `qa_report`,
`set_music`, `add_credit`, `search_broll`.

## Pasos

1. **G0 (router):** tema, audiencia, duración, tono, idioma/voz, marca y CTA.
2. **Guion por beats:** escribe el `plan` con `mode="text"`. Cada beat lleva `text` (su frase) e `intent`; el primero es `hook`. Estimación `≈ 2.5 palabras/s`.
3. **G1 (router):** `save_edit_plan` → `preflight_check` → muestra la tabla (incl. guion) → espera aprobación → `approve_edit_plan`.
4. **Voz:** `synthesize_plan_voice` con `voice` (nombre edge-tts, p. ej. `es-ES-AlvaroNeural`, o `gemini:<voz>`). Genera un clip WAV por beat con timestamps por palabra y fija `beatTimes`.
5. **Gráficos:** `build_graphics`. En plantillas con revelado (p. ej. `list`, `steps`, `comparison`), usa `revealOn` con palabras exactas que se dicen en ese beat (se convierten en `revealAt`).
6. **Montaje:** `assemble_reel` (fondo de marca en `V1`, clips TTS en `A1`, gráficos en `V3`, captions en `C1`).
7. **Exportar y revisar:** `export_reel` (`kind="preview"`) → `qa_report` → mira `09_review/hoja_contactos.png` con visión y `informe.md`.

## Regenerar un beat (sin rehacer el resto)

- Voz: `synthesize_plan_voice` con `beatIds=["b04"]` — regenera solo ese clip. Si cambia su duración, los beats siguientes se recolocan solos al montar.
- Si cambias el `text`, vuelve a guardar el plan y pide de nuevo la aprobación: editarlo anula la anterior.
- Luego `build_graphics` con `beatIds=["b04"]` (si ese beat tiene gráfico) y `assemble_reel`. Si falta reconstruir alguno, `assemble_reel` dice cuál.
- No sobrescribas ediciones manuales sin `overwriteEdited=true` y confirmación explícita del usuario.

## Notas

- Sustituir la voz TTS por una grabación propia aún no está automatizado.
- Si las `notes` de `qa_report` avisan de alineación proporcional en algún beat, los subtítulos de ese beat tienen tiempos aproximados.
