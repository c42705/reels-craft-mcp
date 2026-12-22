# reels-craft · tu estudio de reels con IA

**De una grabación en bruto a un reel vertical listo para publicar, y editable de verdad.**
Le das el número del SOC. El director creativo escucha el video, propone un plan con su propio mundo visual y te enseña
un borrador. Cuando lo apruebas, construye el proyecto completo en **FilmCraft** y **EffectCraft**: cada texto, gráfico
y escena 3D queda como una capa que puedes retocar a mano.

Todo se hace en una página en español, sin terminal y sin abrir ningún agente.

<p align="center"><img src="docs/img/07-estudio.png" alt="El estudio: proyectos a la izquierda, chat con el director creativo y el borrador del reel a la derecha" width="900"></p>

> Visión y roadmap (`M0..M4`): [docs/SPECS.md](docs/SPECS.md) · ¿Eres un agente y te piden instalarlo?
> Ve a [Instalar con un agente](#instalar-con-un-agente-opencode-claude-code-antigravity).

## Qué obtienes

| | |
|---|---|
| **Un proyecto editable, no un MP4 cerrado** | Un `.fcproj` de FilmCraft con el corte, el audio y la música, y un `.ecproj` de EffectCraft por cada gráfico. Cambias un texto, vuelves a renderizar y el editor lo re-vincula solo. |
| **Un director creativo, no una plantilla** | Cada video tiene su propio mundo visual, sacado del tema del guion. Elige entre más de 50 técnicas (texto detrás de la persona, tachados, listas que se marcan, objetos en la mano, B-roll, escenas 3D) según lo que dice el video. |
| **Primero un borrador, después el trabajo** | Ves el plan y un borrador en movimiento antes de construir nada. Nada pesado se hace sin tu aprobación. |
| **Calidad para publicar, vistas previas para WhatsApp** | El final sale a 1080×1920 en alta calidad. Las vistas previas son ligeras, para revisarlas en el móvil. |
| **Proyectos ligeros** | Los gráficos se guardan en WebM con transparencia, o H.264 si son opacos. Un proyecto ocupa unos 250 MB en vez de 600 MB, y sigue siendo editable. |
| **Trabajo en equipo sin pisarse** | Un registro común en Seafile dice quién lleva cada SOC. Si alguien ya lo tomó, puedes hacer una variante (B, C…) en vez de repetirlo. |

## Cómo se trabaja

1. **Empiezas un SOC.** Escribes el número. El estudio lo registra a tu nombre, descarga el video grabado de Seafile y abre la conversación.
2. **El director propone.** Corta silencios, transcribe en tu equipo, corrige el texto y arma el plan segundo a segundo.
3. **Revisas el borrador** en el mismo chat y pides cambios con tus palabras: «el gráfico de barras se ve cortado», «en el segundo 41 dice *isn't*».
4. **Apruebas.** Construye los gráficos, monta el reel, exporta y pasa un control de calidad (sincronía, volumen, cortes).
5. **Ajustes finos** en FilmCraft o EffectCraft, si quieres.
6. **Subes a Seafile** con un botón. Solo sube lo que el proyecto usa, y borra las versiones viejas de los renders.

## El asistente de instalación

Al terminar el instalador se abre un asistente que pide solo lo necesario, explica para qué sirve cada cosa y prueba cada
servicio con un botón. Las instrucciones cambian según tu sistema: Linux, macOS o Windows.

<table>
<tr>
<td width="50%"><img src="docs/img/01-sistema.png" alt="Paso 1: elegir el sistema operativo"><br><b>1. Sistema.</b> Elige tu sistema y las instrucciones se adaptan.</td>
<td width="50%"><img src="docs/img/02-equipo.png" alt="Paso 2: revisión de las piezas del equipo"><br><b>2. Tu equipo.</b> Revisa cada pieza y, si falta algo, te da el comando exacto para instalarla.</td>
</tr>
<tr>
<td><img src="docs/img/03-modelo.png" alt="Paso 4: elegir el modelo de lenguaje"><br><b>4. Modelo.</b> Tu clave de OpenRouter, un modelo principal y uno económico, con el precio de cada uno.</td>
<td><img src="docs/img/04-revisor.png" alt="Paso 6: elegir el revisor"><br><b>6. Revisor.</b> Quién mira los fotogramas antes de entregar: Antigravity, un agente de OpenCode o ninguno.</td>
</tr>
<tr>
<td><img src="docs/img/05-seafile.png" alt="Paso 8: conexión con Seafile"><br><b>8. Seafile.</b> De dónde salen los videos grabados y a dónde van los proyectos aprobados.</td>
<td><img src="docs/img/06-listo.png" alt="Paso 9: resumen final"><br><b>9. Listo.</b> Un resumen de lo que funciona y de lo que falta, antes de entrar al estudio.</td>
</tr>
</table>

Los otros pasos piden tu nombre (para el registro del equipo), Gemini y Nano Banana (visión y generación de imágenes,
opcionales) y las claves de videos de stock (Pexels, Pixabay, Unsplash).

## Privacidad

- **Tus claves son tuyas.** Se guardan solo en tu `.env` local, con permisos privados. Nadie las comparte y nunca se suben al repositorio.
- **El audio no sale de tu equipo.** La transcripción se hace en local (`faster-whisper`). Si configuras Gemini, solo recibe fotogramas sueltos para revisarlos.
- **En el registro común** solo aparecen tu nombre, el SOC y su estado.
- **El estudio solo escucha en tu equipo** (`127.0.0.1`) y solo muestra archivos de tus proyectos.
- **La carpeta de videos grabados es de solo lectura.** Solo se sube lo aprobado, a la carpeta de destino.

## Instalación

Cada persona instala en su propio equipo, usa su propia potencia de cálculo y sus propias claves.

| Sistema | Cómo |
|---|---|
| Linux | `./scripts/install.sh` (`--dry-run` para ver qué haría) |
| macOS | doble clic en `scripts/install.command` |
| Windows | clic derecho en `scripts\install.ps1` → «Ejecutar con PowerShell» |

Para volver a abrir el estudio: `bin/reels-craft-studio` (Linux y macOS) o `reels-craft-studio.bat` (Windows).
Detalles del estudio y del registro común: [docs/PLAN_ESTUDIO_WEB.md](docs/PLAN_ESTUDIO_WEB.md).

**Necesitas:** ArtCraft (FilmCraft y EffectCraft), Python 3.10+, `ffmpeg`, OpenCode y una clave de OpenRouter.
**Recomendado:** Node 18+ (context-mode y el puente de Antigravity), Gemini y claves de videos de stock. El asistente
revisa todo esto por ti.

**Límites actuales:** es una versión en pruebas en la rama `feat/m1-project-manager`. Las escenas 3D tardan varios
minutos en renderizar y necesitan una tarjeta gráfica decente. Cada proyecto ocupa unos 250 MB.

Las capturas de esta página se generan con datos de demostración: `python3 scripts/demo_screenshots.py`.

---

# Para técnicos

## Arquitectura

| Servidor MCP | Wrapper | Rol |
|---|---|---|
| **`reels-craft`** | [bin/reels-craft-mcp](bin/reels-craft-mcp) | IA y preprocesamiento: auto-cut de silencios, normalización `-14 LUFS`, transcripción + `.srt` (Gemini), recorte de persona RGBA real (`RVM ONNX`), auto-reframe rostro `9:16`, descarga de B-roll (Pexels/Pixabay/Unsplash) y offload GPU opcional (SAM/Inpainting). |
| **`filmcraft`** | [bin/filmcraft-mcp](bin/filmcraft-mcp) | Motor NLE de ArtCraft (`filmcraft-cli mcp`): crea y edita líneas de tiempo reales `.fcproj` (headless o `--bridge` conectado a la app viva). |
| **`effectcraft`** | [bin/effectcraft-mcp](bin/effectcraft-mcp) | Compositor de motion graphics de ArtCraft (`effectcraft-cli mcp --autosave`): arma composiciones editables `.ecproj` con texto detrás del sujeto, keyframes, expresiones y renderizado. |

## Pipeline editable

`init_project` → (`auto_cut_raw` con vídeo) → `save_edit_plan` → `preflight_check` → **aprobación del usuario** → `approve_edit_plan` → (`synthesize_plan_voice` desde texto) → `build_graphics` → `assemble_reel` → `export_reel` → `qa_report`.

El resultado es una carpeta portátil con el `.fcproj` de FilmCraft, un `.ecproj` editable por gráfico y su render ligero (WebM VP9 con transparencia, o H.264 si es opaco). Si editas un `.ecproj`, `refresh_graphic_render` genera la versión siguiente y la re-vincula; `lighten_project` aligera proyectos antiguos sin perder la edición. Guía para agentes: [skills/reels-craft/SKILL.md](skills/reels-craft/SKILL.md).

## Requisitos

1. **ArtCraft instalado** (Flatpak o binarios nativos `filmcraft-cli` y `effectcraft-cli` en `PATH`).
2. **Python 3.10+** con `ffmpeg` y `ffprobe` en `PATH`.
3. Dependencias opcionales para IA local (recorte, reencuadre, transcripción y voz):
   ```bash
   pip install numpy onnxruntime pillow faster-whisper edge-tts
   ```
4. Modelo `rvm_mobilenetv3_fp32.onnx` en `models/` (o variable `REELS_CRAFT_MODELS_DIR`; si existe `../reels-studio/ai-sidecar/models/rvm_mobilenetv3_fp32.onnx`, se reutiliza automáticamente en modo solo lectura).

## Instalar con un agente (OpenCode, Claude Code, Antigravity…)

Instrucciones para un agente que instala reels-craft en el equipo de una persona. Síguelas en orden.

**Reglas**
- No escribas claves (OpenRouter, Gemini, stock, Seafile) en archivos ni en comandos: las pega la persona en el asistente web.
  Se guardan solo en su `.env` local, que nunca se sube.
- No uses `sudo`, `winget` ni `brew` sin preguntar antes: instalan programas del sistema.
- Dos pasos solo los puede hacer la persona: instalar ArtCraft (FilmCraft y EffectCraft) e iniciar sesión con Google en
  Antigravity (`agy`). Explícale para qué sirven y espera a que termine.
- No toques la config global de OpenCode (`~/.config/opencode`): el estudio usa la suya en `data/studio/`.

**1. Simula primero** (no cambia nada) desde la raíz del repo:

| Sistema | Simulación | Instalación sin abrir el navegador |
|---|---|---|
| Linux / macOS | `./scripts/install.sh --dry-run` | `./scripts/install.sh --no-studio` |
| Windows (PowerShell) | `powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -DryRun` | `powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -NoStudio` |

Sin `--no-studio` / `-NoStudio`, el instalador termina abriendo el estudio y se queda bloqueado sirviéndolo. Un agente debe
usar siempre esa opción y abrir el estudio aparte (paso 4). `--hands` (solo Linux y macOS) añade el detector de manos
opcional, unos 300 MB.

**2. Lee la salida.** Cada línea empieza por una marca:
- `[OK]`: listo.
- `[RUN]` / `[DRY]`: lo que ejecuta o ejecutaría.
- `[MISS]`: falta algo necesario. El texto entre paréntesis es el comando o la instrucción para instalarlo.
- `[INFO]` / `[WARN]`: opcional, o un aviso.

El script termina con `Instalación lista.` o con `Terminado con avisos`. **El código de salida no indica los fallos**: busca
`[MISS]` en la salida. Resuelve cada `[MISS]` (preguntando antes si hace falta sudo o una instalación del sistema) y vuelve a
ejecutar el instalador hasta que no quede ninguno. Ejecutarlo varias veces no rompe nada.

Necesario: Python 3.10+, `ffmpeg`/`ffprobe`, FilmCraft y EffectCraft, y OpenCode (`curl -fsSL https://opencode.ai/install | bash`
en Linux y macOS, `npm install -g opencode-ai` en Windows). Recomendado: Node 18+, que permite instalar context-mode (filtra
las salidas largas y ahorra tokens) y el puente de Antigravity.

**3. Comprueba** con `./scripts/doctor.sh` (Linux y macOS). Hace un handshake MCP real con `reels-craft`, `filmcraft` y
`effectcraft`, y avisa si faltan context-mode o el revisor.

**4. Abre el asistente** en segundo plano: `bin/reels-craft-studio --no-open` (Windows: `reels-craft-studio.bat`). Escucha en
`http://127.0.0.1:8765` (`--port` para cambiarlo). Pide a la persona que abra
`http://127.0.0.1:8765/setup` y complete los pasos:
1. Sistema.
2. Tu equipo: repite la revisión de piezas, con instrucciones para su sistema.
3. Tú.
4. Modelo de lenguaje: clave de OpenRouter, obligatoria.
5. Visión e imágenes: Gemini, opcional.
6. Revisor: Antigravity con cuenta de Google (recomendado), un agente de OpenCode con un modelo que ve imágenes, o ninguno.
7. Videos de stock.
8. Seafile.

Cada paso tiene un botón «Guardar y probar». `?paso=N` abre directamente el paso N.

**5. Listo** cuando todos los pasos marcan ✓ y `/studio` abre el chat. La primera vez que el estudio arranca OpenCode tarda
unos 3–4 minutos, porque descarga el plugin context-mode y el puente de Antigravity. Después tarda segundos. Si falla, mira
`data/studio/opencode.log`.

## Subir entregables a Seafile

```bash
export SEAFILE_URL=https://seafile.example.com SEAFILE_TOKEN=...   # token propio, nunca en el repo
python3 scripts/seafile_upload.py --library "Reels" --remote-dir /SOC_602 <archivos>        # simulación
python3 scripts/seafile_upload.py --library "Reels" --remote-dir /SOC_602 <archivos> --yes  # sube
```

Solo sube entregables (MP4, informe, hoja de contactos); rechaza proyectos, fuentes, recortes y credenciales.

## Verificación rápida (`doctor`)

```bash
./scripts/doctor.sh
```

Verifica `ffmpeg`, `ffprobe`, Python y realiza un handshake MCP real (`initialize` + `tools/list`) contra `reels-craft`, `filmcraft` y `effectcraft`.

## Configuración de claves IA

Puedes configurar las claves sin guardar secretos en el repositorio usando variables de entorno o `~/.config/reels-craft-mcp/ai_config.json`:

```json
{
  "geminiApiKey": "TU_KEY_GEMINI",
  "pexelsApiKey": "TU_KEY_PEXELS",
  "gpuProviderType": "",
  "gpuProviderUrl": "",
  "gpuProviderKey": ""
}
```

## Cómo compartirlo con tus compañeros

- **Opción A (Equipo técnico / con Antigravity, Claude Code o Cursor):**
  Cada compañero instala ArtCraft, clona este repo (o lo instala con `pipx install .`), registra `.mcp.json` y ejecuta `./scripts/doctor.sh`. El procesamiento pesado (`ffmpeg` / `RVM ONNX`) ocurre 100% local en su PC.
- **Opción B (Equipo no técnico — Backend hosteado):**
  Corres este repo + `filmcraft-cli` / `effectcraft-cli --headless` en un servidor con tus claves centralizadas y entregas a tus compañeros la carpeta con el `.fcproj` / `.ecproj` + assets empaquetados para que solo lo abran en **ArtCraft**.
