# Privilegios

Qué necesita permisos, cómo se piden y por qué así. Lo que queda por
arreglar está en [pendientes.md](pendientes.md).

## El ayudante privilegiado

Algunos datos solo los lee root, y no hay forma de evitarlo. El programa
**nunca corre como root**: cuando el usuario los pide, lanza por polkit un
ayudante mínimo y le habla por una tubería. El ayudante entiende ocho
peticiones y ninguna más (`privileged/protocol.py`):

| Petición | Qué lee |
|---|---|
| `smbios` | La tabla SMBIOS completa: los módulos de memoria y los nombres de las ranuras |
| `msr` | Una lista cerrada de registros del procesador: el voltaje del núcleo |
| `smart` | El diagnóstico de cada disco, con los comandos fijos de lectura |
| `gpu_pmu` | Los contadores de uso de los motores de la gráfica Intel, y su energía |
| `imc` | El tráfico del controlador de memoria |
| `rapl` | Los contadores de energía del procesador |
| `load_module` | Cargar uno de una lista blanca de módulos (`drivetemp`, `spd5118`, `ee1004`, `at24`, `msr`) hasta el próximo arranque |
| `ping` | Saber si sigue vivo |

El ayudante está escrito para poder leerse de una sentada, y de ahí sus tres
reglas:

- **No importa nada del propio programa**, solo la biblioteca estándar. Un
  fallo en cualquier otro módulo no puede llegar hasta él.
- **No interpreta lo que lee.** Devuelve los bytes crudos de la tabla SMBIOS
  y el análisis se hace sin privilegios. Analizar formatos binarios es de
  donde salen la mayoría de los fallos de memoria, y hacerlo como root sería
  regalar el problema.
- **No acepta rutas ni órdenes.** Las rutas que abre son constantes en su
  código, y los registros MSR admitidos son una lista cerrada de cinco, los
  que Silux lee: 0x198 (el voltaje del núcleo en Intel) y de 0xC0010063 a
  0xC0010066 (el P-state activo y los tres primeros, en AMD).

Hay tests que comprueban que el ayudante no contiene `subprocess`, `eval`,
`exec` ni importaciones del paquete, que las dos listas blancas de MSR (la
del contrato y la suya) no se han separado, y que cada registro admitido lo
pide algún proveedor.

Tampoco se pide nada al arrancar: la pestaña de Memoria enseña lo que sabe,
explica qué falta y pone un botón. Un programa de diagnóstico que abre un
diálogo de contraseña nada más abrirse es un programa que se desinstala.

Quien empaquete el programa e instale el ayudante tiene que poner la política
de polkit que escribe `instalar.policy()`, tal cual: el cliente solo da el
ayudante instalado por suyo si la regla de al lado es esa, byte a byte
(`client.py`, `up_to_date`), y con otra pide reinstalar. La saca:

```bash
python3 -c 'from silux.privileged import instalar; print(instalar.policy(), end="")' \
  > org.silux.helper.policy
```

Va en `/usr/share/polkit-1/actions/` y nombra el ayudante en
`/usr/local/libexec/silux/silux-helper` (`instalar.TARGET`). Sin política,
pkexec pide la contraseña igual, solo que con un mensaje genérico en vez del
nuestro.

## Los contadores de energía y de ocupación

Con permisos, el ayudante lee tres familias de contadores que solo suben: la
energía de RAPL, el uso de cada motor de una gráfica Intel y el tráfico del
controlador de memoria. Los vatios, los porcentajes y los bytes por segundo
salen de restar dos lecturas, y eso lo hace el proceso sin privilegios.

Desde el kernel 5.10, `energy_uj` es solo de root (Platypus, CVE-2020-8694):
leídos a su propio ritmo de actualización, del orden de decenas de
microsegundos, estos contadores dejan ver lo que calculan otros procesos. El
subdominio de los núcleos (PP0) es justo el que usó el ataque. Por eso:

- **Cada familia se lee como mucho cada 100 ms** (`MIN_READ_INTERVAL_S`), pida
  lo que pida el cliente. Una petición que llega antes espera lo que falta; no
  se le contesta con la lectura anterior, porque el cliente de RAPL mide el
  tiempo con su propio reloj y la leería como 0 W. La ventana muestrea como
  mucho cada 200 ms, así que no cambia nada de lo que se ve. Un muestreo que
  se adelanta (al cambiar el intervalo o al dar permisos) espera como mucho
  esos 100 ms, en el hilo de muestreo y nunca en el de la interfaz.
