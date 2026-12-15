# Reporte: skills externas de vídeo (decisión por README)

Fecha: 2026-12-15. Método: lectura de cada README (cuarentena en `~/skills-review/`, fuera del repo) y auditoría de código de los repos principales por Gemini (lectura, sin ejecutar). Nada de terceros se ha instalado ni ejecutado.

Criterio: integrar **ideas y código propio** con crédito (MIT/Apache), nunca dependencias ni instaladores de terceros. Un repo solo se instala si su código se ha leído y no toca credenciales ni envía datos fuera.

## Tabla de decisiones

| # | Skill | Licencia | Lo que dice el README | Decisión | Qué integramos |
|---|---|---|---|---|---|
| 1 | **video-use** (browser-use) | Abierta | Quita muletillas y silencios; fundidos de 30 ms en cada corte; subtítulos por palabras; animaciones con HyperFrames, Remotion, Manim o PIL en sub-agentes paralelos; autoevaluación | **Tomar ideas** | Fundido de 30 ms en cada corte de audio; autoevaluación (ya tenemos `qa_report`) |
| 2 | **Video Edit Skill** (tenfoldmarc) | Abierta | Elige la mejor toma de cada línea, reconstruye el guion, recorta el fondo para texto detrás, aplica estilos de subtítulos y gráficos | **Tomar regla** | Conservar la última toma de cada línea repetida (en `workflows.py`) |
| 3 | **Herk Edit Kit** (Nate Herk) | Abierta | Kit sobre HyperFrames: cortes, gráficos, música; ejemplos en vídeo real | **Estudiar, no instalar** | Ideas de plantillas (showreel, reveal). Depende de HyperFrames |
| 4 | **editar-video** (josemacanbe) | Abierta | Agrupa video-use, HyperFrames, Herk, OpenMotion y ffmpeg-skill con marca propia | **Descartar** | Nada nuevo: arrastra HyperFrames y sus lecturas de credenciales |
| 5 | **FFmpeg Skill** (kajisho5) | Abierta | 41 herramientas FFmpeg locales, MCP propio, sin nube ni API keys, documento de seguridad | **Solo referencia** | Su SECURITY.md como modelo para nuestras reglas de subida. Se solapa con `timeline.py` |
| 6 | **FFmpeg Agent Skill** (n0an) | MIT | Recetario de comandos FFmpeg verificados por categoría | **Integrar como referencia** | Recetas de `loudnorm` en dos pasadas, `boxblur`, fundidos. Con crédito |
| 7 | **Awesome Claude Video Skills** | Abierta | Directorio de 683 repos con puntuación de un servicio externo | **Solo consulta** | No sirve como garantía de seguridad |
| 8 | **Remotion plugin oficial** (remotion-dev) | MIT | Skills oficiales para vídeo programático en React; render a ProRes 4444 con alfa; captions desde la fuente | **Integrar** (motor de motion graphics) | Render con alfa para gráficos; captions con esquema basado en la fuente. Requiere prueba de alfa y Node (pendiente de aprobación) |
| 9 | **Claude Remotion Skill** (haidrrrry) | MIT | Motion graphics con resortes, Ken Burns, captions sincronizadas, reglas de diseño | **Integrar reglas** | Zona central del 75 %, cortes al ritmo y curvas de movimiento |
| 10 | **HyperFrames** (HeyGen) | Apache-2.0 | Editor de vídeo con HTML/GSAP; skills para Claude Code, Codex y Cursor; servidor MCP remoto | **No instalar** | Solo su gramática de movimiento como referencia. La auditoría encontró lectura del Keychain y de `~/.claude/.credentials.json`, y telemetría activa por defecto |
| 11 | **OpenMotion** | Apache-2.0 | Reconstruye un vídeo de referencia plano a plano; formato Motion.md; instalador y onboarding en la nube | **Tomar verificadores** | `verify-export` (ffprobe) y medición de sincronía de subtítulos con silencedetect. No instalar el instalador ni el onboarding |
| 12 | **video-editing-skill** (social-media-skills) | MIT | Edición de talking heads: muletillas, silencios, retomas, -14 LUFS, SRT y capítulos. Puede publicar en redes y usar Groq u OpenAI | **Tomar ideas** | Prompt de Whisper para conservar muletillas; cadena de audio en dos etapas. No usar su subida ni sus servicios externos |

