# Cobertura del sílabo en Parque Visual 3D

Guía para demostrar la versión del Constructor con visitantes. La tabla indica qué temas se pueden mostrar en la interfaz y cuáles se revisan en código o pruebas.

| Semana | Tema | Evidencia en el proyecto |
|---:|---|---|
| 1 | Evolución, impacto y hardware gráfico | **Ayuda** muestra el dispositivo gráfico y la versión de OpenGL. |
| 2 | Objetos 2D y envolvente convexa de Graham | **Constructor** recalcula el cerco al mover o colocar objetos. |
| 3 | Rasterización, DDA, Bresenham y punto medio | **Rueda** compara DDA y Bresenham para rectas, y Bresenham y punto medio para circunferencias. **Constructor** usa Bresenham al trazar caminos. |
| 4 | Atributos de primitivas, relleno y aliasing | **Rueda** permite cambiar resolución y suavizado por cobertura, y usa relleno por barrido en el alzado. El barrido también coloca las baldosas de los canteros. |
| 5 | Transformaciones 2D y coordenadas homogéneas | Seleccionar un objeto en **Constructor** muestra su matriz de traslación y rotación cuando hay espacio en el panel. |
| 6 | Transformaciones 3D y cámara | **Rueda** muestra las matrices del rayo y de la cabina. **Parque** permite alternar entre cámara orbital y a bordo. |
| 7 | Proyecciones | Tecla `O`: perspectiva u ortográfica. |
| Unidad I | Recorte 2D | Cohen–Sutherland y Sutherland–Hodgman se conservan en `geometry/clipping.py`. La prueba funcional comprueba el recorte de polígonos. La interfaz actual carece de una demostración de recorte. |
| 9 | Curvas, superficies y continuidad | B-spline cúbica cerrada en **Montaña rusa**, perfil Bézier de revolución en **Carrusel** y parches bicúbicos en los toldos. |
| 10 | Otras representaciones de curvas y superficies | `M` muestra la malla del parque. La curva fractal de Koch se conserva en `geometry/curves.py`, sin vista interactiva. Los visitantes actuales siguen celdas contiguas de camino. |
| 11 | B-rep | El techo de la caseta se dibuja por caras con normales de Newell. La prueba comprueba su topología y la fórmula de Euler. |
| 12 | CSG | La bóveda de acceso se obtiene con operaciones booleanas sobre un perfil poligonizado y luego extruido. |
| 13 | Ocultamiento | Comparación del Z-buffer con `Z`, descarte de caras posteriores y modo de malla con `M`. |
| 14 | Mapeado y texturas | Coordenadas UV, mapas procedurales y un bitmap cargado desde `assets/textures/brick_sample.png`; tecla `T` compara textura y color plano. |
| 15 | Iluminación, sombreado y color | `L` alterna día y noche y `G` compara Gouraud y sombreado plano. El carrusel usa HSV para ajustar el color de la lona. La escena usa iluminación local y sombras planares. |

## Guion recomendado para la demostración

1. Abrir **Rueda** y comparar los algoritmos de rasterización y las matrices de una cabina.
2. Mostrar cómo cambia el perfil de **Montaña rusa** al arrastrar un punto o ajustar su altura. Mostrar en **Carrusel** el perfil de revolución del techo.
3. En **Constructor**, mover un objeto para actualizar el cerco. Pintar un camino, colocar una persona y pulsar `Ctrl+S` para guardar.
4. Volver a **Parque** para ver a las personas caminar. Mostrar las tres cámaras a bordo con `1`, `2`, `3` y `C`, y comparar vista y render con `O`, `M`, `Z`, `T`, `L` y `G`.
5. Señalar la bóveda CSG y los techos B-rep. Presentar el recorte y la curva de Koch como técnicas conservadas en el código.
