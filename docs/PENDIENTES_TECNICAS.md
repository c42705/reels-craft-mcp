# Técnicas construidas a partir del índice creativo

51 técnicas del índice creativo que el motor no podía hacer: 51 hechas, 0 pendientes.

Cada una es un archivo de `src/reels_craft_mcp/techniques/`, se usa con la plantilla `creative` y queda editable por capas en EffectCraft. Para añadir otra, sigue el `README.md` de esa carpeta. Además de la lista se construyó `hand_object`: objetos que responden a la mano con el sonido de su material.

## Estado (19 de diciembre de 2026)

- Cada técnica tiene una prueba de 6 o 7 segundos a 360×640 que se construye y renderiza sin errores. Se revisaron fotogramas de todas.
- Las 43 de pantalla completa se probaron también con la cara de la persona en el círculo flotante.
- Aprobadas por el usuario el 19 de diciembre de 2026, tras ver las cuatro compilaciones. El director creativo las elige según el guion (regla «Elegir las técnicas» de `skills/reels-craft/SKILL.md`).
- Falta usarlas en un reel completo.

## Velocidad de las pruebas (MX150, 2 GB)

- Construir y renderizar una prueba: 7 s de mediana, entre 3 y 54 s. Las 53 seguidas: 8.6 minutos.
- Solo la hoja de fotogramas (`--frames`): unos 2 a 6 s; es lo que conviene mientras se diseña.
- Las más lentas: `push_transition` (54 s), `selective_color` (34 s), `tracked_labels` (18 s).
- Si la tarjeta gráfica está llena, el motor sigue con el procesador; tarda más.

Repetir: `PYTHONPATH=src python3 scripts/technique_test.py NOMBRE --out CARPETA` (con `--media` para las que llevan a la persona).

## Código de otros repositorios

- **Importado:** los contornos de países de Natural Earth (dominio público), para `world_map`, `globe` y `antique_map`.
- **No importado:** el código de animación. Casi todo es web (Remotion, Three.js) y sale como video ya dibujado; con las piezas nativas se construyó rápido y queda editable. No se revisó a fondo el código de cada repositorio.
- Si se importa algo más adelante: leerlo entero antes de ejecutarlo, comprobar la licencia del código y de sus recursos, y conservar el aviso de autoría.

## Prioridad alta (22)

- [x] **1. Diagramas de nodos, sistemas y paquetes de datos** (explicar; fuentes: 7)
  - Qué se ve: Nodos, hilos, colas, baldes de tokens, sobres HTTP/JSON y cajas blueprint con paquetes luminosos y alertas.
  - Cuándo: Explica arquitectura de sistemas, APIs, concurrencia, rate limiting o tokens LLM.; Detalla intercambio de datos entre cliente y servidor o fallos.
  - Hecho: `system`; prueba de 6 s en 8 s; queda editable por capas
- [x] **2. Maquetación de revista editorial y citas** (estilo; fuentes: 6)
  - Qué se ve: Diseño editorial crema o glassmorfismo con cabecera de revista, contador, citas de fuente y panel del hablante.
  - Cuándo: Graba liderazgo de pensamiento, investigaciones con fuentes o análisis de negocio.; Introduce cambios de sección con estética de publicación seria.
  - Hecho: `editorial`; prueba de 6 s en 3 s; queda editable por capas
- [x] **3. Capturas web o de app con foco y checklist** (interfaz; fuentes: 5)
  - Qué se ve: Grabación o captura web/GitHub estable con zoom directo, círculos de énfasis, tarjeta de comentario y checklist lateral.
  - Cuándo: Guía un procedimiento operativo estándar (SOP) o presenta repositorios y webs.; Exige máxima legibilidad sin rebotes ni temblor.
  - Hecho: `screenshot`; prueba de 6 s en 5 s; queda editable por capas
