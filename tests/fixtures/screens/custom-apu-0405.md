## Inicio

Valve Aerith
CachyOS · Linux 7.3.3-1-cachyos-deckify · KDE · wayland · encendido 5 min
silux-pc

> **Faltan 4 datos que necesitan permisos de administrador**
> Detalle de los módulos de memoria
> Salud de los discos
> Consumo del procesador
> Voltaje del procesador

### Procesador

AMD Custom APU 0405
4 núcleos · 8 hilos · Van Gogh
4.3 % 2.49 GHz 60.0 °C

### Gráfica

AMD Custom GPU 0405
integrada · LPDDR5 · 8 unidades de cómputo
0.0 % 45.0 °C

### Memoria

4.3 GiB de 14.5 GiB
30 % ocupada
Aplicaciones 4.0 GiB · Caché 6.8 GiB · Buffers 14.8 MiB · Libre 3.7 GiB

### Almacenamiento

1.3 TB en 2 unidades
1 × NVMe · 1 × SSD
1.1 TB libres
Ocupado 144 GB · Libre 1.1 TB

### Temperaturas

Disco 40.9 °C
a 49 °C de su límite (90 °C, aviso)
Ventilador a 2382 RPM

### Red

wlan0 · 192.168.1.120
Realtek RTL8822CE 802.11ac PCIe Wireless Network Adapter
↓ 1.0 kB/s ↑ 486 B/s

### Placa base

Portátil
BIOS F7A0133 · 2024-08-05
UEFI (64 bits) · TPM 2.0

## CPU

AMD Custom APU 0405
4 núcleos · 8 hilos · 1 socket
Van Gogh · BGA (soldado) · TSMC N7FF · x86_64
Hace falta elevar permisos
Faltan 2 datos que necesitan permisos de administrador
El consumo del procesador se lee con permisos de administrador.
El voltaje del núcleo se lee con permisos de administrador.
- Frecuencia: 2.49 GHz (412 MHz – 3.50 GHz)
- Uso: 4 % (carga 1.37)
- Temperatura: 60.0 °C
- Consumo: (necesita permisos)

### Núcleos lógicos

- CPU 0: 2.82 GHz · 1.0 %
- CPU 1: 1.70 GHz · 0.0 %
- CPU 2: 3.50 GHz · 25.3 %
- CPU 3: 1.70 GHz · 0.0 %
- CPU 4: 1.70 GHz · 2.1 %
- CPU 5: 2.80 GHz · 0.0 %
- CPU 6: 2.80 GHz · 4.1 %
- CPU 7: 2.88 GHz · 0.0 %

### Procesador

- Fabricante: AMD
- Especificación: AMD Custom APU 0405
- Nombre en clave: Van Gogh
- Tecnología: TSMC N7FF
- Encapsulado: BGA (soldado)
- Arquitectura: x86_64
- Núcleos: 4
- Hilos: 8 (SMT activo)
- Virtualización: AMD-V (soportada)
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 23 (0x17)
- Modelo: 144 (0x90)
- Stepping: 2
- Firma CPUID: 0x00890F02
- Microcódigo: 0x8900203

### Relojes

- Frecuencia: 2.49 GHz
- Multiplicador: × 24.9
- Base: 2.80 GHz × 28.0 · según el firmware (CPPC)
- Mínima: 412 MHz × 4.1
- Máxima (kernel): 3.50 GHz × 35.0
- Máxima (silicio): 3.50 GHz × 35.0
- Bus (BCLK): 100 MHz
- Turbo: activado
- Driver: amd-pstate-epp
- Gobernador: performance
- Preferencia de energía: performance

### Jerarquía de caché

- L1 datos: 4 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 4 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L2: 4 × 512 KiB, 8 vías línea 64 B · 2 hilos
- L3: 4 MiB, 16 vías línea 64 B · 8 hilos

### Juego de instrucciones

SMT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · SSE4A · AVX · AVX2 · FMA3 · AES-NI · SHA · CLMUL · BMI1 · BMI2 · ADX · RDRAND · RDSEED · AMD-V
55 banderas detectadas por CPUID · 34 no destacadas

## Cachés

6.2 MiB de caché en total
4 cachés distintas sobre 4 núcleos y 8 hilos
L1 datos 128 KiB · L1 instr. 128 KiB · L2 2 MiB · L3 4 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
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

Valve Aerith
Portátil
UEFI (64 bits) · TPM 2.0
Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

### Placa base

- Fabricante: Valve
- Modelo: Jupiter
- Chasis: Portátil
- Fabricante del chasis: Valve

