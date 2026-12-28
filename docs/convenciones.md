# Cómo contribuir

Lo que hace falta para trabajar en Silux y las convenciones del repositorio,
con el motivo de cada una, que casi siempre es algo que salió mal.
`AGENTS.md` las resume en una línea cada una.

## Antes de empezar

El entorno se monta con [uv](https://docs.astral.sh/uv/), y la suite corre
sin pantalla:

```bash
uv sync --extra gui
QT_QPA_PLATFORM=offscreen uv run pytest -n 4 -m "not a_solas"
QT_QPA_PLATFORM=offscreen uv run pytest -m a_solas
```

Son unos 12300 y tardan más que antes: con 8900 eran 22 minutos con `-n 4` en un i5-10400 (30 antes
de que los tests borraran sus ventanas y leyeran las referencias, el 9 de
diciembre de 2026), casi todo en las de anchura, que abren cada página de
cada volcado con cada letra.
En el CI, esas van solo con la pareja normal, partida en dos trabajos.
Cómo se ejecuta todo lo demás, en
[arquitectura.md](arquitectura.md#cómo-se-ejecuta-cada-cosa). El suelo es
Python 3.10: lo que pasa en un Python reciente no dice que pase en 3.10, y
`tools/probar_en_minimo.py --container` pasa la suite en el del suelo.

Un fallo se reporta con el informe (`--report informe.md`) en un
[issue](https://github.com/rcv11x/silux/issues). Un cambio, con un pull
request desde una rama que sale de `master`, una por tema.

Lo que toca privilegios (el ayudante, polkit, lo que se lee como root) se
propone en un issue antes de escribirlo.

## Al trabajar en este repositorio

**Los commits siguen Conventional Commits, en inglés y cortos** (desde el 20
de noviembre de 2026; los de antes, en español, no se reescriben). La primera
línea es `type(area): description`: el tipo es uno de los del estándar (`fix`,
`feat`, `test`, `docs`, `refactor`, `perf`, `build`, `ci`, `chore`), la zona
es el módulo o la carpeta que se toca (`spd`, `providers/hwmon`, `ui/widgets`,
`privileged`, `bench`, `report`, `cli`, `i18n`, `appimage`, `ci`, `tests`,
`claude`) y la descripción va en minúscula y sin punto final. El cuerpo, solo
si el título no basta para entender el porqué. Los commits van con mi nombre
de autor, el del repositorio, y cuando el commit se escribe con Claude lleva
al final la línea
`Co-Authored-By: Claude …` que corresponda al modelo. En inglés porque el
historial lo lee quien contribuye, como el código; lo que lee quien usa el
programa (la interfaz, el README, el CHANGELOG y las notas de cada versión)
sigue en español, y el README tiene además su versión en inglés.

```
fix(ui/widgets): small dash when a tile is born without data

Co-Authored-By: <el modelo de la sesión> <noreply@anthropic.com>
```

**Una rama se sube cuando la suite pasa entera; `master`, las etiquetas y
las releases, solo con mi OK.** Subir una rama no publica nada y
deja el trabajo a salvo y con su CI. Pasar a `master` sí: lo prueban los
probadores y lo encuentra el actualizador.

**Lo que toca privilegios se propone antes de escribirlo.** Si el cambio roza
los permisos, la seguridad o un estado que sobrevive entre máquinas o entre
versiones, primero va la propuesta (medida, con lo que se ha comprobado) y se
espera respuesta. No se escribe código y luego se pregunta: para cuando hay un
parche delante, la conversación ya empieza discutiendo el parche en vez de si
el enfoque es el correcto.

**Una comprobación que nadie ha visto fallar no es una comprobación.** Toda
guarda nueva se ejecuta contra el caso concreto que pretende cazar, y se
enseña que lo caza. Vale para los tests y vale para las validaciones del
programa: si solo se ha visto pasar, lo único demostrado es que no estorba.

**Y si depende de que alguien se acuerde de subir un número, tampoco lo es.**
El ayudante privilegiado llevaba su `VERSION` para que el cliente detectara una
copia instalada que se hubiera quedado atrás, y habría dejado pasar los tres
arreglos de escalada de privilegios del 31 de agosto de 2026: ninguno de los
tres tocó ese número, porque ninguno cambiaba el contrato. Se compara el
contenido, que no se olvida de cambiar. Un número hay que acordarse de subirlo
justo el día que más prisa hay.

**El commit del AGENTS.md es el último antes de empujar.** Nunca uno
intermedio: el commit siguiente lo deja atrasado otra vez, con una fila que
el archivo no menciona y cifras que ya no cuadran. Se escribe cuando ya no va
a entrar nada más.

**Una rama solo para lo que tiene riesgo, y se borra al pasar a `master`.**
Con una rama por tema para todo, hasta un cambio de una línea en la
documentación esperaba a su CI, y en noviembre de 2026 había veintiuna ramas
en el remoto, todas ya en `master`, que nadie se atrevía a borrar. Lo que no
puede romper el programa (documentación, notas, textos, arreglos pequeños)
va directo a `master` con la suite pasada; lo que sí puede, en su rama hasta
que su CI sale en verde, y entonces se pasa y se borra.

**Un dato nuevo no está terminado hasta que hay un test que lo ve en pantalla**,
montando la página de verdad y comprobando la celda. Más de mil tests pasaban
con el voltaje del núcleo medido, guardado en el modelo y sin ninguna fila donde
pintarlo: probaban el proveedor, la interpretación de los bits y el reparto de
avisos, y ninguno miraba si eso se veía. Probar la fuente no es probar que se
ve, y lo que no se ve no está hecho.

**Ningún cambio visual se da por hecho sin comprobarlo en la captura.** Un
commit dijo una vez que la tabla llevaba una raya bajo la cabecera y la tabla
no la llevaba: la regla estaba escrita en la hoja de estilos, el test miraba
la hoja y nadie miró la imagen. Lo que se ve se comprueba donde se ve: se saca
la captura de después, se abre y se busca en ella lo que el cambio promete. Y
**el mensaje del commit dice solo lo que se ve en esa captura**, no lo que el
código pretende: un mensaje ya empujado no se reescribe, así que el que afirma
algo que no pasa se queda mintiendo en el historial.

**Ante la duda, no se enseña.** Un dato que falta se explica y la gente lo
entiende; uno falso, cuando se descubre, hace dudar de todos los demás. Pasó
con un «Voltaje de memoria» que en una generación era el de los chips y en
otra el de la interfaz de la propia gráfica, y con 53 W que eran una
estimación del driver. Lo que no se sabe qué mide no sale hasta saberlo.

**Reglas generales, no parches por modelo.** Un `if` por modelo arregla el
equipo que se tiene delante y deja igual al de al lado, que tiene el mismo
problema con otro nombre. Si hace falta una lista (los chips que leen la
temperatura de todo el procesador, las gráficas del chipset), se copia de
una fuente de verdad y se cita con su versión: así se puede comprobar y
poner al día.

**Cada referencia de pantalla que cambia se explica.** `tests/fixtures/screens/`
es lo que ve cada volcado, y rehacerlas con
`tools/update_screen_references.py` acepta cualquier cambio. Por eso el
commit dice, volcado por volcado, qué cambia y por qué. Si cambia uno que
no se esperaba, se para y se entiende: ese es justo el equipo que el
arreglo iba a romper sin que nadie lo viera.

**Lo no probado se dice, y se hace conservador.** Escrito leyendo el código
del kernel sin un equipo delante, un dato puede estar bien o puede ser otra
cosa con el mismo nombre. Se marca «supuesto», se pide un volcado a quien lo
tenga, y mientras tanto se elige la opción que no afirma nada falso.

**Lo que depende del tiempo se prueba con series.** Un mínimo, un máximo, una
media o un aviso por lecturas seguidas no se ven en una foto fija: el
it8688 daba una lectura falsa de dos muestras cada pocos minutos, y ningún
volcado la tenía. Se prueban con una serie grabada del equipo, o con fotos
separadas un intervalo de reloj falso.

**Silux no molesta al equipo.** Un perfilador que despierta una gráfica
dormida gasta la batería que dice medir; uno que carga la CPU cambia lo que
mide. Antes de leer de un dispositivo que puede dormir se mira si duerme, y
no se pide la contraseña si ningún dato de la página la necesita.

**Un commit por cambio lógico.** Un cambio lógico es una causa, no un archivo
ni un arreglo: cuatro correcciones que salen de la misma causa son un commit,
no cuatro. El arreglo y el test que lo vigila van en el mismo commit, y lo que
solo mueve código va en uno propio, para que `git log --follow` siga sirviendo.
La suite queda en verde entre uno y otro.

## Cómo se escribe lo público

El README y `docs/` los lee alguien que llega nuevo.

- **Primero la idea, luego el detalle.** Cada documento abre con dos o tres
  líneas que dicen qué hay en él; cada apartado, con su conclusión.
- **Frases cortas.** Una idea por frase. Un párrafo, una idea, cinco líneas
  como mucho.
- **Tablas solo para comparar** piezas, herramientas, versiones o medidas.
  Unos hechos sueltos van en lista; una explicación, en prosa.
- **Nada de diario.** Ni «por la mañana», ni «antes», ni «se probó», ni la
  fecha de una sesión. Una fecha, una versión o un equipo solo cuando son el
  dato, y entonces en su sitio: la fila de condiciones de una medida.
- **Ni códigos internos ni nombres.** Ni quién mandó un informe, ni que un
  equipo es mío: el hardware se nombra por su modelo.
- **Lenguaje normal.** Rutas, nodos y funciones, solo en los documentos de
  desarrollo.
- **De tú, cercano y claro**, sin frases solemnes ni rayas.
- **Cada cosa en su sitio.** Lo que falta, una línea en `docs/pendientes.md`.
  Una cifra de validación, en el anexo de cifras de su prueba. Un porqué
  con lo descartado, en `docs/decisiones/`.
- **Un tamaño orientativo**: un documento para usuarios, unas 150 líneas;
  uno de desarrollo, unas 250. Si crece, se parte.

El README y los documentos para usuarios van en los dos idiomas, con las
mismas secciones y los mismos enlaces (`tests/test_readmes.py`):
`README.md` (inglés, el de por defecto) y `README.es.md`, `docs/usage.md` y
`docs/uso.md`, `docs/compatibility.md` y `docs/compatibilidad.md`. Si cambia
uno, cambia el otro.

## Lo que no hay y lo que no se puede leer

Vale para todas las páginas, para la terminal y para el informe.

1. **Lo que no existe o no aplica en ese equipo no se pone**: ni fila, ni
   sección, ni en la cabecera. Sin cámaras o sin Bluetooth, fuera su sección
   y fuera «sin Bluetooth» de la cabecera. Lo que se enchufa en caliente
   (cámaras, Bluetooth, USB) sale en cuanto aparece y se va al
   desenchufarlo. La pregunta que decide los dudosos: **¿le sirve a alguien
   saber que no hay?** Si sí, es un dato y se queda (punto 3): «Turbo: no
   tiene», «TPM: no detectado».
2. **Lo que existe pero no se puede leer**: «—» y, al pasar el ratón, por
   qué, con el cursor de ayuda (solo en los «—»). Sin subrayado: parecía un
   error. El informe, que no tiene ratón, lo escribe entre paréntesis detrás.
3. **Cuando el «nada» es el resultado de una medida, se queda**, porque es
   el dato: frenos por temperatura, servicios con fallos, vulnerabilidades
   sin mitigar, arranque seguro desactivado. Un estado va como estado en la
   cabecera: «Nada enchufado por USB», como «sin cable» en Red.

**Lo que necesita explicación**: una línea corta a la vista, con el mismo
tono en todas las páginas; lo técnico, al tooltip. Nunca un párrafo largo en
la página.

## El CHANGELOG

Silux es rolling release: cada versión se llama por el día en que se publica,
`AAAA.M.D` sin ceros delante (`2026.11.28`), y es una entrada
`## 2026.11.28 (2026-11-28)`, con el día en que salió, de la más nueva a la
más vieja. Ese día es el que enseñan las novedades de la app. Las de antes (`## 0.4-prueba14 (…)` y
anteriores) se quedan como están. Dentro, «🚀 Destacado» (solo si hay algo
gordo), «✨ Mejoras», «🐛 Arreglos» y, si los hay, «⚠️ Problemas conocidos»,
contado para quien usa el programa y no commit a commit. Lo lee gente
intermedia y avanzada: una línea corta por cambio, al grano, que diga qué
cambia para el usuario. Se puede nombrar la pieza o el caso concreto (una
gráfica AMD dormida, Mesa reciente, discos SATA) si ayuda a saber si le
afecta; lo que no va es cómo está hecho por dentro (nombres de funciones,
archivos, módulos) ni cifras dentro de las líneas. Si hace falta un dato de
referencia (en qué equipos se midió), una nota corta al final de la entrada.
Lo interno (tests, CI, refactors) no entra. Las entradas publicadas antes de
este estilo se quedan como están.

La entrada se escribe como «Sin publicar» y la versión se pone al publicar,
con `__version__`, en el mismo commit; la de arriba tiene que ser la versión
que declara el paquete, y hay un test que lo vigila. En el mismo commit, la
parte inglesa de las notas de la versión va a `CHANGELOG.en.md`, con el mismo
título: los dos van dentro de Silux para enseñar las novedades al
actualizar, y un test exige las mismas versiones y días en los dos.

La versión normal es la fecha (`2026.12.9`). Si el mismo día hay que
corregir algo de una versión ya publicada, la corrección lleva un cuarto
número (`2026.12.8.1`, `.2`…). La 2026.12.6 y siguientes la reciben
directamente. Las anteriores leen solo tres números: se saltan la
corrección, ofrecen la versión que corrige y, desde ella, la corrección
(`tests/test_rolling_release.py`).

Una versión gorda lleva además un nombre en clave, de un pionero de la
informática o de una figura de la mitología, nunca de un personaje con
derechos: `## 2026.12.17 «Thompson» (2026-12-17)`, y con comillas "" en
`CHANGELOG.en.md`. Va también en el título de la release y en sus notas, pero
no en la etiqueta ni en `__version__`. Ningún nombre se repite, y hay un test
que lo vigila.

Se publica como release normal, no *prerelease*, con la versión como
etiqueta (sin «v») y como título, con el nombre en clave si lo tiene: así sale como «Latest» en GitHub y la encuentran las
copias de las pruebas, en cualquier canal (`docs/arquitectura.md`).

Los pasos, por orden:

1. **El número de versión**, en `silux/__init__.py`, y la cabecera de los dos
   CHANGELOG, en un solo commit. Es lo primero: una AppImage construida antes
   dice la versión anterior, y el actualizador, que compara la etiqueta con
   lo que dice la AppImage, ofrecería la release sin parar a quien ya la tiene.
2. El CI de ese commit en verde, y el commit en `master`.
3. `gh run download ID -n appimages -D CARPETA`, con el ID de ese CI y una
   carpeta vacía. Solo ese artefacto: `built` lleva los mismos archivos y
   existe también si los tests fallan.
4. Las notas, desde `.github/release-notes.md`.
5. `python3 tools/publish_release.py CARPETA NOTAS`, que lo comprueba todo y
   enseña lo que haría, sin publicar nada. Con `--publicar`, publica, y solo
   si escribo en ese momento «publicar» y la versión.

**Nunca con `gh release create` a mano.** La herramienta toma la etiqueta del
código, no de quien publica, y se niega si la versión ya está publicada o es
más vieja, si no encabeza los dos CHANGELOG, si una AppImage dice otra, no
coincide con `SHA256SUMS` o no se construyó desde ese commit, si el commit no
es el último de `master` o no tiene un CI en verde, si la etiqueta ya existe
en otro commit, o si las notas están sin acabar o les falta algún punto del
CHANGELOG de la versión en cualquiera de los dos idiomas.

**La AppImage de ARM es una más, y si falla para la release.** Sin su archivo,
los equipos ARM verían una versión que no pueden bajar. Para publicar solo las
de x86, a propósito:

1. `gh workflow run appimage.yml --ref master -f without_arm=true`: un CI
   nuevo del mismo commit, que ni la construye ni la espera.
2. Su artefacto `appimages`, como en el paso 3. Lleva las dos de x86, y sus
   `SHA256SUMS` no nombran la de ARM: así las copias de ARM dicen que no hay
   versión nueva para ese equipo, y no bajan nada.
3. En las notas, fuera la fila de ARM, la frase de debajo de la tabla y su
   mención en la línea de glibc, en los dos idiomas.
4. `python3 tools/publish_release.py CARPETA NOTAS --sin-arm`. Se niega si las
   sumas o las notas todavía la nombran.

Un x86 no puede preguntarle su versión a la de ARM: el CI la apunta donde la
construye, en `silux-aarch64.txt`, con su suma. Ese archivo va en el artefacto
y no se publica.

El CI hace su parte (`tools/check_version.py`), también para quien publique a
mano: con una etiqueta que no sea la versión del código no construye ninguna
AppImage, y mientras el código diga una versión ya publicada, lo que construye
es solo para probar y no deja el artefacto `appimages`, del que sale una
release. Hasta ahí llega: a mano, la etiqueta nace con la release, así que el
CI avisa cuando ya es pública, y no mira qué archivos se adjuntaron.

Las capturas del README se rehacen cuando cambia lo que se ve en ellas, no
en cada versión. Una versión que no cambia ninguna de esas páginas deja las
que hay. Cuando toca, después de publicar:
`python3 tools/capturas_readme.py --appimage silux-x86_64.AppImage`, con la
AppImage publicada y **siempre con el equipo en reposo**. La herramienta
se niega si no lo está, pero su límite no lo caza todo: una llamada que
comparte pantalla lo pasa. Por eso se miran también sus cifras. Saca las de
`capturas/es/` y `capturas/en/` en WebP, anónimas y con la versión nueva al
pie; se miran y van a `master` en un commit que solo toca `capturas/`. El
README y el anuncio las toman de `master` por su URL fija, así que con eso se
renuevan. Portable Linux Apps no: guarda su propia copia, que hizo de la
dirección escrita en su archivo `apps/silux`. Solo la rehace si esa dirección
sigue existiendo, y cuando su mantenedor lo acepta. Por eso las imágenes no se
mueven ni se renombran, y si alguna cambia de sitio hay que mandarle un pull
request con la dirección nueva.

Debajo del título de cada versión, una línea «Con informes de Ana, Luis y
Marta.» con quien mandó los informes que la arreglaron, si ha dado permiso
para salir. Los nombres salen de `silux/db/thanks.json`, que relleno yo con
los que cada uno me autoriza, y en ningún sitio se nombra a nadie que no
esté ahí: la misma lista sale en «Acerca de Silux» y en el apartado
«Gracias» de los dos README (`tests/test_thanks.py`). Sin nadie que nombrar,
la línea no se pone.

Las notas de cada release en GitHub llevan la tabla de qué AppImage descargar
y la lista completa de lo que cambia: todas las líneas de su entrada del
CHANGELOG, en los dos idiomas y tal cual, sin elegir unas pocas, como en la
2026.12.17. Al final, el enlace al CHANGELOG entero. Las lee quien va a
descargar y quiere saber qué archivo y qué trae; las peticiones y las instrucciones para mandar
un informe se quedaban ahí, versión tras versión, tapando lo que cambiaba.
Eso va en el README, que es el mismo para todas.

## El idioma

La interfaz va en **español neutro**: `video` y no «vídeo», `archivo` y no
«fichero», `dispositivo` y no «aparato», `equipo` y no «ordenador». Nueve de
cada diez hispanohablantes están al otro lado del Atlántico y no hay motivo
para cerrarles la puerta por una tilde.

**`voltaje` y no «tensión»**, que es como se dice en el hardware de PC en
español: «Voltaje 3», «Voltaje nominal», «Voltaje acordado». En una misma
pantalla salían las dos palabras para lo mismo. Lo vigila
`tests/test_voltaje.py`. En inglés, «Voltage».

**Un porcentaje lleva un decimal** (`render.percent`): «99.0 % en reposo»,
igual en cada página y en la terminal. Sin decimales (`render.whole_percent`)
solo donde un decimal diría más de lo que la cifra sabe: una estimación, un
cambio entre dos medidas, y el uso de una gráfica cuyo driver lo cuenta en
puntos enteros (amdgpu, NVML): «83 %». En una Intel (i915, xe) lo calcula
Silux y lleva el suyo: «83.4 %». Lo decide `render.gpu_usage`.

**El separador decimal es el punto y no se toca**: «31.3 GB», «4.55 GHz».
No es un descuido que quede por arreglar. Si algún día se cambia, no será por
una coma fija: seguirá el idioma del sistema, que es quien sabe cómo escribe
los números quien está delante.

El código va aparte. Lo nuevo se escribe en inglés y con el estilo de PEP 8
(`snake_case` para funciones, variables y módulos, `CamelCase` solo para
clases, constantes en mayúsculas), con comentarios en inglés que dicen el
porqué y no repiten el código. Un porqué que no cabe en una o dos líneas va
a [decisiones/](decisiones/), con sus datos y lo descartado, y el comentario
lo enlaza. Gran parte del código de antes está en español y se pasa por
zonas, cada una en su rama: hasta entonces no se renombra nada al pasar, pero
tampoco se añade nada nuevo en español. Mezclar las dos lenguas en un mismo
nombre no vale nunca.

**Las claves son símbolos** (`cpu.card.clocks`), así que el español es un
idioma más y vive en `db/lang/es.json`. Retocar una frase en castellano es
cambiar un valor, no una clave: la traducción inglesa no se descuelga.

Lo malo conocido de las claves simbólicas (que una traducción incompleta
enseñe `cpu.card.clocks` en pantalla) aquí no pasa, porque `_()` tiene tres
escalones: el idioma pedido, el español y por último la clave. Un `en.json` a
medias enseña español entre inglés, que se lee; la clave solo asoma cuando la
frase no está escrita en ninguna de las dos lenguas, y entonces es justo lo
que hace falta ver.

Las categorías del árbol de sensores también son claves. Esos nombres
(«Temperaturas», «Ventiladores») los inventa el programa para agrupar y no
salen del kernel, así que son interfaz: la frontera no está en de dónde viene
el dato sino en quién escribió la palabra.

Los nombres de sección son claves (`nav.sensors`), así que `select_section`
acepta tres cosas: lo que se ve, la clave y el nombre en español. Sin lo
tercero, `--page Sensores` dejaría de funcionar en cuanto alguien se pusiera
la interfaz en inglés.

Se eligió JSON sobre gettext por quién escribe los archivos: un `.po` hay que
compilarlo a binario antes de que sirva, y esto se corrige desde el navegador
de GitHub y se lee en el diff línea a línea.

**Los proveedores también traducen, pero solo lo que se inventan**: el aviso
que explica por qué falta un dato, el nombre que le ponen a un sensor («Punto
caliente» donde amdgpu dice `junction`), la función de un motor gráfico. Lo
que leen del equipo pasa entero y sin tocar. La línea se comprueba sin
ejecutar nada: a `_()` solo puede llegar un literal escrito en el archivo o
una variable que se rastree hasta una tabla declarada ahí mismo. Un
`_(entry["label"])` traduciría un dato, y eso rompe la detección de una
gráfica en cuanto alguien se pone la interfaz en inglés.

**Fuera de la interfaz, las claves no se traducen solas.** El informe agrupa
los sensores por categoría, y esas categorías son claves porque el nombre lo
inventa el programa. Como `report.py` no importaba nada de `i18n`, salían
crudas: «cat.temperature (2), cat.power (2)» en el archivo que se le pide a
quien reporta un fallo. Y la traducción que necesita ahí es `i18n.in_spanish` y no
`_()`: el informe es castellano fijo («Procesador», «Placa base»), así que con
la función normal, el de alguien con la interfaz en inglés mezclaría los dos
idiomas en la misma página.

**Nada de `_()` en una constante de módulo.** Se resuelve al importar, cuando
todavía no se sabe qué idioma quiere nadie, así que se queda con el castellano
para toda la sesión; y como quien monta la ficha vuelve a pasar cada entrada
por `_()`, la segunda llamada recibe «Uso» (que no es una clave) y devuelve
«Uso». Así salía la columna «LEYENDO» en medio de una tabla de discos en
inglés: la tupla llevaba once claves y una traducción ya hecha, y era la única
que no cambiaba de idioma. Hay un test que lo vigila.

La interfaz está entera en los dos idiomas, y un test vigila que no quede
ninguna clave sin traducir. Hay otro que recorre el árbol de sintaxis de cada página buscando
constructores de widget con una cadena española a pelo, porque eso es lo que
no se ve hasta abrir la pantalla en el otro idioma y ningún test normal lo
nota. **Descubre los archivos solo**: con la lista escrita a mano se quedaron
cinco páginas enteras sin traducir y el test seguía en verde, porque no las
miraba.

**`_` no se puede usar de descarte.** `for _ in range(10)` o `ruta, _ =
dialogo()` es lo idiomático en Python para decir «esto no me importa», y aquí
sustituye la función de traducción dentro de esa función: la siguiente llamada
revienta con «'int' object is not callable», un error que no menciona ni el
idioma ni la traducción. Y lo hace meses después, cuando alguien añade una
cadena traducible en ese mismo método. Hay un test que lo vigila.

`tools/gen_lang.py` los mantiene al día. Solo recoge lo que ya está envuelto
en `_()`: adivinar qué cadena del código es texto de interfaz sale mal en
silencio, y un `"amdgpu"` traducido rompe la detección de la gráfica sin que
nadie lo relacione con el idioma. **Nada de lo que lee `providers/` se
traduce**: es el dato del equipo, no una frase del programa. Lo que el
proveedor inventa (arriba) sí.
