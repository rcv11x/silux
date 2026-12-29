## Inicio

ASUS VivoBook
- Procesador: AMD Ryzen 5 2500U · 4 núcleos · 8 hilos
- Gráfica: AMD Radeon Vega 8 Graphics (integrada)
- Memoria: 6.7 GiB
- Sistema: silux-pc · Zorin OS 18.2 · Linux 7.0.0 · XFCE · encendido 1 h 41 min

✓ Todo en orden: ningún servicio con fallos

> **Faltan 5 datos que necesitan permisos de administrador**
> Reloj base del procesador
> Detalle de los módulos de memoria
> Salud de los discos
> Consumo del procesador
> Voltaje del procesador

### Procesador

11.6 % 1.79 GHz 54.6 °C

### Gráfica

54.0 °C

### Memoria

3.5 GiB de 6.7 GiB
52 % ocupada
Aplicaciones 3.2 GiB · Caché 1.7 GiB · Buffers 69.6 MiB · Libre 1.7 GiB
Intercambio: 33.2 MiB de 6.0 GiB

### Almacenamiento

lectura 4.1 kB/s escritura 135.2 kB/s
155 GB libres · 256 GB en 1 unidad
Disco 35.0 °C

### Red

↓ 5.2 kB/s ↑ 8.8 kB/s
wlp1s0 · 192.168.1.120

## CPU

AMD Ryzen 5 2500U
4 núcleos · 8 hilos · FP5
Hace falta elevar permisos
Faltan 3 datos que necesitan permisos de administrador
El reloj base lo dice el propio procesador, y leerlo pide permisos.
El consumo del procesador se lee con permisos de administrador.
El voltaje del núcleo se lee con permisos de administrador.

### 2 datos de este procesador no se pueden leer en este equipo

* Bus (BCLK): Este equipo no publica su reloj de referencia (BCLK).
* Máxima (kernel): acpi-cpufreq no publica el turbo: no se sabe hasta dónde sube. La máxima que publica es la de sin turbo, y con el turbo activo los núcleos pasan de ella: la frecuencia de arriba es la que mide el propio procesador.

- Frecuencia: 1.79 GHz
- Uso: 11.6 % (carga 0.67)
- Temperatura: 54.6 °C
- Consumo: (necesita permisos)

### Núcleos lógicos

- CPU 0: 1.39 GHz · 13.1 %
- CPU 1: 1.60 GHz · 1.0 %
- CPU 2: 2.40 GHz · 54.0 %
- CPU 3: 2.00 GHz · 9.0 %
- CPU 4: 1.60 GHz · 2.0 %
- CPU 5: 1.53 GHz · 6.1 %
- CPU 6: 2.00 GHz · 8.0 %
- CPU 7: 1.81 GHz · 1.0 %

### Procesador

- Fabricante: AMD
- Especificación: AMD Ryzen 5 2500U with Radeon Vega Mobile Gfx
- Nombre en clave: Ryzen 5 (Raven Ridge)
- Lanzamiento: octubre de 2017 · según AMD
- Tecnología: GF 14LP
- Encapsulado: FP5 (BGA-1140)
- Arquitectura: x86_64
- Nivel de x86-64: x86-64-v3
- Núcleos: 4
- Hilos: 8 (SMT activo)
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Voltaje: (necesita permisos)

#### Identificación (CPUID)

- Familia: 23 (0x17)
- Modelo: 17 (0x11)
- Stepping: 0
- Firma CPUID: 0x00810F10
- Microcódigo: 0x8101007
- Direcciones físicas: 43 bits (8 TiB)

### Relojes

- Frecuencia: 1.79 GHz
- Base: (necesita permisos)
- Mínima: 1.60 GHz
- Máxima (kernel): — (acpi-cpufreq no publica el turbo: no se sabe hasta dónde sube. La máxima que publica es la de sin turbo, y con el turbo activo los núcleos pasan de ella: la frecuencia de arriba es la que mide el propio procesador.)
- Máxima (silicio): 3.60 GHz · según AMD
- Bus (BCLK): — (Este equipo no publica su reloj de referencia (BCLK).)
- Turbo: activado
- Driver: acpi-cpufreq
- Gobernador: schedutil

