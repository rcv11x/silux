## Inicio

Orange Pi 5 Pro
- Procesador: Rockchip RK3588 · ARM Cortex-A76 r4p0 · 8 núcleos (4 grandes + 4 pequeños) · 8 hilos
- Gráfica: Mali-G610 MC4
- Memoria: 15.6 GiB
- Sistema: silux-pc · Armbian 26.11.10 noble · Linux 6.1.172 · GNOME · encendido 5 h 24 min

✓ Todo en orden: ninguna temperatura pasa de su límite · ningún servicio con fallos

> **Falta 1 dato que necesita permisos de administrador**
> Salud de los discos

### Procesador

24.7 % 2.40 GHz 67.5 °C

### Gráfica

61.0 °C
Mali-G610 MC4

### Memoria

6.8 GiB de 15.6 GiB
44 % ocupada
Aplicaciones 7.7 GiB · Caché 3.9 GiB · Buffers 303.6 MiB · Libre 3.7 GiB
Intercambio: 0 B de 7.8 GiB

### Almacenamiento

lectura 0 B/s escritura 0 B/s
23.1 GB libres · 62.6 GB sin montar · 191 GB en 2 unidades
Disco 39.9 °C

### Red

↓ 1.3 kB/s ↑ 180 B/s
enP4p65s0 · 192.168.1.120

## CPU

ARM Cortex-A76 r4p0
8 núcleos (4 grandes + 4 pequeños) · 8 hilos

### 4 datos de este procesador no se pueden leer en este equipo

* Voltaje: El voltaje del núcleo se lee de un registro que solo existe en x86. En esta arquitectura lo publica el sensor de la placa o no lo publica nadie.
* Base: Esta máquina no publica su reloj base por ninguna vía.
* Consumo: El consumo del procesador se lee de unos contadores (RAPL) que solo existen en los x86. En esta arquitectura solo sale si la placa tiene un sensor que lo mida.
* Familia, modelo, stepping, microcódigo y reloj del bus son datos de los x86. Este es ARM y se identifica de otra forma: por su MIDR, que está en su ficha.

- Frecuencia: 2.40 GHz (408 MHz – 2.40 GHz)
- Uso: 24.7 % (carga 1.35)
- Temperatura: 67.5 °C

### Núcleos lógicos

- CPU 0: 1.80 GHz · 11.2 %
- CPU 1: 1.80 GHz · 14.3 %
- CPU 2: 1.80 GHz · 4.1 %
- CPU 3: 1.80 GHz · 9.2 %
- CPU 4: 2.40 GHz · 26.0 %
- CPU 5: 2.40 GHz · 30.7 %
- CPU 6: 2.40 GHz · 36.0 %
- CPU 7: 2.40 GHz · 67.0 %

### Calor

- Límites de temperatura: crítica 115 °C
- Frenado por calor: no desde que abriste Silux

### Núcleos grandes (big)

#### Procesador

- Fabricante: ARM
- Especificación: ARM Cortex-A76 r4p0
- Nombre en clave: Enyo
- Arquitectura: aarch64
- Núcleos: 4
- Hilos: 4

##### Identificación (MIDR)

- MIDR: 0x414FD0B0

#### Relojes

- Frecuencia: 2.40 GHz
- Mínima: 408 MHz
- Máxima (kernel): 2.40 GHz
- Driver: cpufreq-dt
- Gobernador: ondemand

#### Jerarquía de caché

- L1 datos: 4 × 64 KiB, 4 vías línea 64 B · 1 hilo
- L1 instr.: 4 × 64 KiB, 4 vías línea 64 B · 1 hilo
- L2: 4 × 512 KiB, 8 vías línea 64 B · 1 hilo
- L3: 3 MiB, 12 vías línea 64 B · 8 hilos

#### Juego de instrucciones

NEON · AES · PMULL · SHA1 · SHA2 · CRC32 · LSE · FP16 · NEON-FP16 · DotProd · RDM · LRCPC · DCPOP
16 banderas, según el kernel · 3 no destacadas

### Núcleos pequeños (LITTLE)

#### Procesador

- Fabricante: ARM
- Especificación: ARM Cortex-A55 r2p0
- Nombre en clave: Ananke
- Arquitectura: aarch64
- Núcleos: 4
- Hilos: 4

