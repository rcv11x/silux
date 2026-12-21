## Inicio

MSI A320M-A PRO (MS-7C51)
Arch Linux · Linux 7.3.5-arch1-1 · KDE · wayland · encendido 5 min
silux-pc

> **Faltan 5 datos que necesitan permisos de administrador**
> Reloj base del procesador
> Detalle de los módulos de memoria
> Salud de los discos
> Consumo del procesador
> Voltaje del procesador

### Procesador

AMD Athlon 3000G
2 núcleos · 4 hilos · Athlon (Picasso)
5.9 % 2.91 GHz 27.8 °C

### Gráfica

AMD Radeon Vega 3 Graphics
integrada · DDR4 · 3 unidades de cómputo
0.0 % 27.0 °C

### Memoria

1.6 GiB de 3.3 GiB
50 % ocupada
Aplicaciones 1.4 GiB · Caché 1.6 GiB · Buffers 66.2 MiB · Libre 203.6 MiB

### Almacenamiento

624 GB en 2 unidades
1 × HDD · 1 × Memoria flash
518 GB libres
Ocupado 71.9 GB · Libre 518 GB · Reservado 34.0 GB

### Temperaturas

Procesador 27.8 °C
lo más caliente ahora

### Red

enp37s0 · 192.168.1.120
Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller · 1 Gb/s · dúplex completo
↓ 0 B/s ↑ 0 B/s

### Placa base

AMD A320
BIOS 1.30 · 2019-11-08
UEFI (64 bits)

## CPU

AMD Athlon 3000G
2 núcleos · 4 hilos · 1 socket
Athlon (Picasso) · AM4 · GF 12LP · x86_64
Hace falta elevar permisos
Faltan 3 datos que necesitan permisos de administrador
El reloj base lo dice el propio procesador, y leerlo pide permisos.
El consumo del procesador se lee con permisos de administrador.
El voltaje del núcleo se lee con permisos de administrador.

> **Este equipo no lo expone**
> Este procesador no tiene driver de frecuencia (cpufreq).
> Pasa cuando el firmware no le da al sistema los estados de frecuencia —en algunas placas, con Cool'n'Quiet o SpeedStep desactivados en la BIOS— o cuando su driver no ha cargado; desde aquí no se distingue cuál de las dos. Sin él, el sistema no cambia la frecuencia del procesador.

#### 1 dato de este procesador no se puede leer en este equipo

Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).
- Frecuencia: 2.91 GHz
- Uso: 6 % (carga 1.39)
- Temperatura: 27.8 °C
- Consumo: (necesita permisos)

### Núcleos lógicos

- CPU 0: 3.49 GHz · 17.8 %
- CPU 1: 2.33 GHz · 1.0 %
- CPU 2: 3.48 GHz · 1.0 %
- CPU 3: 2.33 GHz · 4.0 %

### Procesador

- Fabricante: AMD
- Especificación: AMD Athlon 3000G with Radeon Vega Graphics
- Nombre en clave: Athlon (Picasso)
- Tecnología: GF 12LP
- Encapsulado: AM4
- Arquitectura: x86_64
- Núcleos: 2
- Hilos: 4 (SMT activo)
- Virtualización: AMD-V (soportada)
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 23 (0x17)
- Modelo: 24 (0x18)
- Stepping: 1
- Firma CPUID: 0x00810F81
- Microcódigo: 0x8108109

### Relojes

- Frecuencia: 2.91 GHz
- Base: (necesita permisos)
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)

Sin driver de frecuencia no hay gobernador, preferencia de energía, ni mínima o máxima del kernel. La de cada hilo es la efectiva que mide el propio procesador (APERF/MPERF) mientras trabaja; un hilo en reposo da la nominal. Este procesador no tiene turbo: su frecuencia más alta es la base.

### Jerarquía de caché

