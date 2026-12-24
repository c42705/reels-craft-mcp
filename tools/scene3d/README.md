# Escenas 3D combinables

Biblioteca opcional de objetos, movimientos y ambiente. Se usa solo cuando el guion lo pide (ver `docs/DIRECCION_CREATIVA.md`). La escena es un JSON que va en `plan.scene3d`; nadie escribe código para combinar piezas. Se ve solo en los beats con recurso `3d` de `plan.creative`. Motor: `src/reels_craft_mcp/scene3d.py` y `scene_build.py`.

- **Instalar:** `npm ci` en esta carpeta. Necesita Node 18+, ffmpeg y Chrome o Chromium (`REELS_CHROME` si no está en el PATH).
- **Unidades:** 1 = 100 px a la altura de la presentadora (z = 0). x crece a la derecha, y hacia arriba, z hacia la cámara. El centro es 0.
- **Tiempos (`at`):** segundos, `"start"`, `"end"` o una palabra: `{"word": "database", "occurrence": 1, "offset": 0.1, "edge": "start"}`. También admite frases.

| Campo | Contenido |
|---|---|
| `stage` | `floor` (`y`, `front`, `back`, `finish`, o `false`), `wall`, `pattern` (`dots`, `grid`, `stripes`), `light`, `fog` |
| `acts` | `at`, `wall`, `floor`, `text`, `light`, `ease`, `curve`: paleta y luz por acto |
| `camera` | `fov`, `sway` (`x`, `y`, `z`, `speed`), `keys` (`at`, `pos`, `look`, `ease`) |
| `presenter` | `frames` (carpeta con alfa; sin él, en modo raw, el motor recorta a la persona del video), `tint`, `shadow`, `poses` (`at`, `scale`, `x`, `y`, `tilt`, `ease`: 0 corta en seco), `drift` (acercamiento lento), `actions` (gestos, p. ej. `recoil`) |
| `words` | `style` (`anim`: pop, slide, rise, none; `y`, `z`, `font`, `size`, `width`, `height`, `leading`, `tracking`, `upper`…) y `pages` (`"LÍNEA\|LÍNEA"` o `text`, `size`, `y`, `leading`); sin `pages` se generan solas. `native: false` las deja dentro del render |
| `objects` | `mute` (sin sonido automático), `type`, `params`, `pos`, `rot`, `scale`, `on` (`floor` o `free`), `enter`, `exit`, `actions`, `tracks`, `idle` (vaivén continuo: `x`, `y`, `ry`, `rz`, `speed`, `phase`, `hop`), `repeat`, `impact` |
| `particles` | `at`, `pos`, `count`, `colors`, `speed`, `shape`; `move: "settle"` es polvo que cae y se queda hasta `until` |
| `impacts` | `at`, `strength`: golpes de cámara sueltos |
| `lamps` | `pos`, `color`, `reach`, `keys` (`at`, `value`): luces puntuales |
| `sounds` | `auto: false` apaga los sonidos automáticos; `cues`: `at`, `sound` (thud, whoosh, pop, click, tone, chime), `gain`, `f`, `d`, `repeat` |
| `post` | Acabado de cine: `tone` (aces), `exposure`, `saturation`, `contrast`, `warmth`, `bloom` (`strength`, `threshold`), `dof` (`focus`: z del plano nítido, 0 = la persona; `aperture`), `grain`, `vignette`, `chroma`, `keys` (`at` + cualquiera de esos números, cada uno se mezcla solo) y `hits` (`at`, `dur`, `chroma`, `glitch`, `bloom`, `exposure`: golpes cortos). En el preview la piel de la persona no se toca |
| `sdf` | Mundos infinitos dibujados por rayos, detrás de todo: `kind` (`tiles`, `tunnel`, `blobs`, `gyroid`, `grid`), `at`, `until`, `color`, `accent`, `sky` ([arriba, abajo]), `speed`, `y`, `z`, `step`, `height`, `glow`, `fog`. Quita `stage.wall` para verlos |
| `swarms` | Miles de puntos de luz en la tarjeta gráfica (hasta 30 000): `kind` (`flow` de `from` a `to`, `dust`, `burst`, `orbit`, `rain`), `at`, `until`, `count`, `size`, `colors`, `pos`, `box`, `radius`, `tilt`, `speed`, `dur`, `power` |
| `beams` | Haz de luz volumétrica: `from`, `to`, `radius`, `color`, `power`, `keys` (`at`, `value`: se enciende y se apaga) |
| `physics` | Física real (Rapier) para los objetos con `physics` (`drop`, `velocity`, `spin`, `bounce`, `friction`, `density`, `shape`: box o ball; aparecen en `enter.at`, con `move: "none"`): `gravity`, `ground`, `walls`, `front` (pared invisible para que no pasen delante de la persona) y `kicks` (`at`, `pos`, `strength`, `radius`, `up`: empujones) |
| `module` | Piezas propias del video: `export default kit => { kit.object('nombre', p => malla); kit.move('enter', 'nombre', (o, u, k) => {}) }` |

