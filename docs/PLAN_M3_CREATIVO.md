# Plan M3 — Reels creativos y dinámicos

Fecha: 2026-12-14. Estado: **propuesta, pendiente de aprobación**.

## 1. Diagnóstico (evaluación de Gemini sobre `preview_v004`)

| Criterio | A · vídeo real (74 s) | B · desde texto (26 s) |
|---|---:|---:|
| Hook (0–2 s) | 5 | 3 |
| Dinamismo visual | 3 | 2 |
| Motion graphics | 4 | 3 |
| Captions | 4 | 4 |
| B-roll / stock | 1 | 1 |
| Sonido (música, SFX) | 2 | 2 |
| Ritmo | 4 | 3 |
| Marca | 6 | 6 |
| **Publicable** | **3** | **2** |

Veredicto: "parecen un pase de diapositivas corporativo". El pipeline técnico funciona; lo creativo no existe.
Causas: 0 B-roll, 0 música, captions estáticos, punch-ins de 1,1× imperceptibles, tarjetas planas que ocupan
la pantalla 9 s, fondo liso en modo texto, pausas TTS de 0,5–0,8 s y ningún cierre de marca.

Discrepo de una propuesta de Gemini: subir los gráficos al 20 % superior taparía la cara (lo bloquea el check
`face_clear`). Los gráficos irán a pantalla completa con B-roll detrás o como "split" debajo del rostro.

## 2. Objetivo medible (QA nuevo, bloqueante en G3)

- ≥ 1 cambio visual real cada 2,5 s (cortes, B-roll, punch-in ≥ 1,2×, gráfico); ningún plano estático > 4 s.
- B-roll o imagen en ≥ 30 % del tiempo (vídeo real) y ≥ 70 % (modo texto).
- Música con licencia verificada en todo el reel, con ducking −18 dB bajo la voz y cortes alineados al beat.
- Captions palabra a palabra con la palabra activa resaltada.
- Hook: movimiento + texto en los primeros 0,5 s. CTA con logo y @handle.
- Gemini puntúa ≥ 7/10 en dinamismo y en publicabilidad (rúbrica fija versionada en `skills/`).

## 3. Trabajo por frentes

### F1 · Director creativo (plan → tratamiento)
`creative_pass`: a partir de las palabras alineadas propone por beat: palabras de énfasis (punch-in, SFX),
sustantivos visualizables (consultas de B-roll), momentos para 3D/icono, mood y BPM de música, transición.
Se guarda en el plan → la aprobación humana (G1) lo cubre. Nada se descarga sin plan aprobado.

### F2 · Recursos libres con licencia (stock + música + SFX + iconos)
- Vídeo/foto: Pexels (clave ya configurada), Pixabay y Unsplash (claves gratuitas, faltan), **Openverse** y
  **Wikimedia Commons** (sin clave, CC).
- Música: Openverse audio (Jamendo, ccMixter, FMA) filtrando CC0/CC-BY; análisis de BPM y beats con `librosa`.
- SFX: Freesound (clave gratuita) + biblioteca propia CC0 ampliada.
- Iconos/emoji: Lucide/Tabler (MIT), Noto Emoji (Apache) como capas vectoriales en EffectCraft.
- Cada descarga registra autor, URL, licencia y hash en `credits.json`; el QA bloquea si falta.
- Selección: N candidatos por consulta → Gemini elige con visión el más relevante y vertical; caché local.

### F3 · Edición dinámica en FilmCraft
Punch-ins 1,2–1,35× con easing en palabras de énfasis, cortes J/L, B-roll en V2 cada 3–5 s con Ken Burns en
fotos, transiciones (whip/zoom/flash) cortas, cortes al beat, eliminación de pausas TTS > 0,15 s,
corrección de color básica (balance + LUT) y barra de progreso.

### F4 · Motion graphics de nueva generación (EffectCraft, alfa, editables)
- **Captions cinéticos**: un `.ecproj` de captions con palabra activa en color de marca + escala (resuelve la
  limitación de estilo por pista de FilmCraft). La pista C1 nativa queda como subtítulos accesibles.
- Plantillas nuevas: UI de chat/prompt tecleándose, split-screen con B-roll, lower third, end card con logo,
  icon-burst, barra de progreso, fondo animado (grid/parallax) para modo texto.
