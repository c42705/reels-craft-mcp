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

## Para la siguiente pasada: los efectos reaccionan a las manos

Comentarios del equipo (2026-12-18). Objetivo: mejorar la retención. Pendiente, aún sin construir.

- **Gestos:** tener en cuenta el movimiento de las manos al elegir el efecto y su momento. Ejemplo del equipo: cuando habla de cosas que se van y hace un gesto con la mano, ese gesto debería mandarlas «a volar».
- **Objetos en la mano (props):** si la persona sostiene algo, integrarlo en la elección del efecto.

Propuesta técnica, por validar:

1. `analyze_source` detecta manos en local y guarda, por tramo, posición, dirección, velocidad y el instante de cada gesto fuerte.
2. El agente recibe esa lista junto con la transcripción y elige técnicas que encajen con palabra **y** gesto.
3. Los momentos del plan aceptan un ancla de gesto además de la de palabra, con su dirección: los avisos salen hacia donde va la mano.
4. Primeras técnicas: `overload` (barrer), `orbit` (empujar el giro), `shatter` (romper con un golpe), `backdrop` (cambiar de escenario con la mano).
5. Prueba: la escena de las ventanas que se van en el SOC_667.
6. Guía de grabación con gestos y props sugeridos según el guion, para planearlos antes de grabar.
