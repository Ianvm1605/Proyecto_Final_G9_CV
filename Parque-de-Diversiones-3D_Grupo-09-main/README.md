# Mirador del Valle — Computación Visual

Simulador 3D de un parque de diversiones en Python, Pygame y OpenGL. El usuario diseña su propio parque en el **Constructor**, lo recorre en 3D, se sube a las atracciones y modifica cada una en su editor. El código de los algoritmos (`park3d/geometry/`) se puede estudiar aparte del código que dibuja la escena.

## Páginas de la aplicación

- **Parque:** recorrido 3D del parque construido. Cámara orbital, vista de cada atracción, subirse a la montaña rusa, a una cabina de la rueda o a un caballo del carrusel, y panel *Vista* (día/noche, perspectiva/ortográfica, texturas, malla, Z-buffer, sombreado).
- **Constructor:** plano con cuadrícula de 1 m. Se colocan atracciones (una de cada tipo), casetas, fuentes, canteros, árboles, bancos, faroles y caminos. Puedes colocar personas sobre los caminos para que recorran los tramos conectados. El cerco se calcula solo y el diseño se guarda en `partidas/mi_parque.json`.
- **Montaña rusa:** puntos de control de una B-spline cúbica dentro de su lote de 18 × 12 m, perfil de altura y velocidad por conservación de la energía.
- **Rueda:** radio, cabinas y velocidad; alzado rasterizado (DDA, Bresenham, punto medio) y matrices de cada cabina.
- **Carrusel:** perfil Bézier del techo (De Casteljau) girado como superficie de revolución, caballos, gajos y colores HSV.
- **Ayuda:** resumen de los controles.

## Requisitos

- Windows 10/11 recomendado.
- Python 3.12 recomendado.
- Controlador gráfico que permita abrir un contexto OpenGL de compatibilidad.
- Pygame, PyOpenGL, PyOpenGL-accelerate y NumPy, instalados desde `requirements.txt`.

La aplicación usa funciones del perfil de compatibilidad de OpenGL. Un controlador que solo ofrezca un perfil Core puede impedir que la ventana dibuje correctamente.

## Instalación y ejecución en Windows

Abre PowerShell en la raíz de este proyecto y ejecuta:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

También puedes iniciar el paquete con:

```powershell
.\.venv\Scripts\python.exe -m park3d
```

En macOS o Linux, crea el entorno virtual con `python3 -m venv .venv`, actívalo, instala `requirements.txt` y ejecuta `python main.py`. Se necesita igualmente un entorno gráfico con OpenGL compatible.

## Controles

### Generales

| Tecla o acción | Resultado |
|---|---|
| `P` | Abrir el parque 3D. |
| `E` | Abrir el editor de la atracción elegida. |
| `H` | Abrir la ayuda. |
| `Esc` | Salir del modo inmersivo, bajar de una atracción, volver al parque o cerrar la aplicación. |

### Parque

| Tecla o acción | Resultado |
|---|---|
| `1`, `2`, `3` o botón *Ver* | Enfocar montaña rusa, rueda o carrusel (si están en el parque). |
| `C` o botón *Subir* | Subir a la atracción enfocada o bajar de ella. |
| `Tab` | Cambiar de cabina o caballo cuando estás a bordo. |
| Arrastrar con el ratón | Orbitar la cámara; a bordo, mirar alrededor. |
| Rueda del ratón | Acercar o alejar la cámara. |
| `Inicio` | Volver a la vista general. |
| `Espacio` | Pausar o reanudar la simulación. |
| `−` / `+` | Cambiar la velocidad de la simulación. |
| `L` `O` `T` `M` `Z` `G` | Día/noche, proyección, texturas, malla, Z-buffer y sombreado. |
| `F11` | Pantalla completa. |

### Constructor

| Tecla o acción | Resultado |
|---|---|
| Elegir en el *Catálogo* y clic en el plano | Colocar el objeto (silueta verde si cabe, roja si no). |
| Arrastrar con *Camino* | Pintar camino; clic derecho y arrastrar lo borra. |
| Elegir *Persona* y hacer clic sobre un camino | Agregar un visitante que va y vuelve por las celdas conectadas. Con *Seleccionar* puedes mover su inicio a otra celda de camino o borrarlo con `Supr`. |
| Arrastrar un objeto | Moverlo; se aplica al soltar solo si cabe. |
| `R` | Girar 90° el objeto elegido o el que se va a colocar. |
| `Supr` o clic derecho | Borrar el objeto (la entrada es fija). |
| `E` | Abrir el editor de la atracción elegida. |
| `Ctrl+S` / `Ctrl+O` | Guardar o cargar el parque. |
| *Ejemplo* / *Vaciar* | Cargar el parque de ejemplo o dejar el terreno vacío (piden un segundo clic). |
| `Esc` | Soltar la herramienta, quitar la selección y volver al parque. |

