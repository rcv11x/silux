# Qué se ha probado contra qué hardware

Lo que sale de cada fuente, qué se ha validado con una pieza delante y qué
se escribió a ciegas, y lo que queda pendiente por plataforma.

## Equipos volcados

En `tests/fixtures/equipos/`, cada uno con su `manifiesto.json`. La suite
monta el Collector contra todos (`tests/test_equipos.py`).

Los volcados nuevos llevan una segunda lectura de sus contadores, un segundo
después de copiarlos (`segunda_lectura` en `grabado.json`, solo los archivos
de `sysroot.COUNTER_FILES`): montado, la segunda foto del Collector la
encuentra, y el uso, los ritmos y el reposo salen como en el equipo. Los de
antes no la tienen y esas cifras salen «Calculando…» o con guion.

Lo ocupado de cada partición montada: los volcados nuevos guardan los campos
de `statvfs` tal cual (`statfs` en `grabado.json`). Los anteriores guardaban
la pareja ocupado y libre ya calculada, y los hechos antes del 20 de
noviembre de 2026 cuentan como ocupado el 5 % que ext4 reserva para root: su
«Reservado» es solo las tablas del sistema de archivos.

| Volcado | Procesador | Gráfica | Notas |
|---|---|---|---|
| `i5-10400` | Intel Core i5-10400 (Comet Lake-S) | UHD Graphics 630 | Fedora 44, kernel 7.3; en reposo, con el turbo apagado por el gestor de energía (los 12 hilos a 2,9 GHz). Lleva `scaling_cur_freq` y el nombre de la gráfica grabado. De los puentes de Docker queda uno; una interfaz con nombre puesto a mano sale como `interfaz1`. Rehecho el 18 de noviembre con los datos nuevos (reposo, USB, sonido, vulnerabilidades, intercambio, arranque, PCIe); el volcado en reposo enciende a veces el turbo él solo, así que se repite hasta que dentro diga `no_turbo` 1 |
| `i5-10400-turbo` | el mismo | el mismo | con once hilos ocupados y el turbo ya encendido por `auto-cpufreq` (techo 4,3 GHz, los 12 hilos a 4,0). Cuánto tarda en encenderlo no es fijo: se espera a ver `no_turbo` a 0 y se comprueba dentro del volcado. Rehecho el 18 de noviembre, a la vez que el de reposo, y otra vez el 20, con la máquina cargada y el turbo encendido: trae la ventana de PL1 y PL2, los frenos por temperatura y el kernel contaminado. El de reposo sigue siendo el del 18 |
| `qemu-kvm` | «QEMU Virtual CPU version 2.5+» (`qemu64` con el vendedor Intel y las banderas de x86-64-v2-AES de Proxmox) | VGA estándar de QEMU (bochs-drm) | Debian 13, kernel 6.12, dentro de una máquina QEMU/KVM `pc-i440fx` con SeaBIOS, hecha el 20 de noviembre de 2026 para reproducir la de un probador: AHCI con descartes, e1000, tableta USB y el OpenGL de Mesa (llvmpipe). Sin cpufreq, sin sensores y sin zonas térmicas |
| `5800x3d` | AMD Ryzen 7 5800X3D (Zen 3, AM4) | Radeon RX 9070 XT | CachyOS, kernel 7.3; placa X570, dos monitores, cinco discos (dos montados fuera del sistema). De las interfaces de Docker queda una de cada. **Rehecho el 23 de noviembre de 2026**, sin permisos, con el volcado de la prueba11: la segunda lectura de los contadores (uso, ritmos y consumo de la gráfica en el volcado), el modo que tiene puesto cada monitor, los campos de statfs (el ocupado y el libre como `df`) y lo enchufado por USB con su vendor:product |

