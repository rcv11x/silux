## Inicio

Sony VAIO
- Procesador: Intel Atom N470 · 1 núcleo · 2 hilos
- Gráfica: Atom Processor D4xx/D5xx/N4xx/N5xx Integrated Graphics (integrada)
- Memoria: 1.9 GiB
- Sistema: silux-pc · Debian GNU/Linux 13 (trixie) · Linux 6.12.118 · encendido 28 min

✓ Todo en orden: ninguna temperatura pasa de su límite

> **Faltan 3 datos que necesitan permisos de administrador**
> Detalle de los módulos de memoria
> Uso de la gráfica
> Salud de los discos

### Procesador

56.0 % 1.41 GHz 72.0 °C

### Gráfica

—
El uso, con permisos.

### Memoria

679.9 MiB de 1.9 GiB
35 % ocupada
Aplicaciones 539.3 MiB · Caché 528.2 MiB · Buffers 20.2 MiB · Libre 875.4 MiB
Intercambio: 1.0 MiB de 2.0 GiB

### Almacenamiento

lectura 12.3 kB/s escritura 0 B/s
281 GB libres · 320 GB en 1 unidad

### Red

↓ 0 B/s ↑ 0 B/s
wlan0 · 192.168.1.120

## CPU

Intel Atom N470
1 núcleo · 2 hilos · BGA

### 3 datos de este procesador no se pueden leer en este equipo

* Voltaje: Este procesador no publica el voltaje del núcleo. Los Intel anteriores a la segunda generación de Core no lo publican.
* Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).
* Consumo: Esta CPU no expone contadores de energía RAPL. Llegó con los Intel de 2011 (Sandy Bridge) y con los AMD Zen: los anteriores, los ARM y las máquinas virtuales no lo tienen.

- Frecuencia: 1.41 GHz (1.00 GHz – 1.83 GHz)
- Uso: 56.0 % (carga 1.90)
- Temperatura: 72.0 °C

### Núcleos lógicos

- CPU 0: 1.83 GHz  72° · 40.6 %
- CPU 1: 1.00 GHz  72° · 71.4 %

### Potencia y reposo

- Frenos por temperatura: ninguno desde el arranque

### Procesador

- Fabricante: Intel
- Especificación: Intel(R) Atom(TM) CPU N470 @ 1.83GHz
- Nombre en clave: Atom (Pineview)
- Tecnología: 45 nm
- Encapsulado: BGA (soldado)
- Arquitectura: x86_64
- Nivel de x86-64: x86-64-v1
- Núcleos: 1
- Hilos: 2 (SMT activo)
- Virtualización: no soportada
- Voltaje: — (Este procesador no publica el voltaje del núcleo. Los Intel anteriores a la segunda generación de Core no lo publican.)

#### Identificación (CPUID)

- Familia: 6 (0x6)
- Modelo: 28 (0x1C)
- Stepping: 10
- Firma CPUID: 0x000106CA
- Microcódigo: 0x107
- Direcciones físicas: 32 bits (4 GiB)

### Relojes

- Frecuencia: 1.41 GHz
- Base: 1.83 GHz
- Mínima: 1.00 GHz
- Máxima (kernel): 1.83 GHz
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)
- Driver: acpi-cpufreq
- Gobernador: schedutil

Este procesador no tiene turbo: su frecuencia más alta es la base. acpi-cpufreq no ofrece preferencia de energía: la dan intel_pstate en modo activo con HWP y amd-pstate en modo activo.

### Jerarquía de caché

- L1 datos: 24 KiB, 6 vías línea 64 B · 2 hilos
- L1 instr.: 32 KiB, 8 vías línea 64 B · 2 hilos
- L2: 512 KiB, 8 vías línea 64 B · 2 hilos

### Juego de instrucciones

HT · MMX · SSE · SSE2 · SSE3 · SSSE3
25 banderas detectadas por CPUID · 19 no destacadas

## Cachés

568 KiB de caché en total
3 cachés distintas sobre 1 núcleo y 2 hilos
L1 datos 24 KiB · L1 instr. 32 KiB · L2 512 KiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 24 KiB | 1 | 24 KiB | 6 | 64 B | 64 | 2 hilos |
| L1 instr. | 32 KiB | 1 | 32 KiB | 8 | 64 B | 64 | 2 hilos |
| L2 | 512 KiB | 1 | 512 KiB | 8 | 64 B | 1024 | 2 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

Sony VAIO
Portátil · Intel NM10
Con permisos sale el nombre de cada ranura, si el firmware lo dice.

### Placa base

El firmware no dice el nombre comercial de este equipo.

