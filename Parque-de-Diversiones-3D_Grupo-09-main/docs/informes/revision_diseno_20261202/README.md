# Revisión del diseño editable

Cambios respaldados: `scene/layout.py` (diseño editable: ubicación de la rueda y el carrusel, casetas, senderos Bézier y personas que los recorren), atracciones y escenario que leen sus posiciones del diseño, y el editor del plano con la paleta Caseta, Sendero y Persona. Por indicación del usuario se retiraron las plantillas, la comprobación de choques, el archivo de diseño y la edición del mobiliario: bancos, faroles y vegetación son parte fija del escenario.

`validar_funciones.py` aprobó 73 de 73 casos con contexto OpenGL real (Intel Iris Xe Graphics, OpenGL 4.6.0, Python 3.12.4, Pygame 2.6.1). Se generaron 22 capturas a 1360 × 820 sin errores OpenGL. Las interacciones se verificaron con eventos sintéticos de Pygame; no se repitió una revisión manual con teclado y ratón físicos.
