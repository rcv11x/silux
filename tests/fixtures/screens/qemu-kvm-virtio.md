## Inicio

QEMU Standard PC (Q35 + ICH9, 2009)
- Procesador: Intel Core i5-3210M · 2 núcleos · 2 hilos
- Gráfica: Virtio 1.0 GPU
- Memoria: 5.8 GiB
- Sistema: silux-pc · Arch Linux · Linux 7.3.8 · Hyprland · encendido 17 min

Máquina virtual · KVM
✓ Todo en orden: ningún servicio con fallos

### Procesador

18.7 %

### Gráfica

—
No se ha podido leer qué está haciendo (driver virtio_gpu).

### Memoria

2.0 GiB de 5.8 GiB
35 % ocupada
Aplicaciones 2.0 GiB · Caché 2.3 GiB · Buffers 4.7 MiB · Libre 1.5 GiB
Intercambio: 0 B de 2.9 GiB

### Almacenamiento

lectura 0 B/s escritura 0 B/s
98.4 GB libres · 107 GB en 1 unidad

### Red

↓ 0 B/s ↑ 0 B/s
ens18 · 192.168.1.120

## CPU

Intel Core i5-3210M
Máquina virtual · KVM · 2 núcleos · 2 hilos

> **Este equipo no lo expone**
> El hipervisor no expone la frecuencia del procesador.
> Quien gobierna el reloj es el anfitrión: dentro de una máquina virtual no hay cpufreq que leer.

> **Este equipo no lo expone**
> El hipervisor no expone la temperatura del procesador.

### 1 dato de este procesador no se puede leer en este equipo

* Consumo: Esta CPU no expone contadores de energía RAPL. Llegó con los Intel de 2011 (Sandy Bridge) y con los AMD Zen: los anteriores, los ARM y las máquinas virtuales no lo tienen.

- Uso: 18.7 % (carga 0.77)

### Núcleos lógicos

- CPU 0: 9.3 %
- CPU 1: 27.0 %

### Procesador

- Fabricante: Intel
- Especificación: Intel(R) Core(TM) i5-3210M CPU @ 2.50GHz
- Arquitectura: x86_64
- Nivel de x86-64: x86-64-v2
- Núcleos: 2
- Hilos: 2
- Virtualización: activa (VT-x), con el módulo KVM cargado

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

## Cachés

24.1 MiB de caché en total
4 cachés distintas sobre 2 núcleos y 2 hilos
L1 datos 64 KiB · L1 instr. 64 KiB · L2 8 MiB · L3 16 MiB
Las declara el hipervisor: no tienen por qué ser las del procesador de verdad.

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 2 | 64 KiB | 8 | 64 B | 64 | 1 hilo |
| L1 instr. | 32 KiB | 2 | 64 KiB | 8 | 64 B | 64 | 1 hilo |
| L2 | 4 MiB | 2 | 8 MiB | 16 | 64 B | 4096 | 1 hilo |
| L3 | 16 MiB | 1 | 16 MiB | 16 | 64 B | 16384 | 2 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

QEMU Standard PC (Q35 + ICH9, 2009)
Otro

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

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

- Identificación PCI: 82801IB (ICH9) LPC Interface Controller
- Puente del host: 82G33/G31/P35/P31 Express DRAM Controller

### Equipo

- Fabricante: QEMU
- Modelo: Standard PC (Q35 + ICH9, 2009)
- Versión: pc-q35-9.2

### Plataforma

- IOMMU: sin activar
- Virtualización: activa (VT-x), con el módulo KVM cargado
- Above 4G Decoding: activo (12 dispositivos lo usan)

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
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

## Gráficos

### Virtio 1.0 GPU

Red Hat

#### Por qué faltan algunos datos

* Esta gráfica no publica cuánto se usa su motor gráfico ni su motor de vídeo.
* Sin Vulkan: ningún driver instalado ve ninguna de las gráficas de este equipo.
* Sin OpenCL: no hay ningún driver instalado.
* Sin VA-API: su driver no da ningún códec.

#### Tarjeta

Es una gráfica emulada por el hipervisor: no tiene nombre en clave ni unidades de proceso que contar. virtio_gpu no da más datos de esta tarjeta.

- Fabricante: Red Hat
- Driver: virtio_gpu

##### Identificadores

- Identificador: 1AF4:1050
- Subsistema: 1AF4:1100
- Ranura PCI: 0000:00:01.0
- Nodo DRM: card1

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| OpenGL | 4.2 | 26.3.1-arch1.3 | GLSL 4.20 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| Virtual-1 | Red Hat QEMU Monitor | 1280 × 800 | 75 Hz |  | — |  |

