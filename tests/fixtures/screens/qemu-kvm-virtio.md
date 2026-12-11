## Inicio

QEMU Standard PC (Q35 + ICH9, 2009)
Arch Linux · Linux 7.3.8-arch1-1 · Hyprland · wayland · encendido 17 min
silux-pc · Máquina virtual · KVM

### Procesador

Intel Core i5-3210M
2 núcleos · 2 hilos
18.7 %

### Gráfica

Virtio 1.0 GPU

### Memoria

2.0 GiB de 5.8 GiB
35 % ocupada
Aplicaciones 2.0 GiB · Caché 2.3 GiB · Buffers 4.7 MiB · Libre 1.5 GiB

### Almacenamiento

107 GB en 1 unidad
1 × Virtual
98.4 GB libres
Ocupado 7.9 GB · Libre 98.4 GB · Reservado 1.1 GB

### Temperaturas

Sin sensores de temperatura

### Red

ens18 · 192.168.1.120
Red Hat Virtio network device
↓ 0 B/s ↑ 0 B/s

### Placa base

UEFI (64 bits)
BIOS 4.2025.02-4~bpo12+1 · 2025-07-10

## CPU

Intel Core i5-3210M
2 núcleos · 2 hilos · 1 socket
Máquina virtual · KVM · x86_64
- Uso: 19 % (carga 0.77)

### Núcleos lógicos

- CPU 0: 9.3 %
- CPU 1: 27.0 %

### Procesador

- Fabricante: Intel
- Especificación: Intel(R) Core(TM) i5-3210M CPU @ 2.50GHz
- Arquitectura: x86_64
- Núcleos: 2
- Hilos: 2
- Virtualización: VT-x · dentro de una máquina virtual

Es un procesador virtual: lo que declara lo decide el hipervisor, así que no se busca en la tabla de procesadores, que es de donde salen el nombre en clave, la tecnología y el encapsulado.

#### Identificación (CPUID)

- Familia: 6 (0x6)
- Modelo: 58 (0x3A)
- Stepping: 9
- Firma CPUID: 0x000306A9

### Jerarquía de caché

- L1 datos: 2 × 32 KiB, 8 vías línea 64 B · 1 hilo
- L1 instr.: 2 × 32 KiB, 8 vías línea 64 B · 1 hilo
- L2: 2 × 4 MiB, 16 vías línea 64 B · 1 hilo
- L3: 16 MiB, 16 vías línea 64 B · 2 hilos

### Juego de instrucciones

MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · AVX · AES-NI · CLMUL · RDRAND · VT-x
38 banderas detectadas por CPUID · 26 no destacadas

> **Este equipo no lo expone**
> El hipervisor no expone la frecuencia del procesador.
> Quien gobierna el reloj es el anfitrión: dentro de una máquina virtual no hay cpufreq que leer.

> **Este equipo no lo expone**
> El hipervisor no expone la temperatura del procesador.

> **Este equipo no lo expone**
> Esta CPU no expone contadores de energía RAPL.
> Llegó con los Intel de 2011 (Sandy Bridge) y con los AMD Zen: los anteriores, los ARM y las máquinas virtuales no lo tienen.

## Cachés

24.1 MiB de caché en total
4 cachés distintas sobre 2 núcleos y 2 hilos
L1 datos 64 KiB · L1 instr. 64 KiB · L2 8 MiB · L3 16 MiB
Las declara el hipervisor: no tienen por qué ser las del procesador de verdad.

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| NIVEL | TAMAÑO | Nº | TOTAL | VÍAS | LÍNEA | CONJUNTOS | COMPARTEN |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 2 | 64 KiB | 8 | 64 B | 64 | 1 hilo |
| L1 instr. | 32 KiB | 2 | 64 KiB | 8 | 64 B | 64 | 1 hilo |
| L2 | 4 MiB | 2 | 8 MiB | 16 | 64 B | 4096 | 1 hilo |
| L3 | 16 MiB | 1 | 16 MiB | 16 | 64 B | 16384 | 2 hilos |