acpi-cpufreq no ofrece preferencia de energía: la dan intel_pstate en modo activo con HWP y amd-pstate en modo activo.

### Jerarquía de caché

- L1 datos: 4 × 32 KiB, 8 vías línea 64 B · 2 hilos
- L1 instr.: 4 × 64 KiB, 4 vías línea 64 B · 2 hilos
- L2: 4 × 512 KiB, 8 vías línea 64 B · 2 hilos
- L3: 4 MiB, 16 vías línea 64 B · 8 hilos

### Juego de instrucciones

SMT · MMX · SSE · SSE2 · SSE3 · SSSE3 · SSE4.1 · SSE4.2 · SSE4A · AVX · AVX2 · FMA3 · AES-NI · SHA · CLMUL · BMI1 · BMI2 · ADX · RDRAND · RDSEED · AMD-V
52 banderas detectadas por CPUID · 31 no destacadas

## Cachés

6.4 MiB de caché en total
4 cachés distintas sobre 4 núcleos y 8 hilos
L1 datos 128 KiB · L1 instr. 256 KiB · L2 2 MiB · L3 4 MiB

### Quién comparte qué

Cada bloque es una instancia física de caché; su anchura son las CPUs lógicas que la comparten.

### Detalle por nivel

| Nivel | Tamaño | Nº | Total | Vías | Línea | Conjuntos | Comparten |
|---|---|---|---|---|---|---|---|
| L1 datos | 32 KiB | 4 | 128 KiB | 8 | 64 B | 64 | 2 hilos |
| L1 instr. | 64 KiB | 4 | 256 KiB | 4 | 64 B | 256 | 2 hilos |
| L2 | 512 KiB | 4 | 2 MiB | 8 | 64 B | 1024 | 2 hilos |
| L3 | 4 MiB | 1 | 4 MiB | 16 | 64 B | 4096 | 8 hilos |

Vías: en cuántos sitios de la caché puede ir cada dato. Línea: lo que viaja de una vez entre la memoria y la caché.

## Placa base

ASUS VivoBook
Portátil
Con permisos sale el nombre de cada ranura, si el firmware lo dice.

### Placa base

- Fabricante: ASUS
- Modelo: X505ZA
- Revisión: 1.0
- Chasis: Portátil
- Fabricante del chasis: ASUS

### Firmware

- Tipo: UEFI (64 bits)
- Fabricante: AMI
- Versión: X505ZA.311
- Fecha: 2019-05-21
- Revisión de la BIOS: 5.13
- Arranque seguro: desactivado
- TPM: TPM 2.0, pero el sistema no lo usa

### Chipset

Su identificación PCI da el nombre en clave del chipset, no un modelo comercial.

- Identificación PCI: FCH LPC Bridge
- Puente del host: Raven/Raven2 Root Complex

### Equipo

- Fabricante: ASUS
- Modelo: VivoBook_ASUS Laptop X505ZA_X505ZA
- Versión: 1.0
- Familia: VivoBook

### Plataforma

- IOMMU: activa (11 grupos)
- Virtualización: activa (AMD-V), con el módulo KVM cargado
- Códec de sonido: Conexant Generic

### Dispositivos PCIe

| Tipo | Dispositivo | Enlace | Máximo | Driver |
|---|---|---|---|---|
| Gráfica | AMD Radeon Vega 8 Graphics | en el procesador |  | amdgpu |
| Ethernet | Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller | PCIe 1.0 × 1 | PCIe 1.0 × 1 | r8169 |
| Wi-Fi | Intel Wireless 8265 / 8275 | PCIe 1.0 × 1 | PCIe 1.0 × 1 | iwlwifi |
| SATA | FCH SATA Controller [AHCI mode] | en la placa |  | ahci |
| USB | Raven USB 3.1 | en el procesador |  | xhci_hcd |
| USB | Raven USB 3.1 | en el procesador |  | xhci_hcd |
| Sonido | Raven/Raven2/Fenghuang HDMI/DP Audio Controller | en el procesador |  | snd_hda_intel |
| Sonido | Family 17h/19h HD Audio Controller | en el procesador |  | snd_hda_intel |

## Memoria

