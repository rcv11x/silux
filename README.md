**English** · [Español](README.es.md)

<h1 align="center"><img src="silux/ui/assets/silux.svg" width="110" alt=""><br>Silux</h1>
<p align="center">Silux shows what hardware a Linux PC has and what it is doing: processor, memory, graphics, disks, network, battery and sensors.<br>It does what CPU-Z, GPU-Z and HWMonitor do on Windows, in one program, and when it can't read something it tells you why.</p>
<p align="center"><a href="https://github.com/rcv11x/silux/actions/workflows/appimage.yml"><img src="https://github.com/rcv11x/silux/actions/workflows/appimage.yml/badge.svg" alt="CI"></a> <a href="https://github.com/rcv11x/silux/releases/latest"><img src="https://img.shields.io/github/v/release/rcv11x/silux?label=release&color=B04E0C" alt="Latest release"></a> <a href="https://github.com/rcv11x/silux/releases"><img src="https://img.shields.io/github/downloads/rcv11x/silux/total?label=downloads&color=B04E0C" alt="Downloads"></a> <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-B04E0C" alt="License: GPL-3.0-or-later"></a></p>
<p align="center"><a href="https://github.com/rcv11x/silux/releases/latest/download/silux-x86_64.AppImage"><img src="capturas/en/download.svg" alt="Download"></a></p>
<p align="center"><sub>Older PC or system? <a href="#download">See which one you need</a> · <a href="https://github.com/rcv11x/silux/releases">All versions</a></sub></p>

![Silux's Home](capturas/en/inicio.webp)

| CPU | Caches |
|:---:|:---:|
| ![CPU](capturas/en/cpu.webp) | ![Caches](capturas/en/caches.webp) |
| **Motherboard** | **Graphics** |
| ![Motherboard](capturas/en/placa.webp) | ![Graphics](capturas/en/graficos.webp) |
| **Storage** | **Sensors** |
| ![Storage](capturas/en/almacenamiento.webp) | ![Sensors](capturas/en/sensores.webp) |
| **CPU test** | **Memory test** |
| ![CPU test](capturas/en/prueba-cpu.webp) | ![Memory test](capturas/en/prueba-memoria.webp) |

## What it does

- The hardware: processor, caches, motherboard, memory, graphics, storage, network, devices, battery and system
- Sensors with their minimum, maximum and average, and a log to CSV
- Processor benchmark: renders a scene, checks every tile and gives a score that compares between PCs (experimental)
- Memory benchmark: latency of each cache level and the RAM, and bandwidth (experimental)
- Disk benchmark, checked against fio (experimental)
- English and Spanish, and the terminal: a dump, JSON, the sensors and a report
- Share a disk or memory test's result as an image
- Choose one disk in Storage's reading and writing charts

## Download

Silux is a rolling release: each version is named after the day it comes out (2026.12.26), and the [latest](https://github.com/rcv11x/silux/releases/latest) is the one to use ([direct download](https://github.com/rcv11x/silux/releases/latest/download/silux-x86_64.AppImage)). It ships three AppImages:

| File | Which one |
|---|---|
| `silux-x86_64.AppImage` | This one: almost any PC. A processor from 2008 on (Intel) or 2011 on (AMD), and Ubuntu 22.04, Debian 12, RHEL 9 or newer. |
| `silux-x86_64-compat.AppImage` | For older processors (Core 2, Atom before 2013, Athlon II, Phenom II, Llano, Bobcat) or older systems (Ubuntu 20.04, Debian 11). On an older processor the normal one tells you; on an older system it doesn't, so download this one straight away. |
| `silux-aarch64.AppImage` | Experimental. Raspberry Pi and other 64-bit ARM machines, with a 64-bit system: Debian 11, Ubuntu 20.04 or newer. Tested so far on a Raspberry Pi 3 B+, an Orange Pi 5 Pro and a Snapdragon X Plus. To check your system, `getconf LONG_BIT` has to say 64: it doesn't work on the 32-bit Raspberry Pi OS. |

The first two are for PCs with an Intel or AMD processor, and the third one only for ARM. The wrong one doesn't open, and in the terminal Linux only says "Exec format error": download the one for your machine.

```
chmod +x silux-x86_64.AppImage
./silux-x86_64.AppImage
```

On a server or a minimal system it may need FUSE, a few graphics libraries for the full report, and `sudo` for the data only the administrator can read: [on a server](docs/usage.md#on-a-server).

It tells you when there is a new version: on opening it asks GitHub for the latest release, sending nothing about your PC. You can turn that off in Settings, and it only updates when you press the button.

The other thing it sends, only when you press "Send" on the report: the anonymous report you see in that window comes to me, and is kept on my server and in a private Discord channel. Your IP isn't stored.

<sub>The normal one needs glibc 2.34 or later, and the compat one and the ARM one glibc 2.30 or later, all with [Linux 5.15](docs/kernel.md) (in Spanish) or later. Which processors each one runs on: [compatibility](docs/compatibility.md). The terminal, reports and running from source: [usage](docs/usage.md).</sub>

## Roadmap

- [ ] Record a session: start, pause and stop
- [ ] The last hour in Sensors, and a tray mode
- [ ] A graphics benchmark
- [ ] AMD power limits (PPT, TDC, EDC)
- [ ] ARM out of experimental, tested on more machines (so far, a Raspberry Pi 3 B+, an Orange Pi 5 Pro and a Snapdragon X Plus)

## How Silux is made

I'm rcv11x, a Python developer, and Silux is my project. I develop it with the help of AI, mostly Claude Code, which writes a good part of the code. I decide what gets built and review every change before it goes in.

Every change passes thousands of automated tests, run against the recorded hardware of dozens of real machines, and every version is tried on real hardware, mine and the testers', before it's published.

## Thanks

To everyone who sends reports: with them Silux is tested on machines that are not ours. Whoever has said so is named here, and in About Silux, inside the app.

<!-- thanks:start -->
- Anianin27
- Erziok
- Felix Lara
- jwpitr
- widecoocaa23_
<!-- thanks:end -->

## Supporters

If Silux is useful to you, you can [buy me a coffee on Ko-fi](https://ko-fi.com/rcv11x). Whoever wants to be named is named here, and in About Silux, inside the app.

<!-- donors:start -->
<!-- donors:end -->

## More

- [Usage](docs/usage.md): the terminal, the report for a bug, running from source and what needs administrator rights.
- [Compatibility](docs/compatibility.md): which AppImage, and the hardware Silux has been tested on.
- [What it uses from the system](docs/dependencias.md) (in Spanish), [what's still missing](docs/pendientes.md) (in Spanish) and [what changed in each release](CHANGELOG.en.md).
- [A short architecture](ARCHITECTURE.md), [how to contribute](CONTRIBUTING.md) and [how to report a security problem](SECURITY.md). The rest of `docs/` is in Spanish, starting with the [architecture](docs/arquitectura.md).

## License

GPL-3.0 or later: [LICENSE](LICENSE). The processor table includes data from libcpuid and CPU-X; their notices are in [THIRD_PARTY_NOTICES.md](silux/db/THIRD_PARTY_NOTICES.md).
