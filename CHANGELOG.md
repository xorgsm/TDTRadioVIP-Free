# Changelog — TDT & Radio VIP (Coder By X@R)

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/).

## [Sin publicar]

## [10.4.0]

### Added
- «Añadir lista pública de TV…» permite elegir también categoría, idioma o región (catálogo curado de iptv-org).

### Security
- La importación de listas M3U descarta los canales con direcciones no reproducibles (`file:`, `javascript:`, rutas UNC).

## [10.3.0]

### Added
- Navegación con teclado en la guía y estados con botón Reintentar en podcasts.

### Fixed
- Copias de seguridad: se validan las secciones antes de restaurar y se recuperan restauraciones interrumpidas.
- Grabación: lectura acotada del final del log de ffmpeg.
- Guía: límite de memoria al procesar XMLTV.

## [10.2.2] — 2026-12-11

Versión de mantenimiento sobre la 10.2.1.

### Security
- Grabación: ffmpeg sale ahora por un proxy local que rechaza el propio equipo y las direcciones de metadatos de la nube, así que una redirección o un segmento HLS ya no pueden llevarlo allí. Las URLs de tu propio equipo (por ejemplo un restreamer local) siguen grabando.

### Fixed
- Cierre de la app: los perfiles VPN se desconectan en paralelo, con un tope de 30 s en total; antes, con varios perfiles, la ventana podía quedarse bloqueada decenas de segundos al cerrar.

## [10.2.1] — 2026-12-10

Versión de mantenimiento: correcciones de una revisión de código.

### Fixed
- Reproductor: si fallaba una vez al recrear el motor de VLC, quedaba inutilizable hasta reiniciar la app; ahora se recupera en la siguiente reproducción.
- Reproducción: al cambiar de canal o parar con una grabación manual en curso, un reintento pendiente podía lanzar una reproducción anidada.

### Security
- Grabación: el nombre del canal ya no puede inyectar filtros de ffmpeg en la marca de agua.
- Diagnóstico de streams: ya no sondea el propio equipo ni direcciones de metadatos de la nube, ni sigue redirecciones hacia ellos.
- Las URLs de streams y logos se registran sin usuario, clave ni token.

## [10.2.0] — 2026-12-05

### Added
- Cuatro temas oscuros nuevos en Configuración > Apariencia > Tema: AMOLED, Medianoche, Grafito y Bosque. Texto con contraste WCAG AA en todos los temas.

### Fixed
- Reproducción y descargas: reintentos, arranque y cancelación más robustos.

## [10.1.1] — 2026-11-28

Versión de mantenimiento. Sin cambios en reproducción, listas ni formato de datos.

### Fixed
- Catálogo de TV y Radio: elegir «Orden original» tras ordenar por nombre o por favoritos devuelve las entradas al orden del feed en el momento; antes se quedaba el orden anterior hasta reconstruir el catálogo.

## [10.1.0] — 2026-11-23

Inicio, Mi lista y Grabaciones como secciones del raíl. Sin cambios en reproducción, listas ni formato de datos.

### Added
- Inicio «Ahora y después»: «Ahora en antena» muestra el programa actual, el siguiente y su progreso, y se actualiza al cargar la guía.
- Sección «Mi lista» con Favoritos, Historial y Personalizados (Historial ya no tiene botón propio en el raíl).
- Sección «Grabaciones» con Biblioteca, Programadas y Recurrentes; los accesos antiguos abren la sección en su pestaña.

## [10.0.0] — 2026-11-21

Rediseño de imagen y navegación (fases 1 a 3). Sin cambios en reproducción, listas ni formato de datos.

### Added
- Sección «Guía» en el raíl: parrilla multicanal del día con línea de «ahora», filtros (Todos, Favoritos, Cine, Deportes) y panel de detalle con Ver ahora y Avisarme.

### Changed
- Identidad visual nueva («Teleprograma»): tinta cálida, un color por sección y tipografía Barlow Condensed con Figtree.
- Navegación en raíl lateral de 208 px (iconos por debajo de 1000 px) con barra superior y búsqueda global (Ctrl+K); usable desde 860 × 580.
- «Ahora suena» pasa a un dock inferior a todo el ancho con progreso del programa y estado de calidad.
- El panel de vídeo se pliega mientras no se reproduce nada.

## [9.1.2] — 2026-11-18

