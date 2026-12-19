# Técnicas creativas de las skills externas: qué integrar

Fecha: 2026-12-18. Segunda pasada sobre la cuarentena, esta vez leyendo el contenido de las skills y sus catálogos, no solo los README. Nada de terceros se ha instalado ni ejecutado. Sustituye el orden de prioridades creativas de `PLAN_SKILLS_EXTERNAS.md`.

**Criterio:** la técnica aprovecha lo que ya tenemos (palabras con tiempo, persona recortada, 3D nativo), se rehace con código propio y sale como proyecto editable de EffectCraft.

## Fuentes con más potencial

| Repositorio | Licencia | Qué aporta | Uso |
|---|---|---|---|
| facecammaxxing (aaksa) | MIT | 22 efectos para una persona hablando, con capas delante y detrás, y reglas de dirección con números medidos | **La mejor fuente.** Rehacer sus técnicas en EffectCraft |
| claude-editing-skills (artemnovitckii) | MIT | Composiciones completas: pantalla partida, explicador, órbita, cambio de escenario, corte por forma | Tomar las composiciones |
| HyperFrames, catálogo (heygen) | Apache-2.0 | 213 bloques y 238 componentes: transiciones, datos, texto, notificaciones | Catálogo de ideas. No instalar: lee credenciales y envía datos de uso |
| herk-edit-kit (Nate Herk) | MIT | Principios de movimiento, ritmo y cuándo poner un gráfico | Tomar las reglas |
| claude-remotion-skill | MIT | Patrones de entrada, acabado y profundidad | Tomar valores concretos |
| video-edit-skill (tenfoldmarc) | **No encontramos archivo de licencia** | Fórmula para texto legible detrás de la cabeza | Solo como inspiración; no copiar nada |
| claude-video-effects (Vibha) | **Prohíbe el uso comercial** | 56 efectos | **No usar** |

Los dos primeros y el último no estaban en la primera revisión: salieron del directorio «Awesome Claude Video Skills». El informe anterior llamaba «Abierta» a la licencia de video-edit-skill; no es correcto.

## Técnicas recomendadas

Las 11 están integradas en el motor como plantilla `presenter` (guía en `skills/reel-motion-graphics/SKILL.md`) y probadas con material real.

| # | Técnica | Cuándo la pide el guion | Estado | Fuente |
|---|---|---|---|---|
| 1 | **Palabra gigante detrás de la persona, con la sala a oscuras** | Una idea clave por video | Integrada | facecammaxxing |
| 2 | **Tarjetas en órbita** que pasan por delante y por detrás | Listas de 3 a 6 ideas | Integrada | facecammaxxing, claude-editing-skills |
| 3 | **Imagen congelada con contorno blanco** | Giro, duda, error, presentación de alguien | Integrada | facecammaxxing |
| 4 | **La cabeza sobresale de un panel con datos** | Comparar cifras reales | Integrada | facecammaxxing, claude-editing-skills |
| 5 | **Cámara por encima del hombro**: un lado «antes», el otro «después» | Contrastes | Integrada | facecammaxxing |
| 6 | **Cambio de escenario** detrás de la persona | Recorrer situaciones o épocas | Integrada | claude-editing-skills |
| 7 | **Corte por forma**: un objeto se convierte en otro igual de redondo o cuadrado | Analogías | Integrada | claude-editing-skills |
| 8 | **Marcador a mano**: círculo, subrayado, tachado | Corregir o destacar una palabra | Integrada | HyperFrames |
| 9 | **Agobio alrededor**: avisos y tareas que se acumulan alrededor de ella | Saturación, exceso de herramientas | Integrada | HyperFrames |
| 10 | **Texto que se rompe o se forma con partículas** | Algo que se pierde o se construye | Integrada | HyperFrames |
| 11 | **Collage de papel** recortado, con movimiento a saltos | Historias, crítica, tono editorial | Integrada | HyperFrames |

La 4 y la 5 solo con cifras que la persona diga o que el cliente confirme.

## Reglas de dirección que adoptamos

- Cada efecto debe poder completar la frase «después de verlo, el espectador cree que…». Si no, no va.
- Como mucho un efecto por frase y un solo golpe de énfasis por efecto. El resto queda limpio.
- Descartar la primera idea: si serviría para cualquier video, buscar otra.
- El efecto aterriza unos 2 fotogramas antes de su palabra.
- Las entradas frenan al llegar y las salidas aceleran. Salir es más rápido que entrar.
- Casi nada aparece por fundido: entra moviéndose, saliendo de detrás del cuerpo o enfocándose.
- Variar dirección, velocidad y curva dentro del mismo video.
- Detrás de la cabeza se puede tapar hasta un 30 % de la altura de las letras.
- Construir primero el momento más difícil.

## Cómo entra en el flujo

1. El agente lee la transcripción y elige técnicas según el guion. No son obligatorias.
2. En el plan escribe el nombre de la técnica, los textos y las palabras en las que ocurre.
3. `build_graphics` recorta a la persona y guarda un `.ecproj` con capas con nombre. FilmCraft recibe el resultado ya dibujado; para cambiarlo, se edita el `.ecproj`.
4. Los sonidos se colocan en cada golpe del efecto.

Ninguna técnica debería ser protagonista en dos videos seguidos.

Límites: de `shatter` solo existe romper, no formar. El contorno blanco se ve algo irregular en el pelo.