6.7 GiB utilizables · 1 GiB para la gráfica integrada
El detalle por módulo necesita permisos de administrador
El detalle de los módulos está en la tabla SMBIOS, que el kernel reserva al administrador porque junto a esos campos van los números de serie del equipo.
El ayudante de Silux lee esa tabla y otros datos que el sistema reserva al administrador, como el diagnóstico de los discos o el voltaje. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
Aplicaciones 3.2 GiB · Caché 1.7 GiB · Buffers 69.6 MiB · Libre 1.7 GiB
Disponible 3.2 GiB · intercambio 33.2 MiB de 6.0 GiB

#### Desglose del uso

- Total: 6.7 GiB
- Usada: 3.5 GiB (52 %)
- Disponible: 3.2 GiB
- Aplicaciones: 3.2 GiB
- Caché: 1.7 GiB
- Buffers: 69.6 MiB
- Compartida: 45.7 MiB
- Libre: 1.7 GiB
- Intercambio: 6.0 GiB
- Intercambio usado: 33.2 MiB (1 %)

> **Este equipo no lo expone**
> No se puede leer el chip SPD de los módulos.
> El kernel no ha registrado ningún chip SPD en el bus de la memoria.
> Sin un chip registrado no hay driver que cargar: cargar ee1004 o spd5118 no cambiaría nada.

### 1 dato de la memoria no se puede leer en este equipo

* Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.

### Última prueba de memoria

Sin medir todavía.

## Gráficos

### AMD Radeon Vega 8 Graphics

Integrada en el Ryzen 5 2500U · 8 unidades de cómputo · usa la RAM del sistema

#### Por qué faltan algunos datos

* Sin OpenCL: no hay ningún driver instalado.

- Uso: —
- Frecuencia: 400 MHz (memoria 1200 MHz)
- Temperatura: 54.0 °C (la de la CPU)

#### Ahora mismo

- Memoria de vídeo: 342.9 MiB de 1 GiB · 33 %

Esta gráfica no publica cuánto se usa su motor gráfico ni su motor de vídeo.

#### Tarjeta

- Fabricante: AMD
- Nombre en clave: Raven Ridge
- Driver: amdgpu
- Versión del driver: Mesa 25.2.8
- Unidades de proceso: 8 unidades de cómputo
- ROPs (unidades de salida de render): 8
- Motores de sombreado: 1
- Unidades de sombreado: 512
- Unidades de texturas: 32
- Cálculo FP32: 1.1 TFLOPS
- Relleno de píxeles: 8.8 Gpíxeles/s
- Relleno de texturas: 35.2 Gtexels/s

Calculado, no leído: unidades de sombreado y unidades de texturas; con el reloj máximo: rendimiento FP32, relleno de píxeles y relleno de texturas. Ese reloj es de 1.10 GHz.

##### Identificadores

- Identificador: 1002:15DD
- Subsistema: 1043:1091
- Ranura PCI: 0000:03:00.0
- Nodo DRM: card1
- BIOS de vídeo: 113-RAVEN-105
- Versión de la BIOS de vídeo: 016.002.000.006.000000 · 2018-01-19

#### Memoria de vídeo

Una integrada no tiene Resizable BAR: el procesador ya ve toda su memoria. amdgpu no da más datos de su memoria.

- Total: 1 GiB
- Tipo: DDR4
- Bus: 64 bits
- Ancho de banda: 19 GB/s
- Tasa de datos: 2.4 Gb/s
- Visible por la CPU: 1 GiB
- RAM del sistema (GTT): 74.3 MiB de 3.4 GiB

#### Relojes y enlace

Va dentro del procesador: el enlace PCIe que publica el kernel es interno, no el de una ranura. amdgpu no da más relojes.

- Núcleo: 400 MHz
- Núcleo (máximo): 1.10 GHz
- Memoria: 1200 MHz (2.4 Gb/s efectivos)
- Memoria (máximo): 1200 MHz (2.4 Gb/s efectivos)
- Perfil de rendimiento: auto

##### Para expertos

- Escalones del núcleo: 200 · ▸400 · 1100 MHz
- Escalones de la memoria: 400 · 933 · 1067 · ▸1200 MHz
- Perfil de energía: por defecto (BOOTUP_DEFAULT)
- OverDrive: activado: el driver deja cambiar el reloj del núcleo
- Valores de OverDrive: núcleo 201–1101 MHz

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
| Vulkan | 1.4.318 | radv (Mesa 25.2.8) | — |
| OpenGL | 4.6 | radeonsi (Mesa 25.2.8) | GLSL 4.60 |

