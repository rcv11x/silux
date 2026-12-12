## Inicio

Gigabyte B450M DS3H V2
Fedora Linux 44 (KDE Plasma Desktop Edition) · Linux 7.2.15-200.fc44.x86_64 · KDE · wayland · encendido 5 h 29 min
silux-pc

### Procesador

AMD Ryzen 3 4100
4 núcleos · 8 hilos · Ryzen 3 (Renoir)
26.3 % 3.78 GHz 42.4 °C

### Gráfica

AMD Radeon RX 550 / 550 Series
GDDR5 · PCIe 3.0 × 4 · 8 unidades de cómputo
41.0 % 43.0 °C 7.9 W

### Memoria

5.6 GiB de 15.5 GiB
36 % ocupada
Aplicaciones 5.3 GiB · Caché 8.4 GiB · Buffers 2.1 MiB · Libre 1.8 GiB

### Almacenamiento

240 GB en 1 unidad
1 × NVMe
129 GB libres
Ocupado 109 GB · Libre 129 GB

### Temperaturas

Disco 35.9 °C
a 44 °C de su límite (80 °C, aviso)

### Red

wlp8s0f4u2 · 192.168.1.120
TP-Link Archer T2U PLUS [RTL8821AU]
↓ 14.5 kB/s ↑ 4.2 kB/s

### Placa base

AMD B450
BIOS F67 · 2025-10-28
UEFI (64 bits) · TPM 2.0 · Arranque seguro

> **Faltan 4 datos que este equipo sí tiene**
> Detalle de los módulos de memoria
> Salud de los discos
> Consumo del procesador
> Voltaje del procesador

## CPU

AMD Ryzen 3 4100
4 núcleos · 8 hilos · 1 socket
Ryzen 3 (Renoir) · AM4 · TSMC N7FF · x86_64
- Frecuencia: 3.78 GHz (1.40 GHz – 4.11 GHz)
- Uso: 26 % (carga 2.24)
- Temperatura: 42 °C
- Consumo: (necesita permisos)

### Núcleos lógicos

- CPU 0: 3.79 GHz · 30.8 %
- CPU 1: 3.79 GHz · 33.0 %
- CPU 2: 3.79 GHz · 18.8 %
- CPU 3: 3.79 GHz · 26.9 %
- CPU 4: 3.77 GHz · 20.8 %
- CPU 5: 3.73 GHz · 29.4 %
- CPU 6: 3.79 GHz · 35.3 %
- CPU 7: 3.80 GHz · 17.5 %

### Procesador

- Fabricante: AMD
- Especificación: AMD Ryzen 3 4100 4-Core Processor
- Nombre en clave: Ryzen 3 (Renoir)
- Tecnología: TSMC N7FF
- Encapsulado: AM4
- Arquitectura: x86_64
- Núcleos: 4
- Hilos: 8 (SMT activo)
- Virtualización: AMD-V (soportada)
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 23 (0x17)
- Modelo: 96 (0x60)
- Stepping: 1
- Firma CPUID: 0x00860F01
- Microcódigo: 0x860010f

### Relojes

- Frecuencia: 3.78 GHz
- Multiplicador: × 37.8
- Base: 3.80 GHz × 38.0
- Mínima: 1.40 GHz × 14.0
- Máxima (silicio): 4.00 GHz · según AMD
- Bus (BCLK): 100 MHz
- Turbo: activado
- Driver: acpi-cpufreq
- Gobernador: schedutil

acpi-cpufreq no ofrece preferencia de energía: la dan intel_pstate en modo activo con HWP y amd-pstate en modo activo.

### Jerarquía de caché

- L1 datos: 4 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 4 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L2: 4 × 512 KiB, 8 vías línea 64 B · 2 hilos
- L3: 4 MiB, 16 vías línea 64 B · 8 hilos

### Juego de instrucciones

SMT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · SSE4A · AVX · AVX2 · FMA3 · AES-NI · SHA · CLMUL · BMI1 · BMI2 · ADX · RDRAND · RDSEED · AMD-V
55 banderas detectadas por CPUID · 34 no destacadas

> **Este equipo no lo expone**
> El driver acpi-cpufreq no publica los estados de turbo, así que no se sabe hasta dónde sube este procesador.
> La máxima que publica es la de sin turbo, y con el turbo activo los núcleos pasan de ella: la frecuencia de arriba es la que mide el propio procesador.

