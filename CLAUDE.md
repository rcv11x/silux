# Silux — contexto del proyecto

Perfilador de hardware para Linux en Python + PySide6: lo que en Windows hacen
**CPU-Z, GPU-Z y HWMonitor**, en un solo programa nativo. Identificación del
hardware y monitorización de sensores.

**Lo que este programa no es: un administrador de tareas.** Los procesos son
software, no hardware, y Linux ya tiene buenos monitores de procesos.
Tampoco el uso de la gráfica ni de nada por programa (DRM `fdinfo` incluido),
aunque se lea sin permisos.

Este archivo es corto a propósito: se carga en cada sesión. El detalle vive en
`docs/` (índice al final). Antes de tocar una zona, se lee lo suyo en
[docs/pendientes.md](docs/pendientes.md). Si existe `../silux-notas`, lee su
`README.md`.

## Cómo se ejecuta

```bash
python3 -m silux.ui.app                 # interfaz
python3 -m silux.cli                    # volcado en terminal
python3 -m silux.cli --json             # API para otros programas
python3 -m silux.cli --sensors          # el árbol de sensores
python3 -m silux.cli --report FICHERO   # el informe completo, de las páginas (--short, el corto)
python3 tools/gen_cpu_db.py            # regenerar la base de datos de CPUs (libcpuid, kernel, amd.com, cpuid)
python3 tools/gen_referencias_cpu.py --libcpuid DIR  # las 411 CPU de referencia de sus volcados
python3 tools/gen_memory_limits.py --intel-desde DIR  # el máximo de memoria por modelo
python3 tools/gen_smart_units.py       # las unidades de cada contador SMART, de smartmontools
python3 tools/gen_jep106.py            # los fabricantes de memoria (JEP106), de OpenOCD
python3 tools/gen_intel_gpus.py        # el nombre comercial de cada gráfica de Intel, de Mesa
python3 tools/gen_amdgpu_ids.py        # el de cada gráfica de AMD por su revisión, de libdrm
python3 tools/gen_lang.py --write      # poner al día los archivos de idioma
python3 tools/measure_cpu_reference.py --write  # el equipo de referencia de la prueba de procesador (= 1000), con el PC quieto
python3 tools/add_cpu_result.py INFORMES  # la Estándar de esos informes, a la tabla de «Comparación» (--write)
python3 tools/install_desktop.py       # entrada de menú: «Silux (desarrollo)»
python3 tools/volcar_gpu.py            # lo que publica el kernel de cada gráfica
python3 tools/volcar_equipo.py NOMBRE  # este equipo, anonimizado, a tests/fixtures/equipos/
python3 tools/montar_equipo.py NOMBRE ORDEN…  # ejecutar algo con un volcado montado, como los tests
python3 tools/importar_informe.py INFORME NOMBRE  # el anexo del informe de alguien, a volcado
python3 tools/update_screen_references.py  # rehacer lo que enseña cada volcado (y revisar el diff)
python3 tools/comprobar_privacidad.py  # antes de publicar nada
python3 tools/dump_fingerprint.py --save     # el JSON y el informe de cada volcado, antes de un cambio
python3 tools/dump_fingerprint.py --compare  # y después: tienen que salir idénticos
python3 tools/medir_consumo.py         # lo que gasta, contra sus objetivos (regla 7)
python3 tools/capturas_readme.py       # las de capturas/, al publicar si cambia lo que enseñan; siempre en reposo
python3 tools/build_appimage.py --container   # el AppImage que se reparte
python3 tools/probar_en_minimo.py --container # la suite en el Python del suelo
python3 tools/agitar_ventana.py --ventanas 6  # cierres de Qt con la ventana cambiando de forma
python3 tools/probar_actualizador.py VIEJO NUEVO  # el actualizador contra un GitHub falso
uv sync --extra gui                    # el entorno de desarrollo: pytest y PySide6
uv pip install ./native/silux_bench    # el módulo nativo de las pruebas de memoria y de disco (pide Rust); después de cada uv sync, que lo quita: sin él la suite se salta sus tests
(cd native/silux_bench && cargo test --release && cargo clippy --all-targets --features python -- -D warnings)
QT_QPA_PLATFORM=offscreen uv run pytest -n 4 -m "not a_solas"  # la suite, en paralelo (-n 4 o -n auto: abajo)
QT_QPA_PLATFORM=offscreen uv run pytest -m a_solas  # los que miden, solos
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -t .  # sin instalar nada
```

En paralelo, el tiempo es el trabajo total de la suite, no el del test más
largo. **Una sola suite a la vez**: cada proceso carga Qt, y con dos
suites a la vez el equipo de la oficina (16 GB) se quedó congelado. Con
`-n 4` como mucho si otro chat puede estar pasando tests; con `-n auto`
solo si el autor dice que ese día trabaja uno solo en el equipo. Nada de
agentes en paralelo ni de un contenedor con la suite mientras tanto.

**El resultado de los tests no pasa por una tubería sin `set -o
pipefail`**, y ningún `git commit` va en la misma orden que los tests:
detrás de un `tail`, el código de salida es el del `tail`, y un commit salió
con un test fallando. Primero los tests, mirando su código; el commit,
después y aparte.

Las dos pasadas son las del CI: los tests que comparan medidas de
rendimiento van solos (`tests/conftest.py`). Cuántos son lo dice la suite al
terminar; no se apunta aquí a mano. Si sale bastante menos que en la
última ejecución, falta algo por recoger. Corren en una carpeta temporal propia
(`tests/__init__.py`): no tocan la configuración ni el historial de quien los
ejecuta.

**El suelo es Python 3.10** y aquí se desarrolla en 3.14: que pase aquí no dice
que pase en el mínimo, y lo que rompe el suelo no se ve leyendo el código. El
AppImage normal lleva 3.14 y PySide6 6.12; el compat, 3.10 y PySide6 6.9,
los dos Python de python-build-standalone. El CI pasa la suite con esas dos
parejas; las de anchura, solo con la normal, partida en dos
(`tests/reparto.py`). **El AppImage se construye siempre con `--container`**:
sin él se lleva la glibc y el juego de instrucciones de quien lo compila. Por
qué, los dos techos de PySide6 y las dos guardas del procesador:
[docs/empaquetado.md](docs/empaquetado.md).

Un volcado se monta con `tools/montar_equipo.py`, no apuntando
`SILUX_SYSROOT` a su carpeta: git no guarda las carpetas vacías, y cuentan.

Capturas sin pantalla, siempre en `"$(xdg-user-dir PICTURES)/silux-test/"` y
nunca dentro del repositorio. **Nunca se captura la ventana activa ni la
pantalla a ciegas**: solo la ventana de Silux, buscada por su título o su
identificador; la ventana activa puede ser cualquier otra. Lo que se fuerza por la línea de órdenes —tema,
densidad, letra, acento, tamaño— vale solo para esa ejecución y no se guarda en
`settings.json`.

