# Renderizado

Esta capa representa el estado de `scene/` y las geometrías de `geometry/`, `rides/` y `scenery/` en una ventana OpenGL. La aplicación crea el contexto y construye `Renderer` después de inicializar Pygame.

## Responsabilidades

- `renderer.py`: contexto gráfico, cámara, primitivas, escena principal y composición de los mixins.
- `interface.py`: navegación, controles visibles, ayuda y pantalla de semanas.
- `studio.py`: editor 2D y demostraciones visuales de algoritmos y transformaciones.
- `park3d/assets.py`: decodificación de imágenes y carga de texturas al contexto OpenGL.
- `scenery/`: `materials.py` (paleta y texturas), `terrain.py` (terreno, senderos, agua y vegetación) y `architecture.py` (quioscos con toldos Bézier, portada y bóveda CSG). `landscape.py` los reúne en `LandscapeMixin`.
- `rides/`: `coaster.py`, `wheel.py` y `carousel.py`, con piezas compartidas en `common.py`. `attractions.py` los reúne en `AttractionsMixin`.
- `studio.py` incluye además las capas de superficie de Bézier, CSG, zonas (recorte de polígonos y relleno) y B-rep.

## Ciclo de una imagen

1. `ParkApplication` procesa eventos y actualiza el estado del parque.
2. La aplicación selecciona la vista del parque, editor, temario o ayuda.
3. `Renderer` configura cámara, proyección, profundidad, sombreado e iluminación.
4. Los mixins dibujan objetos de escena y paneles de interfaz.
5. Pygame intercambia los buffers al final del ciclo.

## Presentación visual

La iluminación diurna combina una componente ambiental contenida, una luz principal cálida y un relleno frío. La niebla lineal comienza a 55 unidades de distancia de cámara y termina a 145; el perfil nocturno conserva el intervalo 32–101. La dirección del sol se mantiene alineada con la proyección de sombras sobre el suelo. Estos ajustes utilizan el pipeline fijo de OpenGL.

Los botones del parque señalan los estados activos con una línea inferior. El texto del temario se distribuye según las medidas de la fuente para respetar el ancho de cada celda. Las muestras de rasterización reservan espacios para sus títulos, sin cambiar los algoritmos de `geometry/`.

## Recursos y contexto

Las texturas OpenGL se deben cargar cuando ya existe un contexto gráfico activo. Usa `park3d.assets.load_texture(Path(...))` para imágenes distribuidas en `assets/`. El helper aplica repetición UV y filtros mipmap; si la imagen falta o está dañada devuelve `None`, y quien la usa conserva su material procedural.

## Convenciones

- Mantén las fórmulas geométricas fuera de este paquete.
- Mantén el estado del parque fuera de las rutinas de dibujo.
- Agrupa en `interface.py` los elementos de navegación y en `studio.py` las visualizaciones didácticas.
- Si un archivo de renderizado crece demasiado, extrae un mixin por responsabilidad y documenta su contrato antes de cambiar la herencia de `Renderer`.
