## Inicio

MSI H510M PRO-E (MS-7D23)
- Procesador: Intel Core i5-10400 · 6 núcleos · 12 hilos
- Gráfica: UHD Graphics 630 (integrada)
- Memoria: 15.4 GiB · DDR4
- Sistema: silux-pc · Fedora Linux 44 (KDE Plasma Desktop Edition) · Linux 7.3.8 · KDE Plasma · encendido 22 min

✓ Todo en orden: ninguna temperatura pasa de su límite · ningún servicio con fallos

> **Faltan 5 datos que necesitan permisos de administrador**
> Zócalo y velocidad de los módulos de memoria
> Uso de la gráfica
> Salud de los discos
> Tráfico de la memoria
> Voltaje del procesador

### Procesador

95.3 % 4.00 GHz 54.0 °C

### Gráfica

0.6 W
El uso, con permisos.

### Memoria

4.7 GiB de 15.4 GiB
30 % ocupada
Aplicaciones 4.3 GiB · Caché 8.7 GiB · Buffers 3.8 MiB · Libre 2.4 GiB
Intercambio: 0 B de 8.0 GiB

### Almacenamiento

lectura 0 B/s escritura 0 B/s
133 GB libres · 240 GB en 1 unidad
Disco 19.0 °C

### Red

↓ 2.1 kB/s ↑ 264 B/s
enp1s0 · 192.168.1.120

## CPU

Intel Core i5-10400
6 núcleos · 12 hilos · LGA 1200
Hace falta elevar permisos
El voltaje del núcleo se lee con permisos de administrador.
- Frecuencia: 4.00 GHz (800 MHz – 4.30 GHz)
- Uso: 95.3 % (carga 5.14)
- Temperatura: 54.0 °C (núcleos 52.8 °C)
- Consumo: 49 W (75 % de 65 W)

### Núcleos lógicos

- CPU 0: 4.00 GHz  53° · 100.0 %
- CPU 1: 4.00 GHz  53° · 100.0 %
- CPU 2: 4.00 GHz  54° · 100.0 %
- CPU 3: 4.00 GHz  54° · 100.0 %
- CPU 4: 4.00 GHz  55° · 93.9 %
- CPU 5: 4.00 GHz  48° · 96.0 %
- CPU 6: 4.00 GHz  53° · 100.0 %
- CPU 7: 4.00 GHz  53° · 100.0 %
- CPU 8: 4.00 GHz  54° · 100.0 %
- CPU 9: 4.00 GHz  54° · 100.0 %
- CPU 10: 4.00 GHz  55° · 100.0 %
- CPU 11: 4.00 GHz  48° · 52.6 %

### Potencia y reposo

- Límite sostenido (PL1): 65 W (ventana de 28.0 s)
- Límite de pico (PL2): 115 W (ventana de 2.4 ms)
- Frenos por temperatura: ninguno desde el arranque

### Procesador

- Fabricante: Intel
- Especificación: Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz
- Nombre en clave: Core i5 (Comet Lake-S)
- Lanzamiento: 2.º trimestre de 2020 · según Intel
- Tecnología: 14++ nm
- Encapsulado: LGA 1200
- Arquitectura: x86_64
- Nivel de x86-64: x86-64-v3
- Núcleos: 6
- Hilos: 12 (SMT activo)
- Virtualización: activa (VT-x), con el módulo KVM cargado
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 6 (0x6)
- Modelo: 165 (0xA5)
- Stepping: 3
- Firma CPUID: 0x000A0653
- Microcódigo: 0x100
- Direcciones físicas: 39 bits (512 GiB)

### Relojes

- Frecuencia: 4.00 GHz
- Multiplicador: × 40.0
- Base: 2.90 GHz × 29.0
- Mínima: 800 MHz × 8.0
- Máxima (kernel): 4.30 GHz × 43.0
- Máxima (silicio): 4.30 GHz × 43.0
- Bus (BCLK): 100 MHz
- Turbo: activado
- Driver: intel_pstate
- Gobernador: powersave
- Preferencia de energía: balance_performance

### Jerarquía de caché

