# Plan: qué tomar de las skills externas de vídeo

Fecha: 2026-12-15. Fuente: README de cada proyecto, revisados en cuarentena (`~/skills-review/`, fuera del repo). **Nada instalado ni ejecutado de terceros.** El análisis de código de los cinco repos principales está en la revisión de Gemini (ver sección 5).

Objetivo que guía el plan: reels creativos, dinámicos y **editables** en FilmCraft (cortes, audio, subtítulos) y en EffectCraft (motion graphics en alfa), con Remotion y Blender como capas opcionales.

## 1. Veredicto por skill

| Skill (README) | Qué promete | Nos sirve | Decisión |
|---|---|---|---|
| **video-use** (browser-use) | Cortes de muletillas y silencios, colorimetría, fundidos de 30 ms en cada corte, subtítulos por palabras, animaciones por HyperFrames/Remotion/Manim/PIL en sub-agentes paralelos y autoevaluación | **Alto** en el patrón: un sub-agente por animación y autoevaluación del resultado. Los fundidos de 30 ms en cada corte son una mejora directa | **Tomar el patrón e ideas.** No instalar: duplica nuestro `auto_cut_raw` y el plan |
| **Video Edit Skill** (tenfoldmarc) | Talking-head a reel: mejor toma por línea, texto detrás de la cabeza, subtítulos y motion graphics | **Medio.** Ya tenemos `text_behind` y el corte por toma | **Tomar** la regla de «mejor toma» (conservar la última de cada línea repetida) |
| **Herk Edit Kit** (nateherkai) | Kit sobre HyperFrames: cortes, gráficos, música y efectos; ejemplos con vídeos reales | **Medio.** Su valor son las plantillas de motion graphics (showreel, reveal) | **Estudiar** las plantillas; no instalar (depende de HyperFrames) |
| **editar-video** (josemacanbe) | «Súper skill» que combina video-use, HyperFrames, Herk, OpenMotion y ffmpeg-skill, con marca propia | **Bajo.** Agrupa lo que ya evaluamos; añade órdenes habladas y design systems | **Descartar** (arrastra HyperFrames, con la lectura de credenciales ya detectada) |
| **FFmpeg Skill** (kajisho5) | 41 herramientas FFmpeg sin nube, MCP propio, con documento de seguridad | **Bajo–medio.** Nuestro `timeline.py` ya cubre cortes, reencuadre y LUFS | **Estudiar** su SECURITY.md como referencia; no instalar |
| **FFmpeg Agent Skill** (n0an) | Recetario curado de comandos FFmpeg verificados, MIT | **Medio.** Útil para comprobar la sintaxis de filtros complejos (fundidos, `loudnorm` en dos pasadas, `boxblur`) | **Tomar** recetas puntuales como referencia en `skills/` |
| **Awesome Claude Video Skills** | Directorio de 683 repos con evaluación automática por un tercero | **Bajo.** Solo para buscar | **Solo consulta.** La puntuación es de un servicio externo; no la usamos como garantía |
| **Remotion plugin oficial** (remotion-dev) | Skills oficiales para vídeo programático en React | **Alto.** Render a ProRes 4444 con alfa (`yuva444p10le`), captions con esquema basado en la fuente, `silencedetect` para pausas | **Adoptar como motor de motion graphics**, tras prueba de alfa (ver sección 3) |
| **Claude Remotion Skill** (haidrrrry) | Motion graphics con resortes, Ken Burns, captions sincronizadas | **Medio.** Reglas de diseño y curvas de movimiento | **Tomar** reglas de diseño (zona central 75 %, cortes al ritmo) y curvas |
| **HyperFrames** (heygen) | HTML/GSAP a vídeo | **Medio**, pero con lectura de credenciales y telemetría por defecto | **No instalar.** Su gramática de movimiento (`motion-doctrine`) es referencia |
| **OpenMotion** | Reconstruye un vídeo de referencia plano a plano | **Medio.** Su verificador de exportación con ffprobe y sus medidores de movimiento | **Tomar** el verificador `verify-export` (ffprobe) y la medición de caption-sync |