- [x] **4. Cursor animado con auto-zoom, ondas y atajos** (interfaz; fuentes: 5)
  - Qué se ve: Cursor grande guía la vista, dispara ondas de clic, enfoca zonas con zoom automático y muestra teclas pulsadas.
  - Cuándo: Demuestra flujos en apps o webs evitando que el cursor se pierda en móvil.; Enseña atajos de teclado o acciones exactas en pantalla.
  - Hecho: `cursor_demo`; prueba de 6 s en 6 s; queda editable por capas
- [x] **5. Globo terráqueo y mapas 3D con rutas** (3d; fuentes: 5)
  - Qué se ve: Globo o mapa 3D con vuelos de cámara, fronteras iluminadas, arcos entre ciudades, pines, bloques y contadores.
  - Cuándo: Explica expansión internacional, logística, mercados globales o rutas comerciales.; Compara regiones económicas o sedes entre países.
  - Hecho: `world_map`, `globe`; prueba de 6 s en 29 s; queda editable por capas. Límite: contornos sencillos, sin ciudades ni relieve
- [x] **6. Gráficos animados de línea, barras y dona** (datos; fuentes: 5)
  - Qué se ve: Curvas de línea con cifra en el cabezal, barras crecientes, gráficos de dona y pines anotados con fuente.
  - Cuándo: Narra crecimiento, tendencias o proporciones marcando hitos clave y proyección.; Respalda argumentos de negocio citando la fuente del dato.
  - Hecho: `chart`; prueba de 6 s en 4 s; queda editable por capas
- [x] **7. IDE, código y flujo de prompt o agente IA** (interfaz; fuentes: 5)
  - Qué se ve: Editor IDE con autocompletado, prompts tecleados seguidos por cámara, streaming de agentes, llamadas a herramientas y resultado.
  - Cuándo: Habla de programación asistida, agentes de IA o flujos de prompt a producto.; Muestra procesos de servidores, logs o automatizaciones en tiempo real.
  - Hecho: `code_editor`, `prompt`; prueba de 6 s en 13 s; queda editable por capas
- [x] **8. Componentes y tarjetas UI con transiciones continuas** (interfaz; fuentes: 4)
  - Qué se ve: Elementos UI aislados (toggles, tarjetas NEW, buscadores, notificaciones) que mutan de un estado al siguiente.
  - Cuándo: Anuncia lanzamientos o explica una función específica sin mostrar toda la pantalla.; Muestra distintas capacidades encadenadas de una plataforma digital.
  - Hecho: `ui_morph`; prueba de 6 s en 6 s; queda editable por capas
- [x] **9. Diagrama de flujo y estados con trazo vivo** (explicar; fuentes: 4)
  - Qué se ve: Diagramas de arquitectura, carriles o estados dibujados a mano por color de actor con pulsos circulando por flechas.
  - Cuándo: Explica cómo se comunican sistemas, APIs, equipos o trabajo humano frente a IA.; Detalla cambios de estado en un proceso lógico o de negocio.
  - Hecho: `flow`; prueba de 6 s en 7 s; queda editable por capas
- [x] **10. Hablante en burbuja PiP sobre demo o gráficos** (persona; fuentes: 4)
  - Qué se ve: Hablante encogido en burbuja circular o anillo tipo story sobre pantalla completa mientras clics o celdas ocurren al hablar.
  - Cuándo: Narra tutoriales, demos o consultas de IA manteniendo contacto visual discreto.; Alterna entre opinión a cámara y pruebas documentales amplias.
  - Hecho: `pip_demo`; prueba de 7 s en 14 s; queda editable por capas
- [x] **11. Interfaz limpia reconstruida con cursor y ventanas** (interfaz; fuentes: 4)
  - Qué se ve: Pantallas de apps, URLs y escritorios simulados reconstruidos en limpio con clics suaves, scroll y orbital de integraciones.
  - Cuándo: Demuestra funciones de una app cuando la grabación real queda pixelada.; Explica integraciones SaaS sin usar capturas desordenadas.
  - Hecho: `browser`; prueba de 6 s en 6 s; queda editable por capas