| `i5-1135g7` | Intel Core i5-1135G7 (Tiger Lake-UP3) | Iris Xe | Un ThinkPad T14 Gen 2i, importado del anexo de un informe de la prueba4 (`tools/importar_informe.py`), el 21 de noviembre de 2026. CachyOS, kernel 7.3; 8 GB soldados y un SODIMM Kingston (el único SPD del bus), Wi-Fi, un túnel de WireGuard (sale como `interfaz1`), batería, `thinkpad_acpi` y una zona `acpitz` que mide de verdad. RAPL solo para root: es el único volcado con el candado del consumo |
| `i5-1135g7-zfs` | Intel Core i5-1135G7 (Tiger Lake-UP3) | Iris Xe | Un ThinkPad X1 Yoga Gen 6, importado del anexo de un informe de la 2026.12.9 el 9 de diciembre de 2026. CachyOS, kernel 7.3; la raíz en un pool de ZFS que ocupa el NVMe entero (el volcado no guarda sus datasets), intercambio en un zvol y en zram, un módem 4G por PCIe (MHI) sin conectar, batería y `thinkpad_acpi` |
| `atom-n470` | Intel Atom N470 (Pineview) | GMA 3150 (`8086:a011`, i915) | Un netbook Sony VAIO VPCM120AL de 2010, importado del anexo de un informe de la 2026.12.8.1 compat el 9 de diciembre de 2026. Debian 13, kernel 6.12, BIOS heredada; un núcleo con Hyper-Threading, `acpi-cpufreq` sin turbo ni RAPL, OpenGL 2.1, un disco de platos, Ethernet JMicron y Wi-Fi Ralink. El SPD no se lee |
| `i7-10700f` | Intel Core i7-10700F (Comet Lake-S) | GeForce RTX 4060 (nvidia 595) | Un sobremesa, importado del anexo de un informe de la prueba5, el 21 de noviembre de 2026 (antes, del de la prueba4). Gentoo con OpenRC, kernel 6.18, con carga en un hilo; MSI H410M-A PRO, dos TEAMGROUP-UD4-3200 con XMP 2.0 (el primer SPD con XMP de la suite), NVML grabada (sin el consumo, que su driver no dio), sin el cargador de OpenCL (el único volcado con un paquete del sistema que falta), estados de reposo de la tabla ACPI y `acpitz` de relleno |
| `i5-12450h` | Intel Core i5-12450H (Alder Lake-H, híbrido) | UHD Graphics + GeForce RTX 4050 Laptop (nvidia 550) | Un portátil Lenovo LOQ 15IRH8, importado del anexo de un informe de la prueba5 el 21 de noviembre de 2026 y **rehecho con el de la prueba8** el 22. Debian 13, kernel 6.12; dos SODIMM DDR5 con `spd5118` cargado pero sin el SPD legible y su sensor de temperatura, los contadores del controlador de memoria, de dos campos, que el ayudante aún no abre, la página 0 del SPD que su dueño leyó con `dd` (las demás dan ENXIO), Vulkan con la UHD (Mesa 25.0.7) y OpenGL de la NVIDIA, y NVML grabada. Lo que su prueba5 grababa de Vulkan (sin la Intel) va en `tests/test_loq_prueba5.py` |
| `i5-12450h-no-driver` | el mismo | la misma, sin su módulo `nvidia` | El mismo equipo que `i5-12450h`, importado del anexo de un informe de la 2026.12.8.1 el 9 de diciembre de 2026, con el kernel 6.12.118: el módulo de NVIDIA no se compiló para él y la 4050 queda en el bus sin driver, con el de usuario instalado (NVML contesta `DRIVER_NOT_LOADED`). Trae el modo conservación de la batería activo, Vulkan y OpenGL con la UHD y `systemd-modules-load` caído. `i5-12450h` se queda por la 4050 con el driver 550 |
| `celeron-n4000` | Intel Celeron N4000 (Gemini Lake) | UHD Graphics 600 | Un portátil Lenovo V130-15IGM, importado del anexo de un informe de la prueba5, el 21 de noviembre de 2026. Debian 13, kernel 7.1; un SODIMM DDR4 con su SMBus y ningún chip SPD registrado, buses i2c del touchpad, una memoria USB y el informe hecho con permisos |
| `athlon-3000g` | AMD Athlon 3000G (Picasso) | Radeon Vega 3 (integrada) | Un sobremesa MSI A320M-A PRO, importado del anexo de un informe de la prueba5, el 21 de noviembre de 2026. Arch, kernel 7.3; sin driver de frecuencia y sin CPPC, la bandera `cpb` sin turbo de verdad, una memoria USB y el informe hecho con permisos |
| `ryzen3-4100` | AMD Ryzen 3 4100 (Renoir) | Radeon RX 550 (Polaris 12, amdgpu) | Un sobremesa Gigabyte B450M DS3H V2, importado del anexo de un informe de la prueba6, el 21 de noviembre de 2026. Fedora 44, kernel 7.2; la primera Radeon dedicada sin telemetría del firmware de la suite, su enlace a x4 de x8 a toda velocidad, el SMBus reservado y el informe hecho con permisos |
| `i5-3330` | Intel Core i5-3330 (Ivy Bridge) | HD Graphics 2500 | Un sobremesa con chipset H61, importado del anexo de un informe de la prueba6, el 22 de noviembre de 2026. Arch, kernel 7.3; dos DDR3 catalogadas a velocidades distintas, con su SPD |
| `i5-5200u` | Intel Core i5-5200U (Broadwell-U) | HD Graphics 5500 | Un portátil Acer, importado del anexo de un informe de la prueba7 y rehecho con el de la prueba13, el 27 de noviembre de 2026. Ubuntu 24.04, kernel 7.0; DDR3L con el SPD de uno de sus dos módulos, una partición de intercambio y un SSD por USB |
| `core2-e7400` | Intel Core 2 Duo E7400 (Wolfdale-3M) | GeForce 9500 GT (G96, nouveau) | Un sobremesa con una ASUS P5SD2-VM (chipset SiS 671 + SiS968, BIOS de 2009), importado del anexo de un informe de la 2026.12.8.1 compat el 9 de diciembre de 2026. Linux Mint 22.3, kernel 7.0; `acpi-cpufreq` sin turbo, los sensores de la placa por `atk0110`, un monitor por DVI sin EDID, un disco WD de platos y una Wi-Fi USB AR9271. El kernel no ve el SMBus del SiS968: sin SPD |
| `core2-p8400` | Intel Core 2 Duo P8400 (Penryn) | Quadro NVS 160M (nouveau) | El mismo Dell Latitude E6400, rehecho con el anexo de un informe de la prueba13 el 27 de noviembre de 2026. Linux Mint 22.3 desde una unidad USB, kernel 6.14, BIOS heredada; dos wifis (una Atheros AR242x y una Intel 5100), un disco WD con sectores reasignados y un SSD por USB a 12 Mb/s |
| `core2-p8400-antix` | Intel Core 2 Duo P8400 (Penryn) | Quadro NVS 160M (nouveau) | Un Dell Latitude E6400, importado del anexo de un informe de la prueba9, el 22 de noviembre de 2026 (era `core2-p8400` hasta el de la prueba13). antiX (base Debian 13) con runit y sin logind, kernel 5.10 (por debajo del mínimo: Sistema lo avisa), BIOS heredada, sin RAPL y sin voltaje en su MSR; el kernel no registra el chip SPD |
| `i5-8350u` | Intel Core i5-8350U (Kaby Lake-R) | UHD Graphics 620 | Un ThinkPad T480s, importado del anexo de un informe de la prueba7 y rehecho con el de la prueba13, el 27 de noviembre de 2026. Ubuntu 24.04, kernel 7.0, bspwm; batería con umbrales de carga, CPPC, su SPD y dos PL1 distintos (se aplica el menor) |
| `celeron-560` | Intel Celeron 560 (Merom-L, un núcleo) | GM965 (i915) | Un Dell Vostro A840, importado del anexo de un informe de la prueba7 y rehecho con el de la prueba13, el 27 de noviembre de 2026. Linux Mint 22.3 desde una unidad USB, kernel 6.14; el primer DDR2 de la suite, leído de su SPD (uno de dos módulos), una BIOS que declara DDR para él, una batería que en la prueba9 daba una tensión imposible y en la prueba13 ninguna, y sin conexión de red |
| `i7-4710hq` | Intel Core i7-4710HQ (Haswell) | HD Graphics 4600 + GeForce GTX 850M (nouveau, dormida) | Un ASUS X550JK con Optimus, importado del anexo de un informe de la prueba7 y rehecho con el de la prueba13, el 27 de noviembre de 2026. El mismo Linux Mint por USB; un SSD SATA por USB y sin conexión de red |
| `celeron-g3900` | Intel Celeron G3900 (Skylake, sin turbo) | HD Graphics 510 | Un sobremesa con una ASUS H110M-D, importado del anexo de un informe de la prueba8, el 22 de noviembre de 2026. Linux Mint 22.3, kernel 6.8; un módulo DDR4-2133 leído de su SPD, un SSD SATA y un HDD sin montar, una Wi-Fi USB con `rtl8192eu` (que cuenta mal los paquetes) y la Ethernet sin cable, ZFS cargado, y una tele por HDMI cuyo EDID no entró en el anexo (llevaba su número de serie) |
| `celeron-g3900-kernel7` | Intel Celeron G3900 (Skylake, sin turbo) | HD Graphics 510 | El mismo equipo, importado del anexo de un informe de la 2026.12.6.1, el 6 de diciembre de 2026. Linux Mint 22.3 con el kernel 7.0; la virtualización apagada en la BIOS (CPUID dice VMX y `/proc/cpuinfo` no), y la tele con su EDID, que prefiere 1360 × 768 |
| `i3-1115g4` | Intel Core i3-1115G4 (Tiger Lake-UP3) | UHD Graphics G4 | Un portátil HP, importado del anexo de un informe de la prueba10, el 23 de noviembre de 2026. El primer Fedora (45, kernel 7.3) y el primer GNOME; un módulo DDR4-3200 leído de su SPD, un NVMe, Wi-Fi Realtek RTL8821CE, batería, y los contadores del controlador de memoria (`uncore_imc_free_running`) con eventos de dos campos |
| `ryzen5-5600g` | AMD Ryzen 5 5600G (Cezanne, APU) | GeForce RTX 4060 | Un sobremesa con una ASUS PRIME A520M-A II, importado del anexo de un informe de la prueba10 sin permisos, el 23 de noviembre de 2026. CachyOS, kernel 7.3; la primera APU de AMD, con la integrada desactivada en la BIOS (no está en el bus PCI); cuatro módulos DDR4 con XMP leídos de su SPD; la RTX 4060 por NVML a PCIe 3.0 × 8, el máximo del procesador |
| `a8-6410` | AMD A8-6410 (Beema, familia 16h) | Radeon R4/R5 (integrada, `radeon`) | Un portátil Lenovo B50-45, importado del anexo de un informe de la prueba11 hecho con el AppImage compatible y sin permisos, el 23 de noviembre de 2026. Fedora 43 con Cinnamon (X11), kernel 6.18, BIOS heredada; el primer AMD anterior a Zen, con `acpi-cpufreq`, `fam15h_power` (su `power1_crit` es el TDP) y la integrada con el driver `radeon`; un disco de platos y el SMBus que el firmware se reserva |
| `fx-8150` | AMD FX-8150 (Zambezi, Bulldozer) | GeForce 210 (`nouveau`) | Un sobremesa con una Gigabyte 970A-DS3P, importado del anexo de un informe de la prueba11 con permisos, el 23 de noviembre de 2026. Arch con el kernel zen, KDE en X11, el AppImage normal (un Bulldozer puede con x86-64-v2); acpi-cpufreq con turbo, `fam15h_power` con su TDP y DDR3L en una placa de SMBIOS anterior a 3.2 |
| `i7-12700kf` | Intel Core i7-12700KF (Alder Lake-S, híbrido) | GeForce RTX 3060 (NVML) | Un sobremesa con una Gigabyte Z690 AORUS ELITE DDR4, importado del anexo de un informe de la prueba11 con permisos, el 23 de noviembre de 2026. Fedora 45, sin gráfica integrada, núcleos P y E, diez unidades (tres en cajas USB) y un mando USB que se llamaba «Controller»: el anexo perdió el modelo de varios nombres PCI |
| `ryzen5-9600x` | AMD Ryzen 5 9600X (Zen 5, Granite Ridge) | Radeon RX 9060 XT (Navi 44) | Un sobremesa con una ASUS TUF GAMING B650M-PLUS WIFI, importado del anexo de un informe de la prueba13, el 26 de noviembre de 2026. Debian 13, kernel 6.12; dos NVMe del mismo modelo, un SSD SATA por USB, Wi-Fi `rtw89`, DDR5 con spd5118 y una tele por HDMI |
| `i7-6700k` | Intel Core i7-6700K (Skylake-S) | GeForce GTX 1060 (`nouveau`) y Radeon RX 7600 (Navi 33) | Un sobremesa con una Gigabyte Z170X-Gaming 3, importado del anexo de un informe de la prueba13 y rehecho con el de la 2026.11.28, el 28 de noviembre de 2026. Fedora 44, kernel 7.3; dos gráficas dedicadas con el monitor en la Radeon, la integrada en `vfio-pci` para una máquina virtual, Vulkan con las dos (NVK y RADV), un puente de red, los límites de potencia abiertos y RAPL legible sin permisos |
| `ryzen-ai9-hx370` | AMD Ryzen AI 9 HX 370 (Zen 5 y Zen 5c, Strix Point) | Radeon 890M (integrada) | Un portátil TUXEDO InfinityBook Pro, importado del anexo de un informe de la 2026.11.28, el 28 de noviembre de 2026. TUXEDO OS 24.04, kernel 7.0; la primera telemetría `gpu_metrics` 3.0, dos L3 distintas, amd-pstate con núcleos favoritos, dos SODIMM DDR5 con spd5118, batería y un USB-C con su fuente |
| `i7-3517u` | Intel Core i7-3517U (Ivy Bridge, BGA) | HD Graphics 4000 y Radeon HD 7570M (Thames, `radeon`), dormida | Un portátil Dell Inspiron 5423, importado del anexo de un informe de la 2026.12.5, el 5 de diciembre de 2026. Ubuntu 26.04, kernel 7.0, GNOME en Wayland; la dedicada con `radeon` en D3cold, `dell_smm`, la raíz en LUKS con LVM (el anexo no guarda de qué partición cuelga), arranque dual con Windows, un SSD SATA y el mSATA de caché sin particiones, la batería sin tensión, dos adaptadores Bluetooth y el SPD del segundo módulo en 0x52 |
| `i5-10500t` | Intel Core i5-10500T (Comet Lake-S, 35 W) | UHD Graphics 630 | Un Lenovo ThinkCentre M80q (Tiny), importado del anexo de un informe de la 2026.12.6.1, el 6 de diciembre de 2026. Debian 13, kernel 6.12, sway en Wayland; chipset Q470, un SODIMM DDR4-3200 leído de dos, un NVMe y un disco SMR, la Wi-Fi y el Bluetooth AX201 (el Bluetooth sin nombre propio), las interfaces de VMware, y la revisión de la placa con el número de serie de la unidad, que el anexo tapa |
| `i5-4590` | Intel Core i5-4590 (Haswell, LGA 1150) | HD Graphics 4600 | Un HP ProDesk 600 G1 SFF, importado del anexo de un informe de la 2026.12.6.1, el 6 de diciembre de 2026. Linux Mint 22.3, kernel 6.8, Cinnamon en X11; chipset Q85, BIOS heredada, un TPM 1.2, cuatro UDIMM DDR3 con su SPD leído sin permisos, un monitor por VGA, un disco duro SATA, una cámara USB con micrófono, un Bluetooth USB, una VPN y dos zonas térmicas de ACPI con valores fijos |
| `core-ultra5-245k` | Intel Core Ultra 5 245K (Arrow Lake-S, híbrido sin Hyper-Threading) | Radeon RX 7900 GRE (Navi 31) e Intel Graphics (integrada, sin monitor) | Un sobremesa con una Gigabyte Z890 GAMING X WIFI7, importado del anexo de un informe de la 2026.12.6.1, el 6 de diciembre de 2026. openSUSE Tumbleweed, kernel 7.3, KDE en Wayland, SELinux; 6 núcleos P y 8 E con un hilo cada uno, la versión del sistema con el relleno «-CF-WCP-IDO» de Gigabyte, la copia MMIO de los límites de potencia a 0 W, dos DDR5 con el SPD de solo su primera página, tres unidades (NVMe, SSD y HDD), Wi-Fi 7 de MediaTek y dos monitores en la dedicada |
| `athlon-ii-x2-250u` | AMD Athlon II X2 250u (K10, Regor, AM3) | Mobility Radeon HD 4250 (RS880, del chipset, `radeon`) | Un HP Omni 100-5010la todo en uno, importado del anexo de un informe de la 2026.12.7 compat, el 7 de diciembre de 2026. Debian 13, kernel 6.12, XFCE en X11; el primer K10, la primera gráfica RS880 y el primer todo en uno: placa de Pegatron con el sistema firmado por HP, BIOS heredada de 2010 sin turbo ni reloj base publicados, `acpi-cpufreq`, la pantalla por LVDS, dos cámaras USB, un SSD de Hikvision y un Bluetooth USB de MERCUSYS |
| `xeon-e3-1270v2` | Intel Xeon E3-1270 V2 (Ivy Bridge, LGA 1155) | Radeon RX 580 2048SP (Polaris 20, amdgpu) | Un sobremesa con una Gigabyte H61M-S1, importado del anexo de un informe de la 2026.11.28, el 29 de noviembre de 2026. Arch con Hyprland (Wayland), kernel 6.18 LTS; el primer Xeon, `intel_cpufreq` en modo pasivo, los límites de potencia abiertos, DDR3L con el SPD de uno de sus dos módulos, cinco unidades (una por USB), dos interfaces de una VPN con nombre propio, Waydroid y los errores del kernel desde el arranque |
| `7800x3d` | AMD Ryzen 7 7800X3D (Zen 4, Raphael, 3D V-Cache) | Radeon RX 7900 XTX (Navi 31) | Un sobremesa con una Gigabyte B650M AORUS ELITE AX, importado del anexo de un informe de la 2026.11.30, el 30 de noviembre de 2026. CachyOS con KDE (Wayland), kernel 7.3, Mesa de git; la primera RDNA 3 dedicada, con OverDrive y el límite de potencia subido, `gigabyte_wmi`, la temperatura del chipset Promontory 21, DDR5 con EXPO y el SMBus sin driver, tres monitores (una tele apagada), una tarjeta de sonido virtual y una VPN |
| `ryzen9-7900` | AMD Ryzen 9 7900 (Zen 4, Raphael) | Radeon RX 550 (Polaris) e integrada | Un sobremesa con una ASUS PRIME B850M-K, importado del anexo de un informe de la prueba13, el 26 de noviembre de 2026. Ubuntu 26.04, kernel 7.0; dos CCD, nct6799, dos DDR5 con un solo spd5118 registrado y dos Seagate con SMART |
| `i7-12700` | Intel Core i7-12700 (Alder Lake-S, híbrido) | UHD Graphics 770 | Un sobremesa con una ASRock H670 Steel Legend, importado del anexo de un informe de la prueba13, el 26 de noviembre de 2026. Debian 13, kernel 6.12, Cinnamon en X11; nct6798, dos NVMe y dos lectores de tarjetas vacíos |
| `ryzen7-5800x` | AMD Ryzen 7 5800X (Zen 3, Vermeer) | GeForce RTX 3070 LHR (nvidia 595) | Un sobremesa con una ASUS TUF GAMING X570-PLUS (WI-FI), importado del anexo de un informe de la prueba13, el 27 de noviembre de 2026. Ubuntu 24.04, kernel 7.0; la BIOS con la base a 4,2 GHz (la de fábrica es 3,8) y el turbo apagado (`cpb` fuera de las banderas y `boost` a 0), amd-pstate con `prefcore`, cuatro DDR4 con XMP, NVML grabada y Docker |
| `ryzen7-5800x-nouveau` | el mismo | la misma con `nouveau` | El mismo equipo con Linux Mint 22.3 desde una unidad USB, kernel 6.14, importado del anexo de otro informe de la prueba13 el 27 de noviembre de 2026: nouveau no publica ningún sensor de la RTX 3070 |
| `ryzen7-5700x` | AMD Ryzen 7 5700X (Zen 3, Vermeer) | Radeon RX 7800 XT (Navi 32) | Un sobremesa con una ASRock B550M-HDV, importado del anexo de un informe de la 2026.12.7, el 7 de diciembre de 2026. Fedora 45, kernel 7.3, GNOME en Wayland, SELinux; la primera Navi 32, el sistema DMI con el relleno «To Be Filled By O.E.M.», la red por un móvil con RNDIS por USB y la Ethernet sin cable, el VA-API de Mesa sin H.264 ni HEVC, OpenCL con ROCm, el sonido de la placa sin códec, dos SSD SATA, zram y dos monitores en la dedicada |
| `ryzen5-5500` | AMD Ryzen 5 5500 (Zen 3, Cezanne sin gráfica) | GeForce RTX 3060 Ti (GA104, nvidia 620) | Un sobremesa con una Gigabyte B550M AORUS ELITE, importado del anexo de un informe de la 2026.12.7, el 7 de diciembre de 2026. CachyOS con el kernel `cachyos-eac` 7.3, KDE en Wayland, systemd-boot; NVML grabada a la vieja (tarjetas, no llamadas), tres DDR4 distintas con el SPD sin bus, `gigabyte_wmi`, un NVMe Kingston NV3 con tres sensores, una memoria USB, dos monitores por HDMI y un aviso del kernel de `nvidia-drm` con su volcado entero |
| `i5-8600k` | Intel Core i5-8600K (Coffee Lake-S, sin Hyper-Threading) | Radeon RX 6600 (Navi 23) | Un sobremesa con una ASUS ROG STRIX Z370-I GAMING, importado del anexo del primer informe que llegó por «Enviar», de la 2026.12.8, el 8 de diciembre de 2026. Ubuntu 26.04 con el kernel 7.0, KDE en Wayland, sin permisos; `intel_pstate` activo con HWP, la virtualización apagada en la BIOS, la telemetría del firmware de una RDNA 2 con OverDrive, el SPD de uno solo de sus dos módulos (el kernel no crea el segundo), un SSD SATA, un NVMe Samsung 960 EVO y un SSD NVMe por USB |
| `celeron-n3060` | Intel Celeron N3060 (Braswell) | HD Graphics 400 (integrada) | Un Chromebook con la placa «Cyan» y el firmware MrChromebox (coreboot), importado del anexo de un informe de la 2026.12.8, el 8 de diciembre de 2026. Debian 13 con el kernel 6.12, LXQt en X11; el primer Braswell, la gráfica que Mesa nombra por sus EU, un eMMC con sus dos zonas de arranque, el EC de Chrome (`cros_ec`) con cuatro ventiladores a 0, el arranque desde un SSD SATA en una caja USB de Ugreen, dos DDR3L sin SMBus y una tele por HDMI |
| `m3-8100y` | Intel Core m3-8100Y (Amber Lake-Y) | UHD Graphics 615 (integrada) | Un Lenovo ThinkPad 11e Yoga Gen 6, convertible, importado del anexo de un informe de la 2026.12.8, el 8 de diciembre de 2026. Debian 13 con el kernel 6.12, MATE en X11, sin permisos y con batería; PL1 a 2,5 W con el TDP rebajado, la memoria soldada sin SPD, un NVMe SK hynix y un puente de LXC parado |
| `i9-12900k` | Intel Core i9-12900K (Alder Lake-S, 8 P + 8 E) | GeForce RTX 3080 LHR (GA102, nvidia 620) | Un HP OMEN 45L con placa Z690, importado del anexo de un informe de la 2026.12.8.1, el 8 de diciembre de 2026. Arch con el kernel `zen` 7.3, KDE en Wayland; NVML grabada como llamadas, con el UUID de la tarjeta tapado, DDR4 con su SPD, un NVMe, un SSD SATA y dos discos, y dos ventiladores de HP a 0 RPM |
| `core-ultra5-225u` | Intel Core Ultra 5 225U (Arrow Lake-U, 2 P + 8 E + 2 LP-E) | Intel Graphics (integrada) | Un Lenovo ThinkPad E14 Gen 7, importado del anexo de un informe de la 2026.12.8.1, el 8 de diciembre de 2026. Arch con el kernel `zen` 7.3, KDE en Wayland, con batería; el primer volcado con núcleos LP-E, el turbo apagado, dos salidas de DisplayLink (`evdi`), DDR5 con su SPD y dos NVMe |
| `custom-apu-0405` | AMD Custom APU 0405 (Zen 2, Van Gogh) | AMD Custom GPU 0405 (integrada) | Una Steam Deck LCD (Valve «Jupiter»), importada del anexo de un informe de la 2026.12.8.1, el 8 de diciembre de 2026. CachyOS con el kernel `deckify` 7.3, KDE en Wayland, con batería; la telemetría 2.4 del firmware, que Silux aún no lee, LPDDR5 soldada con cuatro `spd5118` que el kernel registró sin driver (algo contesta en 0x50–0x53), el `steamdeck_hwmon` con el contrato USB-C, un NVMe 2230 y una microSD |
| `ryzen5-5500-nvml` | AMD Ryzen 5 5500 (Zen 3, Cezanne sin gráfica) | GeForce RTX 3060 Ti (GA104, nvidia 620) | El mismo equipo que `ryzen5-5500`, importado del anexo de un informe de la 2026.12.8.1, el 8 de diciembre de 2026, con el mismo kernel; NVML grabada como llamadas. `ryzen5-5500` se queda por el aviso del kernel con su traza, que este arranque no tiene |
| `ryzen7-5700x-rx580` | AMD Ryzen 7 5700X (Zen 3, Vermeer) | Radeon RX 580 (Polaris 10, GDDR5) | Un sobremesa con una ASUS ROG STRIX B550-F GAMING WIFI II, importado del anexo de un informe en inglés de la 2026.12.8.1, el 8 de diciembre de 2026. Arch con el kernel 7.3, KDE en Wayland, sin permisos; la primera GDDR5 de AMD, la raíz y `/home` en LUKS con btrfs, con su `slaves` y el `statvfs` de cada punto, dos NVMe iguales y un SSD SATA |
| `ryzen7-5700x-7900gre` | AMD Ryzen 7 5700X (Zen 3, Vermeer) | Radeon RX 7900 GRE (Navi 31) | Un sobremesa con una ASUS TUF GAMING B550-PLUS, importado del anexo de un informe en inglés de la 2026.12.8.1, el 9 de diciembre de 2026. KDE neon 24.04 con el kernel xanmod 7.3, con permisos; 14 de sus 16 hilos dan en reposo la misma cifra exacta que el `ryzen7-5700x`, dos DDR4 de 3200 con XMP a 2133 MT/s y una prueba de procesador |
| `ryzen9-3900x` | AMD Ryzen 9 3900X (Zen 2, Matisse) | Radeon RX 6900 XT (Navi 21) | Un sobremesa con una Gigabyte X570 AORUS ELITE (BIOS F39, la misma placa que el `5800x3d`), importado del anexo de un informe en inglés de la 2026.12.8.1, el 9 de diciembre de 2026. Arch con el kernel 7.3.6, KDE en Wayland, con permisos; sin driver de frecuencia, CPPC ni cpuidle (el reloj, por APERF/MPERF), el it87 de fuera del kernel sin el SIV en el nombre junto a `gigabyte_wmi` (las seis sondas en el mismo orden que el `5800x3d`), la raíz en ZFS (tres particiones `zfs_member` y dos zvols; los montajes de ZFS no entran en el anexo), un ext4 en LUKS en un disco USB, cuatro monitores, Docker y libvirt (de los puentes y `veth` queda uno de cada) |
| `ryzen7-8745hs` | AMD Ryzen 7 8745HS (Zen 4, Hawk Point) | Radeon 780M (integrada) | Un mini PC AZW SER8, importado del anexo de un informe en inglés de la 2026.12.8.1, el 9 de diciembre de 2026. Fedora 45 con el kernel 7.3, KDE en Wayland, con permisos; el primer Hawk Point y la primera telemetría `gpu_metrics` 2.1 rellena, amd-pstate con núcleos favoritos, dos SODIMM DDR5-5600 con spd5118, 3 GiB de la RAM reservados para la integrada y un `acpitz` fijo a 20 °C. Sus dos volúmenes LUKS con btrfs salieron del anexo con el mismo nombre (el tapado de la 2026.12.8.1 ponía todos los UUID a cero): corregidos a mano a lo que escribe el tapado de ahora (`luks-…0000` en la partición 3 y `luks-…0001` en la 4), repartiendo los montajes por el `statvfs` de cada uno, hasta un informe nuevo |
| `i5-1340p` | Intel Core i5-1340P (Raptor Lake-P, 4 P + 8 E) | Iris Xe Graphics (integrada, 80 EU) | Un portátil LG gram de 16" (16ZB90R), importado del anexo de un informe en inglés de la 2026.12.8.1, el 9 de diciembre de 2026. Debian sid con el kernel 7.3, KDE en Wayland, con permisos y batería (solo el tope de carga final, 80 %); el primer Raptor Lake, LPDDR4X soldada sin SPD, la raíz en btrfs sobre LUKS y el intercambio cifrado, dos NVMe, un lector de huellas Goodix sin driver, ZeroTier (su interfaz, `ztinterfaz1`: el nombre llevaba el de la red, tapado al importarlo con la regla de ahora) y un puente de libvirt parado |
| `i7-9700t` | Intel Core i7-9700T (Coffee Lake-S, 8 núcleos sin HT) | UHD Graphics 630 + Radeon Lexa (1002:6987 rev. C3, dormida) | Un todo en uno Lenovo IdeaCentre A540-24ICB, importado del anexo de un informe en inglés de la 2026.12.8.1, el 9 de diciembre de 2026. Manjaro con el kernel 7.4.0-rc5, KDE en Wayland, sin permisos; el primer sobremesa con una dedicada dormida, un disco de platos SMR de 2,5", Ethernet sin cable y Tailscale. El anexo llegó sin el SPD de sus dos DDR4 (el filtro del número de serie del monitor los quitó) ni lo que contestan systemd y `modinfo` (la guarda de la gráfica dormida lo impedía): hasta un informe nuevo, su Memoria no enseña los módulos |
| `ryzen3-3100` | AMD Ryzen 3 3100 (Zen 2, Matisse, dos CCX) | Radeon RX 570 (Polaris 10, ASUS) | Un sobremesa con una Biostar B450MH, importado del anexo de un informe de la 2026.12.9, el 10 de diciembre de 2026. CachyOS con el kernel 7.3, KDE en Wayland, sin permisos; la base fijada a mano en la BIOS (4,08 GHz, de fábrica 3,6) con amd-pstate-epp, dos TEAMGROUP-UD4-3000 con XMP, la gráfica con OverDrive y su enlace a PCIe 3.0 ×4 de ×16 en los dos extremos, Ethernet a 100 Mb/s, la raíz en btrfs, zram y ningún driver del Super I/O |
| `ryzen9-7950x` | AMD Ryzen 9 7950X (Zen 4, Raphael) | Radeon RX 7900 XTX (Navi 31, Gigabyte) | Un sobremesa con una ASUS TUF GAMING X670E-PLUS WIFI, importado del anexo de un informe en inglés de la 2026.12.9, el 10 de diciembre de 2026. El primer NixOS, ejecutado dentro de `appimage-run` (el `/etc` del sistema en `/.host-etc` y 17 montajes de solo lectura del entorno); kernel 7.3 de CachyOS, KDE en Wayland, sin permisos (pkexec no se puede usar ahí); cuatro DDR5 con `spd5118` a más de 55 °C, `asus-ec-sensors` sin el Super I/O, dos Commander PRO y el controlador de una 1000D con `corsair-cpro`, una fuente con `corsair-psu`, tres NVMe (dos de ellos en un btrfs sobre los discos enteros, sin `/sys/fs/btrfs` en el anexo) y Wi-Fi 7 con `ath12k` |
| `ryzen9-9950x3d` | AMD Ryzen 9 9950X3D (Zen 5, Granite Ridge, dos CCD) | Radeon RX 9070 XT (Navi 48) + Radeon 610M (integrada) | Un sobremesa con una MSI X870E GAMING PLUS WIFI (MS-7E70), importado del anexo de un informe en inglés de la 2026.12.9, el 11 de diciembre de 2026. CachyOS con el kernel 7.3, KDE en Wayland, con permisos; 96 MiB de L3 en el CCD0 (la V-Cache) y 32 MiB en el CCD1, el `AMDI0101:00` de `amd_3d_vcache` sin su modo en el anexo, y la prioridad de núcleos del CCD1. Al anexo le faltan 26 archivos que quitó por parecerse a la IPv6 del equipo: «Above 4G» y la Resizable BAR pueden salir distintos que en el informe |
| `qemu-kvm-virtio` | Intel Core i5-3210M (Ivy Bridge, como lo ve la VM) | Virtio 1.0 GPU (virgl) | Una máquina virtual de Proxmox (QEMU/KVM), importada del anexo de un informe de la 2026.12.9, el 11 de diciembre de 2026. Arch con el kernel 7.3, Hyprland en Wayland, sin permisos; el primero con virtio de verdad: la red, el disco por virtio-scsi y la gráfica con virgl, que `qemu-kvm` no tiene |
| `i5-2450m` | Intel Core i5-2450M (Sandy Bridge) | HD Graphics 3000 (integrada) | Un portátil Lenovo IdeaPad Z470, importado del anexo de un informe en inglés de la 2026.12.9, el 11 de diciembre de 2026. Arch con `linux-lts` 6.18, Hyprland en Wayland, sin permisos; el primer Sandy Bridge móvil y el primer kernel 6.18 LTS |
| `custom-apu-0405-steamos` | AMD Custom APU 0405 (Zen 2, Van Gogh) | AMD Custom GPU 0405 (integrada) | Una Steam Deck LCD (Valve «Jupiter», BIOS F7A0133), importada del anexo de un informe de la 2026.12.9, el 11 de diciembre de 2026. El primer SteamOS (3.9.8), con el kernel de Valve 7.2.15 (`linux-neptune-72`), KDE en Wayland, con permisos; `k10temp` da Tctl y amdgpu solo `power1` («slowPPT»), la LPDDR5 soldada con los cuatro `spd5118` sin driver que también tiene `custom-apu-0405`, el `steamdeck_hwmon` del kernel de Valve, un NVMe WD SN740 y la raíz en un subvolumen de btrfs de solo lectura montado `rw`. Con SteamOS 3.8.7 y el kernel 6.16.12 (un informe del día antes) no había Tctl y amdgpu daba también `power2` («fastPPT») |
| `ryzen3-4100-acpi-cpufreq` | AMD Ryzen 3 4100 (Renoir) | Radeon RX 550 (Polaris 12, amdgpu) | El mismo sobremesa que `ryzen3-4100` tras actualizar la BIOS a la F67, importado del anexo de un informe de la 2026.12.11, el 12 de diciembre de 2026. Fedora 44, kernel 7.2, con permisos; amd-pstate no se registra y manda acpi-cpufreq, con la máxima con turbo de CPPC en `cpuinfo_max_freq` (4,11 GHz) y el turbo apagado en cada política aunque el `boost` global vale 1; SVM apagado en la BIOS (CPUID lo tiene, `/proc/cpuinfo` no), y el HDMI de un Renoir sin gráfica (su 08:00.0 no es una VGA) |
| `ryzen5-4600h` | AMD Ryzen 5 4600H (Renoir) | GeForce GTX 1650 de portátil (TU117M, nvidia) y Radeon Vega de 6 CU (integrada) | Un portátil HP Pavilion Gaming 15 (placa 87B1, BIOS F.35), importado del anexo de un informe de la 2026.12.12, el 13 de diciembre de 2026. CachyOS en vivo desde un disco USB, kernel 7.3.5, KDE en Wayland, con permisos, sin ninguna partición montada; acpi-cpufreq sin CPPC, con `cpuinfo_max_freq` (4,00 GHz) por encima de sus escalones y un `bios_limit` de 3,00 GHz que no frena el turbo; los dos ventiladores de `hp-wmi`, la tapa cerrada (la pantalla del portátil conectada sin imagen) y `gpu_metrics` 2.2 |
| `ryzen-ai5-430` | AMD Ryzen AI 5 430 (Krackan, 1 Zen 5 y 3 Zen 5c) | Radeon 840M (integrada) | Un portátil ASUS Zenbook 14 UM3406GA, importado del anexo de un informe de la 2026.12.11, el 13 de diciembre de 2026. Arch, kernel 7.3.8, KDE en Wayland, con permisos; el primer Krackan y el primer AMD con los Zen 5c en su propia página, sin `k10temp` (nada se queda con su 00:18.3, 1022:114b), LPDDR5-7500 soldada con un `spd5118` registrado en 0x51, los ventiladores de `asus-nb-wmi` y un puerto USB-C de `ucsi` |