##### Identificación (MIDR)

- MIDR: 0x412FD050

#### Relojes

- Frecuencia: 1.80 GHz
- Mínima: 408 MHz
- Máxima (kernel): 1.80 GHz
- Driver: cpufreq-dt
- Gobernador: ondemand

#### Jerarquía de caché

- L1 datos: 4 × 32 KiB, 4 vías línea 64 B · 1 hilo
- L1 instr.: 4 × 32 KiB, 4 vías línea 64 B · 1 hilo
- L2: 4 × 128 KiB, 4 vías línea 64 B · 1 hilo
- L3: 3 MiB, 12 vías línea 64 B · 8 hilos

#### Juego de instrucciones

NEON · AES · PMULL · SHA1 · SHA2 · CRC32 · LSE · FP16 · NEON-FP16 · DotProd · RDM · LRCPC · DCPOP
16 banderas, según el kernel · 3 no destacadas

## Cachés

6.2 MiB de caché en total
7 cachés distintas sobre 8 núcleos y 8 hilos
L1 datos P 256 KiB · L1 datos E 128 KiB · L1 instr. P 256 KiB · L1 instr. E 128 KiB · L2 P 2 MiB · L2 E 512 KiB · L3 3 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos P | 64 KiB | 4 | 256 KiB | 4 | 64 B | 256 | 1 hilo |
| L1 datos E | 32 KiB | 4 | 128 KiB | 4 | 64 B | 128 | 1 hilo |
| L1 instr. P | 64 KiB | 4 | 256 KiB | 4 | 64 B | 256 | 1 hilo |
| L1 instr. E | 32 KiB | 4 | 128 KiB | 4 | 64 B | 128 | 1 hilo |
| L2 P | 512 KiB | 4 | 2 MiB | 8 | 64 B | 1024 | 1 hilo |
| L2 E | 128 KiB | 4 | 512 KiB | 4 | 64 B | 512 | 1 hilo |
| L3 | 3 MiB | 1 | 3 MiB | 12 | 64 B | 4096 | 8 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

Orange Pi 5 Pro
Rockchip RK3588
Con permisos sale el nombre de cada ranura, si el firmware lo dice.

### Placa base

- Modelo: Orange Pi 5 Pro
- SoC: Rockchip RK3588
- Device tree: rockchip,rk3588s-orangepi-5-pro · rockchip,rk3588

### Firmware

- TPM: no detectado

### Plataforma

- IOMMU: activa (18 grupos)

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| NVMe | WALRAM 128GB | PCIe 2.0 × 1 | PCIe 3.0 × 4 | nvme |
| Ethernet | Motorcomm YT6801 Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | yt6801 |

### Lo que el firmware de esta placa no dice

* El firmware de este equipo no tiene tabla DMI: lo describe con un device tree. Silux saca de ahí el modelo y, si lo reconoce, el SoC. La versión y la fecha del firmware no vienen.

## Memoria

15.6 GiB utilizables
El firmware de este equipo no describe sus módulos
Aplicaciones 7.7 GiB · Caché 3.9 GiB · Buffers 303.6 MiB · Libre 3.7 GiB
Disponible 8.8 GiB · intercambio 0 B de 7.8 GiB

#### Desglose del uso

- Total: 15.6 GiB
- Usada: 6.8 GiB (44 %)
- Disponible: 8.8 GiB
- Aplicaciones: 7.7 GiB
- Caché: 3.9 GiB
- Buffers: 303.6 MiB
- Compartida: 2.4 GiB
- Libre: 3.7 GiB
- Intercambio: 7.8 GiB
- Intercambio usado: 0 B (0 %)

### 3 datos de la memoria no se pueden leer en este equipo

* Este equipo no tiene la tabla del firmware (SMBIOS) que describe los módulos de memoria. Dar permisos no cambiaría nada: no hay nada más que leer.
* Este equipo no declara ningún chip SPD. Es el chip en el que los módulos de memoria guardan sus datos. La memoria soldada no suele llevarlo.
* Este equipo no publica cuánto tráfico mueve el controlador de memoria.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### Mali-G610 MC4

