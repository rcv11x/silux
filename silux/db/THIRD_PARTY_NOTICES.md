# Avisos de terceros

Silux es software libre bajo la GPL-3.0 o posterior; el texto completo está
en `LICENSE`. La tabla con que identifica los procesadores,
`silux/db/cpu_ids.json`, se generó con los datos de cuatro proyectos y de AMD,
la de las unidades de los contadores de los discos,
`silux/db/smart_units.json`, con los de smartmontools, y la de los
fabricantes de memoria, `silux/db/jep106.json`, con la de OpenOCD. Sus avisos van aquí
tal como piden sus licencias, en el repositorio, en el paquete de pip y
dentro de cada AppImage. Lo que solo llevan las AppImage (Python, Qt y sus
bibliotecas) está al final, en «Dentro de cada AppImage».

## libcpuid

<https://github.com/anrieff/libcpuid>, y su fork
<https://github.com/rcv11x/libcpuid>, que es de donde se genera ahora.

De sus tablas de reconocimiento (`libcpuid/recog_intel.c`,
`libcpuid/recog_amd.c` y `libcpuid/recog_arm.c`) salen los nombres en clave,
los nodos de fabricación y los patrones de nombre comercial de los
procesadores x86, y los nombres de los núcleos ARM. `silux/db/__init__.py`
reescribe en Python su forma de emparejarlos: los mismos pesos y el mismo
lenguaje de patrones. De sus volcados de prueba (`tests/`) sale
`tests/fixtures/referencias_cpu.json`, con el que se comprueba la tabla.

```
Copyright 2008  Veselin Georgiev,
anrieffNOSPAM @ mgail_DOT.com (convert to gmail)

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions
are met:

1. Redistributions of source code must retain the above copyright
   notice, this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright
   notice, this list of conditions and the following disclaimer in the
   documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR
IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES
OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT,
INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT
NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## Linux

<https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git>

De `arch/x86/include/asm/intel-family.h`, en la etiqueta que dice
`silux/db/cpu_ids.json` (`sources.linux`), salen la familia y el modelo de
cada microarquitectura de Intel y su nombre: la tabla los mira cuando la de
libcpuid no reconoce un procesador. Se toman los números y los nombres, que
son datos, no código. El archivo es del kernel Linux, bajo la GPL-2.0.

De la misma forma, `tools/gen_linux_tables.py` toma los datos de los equipos
sin CPUID o sin DMI, en la etiqueta que dice cada tabla (`linux`):

- `silux/db/arm_cores.json`: el número y el nombre de los núcleos ARM que le
  faltan a libcpuid, de `arch/arm64/include/asm/cputype.h` (GPL-2.0).
- `silux/db/device_tree.json`: a quién corresponde cada prefijo de fabricante
  y qué identificadores son un SoC, de `Documentation/devicetree/bindings`
  (`vendor-prefixes.yaml`, `arm/` y `riscv/`; GPL-2.0 o BSD de 2 cláusulas,
  según el archivo).
- `silux/db/network_cards.json`: cómo se llama cada tarjeta Wi-Fi SDIO y cada
  chip de Ethernet por USB de Microchip, por sus dos números, de
  `include/linux/mmc/sdio_ids.h` y `drivers/net/usb/lan78xx.c` (GPL-2.0).

## amd.com

<https://www.amd.com/en/products/specifications/processors.html>

De la tabla de especificaciones de AMD salen el nombre en clave, el
encapsulado, el nodo y la fecha de lanzamiento de cada modelo que lista
(`amd_models` en `silux/db/cpu_ids.json`), con la página de cada uno como
fuente. Son datos de AMD, no código: la tabla usa los tres primeros cuando
libcpuid no reconoce un procesador o no sabe su nodo o su encapsulado. Nueve
fechas que otros documentos de AMD desmienten se corrigen con ellos, o se
quitan (`AMD_LAUNCH_FIXES` en `tools/gen_cpu_db.py`).

## Intel ARK

<https://www.intel.com/content/www/us/en/ark.html>

De las fichas de Intel sale el trimestre en que se lanzó cada modelo
(`silux/db/intel_specs.json`), con la página de cada uno como fuente. Son
datos de Intel, no código, leídos de páginas guardadas a mano
(`tools/gen_intel_specs.py`).

## cpuid

<https://etallen.com/cpuid.html>

De las tablas de microarquitectura de `cpuid.c` (`decode_uarch_intel` y
`decode_uarch_amd`), en la versión que dice `sources.cpuid` de
`silux/db/cpu_ids.json`, sale el nodo de fabricación por familia y modelo
(`cpuid_nodes`): la tabla lo usa cuando ninguna otra fuente da el nodo de un
procesador. Se toman los datos, no el código.

```
cpuid dumps CPUID information for each CPU.
Copyright 2003,2004,2005,2006,2010,2011,2012,2013,2014,2015,2016,2017,2018,
2020,2021,2022,2023,2024,2025,2026 by Todd Allen.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.
```

## CPU-X

<https://github.com/TheTumultuousUnicornOfDarkness/CPU-X>

De su tabla de encapsulados (`src/core/databases.h`) sale el encapsulado de
cada procesador.

```
Copyright © 2014-2025 The Tumultuous Unicorn Of Darkness

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
```

Es la misma licencia que la de Silux, cuyo texto completo está en `LICENSE`.

## smartmontools

<https://github.com/smartmontools/smartmontools>

De su base de datos de discos (`drivedb/drivedb.h`), en el commit que dice
`silux/db/smart_units.json` (`sources.smartmontools`), salen los patrones del
modelo de cada familia de discos, la unidad en que cuentan lo escrito y lo
leído (atributos 241, 242, 246 y 247) y qué atributo lleva la vida de un SSD:
lo que dice el nombre que smartmontools le da a cada uno. Cuando el
`drivedb.h` que instala smartmontools en el sistema es más nuevo, Silux lee
ese en su lugar. Se toman los datos, no el código.

```
drivedb.h - smartmontools drive database file

