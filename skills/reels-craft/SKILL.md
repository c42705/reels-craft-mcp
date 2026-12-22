---
name: reels-craft
description: Orquesta la creación de reels 9:16 editables en ArtCraft (FilmCraft + EffectCraft) con validación humana. Usar cuando el usuario pida crear un reel desde un video raw (.MOV/.MP4) o desde texto/idea, cortar silencios, generar motion graphics, hacer hook con texto detrás de la persona, o producir un proyecto editable .fcproj/.ecproj con preview y QA. Enruta a las sub-skills reel-talking-head (raw), reel-from-text (texto), reel-hook-behind (texto detrás) y reel-motion-graphics (plantillas). Nunca construye nada sin pasar por G0/G1.
---

# Reels Craft — Router

Pipeline con validación humana obligatoria. La IA propone, el usuario aprueba, la IA construye.

## Herramientas permitidas

`health_and_doctor`, `init_project`, `get_project_manifest`, `probe_media`,
`save_edit_plan`, `preflight_check`, `approve_edit_plan`,
`synthesize_plan_voice`, `build_graphics`, `assemble_reel`, `refresh_graphic_render`, `lighten_project`,
`export_reel`, `qa_report`, `set_music`, `add_credit`, `search_creative_index`, `analyze_gestures`, `search_sounds`, `graphic_stills`, `draft_preview`.
Las sub-skills añaden: `auto_cut_raw`, `correct_transcript`, `transcribe_media`, `person_cutout_alpha`,
`auto_reframe_9x16`, `voice_enhance_lufs`, `search_broll`. Solo si el guion pide 3D: `scene3d_catalog`, `scene3d_stills`, `scene3d_render`.

## G0 — Brief y preguntas

1. Reúne: objetivo, audiencia, plataforma(s), duración objetivo, `style` (`educativo`/`energico`), marca (`brandKit`, por defecto `stargety`), CTA, qué no cortar, estructura de carpetas (propia o generada).
2. Pregunta ante cualquier ambigüedad (nombres propios mal transcritos, qué toma preferir, si una frase es broma o va en serio).
3. Decide el origen: **raw** (video grabado) o **texto** (idea/guion).

## G1 — Inicializar, plan y aprobación (obligatoria)

1. `init_project` con `slug`, `mode` (`raw`/`text`), `sourcePath` (solo raw), `brandKit`, `captionPreset`. Anota el `projectRoot`.
   - En modo raw, después de `init_project` y antes del plan, ejecuta `auto_cut_raw` con ese `projectDir` (ver `reel-talking-head`) para tener `segments` sobre los que mapear los beats.
   - Antes de escribir el plan, sigue «Elegir las técnicas» (abajo).
2. `save_edit_plan` con el `plan` (esquema abajo). Valida y lo guarda como `draft`.
3. `preflight_check`. Si un check bloqueante falla, corrígelo antes de continuar.
4. **Muestra el plan al usuario como tabla corta** (beats: id, intento, tiempo, tratamiento, gráfico). En modo raw acompáñalo con `draft_preview`: el plan completo en movimiento, a baja resolución y con la voz real. Míralo tú antes y corrige lo que no se lea.
5. **Espera la aprobación explícita** del usuario.
6. `approve_edit_plan` con `approvedBy`. **Nunca** lo llames sin que el usuario haya aprobado ese plan exacto. Editar el plan (volver a `save_edit_plan`) anula la aprobación anterior.

## G2 — Ensamblaje

- Modo texto: `synthesize_plan_voice` (voz por beat).
- `build_graphics` (`.ecproj` + render alfa por gráfico).
- `set_music` (opcional) y `add_credit` para stock/música/imágenes.
- `assemble_reel` (`.fcproj` maestro).
- Si surge una duda que cambia el resultado, pregunta; no decidas solo.
- **Regla de ediciones manuales:** `build_graphics` y `assemble_reel` se niegan a sobrescribir un `.ecproj`/`.fcproj` editado a mano. Solo con `overwriteEdited=true` y confirmación explícita del usuario (se guarda copia de respaldo). Nunca sobreescribas sin preguntar.

