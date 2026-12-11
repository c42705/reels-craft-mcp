---
name: behind-person-comp
description: Crea composiciones editables en EffectCraft (.ecproj) con texto animado detras de la persona hablante usando recorte RGBA real generado por reels-craft MCP.
---

# Texto Detrás de la Persona en EffectCraft (.ecproj)

## Cuándo usar
Cuando el usuario quiera un hook o título grande animado **detrás de la persona** sin pantalla verde física.

## Pasos
1. **Recortar persona con canal alfa real (`qtrle/argb`):**
   - Llama a `reels-craft.person_cutout_alpha(mediaPath, inSec, outSec, behindText="...")`.
   - Nota el campo `alphaMovPath` (`.mov` con alfa transparente real) y `yRatio` (altura recomendada detrás de la cabeza/hombros, típicamente `0.22–0.32`).
2. **Construir composición en `effectcraft` MCP (`--autosave` o `--bridge`):**
   - Crea o abre una composición `1080×1920 @ 30fps` con la duración del segmento (`duration`).
   - Orden de capas (de abajo hacia arriba):
     1. **Fondo:** clip original (`mediaPath`, recortado a `[inSec, outSec]`) + opcionalmente un leve desenfoque o viñeta.
     2. **Capa de texto:** texto en negrita (`Inter Black`, tamaño `110–140 px`, color `#B2DD4C` o marca del usuario) posicionado en `y = yRatio * 1920`, con animación de entrada (escala / tracking / opacidad con keyframes editables).
     3. **Primer plano:** `alphaMovPath` alineado al `0.0s` de la comp (EffectCraft respeta el canal alfa RGBA nativo sin necesitar chroma key).
3. **Verificación visual obligatoria:**
   - Renderiza 1 frame medio con `render-frame` de EffectCraft a `.png` y confirma visualmente que el texto aparece **detrás** de la persona y el fondo original se mantiene limpio.
4. **Entrega:**
   - Guarda el `.ecproj` editable (para que el usuario o su equipo ajuste tipografía, color o keyframes en ArtCraft) y/o impórtalo en FilmCraft.
