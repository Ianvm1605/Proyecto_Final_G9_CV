# Informe final del parque 3D

El documento vigente es [Informe_Final_Parque_3D_Grupo_09.docx](Informe_Final_Parque_3D_Grupo_09.docx). Describe la aplicación en cinco capítulos (introducción, fundamentos, diseño, implementación y pruebas) con formato APA 7, tomado como modelo de los informes de exposición del curso. La instalación, la matriz de casos, el código y las evidencias, el trabajo futuro y la declaración de uso de inteligencia artificial están en anexos. Por indicación del usuario, el informe no cita el sílabo ni materiales de clase (diapositivas, apuntes o PDF del curso).

El instructivo básico de uso, pedido como entregable aparte, es [Instructivo_Basico_Parque_3D_Grupo_09.docx](Instructivo_Basico_Parque_3D_Grupo_09.docx). Comparte portada, autores y formato con el informe, y amplía su Capítulo VI: instalación, pantalla principal, recorrido, editores, diseño del parque, controles y problemas frecuentes. Su fuente es `fuente/instructivo.json`.

El generador numera figuras, tablas y ecuaciones. En el texto se citan con `{fig:clave}`, `{tab:clave}` y `{eq:clave}`, y la matemática en línea va entre signos `$`. La generación se detiene si alguna figura o tabla queda sin citar.

## Versión vigente

Revisión del 2 de diciembre de 2026: diseño editable del parque (mover atracciones; agregar, mover y quitar casetas, senderos y personas). Sus resultados están en `revision_diseno_20261202/`.

Revisión anterior, del 30 de noviembre de 2026: página Parque, editores por atracción (montaña rusa, rueda, carrusel y plano), física por energía y tema visual. Sustituye a la versión basada en las capas del Laboratorio, que se conserva en `historico/` con el sufijo `antes_rediseno_editores_20261130` (Word, fuente y zip de evidencias). Los resultados de esta revisión están en `revision_rediseno_20261130/`.

## Archivos que se mantienen

- `fuente/informe.json`: texto y organización del informe, autores y firmas del código respaldado por las evidencias.
- `fuente/figuras/`: capturas originales, sus recortes (`r_*`) y los diagramas (`d*`).
- `capturar_app.py`: reproduce las 22 capturas del renderizado (`--project . --output carpeta`).
- `validar_funciones.py`: batería de 73 casos con contexto OpenGL real (`--project . --output carpeta`). Ambos requieren Python 3.12 con `requirements.txt` instalado.
- `generar_figuras.py`: crea los diagramas y los recortes (requiere Pillow). Ejecutarlo después de `capturar_app.py` y antes del constructor si cambian las capturas o la arquitectura.
- `Evidencias_Parque_3D_Grupo_09.zip`: paquete general con las capturas originales, los registros, las herramientas y sus firmas SHA256.
- `fuente/resultados_funcionales.json`: resultados de los 73 casos automatizados de la revisión actual.
- `fuente/revision_interfaz.json`: 11 comprobaciones observadas en Windows sobre una versión anterior (con el Laboratorio); no corresponden a la interfaz actual.
- `fuente/capturas.json`: configuración de las capturas del renderizado.
- `fuente/instructivo.json`: texto del instructivo básico; usa las mismas figuras de `fuente/figuras/`.
- `generar_informe.py`: constructor del documento y comprobación de vigencia.
- `estado_documentacion.json`: versión de código y fuente asociadas al Word generado.

## Actualizar el informe después de cambiar la app

1. Revisar qué capítulos, fórmulas, controles, tablas y capturas quedan afectados por el cambio.
2. Actualizar el contenido en `fuente/informe.json`.
3. Repetir los casos de validación pertinentes y guardar los resultados reales. Reemplazar las capturas que ya no representen la nueva interfaz o geometría.
4. Actualizar las firmas `evidence_code_hashes` de la fuente cuando se haya revisado la nueva versión y sus evidencias. El constructor se detiene si el código cambió respecto de la versión respaldada.
5. Generar el Word y actualizar sus campos en Microsoft Word.
6. Renderizar y revisar las páginas antes de entregar. Conservar la versión anterior en `historico/` cuando corresponda.

Las ediciones realizadas directamente en Word deben trasladarse a la fuente antes de volver a generar, para conservarlas en futuras actualizaciones.

## Generación

Se necesita Python con `python-docx`. Desde la raíz que contiene `main.py`:

```powershell
python docs/informes/generar_informe.py
```

Para generar en otro destino:

```powershell
python docs/informes/generar_informe.py --output salida/informe.docx
```

Para el instructivo:

```powershell
python docs/informes/generar_informe.py --instructivo
```

Si un cambio de la app afecta su uso, actualizar también `fuente/instructivo.json` y regenerar ambos documentos.

El constructor añade campos nativos para el índice general y las páginas del catálogo de figuras y tablas. En Word, seleccionar todo y actualizar campos con `Ctrl+A` y `F9`, guardar y comprobar la paginación. La revisión final de esta entrega se realizó con Word y un renderizado de todas las páginas.

## Comprobar vigencia

```powershell
python docs/informes/generar_informe.py --check
```

Devuelve un estado distinto de cero si cambió el código o la fuente registrada. Esta comprobación detecta diferencias de archivos; no interpreta ni redacta automáticamente las modificaciones. El mantenimiento solicitado por el usuario requiere revisar el contenido y las evidencias al trabajar en cada cambio de la app.
