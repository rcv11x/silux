[English](compatibility.md) · **Español**

# Compatibilidad

Qué AppImage elegir y en qué hardware se ha probado Silux. Cada fila dice si
se ha visto funcionar en un equipo de verdad; el detalle de cada equipo está en
[equipos probados](equipos-probados.md).

| | Quiere decir |
|---|---|
| ✅ | Probado en un equipo de verdad, y va bien. |
| ⚠️ | Va, con algo que falta o que sale peor; la nota dice qué. |
| ❌ | No se puede: el hardware o su driver no lo publican. |
| ❔ | Sin probar: escrito sin la pieza delante. |

## Qué AppImage

| Archivo | Para qué equipos |
|---|---|
| `silux-x86_64.AppImage` | El normal: casi cualquier PC, con un procesador de 2008 en adelante (Intel) o de 2011 (AMD). Intel Core i, Pentium y Celeron desde Nehalem; Atom desde 2013; AMD FX, Ryzen, y las A-series y E-series desde Trinity y Kabini (A4/A6/A8/A10-5xxx en adelante, E1/E2 desde 2013). |
| `silux-x86_64-compat.AppImage` | Para procesadores más viejos: Core 2, Atom anteriores a 2013, Athlon II, Phenom II, A-series Llano (A4/A6/A8-3xxx) y E/C-series Bobcat (E-350, E-450, E1-1200, E2-1800, C-60). Si no sabes cuál, prueba primero el normal: si no vale para tu procesador, te lo dice al abrirlo. Y para sistemas más viejos (Ubuntu 20.04, Debian 11): ahí el normal no avisa, así que baja este directamente. |
| `silux-aarch64.AppImage` | Experimental. Raspberry Pi y otros equipos ARM de 64 bits, con un sistema de 64 bits. Probado por ahora en una Raspberry Pi 3 B+, una Orange Pi 5 Pro y un Snapdragon X Plus. |

El normal pide glibc 2.34 o posterior (RHEL 9, Ubuntu 22.04, Debian 12 y
posteriores) y un procesador x86-64-v2. El compat pide glibc 2.30 o posterior
(Ubuntu 20.04, Debian 11 y posteriores) y cualquier procesador de 64 bits.

El de ARM pide también glibc 2.30 o posterior, y cualquier procesador ARM de 64
bits (desde ARMv8.0: vale un Cortex-A53). El sistema también tiene que ser de 64
bits: en una Raspberry Pi 3, 4 o 5 con Raspberry Pi OS de 32 bits no funciona.
Para saber cómo es el tuyo, `getconf LONG_BIT` tiene que decir 64. `uname -m` no
sirve: puede decir `aarch64` en un sistema de 32 bits.

Un AppImage para el otro tipo de procesador no se abre. En la terminal, Linux
dice «Formato de ejecutable incorrecto» («Exec format error») y Silux no puede
cambiarlo: baja el de tu equipo.

## Procesadores

