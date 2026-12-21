## Inicio

Dell Latitude E6400
Debian GNU/Linux 13 (trixie) · Linux 5.10.240-antix.1-amd64-smp · icewm · x11 · encendido 3 min
silux-pc

> **Faltan 3 datos que necesitan permisos de administrador**
> Detalle de los módulos de memoria
> Encapsulado del procesador
> Salud de los discos

### Procesador

Intel Core2 Duo P8400
2 núcleos · 2 hilos · Core 2 Duo (Penryn-3M)
606 MHz 34.0 °C

### Gráfica

Quadro NVS 160M
PCIe 1.0 × 16
49.0 °C

### Memoria

726.7 MiB de 3.8 GiB
19 % ocupada
Aplicaciones 420.8 MiB · Caché 414.2 MiB · Buffers 39.1 MiB · Libre 3.0 GiB

### Almacenamiento

740 GB en 2 unidades
1 × SSD · 1 × HDD
530 GB libres
Ocupado 136 GB · Libre 530 GB · Reservado 49.4 GB · Sin montar 24.0 GB

### Temperaturas

Gráfica 49.0 °C
a 46 °C de su límite (95 °C, aviso)

### Red

wlan1 · 192.168.1.120
Intel WiFi Link 5100
↓ 0 B/s ↑ 0 B/s

### Placa base

Portátil
BIOS A34 · 2013-06-04
BIOS heredada

## CPU

Intel Core2 Duo P8400
2 núcleos · 2 hilos · 1 socket
Core 2 Duo (Penryn-3M) · 45 nm · x86_64
Hace falta elevar permisos
Esta versión de Silux no tiene el encapsulado de «Core 2 Duo (Penryn-3M)».
Con permisos se lee de la tabla del firmware (SMBIOS), que suele decirlo.

#### 3 datos de este procesador no se pueden leer en este equipo

Voltaje: Este procesador no publica el voltaje del núcleo. Los Intel anteriores a la segunda generación de Core no lo publican.
Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).
Consumo: Esta CPU no expone contadores de energía RAPL. Llegó con los Intel de 2011 (Sandy Bridge) y con los AMD Zen: los anteriores, los ARM y las máquinas virtuales no lo tienen.
- Frecuencia: 0.61 GHz (800 MHz – 2.27 GHz)
- Uso: —
- Temperatura: 34.0 °C

### Núcleos lógicos

- CPU 0: 607 MHz  34°
- CPU 1: 605 MHz  34°

### Potencia y reposo

- Frenos por temperatura: ninguno desde el arranque

### Procesador

- Fabricante: Intel
- Especificación: Intel(R) Core(TM)2 Duo CPU P8400 @ 2.26GHz
- Nombre en clave: Core 2 Duo (Penryn-3M)
- Tecnología: 45 nm
- Encapsulado: (necesita permisos)
- Arquitectura: x86_64
- Núcleos: 2
- Hilos: 2
- Virtualización: VT-x (soportada)
- Voltaje: — (Este procesador no publica el voltaje del núcleo. Los Intel anteriores a la segunda generación de Core no lo publican.)

#### Identificación (CPUID)

- Familia: 6 (0x6)
- Modelo: 23 (0x17)
- Stepping: 6
- Firma CPUID: 0x00010676
- Microcódigo: 0x610

### Relojes

- Frecuencia: 606 MHz
- Base: 2.26 GHz
- Mínima: 800 MHz
- Máxima (kernel): 2.27 GHz
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)
- Driver: acpi-cpufreq
- Gobernador: schedutil

Este procesador no tiene turbo: su frecuencia más alta es la base. acpi-cpufreq no ofrece preferencia de energía: la dan intel_pstate en modo activo con HWP y amd-pstate en modo activo.

### Jerarquía de caché

- L1 datos: 2 × 32 KiB, 8 vías línea 64 B · 1 hilo
- L1 instr.: 2 × 32 KiB, 8 vías línea 64 B · 1 hilo
- L2: 3 MiB, 12 vías línea 64 B · 2 hilos

### Juego de instrucciones

MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · VT-x
26 banderas detectadas por CPUID · 19 no destacadas

## Cachés