## 2. Qué se integra en nuestro código

Todo escrito por nosotros, con la idea citada y su licencia (MIT o Apache-2.0).

1. **Fundido de 30 ms en cada corte de audio** (video-use). Va en el montaje de la voz (`voice_track.py` / `timeline.py`).
2. **Mejor toma por línea repetida** (Video Edit Skill). Se añade a `workflows.py`, junto a la detección de retakes.
3. **Muletillas con prompt de Whisper** (video-editing-skill): pedir que se conserven «um» y «uh» en la transcripción, y cortar después las que estén aisladas (separación de al menos 40 ms).
4. **Verificador de exportación con ffprobe** (openmotion): códec, resolución, FPS, pistas y LUFS del MP4 final. Se añade a `qa_report`.
5. **Sincronía de subtítulos con silencedetect** (openmotion): detecta subtítulos que van por delante o por detrás de la voz.
6. **Recetas FFmpeg verificadas** (n0an): referencia en `skills/reels-craft/references/`, para `loudnorm` en dos pasadas y `boxblur`.
7. **Reglas de diseño**: zona central del 75 %, cortes al ritmo y curvas de movimiento (claude-remotion-skill).

## 3. Motion graphics: Remotion, y Blender opcional

- **Remotion** (oficial) como motor principal de gráficos. Pasos:
  1. Instalar Node y Remotion en `tools/motion/` (carpeta ignorada por git).
  2. Plantilla de prueba: texto animado con fondo transparente.
  3. Render a ProRes 4444 `yuva444p10le`; comprobar que el alfa llega íntegro a FilmCraft.
  4. Si pasa, el `.ecproj` de EffectCraft sigue siendo la fuente editable y Remotion queda como renderizador alternativo para plantillas complejas.
- **Blender** queda opcional para 3D: solo si se pide y con espacio libre (unos 1 GB).
- **HyperFrames y OpenMotion** no se instalan. Sus ideas (gramática de movimiento, verificadores) se reescriben en nuestro código.

## 4. Orden de trabajo

| Paso | Qué | Responsable | Criterio de salida |
|---|---|---|---|
| A | Encuadre con fondo difuminado para material sin cara | OpenCode (en curso), revisión de Claude | Caso 1 sin diapositivas recortadas |
| B | Fundido de 30 ms, mejor toma y muletillas | OpenCode, con tests | Tests verdes y un reel con cortes sin clic |
| C | Verificador ffprobe y sincronía de subtítulos en `qa_report` | OpenCode | Informe con los checks nuevos |
| D | Remotion: prueba de alfa y una plantilla | Claude | Clip alfa aceptado por FilmCraft |
| E | Revisión visual del reel y puntuación | Gemini | Puntuación y defectos con marca de tiempo |
| F | Casos 2 (web) y 5 (texto con B-roll) | Claude, con Gemini | Reel editable en FilmCraft y EffectCraft |

Cada paso: tests de `unittest` en verde, diff revisado por Claude antes de aceptarlo y commit local sin push.

## 5. Riesgos y reglas

- **Credenciales**: HyperFrames lee el Keychain y `~/.claude/.credentials.json`. Por eso no se instala. Ningún código de terceros se ejecuta sin leerlo.
- **Servicios externos**: video-editing-skill sube a Groq, OpenAI y WoopSocial. Nuestra transcripción sigue siendo local. El vídeo de un cliente no sale del equipo sin permiso explícito.
- **Telemetría**: HyperFrames activa PostHog por defecto. Lo descartamos para evitar datos fuera del equipo.
- **Licencias**: MIT y Apache-2.0 permiten reutilizar ideas citando origen. Fuentes de terceros (Poppins, OFL) solo si se usan.
- **Referencia**: las puntuaciones de directorios de terceros no son garantía de seguridad.