Todos son sin permisos. Lo que se arregle en lo que lee el procesador o la
gráfica se comprueba contra un volcado de Intel y contra el de AMD.

Lo que en AMD se escribió sin la pieza delante: un `k10temp` que publique
Tdie además de Tctl (los Ryzen con desplazamiento: 1700X, 1800X y los
Threadripper de las dos primeras generaciones). Se enseña Tdie, por lo que
dice la documentación del kernel; el 5800X3D solo tiene Tctl.

## Por plataforma

De Gráficos sale todo lo que publica el nodo DRM (identidad, VRAM, tabla DPM,
enlace PCIe, sensores propios) más lo que solo da el ioctl de amdgpu (tipo de
memoria, anchura del bus, ancho de banda, unidades de cómputo y ROP), las tres
APIs y el EDID de cada monitor. De las Intel, el uso por motor y los vatios
salen del PMU de perf leído por el ayudante privilegiado (`gpu_pmu`); el
reposo (RC6) y los motores con sus capacidades, de sysfs sin permisos; y los
códecs que acelera, de VA-API atada a su nodo de render. Su temperatura no
existe por ningún camino. Queda pendiente:

- **Las versiones de `gpu_metrics` de la 1.4 en adelante**, que reordenaron los
  campos, y las 2.x de las APU a partir de la 2.1. Se reconocen y se dejan
  pasar en vez de interpretarlas mal, y ahora se dice cuál es y sale en el
  informe: con eso y el modelo se puede escribir su tabla sin tener la pieza.
  La 2.1 ya se lee: la trajo la captura de un usuario con una Radeon 740M
  donde los recortes salían a guiones. Su segunda temperatura es la del SoC,
  no un punto caliente de la gráfica, y no se enseña como tal. Hay volcados
  de la 1.3 (cinco tarjetas RDNA 3 y RDNA 4), de la 2.1 (la integrada de un
  Ryzen 9 7900) y de la 3.0 (una Radeon 890M); de la 1.4 en adelante y del
  resto de las 2.x no hay pieza a la que preguntar.

