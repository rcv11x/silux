## Inicio

Dell Vostro A840
Linux Mint 22.3 · Linux 6.14.0-37-generic · XFCE · x11 · encendido 34 min
silux-pc

> **Faltan 3 datos que necesitan permisos de administrador**
> Detalle de los módulos de memoria
> Uso de la gráfica
> Salud de los discos

### Procesador

Intel Celeron 560
1 núcleo · 1 hilo
97.8 % 1.63 GHz 63.0 °C

### Gráfica

Mobile GM965/GL960 Integrated Graphics
integrada
El uso, con permisos.

### Memoria

953.3 MiB de 1.9 GiB
49 % ocupada
Aplicaciones 801.1 MiB · Caché 624.4 MiB · Buffers 3.3 MiB · Libre 526.8 MiB

### Almacenamiento

408 GB en 3 unidades
1 × SSD · 1 × HDD · 1 × Memoria flash
105 GB libres
Ocupado 95.7 GB · Libre 105 GB · Reservado 15.3 GB · Sin montar 192 GB

### Temperaturas

Procesador 63.0 °C
a 37 °C de su límite (100 °C, crítico)
Ventilador a 4618 RPM

### Red

Sin conexión
Ninguna interfaz tiene salida a la red.

### Placa base

Portátil
BIOS A03 · 2008-09-18
BIOS heredada

## CPU

Intel Celeron 560
1 núcleo · 1 hilo · 1 socket
x86_64

> **Esta versión no lo conoce todavía**
> Este procesador no está en la tabla de esta versión de Silux.
> Se presenta como Intel(R) Celeron(R) CPU 560 @ 2.13GHz. De esa tabla salen su nombre en clave, su nodo y su encapsulado. Todo lo demás lo da el propio procesador y sale entero. Si mandas el informe (en Ajustes, o con --report), entra en la próxima versión.

> **Este equipo no lo expone**
> Este procesador no tiene driver de frecuencia (cpufreq).
> Pasa cuando el firmware no le da al sistema los estados de frecuencia —en algunas placas, con Cool'n'Quiet o SpeedStep desactivados en la BIOS— o cuando su driver no ha cargado; desde aquí no se distingue cuál de las dos. Sin él, el sistema no cambia la frecuencia del procesador.

### 3 datos de este procesador no se pueden leer en este equipo

* Voltaje: Este procesador no publica el voltaje del núcleo. Los Intel anteriores a la segunda generación de Core no lo publican.
* Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).
* Consumo: Esta CPU no expone contadores de energía RAPL. Llegó con los Intel de 2011 (Sandy Bridge) y con los AMD Zen: los anteriores, los ARM y las máquinas virtuales no lo tienen.

- Frecuencia: 1.63 GHz
- Uso: 98 % (carga 0.95)
- Temperatura: 63.0 °C

### Núcleos lógicos

- CPU 0: 1.63 GHz  63° · 97.8 %

### Potencia y reposo

- Frenos por temperatura: ninguno desde el arranque

### Procesador

- Fabricante: Intel
- Especificación: Intel(R) Celeron(R) CPU 560 @ 2.13GHz
- Arquitectura: x86_64
- Núcleos: 1
- Hilos: 1
- Virtualización: no soportada
- Voltaje: — (Este procesador no publica el voltaje del núcleo. Los Intel anteriores a la segunda generación de Core no lo publican.)

#### Identificación (CPUID)

- Familia: 6 (0x6)
- Modelo: 22 (0x16)
- Stepping: 1
- Firma CPUID: 0x00010661
- Microcódigo: 0x33

### Relojes

- Frecuencia: 1.63 GHz
- Base: 2.13 GHz
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)

Sin driver de frecuencia no hay gobernador, preferencia de energía, ni mínima o máxima del kernel. La de cada hilo es la efectiva que mide el propio procesador (APERF/MPERF) mientras trabaja; un hilo en reposo da la nominal. Este procesador no tiene turbo: su frecuencia más alta es la base.

### Jerarquía de caché

- L1 datos: 32 KiB, 8 vías línea 64 B · 1 hilo
- L1 instr.: 32 KiB, 8 vías línea 64 B · 1 hilo
- L2: 1 MiB, 4 vías línea 64 B · 1 hilo

### Juego de instrucciones

MMX · SSE · SSE2 · SSE3 · SSSE3
22 banderas detectadas por CPUID · 17 no destacadas

## Cachés