- [x] **12. Terminal de comandos con tecleo humano** (interfaz; fuentes: 4)
  - Qué se ve: Ventana de consola macOS sobria donde los comandos se teclean en vivo con correcciones, salida en colores y spinners.
  - Cuándo: Presenta herramientas técnicas, scripts, instalaciones o flujos de desarrollo.; Muestra comandos reales en móvil sin brillos neón exagerados.
  - Hecho: `terminal`; prueba de 6 s en 5 s; queda editable por capas
- [x] **13. Carrera de barras y rankings animados** (datos; fuentes: 3)
  - Qué se ve: Barras que se adelantan, tablas que se reordenan en vivo y ejes dinámicos mostrando evolución temporal.
  - Cuándo: Compara competidores, cuotas de mercado o rankings a lo largo del tiempo.; Destaca un punto de inflexión o adelantamiento entre empresas.
  - Hecho: `bar_race`; prueba de 6 s en 6 s; queda editable por capas
- [x] **14. Conversación de chat animada con burbujas** (interfaz; fuentes: 3)
  - Qué se ve: Burbujas de chat con puntos de escritura, rebote elástico, scroll automático o tics azules sincronizados al habla.
  - Cuándo: Dramatiza mensajes de clientes, soporte, pruebas sociales o chats con IA.; Trata temas de mensajería y comunicación digital.
  - Hecho: `chat`; prueba de 6 s en 8 s; queda editable por capas
- [x] **15. Foco luminoso y zoom sobre documento** (explicar; fuentes: 3)
  - Qué se ve: Captura web, documento o foto de prensa oscurecida salvo el foco de luz que acerca una cláusula con nota al margen.
  - Cuándo: Analiza contratos, noticias filtradas, reportes o código señalando un fragmento exacto.; Destaca el dato clave dentro de una página densa.
  - Hecho: `document`; prueba de 6 s en 5 s; queda editable por capas
- [x] **16. Pizarra y cuaderno con trazos dibujados a mano** (explicar; fuentes: 3)
  - Qué se ve: Trazos de rotulador, flechas, notas adhesivas y dibujos en pizarra o cuaderno rayado se dibujan solos entre páginas.
  - Cuándo: Desglosa un esquema, flujo o idea abstracta de forma didáctica paso a paso.; Simula explicar el concepto anotándolo en una libreta o pizarra.
  - Hecho: `whiteboard`; prueba de 6 s en 5 s; queda editable por capas
- [x] **17. Transición por velocidad, capas 2.5D y empuje** (transicion; fuentes: 3)
  - Qué se ve: Cortes empatando velocidad con desplazamiento del 12%, zoom inverso, rack-focus o objetos 2.5D cruzando frente al lente.
  - Cuándo: Cambia de escena, época o bloque temático sin que el corte se sienta brusco.; Conecta ideas atravesando capas visuales de forma fluida.
  - Hecho: `push_transition`; prueba de 7 s en 54 s; queda editable por capas
- [x] **18. Anotaciones a mano sobre capturas de pantalla** (explicar; fuentes: 2)
  - Qué se ve: Círculos, flechas y notas en tinta o rotulador marcan fallos y botones sobre capturas antes de mostrar la solución.
  - Cuándo: Señala errores, botones o áreas concretas dentro de una interfaz o esquema.; Critica un diseño actual y muestra cómo mejorarlo paso a paso.
  - Hecho: `screenshot`; prueba de 6 s en 5 s; queda editable por capas
- [x] **19. Botón CTA o Seguir pulsado con confeti** (interfaz; fuentes: 2)
  - Qué se ve: Cursor grande se desliza hasta botón CTA o Seguir, hace clic con compresión, lanza confeti y pliega a logo.
  - Cuándo: Invita al espectador a seguir la cuenta o registrarse al cierre del reel.; Remata un reel de producto dirigiendo a una acción concreta.
  - Hecho: `cta_button`; prueba de 6 s en 11 s; queda editable por capas
