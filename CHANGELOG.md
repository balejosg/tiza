# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
Mientras la versión mayor sea 0, un cambio de versión menor puede romper algo:
se avisa aquí con **Cambia**.

## 0.52.0 — 2026-12-01

### Arreglado
- **`ponderacion.yaml` distingue las categorías con el mismo nombre.** Si hay una «Tareas» dentro de «Primera evaluación» y otra dentro de «Segunda evaluación», se nombra cada una por su ruta: `categoria: "PRIMERA EVALUACIÓN / Tareas"` (también en `dentro_de` y en `{categoria: …}`). Antes solo se podía renombrar una en el aula (`CATEGORIA_AMBIGUA`). La confirmación enseña la ruta de las categorías con el nombre repetido (también la de `tiza publicar` cuando la nota sigue a su sección: «se mueve a SEGUNDA EVALUACIÓN / Tareas»), y `tiza estructura --calificador` deja en `estructura.json` la `ruta` de cada categoría.

## 0.51.1 — 2026-11-27

### Arreglado
- **Actualizar en Windows ya no deja tiza a medio instalar si otro programa la tiene abierta.** `tiza actualizar` y la actualización desde el panel esperan a que no quede ningún tiza abierto (otro panel, «tiza sesion», el agente de Claude Desktop): la consola dice cuáles son y espera a que los cierres; el panel, si siguen abiertos, no toca nada. Si aun así sale «Access is denied», ya no se prueba otra vez con otro paquete (cada intento la rompía más), y tampoco en el instalador. Si tiza queda sin arrancar, el mensaje dice que hay que volver a lanzar el instalador (y reiniciar si vuelve a fallar), no «tiza actualizar»; desde el panel sale un aviso de Windows con lo mismo.

## 0.51.0 — 2026-11-26

### Añadido

- **Encuestas anónimas** (`tipo: encuesta`): publica una actividad «Retroalimentación» de Moodle, siempre anónima y sin nota, con preguntas de escala, opción, texto, texto corto, número e información. tiza **nunca lee las respuestas**; para saber si las hay mira solo el campo «varias respuestas» del formulario de ajustes y, con respuestas, no toca las preguntas (`ENCUESTA_CON_RESPUESTAS`). La confirmación de real explica qué significa «anónima» y, si la finalización es `enviar`, que el docente verá quién ha respondido pero no qué. Las fechas se cambian con `--solo-fechas`. Una encuesta de una copia del curso sigue apareciendo como actividad no admitida.

## 0.50.0 — 2026-11-25

### Cambia
- **La sesión vuelve a entrar sola en el aula si el docente la cierra desde el navegador**: con `reconectar` (activada por defecto) la contraseña se pide en la terminal o en el panel, en lugar de la ventana de entrada, y se conserva **solo en memoria** mientras dura la sesión; si el aula cierra la sesión, tiza vuelve a entrar como mucho una vez por petición y avisa (`SESION_CADUCADA` ya no cierra la sesión). `"reconectar": false` en `config.json` devuelve la ventana de entrada y el comportamiento anterior (necesario con SSO o doble factor).
- **Los cuestionarios que publica tiza barajan el orden de las preguntas**: cada alumno las ve en otro orden (las respuestas ya se mezclaban). Se aplica al crearlos y al republicarlos; uno ya publicado sigue sin barajar hasta que se vuelva a publicar. Si el aula no deja barajar, la publicación falla con `ERROR_BARAJAR_PREGUNTAS`.

## 0.49.0 — 2026-11-17

### Cambia
- **El calificador se puede mantener durante el curso.** `calificador.json` pasa a la versión 3 y guarda, por curso, lo que decides conservar a mano: si cambiaste un peso, una fórmula o el sitio de un nodo en el aula, `tiza calificador` te pregunta nodo a nodo si lo vuelve a dejar como el YAML o lo conserva, y deja de avisarte mientras no cambies ni el aula ni el YAML de ese nodo. La confirmación enseña los pesos antes → después y avisa si puede cambiar la nota final; los cambios de nombre del YAML se llevan al aula; y una categoría borrada a mano se vuelve a crear con sus hijos (dentro de una evaluación cerrada no: te avisa de cómo recuperarla).
- **Al publicar una actividad que evalúa, tiza avisa de que falta volver a montar el calificador.** Si el curso ya tiene el calificador, `tiza publicar` deja `CALIFICADOR_PENDIENTE`; la nota de esa actividad no entra en la media hasta ejecutar `tiza calificador` otra vez. El informe de los cambios a mano lleva los ids del YAML o las rutas, no un recuento.

### Arreglado
- **`ELEMENTO_DESCONOCIDO` y `ELEMENTO_CON_CRITERIOS` dicen la línea.** Cuando el `evalua` de una actividad nombra un id que no existe o un elemento con criterios, el error añade «(línea N)» del `.md` de la actividad, donde está esa clave.
- **Pasar una sección de una evaluación cerrada a otra ya avisa.** La actividad se quedaba dentro de la cerrada, contando en ese trimestre, sin decir nada; ahora sale `SALE_DE_EVALUACION_CERRADA` (una vez por actividad, `sin_colocar` en el informe y en la confirmación) con lo que hacer: devolver la sección a esa evaluación o desbloquearla a mano y quitar `cerrada: true`. tiza sigue sin tocar lo cerrado.
- **Cambiar `final.de` sobre un calificador ya montado ya no se queda en silencio.** `tiza calificador` daba `ok` sin cambiar nada en el aula; ahora corta ese curso con `CALIFICADOR_REORGANIZADO`, sin escribir, y explica qué hacer: devolver `final.de` o borrar a mano el «Calificador de tiza» y volver a montar (las notas de las actividades se conservan).

## 0.48.0 — 2026-11-15

### Cambia
- **El calificador de una versión anterior se sustituye solo.** Si un curso tiene el árbol de la generación anterior, `tiza calificador` ya no se para: retira el árbol viejo y monta el nuevo en la misma pasada. Conserva las notas de las actividades, los resultados y las casillas que tengan notas; en un curso real te avisa de lo que se pierde y te recomienda exportar el calificador antes (Calificaciones → Informe del calificador → Exportar). Si se corta a medias, repetir el comando termina la retirada y monta.

## 0.47.1 — 2026-11-15

### Arreglado
- **`tiza calificador` ya no dice que falta el permiso cuando no falta.** Respondía `CALIFICADOR_NO_PERMITIDO` si el curso tenía un elemento de calificación de tipo «Texto» o «Ninguna», o si quedaba el resultado de una tarea que el aula aún estaba borrando. Ahora lee el primero sin fórmula y deja fuera lo segundo, como ya hacía con la actividad en «Borrado en progreso».
- **Si la sesión del aula se corta mientras tiza lee el calificador, lo dice.** Entrar en el aula con el mismo usuario desde el navegador cierra la sesión de tiza; `tiza calificador` respondía `CALIFICADOR_NO_PERMITIDO` y ahora responde `SESION_CADUCADA` (también como motivo de `NOTA_SIN_COLOCAR`): cierra el aula en el navegador y vuelve a abrir «tiza empezar».

## 0.47.0 — 2026-11-14