> **Hace falta elevar permisos**
> El consumo del procesador se lee con permisos de administrador.
> El voltaje del núcleo se lee con permisos de administrador.

## Cachés

6.2 MiB de caché en total
4 cachés distintas sobre 4 núcleos y 8 hilos
L1 datos 128 KiB · L1 instr. 128 KiB · L2 2 MiB · L3 4 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| NIVEL | TAMAÑO | Nº | TOTAL | VÍAS | LÍNEA | CONJUNTOS | COMPARTEN |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 4 | 128 KiB | 8 | 64 B | 64 | 2 hilos |
| L1 instr. | 32 KiB | 4 | 128 KiB | 8 | 64 B | 64 | 2 hilos |
| L2 | 512 KiB | 4 | 2 MiB | 8 | 64 B | 1024 | 2 hilos |
| L3 | 4 MiB | 1 | 4 MiB | 16 | 64 B | 4096 | 8 hilos |

### Vías y conjuntos

Una caché de N vías guarda cada dirección en uno de N sitios posibles. Más vías reducen los choques entre datos que compiten por el mismo conjunto, a costa de una búsqueda más cara.

### Línea

La unidad mínima que viaja entre memoria y caché. Leer un solo byte trae la línea entera, y por eso recorrer datos contiguos es mucho más rápido que saltar por la memoria.

## Placa base

Gigabyte B450M DS3H V2
Sobremesa
AMD B450 · UEFI (64 bits) · TPM 2.0 · Arranque seguro

### Placa base

- Fabricante: Gigabyte
- Modelo: B450M DS3H V2
- Chasis: Sobremesa

El firmware de esta placa no dice su revisión ni el fabricante del chasis. Es una placa suelta: el firmware no describe un equipo de marca.

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: AMI
- Versión: F67
- Fecha: 2025-10-28
- Revisión de la BIOS: 5.17
- Arranque seguro: activado
- TPM: TPM 2.0

### Chipset

- Chipset: AMD B450
- Identificación PCI: FCH LPC Bridge
- Controlador de memoria: Renoir/Cezanne Root Complex

### Plataforma

- IOMMU: activa · 21 grupos
- Códec de sonido: Realtek ALC897

### Dispositivos PCIe

| TIPO | DISPOSITIVO | ENLACE | MÁXIMO | DRIVER |
|---|---|---|---|---|
| Gráfica | AMD Radeon RX 550 / 550 Series | PCIe 3.0 × 4 | PCIe 3.0 × 8 | amdgpu |
| NVMe | WDC WDS240G2G0C-00AJM0 | PCIe 3.0 × 4 | PCIe 3.0 × 4 | nvme |
| Ethernet | Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| SATA | 400 Series Chipset SATA Controller | en la placa |  | ahci |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| USB | 400 Series Chipset USB 3.1 xHCI Compliant Host Controller | en la placa |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en la placa |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en la placa |  | xhci_hcd |
| Sonido | Baffin HDMI/DP Audio [Radeon RX 550 640SP / RX 560/560X] | en la gráfica |  | snd_hda_intel |
| Sonido | Renoir/Cezanne HDMI/DP Audio Controller | en la placa |  | snd_hda_intel |
| Sonido | Ryzen HD Audio Controller | en la placa |  | snd_hda_intel |

Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

## Memoria

15.5 GiB utilizables
El detalle por módulo necesita permisos de administrador
Aplicaciones 5.3 GiB · Caché 8.4 GiB · Buffers 2.1 MiB · Libre 1.8 GiB
Disponible 9.8 GiB · intercambio 8.1 MiB de 15.5 GiB

#### Desglose del uso

- Total: 15.5 GiB
- Usada: 5.6 GiB (36 %)
- Disponible: 9.8 GiB
- Aplicaciones: 5.3 GiB
- Caché: 8.4 GiB
- Buffers: 2.1 MiB
- Compartida: 101.9 MiB
- Libre: 1.8 GiB
- Intercambio: 15.5 GiB
- Intercambio usado: 8.1 MiB (0 %)

### Última prueba de memoria

Sin medir todavía.

### Lo que falta necesita permisos

El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.

> **Este equipo no lo expone**
> El driver del bus de la placa por el que se leen estos chips (i2c_piix4) está cargado, pero no se ha quedado con su controlador.
> El registro del kernel dice por qué: sudo dmesg | grep -i smbus. Si es que el firmware de la placa se reserva el bus, se puede forzar al arrancar (acpi_enforce_resources=lax), pero con riesgo: en algunas placas da lecturas falsas o cuelgues. No compensa solo por este dato.

