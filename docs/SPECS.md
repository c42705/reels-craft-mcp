# Reels Craft MCP — Visión, Especificaciones y Roadmap (`docs/SPECS.md`)

> Documento vivo para iterar el proyecto **`reels-craft-mcp`**: automatización de edición de reels (`9:16`) y motion graphics editables con IA sobre **ArtCraft** (**FilmCraft** + **EffectCraft**).

---

## 1. Objetivo del Proyecto

Producir **reels explicativos claros, atractivos y de alta retención, con animaciones pulidas**, entregados como **proyectos editables** de escritorio (**FilmCraft** `.fcproj` + motion graphics en **EffectCraft** `.ecproj`) dentro de una **carpeta de proyecto organizada**. Hay dos puntos de partida:

- **Desde video raw** (`.MOV`, `.MP4`, incluido HEVC de cámara/iPhone): la IA edita el material grabado.
- **Desde texto** (idea, tema o guion): la IA inventa todo (guion, voz, visuales, motion graphics, música) y deja el proyecto editable.

**Principio rector — "la IA propone, el humano valida y afina":**
- La IA **pregunta cuando tiene dudas** y presenta un **plan que el usuario aprueba obligatoriamente** antes de construir nada.
- Después hace el primer 80 % (estructura, cortes, captions, B-roll, gráficos, mezcla) y deja cada decisión como un **parámetro, clip, keyframe o capa editable y con nombre claro**.
- El humano ajusta detalles puntuales (un corte, una palabra del caption, una fuente, un keyframe de un motion graphic) sin rehacer nada ni re-ejecutar el pipeline.

