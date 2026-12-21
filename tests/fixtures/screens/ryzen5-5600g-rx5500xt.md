## Inicio

Gigabyte B550 GAMING X V2
Linux Mint 22.3 · Linux 7.0.0-43-generic · Cinnamon · x11 · encendido 13 min
silux-pc

> **Faltan 3 datos que necesitan permisos de administrador**
> Detalle de los módulos de memoria
> Salud de los discos
> Voltaje del procesador

### Procesador

AMD Ryzen 5 5600G
6 núcleos · 12 hilos · Cezanne
3.8 % 4.44 GHz 42.2 °C

### Gráfica

AMD Radeon RX 5500 XT
GDDR6 · PCIe 3.0 × 8 · 22 unidades de cómputo
0.0 % 33.0 °C 3.0 W
También: AMD Radeon Graphics.

### Memoria

3.0 GiB de 13.5 GiB
22 % ocupada
Aplicaciones 2.7 GiB · Caché 2.5 GiB · Buffers 184.3 MiB · Libre 8.2 GiB

### Almacenamiento

1.2 TB en 3 unidades
3 × SSD
153 GB libres
Ocupado 295 GB · Libre 153 GB · Reservado 32.7 GB · Sin montar 740 GB

### Temperaturas

Procesador 42.2 °C
a 53 °C de su límite (95 °C, según su ficha)

### Red

enp6s0 · 192.168.1.120
Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller · 1 Gb/s · dúplex completo
↓ 0 B/s ↑ 0 B/s

### Placa base

AMD B550
BIOS F13 · 2021-07-08
UEFI (64 bits)

## CPU

AMD Ryzen 5 5600G
6 núcleos · 12 hilos · 1 socket
Cezanne · AM4 · TSMC 7nm FinFET · x86_64
Hace falta elevar permisos
El voltaje del núcleo se lee con permisos de administrador.

> **Este equipo no lo expone**
> El consumo de los núcleos no se enseña en este procesador.
> En AMD ese contador es el de un solo núcleo, el primero, y no la suma de todos. El del paquete sí es el del procesador entero.

- Frecuencia: 4.44 GHz (404 MHz – 4.47 GHz)
- Uso: 4 % (carga 0.78)
- Temperatura: 42.2 °C
- Consumo: 3.9 W

### Núcleos lógicos

- CPU 0: 4.44 GHz · 35.7 %
- CPU 1: en reposo
- CPU 2: en reposo
- CPU 3: en reposo
- CPU 4: en reposo
- CPU 5: en reposo
- CPU 6: en reposo
- CPU 7: en reposo
- CPU 8: en reposo
- CPU 9: en reposo
- CPU 10: en reposo
- CPU 11: en reposo

★ Núcleo 0 y núcleo 1 (CPU 0, CPU 1, CPU 6 y CPU 7, que son sus hilos): los mejores núcleos de este procesador.

### Procesador

- Fabricante: AMD
- Especificación: AMD Ryzen 5 5600G with Radeon Graphics
- Nombre en clave: Cezanne
- Lanzamiento: abril de 2021 · según AMD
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
- Microcódigo: 0xa500012

### Relojes

- Frecuencia: 4.44 GHz
- Multiplicador: × 44.4
- Base: 3.90 GHz × 39.0 · según el firmware (CPPC)
- Mínima: 404 MHz × 4.0
- Máxima (kernel): 4.47 GHz × 44.6
- Máxima (silicio): 4.40 GHz · según AMD
- Bus (BCLK): 100 MHz
- Turbo: activado
- Driver: amd-pstate-epp
- Gobernador: performance
- Preferencia de energía: performance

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

Gigabyte B550 GAMING X V2
Sobremesa
AMD B550 · UEFI (64 bits)
Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

### Placa base

- Fabricante: Gigabyte
- Modelo: B550 GAMING X V2
- Chasis: Sobremesa

El firmware de esta placa no dice su revisión ni el fabricante del chasis. Es una placa suelta: el firmware no describe un equipo de marca.

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: AMI
- Versión: F13
- Fecha: 2021-07-08
- Revisión de la BIOS: 5.17
- Arranque seguro: desactivado
- TPM: no detectado