### Cambia
- **La nota del RA o competencia del curso es la media ponderada de sus trimestres.** La de cada criterio, la media ponderada de sus notas trimestrales, con el peso que la programación asigna a cada evaluación (`q_n`); la del RA, la media ponderada de sus criterios. Coincide con la media directa de las actividades solo si cada trimestre pesa lo mismo que sus actividades. Si la regla es `mediana`, la nota del curso es la mediana de las medianas trimestrales.
- **El árbol del calificador se simplifica y se monta en «Media ponderada de calificaciones»**: evaluación → RA o competencia → criterio → actividades reales, con una vista del curso sobre copias ocultas de los totales trimestrales. Desaparecen los contadores, indicadores, «Notas (sobre 10)» como contenedor y las categorías vacías. `TZ_NOTA_FINAL` sigue oculta, sobre 100, y el total del curso la copia dividida por 10. Los coeficientes se escriben con 4 decimales y ya no hacen falta las pasadas repetidas de pesos.
- **`CALIFICADOR_ANTIGUO`**: un curso con el árbol de la generación anterior (`TZ_NOTAS`, `TZ_K_TIZA`, `TZ_AG_*`, `TZ_RP_*`, `TZ_F_*` o copias `TZ_C_` dentro de una vista con actividades) no se toca. Borra a mano la categoría «Calificador de tiza» en Calificaciones → Configuración del calificador (Moodle sube sus hijos al curso sin perder actividades ni resultados) y vuelve a pedir el calificador. `.tiza/calificador.json` pasa a `version: 2`; un fichero `version: 1` se lee y sus cursos se tratan como antiguos.
- **Para una tarea con varios criterios, la recomendación es B**: `evidencia: resultados` sin filas, con la tabla de descriptores en el enunciado. A (rúbrica nativa o `por_criterios`) para un solo criterio o un RA sin criterios; C (rúbrica de filas) solo si lo pides, sabiendo que los descriptores no se cambian tras publicar. El resultado del aula no se puede ponderar directamente en media ponderada: el peso va en un calculado `TZ_R_` sobre 100.
- **`CALCULO_NO_DISPONIBLE`** si el aula no ofrece «Media ponderada de calificaciones»: tiza no monta el calificador. **`PONDERACIONES_VISIBLES`** avisa, sin cambiar nada, si el informe del usuario muestra «Ponderación» o «Contribución al total del curso».

## 0.46.0 — 2026-11-12

### Cambia
- **En los cuestionarios, los fallos de opción múltiple restan por defecto.** Con una sola correcta, cada incorrecta resta lo justo para que contestar al azar dé 0 (con 4 opciones, 1/3 de la pregunta). En blanco sigue valiendo 0, y la nota del cuestionario no baja de 0. Verdadero/falso no resta: Moodle no lo permite. Si no lo quieres, pon `penalizar: false` en el cuestionario. Los cuestionarios ya publicados cambian la próxima vez que los publiques si nadie los ha empezado; para dejarlos como estaban, añade `penalizar: false`. `tiza importar` reconoce las dos formas.

## 0.45.1 — 2026-11-11

### Cambiado
- **Los ejercicios ya no regalan la solución.** El ejemplo resuelto va antes de los ejercicios y a la vista. Un ejercicio dice qué comprobar («un total mayor que la base»), no el resultado, que va plegado; los criterios que ve el alumnado tampoco lo llevan. En un cuestionario, ninguna pregunta da la respuesta de otra, y la retroalimentación sí explica la solución entera.
- **Pasos de programa comprobables y tiempos con margen.** Los pasos de un programa van con lo que el alumnado debe ver en pantalla tras cada uno, y el agente te avisa de que los pruebes una vez antes de clase. Cada sesión lleva los minutos de cada actividad y ocupa como mucho el 85 % de lo que dura de verdad. Las cifras de los ejemplos tienen el tamaño real, con una sola unidad por cálculo.

## 0.45.0 — 2026-11-10

### Añadido
- **El agente explica mejor desde la primera versión.** Antes de proponer una unidad (o una pieza suelta, si le falta el contexto) te pregunta en un solo mensaje con qué trabaja tu alumnado, qué saben ya, cuánto dura de verdad la sesión y qué dinámicas aceptas, y te ofrece guardar lo estable en `preferencias.txt`. Explica cada concepto empezando por para qué sirve, uno por apartado, con una comparación cotidiana mantenida, ejemplos resueltos paso a paso y actividades que dicen qué hacer, qué deberías obtener y para qué. Antes de enseñarte nada rehace ejemplos, soluciones y criterios, prueba los criterios con casos límite y te dice qué ha corregido. La propuesta por defecto es individual o por parejas; lo que exige manejar a todo el grupo va marcado «exige gestión de aula».
- **`tiza comprobar` avisa de las referencias rotas.** Si una pieza cita a otra entre «» con un nombre que se parece al de una pieza de la carpeta pero no coincide (por ejemplo, tras renombrarla), avisa con `REFERENCIA_ROTA`. Es un aviso: no impide publicar.
- **El límite de palabras ya no recorta la explicación.** Sirve para decidir cuándo partir una página; las páginas se planifican por concepto, no por sesión.

### Arreglado
- **La sesión ya no se da por cerrada por una lectura fallida.** En Windows, `tiza publicar` podía responder `SESION_CERRADA` con la sesión abierta. Pasaba al leer el fichero de la sesión justo cuando la sesión lo renovaba, y obligaba a reabrirla una y otra vez. Ahora el agente reintenta esa lectura y solo da la sesión por cerrada si se cerró de verdad o deja de renovarse.

## 0.44.0 — 2026-11-10

### Añadido
- **Ponderación simple del calificador, sin competencias.** `tiza calificador ponderacion.yaml` retoca el calificador que ya tienes: crea subcategorías dentro de una existente y fija método (`media_ponderada` o `natural`), «solo no vacías» y los pesos o porcentajes de lo que nombres. Lo que no nombras no se toca; lo que sale de una categoría se ve en el antes/después. Solo lee el árbol y los formularios afectados, nunca un informe de notas. En real confirmas cada curso y, aparte, cada peso que hayas cambiado a mano. No se mezcla con `calificacion.yaml` en el mismo curso.
- **`tiza estructura --calificador`.** Añade a `.tiza/estructura.json` el árbol de categorías (método, «solo no vacías», bloqueo, si tiene notas y los hijos con su porcentaje efectivo), para que el agente escriba `ponderacion.yaml` con los nombres exactos. Sin `--calificador` todo sigue igual.
- **El calificador ve las notas de las actividades.** Una categoría que solo tenía actividades con nota (tareas, cuestionarios o H5P) se daba por vacía. `tiza calificador` sacaba sus actividades sin bloquear antes su total (`CALIFICADOR_BLOQUEAR`) y la confirmación no avisaba de que una evaluación ya tenía notas. Ahora tiza lo pregunta a cada actividad, sin leer ninguna nota: en tareas y H5P, por sus ajustes; en un cuestionario, por si tiene intentos.

### Cambia
- **El buzón sube a la versión 10** por el campo opcional `calificador` de las peticiones de `estructura`. Una sesión y un agente de versiones distintas no se entienden: actualiza los dos.
- **`estructura.json` admite la versión 3** con el calificador opcional por curso. Las versiones 1 y 2 se siguen leyendo igual.
- **Las categorías `TZP_` de la ponderación cuentan para colocar notas.** Al publicar, si el patrón de la sección sale ambiguo, tiza lee solo los números de ID de las categorías implicadas y trata las `TZP_` como de tiza; el caso normal no paga ninguna lectura de más.
- **`fijar_agregacion` conserva «solo no vacías»** si no se le dice lo contrario; el calificador por criterios sigue enviando `1` explícito como antes.

## 0.43.1 — 2026-11-09

### Añadido
- **El informe del calificador desglosa los cambios.** El paso `CALIFICADOR_CAMBIOS` dice cuántos cambios de cada tipo hizo `tiza calificador` (crear categorías, fijar pesos, fórmulas…) y los primeros números de ID de tiza de cada uno, también si el montaje se corta a medias. Sirve para saber qué se repite cuando un segundo montaje no sale «sin cambios».

### Arreglado
- **`tiza comprobar calificacion.yaml` avisa de los criterios sin peso**, con el elemento (`CRITERIOS_SIN_PESO`), como ya hacía `tiza calificador` al montar.
- **El mapa de cobertura distingue la tarea con descriptores.** Una tarea con `evidencia: resultados` y una rúbrica de `filas` figura como `tarea_resultados_filas`, no como `tarea_resultados`.
- **El calificador ya no falla si acabas de borrar una actividad.** Moodle deja la actividad «Borrado en progreso» hasta que termina de borrarla, y `tiza calificador` respondía `CALIFICADOR_NO_PERMITIDO`. Ahora la deja fuera y monta lo demás.

## 0.43.0 — 2026-11-08

### Añadido
- **Descriptores en los resultados.** Una tarea con `evidencia: resultados` y un fichero de rúbrica con `filas` crea un resultado del curso por fila, con su propia escala «Nivel: descriptor» ordenada de menor a mayor. El docente marca un nivel por fila en un desplegable que muestra el descriptor entero y el alumnado lo ve en su informe. Cada criterio con varias filas lleva una subcategoría Natural «solo no vacías» con un calculado por fila, pesado con el peso de la fila, y la media es continua, sin redondear al nivel. Un criterio con una sola fila tiene un resultado, sin subcategoría. Los calculados nuevos nacen ocultos al alumnado.