| Procesadores | Probado en | | Notas |
|---|---|---|---|
| Intel Core Ultra 200, de sobremesa | Core Ultra 5 245K, Core Ultra 9 285K | ✅ | |
| Intel Core Ultra 200, de portátil | Core Ultra 5 225U, Core Ultra 5 225H | ⚠️ | Algún dato no cuadra con la ficha de Intel: la tecnología en el 225U, y los relojes base y máximo en el 225H. |
| Intel Core de 9.ª a 13.ª generación | i7-9700T, i5-10400, i5-10500T, i7-10700F, i5-1135G7, i3-1115G4, i5-12450H, i7-12700, i7-12700KF, i9-12900K, i5-1340P, i5-13400 | ✅ | Los híbridos, con sus núcleos P y E por separado. |
| Intel Core de 2.ª a 8.ª generación, y los Celeron y Xeon E3 de entonces | i3-2350M, i5-2450M, i5-3330, i7-3517U, Xeon E3-1270 V2, i5-4570, i5-4590, i7-4710HQ, i7-4790, i5-5200U, i7-6700K, Celeron G3900, i5-8350U, i5-8600K, m3-8100Y | ✅ | |
| Intel de bajo consumo | Celeron N3060, Celeron N4000, N100 | ✅ | |
| Intel Core 2, y Celeron y Atom de la misma época | Core 2 Duo T5550, Core 2 Duo P8400, Core 2 Duo E7400, Celeron 560, Atom N470 | ✅ | Con el AppImage compatible. Sin consumo ni voltaje: no los publican. |
| Otros Intel: Core de 1.ª y 14.ª generación, Core Ultra 100, 200V y 300 | — | ❔ | |
| AMD Ryzen, de Zen a Zen 3 | Athlon 3000G, Ryzen 5 2500U, Ryzen 3 3100, Ryzen 9 3900X, Ryzen 3 4100, Ryzen 5 4600H, Ryzen 5 5500, Ryzen 5 5600G, Ryzen 7 5700X, Ryzen 7 5700X3D, Ryzen 7 5800X, Ryzen 7 5800X3D, Ryzen 7 5700U, Ryzen 7 5825U, Steam Deck LCD | ✅ | |
| AMD Ryzen con Zen 3+, los 6000 de portátil | — | ❔ | |
| AMD Ryzen con Zen 4 | Ryzen 7 155, Ryzen 7 7800X3D, Ryzen 9 7900, Ryzen 9 7950X, Ryzen 7 8700G, Ryzen 7 8745HS | ✅ | |
| AMD Ryzen con Zen 5 | Ryzen 5 9600X, Ryzen 7 9850X3D, Ryzen 9 9950X3D, Ryzen AI 5 430, Ryzen AI 9 HX 370, Ryzen AI Max+ 395 | ✅ | |
| AMD anteriores a Zen | Athlon II X2 250u, FX-8150, A8-6410 | ⚠️ | No publican su reloj base. En un A8-6410, el TDP cuenta como límite crítico del consumo. |
| Xeon de servidor, con uno o varios zócalos | 2 × Xeon E5-2640 | ⚠️ | El tráfico de la memoria es solo el del primer procesador. Los ventiladores y los voltajes que lleva la controladora de gestión (BMC) no se leen. |
| Threadripper y EPYC, con uno o varios zócalos | — | ❔ | |
| ARM de 64 bits | Cortex-A53 (Raspberry Pi 3 B+), Cortex-A76 y A55 (Orange Pi 5 Pro, RK3588), Snapdragon X Plus X1P-64-100 (Surface Pro 11) | ⚠️ | Experimental, con el AppImage de ARM. No tienen contador de consumo. Los de 32 bits no sirven. |

## Gráficas

| Gráficas | Probado en | | Notas |
|---|---|---|---|
| AMD dedicadas, con `amdgpu` | RX 9070 XT, RX 9060 XT, RX 7900 XTX, RX 7900 GRE, RX 7800 XT, RX 7600, RX 6900 XT, RX 6600, RX 5500 XT, RX 580, RX 570, RX 550 | ✅ | |
| AMD integradas, con `amdgpu` | Radeon 8060S, 890M, 840M, 780M, 740M y 610M, Vega 3, Vega 8, las Vega de los Ryzen 4000 y 5000, Steam Deck LCD | ✅ | La telemetría del firmware, en las versiones 2.1 y 3.0. De las 2.2 a 2.4 se lee solo por qué se limitan, y las demás se reconocen y no se leen, así que en unas cuantas faltan datos. |
| AMD con `radeon` | Radeon R4/R5, Radeon HD 4250 | ⚠️ | Menos datos que con `amdgpu`. |
| Intel integradas, con `i915` | UHD 770, 630, 620, 615, 600 y G4, Iris Xe, HD 5500, 4600, 4000, 3000, 2500, 510 y 400, las de Arrow Lake y del N100, GM965, GMA 3150 | ⚠️ | Sin permisos, el nombre, los relojes y el reposo. El uso de cada motor y el consumo piden permisos, y todavía no se han comparado con `intel_gpu_top`. No tienen temperatura propia. En las del chipset (GM965), tampoco reloj ni consumo. |
| Intel Arc dedicadas, con `i915` | Arc A770 | ⚠️ | Con temperatura, consumo y memoria. El uso no se lee todavía. |
| Intel con `xe` | — | ❔ | |
| NVIDIA con el driver propietario | RTX 5080, RTX 4080 SUPER, RTX 4070 Ti SUPER, RTX 4060, RTX 4050 Laptop, RTX 3080, RTX 3070, RTX 3060 Ti, RTX 3060, RTX 3050 Mobile, GTX 1650 de portátil | ✅ | Sin tipo de memoria ni ROPs: NVML no los publica. Que Silux deje dormir la de un portátil, probado en un modelo. |
| NVIDIA GTX 16 de sobremesa con el driver propietario | GTX 1660 Ti | ⚠️ | Vista solo en capturas de una versión anterior. Falta un informe con la de ahora. |
| NVIDIA RTX 20, GTX 10 y anteriores con el driver propietario | — | ❔ | |
| NVIDIA con `nouveau` | RTX 3070, GTX 1060, GeForce 210, GeForce 9500 GT, Quadro NVS 160M | ⚠️ | Menos datos; el ventilador sale en «Uso» de Sensores. |
| Dedicadas que solo se han visto dormidas | GTX 850M, Radeon HD 7570M, Radeon 540X | ⚠️ | Silux las reconoce sin despertarlas. Sus datos, despiertas, no se han probado. |
| Gráficas de ARM | VideoCore IV (Raspberry Pi 3 B+), Mali-G610 (Orange Pi 5 Pro), Adreno X1-85 (Snapdragon X Plus) | ⚠️ | Ninguna de las tres publica su uso. De la VideoCore IV tampoco hay temperatura. Las demás, sin probar. |

