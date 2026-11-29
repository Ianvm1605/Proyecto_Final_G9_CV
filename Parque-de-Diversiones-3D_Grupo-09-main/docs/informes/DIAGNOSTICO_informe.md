# Diagnóstico del informe vigente (fase 1)

Informe: `Informe_Final_Parque_3D_Grupo_09.docx`, 37 páginas. Fecha de revisión: 29 de noviembre de 2026.

## Estado general

La base técnica es buena: las fórmulas principales contrastadas (B-spline, longitud de arco, velocidad) coinciden con el código y lo pendiente está bien separado de lo implementado. `generar_informe.py --check` da vigente y la batería volvió a aprobar **60 de 60** casos hoy. Los problemas son de organización, presentación, redacción y contenido omitido.

## Hallazgos de prioridad alta

| # | Sección | Problema | Evidencia | Corrección |
|---|---|---|---|---|
| 1 | 2.4, Fig. 5 | El cubo se describe como proyección «axonométrica» y la app lo rotula «isométrica». Es una proyección **oblicua**: x′ = 2,2(x − 0,58z), y′ = 2,2(y + 0,38z); la cara frontal no se deforma. | `studio.py`, `_studio_matrices3d` y `_studio_legend` | Corregir el informe. Corregir también el rótulo de la app, si se aprueba. |
| 2 | Todo | Solo se cita en el texto 1 figura de 13 (la 5) y 1 tabla de 14 (la 1). | `fuente/informe.json` | Citar e interpretar cada una. |
| 3 | Referencias | «Grupo 09 (2026a, b, c)» no se citan en el texto. La 2026b es de otro tema y solo sirvió de modelo. | Referencias, p. 27 | Quitar la 2026b; citar o quitar las otras. |
| 4 | Todo | Jerarquía rota: subapartados sin número y al nivel de las secciones; «Recorte de segmentos» suelto; índice de 2 páginas. | pp. 3, 4, 10 | Tres niveles numerados. |
| 5 | Ecuaciones | 0 ecuaciones nativas de Word; las matrices son listas entre corchetes. | `generar_informe.py`, bloque `equation` | OMML, numeradas, con variables definidas. |
| 6 | Maquetación | Cada bloque de `pages` fuerza salto de página. Hay muchas páginas medio vacías y un título «Referencias bibliográficas continuación». | `page_break_before` | Saltar solo en capítulos y anexos. |
| 7 | Redacción | Se lee como bitácora de auditoría y repite limitaciones («no acredita», «en esta revisión», «se corrigió un recurso»). | Resumen, 4.5, 5.x, D3 | Voz académica; limitaciones en una sola sección. |
| 8 | Contenido | Faltan elementos implementados (lista de abajo). | Código | Incorporarlos en diseño e implementación. |

### Contenido implementado que falta o apenas se menciona

| Tema | Detalle | Archivo |
|---|---|---|
| Cámara orbital | Ecuación del ojo, suavizado 1 − e^(−7Δt), zoom 0,9ⁿ en [8, 58] | `app.py`, `renderer.py` |
| Cámara a bordo | Anticipación de 2,25 unidades, inclinación 0,55 × peralte, FOV 65°, 70° y 66° | `renderer.py` |
| Tren | 3 vagones separados 1,12 unidades; peralte −0,80 × giro en ±0,28 rad; pasos de diferencia centrada | `park.py`, `attractions.py` |
| Rueda y carrusel | Poses de 12 góndolas y 8 caballos, oscilación vertical | `seats.py` |
| Iluminación | 2 direccionales, 3 puntuales con atenuación, emisión nocturna, niebla lineal | `renderer.py`, `attractions.py` |
| Sombras | Matriz de proyección con stencil; además, sombras de contacto, que son otra técnica | `renderer.py`, `landscape.py` |
| Texturas | Generación procedural, mipmaps, filtrado trilineal | `landscape.py`, `assets.py` |
| Escenario | Función de altura del terreno, fuente parabólica, laguna, visitantes animados | `landscape.py` |
| Toldos | Malla generada con un perfil Bézier | `landscape.py`, `_awning` |
| Rendimiento y ventana | Listas de dibujo, MSAA 4x con alternativa, coordenadas lógicas | `renderer.py`, `app.py` |

## Prioridad media

| # | Sección | Problema | Corrección |
|---|---|---|---|
| 9 | Diagramas | No hay diagramas; el flujo es texto con flechas. | Arquitectura, ciclo de un cuadro y cadena de la montaña rusa. |
| 10 | Figuras | Capturas del editor oscuras e ilegibles al imprimir. | Recortar y ampliar la zona útil. |
| 11 | Cap. V | La matriz solo dice «Aprobado»; no muestra entrada, esperado ni obtenido. | Tabla detallada para los casos representativos. |
| 12 | Reproducibilidad | Se cita el commit `abf4f64`, pero la versión evaluada tiene cambios sin confirmar en `renderer.py`, `interface.py`, `studio.py` y la textura. | Confirmar los cambios y citar el commit nuevo. |
| 13 | Reproducibilidad | `validar_funciones.py` busca dependencias en una carpeta `tmp/informe/capture312` que no está en el proyecto. | Documentar la instalación o retirar esa línea. |
| 14 | Cap. II y IV | La teoría está mezclada con la descripción del código. | Separar fundamentos e implementación. |
| 15 | Bibliografía | Faltan textos base de computación gráfica. | Añadir 2 o 3, verificados. |

## Prioridad baja

- Faltan comas y guiones en títulos («Recorrido orientación y velocidad», «B spline», «Lima Perú»).
- 1.3 «Alcance y enfoque» y 1.4 «Funcionalidades requisitos y alcance» se solapan.
- Anexo C no tiene subtítulo C1.
- Las tablas 10 a 12 pueden ser una sola con encabezado repetido.

## Índice propuesto

- Preliminares: portada, resumen, índice general, índices de figuras y tablas.
- **1. Introducción:** 1.1 Problema · 1.2 Objetivos · 1.3 Alcance y funcionalidades · 1.4 Relación con el curso
- **2. Fundamentos:** 2.1 Transformaciones homogéneas · 2.2 Rasterización · 2.3 Envolvente y recorte · 2.4 Curvas · 2.5 Modelado de sólidos · 2.6 Cámara, proyección y visibilidad · 2.7 Iluminación, textura y color
- **3. Diseño:** 3.1 Requisitos · 3.2 Arquitectura · 3.3 Montaña rusa (curva, muestreo, orientación, velocidad) · 3.4 Rueda y carrusel · 3.5 Escenario y sólidos
- **4. Implementación:** 4.1 Bucle principal · 4.2 Editor · 4.3 Cámaras · 4.4 Renderizado y apariencia · 4.5 Interacción
- **5. Pruebas y resultados:** 5.1 Entorno y método · 5.2 Resultados · 5.3 Interfaz · 5.4 Discusión y limitaciones
- Conclusiones (una por objetivo), recomendaciones y referencias.
- Anexos: A Manual · B Sílabo · C Pruebas · D Código y evidencias · E Trabajo futuro

## Lo que necesito saber

1. ¿Hay rúbrica, plantilla del docente o límite de páginas?
2. ¿Corrijo en la app el rótulo «isométrica»? Implica repetir pruebas y capturas.
3. ¿Hago commit de los cambios pendientes para citar una versión exacta?

## No verificado

- No se comprobaron las URL, DOI ni el contenido de las referencias.
- No se repitieron las 11 observaciones manuales de Windows.
- No se contrastó cada fila de las tablas ni de la cobertura del sílabo contra el sílabo original.
- La revisión visual se hizo sobre miniaturas de las páginas.