Dentro de `silux-test/`, una carpeta por versión, la que está en curso, y
dentro una por tema: `2026.12.7/<tema>/antes/` y `…/despues/` cuando se
compara. Al publicar una versión, las capturas de dos versiones atrás van
comprimidas a `silux-test/archivo/<versión>.tar.zst`, comprobado el archivo
contra las carpetas antes de quitarlas. Toda captura va con `--anonymous`,
sea para quien sea, también las de este equipo; lo que se publica (el
repositorio, el README, las notas de una versión, las redes), además, en
WebP con la marca en su XMP. El antes y el después de un cambio salen
de commits limpios, cada uno en su `git worktree`: el antes, del commit
padre; el después, del commit del cambio; con el mismo tema, letra y
tamaño, y sin «+» en el build del pie.

```bash
mkdir -p "$(xdg-user-dir PICTURES)/silux-test"
QT_QPA_PLATFORM=offscreen python3 -m silux.ui.app \
  --screenshot "$(xdg-user-dir PICTURES)/silux-test/sensores.png" \
  --page Sensores --dark --compact --size 900x680
```

Una sección que este equipo no tiene —Batería en un sobremesa— sale con código
2 en vez de guardar otra página.

Acepta además `--font-scale`, `--accent`, `--anonymous` y `--samples N` (con
`--interval 1`, `--samples 65` captura tras un minuto de gráficas).

## Los principios

Con tanto hardware distinto (sobremesas y portátiles, dedicadas e
integradas, procesadores de todas las épocas), lo primero es que **un
arreglo nunca rompa otro equipo**. Todo lo demás de este archivo sale de
aquí; el porqué, en [docs/convenciones.md](docs/convenciones.md).

1. **Dato real o nada.** Lo que no se mide no sale; lo que se calcula o se
   deduce lo dice. Ante la duda, no se enseña: un dato que falta se explica
   (regla 5), uno falso hace dudar de todos los demás.
2. **Reglas generales, no parches por modelo.** Una lista de modelos solo
   si sale de una fuente de verdad (el kernel, Mesa, `pci.ids`, la ficha
   del fabricante), citada en el código con su versión.
3. **Ningún arreglo rompe otro equipo.** La suite entera contra todos los
   volcados antes de cada commit. Cada referencia de
   `tests/fixtures/screens/` que cambie se explica en el commit, volcado por
   volcado: qué cambia y por qué. Un cambio que no se esperaba es una
   parada: se entiende antes de seguir, nunca se acepta rehaciendo las
   referencias.
4. **Lo no probado con hardware real se dice** («supuesto» en las notas,
   «experimental» en el CHANGELOG), y el código elige lo conservador.
5. **Cada arreglo, con su test, su volcado y sus capturas:** el test, visto
   fallar sin el arreglo; el caso, en un volcado; las capturas de antes y
   después, de commits limpios (arriba).
6. **Lo que depende del tiempo se prueba con series.** Picos, mínimos,
   máximos, medias y avisos, con una serie grabada o con fotos separadas un
   intervalo (`tests/interval.py`), nunca con una foto fija.
7. **Una sola función decide cada cosa** (regla 1), y la ventana, el
   informe y la terminal dicen lo mismo porque salen de ella.
8. **Silux no molesta al equipo:** no despierta hardware dormido (antes de
   leer se mira `power/runtime_status`, también en hwmon), no carga el
   sistema (regla 7) y no pide permisos si ningún dato de la página los
   necesita.
9. **Privacidad primero:** nada que identifique a alguien sale de su equipo
   (abajo, «Un dato de la persona», y `tools/comprobar_privacidad.py`).
10. **Orden:** un cambio por commit. Lo grande (una página, un proveedor,
    otra arquitectura) se propone antes; lo que toca el ayudante o el
    código de Rust, siempre.

## Las reglas que sostienen el diseño

No son preferencias de estilo: cada una viene de un problema concreto.

1. **El modelo guarda números, no texto.** `freq_hz: int`, nunca `"2.90 GHz"`.
   Todo el formateo vive en `silux/render.py` y ocurre al pintar. Vale igual
   para cualquier decisión: si ya hay una función que decide algo, no se
   reimplementa al lado.
2. **`Snapshot` es inmutable.** Los proveedores escriben en un `Draft` mutable
   y este se congela; la interfaz compara fotos y repinta lo que cambió.
3. **`cpu.types` es una lista.** Un Intel híbrido tiene núcleos P y E con
   cachés y frecuencias distintas.
4. **Nada se lee en el hilo de la interfaz.** `ui/sampler.py` es un QThread;
   ahí se fija la afinidad para CPUID y ahí se abre el diálogo de polkit.
5. **Cuando falta un dato se explica.** Un `Note` con su motivo en vez de
   esconder la sección; cada página enseña solo sus notas. Y lo que no existe
   en este hardware no se pinta con guion: se esconde y se nombra al pie. Lo
   que falta por permisos lleva candado, que es otro estado: tiene arreglo.
   Un fallo de nuestro código no se explica como algo que el equipo no
   tiene: es un error, y el informe lleva su traza (`silux/failures.py`).
6. **Los widgets que se refrescan a menudo reutilizan.** `ChipRow` y `Table`
   reescriben el texto de lo que ya existe; hay tests que lo vigilan.
7. **Presupuesto: 300 MB de memoria, y de CPU, en el equipo de referencia
   ([docs/rendimiento.md](docs/rendimiento.md)) y para la
   página que más gasta, 7 % de un núcleo a la vista sin movimiento fluido,
   9 % con él y 5,5 % escondida.** Ronda los 160 MB y 5,7 / 7,2 / 4,5 %. Lo
   comprueba `tools/medir_consumo.py`, que sale con 1 si algo se pasa; las
   tablas, cómo se mide y qué se arregló, en
   [docs/rendimiento.md](docs/rendimiento.md). Lo que no se ve no se pinta:
   la foto entera va a la página abierta y las demás guardan su historia
   (`record`). La salida conocida si la memoria se acerca es construir las
   páginas al visitarlas.
8. **Lo que cueste memoria de forma permanente, en otro proceso.** OpenGL,
   Vulkan y OpenCL se preguntan en un hijo (`gpuapi.query()`), que muere
   al contestar; un driver que revienta solo se lleva al hijo.
9. **La interfaz responde al momento.** Lo que cambia (permisos, un disco
   que se conecta, un dato que aparece o desaparece) se ve en la página
   abierta sin salir y volver. Toda acción que el usuario hace desde una
   página tiene su efecto visible en esa misma página. Lo comprueba
   `tests/test_al_momento.py`: una página abierta con una foto que recibe
   otra queda igual que montada directamente con la segunda.
10. **Cada dato va en la página de su pieza, e Inicio solo resume con un
    enlace.** Las ranuras de memoria libres, en Memoria; las PCIe y M.2, en
    Placa base (las M.2 libres, recordadas en Almacenamiento), con una línea
    en Inicio. «Sin driver», la huella, la cámara de infrarrojos y
    Thunderbolt o USB4, en Dispositivos. El firmware que falta, en la página
    de la pieza, con un resumen en Sistema; los fallos del kernel, en
    Sistema; la salud de los discos, en Almacenamiento. **Ninguna página
    nueva sin proponerla antes al autor.**
