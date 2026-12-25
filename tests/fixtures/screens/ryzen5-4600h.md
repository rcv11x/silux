## Inicio

HP Pavilion Gaming Laptop 15-ec1xxx
- Procesador: AMD Ryzen 5 4600H · 6 núcleos · 12 hilos
- Gráfica: NVIDIA GeForce GTX 1650 · Radeon Vega Series / Radeon Vega Mobile Series (integrada)
- Memoria: 15.0 GiB
- Sistema: silux-pc · CachyOS · Linux 7.3.5 · KDE Plasma · encendido 4 min

⚠ 1 servicio con fallos

> **Faltan 5 datos que necesitan permisos de administrador**
> Reloj base del procesador
> Detalle de los módulos de memoria
> Salud de los discos
> Consumo del procesador
> Voltaje del procesador

### Procesador

3.9 % 2.23 GHz 42.4 °C

### Gráfica

3 % 31.0 °C 14 W
NVIDIA GeForce GTX 1650

### Memoria

5.4 GiB de 15.0 GiB
36 % ocupada
Aplicaciones 5.3 GiB · Caché 2.3 GiB · Buffers 2.4 MiB · Libre 7.3 GiB
Intercambio: 0 B de 15.0 GiB

### Almacenamiento

lectura 0 B/s escritura 0 B/s
Ninguna partición montada · 1.2 TB en 2 unidades
Disco 25.9 °C

### Red

↓ 220 B/s ↑ 0 B/s
enp5s0f4u1 · 192.168.1.120

## CPU

AMD Ryzen 5 4600H
6 núcleos · 12 hilos · FP6
Hace falta elevar permisos
Faltan 3 datos que necesitan permisos de administrador
El reloj base lo dice el propio procesador, y leerlo pide permisos.
El consumo del procesador se lee con permisos de administrador.
El voltaje del núcleo se lee con permisos de administrador.

### 1 dato de este procesador no se puede leer en este equipo

* Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).

- Frecuencia: 2.23 GHz (1.40 GHz – 4.00 GHz)
- Uso: 3.9 % (carga 0.78)
- Temperatura: 42.4 °C
- Consumo: (necesita permisos)

### Núcleos lógicos

- CPU 0: 1.40 GHz · 0.0 %
- CPU 1: 1.56 GHz · 8.2 %
- CPU 2: 1.40 GHz · 2.0 %
- CPU 3: 2.84 GHz · 1.1 %
- CPU 4: 3.99 GHz · 1.0 %
- CPU 5: 3.00 GHz · 1.0 %
- CPU 6: 1.40 GHz · 0.0 %
- CPU 7: 3.98 GHz · 25.0 %
- CPU 8: 3.00 GHz · 9.9 %
- CPU 9: 1.40 GHz · 0.0 %
- CPU 10: 1.40 GHz · 0.0 %
- CPU 11: 1.40 GHz · 0.0 %

### Procesador

- Fabricante: AMD
- Especificación: AMD Ryzen 5 4600H with Radeon Graphics
- Nombre en clave: Ryzen 5 (Renoir)
- Lanzamiento: enero de 2020 · según AMD
- Tecnología: TSMC N7FF
- Encapsulado: FP6 (BGA-1140)
- Arquitectura: x86_64
- Nivel de x86-64: x86-64-v3
- Núcleos: 6
- Hilos: 12 (SMT activo)
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 23 (0x17)
- Modelo: 96 (0x60)
- Stepping: 1
- Firma CPUID: 0x00860F01
- Microcódigo: 0x860010d
- Direcciones físicas: 48 bits (256 TiB)

### Relojes

- Frecuencia: 2.23 GHz
- Base: (necesita permisos)
- Mínima: 1.40 GHz
- Máxima (kernel): 4.00 GHz
- Máxima (silicio): 4.00 GHz · según AMD
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)
- Turbo: activado
- Driver: acpi-cpufreq
- Gobernador: schedutil

acpi-cpufreq no ofrece preferencia de energía: la dan intel_pstate en modo activo con HWP y amd-pstate en modo activo.

### Jerarquía de caché