3.1 MiB de caché en total
3 cachés distintas sobre 2 núcleos y 2 hilos
L1 datos 64 KiB · L1 instr. 64 KiB · L2 3 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 2 | 64 KiB | 8 | 64 B | 64 | 1 hilo |
| L1 instr. | 32 KiB | 2 | 64 KiB | 8 | 64 B | 64 | 1 hilo |
| L2 | 3 MiB | 1 | 3 MiB | 12 | 64 B | 4096 | 2 hilos |

### Vías y conjuntos

Una caché de N vías guarda cada dirección en uno de N sitios posibles. Más vías reducen los choques entre datos que compiten por el mismo conjunto, a costa de una búsqueda más cara.

### Línea

La unidad mínima que viaja entre memoria y caché. Leer un solo byte trae la línea entera, y por eso recorrer datos contiguos es mucho más rápido que saltar por la memoria.

## Placa base

Dell Latitude E6400
Portátil
BIOS heredada
Si el firmware lo dice, el nombre de cada ranura («PCIEX16», «M2A_CPU») sale al dar permisos.

### Placa base

- Fabricante: Dell
- Modelo: 0TN284
- Chasis: Portátil
- Fabricante del chasis: Dell

El firmware de esta placa no dice su revisión.

### Firmware

- Tipo: BIOS heredada
- Fabricante: Dell
- Versión: A34
- Fecha: 2013-06-04
- Revisión de la BIOS: 3.4
- TPM: no detectado

Con BIOS heredada no hay arranque seguro: es cosa de UEFI.

### Chipset

- Identificación PCI: ICH9M-E LPC Interface Controller
- Puente del host: Mobile 4 Series Chipset Memory Controller Hub

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

### Equipo

- Fabricante: Dell
- Modelo: Latitude E6400

### Plataforma

- IOMMU: sin activar
- Códec de sonido: IDT 92HD71B7X

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | Quadro NVS 160M | PCIe 1.0 × 16 | PCIe 1.0 × 16 | nouveau |
| Ethernet | Intel 82567LM Gigabit Network Connection | en la placa |  | e1000e |
| Wi-Fi | Qualcomm Atheros AR242x / AR542x Wireless Network Adapter (PCI-Express) | PCIe 1.0 × 1 | PCIe 1.0 × 1 | ath5k |
| Wi-Fi | Intel WiFi Link 5100 | PCIe 1.0 × 1 | PCIe 1.0 × 1 | iwlwifi |
| SATA | 82801 Mobile SATA Controller [RAID mode] | en la placa |  | ahci |
| USB | 82801I (ICH9 Family) USB UHCI Controller #4 | en la placa |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #5 | en la placa |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #6 | en la placa |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB2 EHCI Controller #2 | en la placa |  | ehci-pci |
| USB | 82801I (ICH9 Family) USB UHCI Controller #1 | en la placa |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #2 | en la placa |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB UHCI Controller #3 | en la placa |  | uhci_hcd |
| USB | 82801I (ICH9 Family) USB2 EHCI Controller #1 | en la placa |  | ehci-pci |
| Sonido | 82801I (ICH9 Family) HD Audio Controller | en la placa |  | snd_hda_intel |

## Memoria

3.8 GiB utilizables
El detalle por módulo necesita permisos de administrador
El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante que se lanza solo sabe leer esa tabla y unos registros del procesador: no ejecuta órdenes ni escribe nada.
Aplicaciones 420.8 MiB · Caché 414.2 MiB · Buffers 39.1 MiB · Libre 3.0 GiB
Disponible 3.1 GiB · intercambio 0 B de 5.7 GiB

#### Desglose del uso

- Total: 3.8 GiB
- Usada: 726.7 MiB (19 %)
- Disponible: 3.1 GiB
- Aplicaciones: 420.8 MiB
- Caché: 414.2 MiB
- Buffers: 39.1 MiB
- Compartida: 14.6 MiB
- Libre: 3.0 GiB
- Intercambio: 5.7 GiB
- Intercambio usado: 0 B (0 %)

En este equipo la memoria la controla el chipset de la placa, no el procesador: hasta qué velocidad llega lo decide la placa.

> **Este equipo no lo expone**
> No se puede leer el chip SPD de los módulos.
> El kernel no ha registrado ningún chip SPD en el bus de la memoria.
> Sin un chip registrado no hay driver que cargar: cargar ee1004 o spd5118 no cambiaría nada.

#### 1 dato de la memoria no se puede leer en este equipo