11. **Un solo sistema de tamaños.** La letra, el alto de botones,
    desplegables y casillas, los márgenes y los huecos salen de
    `theme.METRICS` y de la hoja de estilos: ninguna página tiene tamaños
    propios ni una cifra puesta a mano. Todo crece con la letra que se elige
    en Ajustes, los controles y sus altos también, y nada se corta ni se
    solapa. Los botones son `widgets.Button` (parte su texto en líneas si no
    cabe) y los desplegables `widgets.ElidingComboBox`, los mismos en todas
    las páginas. Lo vigilan `tests/test_control_size.py` y
    `TestEveryFontAt720` (`tests/test_anchura.py`): todas las páginas de todos
    los volcados caben a 720 px con cada letra.

El porqué largo de cada una y el resto de la arquitectura:
[docs/arquitectura.md](docs/arquitectura.md).

### El ciclo de cada informe de un tester (regla de oro)

Cada informe que manda alguien pasa por estos cinco pasos, siempre:

1. **Revisarlo a fondo**: cada página, comparada con su volcado si ya
   existe, y el equipo identificado por su anexo, no por el nombre del
   archivo. La revisión va a las notas privadas, junto al informe tal
   cual llegó: qué falla,
   qué se arregla, qué no y por qué, y qué pedirle al tester.
2. **Convertirlo en volcado** (por procesador, nunca con el nombre del
   tester) o poner al día el que ya hay, para que entre en la suite: así
   ningún arreglo futuro lo rompe sin que salte un test.
3. **Arreglar en la rama en curso todo lo que sea de Silux**: cada fallo
   con su test hecho con los datos del informe, visto fallar antes, y sin
   romper ningún otro volcado (la suite entera en verde).
4. **Lo aprendido que vale para otros equipos** (un sensor que miente, un
   campo del firmware poco fiable, una regla nueva), aquí abajo o a las
   lecciones, para no repetir el error.
5. **Solo queda sin arreglar** lo que necesita más datos del tester
   (apuntado con qué pedirle) o lo que toca el ayudante o el módulo de Rust
   (solo propuesta).

### Lo que enseñaron los informes de la gente

Cada una salió de un fallo en un equipo que no era el nuestro. Valen para el
código nuevo:

- **Lo que funciona con nuestros volcados no está probado.** Lo que lee o
  tapa el equipo se prueba también con lo de la gente montado encima
  (`tests/test_annex_on_other_machines.py`). Nuestros volcados ya llevan los
  sustitutos: volcarlos otra vez es el caso de quien tiene esos valores.
- **Un dato de la persona** (el nombre del equipo, el usuario) se busca y se
  tapa como palabra entera, nunca dentro de rutas, drivers, modelos ni
  marcas. Un nombre que es de todos (la marca, la familia, la distribución,
  un driver, uno corto) no se busca. Lo que pone el anonimizado nunca es un
  dato. Se busca en el texto ya leído, nunca en su JSON escrito: ahí un
  salto de línea es «\n» y lo que empieza la línea siguiente ya no es una
  palabra.
- **El tipo de un disco no sale solo de `rotational`**: el kernel lo pone a 1
  en un disco virtual y en casi todo lo que va por USB.
- **La identidad de una pieza necesita su modelo**, no solo la familia; lo que
  declara un hipervisor no se busca en la tabla.
- **Una unidad o un formato del fabricante sale de su fuente** (drivedb.h de
  smartmontools, NVML tal cual), no se supone; y un dato que no cuadra con
  otro (escrito menos que ocupado) no se enseña.
- **Un aviso dice lo que se sabe**: no culpa a un módulo si la causa puede ser
  la BIOS. Y «no lo tiene» no es «no lo sé»: lo primero se dice.
- **Lo que Silux lanza lleva `system_env.system_environment()`**; solo su
  propio Python se queda con el entorno del AppImage.
- **Lo que se usa del sistema va en `system_deps.py`**, con el paquete que lo
  trae en Debian, Ubuntu, Fedora, Arch y Gentoo, preguntado a su gestor de
  paquetes; si falta, Diagnóstico lo dice. `docs/dependencias.md` dice lo mismo
  (`tests/test_system_deps.py`). Un programa se busca también en `/usr/sbin`:
  el `PATH` de Debian no lo lleva.
- **Lo que vigila `os` o `io` se prueba en Python 3.10** (el compat): su
  `pathlib` guarda sus propias copias desde que se importa.
- **Ninguna resta de contadores sin ventana válida.** Todo lo que divide la
  diferencia de dos lecturas por el tiempo pasa por `providers/counters.py`:
  una ventana de menos de la mitad del intervalo, o un contador que va hacia
  atrás, no da dato, y esa lectura es la nueva base
  (`tests/test_counter_windows.py`). Las fotos de un test van separadas un
  intervalo de reloj falso (`tests/interval.py`), como en el muestreador.
- **Lo imposible se descarta solo**: un voltaje que no cuadra tira el voltaje,
  no la velocidad bien leída que venía al lado. Lo que sale de restar un
  contador también: un vatio negativo o por encima de lo que da la pieza no
  entra en la gráfica, ni en el máximo, ni en la media, y el informe dice sus
  números. Es la red, detrás de la ventana válida, no el arreglo.
- **Si el driver no da una medida, su sitio no se rellena con otra cifra**:
  ni con un límite, ni con lo de otra pieza. La medida sale sin dato y con
  su nota, y el informe dice qué contestó cada llamada. La misma medida por
  otra vía del driver (la media de un segundo donde no está la instantánea)
  vale. Otra cifra que el driver publique al lado (un búfer de muestras, una
  estimación) **sale con su propio nombre**: en su fila y en su campo,
  diciendo qué es y de cuándo, nunca con el nombre de la medida ni en sus
  gráficas. Y **un dato solo aparece con su propio nombre**: lo que sale de
  otra fuente (el voltaje nominal del SPD, la resolución preferida del EDID)
  lo dice en el propio campo, no solo al pie, y en `--json` va en un campo
  que se llama como lo que es.
- **El color de una temperatura sale solo de los límites que declara la
  pieza** (`silux/thermal.py`): normal, ámbar desde su `max` y rojo desde
  su `crit`; sin límites, sin color, y nunca uno inventado ni un degradado.
  La única excepción es el Tjmax de la ficha de AMD (de Zen 2 en adelante),
  que solo avisa, nunca en rojo, y dice de dónde sale.
  Los valores de relleno (0, 0 K, 0xFFFF K) no son límites. Un solo código
  para Sensores, Inicio, CPU, gráfica y discos (`theme.LEVEL_COLOURS`,
  `widgets.paint_level`).
- **Toda temperatura y toda diferencia de temperatura que se enseña pasa por
  `render`** (`temperature`, `temperature_whole`, `temperature_difference`,
  `temperature_unit`): nunca «°C» a mano. El nivel se decide en °C; en °F se
  convierte y luego se redondea, y una diferencia es ×1,8 sin sumar 32
  (`tests/test_fahrenheit.py` recorre cada página de cada volcado).
