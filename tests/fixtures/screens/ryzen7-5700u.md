## Inicio

Lenovo IdeaPad 3 15ALC6
- Procesador: AMD Ryzen 7 5700U · 8 núcleos · 16 hilos
- Gráfica: AMD, gráfica integrada
- Memoria: 13.5 GiB
- Sistema: silux-pc · CachyOS · Linux 7.3.5 · KDE Plasma · encendido 21 min

⚠ 1 servicio con fallos

> **Faltan 5 datos que necesitan permisos de administrador**
> Reloj base del procesador
> Detalle de los módulos de memoria
> Salud de los discos
> Consumo del procesador
> Voltaje del procesador

### Procesador

2.9 % 1.71 GHz 47.2 °C

### Gráfica

0 % 34.0 °C

### Memoria

4.7 GiB de 13.5 GiB
35 % ocupada
Aplicaciones 4.4 GiB · Caché 2.4 GiB · Buffers 3.7 MiB · Libre 6.7 GiB
Intercambio: 0 B de 13.5 GiB

### Almacenamiento

lectura 0 B/s escritura 0 B/s
233 GB libres · 1.0 TB sin montar · 1.3 TB en 3 unidades
Disco 34.9 °C

### Red

↓ 42 B/s ↑ 0 B/s
wlan0 · 192.168.1.120

## CPU

AMD Ryzen 7 5700U
8 núcleos · 16 hilos · FP6
Hace falta elevar permisos
Faltan 3 datos que necesitan permisos de administrador
El reloj base lo dice el propio procesador, y leerlo pide permisos.
El consumo del procesador se lee con permisos de administrador.
El voltaje del núcleo se lee con permisos de administrador.

### 2 datos de este procesador no se pueden leer en este equipo

* Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).
* Máxima (kernel): acpi-cpufreq no publica el turbo: no se sabe hasta dónde sube. La máxima que publica es la de sin turbo, y con el turbo activo los núcleos pasan de ella: la frecuencia de arriba es la que mide el propio procesador.

- Frecuencia: 1.71 GHz
- Uso: 2.9 % (carga 7.70)
- Temperatura: 47.2 °C
- Consumo: (necesita permisos)

### Núcleos lógicos

- CPU 0: 1.40 GHz · 2.0 %
- CPU 1: 1.80 GHz · 0.0 %
- CPU 2: 1.40 GHz · 12.1 %
- CPU 3: 4.33 GHz · 25.3 %
- CPU 4: 1.40 GHz · 0.0 %
- CPU 5: 1.40 GHz · 0.0 %
- CPU 6: 1.80 GHz · 0.0 %
- CPU 7: 1.80 GHz · 1.0 %
- CPU 8: 1.40 GHz · 0.0 %
- CPU 9: 1.80 GHz · 1.0 %
- CPU 10: 1.40 GHz · 0.0 %
- CPU 11: 1.40 GHz · 0.0 %
- CPU 12: 1.80 GHz · 0.0 %
- CPU 13: 1.40 GHz · 2.0 %
- CPU 14: 1.40 GHz · 0.0 %
- CPU 15: 1.40 GHz · 0.0 %

### Procesador

- Fabricante: AMD
- Especificación: AMD Ryzen 7 5700U with Radeon Graphics
- Nombre en clave: Ryzen 7 (Lucienne)
- Lanzamiento: enero de 2021 · según AMD
- Tecnología: TSMC N7FF
- Encapsulado: FP6 (BGA-1140)
- Arquitectura: x86_64
- Nivel de x86-64: x86-64-v3
- Núcleos: 8
- Hilos: 16 (SMT activo)
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 23 (0x17)
- Modelo: 104 (0x68)
- Stepping: 1
- Firma CPUID: 0x00860F81
- Microcódigo: 0x8608109
- Direcciones físicas: 48 bits (256 TiB)

### Relojes

- Frecuencia: 1.71 GHz
- Base: (necesita permisos)
- Mínima: 1.40 GHz
- Máxima (kernel): — (acpi-cpufreq no publica el turbo: no se sabe hasta dónde sube. La máxima que publica es la de sin turbo, y con el turbo activo los núcleos pasan de ella: la frecuencia de arriba es la que mide el propio procesador.)
- Máxima (silicio): 4.30 GHz · según AMD
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)
- Turbo: activado
- Driver: acpi-cpufreq
- Gobernador: schedutil