### Vías y conjuntos

Una caché de N vías guarda cada dirección en uno de N sitios posibles. Más vías reducen los choques entre datos que compiten por el mismo conjunto, a costa de una búsqueda más cara.

### Línea

La unidad mínima que viaja entre memoria y caché. Leer un solo byte trae la línea entera, y por eso recorrer datos contiguos es mucho más rápido que saltar por la memoria.

## Placa base

QEMU Standard PC (Q35 + ICH9, 2009)
Otro
UEFI (64 bits)

### Placa base

- Chasis: Otro
- Fabricante del chasis: QEMU

Es una máquina virtual: no tiene placa base, y lo que se ve es lo que declara el hipervisor.

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: Proxmox distribution of EDK II
- Versión: 4.2025.02-4~bpo12+1
- Fecha: 2025-07-10
- Arranque seguro: desactivado
- TPM: no detectado

### Chipset

- Identificación PCI: 82801IB (ICH9) LPC Interface Controller
- Controlador de memoria: 82G33/G31/P35/P31 Express DRAM Controller

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

### Equipo

- Fabricante: QEMU
- Modelo: Standard PC (Q35 + ICH9, 2009)
- Versión: pc-q35-9.2

### Plataforma

- IOMMU: sin activar
- Virtualización: activa (VT-x), con el módulo KVM cargado
- Above 4G Decoding: activo · 12 dispositivos lo usan

### Dispositivos PCIe

| TIPO | DISPOSITIVO | ENLACE | MÁXIMO | DRIVER |
|---|---|---|---|---|
| Gráfica | Virtio 1.0 GPU | emulado |  | virtio-pci |
| Ethernet | Red Hat Virtio network device | emulado |  | virtio-pci |
| SATA | 82801IR/IO/IH (ICH9R/DO/DH) 6 port SATA Controller [AHCI mode] | emulado |  | ahci |
| USB | 82801I (ICH9 Family) USB UHCI Controller #4 | emulado |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #5 | emulado |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #6 | emulado |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB2 EHCI Controller #2 | emulado |  | ehci-pci |
| USB | 82801I (ICH9 Family) USB UHCI Controller #1 | emulado |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #2 | emulado |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #3 | emulado |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB2 EHCI Controller #1 | emulado |  | ehci-pci |
| Sonido | 82801I (ICH9 Family) HD Audio Controller | emulado |  | snd_hda_intel |

## Memoria

5.8 GiB utilizables
Memoria de una máquina virtual: no hay módulos que leer
Aplicaciones 2.0 GiB · Caché 2.3 GiB · Buffers 4.7 MiB · Libre 1.5 GiB
Disponible 3.7 GiB · intercambio 0 B de 2.9 GiB

#### Desglose del uso

- Total: 5.8 GiB
- Usada: 2.0 GiB (35 %)
- Disponible: 3.7 GiB
- Aplicaciones: 2.0 GiB
- Caché: 2.3 GiB
- Buffers: 4.7 MiB
- Compartida: 145.2 MiB
- Libre: 1.5 GiB
- Intercambio: 2.9 GiB
- Intercambio usado: 0 B (0 %)

### Última prueba de memoria

Sin medir todavía.

### Lo que falta necesita permisos

El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.

## Gráficos

### Virtio 1.0 GPU

Red Hat
virtio_gpu · Mesa 26.3.1 · principal

#### Ahora mismo

Esta gráfica no publica cuánto se usa su motor gráfico ni su motor de video.

#### Tarjeta

- Fabricante: Red Hat
- Ensamblada por: Red Hat
- Driver: virtio_gpu

Es una gráfica emulada por el hipervisor: no tiene nombre en clave ni unidades de proceso que contar. virtio_gpu no da más datos de esta tarjeta.

##### Identificadores

- Identificador: 1AF4:1050
- Subsistema: 1AF4:1100
- Ranura PCI: 0000:00:01.0
- Nodo DRM: card1

#### Bibliotecas gráficas

