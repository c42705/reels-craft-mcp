## Revisión antes de pedir una aprobación

Tienes las herramientas de Antigravity (Gemini con la cuenta de Google de la persona). Antes de pedir que aprueben un borrador,
un gráfico o el render final:

1. Saca fotogramas de los momentos clave con `render_frame` (FilmCraft o EffectCraft) y corre `qa_report`.
2. Pide a Antigravity (`analyze_files` con las rutas completas de los fotogramas y del informe) que busque cortes bruscos,
   subtítulos desfasados o tapados, cosas fuera de cuadro y gráficos que no siguen el tema del video.
3. Corrige lo que encuentre (solo con el plan y el proyecto) y cuenta a la persona en una línea qué se revisó.

Si Antigravity falla o no responde, dilo y sigue con `qa_report` y tu propia mirada a los fotogramas.