> **Falta un paquete del sistema**
> Falta pnp.ids: cada monitor sale con el código de su fabricante.
> Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.

#### Por qué faltan algunos datos

* Esta gráfica no publica cuánto se usa su motor gráfico ni su motor de vídeo.
* Sin OpenCL: no hay ningún driver instalado.

- Frecuencia: 200 MHz
- Temperatura: 61.0 °C

#### Tarjeta

Esta gráfica es parte del SoC y no va por PCI: no tiene identificador, ranura ni BIOS de vídeo. panthor no da más datos de esta tarjeta.

- Fabricante: ARM Ltd.
- Driver: panthor
- Versión del driver: Mesa 26.3.3

##### Identificadores

- Nodo DRM: card2

#### Memoria de vídeo

Una integrada no tiene memoria propia: usa la del sistema, así que no hay tipo, bus, ancho de banda, tasa de datos ni Resizable BAR que contar.

- RAM del sistema (GTT): hasta 11.7 GiB

#### Relojes y enlace

No va por PCI, así que no hay enlace que medir. Sin memoria de vídeo propia no hay reloj de memoria que enseñar. panthor no da más relojes.

- Núcleo: 200 MHz
- Núcleo (máximo): 1.00 GHz

#### Consumo y temperaturas

Sin chips de memoria propios no hay temperatura ni voltaje de memoria. panthor no da más sensores.

- Temperatura: 61.0 °C
- Estado: no está limitada

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| Vulkan | 1.4.363 | 26.3.3 | panvk |
| OpenGL | 3.1 | 26.3.3 | GLSL 1.40 |

### Salida de vídeo del chip

Es la parte del chip que saca la imagen por los monitores. De dibujar se encarga la gráfica, así que aquí no hay uso ni frecuencia que medir.

#### Tarjeta

Esta gráfica es parte del SoC y no va por PCI: no tiene identificador, ranura ni BIOS de vídeo. rockchip-drm no da más datos de esta tarjeta.

- Fabricante: Rockchip Electronics Co., Ltd.
- Driver: rockchip-drm

##### Identificadores

- Nodo DRM: card0

#### Bibliotecas gráficas

Ni Vulkan ni OpenGL la usan en este equipo.

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| HDMI-A-1 | LED MONITOR | 1920 × 1080 | 60 Hz | ≈ 22" | — | semana 51 de 2018 |

1 salida libre: DP-1

## Almacenamiento

191 GB en 2 unidades
1 × NVMe · 1 × SSD · 101 GB ocupados
Ocupado 101 GB · Libre 23.1 GB · Reservado 3.5 GB · Sin montar 62.6 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante de Silux pide a cada disco su diagnóstico, sin escribir en él, y lee otros datos que el sistema reserva al administrador. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
Unidad Todas las unidades
- Lectura: 0 B/s (suma de 2 unidades)
- Escritura: 0 B/s (suma de 2 unidades)
- Espacio libre: 23.1 GB (en 1 partición)
- Temperatura: 39.9 °C (nvme0n1)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| nvme0n1 | WALRAM 128GB | NVMe | 128 GB | 101 GB | 39.9 °C | 0 B/s | 0 B/s |
| mmcblk0 | ISOCOM | SSD | 62.6 GB | — | — | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| nvme0n1p1 | ext4 | / | 128 GB | 101 GB (79 %) | 23.1 GB |

### nvme0n1 · WALRAM 128GB

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 101 GB · Libre 23.1 GB · Reservado 3.5 GB
- Modelo: WALRAM 128GB
- Fabricante: — (El kernel no da el fabricante de este disco, y Silux no lo reconoce por el nombre del modelo.)
- Tipo: NVMe
- Conexión: NVMe
- Enlace: PCIe 2.0 × 1 (Lo limita el puerto: el disco admite PCIe 3.0 × 4, y el puerto donde va, PCIe 2.0 × 1.)
- Capacidad: 128 GB
- Temperatura: 39.9 °C
- Límites: aviso 83 °C · crítica 85 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: T1103N0L
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: none
- TRIM: lo admite · fstrim.timer activado

### mmcblk0 · ISOCOM