### Chipset

- Chipset: AMD B550
- Identificación PCI: FCH LPC Bridge
- Puente del host: Renoir/Cezanne Root Complex

### Plataforma

- IOMMU: activa · 12 grupos
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Códec de sonido: Realtek ALC897

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | AMD Radeon RX 5500 XT | PCIe 3.0 × 8 | PCIe 3.0 × 8 | amdgpu |
| Gráfica | AMD Radeon Graphics | en el procesador |  | amdgpu |
| Ethernet | Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| SATA | 500 Series Chipset SATA Controller | en la placa |  | ahci |
| USB | 500 Series Chipset USB 3.1 XHCI Controller | en la placa |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en el procesador |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en el procesador |  | xhci_hcd |
| Sonido | Navi 10 HDMI Audio | en la gráfica |  | snd_hda_intel |
| Sonido | Renoir Radeon High Definition Audio Controller | en el procesador |  | snd_hda_intel |
| Sonido | Family 17h/19h HD Audio Controller | en el procesador |  | snd_hda_intel |

## Memoria

13.5 GiB utilizables · 2 GiB para la gráfica integrada
El detalle por módulo necesita permisos de administrador
El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.
Aplicaciones 2.7 GiB · Caché 2.5 GiB · Buffers 184.3 MiB · Libre 8.2 GiB
Disponible 10.5 GiB · intercambio 0 B de 2.0 GiB

#### Desglose del uso

- Total: 13.5 GiB
- Usada: 3.0 GiB (22 %)
- Disponible: 10.5 GiB
- Aplicaciones: 2.7 GiB
- Caché: 2.5 GiB
- Buffers: 184.3 MiB
- Compartida: 87.2 MiB
- Libre: 8.2 GiB
- Intercambio: 2.0 GiB
- Intercambio usado: 0 B (0 %)

> **Este equipo no lo expone**
> No se puede leer el chip SPD de los módulos.
> El driver i2c_piix4 está cargado, pero no se ha quedado con el bus de los chips SPD.
> El registro del kernel dice por qué: sudo dmesg | grep -i smbus. Si es que el firmware de la placa se reserva el bus, se puede forzar al arrancar (acpi_enforce_resources=lax), pero con riesgo: en algunas placas da lecturas falsas o cuelgues. No compensa solo por este dato.

#### 1 dato de la memoria no se puede leer en este equipo

Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

> **Bibliotecas gráficas que no contestaron**
> Algunas bibliotecas gráficas no contestan: OpenCL.
> Sin OpenCL: no hay ningún driver instalado.

### AMD Radeon RX 5500 XT

PowerColor · Navi 14 · PCIe 3.0 × 8
amdgpu · Mesa 25.2.8 · 8.0 GiB · 22 CU · principal
- Uso: 0 %
- Frecuencia: en reposo (memoria 200 MHz)
- Temperatura: 33.0 °C (punto caliente 33.0 °C)
- Consumo: 3.0 W (de 121 W)

#### Ahora mismo

- Memoria de vídeo: 575.2 MiB de 8.0 GiB · 7 %
- Consumo: 3.0 W de 121 W · 2 %
- Controlador de memoria: 1 %
- Render / 3D: 0 %

Esta gráfica no publica cuánto se usa su motor de vídeo.

#### Tarjeta

- Fabricante: AMD
- Ensamblada por: PowerColor
- Nombre en clave: Navi 14
- Driver: amdgpu
- Versión del driver: Mesa 25.2.8
- Unidades de proceso: 22 unidades de cómputo
- ROPs (unidades de salida de render): 32
- Motores de sombreado: 1
- Unidades de sombreado: 1408
- Unidades de texturas: 88
- Cálculo FP32: — (Los TFLOPS y las tasas de relleno no se calculan: el driver no publica el turbo con el que los da AMD, y su escalón más alto no es ese turbo.)
- Relleno de píxeles: — (Los TFLOPS y las tasas de relleno no se calculan: el driver no publica el turbo con el que los da AMD, y su escalón más alto no es ese turbo.)
- Relleno de texturas: — (Los TFLOPS y las tasas de relleno no se calculan: el driver no publica el turbo con el que los da AMD, y su escalón más alto no es ese turbo.)