1.1 MiB de caché en total
3 cachés distintas sobre 1 núcleo y 1 hilo
L1 datos 32 KiB · L1 instr. 32 KiB · L2 1 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 1 | 32 KiB | 8 | 64 B | 64 | 1 hilo |
| L1 instr. | 32 KiB | 1 | 32 KiB | 8 | 64 B | 64 | 1 hilo |
| L2 | 1 MiB | 1 | 1 MiB | 4 | 64 B | 4096 | 1 hilo |

### Vías y conjuntos

Una caché de N vías guarda cada dirección en uno de N sitios posibles. Más vías reducen los choques entre datos que compiten por el mismo conjunto, a costa de una búsqueda más cara.

### Línea

La unidad mínima que viaja entre memoria y caché. Leer un solo byte trae la línea entera, y por eso recorrer datos contiguos es mucho más rápido que saltar por la memoria.

## Placa base

Dell Vostro A840
Portátil
BIOS heredada
Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

### Placa base

- Fabricante: Dell
- Modelo: 0G216H
- Revisión: — (El firmware de esta placa no dice su revisión.)
- Chasis: Portátil
- Fabricante del chasis: Dell

### Firmware

Con BIOS heredada no hay arranque seguro: es cosa de UEFI.

- Tipo: BIOS heredada
- Fabricante: Dell
- Versión: A03
- Fecha: 2008-09-18
- Revisión de la BIOS: 0.3
- TPM: no detectado

### Chipset

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

- Identificación PCI: 82801HM (ICH8M) LPC Interface Controller
- Puente del host: Mobile PM965/GM965/GL960 Memory Controller Hub

### Equipo

- Fabricante: Dell
- Modelo: Vostro A840

### Plataforma

- IOMMU: sin activar
- Códec de sonido: Conexant CX20561 (Hermosa)

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | Mobile GM965/GL960 Integrated Graphics | en el chipset |  | i915 |
| Gráfica | Mobile GM965/GL960 Integrated Graphics Controller (secondary) | en el chipset |  | — |
| Ethernet | Realtek RTL810xE PCI Express Fast Ethernet controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| Wi-Fi | Qualcomm Atheros AR242x / AR542x Wireless Network Adapter (PCI-Express) | PCIe 1.0 × 1 | PCIe 1.0 × 1 | ath5k |
| USB | 82801H (ICH8 Family) USB UHCI Controller #4 | en la placa |  | uhci_hcd |
| USB | 82801H (ICH8 Family) USB UHCI Controller #5 | en la placa |  | uhci_hcd |
| USB | 82801H (ICH8 Family) USB2 EHCI Controller #2 | en la placa |  | ehci-pci |
| USB | 82801H (ICH8 Family) USB UHCI Controller #1 | en la placa |  | uhci_hcd |
| USB | 82801H (ICH8 Family) USB UHCI Controller #2 | en la placa |  | uhci_hcd |
| USB | 82801H (ICH8 Family) USB UHCI Controller #3 | en la placa |  | uhci_hcd |
| USB | 82801H (ICH8 Family) USB2 EHCI Controller #1 | en la placa |  | ehci-pci |
| Sonido | 82801H (ICH8 Family) HD Audio Controller | en la placa |  | snd_hda_intel |

## Memoria

1.9 GiB utilizables
1 módulo leído de su chip SPD, catalogado a 667 MT/s · el resto no se ha podido leer; se sabe con permisos
El módulo de arriba sale de su propio chip SPD, que se lee sin permisos, y suma 1 GiB de los 1.9 GiB que ve el sistema: el resto no se ha podido leer. Qué módulos hay en cada zócalo y a qué velocidad los ha puesto la BIOS está en la tabla SMBIOS, que el kernel reserva al administrador.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.
DDR2 · 667 MT/s
Aplicaciones 801.1 MiB · Caché 624.4 MiB · Buffers 3.3 MiB · Libre 526.8 MiB
Disponible 1002.2 MiB · sin intercambio

#### Desglose del uso

- Total: 1.9 GiB
- Usada: 953.3 MiB (49 %)
- Disponible: 1002.2 MiB
- Aplicaciones: 801.1 MiB
- Caché: 624.4 MiB
- Buffers: 3.3 MiB
- Compartida: 123.2 MiB
- Libre: 526.8 MiB
- Intercambio: sin swap

En este equipo la memoria la controla el chipset de la placa, no el procesador: hasta qué velocidad llega lo decide la placa.

