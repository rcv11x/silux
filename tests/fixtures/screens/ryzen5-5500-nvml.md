## Inicio

Gigabyte B550M AORUS ELITE
CachyOS · Linux 7.3.7-2-cachyos-eac · KDE · wayland · encendido 5 h 33 min
silux-pc

> **Faltan 4 datos que necesitan permisos de administrador**
> Detalle de los módulos de memoria
> Salud de los discos
> Consumo del procesador
> Voltaje del procesador

### Procesador

AMD Ryzen 5 5500
6 núcleos · 12 hilos · Cezanne
2.8 % 3.16 GHz 29.9 °C

### Gráfica

GeForce RTX 3060 Ti
PCIe 3.0 × 16 · 4864 núcleos CUDA
0.0 % 29.0 °C 31 W

### Memoria

6.5 GiB de 19.4 GiB
34 % ocupada
Aplicaciones 6.4 GiB · Caché 5.8 GiB · Buffers 107.9 MiB · Libre 7.1 GiB

### Almacenamiento

1.1 TB en 2 unidades
1 × NVMe · 1 × Memoria flash
787 GB libres
Ocupado 270 GB · Libre 787 GB · Reservado 66.6 GB

### Temperaturas

Disco 27.9 °C
a 47 °C de su límite (75 °C, aviso)

### Red

enp4s0 · 192.168.1.120
Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller · 1 Gb/s · dúplex completo
↓ 500 B/s ↑ 126 B/s

### Placa base

AMD B550
BIOS FHd · 2026-08-18
UEFI (64 bits) · TPM 2.0 · Arranque seguro

## CPU

AMD Ryzen 5 5500
6 núcleos · 12 hilos · 1 socket
Cezanne · AM4 · TSMC 7nm FinFET · x86_64
Hace falta elevar permisos
Faltan 2 datos que necesitan permisos de administrador
El consumo del procesador se lee con permisos de administrador.
El voltaje del núcleo se lee con permisos de administrador.
- Frecuencia: 3.16 GHz (411 MHz – 4.27 GHz)
- Uso: 3 % (carga 0.51)
- Temperatura: 29.9 °C
- Consumo: (necesita permisos)

### Núcleos lógicos

- CPU 0: 3.34 GHz · 1.0 %
- CPU 1: 3.35 GHz · 2.1 %
- CPU 2: 4.24 GHz · 27.0 %
- CPU 3: 3.46 GHz · 1.1 %
- CPU 4: 3.40 GHz · 0.0 %
- CPU 5: 3.40 GHz · 2.0 %
- CPU 6: 3.39 GHz · 0.0 %
- CPU 7: 2.39 GHz · 0.0 %
- CPU 8: 2.39 GHz · 0.0 %
- CPU 9: 3.71 GHz · 3.0 %
- CPU 10: 2.39 GHz · 1.0 %
- CPU 11: 2.39 GHz · 0.0 %

★ Núcleo 1 y núcleo 2 (CPU 1, CPU 2, CPU 7 y CPU 8, que son sus hilos): los mejores núcleos de este procesador.

### Procesador

- Fabricante: AMD
- Especificación: AMD Ryzen 5 5500
- Nombre en clave: Cezanne
- Lanzamiento: abril de 2022 · según AMD
- Tecnología: TSMC 7nm FinFET
- Encapsulado: AM4
- Arquitectura: x86_64
- Núcleos: 6
- Hilos: 12 (SMT activo)
- Virtualización: AMD-V (soportada)
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 25 (0x19)
- Modelo: 80 (0x50)
- Stepping: 0
- Firma CPUID: 0x00A50F00
- Microcódigo: 0xa500014

### Relojes

- Frecuencia: 3.16 GHz
- Multiplicador: × 31.6
- Base: 3.60 GHz × 36.0 · según el firmware (CPPC)
- Mínima: 411 MHz × 4.1
- Máxima (kernel): 4.27 GHz × 42.7
- Máxima (silicio): 4.20 GHz · según AMD
- Bus (BCLK): 100 MHz
- Turbo: activado
- Driver: amd-pstate-epp
- Gobernador: powersave
- Preferencia de energía: balance_performance

### Jerarquía de caché

