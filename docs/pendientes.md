# Lo que falta

Todo lo pendiente de Silux, en una lista, por zonas. Cada punto dice dónde
está, cuánto importa y qué pasa. Los que llevan un código (F-…) salieron de
una auditoría del código y se buscan por él.

Lo que toca privilegios se describe por su clase de problema y dónde está,
sin los pasos para reproducirlo: este archivo es público.

## Lo más importante


* **Un volcado corregido a mano** · alta · `ryzen5-5600g` (el consumo de su
  RTX 4060). Se cambia por uno nuevo en cuanto llegue un informe de un equipo
  así con la 2026.12.9 o posterior, y se rehacen sus referencias.
* `tools/medir_consumo.py` · alta · mide solo sin pantalla, y así no vio
  que las curvas de Sensores con movimiento fluido gastaban un tercio de un
  hilo en pantalla (sin pantalla daba un 8 %). Tiene que medir también con
  la ventana en la pantalla de verdad, maximizada, con y sin fluido, y
  compararlo con la última versión publicada.
* **El cierre del `QScrollBar` en los tests** · Qt libera dos veces la
  llamada encolada con que un `QScrollBar` avisa de su rango, y el proceso
  muere. Con PySide6 6.11 en Python 3.10 o 3.11 pasa también en la app de
  verdad al cambiar de forma la ventana (dar permisos, conectar un disco):
  `tools/agitar_ventana.py` tumba tres ventanas de seis en diez minutos. Los
  AppImage no lo llevan y el `pyproject` pide `<6.11` en Python < 3.12. En
  los tests sale todavía, raro, con 3.14 + 6.12.0: una vuelta de 32 de la
  suite entera en un contenedor. Falta la causa y un reproductor sin Silux
  para bugreports.qt.io. Lo descartado y cómo se mide, en
  [empaquetado.md](empaquetado.md#el-cierre-del-qscrollbar-pyside6-611-en-python-310-y-311).
  El 20 de noviembre de 2026 salió dos veces en el CI (3.14 + 6.12) en el
  árbol USB de Dispositivos, justo después de `self.usb.clear()`. Ese día se
  reprodujo fuera de los tests: la página sola, vaciando y rehaciendo el árbol
  con subconjuntos al azar de los USB del test y `processEvents` tras cada
  foto, revienta 3 de 3 vueltas antes de 4000 fotos, con la misma pila
  (`sendPostedEvents` → `QMetaCallEvent::placeMetaCall` sobre un `QFrame`).
  Actualizando las filas en vez de vaciar el árbol, 0 de 3 en 6500. Con la
  ventana entera y su bucle de eventos, el código viejo no cayó en 4
  ventanas de cinco minutos: en la app puede pasar, pero raro. Sigue
  abierto en el resto: es el primer reproductor, y apunta a vaciar y rehacer
  el contenido de un área de desplazamiento.
* **`ui/pages/cpulive.py`** · media-alta · compone los relojes a mano en vez
  de con `render.hz`: 576 MHz sale «0.58 GHz» y un bus de 100 MHz «0.10 GHz».

* **El recuento de subtests varía** · baja · con el mismo código, la suite
  dio 62 798 en una ejecución y 62 822 en las demás. Algún test recorre algo
  que cambia de una vez a otra, y eso le quita valor a comparar el recuento
  con el de la última ejecución. Falta encontrar cuál (`-v` en dos
  ejecuciones y comparar los SUBPASSED por test).
* **Un test de CPU que falló una vez** · baja · el 13 de diciembre, con
  `-n auto -m "not a_solas" -k "cpu or hybrid or turbo or cppc or frequency"`
  sobre `version-12-14` (`07b09450`), uno falló y 645 pasaron; su nombre no
  se guardó (solo se miró la última línea). Las dos veces siguientes, con el
  mismo código, y tres suites enteras pasaron. Si vuelve: la salida entera a
  un archivo (`> archivo 2>&1`, nunca solo `tail`), y su nombre aquí.

## Para la versión siguiente, ya decidido

Decidido el 28 de diciembre de 2026. Casi todo cambia también x86, así que cada
punto lleva su test, su revisor y los volcados antes y después.

* **Los núcleos apagados**: con uno apagado a mano, Silux dice un núcleo menos
  y no avisa. Dirá «10 núcleos» y «1 apagado». `/proc/softirqs` tiene una
  cuenta de cada CPU posible: con cifras, ha funcionado y alguien la ha
  apagado; a cero, no ha arrancado nunca, y ni se cuenta ni se afirma nada.
  Trampa: con el Hyper-Threading apagado, muchos x86 encienden esos hilos un
  instante al arrancar y pueden tener cifras. `smt/control` va antes, y ahí
  faltan hilos, no núcleos.
* **La prueba de procesador en el informe, con varios procesadores**: su fila
  del equipo lleva la marca tal cual y no dice cuántos hay; el resto del
  informe, sí. Cambia el formato del informe: con su revisión.
* **La prueba de procesador, con otros programas ocupándolo casi entero**: dice
  que la cifra es «algo más baja», y puede ser la mitad.
* **La prueba de procesador, cuando el reloj baja**: leer durante la prueba si
  baja `scaling_max_freq` y la diferencia entre lo que pide el kernel
  (`scaling_cur_freq`) y a lo que va (`cpuinfo_avg_freq`); y guardar las
  curvas de temperatura y de ese tope.
* **El tamaño de las cachés de un ARM por SMBIOS** (tipo 7), que el ayudante ya
  trae y Silux no lee. **Ojo:** el único equipo real que se ha mirado, una
  Surface Pro 11, lo rellena con basura, 16 GiB de L1 y de L2. Sin una regla
  que lo descarte, no se enseña.
* **Cambiar de tema o de color en una placa ARM**: en una Orange Pi 5 Pro tarda
  entre 5 y 10 segundos, según quien la probó. Falta medirlo en la Raspberry Pi
  3 B+. Lo que se sabe, en
  [rendimiento.md](rendimiento.md#cambiar-de-tema-de-densidad-o-de-letra): casi
  todo es volver a montar las páginas, y montar solo la que se ve lo bajaría
  mucho.
* **Una NPU o una salida de vídeo que aún salen como gráfica**, en placas que
  nadie ha probado. Donde el dispositivo no cuelga de un nodo del device tree
  (sin `of_node`), Silux no tiene con qué distinguirlo: la NPU de una Khadas
  VIM3, que lleva `etnaviv`, y la salida de vídeo de MediaTek (`mediatek-drm`)
  y Exynos (`exynos-drm`). No vale hacerlo por el driver: en un i.MX8MP,
  `etnaviv` es la gráfica de verdad. Tampoco con el driver cerrado de Mali en
  un RK3588, que no da tarjeta: ahí solo queda la salida de vídeo.
* **El códec de vídeo de un RK3588**: VA-API contesta (HEVC, H.264, VP9 y VP8,
  con el driver de Rockchip), pero por el nodo de la salida de vídeo, y Silux
  solo busca los códecs de una gráfica PCI. Va con el punto del NPU y el códec.
* **Quién comparte cada L2**, aunque no se sepa cuánto mide (`shared_cpu_list`).
* **El NPU y el códec de vídeo de un ARM**: antes, enseñar dónde irían y qué
  dirían.
* **El fabricante de un SSD NVMe, por `pci.ids`**: antes, contar a cuántos
  volcados les cambia y si alguno sale peor.
* **El texto de la memoria soldada**, que habla del SPD «de los módulos». Con lo
  de la LPDDR5 soldada, más abajo.
* **LPDDR5X**: por ahora no. SMBIOS solo tiene un código, el de LPDDR5. Regla
  posible: por encima de 6400 MT/s es LPDDR5X, porque es el tope de LPDDR5
  hasta que JESD209-5B añadió la X, con 8533. Por debajo no se sabe cuál es.

* **Sitios del EDID que no se miran**: la extensión 0x50 (textos traducidos,
  que por la norma podrían llevar un número de serie) y los bloques propios de
  cada fabricante, que no son públicos. Ningún volcado tiene la primera.

## De los informes de las pruebas

Lo que salió de los informes de las pruebas y no se pudo arreglar sin más
datos de su equipo, o quedó por hacer. El volcado llega en el anexo de cada
informe completo (`tools/importar_informe.py`): lleva lo que se lee sin
permisos. Lo que lee el ayudante (SMART, SMBIOS, MSR, RAPL, los contadores de
la memoria) no va: está propuesto, sin decidir. Lo marcado «con el ayudante»
lo necesita.

* **De los informes de la prueba7** (volcados `i5-3330`, `i5-5200u`,
  `i5-8350u`, `core2-p8400`, `celeron-560` e `i7-4710hq`), lo que queda:
  - Memoria · media · con el ayudante: en el T480s, el módulo 1 (Samsung
    M471A1K43BB1-CRC, sin SPD en el bus) es casi seguro la memoria soldada,
    pero la tabla del firmware lo llama SODIMM en «ChannelA-DIMM0» y la regla
    de lo soldado no lo ve. Hace falta su tabla SMBIOS para decidir con qué.
  - Memoria · baja · el chip SPD que el kernel no busca (0x52 con dos
    zócalos) se explica, con la orden para registrarlo a mano, solo con
    permisos: hace falta la tabla del firmware para saber que es un módulo
    en un zócalo y no memoria soldada. Sin permisos, systemd publica esa
    tabla en `/run/udev/data/+dmi:id` (`MEMORY_DEVICE_*`, de su
    `dmi_memory_id`), legible por cualquiera; con eudev o sin udev, no.
    Sería una fuente de los módulos sin permisos, con su número de serie
    tapado en el anexo. La causa, confirmada con el dmesg del Vostro: el
    kernel registró solo 0x50 (`spd`, 256 bytes) y no probó 0x52, porque
    `i2c_register_spd` prueba 0x50 + n por cada zócalo que declara el
    firmware, 0x50 y 0x51 con dos. La orden que da Silux es la correcta.
  - Almacenamiento · media · los atributos SMART estándar de un WD
    (3, 4, 7, 10, 11, 183, 184, 190-193, 196, 200) salen como «propio del
    fabricante»: tienen nombre por defecto en smartmontools (`ata_get_attr_name`).
  - Red · baja · un adaptador Wi-Fi por USB enseña «Ranura PCI: 5-2:1.0», que
    es su ruta USB.
  - Gráficos · baja · la velocidad del enlace DisplayPort de cada monitor solo
    la publica amdgpu en debugfs, que es de root.
  - Gráficos · baja · el modelo comercial exacto de una tarjeta
    (Hellhound, Reaper, Red Devil) no está en pci.ids: para 148C:2435 dice
    «Radeon RX 9070 XT 16GB». Habría que mandarlo a la base de pci-ids.
  - Volcados · baja · `PrivilegedState.supported` mira el pkexec del equipo
    que pasa la suite, no el del volcado: el del P8400 ofrece «dar permisos»
    en los tests aunque en su equipo no haya pkexec.
  - Volcados · baja · el anexo de un informe puede llegar sin `uname`: el
    volcado se queda sin versión del kernel ni nombre del equipo, que
    `/proc/sys/kernel/osrelease` y `hostname` darían. Ningún volcado lo
    enseña ya (el `i7-4710hq` se rehízo con la prueba9).

* **Del ThinkPad T14 Gen 2i** (volcado `i5-1135g7`):
  - Gráficos · media · el pico de 1336648637.3 W en la gráfica del consumo
    de la Iris Xe (glmark2, en batería) no está reproducido: 9 J en unos
    7 ns, pero el valor y su marca viajan juntos en la respuesta del
    ayudante y no se ha encontrado un camino que dé esa ventana. Ningún
    ritmo sale ya de una ventana de menos de medio intervalo
    (`providers/counters.py`), lo imposible se descarta y el informe dice sus
    números (`report.power.discarded`): con el siguiente que lo traiga, si
    fue la ventana o el contador.
* **Del sobremesa con i7-10700F y RTX 4060** (volcado `i7-10700f`, de la
  prueba5):
  - Discos · baja · con el ayudante · el modelo entero por el IDENTIFY de
    `ata_device` (para buscar la unidad en drivedb) está probado aquí con dos
    Seagate y un Crucial; con el A400 de verdad, falta verlo.
* **De los informes de la prueba8** (volcados `celeron-g3900` y `i5-12450h`,
  rehecho):
  - Memoria · media · con el ayudante · los contadores libres del controlador
    del LOQ (`event=0xff,umask=0x20`, dos campos) los abre ya el ayudante,
    que coloca cada campo en sus bits como `perf`. Falta comprobarlo en el LOQ
    contra `perf stat`.
  - Memoria · baja · el SPD de su DDR5 se lee página a página, sin búfer, y
    un volcado guarda la página que se leyó y el error de las demás. El del
    LOQ lleva la página 0 que leyó su dueño con `dd`. Falta ver en un equipo
    así que el volcador copia la página 0 (el test vuelve a volcar el
    volcado montado, que ya la tiene).
  - Gráficos · baja · el modo que tiene puesto cada salida sale de los ioctl
    de modesetting y se graba en los volcados nuevos; los de la suite no lo
    tienen, y lo dicen al pie. El anexo ya lleva el EDID con solo el número
    de serie tapado: falta ver con el EDID real de la tele que la regla del
    tamaño (160 × 90 cm, su 16:9) es la suya.
  - Dispositivos · baja · nombra lo USB por lo que dice el propio aparato
    («802.11n NIC»), no por `usb.ids` como Red; ahora que el anexo guarda
    vendor:product, podría hacerlo igual.
  - Red · baja · con la tarjeta Wi-Fi USB sin modelo, el pie dice «El kernel
    no publica modelo»: el modelo de una USB no lo publica el kernel, sale de
    `usb.ids` o de la tarjeta.
* **De los informes de la prueba10** (volcados `i3-1115g4`, un HP con
  Fedora y GNOME, y `ryzen5-5600g`, con la integrada desactivada en la BIOS
  y una RTX 4060):
  - Batería · baja · la segunda lectura del volcado no guarda la batería:
    la potencia que sale de `energy_now` no se puede comprobar con un
    informe, solo en el equipo.
  - Gráficos · media · las dos RTX 4060 de sobremesa (esta, con el 620, y
    la del volcado `i7-10700f`, con el 595) dan N/A en los tres consumos de
    `nvidia-smi` y salen sin consumo. La tarjeta no tiene sensor: los 53 W
    del búfer de muestras son la estimación del driver, que en reposo marca
    unos 40 W de más ([nvml.md](nvml.md#las-tarjetas-sin-sensor-de-consumo)).
    En vivo sale como «Consumo estimado», pero el volcado `ryzen5-5600g` se
    grabó con una versión que lo daba como consumo, y lo sigue enseñando
    como medido: el volcado guarda lo que concluyó Silux, no lo que contestó
    NVML. Los volcados tampoco graban el búfer: hacen falta informes nuevos
    de las dos para tener el caso entero en la suite.
    El estado P (`GetPerformanceState`) no se graba.
  - Memoria · baja · el HP tiene `uncore_imc_free_running` con eventos de dos
    campos: sirve para probar el ayudante de la prueba11 con el IMC, además
    del Lenovo LOQ con DDR5.
* **De los informes de la prueba9** (volcados `i5-5200u`, `i7-4710hq`,
  `celeron-560`, `i5-8350u` y `core2-p8400`, rehechos; el informe del E6400
  con Mint en sesión live es el mismo equipo y no se vuelca):
  - Gráficos · baja · con una tarjeta dormida no se pregunta a OpenGL,
    Vulkan ni OpenCL hasta que despierte, y la integrada se queda sin su
    versión del driver mientras tanto. OpenGL abre solo la gráfica de la
    pantalla: medir si `glxinfo` o EGL despiertan a la dormida
    (`power/runtime_status`) y, si no, preguntarle ya a OpenGL.
  - Memoria · baja · el E6400 (ICH9M, DDR2) no registra ningún SPD, ni con
    5.10 ni con 6.14: `dmesg | grep -i spd` diría por qué.
* **Del portátil Lenovo LOQ 15IRH8** (volcado `i5-12450h`, de la prueba5):
  - Gráficos · baja · Mesa rechaza la UHD en Vulkan («Vulkan requires
    context isolation»), y desde la prueba6 la fila de Vulkan lo dice con
    ese motivo. Falta saber por qué su i915 no da aislamiento de contextos.
    Y «Versión del driver» y «Tomada del sistema» salen con guion porque
    vienen de esas API: esconderlas y decirlo al pie.
  - Red · baja · «J6C1» como ranura de la Ethernet: es lo que el firmware
    declara en SMBIOS tipo 9, y no le dice nada a nadie.
  - Placa · baja · la cabecera repite el firmware y el TPM de debajo.
  - Sensores · baja · la Wi-Fi sale como dos aparatos.
  - Gráficos · baja · la UHD no da uso por motor porque su PMU no publica
    eventos `*-busy` (solo frecuencia, RC6 e interrupciones). El aviso ya lo
    dice bien.
* **Del portátil Lenovo V130 y del sobremesa con Athlon 3000G** (anexos de la
  prueba5, sin volcado en la suite):
  - Memoria · baja · «Rangos: —» y «Voltaje: —» sin explicar cuando la
    tabla SMBIOS no los trae.
  - CPU · baja · en un Zen sin CPPC ni driver de frecuencia, «Multiplicador»
    y «Bus (BCLK)» salen con guion sin explicar: existen, pero sin CPPC no
    se derivan. Con la base leída de su P0 se podrían derivar (el reloj de
    referencia de Zen es de 100 MHz).
  - Almacenamiento · baja · se propone `drivetemp` aunque SMART ya da la
    temperatura. Y el firmware de un pendrive sale con guion.
  - Red · baja · `lo` sale con «Driver», «Modelo» y «Ranura PCI» a guion
    (también en los volcados de la suite).
  - Volcados · baja · `edid.resolve_vendors` lee el `pnp.ids` de quien
    ejecuta, no el del volcado; y un volcado sin el `name` de un bus i2c
    hace que `_hay_bus_de_memoria` abandone al primer fallo.
* **Del sobremesa con Ryzen 3 4100 y RX 550** (volcado `ryzen3-4100`, de la
  prueba6):
  - Gráficos · baja · el enlace va a x4 de x8 a 8 GT/s: hace falta saber si
    es el ahorro de energía de Polaris o el enlace de verdad. El volcado no
    guarda `pp_dpm_pcie`, que diría qué líneas pide la tarjeta en cada
    nivel.
* **Con la prueba7:**
  - Escritorio · baja · el monitor del sistema de KDE enseña Silux como
    `app.slice/app-@…` cuando se abre el AppImage con doble clic: Plasma
    nombra el *scope* de systemd por la entrada `.desktop` que lanzó, y un
    ejecutable suelto no tiene. `setDesktopFileName` ya está y no lo cambia.
    Abierto desde su entrada de menú sale con nombre. Arreglo posible: al
    arrancar en un `app-@…`, pedir a systemd (por D-Bus, sin permisos) un
    *scope* `app-silux@…` para el propio proceso, como hace Plasma.
* **De la RTX A1000 de portátil** (sin volcado; driver 580.178.04):
  - Gráficos · alta · con Silux abierto la tarjeta no se dormía. Ahora se
    cierra NVML cuando nada más la usa ([nvml.md](nvml.md#que-silux-no-la-mantenga-despierta)),
    pero que fuera la sesión abierta sale del código, no de la tarjeta:
    falta verlo en ella.
  - Gráficos · media · si algo la mantiene despierta sin hacerla trabajar
    (otro programa con NVML abierta, una pantalla externa con el escritorio
    quieto), se lee cada unos 16 s y entre medias sale «sin preguntarle».
  - Gráficos · baja · mientras reposa, la tarjeta pierde lo que solo da NVML
    (su nombre comercial, su memoria): no se guarda de la última lectura.
  - Gráficos · baja · NVML es una sesión para todas las NVIDIA: con una que
    se puede dormir y otra que no, la segunda también deja de leerse
    mientras se espera.
* **Sin volcado, sin hacer todavía:**
  - Gráficos · media · los 36 W de una GTX 1050 Ti en reposo pueden ser
    también la estimación del búfer de muestras: falta un informe suyo que
    diga qué contestó cada vía.
  - SMART · baja · atributos conocidos (4, 192, 193, 196…) salen «propio del
    fabricante», y la temperatura en crudo sale empaquetada (64 427 589 655).
  - Modelo · baja · `dmi._firmware` guarda «BIOS heredada» y «UEFI (64
    bits)» en español: sale así en inglés y en `--json`. Cambiarlo es cambiar
    la API.
  - VM · baja · el historial de Rendimiento de la VM tenía una prueba «15 s ·
    — · — · —»: preguntar si la canceló.
* **Visto al arreglar los informes de la prueba11 y la prueba12** (sin
  volcado):
  - Almacenamiento · media · con una tarjeta metida, un lector por USB que
    marca `rotational` a 0 sale «SSD», no «Flash»: `storage._kind` solo mira
    `removable` cuando `rotational` es 1. Los lectores vacíos ya no salen.
  - Sensores · baja · el chip `thinkpad` da 0 °C en varias sondas (volcados
    `i5-1135g7` e `i5-8350u`) y no se marcan como relleno:
    `hwmon._is_filler` solo mira los Super I/O y las gráficas.
  - Gráficos · baja · en una RX 9060 XT la ficha de la frecuencia dijo
    «memoria 1 MHz» y Relojes «Memoria: 96 MHz»: la ficha cae a la media
    del firmware (`GpuClocks.memory_average_hz`, con la memoria en
    autorrefresco casi todo el tiempo) cuando no hay reloj instantáneo.
    Con el volcado de hoy las dos dicen 912 MHz; falta ver de nuevo el caso.
  - Gráficos · baja · en un i7-12700 salen seguidos dos avisos con el mismo
    título, «Este equipo no lo expone» (la temperatura y el consumo de la
    integrada): juntarlos o darles títulos distintos. Y la ficha del consumo
    lleva el candado de «con permisos» mientras el aviso dice que el contador
    de energía no avanza: no pueden contradecirse.
  - Placa base · baja · en un Ryzen 9 7900 los USB 3 del procesador salen
    «en el procesador» (comparten dispositivo con la integrada) y su USB 2
    «en la placa»: cuelga de otro puente interno del procesador (`00:08.x`).
    Decidirlo pide mirar de qué puente cuelga cada dispositivo. Con la
    integrada desactivada (volcado `ryzen5-9600x`) salen todos «en la placa».
* **De los informes de la 2026.11.28** (volcados `ryzen-ai9-hx370` e
  `i7-6700k`):
  - Gráficos · baja · con la letra máxima a 900 px, «punto caliente 104.0 °C»
    no cabe en su ficha (pide 226 px de 201) y sale recortado: el detalle de
    una ficha es de una línea.
  - Sensores · baja · la 890M da 0 V en `vddnb` y Sensores enseña
    «Northbridge 0.000 V» al lado del núcleo «en reposo»: un raíl del SoC no
    está a 0 V con el equipo encendido.
  - CPU · media · los núcleos Zen 5 y Zen 5c del HX 370 se separan con la
    hoja 0x80000026 de CPUID, pero su volcado se hizo antes de que Silux la
    preguntara: falta un informe suyo con la versión nueva para probarlo con
    sus respuestas de verdad (hoy, con las de la especificación).
* **De los informes de la prueba13** (volcados `ryzen5-9600x`, `i7-6700k`,
  `ryzen9-7900` e `i7-12700`), lo que queda:
  - CPU · media · «Activo 30 %» con el procesador parado: `cpuidle/stateN/time`
    solo avanza cuando el hilo sale del estado, y `cpuidle.residency` cuenta
    como activo el hilo que duerme todo el intervalo. Hay que contrastar cada
    hilo con su tiempo ocioso de `/proc/stat`. Se ve en un Ryzen 7 5700X3D con
    la preferencia de energía en `power`.
  - Sistema · media · «Firmware: 7122.0 s» en el arranque, y «423.8 s» con
    la 2026.11.28: el FPDT de esa placa no se pone a cero al reiniciar, y
    `system._boot` no lee `firmware_start_ns`, donde el firmware apunta su
    propio arranque. Antes, comparar con `systemd-analyze` en el equipo
    (volcado `i7-6700k`, que solo trae `bootloader_launch_ns` y
    `exitbootservice_end_ns`: hay que leer el resto para que un volcado lo
    traiga).
  - Red · baja · el puerto de un puente (`enp14s0` en `br0`) sale «sin
    dirección» y la cabecera «0 de 1 activa»: `NetworkInterface.active` pide
    una IP, y el puerto de un puente no la tiene nunca (volcado `i7-6700k`).
  - Sensores · baja · el porcentaje del ventilador contradice sus RPM: 0 %
    con 1725 RPM en una RX 550 (`pwm1_enable` 2) y 100 % con 0 RPM en una GTX
    1060 con nouveau (volcados `ryzen9-7900` e `i7-6700k`). Gráficos ya decide
    por las RPM.
  - Sensores · baja · la fila del voltaje del núcleo en reposo dice «en
    reposo» con cifras en mínimo, máximo y media.
  - Memoria · baja · la latencia de un perfil del SPD sale con tres
    decimales («16.666 ns») donde otras salen con dos o ninguno. Y sin
    permisos, Inicio no dice el tipo de memoria aunque el SPD lo sepa
    (`home._tipo_de_memoria` solo mira los módulos de SMBIOS).
  - Volcado · media · para más adelante, y toca privilegios (se propone antes
    de escribirlo): lo que el anexo no trae, lo que lee el ayudante (SMBIOS,
    SMART, MSR). Con él se habrían visto la memoria a 6000 MT/s de un 9600X y
    el segundo módulo de un 7900. El anexo del `i7-6700k` salió además sin
    los tiempos de arranque de systemd, sin saber por qué.
  - Volcado · baja · el anexo podría llevar lo que dicen las herramientas de
    referencia en ese equipo (`systemd-analyze`, `sensors -j`, `vulkaninfo
    --summary`, `lsblk -J` sin números de serie), para compararlas en los
    tests sin pedírselas al probador. Lo que lanza Silux va en
    `system_deps.py`, y su salida pasa por el tapado como el resto.

* **Lo que quedaba abierto en la lista de fallos de los informes** (hasta
  la 2026.12.1). Venían de una lista aparte y no se han vuelto a mirar:
  antes de arreglar uno, comprobar que sigue pasando. «Datos» quiere decir
  que hace falta algo del equipo de quien lo vio.
  - Memoria · media · datos · el SPD de una DDR5 no se lee aunque
    `spd5118` está cargado.
  - Memoria · baja · datos · con `i2c_piix4` cargado y sin controlador, el
    aviso del SPD culpa al firmware de reservarse el bus.
  - Gráficos · media · «Memoria prestada al sistema» dice lo contrario de lo
    que es: es la memoria del sistema que toma la gráfica.
  - Gráficos · media · datos · una UHD sale «Sin bibliotecas gráficas» en un
    portátil con NVIDIA.
  - Gráficos · media · volcado · rayas en la ficha de una integrada Raven
    (`smu10`), y «Resizable BAR activo» en ella.
  - Gráficos · media · con Silux abierto, la NVIDIA de un portátil (RTX
    A1000 Laptop) no se duerme; al cerrarlo, se duerme en segundos.
  - Gráficos · baja · datos · en modo solo NVIDIA, la pantalla del portátil
    sale conectada a la integrada.
  - Gráficos · baja · la nota dice que NVIDIA no publica cuánta memoria ve
    el procesador, y NVML la da (BAR1).
  - Gráficos · baja · «BIOS de video: —» y «Chipset: —» en una integrada o
    un SoC, donde no existen.
  - CPU · baja · en un híbrido, «Núcleos lógicos» no dice qué CPU es P o
    E: una marca pequeña en cada casilla.
  - CPU · media · «Base: 900 MHz» en un i5-1135G7 de 2,40 GHz: sale la base
    del TDP reducido.
  - CPU · baja · el voltaje del procesador leído por MSR no está en
    Sensores.
  - CPU · baja · la tabla de procesadores trae «Âµm» en vez de «µm» en
    algunos antiguos.
  - Almacenamiento · media · la partición de intercambio en uso sale «Sin
    montar», y la cabecera no la cuenta.
  - Almacenamiento · baja · «Temperatura: — (ningún disco publica su
    temperatura)» cuando lo que falta son permisos.
  - Inicio · baja · datos · una gráfica sin curva y con una línea al pie («El
    uso, con permisos») no enseña su memoria de vídeo aunque se lea: el pie
    va justo debajo de la cifra y la barra no cabe
    (`_TarjetaResumen.place_beside`). Ningún volcado es así.
  - Pantallas · baja · el panel de un portátil sale con el código del
    fabricante a secas («CMN», «BOE»).
  - Sensores · baja · Sensores da cifras un poco distintas de las de las
    páginas para lo mismo (memoria, consumo, caché).
  - Informe · baja · los títulos de los núcleos P y E y el nombre de la
    segunda gráfica salen pegados a la línea de antes.
  - Textos · baja · textos sueltos por revisar: «1 de estas pruebas se
    midieron», «Wifi», «balance_power» sin traducir.
* **De los informes de la 2026.12.9** (volcados `i5-1135g7-zfs` y
  `atom-n470`), lo que queda:
  - Almacenamiento · alta · los datasets de ZFS no salen en «Particiones
    montadas», y un disco entero en un pool cuenta como «46.6 MB libres» (solo
    la EFI). Hace falta que el volcador guarde los montajes de ZFS y su
    espacio, enseñarlos por pool con el nombre del pool y de los datasets
    tapados en el informe (como `/media/unidadN`), y un volcado nuevo.
  - Memoria · media · con ZFS, el ARC cuenta como «Aplicaciones»: hace falta
    `/proc/spl/kstat/zfs/arcstats` (su `size`) en el volcado para contarlo
    como caché.
  - Gráficos · baja · la GMA 3150 de los Atom Pineview (`8086:a001`, `a011`)
    sale con el nombre genérico de pci.ids. Mesa 25.2.0 solo la llama
    «Pineview M»; «GMA 3150» está en la ficha de Intel de cada modelo.
  - Gráficos · baja · en una integrada sin reloj ni consumo publicados,
    «Frecuencia», «Consumo» y «En reposo» salen con guion en vez de
    esconderse y nombrarse al pie (ocho volcados).
  - Batería · baja · un firmware da el voltaje nominal ×10 (114.54 V en un
    pack de 41 Wh, `atom-n470`). Sin una cota con fuente para el nominal de
    un pack, se enseña.
  - Red · baja · el modelo de un módem WWAN por PCIe: el volcado `i5-1135g7-zfs`
    no guarda los ids de su tarjeta, que Silux no leía antes.
* **De la revisión de las APU y de NVIDIA**, lo que queda:
  - Gráficos y Sensores · baja · en una APU Rembrandt, Phoenix, Hawk Point,
    Mendocino o la de los Ryzen 7000 y 9000 de escritorio, sin poder abrir su
    nodo de render (un contenedor, un usuario sin acceso a
    `/dev/dri/renderD*`) no se sabe la familia, y el voltaje de los núcleos
    sigue saliendo como el de la gráfica. Las Ryzen 4000 y 5000 se reconocen
    por su identificador, y estas no tienen una tabla en el kernel. Propuesto:
    leer la versión del bloque GC en `ip_discovery` y que el volcado la
    guarde.
  - Sistema · baja · el módulo cerrado de NVIDIA (GTX 900 y 1000) escribe el
    mismo mensaje de carga con otro nombre, y seguirá contando como un error.
    Falta un volcado que lo traiga, para tener el texto exacto.
* **De los informes de la 2026.12.23** (volcados `ryzen7-5700u`,
  `ryzen7-5700x3d` y `ryzen5-2500u`), lo que queda:
  - Gráficos · media · la telemetría 2.2 de las APU Ryzen 4000 y 5000 no se
    lee, y el aviso pide un volcado que ya hay (`ryzen7-5700u`,
    `ryzen7-5825u`, `ryzen5-4600h` y `ryzen5-5600g-rx5500xt`). La estructura
    es `gpu_metrics_v2_2` (`kgd_pp_interface.h`) y cuadra con sus bytes: el
    contador del 5700U da 1270,5 s y el equipo llevaba 1270,0. Ojo: el
    consumo total viene en W y el del procesador, en mW.
  - Sensores · media · los contadores de `zenergy` y `amd_energy` salen como
    «Ecore000 · 9700 J»: un nombre de driver, que parece un núcleo E, y una
    cifra acumulada. Tendrían que ser «Núcleo 0» y vatios, restando dos
    lecturas como en RAPL (`ryzen7-5700x3d`).
  - Gráficos · baja · una RDNA 4 parada dice «14 MHz» y «0.040 V» sin decir
    que está en reposo: por debajo de su escalón más bajo, como a 0 MHz.
  - Placa base · baja · un TPM que el sistema no usa solo se ve si su id de
    ACPI es `MSFT0101`. Los de otros fabricantes (`STM0125`, `NTC0702`,
    `INTC6000`, `INTC6001`, en ocho volcados) lo llevarán como id compatible
    en su `modalias`: falta un volcado que lo traiga, y siguen «no detectado».
  - Almacenamiento · baja · los errores de cable de un disco SATA detrás de
    una controladora SAS o RAID dicen «la placa», y el camino acaba en la
    controladora. Ningún volcado trae uno con su SMART leído.
  - Gráficos · baja · una integrada Ryzen 4000 o 5000 sin permiso para abrir
    su nodo y con los módulos leídos deja el ancho de banda en «—» sin decir
    por qué: falta el ancho del bus, que solo da el driver.
  - Privacidad · media · una instalación de OSTree con nombre puesto a mano
    (`/ostree/deploy/NOMBRE`) sale en la línea de arranque y en el motivo de
    que un informe no lleve anexo. Los de las distribuciones no dicen nada.
  - Privacidad · baja · las interfaces de Calico (`cali` y 11 cifras
    hexadecimales), una por contenedor como las `veth` de Docker, se quedan
    con su nombre.
  - CPU · baja · «Mínima: 1.40 GHz» con lecturas de 1.19: es el escalón más
    bajo que declara el kernel, y hay que decirlo.
  - Placa base · baja · el SATA de un portátil con todo en el procesador sale
    «en la placa».

## Datos que se leen mal o no se leen

* **El nombre de la plataforma de Intel como nombre del equipo** · media · un
  Samsung 300E (volcado `i3-2350m`) sale como «Samsung HuronRiver System»:
  Samsung deja en la familia DMI el nombre en clave de la plataforma de Intel
  de Sandy Bridge para portátiles, y el modelo está en el producto
  («300E4A/300E5A/300E7A/3430EA/3530EA»). Otros ponen «ChiefRiver System»
  (Ivy Bridge) o «SharkBay». `system_display_name` toma la familia porque va
  en palabras. Hace falta una regla general, no una lista de nombres en
  clave: por ejemplo, que una familia no gane a un producto que ya da el
  modelo, o que «… System» sea un relleno de plantilla.

* **Un hilo «en reposo» con un 52,8 % de uso** · baja · la terminal de un
  Ryzen 7 5800X3D (amd-pstate-epp, 14 de diciembre) dio «CPU11 en reposo» con
  ese uso en la misma foto. Puede ser el momento de la foto (el uso es de la
  ventana del muestreo y el reposo de la última lectura de la frecuencia),
  pero «en reposo» con la mitad de un núcleo ocupado no es verdad. Mirar
  qué decide el reposo de un hilo con amd-pstate activo y si el uso de esa
  misma ventana tendría que poder quitárselo.
* **Tres «Temperatura» a 16,8 °C** · baja · en una Gigabyte X570 AORUS ELITE
  (it87), «Temperatura 1/2/3» dan 16,8 °C las tres, quietas: entradas del
  chip sin nada conectado. Ver si se pueden reconocer como tales (el mismo
  valor fijo en varias entradas sin etiqueta, o lo que diga el driver) y no
  enseñarlas, con la regla general de los sensores de relleno
  (`test_sensores_de_relleno`), nunca por modelo de placa.
* `providers/hwmon.py` · baja · `gigabyte_wmi` sin `it87`: sus temperaturas
  no toman los nombres de Gigabyte. Con un `it87` cargado se descartan por
  repetidas, y ningún volcado lo trae solo. En la X570 AORUS ELITE sus seis
  sondas son las de `it87` en el mismo orden, así que el SIV de la placa por
  su nombre de DMI serviría; hace falta un volcado para verlo fallar.
* `db/cpu_ids.json` · baja · el mismo nodo y el mismo zócalo, escritos
  según la tabla de la que salen: un Ryzen 5 5500 (`ryzen5-5500`) dice
  «Cezanne», «TSMC 7nm FinFET» y «AM4», y un 5700X «Ryzen 7 (Vermeer)»,
  «TSMC N7FF» y «AM4 (PGA-1331)».
* `providers/storage.py` · baja · un NVMe Kingston NV3 da un «Sensor 2» a
  74,8 °C con el disco a 26,9 y su aviso en 75 °C (`ryzen5-5500`): Inicio
  no lo cuenta, porque el límite es el del disco. Hace falta saber del
  tester si es el controlador caliente o un valor fijo.
* `ui/pages/graphics.py` · media · cuando en una APU de AMD se esconden
  todas las filas de «Consumo y temperaturas» (`athlon-3000g`, `a8-6410`,
  `ryzen-ai9-hx370`), la tarjeta se va sin nombrar al pie lo que falta: «el
  aviso de arriba dice por qué» solo vale para las virtuales y las
  dormidas. Dejar las tarjetas con pie cambia once volcados; hay que
  decidir dónde va esa frase.
* `providers/drm.py` · media · el voltaje de memoria de una Navi 1x o 2x no
  sale: su firmware la da como `CurrMemVidOffset`, y sin su cabecera no se
  sabe si es la de los chips (MVDD), la del controlador (VDDCI) u otra. Sale
  una nota. Para enseñarla, hace falta la tabla del firmware de esas
  generaciones, o una tarjeta con la que comparar contra lo que mide la
  placa.
* `providers/drm.py` · baja · casos de una Arc sin test, de la revisión de
  diciembre: que se poden las lecturas de energía de una tarjeta que
  desaparece (se hace, no se ve fallar); una Arc pasada a una máquina
  virtual en el bus raíz (`pcie.0` de q35 como RCiEP, o i440fx), donde QEMU
  pone a cero el `LNKCAP` o quita la capacidad: debería dar ningún enlace;
  una VF de SR-IOV de una Arc Pro, Flex o Battlemage Pro en el anfitrión,
  que si publica «Unknown» dejaría a la vista el puerto interno a
  2.5 GT/s × 1 («PCIe 1.0 × 1»); y el enlace leído con la tarjeta dormida
  en kernels viejos, que leen `LNKCAP2` en D3cold. Sin volcado de ninguno.
* `providers/sysfs_cpu.py` · baja · los LP-E por sus cachés (los E que no
  comparten L3 con los P) solo están probados con un Arrow Lake-U
  (`core-ultra5-225u`); faltan un Meteor Lake, un Arrow Lake-H con
  `cpu_lowpower` (para ver que las dos fuentes coinciden) y un Lunar Lake.
  Ese volcado no guarda la frecuencia ni el MSR de sus LP-E: su ficha sale
  con guiones hasta volcarlo otra vez, y dos tests lo exceptúan
  (`DUMPED_BEFORE_ITS_TYPE`). Con el turbo apagado, sus LP-E miden 1.10 GHz
  con una máxima del kernel de 700 MHz: mirar en el volcado nuevo si es el
  factor de escala de `intel_pstate` para esos núcleos.
* `providers/drm.py` · media · en una Intel con i915, cada puerto digital
  publica un conector DisplayPort y otro HDMI, y «salidas libres» los
  cuenta como dos: un equipo con dos DisplayPort salía con cuatro libres
  (`i5-4590`). Hay que juntar los conectores de un mismo puerto antes de
  contarlos.
* `usbids.py` · baja · si `usb.ids` conoce al fabricante pero no el modelo,
  se pierden los dos: un adaptador Bluetooth de TP-Link sin fabricante
  escrito salía sin ninguno (`i5-4590`), y uno de MERCUSYS (2c4e:0115)
  igual (`athlon-ii-x2-250u`). La marca vale sola. Ojo: `usb.ids` escribe
  2c4e como «Mercucys INC», con una errata que saldría tal cual. Lo mismo
  le quita su fila «Adaptador USB» a una caja de Realtek (0bda:9201) en
  varios volcados (`i5-5200u`).
* `gpuapi.py` · baja · VA-API declara H.264 «High 10» en una RS880 (UVD2),
  y Gráficos dice «10 bits». No es la pieza: el driver r600 de Mesa contesta
  «soportado» a cualquier perfil de H.264 al decodificar, y su propio nivel
  máximo para High 10 es 0 (41 para Baseline, Main y High;
  `radeon_video.c`, Mesa 25.0.7). Con r600, High 10 no debería contar ni
  para el perfil ni para la profundidad (`athlon-ii-x2-250u`).
* `privileged/smbios.py` · baja · un módulo con tamaño 0xFFFF («desconocido»
  según la especificación) sale como uno de 32 MiB: el bit de KiB se lee
  sin mirar antes si es ese valor. Es el ayudante: solo propuesta.
* `tests/test_equipos.py` · media · faltan invariantes que valgan para
  cualquier volcado: claves de sensores únicas, cada caché con tamaño = vías
  × conjuntos × línea, la memoria instalada entre `MemTotal` y un 10 % más,
  `duplex` solo `full`, `half` o vacío, la fecha de la BIOS entre 1990 y hoy.
  Cada una, vista fallar antes contra el fallo que caza.
* `features.py` · baja · `sgx` sale como presente cuando CPUID la declara y
  el firmware no la activa (el kernel la quita de `lscpu`): falta distinguir
  «la tiene» de «está activa». Sin comprobar de nuevo.
* `providers/hwmon.py` · baja · un Super I/O da como límites el fondo de
  escala de su registro (0 y 3,06 V en un it8688), y salen como umbrales.
  Sin comprobar de nuevo.
* `lone_readings.py` · baja · la condición del valor de otro canal no cambia
  nada en las dos series de la X570: con la dispersión medida sin las
  lecturas falsas, el umbral normal ya las caza todas. Falta una serie
  donde sí cuente (un nct67xx) para verla fallar.
* `render.py` · baja · el proceso de fabricación sale en dos formatos, «14++
  nm» en Intel y «TSMC N7FF» en AMD. Sin comprobar de nuevo.
* `gpumetrics.py` · media · las dos RDNA 3 volcadas (RX 7900 XTX y GRE)
  traen en reposo el bit de límite por punto caliente, a 49–51 °C y con el
  ventilador parado, y Gráficos dice «limitada: temperatura del punto
  caliente». La decodificación casa con el kernel, y en vivo el bit va y
  viene. Una RX 7800 XT (Navi 32) lo trae también, a 45 °C y justo después
  de una prueba de procesador, en un informe. Falta saber si es un límite
  de verdad (seguir el `gpu_metrics` unos minutos en una de ellas) antes de
  cambiar lo que se dice.
* `providers/drm.py` · media · con el ayudante conectado, si no devuelve el
  uso de una gráfica Intel por la PMU de i915, sale «—» sin nota (el
  consumo ya lo dice, con lo que contestó). Pasó en un Braswell con
  permisos (`celeron-n3060`); falta la causa, que dirá su próximo informe.
* `providers/drm.py` · baja · `simpledrm` y los nuevos `efidrm`, `vesadrm` y
  `ofdrm` (drivers/gpu/drm/sysfb) cuentan como tarjeta: solo `simpledrm`
  está en `GENERIC_FRAMEBUFFER`, aunque a los otros los caza el «sin
  `vendor_id`». No esconden ninguna gráfica (con `nomodeset`, el bus nombra
  la de verdad); falta un volcado real arrancando con `nomodeset` y el de
  una placa ARM con el framebuffer del firmware.
* `ui/pages/home.py` · baja · el «—» de la ficha de la gráfica (sin DRM ni
  bus PCI) no lleva el cursor de ayuda: `nombre` es un `QLabel`, no un
  `ElidingLabel`, y su porqué solo está en el tooltip.
* `providers/nvidia.py` · media · NVML instalada que no arranca
  (`nvmlInit` da `LIB_RM_VERSION_MISMATCH` tras actualizar el driver sin
  reiniciar) no deja nota: la NVIDIA despierta se queda con «Ahora mismo»
  vacío y sin porqué. Distinguirlo de una muestra que falla pide que el
  provider guarde por qué no abrió y lo diga en una nota.
* `providers/storage.py` · baja · un eMMC sale sin modelo, como «SSD» y con
  la frase de las cajas USB. El kernel publica sin permisos su `name`,
  `manfid`, `type` y, desde eMMC 5.0, `life_time` y `pre_eol_info`
  (`drivers/mmc/core/mmc.c`). El volcado no los guarda (`celeron-n3060`).
  Una microSD igual: «SSD», sin modelo (`custom-apu-0405`).
* `providers/storage.py` · baja · un disco tras una caja USB que no pasa su
  identidad sale con el fabricante del puente como suyo («Fabricante:
  JMicron», sin modelo). En una memoria USB el mismo campo sí es de la
  pieza: hace falta una regla con fuente para separarlos.
* `providers/hwmon.py` · baja · `cros_ec` publica cuatro ventiladores a 0 RPM
  en un Chromebook sin ventilador: el driver solo deja fuera los que el EC
  da como ausentes (0xFFFF), y este da 0. Sin confirmar con el tester que no
  tenga ventilador (`celeron-n3060`).
* `providers/devices.py` · baja · con dos gráficas, las dos tarjetas de
  sonido HDMI salen iguales, «HDMI de la gráfica · en la gráfica», y no se
  sabe cuál es de cuál. Pasa en seis volcados (`ryzen5-5500`, `ryzen9-7900`,
  `i7-6700k`…), también con la gráfica del procesador apagada. Para
  nombrarlas por su gráfica hace falta su dispositivo PCI: el volcado no
  guarda `/sys/class/sound`; la otra vía es casar la dirección que da
  `/proc/asound/cards` («at 0xfc080000») con los recursos PCI.
* `providers/dmi.py` · baja · una placa Intel de la serie 800 (Z890) sale sin
  chipset: el `pci.ids` de quien la ejecuta no conoce su puente (8086:ae0d).
  En AMD el chipset sale del nombre de la placa; en Intel, no
  (`core-ultra5-245k`).
* `providers/storage.py` · baja · una partición con LUKS sale con el sistema
  de archivos que lleva dentro («btrfs»), sin decir que va cifrada: el
  `dm/uuid` («CRYPT-LUKS2-…») llega tapado entero en el anexo, y el
  `ID_FS_TYPE` de udev no se guarda. El `i7-3517u`, con LUKS y LVM, no
  guarda `slaves`: volcarlo otra vez.
* `providers/drm.py` · baja · de los adaptadores de pantalla USB solo se
  reconoce `evdi` (DisplayLink, con volcado). `udl` (el DisplayLink del
  kernel) y `gud` hacen lo mismo y saldrían como gráficas: falta un volcado
  de cada uno.
* `providers/spd_modules.py` · media · con LPDDR5 soldada, Silux ofrece
  cargar `spd5118` para cuatro chips que el kernel registró desde la tabla
  DMI. El kernel solo registra lo que contesta a una lectura
  (`i2c_new_scanned_device`), así que algo hay en 0x50–0x53; falta saber si
  es un SPD5118 (`sudo modprobe spd5118` en esa máquina) antes de cambiar el
  aviso (`custom-apu-0405`).
* `providers/drm.py` · baja · una Van Gogh da 0,015 V en la gráfica con el
  reloj en su mínimo (GFXOFF); el 0 exacto ya se descarta, esto no
  (`custom-apu-0405`).
* `gpumetrics.py` · media · de la telemetría 2.4 (Van Gogh) solo se lee por
  qué se limita, y los motivos están contrastados con el kernel y no con un
  equipo: en los dos volcados de una Steam Deck el campo está a cero. Hace
  falta un informe de una limitada, jugando.
* `providers/hwmon.py` · baja · un HP OMEN de sobremesa publica dos
  ventiladores a 0 RPM con el equipo encendido. Sin confirmar si están
  conectados (`i9-12900k`).
* `providers/rapl.py` · baja · un contador de RAPL que vuelve a casi 0 lejos
  de su rango (de 50 J a 0,07 J, con un rango de unos 262 kJ) se trata como
  una vuelta, y sale una cifra imposible que la red descarta. Sería mejor
  tomarlo como reinicio y nueva base, sin pasar por la vuelta.
* `ui/pages/cpu.py` · baja · un hilo de un Intel reciente puede ir por debajo
  de la mínima que se le puede pedir (716 MHz con 800 de mínima). Es lo que
  mide el kernel con APERF/MPERF, que solo cuentan con el hilo activo: ni
  es una media con el reposo dentro ni está mal etiquetado. Falta decirlo
  junto al rango, y confirmar el porqué con `turbostat` (`core-ultra5-245k`).
* `providers/system.py` · media · los errores del kernel y los servicios que
  fallan no dicen nada cuando no se pueden leer (sin systemd, o un usuario
  fuera de los grupos que leen el journal del sistema): falta su nota.
* `tests/fixtures/equipos` · media · ningún volcado tiene aún los paquetes,
  el control de acceso, los servicios ni los errores del kernel: salen al
  volcar de nuevo un equipo.
* `gpuapi.py` · media · en un equipo con Mesa de git, desde el AppImage, no
  contestaron ni OpenGL ni VA-API, y Vulkan sí («undefined symbol:
  XML_GetCurrentByteIndex64»). El hijo que pregunta a los drivers ya carga
  las bibliotecas del sistema: el intérprete va sin RPATH y libexpat ya no
  va dentro. Falta verlo en ese equipo.
* `providers/msr_voltage.py` · baja · sin voltaje en Rembrandt (19h 44h),
  donde ni coreboot ni SMUDebugTool dicen si es SVI2 o SVI3, y en Mendocino
  (17h A0h), donde no coinciden. Se arregla con los registros de uno de cada,
  comparados con el voltaje que da la BIOS.

* `gpu_figures.py` · media · las cifras que dependen del reloj (TFLOPS y
  rellenos) solo salen con el reloj que declara el fabricante: en una NVIDIA
  sin turbo ni reloj de aplicación en NVML, y en las Radeon RDNA dedicadas
  (su escalón más alto queda por debajo del turbo de AMD: 2520 frente a 2970
  MHz en una RX 9070 XT), no hay. La frontera de RDNA sale de los volcados,
  no de un documento de AMD. La solución: una tabla de gráficas con el turbo
  de cada modelo de fuentes oficiales (las fichas de AMD, NVIDIA e Intel),
  para tener TFLOPS reales en todas. En NVIDIA e Intel no hay rellenos: NVML
  e i915 no dan ROPs ni unidades de textura. Una Intel con `xe` (Xe2, el
  doble de ancha) aún no tiene cifra. Y la ficha del chip (proceso,
  transistores, fecha), con la fuente primaria de cada fila.

* `providers/devices.py` · media · el lector de huellas y la cámara de
  infrarrojos no se reconocen todavía. Los volcados ya guardan el nombre y el
  ID de los USB y de las cámaras, pero ninguno tiene uno: hace falta el
  anexo de alguien con ellos, y para la huella, la lista de libfprint (su
  `hwdb` instalado, o la tabla de su código en una etiqueta fija) para decir
  si lo admite y que instale `fprintd`.

* Almacenamiento · media · para la próxima versión, una tabla de TB garantizados
  (TBW) por modelo, con lo escrito frente a lo que garantiza el fabricante.
  Primer caso: un KIOXIA EXCERIA SATA de 240 GB, 30.7 de
  ~60 TB (su 241 va en bloques de 32 MiB).

* `disk_health.py` · media · la salud de un disco SATA llega como mucho a
  «vigilar»: «haz copia ya» pide el umbral de cada atributo (SMART READ
  THRESHOLDS), otra orden ATA que el ayudante no manda. Toca privilegios: se
  propone antes. Tampoco se leen aún, en un NVMe, los minutos por encima de
  su temperatura de aviso y de la crítica (bytes 192 y 196 del registro), ni
  los TB escritos frente a los que garantiza cada modelo (una tabla con su
  fuente).

* `providers/sysfs_cpu.py` · baja · la máxima de cada tipo de núcleo ya es
  la de todas sus CPUs, y los núcleos favoritos se dicen; falta verlo con
  datos de verdad. El volcado `i7-12700kf` (de la prueba11) solo trae la de
  cpu0 y cpu16, y el test le añade las demás: un anexo nuevo de ese equipo
  las trae todas.
* `providers/privileged_memory.py` · media · antes de SMBIOS 3.2, la velocidad
  configurada de un módulo (tipo 17) se daba en MHz de reloj, no en MT/s: en
  una DDR3-1600 son 800. Un FX-8150 con una BIOS de 2013 salía «800 MT/s de
  los 1600» con su aviso de que va lento, y probablemente va a 1600. Hace
  falta la versión de la tabla, que lee el ayudante y no va en el anexo: con
  el anexo ampliado se puede comprobar.
* `providers/hwmon.py` · baja · el ventilador de una GeForce con nouveau
  (`pwm1`, en %) sale en el grupo «Uso» de Sensores y no en «Ventiladores».
* `providers/hwmon.py` · media · `fam15h_power` publica como `power1_crit`
  el TDP del procesador (15,05 W en un A8-6410), y Silux lo trata como
  umbral crítico: a 16,6 W, dentro del turbo, Inicio dice «1 sensor en
  crítico». El ABI de hwmon dice que `crit` es donde el sistema actúa
  (apagar, frenar); en este driver es el TDP. Propuesta: no contar como
  alarma el `power1_crit` de `fam15h_power`, y enseñarlo como TDP. Además,
  su `power1_average` dio 0,7 mW y 8 mW en reposo en el volcado
  `a8-6410`, imposible con el equipo encendido: falta ver si la media del
  driver es fiable en la familia 16h.
* `providers/sysfs_cpu.py` · baja · con acpi-cpufreq y el turbo activo,
  `cpuinfo_max_freq` es la máxima sin turbo, que en AMD con CPB es la
  frecuencia base (2,0 GHz en el A8-6410): hoy dice «Base: —». Falta
  comprobar que vale en otros AMD anteriores a Zen y qué pasa en un Intel
  con acpi-cpufreq (su P0 es la base más 1 MHz).
* `providers/turbo.py` · baja · un AMD sin driver de frecuencia y con la
  bandera `cpb` dice «Turbo: —»: sin `cpufreq/boost` nadie lo apaga, así que
  está activado. Falta confirmarlo en un equipo así (sin `cpb` ya dice
  «desactivado», por la BIOS).
* `providers/storage.py` · baja · la velocidad de giro de un SATA de platos
  conectado por dentro sale del mismo IDENTIFY que ya se lee de sysfs
  (palabra 217) y hoy no se lee: solo la tienen los discos de una caja USB,
  por udev.
* `smart.py` · media · en un SATA, atributos estándar como el 3 (tiempo de
  arranque), 4, 7, 10, 11, 192, 193 (ciclos de carga), 196 y 200 salen como
  «propio del fabricante». `drivedb.h` de smartmontools trae sus nombres por
  defecto; habría que sacarlos de ahí como las unidades. Visto en el informe
  de la prueba11 de un Athlon 3000G (un WD5000LPVX).
* `providers/storage.py` · baja · el modelo de un NVMe SK hynix sale con el
  guion bajo del firmware («SKHynix_HFS512GEJ4X112N») como nombre del
  dispositivo en Sensores.
* `amdgpu.py` · baja · los volcados de antes no guardan la revisión del chip
  ni la máscara de los «render backends»: una Navi 1x o 2x volcada así no
  tiene ROPs. Se arregla al volcarla otra vez.
* `ui/pages/memory.py`, `ui/pages/battery.py` · media · cinco sitios
  redondean voltajes a dos decimales en vez de usar `render.volts`, que usa
  tres. Se pierde el decimal que distingue los escalones del VID.
* `ui/pages/graphics.py` · baja · la tasa de datos de la VRAM, compuesta a
  mano.
* `providers/drm.py` · baja · la tensión de Gráficos lee `vddgfx` y
  `vddnb`, pero no `vddc`, el otro nombre que hwmon da al núcleo: Sensores
  ya lo reconoce (`Sensor.gpu_core_rail`) y Gráficos no.
* `db/families.json` · baja · Granite Ridge (Zen 5 de sobremesa) está en la
  familia 26 con los modelos 0 a 15, y un Ryzen 7 9700X es el modelo 0x44
  según su volcado de libcpuid. Solo cuenta si libcpuid no conoce el chip.
* `spd.py` · media · el perfil 2 de XMP en DDR4 no se lee. Hay con qué
  comprobarlo: ocho módulos de tres referencias, todas Kingston FURY, lo
  llevan marcado como activo (`i7-12700kf`, `ryzen5-5600g` y
  `ryzen7-5800x-4070tis`). Leído a mano 47 bytes después del perfil 1, con
  los mismos campos, sale en los tres un DDR4-3000 a 1,35 V con tiempos
  redondos. Falta una fuente de la posición (memtest86+ solo lee el 1),
  contrastarlo con las fichas de Kingston y otra marca que lo traiga.
* `cli.py` · baja · el aviso de velocidad de la memoria no mira en la
  terminal el máximo oficial del procesador, y la ventana sí: con cuatro
  módulos a ese máximo, una dice «más lenta de lo normal» y la otra «el
  máximo oficial».
* `spd.py` · baja · de un XMP en DDR3 se dice que está, sin sus cifras. No hay
  con qué comprobarlo: de los 18 módulos DDR3 de los volcados (12
  referencias), ninguno lo trae. Hace falta un volcado con uno, además de la
  fuente.
* `spd.py` · media · `decode` revienta si el chip devuelve menos de 384 bytes,
  y se pierden todos los módulos, no solo el corto.
* **F-M17 · `providers/drm.py`** · media · sin `pci.ids`, una AMD dedicada
  sin «radeon» en el nombre recibe el de la integrada («Radeon 780M»).
* **F-M18 · `smart.py`** · media · el atributo 202 cuenta como vida gastada
  sin mirar si el disco es mecánico: sale vida al 200 %. Un SSD SATA Kioxia
  enseña «Vida restante —»: su atributo de desgaste no se reconoce.
* **F-M19 · `providers/storage.py`** · media · el estado de SMART va por
  nombre de dispositivo: un USB enchufado como `sdb` hereda 30 s el del
  anterior.
* **F-M20 · `gpumetrics.py`, `nvml.py`, `providers/derived.py`** · media ·
  `if v` con relojes y contadores: 0 MHz (GFXOFF) llega como `None`.
* `providers/` · media · siete proveedores declaran `available()` y no
  `unavailable_reason()`: se callan cuando no pueden trabajar. Se nota en Red y
  en Almacenamiento, que se quedan vacías sin explicarlo.
* `providers/rapl.py` · media-baja · en un contenedor dice que la CPU no tiene
  contadores de energía.
* `providers/cppc.py` · media, sin comprobar · el techo del silicio con
  `acpi-cpufreq`: falta un volcado con `amd_pstate=disable`.
* `providers/storage.py` · baja · el modelo de los discos SATA sale cortado a
  16 caracteres; el completo está sin permisos en `/dev/disk/by-id`.
* `render.py` · baja · dos módulos en canales distintos pueden salir los dos
  como «Canal A».
* `collector.py` · baja · a `_clone` le faltan `batteries`, `cpu_extra` y
  `memory_traffic`. Hoy no se pierde nada; el día que uno de sus proveedores
  sea estático, sí.
* `providers/dmi.py` · baja · la lista de chipsets de AMD es cerrada y hay que
  añadirle cada generación nueva.
* `providers/hwmon.py` · baja · los valores fijos de relleno de `acpitz`
  (16.8, 27.8 y 29.8 °C) son los que se conocen; otro número fijo no se marca.
* `db/memory_limits.json` · media · de Intel solo están las generaciones 10.ª
  y 11.ª: faltan las demás, que se generan con `--intel-desde` de las fichas
  de ARK guardadas. Y once Ryzen sin ficha en amd.com.
* `ui/pages/board.py` · media, sin comprobar · la columna «Ranura» (SMBIOS
  tipo 9) no se ha visto con la tabla de ninguna placa.
* **Escrito sin la pieza delante**: los motivos de limitación de `i915` y las
  frecuencias de `xe`; el uso de NVENC y NVDEC de `nvml.py` (contrastar con
  `nvidia-smi dmon -s u`); los volcados de una NVIDIA, una Arc y una Steam
  Deck con `tools/volcar_equipo.py`. Ver [equipos-probados.md](equipos-probados.md).
* **Datos baratos que faltan** (de la lista de la noche del 19; ya están el
  kernel contaminado, la línea de arranque, el límite de fábrica de la
  gráfica, los errores PCIe de la gráfica, la ventana de PL1 y PL2 y los
  frenos por temperatura):
  - **Placa base**: los errores AER de los puertos raíz
    (`aer_rootport_total_err_cor`, `_fatal` y `_nonfatal`). Son un número
    suelto, no las líneas `TOTAL_ERR_*` de los `aer_dev_*` que lee
    `drm._aer`. En el 5800X3D solo los publican los puertos internos 00:07.1
    y 00:08.1, no el de la gráfica (00:03.1). Falta decidir dónde se
    enseñan.
  - **Cachés**: la TLB, de CPUID (0x80000005/6 y 0x80000019 en AMD; 0x18
    en Intel, y la hoja 2 en los viejos). `grabado.json` guarda solo las
    hojas que se leyeron, así que hay que volver a volcar los tres equipos.

* **La prueba de memoria nativa** (`memtest.py`, `native/silux_bench/`,
  rama `memoria-nativa`; cómo mide, en
  [prueba-de-memoria.md](prueba-de-memoria.md)). Antes de llevarla a
  `master`:
  - alta · validarla en un procesador con dos clases de núcleo y en uno
    antiguo con el AppImage compatible. El contador de ciclos de un híbrido
    está escrito sin probar.
  - alta · el camino AVX-512 solo ha corrido en la máquina del CI, que lo
    tiene: no se cae y da cifras, pero no se ha comparado con una
    referencia. Hace falta un Ryzen 7000/9000 o un Intel con AVX-512.
  - media · en un Core i5-10400, la copia de un hilo sale un 8 a 12 % por
    debajo de las referencias, y un 25 a 30 % la que no pasa por la caché.
  - media · decir qué programa cambia el turbo o el gobernador según la
    carga (auto-cpufreq, TLP, power-profiles-daemon, tuned, thermald), antes
    de empezar y junto al aviso de la frecuencia; también en el disco y el
    procesador.
  - media · mide en una sola CPU, la segunda del primer tipo de núcleo. Con
    dos CCD de L3 distinta (7950X3D), núcleos P y E o varios nodos NUMA
    falta medir uno de cada clase y decir cuál es cuál.
  - baja · la barra lateral no marca Rendimiento mientras corre una prueba.
  - baja · el historial no se puede renombrar ni borrar fila a fila, como
    el del procesador.
  - baja · la copia sin pasar por la caché de un hilo cambia un 10 % entre
    SSE2 y AVX2 según la separación de los dos bloques.
  - baja · compararla con AIDA64 en el mismo equipo.
  - media · con varios CCD (o varias L3), el ancho de banda de todos los
    hilos solo deja atrás la L3 de la CPU medida: `make_plan` no conoce la
    suma de las L3. Con doce CCD de 96 MiB, el GiB repartido cabría en ellas.
  - baja · la lectura de un hilo varía hasta un 7 % entre pruebas (44 casi
    siempre, 41–42 algunas veces) sin causa aislada; la mediana de tres
    bloques no lo arregló. Detalle en
    [prueba-de-memoria.md](prueba-de-memoria.md).
* **La prueba de disco** (`disktest.py`, `ui/pages/disktest.py`; cómo mide, en
  [prueba-de-disco.md](prueba-de-disco.md)):
  - alta · probar con un pendrive de verdad en FAT32, exFAT y NTFS: que el
    tope de FAT32 y la parada por la caché salen donde deben. Están escritos
    leyendo el código del kernel y probados con un sustituto.
  - alta · desconectar un USB de verdad a mitad de la prueba: tiene que
    salir «el disco se desconectó» y nada más. Probado con el volcado.
  - media · en FAT32, reservar el archivo ya escribe ceros: se escribe dos
    veces (el kernel cuenta 64 MiB más que Silux con un archivo de 64 MiB).
    Mientras reserva, la barra avanza con lo que el kernel cuenta escrito
    en el disco y dice «Reservando el espacio del archivo»; antes se quedaba
    parada en «preparando…» (40 s en un pendrive USB 2.0). Probado con el
    constructor del archivo bloqueado y el contador subiendo; falta verlo en
    un pendrive de verdad.
  - media · el tiempo de escribir el archivo en un pendrive se estima con lo
    que escribió la última vez, y en uno recién usado se queda corto: el
    mismo pendrive tardó 83,5 s en vez de unos 31 justo después de una tanda
    con escritura (0,7 GB), 2,7 veces más lento.
  - media · dónde cae el archivo en un disco de platos solo se ha probado
    en btrfs (que no lo dice) y contra `filefrag`; falta un disco de platos
    con ext4 o XFS. Los volcados no guardan dónde empieza cada partición.
  - media · la RND4K Q32 de escritura por io_uring en btrfs sale de un 12 a
    un 15 % por debajo de fio io_uring (306–314 frente a 356–358 MB/s en un
    SN850X, en las dos rondas y en los dos órdenes). fio con lotes
    (`--iodepth_batch_submit=32`) da lo mismo que Silux (311), así que lo que
    btrfs castiga es mandar las 32 peticiones juntas, no el motor. En ext4
    (970 EVO Plus) los lotes no cambian nada. Para comprobarlo: fio con y
    sin lotes en una imagen btrfs sobre el 970 y en una ext4 sobre el
    SN850X, para separar el sistema de archivos del disco; contar durante la
    vuelta los hilos `iou-wrk-*` del proceso (si btrfs rechaza la escritura
    sin bloquear, io_uring la pasa a sus hilos); y Silux mandando de 1, 4 y
    8 en 8 en btrfs, para ver dónde se recupera.
* `membench.py` · baja · la medida sencilla (sin el módulo nativo) no fija
  el proceso a ningún núcleo y guarda los niveles por nombre: con dos L3 de
  distinto tamaño el segundo pisa al primero.
* `providers/cpuid_x86.py` · baja · la máquina virtual se reconoce solo por
  CPUID (el bit «hypervisor» y la hoja 0x40000000). Un anfitrión que lo
  esconde (KVM con `kvm=off`, típico al pasar una gráfica) no se ve; el
  firmware lo diría (`sys_vendor` «QEMU», `product_name` «VirtualBox»,
  «VMware Virtual Platform»). Sin un volcado de máquina virtual delante.

## Interfaz

* `ui/full_report.py` · media · el informe no tiene ratón, y escribe el
  porqué de un «—» pero no el tooltip de una línea gris: desde que el reloj
  de las cifras calculadas de una gráfica («con el reloj de 2.97 GHz») y la
  frase de los sensores de una integrada pasaron al tooltip, el informe ya
  no los trae. Escribirlos cambia su formato.
* `render.idle_line` · baja · «cuanto más alto el número, más profundo»
  supone estados de reposo numerados (C1, C6…); los de PSCI en ARM se
  llaman `WFI`, `cpu-sleep`, `cluster-sleep`. Sin volcado ARM con cpuidle,
  no se sabe qué se ve; la decisión, por los nombres del kernel, nunca por
  el texto traducido.
* `ui/app.py` · media · una página que lanza con una foto ya no deja sin
  ella a las demás, y su fallo va al informe; pero en pantalla no dice nada
  y se queda como estaba. Falta su aviso de error arriba (regla 5), que se
  quite con la primera foto que entre sin fallo.
* `ui/app.py` · media · en la ventana más baja (500 px de alto, 570 con la
  letra máxima) la lista de secciones esconde de 2 a 4 abajo, también sin
  ningún aviso, y a 720 px con la letra máxima, una en algunos equipos: sus
  filas ya están en su mínimo. Las filas podrían bajar
  del mínimo, o la ventana no bajar de donde caben.
* `ui/app.py` · baja · un informe de un Ryzen 5 5500 con CachyOS traía la
  traza del latido de las gráficas preguntando a una `Sparkline` ya borrada.
  El latido ya salta lo borrado y un cambio de apariencia vacía su lista,
  pero el camino por el que se borró esa gráfica entre dos muestras no se ha
  reproducido. Preguntar al tester qué hacía en ese momento.
* `ui/sensortree.py` · media · las curvas de Sensores no se deslizan: van
  encima de las filas, y cada fotograma repintaba todas las de debajo. Con
  movimiento fluido, en pantalla y a 1920 maximizado, era un 32,6 % de un
  hilo frente al 3,6 % sin deslizar (i5-10400, 60 Hz). Vuelve cuando, medido
  en pantalla, con fluido no pase del doble que sin él.
* `ui/pages/home.py` · media · para después de la próxima versión: elegir qué
  fichas salen en Inicio y moverlas de sitio, y que se guarde en los ajustes.
* `ui/pages/storage.py` · media · para la próxima versión: con una unidad elegida,
  sus fichas en vivo sin permisos, de `/proc/diskstats`: tiempo activo,
  respuesta media de lectura y escritura e IOPS, con su historia; los
  subtítulos con la unidad, su fila y su tarjeta en el acento, y la ficha
  lleva a su tarjeta. Con todas las unidades, solo lo que tiene sentido
  sumado (IOPS).
* `ui/app.py` · media · para la próxima versión: al cambiar de tema, de densidad o
  de letra, montar solo la página visible y las demás al abrirlas. Bajaría de
  ~1 s a ~0,2 s, pero toca cómo se cablea cada página con la ventana (unas
  120 referencias). Medido en [rendimiento.md](rendimiento.md).
* `ui/theme.py` · baja · `theme.apply` pone el estilo Fusion en cada cambio
  de tema, densidad o letra, y no cambia nunca: basta con ponerlo al
  arrancar. `setStyle` se llevaba un 13 % del cambio.
* `ui/widgets.py` · baja · dos textos que se parten en líneas reciben menos
  alto del que piden a su ancho y se les corta el borde de abajo: la línea de
  órdenes del kernel en Sistema (66 de 72 px con la letra máxima a 720 px,
  en varios volcados) y el pie de Relojes en Gráficos del `a8-6410` con la
  letra «mayor» (40 de 60 px). `_cut_paragraphs` de `test_anchura.py` los
  encuentra si se le quita el filtro de las filas plegables.
* `ui/app.py`, `ui/widgets.py` · baja · la ventana decide si enseña
  «Actualizar el ayudante» con su propia llamada a `needs_reinstall`, y la
  página con `snapshot.privileged.outdated`: si discrepan, Memoria enseña
  los cinco botones a la vez, y con la letra máxima a 720 px la fila plegada
  los deja a 23 de 36 px bajo el texto largo del SPD (`i5-12450h`). Hoy solo
  pasaba en la suite, con un ayudante viejo en el equipo. Que decida la foto,
  y que `FoldingRow` en columna pida el alto de todos sus botones.
* `ui/sampler.py`, `gpuapi.py` · media · cerrar Silux o pulsar Ctrl+C en la
  primera lectura aborta (código 134) si el hijo que pregunta a OpenGL,
  Vulkan y OpenCL tarda más de 13 s: la ventana espera al hilo 3 + 10 s, el
  hijo tiene hasta 20 s (`TIMEOUT_S`) y `Collector.abort` solo corta al
  ayudante. Visto en `test_ctrl_c_as_the_appimage_starts_it` con la suite
  cargando el equipo; solo pasa 6 de 6. Cortarlo pide `Popen` en
  `gpuapi.query`, y rehacer las simulaciones de `subprocess.run` de
  `tests/test_gpu_apis.py`.
* `ui/app.py` · media · al abrir Silux en un sobremesa se ve un momento la
  sección Batería en el menú y luego desaparece: está desde el principio y
  `_ajustar_bateria` la esconde con la primera lectura. Tiene que no salir
  hasta saber que hay batería (y `seccion_que_falta` cuenta con lo de ahora).
* `docs/uso.md` · baja · después de la prueba13. Una lista de todas las
  carpetas y archivos que Silux crea fuera de `~/.config/silux` y
  `~/.cache/silux` (las entradas de menú, los iconos, lo que deja en
  `~/AppImages`), para responder si alguien pregunta. No es un fallo: lo
  preguntó un usuario, que luego confirmó que no le había creado nada.
* `ui/pages/storage.py` · media · después de la prueba13. Las tarjetas
  «Lectura» y «Escritura» suman todos los discos, y no se sabe cuál es
  cuál. Propuesta: un desplegable en esas tarjetas para elegir «Todas las
  unidades» o un disco (por su nombre y su dispositivo), y que pulsar una
  fila de «Unidades» también lo elija. La gráfica de cada disco guarda su
  historia desde que se abre Silux, para que al cambiar no empiece vacía, y
  la elección se recuerda entre sesiones.

* **La terminal, solo en español** · menor · `cli.py` escribe el volcado
  con literales en español («Núcleo», «Reloj de memoria», «de N W»), sin
  pasar por `_()`. `tests/test_interface_language.py` mira la ventana, no la
  terminal.

* **F-M2 · `ui/widgets.py`** · media · `StatTile` nace con «—» a tamaño de
  cifra y solo cambia la letra cuando cambia el texto: una ficha que nunca
  recibe un valor se queda con la raya gruesa. Y al perder el dato,
  `unpolish()` deshace el `setFont` de justo antes.
* `ui/pages/memory.py` · baja · «Banco: P0 CHANNEL A» sale en bruto del
  firmware (el «Bank Locator» de SMBIOS). Al lado de «Zócalo», que ya dice
  «Canal A · DIMM 1», no aporta nada: o se lee mejor, o no sale.
* `ui/widgets.py` · media-baja · un `float` no finito en una gráfica lanza
  una excepción en cada repintado y deja el `QPainter` abierto.
* `ui/widgets.py`, `ui/pages/storage.py` · media-baja · la temperatura de un
  disco SATA sigue con «—» en la tabla de unidades aunque su ficha lleve
  candado: `Table.set_cell_locked` existe y falta usarlo ahí.
* `ui/widgets.py` · baja · `Table.set_rows` indexa fuera de rango si una fila
  trae más columnas que la anterior.
* `ui/widgets.py` · baja · una gráfica transparente repinta su tarjeta y la
  página de detrás en cada fotograma; y cada `setText` de un `ElidingLabel`
  recoloca la página (de 0,2 a 1,8 ms por muestra). [rendimiento.md](rendimiento.md)
* `ui/corematrix.py` · baja · pintar CPU tras cada muestra cuesta 13,7 ms
  (aplicarla, 5,4, como las demás): la matriz de núcleos repinta su fondo
  entero y la curva suave de los dieciséis hilos (`curva_suave`, unos 4 ms
  por muestra). Pintar solo lo que cambia lo bajaría. [rendimiento.md](rendimiento.md)
* `ui/app.py` · baja · cambiar el tema reconstruye las páginas y las gráficas
  vuelven a empezar.
* `ui/app.py` · baja · no se puede cambiar de sección con el teclado.
* **La barra espaciadora no pulsa los botones** · `ui/app.py` · media ·
  Espacio congela la ventana con un atajo de toda la aplicación
  (`ApplicationShortcut`), y Qt se lo da antes que al botón, la casilla o el
  desplegable que tenga el foco: se llega con el tabulador, pero la ventana
  se congela en vez de pulsarlo. Intro tampoco pulsa un botón de la ventana
  (visto sin pantalla; falta mirarlo en KDE y en GNOME). El arreglo obvio,
  que el atajo ceda si el foco está en un control, tiene un riesgo: un botón
  se queda con el foco después de pulsarlo con el ratón, así que quien pulse
  «Leer con permisos» y luego Espacio para congelar volvería a abrir la
  ventana de la contraseña. Lo mismo con cualquier otro botón que haga algo
  (instalar, borrar el historial). Hay que decidir antes cómo se distingue
  un foco llegado con el teclado de uno que dejó el ratón (`focusReason`, o
  botones que no se queden con el foco al pulsarlos), y probarlo en toda la
  aplicación, también en sus diálogos. Tests: con el foco llegado por
  tabulador, Espacio pulsa y no congela; con el foco en la página o dejado
  por el ratón, congela y no pulsa nada.
* **Lo que se dice del ayudante en Memoria** · `db/lang/` · media ·
  `memory.tip.elevate` y `memory.elev.helper` dicen que «solo sabe leer la
  tabla SMBIOS y unos registros del procesador» y que «no ejecuta órdenes».
  Ya lee más (el SMART de los discos, el consumo, los contadores de la
  gráfica y de la memoria) y, si se le pide, carga un módulo con `modprobe`.
  «Acerca de» ya lo dice bien. La segunda sale en los volcados: cambian sus
  referencias.
* `updates.py` · baja · cerrar Silux mientras se baja una versión nueva deja
  el archivo a medias (`.silux-….part`, oculto) en la carpeta de la AppImage:
  el proceso que la baja muere con la ventana, sin tiempo de borrarlo. La
  AppImage no se toca. Se podrían borrar los que queden al empezar la
  siguiente descarga.
* `ui/` · baja · `disk.pci_slot` está en el modelo y no se pinta.
* `db/lang/` · baja · claves que ya no usa nadie; `gen_lang.py` las detecta y
  `--podar` las borra.
* `db/lang/en.json` · baja · los botones en inglés, sin «the», como los de la
  ventana del informe («Save file…», «Send», «Try again»). Hoy lo llevan
  siete: «Clear the history», «Install the helper (recommended)…», «Update
  the helper», «Open the data folder», «Open the settings one», «Remove the
  helper…» y «View and save the report…». «Open the settings one» necesita
  además decir qué abre.

## Línea de órdenes, informe y registro

* `cli.py` · baja · `--json` vuelca todo sin anonimizar y sin avisar.
* `cli.py` · baja · `--json`, `--sensors` y `--report` se pisan en silencio;
  `--report -` no dice que ha omitido nada; `--with-identifiers` sin
  `--report` no hace nada y no avisa.
* **F-M31 · `report.py`** · media · en el informe corto, los zócalos vacíos
  salen como módulos y en una integrada «Memoria: — — · — · —».
* **F-M32 · `cli.py`** · media · el valor de un sensor se formatea de tres
  maneras: `--sensors`, el volcado y `render.sensor_value`.
* `report.py` · baja · `_placa` recibe `anonymous` y no lo usa.
* **`cli.py` y `report.py`: «BIOS de video» sin tilde** · baja · visto en la
  terminal sin pantalla de un i5-10400 el 15 de diciembre. El arreglo de
  «vídeo» de la 12.15 miró los idiomas y las referencias de las páginas; estas
  dos filas están escritas a mano en español (`cli.py:175`, `report.py:304`) y
  no pasan por `_()`. Se arreglan con el paso 1 de `servidores` (la terminal y
  el informe corto, a claves), y `test_spelling` tiene que mirar también lo
  que escriben la terminal y el informe corto.
* **`cli.py`: los motores de la gráfica con su clave sin traducir** · media ·
  la terminal escribe «bcs0 — engine.copy», «rcs0 — engine.render», «vcs0 —
  engine.video · hevc, sfc», «vecs0 — engine.videoenhance» (i5-10400, 15 de
  diciembre): `cli.py:205` pone `engine.kind` tal cual, y la ventana lo
  traduce (`ui/pages/graphics.py:1169`, `_(motor.kind)`). Un test que pase el
  volcado de la terminal por cada referencia y no encuentre ninguna clave.
* **`cli.py`: la integrada con filas que no tiene** · baja · «Reloj de memoria
  — de —», «Enlace —», «VRAM —» en una UHD 630 (i5-10400, 15 de diciembre): la
  terminal escribe cada fila aunque la gráfica no la tenga, como el informe
  corto (F-M31). Va con el informe corto en `servidores`: lo que una
  integrada no tiene no se escribe, como en la ventana.
* **El informe con permisos, sin probar con los AppImage de la prueba1** ·
  media · sin permisos se generó con los dos AppImage del CI, en este equipo
  y con los tres volcados, y con entradas raras. Con permisos no: polkit
  pide la contraseña (`auth_admin_keep`) y la noche del 19 no había nadie
  delante. Probar `--report` y «Ver y guardar el informe…» → «Dar
  permisos» con los dos antes de publicar.
* `registro.py` · baja · la hora del CSV va sin fecha, y las cabeceras se
  repiten cuando un aparato publica varias etiquetas iguales.

## Privilegios y privacidad

* `volcado.py` · baja · si algún proveedor llega a leer el `subsysnqn` de
  un NVMe: cuando el controlador no da uno, el kernel lo forma con el serial
  pegado detrás de dos números hexadecimales
  (`nqn.2014.08.org.nvmexpress:%04x%04x<serial><modelo>`, `nvme_init_subnqn`).
  Un serial de solo cifras ya no se encontraría ahí, porque un serial
  hexadecimal se busca como palabra hexadecimal. Antes de leerlo, ese archivo
  va a `SERIAL_FILES`, para que el volcador lo vacíe.

* `privileged/helper.py` · baja · aplazado por mí: el TDP de fábrica
  de un Intel está en `MSR_PKG_POWER_INFO` (0x614), que el ayudante no tiene
  en su lista. Con él, un portátil cuya BIOS sube el PL1 por encima del TDP
  (un i5-5200U de 15 W con PL1 y PL2 en 25 W) lo diría al lado del límite.

* `privileged/helper.py`, `privileged/client.py` · media · los topes de
  tamaño del protocolo se comprueban después de reservar la memoria (F-M24),
  y el `timeout` de `request()` no acota la lectura (F-M25).
* **F-M26 · `privileged/client.py`** · media · tras una respuesta ilegible no
  se cierra el canal, y desde ahí cada respuesta llega con una de retraso.
* **F-M27 · `privileged/helper.py`** · media-baja · la lista blanca de MSR
  tiene nueve registros que no se usan. Va como propuesta antes que código.
* `updates.py` · baja · sin firma: el SHA-256 sale del `SHA256SUMS` de la
  misma release, así que protege de una descarga rota, no de quien pudiera
  escribir en las releases del repositorio.
* `privileged/instalar.py` · baja · el ayudante llega por la tubería sin
  longitud ni suma: si Silux muriera a mitad de escribirlo se instalaría
  cortado (no arrancaría y saldría como desactualizado). Son 27 KB, que caben
  en el búfer de la tubería, así que en la práctica no pasa.
* `privileged/helper.py` · baja · un JSON anidado miles de veces cabe en el
  tope de petición; con 3.14 no pasa nada, con el Python del sistema de una
  distribución vieja podría lanzar `RecursionError` y cerrar el ayudante (solo
  a sí mismo). Por comprobar con 3.10; va con el próximo cambio del ayudante.
* `ui/app.py` · media-baja · «Actualizar el ayudante» lanza el instalador
  sin aviso previo, y la ventana de la contraseña enseña la orden de
  `python3` con código dentro: el instalador no tiene regla de polkit propia.
  «Qué pasa al dar permisos» avisa de esa ventana; este botón no.
* `ui/app.py`, `ui/pages/storage.py` · baja · con el ayudante instalado que
  no arranca, Inicio ya lo dice, pero la barra de estado y Almacenamiento
  siguen hablando de «versión anterior». Va con la propuesta de textos.
* `privacidad.py`, `tools/volcar_equipo.py` · media-baja · `--anonymous` da
  la misma IP a todas las interfaces, y los volcados la misma dirección
  física: dos tarjetas iguales delatan que la captura está tocada.
* `kernel_messages.py`, `kernel_log.py` · baja · en lo anónimo, un error del
  kernel sale entero solo si es uno de los mensajes de esa tabla, y su driver
  solo si está en la lista: los demás son «usb 1-2: …» o «kernel: …». Con
  cada informe que traiga uno nuevo, añadirlo con su archivo de Linux.
* `free_text.py` · baja · en el nombre de un servicio que falla no se tapa un
  usuario de una o dos letras.

## Empaquetado y CI

* `tools/build_appimage.py` · media · las AppImage enlazan las licencias de
  las bibliotecas MIT, BSD, zlib y parecidas, pero no llevan su texto, que
  esas licencias piden junto al binario; tampoco el del código de otros que
  va dentro de Qt. Cambian con la base: el empaquetador tiene que copiar
  `/usr/share/doc/PAQUETE/copyright` de cada una al construir, y los de
  Python, Qt y el arranque.
* `tests/test_compatibility_table.py` · baja · solo mira los procesadores:
  una gráfica de un volcado que falte en `docs/compatibilidad.md`, o una de
  más, pasa.
* AppRun · media · para la 12.9 · con una glibc anterior a la 2.34, el AppImage normal no
  avisa: su Python arranca (pide 2.17), pero la ventana se cae al importar
  Qt con una traza que acaba en «version `GLIBC_2.34' not found», y con
  doble clic no se abre nada. El procesador sí tiene su guarda, con el
  mensaje y la notificación de escritorio; la glibc podría tener la misma,
  pidiendo la compat.
* `tests/qt.py` · baja · con Python 3.10 y PySide6 6.9.3, un proceso de la
  suite revienta al terminar, después del último test: `_cerrar` (en
  `atexit`) borra las ventanas que quedan con `shiboken6.delete`, y la pila
  acaba en `Shiboken::BindingManager::releaseWrapper`. No cambia el
  resultado, pero se ve como «Fatal Python error» al final del registro.
  Pasó en las dos vueltas de la suite del compat hechas aquí, con y sin
  `qt.flush_deletes`.
* `ui/full_report.py`, `tests/` · media · con Python 3.14 y PySide6 6.12.0,
  borrar una ventana entera revienta muy de vez en cuando: tres veces en los
  tests del 22 y 23 de diciembre de 2026, y una de ellas en `build`, que
  borra la ventana con la que escribe el informe. En los tres volcados de
  memoria la pila acaba en `Shiboken::BindingManager::unregisterWrapper`, y
  el objeto (dos `QVBoxLayout` y un `Label`) tiene cero referencias y su
  puntero a C++ a nulo. Es de PySide, y se provoca con 30 líneas sin Silux,
  con la 6.12.0 y la 6.12.1 (con la 6.9.3, no): `layout.itemAt(i)` deja
  apuntado un envoltorio del elemento; si Qt borra ese elemento con el layout
  vivo (`deleteLater` de su widget), nadie lo desapunta, y si otro objeto cae
  en la misma dirección, `Shiboken::Object::destroy` lo libera y lo sigue
  usando. En Silux no se ha visto fuera de los tests: ninguna coincidencia de
  direcciones en 655 pasos de uso. Arreglo posible: `shiboken6.invalidate`
  del elemento después de mirarlo, en los sitios que recorren un layout. Y
  falta informarlo a PySide.
* `tools/probar_en_minimo.py` · media · pasa la suite como root dentro del
  contenedor y sin `.git`, y el CI como usuario normal y con el repositorio:
  en `master` da 147 fallos que el CI no tiene (avisos y candados de
  permisos, `git ls-files`). No puede salir en verde; hasta arreglarlo, sirve
  comparando con lo que da sobre `master`.
* `tools/build_appimage.py` · media · entran bibliotecas que nada de dentro
  pide: `libbrotlidec`, `libpng16`, `libsystemd`, `libuuid`, `libXau`,
  `libXdmcp` y `libffi`. Llegan porque `ldd` lista también lo que piden las
  del sistema (fontconfig, freetype, libxcb, dbus), y con el
  `LD_LIBRARY_PATH` del AppImage sustituyen a las del sistema para ellas.
  La regla: no copiar lo que solo piden las que se dejan al sistema.
  libexpat ya está fuera por eso.
* `tools/build_appimage.py` · baja · `--container` se traga `--keep` y
  `--appdir-only`; `appimagetool` se descarga en cada construcción sin fijar
  su hash.
* `tools/build_appimage.py` · media · en un KDE con el miniaturizador de
  AppImage, Dolphin no enseña el icono del de Silux y sí el de otros. El
  `.DirIcon` publicado es correcto: un enlace a `silux.png`, el logo en PNG
  de 256 px, como en los AppImage que sí salen (mismo runtime, zstd y
  cabecera del squashfs), y `unsquashfs` lo lee bien. Sin reproducir: falta
  ver qué devuelve libappimage con este archivo en ese equipo.
* `tools/build_appimage.py` · baja · construido con `--container` en un
  sistema con SELinux, el squashfs se lleva las etiquetas `security.selinux`
  como xattr. Los del CI no las llevan.
* `.github/workflows/appimage.yml` · baja · `contents: write` para todo el
  flujo; las acciones van por etiqueta y no por SHA; comprobar que el
  AppImage arranca es un `--help`, que no carga el plugin de plataforma ni
  mira si pinta sus iconos.
* **F-M37 · `tools/probar_en_minimo.py`** · media · cualquier fallo del
  contenedor se anuncia como «la suite no pasa», y dentro corre como root.
  Como root no hay candados ni avisos de permisos, y `/proc/self/mounts` es
  el del contenedor: el 22 de noviembre de 2026 dio 88 fallos y 6 errores en
  `master`, los mismos test a test que con la zona 8 del inglés, y un
  `Segmentation fault` al salir. El CI, que no corre como root, pasa en 3.10.
* El paso de tests del CI solo busca `FAILED` y `ERROR`: un aborto sale sin
  la causa.
* Tests que leen la máquina y fallan a veces con la suite en paralelo:
  `test_avisos.py::test_no_salta_ningun_aviso_en_reposo` y
  `test_segundo_plano.py::TestCargarUnModulo::test_un_fallo_de_verdad_se_ensena`.
  Y uno del servidor de informes:
  `test_report_server.py::TestWhatIsRefused::test_too_big_as_sent` dio
  `BrokenPipeError` una vez: el servidor contesta 413 y cierra antes de que
  el test acabe de mandar. Falta mirar si el «Enviar» de Silux, con un
  informe así, enseña el 413 o un fallo de red.
* `tests/test_al_momento.py` no cubre Batería: ningún volcado tiene una.
* `.github/workflows/tabla-cpu.yml` · baja · el paso que abre el PR no se ha
  visto correr. Se lanzó a mano tres veces (el 19 y el 20 de noviembre de
  2026): dos sin nada nuevo, y la del medio falló antes, al bajar el
  `cpuid`. Todo lo anterior a ese paso, con las cinco fuentes, sí ha
  corrido.

## Menores

* `render.kernel_version` · baja · el kernel de la Ubuntu en desarrollo
  (`linux-unstable`) es un candidato y su `uname -r` no lo dice
  («7.4.0-3-generic»): solo está en `/proc/version_signature`, que Silux no
  lee ni el volcador guarda.
* **El historial de las gráficas: lo que las revisiones de la rama dejaron
  para después** (16 de diciembre de 2026):
  - `history_store.py` · baja · las claves que cambian de un arranque a otro
    (`disk:sdb`, `temp/disk` = el disco más caliente, la gráfica de Inicio
    según `working_gpu`) juntan aparatos distintos en un mismo historial;
  - `history_store.py` · baja · si el `join` de 10 s de `close()` caduca, se
    suelta el `flock` con el hilo aún escribiendo, y un historial que se
    vuelve a encender abre un segundo escritor sobre el mismo archivo;
  - `ui/app.py` · baja · al apagar o encender el historial en Ajustes, la
    ventana espera a la última tanda del escritor o a abrir el archivo, como
    al salir: normalmente milisegundos;
  - `settings.py` · baja · un segundo Silux guarda al cerrarse sus ajustes
    encima de los del primero: un «Guardar el historial» apagado en uno vuelve
    a encenderse. Es de todos los ajustes, no solo de este;
  - `ui/pages/settings.py` · baja · «Restablecer» vuelve a encender el
    historial sin decirlo aparte (está en la misma página que se restablece).
* `render.py` · baja · `maker` no quita la razón social seguida de un
  paréntesis: «KYE Systems Corp. (Mouse Systems)», de usb.ids.
* `providers/devices.py` · baja · un mando 8BitDo Ultimate 2 sale como
  «teclado»: tiene una interfaz HID de arranque de teclado junto a la XInput
  (clase ff, subclase 5d). `_kind` mira el protocolo sin comprobar que la
  subclase sea la de arranque (la 01, la única en la que el protocolo
  significa algo según HID 1.11), y los volcados no guardan
  `bInterfaceSubClass`: con ella se reconocería el mando. Mientras tanto no
  lleva icono, porque tiene una interfaz que no es de entrada.
* `providers/devices.py` · baja · los controladores de luces que se presentan
  con la interfaz de arranque de un teclado salen como «teclado», y con su
  icono: el ITE 048d:8297 de las placas Gigabyte (volcado `5800x3d`) y el
  «Intel ARC RGB Controller» (`ryzen7-5800x-arc-a770`). Sus interfaces son
  las mismas que las de un teclado de verdad (una sola, 03/01, o esa y otras
  dos HID), así que con lo que se lee hoy no se distinguen. Lo mismo con
  «ratón»: lo dicen de sí el mando giratorio Griffin PowerMate
  (`ryzen-ai-max-395`) y la tableta Wacom Intuos5 (`i5-8600k`), por su
  interfaz de arranque de ratón. El descriptor de
  informes HID (`report_descriptor`, bajo cada interfaz) dice qué es cada
  aparato (teclado, ratón, rueda, lápiz); habría que leerlo y guardarlo en
  los volcados.
* `providers/devices.py` · baja · un adaptador Wi-Fi USB de Realtek
  (`rtw88_8821au`) sale como «propio del fabricante»: su clase es 0xff, pero
  su interfaz publica una carpeta `net/`. Un aparato se conoce por lo que
  publica: una interfaz con `net/` es de red. Se ve en
  `ryzen3-4100-acpi-cpufreq`.
* `volcado.py` · baja · el anonimizado cubre como `/media/unidadN` montajes
  del sistema que no están en `_SYSTEM_MOUNTS` (un subvolumen en
  `/var/tmp`), y el anexo numera las unidades en otro orden que el texto del
  informe. No filtra nada, pero confunde al revisar.
* `tools/montar_equipo.py` · baja · la ventana con un volcado montado enseña
  el historial de pruebas de quien la abre («Última prueba de memoria»): las
  capturas de revisión lo mezclan con el equipo volcado. Los tests ya lo
  aíslan.
* `tools/montar_equipo.py` · media · con un volcado montado, el cliente del
  ayudante (`privileged/client.py`) llama al ayudante instalado en el
  sistema, y lo que contesta es el hardware de quien desarrolla: el informe
  del `ryzen3-3100` salió con «Permisos: sí», DDR4-2666 en los canales A y
  B y el MSR del i5-10400 leído como de AMD. Los tests apuntan el ayudante a
  una carpeta vacía (`tests/__init__.py`); `montar_equipo.py` debería hacer
  lo mismo, o el cliente no llamarlo con `SILUX_SYSROOT` puesto (toca
  `privileged/`: propuesta antes). Hasta entonces, un informe se revisa con
  su referencia de `tests/fixtures/screens/`, no con `--report` montado.

De la quinta auditoría, sin comprobar uno a uno si siguen igual:

* `privileged/helper.py`: `cpu: true` cuenta como CPU 1.
* `pci.ids` se lee sin caché; el estado anterior de red y discos crece sin
  límite con cada `veth`; el nombre de equipo `(none)` llega crudo;
  `power_supply` no filtra por `scope`; `alarm_level` dice «alto» también por debajo del mínimo.
* Al ordenar el árbol ascendente las celdas vacías salen primero; el CSV pierde
  precisión con `{v:g}`; un fallo al cargar un driver se titula «Se ha parado
  la grabación».
* Cancelar no interrumpe una medida en curso (`time.sleep` de hasta 1800 s);
  `mprotect` sin `argtypes`; `history.save` con un `.tmp` fijo y sin cerrojo.

## Propuestas sin aplicar

* **ARM de 64 bits (aarch64)** (a medias, experimental). Hay una Raspberry
  Pi 3 B+ para probarlo, y su volcado está en la suite
  (`cortex-a53-raspberry-pi-3b-plus`), junto a los de una Surface Pro 11 con un
  Snapdragon X Plus (`snapdragon-x1p-64-100`) y una Orange Pi 5 Pro con un
  RK3588 (`cortex-a76-orange-pi-5-pro`), de informes. Para lo que no
  pueden enseñar, los tests usan equipos inventados, y dicen qué confirmaron
  los reales (`tests/made_up_arm.py`).
  - **Hecho**:
    - el equipo, su fabricante y el SoC por el device tree donde no hay DMI
      (`providers/devicetree.py`), y el SoC también donde lo hay;
    - el procesador por su MIDR, en su propio campo; los tipos de núcleo por
      `cpu_capacity`, y los nombres que le faltan a libcpuid, del kernel
      (`tools/gen_linux_tables.py`);
    - lo que no existe en ARM (CPUID, MSR, RAPL, SMBIOS, SPD, BIOS, chipset,
      PCI de una gráfica del SoC) dice «no aplica» o no sale;
    - las cachés sin tamaño se dicen, no se inventan;
    - la gráfica del SoC por el nombre que le da su driver, y la tarjeta SD
      como tarjeta SD;
    - **privacidad**: el número de serie de la placa, tapado en
      `/proc/cpuinfo`, en el device tree y en `soc0`: en el volcado, el
      registro y `comprobar_privacidad.py`. El nombre de un controlador USB
      del chip (`3f980000.usb`, `xhci-hcd.0.auto`) no es un número de serie, y
      se deja;
    - el aviso de voltaje bajo de una Raspberry Pi (`in0_lcrit_alarm` de
      `raspberrypi-hwmon`), en Sensores;
    - las zonas térmicas del device tree (`providers/thermal_zones.py`): la
      temperatura del procesador en cualquier placa que la dé, desde dónde la
      frena el kernel, dónde la apaga y si la está frenando;
    - de la gráfica del chip (`providers/soc_gpu.py`), el uso con v3d, el
      reloj por devfreq y su temperatura. Sus drivers la suspenden entre dos
      fotogramas: eso no es una tarjeta dormida;
    - el nombre de la Wi-Fi y del Ethernet de la placa
      (`providers/board_net.py`);
    - lo que solo sabe el firmware de una Raspberry Pi
      (`providers/pi_firmware.py`), con una lista cerrada de preguntas;
    - una máquina virtual ARM, por el fabricante que dice el DMI o por el
      device tree de QEMU.
  - **Falta**:
    - **ver una cámara en el conector de una Pi**, y un 1 en
      `in0_lcrit_alarm`: los dos salen del código del kernel. Una cámara
      saldría con el nombre de su receptor («unicam-image»), no con el de su
      sensor;
    - **ver en una placa de verdad** el Ethernet del chip: está hecho con el
      código y los device tree del kernel 7.4. Y la
      gráfica de una Raspberry Pi 4, una 5 y una Le Potato, que su driver
      suspende entre dos fotogramas: solo se ha probado con equipos
      inventados. Hace falta un informe de cualquiera de las tres. El
      firmware, la zona térmica, los nombres del Ethernet y de la Wi-Fi, la
      velocidad de su enlace y la prueba de memoria ya se han visto en una
      Raspberry Pi 3 B+;
    - **por qué baja el reloj durante la prueba de procesador**: la prueba ya se
      ha hecho en una Raspberry Pi 3 B+ y en un Snapdragon X Plus. En el
      segundo el reloj cayó de 3,4 GHz a 850 MHz, y ningún dato de los que se
      leen dice por qué. Candidato: `scaling_max_freq`, donde el driver
      `scmi-cpufreq` apunta el límite que pone el firmware;
    - **la página de Cachés donde el kernel no publica la carpeta `cache`**:
      dice «—» y no explica por qué. También en una máquina virtual de x86;
    - **el Vulkan de una Mali Midgard** (RK3399): Mesa no lo hace para ellas y
      el aviso sale como un fallo, no como lo normal. El driver del kernel,
      `panfrost`, es el mismo que el de otras que sí lo tienen, así que hay que
      distinguirlas por su familia;
    - **una placa de dos procesadores cuyo device tree no los separa**
      (`cpu-map` sin `socketN`): sale con uno, como dice el kernel desde
      Linux 6.0;
    - **el chip de una Wi-Fi de Broadcom con el firmware comprimido en zstd**
      (Ubuntu, Arch): la AppImage de ARM lleva Python 3.13, que no lo abre, y
      sale «Wi-Fi de Broadcom»;
    - **el modelo de una Wi-Fi de Texas Instruments por SDIO**: los WL12xx y
      los WL18xx dan el mismo número (`wl1271_devices`,
      drivers/net/wireless/ti/wlcore/sdio.c), así que solo sale su fabricante;
    - **la escala de la prueba de disco** salió una vez sin colocar en una
      Raspberry Pi, encima de «Lectura». Sin colocar ya no tapa nada; no se
      sabe cómo llegó a eso;
    - **«desde el arranque» en el frenado de una Raspberry Pi**: el driver
      `raspberrypi-hwmon` le pide al firmware cada dos segundos que olvide esos
      avisos. Falta saber si los borra también para quien pregunta por
      `/dev/vcio_gencmd`;
    - el uso de la gráfica con lima, panfrost, panthor y msm: solo lo dan por
      programa, y con panfrost y panthor hay que encenderlo escribiendo como
      root;
    - **el fabricante de una tarjeta SD** solo se dice en la ranura de una
      placa con device tree; en un lector de x86 sigue sin salir;
    - **la clave de un chip repetido por USB**: sin PCI, el controlador USB
      es un dispositivo de plataforma, y la ruta de udev empieza por
      `platform-…` (algo como `platform-3f980000.usb-usb-0:1.2` en una Pi 3,
      sin comprobar en una), no por
      `pci-…`. `hwmon._usb_path` solo sube hasta un PCI: en ARM devuelve
      nada y la clave se queda con el nombre del dispositivo. Con un volcado
      de ARM, añadir el caso de plataforma.
  - **El empaquetado de aarch64**:
    - **hecho, experimental**: uno solo para todos los sistemas de 64 bits,
      desde glibc 2.30, y donde no puede ir dice por qué
      ([empaquetado.md](empaquetado.md)). Con un kernel de 32 bits no puede
      avisar: lo dice la descarga;
    - probar las medidas del módulo nativo, que hoy son de x86;
    - la memoria: la Pi 3 B+ tiene 1 GB, y el presupuesto de 200 MB es un
      quinto. Con la ventana abierta gasta de 172 a 184 MB (RSS, unos 85
      compartidos) y de un 23 a un 33 % de un núcleo.
  - **Los volcados que harían falta**, además del de la Pi 3 B+: un
    big.LITTLE (un RK3588, para los tipos de núcleo); una Pi 4 o 5; un
    portátil ARM con UEFI, ACPI y SMBIOS (Snapdragon X), y un servidor o una
    máquina virtual ARM con SMBIOS (Ampere, Graviton).
  - **Una gráfica de plataforma** (vc4 de la Raspberry Pi, panfrost o lima
    de Mali, msm, asahi, etnaviv): no cuelga de PCI. Sin `cardN` en
    `/sys/class/drm`, un equipo con device tree no prueba que no tenga
    gráfica: puede ser que su driver no esté cargado. Ahí Inicio no esconde la
    tarjeta de la gráfica: «—» con su porqué. En la Pi 3 B+, vc4 sale en
    `card0` y responde a OpenGL.
  - **Un volcado arrancando con `nomodeset`**: con él, `simpledrm` o `efifb`
    son lo único que hay en `/sys/class/drm`. Esos nodos no son una gráfica y
    se apartan antes de decidir si hay alguna; la gráfica de verdad sale del
    bus PCI. Sin volcado real, esa regla también está sin test.
* **RISC-V** · baja · sin CPUID ni una línea «model name» en `/proc/cpuinfo`,
  el procesador sale «?» en el informe, y «no está en la tabla de esta
  versión» va dos veces en su nombre en clave. RISC-V publica `isa`, `mmu`,
  `uarch` y los `mvendorid`/`marchid`/`mimpid`: hace falta un volcado de
  uno para decidir qué nombre dar.

* **Una revisión de limpieza del código** (después de la prueba13).
  Objetivo: código profesional, fácil de mantener y de leer, sin parches
  sueltos. Primero solo el mapa, sin cambiar nada: todas las excepciones por
  hardware (filtros, nombres, casos especiales), con dónde está cada una, qué
  equipo la provocó y cuáles se pueden juntar en una regla o pasar a una
  tabla de `silux/db/`; el código repetido; las funciones demasiado largas;
  los nombres poco claros o en español. Luego, si se decide, se limpia por
  partes.
* **La ficha del chip de la gráfica** (idea, después de la prueba13), como la
  de TechPowerUp. Sin tabla se puede calcular: las unidades de sombreado a
  partir de las CU, los TFLOPS en FP32 con el reloj máximo, y las tasas de
  píxeles y de texturas con los ROP y las TMU. Necesita una tabla propia por
  chip en `silux/db/`: la arquitectura, la generación, el proceso en nm, la
  fundición, los transistores, el tamaño del die y la fecha de salida. La
  tabla se hace con fuentes públicas (las especificaciones de AMD, Intel y
  NVIDIA, Mesa, el kernel, Wikipedia), nunca copiando la base de datos de
  TechPowerUp.
* **La presión del sistema (PSI) para «¿Qué frena tu equipo?»** (idea, sin
  escribir). `/proc/pressure/{cpu,memory,io}` dicen qué parte del tiempo hubo
  tareas esperando CPU, memoria o disco: `some` y `full`, medias de 10, 60 y
  300 s y un total en µs, que es un contador y va por `providers/counters.py`.
  - Se lee sin permisos desde que existe (4.20, modo 0444; 0666 desde 5.13,
    y escribir pide CAP_SYS_RESOURCE salvo los avisos de 2 s desde 6.5).
  - Lo que cambia es si existe. Lo traen encendido Debian 12 y 13, Ubuntu
    22.04 y 24.04 (y Mint, que usa su kernel), Fedora, Arch, `gentoo-kernel`
    y Tumbleweed. Lo compilan apagado (`CONFIG_PSI_DEFAULT_DISABLED=y`)
    RHEL y CentOS Stream 9 y 10, openSUSE Leap 15.x y 16.0 y el kernel de
    antiX: sin `psi=1` en el arranque no hay `/proc/pressure` (desde 5.6;
    antes el archivo estaba y leerlo daba EOPNOTSUPP). Un kernel de Gentoo
    hecho a mano lo tiene si se activó (Kconfig: «Say N if unsure»).
  - La línea `full` de `cpu` no significa nada para todo el sistema: de 5.13
    a 5.18 da números, desde 5.19 ceros. `irq` (6.1, con
    `IRQ_TIME_ACCOUNTING`) solo está en Fedora, Arch, `gentoo-kernel` y
    CentOS Stream.
  - En un contenedor es la de todo el sistema, salvo con LXCFS (LXC,
    Incus), que pone la del contenedor.
  - Si falta, la nota dice que el kernel no lo publica, y que se enciende con
    `psi=1` cuando la configuración del kernel (`/proc/config.gz` o
    `/boot/config-*`) dice que está compilado y apagado.
  - Fuentes: `kernel/sched/psi.c` en cada etiqueta y la configuración de cada
    distribución.
  - Cómo, con las ideas de un tester (su crédito irá en el código y en
    Acerca de, con su permiso, cuando se haga): la presión de un
    intervalo es lo que avanza `some_total` (y `full_total`) dividido por el
    tiempo, por `providers/counters.py`, no las medias `avg10`/`avg60`. Si la
    presión de CPU coincide con la de memoria o la de disco, el cuello de
    botella probablemente es la RAM o el disco. Y su límite, dicho en la
    interfaz: PSI mide espera, no lentitud por hilo. En Python puro, sin
    pandas ni numpy.
  - El objetivo: ver con el tiempo cuándo el procesador se
    queda corto para lo que se le pide, para saber cuándo cambiar de equipo.
    Solo cuenta el tiempo con el equipo en uso, no el reposo; se guarda
    cuánto rato hubo espera alta, no solo la media; se enseña la tendencia
    de semanas o meses, y una carga larga (renderizar, compilar) sale tal
    cual, no como fallo.
  - Más adelante, con historial o bandeja: «¿Te hace falta más RAM?», con
    los días de presión de memoria de todo el sistema (`/proc/pressure/memory`)
    y los zócalos libres. Nada por programa: Silux no es un administrador de
    tareas.

* **Tendencias con el historial** (idea, a largo plazo). Con meses de
  medidas, ver si algo empeora: Mann-Kendall sobre una prueba térmica fija
  (la misma carga y la misma duración; la temperatura y la frecuencia
  sostenida del final) diría si la pasta térmica o el polvo empeoran el
  equipo. No supone ninguna distribución y aguanta huecos, pero pide bastantes
  medidas espaciadas. La temperatura de la habitación influye y no se lee: el
  resultado lo dice, y medir la subida sobre el reposo de antes de la prueba
  la compensa en parte.

* **El informe con permisos donde no hay polkit** (propuesta, sin escribir:
  toca privilegios). En antiX y otros sistemas sin systemd lo correcto es
  instalar `pkexec`, `libpam-elogind` y un agente de polkit
  ([dependencias.md](dependencias.md)). `sudo silux --report` funcionaría,
  pero corre el programa entero como root (Qt, los analizadores de SMBIOS,
  SPD y EDID, los hijos que preguntan a OpenGL y Vulkan), justo lo que el
  ayudante mínimo evita. La alternativa segura sería que `--report` lanzase el
  mismo ayudante con `sudo` en vez de `pkexec` cuando falta polkit: el resto
  seguiría sin privilegios. Propuesto, sin decidir.

* **La frecuencia media de una Intel por el ayudante** (propuesta, sin
  escribir: toca su lista blanca). Sin permisos, la frecuencia es la media de
  las lecturas de `act_freq` que pillan despierta a la gráfica, cada 250 ms;
  con un video 4K60 (despierta el 18 % del tiempo) uno de cada tres segundos
  no la pilla ninguna y sale la pedida. El PMU de i915 publica
  `actual-frequency` y `requested-frequency` acumuladas por el kernel: dos
  eventos más en `PMU_EVENT`, del mismo PMU que ya se abre. Falta medirlo en
  el T14 contra `intel_gpu_top`; propuesto, sin decidir.

* **Leer con el ayudante instalado sin contraseña** (idea a revisar con
  calma, no decidida). Hoy la regla es `auth_admin_keep`: la contraseña se
  pide al dar permisos y polkit la recuerda unos minutos para ese proceso.
  La idea: `allow_active = yes` para la sesión local activa, y que Silux se
  conecte al abrirse solo si `pkcheck` confirma que no saldrá ninguna
  ventana. Lo que lee el ayudante quedaría al alcance de **cualquier
  proceso** del usuario de esa sesión, sin contraseña: la tabla SMBIOS
  entera (números de serie de placa y memoria), SMART (serie del disco), 16
  MSR de una lista blanca, los contadores de la gráfica y del tráfico de
  memoria y la energía de RAPL. Riesgos: (1) un proceso comprometido de la
  sesión llega a un proceso root sin contraseña, y un fallo del ayudante
  pasaría a ser root sin contraseña; (2) la energía y los contadores leídos
  miles de veces por segundo reabren el canal lateral por el que el kernel
  cerró `energy_uj` en la 5.10 (Platypus, CVE-2020-8694) y por el que los
  contadores uncore van detrás de `perf_event_paranoid`; (3) las series
  dejan de ser solo de root. Lo que haría falta en el lado de root si algún
  día se hace: un solo ayudante a la vez (cerrojo en `/run`); el mínimo de
  100 ms entre lecturas de energía y contadores ya está. Las sesiones remotas o
  inactivas seguirían pidiendo la contraseña. El 20 de noviembre de 2026
  preferí pedir la contraseña antes que dar root sin ella a cualquier proceso
  de la sesión.

* **Grabar una sesión** (después de la 0.4): empezar, pausar y parar, por
  ejemplo mientras se juega, con un resumen al final: máximos, medias y si
  algo se frenó por temperatura. Hoy `registro.py` graba a CSV sin resumen.
* **La última hora de cada sensor** (después de la 0.4): un historial en
  memoria mientras Silux está abierto, en Sensores y en las gráficas de cada
  página, con un selector de tramo (1 min, 10 min, 1 h) y, al pasar el ratón,
  el valor y la hora de ese punto. Se pinta agrupando por píxel (el mínimo y
  el máximo de cada columna), para no perder picos ni gastar CPU, y dentro de
  los 200 MB del presupuesto (aviso por encima de 180).
* **Modo bandeja del sistema** (después de la 0.4): opcional y apagado de
  serie, en Ajustes «Al cerrar la ventana: salir / seguir en la bandeja». En
  la bandeja no se pinta nada: solo se leen los sensores para el historial,
  gastando lo mínimo. Por seguridad, en la bandeja el ayudante con permisos
  se cierra (o lo elige el usuario). Comprobar GNOME (necesita la extensión
  AppIndicator) y KDE. Donde no hay bandeja (un gestor de ventanas sin ella;
  `QSystemTrayIcon.isSystemTrayAvailable()`), la opción no se ofrece y Silux
  funciona como siempre. Y con eso, alertas opcionales por notificación del
  sistema (la temperatura del procesador o de la gráfica por encima de un
  límite).
* **Medidas finas, solo si se pueden hacer de forma fiable** (después de la
  0.4):
  - La topología exacta del procesador: qué núcleos comparten cada caché
    (`shared_cpu_list` y `size` de `cache/index3` de cada hilo), núcleos P
    y E en Intel y, en los Ryzen X3D, qué CCD lleva la 3D V-Cache (clave en
    los de dos CCD, como el 7950X3D). Primer paso: «Núcleos lógicos»
    agrupado por L3 (CCD o CCX) y por tipo de núcleo, solo con más de un
    grupo; la etiqueta «3D V-Cache» en los X3D («CCD 0 · 96 MiB 3D
    V-Cache»); y el modo del driver `amd_x3d_vcache` (Linux 6.13,
    `amd_x3d_mode`: `frequency` o `cache`) donde exista. Es la base del
    mapa de núcleos dibujado.
  - La latencia de caché en ciclos y en curva (latencia según el tamaño de
    los datos), que enseñe dónde acaba cada nivel, como AIDA64.
  - El ancho de banda de la memoria con instrucciones vectoriales: lectura,
    escritura y copia por separado.
  - En el benchmark, el rendimiento con y sin AVX2 y AVX-512.
* **Un benchmark de gráfica** (después de la 0.4).
* **Diagramas que salen de datos reales**, no decorativos: el mapa de
  núcleos de la CPU (CCD, núcleos P y E, hilos hermanos, mejores núcleos) y
  la jerarquía de cachés dibujada. Nada de dibujos inventados del hardware.
  El mapa de núcleos (después de la 0.4), en la página CPU: un recuadro por
  CCD (o por clúster en Intel) con sus núcleos dentro; los dos hilos de cada
  núcleo con su frecuencia y su uso en directo; la estrella de los mejores
  núcleos; la L3 de cada CCD debajo, marcando la 3D V-Cache en los X3D; y,
  en Intel, los núcleos P y E en grupos distintos. Todo de datos reales
  (sysfs y CPUID), y validado con informes de equipos de dos CCD y con
  núcleos P y E antes de enseñarlo.
* **Escritorios**. Probado aquí (KDE Plasma): los dos AppImage abren por
  Wayland y por X11 (`QT_QPA_PLATFORM=xcb`, XWayland) y pintan bien; llevan
  los plugins de plataforma de los dos y los de Wayland (decoraciones, shell).
  En KDE, `styleHints().colorScheme()` dice «oscuro» por los dos. Falta una
  máquina virtual con GNOME (Wayland: la barra de título la pinta Qt), con
  Cinnamon y con XFCE (X11 de verdad, no XWayland). Propuesta: que el tema
  «sistema» lea `QStyleHints.colorScheme()` (Qt 6.5 o posterior, que sigue el
  portal de apariencia de GNOME) en vez de deducirlo del color de la paleta,
  y que se repinte con `colorSchemeChanged` (regla 9).
* **Sensores: las interfaces virtuales**. Con Docker, el árbol y el informe
  llevan veinte bloques «Red (veth…)» a cero. Red las enseña a propósito,
  después y marcadas; en Sensores podrían ir plegadas en un grupo o fuera.
  Sin decidir.
* **Fabricantes de memoria y marcas de disco**: la tabla JEP106 (14 marcas)
  desde `decode-dimms` de i2c-tools, y la marca de un NVMe por el `pci.ids` de
  su controladora.

* **Revisión de arquitectura del código de gráficas (después de la 0.4).**
  NVIDIA (NVML y nouveau), AMD (amdgpu, radeon, la telemetría del firmware),
  Intel (i915 y xe), integradas y dedicadas: cada arreglo de una tarjeta se
  ha hecho donde caía (`providers/drm.py`, `nvidia.py`, `derived.py`,
  `rapl.py`, las páginas), y puede haber crecido a parches. Ver qué decide
  cada cosa (el nombre, el consumo, la temperatura, lo que falta por
  permisos) y si hay una sola fuente para cada una. Las referencias de
  pantalla de los 22 volcados son la red.

* **El código, en inglés (después de la 0.4).** Los nombres de funciones,
  variables, parámetros, atributos y clases, y los comentarios y docstrings,
  pasan a inglés en un proyecto propio, módulo a módulo y con los tests como
  red: un módulo por commit, sin cambiar nada de lo que hace. Cómo está el 19
  de noviembre de 2026, contado con los propios archivos de idioma como
  vocabulario (`es.json` frente a `en.json`); lo «neutro» son siglas y
  palabras que valen en los dos:

  | | Nombres | En español | En inglés | Mezclados | Neutros | Comentarios y docstrings en español |
  |---|---|---|---|---|---|---|
  | `silux/` | 7918 | 29 % | 35 % | 1 % | 35 % | 99 % de 4648 |
  | `tests/` (sin el `test_` de unittest) | 7659 | 66 % | 6 % | 1 % | 27 % | 96 % de 2192 |
  | `tools/` | 960 | 46 % | 6 % | 0 % | 48 % | 98 % de 487 |

  En `silux/`, las clases van sobre todo en inglés (67 %) y las variables,
  mitad y mitad. Los textos de la interfaz no se tocan: viven en
  `silux/db/lang/` y el original sigue siendo el español.

* **Identificar procesadores sin depender de nadie.** Hoy el nombre en clave,
  el nodo y el encapsulado salen de una tabla generada una vez (26 de agosto
  de 2026) de libcpuid y CPU-X. CPU-X está archivado desde el 27 de
  septiembre de 2026, y desde 2022 casi todos los commits a las tablas de
  Intel y AMD de libcpuid son de la misma persona. El plan:
  - Una tabla propia en `silux/db/`, con la fuente y la fecha en cada regla.
  - Intel: `arch/x86/include/asm/intel-family.h` del kernel (modelo →
    nombre en clave y segmento). Hecho: el trabajo mensual toma la etiqueta
    de la última estable de kernel.org y, si falla, se queda con la anterior
    y lo dice en el PR.
  - AMD: no hay cabecera equivalente. Rangos de familia y modelo de las guías
    de AMD (PPR y guías de revisión), con el enlace en cada regla, como ya
    hace `families.json`; el `amd.c` del kernel confirma la generación Zen de
    cada rango.
  - ARM: `arch/arm64/include/asm/cputype.h` del kernel (MIDR → núcleo).
  - Nodo y encapsulado por modelo: de las fichas oficiales (ARK, amd.com), que
    ya lee `tools/gen_memory_limits.py` para el máximo de memoria. Hoy 160
    de los 411 procesadores de referencia no tienen encapsulado en la tabla:
    casi todos anteriores a 2011, y los portátiles con zócalo (rPGA), que
    comparten nombre en clave con los soldados y solo se separan por el
    número de modelo.
  - `tools/gen_cpu_db.py` regenera la tabla de esas fuentes, y un test compara
    el JSON con lo regenerado (el contenido, no un número de versión).
  - Los informes de la comunidad: `tools/anadir_cpu.py INFORME` saca la firma
    CPUID y la marca, dice qué regla falta y escribe un caso en
    `tests/fixtures/cpus/` con lo esperado; un test parametrizado los pasa
    todos. Una generación nueva es añadir la regla de AMD con su enlace y
    pasar un informe real.
  - Transición: la tabla de libcpuid se queda congelada, con su aviso, como
    último recurso, hasta que la propia cubra lo mismo (un script lo mide
    fila a fila). Luego se quita.

* **Límites de potencia de AMD** (PPT, TDC, EDC) con `ryzen_smu`. Aplazado:
  la tabla de `ryzen_smu` no está documentada, cambia con la BIOS y leerla
  manda órdenes al firmware, así que el ayudante dejaría de solo leer. Si se
  retoma, en dos pasos: detectar el módulo sin cifras ni privilegios, y
  después, experimental, el mapa del 5800X3D verificado en la pieza.
* **El uso de una Arc con `i915` y el de `xe`**: el ayudante tendría que
  abrir también el PMU de esas gráficas. Toca privilegios: va como propuesta.
  Con `xe` tampoco se leen sus motores (`engines` cuelga de
  `device/tile0/gt0/`, no del nodo DRM como en i915), así que la ficha de
  motores no sale, y con ella el tiempo «En reposo», que sí se lee
  (`gtidle/idle_residency_ms`). Sin volcado con `xe`: el primero lo dirá.
* `ui/full_report.py` · baja · la potencia imposible de una batería (769,45 W
  del `atom-n470`, `bat.power.impossible`) sale en el informe como «Potencia: —
  (Cargando)»: el estado entre paréntesis se lee como el porqué, y el porqué de
  verdad solo está al pasar el ratón.
* `ui` · media · «nada de palabras donde va una cifra» en los núcleos de CPU
  y en la frecuencia de Gráficos, ya decidido. En la CPU, un hilo en reposo no
  tiene cifra (`freq_hz` es None; lo que da el kernel es su relleno,
  `sysfs_cpu.rest_fill_in_khz`): conserva en gris la última medida
  (`LogicalCpu.last_clock_hz`), con «En reposo: última frecuencia medida» en
  el tooltip, y «—» con el porqué si aún no hay ninguna; en la terminal, con
  un asterisco, y en el informe, que es una foto, «— en reposo». En
  Gráficos, los 0 MHz que da el driver son un dato: «0 MHz», con «en reposo»
  en la línea pequeña de su ficha. Lo mismo en Sensores, la terminal y el
  informe.
* `providers/gpu_apis.py` · baja · la línea «Sin OpenCL: no hay ningún
  driver instalado» no dice qué instalar (el paquete solo sale cuando falta
  la biblioteca que carga los drivers). Para decirlo hace falta una tabla
  por fabricante, generación, distribución y versión, con su fuente: el
  runtime de Intel cubre de Broadwell en adelante, el de cada distribución
  empieza y acaba en generaciones distintas, y varios volcados sin OpenCL
  (`atom-n470`, `core2-e7400`, `athlon-ii-x2-250u`) no tienen ningún driver
  posible.
* `providers/gpu_apis.py` · baja · Vulkan y VA-API siguen siendo un aviso en
  gráficas antiguas que quizá nunca los han tenido (`i5-2450m`, `fx-8150`,
  `atom-n470`, `core2-t5550`, `core2-e7400`). Para plegarlos hace falta saber
  qué generaciones cubre cada driver, con su fuente (Mesa, los de VA-API).
* La gráfica integrada del `i7-6700k` está en `vfio-pci` y su clase PCI es
  0x038000 («Display controller»): `drm.GRAPHICS_CLASSES` solo mira 0x0300 y
  0x0302, y no sale en Gráficos. Decidir si esa clase cuenta como gráfica.
* **Ni hecho ni propuesto todavía**, cada uno con el sitio que ya le da la
  regla 10 cuando lo tiene:
  - Thunderbolt y USB4, en Dispositivos: leer sus dominios, dispositivos,
    autorización y versión, sin permisos. Hoy solo se nombra la velocidad
    USB4 de un USB.
  - Una gráfica en una caja Thunderbolt o USB4: «Enlace», y la
    cabecera de la tarjeta en Gráficos, dicen PCIe 1.0 × 4,
    que es lo que publican siempre los puertos del túnel y no la velocidad
    real. Ya no se dice que llegue solo hasta ahí; falta un volcado de una
    para decidir qué enseñar en su lugar.
  - El firmware que falta, en la página de la pieza y resumido en Sistema:
    reconocer «Direct firmware load … failed» por dispositivo. Hoy sale
    suelto entre los errores del kernel.
  - Varios procesadores (`xeon-e5-2640-x2`):
    - **Con el ayudante:** el tráfico de la memoria es solo el del primero.
      `_open_pmu` abre cada `uncore_imc_N` en la CPU 0, y el kernel lo cuenta
      en el procesador de esa CPU. Hay que abrirlo en todas las CPU que da su
      `cpumask`, una por procesador, y sumar. Cuando se toque el ayudante por
      algo más.
    - **En la misma vez, `privileged/smbios.py`:** tiene su propia lista de
      rellenos (`PLACEHOLDERS`) y solo los reconoce si son el texto entero.
      Un «Default string-…» en el fabricante o la ranura de un módulo se
      enseñaría. La regla ya está en `model.is_dmi_filler`.
    - Los límites de potencia de los demás, y qué memoria tiene cada uno: el
      anexo de antes no los guardaba y el de ahora sí. Falta un informe nuevo
      de un equipo así para verlos.
    - Sin comprobar en ningún equipo: cuatro procesadores, dos distintos entre
      sí, un procesador de varios dies y dos AMD EPYC, que dan una temperatura
      cada uno y ninguna por núcleo (`k10temp`), y que se quedan juntas bajo el
      nombre del equipo.
    - Un ARM con árbol de dispositivos y sin `cpu-map`: los núcleos antiguos
      dan cada grupo de núcleos como un procesador, y saldría «2 ×» de uno.
      No se puede decir siempre «uno»: un servidor de dos podría no traerlo
      tampoco. Sin ver en ningún equipo.
    - Los errores que ha corregido la ECC (`edac`): el anexo ya los guarda, y
      no se enseñan en ningún sitio.
    - Los ventiladores y los voltajes de una controladora de gestión: leerlos
      es mandarle órdenes por `/dev/ipmi0`, y Silux solo lee.
  - Una prueba de estabilidad que compruebe los resultados, cargue memoria y
    gráfica a la vez y pare si algo falla o se calienta de más.
  - Qué ha cambiado en el equipo entre sesiones (un módulo, un disco, un
    driver, la BIOS), y decirlo.
  - «¿Qué puedo ampliar?»: la memoria es viable (máximo del procesador y de
    la placa, zócalos libres); las M.2 libres no son fiables. Sería una
    página nueva: propuesta, sin decidir.
* **Gráficos**: de la revisión de gráficas quedan el framebuffer de respaldo y
  dos de nouveau, y leer lo que publican `xe`, NVML, `radeon` y nouveau.