- L1 datos: 2 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 2 × 64 KiB, 4 vías línea 64 B · 2 hilos
- L2: 2 × 512 KiB, 8 vías línea 64 B · 2 hilos
- L3: 4 MiB, 16 vías línea 64 B · 4 hilos

### Juego de instrucciones

SMT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · SSE4A · AVX · AVX2 · FMA3 · AES-NI · SHA · CLMUL · BMI1 · BMI2 · ADX · RDRAND · RDSEED · AMD-V
52 banderas detectadas por CPUID · 31 no destacadas

## Cachés

5.2 MiB de caché en total
4 cachés distintas sobre 2 núcleos y 4 hilos
L1 datos 64 KiB · L1 instr. 128 KiB · L2 1 MiB · L3 4 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 2 | 64 KiB | 8 | 64 B | 64 | 2 hilos |
| L1 instr. | 64 KiB | 2 | 128 KiB | 4 | 64 B | 256 | 2 hilos |
| L2 | 512 KiB | 2 | 1 MiB | 8 | 64 B | 1024 | 2 hilos |
| L3 | 4 MiB | 1 | 4 MiB | 16 | 64 B | 4096 | 4 hilos |

### Vías y conjuntos

Una caché de N vías guarda cada dirección en uno de N sitios posibles. Más vías reducen los choques entre datos que compiten por el mismo conjunto, a costa de una búsqueda más cara.

### Línea

La unidad mínima que viaja entre memoria y caché. Leer un solo byte trae la línea entera, y por eso recorrer datos contiguos es mucho más rápido que saltar por la memoria.

## Placa base

MSI A320M-A PRO (MS-7C51)
Sobremesa
AMD A320 · UEFI (64 bits)
Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

### Placa base

- Fabricante: MSI
- Modelo: A320M-A PRO (MS-7C51)
- Revisión: 1.0
- Chasis: Sobremesa
- Fabricante del chasis: MSI

Es una placa suelta: el firmware no describe un equipo de marca.

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: AMI
- Versión: 1.30
- Fecha: 2019-11-08
- Revisión de la BIOS: 5.14
- Arranque seguro: desactivado
- TPM: no detectado

### Chipset

- Chipset: AMD A320
- Identificación PCI: FCH LPC Bridge
- Puente del host: Raven/Raven2 Root Complex

### Plataforma

- IOMMU: activa · 11 grupos
- Códec de sonido: Realtek ALC892

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | AMD Radeon Vega 3 Graphics | en el procesador |  | amdgpu |
| Ethernet | Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| SATA | A320 Chipset SATA Controller [AHCI mode] | en la placa |  | ahci |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| USB | A320 USB 3.1 XHCI Host Controller | en la placa |  | xhci_hcd |
| USB | Raven2 USB 3.1 | en el procesador |  | xhci_hcd |
| Sonido | Raven/Raven2/Fenghuang HDMI/DP Audio Controller | en el procesador |  | snd_hda_intel |
| Sonido | Ryzen HD Audio Controller | en el procesador |  | snd_hda_intel |

## Memoria

4 GiB instalados · 3.3 GiB utilizables · 512 MiB para la gráfica integrada
1 módulo leído de su chip SPD, catalogado a 2400 MT/s · el zócalo y a cuánto va, con permisos
El módulo de arriba sale de su propio chip SPD, que se lee sin permisos. En qué zócalo va, cuántos quedan libres y a qué velocidad lo ha puesto la BIOS están en la tabla SMBIOS, que el kernel reserva al administrador.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.
DDR4 · 2400 MT/s
Aplicaciones 1.4 GiB · Caché 1.6 GiB · Buffers 66.2 MiB · Libre 203.6 MiB
Disponible 1.6 GiB · sin intercambio

#### Desglose del uso

- Total: 3.3 GiB
- Usada: 1.6 GiB (50 %)
- Disponible: 1.6 GiB
- Aplicaciones: 1.4 GiB
- Caché: 1.6 GiB
- Buffers: 66.2 MiB
- Compartida: 53.3 MiB
- Libre: 203.6 MiB
- Intercambio: sin swap