Se calculan, no se leen: unidades de sombreado y unidades de texturas.

##### Identificadores

- Identificador: 1002:7340
- Subsistema: 148C:2401
- Ranura PCI: 0000:03:00.0
- Nodo DRM: card1
- BIOS de vídeo: 113-D332
- Versión de la BIOS de vídeo: 017.002.000.000.000000 · 2020-04-08

#### Memoria de vídeo

- Total: 8.0 GiB
- Tipo: GDDR6
- Bus: 128 bits
- Ancho de banda: 224 GB/s
- Tasa de datos: 14.0 Gb/s
- Visible por la CPU: 256 MiB
- Resizable BAR: desactivado: la CPU solo alcanza 256 MiB
- Chips: Micron
- RAM del sistema (GTT): 86.5 MiB de 6.8 GiB

#### Relojes y enlace

- Núcleo: en reposo
- Núcleo (máximo): 1.90 GHz
- Memoria: 200 MHz · 1.6 Gb/s efectivos
- Memoria (máximo): 1750 MHz · 14.0 Gb/s efectivos
- SoC: 506 MHz
- Perfil de rendimiento: auto
- Enlace: PCIe 3.0 × 8
- Enlace (máximo): PCIe 3.0 × 8
- Errores del enlace: ninguno desde el arranque

##### Para expertos

- Escalones del núcleo: 300 · 1900 MHz · en reposo
- Escalones de la memoria: ▸200 · 1000 · 1250 · 1750 MHz
- Infinity Fabric: 304 · ▸506 · 1266 MHz
- SoC: 304 · ▸506 · 1266 MHz
- Pantalla (DCEFCLK): 304 · ▸506 · 1266 MHz
- Perfil de energía: por defecto (BOOTUP_DEFAULT)
- OverDrive: desactivado
- Origen del consumo: lectura suelta
- Contador de energía: la tarjeta lo deja vacío

▸ marca el escalón en uso. Con OverDrive desactivado, el driver no deja cambiar relojes ni voltajes. Se activa con el bit 14 (0x4000) del parámetro del kernel amdgpu.ppfeaturemask, como explica LACT.

#### Consumo y temperaturas

- Temperatura (borde): 33.0 °C
- Estado: no está limitada
- Límite de potencia: 121 W
- Punto caliente: 33.0 °C
- Chips de memoria: — (En esta tarjeta, amdgpu no publica la temperatura de su memoria, la temperatura de sus reguladores de voltaje ni los voltajes del SoC y de la memoria.)
- Regulador gráfico: — (En esta tarjeta, amdgpu no publica la temperatura de su memoria, la temperatura de sus reguladores de voltaje ni los voltajes del SoC y de la memoria.)
- Regulador del SoC: — (En esta tarjeta, amdgpu no publica la temperatura de su memoria, la temperatura de sus reguladores de voltaje ni los voltajes del SoC y de la memoria.)
- Regulador de memoria: — (En esta tarjeta, amdgpu no publica la temperatura de su memoria, la temperatura de sus reguladores de voltaje ni los voltajes del SoC y de la memoria.)
- Ventilador: parado (0 RPM)
- Voltaje: 0.006 V
- Voltaje del SoC: — (En esta tarjeta, amdgpu no publica la temperatura de su memoria, la temperatura de sus reguladores de voltaje ni los voltajes del SoC y de la memoria.)
- Voltaje de memoria: — (En esta tarjeta, amdgpu no publica la temperatura de su memoria, la temperatura de sus reguladores de voltaje ni los voltajes del SoC y de la memoria.)

#### Códecs de vídeo por hardware

