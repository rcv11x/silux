# Cómo está hecho Silux

Qué hace cada parte, cómo viaja un dato desde el kernel hasta la pantalla,
las reglas que sostienen el diseño y cómo se ejecuta cada cosa. Se puede leer
entero o saltar a lo que interese.

- [Cómo se ejecuta cada cosa](#cómo-se-ejecuta-cada-cosa)
- [Cómo viaja un dato](#cómo-viaja-un-dato)
- [Las reglas, con su porqué](#las-reglas-con-su-porqué)
- [El reparto, comentado](#el-reparto-comentado)
- [Por qué no hace falta un compilador](#por-qué-no-hace-falta-un-compilador)
- [Los drivers que faltan](#los-drivers-que-faltan)
- [Familia, modelo y la firma CPUID](#familia-modelo-y-la-firma-cpuid)
- [El SPD: a cuánto puede ir la memoria](#el-spd-a-cuánto-puede-ir-la-memoria)
- [La placa base y el chipset](#la-placa-base-y-el-chipset)
- [El árbol de sensores](#el-árbol-de-sensores)
- [Las dos formas de contar la memoria usada](#las-dos-formas-de-contar-la-memoria-usada)
- [La base de datos de procesadores](#la-base-de-datos-de-procesadores)
- [Los equipos volcados](#los-equipos-volcados)
- [El informe de fallos](#el-informe-de-fallos)
- [Instalación en el escritorio](#instalación-en-el-escritorio)
- [El actualizador](#el-actualizador)

Los permisos y el ayudante tienen su propio documento,
[privilegios.md](privilegios.md); el AppImage, [empaquetado.md](empaquetado.md).

## Cómo se ejecuta cada cosa

El entorno de desarrollo se monta con [uv](https://docs.astral.sh/uv/), que
trae Python, PySide6 y pytest:

```bash
uv sync --extra gui
uv run python -m silux.ui.app           # la interfaz
uv run python -m silux.cli              # el volcado en terminal
uv run python -m silux.cli --json       # todo en JSON, para otros programas
uv run python -m silux.cli --sensors    # el árbol de sensores
uv run python -m silux.cli --report FICHERO   # el informe para un fallo
```

La suite, en dos pasadas como en el CI: los tests que comparan medidas de
rendimiento van solos.

```bash
QT_QPA_PLATFORM=offscreen uv run pytest -n 4 -m "not a_solas"
QT_QPA_PLATFORM=offscreen uv run pytest -m a_solas
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -t .   # sin instalar nada
```

Cada proceso de la suite carga Qt: una sola suite a la vez y `-n 4` como
mucho. Los tests corren en una carpeta temporal propia y no tocan la
configuración ni el historial de quien los ejecuta.

Capturas sin pantalla, con lo que se fuerce por la línea de órdenes solo para
esa ejecución (no se guarda en los ajustes):

```bash
QT_QPA_PLATFORM=offscreen python3 -m silux.ui.app \
  --screenshot sensores.png --page Sensores --dark --compact --size 900x680
```

Acepta además `--font-scale`, `--accent`, `--anonymous` y `--samples N` (con
`--interval 1`, `--samples 65` captura tras un minuto de gráficas). Una
sección que el equipo no tiene (Batería en un sobremesa) sale con código 2.

Las herramientas de `tools/`:

```bash
python3 tools/gen_cpu_db.py            # regenerar la base de datos de procesadores
python3 tools/gen_memory_limits.py     # el máximo de memoria por modelo
python3 tools/gen_intel_specs.py --write CARPETA  # cuándo salió cada Intel, de las páginas de ARK guardadas
python3 tools/gen_lang.py --write      # poner al día los archivos de idioma
python3 tools/measure_cpu_reference.py --write  # el equipo de referencia de la prueba de procesador (= 1000)
python3 tools/add_cpu_result.py INFORMES      # la Estándar de esos informes, a la tabla de «Comparación»
python3 tools/install_desktop.py       # entrada de menú del código fuente
python3 tools/volcar_gpu.py            # lo que publica el kernel de cada gráfica
python3 tools/volcar_equipo.py NOMBRE  # este equipo, anonimizado, a tests/fixtures/equipos/
python3 tools/montar_equipo.py NOMBRE ORDEN…   # ejecutar algo con un volcado montado
python3 tools/importar_informe.py INFORME NOMBRE  # el anexo de un informe, a volcado
python3 tools/comprobar_privacidad.py  # antes de publicar nada
python3 tools/medir_consumo.py         # lo que gasta, contra sus objetivos
python3 tools/capturas_readme.py       # las capturas del README, cuando cambia lo que enseñan; en reposo
python3 tools/build_appimage.py --container    # el AppImage que se reparte
python3 tools/probar_en_minimo.py --container  # la suite en Python 3.10
python3 tools/agitar_ventana.py --ventanas 6   # la ventana cambiando de forma sin parar
```

## Cómo viaja un dato

```
kernel (/sys, /proc, ioctl, CPUID)       ayudante root (SMBIOS, MSR, SMART, PMU)
          │                                        │ por un socket, tras pkexec
          ▼                                        ▼
   providers/*  ──── escriben en un Draft mutable ─────
          │
   Collector.snapshot()   lo estático se lee una vez y se clona;
          │               lo dinámico, en cada muestra
          ▼
   Snapshot congelado     números, nunca texto
          │
   ui/sampler.py          un QThread: nada se lee en el hilo de la interfaz
          │  señal `sampled`
          ▼
   MainWindow._on_sample → _distribute
          │                   la página a la vista: `apply(foto)`
          │                   las demás con gráficas: `record(foto)`
          ▼
   render.py              el único sitio donde un número se vuelve texto
```

Cada proveedor (`providers/`) lee una fuente y no conoce a los demás. Declara
si es estático (el modelo del procesador) o dinámico (su temperatura), y si
no puede trabajar dice por qué con un `Note`. El `Collector` los llama en un
orden que importa y que está comentado en `collector.py`: algunos completan
lo que dejó otro.

La foto que sale (`Snapshot`) es inmutable. La ventana guarda la última y la
pasa a la página abierta, que compara y repinta lo que cambió. Las páginas
que no se ven no se pintan: solo guardan su historia para que la gráfica esté
llena al volver.

Lo que cuesta memoria de forma permanente va en otro proceso que muere al
contestar: OpenGL, Vulkan, OpenCL y VA-API se preguntan en un hijo
(`gpuapi.query()`), y la prueba de memoria corre en otro
(`memtest.py`, que reserva un gigabyte y lo suelta al acabar).

Lo que solo puede leer el administrador lo lee un ayudante mínimo que se
lanza con `pkexec` y habla con el programa por un socket; cómo y por qué, en
[privilegios.md](privilegios.md).

## Las reglas, con su porqué

No son preferencias de estilo. Cada una viene de un problema concreto:

1. **El modelo guarda números, no texto.** `freq_hz: int`, nunca
   `"2.90 GHz"`. Todo el formateo vive en `silux/render.py` y ocurre al
   pintar. De ahí salen gratis la salida JSON, las gráficas y unos tests que
   comparan cifras. Vale igual para cualquier decisión: si ya hay una función
   que decide algo, no se reimplementa al lado.

2. **`Snapshot` es inmutable.** Los proveedores escriben en un `Draft`
   mutable y este se congela. La interfaz compara fotos y repinta lo que
   cambió.

3. **`cpu.types` es una lista desde el primer commit.** Cualquier Intel de
   12.ª en adelante tiene núcleos P y E con cachés y frecuencias distintas.
   Asumir «una CPU, un juego de valores» obliga a reescribirlo todo después;
   `tests/test_sysfs.py` monta un sysfs falso de un i7-12700K y comprueba el
   reparto.

4. **Nada se lee en el hilo de la interfaz.** `silux/ui/sampler.py` es un
   QThread; ahí dentro se fija la afinidad para CPUID y ahí se abre el
   diálogo de polkit, que bloquea.

5. **Cuando falta un dato se explica.** Un `Note` con su motivo (permisos,
   driver, base de datos, hardware) en vez de esconder la sección, y cada
   página enseña solo sus notas. Lo que no existe en ese hardware no se pinta
   con guion: se esconde y se nombra al pie. Lo que falta por permisos lleva
   un candado, que es otro estado: tiene arreglo.

6. **Los widgets que se refrescan a menudo reutilizan.** Crear widgets en
   cada muestreo dejaba miles vivos y hacía crecer la memoria medio megabyte
   por minuto. `ChipRow` y `Table` reescriben el texto de lo que ya existe;
   hay tests que lo vigilan.

7. **Presupuesto: 200 MB de memoria, con aviso por encima de 180, y unos
   pocos por ciento de un núcleo.**
   Las cifras, cómo se miden y qué se arregló para llegar, en
   [rendimiento.md](rendimiento.md); las comprueba `tools/medir_consumo.py`.
   Lo que no se ve no se pinta.

8. **Lo que cueste memoria de forma permanente, en otro proceso.** Preguntar
   a OpenGL, Vulkan y OpenCL carga sus drivers: 118 MB de residente, de los
   que 83 son de rusticl arrastrando LLVM entero para decir «OpenCL 3.1». De
   regalo, un driver que revienta solo se lleva al hijo.

9. **La interfaz responde al momento.** Lo que cambia (permisos, un disco que
   se conecta, un dato que aparece o desaparece) se ve en la página abierta
   sin salir y volver. Lo comprueba `tests/test_al_momento.py`: una página
   abierta que recibe una foto queda igual que montada directamente con ella.

## El reparto, comentado

```
silux/
├─ model.py        dataclasses congeladas: Snapshot, CpuType, Sensor, Board…
├─ render.py       ÚNICO sitio donde un valor se convierte en texto
├─ collector.py    orquesta los proveedores; su orden importa y está comentado
├─ cli.py          volcado en terminal, JSON, sensores e informe
├─ options.py      la ayuda de la línea de órdenes, traducida
├─ report.py       el informe corto en Markdown
├─ privacidad.py   qué identifica a alguien: lo usan el informe y las capturas
├─ free_text.py    los nombres que alguien puso (discos, volúmenes, carpetas) en
│                  un texto libre: una sola regla para el informe y el volcado
├─ kernel_log.py   qué puede salir de un error del kernel en lo anónimo, y los
│                  mensajes cuyas palabras se conocen (kernel_messages.py)
├─ desktop.py      la entrada de menú y sus iconos
├─ uninstall.py    lo que quita «Desinstalar Silux…»: solo los archivos que
│                  escribe Silux, por su nombre
├─ presence.py     si hay otra ventana de Silux abierta: un archivo bloqueado
├─ kernel.py       qué dato es de qué versión del kernel (kernel.md)
├─ harmless_errors.py  los mensajes de error del kernel que no son un fallo, con
│                  la línea de Linux que lo demuestra
├─ settings.py     preferencias en ~/.config/silux
├─ tracking.py     mínimos, máximos y medias por sensor
├─ lone_readings.py  las lecturas sueltas de un chip de la placa, fuera de
│                  los extremos y de la gráfica
├─ charts.py       la historia de las gráficas, fuera de los widgets: la
│                  guarda la ventana y no se pierde al rehacer las páginas
├─ throttling.py   desde cuándo lleva frenándose algo, y por qué
├─ registro.py     graba la sesión a un CSV
├─ failures.py     los fallos de Silux, con su traza: al informe y al registro
├─ logfile.py      el registro de fallos (silux.log), lo que la ventana dice
│                  en la terminal y la traza de una caída, que recoge el
│                  siguiente arranque
├─ i18n.py         el idioma de la interfaz; el original es el español
├─ sysroot.py      leer un equipo volcado en vez del de verdad
├─ volcado.py      volcar este equipo, anonimizado: lo usan tools/ y el anexo
├─ annex.py        el anexo del informe: el volcado en texto, y de vuelta
├─ system_env.py   el entorno de un programa del sistema, sin lo que añade el
│                  AppImage: todo lo que Silux lanza pasa por ahí
├─ rawcpuid.py     CPUID desde Python, sin root (mmap + ctypes)
├─ features.py     tabla declarativa de banderas de CPUID
├─ gpuapi.py       OpenGL, Vulkan, OpenCL y VA-API, en otro proceso
├─ amdgpu.py, i915.py   ioctl DRM de cada fabricante
├─ nvml.py         NVIDIA propietaria, que no publica nada en sysfs
├─ nvml_record.py  cada llamada a NVML con lo que contestó, grabada en el
│                  volcado y contestada desde él al montarlo
├─ gpumetrics.py   telemetría del firmware AMD: por qué se frena la tarjeta
├─ edid.py         la chapa del monitor, con sus extensiones CTA-861
├─ spd.py          el chip de identificación de la RAM (DDR4 y DDR5)
├─ smart.py        el diagnóstico de los discos
├─ drivedb.py      la base de discos de smartmontools: qué guarda cada familia
│                  de SATA en sus atributos (la vida, la unidad de lo escrito);
│                  la de Silux o la del sistema, la más nueva
├─ pciids.py       nombres de dispositivos PCI desde la base del sistema
├─ cputest.py      la prueba de procesador: el render en otro proceso, sus
│                  condiciones y su puntuación frente a la referencia
├─ cpu_ranking.py  la tabla de «Comparación»: la Estándar de otros procesadores
├─ membench.py     la medida sencilla de la memoria, sin el módulo nativo
├─ memtest.py      la prueba de memoria: lanza el módulo nativo
│                  (native/silux_bench, en Rust) en otro proceso y lee su curva
├─ disktest.py     la prueba de disco: qué hay debajo de una carpeta, y
│                  las pruebas, sus vueltas y sus pausas, en otro proceso
├─ childrun.py     lanzar una prueba en un proceso hijo y leer lo que dice
├─ heap.py         malloc de glibc: lo libre, devuelto al sistema
├─ saved.py        el historial de una prueba, que no pierde lo que guardó
│                  una versión más nueva ni pisa un archivo que no entiende
├─ history.py      dónde se guarda lo de este equipo: pruebas e informes
├─ updates.py      buscar una versión nueva y sustituir el AppImage
├─ report_upload.py  «Enviar»: el informe anónimo, a mi servidor
├─ providers/      una fuente cada uno; ninguno conoce a los demás
├─ privileged/     el ayudante root mínimo (que carga los módulos de una
│                  lista blanca fija), su cliente y el instalador
├─ db/             cpu_ids.json e intel_specs.json (generados),
│                  sockets.json y families.json, memory_limits.json,
│                  cpu_bench.json (la referencia de la prueba de
│                  procesador), cpu_ranking.json y lang/
└─ ui/             tema, hilo de muestreo, una página por sección
```

Algunos proveedores, por lo que no es obvio de su nombre:

- `msr_voltage.py` pregunta el voltaje del núcleo al propio procesador, que
  es el único sitio donde está en cualquier equipo: los sensores de placa lo
  publican sin etiquetar.
- `imc.py` lee del PMU del controlador de memoria cuánto tráfico mueve ahora
  mismo. Es un sensor, no una prueba.
- `cppc.py` saca de ACPI CPPC, además de los relojes, **lo bien que salió
  cada núcleo de la oblea**: el firmware lo publica y el planificador lo usa
  para mandar ahí el trabajo de un hilo suelto. Sale con estrellas en la
  rejilla de núcleos de la página de CPU.
- `pci.py` da la plataforma (IOMMU, virtualización, BAR por encima de 4 GB) y
  el enlace de cada pieza PCIe, que se lee en cada muestra porque cambia solo.
- `devices.py` lista USB, sonido, cámaras y Bluetooth. No abre nunca un
  número de serie ni una dirección.
- `hdaudio.py` nombra los códecs de sonido por sysfs (`vendor_name` y
  `chip_name`) **sin abrir `/proc/asound/cardN/codec#M`**: el kernel construye
  ese archivo preguntándole al códec y lo despierta, y un códec HDMI despierta
  con él a su gráfica. Solo un volcado viejo, sin la lista del bus, lee
  `codec#M` como antes.
- `cpuidle.py` da el tiempo en cada estado de reposo, restando dos lecturas.
- `devicetree.py`, `thermal_zones.py`, `soc_gpu.py` y `board_net.py` son lo que
  cuenta el kernel de una placa que describe un device tree. En un equipo con
  ACPI, como cualquier PC, no leen nada.
- `raspberry_pi.py` lee el aviso de voltaje del kernel. `pi_firmware.py` le
  pregunta al firmware de una Raspberry Pi, y es el único que habla con uno:
  por el mismo sitio se le dan órdenes, así que solo salen las preguntas de una
  lista cerrada, comparadas enteras antes de abrir el dispositivo.
- `wifi.py` da el enlace de cada Wi-Fi y el máximo de la tarjeta, con
  `silux/nl80211.py`, que habla con el kernel como `iw`. También tiene su lista
  cerrada, de tres preguntas. El nombre de la red y la dirección del router
  llegan en las mismas respuestas y no salen de ahí.

En `ui/`, `widgets.py` son las primitivas que usan varias páginas; el widget
que solo monta una vive en su propio módulo (`sensortree`, `corematrix`,
`cachemap`, `renderview`, `memory_bar`, `steady_figures`), porque mezclados no
se puede mirar la lista antes de escribir uno nuevo. `full_report.py` monta las páginas sin pantalla para
sacar de ellas el informe; `guarda.py` corre antes de cargar Qt y, si el
procesador no da para él, lo dice y no abre; `tarjeta.py` es la imagen del
equipo para pegar en un chat, ya anonimizada.

**Un clic en un valor lo copia**, en las fichas y en las tablas. Se copia el
texto entero y no el que se ve: la fila que no cabe y sale con puntos
suspensivos es justo la que hace falta copiar. Un guion no se copia.
**«Copiar como texto»**, en la barra de estado (y Ctrl+Mayús+C), copia la
página entera que se ve, como la escribe el informe y siempre anónima: lo
primero que se pide en un hilo de ayuda.

## Por qué no hace falta un compilador

Casi todo es leer archivos de `/sys` y emparejar identificadores contra una
tabla, y eso no necesita nada nativo. Donde sí hace falta, va como bytes
dentro del propio programa y no como algo que haya que compilar:

- **`CPUID`**, en `silux/rawcpuid.py`: veinte bytes de código máquina escritos
  en una página anónima, marcada como ejecutable y llamada con `ctypes`.
- **La latencia de la memoria**: la mide el módulo nativo en Rust
  (`native/silux_bench/`, ver [prueba-de-memoria.md](prueba-de-memoria.md)).
  Sin él, `silux/membench.py`: doce bytes que persiguen punteros (cada
  lectura da la dirección de la siguiente), montados con la misma
  `rawcpuid.executable_page`. Con lo que trae la biblioteca de C no se
  llega: los accesos sueltos se solapan y la latencia se esconde detrás del
  paralelismo.

Los dos van comentados instrucción a instrucción, y ninguno necesita
compilador, que es lo que permite que funcionen igual dentro de un AppImage.
El ancho de banda de lectura de la RAM se mide con `memchr` de la biblioteca
de C, en otro proceso.

## Los drivers que faltan

El límite de un monitor en Linux no es lo que el programa sepa leer: es qué
módulos tenga cargados el kernel. Una placa sin su driver de Super I/O no
publica ni un ventilador ni un voltaje, por muy bien que se lea
`/sys/class/hwmon`.

Por eso Silux no se limita a enseñar lo que hay: **detecta lo que falta** y
dice cómo cargarlo (`drivetemp` para la temperatura de los discos SATA, por
ejemplo). Para el Super I/O remite a `sensors-detect` en vez de proponer un
módulo concreto: cargar el que no es puede devolver lecturas falsas, y eso es
peor que no dar ninguna.

## Familia, modelo y la firma CPUID

CPUID reparte la familia y el modelo entre un campo base y otro extendido:
cuando los cuatro bits del campo original se agotaron, se añadieron los
extendidos y hay que recomponerlos. Por eso un i5-10400 tiene un «modelo
base» de 5 que por sí solo no significa nada, mientras Intel lo llama
modelo 165.

Se enseña lo que publica el fabricante, como «familia 6, modelo 165 (0xA5)», y una
fila con la firma en crudo, `0x000A0653`, cuyo globo desglosa de dónde sale
cada valor.

## El SPD: a cuánto puede ir la memoria

La tabla SMBIOS dice a qué velocidad **va** la memoria. El chip SPD que lleva
cada módulo dice a cuánto **puede** ir. Son datos distintos, y la diferencia
es lo que la gente busca: un módulo catalogado a 3200 que funciona a 2667.

Se lee **sin permisos**: en cuanto el kernel carga `ee1004` (DDR4) o
`spd5118` (DDR5), el chip queda accesible en el bus SMBus. Si no está cargado,
se avisa como cualquier otro driver que falte.

Dos detalles del formato que es fácil leer mal, y que por eso tienen test:

- **Los tiempos van en dos partes**: una gruesa en unidades de 125 ps y un
  ajuste fino con signo. Ignorar el fino convierte un CL22 en un CL21.
- **El código JEDEC de fabricante no es un número de banco**, sino cuántos
  códigos de continuación lo preceden, ambos con bit de paridad. Leerlo como
  un entero da bancos inexistentes y ningún fabricante.

La estructura de los perfiles XMP no la publica JEDEC y lo que circula viene
de ingeniería inversa, así que todo perfil decodificado pasa un filtro de
plausibilidad: si la velocidad o la latencia salen absurdas, se descarta. Es
preferible no enseñar un perfil a enseñar uno inventado.

Los tests usan volcados reales de módulos (con el número de serie a cero) en
`tests/fixtures/`. Un volcado de verdad vale más que cualquier tabla
sintética: los desplazamientos de este formato no fallan cuando se leen mal,
solo enseñan otra cifra.

## La placa base y el chipset

El chipset no sale de ninguna base de datos propia: **el puente LPC/eSPI del
bus 0 es el chipset**, y `pci.ids` (que ya está instalado en cualquier
distribución) le pone nombre. De «H510 Chipset eSPI Controller» se extrae
«Intel H510», que es como lo llama todo el mundo. En AMD el puente no lo
dice, y `providers/dmi.py` lleva una lista de chipsets por generación.

Los fabricantes dejan campos SMBIOS sin rellenar con textos de fábrica:
«Default string», «To be filled by O.E.M.», «System manufacturer». Se
filtran: enseñarlos como si fueran datos es peor que no enseñar nada. Lo
vigila `tests/test_nada_en_bruto.py` con cada volcado, junto con las razones
sociales («Micro-Star International Co., Ltd.» sale «MSI»).

## El árbol de sensores

La página de Sensores los presenta como HWMonitor y HWiNFO: un árbol por
aparato, cada rama una magnitud, y las columnas que importan (actual, mínimo,
máximo, media y el último minuto).

Los nodos se llaman como el aparato, no como el chip: «AMD Ryzen 7 5800X3D»
en vez de «k10temp», el modelo de la placa en vez de «it8688». Un árbol que
obliga a saber qué es cada driver no se lee.

Bajo el procesador conviven sensores de tres orígenes (el chip de
temperaturas, los contadores RAPL y `cpufreq`), porque en un monitor lo que
importa no es de dónde sale el dato sino a qué pertenece.

## Las dos formas de contar la memoria usada

Hay dos, y mezclarlas produce barras que mienten:

- **Usada** = total − disponible. Es la definición de `free`: «cuánta no
  podría recuperar aunque quisiera». Incluye la parte de la caché que no es
  recuperable, como tmpfs y la memoria compartida.
- **Aplicaciones** = total − libre − buffers − caché recuperable. Es la que
  permite dibujar una barra cuyos trozos suman exactamente el total.

La primera sale siempre algo mayor. La diferencia no es un error: es la caché
que el kernel no puede devolver. La página enseña las dos, y la barra usa la
segunda.

## La base de datos de procesadores

Ni el nombre en clave, ni el nodo de fabricación, ni el socket se pueden
deducir del hardware: son tablas que alguien mantiene. Silux no las escribe a
mano, las **genera**:

```bash
python3 tools/gen_cpu_db.py          # clona o actualiza libcpuid y CPU-X y regenera
python3 tools/gen_cpu_db.py --offline
python3 -m silux.cli --db-info       # de qué commit salieron los datos
```

`silux/db/cpu_ids.json` sale de las tablas de identificación de libcpuid y de
la tabla de sockets de CPU-X. El emparejado (puntuar cada fila por cuántos
campos coinciden y quedarse con la mejor) está reimplementado en
`silux/db/__init__.py` con los mismos pesos que libcpuid.

`silux/db/sockets.json` y `families.json` se editan a mano. Cubren por
microarquitectura en vez de por modelo, así que una regla vale para una
generación entera.

## Los equipos volcados

Un arreglo no se da por bueno con lo que dice la máquina donde se escribe.
`tools/volcar_equipo.py NOMBRE` (el código, en `silux/volcado.py`) copia en
`tests/fixtures/equipos/NOMBRE/` lo
que el `Collector` lee de `/sys`, `/proc` y `/etc` (lo decide el `Collector`
ejecutándose, no una lista), graba en `grabado.json` lo que no sale de un
archivo (CPUID, ioctl, las APIs gráficas) y lo anonimiza. Con
`SILUX_SYSROOT` apuntando ahí, todos los proveedores leen ese equipo:
`sysroot.path` traduce cada camino y `sysroot.recorded` devuelve lo grabado.

**Desde la terminal, un volcado se monta con `tools/montar_equipo.py NOMBRE
ORDEN…`**, no apuntando la variable a la carpeta del repositorio: git no
guarda carpetas vacías y un volcado tiene muchas que cuentan (el
`drm/renderD128` de una gráfica). La herramienta usa el mismo `montado()` que
los tests.

`tests/test_equipos.py` monta el `Collector` contra cada volcado y comprueba
lo que vale para cualquier equipo; lo que solo vale para uno va en el test
del arreglo, con el volcado donde se vio.

**El de otro equipo llega en su informe.** El informe completo acaba con un
anexo (`annex.py`): el mismo volcado, hecho en otro proceso y escrito en texto
carpeta a carpeta, que se puede leer antes de mandarlo.
`tools/importar_informe.py INFORME NOMBRE` lo convierte en
`tests/fixtures/equipos/NOMBRE/`, pasándolo antes por lo que
`tools/comprobar_privacidad.py` mira en un volcado. El anexo lleva lo que se
lee sin permisos: lo del ayudante está propuesto, no hecho. `manifiesto.json` dice qué no se
pudo grabar: NVML, lo que lee el ayudante y lo que sale de restar dos
lecturas. Qué equipos hay volcados, en [equipos-probados.md](equipos-probados.md).

Un informe lo puede mandar cualquiera, así que el importador desconfía de él:
- solo lo acepta si el número de compilación de su título es un commit de
  este repositorio;
- el anexo no escribe nada fuera del volcado: ninguna carpeta a través de un
  enlace, y ningún enlace que, seguido a través de los demás, salga;
- en el primer nivel solo puede haber lo que tiene un volcado, y en ningún
  nivel nada de git (`.git`, `.gitignore`…);
- tiene topes, leídos antes de escribir nada: 50 000 rutas, 40 niveles,
  rutas de 1024 caracteres y 20 MB.

Las rutas del manifiesto (`vacios`, `sin_leer` e `ilegibles`) también se
quedan dentro: al montar el volcado, una que no sea de Silux o que pase por
un enlace hace que se rechace entero.

El volcado graba lo que el `Collector` lee y, además, lo que hará falta para
los discos aunque hoy no se lea: la cadena de cada dispositivo de bloques
(`holders`, `slaves` y `dm/`), su registro de udev sin identificadores y el
espacio de cada montaje. En el manifiesto, `vacios` son carpetas leídas y
vacías, y `sin_leer` carpetas que están pero cuyo contenido no se grabó; si
Silux pasa a listar una de estas, lo dice `test_dump_block_chain`.

Un proveedor nuevo que lea el sistema sin pasar por `sysroot` lo caza
`test_sysroot`: con una raíz vacía, el `Collector` no puede tocar ni un
camino del equipo de verdad.

## El informe de fallos

```bash
./silux-x86_64.AppImage --report informe.md
python3 -m silux.cli --report informe.md
```

Es lo primero que se pide cuando a alguien algo no le sale. Pide los permisos
al empezar (salvo con `--without-permissions`) y monta las páginas sin
pantalla para copiar de ellas lo que se ve, sección a sección: el informe dice
lo mismo que la ventana, y un test lo compara. Al final van las fuentes que
respondieron, los drivers que faltan y los datos que no se pudieron leer.
`--only` elige secciones (las mismas para el volcado, `--json` y `--watch`),
`--get` saca un solo dato por su ruta en el JSON y `--short` saca el informe
corto, que no monta las páginas.

Si hay una Estándar de la prueba de procesador que se pueda comparar, lleva
también su puntuación y las condiciones en que se tomó: así se juntan medidas
de piezas que no están a mano (`tools/add_cpu_result.py`).

Omite el nombre del equipo, las direcciones y los números de serie (está
pensado para pegarlo en un issue público) y lo dice al terminar. Con
`--with-identifiers` se incluyen.

## El actualizador

`silux/updates.py` es una de las dos partes del programa que salen a la red
(la otra, el envío del informe, abajo): pregunta por la última versión al
abrirse y cuando se pulsa «Buscar ahora». Busca y
descarga en un proceso hijo (`check_in_child`, `install_in_child`), como
OpenGL: `ssl`, `urllib`, `http.client` y `email` no entran nunca en la
ventana, y se ahorran unos MB para toda la sesión.

**Cuándo se conecta:** «Buscar actualizaciones al iniciar» viene encendido,
para que nadie se quede en una versión vieja sin saberlo. Pregunta
tres segundos después de abrirse, una vez. Apagado, solo «Buscar ahora» abre
un socket. Los ajustes de antes de que viniera encendido lo encienden una
sola vez (`check_updates_migrated`); si después se apaga, se queda apagado.

**Lo que no hace nunca:**

- Sustituir nada sin un clic: una versión nueva solo pinta un aviso en la
  barra lateral, que lleva a Ajustes, y allí se pulsa «Actualizar».
- Mandar datos del equipo: la petición lleva una sola cabecera propia,
  `User-Agent: silux/<versión>`.
- Ejecutar algo que no coincide con lo publicado: lo bajado se compara con el
  SHA-256 de `SHA256SUMS` de la misma release; si no está o no coincide, se
  borra y el AppImage queda como estaba.

**A quién se conecta**, solo por HTTPS, también en las redirecciones:

| Paso | URL | Tope |
|---|---|---|
| Buscar | `https://github.com/rcv11x/silux/releases/latest`: solo a dónde redirige | nada se lee |
| Sumas | `…/releases/download/<etiqueta>/SHA256SUMS` | 64 kB |
| Bajar | el AppImage del mismo tipo que el que corre (normal, `-compat` o el de ARM), en la misma carpeta | 400 MB |

**Nunca el de otra arquitectura.** El nombre sale de para qué está hecho el
Python que corre (`own_architecture`), y lo bajado se mira en su cabecera ELF
antes de sustituir nada: si es de otra, se borra. En ARM, si `SHA256SUMS` no
nombra su archivo, la versión ha salido sin él: Ajustes dice que no hay versión
nueva para ese equipo, y no se ofrece ni se baja nada. En x86 no se mira,
porque los dos suyos están siempre.

**Sin la API de GitHub.** Sin cuenta, la API admite 60 consultas por hora y
por dirección. Detrás del NAT de una operadora (CGNAT), mucha gente sale por
la misma, y la búsqueda fallaba una hora seguida. `/releases/latest` y
`/releases/download/` son la web de GitHub, que ese límite no cubre: la
redirección dice la etiqueta, y los archivos tienen siempre el mismo nombre.

**Por qué falló, uno por uno.** Sin red, sin DNS, tiempo agotado, conexión
cortada, conexión segura, el límite de GitHub (con la hora a la que se abre,
si la dice) u otro error HTTP con su código: cada uno con su frase
(`render.update_reason`), decidido por la excepción y nunca por su texto. El
informe lleva la última búsqueda con el detalle técnico.

**Qué cuenta como nuevo:** Silux es rolling release: cada versión se llama
por el día en que se publica (`2026.11.28`) y no hay canales. Cuenta la
release que GitHub marca como la última: la normal más reciente; los
borradores y las *prerelease* no. Las pruebas de antes (`0.4.0rcN`,
publicadas como *prerelease*) se siguen entendiendo para comparar, y
cualquier fecha va por delante de todas.

Las copias que ya hay fuera se actualizan solas a la primera fecha: su
actualizador lee `2026.11.28` como una versión final más nueva, en el canal
que tengan elegido, si la release es normal
(`tests/test_date_versions_on_old_updaters.py`, con una copia del
actualizador de cada prueba). Por eso cada versión se publica como release
normal, y la versión es la fecha. Una corrección de una versión publicada,
el mismo día, lleva un cuarto número (`2026.12.8.1`): desde la 2026.12.6
llega directamente, y a las anteriores en dos saltos.

## El envío del informe

`silux/report_upload.py` sube el informe anónimo cuando se pulsa «Enviar» en
su diálogo, y solo entonces: el mismo texto que se ve y que se guarda, con su
anexo, comprimido con gzip, por `POST` a
`https://informes.universolinux.org/v1/informes`. El servidor lo guarda y lo
manda a un canal privado de Discord, y contesta con un número de cuatro
caracteres para hablar del informe sin decir quién lo mandó.

- **Lo mismo que el actualizador:** su HTTPS, comprobado con los
  certificados del sistema; su `User-Agent`, el nombre y la versión, y
  ninguna otra cabecera propia; y sus motivos de fallo. Los del servidor (no
  es un informe, demasiado grande, sin sitio, demasiados envíos con la hora a
  la que se puede volver) llevan sus frases (`render.upload_reason`).
- **En un proceso hijo** (`upload_in_child`), como las búsquedas: el informe
  le llega por un archivo en memoria (`memfd`), porque sus cientos de kB no
  caben en un argumento.
- **Si falla**, la línea del diálogo dice por qué, «Enviar» pasa a
  «Reintentar» y «Guardar archivo…» queda como el botón principal, con el
  enlace a Discord al lado.
- **El servidor está en `server/`:** un archivo con solo la biblioteca de
  Python, detrás de Nginx, y su unidad de systemd. Acepta un informe con su
  anexo, o uno sin anexo que diga por qué al final, como lo escribe
  `annex.section`. `tests/test_report_server.py` le manda por «Enviar» cada
  clase de informe que hace Silux con los volcados, con y sin anexo. Así un
  cambio en un lado que el otro no acepte salta en el CI.

**Cómo se sustituye:** se baja a un temporal en la misma carpeta, se
comprueba la suma, y `os.replace` lo pone en la ruta de `$APPIMAGE`, que es a
donde apunta la entrada de menú. «Reiniciar» lanza el nuevo. Desde el código,
o si la carpeta no se puede escribir, solo se avisa con el enlace a la
release.

**Cómo se prueba de punta a punta sin publicar nada:**
`tools/probar_actualizador.py VIEJO.AppImage NUEVO.AppImage` lanza el AppImage
viejo, con su propio Python, contra un GitHub de mentira
(`tools/actualizador/github_falso.py`, un complemento de mitmproxy) que
publica el nuevo como versión siguiente. Pasa cuatro casos: bien, una suma
que no coincide, una redirección a `http://` y una carpeta de solo lectura; y
en un ARM, uno más: una versión que ha salido sin su archivo. El CI los pasa
con los tres AppImage en cada construcción, y si uno no se actualiza no deja
de qué hacer la release.

## Instalación en el escritorio

```bash
python3 tools/install_desktop.py              # icono y entrada de menú
python3 tools/install_desktop.py --uninstall
```

Todo va a `~/.local/share`, sin root. Los PNG del icono a los tamaños que pide
freedesktop salen de rasterizar el SVG con Qt, así que no hacen falta ni
`rsvg-convert` ni Inkscape. El AppImage hace lo mismo desde Ajustes.

En Wayland el compositor no adivina qué ventana corresponde a qué entrada de
menú: si la aplicación no llama a `setDesktopFileName()`, la barra de tareas
enseña un icono genérico por muy bien instalado que esté el `.desktop`.