**Los motores de la RX 9070 XT, validados el 18 de noviembre de 2026**
(docs/motores-de-graficas.md): «Render / 3D» coincide con la ficha «Uso» y,
desde ese día, con MangoHud (80-86 %), porque es la media del intervalo y no
una lectura suelta. Una sola barra de video, «Video (codificar y
decodificar)»: en el VCN 5.0 decodificar también va por la cola de codificar
(lo dice el `fdinfo` de mpv decodificando por VA-API), y la cifra de la
tarjeta es una. Con Big Buck Bunny de YouTube en AV1 4K, 18 %; grabando la
pantalla con gpu-screen-recorder (HEVC), 76 %; con las dos cosas, 100 %. La
`gpu_metrics` 1.3 de esta tarjeta casa con hwmon (borde, unión y memoria, y
el consumo a 4 W). NVENC y NVDEC, escritos sin una NVIDIA delante.

**El contador del IMC ya está**, que era la otra mitad de esa línea: cuánto
tráfico mueve la memoria ahora mismo, en la ficha, en el árbol de sensores y en
el informe. Sale del PMU del uncore por el ayudante privilegiado (los
contadores de perf piden CAP_PERFMON y `perf_event_paranoid` viene a 2 en
cualquier distribución), y el nombre del PMU cambia con la generación:
`uncore_imc` hasta Comet Lake, `uncore_imc_free_running_N` de Ice Lake en
adelante y `uncore_imc_N` en los de servidor, que además llaman a sus eventos
por el comando de la DRAM. Va en bytes por segundo para compartir con
`membench` el porcentaje del teórico, que si no serían dos cifras de la misma
página que no se pueden comparar. Se validó contra tráfico de tamaño conocido
en el i5-10400: diez GiB leídos a propósito con `memchr` y diez escritos con
`memset`, y el contador vio 9,95 y 10,30 descontando el fondo. En el árbol de
sensores estrena la rama «Tráfico» y el aparato «Memoria», cuyo hueco llevaba
reservado en `_device_order` desde que se escribió el orden, vacío.