## Tercera pasada: más repositorios

El directorio «Awesome Claude Video Skills» lista 683 repositorios. Filtramos por tema y examinamos 16, solo leyendo archivos.

| Repositorio | Licencia | Qué aporta que no tenemos |
|---|---|---|
| jasonc00person/claude-video-effects | MIT | 17 efectos sobre la persona: vértigo, muro de titulares, portada de revista, palabra de cristal, garabatos vivos, golpe de cámara, pantalla que se aleja |
| kurbaitaev/ghost-editor | MIT | Unos 20 estilos completos: noticiero, pizarra dividida, repetición deportiva con dibujos, expediente, cartel suizo |
| soundza/soundkit | Código MIT, **audio CC0** | 225 efectos de sonido y 25 camas musicales, con el punto exacto del golpe |
| artemnovitckii/claude-animation-skills | MIT | Animaciones sin persona: mapa con ruta, objeto que se desarma por capas, gráfica con número |
| syklayou-glitch/video-shotcraft | Apache-2.0 | Más de 150 fichas de planos y movimientos |
| yihui-dev/skillry-skills | MIT | 24 gráficos para creadores: línea de tiempo, ciclo, comparación, respuesta de chat |
| tmoody1973/pasteup | MIT | Reglas de collage de papel |
| iart-ai/motion-skills, bang-motion, charlie947, Melvynx, eva-video-style, yerinsabraham | MIT o Apache-2.0 | Más estilos y principios; se repiten bastante con lo anterior |
| naomimetzger/cookbook | Propia | Permite editar videos propios, pero no incluir las recetas en otra herramienta. **No copiar** |
| YeJe-cpu/SeeCut | Prohíbe el uso comercial | **No usar** |
| mrpaidsocial-video-editor-agent | **No encontramos archivo de licencia** | Solo inspiración |

**Siguiente tanda recomendada:** 1) sonidos de SoundKit; 2) muro de titulares, vértigo y golpe de cámara; 3) repetición deportiva (congelar y dibujar encima), que combina `freeze` y `marker`; 4) mapa con ruta y objeto que se desarma, como escenas 3D nativas.

## Índice creativo

De 681 repositorios listados, 577 tenían skills utilizables (2.009). Quedaron 1.381 candidatas tras quitar repetidas; 342 describen una técnica visual, de sonido, de ritmo o de guion, y se agrupan en 122 técnicas. Con cinco propias que faltaban, el índice tiene 127: `skills/reels-craft/references/indice-creativo.json`.

- Las descripciones son propias. No se copió código ni texto; las fuentes y sus licencias quedan anotadas.
- La selección se hizo leyendo la descripción de cada skill, no su código.
- `hoy` dice si ya se puede hacer: listo 39, parcial 37, nuevo 51.
- La skill creativa lo consulta frase por frase con `search_creative_index`.

### Lo que más repiten las fuentes y aún no tenemos

| Técnica | Skills que la usan | Qué haría falta |
|---|---|---|
| Diagramas de nodos, sistemas y paquetes de datos | 7 | Construir graficador técnico de nodos, hilos, token buckets, sobres de datos y visores JSON. |
| Maquetación de revista editorial y citas | 6 | Falta una plantilla de página editorial con cabecera, cita y fuente; presenter:panel solo hace barras. |
| Globo terráqueo y mapas 3D con rutas | 5 | Construir motor cartográfico 3D con texturas satelitales, fronteras vectoriales, arcos geodésicos y vuelo de cámara. |
| Gráficos animados de línea, barras y dona | 5 | Construir graficador de líneas, barras y dona con etiqueta seguidora, pines de hito y pie de fuente. |
| Capturas web o de app con foco y checklist | 5 | Falta una plantilla de captura de pantalla con foco, zoom y lista. |
| Cursor animado con auto-zoom, ondas y atajos | 5 | Construir sistema de cursor simulado con ondas de clic, seguimiento de zoom por zonas y badge de teclas. |
| IDE, código y flujo de prompt o agente IA | 5 | Construir módulo IDE y barra de prompt con streaming de código, tool calls y transición al resultado. |
| Diagrama de flujo y estados con trazo vivo | 4 | Desarrollar motor de diagramas animados de trazo manual con carriles, nodos y pulsos luminosos. |
| Componentes y tarjetas UI con transiciones continuas | 4 | Construir componentes UI modulares aislados con morfing de estado y tarjetas de insignia NEW. |
| Interfaz limpia reconstruida con cursor y ventanas | 4 | Construir kit de maquetas UI vectoriales animadas (navegador, escritorio, botones y conectores). |

## Los efectos siguen las manos

`analyze_gestures` encuentra los movimientos fuertes en el propio equipo (MediaPipe, opcional: `./scripts/install.sh --hands`). Un momento con `"gesture": true` ocurre en el gesto, y los avisos, la palabra rota o el fondo se mueven hacia donde va la mano.

Pendiente: reconocer objetos que la persona sostiene. Por ahora los ve el agente al revisar los fotogramas.

## Sonidos

272 efectos CC0 de `soundza/soundkit`, nivelados para quedar bajo la voz. Se eligen por momento (papel, golpe, aviso…) y cada proyecto recibe una combinación distinta. Las pistas de música de ese repositorio no se importaron: no traían el audio.
