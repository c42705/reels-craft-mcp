# Safe zones (9:16, 1080×1920)

Fuente única de verdad: `src/reels_craft_mcp/safe_zones.json`, preset `universal`.
Rectángulos como `[x1, y1, x2, y2]` en px.

## Zonas seguras (`safe`)

| Zona | Rectángulo `[x1,y1,x2,y2]` | Uso |
|---|---|---|
| `hook` | `[80, 220, 940, 680]` | Títulos y tarjetas superiores (incl. texto detrás del sujeto). |
| `middle` | `[80, 680, 940, 1220]` | Torso, B-roll centrado, plantillas explicativas. |
| `captions` | `[80, 1220, 940, 1420]` | Captions palabra por palabra (máx. 2 líneas). |

## Zonas prohibidas (`forbidden`)

| Zona | Rectángulo `[x1,y1,x2,y2]` | Nota |
|---|---|---|
| `top` | `[0, 0, 1080, 220]` | Solo fondo / cabeza del sujeto; sin texto. |
| `bottom` | `[0, 1420, 1080, 1920]` | UI de cuenta, descripción y audio. |
| `left` | `[0, 220, 80, 1420]` | Solo fondo. |
| `right` | `[940, 650, 1080, 1420]` | Botones de like/comentar/compartir. |

Regla: ningún caption, lower third ni gráfico puede cruzar una zona prohibida.