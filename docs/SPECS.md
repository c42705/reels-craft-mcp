# Reels Craft MCP — Visión, Especificaciones y Roadmap (`docs/SPECS.md`)

> Documento vivo para iterar el proyecto **`reels-craft-mcp`**: automatización de edición de reels (`9:16`) y motion graphics editables con IA sobre **ArtCraft** (**FilmCraft** + **EffectCraft**).

---

## 1. Objetivo del Proyecto

Partir de videos **raw** (`.MOV`, `.MP4`, incluyendo HEVC de cámara/iPhone) y permitir que agentes de IA generen **proyectos 100% editables** en escritorio (**FilmCraft** `.fcproj` y **EffectCraft** `.ecproj`), eliminando las limitaciones de un editor web en navegador (`COEP`, WebCodecs, proxies forzados, límites de memoria o hacks de chroma key para alfa):

1. **Preprocesamiento inteligente de video y audio:**
   - Detección y corte automático de silencios con preservación de ritmo (`auto_cut_raw`).
   - Normalización de voz a estándar de redes **`-14 LUFS`** y limpieza de ruido (`voice_enhance_lufs`).
   - Transcripción palabra por palabra (Gemini / fallback offline) y exportación a `.srt` sincronizado.
2. **Edición de timeline multipista editable (FilmCraft `.fcproj`):**
   - Pistas reales de video (`V1`, `V2` B-roll, capas alfa), audio (`A1` voz normalizada, música) y subtítulos.
   - Edición basada en texto (estilo Descript: borrar frases/palabras sincronizadas).
   - Inserción automática de **B-roll Stock/IA** (Pexels, Pixabay, Unsplash) y **Auto-reframe 9:16** con seguimiento facial suave.
3. **Motion Graphics y composiciones tipo After Effects editables (EffectCraft `.ecproj`):**
   - Recorte neuronal de sujeto con **canal alfa RGBA real sin pérdida (`qtrle/argb`)** sin pantalla verde física (`person_cutout_alpha`).
   - **Texto y gráficos detrás de la persona** con keyframes editables, expresiones JS, tipografía de marca y animadores de texto.
   - Pantalla verde / chroma key real y efectos nativos GPU.
4. **Flujo Human-in-the-Loop + Exportación rápida:**
   - La IA construye el proyecto vía MCP (en `--headless` o en vivo `--bridge` dentro de ArtCraft abierto) y el editor humano puede hacer `Ctrl+Z`, mover cortes, cambiar fuentes o ajustar keyframes antes de exportar.

---

## 2. Arquitectura (3 Servidores MCP Desacoplados)

```text
  Agente IA (Antigravity / Claude Code / Cursor / Codex)
        │
        ├──▶ [MCP 1: reels-craft]  (Python puro, 11 tools)
        │       · FFmpeg / silencedetect / -14 LUFS
        │       · Gemini transcripción + .SRT
        │       · RVM ONNX recorte persona RGBA (qtrle/argb)
        │       · Face tracking 9:16 / B-roll Pexels / GPU offload
        │
        ├──▶ [MCP 2: filmcraft]    (ArtCraft filmcraft-cli mcp, 17 tools)
        │       · Arma y edita timelines .fcproj (H.264/HEVC/ProRes nativos)
        │       · Soporta --headless y --bridge (app viva)
        │
        └──▶ [MCP 3: effectcraft]  (ArtCraft effectcraft-cli mcp --autosave, 27 tools)
                · Arma composiciones editables .ecproj (capas, keyframes, texto)
                · Renderiza frames de verificación y salidas RGBA/MP4
```

### Ventajas frente a un editor web
- **Sin duplicar ni mantener un NLE propio en React/WASM.**
- **HEVC `.MOV` nativo** verificado en `filmcraft-cli probe` (`1080×1920`, `30 fps`, sin proxy).
- **Alfa real directo:** `person_alpha.mov` (`qtrle/argb`) entra con transparencia real sin trucos de `chromaKey`.
- **Empaquetado ligero:** solo Python + skills + wrappers MCP; cero Node/Vite/pnpm para usuarios finales.

---

## 3. Flujos Objetivo (End-to-End)

| Flujo | Entrada | MCPs involucrados | Resultado editable |
|---|---|---|---|
| **Raw → Reel 9:16** | `.MOV` / `.MP4` crudo | `reels-craft` + `filmcraft` | Proyecto `.fcproj` con cortes limpios, audio `-14 LUFS`, subtítulos `.srt`, B-roll en `V2` y preview `.mp4`. |
| **Hook Texto Detrás** | Clip con persona hablante | `reels-craft` + `effectcraft` | Comp `.ecproj` con fondo original, texto animado en la posición `yRatio` de la cabeza y sujeto alfa RGBA delante. |
| **Edición por Texto** | Video transcrito | `reels-craft` + `filmcraft` | Eliminación de palabras/bloques sincronizada entre video, audio y subtítulos usando rangos exactos. |
| **Verticalización** | Clip horizontal `16:9` | `reels-craft` + `filmcraft` | Clip reencuadrado `1080×1920` siguiendo al hablante + inserción automática en secuencia vertical. |