## Resumen

- **Integrar:** video-use (ideas), Video Edit Skill (regla de tomas), FFmpeg Agent Skill (recetas), Remotion (motor de gráficos), Claude Remotion Skill (reglas de diseño), OpenMotion (verificadores), video-editing-skill (muletillas y audio).
- **Solo referencia:** Herk Edit Kit, FFmpeg Skill, Awesome list.
- **Descartar:** editar-video, HyperFrames como dependencia, y cualquier instalador o servicio externo de subida.

## Estado de la integración

- Hecho: encaje con fondo difuminado (`fit_background.py`), commit `c3fd751`.
- Pendiente: fundidos de 30 ms, regla de tomas, prompt de muletillas, `verify-export` y sincronía de subtítulos en `qa_report`.
- Pendiente de aprobación: instalar Node y Remotion en `tools/motion/` para la prueba de alfa.

## Riesgos abiertos

- Las skills de terceros pueden cambiar; cualquier código que copiemos se revisa de nuevo en cada versión.
- La transcripción sigue siendo local. Ningún vídeo de cliente sale del equipo sin permiso explícito.

## Estado real del proyecto (2026-12-15)

### Qué funciona y está probado
- Montaje raw de punta a punta: corte de silencios, plan aprobado por hash, gráficos editables (.ecproj) con render alfa, .fcproj de FilmCraft, export y QA (105 tests en verde).
- Encuadre de material sin cara: **modo `fit` por proyecto** (`framing: "fit"`), con fondo difuminado. Probado en el caso 1: 19 de 19 segmentos en encaje, QA completo en verde, diapositivas enteras.
- Subida a Seafile y su simulación: probadas contra un servidor simulado, no contra el real (falta token y biblioteca).

### Qué no funciona como debería
- **Detección automática de persona:** el detector de piel confunde diapositivas con personas (marca cara en el 100 % de fotogramas de diapositivas). Por eso el encuadre automático no es fiable; hace falta un modelo de caras real (YuNet vía onnxruntime, pendiente de descarga).
- **Tarjetas sobre el texto de la diapositiva:** los gráficos se centran en pantalla y tapan texto importante. Requiere un layout por tipo de material.
- **Ritmo:** tramos de 4 a 8 s sin cambio visual en diapositivas. Los acercamientos sobre diapositivas recortan texto, así que no se usan.
- **Instalador (`install.sh`):** solo probado en simulación.
- **B-roll y stock:** `search_broll` existe pero no se ha usado en ningún reel. No hay música ni efectos de sonido en los reels de prueba.
- **Fundidos de 30 ms y regla de mejor toma:** pendientes.

### Integración recomendada (en orden)
1. Modelo de caras real para el encuadre automático.
2. Layout de tarjetas por material (lateral o franja inferior) para no tapar texto.
3. Fundidos de 30 ms en los cortes de audio (idea de video-use).
4. Recetas FFmpeg (n0an, MIT) como referencia de comandos.
5. Prompt de Whisper para conservar muletillas (idea de video-editing-skill, en local).
6. Verificador ffprobe de export (idea de OpenMotion).
7. Remotion como motor de gráficos, tras prueba de alfa y aprobación de instalación.

### Seguridad de las fuentes analizadas
- video-use: código revisado sin llamadas de red ocultas; su transcripción usa ElevenLabs (nube), que no adoptamos.
- n0an: recetas en markdown, sin código ejecutable.
- Ninguna skill se ha instalado ni ejecutado.
