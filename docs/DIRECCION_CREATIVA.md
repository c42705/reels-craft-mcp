# Dirección creativa y biblioteca de técnicas (diseño, sin implementar)

## Principio
- El 3D es un recurso, no un estilo obligatorio. **No todos los videos llevan 3D.**
- El agente lee la transcripción y decide qué recurso cuenta mejor cada idea, o si basta con la persona hablando.
- Cada video tiene su propio mundo visual. Lo único común es el verde institucional `#B2DD4C`.
- Nadie escribe código para hacer un video: el agente elige y combina piezas desde el plan.

## Regla: primero lo nativo

El entregable es un proyecto que una persona pueda ajustar. Para cada elemento usa la primera opción que sirva:

1. **FilmCraft**: cortes, textos en pantalla, subtítulos, formas simples, música y sonidos.
2. **EffectCraft**: gráficos animados y objetos 3D. Cada objeto es una capa con nombre; texto, color, luz, cámara y movimiento quedan editables. Para 3D usa la plantilla `scene`.
3. **Motor 3D externo** (`plan.scene3d`): solo si EffectCraft no puede con la escena. Sale como video ya dibujado: díselo al usuario **antes** de pedir la aprobación y explica qué no podrá editar.

La persona recortada y el B-roll siempre son video; su posición y sus efectos sí se editan.

**Evidencia (18-dic-2026, SOC_665):** una escena de 5,9 s con 37 capas nativas tardó 86 s en construirse y dibujarse. Tras cambiar un texto y un color en EffectCraft, FilmCraft quedó actualizado en 84 s. No hay enlace en vivo: hay que ejecutar `refresh_graphic_render`.

## Cómo decide el agente
1. **Leer el guion:** tema, tono, metáforas, objetos que se nombran, cifras, contrastes y emoción.
2. **Proponer 2 o 3 conceptos distintos**, al menos uno sin 3D, y compararlos con los videos anteriores para no repetirse.
3. **Elegir el recurso por tramo y escribir el motivo:**

| Si el guion… | Recurso que suele encajar |
|---|---|
| nombra objetos o usa una metáfora física | Escena 3D |
| explica un proceso o una relación | Infografía animada (HTML o EffectCraft) |
| habla de personas, lugares o situaciones | B-roll |
| es íntimo, emotivo o testimonial | Persona a cuadro, casi sin gráficos |
| da una cifra o un contraste fuerte | Tipografía en movimiento |

4. **Mostrar una muestra corta** y esperar la aprobación antes de producir el video completo.

La tabla orienta; no es una regla fija. El coste de render también cuenta en la decisión.

## Biblioteca de piezas combinables
Se extrae de la escena del SOC_667 (`reel.html`) y crece con cada video:
- **Objetos:** ventana, bloque, engranaje, calendario, reloj, medidor, silla, caja, etiqueta, figura.
- **Movimientos:** caer, subir, aparecer, entrar de lado, caer por trampilla, derrumbe, encajar, comprimir.
- **Presentadora:** recortada dentro del mundo, cambio de escala, sombra real, objetos delante y detrás.
- **Ambiente:** paleta por acto, luz, cámara, textos en la pared, partículas y sonido por impacto.

Cada pieza recibe texto, color, tamaño y posición. Su tiempo se ancla a una **palabra** de la transcripción, no a un segundo fijo: si cambia el corte, la animación se ajusta sola.

## Riesgo que hay que evitar
Una biblioteca cerrada volvería a producir videos iguales. Por eso el agente puede crear piezas nuevas para un video, y el control de calidad avisa si un video se parece demasiado a los anteriores.

## Listo cuando
1. El SOC_667 se reproduce desde un plan, sin tiempos escritos a mano.
2. Otro SOC con 3D se ve claramente distinto, sin modificar código.
3. En un guion donde el 3D no aporta, el agente elige otro recurso y explica por qué.
4. El instalador deja todo funcionando en un equipo nuevo.
