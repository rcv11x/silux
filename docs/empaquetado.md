# Empaquetado: el suelo, el AppImage y las guardas

Qué exige el programa desde el código fuente, qué exige la copia que se
reparte y por qué, y cómo se comprueba.

## Los dos AppImage

| | normal | `-compat` |
|---|---|---|
| Python | 3.14, de python-build-standalone | 3.10, de python-build-standalone |
| PySide6 | la última (6.12) | 6.9 (`<6.10`) |
| Procesador | x86-64-v2: Intel desde Nehalem (2008), Atom desde Silvermont (2013), AMD desde Bulldozer (2011) y Jaguar (2013) | cualquier x86-64 |
| glibc | 2.34: RHEL 9, Ubuntu 22.04, Debian 12 y posteriores | 2.30: Ubuntu 20.04, Debian 11 y posteriores |
| Tamaño | 53 MB | 43 MB |

De los plugins de plataforma de Qt va todo menos el de VNC (`libqvnc.so`): es
el único que pide QtNetwork, y con ella entraban Kerberos y `libresolv.so.2`,
que es de glibc y tiene que ser la del sistema. Fuera, el normal baja de
54,4 a 53,0 MB y el compat de 45,6 a 44,3.

Se construyen en un contenedor (`tools/build_appimage.py --container`, con
`--compat` para el segundo): el normal en Ubuntu 22.04 y el compat en Ubuntu
20.04. Sin contenedor salen con la glibc y el juego de instrucciones de quien
los compila: en CachyOS, x86-64-v3 y la glibc del mes.

La glibc la marca lo más exigente de lo que va dentro; el intérprete, en los
dos, solo pide 2.17. En el normal son las ruedas de PySide6
(`manylinux_2_34`). En el compat, PySide6 6.9 pide 2.28 y lo que sube a 2.30
son las bibliotecas de su base (glib, libsystemd, liblzma…). Hasta la
prueba12 el compat llevaba el 3.10 del propio Ubuntu 22.04, que pide
`hypot@GLIBC_2.35`, y las bibliotecas de esa base pedían 2.34: el paquete
para equipos viejos pedía un sistema más nuevo que el normal. El CI abre la
ventana del compat en Ubuntu 20.04 en cada construcción.

Comprobado a mano el 24 de noviembre de 2026: la ventana abre en Ubuntu 20.04
y Debian 11 (glibc 2.31), y su Python y su Qt corren en un Core 2 emulado
(`qemu-x86_64-static -cpu Conroe`), donde el Qt 6.12 del normal se cae con
«Instrucción ilegal».

## El de ARM, experimental

`silux-aarch64.AppImage` lo construye `appimage.yml` con los otros dos, en una
máquina ARM (`ubuntu-24.04-arm`): en un x86 no se puede construir ni abrir. Es
**uno para todos los sistemas de 64 bits**, viejos y nuevos: quien llega con
una placa no sabe qué glibc tiene.

El de prueba, `silux-aarch64-prueba.AppImage`, es el mismo con otro nombre
(`--trial`), dice «-prueba» en su versión y no se actualiza nunca. Lo construye
`.github/workflows/arm-prueba.yml` en la rama `arm`, y no se publica.

| | |
|---|---|
| Python | 3.13: el más nuevo que admiten esas ruedas de PySide6 |
| PySide6 | 6.8.0.2 (`ARM_PYSIDE`) |
| Base | Ubuntu 20.04, la del compat |
| Procesador | ARMv8.0, sin las atómicas LSE: un Cortex-A53 |
| glibc | 2.30: Ubuntu 20.04, Debian 11 y posteriores |
| Tamaño | 50 MB |

**El `<6.8.1` es de glibc.** Las ruedas de PySide6 para aarch64 piden 2.31
hasta la 6.8.0.2, y 2.39 desde la 6.8.1 (`manylinux_2_31` y `manylinux_2_39`
en PyPI). Con la última, Debian 12 y Ubuntu 22.04 se quedaban sin ventana. Lo
que se pierde: `QFont.Tag` no admite un nombre, así que no se piden cifras de
ancho fijo a la letra del sistema, que casi siempre las trae ya así; y los
arreglos de Qt posteriores a octubre de 2024. Uno se nota: hasta la 6.8.1,
PySide6 entrega el descriptor de una respuesta de D-Bus ya liberado, y leerlo
cierra Silux (`silux/inhibit.py`). Por eso ahí, para que el equipo no se
suspenda durante la prueba de procesador, se usa `systemd-inhibit`. En memoria no se nota: 162 MB
contra 161 con la 6.12, con las mismas páginas pintadas en un x86.