- L1 datos: 6 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 6 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L2: 6 × 256 KiB, 4 vías línea 64 B · 2 hilos
- L3: 12 MiB, 16 vías línea 64 B · 12 hilos

### Juego de instrucciones

HT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · AVX · AVX2 · FMA3 · AES-NI · CLMUL · BMI1 · BMI2 · ADX · RDRAND · RDSEED · VT-x
53 banderas detectadas por CPUID · 34 no destacadas

## Cachés

13.9 MiB de caché en total
4 cachés distintas sobre 6 núcleos y 12 hilos
L1 datos 192 KiB · L1 instr. 192 KiB · L2 1.5 MiB · L3 12 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 6 | 192 KiB | 8 | 64 B | 64 | 2 hilos |
| L1 instr. | 32 KiB | 6 | 192 KiB | 8 | 64 B | 64 | 2 hilos |
| L2 | 256 KiB | 6 | 1.5 MiB | 4 | 64 B | 1024 | 2 hilos |
| L3 | 12 MiB | 1 | 12 MiB | 16 | 64 B | 12288 | 12 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

MSI H510M PRO-E (MS-7D23)
Sobremesa · Intel H510
Con permisos sale el nombre de cada ranura, si el firmware lo dice.

### Placa base

Es una placa suelta: el firmware no describe un equipo de marca.

- Fabricante: MSI
- Modelo: H510M PRO-E (MS-7D23)
- Revisión: 1.0
- Chasis: Sobremesa
- Fabricante del chasis: MSI

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: AMI
- Versión: 1.80
- Fecha: 2023-06-08
- Revisión de la BIOS: 5.19
- Arranque seguro: desactivado
- TPM: TPM 2.0

### Chipset

- Chipset: Intel H510
- Identificación PCI: H510 Chipset eSPI Controller
- Puente del host: Comet Lake-S 6c Host Bridge/DRAM Controller

### Plataforma

- IOMMU: sin activar
- Virtualización: activa (VT-x), con el módulo KVM cargado
- Above 4G Decoding: activo (7 dispositivos lo usan)
- Códec de sonido: Realtek ALC892

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | UHD Graphics 630 | en el procesador |  | i915 |
| Ethernet | Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| SATA | 500 Series Chipset Family SATA Controller (AHCI) (Server/Desktop) | en la placa |  | ahci |
| USB | 500 Series Chipset Family USB 3.2 Gen 2x2 (20 Gbs) xHCI Host Controller | en la placa |  | xhci_hcd |
| Sonido | Intel, audio HD (8086:f0c8) | en la placa |  | snd_hda_intel |

## Memoria

16 GiB instalados (15.4 GiB utilizables)
2 módulos leídos de su chip SPD, catalogados a 3200 MT/s · el zócalo y a cuánto van, con permisos
Los 2 módulos de arriba salen de su propio chip SPD, que se lee sin permisos. En qué zócalo va cada uno, cuántos quedan libres y a qué velocidad los ha puesto la BIOS están en la tabla SMBIOS, que el kernel reserva al administrador.
El ayudante de Silux lee esa tabla y otros datos que el sistema reserva al administrador, como el diagnóstico de los discos o el voltaje. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
DDR4 · catalogada a 3200 MT/s
Aplicaciones 4.3 GiB · Caché 8.7 GiB · Buffers 3.8 MiB · Libre 2.4 GiB
Disponible 10.8 GiB · intercambio 0 B de 8.0 GiB

#### Desglose del uso

- Total: 15.4 GiB
- Usada: 4.7 GiB (30 %)
- Disponible: 10.8 GiB
- Aplicaciones: 4.3 GiB
- Caché: 8.7 GiB
- Buffers: 3.8 MiB
- Compartida: 858.8 MiB
- Libre: 2.4 GiB
- Intercambio: 8.0 GiB
- Intercambio usado: 0 B (0 %)

### Módulo 1

