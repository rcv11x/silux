<!--
Silux is a rolling release: publish it as a normal release, not a
prerelease, with its version as the tag and the title («2026.11.28»). A
correction of a published version, the same day, takes a fourth number
(«2026.12.8.1»). A big version has a code name: it goes in the title, never
in the tag («2026.12.17 «Thompson»»), and opens each language's notes as its
CHANGELOG's heading does, without the day («## 2026.12.17 "Thompson"»). The
notes of a release: which AppImage to download, and everything that changes,
every line of the version's CHANGELOG entry in both languages, as it says
it, and not a selection (2026.12.17's are the example). Highlights (only for
something big), Improved, Fixed and Known issues, for intermediate and
advanced users: one line per change, to the point, saying what changes for
the user. Naming the part or the case (a sleeping
AMD graphics card, a recent Mesa, SATA disks) is fine when it helps someone
tell whether it affects them; how it's built inside (function, file or
module names) and figures in the lines are not (a reference, such as the
PCs it was measured on, goes in a short note at the end). Only Highlights
start in bold. English first, with "" quotes, and under it, in the
<details>, the Spanish of the version's CHANGELOG entry. How to write them:
«How public text is written» in AGENTS.md. Copy this, fill the sections,
drop an empty one, leave the tables and the lines under them as they are (the
last says where the source code of what the AppImages carry is, which the GPL
and the LGPL ask for; only if the version comes out without the one for ARM,
on purpose, take its row, its line and its mention away in both languages)
and put the tag in place of VERSION in the four links: two to the notices and
two to the whole CHANGELOG.
-->
| File | |
|---|---|
| `silux-x86_64.AppImage` | This one: almost any PC. A processor from 2008 on (Intel) or 2011 on (AMD), and Ubuntu 22.04, Debian 12, RHEL 9 or newer. |
| `silux-x86_64-compat.AppImage` | For older processors (Core 2, Atom before 2013, Athlon II, Phenom II, Llano, Bobcat) or older systems (Ubuntu 20.04, Debian 11). On an older processor the normal one tells you; on an older system it doesn't, so download this one straight away. |
| `silux-aarch64.AppImage` | Experimental. Raspberry Pi and other 64-bit ARM machines, with a 64-bit system: Debian 11, Ubuntu 20.04 or newer. Tested so far on a Raspberry Pi 3 B+, an Orange Pi 5 Pro and a Snapdragon X Plus. To check your system, `getconf LONG_BIT` has to say 64: it doesn't work on the 32-bit Raspberry Pi OS. |

The first two are for PCs with an Intel or AMD processor, and the third one only for ARM. The wrong one doesn't open, and in the terminal Linux only says "Exec format error": download the one for your machine.

<sub>The normal one needs glibc 2.34 or later, and the compat one and the ARM one glibc 2.30 or later. The licenses of Qt, Python and the other libraries inside, and where to get their source code: [third-party notices](https://github.com/rcv11x/silux/blob/VERSION/silux/db/THIRD_PARTY_NOTICES.md#dentro-de-cada-appimage) (in Spanish).</sub>

### 🚀 Highlights

- **…**

### ✨ Improved

- …

### 🐛 Fixed

- …

### ⚠️ Known issues

- …

Full list: [CHANGELOG.en.md](https://github.com/rcv11x/silux/blob/VERSION/CHANGELOG.en.md)

<details><summary>Español</summary>

| Archivo | |
|---|---|
| `silux-x86_64.AppImage` | Este: casi cualquier PC. Un procesador desde 2008 en Intel o desde 2011 en AMD, y Ubuntu 22.04, Debian 12, RHEL 9 o más nuevo. |
| `silux-x86_64-compat.AppImage` | Para procesadores más viejos (Core 2, Atom anteriores a 2013, Athlon II, Phenom II, Llano, Bobcat) o sistemas más viejos (Ubuntu 20.04, Debian 11). Con un procesador viejo, el normal te lo dice; con un sistema viejo no, así que baja este directamente. |
| `silux-aarch64.AppImage` | Experimental. Raspberry Pi y otros equipos ARM de 64 bits, con un sistema de 64 bits: Debian 11, Ubuntu 20.04 o más nuevo. Probado por ahora en una Raspberry Pi 3 B+, una Orange Pi 5 Pro y un Snapdragon X Plus. Para saber cómo es tu sistema, `getconf LONG_BIT` tiene que decir 64: en Raspberry Pi OS de 32 bits no funciona. |

Los dos primeros son para PC con procesador Intel o AMD, y el tercero, solo para ARM. El que no es no se abre, y en la terminal Linux solo dice «Formato de ejecutable incorrecto» («Exec format error»): baja el de tu equipo.

<sub>El normal necesita glibc 2.34 o más nueva, y el compat y el de ARM, glibc 2.30 o más nueva. Las licencias de Qt, Python y las demás bibliotecas que llevan dentro, y dónde está su código fuente: [avisos de terceros](https://github.com/rcv11x/silux/blob/VERSION/silux/db/THIRD_PARTY_NOTICES.md#dentro-de-cada-appimage).</sub>

### 🚀 Destacado

- **…**

### ✨ Mejoras

- …

### 🐛 Arreglos

- …

### ⚠️ Problemas conocidos

- …

Lista completa: [CHANGELOG.md](https://github.com/rcv11x/silux/blob/VERSION/CHANGELOG.md)

</details>
