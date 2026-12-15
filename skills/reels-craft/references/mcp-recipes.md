# Recetas y Capacidades Verificadas de FilmCraft y EffectCraft MCP

> Inventario verificado contra **FilmCraft `v0.21.1`** (17 tools MCP, 748 comandos) y **EffectCraft `v0.26.0`** (27 tools MCP, 766 comandos).

---

## 1. FilmCraft (`filmcraft` MCP — `v0.21.1`)

### Matriz de capacidades (Mapa canónico de pistas)

| Capacidad | Soportado | Comando(s) exacto(s) |
|---|---|---|
| Crear proyecto y secuencia `1080×1920` | Sí | `file.newProject`, `file.newSequence` (`video: 4, audio: 3`) |
| Importar media | Sí | Tool MCP `media_import` (rutas absolutas MP4/MOV/WAV/PNG) |
| Pistas deshabilitadas/muteadas y renombradas (`V4_alt`) | Sí | `timeline.setTrack` (`track`, `name`, `enabled: false`, `muted: true`, `label`) |
| Colocar rangos exactos de fuente (`V1` y `A1` alineados) | Sí | `timeline.place` (`item`, `track`, `seconds`, `sourceIn: {seconds}`, `duration: {seconds}`, `video`, `audio`) |
| Enlazar clips (`V1` + `A1`) | Sí | `clip.link` (`clips: [v_id, a_id]`) |
| Renombrar clips (`b01 · AROLL · ...`) | Sí | `clip.rename` (`clip`, `name`) |
| Marcadores de beats en timeline | Sí | `markers.add` / `markers.addRange` (`time`/`durationFrames`, `name`, `comment`, `color`) |
| Keyframes de transform (punch-ins / auto-reframe) | Sí | `effects.setParam` (`effect: "motion"`, `param`, `value`, `time`, `keyframe: true`) + `effects.setInterpolation` (`bezier`/`easeOut`) |
| Keyframes de volumen / ducking editable | Sí | `mixer.setKeyframe` (`strip: "A3"`, `time`, `value`) y `essentialSound.generateDucking` |
| Captions nativos editables + export `.srt` | Sí | `captions.newTrack`, `captions.import`, `captions.add`, `captions.setStyle`, `captions.setText`, `captions.export` |
| Re-vincular render actualizado (`v001` → `v002`) | Sí | `media.relink` (`item`, `path`, `force: true`) |
| Guardar `.fcproj` | Sí | `file.saveAs` (`path`) / `file.save` |
| Exportar preview/final con loudness `-14 LUFS` | Sí | `file.exportMedia` (`path`, `format: "h264"`, `loudnessLufs: -14`, `burnCaptions`, `wait: true`) |
| Verificación visual de frame | Sí | Tool MCP `render_frame` (`seconds`) → PNG |
| Transacción atómica (undo limpio) | Sí | Tool MCP `command_batch` (`steps: [{id, params}]`, `stop_on_error: true`) |

### Receta base: crear timeline maestro `.fcproj`

```json
// 1. Crear proyecto + secuencia 9:16 con 4 pistas de video (V1..V4) y 3 de audio (A1..A3)
{"id": "file.newProject", "params": {"name": "soc602"}}
{"id": "file.newSequence", "params": {"name": "Main_9x16", "width": 1080, "height": 1920, "fps": 30, "video": 4, "audio": 3}}

// 2. Renombrar pistas y deshabilitar V4_alt
{"id": "timeline.setTrack", "params": {"track": "V1", "name": "V1_Aroll"}}
{"id": "timeline.setTrack", "params": {"track": "V2", "name": "V2_Broll"}}
{"id": "timeline.setTrack", "params": {"track": "V3", "name": "V3_Graphics"}}
{"id": "timeline.setTrack", "params": {"track": "V4", "name": "V4_alt", "enabled": false}}
{"id": "timeline.setTrack", "params": {"track": "A1", "name": "A1_Voice"}}
{"id": "timeline.setTrack", "params": {"track": "A2", "name": "A2_SFX"}}
{"id": "timeline.setTrack", "params": {"track": "A3", "name": "A3_Music"}}

// 3. Colocar segmento de A-roll en V1 (solo video) + voz limpia alineada en A1 (solo audio)
{"id": "timeline.place", "params": {"item": "<raw_id>", "track": "V1", "seconds": 0.0, "sourceIn": {"seconds": 1.20}, "duration": {"seconds": 3.40}, "video": true, "audio": false}}
{"id": "timeline.place", "params": {"item": "<voice_full_id>", "track": "A1", "seconds": 0.0, "sourceIn": {"seconds": 1.20}, "duration": {"seconds": 3.40}, "video": false, "audio": true}}

// 4. Importar captions y aplicar preset educativo (safe zone universal 1220–1420 px)
{"id": "captions.import", "params": {"path": "/abs/path/06_captions/captions.srt", "name": "S1_Captions", "language": "es"}}
{"id": "captions.setStyle", "params": {"track": "C1", "font": "Inter", "fontStyle": "Bold", "size": 36, "color": "#FFFFFF", "background": false, "outline": 3.4, "outlineColor": "#0B1120", "align": "center", "anchor": "bottom", "margin": 0.2646, "lineSpacing": 1.15}}

// 5. Guardar proyecto y exportar preview
{"id": "file.saveAs", "params": {"path": "/abs/path/07_edit/soc602.fcproj"}}
{"id": "file.exportMedia", "params": {"path": "/abs/path/08_exports/preview_v001.mp4", "format": "h264", "crf": 23, "burnCaptions": true, "wait": true}}
```