- [x] **20. Navegador 9:16 con seguimiento e insertado PiP** (interfaz; fuentes: 2)
  - Qué se ve: Grabación de navegador reencuadrada a 9:16 siguiendo interacciones con presentador en esquina y CTA de comentarios.
  - Cuándo: Demuestra un flujo web en vertical sin que el espectador pierda el foco.; Promociona una herramienta pidiendo comentar para recibir el enlace.
  - Hecho: `screen_follow`; prueba de 7 s en 14 s; queda editable por capas. Límite: la captura debe tener buena resolución para el zoom
- [x] **21. Tabla de niveles (Tier list) y clasificación** (datos; fuentes: 2)
  - Qué se ve: Tabla de rangos S a F o widgets tipo vidrio donde cada elemento cae a su nivel al nombrarlo.
  - Cuándo: Clasifica herramientas, modelos de IA, estrategias o empresas por calidad.; Evalúa opciones verificando requisitos frente a la cámara.
  - Hecho: `tier_list`; prueba de 6 s en 5 s; queda editable por capas
- [x] **22. Widgets financieros, calculadora y flujo de capital** (datos; fuentes: 2)
  - Qué se ve: Calculadora translúcida, ticker bursátil, notificación bancaria, fórmulas y diagramas accionariales sobre capturas.
  - Cuándo: Desglosa finanzas, rentabilidad, inversiones, tarifas o estructura societaria.; Convierte cálculos de negocio en apoyos visuales tangibles.
  - Hecho: `finance`; prueba de 6 s en 6 s; queda editable por capas

## Prioridad media (26)

- [x] **23. Montaje sincronizado al BPM con rampas de velocidad** (ritmo; fuentes: 4)
  - Qué se ve: Cortes al pulso del BPM, rampas de velocidad, destellos y drop musical coincidiendo con el corte principal.
  - Cuándo: Condensa logros o funciones en ráfagas rápidas al compás musical.; Acelera el ritmo en el clímax o punto de inflexión narrativo.
  - Hecho: `beat_montage`; prueba de 6 s en 7 s; queda editable por capas. Límite: hay que indicar el BPM; no lo detecta de la música
- [x] **24. Texto glitch, decodificado, máquina y split-flap** (texto; fuentes: 4)
  - Qué se ve: Caracteres que ciclan glifos hasta decodificarse, separación RGB datamosh, máquina de escribir y tablero mecánico split-flap.
  - Cuándo: Revela cifras ocultas, códigos, errores técnicos o disrupciones de industria.; Anuncia lanzamientos, ciudades o cambios de estado.
  - Hecho: `text_decode`; prueba de 6 s en 4 s; queda editable por capas
- [x] **25. Animación y despiece vectorial de logotipo** (estilo; fuentes: 3)
  - Qué se ve: Logotipo se traza progresivamente, se descompone en piezas móviles o aterriza con onda y destello.
  - Cuándo: Cierra el reel reforzando la identidad de marca o presenta una empresa.; Abre un video de lanzamiento de producto digital.
  - Hecho: `logo_draw`; prueba de 6 s en 4 s; queda editable por capas. Límite: cinco símbolos propios; no importa un logo SVG
- [x] **26. Despiece 3D, rayos X y vista técnica** (3d; fuentes: 3)
  - Qué se ve: Objeto 3D se abre en corte transversal, se despieza por capas o muta por cortinilla en plano técnico.
  - Cuándo: Explica arquitectura interna, código o componentes de un producto físico o digital.; Conecta el aspecto exterior con circuitos o ingeniería oculta.
  - Hecho: `exploded`; prueba de 6 s en 6 s; queda editable por capas
- [x] **27. Enjambre de partículas formando logos o cifras** (3d; fuentes: 3)
  - Qué se ve: Miles de puntos o partículas luminosas convergen formando una palabra, logotipo o gran cifra y luego se disuelven.
  - Cuándo: Visualiza conceptos de IA, redes neuronales o datos abstractos.; Celebra un hito numérico o revela una marca con impacto.
  - Hecho: `particles`; prueba de 6 s en 14 s; queda editable por capas