## G3 — Revisión

1. `export_reel` con `kind="preview"`.
2. `qa_report` → escribe `09_review/qa_report.json`, `hoja_contactos.png` e `informe.md`.
3. Mira `09_review/hoja_contactos.png` con visión y revisa `informe.md`.
4. El usuario pide cambios acotados (vuelve a G2) o afina en FilmCraft/EffectCraft.

## Esquema del plan (`save_edit_plan.plan`)

```
title: string
mode: "raw" | "text"
style: "educativo" | "energico"
targetDurationSec: [min, max]          # números
hookVariants: string[]                 # 3 a 5 variantes
framing?: "auto" | "reframe" | "fit"   # opcional; ver "Encuadre y personalidad"
personality?: {                        # opcional; cada vídeo tiene la suya
  tone?: string, pacing?: "calmado"|"medio"|"rapido",
  punchIns?: bool, captionStyle?: string, notes?: string
}
beats: [                               # al menos 1; el primero debe ser hook
  {
    "id": "b01" | "b02" | ...          # formato bNN
    "intent": "hook"|"context"|"point"|"example"|"number"|"contrast"|"payoff"|"cta",
    "start": número, "end": número,    # obligatorio en raw; opcional en text
    "text": string,                    # obligatorio en text (guion)
    "broll": null | {"path": ruta},
    "graphic": null | {
      "template": <uno de TEMPLATES>,
      "params": { ... },               # según plantilla (ver reel-motion-graphics)
      "start"?: número, "end"?: número # opcional; por defecto cubre todo el beat
    },
    "sfx"?: [{"sound": momento|nombre, "at": segundo|{"word"}}],  # ver search_sounds
    "treatment"?: string               # opcional, descripción del tratamiento visual
  }
]
```

Intents válidos: `hook, context, point, example, number, contrast, payoff, cta`.

### Ejemplo compacto (modo raw, válido)

```json
{
  "title": "Caso de estudio AI",
  "mode": "raw",
  "style": "educativo",
  "targetDurationSec": [25, 45],
  "hookVariants": [
    "Tres errores que matan tu startup",
    "Esto te ahorra 10 horas por semana",
    "Así editamos reels con IA"
  ],
  "beats": [
    {"id": "b01", "intent": "hook", "start": 0.0, "end": 3.5,
     "graphic": {"template": "title", "params": {"title": "3 errores de IA"}}},
    {"id": "b02", "intent": "context", "start": 3.5, "end": 8.0},
    {"id": "b03", "intent": "point", "start": 8.0, "end": 18.0,
     "graphic": {"template": "list", "params": {"title": "Errores", "items": ["Prompt vago", "Sin datos", "Sin revisión"]}}},
    {"id": "b04", "intent": "cta", "start": 18.0, "end": 30.0}
  ]
}
```

## Referencias

- `references/safe-zones.md` — zonas seguras/prohibidas (preset universal).
- `references/project-layout.md` — carpetas, pistas y reglas de versionado.
- `references/motion-tokens.md` — tiempos de animación, captions, marca, audio.
- `references/mcp-recipes.md` — parámetros exactos de FilmCraft/EffectCraft.

## Elegir las técnicas

El índice creativo reúne técnicas sacadas de cientos de skills abiertas: qué muestra cada una, cuándo la pide el guion y con qué herramienta nuestra se hace. Consúltalo, no lo leas entero.

**Regla: el guion elige la técnica.** En cada plan, el director creativo recorre todos los beats, compara las opciones del índice y decide cuál cuenta mejor cada frase, sin que el usuario tenga que pedirlo. Las técnicas `creative` están aprobadas por el usuario (`aprobada` en el índice): úsalas con libertad y no pidas permiso por cada una; el plan completo sí se aprueba como siempre.