- Fabricante: Sony
- Modelo: VAIO
- Revisión: — (El firmware de esta placa no dice su revisión.)
- Chasis: Portátil
- Fabricante del chasis: Sony

### Firmware

Con BIOS heredada no hay arranque seguro: es cosa de UEFI.

- Tipo: BIOS heredada
- Fabricante: AMI
- Versión: R0120Z4
- Fecha: 2010-05-12
- Revisión de la BIOS: 1.20
- TPM: no detectado

### Chipset

- Chipset: Intel NM10
- Identificación PCI: NM10 Family LPC Controller
- Puente del host: Atom Processor D4xx/D5xx/N4xx/N5xx DMI Bridge

### Plataforma

- IOMMU: sin activar
- Virtualización: no soportada
- Códec de sonido: Realtek ALC269VB

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | Atom Processor D4xx/D5xx/N4xx/N5xx Integrated Graphics | en el procesador |  | i915 |
| Gráfica | Atom Processor D4xx/D5xx/N4xx/N5xx Integrated Graphics Controller | en el procesador |  | — |
| Ethernet | JMicron Technology JMC260 PCI Express Fast Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | jme |
| Wi-Fi | Ralink RT3090 Wireless 802.11n 1T/1R PCIe | PCIe 1.0 × 1 | PCIe 1.0 × 1 | rt2800pci |
| USB | NM10/ICH7 Family USB UHCI Controller #1 | en la placa |  | uhci_hcd |
| USB | NM10/ICH7 Family USB UHCI Controller #2 | en la placa |  | uhci_hcd |
| USB | NM10/ICH7 Family USB UHCI Controller #3 | en la placa |  | uhci_hcd |
| USB | NM10/ICH7 Family USB UHCI Controller #4 | en la placa |  | uhci_hcd |
| USB | NM10/ICH7 Family USB2 EHCI Controller | en la placa |  | ehci-pci |
| Sonido | NM10/ICH7 Family High Definition Audio Controller | en la placa |  | snd_hda_intel |

## Memoria

1.9 GiB utilizables
El detalle por módulo necesita permisos de administrador
El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante de Silux lee esa tabla y otros datos que el sistema reserva al administrador, como el diagnóstico de los discos o el voltaje. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
Aplicaciones 539.3 MiB · Caché 528.2 MiB · Buffers 20.2 MiB · Libre 875.4 MiB
Disponible 1.3 GiB · intercambio 1.0 MiB de 2.0 GiB

#### Desglose del uso

- Total: 1.9 GiB
- Usada: 679.9 MiB (35 %)
- Disponible: 1.3 GiB
- Aplicaciones: 539.3 MiB
- Caché: 528.2 MiB
- Buffers: 20.2 MiB
- Compartida: 32.8 MiB
- Libre: 875.4 MiB
- Intercambio: 2.0 GiB
- Intercambio usado: 1.0 MiB (0 %)

> **Este equipo no lo expone**
> No se puede leer el chip SPD de los módulos.
> El driver i2c_i801 está cargado, pero no se ha quedado con el bus de los chips SPD.
> El registro del kernel dice por qué: sudo dmesg | grep -i smbus. Si es que el firmware de la placa se reserva el bus, se puede forzar al arrancar (acpi_enforce_resources=lax), pero con riesgo: en algunas placas da lecturas falsas o cuelgues. No compensa solo por este dato.

### 1 dato de la memoria no se puede leer en este equipo

* Este equipo no publica cuánto tráfico mueve el controlador de memoria. El kernel no tiene ese contador para el controlador de memoria de este procesador.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### Atom Processor D4xx/D5xx/N4xx/N5xx Integrated Graphics

Integrada en el Atom N470 · usa la RAM del sistema
Requiere permisos
El uso de la gráfica solo se lee con permisos de administrador.
Con permisos aparece el uso de cada motor. Las frecuencias, los monitores y lo que declaran Vulkan y OpenGL salen sin pedir nada.

> **Este equipo no lo expone**
> Su consumo sale del contador RAPL del procesador, que aquí no se lee.
> Esta CPU no expone contadores de energía RAPL.

> **Bibliotecas gráficas que no contestaron**
> Algunas bibliotecas gráficas no contestan: VA-API.
> VA-API: su driver no arrancó.

> **Falta un paquete del sistema**
> Falta pnp.ids: cada monitor sale con el código de su fabricante.
> Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.

#### Por qué faltan algunos datos

* Esta gráfica va dentro del procesador y no tiene sensor de temperatura propio.
* Esta gráfica no publica cuánto se usa su motor de vídeo.
* Sin OpenCL: no hay ningún driver instalado.

- Uso: (necesita permisos)
- Frecuencia: —
- Consumo: —

#### Tarjeta