- L1 datos: 6 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 6 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L2: 6 × 512 KiB, 8 vías línea 64 B · 2 hilos
- L3: 2 × 4 MiB, 16 vías línea 64 B · 6 hilos

### Juego de instrucciones

SMT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · SSE4A · AVX · AVX2 · FMA3 · AES-NI · SHA · CLMUL · BMI1 · BMI2 · ADX · RDRAND · RDSEED · AMD-V
55 banderas detectadas por CPUID · 34 no destacadas

## Cachés

11.4 MiB de caché en total
4 cachés distintas sobre 6 núcleos y 12 hilos
L1 datos 192 KiB · L1 instr. 192 KiB · L2 3 MiB · L3 8 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 6 | 192 KiB | 8 | 64 B | 64 | 2 hilos |
| L1 instr. | 32 KiB | 6 | 192 KiB | 8 | 64 B | 64 | 2 hilos |
| L2 | 512 KiB | 6 | 3 MiB | 8 | 64 B | 1024 | 2 hilos |
| L3 | 4 MiB | 2 | 8 MiB | 16 | 64 B | 4096 | 6 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

HP Pavilion Gaming Laptop 15-ec1xxx
Portátil
Con permisos sale el nombre de cada ranura, si el firmware lo dice.

### Placa base

- Fabricante: HP
- Modelo: 87B1
- Revisión: 31.25
- Chasis: Portátil
- Fabricante del chasis: HP

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: AMI
- Versión: F.35
- Fecha: 2024-12-16
- Revisión de la BIOS: 15.35
- Arranque seguro: desactivado
- TPM: TPM 2.0

### Chipset

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

- Identificación PCI: FCH LPC Bridge
- Puente del host: Renoir/Cezanne Root Complex

### Equipo

- Fabricante: HP
- Modelo: HP Pavilion Gaming Laptop 15-ec1xxx
- Familia: 103C_5335KV HP Pavilion
- SKU: 13D03EA#ABE

### Plataforma

- IOMMU: activa (13 grupos)
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Códec de sonido: Realtek ALC285

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | NVIDIA GeForce GTX 1650 | PCIe 1.0 × 8 | PCIe 3.0 × 16 | nvidia |
| Gráfica | Radeon Vega Series / Radeon Vega Mobile Series | en el procesador |  | amdgpu |
| NVMe | WD_BLACK SN7100 1TB | PCIe 3.0 × 4 | PCIe 4.0 × 4 | nvme |
| Ethernet | Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| Wi-Fi | Realtek RTL8822CE 802.11ac PCIe Wireless Network Adapter | PCIe 1.0 × 1 | PCIe 1.0 × 1 | rtw88_8822ce |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| USB | Renoir/Cezanne USB 3.1 | en el procesador |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en el procesador |  | xhci_hcd |
| Sonido | NVIDIA, audio HD (10de:10fa) | en la gráfica |  | snd_hda_intel |
| Sonido | Ryzen HD Audio Controller | en el procesador |  | snd_hda_intel |

## Memoria

16 GiB instalados (15.0 GiB utilizables) · 512 MiB para la gráfica integrada
2 módulos leídos de su chip SPD, catalogados a 3200 MT/s · el zócalo y a cuánto van, con permisos
Los 2 módulos de arriba salen de su propio chip SPD, que se lee sin permisos. En qué zócalo va cada uno, cuántos quedan libres y a qué velocidad los ha puesto la BIOS están en la tabla SMBIOS, que el kernel reserva al administrador.
El ayudante de Silux lee esa tabla y otros datos que el sistema reserva al administrador, como el diagnóstico de los discos o el voltaje. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
DDR4 · catalogada a 3200 MT/s
Aplicaciones 5.3 GiB · Caché 2.3 GiB · Buffers 2.4 MiB · Libre 7.3 GiB
Disponible 9.6 GiB · intercambio 0 B de 15.0 GiB

#### Desglose del uso

- Total: 15.0 GiB
- Usada: 5.4 GiB (36 %)
- Disponible: 9.6 GiB
- Aplicaciones: 5.3 GiB
- Caché: 2.3 GiB
- Buffers: 2.4 MiB
- Compartida: 3.1 GiB
- Libre: 7.3 GiB
- Intercambio: 15.0 GiB
- Intercambio usado: 0 B (0 %)