### 1 dato de la memoria no se puede leer en este equipo

* Este equipo no publica cuánto tráfico mueve el controlador de memoria. En este equipo el controlador de memoria está en el chipset, no en el procesador, y el kernel no tiene ese contador para él.

### Módulo 1

- Zócalo: (necesita permisos)
- Fabricante: Samsung
- Referencia: M4 70T2953EZ3-CE6
- Tipo: DDR2
- Capacidad: 1 GiB
- Catalogado a: 667 MT/s
- Funcionando a: (necesita permisos)
- Rangos: 2
- Voltaje: 1.80 V · nominal del SPD
- Formato: SODIMM
- Fabricado: semana 14 de 2008
- Banco: (necesita permisos)

El SPD de una DDR2 no tiene campo para el fabricante de los chips.

### Perfiles y temporizaciones

Lo que cada módulo declara en su chip SPD; a cuánto va de verdad lo decide la BIOS. El SPD es un chip que lleva cada módulo con sus características. Estos módulos no traen perfiles rápidos: la velocidad más alta que declaran es la de JEDEC, y a cuál van de verdad lo decide la BIOS.

| Perfil | Velocidad | CL | Latencia | tRCD | tRP | tRAS | tRC | Voltaje |
|---|---|---|---|---|---|---|---|---|
| Módulo 1 · JEDEC | 667 MT/s | 5 | 15 ns | 5 | 5 | 15 | 20 | 1.80 V |

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### Mobile GM965/GL960 Integrated Graphics

en el chipset
i915 · Mesa 25.0.7 · integrada · principal
Requiere permisos
El uso de la gráfica solo se lee con permisos de administrador.
Con permisos aparece el uso de cada motor. Las frecuencias, los monitores y lo que declaran Vulkan y OpenGL salen sin pedir nada.

#### Lo que esta gráfica no publica en este equipo

* Esta gráfica va en el chipset y no tiene sensor de temperatura propio.

- Uso: (necesita permisos)
- Frecuencia: —
- Consumo: —

#### Ahora mismo

- Render / 3D: (necesita permisos)

Esta gráfica no publica cuánto se usa su motor de vídeo.

#### Tarjeta

Una integrada de Intel no tiene BIOS de vídeo propia: va dentro del firmware del equipo. i915 no da más datos de esta tarjeta.

- Fabricante: Intel
- Driver: i915
- Versión del driver: Mesa 25.0.7
- ROPs (unidades de salida de render): — (i915 no cuenta ROPs ni motores de sombreado: el recuento de Intel son las unidades de ejecución.)
- Motores de sombreado: — (i915 no cuenta ROPs ni motores de sombreado: el recuento de Intel son las unidades de ejecución.)

##### Identificadores

- Identificador: 8086:2A02
- Subsistema: 1028:0298
- Ranura PCI: 0000:00:02.0
- Nodo DRM: card0

Una integrada no tiene reguladores de voltaje, ventilador, SoC aparte ni memoria propia. Esta no publica su temperatura, su voltaje ni si se está frenando.

#### Motores gráficos

| Motor | Función | Uso |
|---|---|---|
| rcs0 | render | (necesita permisos) |

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| OpenGL | 2.1 | 25.0.7-0ubuntu0.24.04.2 | GLSL 1.20 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| LVDS-1 | Seiko Epson | 1280 × 800 | 60 Hz | 14.1" | — | 2008 |

1 salida libre: VGA-1

## Almacenamiento

408 GB en 3 unidades
95.7 GB ocupados en 1 partición montada
1 × SSD · 1 × HDD · 1 × Memoria flash
Ocupado 95.7 GB · Libre 105 GB · Reservado 15.3 GB · Sin montar 192 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante que se lanza solo sabe pedir diagnóstico y leer unas tablas del sistema: no ejecuta órdenes ni escribe nada.

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Unidad Todas las unidades
- Leyendo: 32.8 kB/s (suma de 3 unidades)
- Escribiendo: 0 B/s (suma de 3 unidades)
- Espacio libre: 105 GB (en 1 partición)
- Más caliente: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Leyendo | Escribiendo |
|---|---|---|---|---|---|---|---|
| sdc | SanDisk SSD PLUS 240 GB | SSD | 240 GB | 95.7 GB | — | 0 B/s | 0 B/s |
| sda | ST9160827AS | HDD | 160 GB | — | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |
| sdb | Cruzer U | Memoria flash | 8.0 GB | — | — | 32.8 kB/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sdc1 | ext4 | /media/unidad1 | 216 GB | 95.7 GB (44 %) | 105 GB |

