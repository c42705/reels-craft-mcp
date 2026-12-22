## Revisión antes de pedir una aprobación

Tienes un subagente llamado `revisor` que ve imágenes. Antes de pedir que aprueben un borrador, un gráfico o el render final:

1. Saca fotogramas de los momentos clave con `render_frame` (FilmCraft o EffectCraft) y corre `qa_report`.
2. Llama al subagente `revisor` con las rutas completas de los fotogramas y del informe.
3. Corrige lo que encuentre (solo con el plan y el proyecto) y cuenta a la persona en una línea qué se revisó.