> **Esta versión no lo conoce todavía**
> Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

## Gráficos

### AMD Radeon RX 550 / 550 Series

ASRock · Lexa PRO · PCIe 3.0 × 4
amdgpu · Mesa 26.2.6 · 2 GiB · 8 CU · principal
- Uso: 41 %
- Frecuencia: 1183 MHz (memoria 300 MHz)
- Temperatura: 43 °C
- Consumo: 7.9 W (de 35 W)

#### Ahora mismo

- Memoria de video: 626.7 MiB de 2 GiB · 31 %
- Consumo: 7.9 W de 35 W · 23 %
- Controlador de memoria: 1 %
- Render / 3D: 41 %

Esta gráfica no publica cuánto se usa su motor de video.

#### Tarjeta

- Fabricante: AMD
- Ensamblada por: ASRock
- Nombre en clave: Lexa PRO
- Driver: amdgpu
- Versión del driver: Mesa 26.2.6
- Unidades de proceso: 8 unidades de cómputo
- ROPs (unidades de salida de render): 16
- Motores de sombreado: 2
- Unidades de sombreado: 512 (calculado)
- Unidades de texturas: 32 (calculado)
- Cálculo FP32: 1.2 TFLOPS (calculado a 1.18 GHz)
- Relleno de píxeles: 18.9 Gpíxeles/s (calculado a 1.18 GHz)
- Relleno de texturas: 37.9 Gtexels/s (calculado a 1.18 GHz)

##### Identificadores

- Identificador: 1002:699F
- Subsistema: 1849:5001
- Ranura PCI: 0000:01:00.0
- Nodo DRM: card1
- BIOS de video: 113-TIC32700-100
- Versión de la BIOS de video: 015.050.002.001.032700 · 2018-03-27

#### Memoria de video

- Total: 2 GiB
- Tipo: GDDR5
- Bus: 128 bits
- Ancho de banda: 96 GB/s
- Tasa de datos: 6.0 Gbps
- Visible por la CPU: 256 MiB
- Resizable BAR: desactivado: la CPU solo alcanza 256 MiB
- Memoria del sistema (GTT): 699.1 MiB de 7.7 GiB

En esta tarjeta, amdgpu no publica el fabricante de sus chips de memoria.

#### Relojes y enlace

- Núcleo: 1.18 GHz
- Núcleo (máximo): 1.18 GHz
- Memoria: 300 MHz · 1.2 Gbps efectivos
- Memoria (máximo): 1500 MHz · 6.0 Gbps efectivos
- Perfil de rendimiento: auto
- Enlace: PCIe 3.0 × 4
- Enlace (máximo): PCIe 3.0 × 8
- Errores del enlace: ninguno desde el arranque

En esta tarjeta, amdgpu no publica el reloj del SoC.

##### Para expertos

- Escalones del núcleo: 214 · 551 · 734 · 980 · 1046 · 1098 · 1124 · ▸1183 MHz
- Escalones de la memoria: ▸300 · 625 · 1500 MHz
- Perfil de energía: 3D a pantalla completa (3D_FULL_SCREEN)
- OverDrive: desactivado

▸ marca el escalón en uso. Con OverDrive desactivado, el driver no deja cambiar relojes ni voltajes. Se activa con el bit 14 (0x4000) del parámetro del kernel amdgpu.ppfeaturemask, como explica LACT.

#### Consumo y temperaturas

- Límite de potencia: 35 W
- Ventilador: 1059 RPM (19.2 %)
- Voltaje: 0.925 V

En esta tarjeta, amdgpu no publica si se está frenando, su punto caliente, la temperatura de su memoria, la temperatura de sus reguladores de voltaje ni los voltajes del SoC y de la memoria.

#### Códecs de video por hardware

| CÓDEC | DECODIFICA | CODIFICA | PROFUNDIDAD | PERFILES |
|---|---|---|---|---|
| MPEG-2 | ✓ | ✗ | 8 bits | Simple, Main |
| JPEG | ✓ | ✗ | 8 bits | Baseline |

La Mesa de Fedora viene sin los códecs con patentes (H.264, HEVC y VC-1): la tabla dice lo que ofrece, no todo lo que decodifica la tarjeta. Los añade mesa-va-drivers-freeworld, de RPM Fusion.

#### Bibliotecas gráficas