## Memoria

| Memoria | | Notas |
|---|---|---|
| DDR4, con su SPD y XMP | ✅ | De XMP, solo el primer perfil. |
| DDR3 y DDR3L | ✅ | |
| DDR2 | ✅ | Vista solo en portátiles. |
| DDR5 | ⚠️ | En unos equipos se lee su SPD entero; en otros, solo una parte o nada. Cuando se lee entero, salen también sus perfiles XMP y EXPO, con sus tiempos y su voltaje. |
| Memoria soldada | ⚠️ | No lleva SPD. Sin permisos solo sale su tipo, y solo si el procesador lleva gráfica de AMD. |
| ECC, registrada, CAMM2 y CUDIMM | ❔ | |

## Discos

| Discos | | Notas |
|---|---|---|
| NVMe, SSD SATA y discos de platos | ✅ | Con su SMART, que pide al administrador. |
| Por USB: cajas y pendrives | ✅ | |
| Lectores de tarjetas | ✅ | Una ranura vacía no sale como un disco. |
| eMMC y tarjetas microSD | ⚠️ | Una tarjeta SD sale como tal, y una eMMC como «SSD». No guardan un diagnóstico SMART. |
| RAID y discos SAS | ❔ | |
| La prueba de disco | ⚠️ | Experimental. Comparada con fio en NVMe, y probada en SATA, en un disco de platos y por USB, con ext4, btrfs, exFAT y FAT32. La escritura aleatoria 4K con 32 peticiones, en btrfs, sale un 12-15 % baja. |
| La prueba de disco en NTFS | ❔ | |

## Sistemas

| Sistema | | Notas |
|---|---|---|
| Fedora 43 a 45, Debian 13 y sid, Ubuntu 24.04, 25.10 y 26.04, Linux Mint 22.3, Arch, CachyOS, Manjaro, Bazzite, openSUSE Tumbleweed, NixOS, SteamOS, KDE neon, TUXEDO OS | ✅ | |
| Gentoo con OpenRC, antiX y Void con runit | ✅ | |
| Ubuntu 20.04 | ✅ | Con el AppImage compatible. |
| KDE Plasma, GNOME, XFCE, Cinnamon, MATE, LXQt, IceWM, bspwm, Hyprland, sway, niri | ✅ | |
| Linux 5.15 o posterior | ✅ | |
| Linux 5.10 | ⚠️ | Abre, y Sistema avisa de lo que falta. |
| Máquinas virtuales QEMU/KVM | ⚠️ | Sin sensores ni frecuencia: la máquina no los tiene. |
| Contenedores | ✅ | La prueba de disco, sin io_uring, mide con hilos. |
