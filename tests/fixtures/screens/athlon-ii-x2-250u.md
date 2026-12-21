## Inicio

HP 100-5010la
Debian GNU/Linux 13 (trixie) · Linux 6.12.118+deb13-amd64 · XFCE · x11 · encendido 1 d 1 h 36 min
silux-pc

> **Faltan 2 datos que necesitan permisos de administrador**
> Detalle de los módulos de memoria
> Salud de los discos

### Procesador

AMD Athlon II X2 250u
2 núcleos · 2 hilos · Athlon II X2 (Regor)
36.5 % 1.10 GHz 54.0 °C

### Gráfica

Mobility Radeon HD 4225/4250
integrada

### Memoria

2.5 GiB de 7.5 GiB
33 % ocupada
Aplicaciones 2.2 GiB · Caché 3.7 GiB · Buffers 239.7 MiB · Libre 1.4 GiB

### Almacenamiento

240 GB en 1 unidad
1 × SSD
198 GB libres
Ocupado 17.3 GB · Libre 198 GB · Reservado 16.4 GB · Intercambio 8.3 GB

### Temperaturas

Procesador 54.0 °C
lo más caliente ahora

### Red

wlp2s0 · 192.168.1.120
Ralink RT3090 Wireless 802.11n 1T/1R PCIe
↓ 1.3 kB/s ↑ 580 B/s

### Placa base

Sobremesa
BIOS 6.04 · 2010-08-20
BIOS heredada

## CPU

AMD Athlon II X2 250u
2 núcleos · 2 hilos · 1 socket
Athlon II X2 (Regor) · AM3 (PGA-938) · 45 nm · x86_64

### 4 datos de este procesador no se pueden leer en este equipo

* Voltaje: Este AMD guarda el voltaje del núcleo en un formato que Silux aún no lee.
* Base: Esta máquina no publica su reloj base por ninguna vía.
* Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).
* Consumo: Esta CPU no expone contadores de energía RAPL. Llegó con los Intel de 2011 (Sandy Bridge) y con los AMD Zen: los anteriores, los ARM y las máquinas virtuales no lo tienen.

- Frecuencia: 1.10 GHz (800 MHz – 1.60 GHz)
- Uso: 36 % (carga 2.45)
- Temperatura: 54.0 °C

### Núcleos lógicos

- CPU 0: 1.40 GHz · 44.3 %
- CPU 1: 800 MHz · 27.1 %

### Procesador

- Fabricante: AMD
- Especificación: AMD Athlon(tm) II X2 250u Processor
- Nombre en clave: Athlon II X2 (Regor)
- Tecnología: 45 nm
- Encapsulado: AM3 (PGA-938)
- Arquitectura: x86_64
- Núcleos: 2
- Hilos: 2
- Virtualización: AMD-V (soportada)
- Voltaje: — (Este AMD guarda el voltaje del núcleo en un formato que Silux aún no lee.)

#### Identificación (CPUID)

- Familia: 16 (0x10)
- Modelo: 6 (0x6)
- Stepping: 2
- Firma CPUID: 0x00100F62
- Microcódigo: 0x10000c7

### Relojes

- Frecuencia: 1.10 GHz
- Base: — (Esta máquina no publica su reloj base por ninguna vía.)
- Mínima: 800 MHz
- Máxima (kernel): 1.60 GHz
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)
- Driver: acpi-cpufreq
- Gobernador: schedutil

Este procesador no tiene turbo: su frecuencia más alta es la base. acpi-cpufreq no ofrece preferencia de energía: la dan intel_pstate en modo activo con HWP y amd-pstate en modo activo.

### Jerarquía de caché

- L1 datos: 2 × 64 KiB, 2 vías línea 64 B · 1 hilo
- L1 instr.: 2 × 64 KiB, 2 vías línea 64 B · 1 hilo
- L2: 2 × 1 MiB, 16 vías línea 64 B · 1 hilo

### Juego de instrucciones

MMX · SSE · SSE2 · SSE3 · SSE4A · AMD-V
32 banderas detectadas por CPUID · 26 no destacadas

## Cachés

2.2 MiB de caché en total
3 cachés distintas sobre 2 núcleos y 2 hilos
L1 datos 128 KiB · L1 instr. 128 KiB · L2 2 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 64 KiB | 2 | 128 KiB | 2 | 64 B | 512 | 1 hilo |
| L1 instr. | 64 KiB | 2 | 128 KiB | 2 | 64 B | 512 | 1 hilo |
| L2 | 1 MiB | 2 | 2 MiB | 16 | 64 B | 1024 | 1 hilo |