### 1 dato de la memoria no se puede leer en este equipo

* Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Módulo 1

- Zócalo: (necesita permisos)
- Fabricante: Samsung
- Chips: Samsung
- Referencia: M471A1K43DB1-CWE
- Tipo: DDR4
- Capacidad: 8 GiB
- Catalogado a: 3200 MT/s
- Funcionando a: (necesita permisos)
- Rangos: 1
- Voltaje: 1.20 V · nominal del SPD
- Formato: SODIMM
- Fabricado: semana 26 de 2020
- Banco: (necesita permisos)

### Módulo 2

- Zócalo: (necesita permisos)
- Fabricante: Samsung
- Chips: Samsung
- Referencia: M471A1K43DB1-CWE
- Tipo: DDR4
- Capacidad: 8 GiB
- Catalogado a: 3200 MT/s
- Funcionando a: (necesita permisos)
- Rangos: 1
- Voltaje: 1.20 V · nominal del SPD
- Formato: SODIMM
- Fabricado: semana 26 de 2020
- Banco: (necesita permisos)

### Perfiles y temporizaciones

Lo que cada módulo declara en su chip SPD; a cuánto va de verdad lo decide la BIOS. El SPD es un chip que lleva cada módulo con sus características. Estos módulos no traen perfiles rápidos: la velocidad más alta que declaran es la de JEDEC, y a cuál van de verdad lo decide la BIOS.

| Perfil | Velocidad | CL | Latencia | tRCD | tRP | tRAS | tRC | Voltaje |
|---|---|---|---|---|---|---|---|---|
| Módulo 1 · JEDEC | 3200 MT/s | 22 | 13.75 ns | 22 | 22 | 52 | 74 | 1.20 V |
| Módulo 2 · JEDEC | 3200 MT/s | 22 | 13.75 ns | 22 | 22 | 52 | 74 | 1.20 V |

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### NVIDIA GeForce GTX 1650

HP · 4 GiB · PCIe 3.0 × 8

#### Por qué faltan algunos datos

* Sin OpenCL: no hay ningún driver instalado.

- Uso: 3 %
- Frecuencia: 660 MHz (memoria 810 MHz)
- Temperatura: 31.0 °C
- Consumo: 14 W (de 50 W)

#### Ahora mismo

- Memoria de vídeo: 413.4 MiB de 4 GiB · 10 %
- Consumo: 14 W de 50 W · 29 %
- Controlador de memoria: 7 %
- Render / 3D: 3 %
- Decodificar vídeo: 0 %
- Codificar vídeo: 0 %

#### Tarjeta

- Fabricante: NVIDIA
- Ensamblada por: HP
- Nombre en clave: TU117M
- Driver: nvidia
- Versión del driver: 620.73.04
- Unidades de proceso: 896 núcleos CUDA
- ROPs (unidades de salida de render): — (NVML no cuenta ROPs ni motores de sombreado: el recuento de NVIDIA son los núcleos CUDA.)
- Motores de sombreado: — (NVML no cuenta ROPs ni motores de sombreado: el recuento de NVIDIA son los núcleos CUDA.)
- Cálculo FP32: 3.2 TFLOPS

Calculado con el turbo que declara NVIDIA, no leído: rendimiento FP32. Ese reloj es de 1.78 GHz.

##### Identificadores

- Identificador: 10DE:1F99
- Subsistema: 103C:87B1
- Ranura PCI: 0000:01:00.0
- Nodo DRM: card0
- BIOS de vídeo: 90.17.46.00.F3

#### Memoria de vídeo

El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.

- Total: 4 GiB
- Tipo: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Bus: 128 bits
- Ancho de banda: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Tasa de datos: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Visible por la CPU: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)
- Chips: — (El driver de NVIDIA no publica el tipo de memoria, su ancho de banda, cuánta ve el procesador ni de quién son los chips.)

#### Relojes y enlace