### Editores de atracciones

| Tecla o acción | Resultado |
|---|---|
| Montaña rusa | Arrastrar un punto; clic sobre el riel agrega uno; clic derecho o `Supr` lo quita; `[` `]` cambian su altura. |
| Rueda | Botones de radio, cabinas, velocidad y algoritmos de rasterización; clic en una cabina muestra su matriz. |
| Carrusel | Arrastrar P0–P3 del perfil del techo; la rueda del ratón mueve el parámetro *t*. |
| `C` | Probar la atracción a bordo (si no está colocada, lleva al Constructor). |
| `R` | Restaurar los valores de la atracción. |

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest discover tests
.\.venv\Scripts\python.exe docs/informes/validar_funciones.py --project . --output resultados
```

La primera ejecuta las pruebas del Constructor y del guardado (sin OpenGL); la segunda abre la aplicación oculta y valida las funciones con eventos simulados.

## Organización del código

```text
main.py                       Punto de entrada
park3d/app.py                 Eventos y coordinación entre modelo y vistas
park3d/geometry/              Algoritmos geométricos sin dependencias de OpenGL
park3d/scene/                 Estado del parque, distribución del Constructor y guardado
park3d/rides/                 Geometría y pose de las atracciones
park3d/scenery/               Terreno, arquitectura y elementos del entorno
park3d/rendering/             Cámara, interfaz, Constructor, editores y renderizado OpenGL
park3d/assets.py              Carga de imágenes para texturas OpenGL
assets/textures/              Texturas distribuidas con el proyecto
docs/                         Informe y documentación técnica
tests/                        Pruebas unitarias del Constructor y del guardado
```

Consulta [`docs/architecture.md`](docs/architecture.md) para las responsabilidades de cada capa. La carpeta `park3d/geometry/` contiene módulos temáticos; [`algorithms.py`](park3d/geometry/algorithms.py) conserva una fachada para los imports existentes.

## Evidencias y entregables académicos

La aplicación es una evidencia ejecutable del proyecto. El curso también evalúa un informe de proyecto y trabajos colaborativos. Esos documentos, capturas, división de tareas y presentación del equipo deben adjuntarse por separado según la consigna del docente; el repositorio no los genera automáticamente.

## Solución de problemas

- **La ventana no abre:** confirma que Python y Pygame se ejecuten desde una sesión de escritorio, no desde una consola sin pantalla.
- **Error al crear el contexto OpenGL:** actualiza el controlador de video y comprueba que la tarjeta admita OpenGL de compatibilidad.
- **Pantalla en negro o elementos ausentes:** prueba `H` para revisar la versión y el dispositivo OpenGL; desactiva `M`, `Z`, `T` o `L` para aislar el modo gráfico que causa el problema.
- **Falta una textura:** verifica que `assets/textures/brick_sample.png` exista. El paisaje conserva materiales procedurales de respaldo para el ladrillo.
- **La aplicación no encuentra módulos:** ejecuta `main.py` desde la raíz del proyecto o inicia con `python -m park3d` desde esa misma carpeta.

## Documentación adicional

- [`park3d/geometry/README.md`](park3d/geometry/README.md): algoritmos, matrices y modelos de color.
- [`park3d/rendering/README.md`](park3d/rendering/README.md): ciclo de renderizado, cámara y controles visuales.
- [`assets/README.md`](assets/README.md): recursos gráficos.
- [`docs/README.md`](docs/README.md): guía para navegar la documentación del proyecto.


## Informe final de la aplicación

El [informe en Word](docs/informes/Informe_Final_Parque_3D_Grupo_09.docx) documenta el diseño matemático, la implementación, las capturas y la validación. Su [fuente editable y flujo de actualización](docs/informes/README.md) permiten mantenerlo junto con los cambios de la app.

```powershell
python docs/informes/generar_informe.py --check
```