### Cambia
- **La combinación de rúbrica de filas y `evidencia: resultados` ya no crea la rúbrica nativa de Moodle.** Las filas pasan a ser resultados con descriptores, así que no se marca dos veces. En esa combinación los descriptores no pueden llevar comas (la escala de Moodle separa sus niveles con comas): `DESCRIPTOR_CON_COMA` avisa con el fichero, la fila, el nivel y la línea. Fija los descriptores antes de publicar: si la escala ya existe con otros niveles, `DESCRIPTOR_PUBLICADO` no la toca y monta lo demás; para cambiarla, renombra el `indicador` de la fila, que crea una fila nueva. Sin fichero de filas, `evidencia: resultados` sigue igual: escala común y un resultado por criterio.

## 0.42.0 — 2026-11-08

### Añadido
- **La recuperación de una hoja «más alta» se ve como un grupo propio.** En el calificador, la subcategoría «más alta» contiene «Recuperación · …» con las evidencias de la evaluación recuperada y la actividad que recupera, igual que con la media. La nota de la hoja no cambia: sigue siendo la más alta entre la evidencia y su recuperación. Al volver a montar un curso anterior, las evidencias se mueven a su grupo sin tocar las evaluaciones cerradas.

### Cambia
- **El tope de la final solo cuenta las evaluaciones cerradas.** Un elemento entra en la regla cuando cierra la evaluación de su primera evidencia; antes no cuenta, y un elemento sin evidencias no entra nunca (lo avisa el mapa de cobertura). Así, en octubre el tope no castiga lo que aún no se ha trabajado y, tras cerrar, un elemento sin notas sí topa. `tiza comprobar calificacion.yaml` y el informe del calificador enseñan qué elementos cuentan y cuáles entrarán al cerrar.
- **Con tope, valen todas las reglas y las recuperaciones.** `final.tope` deja de limitar las hojas a `media` y `progresiva`: también funcionan `mediana` y `mas_alta`, y una actividad puede declarar `recupera`. El tope cuenta cada subcategoría de regla o de recuperación como un elemento más (máximo 100), no la suma de lo que tiene dentro, así que la nota no se dispara.

## 0.41.0 — 2026-11-08

### Añadido
- **Mapa de cobertura del calificador.** `tiza comprobar calificacion.yaml` deja en `.tiza/cobertura.json` qué evalúa cada criterio o elemento sin criterios, con el instrumento deducido (tarea con rúbrica por criterios o por filas, tarea con resultados, tarea, cuestionario, H5P o casilla manual), la actividad, la evaluación, el peso normalizado, la regla y la marca de recuperación. Avisa sin fallar de los huecos: `HOJA_SIN_EVIDENCIAS`, `HOJA_CON_UNA_EVIDENCIA`, `MEDIANA_CON_POCAS_EVIDENCIAS` y `PROGRESIVA_EN_UNA_EVALUACION`. La guía del calificador explica cómo leer los avisos, preparar una tabla de trazabilidad y, con la guía nueva `guias/informar-al-alumnado.md`, la página de inicio de curso. Incluye ejemplos `ejemplos/como-se-evalua.md` y `ejemplos/trazabilidad.md`.
- **`tiza calificador` oculta al alumnado las notas que calcula.** Las copias, los indicadores, las notas sobre 10 y la nota final se crean ocultos y, en cada pasada, tiza vuelve a ocultar los que se hayan desocultado a mano (`CALCULADOS_OCULTADOS`); las actividades, las casillas manuales y los niveles por criterio siguen a la vista. Si el aula no deja ocultar alguno, avisa con `OCULTAR_FALLIDO` sin cortar el montaje. También avisa con `TOTALES_VISIBLES` si el ajuste del curso deja ver los totales con ítems ocultos; no lo cambia.
- **Rúbrica por criterios en tareas de ESO.** Una tarea con `rubrica: por_criterios` recibe en Moodle una rúbrica nativa con una fila por criterio de evaluación, repartiendo 10 puntos según los pesos fijos de `calificacion.yaml`. Los niveles se configuran con `niveles_rubrica`; `actividades_pesan_igual` hace que las actividades de un criterio pesen lo mismo. Una tarea que ya existe solo cambia de rúbrica si el docente confirma que ninguna de las tareas listadas tiene notas y el formulario de ajustes no muestra el campo de reescalado.
- **Rúbrica de la tarea con descriptores y pesos propios.** Una tarea de ESO puede enlazar `rubrica: rubricas/<tarea>.md`, un fichero con `filas` que concreta cada criterio con uno o varios indicadores, un descriptor observable por nivel y un peso propio de la tarea. tiza reparte 10 puntos según los pesos de las filas (si se omiten, pesan igual), los niveles se definen «Nombre del nivel: descriptor» y la rúbrica se ve antes de la entrega. Los pesos de fila solo reparten la nota visible de la tarea, no sustituyen al peso de `evalua` de cada criterio: sin `evidencia: resultados`, la nota total de la tarea llega a todos sus criterios según `evalua`; con evidencia, cada criterio recibe su propio nivel (y en `tiza-privado`, `copiar-niveles`). `tiza calificador` avisa con `EVIDENCIA_COMPARTIDA` cuando una actividad o casilla manual evalúa varios criterios con peso y no declara `evidencia`. Un fichero con `criterios` o `indicaciones` sigue siendo de `tiza-privado`. `rubrica: por_criterios` sigue funcionando igual.
- **Aviso de actividades de ESO sin criterios.** `tiza comprobar calificacion.yaml` avisa con `ACTIVIDAD_SIN_EVALUA` de cada tarea, cuestionario o H5P que aún no declara `evalua`, sin fallar. La guía de realineación explica cómo proponerlos al docente y cómo añadir la rúbrica solo a las tareas que elija.
- **Evidencia por criterio en tareas de ESO.** Una tarea con `evidencia: resultados` recibe un resultado del curso por cada criterio de `evalua`, con una escala de logro; el docente marca un nivel por criterio en Moodle y la nota total de la tarea deja de repartirse entre criterios. Si la tarea ya tiene notas, tiza pide confirmación antes de activar los resultados. tiza crea los resultados pero no lee sus niveles.
- **Un cuestionario por criterio.** Para que cada criterio reciba su propia nota, el agente propone dividir una prueba que cubre varios criterios en un cuestionario por criterio en la misma sección, con al menos 3 preguntas cada uno. Un cuestionario con 2+ criterios con peso se sigue publicando igual, pero `tiza comprobar` (sin red, antes de publicar) y `tiza calificador` avisan con `EVIDENCIA_COMPARTIDA`. Las calificaciones del cuestionario no crean elementos en el calificador: no reparten la nota entre criterios.
- **Reglas por criterio y recuperación que sustituye.** Cada hoja de `calificacion.yaml` puede usar `media` (por defecto), `mediana`, `mas_alta` o `progresiva`, con sus factores por evaluación. Los pesos de `evalua` pasan a ser relativos y se normalizan por hoja. Una actividad puede declarar `recupera: 1` o una lista de evaluaciones: su nota sustituye a las evidencias de esa evaluación si es mayor. tiza monta las subcategorías con la agregación nativa de Moodle y no lee ni escribe notas; el docente puede sobrescribir el total de una categoría. Con `final.tope` solo valen `media` y `progresiva`, sin recuperaciones.

### Cambia
- **La rúbrica de la tarea y la evidencia por resultados valen en cualquier etapa**, también en FP, Bachillerato, Primaria y sin `etapa` en `calificacion.yaml`. Las reglas técnicas no dependían de la etapa; era una acotación inicial. Desaparecen los códigos `RUBRICA_SOLO_ESO` y `EVIDENCIA_SOLO_ESO`, y los textos dejan de decir «solo ESO» y de hablar de «competencia» donde también vale «resultado de aprendizaje».

## 0.40.0 — 2026-11-04