El firmware de esta placa no dice su revisión.

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: Valve
- Versión: F7A0133
- Fecha: 2024-08-05
- Revisión de la BIOS: 1.33
- Arranque seguro: desactivado
- TPM: TPM 2.0

### Chipset

- Identificación PCI: FCH LPC Bridge
- Puente del host: VanGogh Root Complex

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

### Equipo

- Fabricante: Valve
- Modelo: Jupiter
- Versión: 1
- Familia: Aerith

### Plataforma

- IOMMU: sin activar
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Above 4G Decoding: activo · 2 dispositivos lo usan

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | AMD Custom GPU 0405 | en el procesador |  | amdgpu |
| NVMe | NX-1TB 2230 | PCIe 3.0 × 4 | PCIe 3.0 × 4 | nvme |
| Wi-Fi | Realtek RTL8822CE 802.11ac PCIe Wireless Network Adapter | PCIe 1.0 × 1 | PCIe 1.0 × 1 | rtw88_8822ce |
| USB | VanGogh USB2 | en el procesador |  | xhci_hcd |
| USB | VanGogh USB1 | en el procesador |  | xhci_hcd |
| Sonido | Radeon High Definition Audio Controller | en el procesador |  | snd_hda_intel |

## Memoria

14.5 GiB utilizables · 1 GiB para la gráfica integrada
El detalle por módulo necesita permisos de administrador
El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.
Aplicaciones 4.0 GiB · Caché 6.8 GiB · Buffers 14.8 MiB · Libre 3.7 GiB
Disponible 10.1 GiB · intercambio 724 KiB de 14.5 GiB

#### Desglose del uso

- Total: 14.5 GiB
- Usada: 4.3 GiB (30 %)
- Disponible: 10.1 GiB
- Aplicaciones: 4.0 GiB
- Caché: 6.8 GiB
- Buffers: 14.8 MiB
- Compartida: 345.4 MiB
- Libre: 3.7 GiB
- Intercambio: 14.5 GiB
- Intercambio usado: 724 KiB (0 %)

> **Este equipo no lo expone**
> No se puede leer el chip SPD de los módulos.
> El driver spd5118 no se ha quedado con lo que contesta: puede no ser un chip SPD.

#### 1 dato de la memoria no se puede leer en este equipo

Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### AMD Custom GPU 0405

VanGogh · en el procesador
amdgpu · Mesa 26.2.6 · 1 GiB · 8 CU · integrada · principal

> **Esta versión no lo conoce todavía**
> Su telemetría viene en una versión (2.4) que Silux aún no lee.
> Faltan por ahí los motivos de recorte, los voltajes y las temperaturas de los reguladores. El formato cambió de posiciones y leerlo con las de la versión anterior daría cifras creíbles y equivocadas, así que se prefiere no enseñarlas. La versión sale en el informe: con un volcado de un equipo como este se puede añadir.

- Uso: 0 % (vídeo 0.0 %)
- Frecuencia: 200 MHz (memoria 687 MHz)
- Temperatura: 45.0 °C

#### Ahora mismo

- Memoria de vídeo: 769.1 MiB de 1 GiB · 75 %
- Render / 3D: 0 %
- Vídeo (codificar y decodificar): 0 %

#### Tarjeta

- Fabricante: AMD
- Nombre en clave: VanGogh
- Driver: amdgpu
- Versión del driver: Mesa 26.2.6
- Unidades de proceso: 8 unidades de cómputo
- ROPs (unidades de salida de render): 16
- Motores de sombreado: 1
- Unidades de sombreado: 512
- Unidades de texturas: 32
- Cálculo FP32: 1.6 TFLOPS
- Relleno de píxeles: 25.6 Gpíxeles/s
- Relleno de texturas: 51.2 Gtexels/s

Se calculan, no se leen: unidades de sombreado, unidades de texturas, cálculo FP32, relleno de píxeles y relleno de texturas, con el reloj de 1.60 GHz.

##### Identificadores

- Identificador: 1002:163F
- Subsistema: 1002:0123
- Ranura PCI: 0000:04:00.0
- Nodo DRM: card1
- BIOS de vídeo: 113-AMDAerithJ-005
- Versión de la BIOS de vídeo: 020.010.000.004.000000 · 2023-02-08

#### Memoria de vídeo

Una integrada no tiene Resizable BAR: el procesador ya ve toda su memoria.

- Total: 1 GiB
- Tipo: LPDDR5
- Bus: 128 bits
- Ancho de banda: — (amdgpu no da más datos de su memoria.)
- Tasa de datos: — (amdgpu no da más datos de su memoria.)
- Visible por la CPU: 1 GiB
- Chips: — (amdgpu no da más datos de su memoria.)
- RAM del sistema (GTT): 236.8 MiB de 7.2 GiB