- Gráficos de pantalla completa con B-roll desenfocado detrás en vez de azul plano.

### F5 · 3D con Blender (CLI + Python)
- Blender 4.x portable en `/media` (sin ROOT; ~1 GB), render **headless** `blender -b -P script.py`.
- Biblioteca de escenas parametrizadas en `blender_templates/`: texto 3D extruido, icono/logo girando,
  dispositivo (móvil/portátil) con captura insertada, gráfico de barras 3D, partículas/confeti.
- Salida: secuencia PNG RGBA → ProRes 4444 alfa → V3, igual que EffectCraft; el `.blend` queda editable
  y `refresh_graphic_render` lo re-renderiza. Assets CC0 de Poly Haven (API sin clave).
- Eevee a 1080×1920 en la MX150 (2 GB): escenas ligeras, ≤ 3 s por clip; Cycles CPU como plan B.
- MCP: tool `render_blender_scene` en reels-craft (CLI headless, reproducible). El `blender-mcp` de terceros
  (requiere la GUI abierta) solo para exploración manual, no en el pipeline.

### F6 · Audio
Música con ducking por keyframes, SFX en reveals/punch-ins/transiciones, risers antes del hook/CTA, voz
TTS más enérgica (velocidad +8 %, ElevenLabs opcional), limpieza de reverberación de sala en vídeo real.

### F7 · QA creativo
Checks nuevos (sección 2) + rúbrica de Gemini con puntuaciones y timestamps en `informe.md`;
umbral para pasar de G3 a "publicable".

## 4. Reparto entre agentes

| Agente | Responsabilidad |
|---|---|
| **Claude (Tech Lead)** | Diseño de esquema del plan y contratos, F1, integración en `timeline.py`/`graphics.py`, gates y licencias, revisión de cada diff, decisiones de diseño, pruebas E2E. |
| **OpenCode (DeepSeek vía OpenRouter)** | Código voluminoso y tests: clientes Openverse/Wikimedia/Pixabay/Freesound + caché + `credits.json` (F2), análisis de beats, plantillas EffectCraft nuevas (F4), scripts Blender parametrizados (F5), checks de QA (F7). Cada encargo con archivos permitidos y tests obligatorios. |
| **Gemini (Antigravity)** | Ojos: elegir candidatos de stock por relevancia, revisar hojas de contactos y renders 3D, puntuar con la rúbrica. Navegador: verificar licencias/términos de cada fuente y la documentación de APIs. Tester: ejecutar la suite de forma independiente. |
| **Blender (CLI headless)** | Motor de render 3D determinista invocado por la tool `render_blender_scene`. |

## 5. Fases y entregables

| Fase | Contenido | Entregable verificable |
|---|---|---|
| M3.0 | Liberar disco (renders/exports antiguos de demos), instalar Blender portable, claves gratuitas | `doctor.sh` muestra Blender y proveedores OK |
| M3.1 | F2 + F1 (recursos + director creativo) | Plan con consultas; B-roll y música con créditos completos |
| M3.2 | F3 + F6 (edición dinámica + audio) | demo_raw y demo_texto remontados con B-roll, música al beat y SFX |
| M3.3 | F4 (captions cinéticos + plantillas nuevas) | Captions palabra a palabra editables en EffectCraft |
| M3.4 | F5 (Blender) | 3 escenas 3D en alfa integradas y re-renderizables |
| M3.5 | F7 + iteración | Gemini ≥ 7/10 en ambos demos; informe final |

Cada fase: tests verdes, `doctor.sh`, revisión visual de Gemini y diff auditado por Claude antes de seguir.

## 6. Riesgos

- **Disco**: 3,8 GB libres en `/` y 6,7 GB en `/media`. Cada demo ocupa varios GB por los ProRes; hay que
  podar versiones antiguas y usar renders a mitad de resolución para previews.
- **GPU 2 GB**: FilmCraft + EffectCraft + Blender a la vez no caben; render en serie.
- **Licencias**: solo CC0/CC-BY/Pexels/Pixabay; CC-BY exige crédito visible y se automatiza. Nada NC ni ND.
- **Calidad del stock**: relevancia variable → selección con visión y alternativas en V4_alt.