#### Monitores y salidas de vídeo

| Salida | Monitor | Resolución | Refresco | Tamaño | Color y HDR | Fabricado |
|---|---|---|---|---|---|---|
| eDP-1 | Chimei Innolux | 1366 × 768 | 60 Hz | 15.5" | — | semana 28 de 2016 |

1 salida libre: HDMI-A-1

## Almacenamiento

256 GB en 1 unidad
1 × SSD · 82.6 GB ocupados
Ocupado 82.6 GB · Libre 155 GB · Reservado 17.9 GB
Las horas, lo escrito y el desgaste de los discos necesitan permisos
Las horas de encendido, los terabytes escritos y el desgaste los guarda cada disco en sus propios contadores de diagnóstico. El kernel reserva esos comandos al administrador porque son los mismos que sirven para borrar un disco.
El ayudante de Silux pide a cada disco su diagnóstico, sin escribir en él, y lee otros datos que el sistema reserva al administrador. No escribe ningún archivo. Solo si pulsas «Cargar ahora» hace algo más: carga un módulo del kernel hasta el próximo arranque.
Unidad Todas las unidades
- Lectura: 4.1 kB/s (sda)
- Escritura: 135.2 kB/s (sda)
- Espacio libre: 155 GB (en 2 particiones)
- Temperatura: 35.0 °C (sda)

### Unidades

| Unidad | Modelo | Tipo | Capacidad | Ocupado | Temperatura | Lectura | Escritura |
|---|---|---|---|---|---|---|---|
| sda | KINGSTON SKC600/256GB | SSD | 256 GB | 82.6 GB | 35.0 °C | 4.1 kB/s | 135.2 kB/s |

### Particiones montadas

| Partición | Sistema | Montada en | Tamaño | Usado | Libre |
|---|---|---|---|---|---|
| sda1 | vfat | /boot/efi | 537 MB | 6.4 MB (1 %) | 529 MB |
| sda2 | ext4 | / | 256 GB | 82.6 GB (32 %) | 155 GB |

### sda · KINGSTON SKC600/256GB

● Con permisos
La salud la guarda cada disco y solo la lee el administrador.
Ocupado 82.6 GB · Libre 155 GB · Reservado 17.9 GB
- Modelo: KINGSTON SKC600/256GB
- Fabricante: Kingston
- Tipo: SSD
- Conexión: SATA
- Enlace: SATA 6 Gb/s
- Capacidad: 256 GB
- Temperatura: 35.0 °C
- Horas encendido: (necesita permisos)
- Escrito en total: (necesita permisos)
- Vida restante: (necesita permisos)

#### Firmware y sectores

- Firmware: HCS2426H
- Sector lógico: 512 B
- Sector físico: 512 B
- Planificador: mq-deadline
- TRIM: lo admite · fstrim.timer activado

## Red

wlp1s0 · 192.168.1.120
Intel Wireless 8265 / 8275
- Bajada: 5.2 kB/s (46 626 paquetes descartados)
- Subida: 8.8 kB/s (ningún paquete descartado)
- Recibido: 327 MB (419 835 paquetes)
- Enviado: 41.8 MB (167 090 paquetes)

### Tráfico por interfaz

1 MB/s son 8 Mb/s: los tests de velocidad usan bits.

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| wlp1s0 | 5.2 kB/s | 8.8 kB/s | 327 MB | 41.8 MB | 586 925 | 46 626 |
| enp2s0 | 0 B/s | 0 B/s | 0 B | 0 B | 0 | 0 |

### wlp1s0

- Estado: activa
- Tipo: Wi-Fi
- Dirección IPv4: 192.168.1.120
- Máscara: 255.255.255.0
- Puerta de enlace: 192.168.1.1
- Dirección IPv6: 2001:db8::11
- Dirección física: 00:00:5e:00:53:b0
- MTU: 1500
- Driver: iwlwifi
- Modelo: Intel Wireless 8265 / 8275
- Ranura PCI: 0000:01:00.0

### enp2s0