#### 1 dato de la memoria no se puede leer en este equipo

Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Módulo 1

- Zócalo: (necesita permisos)
- Fabricante: Ramaxel Technology
- Chips: Micron
- Referencia: RMUA5120MB86H9F2400
- Tipo: DDR4
- Capacidad: 4 GiB
- Catalogado a: 2400 MT/s
- Funcionando a: (necesita permisos)
- Rangos: 1
- Voltaje: 1.20 V · nominal del SPD
- Formato: UDIMM
- Fabricado: semana 38 de 2016
- Banco: (necesita permisos)

### Perfiles y temporizaciones

Lo que cada módulo declara en su chip SPD; a cuánto va de verdad lo decide la BIOS. El SPD es un chip que lleva cada módulo con sus características. Estos módulos no traen perfiles rápidos: la velocidad más alta que declaran es la de JEDEC, y a cuál van de verdad lo decide la BIOS.

| Perfil | Velocidad | CL | Latencia | tRCD | tRP | tRAS | tRC | Voltaje |
|---|---|---|---|---|---|---|---|---|
| Módulo 1 · JEDEC | 2400 MT/s | 17 | 13.75 ns | 17 | 17 | 39 | 55 | 1.20 V |

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### AMD Radeon Vega 3 Graphics

Picasso/Raven 2 · en el procesador
amdgpu · Mesa 26.3.1 · 512 MiB · 3 CU · integrada · principal
- Uso: 0 %
- Frecuencia: 400 MHz (memoria 933 MHz)
- Temperatura: 27.0 °C (la de la CPU)

#### Ahora mismo

- Memoria de vídeo: 372.4 MiB de 512 MiB · 73 %
- Render / 3D: 0 %

Esta gráfica no publica cuánto se usa su motor de vídeo.

#### Tarjeta

- Fabricante: AMD
- Nombre en clave: Picasso/Raven 2
- Driver: amdgpu
- Versión del driver: Mesa 26.3.1
- Unidades de proceso: 3 unidades de cómputo
- ROPs (unidades de salida de render): 4
- Motores de sombreado: 1
- Unidades de sombreado: 192
- Unidades de texturas: 12
- Cálculo FP32: 422 GFLOPS
- Relleno de píxeles: 4.4 Gpíxeles/s
- Relleno de texturas: 13.2 Gtexels/s

Se calculan, no se leen: unidades de sombreado, unidades de texturas, cálculo FP32, relleno de píxeles y relleno de texturas, con el reloj de 1.10 GHz.

##### Identificadores

- Identificador: 1002:15D8
- Subsistema: 1462:7C51
- Ranura PCI: 0000:29:00.0
- Nodo DRM: card1
- BIOS de vídeo: 113-RAVEN2-115
- Versión de la BIOS de vídeo: 016.002.000.010.000000 · 2019-04-25

#### Memoria de vídeo

Una integrada no tiene Resizable BAR: el procesador ya ve toda su memoria.

- Total: 512 MiB
- Tipo: DDR4
- Bus: 64 bits
- Ancho de banda: 19 GB/s
- Tasa de datos: 2.4 Gb/s
- Visible por la CPU: 512 MiB
- Chips: — (amdgpu no da más datos de su memoria.)
- RAM del sistema (GTT): 139.8 MiB de 1.6 GiB

#### Relojes y enlace

Va dentro del procesador: el enlace PCIe que publica el kernel es interno, no el de una ranura.

- Núcleo: 400 MHz
- Núcleo (máximo): 1.10 GHz
- Memoria: 933 MHz · 1.9 Gb/s efectivos
- Memoria (máximo): 1200 MHz · 2.4 Gb/s efectivos
- SoC: — (amdgpu no da más relojes.)
- Perfil de rendimiento: auto

##### Para expertos