### sdc · SanDisk SSD PLUS 240 GB

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 95.7 GB · Libre 105 GB · Reservado 15.3 GB · Sin montar 24.0 GB
- Modelo: SanDisk SSD PLUS 240 GB
- Fabricante: SanDisk
- Tipo: SSD
- Conexión: USB
- Enlace: USB 480 Mb/s
- Capacidad: 240 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

Va por USB 2 (480 Mb/s), que no pasa de unos 40 MB/s. Si el disco o su caja es USB 3, en un puerto USB 3 y con un cable USB 3 iría más rápido.

#### Firmware y sectores

- Firmware: UF3600RL
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline

### sda · ST9160827AS

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
- Modelo: ST9160827AS
- Fabricante: — (El disco no dice su fabricante, ni en su modelo ni en lo que publica el kernel.)
- Tipo: HDD
- Conexión: SATA
- Enlace: SATA 3 Gb/s
- Capacidad: 160 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)

#### Firmware y sectores

- Firmware: 3.ADB
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline

### sdb · Cruzer U

Una memoria flash por USB no da temperatura ni diagnóstico.

● Sin datos
Este disco no deja leer su diagnóstico por aquí (pasa con muchas cajas USB).
- Modelo: Cruzer U
- Fabricante: SanDisk
- Tipo: Memoria flash
- Conexión: USB
- Enlace: USB 480 Mb/s
- Capacidad: 8.0 GB

El disco o su caja es USB 2 (480 Mb/s): no pasa de unos 40 MB/s, en cualquier puerto.

#### Firmware y sectores

- Firmware: 1.27
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline

## Red

Sin conexión
Ninguna interfaz tiene salida a la red.
0 de 2 activas

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| enp9s0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |
| wlp12s0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### enp9s0

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: r8169
- Modelo: Realtek RTL810xE PCI Express Fast Ethernet controller
- Ranura PCI: 0000:09:00.0

### wlp12s0

- Estado: sin señal
- Tipo: Wi-Fi
- Dirección física: 00:00:5e:00:53:b0
- MTU: 1500
- Driver: ath5k
- Modelo: Qualcomm Atheros AR242x / AR542x Wireless Network Adapter (PCI-Express)
- Ranura PCI: 0000:0c:00.0

### Interfaces virtuales

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 770 kB | 770 kB | 21 656 | 0 |

### lo

No tiene driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

- Estado: activa
- Tipo: Bucle local
- Dirección IPv4: 127.0.0.1
- Máscara: 255.0.0.0
- Dirección IPv6: ::1
- Dirección física: 00:00:00:00:00:00
- MTU: 65536

## Dispositivos

2 dispositivos USB
1 tarjeta de sonido

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Velocidad*
- Dispositivo USB 0bda:9201 · 480 Mb/s
- Dispositivo USB 0781:55a5 · 480 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| Placa base · Conexant CX20561 (Hermosa) | en la placa |

## Batería

Batería
SMP · Retenida en el tope
Li-ion
- Salud: — (El firmware declara una batería, pero su voltaje y su carga están a cero: suele pasar con una celda agotada del todo o desconectada.)
- Carga: — (El firmware declara una batería, pero su voltaje y su carga están a cero: suele pasar con una celda agotada del todo o desconectada.)
- Potencia: — (Retenida en el tope. El firmware declara una batería, pero su voltaje y su carga están a cero: suele pasar con una celda agotada del todo o desconectada.)
- Autonomía: con el cargador

### La celda

- Fabricante: SMP
- Modelo: — (El firmware no da el modelo de la celda.)
- Tecnología: Li-ion
- Voltaje: — (El firmware declara una batería, pero su voltaje y su carga están a cero: suele pasar con una celda agotada del todo o desconectada.)
- Voltaje nominal: 14.80 V
- Capacidad: — (El firmware declara una batería, pero su voltaje y su carga están a cero: suele pasar con una celda agotada del todo o desconectada.)
- Capacidad de diseño: — (El firmware declara una batería, pero su voltaje y su carga están a cero: suele pasar con una celda agotada del todo o desconectada.)

## Sistema

Linux Mint 22.3
silux-pc · encendido 34 min
Linux 6.14.0-37-generic · XFCE · x11

### Sistema operativo

Esta distribución no declara variante.