#### Relojes y enlace

Va dentro del procesador: el enlace PCIe que publica el kernel es interno, no el de una ranura.

- Núcleo: 200 MHz
- Núcleo (máximo): 1.60 GHz
- Memoria: 687 MHz
- Memoria (máximo): 687 MHz
- SoC: — (amdgpu no da más relojes.)
- Perfil de rendimiento: auto

##### Para expertos

- Escalones del núcleo: ▸200 · 1100 · 1600 MHz
- Escalones de la memoria: 400 · 600 · ▸687 · 687 MHz
- Infinity Fabric: 400 · 600 · 687 · ▸800 MHz
- SoC: ▸400 · 600 · 800 · 1000 MHz
- Vídeo (VCLK): ▸600 · 705 · 800 · 1000 MHz
- Vídeo (DCLK): ▸400 · 600 · 666 · 800 MHz
- OverDrive: activado: el driver deja cambiar relojes y voltajes
- Valores de OverDrive: núcleo 200–1600 MHz

▸ marca el escalón en uso.

#### Consumo y temperaturas

Los reguladores de voltaje y el ventilador son de una tarjeta aparte: esta se alimenta y se refrigera con el resto del equipo. En una APU, el consumo que da el driver es el del procesador entero y su segunda temperatura es la del SoC: ninguna de las dos es de la gráfica.

- Temperatura (borde): 45.0 °C
- Estado: — (amdgpu no da más sensores.)
- Límite de potencia: de fábrica 15 W
- Punto caliente: — (En una APU, el consumo que da el driver es el del procesador entero y su segunda temperatura es la del SoC: ninguna de las dos es de la gráfica.)
- Chips de memoria: — (amdgpu no da más sensores.)
- Voltaje: 0.015 V
- Voltaje del SoC: — (amdgpu no da más sensores.)
- Voltaje de memoria: — (amdgpu no da más sensores.)
- Voltaje del PHY de memoria: — (amdgpu no da más sensores.)

#### Códecs de vídeo por hardware

| Códec | Decodifica | Codifica | Profundidad | Perfiles |
|---|---|---|---|---|
| AV1 | ✓ | ✗ | 10 bits | Profile 0 |
| HEVC | ✓ | ✓ | 10 bits | Main, Main 10 |
| H.264 | ✓ | ✓ | 8 bits | Constrained Baseline, Main, High |
| VP9 | ✓ | ✗ | 10 bits | Profile 0, Profile 2 |
| MPEG-2 | ✓ | ✗ | 8 bits | Simple, Main |
| VC-1 | ✓ | ✗ | 8 bits | Simple, Main, Advanced |
| JPEG | ✓ | ✗ | 8 bits | Baseline |

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| Vulkan | 1.4.354 | radv (Mesa 26.2.6) | — |
| OpenGL | 4.6 | radeonsi (Mesa 26.2.6) | GLSL 4.60 |
| OpenCL | 3.1 | rusticl (Mesa 26.2.6) | 8 unidades de cómputo de OpenCL |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| eDP-1 | Valve ANX7530 U | 800 × 1280 | 60 Hz | ≈ 7" | — | semana 30 de 2018 |

1 salida libre: DP-1

## Almacenamiento

1.3 TB en 2 unidades
144 GB ocupados en 3 particiones montadas
1 × NVMe · 1 × SSD
Ocupado 144 GB · Libre 1.1 TB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante que se lanza solo sabe pedir diagnóstico y leer unas tablas del sistema: no ejecuta órdenes ni escribe nada.
Unidad Todas las unidades
- Leyendo: 0 B/s (suma de 2 unidades)
- Escribiendo: 0 B/s (suma de 2 unidades)
- Espacio libre: 1.1 TB (en 3 particiones)
- Más caliente: 40.9 °C (nvme0n1)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Leyendo | Escribiendo |
|---|---|---|---|---|---|---|---|
| nvme0n1 | NX-1TB 2230 | NVMe | 1.0 TB | 88.0 GB | 40.9 °C | 0 B/s | 0 B/s |
| mmcblk0 | — | SSD | 256 GB | 56.4 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| nvme0n1p1 | vfat | /boot | 4.3 GB | 232 MB (5 %) | 4.1 GB |
| nvme0n1p2 | btrfs | / | 1.0 TB | 87.8 GB (9 %) | 931 GB |
| mmcblk0p1 | ext4 | /media/unidad1 | 256 GB | 56.4 GB (22 %) | 195 GB |