| Códec | Decodifica | Codifica | Profundidad | Perfiles |
|---|---|---|---|---|
| HEVC | ✓ | ✓ | 10 bits | Main, Main 10 |
| H.264 | ✓ | ✓ | 8 bits | Constrained Baseline, Main, High |
| VP9 | ✓ | ✗ | 10 bits | Profile 0, Profile 2 |
| MPEG-2 | ✓ | ✗ | 8 bits | Simple, Main |
| VC-1 | ✓ | ✗ | 8 bits | Simple, Main, Advanced |
| JPEG | ✓ | ✗ | 8 bits | Baseline |

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| Vulkan | 1.4.318 | radv (Mesa 25.2.8) | — |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| HDMI-A-1 | HP 23xi | 1920 × 1080 | 60 Hz | 23.0" | — | semana 45 de 2013 |

2 salidas libres: DP-1, DVI-D-1

### AMD Radeon Graphics

Cezanne · en el procesador
amdgpu · Mesa 25.2.8 · 2 GiB · 7 CU · integrada

> **Esta versión no lo conoce todavía**
> Su telemetría viene en una versión (2.2) que Silux aún no lee.
> Faltan por ahí los motivos de recorte, los voltajes y las temperaturas de los reguladores. El formato cambió de posiciones y leerlo con las de la versión anterior daría cifras creíbles y equivocadas, así que se prefiere no enseñarlas. La versión sale en el informe: con un volcado de un equipo como este se puede añadir.

- Uso: 0 % (vídeo 0.0 %)
- Frecuencia: 400 MHz (memoria 1600 MHz)
- Temperatura: 30.0 °C

#### Ahora mismo

- Memoria de vídeo: 31.9 MiB de 2 GiB · 2 %
- Render / 3D: 0 %
- Vídeo (codificar y decodificar): 0 %

#### Tarjeta

- Fabricante: AMD
- Nombre en clave: Cezanne
- Driver: amdgpu
- Versión del driver: Mesa 25.2.8
- Unidades de proceso: 7 unidades de cómputo
- ROPs (unidades de salida de render): 8
- Motores de sombreado: 1
- Unidades de sombreado: 448
- Unidades de texturas: 28
- Cálculo FP32: 1.7 TFLOPS
- Relleno de píxeles: 15.2 Gpíxeles/s
- Relleno de texturas: 53.2 Gtexels/s

Se calculan, no se leen: unidades de sombreado, unidades de texturas, cálculo FP32, relleno de píxeles y relleno de texturas, con el reloj de 1.90 GHz.

##### Identificadores

- Identificador: 1002:1638
- Subsistema: 1458:D000
- Ranura PCI: 0000:07:00.0
- Nodo DRM: card0
- BIOS de vídeo: 113-CEZANNE-018
- Versión de la BIOS de vídeo: 017.010.000.029.000000 · 2021-02-28

#### Memoria de vídeo

Una integrada no tiene Resizable BAR: el procesador ya ve toda su memoria.

- Total: 2 GiB
- Tipo: DDR4
- Bus: 128 bits
- Ancho de banda: 51 GB/s
- Tasa de datos: 3.2 Gb/s
- Visible por la CPU: 2 GiB
- Chips: — (amdgpu no da más datos de su memoria.)
- RAM del sistema (GTT): 16.2 MiB de 6.8 GiB

#### Relojes y enlace

Va dentro del procesador: el enlace PCIe que publica el kernel es interno, no el de una ranura.

- Núcleo: 400 MHz
- Núcleo (máximo): 1.90 GHz
- Memoria: 1600 MHz · 3.2 Gb/s efectivos
- Memoria (máximo): 1600 MHz · 3.2 Gb/s efectivos
- SoC: — (amdgpu no da más relojes.)
- Perfil de rendimiento: auto

##### Para expertos

- Escalones del núcleo: 200 · ▸400 · 1900 MHz
- Escalones de la memoria: ▸1600 MHz
- Infinity Fabric: ▸1600 MHz
- Pantalla (DCEFCLK): ▸400 · 464 · 514 · 576 · 626 · 685 · 757 · 847 MHz
- OverDrive: activado: el driver deja cambiar relojes y voltajes

▸ marca el escalón en uso.