- Distribución: Linux Mint 22.3
- Versión: 22.3
- Identificador: linuxmint
- Nombre del equipo: silux-pc

### Kernel y entorno

- Kernel: Linux 6.14.0-37-generic
- Arquitectura: x86_64
- Compilación: #37~24.04.1-Ubuntu SMP PREEMPT_DYNAMIC Thu Nov 20 10:25:38 UTC 2 · gcc 13.3.0
- Init: systemd
- Escritorio: XFCE
- Sesión: x11
- Shell: bash
- Gráficos: Mesa 25.0.7
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 34 min
- Carga media: 0.95 · 0.50 · 0.73 (de 1 hilo)
- Procesos: 177
- Hilos: 427
- Archivos abiertos: 1888

### Vulnerabilidades del procesador

- Conocidas por este kernel: 18
- No afectan a este procesador: 10
- Mitigadas: 5
- Sin mitigar: 2
- Sin saber (el kernel no lo sabe): 1

#### Las que afectan a este procesador, como las describe el kernel

- itlb_multihit: KVM: Mitigation: VMX unsupported
- l1tf: Mitigation: PTE Inversion
- mds: Vulnerable: Clear CPU buffers attempted, no microcode; SMT disabled
- meltdown: Mitigation: PTI
- spec_store_bypass: Vulnerable
- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Retpolines; STIBP: disabled; RSB filling; PBRSB-eIBRS: Not affected; BHI: Not affected

### Intercambio

- Intercambio: no hay

### Arranque

- Firmware: — (Falta cuánto tardan el firmware y el cargador: ni el gestor de arranque ni el firmware lo publican.)
- Cargador: — (Falta cuánto tardan el firmware y el cargador: ni el gestor de arranque ni el firmware lo publican.)
- Kernel: 31.8 s
- Espacio de usuario: 262.4 s
- Línea de arranque: BOOT_IMAGE=/casper/vmlinuz boot=casper initrd=/casper/initrd.lz uuid=… username=mint hostname=… quiet splash --

## Rendimiento

Intel Celeron 560 · 1 núcleo / 1 hilo
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (1 hilo) · Duración: Estándar (5 min)
5 minutos con su único hilo al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

### Tus pruebas anteriores

Aún no has hecho ninguna prueba.

### Comparación

- AMD Ryzen 7 5800X3D: 990
- AMD Ryzen 7 5700X: 871
- Intel Core i5-10400: 505
- Intel Core i5-1135G7 · portátil: 281
- Intel Core i5-4590: 206

## Sensores

Solo el valor de ahora: este informe salió de la terminal, que ve una sola muestra, y el mínimo, el máximo y la media serían ese mismo valor. Salen en el informe hecho desde la ventana.

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Sensores: 10 en 3 dispositivos
*Sensor · Actual*
- Intel Celeron 560
  - Temperaturas
    - Núcleo 0 · 63.0 °C
  - Uso
    - Total · 97.8 %
    - CPU 0 · 97.8 %
  - Relojes
    - CPU 0 · 1627 MHz
- Dell Vostro A840
  - Temperaturas
    - Temperatura 1 · 69.5 °C
    - CPU 1 · 67.0 °C
    - CPU 2 · 60.0 °C
    - Otra temperatura · 47.0 °C
  - Ventiladores
    - Ventilador de la CPU · 4618 RPM
- Memoria
  - Uso
    - RAM usada · 48.7 %

### Lo que estos sensores no dicen

* Mobile GM965/GL960 Integrated Graphics: no tiene sensor de temperatura propio.

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- `drivetemp`: la temperatura de los discos SATA
  `sudo modprobe drivetemp`

**Datos que faltan:**

- `cpu.codename` (esta versión no lo conoce todavía): Este procesador no está en la tabla de esta versión de Silux.
- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `cpu.clocks.driver` (este equipo no lo expone): Este procesador no tiene driver de frecuencia (cpufreq).
- `gpus.0` (requiere permisos de administrador): El uso de la gráfica solo se lee con permisos de administrador.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (este equipo no lo expone): Esta CPU no expone contadores de energía RAPL.
- `memory.traffic` (este equipo no lo expone): Este equipo no publica cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (este equipo no lo expone): Este procesador no publica el voltaje del núcleo.
- `gpus.0.temp_c` (este equipo no lo expone): Esta gráfica va en el chipset y no tiene sensor de temperatura propio. (i915 no registra hwmon en las gráficas del chipset, y la temperatura del procesador no es la suya.)

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