- Zócalo: (necesita permisos)
- Fabricante: Crucial
- Chips: Micron
- Referencia: CT8G4DFRA32A.M8FR
- Tipo: DDR4
- Capacidad: 8 GiB
- Catalogado a: 3200 MT/s
- Funcionando a: (necesita permisos)
- Rangos: 1
- Voltaje: 1.20 V · nominal del SPD
- Formato: UDIMM
- Fabricado: semana 37 de 2023
- Banco: (necesita permisos)

### Módulo 2

- Zócalo: (necesita permisos)
- Fabricante: Crucial
- Chips: Micron
- Referencia: CT8G4DFRA32A.M8FR
- Tipo: DDR4
- Capacidad: 8 GiB
- Catalogado a: 3200 MT/s
- Funcionando a: (necesita permisos)
- Rangos: 1
- Voltaje: 1.20 V · nominal del SPD
- Formato: UDIMM
- Fabricado: semana 50 de 2021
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

### UHD Graphics 630

Integrada en el Core i5-10400 · 23 unidades de ejecución · usa la RAM del sistema
Requiere permisos
El uso de la gráfica solo se lee con permisos de administrador.
Con permisos aparece el uso de cada motor. Las frecuencias, los monitores y lo que declaran Vulkan y OpenGL salen sin pedir nada.

#### Por qué faltan algunos datos

* Sin sensor de temperatura propio: se muestra la del procesador. Esta gráfica va dentro del procesador y comparte con la CPU la temperatura del paquete.
* Sin OpenCL: no hay ningún driver instalado.

- Uso: (necesita permisos)
- Frecuencia: 400 MHz (83.4 % en reposo)
- Temperatura del paquete: 54.0 °C (la de la CPU)
- Consumo: 0.6 W

#### Tarjeta

i915 no cuenta ROPs ni motores de sombreado: el recuento de Intel son las unidades de ejecución. Una integrada de Intel no tiene BIOS de vídeo propia: va dentro del firmware del equipo.

- Fabricante: Intel
- Nombre en clave: CometLake-S GT2
- Driver: i915
- Versión del driver: Mesa 26.2.8
- Unidades de proceso: 23 unidades de ejecución
- ROPs (unidades de salida de render): — (i915 no cuenta ROPs ni motores de sombreado: el recuento de Intel son las unidades de ejecución.)
- Cálculo FP32: 405 GFLOPS

Calculado con el reloj máximo, no leído: rendimiento FP32. Ese reloj es de 1.10 GHz.

##### Identificadores

- Identificador: 8086:9BC8
- Subsistema: 1462:7D23
- Ranura PCI: 0000:00:02.0
- Nodo DRM: card1

#### Memoria de vídeo

Una integrada no tiene memoria propia: usa la del sistema, así que no hay tipo, bus, ancho de banda, tasa de datos ni Resizable BAR que contar.

- RAM del sistema (GTT): hasta 11.6 GiB

#### Relojes y enlace

Sin memoria de vídeo propia no hay reloj de memoria que enseñar. No tiene reloj de SoC ni perfil de rendimiento, y va dentro del procesador: no cuelga de un enlace PCIe.

- Núcleo: 400 MHz
- Máxima (silicio): 1.10 GHz
- Mínima (silicio): 350 MHz

##### Para expertos

- Marcas de los motores: vcs0: hevc, sfc

Una integrada no tiene, o no publica, los sensores de una tarjeta aparte.
Una integrada no tiene reguladores de voltaje, ventilador, SoC aparte ni memoria propia. Esta no publica su temperatura, su voltaje ni si se está frenando. Sin chips de memoria propios no hay temperatura ni voltaje de memoria. Los reguladores de voltaje y el ventilador son de una tarjeta aparte: esta se alimenta y se refrigera con el resto del equipo. Esta gráfica no tiene sensor de temperatura propio. Una integrada de Intel no publica su voltaje, y no tiene un SoC aparte. Esta generación de Intel no publica si el motor gráfico se está frenando ni por qué; las más recientes sí.

#### Motores gráficos

- En reposo: 83.4 %

| Motor | Función | Uso |
|---|---|---|
| bcs0 | copia | (necesita permisos) |
| rcs0 | render | (necesita permisos) |
| vcs0 | vídeo | (necesita permisos) |
| vecs0 | mejora de vídeo | (necesita permisos) |