acpi-cpufreq no ofrece preferencia de energía: la dan intel_pstate en modo activo con HWP y amd-pstate en modo activo.

### Jerarquía de caché

- L1 datos: 8 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 8 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L2: 8 × 512 KiB, 8 vías línea 64 B · 2 hilos
- L3: 2 × 4 MiB, 16 vías línea 64 B · 8 hilos

### Juego de instrucciones

SMT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · SSE4A · AVX · AVX2 · FMA3 · AES-NI · SHA · CLMUL · BMI1 · BMI2 · ADX · RDRAND · RDSEED · AMD-V
55 banderas detectadas por CPUID · 34 no destacadas

## Cachés

12.5 MiB de caché en total
4 cachés distintas sobre 8 núcleos y 16 hilos
L1 datos 256 KiB · L1 instr. 256 KiB · L2 4 MiB · L3 8 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 8 | 256 KiB | 8 | 64 B | 64 | 2 hilos |
| L1 instr. | 32 KiB | 8 | 256 KiB | 8 | 64 B | 64 | 2 hilos |
| L2 | 512 KiB | 8 | 4 MiB | 8 | 64 B | 1024 | 2 hilos |
| L3 | 4 MiB | 2 | 8 MiB | 16 | 64 B | 4096 | 8 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

Lenovo IdeaPad 3 15ALC6
Portátil
Con permisos sale el nombre de cada ranura, si el firmware lo dice.

### Placa base

- Fabricante: Lenovo
- Modelo: LNVNB161216
- Revisión: SDK0T76463WIN
- Chasis: Portátil
- Fabricante del chasis: Lenovo

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: Lenovo
- Versión: GLCN68WW
- Fecha: 2025-03-19
- Revisión de la BIOS: 1.68
- Arranque seguro: desactivado
- TPM: TPM 2.0

### Chipset

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

- Identificación PCI: FCH LPC Bridge
- Puente del host: Renoir/Cezanne Root Complex

### Equipo

- Fabricante: Lenovo
- Modelo: 82KU
- Versión: IdeaPad 3 15ALC6
- Familia: IdeaPad 3 15ALC6
- SKU: LENOVO_MT_82KU_BU_idea_FM_IdeaPad 3 15ALC6

### Plataforma

- IOMMU: activa (20 grupos)
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Above 4G Decoding: activo (2 dispositivos lo usan)
- Códec de sonido: Realtek ALC257

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | AMD, gráfica integrada | en el procesador |  | amdgpu |
| NVMe | INTEL SSDPEKNW512GZL | PCIe 3.0 × 4 | PCIe 3.0 × 4 | nvme |
| Wi-Fi | Qualcomm Atheros QCA6174 802.11ac Wireless Network Adapter | PCIe 1.0 × 1 | PCIe 1.0 × 1 | ath10k_pci |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| USB | Renoir/Cezanne USB 3.1 | en el procesador |  | xhci_hcd |
| USB | Renoir/Cezanne USB 3.1 | en el procesador |  | xhci_hcd |
| Sonido | Renoir/Cezanne HDMI/DP Audio Controller | en el procesador |  | snd_hda_intel |
| Sonido | Ryzen HD Audio Controller | en el procesador |  | snd_hda_intel |

## Memoria

13.5 GiB utilizables · 2 GiB para la gráfica integrada
1 módulo leído de su chip SPD, catalogado a 3200 MT/s · el resto no se ha podido leer; se sabe con permisos
El módulo de arriba sale de su propio chip SPD, que se lee sin permisos, y suma 8 GiB de los 13.5 GiB que ve el sistema: el resto no se ha podido leer. Qué módulos hay en cada zócalo y a qué velocidad los ha puesto la BIOS está en la tabla SMBIOS, que el kernel reserva al administrador.
El ayudante de Silux lee esa tabla y otros datos que el sistema reserva al administrador, como el diagnóstico de los discos o el voltaje. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
DDR4 · catalogada a 3200 MT/s
Aplicaciones 4.4 GiB · Caché 2.4 GiB · Buffers 3.7 MiB · Libre 6.7 GiB
Disponible 8.8 GiB · intercambio 0 B de 13.5 GiB