### Vías y conjuntos

Una caché de N vías guarda cada dirección en uno de N sitios posibles. Más vías reducen los choques entre datos que compiten por el mismo conjunto, a costa de una búsqueda más cara.

### Línea

La unidad mínima que viaja entre memoria y caché. Leer un solo byte trae la línea entera, y por eso recorrer datos contiguos es mucho más rápido que saltar por la memoria.

## Placa base

HP 100-5010la
Sobremesa
BIOS heredada
Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

### Placa base

- Fabricante: PEGATRON
- Modelo: 2AAE
- Revisión: 1.03
- Chasis: Sobremesa
- Fabricante del chasis: HP

### Firmware

Con BIOS heredada no hay arranque seguro: es cosa de UEFI.

- Tipo: BIOS heredada
- Fabricante: AMI
- Versión: 6.04
- Fecha: 2010-08-20
- Revisión de la BIOS: 8.15
- TPM: no detectado

### Chipset

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

- Identificación PCI: SB7x0/SB8x0/SB9x0 LPC host controller
- Puente del host: RS880 Host Bridge

### Equipo

- Fabricante: HP
- Modelo: 100-5010la
- Versión: 1.00
- Familia: 103C_53316J G=D
- SKU: BM441AA#AC8

### Plataforma

- IOMMU: sin activar
- Códec de sonido: Realtek ALC269VB

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | Mobility Radeon HD 4225/4250 | en el chipset |  | radeon |
| Ethernet | Realtek RTL810xE PCI Express Fast Ethernet controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| Wi-Fi | Ralink RT3090 Wireless 802.11n 1T/1R PCIe | PCIe 1.0 × 1 | PCIe 1.0 × 1 | rt2800pci |
| SATA | SB7x0/SB8x0/SB9x0 SATA Controller [AHCI mode] | en la placa |  | ahci |
| USB | SB7x0/SB8x0/SB9x0 USB OHCI0 Controller | en la placa |  | ohci-pci |
| USB | SB7x0/SB8x0/SB9x0 USB EHCI Controller | en la placa |  | ehci-pci |
| USB | SB7x0/SB8x0/SB9x0 USB OHCI0 Controller | en la placa |  | ohci-pci |
| USB | SB7x0/SB8x0/SB9x0 USB EHCI Controller | en la placa |  | ehci-pci |
| USB | SB7x0/SB8x0/SB9x0 USB OHCI2 Controller | en la placa |  | ohci-pci |
| USB | SB7x0/SB8x0/SB9x0 USB OHCI0 Controller | en la placa |  | ohci-pci |
| USB | SB7x0/SB8x0/SB9x0 USB EHCI Controller | en la placa |  | ehci-pci |
| Sonido | SBx00 Azalia (Intel HDA) | en la placa |  | snd_hda_intel |

## Memoria

7.5 GiB utilizables
El detalle por módulo necesita permisos de administrador
El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.
Aplicaciones 2.2 GiB · Caché 3.7 GiB · Buffers 239.7 MiB · Libre 1.4 GiB
Disponible 5.0 GiB · intercambio 0 B de 7.7 GiB

#### Desglose del uso

- Total: 7.5 GiB
- Usada: 2.5 GiB (33 %)
- Disponible: 5.0 GiB
- Aplicaciones: 2.2 GiB
- Caché: 3.7 GiB
- Buffers: 239.7 MiB
- Compartida: 91.7 MiB
- Libre: 1.4 GiB
- Intercambio: 7.7 GiB
- Intercambio usado: 0 B (0 %)

> **Este equipo no lo expone**
> No se puede leer el chip SPD de los módulos.
> El kernel no ha registrado ningún chip SPD en el bus de la memoria.
> Sin un chip registrado no hay driver que cargar: cargar ee1004 o spd5118 no cambiaría nada.

### 1 dato de la memoria no se puede leer en este equipo

* Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### Mobility Radeon HD 4225/4250

RS880M · en el chipset
radeon · Mesa 25.0.7 · integrada · principal

> **Bibliotecas gráficas que no contestaron**
> Algunas bibliotecas gráficas no contestan: OpenCL.
> Sin OpenCL: no hay ningún driver instalado.

> **Falta un paquete del sistema**
> Falta pnp.ids: cada monitor sale con el código de su fabricante.
> Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.

#### Lo que esta gráfica no publica en este equipo

