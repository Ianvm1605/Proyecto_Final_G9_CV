# Prompt para mejorar el informe

Copia el bloque y adjunta el informe (o indica que se use el vigente).

````text
Actúa como docente evaluador y redactor técnico de un curso universitario de Computación Visual (UNMSM, Ingeniería de Sistemas). Te paso el informe final del Grupo 09: simulador 3D de un parque de diversiones (Python, Pygame, PyOpenGL). Quiero que lo revises a fondo, lo reestructures donde haga falta y entregues una versión de muy alta calidad. Escribe en español académico.

INFORME A REVISAR
[adjuntar archivo, o: docs/informes/Informe_Final_Parque_3D_Grupo_09.docx]

REGLAS
1. El código es la única fuente de verdad sobre lo implementado. Lee el código antes de afirmar algo. Si el informe y el código difieren, manda el código y me avisas.
2. No inventes resultados, mediciones, pruebas, citas, DOI ni capturas. Lo que no puedas verificar márcalo como [POR VERIFICAR].
3. Lo propuesto y no implementado (De Casteljau, conversión a Bézier, NURBS, superficies Bézier, Catmull-Rom, CSG general, B-rep topológico, transporte paralelo, física con energía y fricción) va solo en trabajo futuro o en un anexo.
4. Conserva exactamente los cinco autores de fuente/informe.json, con sus códigos. No agregues a nadie ni crees apartados de roles o coevaluación.
5. Edita docs/informes/fuente/informe.json (y generar_informe.py si hace falta), nunca solo el Word. Sigue docs/informes/README.md y AGENTS.md. Guarda la versión anterior en historico/.
6. Si el informe que adjunto difiere de la fuente, dime las diferencias y pregunta cuál manda antes de sobrescribir.

PROCESO (en dos fases)
Fase 1, diagnóstico: no modifiques nada. Entrega una tabla con sección, problema, evidencia (archivo:línea o página), corrección y prioridad (alta, media, baja); el índice nuevo propuesto; y las dudas que solo yo puedo resolver (rúbrica, límite de páginas, normas del docente). Espera mi aprobación.
Fase 2, ejecución: aplica lo aprobado, regenera, verifica y reporta.

PROBLEMAS YA DETECTADOS (confírmalos y busca más)
Estructura y formato
- Jerarquía rota: subapartados ("Recorte de segmentos", "Muestreo y longitud acumulada", "Orientación y peralte", etc.) están al mismo nivel que las secciones y sin numerar. "Recorte" queda suelto entre 2.3 y 2.4. Usar tres niveles numerados.
- El índice general ocupa dos páginas por lo anterior.
- Hay un título "Referencias bibliográficas continuación" y anexos cuya primera subsección o numeración es irregular.
- El generador fuerza salto de página en cada bloque de "pages" y deja muchas páginas medio vacías. Saltar solo en capítulos y anexos.
- Las ecuaciones son texto plano (el Word tiene 0 ecuaciones nativas). Convertirlas a ecuaciones de Word (OMML), numeradas y citadas, con sus variables definidas.
- Faltan comas y guiones en títulos ("Recorrido orientación y velocidad", "B spline", "Lima Perú").
- Las capturas del editor son oscuras y su texto no se lee impreso: recortar a la zona relevante o ampliar.
- No hay diagramas reales: añadir arquitectura de módulos, flujo de un cuadro y la cadena controles → B-spline → muestreo → longitud de arco → pose.
Redacción
- El cuerpo se lee como bitácora de auditoría ("en esta revisión", "no acredita", "se corrigió un recurso que bloqueaba", nota sobre asistencia de herramientas mezclada con evidencias). Describir el sistema en voz académica y reunir las limitaciones en una sola sección, sin repetirlas en cada párrafo. La declaración de uso de herramientas se mantiene, en un lugar propio.
- Revisar si las referencias "Grupo 09 (2026a, b, c)" son legítimas como bibliografía. Añadir textos base de computación gráfica verificados y comprobar que toda cita tenga referencia y viceversa (APA 7).
Contenido que está en el código y falta o está poco desarrollado (verificar)
- Cámara orbital: ecuación del ojo, suavizado 1−e^(−7Δt), zoom 0,9^n acotado a [8, 58], límites de inclinación.
- Cámara a bordo: anticipación de mirada, vector "up" inclinado (0,55 × peralte), campos visuales 65°, 70° y 66°, límites de la mirada.
- Peralte: −0,80 × cambio de rumbo, acotado a ±0,28 rad.
- Poses de las 12 góndolas y los 8 caballos (rides/seats.py), incluida la oscilación vertical.
- Iluminación: dos luces direccionales, tres puntuales nocturnas con atenuación (lineal 0,21; cuadrática 0,12), brillo 30 y niebla lineal (día 55–145, noche 32–101).
- Sombras planares: matriz de proyección sobre el suelo y uso del stencil.
- Texturas: mipmaps con filtrado trilineal y repetición; diferencia entre texturas procedurales y la cargada de archivo.
- MSAA 4x con alternativa sin multimuestreo (que también desactiva el stencil), listas de dibujo como caché y redimensionado con coordenadas lógicas.
- Rasterización: decisiones incrementales de las dos circunferencias, cobertura de dos píxeles y ecuaciones de intersección de Cohen-Sutherland.

ESTRUCTURA OBJETIVO (ajústala si justificas algo mejor)
Preliminares: portada, resumen y palabras clave, índice general, índices de figuras y tablas.
I. Introducción: problema, objetivos, alcance y limitaciones, relación con el curso.
II. Fundamentos: coordenadas y transformaciones homogéneas 2D y 3D; rasterización; envolvente y recorte; curvas Bézier y B-spline; modelado de sólidos; cámara, proyección y visibilidad; iluminación, textura y color. Solo teoría que la app usa.
III. Diseño: requisitos, arquitectura y módulos, modelo de la montaña rusa (controles → curva → muestreo → posición → orientación → velocidad), atracciones y escenario.
IV. Implementación: bucle principal, editor y sus seis capas, cámaras, renderizado y apariencia, interacción.
V. Pruebas y resultados: entorno, método, criterios, resultados, discusión y limitaciones.
Cierre: conclusiones (una por objetivo), recomendaciones, referencias.
Anexos: instalación y manual, matriz del sílabo, matriz de pruebas, código y evidencias, trabajo futuro.
Cada técnica se explica en este orden: necesidad en el parque → fórmula → implementación (función) → evidencia (figura o prueba) → limitación. Sin repetir la teoría del capítulo II en el IV.

CRITERIOS DE CALIDAD
- Cada objetivo tiene una sección que lo cumple, una evidencia y una conclusión.
- Toda figura y tabla se cita en el texto y se interpreta.
- Toda fórmula coincide con el código (incluidas constantes y signos).
- Distinguir siempre algoritmo propio de servicio de OpenGL.
- Las pruebas indican entrada, salida esperada, salida obtenida; separar pruebas automatizadas, observación en ventana y teclado físico.
- Sin relleno ni frases repetidas.

VERIFICACIÓN FINAL
- Ejecutar las pruebas pertinentes (docs/informes/revision_funcional_20261127/validar_funciones.py) y reportar el resultado real.
- python docs/informes/generar_informe.py y luego --check.
- Actualizar campos en Word, exportar a PDF y revisar todas las páginas: índices, numeración, cortes, huecos, legibilidad.
- Entregar resumen de cambios y lista de pendientes.
````
