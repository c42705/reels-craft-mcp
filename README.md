# Reels Craft MCP (`reels-craft` + ArtCraft)

Suite ligera e independiente de **servidores MCP y skills** para automatizar edición de video vertical (`9:16`) con IA sobre **ArtCraft** (**FilmCraft** + **EffectCraft**), sin depender del navegador ni del editor web `reels-studio`.

> Visión, flujos objetivo y roadmap de iteración (`M0..M4`): [docs/SPECS.md](docs/SPECS.md)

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

## Instalación en otra máquina

```bash
./scripts/install.sh --dry-run   # muestra lo que haría
./scripts/install.sh             # instala, registra los MCP y enlaza las skills
```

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