Este equipo no publica cuánto tráfico mueve el controlador de memoria. En este equipo el controlador de memoria está en el chipset, no en el procesador, y el kernel no tiene ese contador para él.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

> **Falta un paquete del sistema**
> Falta pnp.ids: cada monitor sale con el código de su fabricante.
> Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.

### Quadro NVS 160M

Dell · G98M · PCIe 1.0 × 16
nouveau · Mesa 25.0.7 · principal

> **Con nouveau, el driver libre**
> nouveau no da las frecuencias, el consumo ni el uso de la tarjeta.
> Para jugar y ver todos los datos, el driver propietario de NVIDIA, si tu tarjeta aún lo admite: de él salen los relojes, los vatios y los recortes. Con nouveau quedan la temperatura y el enlace PCIe.

- Temperatura: 49.0 °C

#### Ahora mismo

Esta gráfica no publica cuánto se usa su motor gráfico, su decodificador de vídeo ni su codificador de vídeo.

#### Tarjeta

- Fabricante: NVIDIA
- Ensamblada por: Dell
- Nombre en clave: G98M
- Driver: nouveau
- Versión del driver: Mesa 25.0.7
- Unidades de proceso: — (nouveau no da más datos de esta tarjeta.)
- ROPs (unidades de salida de render): — (nouveau no da más datos de esta tarjeta.)
- Motores de sombreado: — (nouveau no da más datos de esta tarjeta.)

##### Identificadores

- Identificador: 10DE:06EB
- Subsistema: 1028:0233
- Ranura PCI: 0000:01:00.0
- Nodo DRM: card0
- BIOS de vídeo: — (nouveau no da más datos de esta tarjeta.)

#### Relojes y enlace

- Núcleo: — (nouveau no da más relojes.)
- Núcleo (máximo): — (nouveau no da más relojes.)
- Memoria: — (nouveau no da más relojes.)
- Memoria (media): — (nouveau no da más relojes.)
- Memoria (máximo): — (nouveau no da más relojes.)
- SoC: — (nouveau no da más relojes.)
- Perfil de rendimiento: — (nouveau no da más relojes.)
- Enlace: PCIe 1.0 × 16
- Enlace (máximo): PCIe 1.0 × 16

#### Consumo y temperaturas

- Temperatura: 49.0 °C
- Estado: — (nouveau no da más sensores.)
- Punto caliente: — (nouveau no da más sensores.)
- Chips de memoria: — (nouveau no da más sensores.)
- Regulador gráfico: — (nouveau no da más sensores.)
- Regulador del SoC: — (nouveau no da más sensores.)
- Regulador de memoria: — (nouveau no da más sensores.)
- Ventilador: al 31.0 %
- Voltaje: 0.900 V
- Voltaje del SoC: — (nouveau no da más sensores.)
- Voltaje de memoria: — (nouveau no da más sensores.)
- Voltaje del PHY de memoria: — (nouveau no da más sensores.)
- Uso del motor de vídeo: — (nouveau no da más sensores.)

#### Bibliotecas gráficas

| API | Versión | Driver | Detalle |
|---|---|---|---|
| OpenGL | 3.3 | 25.0.7-2 | GLSL 3.30 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| LVDS-1 | LG Philips | 1440 × 900 | 60.15 Hz | 14.1" | — | 2008 |

3 salidas libres: DP-1, DP-2, VGA-1

## Almacenamiento

740 GB en 2 unidades
136 GB ocupados en 2 particiones montadas
1 × SSD · 1 × HDD
Ocupado 136 GB · Libre 530 GB · Reservado 49.4 GB · Sin montar 24.0 GB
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
- Escribiendo: 0 B/s (suma de 2 unidades)
- Espacio libre: 530 GB (en 2 particiones)
- Más caliente: — (ningún disco publica su temperatura)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Leyendo | Escribiendo |
|---|---|---|---|---|---|---|---|
| sda | WDC WD5000LPVX-2 | HDD | 500 GB | 44.2 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |
| sdb | SSD PLUS 240 GB | SSD | 240 GB | 92.0 GB | — (Un disco SATA solo da su temperatura por dos caminos: su diagnóstico (SMART), que pide permisos, o el módulo drivetemp del kernel (sudo modprobe drivetemp).) | 0 B/s | 0 B/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda2 | ext4 | / | 500 GB | 44.2 GB (9 %) | 422 GB |
| sdb1 | ext4 | /media/unidad1 | 216 GB | 92.0 GB (43 %) | 109 GB |