● Sin datos
Una eMMC o una tarjeta SD no guarda un diagnóstico SMART: no tiene temperatura, horas ni lo escrito que leer, tampoco con permisos.
- Modelo: ISOCOM
- Fabricante: — (El kernel solo da el fabricante como un número, y Silux no tiene una lista de a quién corresponde cada uno.)
- Tipo: SSD
- Conexión: MMC
- Capacidad: 62.6 GB

#### Firmware y sectores

- Firmware: 0x8
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: none
- TRIM: lo admite · fstrim.timer activado

## Red

enP4p65s0 · 192.168.1.120
Motorcomm YT6801 Gigabit Ethernet Controller · 1 Gb/s
- Bajada: 1.3 kB/s (19 485 paquetes descartados)
- Subida: 180 B/s (ningún paquete descartado)
- Recibido: 2.2 GB (2 023 626 paquetes)
- Enviado: 140 MB (569 181 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| enP4p65s0 | 1.3 kB/s | 180 B/s | 2.2 GB | 140 MB | 2 592 807 | 19 485 |
| wlan0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### enP4p65s0

- Estado: activa
- Tipo: Ethernet
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:af
- Velocidad del enlace: 1 Gb/s · dúplex completo
- MTU: 1500
- Driver: yt6801
- Modelo: Motorcomm YT6801 Gigabit Ethernet Controller
- Ranura PCI: 0004:41:00.0

### wlan0

No tiene ranura PCI, o el sistema no publica ese dato.

- Estado: parada
- Tipo: Wi-Fi
- Dirección física: 00:00:5e:00:53:b0
- Máximo de la tarjeta: 433 Mb/s, en 5 GHz
- MTU: 1500
- Driver: brcmfmac
- Modelo: Broadcom BCM43455

### Interfaces virtuales

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 1.8 MB | 1.8 MB | 31 628 | 0 |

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

3 dispositivos USB
3 tarjetas de sonido
1 concentrador

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- USB Optical Mouse · Logitech · ratón · 1.5 Mb/s
- USB 2.0 Hub · concentrador · 480 Mb/s
  - [T605] Driver Inside Tablet · SZ PENG YI · almacenamiento · 12 Mb/s
  - Gaming KB · SINO WEALTH · teclado · 12 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| rockchip-hdmi0 | en la placa |
| rockchip-dp0 | en la placa |
| rockchip-es8388 | en la placa |

## Sistema

Armbian 26.11.10 noble
Linux 6.1.172 · GNOME · encendido 5 h 24 min

### Sistema operativo

Esta distribución no declara variante.

- Distribución: Armbian 26.11.10 noble
- Versión: 24.04
- Identificador: ubuntu
- Nombre del equipo: silux-pc
- Paquetes: 2254 (dpkg)
- Idioma y región: es_CL.UTF-8

### Kernel y entorno

- Kernel: Linux 6.1.172-vendor-rk35xx
- Arquitectura: aarch64
- Compilación: #1 SMP Thu Nov 26 10:47:20 UTC 2026 · gcc 14.2.0
- Init: systemd
- Escritorio: GNOME 46.0
- Sesión: wayland
- Shell: bash
- Control de acceso: AppArmor
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 5 h 24 min
- Carga media: 1.35 · 1.91 · 2.64 (de 8 hilos)
- Procesos: 301
- Hilos: 1291
- Archivos abiertos: 11 488
- Servicios con fallos: ninguno
- Errores del kernel: 53 desde el arranque, de 5 tipos

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| kernel: … | 44 |
| kernel cpu0: … | 3 |
| … …: can't request region for resource … | 3 |
| OF: … | 2 |
| cma: … | 1 |

### Vulnerabilidades del procesador

- Conocidas por este kernel: 17
- No afectan a este procesador: 14
- Mitigadas: 3
- Sin mitigar: ninguna

#### Las que afectan a este procesador, como las describe el kernel

- spec_store_bypass: Mitigation: Speculative Store Bypass disabled via prctl
- spectre_v1: Mitigation: __user pointer sanitization
- spectre_v2: Mitigation: CSV2, BHB

### Intercambio

- zram0 (en memoria): 0 B de 7.8 GiB · lzo-rle · prioridad 5

### Arranque

- Kernel: 3.7 s
- Espacio de usuario: 25.3 s
- Línea de arranque: root=… rootwait rootfstype=ext4 splash=verbose console=ttyS2,1500000 console=tty1 consoleblank=0 loglevel=1 ubootpart= usb-storage.quirks=0x2537:0x1066:u,0x2537:0x1068:u cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory swapaccount=1 androidboot.fwver=ddr-v1.16-9fffbe1e78,bl31-v1.45,uboot-08/31/2024

El firmware y el gestor de arranque de esta placa no dicen cuánto tardan.

## Rendimiento

ARM Cortex-A76 r4p0 · 8 núcleos / 8 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (8 hilos) · Duración: Estándar (5 min)
5 minutos con los 8 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

### Tus pruebas anteriores

Aún no has hecho ninguna prueba.

### Comparación

- AMD Ryzen 9 9950X3D: 2584
- AMD Ryzen 7 5800X3D: 990
- AMD Ryzen 7 5700X: 871
- AMD Ryzen 7 5700U · portátil: 511
- Intel Core i5-10400: 505
- Intel Core i5-1135G7 · portátil: 281
- Intel Core i5-4590: 206

## Sensores

Solo el valor de ahora: este informe salió de la terminal, que ve una sola muestra, y el mínimo, el máximo y la media serían ese mismo valor. Salen en el informe hecho desde la ventana.

Sensores: 32 en 6 dispositivos
*Sensor · Actual*
- ARM Cortex-A76 r4p0
  - Temperaturas
    - bigcore0 · 67.5 °C
    - bigcore1 · 67.5 °C
    - littlecore · 65.6 °C
  - Uso
    - Total · 24.7 %
    - CPU 0 · 11.2 %
    - CPU 1 · 14.3 %
    - CPU 2 · 4.1 %
    - CPU 3 · 9.2 %
    - CPU 4 · 26.0 %
    - CPU 5 · 30.7 %
    - CPU 6 · 36.0 %
    - CPU 7 · 67.0 %
  - Relojes
    - CPU 0 · 1800 MHz
    - CPU 1 · 1800 MHz
    - CPU 2 · 1800 MHz
    - CPU 3 · 1800 MHz
    - CPU 4 · 2400 MHz
    - CPU 5 · 2400 MHz
    - CPU 6 · 2400 MHz
    - CPU 7 · 2400 MHz
- Orange Pi 5 Pro
  - Temperaturas
    - center · 61.9 °C
    - NPU · 62.8 °C
    - Chip entero · 65.6 °C
- Memoria
  - Uso
    - RAM usada · 43.7 %
    - Intercambio usado · 0.0 %
- Mali-G610 MC4
  - Temperaturas
    - Temperatura · 61.0 °C
  - Relojes
    - Núcleo · 200 MHz
- WALRAM 128GB
  - Temperaturas
    - Del disco · 39.9 °C
- Red (enP4p65s0)
  - Tráfico
    - Bajada · 1.3 kB/s
    - Subida · 0.2 kB/s
    - Recibido · 2212 MB
    - Enviado · 140 MB

## Diagnóstico

**Datos que faltan:**

- `cpu.cpuid` (no aplica a esta plataforma): Familia, modelo, stepping, microcódigo y reloj del bus son datos de los x86.
- `cpu.clocks.base_hz` (este equipo no lo expone): Esta máquina no publica su reloj base por ninguna vía.
- `board` (no aplica a esta plataforma): El firmware de este equipo no tiene tabla DMI: lo describe con un device tree.
- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `gpus.packages.pnpids` (falta un paquete del sistema): Falta pnp.ids: cada monitor sale con el código de su fabricante. Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.
- `modules` (no aplica a esta plataforma): Este equipo no tiene la tabla del firmware (SMBIOS) que describe los módulos de memoria.
- `spd` (no aplica a esta plataforma): Este equipo no declara ningún chip SPD.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (no aplica a esta plataforma): El consumo del procesador se lee de unos contadores (RAPL) que solo existen en los x86.
- `memory.traffic` (este equipo no lo expone): Este equipo no publica cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (no aplica a esta plataforma): El voltaje del núcleo se lee de un registro que solo existe en x86.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
