---
name: reel-motion-graphics
description: Genera y actualiza plantillas explicativas de motion graphics editables en EffectCraft (.ecproj) con render alfa versionado. Usar cuando el usuario quiera listas con revelado, contadores, comparativas, pasos, callouts o títulos. Requiere pasar por el router reels-craft (G0/G1). Para actualizar un gráfico ya construido, usa refresh_graphic_render.
---

# Motion graphics (plantillas)

Cada `graphic` del plan usa una plantilla declarativa que `build_graphics` convierte en `.ecproj` editable + render ProRes 4444 alfa.

## Herramientas permitidas

`build_graphics`, `refresh_graphic_render`, `assemble_reel`, `qa_report`, `export_reel`,
y (vía MCP `effectcraft`) editar el `.ecproj` directamente.

## Plantillas (`template` → `params`)

| `template` | `params` |
|---|---|
| `title` | `title`, `subtitle?` |
| `list` | `title`, `items[2-4]`, `revealOn?[palabra o frase dicha por punto]` o `revealAt?[s]` |
| `counter` | `value`, `label`, `from?`, `prefix?`, `suffix?`, `decimals?` |
| `comparison` | `leftTitle`, `leftText`, `rightTitle`, `rightText`, `revealOn?[palabra que muestra la segunda tarjeta]` |
| `steps` | `title`, `steps[2-4]`, `revealOn?[palabra o frase dicha por paso]` o `revealAt?[s]` |
| `callout` | `text`, `target?[x,y]` (solo si hay algo que señalar en la imagen) |
| `text_behind` | `text`, `cutout` (WebM de `person_cutout_alpha`), `headTop` (`headBand.topRatio` de esa tool) |

- `revealOn` acepta una palabra o frase que se dice en ese beat; se convierte en `revealAt` (segundos dentro del gráfico).
- Para `callout.target`, `x` debe quedar en `110–910` e `y` en `980–1190`.
- **Sobre vídeo (modo raw)** la cara queda siempre libre: `list`, `comparison` y `steps` ocupan toda la pantalla con fondo de marca; el resto se coloca debajo de la cara. Ajusta con `layout` (`below_face`/`fullscreen`) y `faceBottom` (píxel donde acaba la barbilla, por defecto 890).
- `text_behind` requiere `cutout` (ver `reel-hook-behind`).

## Persona mezclada con gráficos (`presenter`)

El motor recorta a la persona en ese tramo y arma la composición con capas nativas. No hay que preparar nada: solo `technique`, sus campos y las palabras en las que ocurre. Solo para video grabado.

| `technique` | Campos | Úsala cuando el guion… |
|---|---|---|
| `word_behind` | `text`, `on` | tiene una palabra clave que resume la idea |
| `orbit` | `items[3-6]{text, on}` | enumera ideas cortas |
| `freeze` | `text`, `on` | da un giro, duda o señala un error |
| `panel` | `title`, `items[2-5]{label, value, on, display?}` | compara cifras |
| `shoulder` | `left{title, text, on}`, `right{…}` | contrasta antes y después |
| `backdrop` | `scenes[1-5]{image o color, text?, on}` | pasa por varias situaciones o lugares |
| `shape_match` | `items[2-5]{image o text, color, on}` | usa una analogía o una transformación |
| `marker` | `text`, `on`, `mark` (`circle`/`underline`/`strike`), `markOn`, `replacement?` | corrige o subraya una afirmación |
| `overload` | `items[4-10]` textos, `on`, `until`, `clearOn?` | habla de saturación o exceso |
| `shatter` | `text`, `on`, `breakOn` | algo se pierde, se rompe o deja de valer |
| `paper` | `text` (2-9 letras), `on` | pide un tono lúdico o editorial |

