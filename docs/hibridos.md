# Los procesadores híbridos

Qué tiene que enseñar Silux en cada familia con núcleos de dos o tres
tipos, de dónde sale cada tipo y qué está probado con un volcado. Cada fila
tiene su test en `tests/test_hibridos.py`: con el volcado si lo hay, y si
no, montada como la publica el kernel. Las que no tienen volcado están
marcadas para pedirlas.

## Cómo sabe Silux el tipo de cada núcleo

- **Intel:** el kernel crea una PMU por tipo desde Linux 5.13: `cpu_core`
  (P) y `cpu_atom` (E), en `arch/x86/events/intel/core.c`. Los LP-E tienen
  la suya, `cpu_lowpower`, solo en Arrow Lake-H y desde Linux 6.13; en el
  resto van con los E. Por eso Silux mira también las cachés: **un E que no
  comparte la L3 con los P es un LP-E**, porque va en otra parte del chip
  (la tile SoC o la isla de bajo consumo). Si la PMU y las cachés no
  coinciden, no se afirma ningún LP-E y el informe dice qué dijo cada una.
- **AMD:** no hay PMU por tipo. Desde Zen 5, la hoja 0x80000026 de CPUID
  dice si los núcleos son distintos (EAX bit 30) y de qué tipo es cada uno
  (EBX bits 31:28: 0 «performance», 1 «efficiency»), como la lee el kernel
  en `topology_amd.c`. Zen 4 no tiene esa hoja: un Phoenix 2 no se puede
  separar desde el sistema.
- **En AMD nunca sale «P» ni «E»**: son las letras de Intel. Hoy sale «de
  rendimiento» y «de eficiencia», que es como los llama la hoja de CPUID de
  AMD. AMD los vende como «Zen 5» y «Zen 5c» (compactos): **propuesta**,
  llamarlos así, con la arquitectura de la familia y el tipo de la hoja.

## Intel

Las cifras de ejemplo, de la ficha de cada modelo en Intel ARK.

| Familia | Tipos | Ejemplo (ARK) | Qué enseña Silux | Volcado |
|---|---|---|---|---|
| Alder Lake (12.ª gen.) | P + E | i9-12900K: 8 P + 8 E | «16 núcleos (8 P + 8 E)» | `i9-12900k`, `i7-12700`, `i7-12700kf`, `i5-12450h` |
| Raptor Lake (13.ª y 14.ª) | P + E | i5-13400: 6 P + 4 E | «10 núcleos (6 P + 4 E)» | **pedir** |
| Meteor Lake (Core Ultra 100H y U) | P + E + LP-E | Core Ultra 7 155H: 6 P + 8 E + 2 LP-E | «16 núcleos (6 P + 8 E + 2 LP-E)», por las cachés | **pedir** |
| Arrow Lake-S (Core Ultra 200S) | P + E | Core Ultra 5 245K: 6 P + 8 E | «14 núcleos (6 P + 8 E)» | `core-ultra5-245k` |
| Arrow Lake-H (Core Ultra 200H) | P + E + LP-E | Core Ultra 7 255H: 6 P + 8 E + 2 LP-E | lo mismo, por la PMU y las cachés, que tienen que coincidir | **pedir** |
| Arrow Lake-U (Core Ultra 200U) | P + E + LP-E | Core Ultra 5 225U: 2 P + 8 E + 2 LP-E | «12 núcleos (2 P + 8 E + 2 LP-E)», por las cachés | `core-ultra5-225u` |
| Lunar Lake (Core Ultra 200V) | P + LP-E | Core Ultra 7 258V: 4 P + 4 LP-E | «8 núcleos (4 P + 4 LP-E)»: todos sus E son LP-E | **pedir** |
| Panther Lake (Core Ultra 300) | P + E + LP-E, o P + LP-E | 4 P + 8 E + 4 LP-E, o 4 P + 4 LP-E (sin comprobar modelo a modelo en ARK) | por las cachés, como Meteor Lake | **pedir** |

Un Alder Lake-N (solo E) no es híbrido: «8 núcleos».

## AMD

Las cifras, de la página de cada modelo en amd.com.

| Familia | Tipos | Ejemplo | Qué enseña Silux hoy | Propuesta | Volcado |
|---|---|---|---|---|---|
| Phoenix 2 (Ryzen 5 8540U, Ryzen 3 7440U) | Zen 4 + Zen 4c | 8540U: 2 + 4 | «6 núcleos», sin separar: Zen 4 no tiene la hoja | igual | **pedir** |
| Strix Point (Ryzen AI 300) | Zen 5 + Zen 5c | Ryzen AI 9 HX 370: 4 + 8 | «12 núcleos (4 de rendimiento + 8 de eficiencia)» | «(4 Zen 5 + 8 Zen 5c)» | `ryzen-ai9-hx370`, sin la hoja grabada: sale «12 núcleos» |
| Krackan Point (Ryzen AI 300) | Zen 5 + Zen 5c | Ryzen AI 7 350: 4 + 4 | «8 núcleos (4 de rendimiento + 4 de eficiencia)» | «(4 Zen 5 + 4 Zen 5c)» | **pedir** |

## Para el próximo aviso a todos

Hace falta un informe con anexo de: un Raptor Lake, un Meteor Lake, un
Arrow Lake-H con Linux 6.13 o más nuevo, un Lunar Lake, un Panther Lake,
un Phoenix 2 y un Strix Point o Krackan Point con la versión de hoy, que
pregunta la hoja 0x80000026 a cada CPU y la deja grabada en el volcado.