| API | VERSIÓN | DRIVER | DETALLE |
|---|---|---|---|
| OpenGL | 4.2 | 26.3.1-arch1.3 | GLSL 4.20 |

#### Monitores y salidas de video

| SALIDA | MONITOR | RESOLUCIÓN | REFRESCO | TAMAÑO | COLOR Y HDR | FABRICADO |
|---|---|---|---|---|---|---|
| Virtual-1 | Red Hat QEMU Monitor | 1280 × 800 | 75 Hz |  | — |  |

> **Bibliotecas gráficas que no contestaron**
> Sin OpenCL: no hay ningún driver instalado. VA-API: su driver no da ningún códec.

## Almacenamiento

107 GB en 1 unidad
7.9 GB ocupados en 2 particiones montadas
1 × Virtual
Ocupado 7.9 GB · Libre 98.4 GB · Reservado 1.1 GB
Unidad Todas las unidades
- Leyendo: 0 B/s (suma de 1 unidad)
- Escribiendo: 0 B/s (suma de 1 unidad)
- Espacio libre: 98.4 GB (en 2 particiones)
- Más caliente: — (ningún disco publica su temperatura)

### Unidades

| UNIDAD | MODELO | TIPO | CAPACIDAD | OCUPADO | TEMPERATURA | LEYENDO | ESCRIBIENDO |
|---|---|---|---|---|---|---|---|
| sda | QEMU HARDDISK | Virtual | 107 GB | 7.9 GB | — | 0 B/s | 0 B/s |

### Particiones montadas

| PARTICIÓN | SISTEMA | MONTADA EN | TAMAÑO | USADO | LIBRE |
|---|---|---|---|---|---|
| sda1 | vfat | /boot | 1.1 GB | 48.6 MB (4 %) | 1.0 GB |
| sda2 | btrfs | / | 106 GB | 7.9 GB (7 %) | 97.4 GB |

### sda · QEMU HARDDISK

● Sin datos
Un disco virtual no tiene diagnóstico propio: lo tiene el disco del equipo que lo aloja.
Ocupado 7.9 GB · Libre 98.4 GB · Reservado 1.1 GB
- Modelo: QEMU HARDDISK
- Fabricante: QEMU
- Tipo: Virtual
- Conexión: virtio-scsi
- Capacidad: 107 GB

Es un disco virtual: no tiene temperatura, horas, lo escrito ni desgaste propios, y lo que contestaría a un diagnóstico se lo inventa el hipervisor.

#### Firmware y sectores

- Firmware: 2.5+
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: none
- TRIM: lo admite · montado con discard

## Red