Una NVIDIA no tiene reloj de SoC, y NVML no da la frecuencia efectiva de la memoria.

- Núcleo: 660 MHz
- Núcleo (máximo): 1.78 GHz
- Memoria: 810 MHz
- Memoria (máximo): 6.00 GHz
- Estado de rendimiento: P5
- Enlace: PCIe 1.0 × 8
- Enlace (máximo): PCIe 3.0 × 16 (La tarjeta admite PCIe 3.0 × 16. Donde está puesta, llega hasta PCIe 3.0 × 8.)
- Errores del enlace: ninguno desde el arranque

#### Consumo y temperaturas

NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo». En un portátil el ventilador es del equipo y lo lleva su controlador: NVIDIA no lo publica.

- Temperatura (chip): 31.0 °C
- Estado: no está limitada
- Límite de potencia: 50 W
- Punto caliente: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Chips de memoria: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Regulador gráfico: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Regulador de memoria: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Voltaje: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)
- Voltaje de memoria: — (NVML no da el punto caliente, la temperatura de la memoria, los reguladores ni los voltajes de esta tarjeta. El uso del vídeo está en «Ahora mismo».)

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| Vulkan | 1.4.357 | 620.73.04 | — |
| OpenGL | 4.6.0 | 620.73.04 | GLSL 4.60 NVIDIA |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| HDMI-A-1 | BenQ GW2490 | 1920 × 1080 | 100 Hz | 23.8" | — | semana 5 de 2024 |

### Radeon Vega Series / Radeon Vega Mobile Series

Integrada en el Ryzen 5 4600H · 6 unidades de cómputo · usa la RAM del sistema · principal

> **Esta versión no lo conoce todavía**
> Su telemetría viene en una versión (2.2) que Silux aún no lee.
> Faltan por ahí los motivos de recorte, los voltajes y las temperaturas de los reguladores. El formato cambió de posiciones y leerlo con las de la versión anterior daría cifras creíbles y equivocadas, así que se prefiere no enseñarlas. La versión sale en el informe: con un volcado de un equipo como este se puede añadir.

#### Por qué faltan algunos datos

* Memoria y Memoria (máximo): En esta gráfica, el driver da como reloj de la memoria el del Infinity Fabric, que no siempre es el mismo. Está con su nombre en «Para expertos».
* Voltaje: Lo que da el driver es el voltaje del raíl VDDCR_VDD. Está con ese nombre en Sensores.
* Ancho de banda y Tasa de datos: Es la RAM del equipo, y el driver no dice a qué velocidad va. Con permisos se lee de la BIOS, si lo dice.

- Uso: 2 % (vídeo 0 %)
- Frecuencia: 400 MHz
- Temperatura: 31.0 °C

#### Ahora mismo

- Memoria de vídeo: 371.2 MiB de 512 MiB · 73 %
- Render / 3D: 2 %
- Vídeo (codificar y decodificar): 0 %

#### Tarjeta

- Fabricante: AMD
- Nombre en clave: Renoir
- Driver: amdgpu
- Versión del driver: — (Ni Vulkan ni OpenGL usan esta tarjeta en este equipo, y de ellos sale la versión del driver.)
- Unidades de proceso: 6 unidades de cómputo
- ROPs (unidades de salida de render): 8
- Motores de sombreado: 1
- Unidades de sombreado: 384
- Unidades de texturas: 24
- Cálculo FP32: 1.2 TFLOPS
- Relleno de píxeles: 12.0 Gpíxeles/s
- Relleno de texturas: 36.0 Gtexels/s

Calculado, no leído: unidades de sombreado y unidades de texturas; con el reloj máximo: rendimiento FP32, relleno de píxeles y relleno de texturas. Ese reloj es de 1.50 GHz.

##### Identificadores

- Identificador: 1002:1636
- Subsistema: 103C:87B1
- Ranura PCI: 0000:05:00.0
- Nodo DRM: card1
- BIOS de vídeo: 113-RENOIR-031
- Versión de la BIOS de vídeo: 017.010.000.026.000000 · 2020-08-25

#### Memoria de vídeo

Una integrada no tiene Resizable BAR: el procesador ya ve toda su memoria. amdgpu no da más datos de su memoria.