Dos guardas en su AppRun (`write_arm_guards`), que los de x86 no llevan:

- **antes de arrancar Python**, si falta `/lib/ld-linux-aarch64.so.1`: el
  sistema es de 32 bits sobre un kernel de 64 (Raspberry Pi OS de 32 bits en
  una Pi 4 o 5) o no usa glibc (Alpine, postmarketOS). Sin ella, el error era
  «python3: not found», de un archivo que está ahí;
- **antes de la ventana**, si la glibc es más vieja de lo que pide lo que va
  dentro, medido en cada construcción. La terminal sigue funcionando.

Con un kernel de 32 bits no se ejecuta nada de dentro, ni siquiera la guarda:
eso lo dice la descarga.

El de una versión se abre en Debian 11 y 13, Ubuntu 26.04 y Fedora 45, en la
terminal, en las catorce páginas sin pantalla, en X11 y en Wayland; se
comprueba lo que dice en Alpine y en Debian 10; su Python y su Qt corren en un
Cortex-A53 emulado; y se actualiza a sí mismo contra un GitHub de mentira
(`tools/probar_actualizador.py`), también cuando la versión sale sin archivo
para ARM. Si algo de eso falla, no hay artefacto del que hacer la release; cómo
publicar sin él, a propósito, está en [convenciones.md](convenciones.md). El de
prueba pasa por más sistemas: Debian 12, Ubuntu 20.04, 22.04 y 24.04, un Debian
de 32 bits y AlmaLinux 8.

La suite entera en un ARM va aparte, en `arm-suite.yml`, y solo informa: un
test que falla no la deja en rojo. Corre con el Python y el Qt de la AppImage,
y lo que falla se repite en un ARM con la pareja más nueva y en un x86 con las
dos, para saber si es de ARM, de ese Qt o de la rama. Se pide con «[suite]» en
el mensaje del commit, como la AppImage con «[appimage]».

## El módulo nativo

Los dos AppImage llevan `silux_bench`, el módulo en Rust de las pruebas de
memoria, de disco y de procesador, y es **el mismo archivo en los dos**: la
puntuación de la prueba de procesador tiene que salir igual con cualquiera
de ellos, y eso pide el mismo código de máquina.

- Se compila una sola vez, antes que ningún paquete, para `x86-64` a secas
  y en la base del compatible, así que su suelo de glibc es el de ese. Queda
  en `dist/native/`, y cada AppImage instala ese archivo en vez de compilar.
- Si los fuentes del módulo no han cambiado, la segunda construcción
  reutiliza el que hay.
- El compilador de Rust es una versión exacta, la que nombra
  `native/silux_bench/rust-toolchain.toml`. De ahí la toman el contenedor,
  el CI y quien mide en su equipo: con otro compilador el código de máquina
  es otro, y las cifras también. Subirla es cambiar esa línea y volver a
  medir.
- El CI compara la suma del módulo dentro de los dos AppImage con la del que
  se construyó, y pasa la prueba de procesador con cada juego de
  instrucciones dentro de cada paquete.

- Las rutas con AVX2 y AVX-512 son funciones que se eligen después de
  preguntar a la CPU, y su nombre lleva el juego (`read_avx2`). Así las
  reconoce la comprobación de instrucciones.
- Al módulo no se le quitan los símbolos: la comprobación lee su tabla
  entera, no solo lo que exporta.
- El CI pasa la suite con el módulo y sin él, y comprueba que cada paquete
  mide con el suyo una prueba corta de memoria y otra de disco
  (`tools/native_check.py`, con el Python del paquete).

Sin el módulo, como en una instalación con pip que no lo trae, las pruebas
hacen su medida sencilla y la pestaña lo dice.

## El suelo del código: Python 3.10