- [x] **28. Estética tech de cristal y microtextos HUD** (estilo; fuentes: 3)
  - Qué se ve: Tarjetas de vidrio en 3D, cinta violeta alrededor del hablante, microtextos HUD y tipografía audaz de alto contraste.
  - Cuándo: Habla de IA avanzada, software o lanzamientos con estética tecnológica sofisticada.; Busca alto contraste moderno para explicar producto SaaS.
  - Hecho: `hud`; prueba de 6 s en 7 s; queda editable por capas
- [x] **29. Papelería oficial, sellos de goma y fichas** (estilo; fuentes: 3)
  - Qué se ve: Papel crema, fichas rayadas, marcos 35mm, formularios mecanografiados y sellos rojos reservados para veredictos.
  - Cuándo: Emite conclusiones firmes sobre casos de negocio, regulación o trámites.; Presenta estudios, libros o cumplimiento normativo con tono documental.
  - Hecho: `official_card`; prueba de 6 s en 6 s; queda editable por capas
- [x] **30. Ecuaciones, vectores y curvas matemáticas** (explicar; fuentes: 2)
  - Qué se ve: Fórmulas manuscritas, ecuaciones, curvas matemáticas y flechas de fuerza proporcionales dibujadas progresivamente.
  - Cuándo: Explica la fórmula o lógica matemática detrás de una métrica o algoritmo.; Cuantifica escalas físicas o equivalencias numéricas de impacto.
  - Hecho: `math_plot`; prueba de 6 s en 8 s; queda editable por capas
- [x] **31. Gráficos 2.5D y morfosis de métricas** (datos; fuentes: 2)
  - Qué se ve: Cadenas causales en 2.5D y gráficos que mutan de un tipo a otro enfocando un indicador concreto.
  - Cuándo: Explica flujos de capital, causas y consecuencias entre varios actores.; Cambia de perspectiva sobre un mismo conjunto de datos.
  - Hecho: `metric_morph`; prueba de 6 s en 5 s; queda editable por capas
- [x] **32. Gráficos y fichas anclados al objeto real** (datos; fuentes: 2)
  - Qué se ve: Gráficos, estadísticas o fichas técnicas ancladas por seguimiento directamente sobre la geometría de fotos o video.
  - Cuándo: Conecta datos cuantitativos o especificaciones con el objeto real en pantalla.; Alterna metraje rápido guiado por voz con rótulos seguidores.
  - Hecho: `tracked_labels`; prueba de 7 s en 18 s; queda editable por capas. Límite: pierde el punto si una mano lo tapa
- [x] **33. Pictogramas ISOTYPE para escalar cifras** (datos; fuentes: 2)
  - Qué se ve: Cifra gigante respaldada por cadenas o multitudes de iconos repetidos que crecen cláusula por cláusula.
  - Cuándo: Hace físicamente comprensible una estadística aislada de población o mercado.; Explica dinámicas económicas con proporciones visuales simples.
  - Hecho: `pictogram`; prueba de 6 s en 4 s; queda editable por capas
- [x] **34. Ritmo y estética cinematográfica pausada** (ritmo; fuentes: 2)
  - Qué se ve: Bandas cinematográficas, etalonaje fílmico, etiquetas de lugar y cortes guiados por respiración dejando respiro emocional.
  - Cuándo: Edita historias de fundadores, documentales breves o segmentos reflexivos.; Evita cortes mecánicos dando peso dramático a conclusiones.
  - Hecho: `cinema`; prueba de 7 s en 17 s; queda editable por capas
- [x] **35. Tablero de evidencias con hilo rojo** (estilo; fuentes: 2)
  - Qué se ve: Recortes B/N semitono con borde blanco conectados mediante hilo rojo y etiquetas bajo luz tenue dramática.
  - Cuándo: Investiga fraudes, caídas de empresas, misterios tecnológicos o casos complejos.; Conecta pistas y actores ocultos en una narrativa de investigación.
  - Hecho: `evidence_board`; prueba de 6 s en 7 s; queda editable por capas
