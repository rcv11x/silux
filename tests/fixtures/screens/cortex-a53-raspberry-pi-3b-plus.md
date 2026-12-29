## Inicio

Raspberry Pi 3 Model B Plus Rev 1.3
- Procesador: Broadcom BCM2837 · ARM Cortex-A53 r0p4 · 4 núcleos · 4 hilos
- Gráfica: VideoCore IV (V3D 2.1)
- Memoria: 905.0 MiB
- Sistema: silux-pc · Debian GNU/Linux 13 (trixie) · Linux 6.18.65 · labwc · encendido 17 min

✓ Todo en orden: ninguna temperatura pasa de su límite · ningún servicio con fallos

### Procesador

28.9 % 1.40 GHz 56.9 °C

### Gráfica

0 MHz en reposo

### Memoria

533.8 MiB de 905.0 MiB
59 % ocupada
Aplicaciones 480.2 MiB · Caché 257.9 MiB · Buffers 4.7 MiB · Libre 162.3 MiB
Intercambio: 148.6 MiB de 904.0 MiB

### Almacenamiento

lectura 892.9 kB/s escritura 20.5 kB/s
54.3 GB libres · 63.9 GB en 1 unidad

### Red

↓ 3.1 kB/s ↑ 2.1 kB/s
wlan0 · 192.168.1.120

## CPU

ARM Cortex-A53 r0p4
4 núcleos · 4 hilos

### 3 datos de este procesador no se pueden leer en este equipo

* Base: Esta máquina no publica su reloj base por ninguna vía.
* Consumo: El consumo del procesador se lee de unos contadores (RAPL) que solo existen en los x86. En esta arquitectura solo sale si la placa tiene un sensor que lo mida.
* Familia, modelo, stepping, microcódigo y reloj del bus son datos de los x86. Este es ARM y se identifica de otra forma: por su MIDR, que está en su ficha.

- Frecuencia: 1.40 GHz (600 MHz – 1.40 GHz)
- Uso: 28.9 % (carga 1.08)
- Temperatura: 56.9 °C

### Núcleos lógicos

- CPU 0: 1.40 GHz · 7.8 %
- CPU 1: 1.40 GHz · 7.8 %
- CPU 2: 1.40 GHz · 97.7 %
- CPU 3: 1.40 GHz · 1.6 %

### Calor

- Límites de temperatura: crítica 110 °C
- Frenado por el firmware: no
- Frenado desde el arranque: nada que el firmware recuerde

### Procesador

- Fabricante: ARM
- Especificación: ARM Cortex-A53 r0p4
- Nombre en clave: Apollo
- Arquitectura: aarch64
- Núcleos: 4
- Hilos: 4
- Voltaje del chip: 1.363 V

#### Identificación (MIDR)

- MIDR: 0x410FD034

### Relojes

- Frecuencia: 1.40 GHz
- Medida por el firmware: 1.40 GHz
- Mínima: 600 MHz
- Máxima (kernel): 1.40 GHz
- Driver: cpufreq-dt
- Gobernador: ondemand

### Jerarquía de caché

- L1 datos: 4 × 32 KiB, 4 vías línea 64 B · 1 hilo
- L1 instr.: 4 × 32 KiB, 2 vías línea 64 B · 1 hilo
- L2: 512 KiB, 16 vías línea 64 B · 4 hilos

### Juego de instrucciones

NEON · CRC32
5 banderas, según el kernel · 3 no destacadas

## Cachés

768 KiB de caché en total
3 cachés distintas sobre 4 núcleos y 4 hilos
L1 datos 128 KiB · L1 instr. 128 KiB · L2 512 KiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 4 | 128 KiB | 4 | 64 B | 128 | 1 hilo |
| L1 instr. | 32 KiB | 4 | 128 KiB | 2 | 64 B | 256 | 1 hilo |
| L2 | 512 KiB | 1 | 512 KiB | 16 | 64 B | 512 | 4 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