- **Una lectura suelta no es el intervalo**: lo que el hardware da como un
  instante (el uso de una AMD, la frecuencia de una Intel) se lee entre
  muestras y se enseña su media. Y dormida no es 0: es «en reposo».
- **Lo que se dice de una pieza se mira en esa pieza**: que el ayudante
  devuelva algún contador no dice que devuelva los de esta gráfica. Y un
  estado que se activa también vuelve atrás.
- **Una bandera de CPUID que la BIOS quita no dice que la pieza no lo
  tenga**: `cpb` desaparece con el turbo apagado, y la ficha del fabricante
  decide. Y una cifra que el kernel calcula sobre la base del firmware
  (la máxima de amd-pstate) no vale si esa base no es la de fábrica.
- **Un arreglo se compara con la herramienta de referencia** (`df`,
  `sensors`…) en un equipo de verdad, no con que el síntoma desaparezca.
- **En pantalla, lenguaje normal**: ni rutas, ni nodos, ni hwmon. Dónde se
  buscó va al `detail` de la nota, que solo escribe el informe
  (`tests/test_igpu_temperature.py` lo mira en cada página de cada volcado).
- **La lógica nunca decide sobre un texto traducido.** Compara, agrupa y
  guarda con códigos, claves o valores en bruto (el código de SMBIOS,
  `Note.key`, `Segment.key`, `Sensor.device_key`); la traducción va al final,
  al pintar. Cada volcado en español y en inglés da el mismo modelo salvo sus
  textos (`tests/test_language_independence.py`), y cada página se ve solo en
  el idioma elegido (`tests/test_interface_language.py`). Ni una fecha se
  guarda ya escrita.
- **Un número con su nombre pasa por `render.counted`**: con 1, el singular
  (`clave.one`), en los dos idiomas (`tests/test_plurals.py`). «1 módulos»
  salía en la imagen para compartir.
- **Lo que corre como root no escribe ningún archivo**, sea el ayudante o
  cualquier otro guion que se lance con pkexec: lo que deja algo puesto
  para siempre lo copia el usuario.
- **Una gráfica dibuja una sola serie.** Cada punto entra con su
  `Series(clave, unidad)`: otra clave empieza de cero, y lo que no cabe en
  su unidad (`model.PLAUSIBLE`) no entra (`tests/test_chart_series.py`).
- **Los datos de prueba de un formato binario no se construyen con lo que
  entiende el decodificador**: se validan contra bytes reales o contra la
  especificación, byte a byte. Un constructor con los mismos offsets
  equivocados que el decodificador da una suite en verde y las cifras mal.
- **Un dato que cada fabricante guarda a su manera se lee por familia**:
  el desgaste del atributo 231 va en el normalizado en unos discos y en el
  bruto en otros, los dos de 0 a 100. Sin familia conocida y con las dos
  mitades distintas, no hay cifra, y se dice por qué.
- **Un registro se decodifica según la generación de la pieza**, con la
  fuente en el commit: el VID de un Zen 4 (SVI3) no es el de un Zen 3, y una
  tabla de bits del kernel se copia tal cual, citando su versión. Donde las
  fuentes no coinciden, no hay cifra.
- **Lo que enseñan dos páginas se lee una vez por foto**: un archivo que
  cambia de un milisegundo a otro, leído por dos proveedores, dio 15 W en
  Gráficos y 32 W en Sensores (`base.read_hwmon_once`).
- **Un volcado guarda lo que contestó la fuente, nunca lo que concluyó
  Silux**: una conclusión vieja se queda en el volcado como si fuera un
  dato, y la lógica de hoy no corre sobre ella (`nvml_record.py`). Y lo que
  sale de un volcado con una sola lectura (un contador que «no avanza») es
  del volcado, no de la pieza: se mira su manifiesto antes de concluir nada.
- **Lo montado desde un device-mapper (LUKS, LVM) es de la partición de
  debajo**: se sigue `slaves` hasta ella, y solo si la cadena es de un solo
  dispositivo. Y **lo que registra el kernel no es lo que hay**, pero sí que
  algo contestó: `i2c_register_spd` solo crea un SPD que responde a una
  lectura. Antes de decir «no hay chip», la fuente del kernel.

## Cómo está repartido

```
silux/
├─ model.py        dataclasses congeladas: Snapshot, CpuType, Sensor, Board…
├─ render.py       ÚNICO sitio donde un valor se convierte en texto
├─ collector.py    orquesta los proveedores; su orden importa y está comentado
├─ failures.py     los fallos de nuestro código, con su traza, para el informe
├─ cli.py          volcado en terminal, JSON, sensores e informe
├─ report.py       informe en Markdown para reportar fallos
├─ privacidad.py   qué identifica a alguien: lo usan el informe y las capturas
├─ desktop.py      la entrada de menú y sus iconos: la herramienta y Ajustes
├─ kernel.py       qué dato es de qué versión del kernel (docs/kernel.md)
├─ settings.py     preferencias en ~/.config/silux
├─ tracking.py     mínimos, máximos y medias por sensor
├─ lone_readings.py  las lecturas sueltas de un chip de la placa, fuera de
│                  los extremos y de la gráfica
├─ charts.py       la historia de las gráficas, fuera de los widgets
├─ throttling.py   desde cuándo lleva frenándose algo, y por qué
├─ registro.py     graba la sesión a un CSV
├─ i18n.py         el idioma de la interfaz; el original es el español
├─ volcado.py      volcar este equipo, anonimizado (tools/volcar_equipo.py)
├─ annex.py        el anexo del informe: ese volcado en texto, y de vuelta
├─ system_env.py   el entorno de lo que se lanza, sin lo que añade el AppImage
├─ system_deps.py  lo que se usa del sistema, con su paquete en cada familia
├─ rawcpuid.py     CPUID desde Python, sin root (mmap + ctypes)
├─ gpuapi.py       OpenGL, Vulkan, OpenCL y VA-API, en otro proceso
├─ amdgpu.py, i915.py   ioctl DRM de cada fabricante
├─ nvml.py         NVIDIA propietaria
├─ nvml_record.py  cada llamada a NVML, grabada en el volcado y contestada
│                  desde él al montarlo
├─ gpumetrics.py   telemetría del firmware AMD, por versión
├─ edid.py         la chapa del monitor, con CTA-861
├─ drmmode.py      el modo que tiene puesto cada salida, por los ioctl de DRM
├─ spd.py          el chip de identificación de la RAM (DDR4 y DDR5)
├─ smart.py        el diagnóstico de los discos
├─ features.py     tabla declarativa de banderas de CPUID
├─ pciids.py       nombres de dispositivos PCI
├─ usbids.py       nombres de dispositivos USB (la tarjeta de red USB)
├─ cputest.py      la prueba de procesador: el render en otro proceso, sus
│                  condiciones y su puntuación frente a la referencia
├─ cpu_ranking.py  la tabla de «Comparación»: la Estándar de otros procesadores
├─ membench.py     la medida sencilla de la memoria, sin el módulo nativo
├─ memtest.py      la prueba de memoria: lanza el módulo nativo en otro
│                  proceso y lee su curva (niveles, escalones, % del máximo)
├─ disktest.py     la prueba de disco: qué hay debajo de una carpeta, y
│                  las pruebas, sus vueltas y sus pausas, en otro proceso
├─ childrun.py     lanzar una prueba en un proceso hijo y leer lo que dice
├─ heap.py         malloc de glibc: lo libre, devuelto al sistema
├─ saved.py        el historial de una prueba, que no pierde lo que guardó
│                  una versión más nueva ni pisa un archivo que no entiende
├─ history.py      dónde se guarda lo de este equipo: pruebas e informes
├─ updates.py      una de las dos cosas que salen a la red: la versión nueva
│                  al abrirse (se apaga en Ajustes) y, solo si se pide, la
│                  sustitución comprobada del AppImage
├─ report_upload.py  la otra, solo al pulsar «Enviar»: el informe anónimo,
│                  al servidor del autor, con el HTTPS de updates.py; ese
│                  servidor está en server/, fuera del paquete, y
│                  tests/test_report_server.py le manda cada clase de
│                  informe que hace Silux, con y sin anexo
├─ providers/      una fuente cada uno; ninguno conoce a los demás
│                  (pci.py, devices.py y cpuidle.py son los de los datos
│                  nuevos; `devices.py` no abre nunca un número de serie)
├─ privileged/     el ayudante root mínimo, su cliente, el instalador y el
│                  cargador de módulos de una lista blanca fija
├─ db/             cpu_ids.json (generado), sockets.json y families.json,
│                  memory_limits.json (el máximo de memoria por modelo),
│                  cpu_bench.json (la referencia de la prueba de
│                  procesador), cpu_ranking.json, lang/ (es.json, en.json) y
│                  THIRD_PARTY_NOTICES.md, los avisos de lo que es de otros
└─ ui/             tema, hilo de muestreo, una página por sección
                   (Rendimiento, `pages/benchmarks.py`, lleva una pestaña
                   por prueba: `pages/cputest.py`, `pages/memtest.py` y
                   `pages/disktest.py`);
                   widgets.py son las primitivas que usan varias páginas,
                   y el widget de una sola página vive en su módulo;
                   icons.py dibuja los iconos de la barra lateral y la marca
                   (el logo vive en ui/assets/ y es uno solo para todo);
                   background.py espera a pkexec fuera del hilo de la
                   interfaz, dialogs.py son los diálogos de la ventana y
                   welcome.py la bienvenida de la primera vez
```

