# La prueba de memoria: cómo comprobarla tú mismo

La pestaña Memoria de Rendimiento da dos cosas: cuánto tarda la memoria en
contestar, nivel a nivel (L1, L2, L3 y RAM), y cuántos GB/s mueve leyendo,
escribiendo y copiando. Aquí está cómo se mide, qué acompaña a cada cifra
para que te puedas fiar de ella y las órdenes para repetirla con otras
herramientas.

Lo mide un módulo nativo en Rust (`native/silux_bench/`), en un proceso
aparte. Sin él (una instalación por pip sin el módulo) contesta una medida
sencilla, y la pestaña lo dice.

## Qué mide y cómo

**Latencia.** Una cadena de lecturas donde cada una da la dirección de la
siguiente, al azar por todo el bloque: el procesador no puede adelantar
ninguna, así que lo que se cronometra es lo que tarda una. Con bloques de
4 KiB a 1 GiB (dos por cada potencia de dos) sale una curva con un escalón
donde acaba cada caché.

- La latencia de cada nivel es la mediana de los bloques que caben en su
  caché con holgura (hasta la mitad de su tamaño).
- La de la RAM, siempre igual para poder comparar equipos: al azar sobre
  1 GiB con páginas grandes, o sobre cuatro veces la caché mayor si es más.
  Sin memoria libre para eso, el mayor bloque que quepa, y se dice.
- Cada punto son 7 muestras de al menos 10 ms; se enseña la mediana. Un punto
  disperso se repite solo, hasta dos veces.

**Ancho de banda.** Lectura, escritura y copia, con un hilo y con todos,
cada hilo fijado a su CPU. Un hilo recorre 1 GiB, u ocho veces la caché
mayor si es más; todos juntos, 1 GiB repartido (o esas ocho veces). Con
bloques más pequeños la L3 sirve una parte: con una de 96 MiB, un hilo leía
60 GB/s sobre 128 MiB (más que el máximo teórico de la memoria), 42–44 sobre
512 MiB y 41–44 sobre 1 o 2 GiB. La copia cuenta lo que lee más lo que
escribe, como STREAM. Las escrituras «sin pasar por la caché» son las no
temporales.

## Lo que acompaña a cada cifra

- **La frecuencia a la que se midió.** Una caché contesta en ciclos del
  núcleo: el mismo bloque tarda más nanosegundos con el reloj bajo. Cada
  punto lleva la frecuencia de sus muestras, contando los ciclos del propio
  hilo (o la que da el kernel, si el sistema no deja contar), y cada nivel
  sale también en ciclos, que no cambian con el reloj. Antes del primer
  punto se espera a que la frecuencia se quede quieta. Si aun así cambia
  durante la prueba, hay un aviso.
- **Si la curva cuadra con las cachés.** El escalón de cada nivel se compara
  con el tamaño que declara el procesador. Si cae lejos (más de un factor
  2), se dice dónde sube y qué declara.
- **El porcentaje del máximo teórico.** Canales ocupados × MT/s × 8 bytes es
  lo más que puede mover esa memoria. La lectura más rápida se enseña como
  porcentaje de eso. Por encima del 100 %, una de las dos cifras está mal, y
  se avisa. Sin saber los canales no hay porcentaje, y se dice por qué.
- **El método**, en una línea: el bloque de la RAM, cuánta parte tuvo
  páginas grandes de verdad (se mira después de medir), la CPU y cómo se
  midió la frecuencia.

## Cómo repetirlo con otras herramientas

Con el equipo en reposo y en la misma CPU que dice la línea del método (aquí,
la 1). Otro programa usando la caché compartida mueve los escalones.

Con la frecuencia quieta, también. Un programa que enciende y apaga el turbo
según la carga, como auto-cpufreq, la cambia a mitad de una prueba. Para
saber a qué frecuencia midió una referencia, pon
`perf stat -e cycles:u,task-clock` delante de la orden: son los ciclos entre
los milisegundos.