- `on` y los demás momentos: segundos o `{"word": "hunch"}`. El golpe cae dos fotogramas antes de la palabra.
- `panel` y `shoulder`: solo cifras que la persona diga o que el cliente confirme. `panel` necesita números.
- Que el tramo empiece un poco antes de la palabra: el efecto arranca sobre la toma normal.
- No más de una técnica por frase, ni la misma como protagonista en dos videos seguidos. La elección sigue la regla «Elegir las técnicas» de `reels-craft`.
- Los recortes quedan en `05_cutouts/<gráfico>_persona.webm`. Si cambian los cortes, el motor pide reconstruir el gráfico.

```json
{"template": "presenter", "params": {"technique": "freeze", "text": "HUNCH?", "on": {"word": "hunch"}}}
```

### Momentos que siguen la mano

Después de `analyze_gestures`, cualquier momento de `presenter` o `scene` puede ser `{"word": "drama", "gesture": true}`: ocurre en el movimiento de mano más fuerte a menos de 0,7 s de esa palabra. Además, la dirección de la mano manda en:

- `overload.clearOn`: los avisos salen volando hacia donde va la mano.
- `shatter.breakOn`: la palabra se rompe empujada desde el lado de la mano.
- `backdrop.scenes[].on`: el escenario nuevo entra empujado por la mano.

Si no hay gesto cerca, el plan da error y lo explica; no inventes uno.

## Escena 3D nativa (`scene`)

`params.objects` es una lista de piezas; cada una será una capa con su `name` (usa nombres que entienda una persona).

- `kind`: `cube`, `sphere`, `cylinder`, `cone`, `torus`, `plane`, `text` (con volumen), `slab` (tarjeta redondeada) o `group` (mueve sus `children` juntos; sus posiciones son relativas al grupo).
- `keys`: animación, `{"position": [[tiempo, valor], ...]}`. También `scale`, `rotationX/Y/Z`, `orientation` y `opacity`.
- `tiempo`: segundos desde el inicio del gráfico, `"start"`, `"end"` o, mejor, una palabra dicha: `{"word": "minutes", "occurrence": 1, "offset": -0.1}`.
- Coordenadas en píxeles de 1080×1920: X a la derecha, Y **hacia abajo**, Z hacia el fondo. `camera` y `lights` son opcionales.
- Deja libre la cara y termina los objetos por encima de y≈1290, donde empiezan los subtítulos. `qa_report` avisa si la escena tapa la cara, pero no si pisa los subtítulos: míralo en el preview.
- No copies la escena de otro video: cada reel tiene su propio mundo visual.
- Las sombras suaves son lo más caro de dibujar. Sin tarjeta gráfica puede tardar unas diez veces más.

```json
{"template": "scene", "params": {"objects": [
  {"name": "Carta", "kind": "group", "position": [540, 1100, 0],
   "keys": {"rotationY": [[{"word": "question", "offset": -0.2}, 180], [{"word": "question", "offset": 0.3}, 0]]},
   "children": [
     {"name": "Papel", "kind": "slab", "width": 290, "height": 380, "depth": 22, "color": "#F5F1E6"},
     {"name": "Signo", "kind": "text", "text": "?", "size": 280, "color": "#E9573F", "position": [0, 0, -22]}]}]}}
```

## Flujo de construcción

1. En el `plan`, cada beat lleva `graphic: {template, params}` (ver router `reels-craft`).
2. G1 (router): aprobar el plan.
3. `build_graphics` (opcional `beatIds=[]` para reconstruir solo algunos). Conserva `.ecproj` editados a mano salvo `overwriteEdited=true`.

## Actualizar un gráfico ya construido

1. Edita el `.ecproj` a mano (en EffectCraft) o vía MCP `effectcraft` y guarda.
2. `refresh_graphic_render` con `graphicId` → renderiza `vNNN+1` con alfa y re-vincula el clip en `V3` del `.fcproj` conservando posición y duración.
3. Las posiciones editadas a mano no se miden en el QA (aparecen en las notas del informe); revisa las safe zones a ojo (`09_review/hoja_contactos.png`).

## Notas

- El `graphicId` se genera como `<beatId>_<template>` con guiones en la plantilla (p. ej. `b03_list`, `b01_text-behind`).
- El render usa ProRes 4444 RGBA (`straight`); `background` (modo texto) es opaco.