### Cambia
- **La normativa deja de ir dentro de tiza: la aporta el paquete `normativa-madrid`.** `tiza normativa …` sigue funcionando igual (mismos códigos y textos para ESO, Bachillerato y FP), pero ahora delega en ese paquete, que se instala con tiza (sin git y sin construir nada). El paquete trae además los datos de Primaria, el `codigo_oficial` y los `avisos` de cada elemento, la consulta `comprobar` (revisa los códigos citados en un documento), la vista `--formato md` y las opciones `--curso` y `--ciclo`. La opción `--curso-academico` se mantiene.
- Se retiran de tiza los datos de normativa, sus herramientas de extracción y los códigos de error propios de la consulta (ahora los define el paquete).
- La skill, las guías y la documentación dicen ahora qué cubre la normativa (Primaria completa, las materias de ESO y Bachillerato que da `tiza normativa catalogo` y FP DAM; lo demás, se pide el PDF), que los contenidos no tienen numeración oficial (`NUMERACION_NO_OFICIAL`) y que hay que pasar por `tiza normativa comprobar` lo que cite códigos antes de publicarlo.

## 0.39.0 — 2026-11-03

### Añadido
- **La nota de una actividad nueva va con las de su sección.** Si organizas el calificador a mano (por ejemplo, una categoría por evaluación), al publicar una tarea, un cuestionario o un H5P nuevo tiza mete su nota en la categoría donde están las demás de esa sección y en su sitio, detrás de la actividad que la precede en el curso. Si es la primera con nota de su sección, sigue a la sección anterior. Antes de publicar en el curso real, el resumen te dice a qué categoría irá.
- **Al cambiar una actividad de sección, su nota cambia de categoría con la misma regla**, y **`tiza ordenar` reordena también las notas** para que sigan el orden del curso.
- Si tiza no lo tiene claro (las notas de la sección están en varias categorías, no hay ninguna que seguir o la categoría está cerrada), deja la nota donde está y te lo dice. Nunca mueve notas de las categorías que monta `tiza calificador` ni de una evaluación cerrada, ni coloca notas en ellas.

## 0.38.1 — 2026-11-02

### Corregido
- **Si el aula no responde, la ventana de entrada ya no se cierra sola.** Antes se abría y se cerraba al instante, y tiza decía que la ventana «se cerró o pasó el tiempo». Ahora se queda abierta con el error del navegador, para que veas que no se llega al aula y puedas recargar cuando vuelva.

## 0.38.0 — 2026-10-31