- Estado: sin cable
- Tipo: Ethernet
- Dirección física: 00:00:5e:00:53:af
- Máximo de la tarjeta: 1 Gb/s
- MTU: 1500
- Driver: r8169
- Modelo: Realtek RTL8111/8168/8211/8411 PCI Express Gigabit Ethernet Controller
- Ranura PCI: 0000:02:00.0

### Interfaces virtuales

| Interfaz | Bajada | Subida | Recibido | Enviado | Paquetes | Descartados |
|---|---|---|---|---|---|---|
| lo | 506 B/s | 506 B/s | 224 kB | 224 kB | 4896 | 0 |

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

4 dispositivos USB
2 tarjetas de sonido · 1 cámara · 1 adaptador Bluetooth
1 concentrador

### USB

Cada cosa cuelga del concentrador al que está enchufada. El número de serie no se lee.

*Dispositivo · Fabricante · Qué es · Velocidad*
- Gaming KB · teclado · 1.5 Mb/s
- Gaming Mouse · Pixart Imaging · teclado y ratón · 12 Mb/s
- USB Hub · Alcor Micro · concentrador · 480 Mb/s
  - USB2.0 VGA UVC WebCam · Azurewave · vídeo · 480 Mb/s
  - Bluetooth wireless interface · Intel · Bluetooth · 12 Mb/s

### Sonido

| Tarjeta | Dónde |
|---|---|
| HDMI · AMD Radeon Vega 8 Graphics | en el procesador |
| Placa base · Conexant Generic | en la placa |

### Cámaras

| Cámara | Tipo |
|---|---|
| USB2.0 VGA UVC WebCam | conectada |

### Bluetooth

Solo el adaptador. Lo emparejado no se enseña: es de otros.

- hci0: Bluetooth wireless interface · por USB · apagado

## Batería

ASUS Battery
ASUSTeK · Descargando
Li-ion · 1077 ciclos · 43.0 Wh
- Salud: 54 % (23.3 Wh de 43.0 Wh originales)
- Carga: 85 % (19.9 Wh)
- Potencia: 20 W (Descargando)
- Autonomía: 1 h 00 min (a 20 W de ahora)

### La celda

- Fabricante: ASUSTeK
- Modelo: ASUS Battery
- Tecnología: Li-ion
- Voltaje: 11.55 V
- Voltaje nominal: 11.55 V
- Capacidad: 23.3 Wh
- Capacidad de diseño: 43.0 Wh

## Sistema

Zorin OS 18.2
Linux 7.0.0 · XFCE · encendido 1 h 41 min

### Sistema operativo

Esta distribución no declara variante.

- Distribución: Zorin OS 18.2
- Versión: 18
- Identificador: zorin
- Nombre del equipo: silux-pc
- Paquetes: 2402 (dpkg) · 6 (Flatpak) · 6 (Snap)
- Idioma y región: es_PE.UTF-8

### Kernel y entorno

- Kernel: Linux 7.0.0-56-generic
- Arquitectura: x86_64
- Compilación: #56~24.04.1-Ubuntu SMP PREEMPT_DYNAMIC Thu Dec 10 13:49:54 UTC 2 · gcc 13.3.0
- Init: systemd
- Escritorio: XFCE 4.20.0
- Sesión: x11
- Shell: bash
- Gráficos: Mesa 25.2.8
- Control de acceso: AppArmor
- Kernel contaminado: no

### Actividad

- Encendido desde: (hora de arranque)
- Tiempo encendido: 1 h 41 min
- Carga media: 0.67 · 1.06 · 1.39 (de 8 hilos)
- Procesos: 320
- Hilos: 1088
- Archivos abiertos: 12 673
- Servicios con fallos: ninguno
- Errores del kernel: 4 desde el arranque, de 3 tipos

### Errores del kernel desde el arranque

| Mensaje | Veces |
|---|---|
| tpm_crb MSFT0101:00: … | 2 |
| tpm_crb MSFT0101:00: probe with driver tpm_crb failed with error -16 | 1 |
| Bluetooth: hci0: … | 1 |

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

- /swapfile (archivo): 33.2 MiB de 6.0 GiB · prioridad -1

### Arranque