Cada módulo, comentado: [docs/arquitectura.md](docs/arquitectura.md#el-reparto-comentado).

## Estado

Terminadas las catorce: **Inicio, CPU, Cachés, Placa base, Memoria,
Gráficos, Almacenamiento, Red, Dispositivos, Batería, Sistema, Rendimiento,
Sensores, Ajustes**. La de Batería solo aparece en los equipos que tienen una.

- La prueba de procesador es el render: 1000 es un Ryzen 7 5800X3D
  (`db/cpu_bench.json`), y «Comparación» sale de `db/cpu_ranking.json` con 5
  procesadores o más. La clásica de cinco cargas se retiró; su
  `benchmarks.json` se queda en el disco de quien lo tenga, sin leerse.
  [docs/benchmark.md](docs/benchmark.md)
- Qué se ha validado contra qué pieza y qué se escribió a ciegas (NVIDIA sí,
  ARM no): [docs/equipos-probados.md](docs/equipos-probados.md). Hay cincuenta
  y tres equipos volcados para la suite: dos del i5-10400 (en reposo y con
  turbo), el Ryzen 7 5800X3D, una máquina QEMU/KVM como la de un probador
  (`qemu-kvm`, hecha aquí con QEMU), y cuarenta y nueve importados del anexo de un
  informe: un ThinkPad T14 (`i5-1135g7`), un sobremesa con Gentoo,
  OpenRC y una RTX 4060 (`i7-10700f`), un Lenovo LOQ híbrido con una RTX
  4050 (`i5-12450h`), un portátil con un Celeron N4000 (`celeron-n4000`),
  un sobremesa con un Athlon 3000G sin turbo ni driver de frecuencia
  (`athlon-3000g`), otro con una Radeon RX 550 sin telemetría del
  firmware (`ryzen3-4100`), un i5-3330 con DDR3 de dos velocidades
  (`i5-3330`), un Acer con DDR3L y una partición de intercambio
  (`i5-5200u`), un ThinkPad T480s con batería y umbrales de carga
  (`i5-8350u`), un Core 2 Duo con BIOS heredada y una Quadro con nouveau,
  con Mint en vivo (`core2-p8400`) y con antiX, runit y un kernel 5.10
  (`core2-p8400-antix`), un Celeron 560 de un núcleo con DDR2
  (`celeron-560`), un ASUS con Optimus y la GeForce dormida (`i7-4710hq`),
  un sobremesa con un Celeron G3900, una Wi-Fi USB y una tele por HDMI
  (`celeron-g3900`, y con el kernel 7.0 en `celeron-g3900-kernel7`), un HP con Fedora y GNOME (`i3-1115g4`), un Ryzen 5
  5600G con la integrada desactivada y una RTX 4060 (`ryzen5-5600g`), un
  Lenovo con un A8-6410, el primer AMD anterior a Zen, acpi-cpufreq con
  turbo y el AppImage compatible (`a8-6410`), un FX-8150 con una GeForce
  210 y nouveau (`fx-8150`), un i7-12700KF híbrido sin integrada y con
  diez unidades (`i7-12700kf`), un Ryzen 5 9600X con dos NVMe del mismo
  modelo (`ryzen5-9600x`), un i7-6700K con dos gráficas dedicadas y la
  integrada para una máquina virtual (`i7-6700k`), un Ryzen 9 7900 con su
  integrada y un solo SPD de dos (`ryzen9-7900`), un i7-12700 con su UHD
  770 (`i7-12700`) y un Ryzen 7 5800X con la base cambiada en la BIOS y el
  turbo apagado y una RTX 3070, con el driver de NVIDIA (`ryzen7-5800x`) y
  con nouveau desde Mint en vivo (`ryzen7-5800x-nouveau`), un portátil
  TUXEDO con un Ryzen AI 9 HX 370, la telemetría 3.0 de su Radeon 890M y
  batería (`ryzen-ai9-hx370`), un Xeon E3-1270 V2 con una RX 580, Arch,
  Hyprland y los errores del kernel desde el arranque (`xeon-e3-1270v2`),
  un Ryzen 7 7800X3D con una RX 7900 XTX con OverDrive, una placa AM5 de
  Gigabyte sin SMBus y la temperatura del chipset (`7800x3d`), un Dell
  Inspiron con un i7-3517U, una Radeon HD 7570M dormida con `radeon`, la
  raíz en LUKS con LVM y la batería sin tensión (`i7-3517u`), un
  ThinkCentre M80q con Debian 13 y sway, cuya placa lleva su número de
  serie en la revisión (`i5-10500t`), un HP ProDesk 600 G1 con BIOS
  heredada, un TPM 1.2 y cuatro DDR3 con su SPD sin permisos (`i5-4590`),
  un Core Ultra 5 245K, Arrow Lake híbrido sin Hyper-Threading, con una RX
  7900 GRE y una placa Z890 de Gigabyte (`core-ultra5-245k`), un HP Omni
  100 todo en uno con un Athlon II X2 250u, el primer K10, y la gráfica
  RS880 del chipset (`athlon-ii-x2-250u`), un Ryzen 7 5700X con la
  primera Navi 32 (RX 7800 XT), Fedora y la red por un móvil con RNDIS
  (`ryzen7-5700x`), un Ryzen 5 5500 con una RTX 3060 Ti, el driver de
  NVIDIA y un aviso del kernel con su volcado entero (`ryzen5-5500`), y
  otra vez con la NVML grabada como llamadas (`ryzen5-5500-nvml`), un
  i5-8600K con una RX 6600, el primero que llegó por «Enviar» (`i5-8600k`),
  un Chromebook con un Celeron N3060 Braswell, coreboot y un eMMC
  (`celeron-n3060`), un ThinkPad 11e Yoga con un m3-8100Y (`m3-8100y`), una
  Steam Deck LCD (`custom-apu-0405`), un HP OMEN 45L con un i9-12900K y una
  RTX 3080 (`i9-12900k`), un ThinkPad E14 con un Core Ultra 5 225U, los
  primeros LP-E y DisplayLink (`core-ultra5-225u`), un Ryzen 7 5700X con
  una RX 580, la primera GDDR5 de AMD, y la raíz en LUKS
  (`ryzen7-5700x-rx580`), otro con una RX 7900 GRE (`ryzen7-5700x-7900gre`),
  un Ryzen 9 3900X con una RX 6900 XT, la raíz en ZFS y la segunda X570
  AORUS ELITE (`ryzen9-3900x`), un mini PC con un Ryzen 7 8745HS, el
  primer Hawk Point (`ryzen7-8745hs`), un LG gram con un i5-1340P, el
  primer Raptor Lake (`i5-1340p`), y un todo en uno con un i7-9700T y una
  Radeon dormida (`i7-9700t`).
- Lo que enseña cada volcado, página a página, está en
  `tests/fixtures/screens/`: un cambio que lo altera falla en
  `test_screen_references` hasta que se rehace con
  `tools/update_screen_references.py`, y el diff se revisa en el commit.
- Lo que se lee en la ventana no lleva rellenos del firmware, razones
  sociales ni chips con su dirección: lo vigila `tests/test_nada_en_bruto.py`
  con cada volcado. Una marca sale de `render.maker`; un chip, de
  `render.chip_name`.
- Lo que se toma de otro proyecto (hoy, las tablas de libcpuid y CPU-X, la
  base de discos de smartmontools para las unidades del SMART, la lista
  JEP-106 de OpenOCD para los fabricantes de memoria y las tablas PCI de
  Mesa para el nombre de las gráficas de Intel) lleva
  su aviso en `silux/db/THIRD_PARTY_NOTICES.md`, que va en pip y en los
  AppImage; `tests/test_avisos_de_terceros.py` lo compara con las fuentes que
  declara la tabla. Un procesador que no está en ella dice «no está en la
  tabla de esta versión»: no se inventa ni se pinta con guion.
- Lo que libcpuid no tiene sale de fuentes vivas: de Intel, `intel-family.h`
  del kernel en la etiqueta de la última estable, que el trabajo mensual
  toma de kernel.org (con la anterior de respaldo); de AMD, su tabla oficial
  de amd.com (nombre en clave, encapsulado y nodo por modelo); y el nodo que
  falte, del `cpuid` de Todd Allen en una versión fija (`CPUID_VERSION`).
  libcpuid sigue mandando cuando reconoce el chip. Una generación nueva de
  AMD o de `cpuid` es subir su versión y regenerar.
- La tabla se comprueba con 411 procesadores de verdad
  (`tests/test_referencias_cpu.py`); lo que hoy no sale como en libcpuid
  está en `tests/fixtures/referencias_cpu_pendientes.json`, que solo puede
  encoger. `.github/workflows/tabla-cpu.yml` la regenera el día 1 de cada
  mes y abre un PR si cambia.

## Convenciones

**Idioma.** La interfaz va en **español neutro** (`video`, `archivo`,
`dispositivo`, `equipo`); el código nuevo, en inglés (ver «Código»). Las claves
de idioma son símbolos (`cpu.card.clocks`) y `_()` cae al español y luego a la
clave. La interfaz está entera en los dos idiomas:
2718 claves, ninguna sin traducir. Tres reglas que no se ven hasta que fallan:

- **Nada de `_()` en una constante de módulo**: se resuelve al importar, antes
  de saber el idioma.
- **`_` no se usa de descarte** (`for _ in …`): tapa la función de traducción.
- **Los proveedores solo traducen lo que inventan**; el dato del equipo pasa
  tal cual. A `_()` solo llega un literal o una variable de una tabla del
  mismo archivo.

**Código (desde el 20 de noviembre de 2026).** Todo lo nuevo, en inglés y con
el estilo de PEP 8: `snake_case` para funciones, métodos, variables,
parámetros, atributos, módulos y tests; `CamelCase` solo para clases;
constantes en `MAYÚSCULAS`. También dentro de un módulo o un test que siga
en español, aunque la función de alrededor use nombres en español, y en los
marcadores de las claves nuevas (`{reserved}`, no `{reservada}`). Nunca las
dos lenguas en el mismo nombre.

Los comentarios y docstrings nuevos, en inglés natural, como lo escribiría
alguien nativo: no se traducen frase a frase, se reescriben. Un comentario se
queda solo si explica lo que el código no dice (el porqué, una trampa del
hardware o del kernel, un límite que no es obvio); si repite el código, se
borra. Mejor un nombre claro que un comentario que explique un nombre malo.
Un docstring dice qué hace y lo que no es obvio, corto, sin historia ni
ejemplos de equipos concretos.
«Antes…», «se probó…» o «costó…» van al mensaje del commit; un porqué que no
cabe en un comentario, a `docs/decisiones/`.
ruff (las reglas F y el orden de imports, en `pyproject.toml`) pasa en el CI
y con `pre-commit`.

**Escribe para cualquiera que lo lea: corto, directo, sin rayas ni frases
solemnes, sin hablar de un equipo concreto; los comentarios explican el
porqué.** Vale para el código, la documentación, los commits y los textos
del repositorio. «Algunos portátiles declaran SODIMM también para la memoria
soldada», no «el T14 declara SODIMM»: el equipo concreto va en el test o en
su fixture.

Lo que ya existe no se renombra al pasar: se pasa a inglés por zonas, cada
una en su rama, con herramientas que entienden el código (LibCST o rope, no
buscar y reemplazar), la huella idéntica y los tests como red. En cada zona,
sus comentarios y docstrings se rehacen con el criterio de arriba, y al
acabarla se abren todas las páginas de todos los volcados en los dos
idiomas, además de la suite: rope falla sin avisar. La interfaz sigue
teniendo el español como original (`silux/db/lang/`), y el CHANGELOG va en
español. Las notas de las versiones van en inglés, con el español debajo
(abajo, «Cómo se escribe lo público»). El README y los documentos para usuarios van en los dos
idiomas, con las mismas secciones y los mismos enlaces
(`tests/test_readmes.py`): `README.md` (inglés, el de por defecto) y
`README.es.md`, `docs/usage.md` y `docs/uso.md`, `docs/compatibility.md` y
`docs/compatibilidad.md`. Si cambia uno, cambia el otro.

**Una señal de un widget hijo no se conecta a una `lambda` que guarde la
ventana o la página.** La conexión vive con el hijo y la `lambda` retiene a
quien la creó: ninguna ventana cerrada se liberaba (22 MB cada una) y la
suite llenó la memoria. Un método enlazado de un `QObject`, que Qt
desconecta al destruirlo (`tests/test_closed_windows_go.py`).

**Tests.**
- Una comprobación que nadie ha visto fallar no es una comprobación: todo test
  o guarda nueva se ejecuta contra el caso que pretende cazar.
- Un dato nuevo no está terminado hasta que un test lo ve en pantalla,
  montando la página de verdad.
- Ningún test fabrica a mano un estado que la ejecución real no produce: está
  eligiendo también qué rama se ejecuta.
- Un test que lee el hardware de quien lo ejecuta no exige encontrar algo
  concreto: en el CI no está.
- Un test que recorre los volcados va uno por volcado (`tests/per_dump.py`),
  y la foto de cada uno se comparte en el proceso (`shared_snapshot`) salvo
  si el test parchea algo. Un test que solo lee lo que dice una página la lee
  de la referencia del volcado (`tests/screens.py`), y una ventana ya
  comprobada se borra antes del siguiente tema (`qt.close_and_delete`).
- Lo que el sistema traduce no depende de quien pasa la suite: lee un
  `pnp.ids` fijo, el de hwdata 0.413 (`tests/fixtures/pnp.ids`), como pinta
  con una sola letra.
- La suite pinta con DejaVu Sans a 9 pt, la letra del CI (`tests/qt.py`): un
  ancho que cabe con la de quien desarrolla no dice nada. Donde el sistema no
  la tiene, se carga la de `tests/fixtures/fonts/`. Con pytest, cada
  clase empieza sin tema, como sola, y cada test con esa letra
  (`tests/conftest.py`): el orden no cambia lo que ve un test. Un test que
  mide anchos o alturas aplica en su clase el tema que quiere.
- **Ningún cambio visual se da por hecho sin mirarlo en la captura**, y el
  mensaje del commit dice solo lo que se ve en ella. La suite no pinta: lo
  que se pinta lo vigilan `test_todo_se_pinta.py` y los tests que miran la
  imagen.

**Flujo de trabajo.**
- **Una rama se sube cada vez que la suite pasa entera**, sin preguntar.
  Lo que necesita el OK del autor es `master`, las etiquetas y las
  releases.
- **Antes de cambiar algo, se mira qué más lo usa.** Ningún arreglo cambia
  lo que ve otro equipo sin decirlo (el diff de `tests/fixtures/screens/`
  lo enseña), y si hay que ajustar un test viejo, se explica por qué el
  cambio es a propósito.
- **Nadie se nombra sin su permiso.** Los agradecimientos (Ajustes → Acerca
  de, «Gracias» en los README y «Con informes de…» bajo el título de cada
  versión del CHANGELOG) salen de `silux/db/thanks.json`, que solo rellena el
  autor con los nombres que cada uno le autoriza, y cada nombre tiene que
  estar también en la lista que él aprueba en `tests/test_thanks.py`.
- **Lo que toca privilegios se propone antes de escribirlo**, con lo que se
  ha medido, y se espera respuesta.
- **Lo que depende de que alguien se acuerde de subir un número no es una
  comprobación.** Se compara el contenido.
- **Rolling release, la versión es la fecha**: `AAAA.M.D` sin ceros delante
  (`2026.11.28`), del día en que se publica y puesta al publicar, junto con la
  entrada del CHANGELOG. Si el mismo día hay que corregir algo de una
  versión ya publicada, la corrección lleva un cuarto número (`2026.12.8.1`,
  `.2`…). La 2026.12.6 y siguientes la reciben directamente; las anteriores,
  primero la de tres números y luego la corrección
  (`tests/test_rolling_release.py`). `tools/comprobar_appimages.py` para una
  etiqueta que el actualizador no lee. Se publica como release normal (no
  *prerelease*), con la versión de etiqueta (sin «v») y de título, y la etiqueta en el
  commit de publicar: GitHub ordena por el día de ese commit, y así las
  copias de las pruebas la encuentran en cualquier canal
  (`tests/test_date_versions_on_old_updaters.py`). Sin canales.
- Lo local de quien trabaja aquí (sus notas, su equipo, su forma de trabajar)
  va en `CLAUDE.local.md`, que no se publica.

**Commits (desde el 20 de noviembre de 2026).** Conventional Commits, en
inglés y cortos: el título, una línea clara; el cuerpo, solo si hace falta
explicar el porqué. Los anteriores, en español, se quedan como están.

```
type(area): short lowercase description, no final period

Optional body: the why, only when the title does not say it.

Co-Authored-By: <el modelo de la sesión> <noreply@anthropic.com>
```

- Tipos del estándar, sin traducir: `fix`, `feat`, `test`, `docs`,
  `refactor`, `perf`, `build`, `ci`, `chore`.
- La zona es el módulo o la carpeta: `spd`, `providers/hwmon`, `ui/widgets`,
  `privileged`, `bench`, `report`, `cli`, `i18n`, `appimage`, `ci`, `tests`,
  `claude`.
- El autor es el del repositorio. Cuando el commit se escribe con Claude, lleva
  al final la línea `Co-Authored-By` del modelo con que se trabaja en esa
  sesión, no uno fijo.
- **Un commit por cambio lógico**: una causa, con su test en el mismo commit.
  Lo que solo mueve código va en uno propio. La suite queda en verde entre uno y
  otro.

### Cómo se escribe lo público

El README y `docs/` los lee alguien que llega nuevo. El cuaderno de trabajo
(fechas como relato, sesiones, lo descartado) va en las notas privadas, fuera
del repositorio.

- **Primero la idea, luego el detalle.** Cada documento abre con dos o tres
  líneas que dicen qué hay en él; cada apartado, con su conclusión.
- **Frases cortas.** Una idea por frase. Un párrafo, una idea, cinco líneas
  como mucho.
- **Tablas solo para comparar** piezas, herramientas, versiones o medidas.
  Unos hechos sueltos van en lista; una explicación, en prosa.
- **Nada de diario.** Ni «por la mañana», ni «antes», ni «se probó», ni la
  fecha de una sesión. Una fecha, una versión o un equipo solo cuando son el
  dato, y entonces en su sitio: la fila de condiciones de una medida.
- **Ni códigos internos ni nombres.** Ni F-…, ni quién mandó un informe, ni
  «el equipo del autor»: el hardware se nombra por su modelo.
- **Lenguaje normal.** Rutas, nodos y funciones, solo en los documentos de
  desarrollo.
- **De tú, cercano y claro**, sin frases solemnes ni rayas.
- **Cada cosa en su sitio.** Lo que falta, una línea en `docs/pendientes.md`.
  Una cifra de validación, en el anexo de cifras de su prueba: cada equipo
  abre con una tabla de condiciones (fecha, sistema, CPU, energía,
  repeticiones) y cada tabla lleva debajo su conclusión en una o dos frases.
  Un porqué con lo descartado, en `docs/decisiones/`. Lo que solo sirve para
  trabajar (el detalle de cada pendiente, lo que se probó, los informes), en
  las notas privadas. Lo público no enlaza a ellas.
- **Un tamaño orientativo**: un documento para usuarios, unas 150 líneas; uno
  de desarrollo, unas 250. Si crece, se parte o se lleva el detalle a su
  sitio.

**Las notas de una versión y su entrada del CHANGELOG** (desde la prueba13;
las anteriores se quedan como están; desde la primera por fecha, el título es
`## AAAA.M.D (AAAA-MM-DD)`, con el día en que salió), como las de Waywallen o
Heroic:

- El CHANGELOG está en español y, desde «Sin publicar» tras la 2026.12.1,
  siempre con este estilo: «### 🚀 Destacado» (solo si hay algo gordo),
  «### ✨ Mejoras», «### 🐛 Arreglos» y, si los hay, «### ⚠️ Problemas
  conocidos». Las notas de la versión llevan los dos idiomas: «🚀
  Highlights», «✨ Improved», «🐛 Fixed» y «⚠️ Known issues» en inglés, y
  debajo, en `<details><summary>Español</summary>`, la entrada del CHANGELOG.
- **Para gente intermedia y avanzada. Una línea corta por cambio**, al
  grano, que diga qué cambia para el usuario. Se puede nombrar la pieza o
  el caso concreto (una gráfica AMD dormida, Mesa reciente, discos SATA)
  si ayuda a saber si le afecta; lo que no va es cómo está hecho por
  dentro (nombres de funciones, archivos, módulos) ni cifras dentro de las
  líneas. En Destacado, lo que la nombra en negrita; en el resto, sin negrita. Lo
  que aún no está probado lo dice («experimental»).
- Si hace falta un dato de referencia (en qué equipos se midió), una nota
  corta al final de la entrada, no en las líneas.
- Van todos los arreglos y mejoras que se notan, no solo los principales;
  nada interno (tests, CI, refactors). Un fallo de algo nuevo en esa versión
  no va en Arreglos: nadie lo vio publicado.
- En inglés, como se escribe en inglés: comillas "", «an NVIDIA» y frases que
  no sean una traducción al pie de la letra.
- La tabla de descarga, solo dos filas: el normal (casi cualquier PC, con el
  procesador y los sistemas desde los que vale) y el compat (procesadores y
  sistemas más viejos; en un sistema viejo se baja directamente, porque el
  normal no avisa). La plantilla está en `.github/release-notes.md`.
- **Al publicar, la parte inglesa de las notas va también a
  `CHANGELOG.en.md`**, con el mismo título: los dos CHANGELOG van dentro de
  Silux y son las novedades que enseña al actualizar
  (`tests/test_whats_new.py` exige las mismas versiones y días).

El porqué de cada convención: [docs/convenciones.md](docs/convenciones.md).

## Lo que queda por arreglar

En [docs/pendientes.md](docs/pendientes.md), una sola lista por zonas con lo
que se midió; lo más grave, arriba. Los de la quinta auditoría llevan su
código (F-…), que es por el que se buscan. Lo que se arregla se quita de ahí
en el mismo commit; lo que se encuentra y no se arregla, se apunta. Es la
única lista de largo plazo: lo de la versión en curso vive en las notas
privadas, y ninguna otra lista lleva pendientes.

## Dónde está cada cosa en docs/

- [docs/arquitectura.md](docs/arquitectura.md): cómo viaja un dato, el reparto
  comentado, las reglas con su porqué y cómo se ejecuta cada cosa.
- [docs/convenciones.md](docs/convenciones.md): cómo contribuir, el porqué de
  cada convención y todo lo del idioma.
- [docs/pendientes.md](docs/pendientes.md): lo que falta, con su detalle.
- [docs/empaquetado.md](docs/empaquetado.md): el suelo, el AppImage, los
  techos de PySide6 y las guardas.
- [docs/privilegios.md](docs/privilegios.md): el ayudante, pkexec y polkit.
- [docs/uso.md](docs/uso.md): lo que salió del README para usuarios (la
  terminal, el informe, desde el código, los permisos).
- [docs/compatibilidad.md](docs/compatibilidad.md): qué AppImage, y el
  hardware probado con ✅ ⚠️ ❌ ❔, para usuarios.
- [docs/equipos-probados.md](docs/equipos-probados.md): qué se ha probado
  contra qué pieza, y los equipos volcados.
- [docs/hibridos.md](docs/hibridos.md): cada familia híbrida de Intel y AMD,
  qué tipos de núcleo enseña Silux y con qué volcado se prueba.
- [docs/kernel.md](docs/kernel.md): desde qué versión del kernel existe cada
  dato, con su fuente. El mínimo es 5.15.
- [docs/nvml.md](docs/nvml.md): desde qué driver de NVIDIA existe cada dato
  que se pide a NVML, y qué se prueba si una llamada no contesta.
- [docs/rendimiento.md](docs/rendimiento.md): lo que gasta Silux, cómo se
  mide y sus objetivos.
- [docs/benchmark.md](docs/benchmark.md): la puntuación de la prueba de
  procesador, su comparación y la medida de la memoria.
- [docs/prueba-de-memoria.md](docs/prueba-de-memoria.md): cómo mide la prueba
  de memoria, cómo repetirla con multichase, lmbench y STREAM y sus tablas
  de validación.
- [docs/prueba-de-disco.md](docs/prueba-de-disco.md): cómo mide la prueba de
  disco, cómo repetirla con fio, en qué se diferencia de CrystalDiskMark y
  KDiskMark y sus tablas de validación.
- [docs/motores-de-graficas.md](docs/motores-de-graficas.md): qué motor de
  cada gráfica se puede medir y de dónde sale en cada driver.
- [docs/comprobar.md](docs/comprobar.md): el comando equivalente a cada dato,
  para verificarlo a mano.
- [docs/decisiones/](docs/decisiones/): el porqué de cada decisión que no
  cabe en un comentario, con sus datos y lo descartado.

En la raíz, en inglés: `ARCHITECTURE.md`, `CONTRIBUTING.md` y `SECURITY.md`.
