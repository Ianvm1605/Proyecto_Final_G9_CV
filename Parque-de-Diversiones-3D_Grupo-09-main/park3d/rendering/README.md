# Renderizado

Esta capa representa el estado de `scene/` y las geometrías de `geometry/`, `rides/` y `scenery/` en una ventana OpenGL. La aplicación crea el contexto y construye `Renderer` después de inicializar Pygame.

## Responsabilidades

- `renderer.py`: contexto gráfico, cámara, primitivas, escena principal y composición de los mixins.
- `interface.py`: navegación, controles de Parque y página de Ayuda.
- `build_editor.py`: cuadrícula del Constructor, catálogo, selección de objetos y vista previa 3D.
- `coaster_editor.py`, `wheel_editor.py` y `carousel_editor.py`: editores de las tres atracciones. Comparten la distribución y los controles de cámara de `editor_base.py`.
- `park3d/assets.py`: decodificación de imágenes y carga de texturas al contexto OpenGL.
- `scenery/`: `materials.py` (paleta y texturas), `terrain.py` (terreno y vegetación) y `architecture.py` (casetas con toldos Bézier, portada y bóveda CSG). `landscape.py` los reúne y dibuja el diseño editable, el agua y los visitantes.
- `rides/`: `coaster.py`, `wheel.py` y `carousel.py`, con piezas compartidas en `common.py`. `attractions.py` los reúne en `AttractionsMixin`.

## Ciclo de una imagen

1. `ParkApplication` procesa eventos y actualiza el estado del parque.
2. La aplicación selecciona la vista de Parque, Constructor, un editor de atracción o Ayuda.
3. `Renderer` configura cámara, proyección, profundidad, sombreado e iluminación.
4. Los mixins dibujan objetos de escena y paneles de interfaz.
5. Pygame intercambia los buffers al final del ciclo.

## Presentación visual

La iluminación diurna combina una componente ambiental contenida, una luz principal cálida y un relleno frío. La niebla lineal comienza a 55 unidades de distancia de cámara y termina a 145; el perfil nocturno conserva el intervalo 32–101. La dirección del sol se mantiene alineada con la proyección de sombras sobre el suelo. Estos ajustes utilizan el pipeline fijo de OpenGL.

El panel **Vista** muestra el estado de las opciones de renderizado. Las muestras de rasterización se muestran en el editor de la rueda y usan los algoritmos de `geometry/`.

## Recursos y contexto

Las texturas OpenGL se deben cargar cuando ya existe un contexto gráfico activo. Usa `park3d.assets.load_texture(Path(...))` para imágenes distribuidas en `assets/`. El helper aplica repetición UV y filtros mipmap; si la imagen falta o está dañada devuelve `None`, y quien la usa conserva su material procedural.

## Convenciones

- Mantén las fórmulas geométricas fuera de este paquete.
- Mantén el estado del parque fuera de las rutinas de dibujo.
- Agrupa la navegación en `interface.py` y las visualizaciones didácticas en el editor de la atracción correspondiente.
- Si un archivo de renderizado crece demasiado, extrae un mixin por responsabilidad y documenta su contrato antes de cambiar la herencia de `Renderer`.