* Esta gráfica va en el chipset y no tiene sensor de temperatura propio.
* El uso de su motor gráfico y su motor de vídeo.

- Uso: —
- Frecuencia: —

#### Tarjeta

radeon no da más datos de esta tarjeta.

- Fabricante: AMD
- Nombre en clave: RS880M
- Driver: radeon
- Versión del driver: Mesa 25.0.7

##### Identificadores

- Identificador: 1002:9712
- Subsistema: 103C:2AAE
- Ranura PCI: 0000:01:05.0
- Nodo DRM: card0

#### Códecs de vídeo por hardware

| Códec | Decodifica | Codifica | Profundidad | Perfiles |
|---|---|---|---|---|
| H.264 | ✓ | ✗ | 10 bits | Constrained Baseline, Main, High, High 10 |
| MPEG-2 | ✓ | ✗ | 8 bits | Simple, Main |
| VC-1 | ✓ | ✗ | 8 bits | Simple, Main, Advanced |

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| OpenGL | 3.0 | 25.0.7-2 | GLSL 1.30 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| LVDS-1 | HP Omni/Pro | 1600 × 900 | 60 Hz | 20.0" | — | semana 11 de 2010 |

## Almacenamiento

240 GB en 1 unidad
17.3 GB ocupados en 1 partición montada
1 × SSD
Ocupado 17.3 GB · Libre 198 GB · Reservado 16.4 GB · Intercambio 8.3 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante que se lanza solo sabe pedir diagnóstico y leer unas tablas del sistema: no ejecuta órdenes ni escribe nada.

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Unidad Todas las unidades
- Leyendo: 0 B/s (suma de 1 unidad)
- Escribiendo: 0 B/s (suma de 1 unidad)
- Espacio libre: 198 GB (en 1 partición)
- Más caliente: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Leyendo | Escribiendo |
|---|---|---|---|---|---|---|---|
| sda | HS-SSD-WAVE(S) 240G | SSD | 240 GB | 17.3 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | ext4 | / | 232 GB | 17.3 GB (8 %) | 198 GB |

### sda · HS-SSD-WAVE(S) 240G

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 17.3 GB · Libre 198 GB · Reservado 16.4 GB · Intercambio 8.3 GB
- Modelo: HS-SSD-WAVE(S) 240G
- Fabricante: Hikvision
- Tipo: SSD
- Conexión: SATA
- Enlace: SATA 3 Gb/s · el disco admite 6 Gb/s
- Capacidad: 240 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: Y0718A0
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline
- TRIM: lo admite · fstrim.timer activado

## Red