**Y es de Intel a propósito, no por falta de ganas.** De Zen 4 en adelante
existe `amd_umc_N`, pero el kernel le registra `format` y no `events/`: los
nombres viven en el JSON de la herramienta `perf` y no en sysfs, así que
habría que escribir el número de evento a mano (`event=0x05` con su
`rdwrmask`) y afirmar lo que significa sin ninguna pieza donde comprobarlo. De
Zen 3 para atrás no hay ni eso: `amd_df` existe y sus eventos de DRAM no están
documentados. Escribir ese camino sería dejarlo estrenándose en la máquina de
otro, que es la forma exacta del `NameError` de `_identidad`. Así que en AMD
sale el aviso gris de que este equipo no lo publica, y cuando aparezca un Zen 4
al que preguntarle, lo que falta es una tabla de posiciones más.

La ficha ya está: los zócalos vacíos van juntos en una línea como las salidas
de vídeo libres, y el título de cada uno sale de `render.slot_names`, que
compone el mínimo que lo distingue («Canal A», y el controlador o el DIMM solo
cuando sin ellos dos se llamarían igual), así que se acabaron los dos «DIMM 0».
Sin SMBIOS no hay zócalo que dar y se numeran «Módulo 1», «Módulo 2»: el `slot`
del SPD es la dirección en el bus i2c y no la posición en la placa.

