# Motion tokens

Valores en `src/reels_craft_mcp/graphics.py` (autoridad de render) y `timeline.py` (captions).

## Tiempos de animación (`graphics.py`)

| Token | Valor |
|---|---|
| FPS | `30` |
| `ENTER` (entrada de capa) | `0.35 s`, ease-out |
| `EXIT` (salida de capa) | `0.15 s`, ease-in |
| `FADE_IN` (opacidad) | `0.1 s` |

## Movimientos de capa (`motion`)

| `motion` | Efecto |
|---|---|
| `rise` (default) | posición `y + 60 → y` |
| `pop` | escala `[70,70] → [100,100]` |
| `grow_x` | escala `[0,100] → [100,100]` |

## Captions (`timeline.py`)

| Preset | Fuente | Tamaño | Trazo |
|---|---|---|---|
| `educativo` | `Bold` | `64` | `6` |
| `energico` | `Black` | `72` | `10` |

- Banda de captions: `1220–1420 px`; línea base `1412 px`.
- Fuente `Inter`, texto `#FFFFFF`, trazo `#0B1120`, sin fondo.

## Marca base `stargety` (`graphic_templates.py`)

| Token | Valor |
|---|---|
| `font` | `Inter` |
| `background` | `#0B1120` |
| `text` | `#FFFFFF` |
| `accent` | `#B2DD4C` |
| `muted` | `#1E2A44` |

## Audio (`timeline.py`)

| Token | Valor |
|---|---|
| `MUSIC_DB` | `-20.0` |
| `MUSIC_OPEN_DB` | `-15.0` |
| `SFX_DB` | `-11.0` |
| `PUNCH` (punch-in) | `1.10` (110 %) |
| `MAX_STATIC` (máx. sin variación) | `4.5 s` |