- Total: 512 MiB
- Tipo: DDR4
- Bus: 128 bits
- Ancho de banda: — (Es la RAM del equipo, y el driver no dice a qué velocidad va. Con permisos se lee de la BIOS, si lo dice.)
- Tasa de datos: — (Es la RAM del equipo, y el driver no dice a qué velocidad va. Con permisos se lee de la BIOS, si lo dice.)
- Visible por la CPU: 512 MiB
- RAM del sistema (GTT): 114.3 MiB de 7.5 GiB

#### Relojes y enlace

Va dentro del procesador: el enlace PCIe que publica el kernel es interno, no el de una ranura. amdgpu no da más relojes.

- Núcleo: 400 MHz
- Núcleo (máximo): 1.50 GHz
- Memoria: — (En esta gráfica, el driver da como reloj de la memoria el del Infinity Fabric, que no siempre es el mismo. Está con su nombre en «Para expertos».)
- Memoria (máximo): — (En esta gráfica, el driver da como reloj de la memoria el del Infinity Fabric, que no siempre es el mismo. Está con su nombre en «Para expertos».)
- Perfil de rendimiento: auto

##### Para expertos

- Escalones del núcleo: 200 · ▸400 · 1500 MHz
- Infinity Fabric: 400 · ▸1600 MHz
- SoC: ▸400 · 445 · 520 · 600 · 678 · 780 · 866 · 975 MHz
- Pantalla (DCEFCLK): ▸400 · 464 · 514 · 576 · 626 · 685 · 757 · 847 MHz
- OverDrive: activado: el driver deja cambiar el reloj del núcleo

▸ marca el escalón en uso.

#### Consumo y temperaturas

Los reguladores de voltaje y el ventilador son de una tarjeta aparte: esta se alimenta y se refrigera con el resto del equipo. En una APU, el consumo que da el driver es el del procesador entero y su segunda temperatura es la del SoC: ninguna de las dos es de la gráfica. amdgpu no da más sensores.

- Temperatura (borde): 31.0 °C
- Punto caliente: — (En una APU, el consumo que da el driver es el del procesador entero y su segunda temperatura es la del SoC: ninguna de las dos es de la gráfica.)
- Voltaje: — (Lo que da el driver es el voltaje del raíl VDDCR_VDD. Está con ese nombre en Sensores.)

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

Ni Vulkan ni OpenGL la usan en este equipo.

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución preferida | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| eDP-1 | Chimei Innolux | 1920 × 1080 | 60 Hz (la preferida) | 15.5" | — | semana 46 de 2017 |

Sin imagen ahora mismo: eDP-1. Hay pantalla conectada, pero en reposo o desactivada en el sistema. La resolución que sale es su preferida.

## Almacenamiento

1.2 TB en 2 unidades
1 × NVMe · 1 × SSD · ninguna partición montada
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante de Silux pide a cada disco su diagnóstico, sin escribir en él, y lee otros datos que el sistema reserva al administrador. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
Unidad Todas las unidades
- Lectura: 0 B/s (suma de 2 unidades)
- Escritura: 0 B/s (suma de 2 unidades)
- Espacio libre: —
- Temperatura: 25.9 °C (nvme0n1)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| nvme0n1 | WD_BLACK SN7100 1TB | NVMe | 1.0 TB | — | 25.9 °C | 0 B/s | 0 B/s |
| sda | KINGSTON SA400S37240G | SSD | 240 GB | — | (necesita permisos) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| Ninguna montada | — | — | — | — | — |

### nvme0n1 · WD_BLACK SN7100 1TB

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
- Modelo: WD_BLACK SN7100 1TB
- Fabricante: Western Digital
- Tipo: NVMe
- Conexión: NVMe
- Enlace: PCIe 3.0 × 4 (Lo limita el puerto: el disco admite PCIe 4.0 × 4, y el puerto donde va, PCIe 3.0 × 4.)
- Capacidad: 1.0 TB
- Temperatura: 25.9 °C
- Límites: aviso 90 °C · crítica 94 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: 7615M0WD
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: kyber
- TRIM: lo admite · no se ve que se esté haciendo