- **Los nombres de zona los pone el ayudante**: lista `/sys/class/powercap` y
  el cliente no manda ninguno. El patrón (`^[a-z]+-rapl:\d+(:\d+)?\Z`) es una
  segunda barrera: admite el paquete y psys (`intel-rapl:0`) y un nivel por
  debajo (núcleos, uncore y DRAM, `intel-rapl:0:0`), y nada más; tampoco la
  copia del paquete por MMIO.
- Lo que acota el riesgo: el ayudante solo atiende al Silux que lo lanzó tras
  la contraseña de administrador; 100 ms es miles de veces más despacio que
  el ataque; y, donde está activo, el filtrado de energía del microcódigo de
  Intel.

`tests/test_rapl.py` lo comprueba con el ayudante de verdad: su respuesta,
por el cliente de verdad, hasta los vatios de los núcleos y del uncore; y la
espera de cada familia con un reloj propio.

## La ventana de la contraseña

La pide polkit, y lo que dice depende de qué se ejecute:

| Caso | Orden | Lo que dice la ventana |
|---|---|---|
| «Dar permisos esta vez» | `/usr/bin/pkexec /usr/bin/python3 -I -S -c …` | la frase genérica de polkit, con la orden: «… run `/usr/bin/python3 -I -S -c import linecache…` as the super user» |
| «Instalar el ayudante», al instalar | `/usr/bin/pkexec /usr/bin/python3 -I -S -c … instalar.py` | la misma |
| Con el ayudante instalado | `pkexec /usr/local/libexec/silux/silux-helper` | la nuestra: «Silux necesita permiso para leer datos del hardware reservados al administrador: memoria, discos, voltaje, consumo y uso de la gráfica. Solo lee, no cambia nada.» |

Los dos primeros no se pueden cambiar. pkexec elige la acción por la ruta del
programa y quien llama no puede pasarle un texto. Una acción con nuestro texto
tiene que estar en `/usr/share/polkit-1/actions`, que es de root. Apuntarla a
`/usr/bin/python3` serviría para cualquier script del equipo. Lanzar un archivo
en vez de `python3 -c` reabre el agujero de la copia sustituible, y desde el
AppImage root ni siquiera puede leerlo. `run0` y `systemd-run` piden
«gestionar servicios del sistema», que asusta más.

Así que se avisa antes: sin la regla
puesta y al día, cualquier botón de dar permisos abre primero «Qué pasa al dar
permisos», que dice lo que enseñará la ventana y ofrece instalar el ayudante
como lo recomendado. Con la regla al día se piden sin más.

