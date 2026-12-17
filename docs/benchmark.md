# Prueba de procesador, puntuación y medida de la memoria

Cómo se puntúa la prueba de procesador, con qué se compara, y lo que mide la
pestaña de Memoria con su referencia externa.

## La puntuación

La prueba de procesador renderiza una escena y comprueba cada cuadro contra
su huella. Su cifra es el trabajo por segundo frente al de un equipo de
referencia, un Ryzen 7 5800X3D, que vale 1000: con todos los hilos y con
uno, contra la misma tabla de cuadros. La medida de la referencia y sus
condiciones están en `silux/db/cpu_bench.json`, y se rehace con
`tools/measure_cpu_reference.py` con el equipo quieto.

Solo se compara con otros equipos la Estándar (5 minutos después de
calentar uno), enchufado, sin un modo de ahorro, con el turbo encendido,
fuera de una máquina virtual, con todo el procesador y con los demás
programas quietos. Que el procesador llegue a su límite de temperatura o de
potencia no la deja fuera: es como trabaja de serie.

## La comparación con otros procesadores

La tarjeta «Comparación» pone la Estándar de este equipo al lado de la de
otros procesadores. La tabla va dentro de Silux (`silux/db/cpu_ranking.json`),
sin red, y se pone al día con cada versión. Sale cuando tiene al menos cinco
procesadores; cada uno es la mediana de sus pruebas.

Solo entra lo que se puede comprobar, con `tools/add_cpu_result.py`:

- un informe completo, con su anexo, cuyo procesador es el de la prueba;
- la Estándar, con la misma regla que la ventana (`cputest.unranked_by`):
  nada de batería, modo de ahorro, turbo apagado, máquina virtual o parte
  del procesador. Los avisos de temperatura y de reloj no la dejan fuera, y
  la tabla los guarda (`cputest.RANKED_WARNINGS`);
- hecha en reposo: otros programas usaron un 3 % del equipo o menos, de
  media (`cputest.RANKED_BUSY_PCT`), y la tabla guarda cuánto;
- contra la tabla de la referencia y con la misma versión del motor;
- una puntuación que cuadra con sus rayos por segundo, como los de la
  referencia.

Cada punto que se llevan otros programas es más o menos un punto menos de
puntuación, y en la tabla hay procesadores a pocos puntos unos de otros. La
referencia se midió con menos de un 2 %, y una Estándar con el escritorio
abierto ronda el 1 %. La ventana de Silux, que pinta la prueba mientras corre,
no cuenta como otro programa: en un equipo de dos hilos, ella sola puede
pasar del 3 %. Lo que gasta también le quita algo a la cifra, así que va
aparte en el resultado, en el informe y en la tabla. Una prueba que no entra
lo dice en la ventana, con el porqué y qué hacer: cerrar el navegador, Discord
y lo que no haga falta.

**La versión del motor** (`cpu::ENGINE_VERSION`, en `native/`) va con cada
resultado. Un cambio en el módulo puede mover la cifra sin cambiar un bit de
la imagen, y no igual en todos los procesadores. Cuando un cambio la puede
mover, la versión sube, la referencia se vuelve a medir con
`tools/measure_cpu_reference.py`, y los resultados de antes y de después no se
mezclan: cada uno puntúa contra la referencia de su motor. Los guardados sin
versión son del motor 1.

La prueba clásica, de cinco cargas, se retiró. Su escala y por qué
puntuaban dos de sus cargas quedan como registro en
[decisiones/escala-del-benchmark.md](decisiones/escala-del-benchmark.md).

## La memoria, medida

De Memoria sale el detalle de cada módulo (lo que publica SMBIOS y, cuando el
firmware suelta el bus i2c, el chip SPD entero), el ancho de banda de lectura
medido con su fracción del teórico, y **la latencia por nivel de caché y de la
RAM**, que es la fila que separaba esta pestaña del Cache & Memory Benchmark de
AIDA64. Sale de doce bytes de código máquina que persiguen punteros, la misma
técnica que `rawcpuid.py` usa para CPUID desde el primer día: 0,9 · 2,7 · 12,3
· 80,6 ns en un 5800X3D con DDR4-3200 contra los 0,9 · 2,7 · 12,4 · 66,1 de AIDA64 en
esa misma pieza con memoria más rápida.

Hay una referencia con la que contrastar, y es de la misma pieza: la captura
del Cache & Memory Benchmark de AIDA64 de otro 5800X3D (DDR4-3600 CL14 en una
MSI B550, o sea otra memoria y otra placa). Da **L1 0,9 ns · L2 2,7 · L3
12,4 · RAM 66,1**, y **lectura 51,8 GB/s ·
escritura 28,8 · copia 50,1**, con las cachés a 2192, 1111 y 623 GB/s de
lectura. Las latencias de caché valen como comprobación directa porque
dependen del silicio y del reloj y no de la memoria: el kernel de código
máquina dio aquí 0,9, 2,8 y 11,4. Lo que cambia con la RAM (la latencia de
memoria y los anchos de banda) solo sirve de orden de magnitud.

**Las páginas grandes no llegaban** (20 de noviembre de 2026). El bloque se
reservaba con `mmap(-1)`, que es memoria compartida, y esa solo tiene páginas
grandes donde `shmem_enabled` lo permite: en Fedora está a `never`, así que
`madvise` no hacía nada y los fallos de TLB entraban en la latencia. Con
memoria privada, en el i5-10400 la RAM pasa de 72 a 62 ns (L1 1,0, L2 3,4,
L3 unos 12 ns). La cifra del 5800X3D de arriba (80,6 ns) se midió así y falta
repetirla contra los 66,1 de AIDA64.

De ahí sale además una duda resuelta: **la escritura a 25 GB/s que se midió
aquí no era un artefacto de `memset`.** Ese 5800X3D da 28,8 escribiendo contra
51,8 leyendo, así que en Zen 3 la escritura ronda la mitad de la lectura y la
cifra es del hardware. Lo que despistaba era la comparación con un i7-8700K,
donde escribir sale tan rápido como leer.

Queda pendiente:

- **El ancho de banda de las cachés**, que hoy topa en los 112 GB/s de `memchr`
  cuando una L1 anda por los 1400. Pide el mismo camino que la latencia y no
  está probado.
- **La escritura y la copia**, medidas ya (25 y 41 GB/s) y sin enseñar. La
  duda que las tenía apartadas (si la escritura a la mitad de la lectura era
  del hardware o de cómo escribe `memset`) está resuelta arriba: es del
  hardware. Solo falta pintarlas.
- **El FCLK de los Ryzen**, que es de lo más mirado en esa plataforma (la
  sincronía con el reloj de memoria) y no está por ningún lado. En las APU sí
  hay por dónde, y es una tabla que ya se parsea: `gpu_metrics` v2.x lo trae en
  `average_fclk_frequency` (offset 70) y `current_fclk` (82), al lado del
  `current_uclk` que ya se lee como reloj de memoria. Son dos posiciones más en
  `_V2_1`. En un sobremesa con gráfica dedicada no hay tabla del SoC a la que
  preguntar y lo único que queda es `ryzen_smu`, que es un módulo fuera del
  kernel: ahí no se llega.