Copyright (C) 2003-11 Philip Williams, Bruce Allen
Copyright (C) 2008-26 Christian Franke

SPDX-License-Identifier: GPL-2.0-or-later
```

## OpenOCD

<https://github.com/openocd-org/openocd>

De su copia de la lista de fabricantes de JEDEC (`src/helper/jep106.inc`), en
el commit que dice `silux/db/jep106.json` (`sources.OpenOCD`), salen el
nombre de cada fabricante por su banco y su código: con ellos se dice quién
hizo cada módulo de memoria y sus chips, según su SPD. Se toman los datos, no
el código. Su cabecera, tal cual:

```
SPDX-License-Identifier: GPL-2.0-or-later

The manufacturer's standard identification code list appears in JEP106.
Copyright (c) 2026 JEDEC. All rights reserved.

JEP106 is regularly updated. For the current manufacturer's standard
identification code list, please visit the JEDEC website at www.jedec.org .

This file is aligned to revision JEP106BP September 2026.
```

## Mesa

<https://gitlab.freedesktop.org/mesa/mesa>

De sus tablas de identificadores PCI de Intel (`include/pci_ids/`), en la
etiqueta que dice `silux/db/intel_gpus.json` (`sources.Mesa`), sale el nombre
comercial de cada gráfica de Intel por su identificador de dispositivo, donde
pci.ids solo dice su familia. Se toman los datos, no el código. Esos archivos
no llevan cabecera de licencia; el resto de Mesa, salvo lo que dice otra cosa
en su archivo, está bajo la licencia MIT (`docs/license.rst`):

```
Copyright The Mesa Authors

Permission is hereby granted, free of charge, to any person obtaining a
copy of this software and associated documentation files (the "Software"),
to deal in the Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included
in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
```

## libdrm

<https://gitlab.freedesktop.org/mesa/libdrm>

De su tabla `data/amdgpu.ids`, en la etiqueta que dice
`silux/db/amdgpu_ids.json` (`sources.libdrm`), sale el nombre comercial de
una gráfica de AMD por su identificador de dispositivo y su revisión, donde
pci.ids da todos los productos que se venden con ese identificador. Se toman
los datos, no el código. La tabla no lleva cabecera de licencia; el código de
libdrm que la lee (`amdgpu/amdgpu_asic_id.c`) está bajo la licencia MIT:

```
Copyright © 2017 Advanced Micro Devices, Inc.
All Rights Reserved.

