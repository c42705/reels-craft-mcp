# Escenas 3D combinables

Biblioteca opcional de objetos, movimientos y ambiente. Se usa solo cuando el guion lo pide (ver `docs/DIRECCION_CREATIVA.md`). La escena es un JSON que va en `plan.scene3d`; nadie escribe código para combinar piezas. Se ve solo en los beats con recurso `3d` de `plan.creative`. Motor: `src/reels_craft_mcp/scene3d.py` y `scene_build.py`.

- **Instalar:** `npm ci` en esta carpeta. Necesita Node 18+, ffmpeg y Chrome o Chromium (`REELS_CHROME` si no está en el PATH).
- **Unidades:** 1 = 100 px a la altura de la presentadora (z = 0). x crece a la derecha, y hacia arriba, z hacia la cámara. El centro es 0.
- **Tiempos (`at`):** segundos, `"start"`, `"end"` o una palabra: `{"word": "database", "occurrence": 1, "offset": 0.1, "edge": "start"}`. También admite frases.

| Campo | Contenido |
|---|---|
| `stage` | `floor` (`y`, `front`, `back`, `finish`, o `false`), `wall`, `pattern` (`dots`, `grid`, `stripes`), `light`, `fog` |
| `acts` | `at`, `wall`, `floor`, `text`, `light`: paleta y luz por acto |
| `camera` | `fov`, `sway`, `keys` (`at`, `pos`, `look`, `ease`) |
| `presenter` | `frames` (carpeta con alfa; sin él, en modo raw, el motor recorta a la persona del video), `tint`, `shadow`, `poses` (`at`, `scale`, `x`, `y`, `tilt`) |
| `words` | `style` (`anim`: pop, slide, rise, none; `y`, `z`, `font`, `upper`…) y `pages` (`"LÍNEA\|LÍNEA"`); sin `pages` se generan solas |
| `objects` | `type`, `params`, `pos`, `rot`, `scale`, `on` (`floor` o `free`), `enter`, `exit`, `actions`, `tracks`, `repeat`, `impact` |
| `particles` | `at`, `pos`, `count`, `colors`, `speed`, `shape` |
| `module` | Piezas propias del video: `export default kit => { kit.object('nombre', p => malla); kit.move('enter', 'nombre', (o, u, k) => {}) }` |

Los tipos, entradas, salidas, gestos y pistas disponibles están en `OBJECTS`, `ENTER`, `EXIT`, `ACTION` y `TRACKS` de `scene3d.py`. Parámetros comunes: `color`, `accent`, `paper`, `ink`, `text`, `size`, `finish` (matte, paper, gloss, rubber, metal, satin, glass), `glow`.

## En el proyecto

1. `scene3d_catalog`: piezas, movimientos y qué falta en el equipo.
2. `scene3d_stills`: fotogramas de muestra en `09_review/escena3d`, también antes de aprobar el plan.
3. `scene3d_render` `preview`: video plano a 480p sin sonido. `final`: capas y efectos de sonido; pide el plan aprobado.
4. `assemble_reel`: fondo, presentadora y objetos en V3, V4 y V5, gráficos en V6 y sonido 3D en A4.

- **Tiempo de `enter`:** `at` es el momento en que la pieza ya está colocada; el golpe suena ahí.
- **Palabras en la pared:** las que se leen en la pared mientras se dicen no salen en los subtítulos. `captions.srt` las conserva todas. Deja que las páginas se generen solas si no quieres subtítulos sueltos entre frases.
- **Repetir:** solo se dibujan los tramos que cambian. Si cambian los cortes, el recorte de la persona se rehace.
- **Disco:** el motor se detiene antes de empezar si no hay sitio.

`module` es código que se ejecuta en el navegador local: usa solo archivos revisados.