### Fixed
- Las descargas y sus redirecciones se conectan a la dirección ya validada, sin volver a resolver el nombre (protección contra DNS rebinding).
- Firmas OpenPGP con longitudes largas y varios fallos de la VPN, torrents, descargas, grabación y VLC corregidos en la revisión cruzada de `core/`.

## [9.1.0] — 2026-11-06

### Added
- Filas compactas en las listas de canales, activables en Configuración > Apariencia.

### Fixed
- El punto de estado de un canal ya no tapa el final de los nombres largos.

## [9.0.0] — 2026-11-04

Rediseño completo de la interfaz. No cambia ninguna función ni el formato de
los datos guardados.

### Changed
- Nueva identidad visual: fondo oscuro neutro y un color fijo por sección.
- Tipografías Bricolage Grotesque y Figtree, que sustituyen a Playfair Display,
  Manrope e Inter.
- "Ahora suena" es un rótulo azul para TV, naranja para radio y coral si falla.
- El acento predeterminado pasa a magenta. Quien tenía el violeta anterior cambia
  solo; un acento elegido a mano se respeta.

### Added
- Favoritos e Historial explican qué hacer cuando están vacíos.
- Los botones estándar de los diálogos aparecen en español.

### Fixed
- Tema claro completo: filas, iconos y avisos ya siguen el tema.
- Vista de reposo: se adapta a la altura disponible sin cortar el texto.
- Configuración ya no se desborda en horizontal.

## [8.6.42] — 2026-11-02

### Changed
- Comprobación interna de destinos de red reorganizada para la nueva protección
  de descargas de la edición completa; sin cambios visibles en la edición Free.

## [8.6.41] — 2026-11-02

### Security
- Listas M3U y guía EPG: la URL configurada se respeta (también un proxy IPTV
  local), pero las redirecciones del servidor ya no pueden llevar la descarga al
  propio equipo ni a metadatos de nube.
- Instalador: ya no ejecuta como administrador desinstaladores antiguos
  registrados en HKCU.

### Fixed
- Radio: un archivo de contadores de fallos con un valor no numérico ya no
  provoca un error al fallar una emisora.

## [8.6.40] — 2026-10-30

### Added
- Vista de reposo del reproductor: sin nada en reproducción, el área de vídeo
  ofrece volver a la última emisión, buscar (Ctrl+K) y hasta cuatro recientes o
  favoritos, en lugar del rectángulo negro.

### Changed
- Categorías del catálogo de TV en español ("Sin categoría", "General · Público")
  y etiquetas [Geo-blocked] / [Not 24/7] traducidas en el subtítulo.
- En Inicio, la tarjeta de reproducción solo aparece mientras suena algo.

### Fixed
- A 860 × 580 ya no se cortan el título de la sección, el contador de canales,
  "Ahora suena" ni los nombres de canal (sin scroll horizontal).

## [8.6.39] — 2026-10-29

Incluye también los cambios de la 8.6.38.

### Changed
- Colores más vivos; menús y formularios en Manrope (8.6.38).

### Performance
- Menos RAM al arrancar: VLC ya no carga sus ~360 plugins al abrir la app.
- Ejecutable más pequeño (~273 MB): fuera del paquete componentes de Qt y VLC
  que la app no usa.
- La guía EPG se lee sin cargar el XML entero (pico al refrescarla de 266 a 70 MB).
- Logos guardados ya reducidos y como mucho 1024 en memoria en el catálogo.
- Los diálogos se destruyen al cerrarse en vez de quedarse en memoria.
- Búsqueda de catálogos con índice de nombres normalizados (8.6.38).

### Fixed
- Cancelar una grabación programada que ya estaba grabando detiene ffmpeg.
- Cambiar de perfil ya no mezcla los datos del perfil anterior con los del nuevo:
  se aplica al reiniciar, y el perfil en uso no se puede borrar ni renombrar.
- Entrar en el modo PiP y pulsar Ctrl+6 ya no provocan un error.
- La tecla M, el botón de silencio de la barra de tareas y Ctrl+D alternan de verdad.
- El temporizador de apagado ya no vuelve a reproducir por una reconexión pendiente.
- El logo de un canal anterior ya no sustituye al del canal actual.
- Exportar desde el editor M3U o editar un canal propio conserva el `tvg-id`, el
  logo y los enlaces de respaldo.

## [8.6.37] — 2026-10-27

