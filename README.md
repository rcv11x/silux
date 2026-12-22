**English** · [Español](README.es.md)

# <img src="silux/ui/assets/silux.svg" width="40" align="top" alt=""> Silux

[![CI](https://github.com/rcv11x/silux/actions/workflows/appimage.yml/badge.svg)](https://github.com/rcv11x/silux/actions/workflows/appimage.yml) [![Latest release](https://img.shields.io/github/v/release/rcv11x/silux?label=release)](https://github.com/rcv11x/silux/releases/latest) [![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)

Silux shows what hardware a Linux PC has and what it is doing: processor, memory, graphics, disks, network, battery and sensors.
It does what CPU-Z, GPU-Z and HWMonitor do on Windows, in one program, and when it can't read something it tells you why.

![The CPU test while it renders](capturas/en/prueba-cpu.webp)

| Home | CPU |
|:---:|:---:|
| ![Home](capturas/en/inicio.webp) | ![CPU](capturas/en/cpu.webp) |
| **Caches** | **Motherboard** |
| ![Caches](capturas/en/caches.webp) | ![Motherboard](capturas/en/placa.webp) |
| **Graphics** | **Storage** |
| ![Graphics](capturas/en/graficos.webp) | ![Storage](capturas/en/almacenamiento.webp) |
| **Sensors** | **Memory test** |
| ![Sensors](capturas/en/sensores.webp) | ![Memory test](capturas/en/prueba-memoria.webp) |

## Download

Silux is a rolling release: each version is named after the day it comes out (2026.11.28), and the [latest](https://github.com/rcv11x/silux/releases/latest) is the one to use ([direct download](https://github.com/rcv11x/silux/releases/latest/download/silux-x86_64.AppImage)). It ships two AppImages:

| File | Which one |
|---|---|
| `silux-x86_64.AppImage` | This one: almost any PC. A processor from 2008 on (Intel) or 2011 on (AMD), and Ubuntu 22.04, Debian 12, RHEL 9 or newer. |
| `silux-x86_64-compat.AppImage` | For older processors (Core 2, Atom before 2013, Athlon II, Phenom II, Llano, Bobcat) or older systems (Ubuntu 20.04, Debian 11). On an older processor the normal one tells you; on an older system it doesn't, so download this one straight away. |

```
chmod +x silux-x86_64.AppImage
./silux-x86_64.AppImage
```

On a server or a minimal system it may need FUSE, a few graphics libraries for the full report, and `sudo` for the data only the administrator can read: [on a server](docs/usage.md#on-a-server).

It tells you when there is a new version: on opening it asks GitHub for the latest release, sending nothing about your PC. You can turn that off in Settings, and it only updates when you press the button.

The other thing it sends, only when you press "Send" on the report: the anonymous report you see in that window comes to me, and is kept on my server and in a private Discord channel. Your IP isn't stored.

<sub>The normal one needs glibc 2.34 or later and the compat one glibc 2.30 or later, both with [Linux 5.15](docs/kernel.md) (in Spanish) or later. Which processors each one runs on: [compatibility](docs/compatibility.md). The terminal, reports and running from source: [usage](docs/usage.md).</sub>

## Roadmap

- [x] Identify the hardware: processor, caches, motherboard, memory, graphics, storage, network, devices, battery and system
- [x] Sensors with their minimum, maximum and average, and a log to CSV
- [x] Processor benchmark: renders a scene, checks every tile and gives a score that compares between PCs (experimental)
- [x] Memory benchmark: latency of each cache level and the RAM, and bandwidth (experimental)
- [x] Disk benchmark, checked against fio (experimental)
- [x] English and Spanish, and the terminal: a dump, JSON, the sensors and a report
- [x] Share a disk or memory test's result as an image
- [ ] Choose one disk in Storage's reading and writing charts
- [ ] Record a session: start, pause and stop
- [ ] The last hour of each sensor, and a tray mode
- [ ] A graphics benchmark
- [ ] AMD power limits (PPT, TDC, EDC)
- [ ] ARM processors, tested on real hardware (written, never run on one)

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