`requires-python = ">=3.10"`, porque el compat lleva el 3.10
y su PySide6 6.9 es de antes del 3.14. Se desarrolla en 3.14, y lo que rompe
el suelo no se ve leyendo el código: `self.enterContext` es de 3.11 y se
llevó once tests en el CI, y hasta 3.12 un traceback perdía el texto de la
línea. `vermin -t=3.10` no cazaba ninguno de los dos.

Por eso el CI pasa la suite con las dos parejas que se reparten: 3.14 con la
PySide6 del normal y 3.10 con la del compat. Las de anchura (cada página de
cada volcado con cada letra) van solo con la normal, y ese trabajo va partido
en dos mitades que entre las dos pasan cada test una vez
(`tests/reparto.py`). `tests/test_empaquetado.py` compara la matriz del CI
con la tabla `PYTHON` del empaquetador. Antes de
empujar, lo mismo en local: `python3 tools/probar_en_minimo.py --container`.

El ayudante con permisos no corre con el Python del AppImage sino con el del
sistema: `pkexec` no ejecuta nada de un montaje `nosuid`, y root no puede
leer dentro de un montaje FUSE del usuario. Solo usa la biblioteca estándar
y arranca y contesta en 3.8 y 3.9 (RHEL 9 trae 3.9).

## El Python del normal

Viene de python-build-standalone, el mismo que instala `uv`. Dentro del
contenedor, la receta instala `uv` y pide `cpython-3.14-linux-x86_64-gnu`: la
variante x86-64 a secas, no la v2 ni la v3, para no exigir al procesador más
que Qt. Es un binario con la biblioteca estándar en C, OpenSSL, SQLite y
compañía enlazados dentro; de `lib-dynload` solo trae `_dbm` y `_tkinter`, y
se quitan.

Qué se gana:

- **Ningún cierre de PySide6 con Python viejo.** La 6.12.0 le quita una
  referencia a `None` en cada método que devuelve `void`; desde 3.12 `None`
  es inmortal, pero en 3.10 y 3.11 el proceso muere con «none_dealloc» al
  pintar la primera gráfica. Y con 6.11 en 3.10 y 3.11, Qt libera dos veces
  la llamada encolada con que un `QScrollBar` avisa de su rango, y la
  ventana se cierra sola al cambiar de forma (abajo).
- **La última PySide6**, con los arreglos de Qt de Wayland.
- **Un suelo de glibc más bajo**: 2.34 en vez de 2.35, así que entra RHEL 9.

Qué cuesta: el intérprete pesa 29 MB, frente a los 5,7 del 3.10 de Ubuntu,
porque lleva todo enlazado y conserva el código original junto al optimizado
con BOLT. El paquete pasa de 43 a 54 MB, contando los `.pyc`.

Tres comprobaciones en cada construcción, que paran si fallan:

- **TLS** (`comprobar_tls`): se arranca el Python del AppDir con su
  biblioteca y se le pide un contexto TLS. Sin `_ssl` no se abre ninguna URL
  `https://`, y el actualizador decía que no había red. Los certificados son
  de la máquina donde corre: con el AppImage nuevo, una petición a GitHub
  funcionó en CachyOS, Ubuntu 22.04 y 24.04, Debian 12, Arch, openSUSE
  Tumbleweed y Fedora, con el contexto por defecto y con el almacén del
  sistema.
- **El hijo de los drivers gráficos** (`check_gpuapi_child`): el proceso que
  pregunta a OpenGL, Vulkan, OpenCL y VA-API corre el Python del AppDir con
  el `LD_LIBRARY_PATH` del sistema, para que los drivers carguen sus propias
  bibliotecas y no las copias de dentro. Se arranca así, tiene que importar
  lo que ejecuta, y la zlib que carga tiene que ser la del sistema. Para eso
  el intérprete va sin RPATH (`patchelf --remove-rpath`): el de
  python-build-standalone apunta a `../lib`, y un RPATH en el ejecutable
  gana a `LD_LIBRARY_PATH` en todo el proceso.
- **Bytecode** (`compilar_bytecode`): los `.pyc` van dentro, compilados con el
  Python de dentro en modo `unchecked-hash`. El montaje es de solo lectura, y
  sin ellos cada arranque compilaba silux entero.

### Lo medido (5800X3D, 19 de noviembre de 2026)

Los dos del mismo commit, mediana de cinco a siete arranques con la caché de
disco caliente:

| | antes: 3.10 + 6.11 | después: 3.14 + 6.12 |
|---|---|---|
| Tamaño | 42,8 MB | 54,4 MB |
| `--version` | 295 ms | 139 ms |
| `--json` | 990 ms | 768 ms |
| Ventana hasta la captura de Inicio | 2154 ms | 1829 ms |

Lanzados como los lanza la gente, montados con FUSE, y alternando uno y otro
en cada vuelta. Sin los `.pyc`, el 3.14 arrancaba algo más despacio que el
3.10 (359 frente a 299 ms en `--version`): descomprimir un intérprete más
grande cuesta más de lo que gana. El compat también lleva los `.pyc` y pasa
de 42,4 a 45,6 MB.

## El cierre del `QScrollBar` (PySide6 6.11 en Python 3.10 y 3.11)

PySide6 6.11 con Python 3.10 o 3.11 revienta a veces con «Segmentation
fault» dentro del bucle de eventos: Qt libera dos veces la llamada encolada
con que un `QScrollBar` avisa de su rango a su `QAbstractScrollArea` (la pila
se sacó de un volcado de memoria). Pasa cuando la ventana
cambia de forma: al dar permisos, al conectar un disco o un USB, o en los
tests, que pasan por la misma ventana fotos de equipos distintos.

**En la app de verdad, sí.** `tools/agitar_ventana.py` monta la ventana como
`main()`, con su bucle de eventos, le da cada 300 ms la foto de un equipo
distinto y cambia de página cada 70 ms. Seis ventanas, diez minutos, unas
2000 fotos cada una:

| Python + PySide6 | ventanas que revientan |
|---|---|
| 3.10 + 6.11.3 (la 0.3 y el borrador de la 0.4) | 3 de 6 |
| 3.11 + 6.11.3 | 3 de 6 |
| 3.14 + 6.11.3 | 0 de 6 |
| 3.10 + 6.9.3 (el compat) | 0 de 6 |
| 3.14 + 6.12.0 (el normal) | 0 de 6 |

Cambiando de página y de tamaño con las fotos de un solo equipo no revienta:
ocho ventanas diez minutos con 3.10 + 6.11.3 (90 000 cambios de página) y
cuatro con el Python y el Qt del AppImage nuevo. Quien tenga la 0.3 puede
verlo, pero en la app esos cambios de forma son pocos por sesión: en la
prueba, uno de cada unos 4000.

**En los tests**, la suite entera con `-n 4` en un contenedor como el runner
(Ubuntu 22.04, DejaVu, sin root): 3.10 + 6.11.3 revienta 6 vueltas de 8;
3.10 + 6.9.3, 0 de 7; 3.14 + 6.12.0, 1 de 12. Descartado, con 6.11: el
recolector en el hilo principal y no en los de Qt (lo empeoró, 4 de 4), que
Qt destruya las ventanas que sueltan los tests (3 de 5) y quitar los dos
tests que ponen un filtro de eventos de Python en toda la aplicación (1 de
5). Un reproductor mínimo con un `QScrollArea` cuyo rango cambia no
revienta con ninguna pareja.

**Con 3.14 + 6.12, vaciando un árbol.** El 20 de noviembre de 2026 salió dos
veces en el CI en el árbol USB de Dispositivos, que se vaciaba (`clear()`) y
se rehacía entero con cada USB que entraba o salía. La página sola, con
subconjuntos al azar de los USB del test y `processEvents` tras cada foto,
revienta 3 de 3 vueltas antes de 4000 fotos, con la pila de siempre
(`sendPostedEvents` → `QMetaCallEvent::placeMetaCall` sobre un `QFrame`).
Actualizando las filas, 0 de 3 en 6500 (`DevicesPage._apply_usb`). Es el
primer reproductor que hay, y apunta a vaciar y rehacer el contenido de un
área de desplazamiento.

Lo que falta: la causa, y un reproductor sin silux para bugreports.qt.io.

## Los techos de PySide6

Cada uno es por otra cosa.