### Fixed
- Si la ventana abierta se cierra de golpe justo cuando la abres otra vez, la app ya
  arranca en vez de quedarse sin ninguna ventana.
- Abrir la app dos veces seguidas muy rápido ya no deja dos ventanas, y el aviso a la ventana abierta no se pierde durante el arranque.
- Favoritos e historial dañados se apartan como `.corrupt` en vez de perderse.
- Los fallos al guardar en segundo plano quedan registrados en el log.

## [8.6.36] — 2026-10-21

### Added
- **La app no se abre dos veces**: una segunda apertura trae al frente la ventana ya abierta.
- **«Añadir lista pública de TV…»** sin pegar URLs (Gestión de contenido y Ctrl+K).

### Fixed
- La caché de la lista de TV ya no se da por caducada justo después de renovarla.

## [8.6.35] — 2026-10-21

Reúne los cambios de las versiones 8.6.25 a 8.6.35 de la edición completa que
afectan a la edición Free. Desde esta versión, el código de este repo se monta
automáticamente a partir del código principal (todo menos lo exclusivo de la
edición con licencia), así que vuelve a estar al día.

### Changed
- **Nuevo aspecto minimalista oscuro**: fondos grafito, acento índigo por defecto
  (el dorado sigue en Configuración > Apariencia), paneles más amplios.
- Estructura reorganizada: `ui/dialogs/` y `ui/style/` son paquetes, y la ventana
  principal se reparte en controladores más pequeños.

### Added
- **La app no se abre dos veces**: una segunda apertura trae al frente la ventana ya abierta.
- **«Añadir lista pública de TV…»** sin pegar URLs (Gestión de contenido y Ctrl+K).

### Performance
- Con listas grandes (500+ canales): guardado del estado de los streams, combinación de
  catálogos y diagnóstico por lotes fuera del hilo de la interfaz; radio sin recargas
  duplicadas; multivista ligera; la guía EPG solo guarda los canales que usa la lista.

### Security
- Actualizaciones con manifiesto firmado; podcasts, listas y logos validan destino y
  redirecciones; el reproductor solo abre emisiones de red y rutas locales.

## [8.6.24] — 2026-09-30

Reúne los arreglos de las versiones 8.6.22 a 8.6.24 de la edición completa
que afectan a la edición Free.

### Fixed
- **"Buscar actualizaciones" decía "Ya tienes la versión más reciente"
  aunque no se pudiera comprobar** (`core/updater.py`,
  `ui/update_check_controller.py`): sin conexión, con el servidor caído o
  con un manifiesto inválido salía el mismo aviso que cuando la app estaba
  al día. Ahora distingue "al día" de "no se pudo comprobar".
- **Lo puesto desde Favoritos o con la búsqueda Ctrl+K salía sin guía EPG
  y sin fuentes de respaldo** (`core/favorites.py`,
  `ui/playback_controller.py`, `ui/channel_menu_controller.py`,
  `ui/command_palette.py`): los favoritos guardan ahora también el
  identificador de la guía y los respaldos. Los favoritos antiguos se
  completan la próxima vez que se reproduce ese canal.

## [8.6.21] — 2026-09-29

Reúne los arreglos de las versiones 8.6.17 a 8.6.21 de la edición completa
que afectan a la edición Free.

### Fixed
- **Un fallo en un paso del cierre de la app se saltaba el resto del
  cierre** (`ui/main_window.py`): por ejemplo, un fallo de VLC al parar
  dejaba sin liberar el reproductor. Ahora cada paso se ejecuta por
  separado y un fallo queda en el log.
- **Un canal puesto tras otro caído no se reintentaba, y la cola perdía
  las URLs de respaldo** (`ui/playback_controller.py`,
  `ui/queue_controller.py`).
- **Siguiente/anterior y el auto-salto elegían el canal equivocado tras
  ordenar o buscar** en las listas de TV y radio
  (`ui/playback_controller.py`).
- **Los logos no se cargaban en listas cortas ni en la vista en
  cuadrícula** (`ui/channel_lists_controller.py`).
- **Lo reproducido desde el historial salía sin logo, sin guía EPG y sin
  fuentes de respaldo** (`core/history.py` y los accesos desde Historial,
  "Recientes" y "reanudar al abrir"). Las entradas antiguas se completan
  la próxima vez que se reproduce el canal.

