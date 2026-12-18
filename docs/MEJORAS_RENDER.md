# Mejoras de render

Acelerar los previews de las escenas 3D propias de cada video (`04_graphics/<escena>/`).

**Orden recomendado:** 1 y 4 primero, porque son sencillas y ayudan a los previews. Después la 2, que es la que más tiempo puede ahorrar aunque su resultado es incierto. Por último la 3.

Referencia medida en el SOC_667 (18-dic-2026): 290 fotogramas a 1080p, con dos pasadas y por software en 2 procesos, tardaron 7 min 10 s.

## Estado (18-dic-2026)

| Mejora | Estado | Evidencia |
|---|---|---|
| 1. Preview en baja resolución | Hecha | 75 s dibujados a 540×960, sin pasar por 1080p |
| 4. Una sola pasada | Hecha | Capas separadas solo en modo final |
| 2. Tarjeta gráfica | Hecha en la MX150 | Con Vulkan, 75 s en 62 s; por software, 15 min 10 s |
| 3. Solo lo que cambia | Hecha en la biblioteca `tools/scene3d` | Repetir sin cambios: 0,8 s en la escena de prueba |

**Causa probable del fallo de la tarjeta:** con OpenGL (`--use-angle=gl`) y suavizado de bordes, el controlador dejaba objetos o fotogramas sin dibujar de forma intermitente. Con Vulkan no apareció ningún fallo.

**Protección:** el motor compara tres fotogramas de cada escena contra el dibujo por software. Si no coinciden, usa software. No detecta un fallo aislado en otro fotograma.

**Pendiente:** probarlo en otro equipo y con otra tarjeta, y medir un reel largo con capas a 1080p.

## 1. Preview directo en 480p
- Añadir a `render.js` una opción de resolución para que el preview no se dibuje en 1080p.
- Medir el tiempo real.
- **Listo cuando:** el preview de 75 s salga sin pasar por 1080p.

## 2. Arreglar el render con la tarjeta gráfica (MX150)
- Con `--use-angle=gl` desaparecen objetos.
- Probar sombras de menor tamaño, menos memoria, otro modo de ANGLE (Vulkan) y otra versión del driver.
- **Listo cuando:** los fotogramas 42 y 50 de la muestra salgan iguales que por software.

## 3. Renderizar solo lo que cambia
- Dividir el video en tramos y repetir únicamente los modificados.
- **Listo cuando:** corregir una escena no obligue a renderizar todo.

## 4. Una sola pasada para los previews
- Dibujar todo junto y dejar las capas separadas solo para la versión final.