Permission is hereby granted, free of charge, to any person obtaining a
copy of this software and associated documentation files (the "Software"),
to deal in the Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.  IN NO EVENT SHALL
THE COPYRIGHT HOLDER(S) OR AUTHOR(S) BE LIABLE FOR ANY CLAIM, DAMAGES OR
OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR
OTHER DEALINGS IN THE SOFTWARE.
```

## it87

<https://github.com/frankcrawford/it87>

De las configuraciones de lm-sensors para las placas Gigabyte que lleva el
driver `it87` de Frank Crawford (`Sensors configs/Gigabyte/configs/`), en el
commit que dice `silux/db/gigabyte_siv.json` (`sources.it87`), sale el nombre
que Gigabyte da a cada temperatura y ventilador de un chip ITE según el SIV
de la placa, y las placas de cada SIV. Se toman los datos, no el código. Esos
archivos no llevan cabecera de licencia; el driver lo distribuye bajo la
GPL-2.0 (su `LICENSE`), y su código lleva:

```
SPDX-License-Identifier: GPL-2.0-or-later
```

## PyO3

<https://github.com/PyO3/pyo3>, y las demás crates de Rust con que se compila
el módulo nativo de las pruebas de memoria y de disco (`native/silux_bench`).
Todas se reparten bajo «MIT OR Apache-2.0» (unicode-ident, además, bajo
Unicode-3.0, y target-lexicon bajo Apache-2.0 con la excepción de LLVM); aquí
se toman bajo la MIT, cuyo aviso va debajo.

Entran en el binario, que va en cada AppImage:

| Crate | De dónde | Copyright |
|---|---|---|
| pyo3, pyo3-ffi | <https://github.com/pyo3/pyo3> | Copyright (c) 2023-present PyO3 Project and Contributors. https://github.com/PyO3 |
| io-uring | <https://github.com/tokio-rs/io-uring> | Copyright (c) 2019 quininer@live.com |
| libc | <https://github.com/rust-lang/libc> | Copyright (c) The Rust Project Developers |
| bitflags | <https://github.com/bitflags/bitflags> | Copyright (c) 2014 The Rust Project Developers |
| cfg-if | <https://github.com/rust-lang/cfg-if> | Copyright (c) 2014 Alex Crichton |
| once_cell | <https://github.com/matklad/once_cell> | Su licencia no lleva línea de copyright |
| std, la biblioteca estándar de Rust | <https://github.com/rust-lang/rust> | Copyright (c) The Rust Project Contributors |

Solo se usan al compilar, y su código no va en el binario: pyo3-macros,
pyo3-macros-backend, pyo3-build-config, heck, proc-macro2, quote, syn,
unicode-ident, portable-atomic y target-lexicon.

```
Permission is hereby granted, free of charge, to any
person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the
Software without restriction, including without
limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software
is furnished to do so, subject to the following
conditions:

The above copyright notice and this permission notice
shall be included in all copies or substantial portions
of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF
ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED
TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT
SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR
IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
```

## Logos de los fabricantes

En `silux/ui/assets/logo-*.svg`, los logos de los fabricantes de
procesadores, gráficas, placas y equipos, para nombrar a cada uno junto al
nombre de lo que hace, como hacen CPU-Z y CPU-X. Son marcas registradas de sus
dueños; Silux no está asociado con ninguno de ellos. Los archivos salen de
Wikimedia Commons, con la licencia de derechos de autor que dice cada página.
Los que son de un solo color, Silux los pinta de blanco en el tema oscuro (o
de negro en el claro, el de Razer) donde el suyo no se vería:

| Archivo | Página de Wikimedia Commons | Licencia |
|---|---|---|
| `logo-intel.svg` | File:Intel logo (2020, dark blue).svg | Dominio público |
| `logo-intel-dark.svg` | File:Intel logo (2020, light blue).svg | Dominio público |
| `logo-amd.svg` | File:AMD Logo.svg | Dominio público |
| `logo-amd-dark.svg` | File:AMD Logo.svg, el mismo trazado pintado de blanco, como lo usa AMD sobre fondo oscuro | Dominio público |
| `logo-nvidia.svg` | File:NVIDIA logo.svg | Apache 2.0 |
| `logo-nvidia-dark.svg` | File:NVIDIA logo white.svg | Apache 2.0 |
| `logo-apple.svg` | File:Apple logo black.svg | Dominio público |
| `logo-apple-dark.svg` | File:Apple logo white.svg | Dominio público |
| `logo-qualcomm.svg` | File:Qualcomm-Logo.svg | Dominio público |
| `logo-arm.svg` | File:Arm logo 2017.svg | Dominio público |
| `logo-acer.svg` | File:Acer 2011.svg | Dominio público |
| `logo-asrock.svg` | File:ASRock logo.svg | Dominio público |
| `logo-asus.svg` | File:ASUS Logo.svg | Dominio público |
| `logo-compaq.svg` | File:Compaq logo new.svg | Dominio público |
| `logo-dell.svg` | File:Dell logo 2016.svg | Dominio público |
| `logo-dynabook.svg` | File:Dynabook wordmark logo.svg | Dominio público |
| `logo-emachines.svg` | File:EMachines.svg, sin la ruta que llevaba en sus metadatos | Dominio público |
| `logo-emachines-dark.svg` | File:EMachines.svg, el mismo trazado con lo azul en blanco | Dominio público |
| `logo-framework.svg` | File:Framework Computer logo icon.svg | Dominio público |
| `logo-fujitsu.svg` | File:Fujitsu-Logo.svg | Dominio público |
| `logo-gateway.svg` | File:Gw2k 2004 logo.svg | Dominio público |
| `logo-gateway-dark.svg` | File:Gw2k 2004 logo.svg, el mismo trazado con el verde de las letras más claro | Dominio público |
| `logo-gigabyte.svg` | File:Gigabyte Technology logo 20080107.svg | Dominio público |
| `logo-honor.svg` | File:Honor Logo (2020).svg | Dominio público |
| `logo-hp.svg` | File:HP logo 2025.svg | Dominio público |
| `logo-huawei.svg` | File:Huawei wordmark 2019.svg | Dominio público |
| `logo-ibm.svg` | File:IBM logo.svg | Dominio público |
| `logo-lenovo.svg` | File:Lenovo logo 2015.svg | Dominio público |
| `logo-lg.svg` | File:LG logo (2014).svg | Dominio público |
| `logo-lg-dark.svg` | File:LG logo (2014).svg, el mismo trazado con el rojo y el gris más claros | Dominio público |
| `logo-medion.svg` | File:MD Logo sb.svg | Dominio público |
| `logo-medion-dark.svg` | File:MD Logo sb.svg, el mismo trazado con lo negro en blanco | Dominio público |
| `logo-microsoft.svg` | File:Microsoft logo (2012).svg | Dominio público |
| `logo-msi.svg` | File:Micro-Star International logo2020.svg | Dominio público |
| `logo-nec.svg` | File:NEC logo.svg | Dominio público |
| `logo-packardbell.svg` | File:Packard Bell logo 2009.svg | Dominio público |
| `logo-packardbell-dark.svg` | File:Packard Bell logo 2009.svg, el mismo trazado con lo negro en blanco | Dominio público |
| `logo-positivo.svg` | File:Logotipo da Positivo Tecnologia (2025).svg | Dominio público |
| `logo-positivo-dark.svg` | File:Logotipo da Positivo Tecnologia (2025).svg, el mismo trazado con el blanco y el negro cambiados | Dominio público |
| `logo-razer.svg` | File:Razer wordmark.svg, sin dos trazados vacíos | Dominio público |
| `logo-samsung.svg` | File:Samsung wordmark.svg | Dominio público |
| `logo-sharp.svg` | File:Logo of the Sharp Corporation.svg | Dominio público |
| `logo-sony.svg` | File:Sony logo.svg | Dominio público |
| `logo-supermicro.svg` | File:Super Micro Computer Logo.svg | Dominio público |
| `logo-system76.svg` | File:System76 logo.svg | Dominio público |
| `logo-system76-dark.svg` | File:System76-logo primary white.svg | Dominio público |
| `logo-toshiba.svg` | File:Toshiba logo.svg | Dominio público |
| `logo-tuxedo.svg` | File:TUXEDO Computers logo.svg | Dominio público |
| `logo-tuxedo-dark.svg` | File:TUXEDO Computers logo.svg, el mismo trazado con lo negro en blanco | Dominio público |
| `logo-valve.svg` | File:Valve logo.svg | Dominio público |
| `logo-xiaomi.svg` | File:Xiaomi logo (2021-).svg | Dominio público |
| `logo-zotac.svg` | File:Logo of Zotac International.svg | Dominio público |
| `logo-zotac-dark.svg` | File:Logo of Zotac International.svg, el mismo trazado con el gris más claro | Dominio público |

El texto de la Apache-2.0 está en `silux/db/licenses/Apache-2.0.txt`.

# Dentro de cada AppImage

Cada AppImage lleva además Python, Qt y las bibliotecas que necesitan, para
funcionar en cualquier distribución. Aquí está cada una con su licencia y dónde
conseguir su código fuente. De los archivos ya compilados solo se quitan los
símbolos de depuración.

Las versiones son las de las AppImage de diciembre de 2026. PySide6 y las
bibliotecas de Ubuntu reciben arreglos, así que una AppImage posterior puede
llevar una más nueva.

Qt, PySide6 y las bibliotecas de `usr/lib` son archivos sueltos, así que puedes
cambiarlos por tu propia versión: `--appimage-extract` los saca a la carpeta
`squashfs-root`, y desde ahí `squashfs-root/AppRun` abre Silux. libfuse va
compilada dentro del arranque: para cambiarla hay que volver a compilarlo, con
lo que hay en <https://github.com/AppImage/type2-runtime>.

### Qt, PySide6 y shiboken6

Silux los usa bajo la **GPL-3.0**, una de las licencias en que se ofrecen. Su
texto es el de `LICENSE`. La versión exacta de tu copia la dice «Acerca de
Silux».

| | Normal | Compat | ARM | Código fuente |
|---|---|---|---|---|
| Qt | 6.12.1 | 6.9.3 | 6.8.0 | <https://download.qt.io/archive/qt/6.12/6.12.1/single/>, <https://download.qt.io/archive/qt/6.9/6.9.3/single/> y <https://download.qt.io/archive/qt/6.8/6.8.0/single/> |
| PySide6 y shiboken6 | 6.12.1 | 6.9.3 | 6.8.0.2 | <https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/>, <https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.9.3-src/> y <https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.8.0.2-src/> |

Qt lleva dentro código de otros proyectos, con sus propias licencias:
<https://doc.qt.io/qt-6/licenses-used-in-qt.html>. Dos de ellas piden que se
diga así:

- This software is based in part on the work of the Independent JPEG Group.
- Portions of this software are copyright © The FreeType Project
  (<https://www.freetype.org>). All rights reserved.

### Bibliotecas bajo la LGPL

Su texto está en `silux/db/licenses/LGPL-2.1.txt`; dentro de la AppImage, en
`usr/lib/python/silux/db/licenses/`.

| | Normal | Compat | ARM | Licencia | Código fuente |
|---|---|---|---|---|---|
| glib (y gthread, menos en la de ARM) | 2.72.4 | 2.64.6 | 2.64.6 | LGPL-2.1 o posterior | <https://launchpad.net/ubuntu/+source/glib2.0> |
| libsystemd | 249.11 | 245.4 | 245.4 | LGPL-2.1 o posterior | <https://launchpad.net/ubuntu/+source/systemd> |
| libgcrypt | 1.9.4 | 1.8.5 | 1.8.5 | LGPL-2.1 o posterior | <https://launchpad.net/ubuntu/+source/libgcrypt20> |
| libgpg-error | 1.43 | 1.37 | 1.37 | LGPL-2.1 o posterior | <https://launchpad.net/ubuntu/+source/libgpg-error> |
| libfuse, en el arranque de la AppImage | 3.15.0 | 3.15.0 | 3.15.0 | LGPL-2.1 | <https://github.com/libfuse/libfuse/releases/tag/fuse-3.15.0>, con el parche de <https://github.com/AppImage/type2-runtime> |

### Las demás bibliotecas

Las compila Ubuntu, 22.04 en la normal y 20.04 en la compat y en la de ARM, que
lleva las mismas versiones que la compat, salvo ICU, que viene con PySide6. Su
código fuente está en
`https://launchpad.net/ubuntu/+source/`, con el nombre de cada paquete (libuuid
es `util-linux`; liblzma, `xz-utils`; PCRE, `pcre3`; libpng, `libpng1.6`; zstd,
`libzstd`; libcap, `libcap2`; y las `libxcb-*` con fila propia, `xcb-util` y
`xcb-util-*`).