### Añadido
- **Panel sin consola en Linux.** En Linux con escritorio (probado en Ubuntu 24.04, en Xorg y en Wayland) puedes usar tiza sin terminal, como en Windows: instálalo con `TIZA_PANEL=1` (lo pide `INSTALAR_CON_AGENTE.md` si hay escritorio) y abre «tiza» desde el menú de aplicaciones. Elige la carpeta, configura, aísla, entra en tu aula y responde al agente con botones; con una pregunta, el panel vuelve aunque esté minimizado. La vista previa se abre en una ventana del panel. Si hay versión nueva, se instala sin ventana y el panel se vuelve a abrir solo (log en `~/.config/tiza/actualizar.log`).
- **El panel consigue solo la librería que le falta a Qt.** Ubuntu 24.04 no trae `libxcb-cursor0` y, sin ella, la ventana no se abría en Xorg sin decir nada. El panel la baja con apt, sin permisos de administrador, la primera vez.
- **`tiza revisar` comprueba que el sandbox de Claude Code arranca de verdad en Linux**, no solo que está en los ajustes: dice si faltan `bubblewrap` o `socat`, o si Ubuntu (AppArmor) lo impide. En ese caso, el panel te explica por qué y pide la contraseña de administrador en una ventana del sistema para instalar el perfil de AppArmor de `bwrap`; sin el panel, la orden para un administrador está en [aislamiento](docs/aislamiento.md#ubuntu-apparmor-y-el-sandbox).

### Cambia
- **opencode queda aislado con un perfil estricto.** `tiza aislar` le escribe un `opencode.jsonc` con el que el agente solo ejecuta los comandos de tiza que le tocan (sin el panel, `tiza empezar` ni redirecciones), no lee ni escribe fuera de la carpeta de la asignatura (salvo leer las skills) y no puede cambiar su configuración, sus plugins ni `tiza.toml`. Ya no tienes que confirmar cada comando. El `opencode.jsonc` que creó una versión anterior de tiza se cambia solo si sigue tal cual; si lo retocaste, `tiza revisar` dice qué falta. Probado con OpenCode 2 (también opencode Desktop).
- **El aislamiento de Claude Code en Linux y macOS deniega lanzar el panel** (`tiza-panel` y `python -m tiza.panel`) y `tiza revisar` marca como falta lo que abre el escritorio al agente (`allowUnixSockets` o `allowAllUnixSockets` del bus, Wayland o X11, y `excludedCommands` con tiza o lanzadores del escritorio). Si `tiza revisar` dice que faltan reglas, vuelve a ejecutar `tiza aislar` en la carpeta.
- **La ventana de entrada en Linux usa PySide6** (LGPL) en vez de PyQt6; el extra `ventana` cambia de dependencia y pesa algo más (unos 700 MB).

### Corregido
- **La ventana de entrada al aula ya no nace detrás del panel** cuando el panel seguía delante por la pregunta anterior.
- **Con dos preguntas seguidas, el panel minimizado vuelve en cada una**, no solo en la primera.
- **La ventana de entrada en Linux ya no se cae al terminar el login** con PySide6.

## 0.37.0 — 2026-10-27

### Añadido
- **El agente puede dibujar los esquemas de tus páginas.** Con `tiza esquema <svg>` convierte un SVG de la carpeta en un PNG listo para publicar (fondo blanco, fuente legible y el mismo resultado en todos los equipos). El SVG se valida antes de dibujarlo: solo formas, trazos y texto, sin imágenes, filtros, scripts ni referencias externas, con límites de tamaño y proporción. `tiza esquema` solo sustituye el PNG que él mismo creó desde ese SVG; un PNG tuyo con el mismo nombre se queda como está (`ESQUEMA_EXISTE`). La skill trae una guía nueva, `guias/esquemas.md`, con cuándo dibujar y cuándo pedirte la imagen.
- **En la propuesta de una unidad, el agente marca cada imagen como «la dibujo yo» o «la traes tú»**, y revisa cada esquema que dibuja antes de citarlo: texto que no cabe, etiquetas que se pisan o letra demasiado pequeña para el móvil.

### Corregido
- **Un SVG no se sube como recurso de una página.** El filtro ya rechazaba el SVG incrustado; ahora tampoco se puede colar como fichero enlazado o imagen (`RECURSO_NO_PERMITIDO`). Para publicar un esquema, conviértelo antes con `tiza esquema` y cita el PNG.

## 0.36.1 — 2026-10-27

### Corregido
- **Un enlace a otra página de la carpeta ya no publica su fichero fuente.** Si una página enlazaba otro documento de la carpeta (`2-siguiente.html`), tiza lo subía tal cual y el alumnado abría el código con su cabecera. Ahora se rechaza con `ENLACE_A_DOCUMENTO`: el aula ya lleva a la actividad siguiente.
- **Una opción que sea solo `*`, `+` o `-` ya no llega en blanco al cuestionario.** El Markdown la convertía en una lista vacía; ahora tiza lo avisa con `MARKDOWN_SIN_TEXTO` y dice cómo escribirla.

### Cambiado
- **Páginas sin botones entre actividades y desplegables con nombre propio.** La plantilla y los ejemplos ya no cierran cada página con un botón a la siguiente (el agente no puede saber su dirección); la nombran. Los desplegables dicen lo que esconden («Solución», «Cómo se resuelve») en vez de empezar siempre por «Ver».
- **El agente no deja notas para ti en lo que ve el alumnado**, no repite el producto final en una página aparte de la tarea y no publica en real con huecos `[RELLENA]` sin decírtelo.
- **El agente te pide las imágenes al proponer.** En la propuesta de una unidad te dice qué imágenes o esquemas necesita cada página y qué debe mostrar cada uno, en vez de dejar solo texto.

## 0.36.0 — 2026-10-26

### Añadido
- **El agente recuerda tus preferencias.** Si dejas un `preferencias.txt` en la carpeta de la asignatura (tono, maqueta, tareas, material, lo que no quieres), el agente lo lee al empezar y lo aplica sin saltarse las reglas. Te propone la línea cuando corriges lo mismo dos veces y la apunta solo si dices que sí. `ejemplos/preferencias.txt` es un modelo.
- **Material de otros con su autoría.** Una guía nueva enseña al agente qué preguntar antes de usar una imagen, un texto, un vídeo o un ejercicio que no es suyo ni del docente: autor, fuente y licencia, cómo citarlos en el pie de la imagen y qué permite cada licencia. El material lo trae el docente; el agente no descarga ni inventa direcciones.
- **La unidad se propone con su carga de trabajo.** Al proponer una unidad, el agente dice el tiempo que calcula para cada pieza (en sesiones o minutos) y avisa si la suma no cabe en las sesiones que le diste, proponiendo qué quitar. Tampoco pone dos entregas con nota en la misma semana sin preguntar.

## 0.35.0 — 2026-10-26

### Añadido
- **Material y tests para toda la clase.** La skill trae una guía nueva que el agente sigue siempre: cada idea de más de una forma, glosario «Palabras de esta página», tareas con varias formas de entrega y los mismos criterios, preguntas que explican cada opción y nada pensado para un alumno concreto. Los ejemplos de la unidad la siguen.

## 0.34.0 — 2026-10-26

### Cambiado
- **Mejor maqueta al publicar Markdown.** Los títulos se adaptan al nombre de la actividad (`##` pasa a `h3`), las tablas salen con bordes y rayado, y los bloques de código, en un recuadro legible. Los `.html` no se tocan. La guía de la skill trae plantillas de página y de tarea para copiar y rellenar.

## 0.33.0 — 2026-10-26

### Añadido
- **Botones con verbo en el panel.** Cada confirmación dice lo que hace («Publicar en este curso», «Saltar este curso», «Conservar los cambios del aula»…) y las decisiones de riesgo se distinguen por color; en las peligrosas, la opción segura va primero.
- **Cuenta atrás y estado de la sesión en el panel.** La cabecera enseña una insignia con los minutos que quedan, los pasos del arranque y una cuenta atrás en la pantalla de ampliación.
- **Volver a empezar sin cerrar el panel.** Las pantallas finales ofrecen «Volver a empezar» y vuelven a la elección de carpeta en la misma ventana.
- **Recientes más claras.** Las carpetas con el mismo nombre llevan una pista de su carpeta madre y se pueden quitar con «Quitar».
- **Registro con hora y copia.** Cada línea lleva la hora, los errores dicen «Error:» y un botón copia el registro si el portapapeles está disponible.
- **Validación visible en el panel.** Los campos mal escritos o vacíos explican qué pasa y no se envía nada; Enter envía el formulario cuando los botones ya están habilitados.
- **Cierre de sesión en dos pasos.** «Cerrar la sesión y salir» pide confirmación en la cabecera.

### Cambiado
- El panel usa modo oscuro si Windows lo pide, respeta el movimiento reducido y cabe mejor en la ventana mínima.
- Las confirmaciones largas llevan la pregunta y los botones en una barra fija, y el registro se pliega mientras hay una pregunta pendiente.

## 0.32.0 — 2026-10-26

### Cambiado
- **Nueva imagen de tiza en el panel de Windows.** La cabecera es una pizarra oscura con el logo y el resto del panel usa papel claro, azul lápiz y coral; el acceso del menú Inicio, la ventana del panel y la ventana de entrada al aula llevan el icono de tiza.

## 0.31.0 — 2026-10-25

### Corregido
- Si un fichero con «:» en el nombre ya estaba en el registro de lo publicado y su actividad se vuelve a publicar (por ejemplo, porque se recreó en el aula), el registro apunta ahora a la actividad nueva en vez de quedarse con la anterior.
- Al publicar una actividad importada (con `origen`), el registro de lo publicado se queda con la versión que acaba de publicar tiza. Si luego quitas el `origen` del fichero, la siguiente publicación no te pregunta por un cambio del aula que ya no existe.
- Si tiza no puede guardar la huella de la copia tras publicar (por ejemplo, porque `copia.json` ya no está), ahora te avisa de que la próxima vez pedirá una copia nueva, en vez de callarse.

## 0.30.0 — 2026-10-24

### Añadido
- **Panel sin consola para Windows.** En Windows puedes abrir «tiza» desde el menú Inicio sin ninguna ventana de consola: elige la carpeta de la asignatura (las recientes o una nueva), configura el aula la primera vez, entra en la página de login de tu aula en una ventana propia, elige los cursos por nombre y pasa la autoprueba. Mientras trabajas, el panel queda abierto y, cuando el agente pide publicar en real, se pone delante con el mismo resumen que la terminal y los botones Sí/No.
- **Accesos «tiza».** `install.ps1` y `tiza actualizar` crean un acceso «tiza» en el menú Inicio y otro en el escritorio, sin permisos de administrador.
- **Actualizar desde el panel.** Si hay una versión nueva, el panel la ofrece, la instala en segundo plano, vuelve a abrirse y dice si se actualizó. Su log está en `%LOCALAPPDATA%\tiza\tiza\actualizar.log`.
- **El agente no puede abrir el panel.** El perfil de permisos de Windows de `tiza aislar` deniega lanzar el panel, y sin aislamiento de la carpeta el panel no abre la sesión.

### Cambia
- `tiza.sesion.Presencia` (la API pública) gana métodos para el arranque (configurar, confirmar la actualización, la carpeta y el aislamiento). `tiza empezar` usa el mismo flujo y su salida en la terminal no cambia.

## 0.29.2 — 2026-10-24

(La 0.29.1 no llegó a publicarse: sus cambios van aquí.)

### Corregido
- Con `--solo-fechas`, una actividad que tiza publicó y cuyas fechas ya estaban escritas en el aula (un intento anterior que no llegó a comprobarse) ya no te pregunta si sobrescribir.
- `tiza copia real --actividad` con dos ficheros que apuntan a la misma actividad hace una sola copia, la cuenta una sola vez y el informe lo dice.
- `tiza estructura --cambios` guarda la estructura del curso aunque el resumen de la importación (`.tiza/copia.json`) esté dañado.
- `tiza importar` reconoce el `origen` de un fichero guardado con finales de línea de Windows, y no toca el registro de lo publicado si no pudo escribir su resumen.
- La copia de lo último publicado se cambia entera de una vez: nunca queda una mitad nueva y otra vieja.
- El registro de lo publicado es más estricto con lo escrito a mano (cursos con ceros delante, `version` 1.0) y no anota rutas con «:»; los registros que escribió tiza se siguen leyendo igual.
- Si no se puede guardar la copia de lo último publicado (por ejemplo, un antivirus la bloquea un momento en Windows), no queda una de una publicación anterior que el agente pudiera tomar por la última.
- Una subcarpeta de la asignatura que sea un enlace a otro disco sigue usando el registro de lo publicado.
- `tiza copia real --actividad` rechaza al instante una petición que no cabe en el cupo, sin consultar el aula.

## 0.29.0 — 2026-10-24

### Añadido
- **Renombrar una actividad no la duplica.** Tras publicar, tiza anota en `.tiza/publicados.json` qué actividad es cada fichero en cada curso. Si cambias `nombre:` y vuelves a publicar, se actualiza la misma actividad (mismas entregas y notas) y la confirmación de real dice «Se cambia el nombre de «A» a «B»». Si la actividad ya no está en el aula, la confirmación avisa («Ya no está en el aula: se creará de nuevo.») y se crea otra. Si no se puede anotar, tiza avisa de que renombrar podría crear otra.
- **tiza no pisa lo que retocas a mano en el aula.** Al publicar en un curso real, tiza guarda cómo quedó cada actividad (nombre, texto y fechas). Si la próxima vez ha cambiado en el aula, después de tu sí a la confirmación de siempre te pregunta, con la lista de esas actividades, «¿Sobrescribirlas y perder esos cambios? [s/N]» (por defecto no). Con no, esas no se publican y el resto del lote sigue; con sí se publican y el informe lo deja anotado. Solo en cursos reales, también con `--solo-fechas`; el agente no puede pedir sobrescribir. Si tiza no puede releer el aula tras publicar, avisa de que no podrá comparar la próxima vez.
- **`tiza importar` reconoce lo que publicó tiza.** Una actividad que tiza ya publicó y cuyo fichero sigue ahí ya no se duplica en `aula/`: si no ha cambiado en el aula queda como publicada por tiza, y si ha cambiado, la versión del aula queda en `.tiza/copia/<cmid>.html` para juntar los cambios (y, hasta que toques tu fichero, publicar en real pregunta antes de pisarla). Con un registro dañado, `PUBLICADOS_INVALIDO` y no se escribe nada; `--como-nuevas` no mira el registro.
- **`tiza estructura --cambios <fichero>…`** dice, en cada curso real, si retocaste a mano en el aula esas actividades desde la última vez que tiza las publicó o importó (`cambiada`, `sin_cambios` o `sin_registro`, si tiza no tiene con qué comparar). Solo lee. Sin `--cambios` no cambia nada.
- **`tiza copia real --actividad <fichero>`** pide una copia de seguridad de una sola actividad (repite la opción para varias): más rápida que la del curso entero, con una confirmación que lista las actividades y hasta 20 por sesión. Solo en cursos reales y de actividades que tiza ya conoce. `tiza importar` acepta esa copia y solo cambia la entrada de esa actividad.
- **Guía del agente para mejorar lo ya publicado.** Antes de editar algo que ya está en el aula, el agente mira si lo retocaste a mano, trae la versión del aula si hace falta y la junta con lo que tiza publicó, sin descartar nada tuyo sin tu sí.

### Cambia
- El campo `copia` del informe de `tiza copia` es ahora una lista: cada copia dice de qué actividad es (nula si es la del curso entero).
- El protocolo entre el agente y tu sesión sube a la versión 8. Una sesión abierta con 0.28.0 o anterior hay que cerrarla y abrir otra con `tiza empezar`: el agente de esta versión no la atiende.

## 0.28.0 — 2026-10-23

### Añadido
- **Criterios de evaluación y casillas manuales en el calificador.** Cada competencia o resultado puede llevar criterios con peso, y la nota sale de instrumento → criterio → competencia → final, visible en cada nivel. Los `instrumentos` (examen en papel, observación) son casillas sobre 10 que pones tú a mano; tiza nunca las toca. Un criterio, un elemento o una evaluación cuyas actividades pesan todas 0 no cuenta, como el que no tiene actividades.

## 0.27.0 — 2026-10-23

### Añadido
- **`tiza empezar` cierra la sesión que se quedó sin terminal.** Si la terminal de la sesión se cerraba (por ejemplo, el panel de terminal de Claude Desktop en Windows), la sesión seguía viva sin poder contestarle y un `tiza empezar` nuevo solo decía `SESION_YA_ABIERTA`. Ahora ofrece cerrarla y abrir otra. Si estaba esperando tu respuesta, no publica nada; si estaba publicando, termina antes de cerrarse (`SESION_ANTERIOR_OCUPADA` si tarda más de 30 segundos). Una sesión de una versión anterior hay que cerrarla todavía a mano, en el Administrador de tareas.

## 0.26.1 — 2026-10-23

### Corregido
- **`tiza calificador` en un curso grande.** Medido en un módulo de 60 actividades: montar el calificador la primera vez tardaba 30 minutos y el agente dejaba de esperar a los 10 (`SIN_RESPUESTA`), o daba la sesión por cerrada si caducaba a medias. Ahora cada alta lee el árbol del calificador una vez en vez de dos, y tras escribir solo se vuelven a abrir los formularios de lo que se ha tocado. El agente espera hasta una hora, y la sesión no se da por cerrada mientras atiende una petición: la termina antes de cerrarse.
- **`tiza aislar` en Windows quita los permisos de más.** Si Claude Code permitía comandos que el agente no debe ejecutar (por ejemplo, aprobados con «no volver a preguntar»), la revisión lo marcaba como falta pero `tiza aislar` y `tiza empezar` respondían «No hay nada que añadir» y la carpeta seguía sin aislar. Ahora se quitan de `.claude/settings.json` y `.claude/settings.local.json`, la falta dice en qué fichero están, los del perfil global se indican para quitarlos a mano y `tiza empezar` dice qué sigue faltando.
- **`tiza actualizar` funciona en Windows.** Fallaba siempre con «Access is denied (os error 5)»: Windows no deja reemplazar tiza mientras está en marcha. Ahora la instalación sigue en otra ventana, en cuanto se cierra tiza; lo mismo al aceptar la actualización que ofrece `tiza empezar`.

## 0.26.0 — 2026-10-22

### Añadido
- **Campo `evalua` en el frontmatter**: `evalua: {RA1: 40, RA3: 25}` declara con qué resultados de aprendizaje y pesos se evalúa una actividad.
- **`tiza calificador <calificacion.yaml> --en pruebas|real`**: monta el calificador del aula según la programación (resultados o criterios, evaluaciones, pesos y un tope opcional) y coloca en él las actividades con `evalua`. Nunca lee ni escribe notas ni desbloquea nada; en real, el docente confirma cada curso. Su guía para el agente es `guias/calificador.md`.
- **`evalua` solo en actividades con nota**: tareas, cuestionarios y H5P. Una página o una etiqueta con `evalua` da `EVALUA_NO_CALIFICABLE` (también en `tiza comprobar`).
- **Evaluaciones cerradas**: una actividad nueva en una evaluación cerrada se queda sin colocar, con sus copias (`ACTIVIDAD_EN_EVALUACION_CERRADA`, y `sin_colocar` en el informe). Una evaluación `cerrada: true` que aún no existe se crea entera y se bloquea al final. tiza comprueba con una relectura que cada bloqueo se ha hecho (`BLOQUEO_FALLIDO`).
- **Quitar el tope** vacía también la fórmula del total del curso, y la confirmación del curso real dice el total del curso, la regla de la final con su límite y lo que se quita del calificador de tiza.

## 0.25.0 — 2026-10-20

### Añadido
- **Iconos de Font Awesome en las páginas y etiquetas**: una lista cerrada de iconos en `<i>` o `<span>`, sin animaciones. El aula ya carga Font Awesome.
- **Plantilla de página con estilo** (`ejemplos/pagina-con-estilo.html`) y unidad de ejemplo rehecha con páginas `.html` con estilo.

### Cambia
- **El agente escribe las páginas y las etiquetas en `.html` por defecto**, con la guía de estilo (`guias/estilo.md`): se ven cuidadas en el aula sin tocar nada y sus colores los pone el tema del aula. Tareas, cuestionarios y H5P siguen igual; el `.md` sigue valiendo si lo pides.

### Corregido
- **`ejemplos/maquetado.html` ya no usa `fw-bold`**: esa clase de Bootstrap 5 no existe en Moodle 4.5 y no hacía nada.

## 0.24.3 — 2026-10-20

### Corregido
- **En Windows, `tiza aislar` ya no deja a Claude Code sin poder ejecutar comandos**: Claude Code no tiene sandbox en Windows y el bloque que escribía bloqueaba todos los comandos, también en la pestaña Code de Claude Desktop. Ahora aísla con permisos: el agente solo ejecuta los comandos de tiza que necesita y escribe en la carpeta de la asignatura. `tiza revisar` lo comprueba. Sustituye el modo de permisos de la carpeta por `dontAsk`, quita el sandbox y no deja al agente reescribir `.claude/`.

### Cambia
- **`tiza aislar --global` en Windows ya no aplica el aislamiento de Claude Code**: un modo global sin preguntas afectaría a todos tus proyectos. Hazlo en la carpeta de la asignatura.

## 0.24.2 — 2026-10-20

### Corregido
- **El instalador vuelve a funcionar en Windows sin Visual C++**: uv elegía Python 3.15, recién salido, y PyYAML aún no trae versión preparada para él, así que intentaba compilarlo y fallaba. Los instaladores y `tiza actualizar` usan ahora Python 3.13.

## 0.24.1 — 2026-10-20

### Añadido
- **`tiza rellenar` puede cambiar solo un trozo de texto con la operación `sustituir`** (`id`, `buscar`, `poner`): conserva el formato, los tabuladores, los campos y los controles, así que cambiar «2026/27» por «2027/28» en un encabezado no lo descoloca. El resumen dice cuántas apariciones cambió (`sustituciones`); si el texto no está, `TEXTO_NO_ENCONTRADO`, y si está repartido entre varios trozos, `TEXTO_PARTIDO` (se usa `reemplazar`).

### Corregido
- **`tiza rellenar` ya puede cambiar los encabezados y pies (por ejemplo, el curso): `tiza leer` los muestra con sus ids.** Salen al final de la lectura (`[e1.p1]`, `[pie1.p1]`) y se cambian con las mismas operaciones que el cuerpo; el número de página y lo que no cambies se conservan.
- **`tiza leer` ya no repite el texto de los cuadros de texto**: Word guarda cada cuadro dos veces (para versiones antiguas) y se leía duplicado; en un encabezado salía «C2 – Uso Restringido C2 – Uso Restringido» y en un pie con el número de página en un cuadro, «5454».

## 0.24.0 — 2026-10-19

### Añadido
- **`tiza leer` y `tiza documento`**: el agente lee, sin red, el Word o el PDF de tu programación y escribe un Word sencillo con la unidad. Nunca sobrescribe un Word tuyo.
- **`tiza rellenar`**: el agente rellena una copia de la plantilla Word de tu departamento sin tocar tus estilos, encabezados ni numeración, y el índice se puede actualizar al abrir el Word nuevo (Word pregunta si actualizar los campos; di que sí). Nunca sobrescribe un Word tuyo.
- **`tiza importar`**: convierte una copia de seguridad de tu curso (`.mbz`, hecha sin usuarios) en ficheros de tiza editables, uno por página, tarea, etiqueta, cuestionario (con preguntas de verdadero/falso, opción múltiple, respuesta corta y numérica) o actividad H5P, cada uno con su `origen`. Nunca sobrescribe un fichero tuyo; si la copia es de otro curso o de otra aula, `COPIA_DE_OTRO_CURSO` te dice que pidas `tiza copia real`, y `--como-nuevas` sirve solo para reutilizar otro curso como actividades nuevas, sin vínculo con el aula (con la copia de uno de tus cursos, `COPIA_DEL_MISMO_CURSO`: se importa sin ella). Una copia más antigua que la última importada no cambia nada y lo dice en el `detalle`. Conserva los intentos, el tiempo límite y el mezclado de un cuestionario, y no importa lo que tiza cambiaría al publicarlo (una pregunta con otra puntuación, orden o retroalimentación; un cuestionario con más de 10 intentos): lo marca con su motivo. Una tarea con archivos adicionales se importa, y te avisa de que esos archivos no van en el fichero pero se conservan en el aula (con `--como-nuevas`, el aviso dice que la tarea nueva no los tendrá). El `detalle` de una actividad no se pierde al reimportar. `.tiza/copia.json` guarda una entrada por curso y la fecha de cada copia.
- **`tiza copia`**: el agente le pide a tu sesión abierta que haga una copia de seguridad del curso, sin datos de alumnos, y tú la confirmas en tu terminal. La copia queda en `.tiza/copias/`, lista para `tiza importar`, y tiza la borra de tu zona de copias de Moodle (si no puede, te avisa). Si el aula no te deja hacer copias, la autoprueba lo dice y `tiza copia` responde `COPIA_NO_PERMITIDA`: la copia se hace a mano, como siempre. Máximo 3 copias por sesión.
- **Publicar una actividad importada por su origen**: una actividad que viene de `tiza importar` se actualiza en el aula por su identificador, aunque le hayas cambiado el nombre o la sección en su fichero (la confirmación te dice «Se cambia el nombre de…»), sin duplicarla y sin tocar sus demás ajustes. Si alguien cambió su nombre, su texto o sus fechas en el aula después de la copia, tiza no la publica (`CAMBIADA_EN_EL_AULA`), te avisa y sigue con las demás: pide una copia nueva del curso. Si ya la importaste y tu fichero sigue sin juntar esos cambios, tampoco se publica, y sin la huella de la copia (`ORIGEN_SIN_HUELLA`) tampoco, ni si tiza no puede leer tu fichero para comprobarlo (pide una copia nueva e impórtala). Tras publicar bien, su estado vuelve a `IMPORTADA`. No se comparan las preguntas ni los ajustes de un cuestionario ni el paquete de un H5P: esos se publican como estén en tu fichero. Si la actividad ya no existe en el aula, `ORIGEN_NO_ENCONTRADO`, y dos ficheros del mismo origen no se publican (`ORIGEN_DUPLICADO`). En el curso de pruebas o en otro curso, se busca por sección, tipo y nombre como siempre.
- **Guía del agente para realinear tu programación antigua**: el agente te pide tu copia del curso (la confirmas tú en tu terminal), contrasta la programación con la normativa vigente y con el aula, y te deja una sola lista de propuestas para aceptar por número. Si cambiaste en el aula el nombre, el texto o las fechas de una actividad, tiza no la publica hasta que juntes ese cambio; lo que tiza no compara (preguntas y ajustes de un cuestionario, paquete de un H5P) lo dice la guía.
- **Guía del agente para pasar de tu programación a la unidad**: pide lo que falta en un solo mensaje, contrasta tu programación con la normativa y dice de dónde sale cada referencia.

### Cambia
- **El protocolo entre el agente y la sesión pasa a la versión 6** (para `tiza copia`): una sesión abierta con una versión anterior de tiza responde `SESION_INCOMPATIBLE`; ciérrala y vuelve a abrirla con `tiza empezar`.
- **Publicar muchas imágenes seguidas ya no acaba en `ERROR_SUBIDA`.** Cuando el aula frena las subidas (su límite de ficheros subidos en poco tiempo), tiza espera y reintenta sola; si no basta, responde `AULA_PIDE_ESPERA` y dice que esperes unos minutos.

### Corregido
- **Una hora que no existe se rechaza al comprobar.** La que el reloj se salta en el cambio a la hora de verano (por ejemplo, las 02:30 del último domingo de marzo) da `FECHA_INEXISTENTE` antes de publicar; antes Moodle la movía a las 03:30 y la actividad quedaba creada con otro error. Las horas que se repiten en otoño siguen valiendo.
- **Actualizar una tarea ya no borra sus archivos adicionales.** Antes, publicar de nuevo una tarea que tenía archivos en «Archivos adicionales» los quitaba; ahora tiza reenvía los que ya tiene.
- **En Windows, tiza ya no sigue un enlace simbólico** al leer `calendario.toml`, los ficheros de la asignatura o los documentos de `tiza leer`: se rechaza igual que en Linux y macOS.

## 0.23.0 — 2026-10-18

### Añadido
- **`tiza normativa`**: el agente consulta, sin red, la normativa de la Comunidad de Madrid del curso 2026-27 (ESO, Bachillerato y FP de Desarrollo de Aplicaciones Multiplataforma) y lo que exige de la programación, con código, texto literal y procedencia. La skill le obliga a consultarla antes de citar el currículo. Lo que una norma posterior corrige o renombra (p. ej. STEM4, «Arquitecturas en la nube») cita esa norma y deja el original en `via`.

### Cambia
- **README más corto y pensado para docentes**: qué puedes pedir, cómo funciona y
  cómo empezar. El detalle pasa a `docs/guia.md` (comandos y opciones),
  `docs/formato.md` (formato de los ficheros) y `docs/seguridad.md` (medidas de
  diseño); la API de biblioteca, a `CONTRIBUTING.md`.
- El README y el nuevo `docs/del-curriculo-al-aula.md` explican cómo usar el agente
  para pasar del decreto y la programación didáctica al aula virtual.

## 0.22.0 — 2026-10-16

### Cambia
- **Instalar y actualizar ya no necesitan `git` ni construir nada.** Cada release lleva su
  wheel y los instaladores y `tiza actualizar` lo instalan directamente (si aún no está
  subido, usan el `.zip` de la etiqueta). La última versión se averigua con la redirección
  de la última release de GitHub, sin `git` ni la API (que limita las consultas por IP).
- **En Linux la ventana de entrada ya no se instala por defecto**: trae Qt, que ocupa
  cientos de MB. Para tenerla, ejecuta el instalador con `TIZA_VENTANA=1`; sin ella, la
  contraseña se pide en la terminal. `tiza actualizar` la conserva si ya la tenías.
- `tzdata` solo se instala en Windows (macOS y Linux traen la base de zonas horarias).

## 0.21.0 — 2026-10-16

### Añadido
- **`tiza empezar` ofrece la versión nueva.** Si hay una versión publicada posterior a la
  tuya, lo dice y pregunta si instalarla (`[s/N]`); al terminar, vuelve a abrir la sesión.
  Sin conexión, o si no se puede saber, sigue como siempre. Así, para el día a día basta
  con `tiza empezar` (el aislamiento ya lo ofrecía).

### Cambia
- `tiza actualizar` ya no necesita `git`: instala desde el `.zip` de GitHub, como los
  instaladores, y sin `git` consulta la última versión a la API de GitHub. Desaparece el
  código `GIT_NO_ENCONTRADO`.

## 0.20.3 — 2026-10-16

### Corregido
- **La ventana de entrada en Linux (Qt) ya no cuelga.** `clear_cookies()` mataba el proceso de
  la ventana con SIGTRAP en QtWebEngine y `tiza` caía siempre a la contraseña; se quita (la
  ventana es privada y el proceso termina justo después). Desde 0.20.1; en Windows no se notaba.
- La ventana entrega la sesión antes de cerrarse y, en Linux, el proceso sale entonces mismo
  sin esperar al desmontaje del motor. `tiza` acepta una respuesta válida aunque el proceso
  termine mal.
- Cuando no se puede abrir la ventana, el mensaje dice el motivo (por ejemplo, «la ventana
  terminó con el código -5»).

### Medido
- De principio a fin con el padre y el hijo reales, Qt sin pantalla y un Moodle 4.5 de pruebas:
  el hijo termina con 0 y `tiza` recibe `MoodleSession`. Sin probar: pantalla real y GTK.

## 0.20.2 — 2026-10-16

### Cambia
- En **Linux con escritorio** la entrada al aula también es una ventana (Qt, o GTK si ya
  está), no solo en Windows y macOS. Si no hay escritorio (una sesión por SSH), no hay
  motor o la ventana falla, `tiza` sigue pidiendo la contraseña en la terminal.
- El extra `ventana` trae `pywebview[qt]` en Linux. Los instaladores y `tiza actualizar`
  lo instalan en Linux solo si hay escritorio (`DISPLAY` o `WAYLAND_DISPLAY`); en un
  servidor sin pantalla no se descarga Qt.

### Medido
- Con Qt sin pantalla (`QT_QPA_PLATFORM=offscreen`) contra un Moodle 4.5 de pruebas:
  `get_cookies()` devuelve `MoodleSession` con `HttpOnly`, la cookie abre `/my/` y el cierre
  de sesión la mata. Sin probar: una pantalla real y GTK.

## 0.20.1 — 2026-10-16

### Corregido
- La ventana de entrada ahora se abre: el hijo exigía una terminal en stderr y `tiza` se la
  quitaba al capturarla, así que siempre caía a pedir la contraseña.
- La ventana se da por terminada en `/my` y todo lo que cuelga de él (con el panel
  desactivado, Moodle vuelve a `/my/courses.php`) en vez de esperar hasta el límite.
- Se aceptan las cookies del dominio padre del aula (`sessioncookiedomain`), por
  coincidencia de dominio; la tubería lleva el dominio de cada cookie.
- El resultado de la ventana va por un canal propio: lo que escriban pywebview o el motor ya
  no lo estropea. El título de la ventana enseña el servidor que se está viendo.

### Añadido
- Al terminar, `tiza` cierra la sesión del aula (`Moodle.cerrar`, `publicar.cerrar_aula`,
  `publicar.sesion_del_aula`): la cookie deja de valer. Vale con contraseña y con ventana,
  en `tiza sesion` y en `estructura`, `publicar`, `ordenar` y `autoprueba` directos.

## 0.20.0 — 2026-10-11

### Cambia
- La entrada al aula pasa a ser una ventana con la página de login del aula (Windows y
  macOS): el docente escribe la contraseña allí, tiza no la ve y solo recoge las cookies
  de sesión del servidor del aula. Sin ventana (Linux, sin WebView2, `--sin-ventana` o si
  falla), se pide la contraseña en la terminal como hasta ahora.
- `tiza.sesion.Presencia.pedir_password` se sustituye por `acreditar(url, usuario)`, que
  devuelve `publicar.Contrasena`, `publicar.Cookies` o `None`.
- Se retira `tiza-ventana` (la ventana de sesión con cursos y confirmaciones): esas
  preguntas siguen en la terminal.
- Los instaladores y `tiza actualizar` instalan el extra `ventana` en Windows y macOS
  (con caída a la instalación sin él).

### Añadido
- `--sin-ventana` en `tiza empezar` y `tiza sesion`.
- `publicar.autenticar_con_cookies` y `publicar.autenticar_con`.

## 0.19.1 — 2026-10-11

### Añadido
- Documentación de lanzamiento: `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`,
  plantillas de issue y `docs/proteccion-de-datos.md` (para coordinadores TIC y DPD).

### Corregido
- `primeros-pasos.md` menciona las actividades H5P; la versión de ruff coincide
  con la del CI.

## 0.19.0 — 2026-10-11

### Añadido
- `tiza ordenar <md>… --en pruebas|real` y `agente.ordenar`: dejan las
  actividades en ese orden dentro de su sección sin mover nada más.
- Cambiar `seccion:` en el `.md` y publicar **mueve** la actividad (mismo cmid,
  visibilidad, intentos y restricciones) en vez de duplicarla.
- La autoprueba comprueba ordenar y mover entre secciones.
- Protocolo del buzón 5.

### Corregido
- La finalización se lee del botón de opción marcado, no del primero.

## 0.18.0 — 2026-10-11

### Añadido
- Preguntas de emparejamiento en los cuestionarios.
- Imágenes locales dentro de las preguntas (con texto alternativo obligatorio).

## 0.17.0 — 2026-10-11

### Añadido
- Avisos de fórmulas y comprobación de que el aula las dibuja
  (`FORMULAS_NO_DIBUJADAS`); las fórmulas se rechazan en H5P (`FORMULA_EN_H5P`).

## 0.16.1 — 2026-10-10

### Añadido
- Fórmulas LaTeX en el contenido y ejemplo de unidad completa de seis piezas.

### Corregido
- Los iframes de Educaplay se publican (el dominio era un resto del renombrado).

## 0.16.0 — 2026-10-10

### Añadido
- Finalización de actividades y restricciones de acceso en el frontmatter
  (itinerario).

## 0.15.0 — 2026-10-10

### Añadido
- Publicar la misma carpeta en varios cursos reales, con confirmación por curso.

## 0.14.0 — 2026-10-10

### Añadido
- Calendario escolar (`calendario.toml`) con avisos de festivos y fines de semana.
- Fechas antes y después en la confirmación y `publicar --solo-fechas`.

## 0.13.0 — 2026-10-08

### Añadido
- Actividades H5P: generadas desde el `.md` (huecos, arrastrar palabras, marcar
  palabras y tarjetas) y paquetes `.h5p` subidos sin librerías ni JavaScript.
- La autoprueba cubre H5P.

## 0.12.0 — 2026-10-08

### Añadido
- La app de GitHub Copilot como agente de tiza (`tiza aislar` y `tiza revisar`).
- `SIN_SESION` avisa cuando el agente trabaja en un worktree.

### Corregido
- El instalador de uv ya no cierra la ventana de PowerShell; los instaladores
  no necesitan `git`.

## 0.11.0 — 2026-10-07

### Cambia
- Los cursos viven solo en el `tiza.toml` de cada carpeta; la configuración
  global guarda únicamente la URL del aula y el usuario.

## 0.10.1 — 2026-10-07

### Corregido
- La URL del aula funciona aunque redirija a la barra final por http.
- La ventana se instala desde GitHub y `tiza actualizar` la conserva.

## 0.10.0 — 2026-10-07

Primera versión pública: páginas, etiquetas, tareas y cuestionarios; sesión del
docente con buzón de ficheros; puerta de real; filtro de HTML en lista blanca;
`tiza aislar`.