### sda · KINGSTON SA400S37240G

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
- Modelo: KINGSTON SA400S37240G
- Fabricante: Kingston
- Tipo: SSD
- Conexión: USB
- Adaptador USB: JMicron
- Enlace: USB 480 Mb/s
- Capacidad: 240 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

Va por USB 2 (480 Mb/s), que no pasa de unos 40 MB/s. Si el disco o su caja es USB 3, en un puerto USB 3 y con un cable USB 3 iría más rápido.

#### Firmware y sectores

- Firmware: SBFKB1D1
- Sector lógico: 512 B
- Sector físico: 4096 B
- Planificador: bfq
- TRIM: lo admite · no se ve que se esté haciendo

## Red

enp5s0f4u1 · 192.168.1.120
Realtek USB 10/100/1G/2.5G LAN · 1 Gb/s
- Bajada: 220 B/s (2 paquetes descartados)
- Subida: 0 B/s (ningún paquete descartado)
- Recibido: 102 MB (70 894 paquetes)
- Enviado: 1.1 MB (7422 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| enp5s0f4u1 | 220 B/s | 0 B/s | 102 MB | 1.1 MB | 78 316 | 2 |
| eno1 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |
| wlan0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### enp5s0f4u1

- Estado: activa
- Tipo: Ethernet
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b0
- Velocidad del enlace: 1 Gb/s · dúplex completo
- MTU: 1500
- Driver: r8152
- Modelo: Realtek USB 10/100/1G/2.5G LAN
- Puerto USB: bus 3, puerto 1

### eno1

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: r8169
- Modelo: Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller
- Ranura PCI: 0000:02:00.0

### wlan0

- Estado: sin señal
- Tipo: Wi-Fi
- Dirección física: 00:00:5e:00:53:b1
- MTU: 1500
- Driver: rtw88_8822ce
- Modelo: Realtek RTL8822CE 802.11ac PCIe Wireless Network Adapter
- Ranura PCI: 0000:03:00.0

### Interfaces virtuales

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 14.4 kB | 14.4 kB | 216 | 0 |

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

6 dispositivos USB
2 tarjetas de sonido · 1 cámara · 1 adaptador Bluetooth
1 concentrador

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- USB2.0 Hub · Genesys Logic · concentrador · 480 Mb/s
  - USB Optical Mouse · Logitech · ratón · 1.5 Mb/s
  - USB NetVista Full Width Keyboard. · LITE-ON Technology · teclado · 1.5 Mb/s
  - External · JMicron · almacenamiento · 480 Mb/s
- Bluetooth Radio · Realtek · Bluetooth · 12 Mb/s
- USB 10/100/1G/2.5G LAN · Realtek · propio del fabricante · 480 Mb/s
- HP TrueVision HD Camera · Azurewave · vídeo · 480 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| HDMI · NVIDIA GeForce GTX 1650 | en la gráfica |
| Placa base · Realtek ALC285 | en la placa |

### Cámaras

| Cámara | Tipo |
|---|---|
| HP TrueVision HD Camera | conectada |

### Bluetooth

Solo el adaptador. Lo emparejado no se enseña: es de otros.

- hci0: Bluetooth Radio · por USB · encendido

## Batería

Primary
Hewlett-Packard · Llena
Li-ion · 365 ciclos · 40.7 Wh
- Salud: 100 % (40.7 Wh de 40.7 Wh originales)
- Carga: 100 % (40.7 Wh)
- Potencia: — (Llena)
- Autonomía: con el cargador

### La celda

- Fabricante: Hewlett-Packard
- Modelo: Primary
- Tecnología: Li-ion
- Voltaje: 12.66 V
- Voltaje nominal: 11.55 V
- Capacidad: 40.7 Wh
- Capacidad de diseño: 40.7 Wh

## Sistema

CachyOS
Linux 7.3.5 · KDE Plasma · encendido 4 min

### Sistema operativo

Esta distribución no declara versión ni variante.

- Distribución: CachyOS
- Identificador: cachyos
- Nombre del equipo: silux-pc
- Paquetes: 1008 (pacman)
- Idioma y región: C.UTF-8

### Kernel y entorno

- Kernel: Linux 7.3.5-2-cachyos
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Sat, 21 Nov 2026 09:27:55 +0000 · clang 23.1.5
- Init: systemd
- Escritorio: KDE Plasma 6.8.3
- Sesión: wayland
- Shell: bash
- Gráficos: NVIDIA 620.73.04
- Control de acceso: ninguno
- Kernel contaminado: módulos de fuera del kernel: nvidia, nvidia_drm, nvidia_modeset, nvidia_uvm, spl, zfs

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 4 min
- Carga media: 0.78 · 0.75 · 0.34 (de 12 hilos)
- Procesos: 381
- Hilos: 944
- Archivos abiertos: 2857
- Servicios con fallos: pacman-init.service
- Errores del kernel: 18 desde el arranque, de 10 tipos · 2 mensajes sin importancia

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| Invalid ELF header magic: != \x7fELF | 9 |
| ACPI Error: AE_NOT_FOUND, While resolving a named reference package element - \_PR_.P000 (20260408/dspkginit-438) | 1 |
| ACPI Error: No handler for Region [VRTC] (…) [SystemCMOS] (20260408/evregion-131) | 1 |
| ACPI Error: Region SystemCMOS (ID=5) has no handler (20260408/exfldio-261) | 1 |
| ACPI Error: Aborting method \TAAD.RTWT due to previous error (AE_NOT_EXIST) (20260408/psparse-545) | 1 |
| ACPI Error: Aborting method \TAAD._GRT due to previous error (AE_NOT_EXIST) (20260408/psparse-545) | 1 |
| ACPI BIOS Error (bug): AE_AML_BUFFER_LIMIT, Index (0x000000032) is beyond end of object (length 0x32) (20260408/exoparg2-393) | 1 |
| ACPI Error: Aborting method \_SB.WMID.WQBZ due to previous error (AE_AML_BUFFER_LIMIT) (20260408/psparse-545) | 1 |
| ACPI Error: Aborting method \_SB.WMID.WQBE due to previous error (AE_AML_BUFFER_LIMIT) (20260408/psparse-545) | 1 |
| NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64 … | 1 |

### Mensajes del kernel sin importancia

El kernel los escribe como errores, pero no indican ningún fallo.

- virt/tdx: TDX not supported by the host platform
  - Normal: TDX es una función de los servidores de Intel para proteger máquinas virtuales. Este equipo no la tiene o está desactivada en la BIOS.
- Module pcspkr is blacklisted
  - Normal: el sistema arranca con la opción de no usar el altavoz interno del equipo.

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

- zram0 (en memoria): 0 B de 15.0 GiB · zstd · prioridad 100

### Arranque

- Firmware: 8.0 s
- Cargador: 11.1 s
- Kernel: 72.8 s
- Espacio de usuario: 35.2 s
- Total: 127.1 s
- Línea de arranque: BOOT_IMAGE=/arch/boot/x86_64/vmlinuz-linux-cachyos archisobasedir=arch archisosearchuuid=2026-11-23-00-22-34-00 cow_spacesize=10G copytoram=auto module_blacklist=pcspkr i915.modeset=1 amdgpu.modeset=1 nvme_load=yes

## Rendimiento

AMD Ryzen 5 4600H · 6 núcleos / 12 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (12 hilos) · Duración: Estándar (5 min)
5 minutos con los 12 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

### Tus pruebas anteriores

Aún no has hecho ninguna prueba.

### Comparación

- AMD Ryzen 7 5800X3D: 990
- AMD Ryzen 7 5700X: 871
- AMD Ryzen 7 5700U · portátil: 511
- Intel Core i5-10400: 505
- Intel Core i5-1135G7 · portátil: 281
- Intel Core i5-4590: 206

## Sensores

Solo el valor de ahora: este informe salió de la terminal, que ve una sola muestra, y el mínimo, el máximo y la media serían ese mismo valor. Salen en el informe hecho desde la ventana.

Sensores: 57 en 8 dispositivos
*Sensor · Actual*
- AMD Ryzen 5 4600H
  - Temperaturas
    - Tctl · 42.4 °C
  - Uso · 13
    - Total · 3.9 %
    - CPU 0 · 0.0 %
    - CPU 1 · 8.2 %
    - CPU 2 · 2.0 %
    - CPU 3 · 1.1 %
    - CPU 4 · 1.0 %
    - CPU 5 · 1.0 %
    - CPU 6 · 0.0 %
    - CPU 7 · 25.0 %
    - CPU 8 · 9.9 %
    - CPU 9 · 0.0 %
    - CPU 10 · 0.0 %
    - CPU 11 · 0.0 %
  - Relojes
    - CPU 0 · 1400 MHz
    - CPU 1 · 1556 MHz
    - CPU 2 · 1397 MHz
    - CPU 3 · 2840 MHz
    - CPU 4 · 3987 MHz
    - CPU 5 · 3000 MHz
    - CPU 6 · 1400 MHz
    - CPU 7 · 3979 MHz
    - CPU 8 · 3000 MHz
    - CPU 9 · 1400 MHz
    - CPU 10 · 1400 MHz
    - CPU 11 · 1400 MHz
- HP Pavilion Gaming Laptop 15-ec1xxx
  - Temperaturas
    - Temperatura 1 · 35.0 °C
  - Ventiladores
    - Ventilador 1 · 0 RPM
    - Ventilador 2 · 0 RPM
- Memoria
  - Uso
    - RAM usada · 36.1 %
    - Intercambio usado · 0.0 %
- NVIDIA GeForce GTX 1650
  - Temperaturas
    - Chip · 31.0 °C
  - Potencias
    - Potencia · 14.4 W
  - Uso
    - Uso del núcleo · 3.0 %
    - Controlador de memoria · 7.0 %
    - Memoria de vídeo · 10.1 %
  - Relojes
    - Núcleo · 660 MHz
    - Memoria · 810 MHz
  - Ocupación
    - Memoria de vídeo · 413 MiB
- Radeon Vega Series / Radeon Vega Mobile Series
  - Temperaturas
    - Borde · 31.0 °C
  - Potencias
    - Paquete (PPT) · 4.0 W
  - Uso
    - Uso del núcleo · 2.0 %
    - Uso del motor de vídeo · 0.0 %
    - Memoria de vídeo · 72.5 %
  - Voltajes
    - VDDCR_VDD · 0.999 V
    - Northbridge · 0.924 V
  - Relojes
    - Núcleo · 400 MHz
  - Ocupación
    - Memoria de vídeo · 371 MiB
    - RAM del sistema (GTT) · 114 MiB
- WD_BLACK SN7100 1TB
  - Temperaturas
    - Del disco · 25.9 °C
    - Sensor 1 · 24.9 °C
    - Sensor 2 · 26.9 °C
- Red (enp5s0f4u1)
  - Tráfico
    - Bajada · 0.2 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 102 MB
    - Enviado · 1 MB
- Batería
  - Voltajes
    - Voltaje · 12.660 V

## Diagnóstico

**Datos que faltan:**

- `cpu.clocks.base_hz` (requiere permisos de administrador): El reloj base lo dice el propio procesador, y leerlo pide permisos.
- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `gpus.1.metrics` (esta versión no lo conoce todavía): Su telemetría viene en una versión (2.2) que Silux aún no lee.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (requiere permisos de administrador): El consumo del procesador se lee con permisos de administrador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Consumo de las gráficas: lo que contestó cada vía**

- NVIDIA GeForce GTX 1650 (0000:01:00.0)
  - runtime_status: active
  - el consumo sale de: nvmlDeviceGetPowerUsage
  - nvmlDeviceGetPowerUsage: 14399 mW
  - field 185: not asked
  - field 186: not asked
  - nvmlDeviceGetSamples: NVML_ERROR_NOT_FOUND (6)
  - nvmlDeviceGetTotalEnergyConsumption: 821766 mJ
  - nvmlDeviceGetArchitecture: 6
  - ceiling: 75.0 W, 1.5 x 50.0 W

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