i915 no cuenta ROPs ni motores de sombreado: el recuento de Intel son las unidades de ejecución. Una integrada de Intel no tiene BIOS de vídeo propia: va dentro del firmware del equipo. i915 no da más datos de esta tarjeta.

- Fabricante: Intel
- Driver: i915
- Versión del driver: Mesa 25.0.7
- ROPs (unidades de salida de render): — (i915 no cuenta ROPs ni motores de sombreado: el recuento de Intel son las unidades de ejecución.)

##### Identificadores

- Identificador: 8086:A011
- Subsistema: 104D:9075
- Ranura PCI: 0000:00:02.0
- Nodo DRM: card0

Una integrada no tiene, o no publica, los sensores de una tarjeta aparte.
Una integrada no tiene reguladores de voltaje, ventilador, SoC aparte ni memoria propia. Esta no publica su temperatura, su voltaje ni si se está frenando. Sin chips de memoria propios no hay temperatura ni voltaje de memoria. Los reguladores de voltaje y el ventilador son de una tarjeta aparte: esta se alimenta y se refrigera con el resto del equipo. Esta gráfica no tiene sensor de temperatura propio. Una integrada de Intel no publica su voltaje, y no tiene un SoC aparte. Esta generación de Intel no publica si el motor gráfico se está frenando ni por qué; las más recientes sí.

#### Motores gráficos

| Motor | Función | Uso |
|---|---|---|
| rcs0 | render | (necesita permisos) |

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| OpenGL | 2.1 | 25.0.7-2 | GLSL 1.20 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| LVDS-1 | HannStar Display HSD100IFW1 | 1024 × 600 | 60 Hz | 10.0" | — | semana 20 de 2010 |

1 salida libre: VGA-1

## Almacenamiento

320 GB en 1 unidad
1 × HDD · 16.9 GB ocupados
Ocupado 16.9 GB · Libre 281 GB · Reservado 22.2 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante de Silux pide a cada disco su diagnóstico, sin escribir en él, y lee otros datos que el sistema reserva al administrador. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Unidad Todas las unidades
- Lectura: 12.3 kB/s (sda)
- Escritura: 0 B/s (sda)
- Espacio libre: 281 GB (en 1 partición)
- Temperatura: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| sda | WDC WD3200BEVT-22A23T0 | HDD | 320 GB | 16.9 GB | (necesita permisos) | 12.3 kB/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | ext4 | / | 320 GB | 16.9 GB (5 %) | 281 GB |

### sda · WDC WD3200BEVT-22A23T0

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 16.9 GB · Libre 281 GB · Reservado 22.2 GB
- Modelo: WDC WD3200BEVT-22A23T0
- Fabricante: Western Digital
- Tipo: HDD
- Conexión: SATA
- Capacidad: 320 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)

#### Firmware y sectores

- Firmware: 01.01A01
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline

## Red