### Tests
- Cobertura nueva del cierre de la ventana, de la cola, de
  `ui/channel_lists_controller.py` y de la reproducción desde el
  historial. 354 → 438 tests.

## [8.6.16] — 2026-09-25

### Fixed
- **Importar una lista M3U perdía o estropeaba los acentos**
  (`core/channels.py`, `ui/library_controller.py`): una lista guardada en
  "ANSI" de Windows perdía las letras acentuadas ("Canción" → "Cancin"),
  y una lista UTF-8 de un servidor que no indicaba la codificación salía
  con caracteres raros ("CanciÃ³n"). Ahora se detecta la codificación
  (UTF-8 con o sin BOM, o Windows-1252).
- **Una lista M3U con BOM y sin cabecera `#EXTM3U` perdía su primer
  canal** (`core/channels.py`).

### Tests
- Cobertura nueva de `ui/library_controller.py` y de las codificaciones
  de listas M3U. 334 → 354 tests.

## [8.6.15] — 2026-09-25

### Fixed
- **Cambiar de canal o pulsar "parar" cortaba una grabación programada
  en curso** (`ui/playback_controller.py`): ahora solo se para la
  grabación manual; la programada (desde la guía EPG o una regla
  recurrente) sigue hasta su hora de fin, y se puede cortar a mano con
  el botón de grabar.

### Tests
- Primera cobertura de la interfaz: `ui/tray_controller.py` (grabaciones
  programadas y avisos EPG) y la lógica de `ui/playback_controller.py`.
- 298 → 334 tests.

## [8.6.14] — 2026-09-25

### Fixed
- **Cambiar la URL de la guía EPG no surtía efecto durante horas**
  (`core/epg.py`): la caché de la guía (6 h) no recordaba de qué URL
  venía. Ahora solo se reutiliza para la misma URL.
- **Una sola entrada dañada en la lista de canales personalizados podía
  hacer perderla entera** (`core/channels.py`): ahora solo se descartan
  las entradas dañadas. Lo mismo para la caché de la lista pública, los
  canales ocultos y el contador de fallos por canal.
- **Borrar o desactivar una grabación recurrente no cancelaba la de hoy
  si ya estaba programada** (`core/recurring_recordings.py`).
- **Archivos de grabaciones programadas o avisos EPG dañados bloqueaban
  todas las grabaciones o avisos** (`core/recording_schedule.py`,
  `core/epg_reminders.py`): las entradas con datos de tipo incorrecto
  ahora se descartan al cargar.
- **Un fallo al parar VLC durante el cierre podía dejar la app colgada
  al salir** (`player/vlc_player.py`): cada paso del cierre se intenta
  ahora por separado, y los eventos de libVLC se desenganchan antes.

Las versiones 8.6.8–8.6.13 de la edición completa no se publicaron por
separado para la edición Free; sus arreglos aplicables se incluyen aquí.

### Tests
- Cobertura nueva de EPG, avisos, grabaciones programadas y
  recurrentes, canales y reproductor VLC (con libVLC simulado).
- 176 → 298 tests.

## [8.6.7] — 2026-09-23

### Chore
- Bump de versión a 8.6.7 para mantener el número alineado con la edición
  completa (el fix de ACL en la carpeta compartida de OpenVPN de esta
  versión no aplica: la edición Free no incluye VPN).

## [8.6.6] — 2026-09-22

### Tests
- Primera cobertura de `core/recorder.py` (grabación de streams con
  ffmpeg), antes en 0% -- ahora 91%.

## [7.6.5.3] — 2026-09-12

### Added
- **Comprobación automática de actualizaciones al iniciar**
  (`core/updater.check_for_update_if_due`, `ui/main_window.py`): además de
  la comprobación manual (Ayuda → Buscar actualizaciones), la app mira en
  segundo plano si hay una versión nueva al arrancar, como mucho una vez
  al día. Si la hay, avisa con un aviso flotante no bloqueante con un
  botón «Ver» -- pulsarlo abre el mismo diálogo de siempre (descarga
  verificada por SHA-256 y confirmación antes de ejecutar el instalador).
  La app nunca descarga ni instala nada sin que el usuario lo pida
  explícitamente. Puede desactivarse en Ajustes → Mantenimiento
  automático → «Buscar actualizaciones automáticamente al iniciar».

## [7.6.5.2] — 2026-09-07