#### Consumo y temperaturas

Los reguladores de voltaje y el ventilador son de una tarjeta aparte: esta se alimenta y se refrigera con el resto del equipo. En una APU, el consumo que da el driver es el del procesador entero y su segunda temperatura es la del SoC: ninguna de las dos es de la gráfica.

- Temperatura (borde): 30.0 °C
- Estado: — (amdgpu no da más sensores.)
- Punto caliente: — (En una APU, el consumo que da el driver es el del procesador entero y su segunda temperatura es la del SoC: ninguna de las dos es de la gráfica.)
- Chips de memoria: — (amdgpu no da más sensores.)
- Voltaje: 1.193 V
- Voltaje del SoC: — (amdgpu no da más sensores.)
- Voltaje de memoria: — (amdgpu no da más sensores.)
- Voltaje del PHY de memoria: — (amdgpu no da más sensores.)

#### Códecs de vídeo por hardware

| Códec | Decodifica | Codifica | Profundidad | Perfiles |
|---|---|---|---|---|
| HEVC | ✓ | ✓ | 10 bits | Main, Main 10 |
| H.264 | ✓ | ✓ | 8 bits | Constrained Baseline, Main, High |
| VP9 | ✓ | ✗ | 10 bits | Profile 0, Profile 2 |
| MPEG-2 | ✓ | ✗ | 8 bits | Simple, Main |
| VC-1 | ✓ | ✗ | 8 bits | Simple, Main, Advanced |
| JPEG | ✓ | ✗ | 8 bits | Baseline |

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| Vulkan | 1.4.318 | radv (Mesa 25.2.8) | — |
| OpenGL | 4.6 | radeonsi (Mesa 25.2.8) | GLSL 4.60 |

#### Monitores y salidas de vídeo

Ningún monitor conectado.
2 salidas libres: HDMI-A-2, HDMI-A-3

## Almacenamiento

1.2 TB en 3 unidades
295 GB ocupados en 2 particiones montadas
3 × SSD
Ocupado 295 GB · Libre 153 GB · Reservado 32.7 GB · Sin montar 740 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante que se lanza solo sabe pedir diagnóstico y leer unas tablas del sistema: no ejecuta órdenes ni escribe nada.

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Unidad Todas las unidades
- Leyendo: 225.3 kB/s (suma de 3 unidades)
- Escribiendo: 5.3 MB/s (suma de 3 unidades)
- Espacio libre: 153 GB (en 2 particiones)
- Más caliente: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Leyendo | Escribiendo |
|---|---|---|---|---|---|---|---|
| sda | TOSHIBA-TR200 | SSD | 480 GB | 295 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 225.3 kB/s | 5.3 MB/s |
| sdb | CT500MX500SSD1 | SSD | 500 GB | — | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |
| sdc | WDC WDS240G2G0A-00JH30 | SSD | 240 GB | — | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | vfat | /boot/efi | 537 MB | 7.4 MB (1 %) | 528 MB |
| sda2 | ext4 | / | 480 GB | 295 GB (61 %) | 152 GB |

### sda · TOSHIBA-TR200

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 295 GB · Libre 153 GB · Reservado 32.7 GB
- Modelo: TOSHIBA-TR200
- Fabricante: Toshiba
- Tipo: SSD
- Conexión: SATA
- Enlace: SATA 6 Gb/s
- Capacidad: 480 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: SBFA15.2
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline
- TRIM: lo admite · fstrim.timer activado

### sdb · CT500MX500SSD1

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
- Modelo: CT500MX500SSD1
- Fabricante: Crucial
- Tipo: SSD
- Conexión: SATA
- Enlace: SATA 6 Gb/s
- Capacidad: 500 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: M3CR023
- Sector lógico: 512 B
- Sector físico: 4096 B
- Planificador: mq-deadline
- TRIM: lo admite · fstrim.timer activado

### sdc · WDC WDS240G2G0A-00JH30

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
- Modelo: WDC WDS240G2G0A-00JH30
- Fabricante: Western Digital
- Tipo: SSD
- Conexión: SATA
- Enlace: SATA 6 Gb/s
- Capacidad: 240 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: UF450000
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline
- TRIM: lo admite · fstrim.timer activado

