# Avisos de terceros

Silux es software libre bajo la GPL-3.0 o posterior; el texto completo está
en `LICENSE`. La tabla con que identifica los procesadores,
`silux/db/cpu_ids.json`, se generó con los datos de cuatro proyectos y de AMD,
la de las unidades de los contadores de los discos,
`silux/db/smart_units.json`, con los de smartmontools, y la de los
fabricantes de memoria, `silux/db/jep106.json`, con la de OpenOCD. Sus avisos van aquí
tal como piden sus licencias, en el repositorio, en el paquete de pip y
dentro de cada AppImage.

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

En `silux/ui/assets/logo-*`, los logos de los fabricantes de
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
| `logo-chuwi.png` | File:Chuwi logo 2019.png | Dominio público |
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