- L1 datos: 6 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 6 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L2: 6 × 512 KiB, 8 vías línea 64 B · 2 hilos
- L3: 16 MiB, 16 vías línea 64 B · 12 hilos

### Juego de instrucciones

SMT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · SSE4A · AVX · AVX2 · FMA3 · AES-NI · SHA · CLMUL · VAES · BMI1 · BMI2 · ADX · RDRAND · RDSEED · AMD-V
61 banderas detectadas por CPUID · 39 no destacadas

## Cachés

19.4 MiB de caché en total
4 cachés distintas sobre 6 núcleos y 12 hilos
L1 datos 192 KiB · L1 instr. 192 KiB · L2 3 MiB · L3 16 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 6 | 192 KiB | 8 | 64 B | 64 | 2 hilos |
| L1 instr. | 32 KiB | 6 | 192 KiB | 8 | 64 B | 64 | 2 hilos |
| L2 | 512 KiB | 6 | 3 MiB | 8 | 64 B | 1024 | 2 hilos |
| L3 | 16 MiB | 1 | 16 MiB | 16 | 64 B | 16384 | 12 hilos |

### Vías y conjuntos

Una caché de N vías guarda cada dirección en uno de N sitios posibles. Más vías reducen los choques entre datos que compiten por el mismo conjunto, a costa de una búsqueda más cara.

### Línea

La unidad mínima que viaja entre memoria y caché. Leer un solo byte trae la línea entera, y por eso recorrer datos contiguos es mucho más rápido que saltar por la memoria.

## Placa base

Gigabyte B550M AORUS ELITE
Sobremesa
AMD B550 · UEFI (64 bits) · TPM 2.0 · Arranque seguro
Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

### Placa base

- Fabricante: Gigabyte
- Modelo: B550M AORUS ELITE
- Chasis: Sobremesa

El firmware de esta placa no dice su revisión ni el fabricante del chasis. Es una placa suelta: el firmware no describe un equipo de marca.

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: AMI
- Versión: FHd
- Fecha: 2026-08-18
- Revisión de la BIOS: 5.17
- Arranque seguro: activado
- TPM: TPM 2.0

### Chipset

- Chipset: AMD B550
- Identificación PCI: FCH LPC Bridge
- Puente del host: Renoir/Cezanne Root Complex

### Plataforma

- IOMMU: activa · 18 grupos
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Above 4G Decoding: activo · 2 dispositivos lo usan
- Códec de sonido: Realtek ALC897

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | GeForce RTX 3060 Ti | PCIe 3.0 × 16 | PCIe 3.0 × 16 | nvidia |
| NVMe | KINGSTON SNV3S1000G | PCIe 3.0 × 4 | PCIe 3.0 × 4 | nvme |
| Ethernet | Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| SATA | 500 Series Chipset SATA Controller | en la placa |  | ahci |
| USB | 500 Series Chipset USB 3.1 XHCI Controller | en la placa |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en la placa |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en la placa |  | xhci_hcd |
| Sonido | GA104 High Definition Audio Controller | en la gráfica |  | snd_hda_intel |
| Sonido | Renoir/Cezanne HDMI/DP Audio Controller | en la placa |  | snd_hda_intel |
| Sonido | Ryzen HD Audio Controller | en la placa |  | snd_hda_intel |

## Memoria

19.4 GiB utilizables
El detalle por módulo necesita permisos de administrador
El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.
Aplicaciones 6.4 GiB · Caché 5.8 GiB · Buffers 107.9 MiB · Libre 7.1 GiB
Disponible 12.9 GiB · intercambio 2.9 GiB de 19.4 GiB

#### Desglose del uso

- Total: 19.4 GiB
- Usada: 6.5 GiB (34 %)
- Disponible: 12.9 GiB
- Aplicaciones: 6.4 GiB
- Caché: 5.8 GiB
- Buffers: 107.9 MiB
- Compartida: 128.4 MiB
- Libre: 7.1 GiB
- Intercambio: 19.4 GiB
- Intercambio usado: 2.9 GiB (15 %)