## Red

enp6s0 · 192.168.1.120
Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller · 1 Gb/s · dúplex completo
puerta 192.168.1.1 · 1 de 1 activa
- Bajando: 0 B/s (ninguno descartado)
- Subiendo: 0 B/s
- Recibido: 143 MB (101 989 paquetes)
- Enviado: 2.2 MB (16 135 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| enp6s0 | 0 B/s | 0 B/s | 143 MB | 2.2 MB | 118 124 | 0 |

### enp6s0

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
- Ranura PCI: 0000:06:00.0

### Interfaces virtuales

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 46.8 kB | 46.8 kB | 900 | 0 |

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

3 dispositivos USB
3 tarjetas de sonido · 0 cámaras · 1 adaptador Bluetooth

### USB

*Dispositivo · Fabricante · Qué es · Velocidad*
- ITE Device · ITE Tech · mando o dispositivo de entrada · 12 Mb/s
- TP-Link UB500 Adapter · TP-Link · inalámbrico · 12 Mb/s
- USB Receiver · Logitech · teclado y ratón · 12 Mb/s

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

### Sonido

| Tarjeta | Dónde |
|---|---|
| HDMI · AMD Radeon RX 5500 XT | en la gráfica |
| HDMI · AMD Radeon Graphics | en el procesador |
| Placa base · Realtek ALC897 | en la placa |

### Cámaras

Este equipo no tiene ninguna cámara.

### Bluetooth

- hci0: TP-Link UB500 Adapter · por USB · apagado

Solo el adaptador. Lo emparejado no se enseña: es de otros.

## Sistema

Linux Mint 22.3
silux-pc · encendido 13 min
Linux 7.0.0-43-generic · Cinnamon · x11

### Sistema operativo

- Distribución: Linux Mint 22.3
- Versión: 22.3
- Identificador: linuxmint
- Nombre del equipo: silux-pc
- Paquetes: 2356 (dpkg) · 35 (Flatpak)
- Idioma y región: es_ES.UTF-8

Esta distribución no declara variante.

### Kernel y entorno

- Kernel: Linux 7.0.0-43-generic
- Arquitectura: x86_64
- Compilación: #43~24.04.1-Ubuntu SMP PREEMPT_DYNAMIC Sat Oct 31 06:52:47 UTC 2 · gcc 13.3.0
- Init: systemd
- Escritorio: Cinnamon 6.6.9
- Sesión: x11
- Shell: bash
- Gráficos: Mesa 25.2.8
- Control de acceso: AppArmor
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 13 min
- Carga media: 0.78 · 0.55 · 0.39 (de 12 hilos)
- Procesos: 359
- Hilos: 1104
- Archivos abiertos: 9741
- Servicios con fallos: casper-md5check.service
- Errores del kernel: ninguno desde el arranque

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

- /swapfile (archivo): 0 B de 2.0 GiB · prioridad -1

### Arranque

- Gestor de arranque: GRUB 2.12
- Firmware: 6.9 s
- Cargador: 6.9 s
- Kernel: 6.9 s
- Espacio de usuario: 13.2 s
- Total: 33.9 s
- Línea de arranque: BOOT_IMAGE=/boot/vmlinuz-7.0.0-43-generic root=… ro quiet splash

## Rendimiento

AMD Ryzen 5 5600G · 6 núcleos / 12 hilos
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

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Sensores: 66 en 6 dispositivos
*Sensor · Actual*
- AMD Ryzen 5 5600G
  - Temperaturas
    - Tctl · 42.2 °C
  - Potencias
    - Paquete (RAPL) · 3.9 W
  - Uso · 13
    - Total · 3.8 %
    - CPU 0 · 35.7 %
    - CPU 1 · 7.0 %
    - CPU 2 · 1.0 %
    - CPU 3 · 0.0 %
    - CPU 4 · 0.0 %
    - CPU 5 · 0.0 %
    - CPU 6 · 0.0 %
    - CPU 7 · 0.0 %
    - CPU 8 · 0.0 %
    - CPU 9 · 0.0 %
    - CPU 10 · 0.0 %
    - CPU 11 · 0.0 %
  - Relojes
    - CPU 0 · 4442 MHz
    - CPU 1 · en reposo
    - CPU 2 · en reposo
    - CPU 3 · en reposo
    - CPU 4 · en reposo
    - CPU 5 · en reposo
    - CPU 6 · en reposo
    - CPU 7 · en reposo
    - CPU 8 · en reposo
    - CPU 9 · en reposo
    - CPU 10 · en reposo
    - CPU 11 · en reposo
- Gigabyte B550 GAMING X V2
  - Temperaturas
    - Temperatura 1 · 29.0 °C
    - Temperatura 2 · 25.0 °C
    - Temperatura 3 · 42.0 °C
    - Temperatura 4 · 28.0 °C
    - Temperatura 5 · 31.0 °C
    - Temperatura 6 · 30.0 °C
  - Valores fijos del firmware · 1
    - Temperatura 1 · 16.8 °C (fijo, no es una medida)
- Memoria
  - Uso
    - RAM usada · 22.4 %
    - Intercambio usado · 0.0 %
- AMD Radeon Graphics
  - Temperaturas
    - Borde · 30.0 °C
  - Potencias
    - Paquete (PPT) · 4.0 W
  - Uso
    - Uso del núcleo · 0.0 %
    - Uso del motor de vídeo · 0.0 %
    - Memoria de vídeo · 1.6 %
  - Voltajes
    - Núcleo · 1.193 V
    - Northbridge · 0.999 V
  - Relojes
    - Núcleo · 400 MHz
  - Ocupación
    - Memoria de vídeo · 32.0 MiB
    - RAM del sistema (GTT) · 16.0 MiB
- AMD Radeon RX 5500 XT
  - Temperaturas
    - Borde · 33.0 °C
    - Punto caliente · 33.0 °C
    - Memoria · 0.0 °C (fijo, no es una medida)
  - Ventiladores
    - Ventilador 1 · 0 RPM
  - Potencias
    - Paquete · 3.0 W
  - Uso
    - Uso del núcleo · 0.0 %
    - Controlador de memoria · 1.0 %
    - Ventilador · 0.0 %
    - Memoria de vídeo · 7.0 %
  - Voltajes
    - Núcleo · 0.006 V
  - Relojes
    - Núcleo · en reposo
    - Memoria · 200 MHz
    - Memoria (media) · 198 MHz
    - SoC · 506 MHz
  - Ocupación
    - Memoria de vídeo · 575.0 MiB
    - RAM del sistema (GTT) · 86.0 MiB
- Red (enp6s0)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 143.0 MB
    - Enviado · 2.0 MB

Gigabyte: el driver numera las temperaturas sin decir dónde está cada sonda. Depende de cómo montó la placa su fabricante, y ponerles nombre a ojo sería inventarlo.
ACPI: 16.8 °C fijos no es una medida. Es el número que devuelve el firmware por una zona térmica que no conectó a ningún sensor.
amdgpu: un 0.0 °C que no se mueve no es una lectura, sino lo que da el chip en una entrada sin nada conectado.

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- Super I/O: ventiladores, voltajes de la placa y temperaturas del chipset
  `sudo sensors-detect`
- `drivetemp`: la temperatura de los discos SATA
  `sudo modprobe drivetemp`

**Datos que faltan:**

- `gpus.apis.failed` (bibliotecas gráficas que no contestaron): Algunas bibliotecas gráficas no contestan: OpenCL. (opencl=platforms)
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `spd` (este equipo no lo expone): El driver i2c_piix4 está cargado, pero no se ha quedado con el bus de los chips SPD.
- `gpus.0.metrics` (esta versión no lo conoce todavía): Su telemetría viene en una versión (2.2) que Silux aún no lee.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power.core_w` (este equipo no lo expone): El consumo de los núcleos no se enseña en este procesador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