### Fixed
- El recorte de la guía EPG a los canales del usuario (7.6.5.1) rompía si
  algún canal no tenía `tvg_id`; ahora es tolerante a canales sin ese dato.

### Performance
- El diagnóstico automático de salud de streams al arrancar pasa de 12 a 3
  comprobaciones simultáneas y espera 8 segundos tras cargar el catálogo,
  para no competir por CPU con la carga inicial y la descarga de la guía
  EPG. El diagnóstico manual ("Comprobar catálogo ahora") sigue igual de
  rápido.

## [7.6.5.1] — 2026-09-07

### Performance
- La guía EPG descargada (miles de canales de la fuente pública, aunque el
  usuario solo tenga unos pocos) se recorta en memoria a los canales que
  existen en la lista del usuario, en vez de mantener la guía nacional
  completa residente mientras la app está abierta.

## [7.6.5.0] — 2026-09-05

### Performance
- Las copias automáticas se ejecutan en segundo plano sin bloquear la ventana.
- Los cambios de reproducción y favoritos solo notifican las filas cuyo
  estado ha cambiado, incluso con catálogos grandes.
- Los logos se leen y decodifican fuera del hilo de interfaz y las tarjetas
  de Inicio se reciclan al actualizar sus datos.

### Changed
- Inicio prioriza volver a escuchar la última emisión y ordena el estado de
  emisiones antes del diagnóstico técnico.
- Las tarjetas de Inicio tienen foco visible, nombre accesible y activación
  con Enter o Espacio.

## [7.6.4.1] — 2026-09-05

### Added
- Mensaje de cariño a Hugo Moreno en el diálogo "Acerca de".

### Changed
- Bump de versión a 7.6.4.1 para que el comprobador de actualizaciones
  detecte esta versión como más nueva que la 7.6.4.0 ya publicada.

## [7.6.4.0] — 2026-09-05

### Changed
- Bump de versión a 7.6.4.0 (README y changelog quedaron desactualizados en
  el commit anterior que solo tocó `core/config.py`; se corrige aquí).

## [7.6.3.1] — 2026-09-04

### Changed
- Los catálogos grandes de TV y radio usan `QAbstractListModel` con
  `QListView`, reduciendo los objetos Qt y el trabajo de repintado por canal.
- El filtrado y la ordenación se realizan en el modelo, manteniendo la
  reproducción, favoritos, EPG, salud y carga diferida de logos.

## [7.6.2.2] — 2026-09-03

### Changed
- Cuando la guía EPG termina de descargarse ya no repuebla la lista de TV
  entera para refrescar el "Ahora: ..." de cada fila -- solo actualiza ese
  texto en las filas ya existentes. Repoblar recreaba todas las filas, las
  reordenaba y volvía a encolar el logo de cada canal, justo detrás del
  poblado inicial (canales, radio y EPG se cargan casi a la vez al
  arrancar); con catálogos de 500 canales o más esa reconstrucción
  duplicada era la que se notaba como "se pone lento y se bloquea" al
  cargar.

## [7.5.7] — 2026-08-22

### Added
- Estado de salud de streams persistente por perfil
  (`core/stream_health_store.py`): el diagnóstico clasifica cada stream como
  estable, lento, caído o restringido, y la lista muestra un indicador de
  color junto al canal sin volver a comprobarlo. Incluido en las copias de
  seguridad.
- Filtro por estado de stream en TV y Radio: nuevo desplegable junto al de
  categoría (Todos · Estables · Con incidencias · Sin diagnosticar) que
  filtra con los resultados ya guardados del diagnóstico — instantáneo, sin
  red.
- Exportación M3U editable (Archivo > Exportar lista M3U…): tabla de vista
  previa antes de guardar, con opción de desmarcar, quitar o editar nombre,
  URL y categoría de cada entrada sin tocar la biblioteca de la app.
- Biblioteca de grabaciones (Archivo > Biblioteca de grabaciones…): lista
  las grabaciones `.mp4` de TV y `.mka` de radio (recientes primero), abre
  con doble clic, abre su carpeta y borra en lote con confirmación,
  limpiando también el `.log` auxiliar de ffmpeg.

### Changed
- Rendimiento de logos: se eliminó el límite que impedía cargarlos en
  listas grandes; el cargador mantiene una cola con un máximo de ocho
  descargas simultáneas y cada logo repinta solo su fila visible.