1. Escribe primero el tema real del video en `creative.concept.topic` (por ejemplo, «contratar diseñadores UX por su criterio y no por pantallas bonitas») y define la idea visual **dentro de ese tema**. Cada video lleva su propio mundo, y ese mundo sale del oficio del que se habla.
   - **Regla: todo apegado al tema.** Efectos, objetos 3D, textos de ejemplo y B-roll muestran cosas de ese oficio. En un video de UX: pantallas, prototipos, lienzos de diseño, tableros de métricas, embudos, entrevistas con usuarios, equipos trabajando con pantallas.
   - Las palabras se leen con el sentido que tienen en el video. «Pretty» en un video de UX son pantallas bonitas, no joyas; «shine» son maquetas que lucen bien, no brillos.
   - Prueba de cada elemento: visto sin sonido, ¿se sabe de qué trata el video? Si pertenece a otro mundo (joyas, casino, deporte…), cámbialo, aunque la metáfora sea ingeniosa.
   - En `search_broll` incluye el oficio en la búsqueda («ux designer wireframe screen»), no la palabra suelta. Mira los resultados antes de elegir; si ninguno es del tema, no pongas B-roll.
2. Beat por beat, `search_creative_index` con la frase que se dice o su intención («dice que algo no funciona y da la alternativa»). Pasa en `avoid` las técnicas ya usadas en este video y en los últimos.
3. Compara al menos dos candidatas y elige la que **explique** la frase, no la más vistosa ni la primera de la lista: el buscador propone, tú decides. Si encajan igual, prefiere la aprobada. Si ninguna ayuda, deja a la persona sola: también da ritmo.
4. `con` indica la herramienta y `hoy` si ya sale: `listo`, o `parcial` (sale lo básico; el resto se simplifica o se afina a mano: dilo). Las que aún no existen quedan fuera salvo con `includeNew`; no las prometas, propónlas como mejora aparte.
5. Elige entre las tres familias: `presenter` (la persona mezclada con gráficos), `creative` (pantalla completa: diagramas, gráficos, chat, mapas, pantallas…; `creative_techniques` da los campos) y `scene` (objetos 3D). En los `creative` la cara de la persona sigue presente en un círculo que flota bajo el dibujo. Quítalo con `speaker: false` solo si estorba, da al video su propio mundo con `background` (un color para todas sus técnicas, oscuro o claro según la técnica) y no encadenes más de dos `creative` sin volver a ver a la persona entera.
6. Las manos (modo raw, opcional): `analyze_gestures` lista los movimientos fuertes y la palabra de cada uno. Si un gesto ya representa lo que se dice (aparta algo, señala, junta), haz que el efecto lo siga con `{"word": "...", "gesture": true}`. Mira también si la persona sostiene un objeto y aprovéchalo. Sigue las reglas de «Objetos que responden a las manos».
7. Si el video aún no se ha grabado, propón en el guion uno o dos gestos u objetos concretos, con la frase exacta donde van.
8. Los gráficos `presenter` y `creative` ya traen sus sonidos. Añade otros con `sfx` en el beat solo donde aporten; `search_sounds` dice qué sonido va con cada momento.
9. Anota cada decisión en `creative.beats` (`why`: qué aclara esa técnica en esa frase) y muéstrala en la tabla del plan. `preflight_check` lo comprueba: sin el tema del video, o sin el motivo de una técnica `creative` o de un B-roll, no se puede seguir, y avisa si repites una en el video, si encadenas más de dos a pantalla completa o si otro proyecto ya la usa. Corrige esos avisos o explica al usuario por qué los dejas.

## Objetos que responden a las manos

Es una de las habilidades que más retienen, y solo funciona si la mano y la frase dicen lo mismo. Técnica `hand_object`: un objeto, una carta, una palabra o una imagen que la mano lanza (`throw`), atrapa (`catch`), deja (`place`) o golpea (`hit`).

Úsala únicamente si se cumplen las tres:
1. **La frase nombra la acción**: descartar, traer, dejar, partir, elegir, reunir.
2. **Hay un gesto real en esa palabra**, hacia donde tiene sentido. `analyze_gestures` lo confirma; el plan no acepta la técnica sin gesto.
3. **Ver el objeto aclara la idea.** Si solo adorna, no va.