| API | VERSIÓN | DRIVER | DETALLE |
|---|---|---|---|
| Vulkan | 1.4.354 | radv (Mesa 26.2.6) | — |
| OpenGL | 4.6 | radeonsi (Mesa 26.2.6) | GLSL 4.60 |

#### Monitores y salidas de video

| SALIDA | MONITOR | RESOLUCIÓN | REFRESCO | TAMAÑO | COLOR Y HDR | FABRICADO |
|---|---|---|---|---|---|---|
| HDMI-A-1 | MStar Demo | 1366 × 768 | 59.79 Hz | ≈ 52" | — | semana 3 de 2020 |

2 salidas libres: DP-1, DVI-D-1

> **Bibliotecas gráficas que no contestaron**
> Sin OpenCL: no hay ningún driver instalado.

## Almacenamiento

240 GB en 1 unidad
109 GB ocupados en 3 particiones montadas
1 × NVMe
Ocupado 109 GB · Libre 129 GB
Unidad Todas las unidades
- Leyendo: 0 B/s (suma de 1 unidad)
- Escribiendo: 0 B/s (suma de 1 unidad)
- Espacio libre: 129 GB (en 3 particiones)
- Más caliente: 36 °C (nvme0n1)

### Estado de los discos

Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante que se lanza solo sabe pedir diagnóstico y leer unas tablas del sistema: no ejecuta órdenes ni escribe nada.

### Unidades

| UNIDAD | MODELO | TIPO | CAPACIDAD | OCUPADO | TEMPERATURA | LEYENDO | ESCRIBIENDO |
|---|---|---|---|---|---|---|---|
| nvme0n1 | WDC WDS240G2G0C-00AJM0 | NVMe | 240 GB | 109 GB | 35.9 °C | 0 B/s | 0 B/s |

### Particiones montadas

| PARTICIÓN | SISTEMA | MONTADA EN | TAMAÑO | USADO | LIBRE |
|---|---|---|---|---|---|
| nvme0n1p1 | vfat | /boot/efi | 629 MB | 21.1 MB (3 %) | 607 MB |
| nvme0n1p2 | ext4 | /boot | 2.1 GB | 527 MB (25 %) | 1.4 GB |
| nvme0n1p3 | btrfs | / | 237 GB | 108 GB (46 %) | 127 GB |

### nvme0n1 · WDC WDS240G2G0C-00AJM0

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 109 GB · Libre 129 GB
- Modelo: WDC WDS240G2G0C-00AJM0
- Fabricante: Western Digital
- Tipo: NVMe
- Conexión: NVMe
- Enlace: PCIe 3.0 × 4
- Capacidad: 240 GB
- Temperatura: 35.9 °C
- Límites: aviso 80 °C · crítica 85 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: 231050WD
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: none
- TRIM: lo admite · montado con discard · fstrim.timer activado

## Red