Raspberry Pi 3 Model B Plus Rev 1.3
Broadcom BCM2837

### Placa base

- Fabricante: Raspberry Pi
- Modelo: Raspberry Pi 3 Model B Plus Rev 1.3
- SoC: Broadcom BCM2837
- Device tree: raspberrypi,3-model-b-plus · brcm,bcm2837

### Firmware

- Versión: a86983925695
- Fecha: 2026-09-14
- TPM: no detectado

### Lo que el firmware de esta placa no dice

* El firmware de este equipo no tiene tabla DMI: lo describe con un device tree. Silux saca de ahí el modelo y el SoC. La versión y la fecha se las pregunta al propio firmware.

## Memoria

1 GiB instalados (905.0 MiB utilizables) · 76 MiB para la gráfica integrada
El firmware de este equipo no describe sus módulos
Aplicaciones 480.2 MiB · Caché 257.9 MiB · Buffers 4.7 MiB · Libre 162.3 MiB
Disponible 371.2 MiB · intercambio 148.6 MiB de 904.0 MiB

#### Desglose del uso

- Total: 905.0 MiB
- Usada: 533.8 MiB (59 %)
- Disponible: 371.2 MiB
- Aplicaciones: 480.2 MiB
- Caché: 257.9 MiB
- Buffers: 4.7 MiB
- Compartida: 53.9 MiB
- Libre: 162.3 MiB
- Intercambio: 904.0 MiB
- Intercambio usado: 148.6 MiB (16 %)

### 3 datos de la memoria no se pueden leer en este equipo

* Este equipo no tiene la tabla del firmware (SMBIOS) que describe los módulos de memoria. Dar permisos no cambiaría nada: no hay nada más que leer.
* Este equipo no declara ningún chip SPD. Es el chip en el que los módulos de memoria guardan sus datos. La memoria soldada no suele llevarlo.
* Este equipo no publica cuánto tráfico mueve el controlador de memoria.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### VideoCore IV (V3D 2.1)

#### Por qué faltan algunos datos

* Esta gráfica no publica cuánto se usa su motor gráfico ni su motor de vídeo.
* Sin Vulkan: no existe para esta gráfica, así que es lo normal en este equipo.
* Sin OpenCL: no hay ningún driver instalado.
* Sin VA-API: no existe para esta gráfica, así que es lo normal en este equipo.

- Frecuencia: 0 MHz (en reposo)

#### Tarjeta

Esta gráfica es parte del SoC y no va por PCI: no tiene identificador, ranura ni BIOS de vídeo. vc4-drm no da más datos de esta tarjeta.

- Fabricante: Broadcom
- Driver: vc4-drm
- Versión del driver: Mesa 26.2.8

##### Identificadores

- Nodo DRM: card0

#### Relojes y enlace

No va por PCI, así que no hay enlace que medir. Sin memoria de vídeo propia no hay reloj de memoria que enseñar. vc4-drm no da más relojes.

- Núcleo: 0 MHz (en reposo)

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| OpenGL | 2.1 | 26.2.8-1 | GLSL 1.20 |

#### Monitores y salidas de vídeo

Ningún monitor conectado.
1 salida libre: HDMI-A-1

## Almacenamiento

63.9 GB en 1 unidad
1 × Tarjeta SD · 5.9 GB ocupados
Ocupado 5.9 GB · Libre 54.3 GB · Reservado 3.7 GB
Unidad Todas las unidades
- Lectura: 892.9 kB/s (mmcblk0)
- Escritura: 20.5 kB/s (mmcblk0)
- Espacio libre: 54.3 GB (en 2 particiones)
- Temperatura: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| mmcblk0 | SN64G | Tarjeta SD | 63.9 GB | 5.9 GB | — | 892.9 kB/s | 20.5 kB/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| mmcblk0p1 | vfat | /boot/firmware | 537 MB | 91.8 MB (17 %) | 437 MB |
| mmcblk0p2 | ext4 | / | 63.3 GB | 5.8 GB (9 %) | 53.8 GB |