> **Este equipo no lo expone**
> No se puede leer el chip SPD de los módulos.
> El driver i2c_piix4 está cargado, pero no se ha quedado con el bus de los chips SPD.
> El registro del kernel dice por qué: sudo dmesg | grep -i smbus. Si es que el firmware de la placa se reserva el bus, se puede forzar al arrancar (acpi_enforce_resources=lax), pero con riesgo: en algunas placas da lecturas falsas o cuelgues. No compensa solo por este dato.

#### 1 dato de la memoria no se puede leer en este equipo

Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### GeForce RTX 3060 Ti

Gigabyte · GA104 · PCIe 3.0 × 16
nvidia · 620.85.02 · 8 GiB · 4864 CUDA · principal
- Uso: 0 %
- Frecuencia: 1950 MHz (memoria 7.00 GHz)
- Temperatura: 29.0 °C
- Consumo: 31 W (de 220 W)

#### Ahora mismo

- Memoria de vídeo: 2.0 GiB de 8 GiB · 25 %
- Consumo: 31 W de 220 W · 14 %
- Controlador de memoria: 1 %
- Render / 3D: 0 %
- Decodificar vídeo: 0 %
- Codificar vídeo: 0 %

#### Tarjeta

- Fabricante: NVIDIA
- Ensamblada por: Gigabyte
- Nombre en clave: GA104
- Driver: nvidia
- Versión del driver: 620.85.02
- Unidades de proceso: 4864 núcleos CUDA
- ROPs (unidades de salida de render): — (NVML no cuenta ROPs ni motores de sombreado: el recuento de NVIDIA son los núcleos CUDA.)
- Motores de sombreado: — (NVML no cuenta ROPs ni motores de sombreado: el recuento de NVIDIA son los núcleos CUDA.)

##### Identificadores

- Identificador: 10DE:2486
- Subsistema: 1458:405A
- Ranura PCI: 0000:01:00.0
- Nodo DRM: card1
- BIOS de vídeo: 94.04.38.40.B3

#### Memoria de vídeo

- Total: 8 GiB
- Tipo: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Bus: 256 bits
- Ancho de banda: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Tasa de datos: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Visible por la CPU: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Resizable BAR: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Chips: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- RAM del sistema (GTT): — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)

#### Relojes y enlace

Una NVIDIA no tiene reloj de SoC, y NVML no da la frecuencia efectiva de la memoria.

- Núcleo: 1.95 GHz
- Núcleo (máximo): 2.13 GHz
- Memoria: 7.00 GHz
- Memoria (máximo): 7.00 GHz
- Estado de rendimiento: P0
- Enlace: PCIe 3.0 × 16
- Enlace (máximo): PCIe 3.0 × 16
- Errores del enlace: ninguno desde el arranque

#### Consumo y temperaturas

NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».

- Temperatura (chip): 29.0 °C
- Estado: no está limitada
- Límite de potencia: 220 W
- Punto caliente: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Chips de memoria: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Regulador gráfico: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Regulador de memoria: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Ventilador: al 0.0 %
- Voltaje: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Voltaje de memoria: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Voltaje del PHY de memoria: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)

#### Códecs de vídeo por hardware

| Códec | Decodifica | Codifica | Profundidad | Perfiles |
|---|---|---|---|---|
| AV1 | ✓ | — | 10 bits | Profile 0 |
| HEVC | ✓ | — | 12 bits | Main, Main 10, Main 12, Main 4:4:4, Main 4:4:4 10, Main 4:4:4 12 |
| H.264 | ✓ | — | 8 bits | Main, High, Constrained Baseline |
| VP9 | ✓ | — | 10 bits | Profile 0, Profile 2 |
| VP8 | ✓ | — | 8 bits | Version 0.3 |
| MPEG-2 | ✓ | — | 8 bits | Simple, Main |
| VC-1 | ✓ | — | 8 bits | Simple, Main, Advanced |
| JPEG | ✓ | — | 8 bits | Baseline |

El driver VA-API de NVIDIA solo decodifica. La tarjeta codifica con NVENC, que Silux no consulta.

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| Vulkan | 1.4.357 | 620.85.02 | — |
| OpenGL | 4.6.0 | 620.85.02 | GLSL 4.60 NVIDIA |
| OpenCL | 3.0 | 620.85.02 | 38 unidades de cómputo de OpenCL |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| HDMI-A-1 | AP Designs NW3814 | 1920 × 1080 | 60 Hz | 15.6" | HDR10 (PQ) · BT.2020 RGB | semana 24 de 2026 |
| HDMI-A-2 | Acer KB242Y G0 | 1920 × 1080 | 120 Hz | 23.8" | xvYCC709 | semana 12 de 2025 |

