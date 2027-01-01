**English** · [Español](compatibilidad.md)

# Compatibility

Which AppImage to pick, and the hardware Silux has been tested on. Each row
says whether it has been seen working on a real machine; the detail of each
machine is in [tested machines](equipos-probados.md) (in Spanish).

| | Means |
|---|---|
| ✅ | Tested on a real machine, and it works. |
| ⚠️ | Works, with something missing or weaker; the note says what. |
| ❌ | Can't be done: the hardware or its driver doesn't publish it. |
| ❔ | Not tested: written without the hardware at hand. |

## Which AppImage

| File | Which machines |
|---|---|
| `silux-x86_64.AppImage` | The regular one: almost any PC, with a processor from 2008 on (Intel) or 2011 on (AMD). Intel Core i, Pentium and Celeron from Nehalem; Atom from 2013; AMD FX, Ryzen, and the A-series and E-series from Trinity and Kabini (A4/A6/A8/A10-5xxx onwards, E1/E2 from 2013). |
| `silux-x86_64-compat.AppImage` | For older processors: Core 2, Atom before 2013, Athlon II, Phenom II, Llano A-series (A4/A6/A8-3xxx) and Bobcat E/C-series (E-350, E-450, E1-1200, E2-1800, C-60). If you don't know which, try the regular one first: if it can't run on your processor, it tells you when you open it. And for older systems (Ubuntu 20.04, Debian 11): there the regular one doesn't warn you, so download this one straight away. |
| `silux-aarch64.AppImage` | Experimental. Raspberry Pi and other 64-bit ARM machines, with a 64-bit system. Tested so far on a Raspberry Pi 3 B+, an Orange Pi 5 Pro and a Snapdragon X Plus. |

The regular one needs glibc 2.34 or later (RHEL 9, Ubuntu 22.04, Debian 12 and
newer) and an x86-64-v2 processor. The compat one needs glibc 2.30 or later
(Ubuntu 20.04, Debian 11 and newer) and any 64-bit processor.

The ARM one also needs glibc 2.30 or later, and any 64-bit ARM processor
(ARMv8.0 onwards: a Cortex-A53 will do). The system has to be 64-bit too: on a
Raspberry Pi 3, 4 or 5 with the 32-bit Raspberry Pi OS it doesn't work. To check
yours, `getconf LONG_BIT` has to say 64. `uname -m` won't do: it can say
`aarch64` on a 32-bit system.

An AppImage for the other kind of processor doesn't open. In the terminal,
Linux says "Exec format error" and Silux can't change that: download the one for
your machine.

## Processors

| Processors | Tested on | | Notes |
|---|---|---|---|
| Intel Core Ultra 200, desktop | Core Ultra 5 245K, Core Ultra 9 285K | ✅ | |
| Intel Core Ultra 200, laptop | Core Ultra 5 225U, Core Ultra 5 225H | ⚠️ | Some values don't match Intel's sheet: the process node on the 225U, and the base and maximum clocks on the 225H. |
| Intel Core, 9th to 13th generation | i7-9700T, i5-10400, i5-10500T, i7-10700F, i5-1135G7, i3-1115G4, i5-12450H, i7-12700, i7-12700KF, i9-12900K, i5-1340P, i5-13400 | ✅ | Hybrids, with their P and E cores apart. |
| Intel Core, 2nd to 8th generation, and the Celerons and Xeon E3 of that time | i3-2350M, i5-2450M, i5-3330, i7-3517U, Xeon E3-1270 V2, i5-4570, i5-4590, i7-4710HQ, i7-4790, i5-5200U, i7-6700K, Celeron G3900, i5-8350U, i5-8600K, m3-8100Y | ✅ | |
| Low-power Intel | Celeron N3060, Celeron N4000, N100 | ✅ | |
| Intel Core 2, and Celerons and Atoms of that time | Core 2 Duo T5550, Core 2 Duo P8400, Core 2 Duo E7400, Celeron 560, Atom N470 | ✅ | With the compat AppImage. No power or voltage: they don't publish them. |
| Other Intel: 1st and 14th generation Core, Core Ultra 100, 200V and 300 | — | ❔ | |
| AMD Ryzen, Zen to Zen 3 | Athlon 3000G, Ryzen 5 2500U, Ryzen 3 3100, Ryzen 9 3900X, Ryzen 3 4100, Ryzen 5 4600H, Ryzen 5 5500, Ryzen 5 5600G, Ryzen 7 5700X, Ryzen 7 5700X3D, Ryzen 7 5800X, Ryzen 7 5800X3D, Ryzen 7 5700U, Ryzen 7 5825U, Steam Deck LCD | ✅ | |
| AMD Ryzen with Zen 3+, the 6000 laptop series | — | ❔ | |
| AMD Ryzen with Zen 4 | Ryzen 7 155, Ryzen 7 7800X3D, Ryzen 9 7900, Ryzen 9 7950X, Ryzen 7 8700G, Ryzen 7 8745HS | ✅ | |
| AMD Ryzen with Zen 5 | Ryzen 5 9600X, Ryzen 7 9850X3D, Ryzen 9 9950X3D, Ryzen AI 5 430, Ryzen AI 9 HX 370, Ryzen AI Max+ 395 | ✅ | |
| AMD before Zen | Athlon II X2 250u, FX-8150, A8-6410 | ⚠️ | They don't publish their base clock. On an A8-6410, the TDP counts as the critical power limit. |
| Server Xeons, with one or more sockets | 2 × Xeon E5-2640 | ⚠️ | Memory traffic is only the first processor's. Fans and voltages handled by the management controller (BMC) aren't read. |
| Threadripper and EPYC, with one or more sockets | — | ❔ | |
| 64-bit ARM | Cortex-A53 (Raspberry Pi 3 B+), Cortex-A76 and A55 (Orange Pi 5 Pro, RK3588), Snapdragon X Plus X1P-64-100 (Surface Pro 11) | ⚠️ | Experimental, with the ARM AppImage. They have no power counter. 32-bit ones aren't supported. |