**El `<6.10` del compat es de procesador.** Qt 6.10 pasó a compilarse con
`-march=x86-64-v2`, y no en rutas aparte que se eligen mirando la CPU, sino
dentro de funciones normales: `QString`, `QUtf8::convertToUnicode`,
`QPainterPath::quadTo`. En un procesador sin SSE4.1 eso es «Instrucción
ilegal» antes de pintar nada, y el aviso que Qt trae para ese caso no llega
a salir. x86-64-v2 es Nehalem (2008) en Intel y Bulldozer (2011) en AMD: deja
fuera los Core 2, los Atom anteriores a Silvermont (2013), los Athlon II, los
Phenom II y, aunque sean de 2011, los A-series Llano (K10, sin SSSE3 ni
SSE4.1) y los E-series Bobcat (sin SSE4.1), justo la clase de equipo
cuyo dueño quiere saber qué lleva dentro. Lo descubrió un Athlon II X2 250u
ajeno.

**El normal no tiene techo**: se lleva la última que funciona a propósito.
Como lleva 3.14, los dos cierres de arriba no le alcanzan. El rango vive en
`RANGO_PYSIDE` y el CI lo pregunta con `--pyside-range`, así que alcanza
también a sus tests.

**`pyproject.toml` no le pone techo a PySide6**, con una excepción. No es su
trabajo decidir qué Qt corre en la máquina de otro, y quien instala desde el
código fuente casi siempre usa el PySide6 de su distribución, que no lee los
extras. La excepción es un cierre reproducido y limitado a donde se cae: el
extra `gui` pide `PySide6<6.11` con `python_version < '3.12'`: `<6.12` por lo
de `None` (2000 llamadas a `lineTo`: −2001 con 6.12.0, 0 con 6.11.3), y `<6.11` por
el cierre de arriba. Desde 3.12 las dos funcionan.
El `<6.10` del compat, que es de procesador y no de cierre, no entra.

## Las guardas del procesador

La guarda está en dos sitios, porque la pregunta se responde distinto según
de dónde se arranque. En el AppImage está en el AppRun, en shell, y es
**exacta**: el empaquetador lee el desensamblado de lo que acaba de meter y
le pasa las banderas que encontró. Desde el código fuente está en
`ui/guarda.py`, corre antes de importar Qt y es **una regla**, no una medida:
de 6.10 en adelante se pide x86-64-v2, porque leer el ELF del Qt del sistema
en cada arranque costaría más que arrancar. Como es una regla puede
equivocarse (una distribución es libre de compilar su 6.10 para x86-64 a
secas), así que `SILUX_SIN_GUARDA=1` la desactiva. Las dos miran la misma
lista de cinco banderas y hay un test que no las deja separarse.

## El icono del archivo

Los gestores de archivos sacan el icono de un AppImage de su `.DirIcon`, no
del SVG de la raíz: el miniaturizador de KDE (`appimagethumbnail`, de
kio-extras, con libappimage) solo lee ese. El empaquetador dibuja `silux.png`
de 256 px desde el SVG con el Python y el Qt del propio AppDir, y `.DirIcon`
apunta a él; el SVG se queda para los menús. Si no sale de 256 px no se
empaqueta, y el CI lo extrae de cada AppImage y lo comprueba.

En Arch y derivadas, libappimage es una dependencia opcional de kio-extras:
sin ella Dolphin no enseña el icono de ningún AppImage.

## La marca de construcción

Cada copia lleva dentro de qué commit salió: debajo de la versión, en
`--version` y en la cabecera del informe. Lo escribe el empaquetador en
`silux/_build.txt` (dentro del AppImage no hay repositorio al que preguntar) y
desde el código fuente se lee de git en vivo. Un `+` al final avisa de que esa
copia tenía cambios sin guardar. Nace de que las capturas que manda la gente no
decían de qué versión eran, y un fallo ya corregido se investigaba dos veces.

## Qué dice `pyproject.toml` y qué no

Su clasificador `Operating System :: POSIX :: Linux` es la casilla donde PyPI
archiva Linux, no una promesa: un BSD o un macOS son POSIX y ahí no hay
sysfs, ni hwmon, ni ioctl de DRM. Tampoco sabe nada de glibc. Desde el código
fuente los requisitos son Python 3.10, un kernel Linux (5.15 o posterior,
[kernel.md](kernel.md)) y PySide6 para la ventana; la glibc y el juego de
instrucciones son de la copia que se reparte, porque se los lleva dentro.