2 salidas libres: DP-1, DP-2

## Almacenamiento

1.1 TB en 2 unidades
270 GB ocupados en 3 particiones montadas
1 × NVMe · 1 × Memoria flash
Ocupado 270 GB · Libre 787 GB · Reservado 66.6 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante que se lanza solo sabe pedir diagnóstico y leer unas tablas del sistema: no ejecuta órdenes ni escribe nada.
Unidad Todas las unidades
- Leyendo: 0 B/s (suma de 2 unidades)
- Escribiendo: 0 B/s (suma de 2 unidades)
- Espacio libre: 787 GB (en 3 particiones)
- Más caliente: 27.9 °C (nvme0n1)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Leyendo | Escribiendo |
|---|---|---|---|---|---|---|---|
| nvme0n1 | KINGSTON SNV3S1000G | NVMe | 1.0 TB | 206 GB | 27.9 °C | 0 B/s | 0 B/s |
| sda | DataTraveler 3.0 | Memoria flash | 124 GB | 63.6 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| nvme0n1p1 | vfat | /boot | 4.3 GB | 190 MB (4 %) | 4.1 GB |
| nvme0n1p2 | ext4 | / | 996 GB | 206 GB (21 %) | 723 GB |
| sda1 | exfat | /media/unidad1 | 124 GB | 63.6 GB (51 %) | 60.1 GB |

### nvme0n1 · KINGSTON SNV3S1000G

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 206 GB · Libre 727 GB · Reservado 66.6 GB
- Modelo: KINGSTON SNV3S1000G
- Fabricante: Kingston
- Tipo: NVMe
- Conexión: NVMe
- Enlace: PCIe 3.0 × 4
- Capacidad: 1.0 TB
- Temperatura: 27.9 °C
- Límites: aviso 75 °C · crítica 80 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: P3BR0A27
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: none
- TRIM: lo admite · fstrim.timer activado

### sda · DataTraveler 3.0

Una memoria flash por USB no da temperatura ni diagnóstico.

● Sin datos
Este disco no deja leer su diagnóstico por aquí (pasa con muchas cajas USB).
Ocupado 63.6 GB · Libre 60.1 GB
- Modelo: DataTraveler 3.0
- Fabricante: Kingston
- Tipo: Memoria flash
- Conexión: USB
- Enlace: USB 480 Mb/s
- Capacidad: 124 GB

Va por USB 2 (480 Mb/s), que no pasa de unos 40 MB/s. Si el disco o su caja es USB 3, en un puerto USB 3 y con un cable USB 3 iría más rápido.

#### Firmware y sectores

- Firmware: —
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: bfq

## Red

