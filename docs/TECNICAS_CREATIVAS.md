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

«Probada» = hecha en EffectCraft con el SOC_665 y guardada como proyecto editable.

| # | Técnica | Cuándo la pide el guion | Estado | Fuente |
|---|---|---|---|---|
| 1 | **Palabra gigante detrás de la persona, con la sala a oscuras** | Una idea clave por video | Probada | facecammaxxing |
| 2 | **Tarjetas en órbita** que pasan por delante y por detrás | Listas de 3 a 6 ideas | Probada | facecammaxxing, claude-editing-skills |
| 3 | **Imagen congelada con contorno blanco** | Giro, duda, error, presentación de alguien | Probada | facecammaxxing |
| 4 | **La cabeza sobresale de un panel con datos** | Comparar cifras reales | Por probar | facecammaxxing, claude-editing-skills |
| 5 | **Cámara por encima del hombro**: un lado «antes», el otro «después» | Contrastes | Por probar | facecammaxxing |
| 6 | **Cambio de escenario** detrás de la persona | Recorrer situaciones o épocas | Por probar | claude-editing-skills |
| 7 | **Corte por forma**: un objeto se convierte en otro igual de redondo o cuadrado | Analogías | Por probar | claude-editing-skills |
| 8 | **Marcador a mano**: círculo, subrayado, tachado | Corregir o destacar una palabra | Por probar | HyperFrames |
| 9 | **Agobio alrededor**: avisos y tareas que se acumulan alrededor de ella | Saturación, exceso de herramientas | Por probar | HyperFrames |
| 10 | **Texto que se rompe o se forma con partículas** | Algo que se pierde o se construye | Por probar | HyperFrames |
| 11 | **Collage de papel** recortado, con movimiento a saltos | Historias, crítica, tono editorial | Por probar | HyperFrames |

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

1. El agente lee la transcripción y propone conceptos, como ahora. Estas técnicas se suman a la lista de recursos; no son plantillas fijas.
2. Cada técnica será una pieza del plan con parámetros y tiempos anclados a palabras.
3. `build_graphics` la construye como `.ecproj` con capas con nombre, y saca un preview corto.
4. FilmCraft recibe el render enlazado. Para cambios, se edita el `.ecproj` y se actualiza.

Para no repetir estilo: ninguna técnica de las 11 debería ser protagonista en dos videos seguidos.

## Prueba

`data/outputs/soc_665/09_review/muestra_tecnicas/` (local): tres `.ecproj` y `muestra_tecnicas.mp4`, 10,4 s. Dibujar las tres tardó 95 s; recortar a la persona, 152 s.

Límites: se montó con un script de prueba, todavía no desde el plan. El borde del contorno blanco se ve algo irregular en el pelo.