## Graphics

| Graphics | Tested on | | Notes |
|---|---|---|---|
| Dedicated AMD, with `amdgpu` | RX 9070 XT, RX 9060 XT, RX 7900 XTX, RX 7900 GRE, RX 7800 XT, RX 7600, RX 6900 XT, RX 6600, RX 5500 XT, RX 580, RX 570, RX 550 | ✅ | |
| Integrated AMD, with `amdgpu` | Radeon 8060S, 890M, 840M, 780M, 740M and 610M, Vega 3, Vega 8, the Vega in the Ryzen 4000 and 5000, Steam Deck LCD | ✅ | Firmware telemetry in versions 2.1 and 3.0. From 2.2 to 2.4 only why they are held back is read, and the others are recognized but not read, so quite a few of these miss some data. |
| AMD with `radeon` | Radeon R4/R5, Radeon HD 4250 | ⚠️ | Less data than with `amdgpu`. |
| Integrated Intel, with `i915` | UHD 770, 630, 620, 615, 600 and G4, Iris Xe, HD 5500, 4600, 4000, 3000, 2500, 510 and 400, Arrow Lake's and the N100's, GM965, GMA 3150 | ⚠️ | Without permissions, the name, the clocks and the idle time. Each engine's usage and the power need permissions, and haven't been checked against `intel_gpu_top` yet. They have no temperature of their own. Chipset ones (GM965) have no clock or power either. |
| Dedicated Intel Arc, with `i915` | Arc A770 | ⚠️ | With temperature, power and memory. Usage isn't read yet. |
| Intel with `xe` | — | ❔ | |
| NVIDIA with the proprietary driver | RTX 5080, RTX 4080 SUPER, RTX 4070 Ti SUPER, RTX 4060, RTX 4050 Laptop, RTX 3080, RTX 3070, RTX 3060 Ti, RTX 3060, RTX 3050 Mobile, laptop GTX 1650 | ✅ | No memory type or ROPs: NVML doesn't publish them. Letting a laptop's GPU sleep, tested on one model. |
| NVIDIA GTX 16 for desktops with the proprietary driver | GTX 1660 Ti | ⚠️ | Seen only in screenshots of an earlier version. A report from the current one is missing. |
| NVIDIA RTX 20, GTX 10 and older with the proprietary driver | — | ❔ | |
| NVIDIA with `nouveau` | RTX 3070, GTX 1060, GeForce 210, GeForce 9500 GT, Quadro NVS 160M | ⚠️ | Less data; the fan shows under «Usage» in Sensors. |
| Dedicated cards only seen asleep | GTX 850M, Radeon HD 7570M, Radeon 540X | ⚠️ | Silux recognizes them without waking them. Their data when awake hasn't been tested. |
| ARM graphics | VideoCore IV (Raspberry Pi 3 B+), Mali-G610 (Orange Pi 5 Pro), Adreno X1-85 (Snapdragon X Plus) | ⚠️ | None of them publishes its usage, and the VideoCore IV gives no temperature either. The rest, untested. |

## Memory

| Memory | | Notes |
|---|---|---|
| DDR4, with its SPD and XMP | ✅ | Of XMP, only the first profile. |
| DDR3 and DDR3L | ✅ | |
| DDR2 | ✅ | Seen on laptops only. |
| DDR5 | ⚠️ | On some machines its whole SPD is read; on others, only part of it or none. Where it's read whole, its XMP and EXPO profiles show too, with their timings and voltage. |
| Soldered memory | ⚠️ | It has no SPD. Without permissions only its type shows, and only if the processor has AMD graphics. |
| ECC, registered, CAMM2 and CUDIMM | ❔ | |

## Disks

| Disks | | Notes |
|---|---|---|
| NVMe, SATA SSDs and hard disks | ✅ | With their SMART, which needs the administrator. |
| Over USB: enclosures and pen drives | ✅ | |
| Card readers | ✅ | An empty slot isn't listed as a disk. |
| eMMC and microSD cards | ⚠️ | An SD card shows as such, and an eMMC as "SSD". They keep no SMART data. |
| RAID and SAS disks | ❔ | |
| The disk test | ⚠️ | Experimental. Checked against fio on NVMe, and tested on SATA, a hard disk and USB, with ext4, btrfs, exFAT and FAT32. Random 4K writes with 32 requests come out 12-15 % low on btrfs. |
| The disk test on NTFS | ❔ | |

## Systems

| System | | Notes |
|---|---|---|
| Fedora 43 to 45, Debian 13 and sid, Ubuntu 24.04, 25.10 and 26.04, Linux Mint 22.3, Arch, CachyOS, Manjaro, Bazzite, openSUSE Tumbleweed, NixOS, SteamOS, KDE neon, TUXEDO OS | ✅ | |
| Gentoo with OpenRC, antiX and Void with runit | ✅ | |
| Ubuntu 20.04 | ✅ | With the compat AppImage. |
| KDE Plasma, GNOME, XFCE, Cinnamon, MATE, LXQt, IceWM, bspwm, Hyprland, sway, niri | ✅ | |
| Linux 5.15 or later | ✅ | |
| Linux 5.10 | ⚠️ | Opens, and System says what is missing. |
| QEMU/KVM virtual machines | ⚠️ | No sensors or frequency: the machine has none. |
| Containers | ✅ | The disk test, without io_uring, measures with threads. |