Ver el [ciclo con validación humana](#32-ciclo-de-trabajo-con-validación-humana-gates) y el [contrato de editabilidad](#35-contrato-de-editabilidad).

Se evitan así las limitaciones de un editor web (`COEP`, WebCodecs, proxies forzados, límites de memoria o alfa simulada con chroma key).

1. **Capa editorial (qué se cuenta y en qué orden):**
   - Brief + preguntas al usuario → **plan de edición por *beats*** (hook, contexto, puntos clave, ejemplo, payoff, CTA) con la intención y el tratamiento visual de cada tramo.
   - Hook en los primeros `1–3 s`, eliminación de divagaciones, retakes y muletillas, y propuesta de reordenamiento cuando mejore la claridad.
   - En el modo texto, además, **guion escrito por la IA** y aprobado por el usuario.
2. **Preprocesamiento de video y audio (modo raw):**
   - Corte guiado por transcript (palabras + silencios) con padding natural (`auto_cut_raw`).
   - Limpieza de voz y normalización de loudness (`voice_enhance_lufs`); objetivo de **master** `-14 LUFS` integrados.
   - Transcripción con **timestamps por palabra alineados** (forced alignment) y exportación a `.srt`.
3. **Generación desde texto (modo texto):**
   - Voz TTS por frase/beat con timestamps por palabra, visuales por beat (stock, ilustraciones/iconos, imágenes IA opcionales, plantillas explicativas), música y SFX.
4. **Timeline multipista editable (FilmCraft `.fcproj`):**
   - Pistas según el [mapa canónico](#37-mapa-canónico-de-pistas): A-roll, B-roll, motion graphics, voz, SFX, música y captions.
   - Edición basada en texto (estilo Descript: borrar frases/palabras de forma sincronizada).
   - B-roll de stock (Pexels, Pixabay; Unsplash solo foto) elegido por **intención del beat** y **auto-reframe 9:16** como keyframes de posición/escala editables.
5. **Motion graphics en EffectCraft, siempre editables:**
   - EffectCraft es la **herramienta de generación de motion graphics**. Cada gráfico existe como `.ecproj` fuente editable y entra a FilmCraft como **render con canal alfa**, porque FilmCraft no importa `.ecproj` directamente.
   - Recorte neuronal del sujeto con **alfa RGBA real (`qtrle/argb`)** sin pantalla verde física (`person_cutout_alpha`).
   - **Texto y gráficos detrás de la persona** con keyframes editables, expresiones JS, tipografía de marca y animadores de texto.
   - **Plantillas explicativas** (listas que se revelan, contadores, comparativas, flechas/callouts, diagramas, iconos) gobernadas por *motion tokens* comunes.
   - Si el material ya viene grabado con pantalla verde, chroma key nativo de EffectCraft.
6. **Carpeta de proyecto por reel:**
   - Cada reel o video tiene su carpeta con fuentes, audio, B-roll, motion graphics (fuente + renders), captions, edición, exportaciones y revisión.
   - El usuario puede proponer la estructura o la IA la genera según el proyecto ([sección 3.6](#36-carpeta-de-proyecto-por-reel)).
7. **Human-in-the-Loop + exportación rápida:**
   - La IA construye el proyecto vía MCP (`--headless` o en vivo `--bridge` con ArtCraft abierto); el editor humano puede hacer `Ctrl+Z`, mover cortes, cambiar fuentes o ajustar keyframes antes de exportar.
   - Cada entrega incluye un **informe de revisión** (qué hizo la IA, dónde y por qué, y qué conviene revisar primero).

---

## 2. Arquitectura (3 Servidores MCP Desacoplados)

```text
  Agente IA (Antigravity / Claude Code / Cursor / Codex)
        │
        ├──▶ [MCP 1: reels-craft]  (Python puro, 11 tools)
        │       · FFmpeg / silencedetect / loudnorm
        │       · Gemini transcripción + .SRT (+ alineado por palabra, ver M1)
        │       · RVM ONNX recorte persona RGBA (qtrle/argb)
        │       · Face tracking 9:16 / B-roll Pexels / GPU offload
        │       · (migrado, por exponer) director/plan, TTS, ilustraciones
        │
        ├──▶ [MCP 2: filmcraft]    (ArtCraft filmcraft-cli mcp, 17 tools)
        │       · Arma y edita timelines .fcproj (H.264/HEVC/ProRes nativos)
        │       · Soporta --headless y --bridge (app viva)
        │       · NO importa .ecproj → recibe renders con alfa
        │
        └──▶ [MCP 3: effectcraft]  (ArtCraft effectcraft-cli mcp --autosave, 27 tools)
                · Genera motion graphics editables .ecproj (capas, keyframes, texto)
                · Renderiza frames de verificación y salidas con alfa (ProRes 4444 / qtrle) o MP4
```

### Ventajas frente a un editor web
- **Sin duplicar ni mantener un NLE propio en React/WASM.**
- **HEVC `.MOV` nativo** verificado en `filmcraft-cli probe` (`1080×1920`, `30 fps`, sin proxy).
- **Alfa real directo:** `person_alpha.mov` (`qtrle/argb`) y los renders de EffectCraft entran con transparencia real, sin trucos de `chromaKey`.
- **Empaquetado ligero:** solo Python + skills + wrappers MCP; cero Node/Vite/pnpm para usuarios finales.

---

## 3. Flujos y Contratos

### 3.1 Flujos objetivo (end-to-end)

| Flujo | Entrada | MCPs involucrados | Resultado editable |
|---|---|---|---|
| **Raw → Reel 9:16** | `.MOV` / `.MP4` crudo | `reels-craft` + `filmcraft` + `effectcraft` | Carpeta de proyecto con `.fcproj` (beats como marcadores, cortes limpios, voz alineada, captions editables, B-roll, SFX, música), motion graphics `.ecproj` + renders con alfa y preview `.mp4`. |
| **Texto → Reel 9:16** | Idea, tema o guion | `reels-craft` + `filmcraft` + `effectcraft` | Igual que el anterior, pero con guion aprobado, voz TTS por frase y visuales generados o de stock por beat. |
| **Hook Texto Detrás** | Clip con persona hablante | `reels-craft` + `effectcraft` + `filmcraft` | `.ecproj` (texto animado detrás de la cabeza en `yRatio` + sujeto alfa delante) + render con alfa colocado en `V3`. |
| **Edición por Texto** | Video transcrito | `reels-craft` + `filmcraft` | Eliminación de palabras/bloques sincronizada entre video, audio y captions usando rangos exactos en **tiempo de fuente**. |
| **Verticalización** | Clip horizontal `16:9` | `reels-craft` + `filmcraft` | Clip en secuencia `1080×1920` con keyframes de encuadre que siguen al hablante (no un MP4 horneado). |

### 3.2 Ciclo de trabajo con validación humana (gates)

Preguntar al usuario ante cualquier duda es **siempre preferible** a suponer. El pipeline se detiene en estos puntos:

```mermaid
flowchart LR
    G0["G0 Brief y preguntas"] --> G1["G1 Plan + preflight (aprobación obligatoria)"]
    G1 --> G2["G2 Ensamblaje (pregunta si surge duda)"]
    G2 --> G3["G3 Revisión: preview + QA + informe"]
    G3 -->|"ajustes acotados"| G2
    G3 --> F["Afinado manual en ArtCraft"]
```

1. **G0 — Brief y preguntas:** la IA reúne objetivo, audiencia, plataforma(s), duración objetivo, preset de estilo (`educativo` / `enérgico`), marca, CTA, qué no se debe cortar y estructura de carpetas (propia o generada). También pregunta por cualquier ambigüedad: nombres propios o términos mal transcritos, qué toma prefiere, si una frase es broma o va en serio, etc.
2. **G1 — Plan + preflight (obligatorio):** la IA presenta el `edit_plan` (beats, hooks propuestos, tratamiento visual y, en modo texto, el guion completo) y un **preflight** que confirma que nada se romperá:
   - La media existe y es legible (códec, VFR/HDR detectados), hay espacio en disco y la duración estimada encaja con el objetivo.
   - Las tools y capacidades necesarias de FilmCraft/EffectCraft están disponibles.
   - Las API keys y los proveedores responden (`test_providers`).
   - Ningún gráfico planificado viola las safe zones y las licencias de stock/música son válidas.
   - **Nada se construye sin aprobación explícita.** Si el usuario cambia el plan, se vuelve a validar.
3. **G2 — Ensamblaje:** la IA construye siguiendo el plan aprobado. Si aparece una duda que cambia el resultado (B-roll que no encaja, gráfico que no cabe, toma dudosa), **pregunta** en lugar de decidir sola, o deja la alternativa en `V4_alt` y la anota en el informe si es menor.
4. **G3 — Revisión:** preview, hoja de contactos, `qa_report` e informe de revisión. El usuario pide cambios acotados (la IA los aplica sin tocar lo demás) o afina directamente en ArtCraft.

### 3.3 Capa editorial: plan de edición por *beats*

Sin esta capa, el pipeline solo produce un video "limpio", no uno claro ni con retención. El `edit_plan` vive en el manifiesto y en `00_brief/edit_plan.json`:

1. **Análisis:** idea central, puntos clave, ejemplos, cifras, términos que conviene visualizar, divagaciones, retakes y muletillas (modo raw), o estructura del guion (modo texto).
2. **Beats:** cada tramo recibe una intención (`hook`, `context`, `point`, `example`, `number`, `contrast`, `payoff`, `cta`) y un **tratamiento visual** (A-roll, punch-in, B-roll, plantilla explicativa, texto detrás, solo caption).
3. **Hook:** `3–5` variantes (texto en pantalla y frase de apertura); si la mejor frase de apertura está más adelante en el video, puede proponer moverla al inicio.
4. **Aprobación obligatoria en G1** (JSON editable o tabla corta).
5. **Trazabilidad:** cada beat se escribe como **marcador** en el `.fcproj` con su intención, y cada asset generado lleva el id del beat en su nombre (`b03_…`).

> [!NOTE]
> Ya existen piezas migradas que encajan aquí sin exponerse como tools: `migrated/director_engine.py` (SceneGraph por escenas/intents), `prompts/creative_pack.txt` (hooks A/B, cards, CTA), `prompts/narrative_script.txt`, `illustrations_engine.py` (iconos/tarjetas) y `design_tokens.py` (WCAG + safe zones). La tarea es reutilizarlas, no reescribirlas.

### 3.4 Flujo Texto → Reel (la IA inventa todo)

1. **G0:** tema, audiencia, duración objetivo, tono, idioma/voz, marca y CTA. Si el usuario solo da una idea, la IA pregunta lo mínimo necesario y propone el resto.
2. **Guion por beats:** la IA escribe el guion con la duración estimada (≈ `2.5` palabras/s en español, ajustable), un hook y un CTA, y lo guarda en `00_brief/guion.md` (prompts migrados `narrative_script` / `creative_pack`). **Aprobación en G1.**
3. **Voz:** TTS con **ElevenLabs** (principal para máxima expresividad y **clonación de voz**) + **Gemini TTS** (ya migrado en `tts_engine.py`), más **`edge-tts` gratuito** para borradores rápidos. Se genera **un clip por frase o beat** en `A1`, cada uno con sus timestamps por palabra (`tts_vtt.py`). Cambiar una frase regenera solo ese clip y no desplaza el resto. La voz TTS puede sustituirse después por una grabación propia sin rehacer los visuales.
4. **Visuales por beat:**
   - Stock (`search_broll`), ilustraciones e iconos (`illustrations_engine.py`), **imágenes generadas por IA con Gemini Image** (misma API key, animadas en EffectCraft/FilmCraft; sin video IA por ahora) y plantillas explicativas de EffectCraft.
   - Cada beat recibe `2–3` alternativas en `V4_alt`.
   - Cada visual debe **ilustrar lo que se dice**; si no hay uno bueno, se usa una plantilla explicativa en lugar de stock genérico.
5. **Música, SFX y captions:** con las mismas reglas que el modo raw (secciones 3.8 y 3.9).
6. **Resultado:** la misma carpeta de proyecto y el mismo mapa de pistas que el modo raw. El guion queda como documento fuente: editar el guion y pedir "regenerar beat `b04`" solo afecta a ese beat.

### 3.5 Contrato de editabilidad

1. **No destructivo por defecto:** toda decisión de la IA es un clip con `in/out` sobre la fuente, un keyframe, un parámetro o una capa. Solo se renderiza lo que FilmCraft no puede generar de forma nativa (motion graphics de EffectCraft, matte alfa, inpainting, limpieza de voz), y siempre de forma **regenerable desde su fuente**.
   - Voz (raw): limpieza y normalización sobre la pista completa de la fuente (`voice_clean_full.wav`, misma duración que el original). Los clips de `A1` usan **los mismos `in/out` que `V1`** y quedan enlazados.
   - Voz (texto): un clip TTS por frase/beat.
   - Reencuadre y punch-ins: keyframes de posición/escala (`panKeyframes`), no un MP4 recortado.
   - Ducking: keyframes de volumen editables, no un sidechain horneado.
   - Captions: capas de texto nativas editables (corregir una palabra = editar texto); `.srt` solo como exportación.
2. **Motion graphics siempre editables:** cada gráfico tiene su `.ecproj` fuente en `04_graphics/`, que **nunca se borra**. Su render con alfa está versionado y trazado en el manifiesto (`.ecproj` → render → clip en `V3`). Para actualizar un gráfico: editar el `.ecproj` y ejecutar `refresh_graphic_render`, que re-renderiza una versión nueva y re-vincula el clip en el `.fcproj` conservando posición y duración.
3. **Nombres legibles:** pistas, capas, clips y archivos con id de beat, rol y contenido (`b03 · BROLL · servidores`, `b01 · TXT · Hook "3 errores"`, `SFX · whoosh`). Los colores de etiqueta son consistentes por rol.
4. **Alternativas a mano y no destruidas:** retakes descartados y `2–3` candidatos de B-roll por inserción van a una pista **deshabilitada/muteada** (`V4_alt`), para que cambiar una opción sea arrastrar, no volver a buscar.
5. **Un único punto de control por estilo:** tipografía, colores y *motion tokens* viven en plantillas o controles maestros (y en el brand kit); cambiar la marca no exige tocar cada capa.
6. **Respeto a los cambios humanos:** si el usuario edita el proyecto y luego pide a la IA rehacer una parte, la IA **relee el proyecto**, regenera solo el ámbito pedido y no sobrescribe elementos marcados como editados manualmente. Si hay conflicto, pregunta.

### 3.6 Carpeta de proyecto por reel

Cada nuevo reel o video tiene **su propia carpeta autocontenida**: abrirla en otra máquina o compartirla por Drive no debe dejar media "offline".

- **Si el usuario propone una estructura**, la IA la adopta y registra en el manifiesto (`layout`) qué carpeta cumple cada rol.
- **Si no**, la IA genera la estructura por defecto (abajo), adaptada al proyecto: por ejemplo, sin `05_cutouts/` si no hay texto detrás, o sin `01_source/` en modo texto.
- La estructura forma parte del plan aprobado en G1.

```text
<YYYY-MM-DD>_<slug>/                      # p. ej. 2026-12-11_soc602-ai-case-study/
├── edit_manifest.json                    # Estado compartido: layout, media, beats, palabras, trazabilidad
├── 00_brief/                             # brief.md, preguntas/respuestas, guion.md, edit_plan.json
├── 01_source/                            # Material raw original, intacto (nunca se modifica)
├── 02_audio/
│   ├── voice/                            # voice_clean_full.wav (raw) o clips TTS por beat (texto)
│   ├── music/                            # Pistas de música + licencia
│   └── sfx/                              # SFX usados (copiados del catálogo)
├── 03_broll/                             # Stock / imágenes IA / screen recordings por beat
├── 04_graphics/                          # Motion graphics (EffectCraft)
│   └── b01_hook-ai-case-study/
│       ├── b01_hook-ai-case-study.ecproj #   Fuente editable (nunca se borra)
│       └── renders/                      #   b01_hook-ai-case-study_v001.mov, _v002.mov… (ProRes 4444 alfa)
├── 05_cutouts/                           # person_alpha.mov (qtrle/argb) por rango
├── 06_captions/                          # .srt / .vtt exportados
├── 07_edit/                              # <slug>.fcproj (proyecto maestro)
├── 08_exports/                           # preview_*.mp4 y final_*.mp4
├── 09_review/                            # Hojas de contactos, qa_report.json, informe.md
└── CREDITS.md                            # Atribuciones y licencias (stock, música, SFX, voces TTS)
```

Reglas:
1. **Rutas relativas** a la raíz del proyecto en el `.fcproj`, el `.ecproj` y el manifiesto.
2. **`01_source/` es de solo lectura** para la IA. Regla híbrida por tamaño: si la fuente pesa **`<= 500 MB`**, se copia (o se enlaza por *hardlink* si está en el mismo volumen) automáticamente a `01_source/`; si supera **`500 MB`**, la IA pregunta en G0 si copiarla, moverla o referenciarla (registrando la referencia en el manifiesto).
3. **Renders versionados** (`_v001`, `_v002`…). El `.fcproj` apunta a la última versión; las anteriores se conservan hasta una limpieza explícita que el usuario confirma.
4. **Trazabilidad:** todo asset generado tiene entrada en el manifiesto (origen, beat, tool y parámetros, versión y hash de la fuente), lo que permite regenerarlo.
5. **Raíz de proyectos y kit de marca configurables** (`REELS_CRAFT_PROJECTS_DIR`, fuera del repo): si no está configurada, la IA pregunta la ruta en G0 o usa la **instancia privada de Seafile** del usuario para sincronizar proyectos y **brand kits multi-marca**. Del brand kit solo se copia al proyecto lo que se usa.
6. La carpeta del proyecto **es** el bundle: comprimirla debe bastar para compartirla.

### 3.7 Mapa canónico de pistas

| Pista | Contenido | Notas |
|---|---|---|
| `V1` | A-roll: segmentos del hablante (`in/out` de la fuente) | Punch-ins y reencuadre como keyframes. En modo texto puede estar vacía o llevar fondos. |
| `V2` | B-roll, screen recordings, imágenes | Entra en límites de palabra/beat. |
| `V3` | Motion graphics: **renders con alfa** de `.ecproj` (hook, plantillas explicativas) | Cada clip referencia su `.ecproj` fuente vía el manifiesto. |
| `V4_alt` | Alternativas (retakes, candidatos de B-roll/visuales) | Deshabilitada / muteada. |
| `A1` | Voz: limpia y enlazada a `V1` (raw) o clips TTS por frase (texto) | En raw, mismos `in/out` que `V1`. |
| `A2` | SFX | Sincronizados al frame de entrada del gráfico/B-roll. |
| `A3` | Música | Volumen con keyframes (ducking editable). |
| `S1` | Captions palabra por palabra | Texto nativo editable; `.srt` como export. |

> [!IMPORTANT]
> Verificar en M1 qué soporta FilmCraft: pistas deshabilitadas, marcadores, keyframes de volumen/transform, pistas de texto, clips enlazados y decodificación de **ProRes 4444 con alfa**. Si algo no existe, documentar en `mcp-recipes.md` la alternativa más editable posible.

### 3.8 Contrato de edición, ritmo y safe zones (reglas para skills)

Para evitar decisiones arbitrarias al invocar las 55 herramientas MCP (`11 + 17 + 27`), todas las *skills* y pipelines deben cumplir estas reglas. Los valores numéricos son **por defecto y ajustables** por preset de estilo.

#### A. Safe zones (`1080×1920` / `9:16`) — preset conservador `universal` (por defecto)

Se usa la **unión más restrictiva** de Instagram Reels, TikTok y YouTube Shorts: el contenido es seguro en las tres plataformas sin cambios. Ningún caption, *lower third* ni gráfico puede invadir las zonas prohibidas:

| Zona | Y (`px`) | X (`px`) | Ratio (`0.0–1.0`) | Uso permitido |
|---|---|---|---|---|
| **Margen superior (prohibido)** | `0 – 220` | `0 – 1080` | `y: 0.000 – 0.115` | Solo fondo / cabeza del sujeto (sin texto). |
| **Zona de hook / título** | `220 – 680` | `80 – 940` | `y: 0.115 – 0.354` | Títulos (incluido texto detrás del sujeto) y tarjetas superiores. Suele coincidir con la cabeza del hablante (`yRatio ≈ 0.20–0.35`), lo cual es intencional para el efecto "texto detrás". |
| **Zona media** | `680 – 1220` | `80 – 940` | `y: 0.354 – 0.635` | Torso del hablante, B-roll centrado y plantillas explicativas. |
| **Zona de captions** | `1220 – 1420` | `80 – 940` | `y: 0.635 – 0.740` | Captions dinámicos palabra por palabra (máx. 2 líneas). |
| **Margen inferior (prohibido)** | `1420 – 1920` | `0 – 1080` | `y: 0.740 – 1.000` | UI de cuenta, descripción y audio (TikTok es la plataforma más restrictiva: `500 px`). |
| **Margen izquierdo** | `220 – 1420` | `0 – 80` | `x: 0.000 – 0.074` | Solo fondo. |
| **Barra lateral derecha (prohibido)** | `650 – 1420` | `940 – 1080` | `x: 0.870 – 1.000` | Botones de like, comentarios y compartir. |

> [!WARNING]
> **Fuente única de verdad:** estos valores deben vivir en un único `safe_zones.json` (preset `universal` por defecto; presets por plataforma solo si el usuario lo pide explícitamente), que leen el código (`script_parser.py` y `design_tokens.py`, que hoy usan `top 108`, `bottom 320/500` y `right 120`) y `references/safe-zones.md`.

#### B. Cortes, retakes y muletillas (modo raw)
1. **Corte guiado por transcript:** los cortes se deciden con timestamps por palabra alineados + envolvente RMS, no solo con `silencedetect`. Hoy el código corta por silencio con padding simétrico de `80 ms`.
2. **Padding asimétrico:** nunca cortar exactamente en el timestamp de la palabra. Margen de **`60 ms` antes** del inicio de la primera palabra y **`120 ms` después** del final de la frase, validado contra la envolvente RMS para no cortar respiraciones ni colas de consonantes.
3. **Retakes:** comparar frases consecutivas por similitud de texto (`>= 0.80` en una ventana de `15 s`). Por defecto se conserva la **última toma completa**, y las anteriores van a `V4_alt`. Si dos tomas son igual de buenas, se anota en el informe o se pregunta en G2.
4. **Muletillas y falsos arranques** ("eh", "este", "o sea", palabras cortadas): se eliminan si dejan un corte limpio; si el corte quedaría brusco, se dejan y se anotan en el informe.
5. **Pausa máxima** entre frases tras el corte: `≈ 0.25–0.35 s`; las pausas dramáticas que el plan marca como intencionales se respetan.
6. **J/L-cuts entre segmentos de `V1`:** si dos segmentos se unen con un salto de imagen evidente, el audio del siguiente puede entrar `100–150 ms` antes que su imagen.

#### C. Retención visual
* **Los cambios visuales los dicta el contenido, no un reloj:** cada cambio (punch-in, B-roll, gráfico) corresponde a un beat, una idea nueva, una cifra o un término a visualizar. Como **guardarraíl**, ningún plano supera `≈ 5 s` sin variación visual, ni cambia más de una vez cada `≈ 1.2 s`, salvo intención explícita del plan.
* **Punch-ins para tapar jump cuts:** alternar escala entre segmentos consecutivos de `V1` (p. ej. `100 % ↔ 110 %`) **justo en los cortes**, centrado en el rostro (`face_tracking`). Con fuente `1080×1920`, no superar `≈ 110 %`; con fuente 4K se permite hasta `≈ 130 %`.
* **B-roll explicativo antes que genérico:** solo se inserta B-roll si ilustra lo que se dice. Para conceptos abstractos se prefieren las plantillas explicativas.
* **Presets de estilo:** `educativo` (cadencia moderada, gráficos explicativos, SFX sutiles) y `enérgico` (cadencia alta, más punch-ins y SFX). El preset se elige en G0/G1.

#### D. Mezcla de audio
* **Objetivo del master:** `-14 LUFS` integrados, `true peak <= -1.0 dBTP` (el código usa `-1.5 dBTP`, que también cumple), **medido sobre la mezcla final exportada**.
* **`A1` voz:** limpieza (high-pass, denoise, de-ess, compresión suave) y nivel de referencia de la mezcla.
* **`A2` SFX:** `whoosh`, `pop`, `riser` o `subtle-hit` al frame exacto de entrada del gráfico/B-roll. El nivel se define **relativo a la voz** (≈ `8–14 dB` por debajo, medido en pico/momentary). Como máximo un SFX por beat relevante.
* **`A3` música:** ≈ `18–22 LU` por debajo de la voz durante el habla; sube `4–6 dB` en tramos sin voz. Se implementa como keyframes de volumen editables.

### 3.9 Sistema de motion y captions

1. ***Motion tokens*** (en plantillas y controles maestros de EffectCraft):
   - Entradas `250–400 ms` con *ease-out* (cubic/expo); salidas `150–250 ms` con *ease-in*; nada lineal por defecto.
   - *Stagger* de `30–60 ms` por palabra/elemento; *overshoot* `<= 8 %`; motion blur en movimientos rápidos si EffectCraft lo soporta.
   - Un único lenguaje de transición por video (p. ej. todo entra desde abajo con escala `0.9 → 1.0`).
2. **Identidad de marca y captions por defecto:**
   - **Marca base (`Stargety`):** tipografía `Inter` / `Inter Black`, fondo `#0B1120`, texto `#FFFFFF`, acento `#B2DD4C`. Extensible a otros brand kits (`brand.json`) sincronizados en Seafile y elegibles en G0.
   - **Dos presets de captions** (elegibles en G0):
     - **`educativo` (por defecto):** limpio (estilo Ali Abdaal / tech), `2–4` palabras por bloque, `Inter Bold`, texto blanco con sombra/trazo suave y palabra activa/clave resaltada en `#B2DD4C`.
     - **`enérgico`:** impacto alto (estilo Hormozi), `1–3` palabras en MAYÚSCULAS, `Inter Black`, micro-pop de escala (`10–15 %`), trazo negro marcado y acento `#B2DD4C` en keywords.
   - Máximo `2` líneas de `≈ 20` caracteres; nunca cortar una unidad de sentido entre páginas.
   - Contraste WCAG AA (`design_tokens.py`), tamaño mínimo `≈ 60 px` a `1080` de ancho, siempre dentro de la zona `1220–1420 px`.
   - Se ocultan o reubican cuando un gráfico ocupa su zona.
3. **Plantillas explicativas** (biblioteca M2): lista con revelado progresivo, contador numérico, comparativa A/B o antes/después, flecha/callout sobre el sujeto, mini-diagrama de pasos, tarjeta con icono y barra de progreso/capítulos. Cada una tiene parámetros editables (texto, color, duración) y respeta las safe zones.

### 3.10 Interoperabilidad EffectCraft → FilmCraft y estado compartido

FilmCraft **no importa `.ecproj`**: todo motion graphic entra al timeline como **render con canal alfa**, y su `.ecproj` fuente se conserva para poder actualizarlo.

1. **Manifiesto único (`<proyecto>/edit_manifest.json`):**
   * `layout` de carpetas, media (rutas relativas), `fps`, resolución, color (SDR/HLG) y VFR.
   * **Palabras y segmentos en tiempo de fuente** (el tiempo de timeline se deriva y nunca es la referencia), tomas descartadas, `edit_plan`, `yRatio`/`headBand` por segmento e inserciones de B-roll/SFX.
   * Para cada gráfico: `.ecproj` → render (versión, hash de la fuente) → clip en `V3`, junto con la lista de elementos editados manualmente.
   * Las skills leen el manifiesto en lugar de reprocesar el video crudo.
2. **Pipeline de motion graphics:**
   * **Paso 1:** `filmcraft` arma el `.fcproj` maestro en `07_edit/` siguiendo el [mapa canónico](#37-mapa-canónico-de-pistas).
   * **Paso 2:** `effectcraft` genera cada gráfico como `04_graphics/<beat>_<slug>/<beat>_<slug>.ecproj` y lo renderiza con alfa en `renders/<beat>_<slug>_vNNN.mov`. El formato por defecto es `ProRes 4444` con alfa (calidad visual sin pérdida y tamaño razonable); `qtrle/argb` es el fallback sin pérdida (mucho más pesado).
   * **Paso 3:** `filmcraft` coloca el render en `V3` sobre el rango del beat.
   * **Actualizar un gráfico:** editar el `.ecproj` (humano o IA) → `refresh_graphic_render` → nueva versión `vNNN+1` re-vinculada en el mismo sitio del `.fcproj`.
3. **Hook "texto detrás":**
   * El render incluye solo las capas por encima del fondo (texto + persona recortada) con alfa. El fondo sale de `V1` en el timeline, así que la corrección de color de `V1` sigue aplicando.
   * El hook debe usar **un rango continuo de la fuente** (sin cortes internos) o replicar en la comp la lista de cortes de ese tramo, porque `person_cutout_alpha` trabaja sobre un único `inSec/outSec`.
   * El tramo de `V1` bajo el hook queda **anclado** al gráfico en el manifiesto. Si el humano mueve ese corte, `qa_report` lo detecta y propone `refresh_graphic_render`.
4. **Guardrails en modo `--bridge` (app viva):**
   * Agrupar las mutaciones en transacciones lógicas para conservar un `Ctrl+Z` limpio.
   * Antes de escribir, comprobar que el proyecto no esté bloqueado ni tenga cambios sin guardar del usuario.
5. **Normalización de entrada:** detectar VFR (típico de iPhone) y HDR/HLG; convertir a CFR y aplicar tone-mapping a SDR (Rec.709) **antes** de cortar, o documentar si FilmCraft lo maneja nativamente. Se detecta en el preflight de G1.

### 3.11 Arquitectura de skills (`skills/`) para agentes IA

Para no saturar el contexto del agente con los 55 schemas a la vez, las instrucciones se dividen en **1 skill enrutadora** y **sub-skills especializadas** bajo `skills/` del repo (los clientes que usen `.claude/skills/` deben enlazar a esta carpeta, no duplicarla):

```text
skills/
├── reels-craft/
│   ├── SKILL.md                  # Router: G0 preguntas, G1 plan + preflight, carpeta de proyecto, manifiesto, safe zones
│   ├── references/
│   │   ├── safe-zones.md         # Generado desde safe_zones.json (fuente única, preset universal)
│   │   ├── project-layout.md     # Estructura de carpetas por defecto y reglas de nombres/versiones
│   │   ├── motion-tokens.md      # Duraciones, easings, captions, presets de estilo
│   │   └── mcp-recipes.md        # Secuencias exactas y parámetros probados de filmcraft/effectcraft
│   └── assets/
│       └── sfx/                  # Catálogo ligero con licencia (whoosh.wav, pop.wav, hit.wav)
├── reel-talking-head/
│   └── SKILL.md                  # Raw: auto_cut + retakes + punch-ins + B-roll V2 + gráficos V3 + SFX A2 + captions S1
├── reel-from-text/
│   └── SKILL.md                  # Texto: guion + TTS por beat + visuales + gráficos + música + captions
├── reel-hook-behind/
│   └── SKILL.md                  # RVM alpha + texto detrás en yRatio + render con alfa + inserción en V3
├── reel-motion-graphics/
│   └── SKILL.md                  # Plantillas explicativas en EffectCraft + render versionado + refresh_graphic_render
└── reel-reframe-vertical/
    └── SKILL.md                  # 16:9 → 9:16 con keyframes de encuadre y reubicación de captions
```

> [!NOTE]
> `behind-person-comp` y `raw-to-reel-artcraft` se retiraron: las sustituyen `reel-hook-behind` y `reel-talking-head`. Pendiente: `reel-reframe-vertical`.

#### Reglas de diseño de cada `SKILL.md`
* **Gates obligatorios:** ninguna skill construye nada sin pasar por G0/G1 del router. Ante una duda que cambie el resultado, se pregunta al usuario.
* **Herramientas permitidas explícitas:** cada sub-skill lista solo el subconjunto de tools que necesita (p. ej. `reel-hook-behind`: `reels-craft.person_cutout_alpha`, `effectcraft.*` y las tools de `filmcraft` para insertar en `V3`).
* **Escritura solo dentro de la carpeta del proyecto**, respetando el `layout` del manifiesto; `01_source/` es de solo lectura.
* **Gate de verificación visual obligatorio:** ninguna skill termina sin renderizar una **hoja de contactos** (un frame por beat + `t = 1.5 s` + el punto medio de cada gráfico) y, para animaciones, un **preview de baja resolución** del tramo, para comprobar colisiones con safe zones, bordes del recorte, timing y legibilidad.
* **Informe de revisión:** cada skill añade a `09_review/informe.md` lo que hizo y los puntos dudosos (p. ej. "retake elegido en 0:12, alternativa en `V4_alt`").

### 3.12 Criterios de calidad (QA automático)

Una tool `qa_report` (M2) evalúa el proyecto o el preview y bloquea la entrega si algo falla:

| Criterio | Umbral por defecto |
|---|---|
| Texto en pantalla del hook visible | desde el frame `0` |
| Primer cambio visual | `<= 2 s` |
| Plano sin variación visual | `<= 5 s` (salvo intención del plan) |
| Pausas tras el corte | `<= 0.35 s` (salvo pausas intencionales) |
| Cobertura de captions | `100 %` de las palabras habladas |
| Colisiones con safe zones (`universal`) | `0` |
| Contraste de captions/gráficos | WCAG AA |
| Loudness del master | `-14 ± 1 LUFS`, TP `<= -1.0 dBTP` |
| Media offline / rutas absolutas / fuera de la carpeta del proyecto | `0` |
| Renders de gráficos desactualizados respecto a su `.ecproj` (hash) | `0` |
| Licencias/atribuciones en `CREDITS.md` | `100 %` de los assets externos |
| Duración total | dentro del objetivo del plan (p. ej. `30–60 s`) |

---

## 4. Estrategia de Distribución para el Equipo ("Shipping")

1. **Modo A — Local / plugin para equipo técnico** *(Antigravity / Claude Code / Cursor)*:
   - Cada compañero instala **ArtCraft** + este repo (`git clone` o `pipx install`) y valida con `./scripts/doctor.sh`.
   - Lo pesado (`ffmpeg`, cortes, `RVM ONNX`) corre 100 % en local, sin subir videos de 100–500 MB.
   - Opcionalmente, las llamadas a Gemini/Pexels/GPU/TTS pueden pasar por un proxy compartido del equipo para no repartir API keys.
2. **Modo B — Backend híbrido hosteado para equipo no técnico** *(Roadmap M4)*:
   - `reels-craft` + `filmcraft-cli` / `effectcraft-cli` en `--headless` corren en un servidor con claves centralizadas.
   - El compañero sube un `.MOV` o un texto, responde las preguntas y aprueba el plan (G0/G1), y descarga la **carpeta de proyecto comprimida** (con el preview y el informe de revisión) lista para abrir y retocar en ArtCraft.

---

## 5. Roadmap de Iteración

### M0 — Fundación del repo y puente MCP (`COMPLETADO`)
- [x] Repo independiente creado junto a `reels-studio`.
- [x] Servidor MCP `reels-craft` en Python estándar puro (`mcp_server.py` + `tools_catalog.py`, 11 herramientas).
- [x] Wrappers multi-entorno (`bin/reels-craft-mcp`, `bin/filmcraft-mcp`, `bin/effectcraft-mcp`) con soporte nativo + Flatpak (`--filesystem=home --filesystem=/media`).
- [x] `scripts/doctor.sh` verificado con handshake real en los 3 MCPs (`11 + 17 + 27 tools`) y lectura nativa de `SOC_602...MOV`.

### M1 — Prueba E2E real (modo raw) con carpeta de proyecto (`COMPLETADO`)
- [x] **Inventario de capacidades de FilmCraft/EffectCraft** (pistas deshabilitadas, marcadores, keyframes de volumen/transform, pistas de texto, clips enlazados, **decodificación de ProRes 4444 con alfa**, formatos de render con alfa de EffectCraft) → `skills/reels-craft/references/mcp-recipes.md`.
- [x] **Carpeta de proyecto + manifiesto:** creación de la estructura por defecto (o adopción de una propuesta por el usuario), `edit_manifest.json` con `layout` y trazabilidad, y `REELS_CRAFT_PROJECTS_DIR` (`project_manager.py`, tools `init_project` y `get_project_manifest`).
- [x] **Audio alineado a la fuente:** `auto_cut_raw` emite `voice_clean_full.wav` con la duración de la fuente (`workflows.py`).
- [x] **Timestamps por palabra fiables (híbrido):** API por defecto (**ElevenLabs Scribe** —misma API key que TTS— o **Deepgram Nova-3**) + fallback local ligero (**`faster-whisper`** en CPU, verificado en E2E). El idioma se detecta solo (`language: auto`): la primera prueba E2E forzó español sobre un vídeo en inglés y sus subtítulos no eran válidos. Los cortes nunca eliminan una palabra reconocida (`cover_words`). Los cues se guardan en tiempo de fuente (`speech_align.py`).
- [x] Detección de retakes y muletillas en `auto_cut_raw` (`speech_align.py`).
- [x] Ejecutar el pipeline E2E con `SOC_602...MOV` (G0 → G1 → G2 → G3):
  1. `reels-craft.auto_cut_raw` → 21 segmentos, voz alineada, 223 palabras (`faster-whisper`) y `.srt`.
  2. `filmcraft` → `07_edit/soc602.fcproj` con el mapa canónico de pistas (`V1`/`A1` enlazados, `V4_alt` deshabilitada, `S1` captions) + preview `08_exports/preview_v001.mp4`.
  3. `reels-craft.person_cutout_alpha` (secuencia PNG RGBA `workWidth=540`) + `effectcraft` → `04_graphics/b01_hook-ai-case-study/` (`.ecproj` + render ProRes 4444 RGBA `straight`) con `"AI CASE STUDY"` detrás del sujeto, insertado en `V3`.
  4. Editar el `.ecproj` y probar el ciclo de actualización del render (`media.relink` `v001 → v002` verificado).
- [x] Renderizar frames de verificación con `filmcraft render_frame` y `effectcraft render_frame` en `09_review/` e inspeccionarlos visualmente.
- [x] Revisar la calidad del borde del matte: subido default a `workWidth=540` (recorte nítido en pelo, lentes y hombros a `1080×1920`) y secuencia PNG RGBA para EffectCraft.
- [x] Documentar las peculiaridades reales de comandos/parámetros de `filmcraft` y `effectcraft` en `mcp-recipes.md`.

### M2 — Gates, calidad editorial, plantillas y motion (`EN CURSO`)
- [x] Router `reels-craft` con **G0 (preguntas) y G1 (plan + preflight, aprobación obligatoria)**.
- [x] Plan por beats: lo redacta el agente y `save_edit_plan` lo valida; `approve_edit_plan` registra la aprobación con hash (cambiar el plan la anula).
- [x] Tool `preflight_check` (media, VFR/HDR, disco, apps, safe zones del plan, licencia de la música). Pendiente: comprobar API keys.
- [x] Estructura `skills/`, SFX propios (CC0), `safe_zones.json` y `motion-tokens.md`. Pendiente: `reel-reframe-vertical` y que `migrated/` lea `safe_zones.json`.
- [x] Siete plantillas declarativas (`graphic_templates.py`): título, lista, contador, comparativa, pasos, callout y texto detrás. Pendiente: lower third, tarjeta con icono, barra de progreso y control maestro de marca dentro del `.ecproj`.
- [x] Tool `refresh_graphic_render` (`.ecproj` → render `vNNN+1` con alfa → re-vínculo en `V3`).
- [x] Captions nativos editables sincronizados a las palabras. Pendiente: resaltar la palabra activa (FilmCraft solo aplica estilo por pista).
- [x] Punch-ins y reencuadre como keyframes en FilmCraft. Pendiente: probar el reencuadre con una entrevista horizontal real.
- [x] Tool `qa_report` (sección 3.12), hoja de contactos e `informe.md`.
- [ ] Fuente de música con licencia y selección por mood. Hoy `set_music` acepta un archivo del usuario y crea el ducking con keyframes.

> [!NOTE]
> Propuesta detallada de mejora creativa (dinamismo, B-roll libre, música, captions cinéticos, Blender): [docs/PLAN_M3_CREATIVO.md](PLAN_M3_CREATIVO.md). Pendiente de evaluación.

### M3 — Flujo Texto → Reel (la IA inventa todo)
- [x] Guion por beats y TTS por beat con timestamps (`synthesize_plan_voice`: `edge-tts` probado; Gemini TTS disponible sin probar). Pendiente: **ElevenLabs** y clonación de voz.
- [ ] Visuales por beat: stock + ilustraciones/iconos (`illustrations_engine.py`) + **imágenes IA con Gemini Image** (animadas en EffectCraft/FilmCraft; sin video IA por ahora) + plantillas explicativas, con alternativas en `V4_alt`.
- [x] Skill `reel-from-text` con G0/G1 y regeneración por beat.
- [ ] Sustitución de la voz TTS por grabación propia sin rehacer los visuales.

### M4 — Portabilidad y modo hosteado
- [ ] Tool `package_project`: valida rutas relativas y media completa, y comprime la carpeta del proyecto para enviarla por Drive/Slack sin media "offline".
- [ ] Validación de `bin/` e instalador para macOS (`brew`) y Windows (`PATH` de ArtCraft MSI + `py` / `uvx`).
- [ ] Confinamiento opcional de rutas (`REELS_CRAFT_ALLOWED_ROOTS`) para equipararse con `--automation-read-root` de EffectCraft.
- [ ] Refactor de `migrated/` para cumplir la regla de tamaño (ver sección 6).
- [ ] Endpoint/bot o UI mínima (`raw`/texto → G0/G1 en la UI → carpeta de proyecto descargable) reutilizando las mismas herramientas.

---

## 6. Reglas de Ingeniería para Iterar
1. **Límite de tamaño:** cada archivo de código fuente `< 450` líneas y modular. *Excepción temporal:* `migrated/` (hoy `illustrations_engine.py` 1749, `person_matting.py` 507 y `tts_voices.py` 486 líneas) hasta el refactor de M4.
2. **Cero secretos ni media generada en Git:** nunca commitear API keys (`ai_config.json`), `.onnx`, `.MOV`, `.MP4` ni carpetas de proyecto (viven en `REELS_CRAFT_PROJECTS_DIR`, fuera del repo; `outputs/` del repo solo para pruebas y está en `.gitignore`). **Sí se versionan** las plantillas (`templates/*.ectemplate`, `templates/*.ecproj`) y los SFX ligeros con licencia de `skills/reels-craft/assets/sfx/`.
3. **Verificación visual obligatoria:** cada cambio en flujos de `filmcraft` o `effectcraft` se valida renderizando frames reales (`render` / `render-frame`) e inspeccionando la imagen; las animaciones, además, con un preview de baja resolución.
4. **Tests unitarios rápidos solo para lógica pura** (cortes, retakes, safe zones, manifiesto, layout de carpetas); `./scripts/doctor.sh` debe pasar tras cada hito.

---

## 7. Decisiones

### Resueltas
| # | Decisión | Consecuencia en la spec |
|---|---|---|
| 1 | FilmCraft **no** importa `.ecproj`: los motion graphics entran como **render con alfa**, conservando el `.ecproj` editable. | Secciones 3.5, 3.10; tool `refresh_graphic_render`. |
| 2 | Safe zones **conservadoras** (unión más restrictiva, preset `universal`). | Sección 3.8 A: captions en `1220–1420 px`. |
| 3 | Los módulos migrados de TTS, "idea → video" e ilustraciones **entran en el alcance**: flujo Texto → Reel. | Secciones 3.4, M3. |
| 4 | La **aprobación del plan es obligatoria**, y preguntar al usuario ante dudas es la norma. | Sección 3.2 (gates G0–G3). |
| 5 | Cada reel tiene una **carpeta de proyecto organizada**, propuesta por el usuario o generada por la IA, con los motion graphics editables y versionados. | Sección 3.6. |
| 6 | **Alineación palabra-audio híbrida:** API por defecto (**ElevenLabs Scribe** o **Deepgram Nova-3**) + fallback local ligero (**`faster-whisper`**). | M1 (timestamps en tiempo de fuente). |
| 7 | **TTS combinado:** **ElevenLabs** (calidad + **clonación de voz**) + **Gemini TTS** (ya migrado) + fallback gratis **`edge-tts`** para borradores. | Secciones 3.4, M3. |
| 8 | **Imágenes IA con Gemini Image** (misma API key) animadas en EffectCraft/FilmCraft; **sin video IA** por ahora. | Secciones 3.4, M3. |
| 9 | **Proyectos y brand kits multi-marca:** ruta configurable (`REELS_CRAFT_PROJECTS_DIR`, la IA pregunta en G0 si no existe) con soporte para instancia privada de **Seafile**. | Sección 3.6. |
| 10 | **Marca base `Stargety`** (`Inter`, `#0B1120`, `#FFFFFF`, acento `#B2DD4C`, extensible vía Seafile) + **2 presets de captions** (`educativo` por defecto, `enérgico` elegible en G0). | Sección 3.9, M2. |
| 11 | **Gestión híbrida de `01_source/`:** `<= 500 MB` copia o *hardlink* automático; `> 500 MB` la IA pregunta en G0 (copiar, mover o referenciar). | Sección 3.6. |

### Abiertas
*(Sin decisiones bloqueantes abiertas; las capacidades exactas de FilmCraft/EffectCraft se verificarán en el inventario de M1.)*
