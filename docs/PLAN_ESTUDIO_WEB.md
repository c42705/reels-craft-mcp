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

## Límites conocidos

- El motor está verificado en Linux. En Windows y macOS depende de que FilmCraft y EffectCraft existan para ese
  sistema; la revisión del equipo lo comprueba y lo dice.
- La calidad creativa depende del modelo elegido como principal.
