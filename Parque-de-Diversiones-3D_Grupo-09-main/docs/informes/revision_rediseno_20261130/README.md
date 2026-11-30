# Revisión del rediseño por editores

Cambios de la app respaldados: página Parque con tarjetas por atracción, editores de la montaña rusa, la rueda, el carrusel y el plano, física por conservación de la energía, De Casteljau, cabinas con matrices propias, techo de revolución, cerco por envolvente convexa, parterres recortados y rellenados, techo B-rep de las casetas y tema visual. Se retiró el Laboratorio de capas.

`validar_funciones.py` se reescribió para la nueva interfaz y aprobó 67 de 67 casos con contexto OpenGL real (Intel UHD Graphics 620, OpenGL 4.6.0, Python 3.12.0, Pygame 2.6.1). Se generaron 19 capturas a 1360 × 820 sin errores OpenGL (`capturas.json`). Las interacciones se verificaron con eventos sintéticos de Pygame; no se repitió una revisión manual con teclado y ratón físicos.