**multichase** (latencia, páginas grandes, al azar por todo el bloque):

```bash
git clone https://github.com/google/multichase && cd multichase && make
taskset -c 1 ./multichase -s 64 -m 1g -T 1g -H     # la RAM, sobre 1 GiB
taskset -c 1 ./multichase -s 64 -m 16m -T 16m -H   # dentro de una L3 grande
```

`-T` igual a `-m` es lo que hace el recorrido al azar por todo el bloque: por
defecto multichase salta en ventanas de 256 KiB y da cifras más bajas (50 ns
donde esto da 75).

**lmbench** (latencia con páginas de 4 KiB, y ancho de banda con un hilo):

```bash
git clone https://github.com/intel/lmbench && cd lmbench && make
taskset -c 1 ./bin/*/lat_mem_rd -t 1024       # la curva; -t es el recorrido al azar
taskset -c 1 ./bin/*/bw_mem -N 5 512m rd      # lectura
taskset -c 1 ./bin/*/bw_mem -N 5 512m wr      # escritura
taskset -c 1 ./bin/*/bw_mem -N 5 512m cp      # copia: cuenta lo copiado una vez, ×2 para comparar
```

En las distribuciones recientes, compilar lmbench pide las cabeceras de
`libtirpc`. `lat_mem_rd` usa páginas de 4 KiB: la TLB adelanta el escalón de una caché
grande (en una L3 de 96 MiB sube desde 32 MiB), y la RAM sale más lenta.

**STREAM** (ancho de banda con escrituras no temporales):

```bash
curl -LO https://www.cs.virginia.edu/stream/FTP/Code/stream.c
gcc -O3 -fopenmp -DSTREAM_ARRAY_SIZE=80000000 -DNTIMES=20 stream.c -o stream
OMP_NUM_THREADS=1 taskset -c 1 ./stream                            # un hilo
OMP_PROC_BIND=spread OMP_PLACES=cores ./stream                     # todos
```

Su «Copy» se compara con la «copia sin pasar por la caché». gcc cambia ese
bucle por una llamada a `memcpy`. La de la glibc, con bloques tan grandes,
escribe sin pasar por la caché y recorre cuatro páginas a la vez: es su
mejor copia, no un bucle sencillo.

**Intel MLC** (latencia y ancho de banda; la referencia en Intel). Es un
binario de Intel con su propia licencia. Se descarga de
<https://www.intel.com/content/www/us/en/download/736633/intel-memory-latency-checker-intel-mlc.html>.

Sin root no puede apagar los prefetchers ni usar páginas grandes. Por eso
se le pide que no toque los prefetchers (`-e`) y que salte al azar (`-r`):

```bash
mlc --idle_latency -e -r -l64 -c1 -i1 -b1g -D16777216   # la RAM, al azar por todo 1 GiB
mlc --max_bandwidth -e -k1 -b1g                         # un hilo
mlc --max_bandwidth -e -b84m                            # todos
```

`-D` dice cuántas líneas de 64 bytes entran en cada salto al azar. Por
defecto son 8192 (512 KiB): así, en un Core i5-10400, da 31 ns donde el
bloque entero da 85. Para compararlo con Silux, pon todas las líneas del
bloque (`-b` entre 64) y mira la curva de Silux con páginas de 4 KiB.

MLC cuenta cada escritura dos veces, como la ve el controlador de memoria:
la lectura que trae la línea y la escritura. Su «1:1» son solo escrituras:
se compara con el doble de la escritura de Silux. Su «2:1» es una copia
contada tres veces por línea, donde Silux cuenta dos.

## Validación

El Ryzen 7 5800X3D, aquí abajo. El Core i5-10400, con sus condiciones y sus
cifras, en [prueba-de-memoria-cifras.md](prueba-de-memoria-cifras.md).

### Ryzen 7 5800X3D, DDR4-3200 en doble canal