Los tipos, entradas, salidas, gestos y pistas disponibles están en `OBJECTS`, `ENTER`, `EXIT`, `ACTION` y `TRACKS` de `scene3d.py`. Parámetros comunes: `color`, `accent`, `paper`, `ink`, `text`, `size`, `finish` (matte, paper, gloss, rubber, metal, satin, glass), `glow`. `text` puede cambiar con el tiempo: `[{"at": …, "text": …}]`. Las claves de pistas y poses admiten `curve` (out, linear, in, inOut, back).

## En el proyecto

1. `scene3d_catalog`: piezas, movimientos y qué falta en el equipo.
2. `scene3d_stills`: fotogramas de muestra en `09_review/escena3d`, también antes de aprobar el plan.
3. `scene3d_render` `preview`: video plano a 480p sin sonido. `final`: capas y efectos de sonido; pide el plan aprobado.
4. `assemble_reel`: fondo en V3, textos de la pared en V4, presentadora en V5, objetos en V6, gráficos en V7 y sonido 3D en A4.

- **Tiempo de `enter`:** `at` es el momento en que la pieza ya está colocada; el golpe suena ahí.
- **Sin rebote:** `rise` y `slide` admiten `ease: "out"`, para que una pieza no se pase de su sitio y tape la cara.
- **Palabras en la pared:** las que se leen en la pared mientras se dicen no salen en los subtítulos. `captions.srt` las conserva todas. Deja que las páginas se generen solas si no quieres subtítulos sueltos entre frases.
- **Editar en FilmCraft sin renderizar:** textos de la pared (texto, fuente, color, tamaño, posición, duración), posición, escala, color y efectos de cada capa, y volumen. Los textos que van sobre objetos, los colores y los movimientos de las piezas exigen volver a renderizar.
- **Repetir:** solo se dibujan los tramos que cambian. Si cambian los cortes, el recorte de la persona se rehace.
- **Disco:** el motor se detiene antes de empezar si no hay sitio.

**Persona sólida:** `presenter.collide` (`true` o `{columns, depth, z}`) convierte su silueta, cuadro a cuadro, en un cuerpo para la física: lo que cae choca con su cabeza y sus hombros y rueda.
**Texto 3D real:** el objeto `word3d` (letras con volumen, bisel y material, animadas una a una con `anim`: cascade, spin, type, slam, drag; `wave` las mece). Con `physics`, cada letra puede caer y apilarse. Fuente Inter (OFL) incluida; `font3d` admite una .ttf, .otf o .woff del proyecto.
**Materiales nuevos:** `finish` admite también `crystal` y `frosted` (vidrio que refracta), `iridescent`, `chrome` y `lacquer`.

`module` es código que se ejecuta en el navegador local: usa solo archivos revisados.