wlp8s0f4u2 · 192.168.1.120
TP-Link Archer T2U PLUS [RTL8821AU]
puerta 192.168.1.1 · 1 de 2 activas
- Bajando: 14.5 kB/s (32 paquetes descartados)
- Subiendo: 4.2 kB/s
- Recibido: 2.7 GB (1 990 138 paquetes)
- Enviado: 106 MB (678 950 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| INTERFAZ | BAJANDO | SUBIENDO | RECIBIDO | ENVIADO | PAQUETES | DESCARTADOS |
|---|---|---|---|---|---|---|
| wlp8s0f4u2 | 14.5 kB/s | 4.2 kB/s | 2.7 GB | 106 MB | 2 669 088 | 32 |
| enp5s0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### wlp8s0f4u2

- Estado: activa
- Tipo: Wi-Fi
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b0
- MTU: 1500
- Driver: rtw88_8821au
- Modelo: TP-Link Archer T2U PLUS [RTL8821AU]
- Puerto USB: bus 5, puerto 2

### enp5s0

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: r8169
- Modelo: Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller
- Ranura PCI: 0000:05:00.0

### Interfaces virtuales

| INTERFAZ | BAJANDO | SUBIENDO | RECIBIDO | ENVIADO | PAQUETES | DESCARTADOS |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 1.5 MB | 1.5 MB | 17 716 | 0 |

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

4 dispositivos USB
4 tarjetas de sonido · 1 cámara · sin Bluetooth

### USB

*DISPOSITIVO · FABRICANTE · QUÉ ES · VELOCIDAD*
- USB Gaming Mouse · Holtek Semiconductor · teclado y ratón · Velocidad completa · 12 Mb/s
- C270 HD WEBCAM · Logitech · video · Alta velocidad · 480 Mb/s
- USB-HID Gaming Keyboard · SEMITEK · teclado · Velocidad completa · 12 Mb/s
- 802.11ac WLAN Adapter · Realtek · propio del fabricante · Alta velocidad · 480 Mb/s

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

### Sonido

| TARJETA | DÓNDE |
|---|---|
| C270 HD WEBCAM | por USB |
| HDMI de la gráfica | en la gráfica |
| HDMI de la gráfica | en la gráfica |
| Placa base · Realtek ALC897 | en la placa |

### Cámaras

| CÁMARA | TIPO |
|---|---|
| C270 HD WEBCAM | conectada |

### Bluetooth

Este equipo no tiene adaptador Bluetooth.

## Sistema

Fedora Linux 44 (KDE Plasma Desktop Edition)
silux-pc · encendido 5 h 29 min
Linux 7.2.15-200.fc44.x86_64 · KDE · wayland

### Sistema operativo

- Distribución: Fedora Linux 44 (KDE Plasma Desktop Edition)
- Versión: 44
- Variante: KDE Plasma Desktop Edition
- Identificador: fedora
- Nombre del equipo: silux-pc
- Paquetes: 2 615 (RPM) · 3 (Flatpak) · 7 (Snap)
- Idioma y región: es_ES.UTF-8

### Kernel y entorno

- Kernel: Linux 7.2.15-200.fc44.x86_64
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Sun Nov 1 16:10:54 UTC 2026 · gcc 16.2.1
- Init: systemd
- Escritorio: KDE Plasma 6.8.2
- Sesión: wayland
- Shell: bash
- Gráficos: Mesa 26.2.6
- Control de acceso: SELinux, aplicando sus reglas
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 5 h 29 min
- Carga media: 2.24 · 1.58 · 1.55 (de 8 hilos)
- Procesos: 404
- Hilos: 1 399
- Archivos abiertos: 23 291
- Servicios con fallos: ninguno
- Errores del kernel: 76 desde el arranque, de 8 tipos

### Errores del kernel desde el arranque

| MENSAJE | VECES |
|---|---|
| amdgpu 0000:01:00.0: [drm] *ERROR* Unsupported screen format RA24 little-endian (0x34324152) | 67 |
| ACPI Error: AE_ALREADY_EXISTS, During name lookup/catalog (20260408/psobject-220) | 2 |
| integrity: Problem loading X.509 certificate -22 | 2 |
| virt/tdx: TDX not supported by the host platform | 1 |
| ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP0.VGA], AE_ALREADY_EXISTS (20260408/dswload2-326) | 1 |
| ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP0.HDAU], AE_ALREADY_EXISTS (20260408/dswload2-326) | 1 |
| amd_pstate: failed to register with return -19 | 1 |
| usb 1-6: 3:3: cannot set freq 24000 to ep 0x82 | 1 |

### Vulnerabilidades del procesador

- Conocidas por este kernel: 19
- No afectan a este procesador: 13
- Mitigadas: 6
- Sin mitigar: ninguna

#### Las que afectan a este procesador, como las describe el kernel

- retbleed: Mitigation: untrained return thunk; SMT enabled with STIBP protection
- spec_rstack_overflow: Mitigation: Safe RET
- spec_store_bypass: Mitigation: Speculative Store Bypass disabled via prctl
- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Retpolines; IBPB: conditional; STIBP: always-on; RSB filling; PBRSB-eIBRS: Not affected; BHI: Not affected
- vmscape: Mitigation: IBPB before exit to userspace

### Intercambio

- zram0 (en memoria): 8.1 MiB de 15.5 GiB · zstd · comprime 6.8 a 1 · prioridad 100

### Arranque

- Gestor de arranque: GRUB 2.12
- Firmware: 55.3 s
- Cargador: 4.6 s
- Kernel: 4.1 s
- Initrd: 6.3 s
- Espacio de usuario: 15.7 s
- Total: 86.0 s
- Línea de arranque: BOOT_IMAGE=(hd0,gpt2)/vmlinuz-7.2.15-200.fc44.x86_64 root=… ro rootflags=subvol=root rhgb quiet lockdown=integrity iommu.passthrough=0 intel_iommu=on sysctl.kernel.kexec_load_disabled=1

## Rendimiento

AMD Ryzen 3 4100 · 4 núcleos / 8 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (8 hilos) · Duración: Estándar (5 min)
5 minutos con los 8 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