El 24 de noviembre de 2026, con la prueba tal como la lanza la ventana, tres
veces, y cada referencia tres veces en la misma CPU. Kernel 7.3, gobernador
`performance`, páginas grandes en el 100 % del bloque. Qué gestor de
energía corría (tuned, power-profiles-daemon…) no se apuntó.

| Bloque | Silux, ns | Frecuencia | multichase `-H`, ns |
|---|---|---|---|
| 4 MiB | 10,79 · 10,85 · 10,86 | 4,54 GHz | 10,79 · 10,80 · 10,79 |
| 16 MiB | 11,25 · 11,26 · 11,26 | 4,53 GHz | 11,25 · 11,26 · 11,28 |
| 64 MiB | 11,38 · 11,37 · 11,36 | 4,54 GHz | 11,38 · 11,39 · 11,47 |
| 96 MiB | 20,38 · 16,93 · 24,93 | 4,54 GHz | 20,68 · 20,22 · 20,37 |
| 192 MiB | 72,64 · 57,72 · 55,21 | 4,53 GHz | 55,07 · 56,96 · 54,38 |
| 384 MiB | 70,87 · 71,10 · 71,53 | 4,53 GHz | 69,57 · 70,03 · 69,55 |
| 1 GiB | 75,13 · 76,90 · 75,74 | 4,53 GHz | 75,25 · 75,22 · 75,32 |

Dentro de la L3 y en la RAM coincide al 1 %. Entre 96 y 192 MiB el bloque
está a medias en la L3 (96 MiB) y la cifra cambia de una prueba a otra, en
las dos herramientas: no se usa para ningún nivel.

| Nivel | ns | Ciclos |
|---|---|---|
| L1 | 0,88 · 0,88 · 0,88 | 4,0 · 4,0 · 4,0 |
| L2 | 2,65 · 2,65 · 2,65 | 12,0 · 12,0 · 12,0 |
| L3 | 11,00 · 11,10 · 11,06 | 49,9 · 50,3 · 50,1 |
| RAM | 75,13 · 76,90 · 75,74 | 341 · 349 · 343 |

Los ciclos son la comprobación de la frecuencia: Zen 3 contesta desde la L1
en 4 ciclos y desde la L2 en 12. Con el núcleo a 4,44 GHz en vez de a 4,54,
otra prueba dio 0,90 ns en la L1: los mismos 4,0 ciclos.

| Medida, GB/s | Silux | Referencia |
|---|---|---|
| Lectura, 1 hilo (AVX2) | 45,3 · 45,0 · 40,7 | `bw_mem rd` 38,6 · 38,6 · 38,6 |
| Escritura, 1 hilo | 21,2 · 21,0 · 21,0 | `bw_mem wr` 21,3 · 21,0 · 21,1 |
| Copia, 1 hilo | 28,8 · 28,5 · 28,6 | `bw_mem cp` × 2: 28,4 · 28,7 · 28,6 |
| Copia sin caché, 1 hilo | 41,0 · 41,2 · 40,5 | STREAM Copy 41,6 · 42,4 · 42,7 |
| Copia sin caché, 16 hilos | 38,7 · 38,8 · 38,8 | STREAM Copy 38,5 · 38,6 · 38,5 |

La lectura sale por encima de `bw_mem` porque el bucle es otro. Sobre 1 GiB
en la CPU 1, alternando seis veces cada uno, los vectores de 256 bits (AVX2)
dan 38,8–41,0 GB/s y los de 128 (SSE2), 35,4–37,1, a un 2 % de `bw_mem`
medido justo después (35,3–36,1). Con SSE2 las dos cuadran: la diferencia
es el bucle, no la memoria. Ese rato todo medía un 5 % menos que en la tabla
de arriba, `bw_mem` también; con el bloque viejo de 512 MiB, que la L3
servía en parte, había salido 45 frente a 39,5.

Esa tabla es de antes de subir el bloque de un hilo a 1 GiB; la prueba
entera con él, seis veces el 24 por la tarde (15 s cada una):