#### Códecs de vídeo por hardware

| Códec | Decodifica | Codifica | Profundidad | Perfiles |
|---|---|---|---|---|
| HEVC | ✓ | ✓ | 10 bits | Main, Main 10 |
| H.264 | ✓ | ✓ | 8 bits | Main, High, Constrained Baseline |
| VP9 | ✓ | ✗ | 10 bits | Profile 0, Profile 2 |
| VP8 | ✓ | ✓ | 8 bits | Version 0.3 |
| MPEG-2 | ✓ | ✓ | 8 bits | Simple, Main |
| VC-1 | ✓ | ✗ | 8 bits | Simple, Main, Advanced |
| JPEG | ✓ | ✓ | 8 bits | Baseline |

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| Vulkan | 1.4.354 | 26.2.8 | Intel open-source Mesa driver |
| OpenGL | 4.6 | iris (Mesa 26.2.8) | GLSL 4.60 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| HDMI-A-1 | BenQ GW2283 | 1920 × 1080 | 60 Hz | 21.5" | — | semana 17 de 2021 |

3 salidas libres: DP-1, HDMI-A-2, HDMI-A-3

## Almacenamiento

240 GB en 1 unidad
1 × SSD · 101 GB ocupados
Ocupado 101 GB · Libre 133 GB · Reservado 6.6 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante de Silux pide a cada disco su diagnóstico, sin escribir en él, y lee otros datos que el sistema reserva al administrador. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
Unidad Todas las unidades
- Lectura: 0 B/s (sda)
- Escritura: 0 B/s (sda)
- Espacio libre: 133 GB (en 3 particiones)
- Temperatura: 19.0 °C (sda)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| sda | KIOXIA-EXCERIA SATA SSD | SSD | 240 GB | 101 GB | 19.0 °C | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | vfat | /boot/efi | 629 MB | 21.1 MB (3 %) | 607 MB |
| sda2 | ext4 | /boot | 1.1 GB | 461 MB (43 %) | 489 MB |
| sda3 | btrfs | / | 238 GB | 100 GB (42 %) | 132 GB |

### sda · KIOXIA-EXCERIA SATA SSD

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 101 GB · Libre 133 GB · Reservado 6.6 GB
- Modelo: KIOXIA-EXCERIA SATA SSD
- Fabricante: Kioxia
- Tipo: SSD
- Conexión: SATA
- Enlace: SATA 6 Gb/s
- Capacidad: 240 GB
- Temperatura: 19.0 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: SBFA12.7
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: bfq
- TRIM: lo admite · montado con discard · fstrim.timer activado

## Red