- Escalones del núcleo: 200 · ▸400 · 1100 MHz
- Escalones de la memoria: 400 · ▸933 · 1067 · 1200 MHz
- Perfil de energía: por defecto (BOOTUP_DEFAULT)
- OverDrive: activado: el driver deja cambiar relojes y voltajes
- Valores de OverDrive: núcleo 200–1100 MHz

▸ marca el escalón en uso.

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
| Vulkan | 1.4.363 | radv (Mesa 26.3.1) | — |
| OpenGL | 4.6 | radeonsi (Mesa 26.3.1) | GLSL 4.60 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| HDMI-A-1 | BLUSENS TV | 1920 × 1080 | 60 Hz | ≈ 46" | — | semana 6 de 2012 |

2 salidas libres: DP-1, DVI-D-1

## Almacenamiento

624 GB en 2 unidades
71.9 GB ocupados en 3 particiones montadas
1 × HDD · 1 × Memoria flash
Ocupado 71.9 GB · Libre 518 GB · Reservado 34.0 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante que se lanza solo sabe pedir diagnóstico y leer unas tablas del sistema: no ejecuta órdenes ni escribe nada.

> **Falta un driver del kernel**
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Unidad Todas las unidades
- Leyendo: 0 B/s (suma de 2 unidades)
- Escribiendo: 8.4 MB/s (suma de 2 unidades)
- Espacio libre: 518 GB (en 3 particiones)
- Más caliente: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Leyendo | Escribiendo |
|---|---|---|---|---|---|---|---|
| sda | WDC WD5000LPVX-0 | HDD | 500 GB | 8.3 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 8.4 MB/s |
| sdb | DataTraveler 3.0 | Memoria flash | 124 GB | 63.6 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | vfat | /boot | 1.1 GB | 84.2 MB (8 %) | 987 MB |
| sda2 | ext4 | / | 499 GB | 8.2 GB (2 %) | 457 GB |
| sdb1 | exfat | /media/unidad1 | 124 GB | 63.6 GB (51 %) | 60.1 GB |

### sda · WDC WD5000LPVX-0

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 8.3 GB · Libre 458 GB · Reservado 34.0 GB
- Modelo: WDC WD5000LPVX-0
- Fabricante: Western Digital
- Tipo: HDD
- Conexión: SATA
- Capacidad: 500 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: — (Un disco de platos no tiene «vida restante»: es el desgaste de las celdas de un SSD.)

#### Firmware y sectores

- Firmware: 1A01
- Sector lógico: 512 B
- Sector físico: 4096 B
- Planificador: mq-deadline

### sdb · DataTraveler 3.0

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
- Planificador: mq-deadline

## Red

