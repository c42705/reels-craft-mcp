# Estructura de carpeta por reel

Fuente: `DEFAULT_LAYOUT` en `src/reels_craft_mcp/project_manager.py`.

| Rol | Carpeta | Contenido |
|---|---|---|
| `brief` | `00_brief/` | `brief.md`, `guion.md`, `edit_plan.json`. |
| `source` | `01_source/` | Material raw original (solo lectura para la IA). |
| `voice` | `02_audio/voice/` | `voice_clean_full.wav` (raw) o clips TTS (texto). |
| `music` | `02_audio/music/` | Pistas de música + licencia. |
| `sfx` | `02_audio/sfx/` | SFX usados. |
| `broll` | `03_broll/` | Stock / imágenes IA / screen recordings. |
| `graphics` | `04_graphics/` | `<gid>/<gid>.ecproj` + `renders/<gid>_vNNN.mov`. |
| `cutouts` | `05_cutouts/` | Recortes de `person_cutout_alpha`: un WebM con alfa por tramo. `presenter_alpha.webm`: la persona sin fondo en un solo video (VP9 con alfa, empieza en el segundo 0 del reel), lista para FilmCraft y EffectCraft; `presenter/` son fotogramas de trabajo. |
| `captions` | `06_captions/` | `.srt` / `.vtt` exportados. |
| `edit` | `07_edit/` | `<slug>.fcproj` (proyecto maestro). |
| `exports` | `08_exports/` | `preview_vNNN.mp4`, `final_vNNN.mp4`. |
| `review` | `09_review/` | `hoja_contactos.png`, `qa_report.json`, `informe.md`. |

## Reglas

- Raíz: `<YYYY-MM-DD>_<slug>`. Toda ruta del `.fcproj` / `.ecproj` / `edit_manifest.json` es relativa a la raíz.
- `01_source/` es solo lectura. Fuente `<= 500 MB`: copia o hardlink automático; `> 500 MB`: decidir en G0 (`copy` / `move` / `reference`).
- Renders versionados `_v001`, `_v002`…; el `.fcproj` apunta a la última versión.
- La carpeta del proyecto **es** el bundle: comprimirla basta para compartirla.

## Mapa canónico de pistas (`.fcproj`)

| Pista | Nombre | Contenido |
|---|---|---|
| `V1` | `V1_Aroll` | Segmentos A-roll (raw) o fondo de marca (texto). |
| `V2` | `V2_Broll` | B-roll, imágenes. |
| `V3` | `V3_Graphics` | Renders con alfa de `.ecproj`. |
| `V4` | `V4_alt` | Alternativas (deshabilitada). |
| `A1` | `A1_Voice` | Voz limpia (raw) o clips TTS (texto). |
| `A2` | `A2_SFX` | SFX. |
| `A3` | `A3_Music` | Música con ducking por keyframes. |
| `C1` | `S1_Captions` | Captions nativos editables. |