### nvme0n1 · NX-1TB 2230

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 88.0 GB · Libre 935 GB
- Modelo: NX-1TB 2230
- Fabricante: — (El disco no dice su fabricante, ni en su modelo ni en lo que publica el kernel.)
- Tipo: NVMe
- Conexión: NVMe
- Enlace: PCIe 3.0 × 4
- Capacidad: 1.0 TB
- Temperatura: 40.9 °C
- Límites: aviso 90 °C · crítica 95 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: SN11795
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: kyber
- TRIM: lo admite · montado con discard · fstrim.timer activado

### mmcblk0

Un eMMC o una tarjeta SD no guarda un diagnóstico SMART: no tiene temperatura, horas ni lo escrito que leer, tampoco con permisos.

● Sin datos
Un eMMC o una tarjeta SD no guarda un diagnóstico SMART: no hay nada que leer, tampoco con permisos.
Ocupado 56.4 GB · Libre 195 GB · Reservado 5.2 GB
- Modelo: —
- Fabricante: — (El disco no dice su fabricante, ni en su modelo ni en lo que publica el kernel.)
- Tipo: SSD
- Conexión: MMC
- Capacidad: 256 GB

#### Firmware y sectores

- Firmware: —
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline
- TRIM: lo admite · fstrim.timer activado

## Red