#### Desglose del uso

- Total: 13.5 GiB
- Usada: 4.7 GiB (35 %)
- Disponible: 8.8 GiB
- Aplicaciones: 4.4 GiB
- Caché: 2.4 GiB
- Buffers: 3.7 MiB
- Compartida: 3.1 GiB
- Libre: 6.7 GiB
- Intercambio: 13.5 GiB
- Intercambio usado: 0 B (0 %)

### 1 dato de la memoria no se puede leer en este equipo

* Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Módulo 1

- Zócalo: (necesita permisos)
- Fabricante: SK Hynix
- Chips: SK Hynix
- Referencia: HMAA1GS6CJR6N-XN
- Tipo: DDR4
- Capacidad: 8 GiB
- Catalogado a: 3200 MT/s
- Funcionando a: (necesita permisos)
- Rangos: 1
- Voltaje: 1.20 V · nominal del SPD
- Formato: SODIMM
- Fabricado: semana 7 de 2022
- Banco: (necesita permisos)

### Perfiles y temporizaciones

Lo que cada módulo declara en su chip SPD; a cuánto va de verdad lo decide la BIOS. El SPD es un chip que lleva cada módulo con sus características. Estos módulos no traen perfiles rápidos: la velocidad más alta que declaran es la de JEDEC, y a cuál van de verdad lo decide la BIOS.

| Perfil | Velocidad | CL | Latencia | tRCD | tRP | tRAS | tRC | Voltaje |
|---|---|---|---|---|---|---|---|---|
| Módulo 1 · JEDEC | 3200 MT/s | 22 | 13.75 ns | 22 | 22 | 52 | 74 | 1.20 V |

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### AMD, gráfica integrada

Integrada en el Ryzen 7 5700U · 8 unidades de cómputo · usa la RAM del sistema

> **Esta versión no lo conoce todavía**
> Su telemetría viene en una versión (2.2) que Silux aún no lee.
> Faltan por ahí los motivos de recorte, los voltajes y las temperaturas de los reguladores. El formato cambió de posiciones y leerlo con las de la versión anterior daría cifras creíbles y equivocadas, así que se prefiere no enseñarlas. La versión sale en el informe: con un volcado de un equipo como este se puede añadir.

> **Bibliotecas gráficas que no contestaron**
> Algunas bibliotecas gráficas no contestan: Vulkan.
> Sin Vulkan: ningún driver instalado ve ninguna de las gráficas de este equipo.

#### Por qué faltan algunos datos

* Memoria y Memoria (máximo): En esta gráfica, el driver da como reloj de la memoria el del Infinity Fabric, que no siempre es el mismo. Está con su nombre en «Para expertos».
* Voltaje: Lo que da el driver es el voltaje del raíl VDDCR_VDD. Está con ese nombre en Sensores.
* Ancho de banda y Tasa de datos: Es la RAM del equipo, y el driver no dice a qué velocidad va. Con permisos se lee de la BIOS, si lo dice.
* Sin OpenCL: no hay ningún driver instalado.

- Uso: 0 % (vídeo 0 %)
- Frecuencia: 400 MHz
- Temperatura: 34.0 °C

#### Ahora mismo

- Memoria de vídeo: 263.0 MiB de 2 GiB · 13 %
- Render / 3D: 0 %
- Vídeo (codificar y decodificar): 0 %

#### Tarjeta

- Fabricante: AMD
- Nombre en clave: Lucienne
- Driver: amdgpu
- Versión del driver: Mesa 26.3.1
- Unidades de proceso: 8 unidades de cómputo
- ROPs (unidades de salida de render): 8
- Motores de sombreado: 1
- Unidades de sombreado: 512
- Unidades de texturas: 32
- Cálculo FP32: 1.9 TFLOPS
- Relleno de píxeles: 15.2 Gpíxeles/s
- Relleno de texturas: 60.8 Gtexels/s

Calculado, no leído: unidades de sombreado y unidades de texturas; con el reloj máximo: rendimiento FP32, relleno de píxeles y relleno de texturas. Ese reloj es de 1.90 GHz.

##### Identificadores

- Identificador: 1002:164C
- Subsistema: 17AA:3F95
- Ranura PCI: 0000:03:00.0
- Nodo DRM: card1
- BIOS de vídeo: 113-LUCIENNE-019
- Versión de la BIOS de vídeo: 017.010.000.031.000000 · 2022-02-23