## Almacenamiento

107 GB en 1 unidad
1 × Virtual · 7.9 GB ocupados
Ocupado 7.9 GB · Libre 98.4 GB · Reservado 1.1 GB
Unidad Todas las unidades
- Lectura: 0 B/s (sda)
- Escritura: 0 B/s (sda)
- Espacio libre: 98.4 GB (en 2 particiones)
- Temperatura: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| sda | QEMU HARDDISK | Virtual | 107 GB | 7.9 GB | — | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | vfat | /boot | 1.1 GB | 48.6 MB (5 %) | 1.0 GB |
| sda2 | btrfs | / | 106 GB | 7.9 GB (7 %) | 97.4 GB |

### sda · QEMU HARDDISK

Es un disco virtual: no tiene temperatura, horas, lo escrito ni desgaste propios, y lo que contestaría a un diagnóstico se lo inventa el hipervisor.

● Sin datos
Un disco virtual no tiene diagnóstico propio: lo tiene el disco del equipo que lo aloja.
Ocupado 7.9 GB · Libre 98.4 GB · Reservado 1.1 GB
- Modelo: QEMU HARDDISK
- Fabricante: QEMU
- Tipo: Virtual
- Conexión: virtio-scsi
- Capacidad: 107 GB

#### Firmware y sectores

- Firmware: 2.5+
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: none
- TRIM: lo admite · montado con discard

## Red

ens18 · 192.168.1.120
Red Hat Virtio network device
- Bajada: 0 B/s (ningún paquete descartado)
- Subida: 0 B/s (ningún paquete descartado)
- Recibido: 122 MB (83 739 paquetes)
- Enviado: 3.4 MB (41 670 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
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

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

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
1 tarjeta de sonido

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- QEMU USB Tablet · QEMU · dispositivo HID · 480 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| Placa base · sin códec | en la placa |

## Sistema

Arch Linux
Linux 7.3.8 · Hyprland · encendido 17 min

### Sistema operativo

Esta distribución no declara versión ni variante.

- Distribución: Arch Linux
- Identificador: arch
- Nombre del equipo: silux-pc
- Paquetes: 874 (pacman)
- Idioma y región: es_CO.UTF-8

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
- Archivos abiertos: 5202
- Servicios con fallos: ninguno
- Errores del kernel: 9 desde el arranque, de 3 tipos · 1 mensaje sin importancia

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| shpchp 0000:05:01.0: pci_hp_register failed with error -16 | 4 |
| shpchp 0000:05:01.0: Slot initialization failed | 4 |
| snd_hda_intel 0000:00:1b.0: no codecs found! | 1 |

### Mensajes del kernel sin importancia

El kernel los escribe como errores, pero no indican ningún fallo.

- virt/tdx: TDX not supported by the host platform
  - Normal: TDX es una función de los servidores de Intel para proteger máquinas virtuales. Este equipo no la tiene o está desactivada en la BIOS.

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

### Intercambio

- zram0 (en memoria): 0 B de 2.9 GiB · zstd · prioridad 100

### Arranque

- Gestor de arranque: systemd-boot 262.2-1-arch
- Entrada elegida: arch-linux.efi
- Firmware: — (Falta cuánto tardan el firmware y el cargador: systemd-boot 262.2-1-arch no lo publica, y el firmware tampoco.)
- Cargador: — (Falta cuánto tardan el firmware y el cargador: systemd-boot 262.2-1-arch no lo publica, y el firmware tampoco.)
- Kernel: 2.0 s
- Espacio de usuario: 4.2 s
- Línea de arranque: root=… zswap.enabled=0 rootflags=subvol=@ rw rootfstype=btrfs

## Rendimiento

Intel Core i5-3210M · 2 núcleos / 2 hilos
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

Sensores: 9 en 3 dispositivos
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
    - Recibido · 122 MB
    - Enviado · 3 MB

## Diagnóstico

**Datos que faltan:**

- `gpus.apis.vulkan` (biblioteca gráfica no disponible): Sin Vulkan: ningún driver instalado ve ninguna de las gráficas de este equipo.
- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `gpus.apis.vaapi` (biblioteca gráfica no disponible): Sin VA-API: su driver no da ningún códec. (vaapi=codecs)
- `cpu.clocks.current_hz` (este equipo no lo expone): El hipervisor no expone la frecuencia del procesador.
- `cpu.temp_c` (este equipo no lo expone): El hipervisor no expone la temperatura del procesador.
- `cpu.power` (este equipo no lo expone): Esta CPU no expone contadores de energía RAPL.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