wlp2s0 · 192.168.1.120
Ralink RT3090 Wireless 802.11n 1T/1R PCIe
puerta 192.168.1.1 · 1 de 2 activas
- Bajando: 1.3 kB/s (5 paquetes descartados)
- Subiendo: 580 B/s
- Recibido: 2.2 GB (2 039 989 paquetes)
- Enviado: 396 MB (793 798 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| wlp2s0 | 1.3 kB/s | 580 B/s | 2.2 GB | 396 MB | 2 833 787 | 5 |
| enp4s0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### wlp2s0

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
- Ranura PCI: 0000:02:00.0

### enp4s0

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: r8169
- Modelo: Realtek RTL810xE PCI Express Fast Ethernet controller
- Ranura PCI: 0000:04:00.0

### Interfaces virtuales

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 11.2 kB | 11.2 kB | 268 | 0 |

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

4 dispositivos USB
1 tarjeta de sonido · 2 cámaras · 1 adaptador Bluetooth

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- Integrated Camera · IMC Networks · vídeo · 480 Mb/s
- HP WebCam · Chicony Electronics · vídeo · 480 Mb/s
- MERCUSYS Bluetooth Adapter · inalámbrico · 12 Mb/s
- Wireless Device · YICHIP · teclado y ratón · 12 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| Placa base · Realtek ALC269VB | en la placa |

### Cámaras

| Cámara | Tipo |
|---|---|
| HP WebCam | conectada |
| Integrated Camera | conectada |

### Bluetooth

Solo el adaptador. Lo emparejado no se enseña: es de otros.

- hci0: MERCUSYS Bluetooth Adapter · por USB · encendido

## Sistema

Debian GNU/Linux 13 (trixie)
silux-pc · encendido 1 d 1 h 36 min
Linux 6.12.118+deb13-amd64 · XFCE · x11

### Sistema operativo

Esta distribución no declara variante.

- Distribución: Debian GNU/Linux 13 (trixie)
- Versión: 13
- Identificador: debian
- Nombre del equipo: silux-pc
- Paquetes: 1499 (dpkg) · 10 (Flatpak)
- Idioma y región: es_AR.UTF-8

### Kernel y entorno

- Kernel: Linux 6.12.118+deb13-amd64
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Debian 6.12.118-1 (2026-11-20) · gcc 14.2.0
- Init: systemd
- Escritorio: XFCE 4.20.2
- Sesión: x11
- Shell: bash
- Gráficos: Mesa 25.0.7
- Control de acceso: AppArmor
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 1 d 1 h 36 min
- Carga media: 2.45 · 3.79 · 6.06 (de 2 hilos)
- Procesos: 209
- Hilos: 703
- Archivos abiertos: 8672
- Servicios con fallos: ninguno
- Errores del kernel: no se pudieron leer: el registro del sistema es solo de los grupos adm y systemd-journal

### Vulnerabilidades del procesador

- Conocidas por este kernel: 17
- No afectan a este procesador: 15
- Mitigadas: 2
- Sin mitigar: ninguna

#### Las que afectan a este procesador, como las describe el kernel

- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Retpolines; STIBP: disabled; RSB filling; PBRSB-eIBRS: Not affected; BHI: Not affected

### Intercambio

- /dev/sda5 (partición): 0 B de 7.7 GiB · prioridad -2

### Arranque

- Firmware: — (Falta cuánto tardan el firmware y el cargador: ni el gestor de arranque ni el firmware lo publican.)
- Cargador: — (Falta cuánto tardan el firmware y el cargador: ni el gestor de arranque ni el firmware lo publican.)
- Kernel: 20.5 s
- Espacio de usuario: 12.2 s
- Línea de arranque: BOOT_IMAGE=/boot/vmlinuz-6.12.118+deb13-amd64 root=… ro quiet

## Rendimiento

AMD Athlon II X2 250u · 2 núcleos / 2 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (2 hilos) · Duración: Estándar (5 min)
5 minutos con los 2 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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
> Falta el driver del chip Super I/O de la placa.
> Con él tendrías ventiladores, voltajes de la placa y temperaturas del chipset.
> sensors-detect dice cuál cargar en esta placa: el que no es puede dar lecturas falsas.
> sudo sensors-detect

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Sensores: 12 en 3 dispositivos
*Sensor · Actual*
- AMD Athlon II X2 250u
  - Temperaturas
    - Temperatura 1 · 54.0 °C
  - Uso
    - Total · 36.5 %
    - CPU 0 · 44.3 %
    - CPU 1 · 27.1 %
  - Relojes
    - CPU 0 · 1400 MHz
    - CPU 1 · 800 MHz
- Memoria
  - Uso
    - RAM usada · 33.3 %
    - Intercambio usado · 0.0 %
- Red (wlp2s0)
  - Tráfico
    - Bajada · 1.3 kB/s
    - Subida · 0.6 kB/s
    - Recibido · 2167.0 MB
    - Enviado · 396.0 MB

### Lo que estos sensores no dicen

* Mobility Radeon HD 4225/4250: no tiene sensor de temperatura propio.

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- Super I/O: ventiladores, voltajes de la placa y temperaturas del chipset
  `sudo sensors-detect`
- `drivetemp`: la temperatura de los discos SATA
  `sudo modprobe drivetemp`

**Datos que faltan:**

- `cpu.clocks.base_hz` (este equipo no lo expone): Esta máquina no publica su reloj base por ninguna vía.
- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `gpus.apis.failed` (bibliotecas gráficas que no contestaron): Algunas bibliotecas gráficas no contestan: OpenCL. (opencl=platforms)
- `gpus.packages.pnpids` (falta un paquete del sistema): Falta pnp.ids: cada monitor sale con el código de su fabricante. Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `spd` (este equipo no lo expone): El kernel no ha registrado ningún chip SPD en el bus de la memoria.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (este equipo no lo expone): Esta CPU no expone contadores de energía RAPL.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (esta versión no lo conoce todavía): Este AMD guarda el voltaje del núcleo en un formato que Silux aún no lee.
- `gpus.0.temp_c` (este equipo no lo expone): Esta gráfica va en el chipset y no tiene sensor de temperatura propio. (radeon solo registra hwmon en los chips con sensor de temperatura, y la temperatura del procesador no es la suya.)

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
