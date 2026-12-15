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
| `text_behind` | `text`, `cutoutFirstFrame` (PNG RGBA de `person_cutout_alpha`), `headTop` (`headBand.topRatio` de esa tool) |

- `revealOn` acepta una palabra o frase que se dice en ese beat; se convierte en `revealAt` (segundos dentro del gráfico).
- Para `callout.target`, `x` debe quedar en `110–910` e `y` en `980–1190`.
- **Sobre vídeo (modo raw)** la cara queda siempre libre: `list`, `comparison` y `steps` ocupan toda la pantalla con fondo de marca; el resto se coloca debajo de la cara. Ajusta con `layout` (`below_face`/`fullscreen`) y `faceBottom` (píxel donde acaba la barbilla, por defecto 890).
- `text_behind` requiere `cutoutFirstFrame` (ver `reel-hook-behind`).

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