### Peculiaridades verificadas en E2E (FilmCraft `v0.21.1`)
- **`media_import`** devuelve `{"items": [id1, id2, ...], "errors": []}` en el **mismo orden** que `paths`; usar esos IDs directamente en `timeline.place`.
- **`captions.setStyle`:** `background` viene `true` por defecto (caja oscura semitransparente); pasar `"background": false` para captions limpios. **`size` y `outline` son relativos a 1080 líneas:** en `1080×1920` se ven multiplicados por `1.78` (`size: 36` son `64 px`). Con `margin: 0.2646`, 2 líneas de `64 px` quedan dentro de `1220–1420 px`.
- **Subtítulos contiguos:** si el final de uno coincide con el inicio del siguiente, `captions.add` puede fallar con `a caption already covers this time`; acorta medio milisegundo.
- **Idioma:** transcribir con el idioma equivocado produce texto sin sentido sin dar error. Usa `language: "auto"` y revisa `languageWarning`.
- **Portabilidad:** el `.fcproj` guarda rutas relativas; la carpeta se puede mover completa.
- **ProRes 4444 RGBA en `V3`:** FilmCraft decodifica nativamente los renders `ProRes 4444` (`channels: "rgba"`, `color: "straight"`) de EffectCraft con transparencia real sobre `V1`.
- **`media.relink` (`force: true`):** actualiza el clip en `V3` de `v001.mov` a `v002.mov` conservando posición y duración sin tocar el timeline.

---

## 2. EffectCraft (`effectcraft` MCP — `v0.26.0`)

### Matriz de capacidades

| Capacidad | Soportado | Comando(s) exacto(s) |
|---|---|---|
| Crear proyecto y comp `1080×1920` | Sí | `open_project {"new": true}` + `comp.new` (`width: 1080, height: 1920, frameRate: 30, duration`) |
| Importar media (`person_alpha.mov` RGBA) | Sí | `file.import` (`paths: [...]`) + `layer.addItem` (`item`, `index`, `time`, `in`, `out`) |
| Capa de texto editable con tipografía de marca | Sí | `layer.newText` / `layer.setText` (`text`, `font`, `style`, `size`, `fill`, `stroke`, `position`, `justify`) |
| Animadores de texto y presets | Sí | `layer.addTextAnimator`, `layer.applyTextPreset` (`fadeUpCharacters`, `bounceInWords`, `trackingIn`, etc.) |
| Keyframes + curvas Bezier | Sí | `prop.addKey` (`layer`, `path`, `time`, `value`) + `keys.interpolation` (`bezier`) + `keys.velocity` |
| Expresiones JS | Sí | `prop.setExpression` (`layer`, `path`, `expression`) |
| Plantillas `.ectemplate` y Essential Graphics | Sí | `essential.addProperty`, `essential.exportTemplate`, `templates.create` |
| Render con canal alfa real (`ProRes 4444` RGBA) | Sí | `renderQueue.add` (`format: "prores"`, `proresProfile: "4444"`, `channels: "rgba"`, `color: "straight"`, `includeProjectLink: true`, `output`) + `renderQueue.render` (`wait: true`) |
| Guardar `.ecproj` editable | Sí | Tool MCP `save_project` (`path`) |
| Verificación visual de frame | Sí | Tool MCP `render_frame` (`time`) → PNG |
| Transacción atómica (1 paso undo) | Sí | Tool MCP `batch` |

### Receta base: Hook "Texto detrás de la persona" con render alfa (para `V3` de FilmCraft)

> **Nota de composición:** El render lleva **solo texto + persona recortada** sobre fondo transparente (alfa). El fondo original sale de `V1` en FilmCraft, de modo que la corrección de color de `V1` sigue aplicando.
>
> **Peculiaridad verificada en E2E (EffectCraft `v0.26.0`):** En modo headless/software, EffectCraft **no decodifica** video `qtrle/argb` ni `prores_ks` como footage de entrada; **sí importa secuencias PNG RGBA** (`"sequence": true`, `"frameRate": 30`) con alfa perfecto (`unlabeledAlpha: []`). `person_cutout_alpha` genera automáticamente `pngSequenceFirstFrame` (`frame_0001.png`) con `workWidth=540` (borde nítido en pelo, lentes y hombros a `1080×1920`).

```json
// 1. Nueva comp 9:16 con la duración del hook
{"id": "comp.new", "params": {"name": "b01_hook", "width": 1080, "height": 1920, "frameRate": 30, "duration": 3.5}}

// 2. Importar secuencia PNG RGBA (frame_0001.png con sequence: true)
{"id": "file.import", "params": {"paths": ["/abs/path/05_cutouts/frames/frame_0001.png"], "sequence": true, "frameRate": 30}}

// 3. Crear capa de texto en zona de hook (y = yRatio * 1920, dentro de 220..680 px)
{"id": "layer.newText", "params": {"text": "AI CASE STUDY", "name": "b01 · TXT · Hook", "position": [540, 500], "font": "Inter", "style": "Black", "size": 124, "fill": "#B2DD4C", "justify": "center"}}

// 4. Colocar secuencia de persona recortada ENCIMA del texto (index: 1 = capa superior, item = id devuelto por file.import)
{"id": "layer.addItem", "params": {"item": 2, "index": 1, "time": 0.0}}

// 5. Guardar .ecproj editable + renderizar ProRes 4444 RGBA con alfa straight
// (save_project tool -> /abs/path/04_graphics/b01_hook/b01_hook.ecproj)
{"id": "renderQueue.add", "params": {"comp": "b01_hook", "format": "prores", "proresProfile": "4444", "channels": "rgba", "color": "straight", "includeProjectLink": true, "audio": "off", "output": "/abs/path/04_graphics/b01_hook/renders/b01_hook_v001.mov"}}
{"id": "renderQueue.render", "params": {"wait": true}}
```
