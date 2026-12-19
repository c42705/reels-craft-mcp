---
name: reels-seafile-upload
description: Sube a la biblioteca privada de Seafile de Stargety los entregables de un reel (MP4 final, informe y hoja de contactos). Usar cuando el usuario pida subir, compartir o guardar un reel en Seafile. Simula siempre antes y exige confirmación explícita.
---

# Subir entregables de un reel a Seafile

Acción hacia el exterior: lo que se sube queda en el servidor del usuario. Por eso se simula primero y nunca se sube sin confirmación clara en este turno.

## Qué se puede subir

Solo entregables. El script lo impone:
- `08_exports/final_vNNN.mp4` (y `preview_vNNN.mp4` si el usuario lo pide)
- `09_review/informe.md`, `09_review/hoja_contactos.png`, `09_review/qa_report.json`

Nunca: `.fcproj`, `.ecproj`, `.mov`, `.wav`, recortes, fuentes, `ai_config.json`, `.env`, modelos, logs. El script rechaza esos archivos aunque se pidan.

## Pasos

1. **Credenciales en el entorno, nunca en el repo.** Deben existir `SEAFILE_URL` (`https://seafile.example.com`) y `SEAFILE_TOKEN`. Si faltan, pide al usuario que las exporte; no las escribas en ningún archivo.
2. **Pregunta lo que falta:** nombre exacto de la biblioteca de Seafile y carpeta remota (p. ej. `/SOC_602`). No adivines la biblioteca.
3. **Simula:**
   ```bash
   python3 scripts/seafile_upload.py --library "<biblioteca>" --remote-dir "<carpeta>" <archivos...>
   ```
   Muestra al usuario la lista `[OK]`/`[NO]` y el tamaño total.
4. **Confirmación explícita.** Pregunta: «¿Subo estos N archivos a la biblioteca "X", carpeta "Y"?». Solo con un «sí» en este turno, sigue.
5. **Sube:** el mismo comando con `--yes`. Si sale `[NO]` en algún archivo, el script se detiene sin subir nada; quita ese archivo de la lista.
6. **Verifica:** el script imprime `subido: <nombre>` por archivo. Reporta los nombres subidos y, si hubo error, el mensaje de Seafile tal cual.

## Notas

- Las carpetas se crean solas.
- Si una biblioteca tiene el mismo nombre que otra, el script se niega; hay que renombrar una en Seafile.
- Los archivos de más de 2 GB se rechazan.

## Flujo con vídeos en crudo desde Seafile (por SOC id)

Los vídeos grabados están en la biblioteca `SEAFILE_RAW_LIBRARY` y la carpeta `SEAFILE_RAW_PATH` (ambas en el `.env` de cada equipo, nunca en el repo), nombrados `SOC_<id>_<título>.<ext>`.

1. El usuario indica qué editar con un `SOC_<id>`. No elijas vídeos por tu cuenta.
2. `python3 scripts/seafile_fetch.py find SOC_<id>` y después `download SOC_<id>` (simula) → `download SOC_<id> --yes`. Baja a `data/inbox/SOC_<id>/` (ignorado por git), comprueba espacio y no toca nada en el servidor.
3. Edita en local con el flujo raw (`init_project` con ese archivo, `auto_cut_raw`, `analyze_source`, plan, aprobación…).
4. Solo con el export **aprobado** por el usuario: sube el **proyecto completo** a `Public/REEL-IA-CRAFT/SOC_<id>/` con `python3 scripts/seafile_upload_project.py data/outputs/<proyecto> --soc SOC_<id>` (simula) y después con `--yes`. Conserva la estructura (00_brief…09_review), los editables `.fcproj`/`.ecproj`, sus renders actuales y el último `final_*.mp4`, para que el proyecto se abra en otro equipo. Deja en local los renders antiguos, los previews, las copias de seguridad y los fotogramas del recorte: de la persona sin fondo sube un solo video con transparencia, `05_cutouts/presenter_alpha.webm`. Si se corta la conexión, vuelve a lanzarlo: sigue donde se quedó. Subir de nuevo reemplaza los archivos y no duplica carpetas.