enp4s0 · 192.168.1.120
Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller · 1 Gb/s · dúplex completo
puerta 192.168.1.1 · 1 de 1 activa
- Bajando: 500 B/s (658 paquetes descartados)
- Subiendo: 126 B/s
- Recibido: 93.0 GB (63 862 453 paquetes)
- Enviado: 7.2 GB (23 227 033 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| enp4s0 | 500 B/s | 126 B/s | 93.0 GB | 7.2 GB | 87 089 486 | 658 |

### enp4s0

- Estado: activa
- Tipo: Ethernet
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:af
- Velocidad del enlace: 1 Gb/s · dúplex completo
- MTU: 1500
- Driver: r8169
- Modelo: Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller
- Ranura PCI: 0000:04:00.0

### Interfaces virtuales

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 142 MB | 142 MB | 1 624 210 | 0 |

### lo

- Estado: activa
- Tipo: Bucle local
- Dirección IPv4: 127.0.0.1
- Máscara: 255.0.0.0
- Dirección IPv6: ::1
- Dirección física: 00:00:00:00:00:00
- MTU: 65536

No tiene driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

## Dispositivos

6 dispositivos USB
4 tarjetas de sonido · 0 cámaras · sin Bluetooth

### USB

*Dispositivo · Fabricante · Qué es · Velocidad*
- USB Keyboard · ZXZK YSX-68 · teclado · 1.5 Mb/s
- Android GamePad · shanwan · mando o dispositivo de entrada · 12 Mb/s
- DataTraveler 3.0 · Kingston · almacenamiento · 480 Mb/s
- ITE Device · ITE Tech · mando o dispositivo de entrada · 12 Mb/s
- Razer Basilisk V3 X HyperSpeed · Razer · teclado y ratón · 12 Mb/s
- TONOR TD510 Dynamic Mic · TONOR · audio · 12 Mb/s

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

### Sonido

| Tarjeta | Dónde |
|---|---|
| HDMI · GeForce RTX 3060 Ti | en la gráfica |
| HDMI de la gráfica | en la gráfica |
| Placa base · Realtek ALC897 | en la placa |
| TONOR TD510 Dynamic Mic | por USB |

### Cámaras

Este equipo no tiene ninguna cámara.

### Bluetooth

Este equipo no tiene adaptador Bluetooth.

## Sistema

CachyOS
silux-pc · encendido 5 h 33 min
Linux 7.3.7-2-cachyos-eac · KDE · wayland

### Sistema operativo

- Distribución: CachyOS
- Identificador: cachyos
- Nombre del equipo: silux-pc
- Paquetes: 1405 (pacman) · 2 (Flatpak)
- Idioma y región: es_ES.UTF-8

Esta distribución no declara versión ni variante.

### Kernel y entorno

- Kernel: Linux 7.3.7-2-cachyos-eac
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Thu, 03 Dec 2026 09:21:17 +0000 · clang 23.1.5
- Init: systemd
- Escritorio: KDE Plasma 6.8.4
- Sesión: wayland
- Shell: fish
- Gráficos: NVIDIA 620.85.02
- Control de acceso: ninguno
- Kernel contaminado: un módulo de fuera del kernel (nvidia, nvidia_drm, nvidia_modeset, nvidia_uvm)

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 5 h 33 min
- Carga media: 0.51 · 0.65 · 1.69 (de 12 hilos)
- Procesos: 375
- Hilos: 1593
- Archivos abiertos: 17 311
- Servicios con fallos: ninguno
- Errores del kernel: 2 desde el arranque

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| virt/tdx: TDX not supported by the host platform | 1 |
| NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64 620.85.02 Release Build (ptr1337@silux-pc) Do 3. Dez 10:37:40 CET 2026 | 1 |

### Vulnerabilidades del procesador

- Conocidas por este kernel: 19
- No afectan a este procesador: 13
- Mitigadas: 6
- Sin mitigar: ninguna

#### Las que afectan a este procesador, como las describe el kernel

- spec_rstack_overflow: Mitigation: Safe RET
- spec_store_bypass: Mitigation: Speculative Store Bypass disabled via prctl
- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Retpolines; IBPB: conditional; IBRS_FW; STIBP: always-on; RSB filling; PBRSB-eIBRS: Not affected; BHI: Not affected
- tsa: Mitigation: Clear CPU buffers
- vmscape: Mitigation: IBPB before exit to userspace

### Intercambio

- zram0 (en memoria): 2.9 GiB de 19.4 GiB · zstd · comprime 3.6 a 1 · prioridad 100

### Arranque

- Gestor de arranque: systemd-boot 262.2-1-arch
- Entrada elegida: cachyos-eac.conf
- Firmware: 8.8 s
- Cargador: 0.4 s
- Kernel: 4.5 s
- Initrd: 1.2 s
- Espacio de usuario: 8.3 s
- Total: 23.2 s
- Línea de arranque: initrd=\…\linux-cachyos-eac\initramfs quiet nowatchdog splash rw root=… lockdown=integrity lsm=landlock,lockdown,yama,integrity,bpf iommu.passthrough=0 intel_iommu=on module.sig_enforce=1 sysctl.kernel.kexec_load_disabled=1

## Rendimiento

AMD Ryzen 5 5500 · 6 núcleos / 12 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (12 hilos) · Duración: Estándar (5 min)
5 minutos con los 12 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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

Sensores: 53 en 6 dispositivos
*Sensor · Actual*
- AMD Ryzen 5 5500
  - Temperaturas
    - Tctl · 29.9 °C
  - Uso · 13
    - Total · 2.8 %
    - CPU 0 · 1.0 %
    - CPU 1 · 2.1 %
    - CPU 2 · 27.0 %
    - CPU 3 · 1.1 %
    - CPU 4 · 0.0 %
    - CPU 5 · 2.0 %
    - CPU 6 · 0.0 %
    - CPU 7 · 0.0 %
    - CPU 8 · 0.0 %
    - CPU 9 · 3.0 %
    - CPU 10 · 1.0 %
    - CPU 11 · 0.0 %
  - Relojes
    - CPU 0 · 3345 MHz
    - CPU 1 · 3355 MHz
    - CPU 2 · 4242 MHz
    - CPU 3 · 3460 MHz
    - CPU 4 · 3398 MHz
    - CPU 5 · 3396 MHz
    - CPU 6 · 3393 MHz
    - CPU 7 · 2391 MHz
    - CPU 8 · 2391 MHz
    - CPU 9 · 3711 MHz
    - CPU 10 · 2391 MHz
    - CPU 11 · 2391 MHz
- Gigabyte B550M AORUS ELITE
  - Temperaturas
    - Temperatura 1 · 21.0 °C
    - Temperatura 2 · 29.0 °C
    - Temperatura 3 · 29.0 °C
    - Temperatura 4 · 21.0 °C
    - Temperatura 5 · 26.0 °C
    - Temperatura 6 · 28.0 °C
  - Valores fijos del firmware · 2
    - Temperatura 1 · 16.8 °C (fijo, no es una medida)
    - Temperatura 2 · 16.8 °C (fijo, no es una medida)
- Memoria
  - Uso
    - RAM usada · 33.6 %
    - Intercambio usado · 15.0 %
- GeForce RTX 3060 Ti
  - Temperaturas
    - Chip · 29.0 °C
  - Potencias
    - Potencia · 31.3 W
  - Uso
    - Uso del núcleo · 0.0 %
    - Controlador de memoria · 1.0 %
    - Ventilador · 0.0 %
    - Memoria de vídeo · 24.5 %
  - Relojes
    - Núcleo · 1950 MHz
    - Memoria · 7001 MHz
  - Ocupación
    - Memoria de vídeo · 2010.0 MiB
- KINGSTON SNV3S1000G
  - Temperaturas
    - Del disco · 27.9 °C
    - Sensor 1 · 44.9 °C
    - Sensor 2 · 74.8 °C
    - Sensor 3 · 27.9 °C
- Red (enp4s0)
  - Tráfico
    - Bajada · 0.5 kB/s
    - Subida · 0.1 kB/s
    - Recibido · 93013.0 MB
    - Enviado · 7205.0 MB

Gigabyte: el driver numera las temperaturas sin decir dónde está cada sonda. Depende de cómo montó la placa su fabricante, y ponerles nombre a ojo sería inventarlo.
ACPI: 16.8 °C fijos no es una medida. Es el número que devuelve el firmware por una zona térmica que no conectó a ningún sensor.

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- Super I/O: ventiladores, voltajes de la placa y temperaturas del chipset
  `sudo sensors-detect`

**Datos que faltan:**

- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `spd` (este equipo no lo expone): El driver i2c_piix4 está cargado, pero no se ha quedado con el bus de los chips SPD.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (requiere permisos de administrador): El consumo del procesador se lee con permisos de administrador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Consumo de las gráficas: lo que contestó cada vía**

- GeForce RTX 3060 Ti (0000:01:00.0)
  - runtime_status: active
  - el consumo sale de: nvmlDeviceGetPowerUsage
  - nvmlDeviceGetPowerUsage: 31329 mW
  - field 185: not asked
  - field 186: not asked
  - nvmlDeviceGetSamples: 3 samples over 0.06 s, 45.11-50.10 W, mean 47.23 W
  - nvmlDeviceGetTotalEnergyConsumption: 1157262253 mJ
  - nvmlDeviceGetArchitecture: 7
  - ceiling: 345.0 W, 1.5 x 230.0 W

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