- [x] **36. Ticket de impresora térmica línea a línea** (explicar; fuentes: 2)
  - Qué se ve: Impresora térmica imprime un ticket largo línea por línea con datos o giro narrativo y luego lo arranca.
  - Cuándo: Desglosa costos, facturas, gastos ocultos o lista breve de cargos.; Responde a una pregunta de suspenso revelando la causa oculta.
  - Hecho: `receipt`; prueba de 6 s en 6 s; queda editable por capas
- [x] **37. Tipografía cinética variable y trazados curvos** (texto; fuentes: 2)
  - Qué se ve: Revelación por carácter, onda en fuente variable, letras en matriz de puntos y texto siguiendo un trazado curvo.
  - Cuándo: Introduce titulares tecnológicos modernos o da énfasis gradual a una frase.; Crea transiciones tipográficas llamativas en cierres o capítulos.
  - Hecho: `kinetic_type`; prueba de 6 s en 3 s; queda editable por capas
- [x] **38. Árbol binario y escalones minimalistas sobre negro** (explicar; fuentes: 2)
  - Qué se ve: Líneas finas blancas sobre fondo negro donde un punto ramifica en árbol o salta escalones generando una órbita.
  - Cuándo: Explica decisiones binarias, efecto compuesto, hábitos o progreso por etapas.; Visualiza superación de hitos de forma limpia y abstracta.
  - Hecho: `tree`; prueba de 6 s en 5 s; queda editable por capas
- [x] **39. Cuadrícula bento dinámica con hablante en celda** (persona; fuentes: 1)
  - Qué se ve: Hablante se desliza suavemente entre pantalla completa y una celda de cuadrícula bento con tiras etiquetadas y glitch.
  - Cuándo: Organiza varios bloques visuales simultáneos sin cortar al presentador.; Muestra múltiples vistas de producto en un mosaico ordenado.
  - Hecho: `bento`; prueba de 7 s en 18 s; queda editable por capas
- [x] **40. Escena B/N con color selectivo e inundación final** (estilo; fuentes: 1)
  - Qué se ve: Escena en blanco y negro donde solo el producto tiene color hasta que el color inunda todo en el giro.
  - Cuándo: Contrasta el problema antiguo en gris frente a la solución o punto de inflexión.; Subraya visualmente el momento en que aparece el producto.
  - Hecho: `selective_color`; prueba de 7 s en 34 s; queda editable por capas
- [x] **41. Frases integradas en soportes reales sucesivos** (texto; fuentes: 1)
  - Qué se ve: Cada frase aparece dentro de un soporte distinto: periódico, chat, recibo, libreta o barra de búsqueda web.
  - Cuándo: Cita fuentes diversas o cambia de perspectiva rápidamente en una narración.; Mantiene frescura visual ilustrando el contexto de cada frase.
  - Hecho: `phrase_supports`; prueba de 6 s en 8 s; queda editable por capas
- [x] **42. Gráficos de duración y acumulación de proceso** (explicar; fuentes: 1)
  - Qué se ve: Reloj en marcha, anillo de tiempo, objetos apilados por caída y muro de fotos mostrando evolución.
  - Cuándo: Explica duración de tareas, ahorro de tiempo o acumulación de resultados.; Ilustra cómo pequeños esfuerzos se apilan en un gran volumen.
  - Hecho: `process_time`; prueba de 6 s en 5 s; queda editable por capas
- [x] **43. Mapas históricos y satelitales con marcador rojo** (broll; fuentes: 1)
  - Qué se ve: Mapas antiguos o satelitales con trazo de marcador rojo dibujado encima, etiquetas pegadas, calendarios y sellos.
  - Cuándo: Ubica acontecimientos en el mapa marcando rutas, fechas o precios.; Cuenta historias económicas o geopolíticas con estética tangible.
  - Hecho: `antique_map`; prueba de 6 s en 11 s; queda editable por capas. Límite: sin imágenes de satélite