#### Memoria de vídeo

Una integrada no tiene Resizable BAR: el procesador ya ve toda su memoria. amdgpu no da más datos de su memoria.

- Total: 2 GiB
- Tipo: DDR4
- Bus: 128 bits
- Ancho de banda: — (Es la RAM del equipo, y el driver no dice a qué velocidad va. Con permisos se lee de la BIOS, si lo dice.)
- Tasa de datos: — (Es la RAM del equipo, y el driver no dice a qué velocidad va. Con permisos se lee de la BIOS, si lo dice.)
- Visible por la CPU: 2 GiB
- RAM del sistema (GTT): 97.0 MiB de 6.7 GiB

#### Relojes y enlace

Va dentro del procesador: el enlace PCIe que publica el kernel es interno, no el de una ranura. amdgpu no da más relojes.

- Núcleo: 400 MHz
- Núcleo (máximo): 1.90 GHz
- Memoria: — (En esta gráfica, el driver da como reloj de la memoria el del Infinity Fabric, que no siempre es el mismo. Está con su nombre en «Para expertos».)
- Memoria (máximo): — (En esta gráfica, el driver da como reloj de la memoria el del Infinity Fabric, que no siempre es el mismo. Está con su nombre en «Para expertos».)
- Perfil de rendimiento: auto

##### Para expertos

- Escalones del núcleo: 200 · ▸400 · 1900 MHz
- Infinity Fabric: 400 · 800 · ▸1200 · 1333 MHz
- SoC: ▸400 · 445 · 520 · 600 · 678 · 780 · 866 · 975 MHz
- Pantalla (DCEFCLK): 400 · 464 · 514 · 576 · ▸626 · 685 · 757 · 847 MHz
- OverDrive: activado: el driver deja cambiar el reloj del núcleo

▸ marca el escalón en uso.

#### Consumo y temperaturas

Los reguladores de voltaje y el ventilador son de una tarjeta aparte: esta se alimenta y se refrigera con el resto del equipo. En una APU, el consumo que da el driver es el del procesador entero y su segunda temperatura es la del SoC: ninguna de las dos es de la gráfica. amdgpu no da más sensores.

- Temperatura (borde): 34.0 °C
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

| API | Versión | Driver | Detalle |
|---|---|---|---|
| OpenGL | 4.6 | radeonsi (Mesa 26.3.1) | GLSL 4.60 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| HDMI-A-1 | LG FULL HD | 1920 × 1080 | 75 Hz | 31.5" | — | semana 4 de 2024 |
| eDP-1 | Lenovo | 1920 × 1080 | 60 Hz | 15.5" | — | semana 35 de 2019 |

## Almacenamiento

1.3 TB en 3 unidades
1 × NVMe · 2 × SSD · 6.6 GB ocupados
Ocupado 6.6 GB · Libre 233 GB · Sin montar 1.0 TB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante de Silux pide a cada disco su diagnóstico, sin escribir en él, y lee otros datos que el sistema reserva al administrador. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
Unidad Todas las unidades
- Lectura: 0 B/s (suma de 3 unidades)
- Escritura: 0 B/s (suma de 3 unidades)
- Espacio libre: 233 GB (en 1 partición)
- Temperatura: 34.9 °C (nvme0n1)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| nvme0n1 | INTEL SSDPEKNW512GZL | NVMe | 512 GB | — | 34.9 °C | 0 B/s | 0 B/s |
| sda | KINGSTON SA400S37240G | SSD | 240 GB | 6.6 GB | (necesita permisos) | 0 B/s | 0 B/s |
| sdb | KINGSTON SKC600512G | SSD | 512 GB | — | (necesita permisos) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | exfat | /media/unidad1 | 240 GB | 6.6 GB (3 %) | 233 GB |

### nvme0n1 · INTEL SSDPEKNW512GZL

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
- Modelo: INTEL SSDPEKNW512GZL
- Fabricante: Intel
- Tipo: NVMe
- Conexión: NVMe
- Enlace: PCIe 3.0 × 4
- Capacidad: 512 GB
- Temperatura: 34.9 °C
- Límites: aviso 77 °C · crítica 80 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: C01C
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: kyber
- TRIM: lo admite · no se ve que se esté haciendo

