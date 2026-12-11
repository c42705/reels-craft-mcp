---
name: raw-to-reel-artcraft
description: Orquesta reels-craft MCP + filmcraft MCP para convertir un video raw (.MOV/.MP4) en un proyecto editable de FilmCraft (.fcproj) con corte de silencios, audio -14 LUFS, subtitulos SRT, B-roll y preview MP4.
---

# Raw a Reel Editable en FilmCraft (.fcproj)

## Prerrequisitos
- MCP activos: `reels-craft` y `filmcraft`.
- Archivo fuente local (`.MOV` o `.MP4`).

## Flujo paso a paso
1. **Inspeccionar fuente:**
   - Llama a `reels-craft.probe_media(mediaPath)` para conocer duración, resolución, fps y codec.
2. **Preprocesar con IA (sin pérdida y con -14 LUFS):**
   - Llama a `reels-craft.auto_cut_raw(mediaPath, language="es")`.
   - Obtendrás:
     - `segments`: intervalos `[sourceStart, sourceEnd]` con voz activa.
     - `normalizedAudioPath`: archivo WAV normalizado a `-14 LUFS`.
     - `srtPath`: subtítulos sincronizados al audio compactado.
3. **Montar proyecto editable en `filmcraft`:**
   - Usa las herramientas de `filmcraft` MCP (en `--headless --save-as salida.fcproj` o `--bridge` si FilmCraft está abierto):
     - Crear secuencia vertical `1080×1920 @ 30fps`.
     - Importar `mediaPath`, `normalizedAudioPath` y `srtPath`.
     - Insertar cada segmento `[sourceStart, sourceEnd]` de `segments` de forma contigua en `V1` (silenciando el audio original del `.MOV`).
     - Colocar `normalizedAudioPath` en `A1` (`00:00:00:00`).
     - Importar `srtPath` en la pista de subtítulos / captions.
4. **Enriquecer (opcional según el brief):**
   - Si el video es horizontal (`width > height`): llama primero a `reels-craft.auto_reframe_9x16`.
   - Para B-roll de apoyo: llama a `reels-craft.search_broll(query, mediaType="video")` e inserta los MP4 devueltos en `V2` en momentos clave.
   - Si se pide efecto texto detrás del sujeto: usa `reels-craft.person_cutout_alpha` (ver skill `behind-person-comp`) e importa `alphaMovPath` (`.mov` RGBA real).
5. **Entregar:**
   - Guarda el proyecto editable `.fcproj` y exporta un MP4 de revisión rápida (p. ej. `--scale 0.5`) para previsualizar.