---

## 4. Estrategia de Distribución para el Equipo ("Shipping")

1. **Modo A — Local / Plugin para equipo técnico** *(Antigravity / Claude Code / Cursor)*:
   - Cada compañero instala **ArtCraft** + este repo (`git clone` o `pipx install`) y valida con `./scripts/doctor.sh`.
   - Lo pesado (`ffmpeg`, corte de silencios, `RVM ONNX`) corre 100% local en su máquina sin subir videos de 100–500 MB.
   - Opcionalmente las llamadas a Gemini/Pexels/GPU pueden apuntar a un proxy compartido de equipo para no repartir API keys.
2. **Modo B — Backend Híbrido Hosteado para equipo no técnico** *(Roadmap M4)*:
   - `reels-craft` + `filmcraft-cli` / `effectcraft-cli` en `--headless` corren en un servidor con claves centralizadas.
   - El compañero sube un `.MOV` y descarga un **bundle `.zip`** (`.fcproj` / `.ecproj` + media empaquetada con rutas relativas + preview MP4) listo para abrir y retocar en ArtCraft.

---

## 5. Roadmap de Iteración

### M0 — Fundación del Repo y Puente MCP (`COMPLETADO`)
- [x] Repo independiente creado junto a `reels-studio`.
- [x] Servidor MCP `reels-craft` en Python estándar puro (`mcp_server.py` + `tools_catalog.py`, 11 herramientas).
- [x] Wrappers multi-entorno (`bin/reels-craft-mcp`, `bin/filmcraft-mcp`, `bin/effectcraft-mcp`) con soporte nativo + Flatpak (`--filesystem=home --filesystem=/media`).
- [x] `scripts/doctor.sh` verificado con handshake real en los 3 MCPs (`11 + 17 + 27 tools`) y lectura nativa de `SOC_602...MOV`.

### M1 — Prueba E2E Real Construyendo `.fcproj` y `.ecproj` Editables (`SIGUIENTE`)
- [ ] Ejecutar pipeline E2E con `SOC_602...MOV` usando los 3 MCPs reales:
  1. `reels-craft.auto_cut_raw` → audio `-14 LUFS`, segmentos y `.srt`.
  2. `filmcraft` MCP → crear `outputs/soc602_edit.fcproj` con cortes en `V1`, audio en `A1`, `.srt` y B-roll en `V2` + exportar preview.
  3. `reels-craft.person_cutout_alpha` + `effectcraft` MCP → crear `outputs/soc602_hook.ecproj` con texto `"AI CASE STUDY"` detrás del sujeto.
- [ ] Renderizar PNGs de verificación con `filmcraft render` y `effectcraft render-frame` e inspeccionar visualmente.
- [ ] Documentar cualquier peculiaridad real de comandos/parámetros de `filmcraft` y `effectcraft` dentro de los `SKILL.md`.

### M2 — Plantillas Editables y Subtítulos Dinámicos de Marca
- [ ] Biblioteca de plantillas `.ectemplate` / `.ecproj` reutilizables (títulos detrás del sujeto, lower thirds, barras de progreso, estilos de subtítulos palabra por palabra).
- [ ] Herramienta MCP helper para generar estilos/animaciones de captions sincronizados a los timestamps por palabra que ya devuelve `transcribe_media`.

### M3 — Bundles Portables y Empaquetado Cross-Platform
- [ ] Comando/tool `package_project_bundle`: copia o enlaza con rutas relativas el `.MOV`, audio normalizado, `person_alpha.mov`, B-roll y `.srt` junto al `.fcproj`/`.ecproj` para poder enviarlo por Drive/Slack sin media "offline".
- [ ] Validación de `bin/` e instalador para macOS (`brew`) y Windows (`PATH` de ArtCraft MSI + `py` / `uvx`).
- [ ] Confinamiento opcional de rutas (`REELS_CRAFT_ALLOWED_ROOTS`) para equipararse con `--automation-read-root` de EffectCraft.

### M4 — Modo Híbrido Hosteado para Compañeros No Técnicos
- [ ] Endpoint/bot o UI mínima de subida (`raw` → bundle `.fcproj/.ecproj` descargable) reutilizando las mismas herramientas de `reels_craft_mcp`.

---

## 6. Reglas de Ingeniería para Iterar
1. **Límite de tamaño:** mantener cada archivo de código fuente `< 450` líneas y modular.
2. **Cero secretos o media pesada en Git:** nunca commitear API keys (`ai_config.json`), `.onnx`, `.MOV`, `.MP4`, `.fcproj` ni `.ecproj`.
3. **Verificación visual obligatoria:** cada cambio en flujos de `filmcraft` o `effectcraft` se valida renderizando frames reales (`render` / `render-frame`) e inspeccionando la imagen.
4. **Tests unitarios rápidos solo para lógica pura:** evitar dependencias pesadas en el cliente; `./scripts/doctor.sh` debe pasar tras cada hito.