wlan0 · 192.168.1.120
Ralink RT3090 Wireless 802.11n 1T/1R PCIe
- Bajada: 0 B/s (ningún paquete descartado)
- Subida: 0 B/s (ningún paquete descartado)
- Recibido: 150 MB (107 238 paquetes)
- Enviado: 2.0 MB (21 166 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| wlan0 | 0 B/s | 0 B/s | 150 MB | 2.0 MB | 128 404 | 0 |
| eth0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### wlan0

- Estado: activa
- Tipo: Wi-Fi
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b0
- MTU: 1500
- Driver: rt2800pci
- Modelo: Ralink RT3090 Wireless 802.11n 1T/1R PCIe
- Ranura PCI: 0000:01:00.0

### eth0

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: jme
- Modelo: JMicron Technology JMC260 PCI Express Fast Ethernet Controller
- Ranura PCI: 0000:02:00.5

### Interfaces virtuales

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 7.0 kB | 7.0 kB | 96 | 0 |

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
1 tarjeta de sonido · 1 cámara

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Qué es · Velocidad*
- USB2.0 Webcam · vídeo · 480 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| Placa base · Realtek ALC269VB | en la placa |

### Cámaras

| Cámara | Tipo |
|---|---|
| USB2.0 Webcam | conectada |

## Batería

Batería
Sony Corp. · Cargando
Li-ion · 41.0 Wh
- Salud: 55 % (22.6 Wh de 41.0 Wh originales)
- Carga: 92 % (20.8 Wh)
- Potencia: — (Cargando)
- Para llenarse: —

### La celda

- Fabricante: Sony Corp.
- Modelo: — (El firmware no da el modelo de la celda.)
- Tecnología: Li-ion
- Voltaje: — (El firmware no da el voltaje de la celda.)
- Voltaje nominal: — (El firmware da 114.54 V como voltaje nominal, imposible en la batería de un equipo.)
- Capacidad: 22.6 Wh
- Capacidad de diseño: 41.0 Wh

## Sistema

Debian GNU/Linux 13 (trixie)
Linux 6.12.118 · encendido 28 min

### Sistema operativo

Esta distribución no declara variante.

- Distribución: Debian GNU/Linux 13 (trixie)
- Versión: 13
- Identificador: debian
- Nombre del equipo: silux-pc
- Paquetes: 2066 (dpkg)
- Idioma y región: es_AR.UTF-8

### Kernel y entorno

- Kernel: Linux 6.12.118+deb13-amd64
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Debian 6.12.118-1 (2026-11-20) · gcc 14.2.0
- Init: init
- Escritorio: — (No se sabe el escritorio: el entorno con el que se abrió Silux no lo declara.)
- Sesión: x11
- Shell: bash
- Gráficos: Mesa 25.0.7
- Control de acceso: AppArmor
- Kernel contaminado: módulo con licencia no compatible con la GPL, de fuera del kernel y sin firmar: wl · el kernel dio un aviso

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 28 min
- Carga media: 1.90 · 1.95 · 1.54 (de 2 hilos)
- Procesos: 170
- Hilos: 299
- Archivos abiertos: 4000
- Errores del kernel: ninguno desde el arranque

### Vulnerabilidades del procesador

- Conocidas por este kernel: 17
- No afectan a este procesador: 17
- Mitigadas: 0
- Sin mitigar: ninguna

### Intercambio

- /swap/swap (archivo): 1.0 MiB de 2.0 GiB · prioridad -2

### Arranque

- Firmware: — (Falta cuánto tardan el firmware y el cargador: ni el gestor de arranque ni el firmware lo publican.)
- Cargador: — (Falta cuánto tardan el firmware y el cargador: ni el gestor de arranque ni el firmware lo publican.)
- Kernel: — (Falta cuánto tardan el kernel y el espacio de usuario: eso lo mide systemd, y este sistema arranca con init.)
- Espacio de usuario: — (Falta cuánto tardan el kernel y el espacio de usuario: eso lo mide systemd, y este sistema arranca con init.)
- Línea de arranque: BOOT_IMAGE=/boot/vmlinuz-6.12.118+deb13-amd64 root=… ro quiet splash

## Rendimiento

Intel Atom N470 · 1 núcleo / 2 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (2 hilos) · Duración: Estándar (5 min)
5 minutos con los 2 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Sensores: 12 en 3 dispositivos
*Sensor · Actual*
- Intel Atom N470
  - Temperaturas
    - Núcleo 0 · 72.0 °C
  - Uso
    - Total · 56.0 %
    - CPU 0 · 40.6 %
    - CPU 1 · 71.4 %
  - Relojes
    - CPU 0 · 1829 MHz
    - CPU 1 · 1000 MHz
- Memoria
  - Uso
    - RAM usada · 34.6 %
    - Intercambio usado · 0.1 %
- Red (wlan0)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 150 MB
    - Enviado · 2 MB

### Lo que estos sensores no dicen

* Atom Processor D4xx/D5xx/N4xx/N5xx Integrated Graphics: no tiene sensor de temperatura propio.

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- `drivetemp`: la temperatura de los discos SATA
  `sudo modprobe drivetemp`

**Datos que faltan:**

- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `gpus.apis.failed` (bibliotecas gráficas que no contestaron): Algunas bibliotecas gráficas no contestan: VA-API. (vaapi=initialize; vaapi: libva info: Found init function __vaDriverInit_1_22 | libva error: /usr/lib/x86_64-linux-gnu/dri/i965_drv_video.so init failed | libva info: va_openDriver() returns -1)
- `gpus.packages.pnpids` (falta un paquete del sistema): Falta pnp.ids: cada monitor sale con el código de su fabricante. Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `spd` (este equipo no lo expone): El driver i2c_i801 está cargado, pero no se ha quedado con el bus de los chips SPD.
- `gpus.0` (requiere permisos de administrador): El uso de la gráfica solo se lee con permisos de administrador.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (este equipo no lo expone): Esta CPU no expone contadores de energía RAPL.
- `memory.traffic` (este equipo no lo expone): Este equipo no publica cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (este equipo no lo expone): Este procesador no publica el voltaje del núcleo.
- `gpus.0.temp_c` (este equipo no lo expone): Esta gráfica va dentro del procesador y no tiene sensor de temperatura propio. (i915 y xe solo registran hwmon en las gráficas dedicadas, y no hay sensor del paquete.)
- `gpus.0.power_w` (este equipo no lo expone): Su consumo sale del contador RAPL del procesador, que aquí no se lee.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