**Instalar el ayudante no quita la contraseña.** La regla es
`auth_admin_keep`: polkit la recuerda unos minutos y para ese proceso, así
que cada vez que se abre Silux y se dan permisos se vuelve a pedir. Lo que se
gana es que la ventana diga en el idioma de la sesión qué se lee, y que no
salga el aviso previo. Quitarla para la sesión local (`allow_active = yes`)
se estudió el 20 de noviembre de 2026 y no se hizo: daría root sin
contraseña a cualquier proceso de esa sesión. El análisis, en
[pendientes.md](pendientes.md#propuestas-sin-aplicar).

**Un ayudante instalado de otra versión no se usa** (el cliente solo usa el
instalado si es exactamente el suyo), y lo dicen Inicio, los avisos, los
candados y la barra de abajo: lo que lo arregla es «Actualizar el ayudante»,
que lo sustituye.

**Donde `/usr` es de solo lectura no se ofrece instalarlo** (SteamOS,
Silverblue y los demás ostree): los permisos se dan cada vez. Se sabe sin
root y sin mirar el nombre de la distribución, en la carpeta más cercana que
existe de cada destino: `statvfs` con `ST_RDONLY` (un montaje de solo
lectura) o `access(W_OK)` con `EROFS` (un subvolumen de btrfs de solo lectura
en un montaje que no lo es, el de SteamOS). Hacen falta las dos
(`instalar.read_only`).

**El instalador no deja nada a medias.** Antes de escribir nada comprueba
que puede escribir en las dos carpetas. Después escribe el ayudante y la
regla como temporales y los pone en su sitio solo cuando están los dos. Si
algo falla, quita lo que escribió y las carpetas que creó. Sale con un código
por motivo (`instalar.EXIT_*`), y la interfaz lo dice en el idioma de la
sesión: nunca enseña lo que el instalador escribió. Lo que dejaron a medias
las versiones de antes (un ayudante sin su regla en Silverblue) lo ve Ajustes,
y lo ofrece quitar. Sin pkexec, da la orden con la ruta fija del instalador
(`instalar.leftover_path`): borra solo ese archivo, y la carpeta con `rmdir`,
que no quita una con algo dentro.

El texto de la regla va en `instalar.MESSAGES`, en español y en inglés, porque
la escribe root sin poder leer el AppImage; `tests/test_privileged.py` lo
compara con `perm.polkit.message` de `es.json` y `en.json`. polkit elige el
`<message>` por el idioma de la sesión, y sin uno de ese idioma usa el que no
lleva `xml:lang`, el español. `PrivilegedClient.up_to_date()` compara también la
regla instalada, así que cambiar el texto ofrece actualizar el ayudante a
quien ya lo tenía.

Para cuando haya paquetes de distribución, su regla y su ayudante van dentro
del paquete y nunca se pasa por `python3 -c`.

## La revisión de seguridad del 20 de noviembre de 2026

Todo lo que pasa por root, antes de la 0.4-prueba1. Lo que salió y no era
grave está en [pendientes.md](pendientes.md#privilegios-y-privacidad) con su
gravedad.

- **Qué ejecuta root.** Tres órdenes, siempre por `/usr/bin/pkexec` con la
  ruta absoluta (antes `pkexec` a secas, que se busca en el `PATH` del
  usuario): el ayudante instalado, de root y con su shebang
  `#!/usr/bin/python3 -IS` (sin `site`, cuyos `.pth` del sistema corren
  código al arrancar; las dos opciones juntas porque el kernel pasa el resto
  de la línea como un solo argumento), con un Python que solo root puede cambiar (el
  archivo, los enlaces hasta él y sus carpetas, como la carpeta del
  ayudante); o un guion entero por `argv` a un Python del
  sistema con `-I -S` (sin `PYTHONPATH`, `PYTHONSTARTUP`, `site-packages` del
  usuario ni la carpeta actual en `sys.path`, y sin `site`, cuyos `.pth` del
  sistema corren al arrancar), que solo root puede cambiar, sea el ayudante o
  el instalador. pkexec ya limpia el entorno y entra en
  la carpeta de root; `-I` hace que no dependa de eso. Root no lee ni ejecuta
  nada que el usuario pueda cambiar: lo vigila `tests/test_pkexec.py`, que
  descubre leyendo el código cada sitio que monta una orden.
- **El ayudante** solo hace lo de su lista: la tabla SMBIOS y su punto de
  entrada (rutas fijas), los MSR de una lista blanca en una CPU que es un
  entero con tope, el diagnóstico SMART de un disco cuyo nombre casa con un
  patrón fijo (comandos de solo lectura escritos en el código), los
  contadores de la gráfica y del controlador de memoria que admite por
  nombre, y la energía de RAPL, cada familia como mucho cada 100 ms. No
  acepta rutas ni órdenes, y una petición
  mal formada (JSON roto, que no es un objeto, demasiado larga, acción
  desconocida, tipos raros) recibe un error y no hace nada.
- **El instalador** comprueba que la carpeta del ayudante es una carpeta de
  verdad, de root y que solo root puede escribir, y que las de encima son de
  root y no las puede escribir cualquiera (salvo con el bit pegajoso, como
  `/tmp`). Escribe cada archivo en un temporal nuevo de la misma carpeta
  (`O_EXCL`, `O_NOFOLLOW`), le pone dueño y modo antes de que tenga nombre y
  lo cambia por el viejo con un `rename`, que sustituye un enlace en vez de
  seguirlo. Antes escribía a través de lo que hubiera en esa ruta.
- **Cargar un módulo** (`load_module`): el nombre, contra una lista cerrada
  de los que leen un sensor o el SPD (`drivetemp`, `spd5118`, `ee1004`,
  `at24`) y `msr`, que solo crea `/dev/cpu/N/msr`: lo abre únicamente root
  (0600 y `CAP_SYS_RAWIO`), y de ahí el ayudante lee su lista cerrada de
  registros sin escribir ninguno. `modprobe -b` por su ruta absoluta, sin
  shell y con un entorno fijo, respetando la lista negra del sistema. Solo
  hasta el siguiente arranque: el ayudante no escribe ningún archivo, y la
  línea de `/etc/modules-load.d/` la copia el usuario si la quiere. Es el
  único programa que lanza (`tests/test_privileged.py` lo comprueba en el
  código).
- **El actualizador**: solo HTTPS, con verificación del certificado y
  redirecciones solo a HTTPS; topes de tamaño; el SHA-256 del
  `SHA256SUMS` de la release se comprueba antes de tocar nada; el temporal
  va en la misma carpeta y se cambia con `os.replace`; nada descargado se
  ejecuta antes de comprobarlo.
- **En general**: ningún `shell=True`, `os.system`, `eval` ni `pickle`; el
  único `exec` es el que ejecuta, como root, el guion que viaja por `argv`.
  Un `settings.json` raro (vacío, `null`, tipos cambiados, `NaN`, `1e999`,
  binario, 5000 llaves) no impide arrancar. Los iconos que se dibujan van a
  la carpeta de ejecución del usuario y no a un nombre fijo de `/tmp`.
- **Nada se queda corriendo.** Ni servicios, ni arranque automático, ni
  `fork`. El ayudante termina al final de la tubería con Silux, que el
  kernel cierra con el proceso: al cerrar la ventana y también si Silux se
  mata con `SIGKILL` (`tests/test_helper_lifecycle.py`).

## Silux entero como root

En un servidor muchas veces solo está root (la consola de un Proxmox). Como
root no hay `pkexec` que lanzar, y antes las lecturas que pasan por el
ayudante salían como «requiere permisos». Ahora:

- **Una sola puerta.** El cliente (`privileged/client.py`) contesta él mismo
  cada petición con las funciones del propio ayudante (`helper.handle`), en
  el proceso de Silux, de una en una y pasando la petición y la respuesta
  por JSON, en un hilo aparte con el mismo límite de tiempo que el ayudante
  (un disco que se cuelga falla la petición, no la lectura entera). Las
  listas cerradas, los topes y el ritmo son los suyos, porque son su código.
  Los proveedores preguntan igual que con el ayudante.
- **El SMART, solo cuando se pide**: `--report` y `--send` lo leen (también
  con `--without-permissions`, que es «sin pedir la contraseña», y como root
  no se pide); la vista y `--watch`, no, porque lo leerían una
  y otra vez y despertarían un disco dormido. La vista dice, en cada disco,
  que su salud sale con `--report`. Lo demás que pide permisos (voltaje,
  RAPL, la memoria por SMBIOS, el uso de la gráfica) no despierta nada, y
  como root la vista lo lee: si no, `sudo silux` enseñaría lo mismo que sin
  `sudo` (`client.reads_disks`).
- **Nada de módulos** del kernel como root, y en un contenedor (sus marcas,
  `/run/systemd/container` o un `uid_map` que no es el del sistema) ningún
  disco se pregunta por su SMART: en un contenedor con privilegios, los
  discos son los del anfitrión.
- **Los contadores del PMU** abiertos se marcan para no heredarse, sin tocar
  el ayudante (su `VERSION` no cambia).
- **El entorno**, de lista blanca (`silux/as_root.py` y el AppRun): lo que
  llega con `sudo -E` o `su` se tira en el AppRun, antes de Python, y en
  Python para todo lo que Silux lanza. Los nombres del idioma y del
  terminal, solo sin `/` ni `%`, como los guarda `sudo` (`LANGUAGE=/carpeta`
  hacía que gettext cargara un catálogo de ahí). No se deshace lo que actúa
  antes: el runtime del AppImage lee `TARGET_APPIMAGE` y
  `APPIMAGE_EXTRACT_AND_RUN`, y desde pip o el código fuente Python arranca
  con lo que le dieron. Tampoco el archivo: si el AppImage es del usuario,
  lo que corre como él lo puede cambiar. Por eso `SECURITY.md` pide el
  entorno de root y un archivo que solo root puede escribir.
- **El informe** (`--report ARCHIVO`) lo escribe, con el `tee` del sistema,
  la persona que se hizo root, con sus permisos: un enlace a un archivo o a
  una carpeta del camino no lleva a root a ningún sitio. Entrando como root
  directamente, solo en un archivo normal sin otro nombre.
- **Solo la terminal**: la ventana se niega como root.
- **La tabla DMI** se sigue leyendo directamente como root, con el tope del
  ayudante (2 MiB).

## Lo que este modelo no cierra

Desde el código fuente, el guion que viaja por `argv` a `pkexec` se lee del
árbol de trabajo del usuario: quien pueda editar `helper.py`
o `instalar.py` decide qué corre como root después de la
contraseña. No tiene arreglo dentro de este modelo y no hay que venderlo
como cerrado. Desde el AppImage no pasa: el montaje es de solo lectura.