enp1s0 · 192.168.1.120
Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller · 1 Gb/s
- Bajada: 2.1 kB/s (ningún paquete descartado)
- Subida: 264 B/s (ningún paquete descartado)
- Recibido: 338 MB (249 511 paquetes)
- Enviado: 20.7 MB (42 795 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| enp1s0 | 2.1 kB/s | 264 B/s | 338 MB | 20.7 MB | 292 306 | 0 |

### enp1s0

- Estado: activa
- Tipo: Ethernet
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b1
- Velocidad del enlace: 1 Gb/s · dúplex completo
- MTU: 1500
- Driver: r8169
- Modelo: Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller
- Ranura PCI: 0000:01:00.0

### Interfaces virtuales

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| interfaz1 | 0 B/s | 0 B/s | 54.1 kB | 368 kB | 1204 | 29 (+1 con error) |
| tailscale0 | 0 B/s | 0 B/s | 86 B | 11.6 kB | 75 | 0 |
| lo | 0 B/s | 0 B/s | 171 kB | 171 kB | 1384 | 0 |
| br-000000000001 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 26 |
| docker0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 2 |

### interfaz1

No tiene dirección física, driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

- Estado: activa
- Tipo: Virtual
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.255
- MTU: 1420

### tailscale0

No tiene dirección física, driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

- Estado: activa
- Tipo: Virtual
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.255
- Dirección IPv6: 2001:db8::11
- MTU: 1280

### lo

No tiene driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

- Estado: activa
- Tipo: Bucle local
- Dirección IPv4: 127.0.0.1
- Máscara: 255.0.0.0
- Dirección IPv6: ::1
- Dirección física: 00:00:00:00:00:00
- MTU: 65536

### br-000000000001

No tiene driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

- Estado: parada
- Tipo: Puente
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.240.0
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500

### docker0

No tiene driver, modelo ni ranura PCI: es una interfaz virtual, sin tarjeta detrás.

- Estado: parada
- Tipo: Puente
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.0.0
- Dirección física: 00:00:5e:00:53:b0
- MTU: 1500

## Dispositivos

2 dispositivos USB
1 tarjeta de sonido

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- NK65 · Yiancar-Designs · teclado · 12 Mb/s
- USB Optical Mouse · Logitech · ratón · 1.5 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| Placa base · Realtek ALC892 | en la placa |

## Sistema

Fedora Linux 44 (KDE Plasma Desktop Edition)
Linux 7.3.8 · KDE Plasma · encendido 22 min

### Sistema operativo

- Distribución: Fedora Linux 44 (KDE Plasma Desktop Edition)
- Versión: 44
- Variante: KDE Plasma Desktop Edition
- Identificador: fedora
- Nombre del equipo: silux-pc
- Paquetes: 3651 (RPM) · 14 (Flatpak)
- Idioma y región: es_ES.UTF-8

### Kernel y entorno

- Kernel: Linux 7.3.8-200.fc44.x86_64
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Sun Dec 6 18:00:04 UTC 2026 · gcc 16.2.1
- Init: systemd
- Escritorio: KDE Plasma 6.8.4
- Sesión: wayland
- Shell: zsh
- Gráficos: Mesa 26.2.8
- Control de acceso: SELinux, aplicando sus reglas
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 22 min
- Carga media: 5.14 · 1.78 · 1.00 (de 12 hilos)
- Procesos: 368
- Hilos: 1248
- Archivos abiertos: 19 780
- Servicios con fallos: ninguno
- Errores del kernel: 1 desde el arranque · 2 mensajes sin importancia

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| dpc 0000:00:1c.0:pcie008: probe with driver dpc failed with error -524 | 1 |

### Mensajes del kernel sin importancia

El kernel los escribe como errores, pero no indican ningún fallo.

- x86/cpu: SGX disabled or unsupported by BIOS.
  - Normal: SGX es una función de seguridad de Intel que la BIOS tiene desactivada o no admite. Solo la usan algunos programas.
- virt/tdx: TDX not supported by the host platform
  - Normal: TDX es una función de los servidores de Intel para proteger máquinas virtuales. Este equipo no la tiene o está desactivada en la BIOS.

### Vulnerabilidades del procesador

- Conocidas por este kernel: 19
- No afectan a este procesador: 9
- Mitigadas: 10
- Sin mitigar: ninguna

#### Las que afectan a este procesador, como las describe el kernel

- gather_data_sampling: Mitigation: Microcode
- indirect_target_selection: Mitigation: Aligned branch/return thunks
- itlb_multihit: KVM: Mitigation: Split huge pages
- mmio_stale_data: Mitigation: Clear CPU buffers; SMT vulnerable
- retbleed: Mitigation: Enhanced IBRS
- spec_store_bypass: Mitigation: Speculative Store Bypass disabled via prctl
- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Enhanced / Automatic IBRS; IBPB: conditional; PBRSB-eIBRS: SW sequence; BHI: SW loop, KVM: SW loop
- srbds: Mitigation: Microcode
- vmscape: Mitigation: IBPB before exit to userspace

### Intercambio

- zram0 (en memoria): 0 B de 8.0 GiB · lzo-rle · prioridad 100

### Arranque

- Gestor de arranque: GRUB 2.12
- Firmware: 5.2 s
- Cargador: 7.1 s
- Kernel: 0.9 s
- Initrd: 1.4 s
- Espacio de usuario: 17.7 s
- Total: 32.3 s
- Línea de arranque: BOOT_IMAGE=(hd0,gpt2)/vmlinuz-7.3.8-200.fc44.x86_64 root=… ro rootflags=subvol=root rhgb quiet

## Rendimiento

Intel Core i5-10400 · 6 núcleos / 12 hilos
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

> **Puede que falte un driver del kernel**
> Silux no encuentra el chip Super I/O de la placa: puede que falte su driver.
> Con él tendrías ventiladores, voltajes de la placa y temperaturas del chipset.
> sensors-detect dice cuál cargar en esta placa: el que no es puede dar lecturas falsas.
> sudo sensors-detect

Sensores: 52 en 7 dispositivos
*Sensor · Actual*
- Intel Core i5-10400
  - Temperaturas
    - Paquete · 54.0 °C
    - Núcleo 0 · 53.0 °C
    - Núcleo 1 · 53.0 °C
    - Núcleo 2 · 54.0 °C
    - Núcleo 3 · 54.0 °C
    - Núcleo 4 · 55.0 °C
    - Núcleo 5 · 48.0 °C
  - Potencias
    - Paquete · 48.8 W
    - Núcleos · 47.4 W
    - Gráfica integrada · 0.6 W
    - DRAM · 0.9 W
  - Uso · 13
    - Total · 95.3 %
    - CPU 0 · 100.0 %
    - CPU 1 · 100.0 %
    - CPU 2 · 100.0 %
    - CPU 3 · 100.0 %
    - CPU 4 · 93.9 %
    - CPU 5 · 96.0 %
    - CPU 6 · 100.0 %
    - CPU 7 · 100.0 %
    - CPU 8 · 100.0 %
    - CPU 9 · 100.0 %
    - CPU 10 · 100.0 %
    - CPU 11 · 52.6 %
  - Relojes
    - CPU 0 · 4000 MHz
    - CPU 1 · 4000 MHz
    - CPU 2 · 4000 MHz
    - CPU 3 · 4000 MHz
    - CPU 4 · 4000 MHz
    - CPU 5 · 4000 MHz
    - CPU 6 · 4000 MHz
    - CPU 7 · 4000 MHz
    - CPU 8 · 4000 MHz
    - CPU 9 · 4000 MHz
    - CPU 10 · 4000 MHz
    - CPU 11 · 4000 MHz
- MSI H510M PRO-E (MS-7D23)
  - Valores fijos del firmware · 1
    - Temperatura 1 · 27.8 °C (fijo, no es una medida)
- Memoria
  - Uso
    - RAM usada · 30.2 %
    - Intercambio usado · 0.0 %
- KIOXIA-EXCERIA SATA SSD
  - Temperaturas
    - Del disco · 19.0 °C
- Red (enp1s0)
  - Tráfico
    - Bajada · 2.1 kB/s
    - Subida · 0.3 kB/s
    - Recibido · 338 MB
    - Enviado · 21 MB
- Red (interfaz1)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 0 MB
    - Enviado · 0 MB
- Red (tailscale0)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 0 MB
    - Enviado · 0 MB

### Lo que estos sensores no dicen

* UHD Graphics 630: no tiene sensor de temperatura propio.
* ACPI: 27.8 °C fijos no es una medida. Es el número que devuelve el firmware por una zona térmica que no conectó a ningún sensor.

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- Super I/O: ventiladores, voltajes de la placa y temperaturas del chipset
  `sudo sensors-detect`

**Datos que faltan:**

- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `modules` (requiere permisos de administrador): En qué zócalo va cada módulo y a qué velocidad lo ha puesto la BIOS están en la tabla SMBIOS, que el kernel reserva al administrador.
- `gpus.0` (requiere permisos de administrador): El uso de la gráfica solo se lee con permisos de administrador.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `memory.traffic` (requiere permisos de administrador): El contador de tráfico del controlador de memoria existe pero no se puede leer.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.
- `gpus.0.temp_c` (este equipo no lo expone): Sin sensor de temperatura propio: se muestra la del procesador. (i915 y xe solo registran hwmon en las gráficas dedicadas; la temperatura es la del sensor del paquete (coretemp).)

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