- Gestor de arranque: GRUB 2.12-1ubuntu7.3
- Firmware: 8.1 s
- Cargador: 5.1 s
- Kernel: 5.4 s
- Espacio de usuario: 13.2 s
- Total: 31.8 s
- Línea de arranque: BOOT_IMAGE=/boot/vmlinuz-7.0.0-56-generic root=… ro quiet splash processor.max_cstate=5 vt.handoff=7

## Rendimiento

AMD Ryzen 5 2500U · 4 núcleos / 8 hilos
Renderiza una escena y comprueba cada cuadro. Mide cuánto rinde el procesador y si calcula bien.
Prueba: Render · Núcleos: todos (8 hilos) · Duración: Estándar (5 min)
5 minutos con los 8 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que sirve para comparar con otros equipos.
⚠ El equipo va con batería. Enchufado, la cifra saldrá más alta.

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

Sensores: 35 en 8 dispositivos
*Sensor · Actual*
- AMD Ryzen 5 2500U
  - Temperaturas
    - Tctl · 54.6 °C
  - Uso
    - Total · 11.6 %
    - CPU 0 · 13.1 %
    - CPU 1 · 1.0 %
    - CPU 2 · 54.0 %
    - CPU 3 · 9.0 %
    - CPU 4 · 2.0 %
    - CPU 5 · 6.1 %
    - CPU 6 · 8.0 %
    - CPU 7 · 1.0 %
  - Relojes
    - CPU 0 · 1387 MHz
    - CPU 1 · 1600 MHz
    - CPU 2 · 2396 MHz
    - CPU 3 · 2000 MHz
    - CPU 4 · 1600 MHz
    - CPU 5 · 1534 MHz
    - CPU 6 · 2000 MHz
    - CPU 7 · 1813 MHz
- ASUS VivoBook
  - Temperaturas
    - Temperatura 1 · 55.0 °C
  - Ventiladores
    - Ventilador de la CPU · 3300 RPM
- Memoria
  - Uso
    - RAM usada · 51.8 %
    - Intercambio usado · 0.5 %
- AMD Radeon Vega 8 Graphics
  - Temperaturas
    - Paquete · 54.0 °C
  - Uso
    - Memoria de vídeo · 33.5 %
  - Relojes
    - Núcleo · 400 MHz
  - Ocupación
    - Memoria de vídeo · 343 MiB
    - RAM del sistema (GTT) · 74 MiB
- KINGSTON SKC600/256GB
  - Temperaturas
    - Del disco · 35.0 °C
- Red (Wi-Fi)
  - Temperaturas
    - Temperatura 1 · 45.0 °C
- Red (wlp1s0)
  - Tráfico
    - Bajada · 5.2 kB/s
    - Subida · 8.8 kB/s
    - Recibido · 327 MB
    - Enviado · 42 MB
- Batería
  - Potencias
    - Potencia · 19.8 W
  - Voltajes
    - Voltaje · 11.550 V

## Diagnóstico

**Datos que faltan:**

- `cpu.clocks.base_hz` (requiere permisos de administrador): El reloj base lo dice el propio procesador, y leerlo pide permisos.
- `cpu.clocks.bus_hz` (este equipo no lo expone): Este equipo no publica su reloj de referencia (BCLK).
- `gpus.apis.opencl` (biblioteca gráfica no disponible): Sin OpenCL: no hay ningún driver instalado. (opencl=platforms)
- `modules` (requiere permisos de administrador): Los módulos de memoria están en la tabla SMBIOS, que el kernel reserva al administrador.
- `spd` (este equipo no lo expone): El kernel no ha registrado ningún chip SPD en el bus de la memoria.
- `cpu.clocks.max_hz` (este equipo no lo expone): acpi-cpufreq no publica el turbo: no se sabe hasta dónde sube.
- `disks.health` (requiere permisos de administrador): El diagnóstico de los discos lo guarda cada unidad en sus propios contadores.
- `cpu.power` (requiere permisos de administrador): El consumo del procesador se lee con permisos de administrador.
- `memory.traffic` (esta versión no lo conoce todavía): Silux aún no lee en los AMD cuánto tráfico mueve el controlador de memoria.
- `cpu.voltage_v` (requiere permisos de administrador): El voltaje del núcleo se lee con permisos de administrador.

**Buscar actualizaciones**

Desde la terminal no se busca: el informe nunca sale a la red.
