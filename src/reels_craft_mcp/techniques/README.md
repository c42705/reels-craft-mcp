# Writing a technique

One file = one technique. `chart.py` is the reference: read it and `kit.py` completely before writing. The file is found automatically; touch no other file.

## Contract
- Module constants `ABOUT`, `WHEN` (Spanish), `FIELDS`, `SAMPLE`, function `build(k, p)`. Optional `verify(p)`, `cues(p)`, `PERSON = True`. The field mini-language is in `__init__.check`.
- Every moment the plan can synchronise with speech is a field of type `time`. Optional times (`on?`) need a sensible default spread over `k.d` (duration in seconds).
- `SAMPLE` is in seconds, for a 6 s test, about business/product/AI, in English (the videos are in English). It must use neutral example data; never a real brand, person or statistic.
- The presenter's face is added by the engine in a circle under the drawing (the drawing shrinks); do not draw it.
- Sound groups for `cues`: entrada, barrido, tarjeta, golpe, papel, foto, apagar, encender, romper, aviso, error, acierto, tension, rebobinar, dinero, teclado, clic, brillo, falla_digital. At most about 6 cues.

## Drawing
- Use the `Board` methods; everything must stay a native, named, editable layer. Layer names in Spanish, meaningful ("Barra · 2024").
- Other engine commands: `k.ec.run("command.id", layer=..., ...)`. Other effects: `k.effect(layer, "Effect Name", n, path=value)`, where `n` is the position of the effect in that layer and `__` in a path means `/`. To learn the properties of an effect, apply it in a small script and print `k.ec.tool("get_layer", {"layer": layer})`. Never guess a path.
- `ec.run("shape.newPath")` joins the selected layer: always use `k.line`.
- Parenting with `k.carry(parent, *children)` must happen before animating the parent, and set the children's own keys before parenting.
- A `null` and `k.camera(layers, frames)` move everything together. Do not include the background in the camera.

## Look (this is judged by eye)
- 1080x1920. Titles and drawing in x 90..990, y 230..1240. Nothing important under y 1240 (captions go there), but the background fills the frame.
- Use the space: the drawing fills most of that area. No tiny text: labels at least 34 px, titles 60-90 px, key words 100+.
- Never let texts overlap each other, leave their box or the area. Long labels: use the `box` and `lines` arguments. Draw so it works with the minimum and the maximum number of items.
- Each technique has its own look: choose the background, type and palette that suit its theme. Green #B2DD4C (`k.b["accent"]`) appears as the accent.
- Something new happens at least every 1.2 s. Things arrive with movement (pop, slide, draw, grow), never a plain fade. Nothing ends half-drawn: the last second shows the finished idea.

## Checking
`PYTHONPATH=src python3 scripts/technique_test.py NAME --out DIR --frames` builds it and writes a contact sheet. Without `--frames` it also renders a 360x640 mp4. `--params file.json` tests other parameters. Sample images for `file` fields: `app.png` (1200x1500 web app), `documento.png` (1100x1500 text document), in `tests/media`; write just the name.