- [x] **44. Onda de audio reactiva a la voz con progreso** (sonido; fuentes: 1)
  - Qué se ve: Ondas de amplitud o barras de frecuencia reaccionan al audio junto a una barra de progreso temporal.
  - Cuándo: Reproduce un fragmento de audio externo, llamada o cita de podcast sin video.; Acompaña notas de voz filtradas o entrevistas solo de audio.
  - Hecho: `voice_wave`; prueba de 7 s en 17 s; queda editable por capas
- [x] **45. Pegatinas isométricas vectoriales extruidas** (estilo; fuentes: 1)
  - Qué se ve: Ilustraciones isométricas planas con contorno negro grueso y grosor extruido que entran con fotogramas clave.
  - Cuándo: Ilustra conceptos técnicos o piezas de software de forma gráfica limpia.; Acompaña listas o tarjetas sin recurrir a fotos reales.
  - Hecho: `iso_sticker`; prueba de 6 s en 13 s; queda editable por capas. Límite: 8 iconos disponibles
- [x] **46. Simulación estadística y curva de distribución** (datos; fuentes: 1)
  - Qué se ve: Miles de trayectorias simuladas se abren en abanico y se apilan formando una curva de distribución.
  - Cuándo: Explica riesgo, azar, probabilidades de negocio o simulaciones Monte Carlo.; Visualiza dispersión de resultados posibles frente a un promedio.
  - Hecho: `distribution`; prueba de 6 s en 5 s; queda editable por capas
- [x] **47. Transición estilo genio hacia ventanas de escritorio** (transicion; fuentes: 1)
  - Qué se ve: Alterna cámara completa del hablante con ventanas de terminal, editor o chat IA mediante deformación estilo genio.
  - Cuándo: Muestra su flujo real de trabajo técnico pasando de hablar a enseñar el escritorio.; Enfatiza apertura y cierre rápido de herramientas en vivo.
  - Hecho: `genie`; prueba de 7 s en 16 s; queda editable por capas
- [x] **48. Zoom por lupa hacia detalle y página pelada** (transicion; fuentes: 1)
  - Qué se ve: Zoom atraviesa una lupa hacia micro-detalles con rótulos y pasa mediante barrido de página pelada a modo collage.
  - Cuándo: Pasa de explicar un concepto técnico general a su funcionamiento interno o historia.; Conecta vista macro con detalle minúsculo.
  - Hecho: `magnifier`; prueba de 7 s en 14 s; queda editable por capas

## Prioridad baja (3)

- [x] **49. Lluvia digital Matrix y líneas CRT** (estilo; fuentes: 1)
  - Qué se ve: Fondo de lluvia de caracteres brillantes, sujeto formado por código ASCII, resplandor fosforescente y barrido CRT.
  - Cuándo: Trata temas de ciberseguridad, código oculto o funcionamiento interno de sistemas.; Da identidad hacker inmediata en los primeros segundos.
  - Hecho: `matrix_rain`; prueba de 6 s en 7 s; queda editable por capas
- [x] **50. Panel de control industrial con interruptores y alertas** (explicar; fuentes: 1)
  - Qué se ve: Tablero industrial con interruptores físicos, contadores de 7 segmentos y destellos rojos de fallo.
  - Cuándo: Explica fallos de infraestructura, límites de sistema, alertas o apagones.; Simula sobrecarga operativa en sistemas críticos.
  - Hecho: `control_panel`; prueba de 6 s en 9 s; queda editable por capas
- [x] **51. Simulador de reproductor con búfer y latencia** (interfaz; fuentes: 1)
  - Qué se ve: Simulación de reproductor de video con barra de búfer, selector de calidad, spinner y bloques de señal.
  - Cuándo: Explica streaming, latencia, compresión de video o redes de entrega (CDN).; Ilustra tiempos de carga y degradación de calidad.
  - Hecho: `player`; prueba de 6 s en 6 s; queda editable por capas