### mmcblk0 · SN64G

● Sin datos
Una tarjeta SD no guarda un diagnóstico SMART: no tiene temperatura, horas ni lo escrito que leer, tampoco con permisos.
Ocupado 5.9 GB · Libre 54.3 GB · Reservado 3.7 GB
- Modelo: SN64G
- Fabricante: SanDisk
- Tipo: Tarjeta SD
- Conexión: MMC
- Capacidad: 63.9 GB

#### Firmware y sectores

- Firmware: 6
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline
- TRIM: lo admite · fstrim.timer activado

## Red

wlan0 · 192.168.1.120
Broadcom BCM43455
- Bajada: 3.1 kB/s (1447 paquetes descartados)
- Subida: 2.1 kB/s (ningún paquete descartado)
- Recibido: 54.1 MB (61 566 paquetes)
- Enviado: 48.2 MB (48 459 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| wlan0 | 3.1 kB/s | 2.1 kB/s | 54.1 MB | 48.2 MB | 110 025 | 1447 |
| eth0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### wlan0

No tiene ranura PCI, o el sistema no publica ese dato.

- Estado: activa
- Tipo: Wi-Fi
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b0
- Velocidad del enlace: hacen falta unos segundos de lecturas
- Canal: 60 · 5 GHz · 80 MHz de ancho
- Señal: −74 dBm
- Máximo de la tarjeta: 433 Mb/s
- MTU: 1500
- Driver: brcmfmac
- Modelo: Broadcom BCM43455

### eth0

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- Máximo de la tarjeta: 1 Gb/s
- MTU: 1500
- Driver: lan78xx
- Modelo: Microchip Technology LAN7800
- Puerto USB: bus 1, puerto 1.1.1

Cuelga de un USB a 480 Mb/s: aunque enlace a 1 Gb/s, no puede dar tanto.

### Interfaces virtuales

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 9.1 kB | 9.1 kB | 192 | 0 |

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

1 dispositivo USB
2 tarjetas de sonido · 1 adaptador Bluetooth
2 concentradores

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- USB 2.0 Hub · Microchip Technology · concentrador · 480 Mb/s
  - USB 2.0 Hub · Microchip Technology · concentrador · 480 Mb/s
    - LAN7800 · Microchip Technology · tarjeta de red · 480 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| vc4-hdmi | en la placa |
| bcm2835 Headphones | en la placa |

### Bluetooth

Solo el adaptador. Lo emparejado no se enseña: es de otros.

- hci0: Adaptador · en la placa · apagado

## Sistema

Debian GNU/Linux 13 (trixie)
Linux 6.18.65 · labwc · encendido 17 min

### Sistema operativo

Esta distribución no declara variante.

- Distribución: Debian GNU/Linux 13 (trixie)
- Versión: 13
- Identificador: debian
- Nombre del equipo: silux-pc
- Paquetes: 1640 (dpkg)
- Idioma y región: en_GB.UTF-8

### Kernel y entorno

- Kernel: Linux 6.18.65+rpt-rpi-v8
- Arquitectura: aarch64
- Compilación: #1 SMP PREEMPT Debian 1:6.18.65-1+rpt1 (2026-11-27) · gcc 14.2.0
- Init: systemd
- Escritorio: labwc
- Sesión: wayland
- Shell: bash
- Control de acceso: ninguno
- Kernel contaminado: módulos de staging: bcm2835_codec, bcm2835_isp, bcm2835_mmal_vchiq, bcm2835_v4l2, snd_bcm2835, vc_sm_cma

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 17 min
- Carga media: 1.08 · 0.72 · 0.45 (de 4 hilos)
- Procesos: 173
- Hilos: 300
- Archivos abiertos: 3337
- Servicios con fallos: ninguno
- Errores del kernel: ninguno desde el arranque

### Vulnerabilidades del procesador

- Conocidas por este kernel: 19
- No afectan a este procesador: 18
- Mitigadas: 1
- Sin mitigar: ninguna

#### Las que afectan a este procesador, como las describe el kernel

- spectre_v1: Mitigation: __user pointer sanitization

### Intercambio

- zram0 (en memoria): 148.6 MiB de 904.0 MiB · zstd · comprime 4.9 a 1 · prioridad 100

### Arranque

- Kernel: 4.9 s
- Espacio de usuario: 25.1 s
- Línea de arranque: coherent_pool=1M 8250.nr_uarts=0 snd_bcm2835.enable_headphones=0 cgroup_disable=memory snd_bcm2835.enable_headphones=1 snd_bcm2835.enable_hdmi=1 snd_bcm2835.enable_hdmi=0 vc_mem.mem_base=0x3ec00000 vc_mem.mem_size=0x40000000 console=ttyS0,115200 console=tty1 root=… rootfstype=ext4 fsck.repair=yes rootwait quiet splash plymouth.ignore-serial-consoles ds=nocloud;… cfg80211.ieee80211_regdom=ES

El firmware y el gestor de arranque de esta placa no dicen cuánto tardan.

## Rendimiento

ARM Cortex-A53 r0p4 · 4 núcleos / 4 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (4 hilos) · Duración: Estándar (5 min)
5 minutos con los 4 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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

Sensores: 20 en 4 dispositivos
*Sensor · Actual*
- ARM Cortex-A53 r0p4
  - Temperaturas
    - Procesador · 56.9 °C
  - Uso
    - Total · 28.9 %
    - CPU 0 · 7.8 %
    - CPU 1 · 7.8 %
    - CPU 2 · 97.7 %
    - CPU 3 · 1.6 %
  - Relojes
    - CPU 0 · 1400 MHz
    - CPU 1 · 1400 MHz
    - CPU 2 · 1400 MHz
    - CPU 3 · 1400 MHz
- Raspberry Pi 3 Model B Plus Rev 1.3
  - Voltajes
    - Núcleo del chip · 1.363 V
    - SDRAM · 1.250 V
    - SDRAM (E/S) · 1.250 V
    - SDRAM (PHY) · 1.225 V
- Memoria
  - Uso
    - RAM usada · 59.0 %
    - Intercambio usado · 16.4 %
- Red (wlan0)
  - Tráfico
    - Bajada · 3.1 kB/s
    - Subida · 2.1 kB/s
    - Recibido · 54 MB
    - Enviado · 48 MB

Alimentación: la placa no ha avisado de voltaje bajo desde que abriste Silux.

## Diagnóstico

**Datos que faltan:**

- `cpu.cpuid` (no aplica a esta plataforma): Familia, modelo, stepping, microcódigo y reloj del bus son datos de los x86.
- `cpu.clocks.base_hz` (este equipo no lo expone): Esta máquina no publica su reloj base por ninguna vía.
- `board` (no aplica a esta plataforma): El firmware de este equipo no tiene tabla DMI: lo describe con un device tree.
- `gpus.apis.vulkan` (biblioteca gráfica no disponible): Sin Vulkan: no existe para esta gráfica, así que es lo normal en este equipo.
- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `gpus.apis.vaapi` (biblioteca gráfica no disponible): Sin VA-API: no existe para esta gráfica, así que es lo normal en este equipo. (vaapi=initialize; vaapi: libva info: VA-API version 1.22.0 | libva info: Trying to open /usr/lib/aarch64-linux-gnu/dri/vc4_drv_video.so | libva info: va_openDriver() returns -1)
- `modules` (no aplica a esta plataforma): Este equipo no tiene la tabla del firmware (SMBIOS) que describe los módulos de memoria.
- `spd` (no aplica a esta plataforma): Este equipo no declara ningún chip SPD.
- `cpu.power` (no aplica a esta plataforma): El consumo del procesador se lee de unos contadores (RAPL) que solo existen en los x86.
- `memory.traffic` (este equipo no lo expone): Este equipo no publica cuánto tráfico mueve el controlador de memoria.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