| | Normal | Compat y ARM | Licencia |
|---|---|---|---|
| ICU | 73.2 | 73.2 | [Unicode](https://raw.githubusercontent.com/unicode-org/icu/release-73-2/icu4c/LICENSE) |
| zlib | 1.2.11 | 1.2.11 | [zlib](https://zlib.net/zlib_license.html) |
| zstd | 1.4.8 | 1.4.4 | [BSD de 3 cláusulas](https://raw.githubusercontent.com/facebook/zstd/v1.4.8/LICENSE) |
| lz4 | 1.9.3 | 1.9.2 | [BSD de 2 cláusulas](https://raw.githubusercontent.com/lz4/lz4/v1.9.3/lib/LICENSE) |
| liblzma | 5.2.5 | 5.2.4 | [Dominio público](https://raw.githubusercontent.com/tukaani-project/xz/v5.2.5/COPYING) |
| PCRE | 8.39 | 8.39 | [BSD](https://changelogs.ubuntu.com/changelogs/pool/main/p/pcre3/pcre3_8.39-13ubuntu0.22.04.1/copyright) |
| libpng | 1.6.37 | 1.6.37 | [libpng](https://raw.githubusercontent.com/pnggroup/libpng/v1.6.37/LICENSE) |
| libbsd | 0.11.5 | 0.10.0 | [BSD y otras](https://gitlab.freedesktop.org/libbsd/libbsd/-/raw/0.11.5/COPYING) |
| libuuid | 2.37.2 | 2.34 | [BSD de 3 cláusulas](https://raw.githubusercontent.com/util-linux/util-linux/v2.37.2/Documentation/licenses/COPYING.BSD-3-Clause) |
| libffi | 3.4.2 | 3.3 | [MIT](https://raw.githubusercontent.com/libffi/libffi/v3.4.2/LICENSE) |
| libxkbcommon y libxkbcommon-x11 | 1.4.0 | 0.10.0 | [MIT y parecidas](https://raw.githubusercontent.com/xkbcommon/libxkbcommon/xkbcommon-1.4.0/LICENSE) |
| Las `libxcb-*` de libxcb | 1.14 | 1.14 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxcb/-/raw/libxcb-1.14/COPYING) |
| libxcb-util | 0.4.0 | 0.4.0 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxcb-util/-/raw/0.4.0/COPYING) |
| libxcb-cursor | 0.1.1 | 0.1.1 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxcb-cursor/-/raw/master/COPYING) |
| libxcb-image | 0.4.0 | 0.4.0 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxcb-image/-/raw/master/COPYING) |
| libxcb-keysyms | 0.4.0 | 0.4.0 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxcb-keysyms/-/raw/master/COPYING) |
| libxcb-render-util | 0.3.9 | 0.3.9 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxcb-render-util/-/raw/master/COPYING) |
| libxcb-icccm | 0.4.1 | 0.4.1 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxcb-wm/-/raw/master/COPYING) |
| libXau | 1.0.9 | 1.0.9 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxau/-/raw/libXau-1.0.9/COPYING) |
| libXdmcp | 1.1.3 | 1.1.3 | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libxdmcp/-/raw/libXdmcp-1.1.3/COPYING) |
| libICE | no la lleva | 1.0.10, solo la de ARM | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libice/-/raw/libICE-1.0.10/COPYING) |
| libSM | no la lleva | 1.2.3, solo la de ARM | [MIT/X11](https://gitlab.freedesktop.org/xorg/lib/libsm/-/raw/libSM-1.2.3/COPYING) |
| brotli | 1.0.9 | no la lleva | [MIT](https://raw.githubusercontent.com/google/brotli/v1.0.9/LICENSE) |
| libmd | 1.0.4 | no la lleva | [BSD y otras](https://gitlab.freedesktop.org/libbsd/libmd/-/raw/1.0.4/COPYING) |
| libcap | 2.44 | no la lleva | [BSD de 3 cláusulas](https://git.kernel.org/pub/scm/libs/libcap/libcap.git/plain/License?h=libcap-2.44), una de las dos en que se ofrece |

### Python

La normal lleva Python 3.14.11; la compat, Python 3.10.22, y la de ARM, Python
3.13.18, los de <https://github.com/astral-sh/python-build-standalone>. Su
licencia es la de la Python Software Foundation, y su texto va en la AppImage,
entre los archivos de Python. Dentro de él van:

| | Normal | Compat | ARM | Licencia |
|---|---|---|---|---|
| OpenSSL | 3.5.10 | 3.5.9 | 3.5.10 | [Apache-2.0](https://raw.githubusercontent.com/openssl/openssl/openssl-3.5/LICENSE.txt), con su texto en `silux/db/licenses/Apache-2.0.txt` |
| SQLite | 3.55.0 | 3.53.1 | 3.55.0 | [Dominio público](https://www.sqlite.org/copyright.html) |
| expat | 2.11.0 | 2.9.0 | 2.11.0 | [MIT](https://raw.githubusercontent.com/libexpat/libexpat/R_2_11_0/COPYING) |
| bzip2 | 1.0.8 | 1.0.8 | 1.0.8 | [La suya, parecida a la BSD](https://sourceware.org/git/?p=bzip2.git;a=blob_plain;f=LICENSE;hb=refs/tags/bzip2-1.0.8) |
| xz | 5.8.5 | 5.8.4 | 5.8.5 | [0BSD](https://raw.githubusercontent.com/tukaani-project/xz/v5.8.5/COPYING) |
| libmpdec | 4.0.0 | 4.0.0 | 4.0.0 | [BSD de 2 cláusulas](https://docs.python.org/3.14/license.html#libmpdec) |
| zstd | 1.6.0 | no la lleva | no la lleva | [BSD de 3 cláusulas](https://raw.githubusercontent.com/facebook/zstd/dev/LICENSE) |
| mimalloc | sí | no la lleva | sí | [MIT](https://docs.python.org/3.14/license.html#mimalloc) |
| ncurses y libedit | no las lleva | sí | no las lleva | [MIT/X11](https://invisible-island.net/ncurses/ncurses-license.html) y [BSD](https://www.thrysoee.dk/editline/) |

También libffi, zlib, libuuid y el código de otros que lista su documentación:
<https://docs.python.org/3.14/license.html>,
<https://docs.python.org/3.13/license.html> y
<https://docs.python.org/3.10/license.html>.

### El arranque de la AppImage

El programa que la abre es el de <https://github.com/AppImage/type2-runtime>,
bajo la [MIT](https://raw.githubusercontent.com/AppImage/type2-runtime/main/LICENSE).
Lleva dentro libfuse (arriba),
[squashfuse](https://raw.githubusercontent.com/vasi/squashfuse/0.5.2/LICENSE)
0.5.2, [musl](https://git.musl-libc.org/cgit/musl/tree/COPYRIGHT),
[mimalloc](https://raw.githubusercontent.com/microsoft/mimalloc/v2.1.2/LICENSE),
zstd y zlib. Su lista, con `--appimage-help`.

# Solo en el repositorio

Lo que sigue no va en el programa ni en ninguno de sus paquetes: lo usan los
tests.

## DejaVu

<https://dejavu-fonts.github.io/>

`tests/fixtures/fonts/` lleva DejaVu Sans 2.37, normal y negrita, tal como
las publica su proyecto: la letra con la que pinta la suite donde el sistema
no la tiene instalada. Su licencia entera va junto a ellas, en
`tests/fixtures/fonts/LICENSE`, y empieza así:

```
Fonts are (c) Bitstream (see below). DejaVu changes are in public domain.
Glyphs imported from Arev fonts are (c) Tavmjong Bah (see below)

Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved. Bitstream Vera is
a trademark of Bitstream, Inc.

Copyright (c) 2006 by Tavmjong Bah. All Rights Reserved.
```
