# Revisión del diseño editable

Cambios respaldados: `scene/layout.py` (diseño editable, plantillas Clásico, Feria y Jardín, comprobación de choques, archivo JSON), atracciones y escenario que leen sus posiciones del diseño, y el editor del plano con paleta, Plantilla, Guardar y Abrir.

`validar_funciones.py` aprobó 75 de 75 casos con contexto OpenGL real (Intel Iris Xe Graphics, OpenGL 4.6.0, Python 3.12.4, Pygame 2.6.1). Se generaron 22 capturas a 1360 × 820 sin errores OpenGL. Las interacciones se verificaron con eventos sintéticos de Pygame; no se repitió una revisión manual con teclado y ratón físicos.