| Medida, GB/s | Un hilo | Todos los hilos |
|---|---|---|
| Lectura | 43,5 · 44,2 · 41,4 · 43,3 · 41,8 · 43,3 | 40,9 · 41,0 · 40,6 · 40,4 · 40,3 · 40,5 |
| Copia sin caché | 40,4 · 40,0 · 41,2 · 40,7 · 40,8 · 40,8 | 38,7 · 38,8 · 39,0 · 38,9 · 38,6 · 38,9 |

**La lectura con todos los hilos sale por debajo de la de uno, y es de la
memoria.** `bw_mem rd` con procesos en vez de hilos, sin fijar, con 1 GiB
repartido entre todos:

| Hilos o procesos | Silux, lectura | `bw_mem -P N rd` |
|---|---|---|
| 1 | 41–44 (1 GiB) | 37,1 · 37,7 · 37,5 |
| 2 | 47,8 · 47,8 · 46,7 | 44,6 · 45,6 · 45,8 |
| 4 | 44,9 · 45,4 · 42,7 | 44,1 · 44,9 · 44,9 |
| 8 | 41,2 · 41,5 · 40,9 | 39,9 · 39,9 · 39,0 |
| 16 | 40,2 · 40,5 · 40,2 | 39,7 · 39,6 · 40,0 |

Con 16 las dos dan lo mismo, y las dos tienen el máximo con dos o cuatro
flujos y bajan con más. La copia sin caché hace lo mismo con STREAM (42 con
un hilo, 38,5 con dieciséis). La explicación habitual es que muchas lecturas
a la vez abren más filas de la memoria y la obligan a cambiar de fila más a
menudo; no se ha medido aquí. La ventana lo dice debajo de la tabla cuando
pasa.

**Lo que varía la lectura de un hilo entre pruebas, y lo que no se sabe.**
Dentro de una medida, las siete repeticiones sobre el mismo bloque se
separan un 1 %. Entre una medida y la siguiente, cada una sobre un bloque
recién pedido, salen 44 la mayoría de las veces y 41–42 algunas. Con
páginas de 4 KiB sale más lento (36) y algo más estable. Medir tres bloques
y quedarse con la mediana no lo arregló (41,8–44,2 en seis pruebas, y 6 s
más), así que no es solo qué memoria física le toca a cada bloque. Con todos
los hilos varía un 1 %. Comparar dos lecturas de un hilo con menos de un 7 %
de diferencia no dice nada.

### Lo que falta por validar

- **MLC con páginas grandes** (`-L`, que pide reservarlas como root), para
  compararlo con la curva de Silux en páginas de 2 MiB.
- **Un procesador con dos clases de núcleo.** El contador de ciclos se pide
  para la clase del núcleo donde se mide, sin haberlo probado en uno.
- **Un equipo antiguo**, con el AppImage compatible, y uno con poca memoria.
- **AVX-512**: el camino de 512 bits no ha corrido nunca en una pieza de
  verdad (el 5800X3D no lo tiene). Hace falta un Ryzen 7000 o 9000, o un
  Intel con AVX-512.
- **ARM**: escrito sin la pieza delante.

## Límites

- La latencia en nanosegundos depende de la frecuencia del núcleo en ese
  momento. Para comparar dos equipos, o el mismo en dos días, los ciclos.
- En una máquina virtual, las cachés y las páginas grandes son las que
  declara el invitado. Se mide igual; si la curva no cuadra con ellas, se
  dice.
- Sin páginas grandes (THP en `never`) la TLB adelanta los escalones y la RAM
  sale más lenta. La línea del método dice qué parte las tuvo.
- La prueba deja libres 512 MiB, o un octavo de la memoria si es menos: con
  poca memoria mide un bloque más pequeño, o no mide la RAM, y lo dice.
- Si mientras mide vuelve del intercambio una centésima parte del bloque de la
  RAM o más, no da cifras y dice por qué. Lo que el kernel manda al
  intercambio al reservar el bloque no cuenta: pasa antes de medir.