### sda · WDC WD5000LPVX-2

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 44.2 GB · Libre 422 GB · Reservado 34.0 GB
- Modelo: WDC WD5000LPVX-2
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

### sdb · SSD PLUS 240 GB

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 92.0 GB · Libre 109 GB · Reservado 15.3 GB · Sin montar 24.0 GB
- Modelo: SSD PLUS 240 GB
- Fabricante: SanDisk
- Tipo: SSD
- Conexión: USB
- Enlace: USB 480 Mb/s
- Capacidad: 240 GB
- Temperatura: (necesita permisos)
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

Va por USB 2 (480 Mb/s), que no pasa de unos 40 MB/s. Si el disco o su caja es USB 3, en un puerto USB 3 y con un cable USB 3 iría más rápido.

#### Firmware y sectores

- Firmware: 1.02
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline

## Red

wlan1 · 192.168.1.120
Intel WiFi Link 5100
puerta 192.168.1.1 · 1 de 3 activas
- Bajando: 0 B/s (ninguno descartado)
- Subiendo: 0 B/s
- Recibido: 83.8 kB (199 paquetes)
- Enviado: 4.0 kB (29 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| wlan1 | 0 B/s | 0 B/s | 83.8 kB | 4.0 kB | 228 | 0 |
| eth0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |
| wlan0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### wlan1

- Estado: activa
- Tipo: Wi-Fi
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: iwlwifi
- Modelo: Intel WiFi Link 5100
- Ranura PCI: 0000:0c:00.0

### eth0

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: e1000e
- Modelo: Intel 82567LM Gigabit Network Connection
- Ranura PCI: 0000:00:19.0

### wlan0

- Estado: sin señal
- Tipo: Wi-Fi
- Dirección física: 00:00:5e:00:53:af
- MTU: 1500
- Driver: ath5k
- Modelo: Qualcomm Atheros AR242x / AR542x Wireless Network Adapter (PCI-Express)
- Ranura PCI: 0000:0b:00.0

### Interfaces virtuales

| Interfaz | Bajando | Subiendo | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 0 B/s | 0 B/s | 240 B | 240 B | 8 | 0 |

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
1 tarjeta de sonido · 0 cámaras · sin Bluetooth

### USB

*Dispositivo · Velocidad*
- Almacenamiento · 480 Mb/s
- Dispositivo · 12 Mb/s

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

### Sonido

| Tarjeta | Dónde |
|---|---|
| Placa base · IDT 92HD71B7X | en la placa |

### Cámaras

Este equipo no tiene ninguna cámara.

### Bluetooth

Este equipo no tiene adaptador Bluetooth.

## Sistema

Debian GNU/Linux 13 (trixie)
silux-pc · encendido 3 min
Linux 5.10.240-antix.1-amd64-smp · icewm · x11

> **Kernel anterior a 5.15**
> Tu kernel (5.10) es anterior a Linux 5.15, el mínimo de Silux.
> Puede faltar algún dato sin que se diga por qué.

### Sistema operativo

- Distribución: Debian GNU/Linux 13 (trixie)
- Versión: 13
- Identificador: debian
- Nombre del equipo: silux-pc

Esta distribución no declara variante.

### Kernel y entorno

- Kernel: Linux 5.10.240-antix.1-amd64-smp
- Arquitectura: x86_64
- Compilación: #1 SMP Sat Aug 23 16:01:11 EEST 2025 · gcc 14.3.0
- Init: runit
- Escritorio: icewm
- Sesión: x11
- Shell: zsh
- Gráficos: Mesa 25.0.7
- Kernel contaminado: un módulo con licencia no compatible con la GPL (wl) · un módulo de fuera del kernel (wl) · un módulo sin firmar (wl)

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 3 min
- Carga media: 1.14 · 0.86 · 0.38 (de 2 hilos)
- Procesos: 190
- Hilos: 214
- Archivos abiertos: 2112

### Vulnerabilidades del procesador

- Conocidas por este kernel: 16
- No afectan a este procesador: 8
- Mitigadas: 5
- Sin mitigar: 2
- Sin saber (el kernel no lo sabe): 1

#### Las que afectan a este procesador, como las describe el kernel

- itlb_multihit: KVM: Mitigation: VMX unsupported
- l1tf: Mitigation: PTE Inversion
- mds: Vulnerable: Clear CPU buffers attempted, no microcode; SMT disabled
- meltdown: Mitigation: PTI
- spec_store_bypass: Vulnerable
- spectre_v1: Mitigation: usercopy/swapgs barriers and __user pointer sanitization
- spectre_v2: Mitigation: Retpolines, STIBP: disabled, RSB filling, PBRSB-eIBRS: Not affected

### Intercambio

- zram0 (en memoria): 0 B de 5.7 GiB · lz4 · comprime 64.0 a 1 · prioridad 100

### Arranque

- Línea de arranque: BOOT_IMAGE=/boot/vmlinuz-5.10.240-antix.1-amd64-smp root=… ro quiet selinux=0

Falta cuánto tardan el firmware y el cargador: ni el gestor de arranque ni el firmware lo publican. Falta cuánto tardan el kernel y el espacio de usuario: eso lo mide systemd, y este sistema arranca con runit.

## Rendimiento

Intel Core2 Duo P8400 · 2 núcleos / 2 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (2 hilos) · Duración: Estándar (5 min)
5 minutos con los 2 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.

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
> Cargando drivetemp tendrías la temperatura de los discos SATA.
> «Cargar ahora» lo carga hasta que se apague el equipo, con la contraseña de administrador.
> Para que se cargue siempre:
> echo drivetemp | sudo tee /etc/modules-load.d/drivetemp.conf

Sensores: 19 en 5 dispositivos
*Sensor · Actual*
- Intel Core2 Duo P8400
  - Temperaturas
    - Núcleo 0 · 34.0 °C
    - Núcleo 1 · 34.0 °C
  - Relojes
    - CPU 0 · 607 MHz
    - CPU 1 · 605 MHz
- Dell Latitude E6400
  - Temperaturas
    - Temperatura 1 · 35.5 °C
    - CPU · 35.0 °C
    - Memoria (SODIMM) · 38.0 °C
    - Otra temperatura · 37.0 °C
    - Gráfica · 48.0 °C
  - Ventiladores
    - Ventilador de la CPU · 0 RPM
- Memoria
  - Uso
    - RAM usada · 18.6 %
    - Intercambio usado · 0.0 %
- Quadro NVS 160M
  - Temperaturas
    - Temperatura 1 · 49.0 °C
  - Uso
    - Ventilador · 31.0 %
  - Voltajes
    - GPU core · 0.900 V
- Red (wlan1)
  - Tráfico
    - Bajada · 0.0 kB/s
    - Subida · 0.0 kB/s
    - Recibido · 0.0 MB
    - Enviado · 0.0 MB

## Diagnóstico

**Módulos del kernel que ampliarían lo que se ve:**

- `drivetemp`: la temperatura de los discos SATA
  `sudo modprobe drivetemp`

**Datos que faltan:**

- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `gpus.0` (con nouveau, el driver libre): nouveau no da las frecuencias, el consumo ni el uso de la tarjeta.
- `gpus.packages.pnpids` (falta un paquete del sistema): Falta pnp.ids: cada monitor sale con el código de su fabricante. Viene en el paquete hwdata. Es un código de tres letras («GSM», «DEL»); con pnp.ids sale su nombre.
- `privileged.pkexec` (falta un paquete del sistema): Falta pkexec: no hay forma de pedir permisos. Viene en el paquete pkexec. Lo que los necesita no sale: los módulos de memoria, el voltaje y el diagnóstico de los discos. Sin systemd, polkit necesita además libpam-elogind, que trae elogind, y un agente de polkit en la sesión que pida la contraseña, como lxpolkit; después hay que volver a iniciar sesión.
- `system.kernel` (kernel anterior a 5.15): Tu kernel (5.10) es anterior a Linux 5.15, el mínimo de Silux.
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `cpu.socket` (requiere permisos de administrador): Esta versión de Silux no tiene el encapsulado de «Core 2 Duo (Penryn-3M)».
- `spd` (este equipo no lo expone): El kernel no ha registrado ningún chip SPD en el bus de la memoria.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (este equipo no lo expone): Esta CPU no expone contadores de energía RAPL.
- `memory.traffic` (este equipo no lo expone): Este equipo no publica cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (este equipo no lo expone): Este procesador no publica el voltaje del núcleo.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