enp37s0 · 192.168.1.120
Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller · 1 Gb/s · dúplex completo
puerta 192.168.1.1 · 1 de 1 activa
- Bajando: 0 B/s (7 paquetes descartados)
- Subiendo: 0 B/s
- Recibido: 231 kB (621 paquetes)
- Enviado: 74.0 kB (454 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| enp37s0 | 0 B/s | 0 B/s | 231 kB | 74.0 kB | 1075 | 7 |

### enp37s0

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
- Ranura PCI: 0000:25:00.0

### Interfaces virtuales

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 3.6 kB | 3.6 kB | 64 | 0 |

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
2 tarjetas de sonido · 0 cámaras · sin Bluetooth

### USB

*Dispositivo · Fabricante · Qué es · Velocidad*
- DataTraveler 100 G3/G4/SE9 G2/50 Kyson · Kingston · almacenamiento · 480 Mb/s
- Dispositivo USB 248a:8514 · teclado y ratón · 12 Mb/s
- Dispositivo USB c0f4:0201 · teclado · 1.5 Mb/s

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

### Sonido

| Tarjeta | Dónde |
|---|---|
| HDMI · AMD Radeon Vega 3 Graphics | en el procesador |
| Placa base · Realtek ALC892 | en la placa |

### Cámaras

Este equipo no tiene ninguna cámara.

### Bluetooth

Este equipo no tiene adaptador Bluetooth.

## Sistema

Arch Linux
silux-pc · encendido 5 min
Linux 7.3.5-arch1-1 · KDE · wayland

### Sistema operativo

- Distribución: Arch Linux
- Identificador: arch
- Nombre del equipo: silux-pc

Esta distribución no declara versión ni variante.

### Kernel y entorno

- Kernel: Linux 7.3.5-arch1-1
- Arquitectura: x86_64
- Compilación: #1 SMP PREEMPT_DYNAMIC Tue, 17 Nov 2026 22:28:33 +0000 · gcc 16.2.1
- Init: systemd
- Escritorio: KDE
- Sesión: wayland
- Shell: bash
- Gráficos: Mesa 26.3.1
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 5 min
- Carga media: 1.39 · 1.03 · 0.47 (de 4 hilos)
- Procesos: 244
- Hilos: 515
- Archivos abiertos: 6790

### Vulnerabilidades del procesador

- Conocidas por este kernel: 19
- No afectan a este procesador: 13
- Mitigadas: 6
- Sin mitigar: ninguna

#### Las que afectan a este procesador, como las describe el kernel

- retbleed: Mitigation: untrained return thunk; SMT vulnerable
- spec_rstack_overflow: Mitigation: Safe RET
- spec_store_bypass: Mitigation: Speculative Store Bypass disabled via prctl
- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Retpolines; IBPB: conditional; STIBP: disabled; RSB filling; PBRSB-eIBRS: Not affected; BHI: Not affected
- vmscape: Mitigation: IBPB before exit to userspace

### Intercambio

- Intercambio: no hay

### Arranque

- Gestor de arranque: systemd-boot 262.2-1-arch
- Entrada elegida: arch-linux.efi
- Firmware: 13.2 s
- Cargador: 7.0 s
- Kernel: 8.5 s
- Espacio de usuario: 14.5 s
- Total: 43.2 s
- Línea de arranque: root=… rw rootfstype=ext4

## Rendimiento

AMD Athlon 3000G · 2 núcleos / 4 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (4 hilos) · Duración: Estándar (5 min)
5 minutos con los 4 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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

Sensores: 21 en 4 dispositivos
*Sensor · Actual*
- AMD Athlon 3000G
  - Temperaturas
    - Tctl · 27.8 °C
  - Uso
    - Total · 5.9 %
    - CPU 0 · 17.8 %
    - CPU 1 · 1.0 %
    - CPU 2 · 1.0 %
    - CPU 3 · 4.0 %
  - Relojes
    - CPU 0 · 3491 MHz
    - CPU 1 · 2332 MHz
    - CPU 2 · 3482 MHz
    - CPU 3 · 2333 MHz
- Memoria
  - Uso
    - RAM usada · 49.7 %
- AMD Radeon Vega 3 Graphics
  - Temperaturas
    - Paquete · 27.0 °C
  - Uso
    - Uso del núcleo · 0.0 %
    - Memoria de vídeo · 72.7 %
  - Relojes
    - Núcleo · 400 MHz
  - Ocupación
    - Memoria de vídeo · 372.0 MiB
    - RAM del sistema (GTT) · 140.0 MiB
- Red (enp37s0)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 0.0 MB
    - Enviado · 0.0 MB

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- Super I/O: ventiladores, voltajes de la placa y temperaturas del chipset
  `sudo sensors-detect`
- `drivetemp`: la temperatura de los discos SATA
  `sudo modprobe drivetemp`

**Datos que faltan:**

- `cpu.clocks.base_hz` (requiere permisos de administrador): El reloj base lo dice el propio procesador, y leerlo pide permisos.
- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `cpu.clocks.driver` (este equipo no lo expone): Este procesador no tiene driver de frecuencia (cpufreq).
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (requiere permisos de administrador): El consumo del procesador se lee con permisos de administrador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