ens18 · 192.168.1.120
Red Hat Virtio network device
puerta 192.168.1.1 · 1 de 1 activa
- Bajando: 0 B/s (ninguno descartado)
- Subiendo: 0 B/s
- Recibido: 122 MB (83 739 paquetes)
- Enviado: 3.4 MB (41 670 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| INTERFAZ | BAJANDO | SUBIENDO | RECIBIDO | ENVIADO | PAQUETES | DESCARTADOS |
|---|---|---|---|---|---|---|
| ens18 | 0 B/s | 0 B/s | 122 MB | 3.4 MB | 125 409 | 0 |

### ens18

- Estado: activa
- Tipo: Ethernet
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: virtio_net
- Modelo: Red Hat Virtio network device
- Ranura PCI: 0000:06:12.0

### Interfaces virtuales

| INTERFAZ | BAJANDO | SUBIENDO | RECIBIDO | ENVIADO | PAQUETES | DESCARTADOS |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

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

1 dispositivo USB
1 tarjeta de sonido · 0 cámaras · sin Bluetooth

### USB

*DISPOSITIVO · FABRICANTE · QUÉ ES · VELOCIDAD*
- QEMU USB Tablet · QEMU · mando o dispositivo de entrada · Alta velocidad · 480 Mb/s

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

### Sonido

| TARJETA | DÓNDE |
|---|---|
| Placa base · sin códec | en la placa |

### Cámaras

Este equipo no tiene ninguna cámara.

### Bluetooth

Este equipo no tiene adaptador Bluetooth.

## Sistema

Arch Linux
silux-pc · encendido 17 min
Linux 7.3.8-arch1-1 · Hyprland · wayland

### Sistema operativo

- Distribución: Arch Linux
- Identificador: arch
- Nombre del equipo: silux-pc
- Paquetes: 874 (pacman)
- Idioma y región: es_CO.UTF-8

Esta distribución no declara versión ni variante.

### Kernel y entorno

- Kernel: Linux 7.3.8-arch1-1
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Sun, 06 Dec 2026 12:15:27 +0000 · gcc 16.2.1
- Init: systemd
- Escritorio: Hyprland 0.57.2
- Sesión: wayland
- Shell: bash
- Control de acceso: ninguno
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 17 min
- Carga media: 0.77 · 0.96 · 0.55 (de 2 hilos)
- Procesos: 184
- Hilos: 556
- Archivos abiertos: 5 202
- Servicios con fallos: ninguno
- Errores del kernel: 10 desde el arranque, de 4 tipos

### Errores del kernel desde el arranque

| MENSAJE | VECES |
|---|---|
| shpchp 0000:05:01.0: pci_hp_register failed with error -16 | 4 |
| shpchp 0000:05:01.0: Slot initialization failed | 4 |
| virt/tdx: TDX not supported by the host platform | 1 |
| snd_hda_intel 0000:00:1b.0: no codecs found! | 1 |

### Vulnerabilidades del procesador

- Conocidas por este kernel: 19
- No afectan a este procesador: 11
- Mitigadas: 5
- Sin mitigar: 2
- Sin saber (el kernel no lo sabe): 1

#### Las que afectan a este procesador, como las describe el kernel

- indirect_target_selection: Mitigation: Aligned branch/return thunks
- l1tf: Mitigation: PTE Inversion; VMX: flush not necessary, SMT disabled
- mds: Vulnerable: Clear CPU buffers attempted, no microcode; SMT Host state unknown
- meltdown: Mitigation: PTI
- spec_store_bypass: Vulnerable
- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Retpolines; STIBP: disabled; RSB filling; PBRSB-eIBRS: Not affected; BHI: Retpoline
- srbds: Unknown: Dependent on hypervisor status

### Intercambio

- zram0 (en memoria): 0 B de 2.9 GiB · zstd · comprime 64.0 a 1 · prioridad 100

### Arranque

- Gestor de arranque: systemd-boot 262.2-1-arch
- Entrada elegida: arch-linux.efi
- Kernel: 2.0 s
- Espacio de usuario: 4.2 s
- Línea de arranque: root=… zswap.enabled=0 rootflags=subvol=@ rw rootfstype=btrfs

Falta cuánto tardan el firmware y el cargador: systemd-boot 262.2-1-arch no lo publica, y el firmware tampoco.

## Rendimiento

Intel Core i5-3210M · 2 núcleos / 2 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (2 hilos) · Duración: Estándar (5 min)
5 minutos con los 2 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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

SENSORES · 9 en 3 dispositivos
*Sensor · Actual*
- Intel Core i5-3210M
  - Uso
    - Total · 18.7 %
    - CPU 0 · 9.3 %
    - CPU 1 · 27.0 %
- Memoria
  - Uso
    - RAM usada · 35.1 %
    - Intercambio usado · 0.0 %
- Red (ens18)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 122.0 MB
    - Enviado · 3.0 MB

## Diagnóstico

**Datos que faltan:**

- `gpus.apis.failed` (bibliotecas gráficas que no contestaron): Sin OpenCL: no hay ningún driver instalado. VA-API: su driver no da ningún códec. (opencl=platforms, vaapi=codecs)
- `cpu.clocks.current_hz` (este equipo no lo expone): El hipervisor no expone la frecuencia del procesador.
- `cpu.temp_c` (este equipo no lo expone): El hipervisor no expone la temperatura del procesador.
- `cpu.power` (este equipo no lo expone): Esta CPU no expone contadores de energía RAPL.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
