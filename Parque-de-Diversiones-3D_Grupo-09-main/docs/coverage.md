# Cobertura del sílabo en Parque Visual 3D

Esta tabla sirve como guía de demostración e informe: cada concepto no sólo se menciona, sino que tiene una evidencia observable en la aplicación.

| Semana | Tema | Evidencia en el proyecto |
|---:|---|---|
| 1 | Evolución, impacto y hardware gráfico | `H` muestra GPU, versión de OpenGL y aplicaciones de las técnicas. |
| 2 | Objetos 2D, cápsula convexa, Graham | Plano interactivo y perímetro turquesa que se recalcula al hacer clic. |
| 3 | Rasterización, DDA/Bresenham, punto medio | `B` cambia a Rasterización, donde se comparan tres métodos de línea y dos de circunferencia. |
| 4 | Color, relleno, grosor, aliasing | Relleno propio por líneas de barrido (regla par-impar) en la capa Zonas, grosores de las capas y comparación con `F` del suavizado por cobertura. |
| 5 | Transformaciones 2D, homogéneas | `X` muestra y aplica matrices de traslación, rotación, escala, reflexión y cizalla. |
| 6 | Transformaciones 3D, cámara, volumen | En el editor, `B` cambia a Matrices 3D y `X` recorre traslación, rotación, escala y composición sobre un cubo; el parque permite comparar cámaras orbitales y a bordo. |
| 7 | Proyecciones | Tecla `O`: perspectiva u ortográfica. |
| 8 | Integración Unidad I | Modo Editor 2D, recorte de segmentos (Cohen–Sutherland) y de polígonos (Sutherland–Hodgman) contra la envolvente del parque. |
| 9 | Curvas, superficies, continuidad | B-spline cúbica tridimensional cerrada, perfiles de altura editables, desplazamiento por longitud de arco y parches bicúbicos de Bézier (toldos y capa del editor). |
| 10 | Mallas, Bézier y otras curvas | Senderos Bézier, terreno mallado y fractal de Koch en la capa Curvas. |
| 11 | B-Rep | `geometry/brep.py` con semiaristas: la caseta, un bloque con túnel y una caja abierta se validan con V − E + F = 2 − 2g en la capa B-rep. |
| 12 | CSG | Árbol CSG con distancias con signo (`geometry/csg.py`): capa del editor con unión, intersección y diferencia, y bóveda de ladrillo obtenida de (círculo ∩ semiplano) − círculo, poligonizada y extruida. |
| 13 | Ocultamiento | Comparación del Z-buffer con `Z`, descarte de caras posteriores y modo de malla con `M`. |
| 14 | Mapeado y texturas | Coordenadas UV, mapas procedurales y un bitmap cargado desde `assets/textures/brick_sample.png`; tecla `T` compara textura y color plano. |
| 15 | Iluminación, sombreado y color | Luz ambiental, difusa y especular, color RGB/HSV, faroles, sombras planares y controles `G` y `L`; en el editor, `B` cambia a Color RGB / HSV. |
| 16 | Cierre | Temario de la aplicación y guion para la demostración integrada. |

## Guion recomendado para la demostración

1. Abrir el mapa de aprendizaje con `A` y explicar la cobertura.
2. Entrar con `E`; añadir puntos, mostrar Graham, Bresenham, punto medio y activar `V`.
3. Arrastrar un punto ámbar y usar `[` o `]` para cambiar su altura. Observar el perfil antes y después.
4. Volver con `P`; elegir las tres atracciones con `1`, `2` o `3` y usar `C` para recorrerlas en primera persona. Comparar la escena con `O`, `M`, `T` y `L`.
5. Mostrar cómo el túnel (CSG), las casetas (B-Rep) y la textura/iluminación representan las unidades II y III.