wlan0 · 192.168.1.120
Realtek RTL8822CE 802.11ac PCIe Wireless Network Adapter
puerta 192.168.1.1 · 1 de 1 activa
- Bajando: 1.0 kB/s (ninguno descartado)
- Subiendo: 486 B/s
- Recibido: 1.1 GB (752 204 paquetes)
- Enviado: 14.4 MB (64 574 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| wlan0 | 1.0 kB/s | 486 B/s | 1.1 GB | 14.4 MB | 816 778 | 0 |

### wlan0

- Estado: activa
- Tipo: Wi-Fi
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b1
- MTU: 1500
- Driver: rtw88_8822ce
- Modelo: Realtek RTL8822CE 802.11ac PCIe Wireless Network Adapter
- Ranura PCI: 0000:03:00.0

### Interfaces virtuales

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| vmnet1 | 0 B/s | 0 B/s | 0 B | 0 B | 259 | 0 |
| vmnet8 | 0 B/s | 0 B/s | 0 B | 0 B | 253 | 0 |
| lo | 0 B/s | 0 B/s | 6.3 MB | 6.3 MB | 17 230 | 0 |

### vmnet1

- Estado: activa
- Tipo: Virtual
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500

No tiene driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

### vmnet8

- Estado: activa
- Tipo: Virtual
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b0
- MTU: 1500

No tiene driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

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

2 dispositivos USB
2 tarjetas de sonido · 0 cámaras · 1 adaptador Bluetooth

### USB

*Dispositivo · Fabricante · Qué es · Velocidad*
- Steam Controller · Valve Software · teclado y ratón · 12 Mb/s
- Bluetooth Radio · Realtek · inalámbrico · 12 Mb/s

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

### Sonido

| Tarjeta | Dónde |
|---|---|
| HDMI · AMD Custom GPU 0405 | en el procesador |
| acp5x | en la placa |

### Cámaras

Este equipo no tiene ninguna cámara.

### Bluetooth

- hci0: Bluetooth Radio · por USB · encendido

Solo el adaptador. Lo emparejado no se enseña: es de otros.

## Batería

HF8095
Cargando
40.6 Wh
- Salud: 100 % (40.5 Wh de 40.6 Wh originales)
- Carga: 5 % (2.0 Wh)
- Potencia: 20 W (Cargando)
- Para llenarse: 1 h 53 min (a 20.4 W de ahora)

### La celda

- Modelo: HF8095
- Tecnología: —
- Voltaje: 7.91 V
- Voltaje nominal: 7.80 V
- Capacidad: 40.5 Wh
- Capacidad de diseño: 40.6 Wh

El firmware no da el fabricante de la celda.

## Sistema

CachyOS
silux-pc · encendido 5 min
Linux 7.3.3-1-cachyos-deckify · KDE · wayland

### Sistema operativo

- Distribución: CachyOS
- Identificador: cachyos
- Nombre del equipo: silux-pc
- Paquetes: 1479 (pacman) · 10 (Flatpak)
- Idioma y región: es_ES.UTF-8

Esta distribución no declara versión ni variante.

### Kernel y entorno

- Kernel: Linux 7.3.3-1-cachyos-deckify
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Sat, 07 Nov 2026 09:51:11 +0000 · gcc 16.2.1
- Init: systemd
- Escritorio: KDE Plasma 6.8.2
- Sesión: wayland
- Shell: fish
- Gráficos: Mesa 26.2.6
- Control de acceso: ninguno
- Kernel contaminado: un módulo de fuera del kernel (vmmon, vmnet) · un módulo sin firmar (vmmon, vmnet)

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 5 min
- Carga media: 1.37 · 1.46 · 0.74 (de 8 hilos)
- Procesos: 375
- Hilos: 1403
- Archivos abiertos: 13 323
- Servicios con fallos: ninguno
- Errores del kernel: 7 desde el arranque, de 5 tipos

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| spi_master spi0: failed to transfer one message from queue | 3 |
| virt/tdx: TDX not supported by the host platform | 1 |
| i2c_designware AMDI0010:00: i2c_dw_handle_tx_abort: lost arbitration | 1 |
| opt3001 i2c-PRP0001:00: error -EREMOTEIO: failed to read register 7e | 1 |
| opt3001 i2c-PRP0001:00: probe with driver opt3001 failed with error -121 | 1 |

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

- zram0 (en memoria): 724 KiB de 14.5 GiB · zstd · comprime 4.7 a 1 · prioridad 100

### Arranque

- Gestor de arranque: Limine 12.9.6
- Entrada elegida: CachyOS.linux-cachyos-deckify
- Firmware: 3.9 s
- Cargador: 5.7 s
- Kernel: 0.7 s
- Initrd: 5.9 s
- Espacio de usuario: 49.7 s
- Total: 65.9 s
- Línea de arranque: quiet nowatchdog splash rw rootflags=subvol=/@ root=…

## Rendimiento

AMD Custom APU 0405 · 4 núcleos / 8 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (8 hilos) · Duración: Estándar (5 min)
5 minutos con los 8 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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

Sensores: 48 en 10 dispositivos
*Sensor · Actual*
- AMD Custom APU 0405
  - Temperaturas
    - Tctl · 60.0 °C
  - Uso
    - Total · 4.3 %
    - CPU 0 · 1.0 %
    - CPU 1 · 0.0 %
    - CPU 2 · 25.3 %
    - CPU 3 · 0.0 %
    - CPU 4 · 2.1 %
    - CPU 5 · 0.0 %
    - CPU 6 · 4.1 %
    - CPU 7 · 0.0 %
  - Relojes
    - CPU 0 · 2820 MHz
    - CPU 1 · 1703 MHz
    - CPU 2 · 3500 MHz
    - CPU 3 · 1703 MHz
    - CPU 4 · 1703 MHz
    - CPU 5 · 2800 MHz
    - CPU 6 · 2796 MHz
    - CPU 7 · 2877 MHz
- EC de la Steam Deck
  - Temperaturas
    - Batería · 28.0 °C
  - Ventiladores
    - Ventilador · 2382 RPM
  - Voltajes
    - Voltaje acordado · 15.000 V
  - Corrientes
    - Corriente acordada · 3.00 A
- Valve Aerith
  - Temperaturas
    - Temperatura 1 · 60.0 °C
- Memoria
  - Uso
    - RAM usada · 30.0 %
    - Intercambio usado · 0.0 %
- AMD Custom GPU 0405
  - Temperaturas
    - Borde · 45.0 °C
  - Potencias
    - slowPPT · 2.1 W
  - Uso
    - Uso del núcleo · 0.0 %
    - Uso del motor de vídeo · 0.0 %
    - Memoria de vídeo · 75.1 %
  - Voltajes
    - Núcleo · 0.015 V
    - Northbridge · 0.655 V
  - Relojes
    - Núcleo · 200 MHz
  - Ocupación
    - Memoria de vídeo · 769.0 MiB
    - RAM del sistema (GTT) · 237.0 MiB
- NX-1TB 2230
  - Temperaturas
    - Del disco · 40.9 °C
    - Sensor 1 · 40.9 °C
    - Sensor 2 · 48.9 °C
- Red (vmnet1)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
- Red (vmnet8)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
- Red (wlan0)
  - Tráfico
    - Bajada · 1.0 kB/s
    - Subida · 0.5 kB/s
    - Recibido · 1085.0 MB
    - Enviado · 14.0 MB
- Batería
  - Voltajes
    - Voltaje · 7.911 V
  - Corrientes
    - Corriente · 2.58 A

## Diagnóstico

**Datos que faltan:**

- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `spd` (este equipo no lo expone): El driver spd5118 no se ha quedado con lo que contesta: puede no ser un chip SPD.
- `gpus.0.metrics` (esta versión no lo conoce todavía): Su telemetría viene en una versión (2.4) que Silux aún no lee.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (requiere permisos de administrador): El consumo del procesador se lee con permisos de administrador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