- El objeto es lo que se nombra («don't buy the *tool*» → la herramienta sale volando), nunca un adorno genérico.
- La acción sigue a la mano: si la mano aparta, `throw`; si sube o recoge, `catch`; si baja o apoya, `place`.
- El sonido es diegético: el del material (`as`: papel, carta, moneda, cristal, pelota) y cae en el contacto. No le sumes otro sonido en ese momento.
- Una a tres veces por video, en las ideas que más importan. Un gesto que solo acompaña el habla se deja en paz.
- Al escribir un guion sin grabar, marca la palabra y el gesto que la persona debe hacer.

## Regla: primero lo nativo

El entregable es un proyecto que una persona pueda ajustar. Para cada elemento usa la primera opción que sirva:

1. **FilmCraft**: cortes, textos en pantalla, subtítulos, formas simples, música y sonidos.
2. **EffectCraft**: gráficos animados y objetos 3D. Cada objeto es una capa con nombre; texto, color, luz, cámara y movimiento quedan editables. Para 3D usa la plantilla `scene`.
3. **Motor 3D externo** (`plan.scene3d`): solo si EffectCraft no puede con la escena. Sale como video ya dibujado: díselo al usuario **antes** de pedir la aprobación y explica qué no podrá editar.

La persona recortada y el B-roll siempre son video; su posición y sus efectos sí se editan.

**Persona recortada: siempre un solo WebM con transparencia (VP9 con alfa)** en `05_cutouts/`. Nunca entregues ni subas secuencias de imágenes o MOV con alfa del recorte: pesan mucho más y EffectCraft no siempre los muestra.

## Escenas 3D (opcionales)

El 3D es una decisión creativa a partir del guion, nunca el punto de partida. La mayoría de los beats se cuentan mejor con B-roll, infografía o la persona.

1. En `plan.creative.beats`, marca con `resource: "3d"` solo los beats que ganan con una escena, y explica por qué.
2. `scene3d_catalog` da las piezas, los movimientos y la ruta de la guía. Escribe la escena en `plan.scene3d`, con los tiempos anclados a palabras. Cada video lleva su propio mundo: paleta, materiales, cámara y objetos que salgan de su tema.
   Los pasos 2 a 5 son para el motor externo. Con 3D nativo basta un gráfico `scene` en el beat (ver `reel-motion-graphics`) y `build_graphics`.
3. `scene3d_stills` antes de pedir la aprobación: mira los fotogramas, corrige y enséñalos con el plan.
4. Guarda el plan y pide la aprobación. Si `preflight_check` avisa de `scene3d_module`, la escena ejecuta código propio: léelo y díselo al usuario.
5. Con el plan aprobado, `scene3d_render` con `mode="final"` y después `assemble_reel`. Es lento; si se corta, repetir la llamada continúa donde iba.

## Encuadre y personalidad (modo raw)

`analyze_source` (YuNet, local) dice si hay una persona en pantalla y recomienda un encuadre. La detección es un dato; **la decisión la toma el plan según lo que se dice**:

- `reframe`: recorte 9:16 que sigue la cara. Cuando la persona, su expresión y su energía son el contenido.
- `fit`: el cuadro completo sobre fondo difuminado. Cuando hay diapositivas, pantallas, texto o planos abiertos que no se deben recortar, aunque aparezca alguien.
- `auto`: decide por segmento con las caras detectadas (material mixto).

No todos los vídeos se recortan. Define también `personality` a partir del guion: una charla reflexiva va `calmado` y con pocos o ningún punch-in (`punchIns: false`); un consejo rápido va `rapido`. El ritmo (`pacing`) cambia cada cuánto hay un punch-in y el umbral de QA de planos estáticos (7,5 s / 5 s / 3,5 s). Explica al usuario el encuadre y la personalidad elegidos al presentar el plan.