**ARM se identifica, sin dejar de ser un programa de x86.** Donde no hay
CPUID, `providers/armcpu.py` lee el MIDR de `/proc/cpuinfo` (quién hizo el
núcleo, cuál es y en qué revisión va) y lo cruza con `db.identify_arm`, que
ya estaba escrita y sin usar. Sale «ARM Cortex-A76 r0p0», nombre en clave
«Enyo» y 10-7 nm, en vez de una interrogación. Un big.LITTLE se reparte en tipos de núcleo por el mismo
sitio por el que se reparte un Intel híbrido, que para eso `cpu.types` es una
lista. Lo atado a x86 no se finge: CPUID, DMI, RAPL y el SPD por i2c salen
como «no aplica». El resto (sysfs, hwmon, red, discos) funciona igual porque
sysfs es igual en toda arquitectura.

**NVIDIA ya está probada contra hardware.** Se escribió a ciegas siguiendo la
API documentada, porque en esta máquina no hay ninguna GeForce, y el 26 de
agosto de 2026 llegaron las capturas de dos equipos ajenos: una GTX 1660 Ti
(TU116) y una RTX 3050 Mobile (GA107M). Acertó en casi todo lo comprobable
(anchura de bus, identificadores, UUID, el enlace bajado a PCIe 1.0 en reposo
con su máximo bien leído, los motivos de recorte) así que `nvml.py` y
`providers/nvidia.py` ya no son código de fe. En lo que no acertaba era en los
núcleos CUDA, y se tardó en verlo porque el arreglo estaba escrito: la 3050
seguía diciendo 16 y una RTX 4080 Laptop, 58. Están abajo, en las lecciones. Lo que sigue sin salir en NVIDIA
es el tipo de memoria y los ROPs: NVML no los publica.

⚠ **ARM no se ha ejecutado contra hardware.** Está probado contra
`/proc/cpuinfo` de máquinas reales guardados en `tests/fixtures/arm/`, pero en
esta máquina no hay ningún aarch64. Quien lo pruebe en uno, que contraste con
`lscpu`.

## El voltaje del núcleo en Intel

Validado en un i5-10400: `IA32_PERF_STATUS` devolvió `0x00001bb800001d00`,
cuyos bits 47:32 son 7096, y 7096 ÷ 8192 = 0,8662 V, lo que enseña la ficha.
Es la misma función que lee el de AMD, comprobada antes en un 5800X3D.