### sda · KINGSTON SA400S37240G

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 6.6 GB · Libre 233 GB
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

### sdb · KINGSTON SKC600512G

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
- Modelo: KINGSTON SKC600512G
- Fabricante: Kingston
- Tipo: SSD
- Conexión: USB
- Adaptador USB: ANKEJE USB3.0
- Enlace: USB 480 Mb/s
- Capacidad: 512 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

Va por USB 2 (480 Mb/s), que no pasa de unos 40 MB/s. Si el disco o su caja es USB 3, en un puerto USB 3 y con un cable USB 3 iría más rápido.

#### Firmware y sectores

- Firmware: S4800105
- Sector lógico: 512 B
- Sector físico: 4096 B
- Planificador: bfq
- TRIM: lo admite · no se ve que se esté haciendo

## Red

wlan0 · 192.168.1.120
Qualcomm Atheros QCA6174 802.11ac Wireless Network Adapter
- Bajada: 42 B/s (67 paquetes descartados)
- Subida: 0 B/s (ningún paquete descartado)
- Recibido: 86.7 MB (60 919 paquetes)
- Enviado: 1.4 MB (12 337 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| wlan0 | 42 B/s | 0 B/s | 86.7 MB | 1.4 MB | 73 256 | 67 |

### wlan0

- Estado: activa
- Tipo: Wi-Fi
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: ath10k_pci
- Modelo: Qualcomm Atheros QCA6174 802.11ac Wireless Network Adapter
- Ranura PCI: 0000:01:00.0

### Interfaces virtuales

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 6.1 kB | 6.1 kB | 120 | 0 |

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

7 dispositivos USB
3 tarjetas de sonido · 1 cámara · 1 adaptador Bluetooth
1 concentrador

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- USB2.0 HUB · Terminus Technology · concentrador · 480 Mb/s
  - USB Composite Device · Jieli Technology · audio · 12 Mb/s
  - ANKEJE USB3.0 · almacenamiento · 480 Mb/s
  - USB Keyboard · Primax Electronics · teclado · 1.5 Mb/s
  - Trust GXT Wireless Mouse · YICHIP · teclado y ratón · 12 Mb/s
- Integrated Camera · Azurewave · vídeo · 480 Mb/s
- External · JMicron · almacenamiento · 480 Mb/s
- QCA61x4 Bluetooth 4.0 · Qualcomm Atheros · Bluetooth · 12 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| HDMI · AMD, gráfica integrada | en el procesador |
| Placa base · Realtek ALC257 | en la placa |
| USB Composite Device | por USB |

### Cámaras

| Cámara | Tipo |
|---|---|
| Integrated Camera | conectada |

### Bluetooth

Solo el adaptador. Lo emparejado no se enseña: es de otros.

- hci0: QCA61x4 Bluetooth 4.0 · por USB · encendido

## Batería

L20B2PF0
BYD · Cargando
Li-poly · 918 ciclos · 38.0 Wh
- Salud: 80 % (30.4 Wh de 38.0 Wh originales)
- Carga: 83 % (25.3 Wh)
- Potencia: 16 W (Cargando)
- Para llenarse: 19 min (a 16 W de ahora)

### La celda

- Fabricante: BYD
- Modelo: L20B2PF0
- Tecnología: Li-poly
- Voltaje: 8.65 V
- Voltaje nominal: 7.68 V
- Capacidad: 30.4 Wh
- Capacidad de diseño: 38.0 Wh

### Límites de carga

- Modo conservación: desactivado

Tu portátil permite no cargar del todo. Quedarse en el 60 u 80 % alarga bastante la vida de la celda si el equipo pasa el día enchufado.

## Sistema

CachyOS
Linux 7.3.5 · KDE Plasma · encendido 21 min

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
- Gráficos: Mesa 26.3.1
- Control de acceso: ninguno
- Kernel contaminado: módulos de fuera del kernel: spl, zfs

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 21 min
- Carga media: 7.70 · 9.98 · 5.34 (de 16 hilos)
- Procesos: 336
- Hilos: 605
- Archivos abiertos: 2291
- Servicios con fallos: systemd-time-wait-sync.service
- Errores del kernel: 9 desde el arranque, todos del mismo tipo · 2 mensajes sin importancia

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| Invalid ELF header magic: != \x7fELF | 9 |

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

- zram0 (en memoria): 0 B de 13.5 GiB · zstd · prioridad 100

### Arranque

- Firmware: 6.6 s
- Cargador: 10.0 s
- Kernel: 72.5 s
- Espacio de usuario: 33.9 s
- Total: 123.0 s
- Línea de arranque: BOOT_IMAGE=/arch/boot/x86_64/vmlinuz-linux-cachyos archisobasedir=arch archisosearchuuid=2026-11-23-00-22-34-00 cow_spacesize=10G copytoram=auto module_blacklist=pcspkr i915.modeset=1 amdgpu.modeset=1 nvme_load=yes

## Rendimiento

AMD Ryzen 7 5700U · 8 núcleos / 16 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (16 hilos) · Duración: Estándar (5 min)
5 minutos con los 16 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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

Sensores: 54 en 6 dispositivos
*Sensor · Actual*
- AMD Ryzen 7 5700U
  - Temperaturas
    - Tctl · 47.2 °C
  - Uso · 17
    - Total · 2.9 %
    - CPU 0 · 2.0 %
    - CPU 1 · 0.0 %
    - CPU 2 · 12.1 %
    - CPU 3 · 25.3 %
    - CPU 4 · 0.0 %
    - CPU 5 · 0.0 %
    - CPU 6 · 0.0 %
    - CPU 7 · 1.0 %
    - CPU 8 · 0.0 %
    - CPU 9 · 1.0 %
    - CPU 10 · 0.0 %
    - CPU 11 · 0.0 %
    - CPU 12 · 0.0 %
    - CPU 13 · 2.0 %
    - CPU 14 · 0.0 %
    - CPU 15 · 0.0 %
  - Relojes · 16
    - CPU 0 · 1400 MHz
    - CPU 1 · 1800 MHz
    - CPU 2 · 1400 MHz
    - CPU 3 · 4326 MHz
    - CPU 4 · 1400 MHz
    - CPU 5 · 1400 MHz
    - CPU 6 · 1800 MHz
    - CPU 7 · 1800 MHz
    - CPU 8 · 1400 MHz
    - CPU 9 · 1800 MHz
    - CPU 10 · 1400 MHz
    - CPU 11 · 1400 MHz
    - CPU 12 · 1800 MHz
    - CPU 13 · 1398 MHz
    - CPU 14 · 1400 MHz
    - CPU 15 · 1400 MHz
- Memoria
  - Uso
    - RAM usada · 34.8 %
    - Intercambio usado · 0.0 %
- AMD, gráfica integrada
  - Temperaturas
    - Borde · 34.0 °C
  - Potencias
    - Paquete (PPT) · 1.0 W
  - Uso
    - Uso del núcleo · 0.0 %
    - Uso del motor de vídeo · 0.0 %
    - Memoria de vídeo · 12.8 %
  - Voltajes
    - VDDCR_VDD · 0.681 V
    - Northbridge · 0.643 V
  - Relojes
    - Núcleo · 400 MHz
  - Ocupación
    - Memoria de vídeo · 263 MiB
    - RAM del sistema (GTT) · 97 MiB
- INTEL SSDPEKNW512GZL
  - Temperaturas
    - Del disco · 34.9 °C
- Red (wlan0)
  - Temperaturas
    - Temperatura 1 · 51.0 °C
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 87 MB
    - Enviado · 1 MB
- Batería
  - Potencias
    - Potencia · 15.6 W
  - Voltajes
    - Voltaje · 8.646 V

## Diagnóstico

**Datos que faltan:**

- `cpu.clocks.base_hz` (requiere permisos de administrador): El reloj base lo dice el propio procesador, y leerlo pide permisos.
- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `gpus.apis.failed` (bibliotecas gráficas que no contestaron): Algunas bibliotecas gráficas no contestan: Vulkan.
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `cpu.clocks.max_hz` (este equipo no lo expone): acpi-cpufreq no publica el turbo: no se sabe hasta dónde sube.
- `gpus.0.metrics` (esta versión no lo conoce todavía): Su telemetría viene en una versión (2.2) que Silux aún no lee.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (requiere permisos de administrador): El consumo del procesador se lee con permisos de administrador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
