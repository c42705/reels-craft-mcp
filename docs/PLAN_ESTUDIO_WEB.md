# Estudio web: instalador interactivo y trabajo sin terminal

Objetivo: que cualquier persona del equipo instale el framework, lo configure con sus propias claves y haga reels
desde una ventana del navegador, en español, sin tener un agente abierto en la terminal.

## Decisiones

- **Cada usuario trabaja en su equipo.** El cálculo (cortes, recortes, renders, 3D) se hace en la máquina de quien lo usa.
  La página corre en `127.0.0.1`; no se expone a la red.
- **Claves propias.** Cada usuario tiene su `.env`. Nunca se comparten ni se suben a Seafile ni al repositorio.
  La página puede saber si una clave está puesta, pero nunca la vuelve a mostrar.
- **Agente por defecto: OpenCode**, que corre en segundo plano (`opencode serve`). Dos modelos elegibles:
  uno principal para el director creativo y uno económico para tareas sencillas.
- **Cualquier sistema operativo.** El usuario elige Linux, Windows o macOS y las instrucciones cambian. La revisión del
  equipo dice con honestidad qué falta (FilmCraft, EffectCraft, ffmpeg, Node, Chrome) en ese sistema.
- **Varios usuarios, un punto común: Seafile.** Un registro central evita trabajar dos veces el mismo SOC.

## Piezas

| Pieza | Qué hace |
|---|---|
| `reels-craft-studio` | Arranca el servidor local y abre el navegador. Primera vez: asistente; después: estudio. |
| Asistente (`setup.html`) | Pasos: sistema, tu nombre, modelo, visión y ayudantes (Gemini, Nano Banana), videos de stock, Seafile, marca, privacidad. Botón **Probar** en cada paso. |
| Estudio (`studio.html`) | Chat con el director creativo, lista de SOC con su estado, borrador en reproductor, Aprobar / Pedir cambios / Subir a Seafile, avance de los renders. |
| Puente con OpenCode | `opencode.json` del proyecto registra los MCP (reels-craft, FilmCraft, EffectCraft) y usa la skill como instrucciones. Las claves llegan por variables de entorno. Solo se muestran las sesiones del estudio. |
| Registro en Seafile | `REEL-IA-CRAFT/_registro/SOC_<id>.json` con las variantes de cada SOC. |
| Lanzadores | `scripts/install.sh` (Linux), `scripts/install.command` (macOS), `scripts/install.ps1` (Windows): preparan Python y abren el asistente. |

## SOC repetidos y variantes

El registro guarda, por SOC, sus variantes: letra, usuario, estado (`en_proceso`, `borrador`, `aprobado`, `subido`),
carpeta en Seafile y fechas. Solo datos de trabajo, nunca claves.

1. Al empezar un SOC, el estudio lee el registro.
   - Si no existe, lo crea con la variante **A** a nombre del usuario.
   - Si existe, muestra quién lo trabaja y en qué estado, y ofrece: **ver su trabajo**, **hacer una variante** (B, C…)
     o **cancelar**. Una variante es otra versión del mismo video, como SOC_658 A y B.
2. Escritura optimista: se escribe, se vuelve a leer y, si otra persona escribió a la vez, se fusionan las dos variantes.
3. Un SOC `en_proceso` sin cambios en 7 días se muestra como **posiblemente abandonado**; se puede retomar con un aviso.
4. El estado se actualiza en cada hito: plan guardado, aprobado, subido.
5. Los SOC que ya están en Seafile se registran al primer arranque.

## Fases

1. Servidor local, ajustes y pruebas de servicios.
2. Asistente de instalación.
3. Estudio con chat y panel de proyectos.
4. Registro central en Seafile.
5. Lanzadores por sistema operativo y guía de obtención de claves.

## El mismo entorno sin Claude

Quien instala solo tiene OpenCode: ni Claude Code ni sus plugins. El estudio escribe en `data/studio/opencode.json` (nunca en
el OpenCode global de la persona) todo lo que hace falta para trabajar igual:

| Pieza | Qué hace | Cómo llega |
| --- | --- | --- |
| reels-craft, FilmCraft, EffectCraft | Las herramientas del motor | MCP locales, como antes |
| context-mode | Filtra las salidas largas en un sandbox antes de que lleguen al modelo | El instalador hace `npm install -g context-mode` (con Node 18+); el estudio activa el **plugin**, que ya trae sus herramientas `ctx_*`. No se registra también como MCP porque repetiría las mismas herramientas |
| Skills | `reels-craft` va siempre en las instrucciones; las demás se cargan solo cuando hacen falta | Enlaces en `data/studio/.opencode/skills/`; `permission.skill` ofrece solo `reel*` |
| Revisor | Mira fotogramas, renders y `qa_report` antes de pedir una aprobación | Paso «Revisor» del asistente (ver abajo) |

**Revisor (`REELS_REVIEWER`)**, en este orden de preferencia; el asistente explica qué hace falta y por qué, y la prueba propone la
siguiente opción cuando una no está disponible:

1. `antigravity`: Antigravity con la cuenta de Google de la persona (no gasta saldo de OpenRouter). Necesita `agy` con la sesión
   iniciada y Node para `npx @pymodel/antigravity-mcp`. Solo quedan activas `analyze_files`, `adversarial_review` y `agy_status`.
2. `opencode`: subagente `revisor` con un modelo que ve imágenes (`REELS_REVIEW_MODEL`, por defecto `openrouter/google/gemini-2.5-flash`),
   sin edición ni shell.
3. `ninguno`: solo `qa_report` y la revisión de la persona.

Si se elige Antigravity y no está en el equipo, el estudio arranca sin revisor en vez de fallar.

**Tokens por turno** (mismo mensaje, DeepSeek flash, medido el 2026-12-22): la configuración anterior mandaba unos 41.6k
tokens de entrada; la nueva unos 36.5k, ya con context-mode y el revisor. Lo que se quitó de cada turno: las herramientas de
ventana de FilmCraft (`ui_*`, el estudio trabaja sin ventana), las que los permisos ya prohibían (`edit`, `write`, `patch`, `webfetch`),
`task` cuando no hay subagente, las herramientas de delegación de Antigravity y las skills de otros programas.

**Primer arranque**: descarga el plugin y el puente de Antigravity (unos 200 s); el estudio espera hasta 7 minutos. Después tarda segundos.

## Límites conocidos

- El motor está verificado en Linux. En Windows y macOS depende de que FilmCraft y EffectCraft existan para ese
  sistema; la revisión del equipo lo comprueba y lo dice.
- La calidad creativa depende del modelo elegido como principal.