### Tus pruebas anteriores

Aún no has hecho ninguna prueba.

### Comparación

- AMD Ryzen 7 5800X3D: 987
- AMD Ryzen 7 5700X: 871
- Intel Core i5-10400: 505
- Intel Core i5-1135G7 · portátil: 281
- Intel Core i5-4590: 206

## Sensores

Solo el valor de ahora: este informe salió de la terminal, que ve una sola muestra, y el mínimo, el máximo y la media serían ese mismo valor. Salen en el informe hecho desde la ventana.

SENSORES · 45 en 6 dispositivos
*Sensor · Actual*
- AMD Ryzen 3 4100
  - Temperaturas
    - Tctl · 42.4 °C
  - Uso
    - Total · 26.3 %
    - CPU 0 · 30.8 %
    - CPU 1 · 33.0 %
    - CPU 2 · 18.8 %
    - CPU 3 · 26.9 %
    - CPU 4 · 20.8 %
    - CPU 5 · 29.4 %
    - CPU 6 · 35.3 %
    - CPU 7 · 17.5 %
  - Relojes
    - CPU 0 · 3792.0 MHz
    - CPU 1 · 3792.6 MHz
    - CPU 2 · 3786.4 MHz
    - CPU 3 · 3792.1 MHz
    - CPU 4 · 3772.0 MHz
    - CPU 5 · 3733.6 MHz
    - CPU 6 · 3791.7 MHz
    - CPU 7 · 3796.8 MHz
- Gigabyte B450M DS3H V2
  - Temperaturas
    - Temperatura 1 · 34.0 °C
    - Temperatura 2 · 47.0 °C
    - Temperatura 3 · 42.0 °C
    - Temperatura 4 · 15.0 °C
    - Temperatura 5 · 44.0 °C
    - Temperatura 6 · 42.0 °C
  - Valores fijos del firmware · 2
    - Temperatura 1 · 16.8 °C (fijo, no es una medida)
    - Temperatura 2 · 16.8 °C (fijo, no es una medida)
- Memoria
  - Uso
    - RAM usada · 36.4 %
    - Intercambio usado · 0.1 %
- AMD Radeon RX 550 / 550 Series
  - Temperaturas
    - Borde · 43.0 °C
  - Ventiladores
    - Ventilador 1 · 1059 RPM
  - Potencias
    - Paquete · 7.9 W
  - Uso
    - Uso del núcleo · 41.0 %
    - Controlador de memoria · 1.0 %
    - Ventilador · 19.2 %
    - Memoria de video · 30.6 %
  - Voltajes
    - Núcleo · 0.925 V
  - Relojes
    - Núcleo · 1183.0 MHz
    - Memoria · 300.0 MHz
  - Ocupación
    - Memoria de video · 627.0 MiB
    - Memoria del sistema (GTT) · 699.0 MiB
- WDC WDS240G2G0C-00AJM0
  - Temperaturas
    - Del disco · 35.9 °C
- Red (wlp8s0f4u2)
  - Tráfico
    - Bajada · 14.5 kB/s
    - Subida · 4.2 kB/s
    - Recibido · 2749.0 MB
    - Enviado · 106.0 MB

Gigabyte: el driver numera las temperaturas sin decir dónde está cada sonda. Depende de cómo montó la placa su fabricante, y ponerles nombre a ojo sería inventarlo.
ACPI: 16.8 °C fijos no es una medida. Es el número que devuelve el firmware por una zona térmica que no conectó a ningún sensor.

> **Falta un driver del kernel**
> Con el driver del chip Super I/O de la placa tendrías ventiladores, voltajes de la placa y temperaturas del chipset.
> sensors-detect dice cuál cargar en esta placa: el que no es puede dar lecturas falsas.
> sudo sensors-detect

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- Super I/O: ventiladores, voltajes de la placa y temperaturas del chipset
  `sudo sensors-detect`

**Datos que faltan:**

- `gpus.apis.failed` (bibliotecas gráficas que no contestaron): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `spd` (este equipo no lo expone): El driver del bus de la placa por el que se leen estos chips (i2c_piix4) está cargado, pero no se ha quedado con su controlador.
- `cpu.clocks.max_hz` (este equipo no lo expone): El driver acpi-cpufreq no publica los estados de turbo, así que no se sabe hasta dónde sube este procesador.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (requiere permisos de administrador): El consumo del procesador se lee con permisos de administrador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