- El filtro de problemas del diagnóstico y la limpieza de resultados
  problemáticos actúan también sobre canales lentos y restringidos.
- Al recargar canales o emisoras se reaplica el filtro activo (búsqueda,
  categoría y estado) en vez de mostrar todas las filas.

## [7.5.6] — 2026-08-21

- Búsqueda universal mejorada mediante `Ctrl+K`.
- Búsqueda por nombre, categoría, etiquetas, país y TVG ID.
- Orden por relevancia con contexto de favoritos e historial reciente.
- Resultados recientes disponibles aunque ya no aparezcan en el catálogo actual.
- Mensaje orientativo cuando una consulta no produce resultados.
- Tarjeta «Reproduciendo ahora» en la portada, sincronizada con pausa y reanudación.
- Ventana flotante convertida en mini reproductor más compacto y despejado.
- Corregido el contraste del panel de canales y las celdas vacías de la guía EPG.
- Nuevo diagnóstico concurrente y cancelable de canales y emisoras.
- Informe de estado HTTP, latencia, redirecciones y tipo de contenido, con filtro de problemas.
- Diagnóstico ampliado con resumen TV/radio, ordenación y exportación CSV segura.

## [7.5.5] — 2026-08-21

- Mejoras internas de seguridad y robustez.

Este archivo se empieza a mantener a partir de la versión 7.2.0 — no hay
trazabilidad fiable de versiones anteriores más allá de lo que ya vive en
el propio código (comentarios de cabecera, `final-residual-fix-report.md`),
así que no se reconstruye aquí para no inventar fechas ni alcance.

## [7.5.4.1] — 2026-08-21

### Added
- Grabación de emisoras de radio: el botón de grabar (compartido con TV)
  ya funciona también mientras suena una emisora. Antes reventaba nada
  más arrancar porque `Recorder.start()` intentaba montar la marca de agua
  de vídeo (`drawtext` + `libx264`) sobre un stream que no tiene ninguna
  pista de vídeo (`core/recorder.py`). Ahora `start()` recibe el tipo
  (`kind="tv"`/`"radio"`) desde `ui/playback_controller.py`; para radio se
  salta el pipeline de vídeo entero (`-vn -c:a copy`, sin marca de agua) y
  el archivo se guarda como `.mka` en vez de `.mp4` — Matroska admite
  copiar el códec de audio que traiga el stream (MP3, AAC, Opus...) sin
  arriesgarse a un contenedor que lo rechace.

## [7.5.4] — 2026-08-21

## [7.5.3] — 2026-08-20

## [7.5.2] — 2026-08-20

## [7.5.1] — 2026-08-20

## [7.5.0] — 2026-08-20

## [7.4.0] — 2026-08-17

### Changed
- Se corrigió de paso una inconsistencia preexistente: el título de
  "Inicio" e "Historial" usaba un verde/violeta ligeramente distinto al de
  su icono y su color de sección; ahora coinciden en toda la interfaz.

### Fixed
- Ampliada la cobertura de pruebas de `core/config.py` (sistema de
  perfiles, localización de ffmpeg/icono empaquetados) y `core/downloader.py`
  (incluida la clase `SearchWorker`, sin cubrir hasta ahora).

## [7.3.0] — 2026-08-15

## [7.2.0] — 2026-08-15

### Added
- `pytest-cov` para medir cobertura real en vez de estimarla a ojo
  (`pytest --cov=core --cov=ui --cov=player --cov-report=term-missing`).
- Integración continua en GitHub Actions para el repo público
  (`tdt_7.2.0_free`): pytest + ruff en cada push/PR a `main`.
- `ruff` como linter del proyecto (`ruff.toml`), reglas conservadoras
  (pyflakes + pycodestyle, sin reordenar imports).
- Sistema de perfiles de usuario (favoritos/historial/canales propios
  independientes por persona en el mismo PC).

### Fixed
- `core/epg_reminders.check_due()` no persistía en disco la limpieza de
  avisos con hora corrupta o ya caducados hace tiempo, salvo que OTRO
  aviso distinto disparara en esa misma llamada — se quedaban
  reapareciendo indefinidamente. Encontrado escribiendo los tests nuevos
  de este módulo, corregido en el propio código.
- `#muteButton` seguía con un color de icono hardcodeado en vez de usar
  el sistema `uiVariant` ya adoptado por el resto de controles con estado.

### Changed
