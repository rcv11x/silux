# Cambios

Lo que cambia en cada versión, contado para quien usa el programa: qué se ve
distinto y qué deja de funcionar como funcionaba. El porqué técnico va en los
mensajes de commit y en [docs/](docs/), que tienen otro lector.

Silux es rolling release: cada versión se llama por el día en que sale
(2026.11.28) y la última es la que hay que usar. Las pruebas de antes
(0.4-prueba1 a 0.4-prueba14) se quedan como se publicaron.

Cada copia dice de qué versión y de qué commit salió: `silux --version`,
«Acerca de Silux» y la cabecera del informe. Al pedir ayuda, ese par es lo primero
que hace falta.

---

## Sin publicar

### ✨ Mejoras

- **Inicio, nuevo**: arriba, tu equipo de un vistazo, con el logo de tu distribución, el procesador, la gráfica (o todas, si tienes varias), la memoria y el sistema. Debajo, una línea que dice si algo va mal (un sensor por encima de su límite, un disco que pide atención, un servicio con fallos, un error de hardware que anotó el kernel) y te lleva a su página con un clic. Después, lo que está haciendo cada pieza, en grande y con su gráfica, que ahora dice qué dibuja y cuánto tiempo abarca. Las fichas de Temperaturas y de Placa base ya no están: cada temperatura va en la ficha de su pieza, y el resto, en Sensores y en Placa base
- El uso de una gráfica AMD o NVIDIA sale sin decimal («83 %»), porque su driver lo cuenta en puntos enteros; el de una Intel lo conserva
- Sistema: el logo de tu distribución junto a su nombre, con el icono que ya trae el sistema (el que nombra `LOGO=` en `/etc/os-release`), en la versión que mejor se ve en el tema claro o en el oscuro. Si ninguna se ve bien, va sobre un fondo del color contrario. Si no hay, no sale nada
- CPU y Gráficos: el logo del fabricante (Intel, AMD, NVIDIA, Apple, Qualcomm, Arm) sale en el margen, a la izquierda de la cabecera del procesador y de cada gráfica, en color y con su versión clara en el tema oscuro. Todos ocupan lo mismo y el nombre empieza siempre en el mismo sitio; con la ventana muy estrecha o la letra muy grande, el logo se quita antes de apretar el texto. Una máquina virtual y una gráfica emulada llevan el icono de la sección, porque el fabricante que declaran no tiene por qué ser el del equipo
- Placa base: el logo de quien fabrica la placa (Gigabyte, ASUS, ASRock, MSI…) o el equipo, si es de marca (Lenovo, HP, Dell, Acer, Framework, la Steam Deck de Valve…), junto a su nombre, igual que en CPU y Gráficos. En una máquina virtual, o si lo que dice el firmware no deja claro quién lo hizo, sale el icono de la sección
- Almacenamiento, Red y Dispositivos: un icono delante de cada unidad (NVMe, SSD o disco duro), de cada tarjeta de red (Ethernet o Wi-Fi) y de cada aparato USB (teclado, ratón, audio, vídeo, almacenamiento, concentrador, Bluetooth, llave de seguridad, impresora o luces), para reconocerlos de un vistazo. También en los dispositivos PCIe de Placa base y en los monitores de Gráficos. Solo sale cuando se sabe qué es; si falta sitio en una tabla, se quita el icono antes que cortar un texto
- Gráficos: «0.0 % en reposo» bajo la frecuencia de una integrada, en vez de «en reposo el 0.0 % del tiempo», que se cortaba con la ventana estrecha. El tiempo en reposo se escribe igual en todas las páginas: primero la cifra, con un decimal
- Gráficos: la cabecera de una integrada es una línea completa, como la de una tarjeta: en qué procesador está, cuántas unidades tiene y que usa la RAM del sistema, solo con lo que se lee, en vez de «en el procesador» a secas. La memoria de una tarjeta sale sin «.0» cuando es redonda, y con su tipo (GDDR6…) si se lee
- CPU: un hilo en reposo ya no enseña una frecuencia, porque la que publica el kernel mientras duerme es un valor de relleno y no una medida. Sale «— en reposo» en gris, y el porqué al pasar el ratón; igual en Relojes, Sensores, la terminal y el informe
- Gráficos: una gráfica parada enseña «0 MHz · en reposo», porque esos 0 MHz los da el driver, y la ficha de la frecuencia sigue enseñando el reloj de la memoria. Igual en Inicio, Sensores y el informe
- Gráficos, en una Intel: los ROPs salen con «—» y, al pasar el ratón, por qué no se leen (su driver no los cuenta), en vez de no salir
- Gráficos, en una Intel: sin permisos, «Ahora mismo» ya no es una lista de barras vacías con un candado cada una. Salen solo las que tienen dato, y la línea de la cabecera dice lo que añaden los permisos
- Gráficos: la línea de los datos calculados dice con qué reloj se calculan («Calculado con el reloj máximo, no leído: rendimiento FP32»); a cuánto va ese reloj, al pasar el ratón y en el informe
- Gráficos: no tener OpenCL ya no es un aviso. Se dice en la línea gris plegada, que ahora se llama «Por qué faltan algunos datos». Tampoco avisa de que falta VA-API con el driver de NVIDIA, que no la incluye, ni de lo que no ofrece una gráfica emulada o la que solo da imagen en un servidor. Para quien lea el JSON: esas notas pasan de `gpus.apis.failed` a `gpus.apis.opencl`, `gpus.apis.vaapi` y `gpus.apis.vulkan`
- Sistema: dentro de un contenedor (Docker, Podman, Toolbx, Distrobox, LXC…) dice en cuál, porque la distribución es la del contenedor, y el kernel, el hardware y los sensores, los del equipo. También lo dicen la cabecera del informe, la terminal y el JSON
- Inicio: la ficha de la gráfica ya no dice «Sin gráfica detectada» sin más. Si el equipo no tiene ninguna, como una máquina virtual sin gráfica emulada, no sale; si la gráfica no se puede ver, sale «—» y, al pasar el ratón, por qué. Una gráfica con el driver sin cargar sale arriba, con su nombre
- Gráficos, en una Radeon: «Para expertos» dice de dónde sale el consumo (el contador de energía de la tarjeta, la media entre muestras o una lectura suelta) y si el contador coincide con la media. También sale en el informe, en el JSON y en la terminal
- Gráficos, en una Intel dedicada (Arc): la memoria de vídeo sale aunque no tengas instalado el driver de Vulkan, porque se le pregunta al driver del kernel
- Gráficos: Vulkan y OpenGL dicen qué driver responde también en las Intel, con el nombre que se da el propio driver
- Avisos: en todas las páginas van arriba, justo debajo de la cabecera, y como mucho tres a la vista. Primero los que piden algo; el resto, en «y N avisos más»
- Cabeceras y leyendas sin pastillas: las etiquetas de la cabecera de cada página («AM4 (PGA-1331) · TSMC N7FF») salen como texto, y las leyendas de las barras, con su cuadrado de color, su nombre y su cifra
- Avisos: cada uno dice en una línea corta qué pasa, con su botón al lado. El porqué, la orden para copiar y «Ahora no» están en «Más información». En Memoria y Almacenamiento, lo que piden los permisos ya no ocupa media página.
- Ventanas grandes: el contenido crece con la ventana, siempre junto a la barra lateral, y en Rendimiento crecen el render y la columna de su derecha. «Tamaño de la letra» tiene una opción nueva, «Automático», que viene puesta al instalar: en un monitor 1080p o más pequeño es igual que «Normal», y con la ventana a pantalla completa en uno 1440p, o en uno 4K que no esté escalado al doble, crecen la letra, las cifras, las gráficas y los logos. Si ya usabas Silux, sigues con el tamaño que tenías
- «Acerca de Silux» tiene su propia página, la última de la barra lateral: la versión y la copia exacta, las novedades, quién lo hace, a quién le doy las gracias, la comunidad y las licencias. Ajustes se queda solo con los ajustes. Si hay una versión nueva, la barra lo dice con el botón «Nueva versión»
- Todo más alineado: las gráficas de una fila de fichas empiezan a la misma altura, y las líneas plegadas y las notas, en la misma vertical que el resto de la página. Con un solo disco, las fichas de Almacenamiento dicen cuál es en vez de «suma de 1 unidad»
- Las cabeceras de las tablas ya no son más pequeñas que su texto
- Gráficos: «Consumo y temperaturas» empieza por la temperatura de la tarjeta, con el nombre de dónde la mide según su driver: el borde en AMD, el paquete en las Intel dedicadas, el chip en NVIDIA. También sale así en la terminal y en el informe, y el JSON dice dónde se mide. En Sensores, la temperatura de una NVIDIA se llama «Chip», y la de una Intel dedicada, «Paquete», igual que la de las gráficas integradas de AMD que miden el procesador entero (como la de un Athlon 3000G), que antes ponían «Borde» o «Temperatura 1»
- Lo mismo se escribe igual en toda la ventana: las cabeceras de las tablas con mayúscula solo al principio, la temperatura con un decimal en todas las páginas, los relojes de Sensores en megahercios sin decimales, «Gb/s» en vez de «Gbps», los números de hasta cuatro cifras sin separar («4096») y la barra de abajo «Se actualiza cada segundo». Sensores ya no lleva título, como las demás páginas, y en Dispositivos la velocidad USB es la cifra, con su nombre en el tooltip
- Terminal: ninguna cifra se sale de su columna. El nombre de un aparato o de un sensor que no cabe va entero en su línea, con su valor debajo. Algunos nombres son más cortos, también en la ventana: «Ventilador de la CPU», «RAM del sistema (GTT)» (en Sensores y en Gráficos) y, en la Steam Deck, «Batería», «Voltaje acordado» y «Corriente acordada», los mismos nombres que llevan las lecturas de un cargador
- CPU: lo que tu equipo no publica (el reloj base, el BCLK, el voltaje…) ya no sale como aviso. Cada dato aparece con «—», y al pasar el ratón por encima ves el porqué. Una línea plegada los reúne, consumo incluido, por ejemplo «5 datos de este procesador no se pueden leer en este equipo». Arriba solo quedan los avisos que te piden algo, y que el kernel no publica los límites de potencia de AMD se dice al pasar el ratón por el TDP
- CPU: con la base subida a mano, «Máxima (silicio)» enseña la de AMD, como ya hacía la terminal
- CPU: la rejilla de hilos va en un solo tono, el color de acento, más intenso cuanto más ocupado está cada hilo, en vez de azul, ocre y rojo, que parecían una alarma y no decían si era carga o temperatura. Al pasar el ratón, cada hilo dice qué indica su fondo
- La barra de abajo dice «Faltan 4 datos en total»: cuenta los de toda la app, no solo los de la página abierta
- Los datos que tienen una explicación al pasar el ratón (de dónde salen o por qué faltan) van subrayados con puntos
- Gráficos: sin párrafos debajo de las fichas. Lo que se sabe que la tarjeta tiene y su driver no publica aparece con «—» y el porqué al pasar el ratón; lo demás que falta no sale, y el porqué está en el título de su ficha. Las cifras calculadas (TFLOPS, rellenos, unidades) ya no llevan «(calculado)» en cada valor: una línea debajo de la ficha dice cuáles son y con qué reloj
- Informe: lo que la ventana explica al pasar el ratón también está en el informe, entre paréntesis detrás de su «—», debajo del título de su ficha si lo explica el título, o debajo de la línea corta que lo resume: con qué reloj se calculan las cifras de Gráficos, los sensores que una integrada no tiene o no publica, y el reposo más profundo de la CPU
- Memoria: lo que tu equipo no publica (cuánto tráfico mueve el controlador de memoria) ya no es un aviso, sino una línea plegada que dice por qué. Lo que declara el chip SPD de cada módulo se explica al pasar el ratón por el título de su tabla
- Almacenamiento: sin párrafo debajo de cada disco. Lo que el disco tiene pero no da (su fabricante, su tipo por USB, su temperatura, lo escrito, la vida restante, también la de un disco de platos) aparece con «—» y el porqué al pasar el ratón; lo que no tiene (el diagnóstico de un disco virtual, de una eMMC o de una memoria USB) se explica en el título del disco. El aviso de un USB lento se queda donde estaba
- Gráficos: los avisos de toda la página (bibliotecas gráficas que no contestan, un paquete que falta) van debajo de la cabecera de la gráfica, no encima de su nombre, y el de NVML, con la NVIDIA. Lo que nouveau no da va en una línea gris plegada, y «Ahora mismo» no sale cuando la gráfica no tiene ninguna barra que enseñar, como una NVIDIA sin la biblioteca NVML. Los relojes del núcleo y de la memoria, que tiene toda gráfica, aparecen con «—» y el porqué al pasar el ratón cuando su driver no los publica
- Placa base, Red y Sistema: sin párrafos debajo de las fichas. Lo que el firmware o el sistema no dicen (la revisión de la placa, el modelo de una tarjeta de red, cuánto tarda una fase del arranque, el escritorio) aparece con «—» y el porqué al pasar el ratón; lo que puede no existir (el modelo del chipset en un SoC, el arranque seguro con BIOS heredada, la dirección física de un módem, la versión de una distribución de publicación continua) no sale, y el porqué está en el título de su ficha. Los paquetes que no cuadran salen con «—» en vez de «no cuadran», y el tiempo total del arranque solo sale si se conocen todas las fases
- Sensores y Dispositivos: lo que el árbol de sensores no dice (una gráfica sin sensor propio, sondas numeradas, valores fijos del firmware) va en una línea gris plegada. En Dispositivos, cómo se lee el árbol USB y qué enseña el Bluetooth se explican al pasar el ratón por su título
- Lo que tu equipo no tiene ya no sale: sin cámaras o sin Bluetooth no hay sección ni «sin Bluetooth» en la cabecera, y aparecen en cuanto los enchufas. Tampoco la vida restante de un disco de platos, el consumo de una gráfica sin sensor, sus salidas de vídeo si no tiene, ni «En reposo» en una Intel antigua sin ese estado
- Lo que existe y no se puede leer sale con «—» y el porqué al pasar el ratón: una batería que el firmware declara a cero, la tecnología o el modelo de la celda, el fabricante de una eMMC o de una tarjeta SD. Si el driver radeon no publica la temperatura de la gráfica, Gráficos y Sensores lo dicen en su línea gris plegada
- Almacenamiento: el modelo de una eMMC o de una tarjeta SD ya sale; antes salía «—»
- CPU y Placa base: si tu procesador tiene virtualización (VT-x o AMD-V) pero el sistema no la ve activa, dice «desactivada», y al pasar el ratón, qué buscar en la BIOS. Antes CPU ponía «soportada», y Placa base, nada
- CPU, en un Intel: si hay un microcódigo más nuevo que el que tienes, lo dice junto al tuyo, en «Identificación», y al pasar el ratón, cómo ponerlo al día. Lo sabe el kernel desde Linux 6.16
- Red, por cable: hasta cuánto llega tu tarjeta y hasta cuánto llega lo que hay al otro lado (el router, un switch…), si su driver lo dice. Y si el enlace va más lento que la tarjeta, por qué: el otro extremo no da más, lo limita este equipo o suele ser el cable
- CPU: en «Identificación», las direcciones físicas del procesador («39 bits (512 GiB)»), su límite de diseño para la memoria
- CPU: el nivel de x86-64 de tu procesador («x86-64-v3»), que es lo que piden algunas distribuciones para instalarse o para darte paquetes más rápidos. También en la terminal, el JSON y el informe
- Gráficas grandes: lo que ya pasó se queda quieto y la curva solo se desliza, con la media como línea y una banda del mínimo al máximo donde los picos cortos se ven bien. La escala va en cifras redondas, a la derecha y sin tapar la curva, y no cambia con cada lectura; los porcentajes van siempre de 0 a 100. Lo que no se midió, con Silux cerrado o el equipo suspendido, sale sombreado y con «sin datos». Al pasar el ratón se lee de qué hora a qué hora es cada cifra, con el día si miras más de 24 horas atrás. Al ir atrás con la rueda en una gráfica pequeña, cada punto está en su hora

### 🐛 Arreglos

- Con la ventana a su tamaño de fábrica, las tablas caben: en Dispositivos, «Qué es» salía cortado y la velocidad quedaba fuera de la vista, y pasaba también en monitores, discos, tráfico y otras. Primero se recorta el texto más largo, que sale entero al pasar el ratón, o se quita la columna menos útil. Además, «Leer con permisos» ya no se parte en dos líneas, y las fichas de una misma fila colocan sus datos igual
- Sensores: a ese tamaño, el máximo y la media se ven sin desplazar la tabla. Si no caben, primero se acorta el nombre, que sale entero al pasar el ratón, y después se quita la curva, que vuelve al ensanchar la ventana. El nombre de cada aparato usa toda su fila y ya no se corta
- La rueda del ratón ya no cambia una lista ni un número al pasar por encima: solo mueve la página. En Ajustes era fácil cambiar el tema o el intervalo sin querer. Una lista abierta sí se mueve con la rueda
- Ajustes: al borrar el historial se borran también las copias de historiales anteriores, incluida la de uno estropeado, y «Lo que ocupa» dice cuánto suman
- Sistema: una aplicación que se cierra por un fallo ya no cuenta como un servicio con fallos
- Dispositivos: el controlador de luces de una placa ya no sale como «teclado», sino como «iluminación»
- CPU: el uso lleva un decimal, como en Inicio («9.0 %» y no «9 %»). El de una gráfica Intel, también en Gráficos
- Almacenamiento: si la temperatura de un disco SATA falta por permisos, la tabla lo dice con un candado, igual que su ficha, y no con «—»
- Si cerrabas Silux nada más abrirlo por primera vez, la bienvenida podía quedarse abierta sola y el programa no terminaba
- Al cerrar Silux mientras una lectura tardaba (nada más abrirlo con el equipo cargado, o con la ventana de la contraseña abierta), el programa podía fallar y perder el tamaño de la ventana, los últimos minutos del historial y el final de una grabación. Ahora cierra bien y lo guarda todo
- Inicio dice cuánto espacio hay sin montar («4.8 TB libres · 2.5 TB sin montar · 9.5 TB en 5 unidades»), para que no parezca ocupado
- Los textos bajo las cifras grandes ya no salen cortados («ningún disco publica su tem…») en una pantalla pequeña o escalada: pasan a dos líneas. En Gráficos, los nombres de las barras van en una sola línea cuando hay sitio
- Gráficos: si una pantalla conectada está en reposo o desactivada, la nota lo dice así. Antes decía que el sistema «no le manda imagen», y parecía un fallo
- Una cifra ya no se queda al final de una línea con su unidad en la siguiente («33.0» y, debajo, «°C»), en ninguna página
- Sensores: grabando a CSV, cambiar el tema, la densidad o el tamaño de la letra cortaba la grabación sin avisar. Ahora sigue en el mismo archivo, y la página conserva lo que buscabas y por dónde ibas
- Batería: si el firmware da un voltaje que ninguna batería de un equipo puede tener (más de 60 V, como 114,54 V), ya no se enseña: sale «—», y al pasar el ratón se ve el valor que dio
- Privacidad: el informe ya no puede llevar la etiqueta, el número de serie ni el UUID de un disco cuando el equipo lo monta por ese nombre, cuando sale en la línea de arranque o cuando lo nombran un error del kernel o un montaje que falla
- Privacidad, en una Raspberry Pi o en otra placa ARM: el número de serie de la placa ya no sale en el informe, ni la dirección física de la Ethernet que el firmware de la Pi deja en la línea de órdenes del kernel, que en una Pi 3 o anterior lleva parte de ese número. Y en cualquier equipo, Silux tapa los números de serie y las direcciones físicas que lleve la línea de órdenes del kernel
- Ajustes: cambiar un ajuste ya no deshace lo que se guarda solo: la barra lateral plegada, lo que abres, cierras o fijas en Sensores, el disco elegido en Almacenamiento, lo elegido en la bienvenida, y la última versión abierta, que hacía salir otra vez «Qué hay de nuevo» y la petición del informe. «Restablecer» deja también el intervalo de muestreo en su valor de fábrica, deja al momento en su valor de fábrica la barra lateral, el disco elegido y la vista de Sensores, y ya no vuelve a sacar la bienvenida, «Qué hay de nuevo» ni la petición del informe
- Avisos de permisos: «No volver a mostrar» solo esconde el de Inicio. Cada página sigue con su línea y su botón para leer con permisos, y en Ajustes puedes volver a mostrar el de Inicio
- Memoria: con los avisos de permisos apartados («No volver a mostrar»), la página se quedaba sin forma de darlos. Ahora el botón va en la línea que dice que faltan, y en Placa base, en la de los nombres de las ranuras
- Gráficos, en una Radeon: el consumo es la media de todo el intervalo, y no una lectura suelta del firmware, que bajo carga saltaba por encima del límite (una RX 9070 XT marcaba 427 W de 340 W con el juego recortado a 340). Sensores y `--watch` enseñan la misma cifra. La barra se queda en el límite, el porcentaje dice cuánto lo pasa y su tooltip explica por qué la media puede pasarlo
- Sensores: la energía que cuentan zenergy y amd_energy sale bajo el procesador, no como un dispositivo con el nombre de su driver
- Placa base: un SSD detrás del VMD de Intel sale en la tabla PCIe, y el VMD con su propio nombre, no con el del disco. Un dispositivo PCI que no se puede identificar ya no sale como «—» en «Sin driver»
- Placa base: en un Core Ultra 200S, el chipset (Z890, B860) sale con su nombre, aunque esté en otra raíz PCI que el puente del procesador
- Gráficos, en una Intel dedicada (Arc): salen su consumo, su límite de potencia y la tensión del núcleo, y el enlace PCIe de verdad (PCIe 4.0 × 16 en una A770), que antes no salía
- Placa base: una Arc ya no sale «en la placa», ni su sonido: los dos están en la gráfica. En Dispositivos, su HDMI dice de qué gráfica es
- Una Steam Deck sale con su nombre, «Steam Deck» o «Steam Deck OLED», y no como «Valve Aerith», el nombre en clave que da su firmware. Los que da siguen en Placa base
- Gráficos: el driver de OpenGL de una Arc ya no sale como «tm»
- Gráficos, en una NVIDIA con el driver 615 o posterior: si la tarjeta dice que está limitada por la placa o por la política de fiabilidad de NVIDIA, el estado lo dice, en vez de «no está limitada». Al pasar el ratón explica que también sale en tarjetas que están bien
- Gráficos, en una Radeon dedicada: el porqué de que el rendimiento FP32 y los rellenos salgan con «—» se entiende mejor. AMD los da con el turbo de la tarjeta, y su driver no lo publica
- Gráficos: lo que el kernel marca en cada motor de una Intel («hevc, sfc») pasa a «Para expertos», con lo que significa. En la tabla parecía la lista de códecs
- Terminal: los motores de una gráfica Intel salen con su nombre («copia», «vídeo») y no como «engine.copy»
- Inicio y Sistema: un kernel candidato de Fedora, Debian o Ubuntu se ve como candidato («Linux 7.4.0-rc5») y no como la versión final
- Sensores: mientras se prepara un informe, Silux ya no lee dos veces a la vez los chips de la placa. En algunas placas Gigabyte, dos lecturas a la vez pueden dar un valor falso
- Historial de las gráficas: si el reloj del equipo se atrasa mientras Silux está abierto (pasa al arrancar con Windows y Linux en el mismo equipo), ya no se pierde lo que se mide después. Tampoco los últimos minutos antes de suspender el equipo muchas horas

## 2026.12.19 (2026-12-19)

### ✨ Mejoras

- CPU, en un AMD: cuándo salió tu procesador («abril de 2022 · según AMD»), en la ventana, la terminal y el informe. Es la fecha de tu modelo exacto; si AMD no la da, no sale nada
- CPU, en un Intel: cuándo salió tu procesador («2.º trimestre de 2020 · según Intel»), de la ficha de tu modelo en la web de Intel. De momento, con más de 600 modelos, de la 2.ª generación de Core a los Core Ultra 200; en los demás no sale nada
- Prueba de CPU: mientras corre, cuenta siempre las comprobaciones hechas, las mismas que da el resultado. Antes empezaba contando cuadros y cambiaba a mitad
- Prueba de CPU: una Estándar hecha con un modo de ahorro o con el turbo apagado ya no entra en la comparación con otros procesadores, y dice por qué y qué hacer. Llegar al límite de temperatura no la deja fuera: hay procesadores que trabajan así de serie
- Terminal: autocompletado para bash, zsh y fish con `--completion`. El tabulador completa las opciones, las páginas de `--page` y las secciones de `--only`. Cómo instalarlo, en la [guía de uso](https://github.com/rcv11x/silux/blob/master/docs/uso.md#que-el-tabulador-complete-las-opciones)
- Prueba de CPU: cada resultado guarda la versión del motor que lo midió. Si una versión de Silux cambia la velocidad del motor, los resultados de antes y de después no se mezclan, y los que ya tenías conservan su puntuación
- Prueba de CPU: lo que gasta la propia ventana de Silux ya no cuenta como «otros programas». En un equipo de pocos hilos podía bastar para dejar la prueba fuera de la comparación. Si se nota, el resultado dice cuánto es
- Pruebas de CPU, memoria y disco: orden por dentro, en el código que mide. No cambia nada a la vista, y los resultados se comparan con los que ya tenías
- Informe: si se hizo sin permisos de administrador y algún dato los necesitaba, dice por qué no los tiene: no se pidieron, se canceló la ventana de la contraseña, no había agente de polkit, el ayudante falló o se eligió «Enviar sin ellos»

### 🐛 Arreglos

- Prueba de CPU: al empezar ya no sale una especie de «8» junto al eje de la curva. Eran las marcas del mínimo y del máximo, una encima de la otra
- Actualizar sustituye solo el AppImage de Silux, y el archivo de verdad si lo abres con un enlace. Desde la terminal de otro programa que también fuera un AppImage, un Silux abierto desde el código podía sustituir a ese programa
- Terminal: en «Missing data, and why», cada dato que falta sale con su nombre («Core power», «Memory traffic»…), y los textos largos ya no se cortan a mitad de palabra
- Gráficos: si la consulta a OpenGL, Vulkan y OpenCL no termina (se cuelga o se cierra), lo dice así, y no que el equipo no tiene bibliotecas gráficas. Cómo acabó va en el informe
- CPU, en los Intel con núcleos LP-E (Core Ultra 200H): ya no dice que el kernel los limita cuando no es así. Su máximo de silicio no sale si el procesador da la misma cifra a dos tipos de núcleo
- CPU, en los Intel sin Hyper-Threading y con núcleos favoritos: la estrella nombra las CPU («CPU 5 y CPU 7»), como el resto de la página, y no un número interno del kernel
- CPU y Cachés: si el kernel dice que una caché L1 o L2 la comparten núcleos de tipos distintos, que no puede ser, no se dice entre cuántos hilos se comparte
- Almacenamiento: lo escrito y lo leído en total de un disco SATA solo salen si se sabe en qué unidad los cuenta o se pueden comprobar con lo que tiene guardado. Un SSD sin marca y sin montar decía 2,4 MB escritos en 8561 horas, y un Crucial MX500 daba como leído otro contador
- Almacenamiento: en un disco de platos, el atributo 192 se llama por lo que cuenta ahí, cabezales retirados al apagarse, y no apagados sin cerrar bien
- Almacenamiento: un disco USB cuyo puente reparte el nombre entre fabricante y modelo sale con su nombre entero («EMTEC X150 240GB»), sin inventar un fabricante
- Sensores: ya no propone cargar el driver de un chip Super I/O cuando los ventiladores del equipo ya los lee el firmware del fabricante (Framework, Dell, HP, ThinkPad, System76)
- Sensores: los de System76 salen con el nombre del equipo, y los de WMI de Dell como «Sensores WMI de Dell», no con el nombre de su driver
- Informe: en un equipo en el que Silux no encuentra pkexec, la línea «Permisos» ya no dice que ningún dato los necesita, sino cuántos faltan
- Almacenamiento: la vida restante de un SSD SATA solo sale si las dos partes de su contador de desgaste cuadran con lo que dice la base de datos de smartmontools. Un Crucial BX500 podía dar como vida restante lo que ya había gastado
- Terminal: un SSD que no da su vida restante dice por qué, como la ventana
- Placa base: un SKU de relleno de fábrica («System SKUNumber») ya no sale como si fuera el del equipo
- Sistema: una vulnerabilidad de la que el kernel no sabe si afecta ya no sale en la lista de las que afectan al procesador. Se sigue contando aparte, y lo que dice el kernel va en su tooltip
- Memoria: con la memoria soldada (la LPDDR de muchos portátiles, consolas y mini PC) ya no propone cargar el driver del chip SPD, que esa memoria no lleva, ni pide permisos para ello. Dice de dónde lo sabe: de la BIOS o de la gráfica integrada
- Memoria: los módulos CAMM, LPCAMM2, CUDIMM y CSODIMM se reconocen como módulos, aunque su memoria sea LPDDR
- Memoria: dentro de un contenedor (Docker, Podman, LXC, systemd-nspawn) dice que el chip SPD no se puede leer desde ahí, en vez de proponer su driver
- Memoria: ya no dice «Soldada» de un módulo solo porque la BIOS no llama «DIMM» a su ranura

## 2026.12.17 «Thompson» (2026-12-17)

### 🚀 Destacado

- Historial de las gráficas: Inicio, CPU, Gráficos, Almacenamiento y Red guardan lo que enseñan, y puedes mirar atrás hasta un año (Sensores, todavía no). Un clic abre la gráfica en grande, de 15 minutos a 7 días, y te mueves arrastrando y con la rueda. Nunca ocupa más de 64 MiB (128 con muchas series), y en Ajustes se puede acortar, borrar o apagar
- Silux en la terminal y en servidores: la vista enseña todo el hardware, `--watch` funciona como `htop`, `--send` manda el informe sin abrir la ventana, y como root lee lo que antes pedía permisos

### ✨ Mejoras

- Terminal: ahora siempre en inglés, y las opciones en español (`--informe`, `--captura`…) ya no valen. El informe sigue en el idioma de Ajustes
- La ventana ya no se abre como root: ábrela con tu usuario. Como root, Silux va en la terminal
- Prueba de disco: cada prueba tiene un nombre que se entiende («Aleatorio, mucha carga»), con su código debajo y una explicación al pasar el ratón
- Prueba de disco: al compararla con la anterior, tiene en cuenta lo que varía en tu equipo, y lo que entra en lo normal sale en gris
- Prueba de disco: avisa cuando el límite pudo ser el procesador y no el disco
- Prueba de disco: la cola se prepara como en fio, así que la primera prueba después de actualizar no se compara con las anteriores
- Prueba de memoria: las muestras de latencia que interrumpe el sistema se repiten, y las cifras salen más estables
- CPU: «Ver todas (N)», junto a las instrucciones, enseña todas las del procesador (antes estaba en Ajustes)
- Silux gasta menos mientras está abierto: deja de releer lo que no cambia
- Prueba de estabilidad: una prueba de horas ya no gasta más memoria cuanto más dura
- Terminal: `--only` para ver solo algunas secciones, y `--get` para sacar un dato en scripts
- Terminal: una sola ayuda (`--help`), más clara, que funciona aunque falten las librerías gráficas
- Terminal: `--anonymous` tapa el nombre del equipo, las direcciones y los números de serie
- Terminal: las opciones que no van juntas dan un error que dice por qué, y con `NO_COLOR` la salida va sin colores
- Terminal: `--cpu-test` ya no pide `render`, y sus opciones pasan a ser `--threads` y `--duration`
- Proxmox: sus interfaces de red (`vmbr0`, `tap100i0`…) salen con su nombre en el informe

### 🐛 Arreglos

- Pruebas de memoria y disco: si falla uno de sus hilos, lo dicen, en vez de dar una cifra más baja
- El anexo del informe ya no lleva la dirección Bluetooth de un mando de PlayStation conectado
- Gráficos, en NVIDIA: la tabla de códecs ya no dice que la tarjeta no codifica (codifica con NVENC, y una nota lo explica)
- Gráficos, en NVIDIA: si el driver no da su versión, la tarjeta se sigue leyendo, y el ventilador dice sus revoluciones cuando el driver las da
- Memoria: el aviso de velocidad ya no confunde dos módulos iguales con uno más lento cuando solo se puede leer uno
- Memoria: dos módulos DDR3L iguales ya no salen como «DDR3 · DDR3L»
- Gráficos: un monitor que no dice su año de fabricación ya no sale como «fabricado en 2245»
- Almacenamiento: una carpeta montada con «#» o «\» en el nombre ya no sale con códigos raros
- Gráficos, como root y sin escritorio: leer la resolución de las pantallas ya no hace que el kernel vuelva a leer el monitor

## 2026.12.15 (2026-12-15)

### ✨ Mejoras

- «Copiar como texto», en la barra de estado: la página que se ve, como la escribe el informe y siempre anónima, para pegarla en un foro o en un chat
- En Dispositivos → Sonido, el HDMI de cada gráfica dice cuál es («HDMI · Radeon 780M») y dónde está, en la gráfica o en el procesador: con dos gráficas, las filas ya no salen iguales
- Si se mezclan opciones de la ventana y de la terminal (`--screenshot` con `--json`), Silux dice cuáles no van juntas y no empieza nada
- `--watch` se redibuja en su sitio, en una pantalla aparte, como `htop`, y al salir (Ctrl+C) deja la terminal como estaba. Si va a un archivo o a otro programa, añade cada vuelta debajo, con su hora

### 🐛 Arreglos

- La vida de un SSD SATA sale del atributo que su familia usa para ella, según la base de datos de smartmontools (la del sistema si es más nueva que la de Silux, y dice cuál). Un WD Blue salía con la vida entera después de años de escritura. Un modelo que esa base de datos no conoce sale sin «Vida restante», y dice por qué
- Silux ya no despierta los códecs de sonido para saber su nombre: lo lee de sysfs. En un portátil híbrido, leerlo despertaba también la gráfica dedicada
- Sensores, en una APU de AMD: el contador del procesador (RAPL) dice dónde está la otra cuenta, el PPT, y la nota de `k10temp` dice que es un kernel más nuevo el que lo traería
- Una salida que el kernel da por conectada sin datos del monitor (un conversor a VGA de la placa, un adaptador, un KVM) dice «sin datos del monitor (EDID)», y al pasar el ratón explica por qué tiene resolución
- «Ver el anexo» ajusta las frases largas a la ventana
- CPU avisa cuando el sistema (TLP, cpupower, un perfil de energía) tiene un procesador sin turbo por debajo de su base, como ya hacía con los que tienen turbo
- Una tarjeta de red sin cable ya no sale con una velocidad de enlace
- El fabricante de un módulo de memoria que la BIOS da en ceros ya no sale como si fuera un nombre
- El anexo del informe ya no deja fuera archivos llenos de números en hexadecimal por parecerse a un número de serie: uno hecho solo de cifras se encontraba dentro de cualquier número largo
- Sin pantalla (un servidor, una sesión por ssh), Silux funciona en la terminal en vez de fallar, salvo que se pida algo de la ventana, como una captura. Y si la ventana no se puede abrir, explica qué falta y cómo usar la terminal, en vez de soltar una traza de error
- Acerca de y la ventana de «Enviar» hablan en primera persona, como el README: el informe me llega a mí
- Cerrar la vista previa del informe justo cuando empieza a preparar el anexo ya no puede cerrar Silux de golpe
- En la terminal, «Máxima (silicio)» da el dato de AMD, como la ventana; el driver, el gobernador y la preferencia de energía salen cada uno con su nombre; y con `--sensors` los ventiladores ya no llevan decimal
- Seguridad: abrir Silux desde una carpeta con archivos de Python o bibliotecas (Descargas, por ejemplo) ya no puede hacer que los cargue en vez de los suyos

## 2026.12.14 (2026-12-14)

### 🐛 Arreglos

- En un AMD con gráfica integrada, Sensores dice de dónde sale cada «Paquete»: «Paquete (RAPL)» el del procesador y «Paquete (PPT)» el de la gráfica, que son dos cuentas distintas; y el PPT ya no dice que cuenta el encapsulado entero, que no es así en todas
- Cuando la temperatura del procesador sale de una zona ACPI del firmware y no de su propio sensor, la cifra lo dice al pasar el ratón; y CPU dice lo que dice el kernel que corre: que aún no conoce el procesador, o que tiene k10temp y falta cargarlo
- La prueba del procesador con el turbo apagado ya no promete una cifra más baja que la de serie: con la frecuencia fijada a mano en la BIOS puede salir más alta. Dice que no es comparable
- Con amd-pstate en modo pasivo y el gobernador performance o powersave, un hilo en reposo ya no sale a la frecuencia que se le pidió, que no es una medida: sale «en reposo»
- En un Intel, los 80 °C (o los que sean) de `coretemp` ya no se llaman «máximo»: son el punto en que el firmware pide todos los ventiladores. La prueba del procesador compara con su temperatura crítica y no marca la cifra con ⚠ por pasar de ellos, e Inicio mide lo que le queda hasta la crítica
- Un pendrive o una tarjeta en un lector USB ya no pide permisos para una temperatura y un diagnóstico que no tiene
- En un AMD con dos tipos de núcleo, la frecuencia máxima de la ficha de AMD sale solo en los más rápidos; los otros dicen la suya
- Placa base pone el audio HDMI de la gráfica integrada «en el procesador» también cuando no comparte dispositivo con ella (Haswell, Broadwell)
- Un aparato USB que da por nombre su código de idioma («Љ») sale con el nombre de `usb.ids`
- Sin Vulkan para ninguna gráfica, Gráficos lo dice, como dice lo de OpenCL
- Los mensajes del kernel con caracteres de control los escriben como código («\x7fELF») en vez de pintar una caja
- En Inicio, la tarjeta de Placa base de un equipo sin chipset comercial ya no se titula «UEFI (64 bits)»: dice qué es el equipo («Portátil»)
- Memoria dice en una sola frase lo que no declara el SPD de varios módulos
- La temperatura de un disco SATA se llama «Del disco», como la de un NVMe
- El informe y el anexo de un equipo que se llama como su distribución («archlinux») ya no reescriben el `os-release` ni el `/proc/version` de esa distribución

---

## 2026.12.13 (2026-12-13)

### ✨ Mejoras

- En un AMD sin las cifras CPPC del firmware, CPU enseña la frecuencia máxima de su ficha («· según AMD») en vez de decir que el procesador no la publica

### 🐛 Arreglos

- Con acpi-cpufreq y el turbo encendido, CPU ya no toma por máxima del kernel el límite de la BIOS, que no frena el turbo: un portátil con los núcleos por encima decía «Máxima (kernel): 3.00 GHz»
- Sin ninguna partición montada (un sistema en vivo desde un USB), Inicio ya no dice «0 B libres» ni Almacenamiento «0 particiones montadas»: los dos dicen que no hay ninguna montada

---

## 2026.12.12 (2026-12-12)

### ✨ Mejoras

- «Ver el anexo», en la vista previa del informe, enseña entero lo que va al final del archivo y del envío
- La base del procesador dice de dónde sale cuando la da el firmware: «· según el firmware (CPPC)»
- En una Steam Deck, slowPPT y fastPPT dicen qué miden al pasar el ratón
- Al pasar el ratón por el controlador embebido (EC) de un Chromebook o de una Steam Deck, Sensores dice qué es y qué publica

### 🐛 Arreglos

- En una máquina virtual, CPU ya no enseña «Frecuencia: —» ni «Temperatura: —», ni Gráficos «BIOS de video: —»: lo que el hipervisor no da se dice al pie
- En una máquina virtual, Memoria ya no pide permisos para leer unos módulos que no tiene
- Una tarjeta de red virtio enseña su modelo y su ranura PCI
- Un disco virtio dice su conexión («virtio-scsi», «virtio-blk»)
- Sensores ya no nombra un aparato por su driver: una fuente Corsair sale por su modelo, y el EC de un Chromebook o de una Steam Deck como tal, con las etiquetas de la Steam Deck en palabras
- Las controladoras Commander PRO de Corsair dicen el tipo de cada ventilador («Ventilador 5 · 4 pines») y qué mide cada voltaje («SATA 12 V»), y ya no dicen que el driver no lo sabe
- Sensores llama a la memoria del sistema que usa una gráfica (GTT) como Gráficos: decía «memoria prestada al sistema», al revés
- La memoria LPDDR5 de una gráfica integrada ya no enseña unos «Gbps efectivos» que no tienen fuente
- Un fabricante que solo repite lo ya dicho ya no sale dos veces: «Ensamblada por» igual que el fabricante, o un adaptador con su nombre repetido
- El nombre de una cámara ya no se corta en sus primeros dos puntos, y la que no escribe el suyo sale con el de `usb.ids` («Webcam C310»)
- La tarjeta de sonido de un aparato USB que no escribe su nombre, como el micrófono de una webcam, sale con el de `usb.ids`, como en la lista USB
- Cuando una prueba o la búsqueda de versiones falla, lo que escribió va al informe en una línea y sin la carpeta de usuario, el nombre del equipo ni dónde está montado un pendrive
- El anexo del informe ya no deja fuera archivos de PCI ni de red que no identifican a nadie: unas cifras de la dirección IPv6 coincidían con direcciones del hardware
- El informe que se guarda o se envía es el de ese momento: ya no le falta el consumo que llegó con los permisos después de abrirlo
- «Enviar» no sigue redirecciones, y una espera rara del servidor ya no rompe el botón de reintentar
- Placa base llama «Puente del host» a lo que llamaba «Controlador de memoria»: «Root Complex» no es un controlador de memoria
- CPU ya no dice «Turbo: activado» cuando el turbo está apagado en cada núcleo aunque el interruptor general diga que no; con acpi-cpufreq, el techo del kernel sale cuando se sabe, en vez de «no se sabe hasta dónde sube»
- En SteamOS y los demás sistemas con `/usr` de solo lectura ya no se ofrece instalar el ayudante, que no se puede: se dice, y los permisos se dan cada vez. Antes salía un error en inglés y en bruto
- Instalar el ayudante ya no deja nada a medias si falla, y lo que dejaron las versiones de antes (un ayudante sin su regla de polkit, en Silverblue) se puede quitar desde Ajustes

## 2026.12.11 (2026-12-11)

### ✨ Mejoras

- La comparación de la prueba de procesador va en una línea por procesador, y los que salen de un portátil lo dicen tras el nombre, también en el informe
- Si la comparación tiene tu procesador, sale una sola fila, la tuya, resaltada; la cifra de la tabla y de cuántas pruebas sale, al pasar el ratón y en el informe
- Las gráficas de las fichas de CPU, Gráficos, Almacenamiento y Red se deslizan sin saltos: enseñan un tramo más corto
- Un módem 4G de portátil sale como «Banda ancha móvil», con la ranura y el driver de su tarjeta
- Las sondas de un ThinkPad que marcan 0 °C toda la sesión van plegadas a «Valores fijos del firmware», como las zonas ACPI que no miden
- Al enviar un informe sin permisos, «Añadir y enviar» se ve como el botón principal

### 🐛 Arreglos

- El anexo del informe guarda la zona horaria en UTC: llevaba la del equipo
- Arrancando desde ZFS, el informe tapa en la línea de arranque el nombre del pool, el del dataset y el identificador del equipo
- En el informe, un adaptador de red con la dirección en su nombre (`wlx…`) lleva la misma dirección de ejemplo en el nombre y en su dirección física
- Batería ya no enseña una potencia que la batería no puede mover, como la de un netbook que decía llenarse en minutos: se descarta y se explica al pasar el ratón
- Un equipo cuyo firmware da un código de pieza como versión sale por su marca y modelo («Sony VAIO»), no con ese código
- Las placas ASUS con ATK0110 dan sus sensores bajo el nombre de la placa y ya no piden el driver del Super I/O, que leería el mismo chip
- Una placa ASUS con `asus-ec-sensors` ya no se da por servida: avisa de que el driver del Super I/O daría los ventiladores del procesador y de la caja
- Un voltaje del procesador que da la placa ya no sale junto a un aviso de que falta; en los AMD antiguos, el aviso dice que esta versión aún no lo lee, no que pida permisos
- Un procesador sin turbo ya no dice que esconde su frecuencia máxima de fábrica
- Con el controlador de memoria en el chipset (Core 2 y anteriores), el aviso del tráfico de memoria lo dice, en vez de culpar al procesador
- «Chassis Manufacture», el relleno de AMI, ya no sale como fabricante del chasis
- Una gráfica que va con menos líneas de las que admiten ella y su ranura (× 4 en una × 16) lo dice en su cabecera, en Inicio y en Gráficos; el máximo, al pasar el ratón
- El voltaje de la red que mide una fuente Corsair (230 V) ya no sale como «—» en Sensores
- Los sensores de una fuente Corsair salen con su nombre («Voltaje de entrada», «Salida +12 V», «Potencia total»…) y no con las abreviaturas del driver, y sus voltajes con los decimales que tienen sentido (230 V, 12.11 V)
- Varias controladoras Corsair con el mismo driver (dos Commander PRO) salen en Sensores cada una con su nombre, y no juntas con las etiquetas numeradas
- Los sensores de un aparato USB que no es de la placa (una controladora o una fuente Corsair) se reconocen ahora por el puerto donde está enchufado: quien tenga fijado alguno tendrá que volver a fijarlo
- Un monitor sin EDID enseña la frecuencia de refresco a la que va
- El aviso de nouveau ya no promete la memoria de la tarjeta, que no llega en las anteriores a Kepler
- Dispositivos da el fabricante de un aparato USB aunque `usb.ids` no tenga su producto
- Un módulo DDR5 ya no cuenta como sensor alto al pasar de 55 °C, el aviso con el que arranca: cuenta su temperatura crítica
- La prueba de procesador ya no aborta al cerrarse cuando acaba: su resultado era bueno, pero en los sistemas que recogen los fallos, como Fedora, cada prueba dejaba un aviso de fallo y su volcado en el disco

## 2026.12.9 (2026-12-09)

### 🚀 Destacado

- **Compara tu prueba de procesador** con la de otros procesadores, sacados de los informes que llegan; también en el informe
- **Los sensores de las placas Gigabyte, con sus nombres** («VRM MOS», «SYS_FAN1») con el driver `it87` de Frank Crawford; con un `it87` de antes de septiembre, por el nombre de la placa cuando su tabla es una sola
- **«Enviar» sin permisos pregunta antes** si añadirlos: «Añadir y enviar» pide la contraseña y lo envía con todo, «Enviar sin ellos» lo envía como está; el informe dice en su cabecera si lleva permisos

### ✨ Mejoras

- «Invítame a un café» en la barra lateral, que abre el Ko-fi del autor en el navegador, y los donadores que quieran salir con su nombre, en Ajustes → Acerca de
- Los Ryzen AI 300 nombran sus núcleos como AMD, «4 Zen 5 + 8 Zen 5c», y no «de rendimiento» y «de eficiencia» (experimental)
- Sensores avisa, al pasar el ratón, de una temperatura que lleva un minuto sin cambiar mientras otra del mismo dispositivo se mueve: algunas sondas dan una cifra fija
- Gráficos empieza por la tarjeta que dibuja la pantalla, la misma que resume Inicio
- Memoria dice en su cabecera cuánto reserva el firmware para la Radeon integrada («3 GiB para la gráfica integrada»)
- La memoria LPDDR dice la anchura de sus canales («8 canales de 16 bits»), y una LPDDR4 a 0,6 V sale como LPDDR4X, marcada como deducida y con la norma de JEDEC al pasar el ratón
- En una APU de AMD, el «Paquete» de la gráfica explica al pasar el ratón que es el PPT del encapsulado entero y por qué no coincide con el del procesador
- Sin driver de frecuencia, el turbo sale «activado (deducido)» cuando un hilo pasa de la base que da AMD, y dice de qué se deduce
- «Máxima (silicio)» de un procesador de AMD da el turbo de su ficha; la cifra que calcula el kernel, un 1 o 2 % más alta, al pasar el ratón
- Una Radeon que pci.ids nombra con varios modelos («RX 6600/6600 XT/6600M») sale con el suyo, por su revisión, de la tabla de libdrm

### 🐛 Arreglos

- Dispositivos nombra por su marca a los fabricantes que `usb.ids` escribe con su nombre anterior, como «Microchip Technology» y no «Microchip Technology, Inc. (formerly SMSC)»
- La gráfica de los Celeron y Pentium Braswell sale con su nombre, «HD Graphics 400» o «405», y no «HD Graphics XXX»
- El modelo de cada disco sale entero en la lista de unidades y en el informe: uno largo salía cortado y parecía otro
- Un eMMC ya no cuenta sus dos zonas de arranque como dos unidades más
- El adaptador de un disco por USB sale con el fabricante de la caja, y no con el del disco que muchas cajas repiten; si no se sabe, no sale
- Un adaptador DisplayLink ya no sale como una o varias gráficas más: sus salidas, en una línea bajo la gráfica que dibuja
- En los procesadores híbridos de Intel, Sensores numera los núcleos P y E desde 0, primero los P y después los E, y no por el número interno del kernel
- Una raíz o un `/home` cifrados con LUKS, o en LVM, cuentan en su partición: antes salían como espacio sin montar
- Sensores nombra el procesador como el resto de la ventana, sin «w/ Radeon … Graphics» detrás
- Un portátil cuyo firmware no da su nombre ya no sale como «placa suelta»
- Los núcleos LP-E de Meteor Lake, Arrow Lake-U y Lunar Lake salen como LP-E, por sus cachés, y no como E; si el kernel dice otra cosa, no se afirma (experimental)
- Con permisos, si el consumo del procesador no llega, se dice por qué en vez de un guion sin más
- Un hilo parado sale «en reposo» con `amd-pstate-epp` e `intel_pstate`: la cifra que daba era un relleno del kernel, no su frecuencia, y bajaba la media y el mínimo de Sensores; lo que trabajó en el último intervalo, al pasar el ratón
- En las Radeon RX 5000 y 6000, el reloj medio de la memoria sale en la misma escala que el actual, y no a la mitad
- Un eMMC o una tarjeta SD ya no pide permisos para un diagnóstico que no tiene: Almacenamiento dice que no guarda SMART
- En inglés, un procesador soldado a la placa sale «BGA (soldered)» y no en español
- Los volúmenes de ZFS ya no cuentan como dos discos más
- Los puentes de Docker y de las máquinas virtuales ya no dicen ir a 10 Gb/s: un puente solo lleva velocidad si tiene detrás una tarjeta de verdad
- Un intercambio cifrado cuenta como intercambio en su partición, y no como espacio sin montar
- Un servicio con fallos que se repite sale una vez, con cuántas veces
- La nota de por qué una Radeon dedicada no tiene TFLOPS ya no dice que su escalón más alto queda por debajo del turbo de AMD: en las RX 6000 queda por encima
- Una gráfica dormida en un sobremesa o un todo en uno ya no habla de portátiles ni de batería
- Un lápiz USB de SanDisk sale con su marca y no como «USB»
- Si el portátil solo dice dónde deja de cargar, Batería ya no enseña «Empieza a cargar por debajo de: —»
- El informe ya no lleva el nombre de la interfaz de ZeroTier, que sale del de su red; dos volúmenes cifrados ya no salen en él con el mismo nombre, y con una gráfica dormida vuelve a llevar lo que dicen systemd y el diario del kernel
- El ancho de banda teórico de la memoria LPDDR ya no sale cuatro veces más alto: cada canal cuenta con su anchura
- Sin driver de frecuencia ni dato, CPU ya no enseña «Máxima (silicio): —»
- Una versión de BIOS muy larga ya no saca Inicio por la derecha con la letra más grande
- Los escalones de reloj de una gráfica se marcan una sola vez aunque la tabla del driver repita la cifra
- En inglés, el reposo de una gráfica integrada sale «at rest» y ya no «asleep», que es la palabra de una tarjeta apagada
- Lo que aconseja vigilar un disco depende de por qué se vigila: con la vida baja, que hagas copia, y no «si la cifra sube»
- Placa base explica que el nombre de cada ranura sale con permisos solo si el firmware lo da
- Una gráfica sin driver ya no dice que no tiene salidas de video, que no publica su uso ni que Vulkan no la acepta: «Falta un driver» ya dice por qué no se lee nada
- Las particiones de un pool de ZFS ya no cuentan como espacio sin montar: salen aparte, «En un pool ZFS»
- El ventilador que describe el firmware sale en su propio grupo, «Ventilador del firmware (ACPI)», y no como «acpi_fan»
- El anexo del informe ya no pierde archivos (los SPD, la zona horaria) por llevar por casualidad los bytes del número de serie de un monitor: esos bytes solo se buscan dentro de un EDID, y fuera, el número
- En NixOS, el informe ya no lleva el nombre del equipo, que iba en la línea de arranque del kernel, y su anexo se puede convertir en volcado
- Tu prueba de procesador sale una vez en la comparación, aunque la tabla ya la traiga de tu informe
- El procesador se llama igual en todas las páginas, en el informe y en la comparación: sin «11th Gen» delante, ni «with Radeon … Graphics» o «Eight-Core» detrás

### ⚠️ Problemas conocidos

- En las APU Phoenix y Hawk Point (Ryzen 7040 y 8040), el voltaje de la gráfica es el del raíl que comparte con los núcleos, aunque Gráficos y Sensores lo enseñan como suyo

## 2026.12.8.1 (2026-12-08)

### 🐛 Arreglos

- Con una NVIDIA y su driver, el informe vuelve a llevar los datos en crudo: el identificador de la tarjeta los dejaba fuera

## 2026.12.8 (2026-12-08)

### 🚀 Destacado

- **Enviar el informe desde Silux**: con un botón, sin abrir Discord ni guardar archivos; se envía el informe anónimo que ves antes
- **Temperaturas en Inicio**: arriba la pieza más cerca de su límite y cuánto le falta; debajo, discos, memoria, chipset y ventiladores
- **Núcleos de cada tipo** en los procesadores híbridos, en Inicio y CPU, como «14 núcleos (6 P + 8 E)»
- **Sensores ya no guarda lecturas falsas sueltas** en el mínimo, el máximo, la media ni la gráfica, como pasaba con algunas placas Gigabyte

### ✨ Mejoras

- El aviso de la barra lateral para mandar el informe dice para qué sirve y que es anónimo
- En una ventana estrecha, el selector de secciones va arriba, a todo lo ancho
- Los núcleos LP-E de los Arrow Lake H salen como tales (experimental)
- CPU marca la 3D V-Cache leyéndola de la caché, también en los EPYC sin «X3D»
- En Monitores, «Refresco» dice a cuánto va cada monitor; lo que admite sale al pasar el ratón
- Los monitores y las salidas de video se ponen al día con Silux abierto, al enchufar, quitar o cambiar de modo
- Sensores agrupa en «Valores fijos del firmware» todas las zonas ACPI que no miden nada
- La máxima del kernel en CPU tiene en cuenta el tope del sistema (TLP, cpupower) y avisa de él
- En una máquina virtual con virtio-gpu, la gráfica sale como emulada y con su driver
- Con radeon, Gráficos enseña el reloj de la gráfica; con nouveau, su voltaje
- La interfaz dice «voltaje» en todas partes, también en Sensores, Batería y los USB-C
- Los SSD de Hikvision salen con su fabricante
- Gráficos dice cuándo la Mesa del sistema viene sin H.264 ni HEVC, como en Fedora y openSUSE, y en Fedora qué paquete los añade
- La prueba de procesador dice cuánto usaron otros programas, y solo entra en la comparación si se hizo en reposo; si no, dice por qué y qué hacer

### 🐛 Arreglos

- La Bienvenida ya no se encoge a una tira vacía al cambiar el acento, el tema o el tamaño de letra
- Sistema ya no cuenta como errores del kernel cada línea de la traza de un aviso, como los de NVIDIA
- Las gráficas ya no dejan un fallo de Silux en el informe cuando una se quita entre dos lecturas
- Un voltaje de la placa ya no avisa por una lectura rara: solo con nombre y si sigue fuera varias muestras
- Una lectura que ninguna pieza de la placa puede dar, como −128 o 127 °C o un ventilador a −1 RPM, ya no cuenta en Sensores ni en Inicio
- Un equipo de marca con la placa de otro fabricante, como un todo en uno de HP, sale con su modelo y no como una placa suelta
- Memoria ya no dice «0 módulos» cuando el firmware deja vacías todas las ranuras de un equipo con memoria: dice que no lo sabe
- Inicio pasa a dos columnas cuando en tres no cabe un titular en una línea
- El informe ya no repite el valor de ahora como mínimo, máximo y media en Sensores
- El informe hecho nada más abrir Silux ya no dice «Calculando…»
- El informe corto ya no dice «no» del arranque seguro y del TPM cuando no se pudieron leer
- En las APU de AMD desde Renoir, la gráfica enseña su propia temperatura y no «la de la CPU»
- Los AMD anteriores a Zen y las gráficas con radeon ya no tienen límites de temperatura que no declara la pieza
- La potencia de un Intel ya no se pone en rojo al llegar a su límite de turbo
- En Gráficos, «Bus de memoria» pasa a «Controlador de memoria», sin unos GB/s que no se medían
- Los USB-C ya no enseñan como medida el voltaje y la corriente de su contrato de carga
- Las gráficas integradas con radeon ya no salen como tarjetas aparte
- Una gráfica integrada ya no dice «Ensamblada por» con el fabricante del equipo o de la placa
- El reloj de la memoria de una Radeon con GDDR6 es la misma cifra en Gráficos, Sensores, sus escalones y OverDrive
- Las unidades de cómputo de la fila de OpenCL dicen que son las de OpenCL, que no cuenta como la ficha
- Un sonido de la placa sin códec sale como tal en Dispositivos, y no con un nombre de ALSA como si sonara
- En las Radeon RX 7000, el «Voltaje de memoria» se llama por lo que es; en las RX 5000 y 6000 ya no sale
- Con una máquina virtual en marcha, el uso de la CPU ya no se cuenta dos veces
- En un AMD con la base cambiada en la BIOS, tampoco sale la mínima calculada sobre ella
- En las APU Strix Point, el voltaje de la gráfica ya no sale «en reposo» con ella trabajando
- El consumo de una gráfica ya no pide permisos cuando con ellos tampoco saldría, como en las del chipset de los Core 2

> Los núcleos LP-E de los Arrow Lake H necesitan un kernel 6.13 o más nuevo.

## 2026.12.7 (2026-12-07)

### ✨ Mejoras

- Lo que borra algo (restablecer, quitar el ayudante, borrar el historial) pregunta antes, con un diálogo de Silux cuyos botones dicen lo que hacen
- Si buscar actualizaciones falla, dice por qué: sin red, sin DNS, tiempo agotado, conexión segura o el límite de GitHub, con la hora a la que se abre
- El informe dice qué pasó en la última búsqueda de actualizaciones
- La bienvenida ya no bloquea Silux: la ventana se puede usar con ella abierta

### 🐛 Arreglos

- Buscar actualizaciones ya no falla a quien comparte su IP con muchos otros usuarios, como pasa con muchas operadoras de fibra y móvil (CGNAT)
- La bienvenida, los avisos de Ajustes y la vista previa del informe ya no se dejan encoger hasta quedar en una tira vacía, como pasaba en sway
- El informe anónimo tapa el número de serie que algunos Lenovo meten en la revisión de la placa
- Con systemd-boot, el identificador del equipo (machine-id) ya no sale en Sistema → Arranque ni en el informe, tampoco en el anónimo
- Placa base ya no dice que la virtualización está «en uso por KVM» en todos los equipos: dice que el módulo KVM está cargado, que es lo que de verdad se sabe
- Un adaptador Bluetooth USB que no dice su nombre sale con el de la lista de USB, y no como «Adaptador»
- En inglés, Acerca de ya no tiene una «y» en español
- El informe ya no repite la versión de la distribución en su primera línea
- Algunas placas Gigabyte salen con su modelo y no con un código de fábrica como «-CF-WCP-IDO»
- Los límites de potencia de un Intel salen aunque una de sus dos copias esté a 0 W, como en algunos Arrow Lake de sobremesa
- Un dispositivo USB que dice «Generic» como fabricante sale con el de la lista de USB, como los concentradores y lectores de tarjetas de Realtek
- Un TPM 1.x ya no sale como «TPM 1.0», una versión que no existe: dice la suya si el chip la publica
- La pestaña de la prueba de CPU ya no tiembla ni puede cerrar Silux con algunos tamaños de ventana, como los que dan los gestores de ventanas en mosaico
- Con permisos, el aviso de drivetemp ya no dice que falta la temperatura de los discos SATA cuando ya se ve; ahora dice que con él la tendrías también sin permisos
- El informe trae las cifras del último resultado de la prueba de CPU (puntos, comparación, lo que sostuvo, temperatura y reloj) también cuando la prueba no fue la Estándar

## 2026.12.6.1 (2026-12-05)

### ✨ Mejoras

- Tras actualizar, un aviso claro con el icono de Silux y los botones «Reiniciar ahora» y «Más tarde»
- En Accesos directos, si el menú abre otra AppImage se dice cuál, y los textos hablan de AppImage en vez de «copia»
- La imagen de la prueba de CPU sale del grano una sola vez, al empezar, y se queda limpia hasta el final
- En «Todos y uno», la imagen dice «Ahora con un hilo» mientras se vuelve a dibujar
- El ayudante de permisos solo puede leer los registros del procesador que Silux usa
- Un disco que va por USB 2 o más lento lo dice en su ficha, con lo que podría acelerarlo
- Las pruebas de memoria y de disco explican con un «?» qué mide cada cifra

### 🐛 Arreglos

- Los botones de los diálogos de Qt salen en el idioma de la interfaz, no en inglés
- Un aparato USB que escribe un código en vez de su fabricante enseña ahora el fabricante de verdad
- En las gráficas de Inicio, el punto del final va pegado a la punta de la línea mientras se desliza
- Los montajes de snap ya no salen como /media/unidadN en el informe ni en las capturas anónimas

### ⚠️ Problemas conocidos

- Si diste permisos para siempre, Silux te pedirá poner al día el ayudante una vez, con tu contraseña

## 2026.12.6 (2026-12-05)

### 🚀 Destacado

- **Prueba de CPU renovada**: explica cada prueba, marca los núcleos preferidos y enseña las curvas de tu última prueba
- **Sensores renovado**: tabla más clara, columnas separadas y botón para esconder las curvas

### ✨ Mejoras

- El resultado de la prueba de CPU dice cuánto es de un Ryzen 7 5800X3D
- La imagen de la prueba de CPU sale del grano mientras se dibuja
- Las curvas de la prueba de CPU se leen al pasar el ratón, con su mínimo y su máximo marcados
- El reloj medio de los núcleos, en grande durante la prueba de CPU
- Se quita la prueba de CPU antigua; tus resultados siguen en la carpeta de datos
- Las gráficas de las tarjetas se leen pasando el ratón por toda la tarjeta
- Las gráficas de Inicio, más altas y con el pico marcado solo cuando destaca
- Al actualizar, Silux te enseña las novedades de las versiones que te saltaste
- Pulsando la versión de la barra lateral ves las novedades de las últimas versiones

### 🐛 Arreglos

- Una gráfica dedicada de AMD dormida ya no habla de NVIDIA
- Dispositivos dice «2 adaptadores Bluetooth» y no «2 adaptador»
- Donde falta un dato (temperatura de un disco, voltaje de la memoria, una batería sin lectura), se explica por qué en vez de dejar la casilla vacía

### ⚠️ Problemas conocidos

- La ventana de la contraseña al actualizar el ayudante muestra una orden de python3
- En algunas placas, el tiempo del firmware en el arranque sale de varios minutos
- Cerrar Silux justo al abrirlo puede cerrarlo de golpe si las bibliotecas gráficas tardan
- En btrfs, la prueba de disco sale algo por debajo de fio en escritura aleatoria y lectura secuencial
- Un mando 8BitDo Ultimate 2 sale como teclado
- En KDE, Dolphin puede no mostrar el icono de la AppImage

## 2026.12.5 (2026-12-04)

### 🐛 Arreglos

- La prueba de CPU no empezaba en la AppImage

## 2026.12.4 (2026-12-04)

### 🚀 Destacado

- **Prueba de CPU nueva** (experimental): render en Rust con todos los hilos y con uno, comprueba cada cuadro y avisa si baja el reloj
- **Menos memoria y procesador**: de 30 a 56 MB menos de RAM, y casi nada de procesador con la ventana minimizada

### ✨ Mejoras

- El informe incluye la última prueba de CPU
- Las gráficas se deslizan sin huecos
- Las gráficas de Inicio muestran la unidad al pasar el ratón
- Aviso de «Guardado» al cambiar un ajuste
- Cualquier texto se copia con el botón derecho
- 13 procesadores Ryzen 8000 nuevos en la tabla
- La AppImage pasa la comprobación del catálogo de AppImage

### 🐛 Arreglos

- Las gráficas ya no se vacían al cambiar de tema, densidad o letra
- Gráficas en °F
- Error en Almacenamiento al enchufar o quitar un pendrive
- Red al quitar un adaptador USB
- OpenGL y VA-API con Mesa reciente
- «Errores del kernel: ninguno» cuando no se podían leer
- Fabricante de memoria «JEDEC 0000»
- Datos de la placa quitados por error en el informe como root
- La cifra de «Refrescar cada» pegada al borde

### ⚠️ Problemas conocidos

- La ventana de la contraseña al actualizar el ayudante muestra una orden de python3
- En algunas placas, el tiempo del firmware en el arranque sale de varios minutos
- Cerrar Silux justo al abrirlo puede cerrarlo de golpe si las bibliotecas gráficas tardan
- En btrfs, la prueba de disco sale algo por debajo de fio en escritura aleatoria y lectura secuencial
- Un mando 8BitDo Ultimate 2 sale como teclado
- En KDE, Dolphin puede no mostrar el icono de la AppImage

> Medido en un Intel Core i5-10400 y un AMD Ryzen 7 5800X3D. La puntuación de la prueba de CPU toma el 5800X3D como 1000.

## 2026.12.1 (2026-12-01)

### Lo destacado

- Un Kingston A400 con controladora Phison ya no sale «Vigilar: le queda un 6 %» cuando le queda un 94 %
- El voltaje de los Ryzen con Zen 4 y Zen 5 sale bien: un 7800X3D daba 0,294 V en vez de 1,25 V

### Mejoras

- Los discos SATA enseñan su modelo y su firmware enteros, no cortados a 16 y 4 caracteres
- Cuando un disco da dos cifras de desgaste que no casan y no se sabe cuál vale, Almacenamiento lo dice en vez de elegir una
- Gráficos dice por qué no salen OpenGL, OpenCL o VA-API cuando no contestan, y «sin OpenCL» cuando no hay ninguno instalado
- Gráficos explica por qué una Radeon dedicada RDNA no tiene TFLOPS
- Gráficos enseña los valores de OverDrive que tiene puestos la tarjeta, en «Para expertos»
- La temperatura del chipset de las placas AMD de las series 600 y 800 sale en la placa base, como «Chipset»
- Sistema dice que el kernel queda marcado como fuera de especificación por el OverDrive de amdgpu
- Una salida conectada que no recibe imagen (una tele apagada) se dice así
- Memoria dice que el máximo de memoria que admite la placa es la cifra de la BIOS
- Memoria avisa de que el voltaje que da la BIOS puede no ser el real cuando la memoria va por encima del máximo oficial del procesador

### Arreglos

- Por qué se frena una Radeon: la tabla de motivos no era la del kernel, y un frenado por temperatura salía como «el driver no dice por qué»
- El consumo y el voltaje de la gráfica salen iguales en Gráficos y en Sensores: se leían dos veces y en reposo daban 15 W y 32 W
- El reloj medio de la memoria de una Radeon se llamaba «Memoria (efectiva)»: ahora es «Memoria (media)», que es lo que es
- El SPD de la memoria ya no culpa al firmware de la placa cuando no hay bus: dice lo que se sabe
- En un AMD, el tráfico del controlador de memoria ya no dice que solo lo publican los Intel
- Una tarjeta de sonido virtual (Loopback) ya no sale «en la placa» ni cuenta entre las tarjetas
- Una interfaz de red virtual (una VPN) ya no enseña una velocidad de enlace de 10 Gb/s
- Los discos Asgard enseñan su fabricante
- Con una Mesa más nueva que las bibliotecas del AppImage (la de git, por ejemplo), OpenGL y VA-API podían no salir en Gráficos: el driver cargaba las copias de dentro, y ahora carga las del sistema

### Problemas conocidos

- El arreglo de OpenGL y VA-API con una Mesa más nueva que la del AppImage aún no se ha confirmado en el equipo que lo reportó
- La ventana de la contraseña para actualizar el ayudante enseña una orden de python3 en vez de decir qué hace: esa orden es el instalador de Silux
- En algunas placas el tiempo del firmware en el arranque sale de varios minutos
- Cerrar Silux justo al abrirlo, en un equipo cuyas bibliotecas gráficas tardan en contestar, puede hacer que se cierre de golpe
- Los núcleos Zen 5 y Zen 5c por separado aún no se han visto en un equipo real: el volcado no traía esa hoja de CPUID
- En btrfs, la escritura aleatoria 4K con 32 peticiones sale un 12-15 % por debajo de fio
- En btrfs, la lectura secuencial con 8 peticiones por io_uring sale un 5 % por debajo de fio
- En procesadores con dos tipos de núcleo o dos CCD, la prueba de memoria mide solo uno
- El camino AVX-512 de la prueba de memoria funciona, pero aún no se ha comparado con otras herramientas
- Que una NVIDIA de portátil se quede dormida solo se ha probado en un modelo
- Un mando 8BitDo Ultimate 2 sale como teclado en Dispositivos
- En KDE, Dolphin puede no enseñar el icono del AppImage

## 2026.11.30 (2026-11-30)

### Lo destacado

- Los permisos permanentes vuelven a funcionar para quien instaló o actualizó el ayudante con la 2026.11.29

### Mejoras

- Si el ayudante de los permisos falla al arrancar, Silux enseña el motivo en Inicio, en «Qué pasa al dar permisos» y en Memoria, en vez de «se cerró sin responder»

### Arreglos

- Los permisos permanentes vuelven a funcionar: el ayudante instalado o actualizado con la 2026.11.29 se cerraba nada más arrancar. Silux lo detecta y pide reinstalarlo una vez, con la contraseña

### Problemas conocidos

- La ventana de la contraseña para actualizar el ayudante enseña una orden de python3 en vez de decir qué hace: esa orden es el instalador de Silux
- En algunas placas el tiempo del firmware en el arranque sale de varios minutos
- Cerrar Silux justo al abrirlo, en un equipo cuyas bibliotecas gráficas tardan en contestar, puede hacer que se cierre de golpe
- Los núcleos Zen 5 y Zen 5c por separado aún no se han visto en un equipo real: el volcado no traía esa hoja de CPUID
- En btrfs, la escritura aleatoria 4K con 32 peticiones sale un 12-15 % por debajo de fio
- En btrfs, la lectura secuencial con 8 peticiones por io_uring sale un 5 % por debajo de fio
- En procesadores con dos tipos de núcleo o dos CCD, la prueba de memoria mide solo uno
- El camino AVX-512 de la prueba de memoria funciona, pero aún no se ha comparado con otras herramientas
- Que una NVIDIA de portátil se quede dormida solo se ha probado en un modelo
- En KDE, Dolphin puede no enseñar el icono del AppImage

## 2026.11.29 (2026-11-29)

### Lo destacado

- El ayudante de los permisos permanentes es más seguro: se ejecuta con un Python que solo puede cambiar root y sin cargar nada de fuera
- Las Radeon anteriores a RDNA, las integradas de AMD y las Intel dicen su cálculo FP32 (TFLOPS), marcado como calculado; las NVIDIA, solo si su driver da el turbo oficial (o su reloj de aplicación), y las Radeon RDNA dedicadas dejan de darlo hasta que Silux tenga su turbo oficial
- La Radeon 890M: su telemetría, el consumo de la gráfica sola y sus núcleos Zen 5 y Zen 5c por separado
- Arreglos de tres informes: un portátil con un Ryzen AI 9 HX 370, un i7-6700K con dos gráficas y un Xeon E3-1270 V2

### Mejoras

- En una ventana baja, las filas de la barra lateral se juntan un poco en vez de que la lista de secciones se desplace
- La pregunta del informe en la barra lateral va en una línea, «¿Mandas tu informe?», con su × dentro
- La telemetría de la Radeon 890M y las demás integradas de Strix Point (versión 3.0) se lee, con el reloj del SoC
- La Radeon 890M dice su consumo, el de la gráfica sola, aparte del del procesador entero
- Los procesadores de AMD con dos tipos de núcleo (Zen 5 y Zen 5c) separan sus núcleos de rendimiento y de eficiencia, por lo que dice cada núcleo
- Al guardar o mandar el informe, el archivo se llama por el día y el procesador: `informe-silux-2026-11-28-ryzen-ai-9-hx-370.md`
- La memoria de una Radeon dice sus Gbps también en su máximo, y la terminal la escribe igual que la ventana
- Sin monitor conectado o sin bibliotecas gráficas, Gráficos lo dice en una frase en vez de en una fila con guiones
- La integrada de Intel pasada a una máquina virtual sale en Placa base con su nombre y «en el procesador»
- Las gráficas NVIDIA e Intel dicen su cálculo FP32 (TFLOPS), marcado como calculado, con su reloj y la fórmula al pasar el ratón; en NVIDIA, solo con el turbo que declara el fabricante o el reloj de aplicación del driver, como su ficha
- Las Radeon anteriores a RDNA (RX 400 y 500, Vega) y las integradas de AMD dicen sus TFLOPS y sus rellenos calculados, como las demás
- En Hyprland, sway y niri, Sistema dice la versión del escritorio
- El ayudante instalado para los permisos permanentes se ejecuta con un Python que solo puede cambiar root y sin cargar nada de fuera; el que ya estaba instalado pide reinstalarse una vez, con la contraseña

### Arreglos

- Mientras la barra lateral preguntaba por el informe, la lista de secciones se desplazaba en ventanas de menos de unos 830 px de alto
- Los límites de 3408 W y 4090 W que algunas placas ponen al quitarlos salen «sin límite (quitado en la BIOS)», y el consumo ya no da un porcentaje de ellos
- La temperatura de una integrada de AMD salía cortada, «compartida con la C…»: ahora dice «la de la CPU»
- Una RX 7600 decía que su driver no publica sus reguladores justo debajo de la temperatura de uno: ahora nombra solo los que faltan
- Una gráfica con una sola ficha, como una GeForce con nouveau, ya no la estira por toda la página
- Los nombres de las tarjetas de red Motorcomm y de los monitores Vestel, sin el punto final ni la razón social
- El nombre de una ranura de la placa, sin los puntos y coma del firmware
- Una batería que el firmware no nombra ya no sale como «standard» de «OEM»
- En Fedora y openSUSE, Sistema cuenta los paquetes (RPM) y dice la versión del escritorio, también la de KDE, XFCE y los demás
- El fabricante de un dispositivo USB, sin la razón social que escribe él mismo («MediaTek Inc.»)
- Las Radeon RDNA dedicadas ya no dan TFLOPS ni rellenos calculados con un reloj por debajo del turbo de AMD: salían hasta un 15 % por debajo de su ficha. Sus unidades siguen
- Los Xeon E3 v2 salen con su nombre en clave y su encapsulado (LGA 1155), en vez de pedir permisos para saberlo
- El anexo del informe podía llevar el nombre real de una interfaz de red con nombre propio (una VPN), que el resto del informe tapaba
- Un Intel sin el contador de tráfico de la memoria ya no lee «Solo lo publican los procesadores Intel»
- Cambiar el tema, la letra o el idioma con la prueba de procesador en marcha ya no la pierde: sigue, y su resultado se guarda
- Cerrar Silux con la ventana de la contraseña abierta ya no lo hace cerrarse de golpe

### Problemas conocidos

- En algunas placas el tiempo del firmware en el arranque sale de varios minutos
- Cerrar Silux justo al abrirlo, en un equipo cuyas bibliotecas gráficas tardan en contestar, puede hacer que se cierre de golpe
- Los núcleos Zen 5 y Zen 5c por separado aún no se han visto en un equipo real: el volcado no traía esa hoja de CPUID
- En btrfs, la escritura aleatoria 4K con 32 peticiones sale un 12-15 % por debajo de fio
- En btrfs, la lectura secuencial con 8 peticiones por io_uring sale un 5 % por debajo de fio
- En procesadores con dos tipos de núcleo o dos CCD, la prueba de memoria mide solo uno
- El camino AVX-512 de la prueba de memoria funciona, pero aún no se ha comparado con otras herramientas
- Que una NVIDIA de portátil se quede dormida solo se ha probado en un modelo
- En KDE, Dolphin puede no enseñar el icono del AppImage

## 2026.11.28 (2026-11-28)

### Lo destacado

- Silux pasa a rolling release: cada versión se llama por el día en que sale, y la última es la que hay que usar
- Silux avisa cuando hay una versión nueva: al abrirse pregunta a GitHub, sin mandar nada del equipo, y se puede apagar en Ajustes
- Color de acento en Ajustes: ámbar, azul, verde, frambuesa o morado, legibles en claro y en oscuro, y todo cambia a la vez
- «Enviar mi informe»: se guarda, se copia y se abre el Discord de UniversoLinux para pegarlo en #silux-app-chat; nada se envía solo
- Sistema dice cuántos paquetes hay, la versión del escritorio, los servicios que fallan y los errores del kernel desde el arranque
- La salud de cada disco de un vistazo en Almacenamiento, y un desplegable para elegir qué unidad enseñan sus fichas
- Dispositivos dice qué no tiene driver y, de lo que se conoce, qué instalar
- Todo crece con el tamaño de letra de Ajustes, y cambiar de tema o de letra tarda la mitad
- Arreglos de los informes de la prueba13: el turbo apagado en la BIOS, una GeForce con nouveau, los sensores del firmware de los portátiles

### Mejoras

- Las pruebas de disco y de memoria se comparten como imagen: «Copiar como imagen» y «Guardar…» bajo su resultado, sin la carpeta donde se hizo ni el nombre del equipo
- La imagen del equipo, con el diseño de las de las pruebas: el procesador y la gráfica de título, y al pie la versión y dónde está Silux
- La barra lateral se encoge a solo los iconos con el botón de su panel, junto al logo; al pasar el ratón dice el nombre de cada sección, y se queda como la dejaste
- Con «Movimiento fluido», la marca de la sección abierta en la barra lateral y la raya de la pestaña abierta en Rendimiento se deslizan hasta la nueva en vez de saltar
- Cambiar de tema, de densidad o de letra tarda la mitad: menos de un segundo en un sobremesa
- Color de acento en Ajustes → Apariencia: ámbar, azul, verde, frambuesa o morado, cada uno legible en claro y en oscuro; cambia todo a la vez, sin reiniciar, y con el acento azul, los avisos de lo que tiene arreglo y los candados pasan a morado para no confundirse
- El ámbar del tema claro, un poco más oscuro: el texto de los botones principales y de las etiquetas se lee mejor
- Ajustes solo explica las filas donde la explicación cambia lo que eliges, en una o dos líneas
- En Ajustes, los desplegables van todos del ancho del más largo y quedan alineados
- «Acerca de Silux» más corto: las licencias de terceros, plegadas; Claude, como «Asistente de IA: Claude»; y cada nombre de los agradecimientos en su etiqueta del color de acento
- En Almacenamiento, las fichas de lectura, escritura y temperatura pueden enseñar una sola unidad: se elige en el desplegable «Unidad», encima de ellas, o pulsando su fila en «Unidades», con su gráfica desde que se abrió Silux, y se recuerda
- En Sensores, clic derecho en un sensor para fijarlo arriba, en su propia rama con el nombre de su aparato; se recuerda
- La salud de cada disco de un vistazo, en su tarjeta de Almacenamiento (que lo nombra por su dispositivo y su modelo): «Bien», «Vigilar» o «Haz copia ya», con el porqué una sola vez y arriba un resumen de los que piden atención, solo con lo que declara el propio disco o la especificación de NVMe; en SATA llega como mucho a «Vigilar»
- Dispositivos lista lo que no tiene driver del kernel (una Wi-Fi, un controlador USB, el sonido, algo enchufado por USB) con su ID y qué se puede hacer, y de los que se conocen, el driver y el paquete que les faltan (la Wi-Fi Broadcom BCM43142); un driver que se carga se ve al momento
- En una Radeon, Gráficos calcula las unidades de sombreado y de texturas, los TFLOPS en FP32 y los rellenos de píxeles y texturas, cada cifra marcada como calculada, con el reloj al que se calculó («41.3 TFLOPS (calculado a 2.52 GHz)») y su fórmula al pasar el ratón
- La prueba de disco tiene un perfil «Personalizado»: patrón, bloque y cola a elegir, con un hilo; su comparación con la vez anterior y su historial van solo con pruebas iguales
- Los botones, desplegables y casillas llevan la letra del resto del programa en todas las páginas y crecen con el tamaño de letra de Ajustes; un botón que no cabe parte su texto en dos líneas
- Los desplegables miden lo que su opción más larga, con un mínimo y un tope, y no se estiran a todo el ancho
- El informe y su anexo llevan el nombre y el ID de lo enchufado por USB y de las cámaras (nunca su número de serie), para reconocer un lector de huellas o una cámara de infrarrojos
- «Buscar actualizaciones al iniciar» viene encendido, y se enciende una vez a quien lo tenía apagado de una versión anterior; si lo apagas después, se queda apagado
- Ajustes ya no tiene «Canal»: no hay versiones de prueba ni estables, solo la última
- El aviso de versión nueva de la barra lateral, también con la barra plegada, lleva a Ajustes → Actualizaciones, donde se pulsa «Actualizar a…»
- «Movimiento fluido» viene encendido
- Al cambiar un ajuste, la barra de estado dice «Ajuste guardado» durante dos segundos
- «Mostrar todas las instrucciones» se aplica al momento: solo se rehace la lista de CPU, y Ajustes se queda donde estaba
- Acerca de Silux tiene la comunidad: UniversoLinux en Discord (#silux-app-chat)
- En una Radeon, el reloj de la memoria va como lo dan GPU-Z y TechPowerUp, el mismo en la ficha y en Relojes: «2516 MHz · 20.1 Gbps efectivos»
- El estado de una gráfica dice «no está limitada» o «limitada: temperatura», en vez de «sin límites» o «recortando por…»
- Con la base cambiada a mano, la fila «Base» de CPU dice que está fijada en la BIOS y cuál es la de fábrica
- Lo que falta por permisos en una página sale en un solo aviso con un solo botón, y no en uno por dato
- En una ventana estrecha, los desplegables de la prueba de disco quedan alineados en columna
- «Enviar mi informe», en Ajustes → Compartir e informes: enseña el informe, lo guarda en tu carpeta de datos, lo copia y abre el Discord de UniversoLinux para que lo pegues o arrastres en #silux-app-chat; nada se envía solo
- Tras actualizar, la barra lateral pregunta una vez «¿Nos mandas el informe de esta versión?»; se descarta con la × hasta la versión siguiente, y un aviso de versión nueva va antes
- «Comunidad» en la barra lateral, encima de la versión: abre el Discord; con la barra plegada, su icono
- La bienvenida tiene el color de acento junto al tema, un paso que cuenta qué lleva el informe (sin el nombre del equipo ni números de serie) con su botón, y al final «Buscar actualizaciones al iniciar»
- Ajustes abre la carpeta de datos (historial de pruebas, registros e informes) y la de los ajustes
- Sistema enseña los paquetes instalados (pacman o dpkg, y Flatpak y Snap), la versión del escritorio («KDE Plasma 6.8.3»), el control de acceso (SELinux, AppArmor), la zona horaria, el idioma y región, la carga media, los servicios que fallan y los errores del kernel desde el arranque, agrupados con cuántas veces salió cada uno
- Sistema ya no deja huecos: las vulnerabilidades y el intercambio van uno encima del otro, junto al arranque
- En Inicio, cada tarjeta lleva junto al título el icono gris de la sección a la que lleva
- Rendimiento → Procesador se ve como Memoria y Disco: las opciones a la izquierda y «Ejecutar la prueba» en el color de acento a la derecha; «Renombrar» y «Borrar» de cada prueba van en su menú «⋯»
- En Sensores, la columna «Último minuto» llega siempre hasta el borde, también después de arrastrar las demás
- En Memoria, por qué no se lee el chip SPD de los módulos va en un aviso propio y más corto
- En Placa base, «Above 4G Decoding» se llama como en la BIOS, y su explicación va al pasar el ratón
- En Gráficos, lo que el driver no da se dice en una frase corta por tarjeta, sin contar datos, y una tarjeta que se queda vacía no sale
- Una NVIDIA enseña su estado de rendimiento (P0 a P15) en Relojes
- Un dispositivo USB que no escribe su nombre sale con el de usb.ids, o como «Dispositivo USB 046d:c52b»
- Los avisos de permisos dicen qué se lee con ellos («El consumo del procesador se lee con permisos de administrador») sin registros ni CVE

### Arreglos

- En una ventana estrecha, el selector de secciones («Almacenam…») y el texto de la barra de estado ya no se cortan
- En la prueba de disco, «Dónde» mide lo que su texto pide, con un tope, y no todo el ancho de la ventana
- En Rendimiento, los desplegables, sus etiquetas, «Medir también la escritura» y los botones del historial iban con una letra más pequeña que el resto
- Con la letra más grande de Ajustes, los botones y los desplegables se quedaban del tamaño de siempre
- En Sensores, el globo del consumo del procesador decía «intel-rapl · rapl/package_w», también en un Ryzen: ahora dice «RAPL del kernel (powercap)»
- En Gráficos, la línea bajo el uso o la frecuencia de una integrada de Intel aparecía y desaparecía al pasar por 0, y la página se movía
- Un Ryzen con el turbo apagado en la BIOS salía como «Este procesador no tiene turbo»: ahora dice que está desactivado
- Con la base cambiada a mano en la BIOS, CPU y la imagen del equipo daban como máxima la que el kernel calcula sobre esa base (5.36 GHz en un Ryzen 7 5800X que llega a 4.7): ahora no la dan, y dicen la base de fábrica y el turbo de AMD
- Con nouveau, una GeForce que no publica ningún sensor (una RTX 3070) salía con «Temperatura: —» y un aviso que prometía la temperatura: ahora dice que nouveau no la publica en esa tarjeta
- Inicio dice por qué una gráfica sale sin ninguna cifra cuando es cosa de su driver (nouveau), en vez de enseñar solo su nombre
- En la terminal, las categorías de Sensores salían como claves («cat.temperature») y quién montó la gráfica con su razón social («Micro-Star International Co., Ltd. [MSI]»)
- Una Wi-Fi Atheros AR242x salía como «Ethernet» en los dispositivos PCIe de Placa base: declara esa clase, pero es inalámbrica
- En Sensores, los sensores del firmware de un portátil salían como un aparato con el nombre del kernel («dell_smm», «thinkpad», «hp»), con dos «CPU (dell_smm)» iguales: ahora van con el equipo, numerados si se llaman igual, y el chip se nombra en palabras («ACPI», «Dell») solo cuando hace falta
- El ventilador de un portátil salía como «cpu_fan»: ahora «Ventilador del procesador»
- Placa base decía «Chip de sensores: ASUS» en placas sin driver de Super I/O: era el firmware de la placa
- Una batería que no da su tensión, o da una imposible, salía en Sensores con «0.000 V» o esa tensión, mientras Batería decía que no la da
- Una GeForce de la revisión «Lite Hash Rate» llevaba eso en el nombre: ahora «GeForce RTX 3070 LHR», como la vende NVIDIA
- Los frenos por temperatura salían sin separador de miles y con «(0.0 s)» cuando el kernel los cuenta sin su tiempo: ahora «128 753 en los núcleos»
- En el diagnóstico de un disco SATA, la temperatura del atributo 194 (y la del aire, 190) salía como un número enorme («en crudo 176 094 576 668»): ahora como smartctl, «28 °C, mín 14, máx 41»; y el 192 tiene su nombre, «Apagados sin cerrar bien»
- Un SSD que no publica su desgaste como manda el estándar (un KIOXIA EXCERIA, con su atributo 173 al 141 %) decía «Vida restante —»: ahora dice que el disco no lo publica
- Una NVIDIA sin sensor de consumo (una GTX 1050 Ti con el 535) salía con una cifra que no medía nadie: ahora dice «Sin sensor» y su límite aparte, y «Consumo estimado» solo sale donde NVIDIA dice que el driver lo calcula, de la serie RTX 40 en adelante
- Con nouveau, una GeForce salía con más memoria de la que tiene (8.2 GiB una RTX 3070 de 8): se contaba dos veces la ventana del procesador a la VRAM
- Con nouveau, el aviso de Gráficos se titulaba «Falta un driver» en una tarjeta que lo tiene: ahora «Con nouveau, el driver libre», con lo que da el propietario
- Los sensores de un Dell (dell_smm) salían en inglés: «Processor Fan», «Other»
- «Wifi» se escribía así en Placa base y Dispositivos: ahora «Wi-Fi»
- La raya de color de los avisos dibujaba un gancho escalonado en sus esquinas

### Problemas conocidos

- En btrfs, la escritura aleatoria 4K con 32 peticiones sale un 12-15 % por debajo de fio
- En btrfs, la lectura secuencial con 8 peticiones por io_uring sale un 5 % por debajo de fio
- En procesadores con dos tipos de núcleo o dos CCD, la prueba de memoria mide solo uno
- El camino AVX-512 de la prueba de memoria funciona, pero aún no se ha comparado con otras herramientas
- Que una NVIDIA de portátil se quede dormida solo se ha probado en un modelo
- En KDE, Dolphin puede no enseñar el icono del AppImage
- En una ventana de menos de unos 830 px de alto, la lista de secciones se desplaza mientras la barra lateral pregunta por el informe

## 0.4-prueba14 (27 de noviembre de 2026)

### Lo destacado

- Una versión de arreglos, con lo que salió en los informes de la prueba13
- La página de Rendimiento ya no se queda en blanco después de la prueba de procesador
- El informe lleva enteras tus últimas pruebas de memoria y de disco

### Mejoras

- La cabecera del informe dice qué valores son de ejemplo: el nombre del equipo, las direcciones IP y MAC, las carpetas de los discos
- La vista previa del informe y la terminal ya no dicen que esos datos se quitan: se cambian por otros de ejemplo
- Sin permisos, Memoria dice cuánta memoria suman los módulos leídos cuando no es toda la del equipo
- El anexo del informe ya no toma por dormida una gráfica que el sistema tiene para una máquina virtual, y dice que es suya
- El anexo guarda dónde empieza cada partición, para saber en qué parte del plato se hizo una prueba de disco
- `--json` dice a qué velocidad va cada módulo de memoria
- Rendimiento ocupa todo el ancho de la ventana, como las demás páginas: en una pantalla ancha dejaba mucho hueco a los lados
- En Rendimiento, la tabla de pruebas anteriores usa el ancho, la descripción se lee a un ancho cómodo y «Renombrar» y «Borrar» son botones como los demás

### Arreglos

- La página de Rendimiento se quedaba en blanco tras una prueba de procesador, también la rápida
- El informe no llevaba las pruebas de memoria y de disco, aunque la prueba13 decía que sí
- En el informe corto, la carpeta de la prueba de disco salía sin tapar: en una memoria USB, con tu usuario y su etiqueta
- Con dos gráficas dedicadas, Inicio enseñaba la que no tiene el monitor (la que se reserva para una máquina virtual)
- Inicio decía la velocidad de catálogo de la memoria y no a la que va («DDR5-4800» con un perfil EXPO a 6000)
- Dos discos del mismo modelo salían juntos en Sensores, con cada temperatura dos veces y «(nvme)» detrás
- La versión del driver de Vulkan de NVK salía como «Mesa 26.0.128»
- Los chips de memoria de una Radeon salían en minúscula («hynix», «samsung»): ahora con su marca (SK Hynix, Samsung)
- El reloj del núcleo de una Radeon saltaba entre «en reposo» y cifras como 41 MHz: ahora es la media del segundo, y «en reposo» solo cuando el núcleo estuvo apagado todo ese tiempo
- Sensores da el mismo reloj del núcleo de una Radeon que Gráficos, y «en reposo» en vez de «0.0 MHz»
- Con el núcleo de una Radeon en sueño profundo, la fila de escalones decía «en reposo»: ahora dice a qué reloj está
- El voltaje del núcleo de una Radeon salía «en reposo» por debajo de 0,1 V aunque el driver diera una cifra: ahora sale la cifra (como «0.006 V»), y «en reposo» solo cuando el driver da 0
- Ctrl+C en la terminal no cerraba Silux, y SIGTERM lo mataba sin parar las pruebas en marcha: los dos lo cierran ya como el botón de cerrar
- En un sistema que arranca sin initramfs, Almacenamiento no decía dónde está montada la raíz, y una prueba de disco en ella no enseñaba su resultado
- En Sensores, la media de una lectura que no cambia podía salir una décima por encima del máximo (75.9 frente a 75.8 en un NVMe)
- En una ventana estrecha, la tabla de pruebas anteriores de Rendimiento ensanchaba la página y cortaba el texto por la derecha: ahora se desplaza por dentro
- La pestaña abierta de Rendimiento, en negrita, se cortaba por los bordes («Memoria», «Disco»)

### Problemas conocidos

- En btrfs, la escritura aleatoria 4K con 32 peticiones sale un 12-15 % por debajo de fio
- En btrfs, la lectura secuencial con 8 peticiones por io_uring sale un 5 % por debajo de fio
- En procesadores con dos tipos de núcleo o dos CCD, la prueba de memoria mide solo uno
- El camino AVX-512 de la prueba de memoria funciona, pero aún no se ha comparado con otras herramientas
- Que una NVIDIA de portátil se quede dormida solo se ha probado en un modelo
- En KDE, Dolphin puede no enseñar el icono del AppImage

## 0.4-prueba13 (26 de noviembre de 2026)

### Lo destacado

- Nueva prueba de disco, escrita desde cero en Rust (experimental)
- Secuencial y aleatoria 4K, con muchas peticiones a la vez y de una en una, en lectura y, si quieres, en escritura
- Comparada con fio en dos NVMe: dentro del 1 % en secuencial y del 2,5 % en aleatoria 4K, en ext4
- Probada en un SSD SATA, un disco de platos y unidades USB, con ext4, btrfs, exFAT y FAT32
- Nueva prueba de memoria, escrita en Rust (experimental): la latencia de cada nivel de caché y de la RAM, y el ancho de banda leyendo, escribiendo y copiando
- Comparada con multichase, lmbench, STREAM e Intel MLC
- Sustituye a la medida antigua en Python, que queda solo como reserva al ejecutarlo desde el código sin el módulo nativo
- Portátiles con NVIDIA: Silux ya no mantiene despierta la gráfica

### Mejoras

- Los resultados de disco se comparan con tu prueba anterior del mismo disco y perfil («▲ 8 %», «▼ 12 %»)
- Los cambios de menos del 3 % se toman como ruido y no se enseñan
- Mientras mide, la prueba en marcha se resalta y su barra crece suave
- La tabla del resultado de disco lleva las cifras más grandes, en negrita y junto a su barra
- En pantallas anchas, la petición suelta, el uso del enlace y la temperatura van en una sola fila
- Antes de empezar, la prueba de disco dice cuánto va a tardar y cuánto va a escribir
- Al acabar, dice cuánto escribió de verdad
- El perfil «Uso real» hace solo las pruebas de una petición cada vez, en la mitad de tiempo
- En FAT32, avisa antes de empezar si el archivo no cabe y ofrece el más grande que cabe
- En memorias USB lentas, dice cuánto tardará en crear el archivo de la prueba, antes y durante la prueba
- Mientras FAT32 reserva el espacio del archivo, la barra de progreso sigue avanzando y dice qué está haciendo
- Si el sistema de archivos pasa la prueba por la RAM (FAT32, exFAT o NTFS), la prueba se para y te lo dice
- Si el disco se desconecta a mitad, la prueba lo dice así
- En un disco de platos, el resultado dice en qué parte del plato estaba el archivo de la prueba
- Sin io_uring (en un contenedor, por ejemplo), mide con hilos y llama a cada prueba por lo que hizo de verdad
- El archivo temporal de la prueba nunca se queda, aunque Silux se cierre a mitad
- Cuando más de dos cifras varían entre vueltas, el aviso ya no las nombra todas: las marcas «*» dicen cuáles
- El globo del código de cada prueba (SEQ1M Q8T1…) ya no tapa la fila de abajo
- Almacenamiento enseña la velocidad del enlace de cada disco (SATA a 6 Gb/s, USB a 5 Gb/s)
- Almacenamiento enseña el último resultado de cada disco; al pulsarlo se abre la prueba
- Con permisos de administrador, la prueba de memoria dice qué porcentaje del máximo teórico de tu memoria alcanza
- El informe lleva enteras tus últimas pruebas de memoria y de disco
- Si Silux se cierra a mitad, la prueba de memoria se para y suelta su memoria
- Textos más claros en las pestañas de Disco y Memoria
- Las cabeceras de Disco y Memoria tienen más aire, con el progreso en su propio bloque y una barra más gruesa y redondeada
- En ventanas estrechas, los títulos de las tablas ocupan dos líneas como mucho y se acortan si hace falta
- Los avisos se ponen al día cuando cambia su texto, sin salir de la página
- Una NVIDIA sin sensor de consumo (como la RTX 4060 de sobremesa) enseña lo que estima su driver en su propia fila, con ese nombre
- Una gráfica apagada dice ahora «Dormida» en vez de «En reposo»
- El informe dice qué devolvió cada forma de leer el consumo de una NVIDIA
- El pie de los sensores ya no llama «GeForce» a una tarjeta profesional
- Cuando no se puede leer el consumo de una integrada de Intel, Gráficos explica por qué
- En un contenedor, el aviso de RAPL culpa al contenedor, no a la CPU
- `--report` en un sistema sin las bibliotecas gráficas escribe el informe corto en vez de fallar
- El informe escribe el tamaño de cada caché con sus decimales («1.25 MiB»)
- Las casillas marcadas enseñan su marca en los temas claro y oscuro
- Los botones desactivados se ven desactivados
- En el tema oscuro, la parte vacía de una barra enseña dónde está el 100 %
- El aviso de «Copiado» sale junto al valor

### Arreglos

- Gráficas integradas con su nombre en clave en vez de su nombre («AlderLake-S GT1» en vez de «UHD Graphics 770»)
- Integradas de AMD sin nombre conocido, tituladas con el nombre en clave del procesador («Raphael»)
- Ventiladores de gráfica que salían parados mientras giraban
- El voltaje del núcleo de una Radeon en reposo, como «0.006 V»
- Temperaturas de la memoria y los reguladores de una Radeon que no las mide, como 0 °C
- Sensores de la placa sin nada conectado (0 °C y −1 °C en los chips nct67xx), como si fueran lecturas
- Lectores de tarjetas vacíos, como unidades «SSD · 0 B»
- El escritorio como «X-Cinnamon» o «ubuntu:GNOME»
- Una sesión gráfica arrancada desde la consola, como «tty»
- La marca de un monitor, dos veces («LG LG HDR 4K», «Hewlett Packard HP 27wm»)
- La OpenCL de ROCm con la versión de Mesa
- Chipsets de Intel sin reconocer con un pci.ids antiguo cuando el modelo va al final del nombre («H670»)
- El USB y el sonido de los procesadores AMD con gráfica integrada, en la gráfica
- Lecturas de consumo imposibles de una NVIDIA de portátil al despertar (588 W)

### Problemas conocidos

- En btrfs, la escritura aleatoria 4K con 32 peticiones sale un 12-15 % por debajo de fio
- En btrfs, la lectura secuencial con 8 peticiones por io_uring sale un 5 % por debajo de fio
- En procesadores con dos tipos de núcleo o dos CCD, la prueba de memoria mide solo uno
- El camino AVX-512 de la prueba de memoria funciona, pero aún no se ha comparado con otras herramientas
- Que una NVIDIA de portátil se quede dormida solo se ha probado en un modelo
- En KDE, Dolphin puede no enseñar el icono del AppImage

## 0.4-prueba12 (24 de noviembre de 2026)

Con informes de Anianin27, Erziok, Felix Lara, jwpitr y widecoocaa23_.

El AppImage compatible ya no pide un sistema más nuevo que el normal (glibc
2.30); los Intel híbridos, con sus núcleos P y E como secciones, la máxima
de todas sus CPUs y los núcleos favoritos; los módulos del kernel que faltan
se cargan desde Silux (cambia el ayudante), y lo que trajeron los informes de
la prueba11: el disco SATA en una caja USB, los AMD anteriores a Zen y las
NVIDIA cuyo driver no da el consumo.

- Gráficos: sin consumo medido, la ficha de Consumo dice el límite por su
  nombre («límite 115 W») bajo el guion, y no «de 115 W», que se leía como
  una cifra sobre 115.
- Inicio y Gráficos: en una integrada de Intel, lo que falta por permisos
  se dice tal cual. Donde el consumo ya se lee sin permisos (RAPL legible,
  como en Fedora), la ficha dice «El uso, con permisos» y el aviso habla
  solo del uso; «El uso y el consumo» queda para cuando faltan los dos.
- Gráficos: una integrada ya no se llama como el equipo en el que va («HP
  EliteDesk 800 G1» en vez de «HD Graphics 4600»): el nombre que pci.ids da
  al subsistema solo cuenta si es el de la tarjeta. Sin pci.ids en el
  sistema, una gráfica de Intel se llama por la tabla de Mesa que lleva
  Silux, y otra sin nombre, por su marca («AMD, gráfica integrada») en vez
  de «Gráfica 0».
- CPU: si el procesador no publica su reloj base por ninguna vía (los AMD
  anteriores a Zen), la fila «Base» ya no sale con un guion: lo dice el
  aviso de la página.
- Ajustes → Acerca de: entre los datos de terceros salen también
  smartmontools y Mesa, de donde salen las unidades del SMART y el nombre de
  las gráficas de Intel; sus avisos ya iban en el programa.
- Cachés: en «Quién comparte qué», un bloque estrecho ya no se queda en
  blanco: lleva su tamaño corto («48K», «1.25M»), o una vez por cada tramo
  de bloques iguales («4 × 32K») si ni eso cabe, y al pasar el ratón cada
  bloque dice su nivel, su tamaño y qué CPUs lo comparten.
- CPU: la máxima de cada tipo de núcleo es la de todas sus CPUs, no la de
  la primera. Con núcleos favoritos (Turbo Boost Max 3.0, los preferidos de
  AMD), Relojes dice cuáles llegan más alto, en vez de «El kernel limita a
  4.90 GHz de los 5.00 GHz del silicio».
- CPU: un límite de potencia de 4095 W, lo máximo que cabe en el registro,
  es la forma del firmware de no poner ninguno: sale como «sin límite»
  (el PL2 de muchas placas de sobremesa), y ya no cuenta como umbral
  crítico del consumo en Sensores.
- CPU: en un procesador híbrido, «Núcleos P (rendimiento)» y «Núcleos E
  (eficiencia)» son el título de su grupo de tarjetas, con una raya hasta el
  borde; antes eran una línea gris y pequeña entre tarjetas. En el informe
  corto son encabezados, como cada gráfica.
- AppImage compatible: arranca en sistemas más antiguos. Pide glibc 2.30
  (Ubuntu 20.04, Debian 11 y posteriores) en vez de 2.35, que era más de lo
  que pide el normal.
- AppImage: el archivo lleva el logo (`.DirIcon`, en PNG de 256 px), que es lo
  que enseñan los gestores de archivos con vista previa de AppImage.
- Placa base: un chipset que la base de datos PCI del sistema no conoce ya no
  sale con dos guiones: lo dice al pie.
- Informe: un aparato USB que se llama solo por lo que es («Controller», el
  nombre de muchos mandos) ya no se toma por un dato de la persona: el anexo
  quitaba el modelo de cada nombre PCI que llevara esa palabra.
- CPU: el voltaje del núcleo de los AMD anteriores a Zen (y de Zen 5) ya no se
  lee con el formato de los Ryzen, que daba una cifra falsa (1.550 V en un
  FX-8150): el aviso dice que esta versión no sabe leer ese formato.
- AppImage: si el normal no puede arrancar en ese procesador, lo primero que
  dice es qué descargar y de dónde, también como notificación del escritorio
  cuando se abre con doble clic. La lista de procesadores de cada AppImage
  está comprobada familia a familia: los Atom anteriores a 2013 y los AMD
  Llano y Bobcat, aunque sean de 2011, necesitan el compatible.
- CPU: en los AMD con `fam15h_power` (de Bulldozer a Puma), lo que el driver
  publica como potencia «crítica» es el TDP: sale como «TDP» en Potencia y
  reposo, y pasarlo un rato con el turbo ya no da «1 sensor en crítico».
- Almacenamiento y Memoria: con el ayudante desfasado, «Actualizar el
  ayudante» sale como en Inicio: naranja, el primero y con «Ahora no»;
  antes salía gris, debajo de «Qué hace esto».
- Sensores: un disco SATA con drivetemp se llama por su modelo («KIOXIA-EXCERIA
  S»), sin el «ATA» de relleno delante.
- Interfaz: en las tablas de etiqueta y valor, un valor largo baja de línea
  en vez de cortarse con «…» («Linux 7.…», la compilación, la línea de
  arranque). Y en una tarjeta estrecha con letra grande, cada etiqueta
  va encima de su valor, que ocupa el ancho entero.
- Discos: un SATA en una caja USB que deja pasar los comandos ATA sale con
  su propio modelo, firmware y tipo (SSD o de platos, y a cuántas rpm),
  que udev ya le preguntó al disco; la caja va aparte («Adaptador USB:
  JMicron»). «Por USB no se sabe…» solo queda cuando el disco no contesta.
- Discos: «Escrito en total» ya no sale cuando no se sabe la unidad de ese
  disco (sin su modelo, detrás de una caja USB), ni cuando la cifra es más
  de lo que el enlace pudo mover en sus horas encendido. Un Kingston A400
  con 9630 GiB salía con 4.9 MB.
- CPU: con el driver acpi-cpufreq y el turbo activo, la máxima que publica
  el kernel es la de sin turbo: ya no sale como techo («2.26 GHz (1.00 –
  2.00 GHz)») y un aviso dice que no se sabe hasta dónde sube.
- AppImage compatible: en un procesador que puede con el normal, Ajustes →
  Acerca de lo dice en una línea, con el nombre del archivo que conviene.
- Inicio: si la placa es el propio equipo y no hay chipset que nombrar, la
  ficha de la placa lleva de titular el tipo de firmware («BIOS heredada»,
  «UEFI (64 bits)») y debajo la versión de la BIOS. Una versión larga
  sin espacios sacaba la página por la derecha con la letra más grande.
- Placa base: un equipo cuyo nombre ya lleva la marca no la repite
  («Lenovo B50-45», no «Lenovo Lenovo B50-45»), y «Not Defined» ya no
  sale como revisión.
- Bienvenida: es una ventana de diálogo del programa, con su barra de
  título: sale centrada encima de Silux (en Wayland la coloca el
  escritorio, y antes podía salir en una esquina con la ventana grande) y
  se puede mover y cerrar.
- Interfaz: el nombre de una versión de prueba es el de su release en
  cualquier idioma: «0.4-prueba11», no «0.4-test11» en inglés.
- Informe: el anexo ya no se queda fuera con un disco en una caja USB cuyo
  adaptador rellena el número de serie con bytes nulos (ese número sí se
  tapaba; la comprobación lo tomaba por otro). Y si algo lo deja fuera, el
  informe dice de qué archivo salía, sin enseñarlo.
- Sistema: la descripción más larga de una vulnerabilidad sale entera con la
  letra grande, en vez de cortada con «…».
- CPU: sin el módulo `msr`, el aviso del voltaje (y de la frecuencia base en
  los AMD que la necesitan) tiene «Cargar ahora», como el de la temperatura
  de los discos: lo carga hasta que se apague el equipo, sin escribir nada,
  y deja la línea para copiar si se quiere siempre. Si el ayudante falla por
  otra cosa, ya no culpa al módulo.
- Interfaz: con una letra ancha (DejaVu Sans, la de Debian y Ubuntu), los
  títulos largos de las tarjetas y los avisos bajan de línea en vez de sacar
  la página por la derecha con la letra más grande. Y en Inicio las cifras ya
  no saltan a una segunda línea moviendo la fila: cada ficha reserva lo que
  su pieza puede llegar a decir (el reloj hasta su máxima, la temperatura
  hasta su límite) y, si eso no cabe en una línea, ocupa dos desde el
  principio. Las columnas siguen siendo iguales.
- Interfaz: «Calculando…» y las demás palabras que van en lugar de una cifra
  («con el cargador») caben enteras en las fichas grandes: bajan de tamaño
  lo justo cuando no hay sitio, también con la letra más grande. Antes salía
  «Calculandc» en CPU.
- Textos: con una sola cosa, en singular («1 módulo», «1 núcleo · 1 hilo»,
  «1 de 1 activa», «1 ciclo»…). La imagen para compartir ya no deja un «—»
  donde falta un dato: lo quita.
- Discos: un SATA ya no suma en «datos que no se pudieron leer» tres
  contadores distintos. El aviso dice cuántos sectores hay sustituidos por
  otros de reserva, cuántos no se pueden leer ahora y cuántos no pudo leer su
  revisión interna, cada uno con su atributo SMART (5, 197 y 198).
- CPU: sin driver de frecuencia, la ficha ya no dice que la frecuencia es
  fija (dice hasta dónde llega), y se explica que la de cada hilo es la
  efectiva que mide el procesador (APERF/MPERF) mientras trabaja, y la
  nominal en reposo.
- Gráficos: una gráfica integrada dice dónde va, «en el procesador» o «en el
  chipset» (las Intel anteriores a Clarkdale), en su cabecera y en la lista
  de la placa. La de una APU de AMD ya no enseña su enlace PCIe interno como
  si fuera una ranura, ni una Resizable BAR, e Inicio dice que su
  temperatura es compartida con la CPU.
- Gráficos: los ROPs de una AMD salen de contar cuatro por cada «render
  backend», y ocho desde RDNA2: una RX 550 tiene 16 (salían 8) y una Vega 3,
  4 (salía 1). Y un ROP es una unidad de salida de render, no de
  rasterizado.
- Memoria: la tabla de perfiles tiene la latencia de cada uno en
  nanosegundos, el tAA que declara el chip SPD (en DDR2, su CL por el ciclo
  que da el chip para él). Es la del chip, no la de todo el camino, y nunca
  sale de la velocidad que ha puesto la BIOS.
- Anexo del informe: cada tarjeta de red lleva su propia dirección física
  sustituta, la misma que arriba; antes todas salían con una sola.
- Batería: «Retenida en el tope» solo cuando está llena. Enchufada y sin
  cargar por debajo, dice eso, o «En modo conservación» cuando el portátil lo
  tiene puesto (el de Lenovo, y el Long_Life del kernel), que además sale en
  sus límites de carga.
- Informe: cada tipo de núcleo de un procesador híbrido y cada gráfica son
  un apartado con su encabezado, y lo de dentro baja un nivel; antes su
  nombre era una línea suelta que parecía del texto de arriba.
- Informe: la cifra fija de una zona térmica que no mide (un acpitz a 27,8 °C)
  dice en el árbol de sensores que no es una medida; en la ventana ya salía
  en gris, pero el informe no tiene color.
- Memoria: el fabricante y la referencia de un módulo dicen «según la BIOS»
  cuando salen de la tabla del firmware y no de su chip SPD, igual que la
  velocidad y el voltaje, y en todos los módulos por igual. En una DDR5 de
  la que solo se lee la primera página del chip, los dos salen de la BIOS.
- Memoria: la temperatura de cada módulo sale en ámbar o rojo según los
  límites que declara su chip (el de DDR5 da 55 y 85 °C), como en Sensores,
  y al pasar el ratón dice cuáles son.
- Temperaturas: un Ryzen de Zen 2 en adelante, que no declara sus límites,
  avisa en ámbar desde el Tjmax de su ficha en amd.com (90 °C un 5800X3D),
  y nunca en rojo: la ficha no dice dónde se apaga el equipo. Al pasar el
  ratón se dice de dónde sale. Antes de Zen 2 no se usa: la cifra de la
  ficha no se compara con lo que se lee.
- Módulos del kernel: «Cargar ahora» carga el que falta (la temperatura de
  los discos SATA, el chip SPD de la memoria) solo hasta que se apague el
  equipo, y sale en Sensores, Almacenamiento y Memoria. Para que se cargue
  siempre, el aviso deja la orden para copiar: Silux ya no escribe en
  `/etc/modules-load.d/`. Los permisos instalados piden actualizarse.
- Interfaz: con la letra más grande y la ventana estrecha, ninguna página se
  sale ya por la derecha: los títulos y las cifras bajan de línea, las filas
  de botones se ponen en columna y el título de un plegable largo se
  recorta (entero al pasar el ratón). Antes se cortaba casi todo a 760 px.
- Sensores: dos discos del mismo driver (dos NVMe) compartían una fila, y
  con ella el mínimo, el máximo y la media, que mezclaban los dos discos.
  Ahora cada uno tiene la suya.
- Temperaturas: el color sale solo de los límites que declara la propia
  pieza: normal, ámbar desde su máximo y rojo desde su crítica (si son la
  misma cifra, directo a rojo). Silux ya no se inventa límites para lo que no
  los da (un Ryzen se ponía amarillo hacia los 80 °C, y un disco SATA sin
  SCT lo hacía desde 55 °C), ni tiñe poco a poco al acercarse. Los valores
  de relleno que dejan algunos chips (0, −273,15 o 65261,85 °C) no cuentan
  como límite.
- Temperaturas: el mismo color en Sensores, en el aviso y las tarjetas de
  Inicio, en la pestaña CPU, en la de la gráfica y en los discos (la tabla de
  unidades, «Más caliente» y la ficha de cada disco, que dice sus límites).
- Temperaturas: los límites salen sin decimales, como los da la pieza (un
  NVMe los declara en kelvin enteros: 358 K son 85 °C).
- Fahrenheit: toda temperatura pasa por las mismas funciones. Ya no se
  quedan en °C los límites que se ven al pasar el ratón en Sensores, la
  gráfica de temperaturas de Inicio (que guardaba cifras en Celsius) ni
  «Más caliente» cuando ningún disco da temperatura; en °F, la diferencia de
  la deriva térmica del benchmark es ×1,8, sin sumar 32.
- Gráficos: una NVIDIA cuyo driver no da el consumo (`nvidia-smi` lo da como
  N/A) sale sin consumo, con su aviso, y no con la media de su búfer de
  muestras, que el driver no da como su consumo: una RTX 4060 sin consumo
  marcaba 53 W.
- Memoria: un valor marcado «según la BIOS» o «según la BIOS, no coincide»
  baja de línea en vez de cortarse con puntos suspensivos, que escondían
  justo la marca.
- Memoria: sin permisos, la cabecera ya no dice que el resto de la memoria
  no tiene chip SPD, que no se sabe (el kernel puede no haberlo registrado):
  dice que no se ha podido leer.
- Memoria: un voltaje que sale del chip SPD y no de la BIOS dice «nominal
  del SPD»: es para el que está hecho el módulo, no el que tiene puesto.
- Gráficos: si no se ha podido preguntar a qué resolución va cada monitor,
  la columna se llama «Resolución preferida» (en dos líneas, para que la
  tabla quepa como antes), no solo el pie; el resumen de la terminal y del
  informe dice «(la preferida)».
- `--json`: `resolution` de un monitor es solo la que tiene puesta, y
  `voltage_mv` de un módulo, solo la de la BIOS; lo que sale del EDID y del
  SPD va en `preferred_resolution` y en `nominal_voltage_mv`.
- Batería: una que no da su potencia ni su corriente, solo su energía, ya no
  se queda en «Calculando…»: la potencia sale de cuánto baja o sube la
  energía entre dos puestas al día del firmware, y lo dice al pasar el
  ratón.
- Informe: el anexo dice qué llamada de NVML dio el consumo de una NVIDIA,
  para saber de dónde sale una cifra que no cuadra con `nvidia-smi`.

## 0.4-prueba11 (23 de noviembre de 2026)

Con informes de Felix Lara.

La bienvenida de la primera vez y los accesos directos con un interruptor
cada uno; el tráfico de la memoria en los Intel de Tiger Lake y Alder Lake
(cambia el ayudante), y lo que trajeron los informes de la prueba9 y la
prueba10: la memoria y la batería de un portátil con DDR2, la gráfica
dedicada dormida de un Optimus y el nombre de los portátiles HP.

- Memoria: el tráfico de la memoria se lee también en los Intel cuyo
  controlador escribe sus contadores con dos campos (Tiger Lake y Alder
  Lake), que el ayudante no sabía abrir y daba por inexistentes. Cambia el
  ayudante: Ajustes pedirá actualizarlo.

### Privacidad

- El anexo del informe lleva una segunda lectura de los contadores del
  equipo (el uso de cada hilo, el reposo, la frecuencia, el tráfico de la
  red y los discos, los sensores), un segundo después de la primera: con ella
  se reproduce lo que sale de restar dos. Son unos 10 KB, y solo números.
- El anexo del informe lleva el EDID de cada monitor con solo su número de
  serie tapado (y su suma de control al día). Antes, una tele que escribe
  «01 01 01 01» como número de serie, que en EDID quiere decir «sin número»,
  se quedaba sin EDID.
- De lo enchufado por USB, el anexo lleva ahora sus identificadores
  (vendor:product), que dicen el modelo y no la persona. Lo que escribe el
  propio aparato (su nombre y su fabricante) y su número de serie siguen sin
  ir.

### Bienvenida

- Nuevo: la primera vez que se abre Silux sale una bienvenida de dos
  pantallas. Trae marcados el idioma del sistema y el tema del escritorio, y
  deja elegir idioma, tema y tamaño de letra mientras la ventana de detrás
  cambia al momento; ofrece añadir Silux al menú de aplicaciones y dice en
  una frase qué son los permisos. Se salta con un botón, no pide contraseña
  ni toca nada del sistema sin que se pulse, y se vuelve a ver desde Ajustes.

### Ajustes y escritorio

- Cambiado: «Integración con el escritorio» se llama ahora «Accesos
  directos», con un interruptor para cada uno, «En el menú de aplicaciones»
  y «En el escritorio», que se aplica al momento. Ya no hay botón «Añadir»
  aparte, y la ruta del AppImage sale en pequeño debajo.
- Nuevo: al poner un acceso directo desde un AppImage que no está en
  ~/AppImages, Silux ofrece moverse allí para que el acceso no se rompa el
  día que se vacíe Descargas: «Mover y añadir» lo mueve (sin pisar otro
  archivo del mismo nombre) y vuelve a abrir Silux desde allí. Si no se puede
  mover, lo copia y te dice que el de antes ya se puede borrar. Si lo dejas
  donde está, Ajustes avisa de que el acceso dejará de funcionar si mueves o
  borras el archivo.
- Nuevo: si mueves el AppImage a otra carpeta, al abrirlo desde allí sus
  accesos directos pasan a apuntar a la ruta nueva, sin preguntar. Si en la
  ruta de antes sigue habiendo una copia, no se tocan.
- Arreglado: un acceso directo borrado a mano, desde la terminal o desde el
  editor de menús de KDE, sale en Ajustes como no añadido. Volver a ponerlo
  desde Ajustes deshace también el borrado del editor de KDE.
- Nuevo: la entrada del menú lleva `TryExec`: si el AppImage ya no existe,
  el menú deja de enseñarla la próxima vez que se pone al día.

### Arreglos

- Batería: si el firmware da una tensión que una batería de esa nominal no
  puede tener (20,48 V en una de 14,8 V), no se enseña. Sin capacidad ni
  carga, sale «Batería sin datos» diciendo esa tensión, y no una ficha con el
  modelo vacío y «Carga: — (0.0 Wh)».
- Memoria: «Hynix/Hyundai», como lo escribe alguna BIOS, sale «SK Hynix»,
  igual que el módulo leído de su chip.
- Memoria: con permisos, la fila «Rangos» de un módulo sale de su chip SPD
  cuando la tabla de la BIOS no los trae, en vez de un guion.
- Memoria: con permisos, lo que la BIOS dice de un módulo cuyo chip SPD no se
  pudo leer y contradice al chip del otro (el tipo, el formato o la velocidad
  a la que va) sale marcado «según la BIOS, no coincide», y no cuenta en la
  cabecera. Un portátil con dos DDR2 decía «DDR · DDR2 · 667 MT/s ·
  800 MT/s».
- Sistema: el aviso de un kernel anterior al mínimo lleva su propio
  encabezado, «Kernel anterior a 5.15», y no el de un dato concreto.
- Memoria: con permisos, cuando el kernel no ha registrado el chip SPD del
  segundo módulo (con dos zócalos solo lo busca en 0x50 y 0x51, y muchos
  portátiles lo ponen en 0x52), Silux lo explica y da la orden para
  registrarlo a mano, para copiarla. Silux no la ejecuta.
- Memoria: con permisos y un módulo leído de su chip SPD, el pie dice de qué
  módulo no se pudo leer el chip («y el del módulo 2 no se ha podido leer»),
  en vez de decirlo de todos con el primero leído al lado.
- Gráficos: una tarjeta en reposo (la dedicada de un portátil con Optimus)
  ya no enseña 35 filas con guion: queda una ficha corta con lo que se sabe
  sin despertarla (nombre, fabricante, driver, identificadores) y un aviso
  «En reposo» que dice por qué no se le pregunta nada.
- Gráficos: mientras la otra tarjeta duerme, la integrada ya no dice «Ni
  Vulkan ni OpenGL usan esta tarjeta» ni «Sin bibliotecas gráficas»: dice
  que todavía no se les ha preguntado, para no despertar a la otra.
- Placa base: un portátil HP ya no se llama «HP Type1ProductConfigId», que
  es un relleno de su BIOS, sino por su nombre («HP Laptop 15-dw3xxx»).
- Informe: una cifra que necesita permisos dice «(necesita permisos)» una
  vez, y no «(necesita permisos) (con permisos)».

## 0.4-prueba10 (22 de noviembre de 2026)

Las temporizaciones de una DDR5 con su chip SPD legible salían mal en la
prueba9 y antes: el CL y los tiempos se leían de otro sitio.

- Memoria: las temporizaciones de una DDR5 se leían dos bytes antes de donde
  están, de la lista de latencias que admite el chip: una DDR5-4800 CL40
  salía con CL9. Ahora salen como las da JEDEC: 40-39-39-77-116.
- Memoria: con solo la primera página del SPD de una DDR5, la referencia, la
  capacidad y los rangos ya no salen con guion: se esconden y se nombran al
  pie, y con permisos los da la tabla del firmware.

## 0.4-prueba9 (22 de noviembre de 2026)

Letra más legible y unidades coherentes: memoria en GiB, discos y red en GB
decimales como `df -H`, y «Calculando…» en la primera lectura. Y lo que
trajeron dos informes de la prueba8: la resolución que tiene puesta cada
monitor, el SPD de una DDR5 que bloquea el cambio de página, los paquetes de
una Wi-Fi USB que no cuadran y los núcleos P y E en Sensores.

### Legibilidad y unidades

- Un punto más de letra en la densidad normal, y los valores en seminegrita
  junto a sus etiquetas en gris.
- La memoria, la memoria de video y las cachés llevan su símbolo binario:
  «15.9 GiB», «8 × 32 KiB».
- Los discos, las particiones y lo que pasa por la red van en decimal, como
  los vende el fabricante y como escribe `df -H`: un disco de 1 TB dice
  «1.0 TB», no «931.5 GB», y lo ocupado y lo libre suman lo que dice. Los GiB,
  al pasar el ratón. Ninguna tarjeta mezcla ya las dos familias.
- Sensores dice lo mismo que las páginas: la memoria de video en MiB, y la
  red, tasas y totales, en decimal («kB/s», «MB») bajo una sola rama.
- En la primera lectura, lo que sale de restar dos (el uso y el consumo de la
  CPU, el uso de la gráfica, lo que leen y escriben los discos, lo que baja y
  sube la red) dice «Calculando…» en vez de un guion.

### De los informes de la prueba8

- Memoria: el chip SPD de una DDR5 se lee página a página. Donde el equipo
  bloquea el cambio de página, la página 0 ya se lee (antes se pedía de una
  vez más de lo que cabe en ella, y fallaba entera).
- Memoria: el sensor de temperatura de cada módulo DDR5 dice de qué módulo
  es, por su dirección en el bus, y sale en la ficha de ese módulo. El
  formato del módulo es el mismo con permisos y sin ellos («UDIMM»).
- Gráficos: la resolución de cada monitor es la que tiene puesta, no la que
  prefiere; la preferida va aparte cuando es otra. Una tele que escribe su
  proporción (160 × 90 cm) donde va su tamaño ya no sale de 72".
- Gráficos: la versión de Mesa de una Intel dice «Mesa» aunque OpenGL sea de
  la NVIDIA; la cabecera ya no repite el nombre en clave en sus etiquetas.
  Al pasar el ratón por la memoria de video se explica por qué una tarjeta de
  «16 GB» da 15.9 GiB: lleva 16 GiB y su firmware se queda una parte.
- Gráficos y Sensores: en un Intel con gráfica integrada, la zona de RAPL que
  el kernel llama «uncore» es la de la gráfica: se llama así, y Gráficos da
  la misma cifra. Por debajo de 10 W, los vatios llevan un decimal en todas
  partes.
- CPU: un procesador sin turbo ya no dice «Turbo desactivado».
- Sensores: en un procesador híbrido, cada núcleo dice si es P o E.
- Red: una tarjeta cuyo driver cuenta más bytes por paquete de los que caben
  en su MTU no enseña sus paquetes como dato, y dice por qué. Una tarjeta USB
  saca su modelo de `usb.ids` y dice su puerto USB, no una «ranura PCI».
- Placa base: «Rev X.0x» y otros rellenos del firmware ya no salen como
  revisión, y la cabecera no repite el chipset y el firmware.
- Sistema: un módulo de licencia no compatible con la GPL (ZFS) ya no se
  llama «propietario».
- En Debian, `pnp.ids` se pide con `hwdata`, que lo trae en Debian 12 y 13.

## 0.4-prueba8 (22 de noviembre de 2026)

Con informes de Felix Lara.

El primer DDR2, leído de su chip; el anexo ya no lleva el número de serie de
los módulos DDR2 y DDR3; con pkexec sin agente de polkit se dice cuál
instalar; las gráficas de Intel con su nombre comercial y todas las del bus a
la vista, y sin conexión ya no se toma el bucle local por la red.

### Privacidad

- El anexo del informe ya no lleva el número de serie de los módulos DDR2 y
  DDR3 (la prueba7 lo dejaba en su chip SPD; los de DDR4 y DDR5 ya se
  borraban), ni la lista de bibliotecas del sistema (`ld.so.cache`). Con
  Silux abierto como root, tampoco la tabla SMBIOS en crudo.

### Informe

- El informe completo sale entero en el idioma elegido: la cabecera, el
  diagnóstico, el tipo de firmware («BIOS heredada») y los motivos por los
  que se frena una gráfica iban en español. Lo que no se sabe ya no sale
  como «?».
- Con pkexec instalado pero sin agente de polkit en la sesión (Hyprland,
  Sway, i3…), Silux ya no dice que se canceló la contraseña: dice que falta
  el agente y cuál instalar según el escritorio. El diagnóstico del informe
  dice el paquete de todo lo que falta por un paquete.
- Sin systemd, el aviso de que falta pkexec dice también lo que polkit
  necesita (en Debian y derivadas, libpam-elogind y un agente como lxpolkit),
  y Ajustes lo repite junto a «No disponible».
- Sin logind (runit, sysvinit) el escritorio y la sesión salen de lo que
  deja el gestor de sesiones y de la pantalla; si aun así no se saben, la
  página Sistema lo dice en vez de enseñar un guion.

### Procesador

- La base de la ficha y la del TDP configurado salen en dos filas: un
  portátil configurado con menos TDP enseñaba «Base 900 MHz» con «@ 2.40GHz»
  en el nombre. En un híbrido, cada tipo de núcleo sigue con su base.
- PL1 y PL2 son los que se aplican: el procesador guarda cada límite en sus
  registros y en los del controlador de memoria, y aplica el más bajo. Si
  difieren, se dice el otro. Y se leen en cada muestra: muchos portátiles
  los cambian al enchufar o quitar el cargador.
- El tamaño de cada caché sale con los decimales que hacen falta para que la
  cuenta cuadre: «4 × 1.25 MB», no «4 × 1.2 MB» para 5 MB.
- El encapsulado de los Intel de sobremesa de la segunda a la séptima
  generación (LGA 1155, 1150 y 1151), y «soldado» en los portátiles U e Y y
  en los Atom, Celeron y Pentium de bajo consumo. Si la tabla no lo tiene,
  con permisos se lee de la tabla del firmware.
- Lo que el procesador no publica (el reloj de referencia, el multiplicador,
  la máxima de fábrica) y la preferencia de energía que el driver no ofrece
  ya no salen con guion: se esconden y se dice por qué. Tampoco el consumo
  de un procesador sin contador de energía (un Core 2) ni el chipset de un
  portátil del que solo se conoce el nombre en clave.
- Un procesador anterior a Sandy Bridge (un Core 2) dice que no publica su
  voltaje, en vez de pedir permisos para leerlo.
- Uno de un solo núcleo dice «1 núcleo · 1 hilo», y su reposo ya no sale
  «entre el 77 % y el 77 %».

### Memoria

- La DDR2 se lee de su chip SPD: capacidad, velocidad, temporizaciones,
  fabricante y fecha. Y el tipo lo dice el chip: una BIOS de la época que
  declara DDR para módulos DDR2 ya no los llama DDR.
- Si la BIOS da una velocidad distinta a cada módulo, el aviso dice la del
  más lento, que es a la que van todos.
- Un fabricante que la BIOS escribe con su código JEDEC en hexadecimal
  («80CE») sale con su nombre.
- Dos módulos en dos controladores ya no se llaman los dos «Canal A»: el
  zócalo dice su controlador cuando es lo que los distingue.
- Un voltaje que el SPD confirma ya no dice «según la BIOS».
- La DDR3 se lee de su chip SPD: capacidad, velocidad, temporizaciones,
  voltaje y fabricante, y «DDR3L» cuando el módulo admite 1,35 V. Si los
  módulos están catalogados a velocidades distintas, se dice que van todos a
  la del más lento, también sin permisos.
- Lo que el chip SPD de un módulo no declara se dice al pie de su ficha, sin
  guiones, y la explicación de los perfiles es una frase: el resto, al pasar
  el ratón.
- La ficha de un módulo soldado dice «Soldada a la placa» y por qué se sabe,
  en vez del formato que declara la BIOS.

### Red y Placa base

- El nombre del equipo ya no sale de la versión de la BIOS ni del código de
  plataforma («Acer V1.13»): si hace falta, se toma el nombre del producto.
  Ni de la letra de la serie: «ASUS X550JK», no «ASUS X».
- Sin conexión, Inicio y Red dicen «Sin conexión» en vez de tomar el bucle
  local («lo · 127.0.0.1») por la interfaz principal.
- Una interfaz virtual ya no enseña dirección física, driver, modelo y ranura
  PCI con guiones: se dice al pie de su tarjeta que no tiene tarjeta detrás.
- Los paquetes que el kernel descarta se llaman descartados, no perdidos, y
  los que llegan con error salen aparte.
- La explicación de bytes y bits ya no da cifras que no son las del equipo.
- El chipset de un portátil que lo lleva en el encapsulado del procesador
  sale como tal, y la versión de la BIOS sin los espacios que deja el
  firmware.

### Gráficos

- Las integradas de Intel se llaman por su nombre comercial («HD Graphics
  4600»), de las tablas de Mesa, donde pci.ids solo daba la familia; las
  más antiguas, sin «(primary)».
- Una gráfica que está en el bus PCI sale siempre, también sin driver o con
  uno que no la ofrece como gráfica (vfio-pci), y dice por qué no da datos.
  Inicio nombra también la otra gráfica de un portátil híbrido, aunque
  duerma.
- Lo que una gráfica o su driver no da ya no sale con guion: se esconde y se
  dice al pie de cada tarjeta. Una integrada de Intel no tiene BIOS de video
  propia; una NVIDIA con nouveau no publica relojes, memoria ni sensores, y
  sus fichas de uso, frecuencia y consumo se van.
- La versión del driver de una gráfica con driver libre es la de Mesa, y se
  dice: «amdgpu · Mesa 26.2.6». Cada biblioteca nombra el suyo («radv (Mesa
  26.2.6)», «radeonsi», «rusticl») y la versión del cargador de Vulkan, que
  no es de la tarjeta, ya no sale.
- Una Radeon RDNA 3 o posterior enseña su caché L2 y su Infinity Cache, y
  cada Radeon su juego de instrucciones (gfx1201).
- El límite de potencia dice el que aplica y el de fábrica («340 W · de
  fábrica 330 W»); el rango que admite, al pasar el ratón.
- La BIOS de video de una Radeon dice su versión y su fecha, y bajo
  «Relojes y enlace» hay una sección plegada para expertos: los escalones de
  cada reloj con el que está en uso, el perfil de energía y si OverDrive
  está activado, con cómo activarlo.
- Un ventilador parado dice «parado (0 RPM)» y por qué es normal; las
  unidades de rasterizado se llaman ROPs y la memoria que la gráfica toma
  del sistema, GTT. «Memoria (efectiva)», que repetía el reloj de memoria
  junto a la tasa de datos, ya no sale.

### Batería

- Una batería entre sus dos límites de carga dice «En pausa por su límite de
  carga», no «Retenida en el tope», que solo es cuando ha llegado al de
  parada.
- Una batería que el firmware declara sin nada dentro lo dice en una frase,
  en vez de una página de guiones.

### Almacenamiento

- La vida restante de un pendrive lleva candado sin permisos, como el resto
  de su diagnóstico, en vez de un guion.
- Un disco que no dice su fabricante lo dice al pie de su tarjeta.
- Una partición de intercambio sale como «Intercambio» en la barra, no como
  espacio sin montar.
- Las cabeceras cuentan todas las unidades: un SSD por USB se reconoce por su
  modelo, y la que no dice su tipo se cuenta como «sin tipo conocido».

## 0.4-prueba7 (21 de noviembre de 2026)

Con los informes de la prueba5 y de la prueba6: la memoria dice lo que solo
sabe la BIOS y por qué no se lee el SPD, sin recomendar drivers de más; una
Radeon sin telemetría del firmware ya no se llena de rayas; un pendrive ya
no es un disco duro, y un procesador sin turbo no enseña el suyo.

### Memoria

- Sin el chip SPD, «Catalogado a» y «Voltaje» dicen «según la BIOS» cuando
  solo los da la tabla del firmware: muchas BIOS dejan ahí el voltaje de
  serie aunque un perfil XMP o EXPO suba el real. Y si la memoria va por
  encima de la velocidad más alta de JEDEC de su tipo, se avisa de que su
  voltaje real puede ser otro.
- El motivo de que no se lea el SPD sale una vez, al pie de los módulos, y
  no dos.
- Arreglado: con los permisos dados, lo que faltaba por un driver salía como
  «(necesita permisos)». Ahora se dice que falta el driver, y cuál.
- Arreglado: se recomendaba cargar `ee1004` en equipos sin ningún chip SPD a
  la vista, porque contaban como bus de la memoria los del touchpad. Ahora
  solo cuenta el bus que cuelga del controlador SMBus, el driver que se
  recomienda es el del chip que hay, y sin chip se dice así.
- Una DDR5 de la que solo se puede leer la primera página del SPD (cuando el
  equipo bloquea las escrituras que hacen falta para pasar a las demás)
  enseña lo que hay en ella: el tipo, la velocidad y las temporizaciones de
  JEDEC. El resto se dice bloqueado, y la tabla de la BIOS completa lo que
  puede.

### Procesador

- Un procesador sin turbo ya no enseña «Turbo: —» ni «Máxima (silicio): —»:
  esas filas se esconden y el pie lo dice. Cuando el kernel no lo sabe, lo
  dice la ficha oficial de AMD.
- Los errores de la instrucción que identifica el procesador ya no salen en
  español con la interfaz en inglés.

### Gráficos

- En una AMD, lo que su driver no publica en esa tarjeta (el punto caliente,
  los reguladores, los voltajes del SoC y de la memoria; en una Polaris, casi
  todo eso) ya no sale con raya: se esconde y el pie lo nombra.
- Si el enlace PCIe va a toda velocidad pero con menos líneas de las que
  admiten la tarjeta y la ranura, ya no se atribuye al reposo.
- Inicio nombra cada gráfica por el enlace al que llega, como la cabecera de
  Gráficos: en reposo una NVIDIA de portátil salía «PCIe 1.0 × 8».
- Un límite de potencia con un mínimo de 0 W ya no se presenta como un rango.

### Almacenamiento

- Arreglado: un pendrive salía como disco duro. Por USB el kernel marca casi
  todo como si girara: un dispositivo USB extraíble es memoria flash, y lo
  que no publica (temperatura, horas, escrito) se esconde y se dice.

### Empaquetado

- El AppImage usa el fontconfig y el freetype del sistema: en una
  distribución al día ya no llena la terminal de avisos al arrancar.

### Inicio y Placa base

- Arreglado: al dar permisos con Inicio abierto, la temperatura que
  encabezaba podía quedarse en la de antes en vez de pasar a la más alta.
- «x.x» como versión de la placa, que dejan algunas Gigabyte, es un relleno
  del firmware y no se enseña.

### Idioma

- Con la interfaz en inglés, dos palabras salían en español: la «y» que une
  los tipos de memoria del aviso del SPD y la «instancia» de la fila de
  Vulkan.

### Permisos

- El ayudante con permisos lee cada petición con un tope, en vez de leerla
  entera y mirar después cuánto ocupa. Quien lo tenga instalado verá que hay
  que actualizarlo.

## 0.4-prueba6 (21 de noviembre de 2026)

Con los informes de la prueba5: las gráficas Intel integradas sin saltos ni
ceros, ningún dato de una ventana de tiempo imposible, la interfaz en inglés
sin una palabra en español, y lo que los informes del LOQ y del sobremesa
con Gentoo dejaron por arreglar.

### Cambio que rompe: la salida JSON (`--json`)

Para quien la lee desde un script. Lo que era texto en español pasa a ser
el número o el código que da el propio estándar; el texto se pone al pintar,
en el idioma de quien lee.

- `spd.manufactured` («semana 32 de 2021») pasa a ser `manufactured_year`
  y `manufactured_week`.
- `Edid.made` ya no sale: la fecha va en `year` y `week`.
- `MemoryModule.form_factor` y `MemoryArray.error_correction` son el código
  de SMBIOS (`13` es SODIMM, `11` una fila de chips, `5` ECC de bit único),
  no su nombre. `details` son los números de bit de la tabla 77.
- `MemoryModule.type` ya no vale «Otro» ni «Desconocido» (sale `null`), y
  el tipo 1Fh es `logical-non-volatile`.
- Campos nuevos: `Note.key` y `Note.detail`; `Sensor.device_key`,
  `chip_label`, `group` y `plausible`; `Gpu.package_temp_c`;
  `MemoryModule.in_a_slot`; `Snapshot.failures`, los fallos del propio
  Silux con su traza.

### Consumo

- Arreglado: un consumo imposible entraba en la gráfica, en el máximo y en la
  media (una Iris Xe que gastaba 9 W tuvo un pico de 1336648637.3 W). Ahora
  un vatio negativo o por encima de lo que puede dar la pieza (su PL4, o lo
  que declara RAPL) se descarta, y el informe dice cuántos y con qué números.
  Vale para el procesador y para la gráfica integrada de Intel.
- Arreglado: el consumo del procesador leído con permisos se cronometraba
  antes de leerse, y el ayudante puede esperar hasta 100 ms: con el
  intervalo de un segundo, algún segundo salía hasta un 10 % alto o bajo.
  Ahora se cronometra donde se lee, y no se resta una lectura de sysfs a
  otra del ayudante.
- Arreglado de raíz: todo lo que sale de restar dos lecturas (el consumo
  del procesador y de la gráfica, el uso de cada uno, la red, los discos, el
  tráfico de la memoria y los estados de reposo) pasa por la misma regla. Si
  entre las dos lecturas no ha pasado al menos la mitad del intervalo, o el
  contador ha ido hacia atrás, esa vuelta no da cifra y empieza otra. El
  techo de los vatios imposibles queda detrás, de red.
- Arreglado: la gráfica de la tarjeta de la gráfica en Inicio enseña el uso
  o, sin él, la frecuencia. Una muestra sin uso pintaba megahercios encima
  de los porcentajes; ahora empieza de cero cuando cambia lo que enseña.
- Arreglado de raíz: cada gráfica dibuja una sola serie, con su clave y su
  unidad. Si cambia lo que enseña (otra tarjeta, otro disco, otra interfaz,
  °C o °F, quién encabeza las temperaturas en Inicio) empieza de cero, y un
  valor que no cabe en su unidad (un contador en bruto, milésimas de grado,
  más bytes de los que da el enlace) no entra, ni en la curva de cada
  sensor ni en su mínimo, máximo y media.

### Gráficos

- Arreglado: la frecuencia de una gráfica Intel saltaba cada segundo
  (0, 1050, 0, 450, 1100 MHz con un video 4K60) porque era una lectura
  suelta, y con la gráfica dormida en RC6 se lee 0. Ahora es la media de lo
  que leyó despierta durante el intervalo, y debajo dice cuánto tiempo estuvo
  en reposo.
- Una gráfica dormida dice «en reposo» en la ficha, en la gráfica y en el
  informe, no «0 MHz».
- Una gráfica integrada de Intel no tiene sensor de temperatura propio (i915
  y xe solo lo dan en las dedicadas). Ahora Gráficos enseña la del paquete,
  como «Temperatura del paquete, compartida con la CPU»; nunca como la de la
  gráfica, ni en Sensores ni en el informe. Sin sensor del paquete, como
  antes.
- Los avisos dicen las cosas en lenguaje normal: ni nodos, ni hwmon, ni
  rutas en pantalla. El detalle técnico va al informe, junto a cada dato que
  falta.
- Arreglado: una NVIDIA sin el «modesetting» de nvidia-drm decía «Sin salidas
  de video», y sus salidas funcionan. Ahora dice que el driver no las publica.
- Arreglado: una integrada que ni Vulkan ni OpenGL usan, con otra gráfica que
  sí, decía «Sin bibliotecas gráficas». Ahora dice que no la usan.
- La cabecera de cada gráfica dice el enlace al que llega («PCIe 4.0 × 8»), no
  el del momento: en reposo el enlace baja para gastar menos y se leía como
  una avería. La fila «Enlace» sigue con el de ahora y, al pasar el ratón,
  dice que en reposo es lo normal.
- Arreglado: una NVIDIA sin consumo enseñaba un guion sin motivo. Ahora una
  nota dice que el driver no lo da, y el informe lleva lo que contestó NVML a
  cada forma de pedirlo.

- Una NVIDIA cuyo driver no da el consumo por las vías normales lo saca
  ahora de las muestras de potencia que el driver toma siempre, con su media
  en cada intervalo, como hace `nvidia-smi`. Y enseña su límite de potencia de fábrica y el rango que
  admite.
- Con un driver de NVIDIA que ya no traiga las llamadas antiguas de la
  temperatura y de los motivos de recorte, se usan las que las sustituyen.
- Cuando el driver de Vulkan está instalado y rechaza una gráfica, la fila de
  Vulkan lo dice, con el motivo que dio el driver, en vez de «ni Vulkan ni
  OpenGL la usan».

### Batería

- Justo después de enchufar o desenchufar el cargador, el portátil tarda
  unos segundos en dar la potencia. Mientras, Potencia y Autonomía dicen
  «Calculando…», no un guion ni «0».
- La capacidad sale con la misma cifra en todos los sitios: arriba ponía
  «50 Wh» y debajo «50.5 Wh».
- Con la batería llena o retenida en su tope, Autonomía dice «con el
  cargador», no un guion.
- Arreglado: un portátil con una sola batería, que el kernel llama BAT1, la
  enseñaba como «Batería 2» en Sensores.

### Memoria

- Arreglado: el formato de cada módulo, la corrección de errores y el tipo
  que da la tabla del firmware se guardaban como textos en español y la
  lógica decidía sobre ellos (lo soldado, por «Fila de chips»). Ahora son
  los códigos de la especificación y se nombran al pintar: en inglés ya no
  salen «Fila de chips» ni «ECC de bit único».
- La memoria soldada se reconoce primero por su formato en la tabla del
  firmware («Fila de chips»), aunque su zócalo se llame «ChannelA-DIMM0».
  Con otro formato manda el nombre del zócalo: el T14 declara «SODIMM» su
  memoria soldada.
- Arreglado: el fabricante de un módulo de memoria y el de sus chips salen
  de la lista entera de JEDEC (JEP106BP, más de 2300 fabricantes, de la copia
  de OpenOCD). La de antes tenía 15, y Kingston, Infineon, Elpida y Transcend
  estaban en el sitio equivocado. Un código sin nombre en la lista se dice
  como tal.
- Arreglado: sin permisos, un portátil con memoria soldada decía «8 GB
  instalados · 15.3 GB utilizables»: la soldada no tiene chip SPD y no
  contaba. Ahora no dice cuánta hay instalada, y sí que el resto se sabe con
  permisos.
- Arreglado: con memoria soldada, la nota decía que sus chips, sus perfiles y
  su fecha «no se han podido leer». La soldada no lleva chip SPD, y lo dice.
- Arreglado: el aviso de cargar `spd5118` salía con el módulo ya cargado, y
  hablaba de «los 1 módulos». Si el chip ya tiene su driver no se propone
  nada, y con uno va en singular.
- Arreglado: el tráfico de la memoria decía «este equipo no lo publica»
  cuando el controlador sí publica sus contadores y no se pudieron abrir.
  Ahora sale como error, y el informe lleva el motivo.

- Si el chip SPD de la DDR5 está y leerlo falla, se dice así, con el error
  exacto en el informe: pasa cuando el equipo bloquea las escrituras al SPD
  o cuando el driver no se recupera de una suspensión. Antes solo decía que
  no se había podido leer.

### Procesador

- Arreglado: las cachés de un núcleo sin SMT decían «1 hilos».
- En un híbrido, las cachés de cada nivel van con los núcleos P antes que
  los E.

### Almacenamiento

- Un NVMe cuyo modelo empieza por «SKHynix» es de SK hynix.
- Un disco de platos cuyo SMART no lleva la cuenta de lo escrito ya no
  enseña «Escrito en total: —»: la fila se esconde y el pie lo dice.

### Sensores

- Arreglado: el árbol agrupaba cada aparato por su nombre traducido y
  guardaba así las ramas que se dejan plegadas. Ahora va por una clave del
  aparato que no cambia con el idioma. Las ramas plegadas a mano que tenían
  un nombre traducido (la red, la memoria, la batería) se abren una vez.
- Los nombres del tráfico de red en Sensores («Bajada», «Subida»…) salen en
  el idioma de la interfaz.

### Red

- Arreglado: con la interfaz en inglés, las cabeceras del tráfico y las
  cuatro fichas de arriba salían en español.
- Arreglado: más textos que salían en español con la interfaz en inglés: un
  ventilador parado, la fecha de fabricación de un monitor y de un módulo de
  memoria («semana 16 de 2024»), la frecuencia fija de un procesador, un
  sistema sin nombre y un disco sin particiones montadas. Las dos fechas se
  guardaban ya escritas; ahora son números y se escriben al pintar.

### Sistema

- Con un kernel anterior a Linux 5.15, el mínimo, la página Sistema avisa de
  que puede faltar algún dato sin que se diga por qué. Sistema enseña ya sus
  avisos, también el de un `systemctl`, `kmod` o `xdg-open` que falte.
- En Gentoo, el paquete que falta se nombra con el de Gentoo
  (`dev-libs/opencl-icd-loader` para OpenCL), no con el de las otras cuatro
  familias.

### Informe

- Arreglado: el informe no decía nada de las interfaces virtuales (un túnel
  de WireGuard, los puentes de Docker), que Red enseña plegadas: ahora van
  desplegadas. Y el bucle local conserva su dirección, 127.0.0.1, que no
  identifica a nadie.
- Arreglado: un fallo del propio Silux (un archivo suyo que no está, un
  error al leer entre muestras) salía como «este equipo no lo publica», o
  no salía. Ahora es un error, y el informe lo lista con su traza, sin la
  carpeta personal.
- Arreglado: en el anexo, un disco montado en una ruta con el nombre del
  usuario dentro salía con dos nombres distintos, y al reproducirlo se
  quedaba sin cifras.
- Un espacio de más en «sostenida  · la medida de referencia».

---

## 0.4-prueba5 (21 de noviembre de 2026)

Con lo que trajeron los primeros informes con sus datos en crudo: el XMP de
DDR4, la NVIDIA en Sensores, el SPD de los portátiles con memoria soldada, y
la lista de lo que Silux usa del sistema, que ahora se dice cuando falta.

### Procesador

- Arreglado: con los estados de reposo de la tabla ACPI de la placa (un
  Comet Lake, un Tiger Lake), «C2 es el reposo más hondo de este procesador»
  no era cierto: dice que son los de la placa, con su número de ACPI.
- Arreglado: un procesador sin driver de frecuencia (cpufreq) salía con
  «Frecuencia: —» en todas partes. Ahora la da `/proc/cpuinfo` y, con
  permisos, en los Ryzen y Athlon (Zen), el propio procesador: su P-state,
  y el P0 es el reloj base. Las filas que solo da ese driver se esconden y
  se dice por qué.
- Cambiado: el aviso de que falta la frecuencia ya no dice «Falta un módulo
  del kernel»: puede ser la BIOS (Cool'n'Quiet desactivado) o que el driver
  no haya cargado, y dice eso.
- Arreglado: «Turbo: —» en un procesador sin turbo. Dice que no tiene.
- Arreglado: donde el consumo del procesador pide permisos (casi todos los
  AMD y algunos portátiles Intel), su candado decía «Pulsa el candado» y no
  hacía nada.
- Arreglado: con permisos, en un Intel cuyo kernel guarda el consumo para
  root, solo llegaba el del paquete. Llegan también el de los núcleos, el del
  uncore y el de la memoria.

### Memoria

- Arreglado: el perfil XMP de los DDR4 se leía un byte desplazado y con el
  voltaje mal: unos Team Group de 3200 salían «CL 18, tRP 4, 0,81 V». Se lee
  como lo vende el fabricante (16-18-18-38 a 1,35 V), comprobado con los
  módulos de un probador.
- Arreglado: en un portátil con memoria soldada y un módulo en la ranura, los
  datos del chip SPD del módulo de la ranura (fabricante de los chips, fecha,
  temporizaciones) salían pegados a la memoria soldada, que no tiene ese
  chip.
- Arreglado (se rompió en la prueba2): unos DDR4-3200 con un XMP que esta
  versión no sabe leer salían «Catalogado a 2400» y perdían el aviso de que
  van al máximo del procesador. La velocidad del perfil se lee bien y vuelve a
  contar.
- Arreglado: el chip SPD de un módulo Kingston no daba fabricante: la tabla
  ponía a Kingston en otro banco de códigos JEDEC. Lo enseñó el módulo de
  un ThinkPad.

### Gráficos

- Arreglado: el consumo de una NVIDIA con los drivers recientes (595) salía
  «—»: se pide también como lo indica la documentación de NVML.
- Arreglado: la NVIDIA de un portátil enseñaba «Ventilador: —». Su ventilador
  es del portátil y lo lleva su controlador: no se enseña, y se dice al pie.
- Arreglado: con permisos, una Intel cuyo uso por motor no se pudo leer decía
  que ese uso «ya se está leyendo». Ahora dice lo que pasa con esa gráfica:
  que el kernel no publica sus contadores, o que los publica y no se han
  podido abrir.
  Y si el ayudante se cierra, vuelve a pedir permisos en vez de seguir
  diciendo que el uso se lee.

### Almacenamiento

- Nuevo: al pasar el ratón por «Reservado», en Almacenamiento y en Inicio,
  dice qué es: lo que ext4 guarda para root y las tablas del sistema de
  archivos.
- Arreglado (a medias en la prueba2): lo que ext4 guarda para root (el 5 %)
  contaba como ocupado, y «Reservado» eran solo las tablas del sistema de
  archivos. Un portátil decía «Ocupado 40.6 GB» de unos 17. Ahora va en
  «Reservado», como lo cuenta `df`.

### Sensores

- Arreglado: una NVIDIA con el driver propietario no tenía temperatura,
  consumo ni relojes en Sensores, aunque sí en Gráficos.

### Ajustes y escritorio

- Nuevo: «Gracias a» en Ajustes → Acerca de y en el README, con quien manda
  informes y ha dado permiso para salir.

### Sistema

- Nuevo: si falta algo del sistema que este equipo necesita (`pci.ids`,
  NVML, las bibliotecas gráficas, pkexec, el Python del sistema…), se dice
  en Diagnóstico y en su página, con el paquete de su distribución. La lista
  entera, con lo que da cada cosa, en `docs/dependencias.md`.
- Arreglado: en Debian no se proponía cargar `drivetemp` ni el driver del
  chip SPD: se buscaba `modinfo` en el `PATH` del usuario, y Debian lo deja
  fuera.
- Arreglado: sin los certificados del sistema, buscar una versión nueva
  decía «no hay conexión con GitHub»; ahora dice que faltan los certificados
  y qué paquete los trae.

### Permisos

- El ayudante lee la energía y los contadores de la gráfica y de la memoria
  como mucho cada 100 ms, pida lo que pida el programa: leídos más deprisa
  dejan ver lo que calculan otros procesos (CVE-2020-8694). No cambia nada de
  lo que se ve. Al actualizar, Silux pide actualizar el ayudante.

---

## 0.4-prueba4 (20 de noviembre de 2026)

La prueba3 con un arreglo más, para que la pruebe también quien usa un
sistema sin systemd.

### Sistema

- Arreglado (se rompió en la prueba2): en un sistema sin systemd cuyo
  proceso 1 es `init` (Gentoo con OpenRC, sysvinit) salían con «?» la
  distribución, el kernel, la arquitectura, el escritorio y el sistema de
  inicio. Y si alguno de esos datos no se puede leer, falta ese solo.

---

## 0.4-prueba3 (20 de noviembre de 2026)

Una prueba corta, para que el anexo del informe salga en los equipos de la
gente: en la prueba2 no salió en ninguno de los tres primeros.

### Informe

- Arreglado: el anexo no salió en ninguno de los tres primeros equipos de la
  prueba2. Tomaba por datos tuyos cosas que no lo son o que ya estaban
  tapadas: una puerta de enlace 192.168.1.1, el modelo de un pendrive, el
  identificador de una NVIDIA o un equipo llamado como su marca o como un
  driver («thinkpad»). Ahora solo busca lo que es tuyo, y como palabra entera.
  Si algo no se puede tapar, quita ese archivo y el informe dice cuál y qué
  llevaba; si aun así no puede escribirse, dice qué dato quedaba por tapar,
  nunca el dato.
- Arreglado: un adaptador de red USB se llama como su dirección física
  («enx…»), y esa dirección salía en el informe. Ahora va tapada, como las
  demás.
- Arreglado: la nota que va debajo de una lista («Iris Xe Graphics: no
  publica su temperatura.», «Un disco de platos…») salía pegada a la última
  línea de la lista.

### Sensores

- Arreglado: un portátil con dos puertos USB-C los llamaba igual, y en
  Sensores cada lectura llevaba el nombre del kernel
  («ucsi-source-psy-USBC000:001»). Ahora son «Puerto USB-C 1» y «2», y un
  puerto sin nada enchufado no enseña sus lecturas a cero.

---

## 0.4-prueba2 (20 de noviembre de 2026)

Segunda versión de prueba de la 0.4: lo que se ha arreglado con los primeros
informes de la prueba1, y un informe que acaba con los datos en crudo del
equipo.

### Procesador

- Arreglado: un procesador que no está en la tabla salía con el nombre en
  clave, la tecnología y el encapsulado de otro solo porque coincidía la
  familia. El virtual de QEMU salía «Xeon (Cranford) · 90 nm».
- Cambiado: en una máquina virtual el procesador no se busca en la tabla: lo
  que declara lo decide el hipervisor. No salen nombre en clave, tecnología
  ni encapsulado, la ficha dice por qué y no se pide el informe para
  completarlo.
- Arreglado: en un procesador híbrido (Intel de 12.ª en adelante), la L3 que
  comparten los núcleos P y E se contaba dos veces: un i5-12450H decía
  31.7 MB de caché en total en vez de 19.7.
- Arreglado: en un híbrido, «núcleos» debajo de la temperatura era la media
  de los núcleos P solos; ahora es la de todos.

### Máquinas virtuales

- Cambiado: dentro de una máquina virtual no se pide permiso para nada que
  no tiene: el voltaje del procesador, los módulos de memoria o la salud de
  los discos, que el hipervisor se inventa. Tampoco se culpa a la placa del
  SMBus, del chipset o del controlador de memoria.
- Arreglado: el disco virtual de QEMU salía «HDD» y «disco SMR». Es
  «Virtual», sin temperatura, horas ni desgaste que enseñar.
- Arreglado: la VGA de QEMU se llamaba «Gráfica 0» y su ficha era una lista
  de rayas. Se llama «QEMU Standard VGA» y dice al pie lo que una gráfica
  emulada no tiene; del monitor virtual no salen tamaño ni fecha.
- Arreglado: el título de Placa base decía «Placa base» cuando el firmware
  no la nombra. Sale el equipo («QEMU Standard PC (i440FX + PIIX, 1996)»), y
  la página dice que es una máquina virtual. Los dispositivos PCI salen
  «emulados», no «en el procesador» ni «en la placa».
- Arreglado: con BIOS heredada, el arranque seguro decía «no se puede leer»;
  no existe, y se dice al pie.
- Nuevo: Cachés avisa de que las cachés de un procesador virtual las declara
  el hipervisor.

### Actualizaciones

- Nuevo: en Ajustes, el canal: «Estable» o «Pruebas». Con «Pruebas» se
  ofrecen también las versiones de prueba; sin elegir, una versión de prueba
  sigue las pruebas (quien tiene la prueba2 recibe la prueba3 con «Buscar
  ahora») y una final, las finales. Una prueba recibe su final en los dos.
  La prueba1 no tiene canal y no ve la prueba2: esta se descarga a mano.

### Textos

- Arreglado: textos en inglés o en crudo de los primeros informes: el chasis
  «Notebook», el sensor «Composite» de un NVMe, los aparatos de Sensores
  «spd5118», «Red (iwlwifi_1)» y «Alimentación · ucsi-source-psy-…» (que
  además repetía el «Puerto USB-C»), «QEMU Virtual version 2.5+» por QEMU
  Virtual CPU, «Cargando (Super I/O)» y «1 paquetes perdidos».
- Arreglado: en Sensores, los núcleos de un procesador con más de nueve
  canales salían desordenados («Núcleo 8, 12, Paquete, 20…, 0, 4»).
- Cambiado: a un portátil ya no se le propone `sensors-detect` para buscar un
  Super I/O: sus ventiladores los lleva el controlador del equipo.

### Informe

- Nuevo: el informe completo acaba con un anexo, los datos en crudo que Silux
  ha leído del equipo para escribirlo, con lo mismo tapado que el resto. Con
  él, lo que falla en tu equipo se puede reproducir en las pruebas de Silux
  sin pedirte nada más. Desde la ventana tarda un par de segundos en
  prepararse, y «Guardar…» espera a que esté. Lleva lo que se lee sin
  permisos; `--short` y `--sections` no lo llevan.
- Arreglado: el volcado de un equipo para las pruebas (el de
  `tools/volcar_equipo.py`, que es el del anexo) no se escribía si había
  enchufado un aparato USB de fabricante «Generic» o «Realtek»: tomaba el
  nombre por un dato tuyo y luego lo encontraba en el sonido y en la red.
- Arreglado: con el AppImage compat (Python 3.10), ese volcado no recogía lo
  que se lee de cierta manera (entre otras cosas, dónde están los chips de la
  memoria) y podía despertar la gráfica dedicada dormida de un portátil al
  hacerlo.
- Arreglado: en un equipo llamado como su marca («lenovo» en un Lenovo), el
  informe anónimo cambiaba la marca por «silux-pc» en los nombres de los
  sensores. El nombre del equipo se sigue tapando.
- Arreglado: el informe hecho desde la ventana justo después de «Dar
  permisos» salía sin el consumo del procesador, aunque el equipo lo diera:
  se quedaba con la primera lectura, y ese dato sale de restar dos. Ahora se
  rehace también con la segunda.

### Sistema

- Arreglado: con OpenRC (Gentoo) el sistema de inicio salía «init», y el pie
  de Arranque decía que systemd «no ha contestado» en un sistema sin
  systemd. Sale «openrc», y el pie dice que esos tiempos los mide systemd.
- Arreglado: sin gestor de arranque conocido, el pie decía «Gestor de
  arranque no lo publica».
- Cambiado: «Revisión SMBIOS» se llama «Revisión de la BIOS», que es lo que
  es, y el «0.0» de relleno de SeaBIOS no se enseña.
- Arreglado: la lista de vulnerabilidades se titulaba «Las mitigadas» y traía
  también las que no lo están; y las que ni el kernel sabe («Unknown») no
  se contaban en ningún lado. Se cuentan aparte, «Sin saber».
- Arreglado: con el AppImage, los programas del sistema que lanza Silux
  heredaban sus bibliotecas. En Debian 13, con el compat, `systemctl` no
  arrancaba y faltaban los tiempos de arranque; y abrir la carpeta de las
  pruebas podía abrir el gestor de archivos con el Qt del AppImage.

### Memoria

- Arreglado: la cabecera decía «3200 MT/s · al máximo del procesador» de una
  memoria que iba a 2933: ahora dice a cuánto va.
- Arreglado: el fabricante de unos módulos Team Group salía «04EF», el código
  que escribe la BIOS de MSI. Se traduce, y Team Group entra en la tabla.
- Arreglado: con un perfil XMP en la tabla, la nota decía «Estos módulos no
  traen perfiles rápidos». Y un perfil con un voltaje imposible (0,81 V en
  una DDR4) no se enseña: la nota dice que el módulo trae XMP y que esta
  versión no sabe leerlo con seguridad.

### Almacenamiento

- Arreglado: un Kingston A400 decía «Escrito en total: 33.4 MB» tras casi
  diez mil horas: cuenta en GiB, y se leía como si contara sectores. La
  unidad de cada contador sale ahora de la base de datos de discos de
  smartmontools, con el modelo entero del disco (el del sistema viene
  cortado a 16 letras).
- Cambiado: si lo escrito en total da menos de lo que el disco tiene
  guardado, no se enseña ni eso ni lo leído, y se dice por qué.
- Arreglado: «Sin montar» contaba lo que el sistema de archivos se reserva en
  las particiones montadas (el 5 % de ext4 para el administrador): un
  portátil con todo montado decía «Sin montar 8.6 GB». Va aparte, como
  «Reservado»; la barra de cada disco reparte igual que la de arriba, y lo
  que no llega al 1 % no se cuenta.

### Gráficos

- Arreglado: una gráfica cuyo driver no da versión decía «i915 None» en la
  cabecera.
- Arreglado: el monitor virtual de QEMU se llamaba «Red Hat, Inc. QEMU
  Monitor»: un fabricante que no está en la lista también pierde la forma
  jurídica.
- Arreglado: la dedicada de un portátil, dormida, decía «Falta un driver» y
  salía «en el procesador» en la tabla PCI. Dice que está en reposo.
- Arreglado: la ficha de una NVIDIA tenía una veintena de rayas. Lo que NVML
  no publica en una GeForce, o lo que una NVIDIA no tiene, se esconde y se
  dice al pie.
- Arreglado: una RTX 4060 de 8 GB salía con 8.2 GB: Vulkan suma la ventana
  de la BAR a la memoria, y manda la cifra de NVML.
- Arreglado: la versión del driver de NVIDIA perdía un cero («595.104.2» en
  vez de 595.104.02), y la fila de OpenGL no la decía.
- Arreglado: el OpenGL por software (llvmpipe) daba su versión de Mesa como
  la del driver de la tarjeta; ahora dice que dibuja el procesador.

---

## 0.4-prueba1 (20 de noviembre de 2026)

Versión de prueba de la 0.4: lo que sigue es lo que traerá, para probarlo antes.


La versión de los permisos y del aspecto nuevo. Un candado donde falta un
dato por permisos, y un aviso que explica qué se gana al darlos antes de
pedir la contraseña. Una sección nueva, Dispositivos; Placa base y Sistema
ganan datos nuevos, y las páginas se ordenan para que cada dato salga una
vez.
Funciona con Linux 5.15 o posterior, y lo que un kernel más antiguo no
publica se dice con la versión que lo trae.

### Antes de actualizar

- En Sensores, los relojes y el uso de cada hilo se llaman «CPU 0», «CPU 1»…
  como en la página del procesador, y no «Core #0». Si tienes guiones que
  leen el CSV grabado o `--sensors` por esos nombres, hay que cambiarlos.
- `--page` con una sección que tu equipo no tiene (Batería en un sobremesa)
  termina con código 2 en vez de guardar la captura de otra página.
- Lo que se fuerza por la línea de órdenes (tema, densidad, tamaño de letra,
  tamaño de ventana) vale solo para esa vez: ya no se queda guardado en tus
  preferencias.
- El color de acento es uno solo, el ámbar de la marca, y deja de estar en
  Ajustes. Si habías elegido otro, la interfaz vuelve al ámbar. La opción
  `--accent` desaparece: un guion que la pase termina con error.
- El ayudante instalado se quita desde Ajustes, con «Quitar el
  ayudante…», y sirve también si usas el AppImage.
- Instalar el ayudante ya no tiene botón propio en Memoria y Almacenamiento
  («No volver a pedirla»): se ofrece dentro de «Qué hace esto».
- La página Sistema ya no enseña el uso de la memoria: está entero en
  Memoria, en «Desglose del uso».
- «Encendido desde», en Sistema, y el campo `boot_time` del JSON pasan a
  año-mes-día («2026-11-17 18:15»), como la fecha de la BIOS.
- En Sensores, las ramas que nunca abriste o cerraste a mano vuelven a
  seguir la regla: una rama larga que tuvieras abierta («Relojes · 16») nace
  cerrada otra vez hasta que la abras.
- La cabecera de `--report` es una lista («- **Kernel:** …») y no una
  tabla: si un guion la leía como tabla, hay que cambiarlo.

### Permisos

- Cambiado: «Qué pasa al dar permisos» dice lo mismo en cuatro frases cortas.
- Nuevo: «Quitar el ayudante…» en Ajustes, si lo instalaste.
  Antes había que copiar una orden `sudo rm`.
- Nuevo: un candado donde falta un dato por permisos, en vez del mismo guion
  que lleva lo que no se sabe. Pulsarlo los pide.
- Nuevo: Inicio avisa de lo que falta por permisos, con nombre («Salud de
  los discos», «Voltaje del procesador»), y con cuatro salidas: «Dar
  permisos», «Qué hace esto», «Ahora no» y «No volver a mostrar».
- Nuevo: «Qué hace esto» cuenta, antes de pedir la contraseña, qué lee el
  ayudante, que solo lee, cuánto dura y quién pide la contraseña.
- Nuevo: sin el ayudante instalado, dar permisos abre antes «Qué pasa al dar
  permisos», que avisa de que la ventana de la contraseña dirá que se va a
  ejecutar `python3` como administrador, y recomienda instalar el ayudante.
- Cambiado: con el ayudante instalado, la ventana de la contraseña dice
  «Silux necesita permiso para leer datos del hardware reservados al
  administrador: memoria, discos, voltaje, consumo y uso de la gráfica. Solo
  lee, no cambia nada.», en español o en inglés. Si lo instalaste antes, el
  programa ofrece actualizarlo.
- Arreglado: la ventana se quedaba congelada mientras el sistema pedía la
  contraseña.
- Arreglado: la página abierta se pone al día sola cuando cambian los
  permisos o se enchufa o se quita algo.
- Arreglado: un dato que falta por otro motivo ya no dice «requiere
  permisos», y ningún texto culpa al equipo de lo que es un permiso.
- Arreglado: «Cancelar» en la ventana de la contraseña cancela. Antes salía
  otra vez, y no se vuelve a pedir hasta que pulses tú.
- Arreglado: tras cancelar, los botones de permisos de Gráficos se quedaban
  en «Esperando autorización…».
- Cambiado: «Instalar el ayudante (recomendado)» no promete que deje de
  pedirse la contraseña. Con él, la ventana de la contraseña dice
  en tu idioma qué se lee y no sale el aviso previo; la contraseña se sigue
  pidiendo al dar permisos.
- Nuevo: con un ayudante instalado de otra versión, Inicio, los avisos, los
  candados y la barra de abajo lo dicen, con «Actualizar el ayudante».
- Cambiado: Ajustes, con el ayudante instalado y leyendo, dice «Ayudante
  instalado y leyendo».

### Inicio

- Nuevo: tres tarjetas más: Temperaturas, con cada cifra junto a lo que
  mide, Red y Placa base. Cada una lleva a su sección.
- Arreglado: Inicio y la página CPU daban dos temperaturas distintas del
  mismo procesador en el mismo momento (33 °C y 30 °C).
- Arreglado: el titular de Temperaturas cambiaba de pieza por décimas de
  grado.
- Arreglado: con permisos, la tarjeta de Memoria decía «31.3 GB ·
  Desconocido» si el primer zócalo de la placa estaba vacío.
- Arreglado: decía que una gráfica integrada «usa 11.6 GB de la RAM».
- Arreglado: el nombre de la tarjeta de red salía cortado por abajo cuando
  ocupaba dos líneas.
- Arreglado: la tarjeta Gráfica enseña la que está trabajando (la dedicada
  en un equipo para jugar) y no la primera de la lista, que en un portátil
  suele ser la integrada. Lo mismo la temperatura y la imagen para compartir.

### Procesador

- Nuevo: cuánto descansa el procesador: qué parte del tiempo pasan sus hilos
  en cada estado de reposo (C1, C2, C6…).
- Nuevo: en Intel, los límites de potencia PL1 y PL2 a la vista, también sin
  permisos.
- Nuevo: sin permisos, el voltaje lleva un candado en vez de un guion.
- Nuevo: el nodo de fabricación de los procesadores que las demás tablas
  nombran sin nodo (un Panther Lake, «Intel 18A») sale de las tablas del
  programa `cpuid` de Todd Allen.
- Nuevo: el nombre en clave, el nodo y el encapsulado de los AMD que libcpuid
  no tiene salen de la tabla oficial de amd.com (744 modelos), y de ahí
  también el nodo o el encapsulado que libcpuid no sabe.
- Arreglado: el encapsulado de algunos AMD salía mal: un Ryzen 5 2400G o un
  Ryzen 7 8700G de sobremesa salían con uno de portátil, y los Threadripper
  con el del servidor. Ahora manda la ficha de AMD de ese modelo.
- Nuevo: los Intel que la tabla de libcpuid todavía no tiene (Panther Lake,
  Wildcat Lake, Nova Lake, Diamond Rapids) salen con su nombre en clave, que
  se toma del kernel Linux. El nodo y el encapsulado siguen diciendo que no
  están en la tabla de esta versión.
- Arreglado: un procesador nuevo podía salir con el nombre de uno antiguo
  que solo compartía la familia y el modelo base: un Panther Lake salía
  «Atom (Cedarview)».
- Cambiado: con un procesador que la tabla de esta versión no conoce, el
  nombre en clave, el nodo y el encapsulado dicen «no está en la tabla de
  esta versión» en vez de un guion, y el aviso pide el informe en vez de
  mandar a regenerar la base de datos. Todo lo que da el propio procesador
  sale igual.
- Arreglado: la frecuencia de cada hilo es la que el procesador ha dado de
  verdad en el último intervalo, no la última que pidió el sistema.
- Arreglado: la gráfica de frecuencia se medía contra un techo equivocado y
  se quedaba en una barra vertical o recortaba las muestras.
- Arreglado: con el contador de energía parado, el consumo salía «0 W». Ahora
  se explica por qué no hay cifra.
- Arreglado: en AMD salía «núcleos 3,7 W» con el paquete a 64 W: ese contador
  es de un solo núcleo. No se enseña, y se dice.
- Arreglado: en los Ryzen que publican dos temperaturas (Tctl y Tdie) se
  enseñaba la que lleva sumado un margen para los ventiladores; ahora, Tdie.
- Arreglado: en AMD sin `amd-pstate`, «Máxima (silicio)» daba una frecuencia
  que no era un techo de nada. Sale sin dato y con su aviso, que con un
  kernel anterior al 5.17 dice que es por el kernel.
- Arreglado: la ficha de temperatura decía «núcleos» en procesadores que solo
  tienen un sensor para todo el encapsulado.
- Arreglado: sin sensor propio del procesador, su temperatura se tomaba de
  una zona del firmware que marca siempre lo mismo (27.8 °C).
- Arreglado: en una ventana estrecha, la especificación del procesador pasa
  a dos líneas en vez de cortarse.
- Nuevo: en los Intel, la ventana de tiempo de PL1 y PL2 («65.0 W · ventana
  de 28.0 s») y cuántas veces se frenó por temperatura desde el arranque.
- Cambiado: un procesador que no está en la tabla ya no repite «no está en la
  tabla de esta versión» en tres filas: lo dice el aviso de abajo.
- Arreglado: en un Ryzen de dos chiplets con V-Cache en uno (7950X3D,
  9950X3D), la página CPU enseñaba una sola L3 de 32 MB; ahora «96 MB +
  32 MB», con qué CPU lleva cada una al pasar el ratón.

### Cachés

- Nuevo: la latencia de cada nivel, después de medirla en Memoria.
- Arreglado: la página no se pintaba.

### Memoria

- Nuevo: el título dice la memoria instalada y la utilizable: «16 GB
  instalados · 15.4 GB utilizables». La instalada sale de los módulos; sin
  permisos, de su SPD si se lee.
- Nuevo: si los módulos van al máximo oficial de memoria del procesador, no
  se avisa de que van «por debajo de su velocidad» ni se sugiere activar
  XMP. El máximo sale de las fichas de AMD (de los Ryzen 3000 a los 9000,
  según cuántos módulos y de cuántos rangos) y de las de Intel que hay en la
  tabla (ver «Limitaciones conocidas»).
- Nuevo: en un procesador anterior a Nehalem (2008), la página dice que la
  velocidad de la memoria la decide el chipset.
- Nuevo: sin permisos, la velocidad real, el banco y el zócalo de cada módulo
  llevan un candado: están, y se ven al dar permisos.
- Cambiado: las fichas se llaman «Módulo 1», «Módulo 2», con permisos y sin
  ellos; el zócalo va en su campo. Y no se dice cuántos zócalos tiene la
  placa ni cuántos quedan libres: el firmware de muchas placas declara
  zócalos que no existen.
- Arreglado: una velocidad de memoria sale con el nombre de su grado en todas
  las generaciones: un DDR2-667 ya no sale «666 MT/s», ni una LPDDR5-5500
  «5466 MT/s».
- Arreglado: algunas latencias de DDR4 y de los perfiles XMP salían un ciclo
  por debajo de la real (un CL23 como CL22).
- Arreglado: sin permisos, la cabecera decía «a 3200 MT/s» como si fuera la
  velocidad a la que va la memoria; es la del catálogo del módulo, y ahora lo
  dice: «catalogados a 3200 MT/s».
- Arreglado: cuando el SPD no se lee, se dice por qué: si es la placa, con
  su motivo; si falta un driver, con candado, porque se arregla dando
  permisos.
- Arreglado: el aviso que proponía `acpi_enforce_resources=lax` para leer los
  módulos no decía el riesgo. Ahora lo dice, y que no merece la pena solo por
  ese dato.
- Arreglado: el fabricante del módulo se llama igual venga del SPD o de la
  tabla del firmware («Crucial», no «Crucial Technology»).
- Arreglado: que los módulos no traen perfiles rápidos se decía tres veces.
- Arreglado: en una placa que repite el nombre de sus zócalos (Gigabyte),
  dos módulos salían como «DIMM 1» y dos huecos como «DIMM 0». Ahora «Canal
  A · DIMM 1», «Canal B · DIMM 1».
- Arreglado: al dar permisos desde Memoria, las tarjetas de los módulos no
  aparecían hasta cambiar de página y volver.
- Arreglado: la medida de la memoria pedía páginas grandes y en Fedora no
  las tenía: la latencia de la RAM salía unos 10 ns más alta.

### Gráficos

- Nuevo: en «Relojes y enlace», los errores que ha contado el enlace PCIe de
  la tarjeta desde el arranque (AER): corregidos, no fatales y fatales.
- Nuevo: en «Consumo y temperaturas», el límite de consumo de fábrica de la
  tarjeta y entre qué valores se puede poner (amdgpu); si el de ahora está
  por encima, el globo dice que alguien lo ha subido.
- Arreglado: en una integrada de Intel, «Tomada del sistema 11.6 GB» era lo
  que el driver podría tomar, no lo que toma. Ahora dice «hasta 11.6 GB».
- Nuevo: el bloque «Ahora mismo» junta en tres barras la memoria de video
  ocupada, el consumo y el uso del bus, cada una con su cifra.
- Nuevo: en una integrada de Intel, las frecuencias del silicio (máxima y
  mínima), el reposo RC6, el uso de cada motor y, en las generaciones que lo
  publican, por qué se frena.
- Nuevo: la tabla de códecs de video marca lo que la tarjeta acelera y lo
  que no, sin depender del color.
- Nuevo: en «Ahora mismo», cada gráfica tiene una barra por motor que deja
  medir, integrada o dedicada: «Render / 3D» y el video. En AMD el video es
  una sola barra, «Video (codificar y decodificar)», porque ver y grabar van
  por el mismo motor y el driver da una cifra; en NVIDIA, decodificar y
  codificar van aparte; en Intel, además, mejora de video y copia, con un
  candado sin permisos. Lo que el driver de tu gráfica no publica se dice
  al pie.
- Cambiado: la dedicada de un portátil que está en reposo no se despierta
  para leerla. Gráficos dice «En reposo» y lo último que se supo, y no se le
  pregunta nada (ni su enlace, ni sus sensores, ni NVML) hasta que algo la
  use.
- Nuevo: sin permisos, el uso y el consumo de una gráfica Intel, y el uso de
  cada motor, llevan un candado.
- Cambiado: lo que una integrada no tiene (memoria propia, reguladores,
  ventilador) no sale con guion: se esconde y se nombra al pie en una frase.
  Si a una integrada de Intel no le queda nada propio en «Consumo y
  temperaturas», esa tarjeta se va.
- Arreglado: la temperatura de una gráfica que no la publica salía con un
  guion en Gráficos, en Sensores y en Inicio.
- Arreglado: el monitor se llama por su marca («Gigabyte AORUS FO27Q2») y no
  por la razón social del fabricante, que además cortaba la resolución en la
  tabla de pantallas. Su tamaño sale de sus milímetros: uno de 27 pulgadas ya
  no dice 26.6" ni 27.2".
- Arreglado: el ensamblador de la tarjeta sale por su marca: «PowerColor» y
  no «Tul Corporation / PowerColor».
- Arreglado: un identificador único todo a ceros ya no se enseña.
- Arreglado: «en reposo» en vez de «0 MHz» cuando el motor gráfico duerme.
- Arreglado: en una APU de AMD, el consumo de todo el procesador salía
  como el de la gráfica, y la temperatura del SoC como «Punto caliente».
  Ahora no se enseñan, y se dice por qué al pie.
- Arreglado: en una APU de AMD con un kernel anterior al 6.10, el uso del
  video salía cien veces mayor (0,45 % como 45 %).
- Arreglado: cualquier Arc decía «PCIe 1.0 × 1». Su enlace no se puede leer
  con seguridad y no se enseña.
- Arreglado: una Arc con el driver `i915` junto a una integrada enseñaba el
  uso de la integrada. Con `xe`, decía que no publica su temperatura, y la
  publica.
- Arreglado: en «Ahora mismo», el fondo de las barras cambiaba de largo
  según las cifras de la derecha. Ahora cada cifra tiene reservado el ancho
  de lo más largo que puede decir, y nada se mueve.
- Arreglado: la página parpadeaba cada segundo y se movía todo lo que hay
  por debajo de «Relojes y enlace»: unas filas que no tocan se enseñaban y
  se volvían a esconder con cada muestra. Ahora una muestra nueva solo
  cambia las cifras, y la página gasta menos de la mitad al recibirla.
- Arreglado: el uso de una gráfica AMD saltaba de un segundo a otro (de 85 %
  a 42 % jugando a lo mismo) porque era una lectura suelta. Ahora es la
  media del intervalo, como la que da MangoHud.
- Arreglado: la telemetría de AMD en su formato 1.0 se leía con las
  posiciones de otro, y salían cifras creíbles y falsas. Ahora se dice que
  ese formato no se interpreta.

### Almacenamiento

- Nuevo: lo que se ve del TRIM de cada unidad y, con permisos, el
  diagnóstico completo de cada disco.
- Nuevo: sin permisos, la temperatura de los discos SATA, las horas, lo
  escrito y la vida restante llevan un candado.
- Arreglado: un disco de platos ya no enseña «Vida restante».
- Arreglado: un NVMe decía «Conexión: NVME».
- Arreglado: en una ventana estrecha, la tabla de unidades se salía por la
  derecha; ahora recorta el modelo del disco y deja las cifras.

### Red

- Arreglado: la tarjeta de red empieza por su marca («Realtek RTL8111…»),
  también en Inicio y en Placa base.
- Arreglado: el tipo de interfaz sale traducido; la tabla dice 0 perdidos en
  vez de un guion; y se ve cuál de MB/s y Mb/s está elegido.
- Nuevo: las interfaces virtuales (Docker, máquinas virtuales, VPN) van
  plegadas debajo de las físicas.
- Arreglado: el dúplex salía «full».

### Dispositivos

- Arreglado: el micrófono de una cámara se llama así en Sonido, en vez de
  ser un «Audio USB» más.
- Arreglado: la cabecera del árbol USB es como la de las demás tablas.
- Arreglado: la cabecera dice cuántas tarjetas de sonido hay en total, no
  «de sonido» al lado de los dispositivos USB; y el árbol USB no enseña
  columnas vacías cuando no se saben marcas ni modelos (con `--anonymous`).
- Nuevo: sección nueva con lo enchufado por USB (en árbol, colgando de su
  concentrador, con su velocidad), las tarjetas de sonido, las cámaras y el
  adaptador Bluetooth.
- Arreglado: enchufar o quitar un USB con la página abierta podía cerrar el
  programa.

### Placa base

- Nuevo: los dispositivos PCIe, con su enlace actual y máximo, y lo que la
  plataforma tiene activado: IOMMU, virtualización, Above 4G Decoding, chip
  de sensores y códec de sonido.
- Nuevo: un dispositivo que `pci.ids` aún no conoce se nombra por su marca,
  su clase y su identificador: «Intel, audio HD (8086:f0c8)».
- Arreglado: en una placa AMD, el chipset salía «FCH LPC Bridge». Ahora,
  «AMD X570».
- Arreglado: una placa Gigabyte suelta se titulaba «Gigabyte -CF».
- Arreglado: la fecha de la BIOS salía en el orden del firmware, mes/día/año;
  ahora «2025-10-28».
- Arreglado: los fabricantes salen por su marca («MSI», «Gigabyte») y no por
  su razón social, y ningún «Desconocido» del firmware llega a la pantalla.

### Sistema

- Nuevo: si el kernel está «contaminado» (tainted) y por qué: un módulo de
  fuera del kernel, uno sin firmar, un aviso, un OOPS…
- Nuevo: la línea de arranque del kernel, con lo que identifica al equipo
  tapado (los UUID de los discos, los volúmenes cifrados, el nombre o la
  dirección): no llega ni a la ventana, ni al informe, ni a un volcado.
- Nuevo: las vulnerabilidades del procesador y sus mitigaciones, el
  intercambio (con lo que comprime zram), el gestor de arranque y la versión
  de Mesa.
- Nuevo: cuánto tarda cada fase del arranque (firmware, cargador, kernel,
  initrd y espacio de usuario) y el total, con cualquier gestor de arranque:
  con GRUB, el firmware y el cargador salen de la tabla del firmware y el
  resto de systemd.
- Nuevo: lo que falta porque el kernel es anterior al dato se dice así: «Tu
  kernel (5.15) no publica esto; existe desde Linux 6.11».
- Arreglado: los miles se separan con un espacio fino, igual en español que
  en inglés: las horas de un disco ya no salen «4.136 h», que parecían
  cuatro horas con decimales.
- Nuevo: «Kernel contaminado» dice qué módulos lo contaminan.

### Sensores

- Nuevo: lo que no tiene actividad nace plegado: los ventiladores a 0 RPM
  («Ventiladores parados · 3») y las interfaces de red sin tráfico.
- Nuevo: lo que dos drivers leen del mismo chip sale una vez. En una
  Gigabyte, seis temperaturas de placa en vez de doce.
- Nuevo: la curva del último minuto ocupa todo el ancho.
- Arreglado: las tensiones y temperaturas que el chip de la placa numera sin
  decir qué miden lo dicen al pie, en vez de parecer nombres; y las zonas del
  firmware que marcan siempre 16.8 °C o 27.8 °C van apagadas y dicen que no
  son una medida.
- Arreglado: «Paquete» y «Núcleo N», no «Package id 0» y «Core N».
- Arreglado: en una ventana estrecha, la cabecera se salía por la derecha.
- Nuevo: «Cargar el módulo» avisa antes de que eso sí cambia el sistema, qué
  módulo carga y cómo deshacerlo.

### Rendimiento

- Arreglado: «Renombrar» y «Borrar» del historial son pequeños y van a la
  altura de su fila.
- Nuevo: botón «Borrar las de otra escala», para quitar de una vez las
  pruebas que ya no se pueden comparar con las de ahora.
- Arreglado: una prueba medida con otra escala decía «—» donde va la
  puntuación; ahora dice con qué escala se midió y por qué no puntúa.
- Arreglado: «Borrar el historial» borraba el archivo y dejaba las pruebas a
  la vista hasta reabrir el programa.
- Arreglado: un historial estropeado impedía abrir la ventana y generar el
  informe.
- Arreglado: «mejor o peor que la vez anterior» comparaba la suma de las
  medidas en crudo, no la puntuación que se ve.
- Arreglado: dos pruebas de la misma duración podían darse por distintas,
  según cuánto tardara en acabar la última operación.

### Ajustes y escritorio

- Nuevo: «Ver y guardar el informe…» en Ajustes enseña el informe completo
  antes de guardarlo, el mismo que `--report`, y pide ahí los permisos que
  falten; el texto se pone al día al darlos. Antes guardaba el corto, sin
  enseñarlo. Y en GitHub, la plantilla de issue «Mi CPU y placa» para
  mandarlo.
- Cambiado: la primera vez Silux sale en el idioma del sistema: en español
  si el sistema está en español, y en inglés en cualquier otro caso. Antes
  salía siempre en español. Lo elegido en Ajustes sigue mandando.
- Nuevo: el AppImage se actualiza solo, con un clic. Apagado de serie: Silux
  no se conecta a nada si no lo pides. En Ajustes, «Buscar ahora» o «Buscar
  actualizaciones al iniciar»; si hay una versión nueva, el botón «Actualizar
  a …» la baja de GitHub, comprueba su suma SHA-256 y sustituye el AppImage.
  Solo ofrece versiones publicadas, no las de prueba: quien tenga la
  0.4-prueba1 recibirá la 0.4.
- Arreglado: un `settings.json` que no es un objeto JSON impedía abrir la
  ventana, y un solo campo con un valor raro devolvía todas las
  preferencias a las de serie. `"fluid_charts": "false"` encendía el
  movimiento fluido.
- Nuevo: Ajustes reordenado en grupos (General, Apariencia, Muestreo,
  Permisos, Integración con el escritorio, Compartir e informes, Acerca de),
  con interruptores en vez de casillas.
- Cambiado: la versión se enseña «0.4»; el tercer número sale solo en una
  versión de arreglos («0.4.1»). `--version` y el informe la siguen dando
  entera.
- Nuevo: «Integración con el escritorio» pone Silux en el menú de
  aplicaciones con su icono, y si quieres un acceso en el escritorio, sin
  pedir permisos. Desde el AppImage, la entrada apunta al AppImage; desde el
  código, va aparte, como «Silux (desarrollo)», para no pisar la otra.
- Arreglado: la ventana se presentaba con el icono del tema y no con el del
  programa.
- Arreglado: Ajustes hablaba de «las 53» banderas cuando la página CPU
  cuenta las de tu procesador.
- Arreglado: «Buscar ahora», y cualquier botón que se queda esperando,
  movían la página.
- Cambiado: con una versión de prueba, la búsqueda dice «No hay ninguna
  versión más nueva» y no «Tienes la última versión (0.4.0rc1)».
- Cambiado: «Acerca de» dice de dónde sale cada cifra de la tabla de
  procesadores y con qué Python y qué Qt corre esta copia.
- Cambiado: «Ver y guardar el informe…» lo enseña formateado.

### Aspecto

- Cambiado: el nombre es siempre «Silux», con mayúscula.
- Cambiado: la cifra de las fichas grandes empieza a la izquierda, donde su
  etiqueta, con la unidad pegada detrás.
- Nuevo: aspecto renovado. Tarjetas más limpias, títulos discretos, cifras en
  la misma letra que el resto y una barra lateral con un icono por sección.
- Nuevo: logo propio, una «S» dibujada como una pista de circuito sobre una
  ficha ámbar. Es el icono de la ventana, del menú y del AppImage, y
  sustituye al dibujo de lupa de la barra lateral.
- Nuevo: las páginas están reordenadas para que lo que se mira vaya arriba y
  cada dato salga una vez. Lo que se consulta una vez va plegado y a un clic:
  los identificadores de la gráfica, la identificación CPUID, el firmware y
  los sectores de cada disco, el desglose del uso de memoria.
- Nuevo: con «Movimiento fluido» (Ajustes › Apariencia), también las
  barras se mueven en vez de saltar: la de cada motor, la memoria, los
  discos, el uso de cada hilo. Llegan a su dato en menos de dos décimas de
  segundo desde donde estén, y la cifra de al lado cambia en el acto.
- Nuevo: lo que tiene arreglo (un permiso, un módulo por cargar) y sus
  candados van en azul; el ámbar queda para lo seleccionado y lo que se
  pulsa.
- Nuevo: en una ventana grande, las tablas reparten sus columnas y Placa
  base y Sistema ponen sus tarjetas en una fila.
- Arreglado: las filas que no existen en tu equipo ya no salen con guion: el
  enlace PCIe de un disco SATA, la versión de una distribución que no la
  tiene, la dirección de una tarjeta de red sin cable. Se dice al pie cuáles
  son.
- Arreglado: en las barras de Inicio, Memoria y Almacenamiento no se sabía
  qué color era cada cosa, y la caché no se distinguía del fondo; usaban azul
  y amarillo, que parecían avisos, y ahora son tonos del acento.
- Arreglado: las tablas se veían como un bloque negro dentro de su tarjeta,
  cortaban con puntos suspensivos textos que cabían y sus títulos quedaban
  lejos de las filas.
- Arreglado: las gráficas de las fichas tienen su eje de lado a lado desde
  que se abren, y la cifra del punto más alto ya no se monta sobre la curva.
- Arreglado: la explicación que sale al pasar el ratón por un dato se perdía
  al cambiar la ventana de tamaño.
- Arreglado: en las fichas grandes, la unidad saltaba a un lado cada vez que
  la cifra ganaba o perdía un dígito («9 %» a «10 %»), y a veces la fila de
  fichas entera. Ahora cada cifra tiene reservado su ancho y va pegada a su
  unidad.
- Arreglado: en Almacenamiento, los candados de lo que falta por permisos se
  quitaban y se volvían a poner cada segundo.
- Arreglado: la barra de estado decía una lista de fuentes internas y un
  número de datos sin permisos que no coincidía con el de Inicio.
- Arreglado: la barra lateral cortaba «Almacenamiento» en compacto, y «Qué
  pasa al dar permisos» abría demasiado pequeño.
- Arreglado: con un ayudante de permisos de una versión anterior instalado,
  Memoria y Almacenamiento salían cortadas por la derecha en una ventana
  estrecha.
- Arreglado: el contorno de los interruptores salía borroso.

### Línea de órdenes

- Arreglado: el informe se lee mejor: los avisos van como cita con su título,
  los valores de los sensores dicen de qué columna son, las notas de varias
  líneas no se pegan, los desplegables dicen su valor y no se cuelan las
  columnas que la ventana esconde («Concentrador · concentrador»).
- Arreglado: `--report ''` y una sección de `--sections` que no existe dan
  un error que dice qué pasa, en vez de seguir sin avisar.
- Nuevo: `--report` escribe el informe completo: todo lo que enseña cada
  página, tal y como lo enseña, sin el nombre del equipo, ni direcciones, ni
  números de serie. Pide los permisos al empezar (`--without-permissions`
  para no pedirlos). `--sections cpu,board` lo limita a esas páginas y
  `--short` da el corto de antes. En un procesador donde Qt no arranca sale
  el corto, y lo dice.
- Nuevo: `--help` en el idioma de la interfaz, con ejemplos. Con el AppImage,
  `--help` explica también cómo usar la terminal y el informe.
- Cambiado: las opciones van en inglés, cada una con su versión en español
  que también vale (`--informe`, `--sensores`, `--anonimo`…). La de la
  ventana `--anonimo` se llama ahora `--anonymous`, y los tamaños de letra
  de `--font-scale` son normal, large, larger y largest.
- Nuevo: `--samples N`, para que `--screenshot` capture con las gráficas
  llenas.
- Cambiado: el informe empieza con la versión como la dice la ventana
  («0.4-prueba1») y una lista, no una tabla sin cabecera.

### Privacidad

- Nuevo: de lo enchufado por USB no se lee nunca el número de serie, ni la
  dirección del adaptador Bluetooth. Con `--anonymous` y en el informe, cada
  dispositivo dice qué clase de cosa es y a qué velocidad va, no su marca.
- Arreglado: con `--anonymous`, dos tarjetas de red distintas salían con la
  misma dirección física.
- Cambiado: tu carpeta personal sale como «~» (los ajustes, la copia de
  desarrollo, el informe guardado): una captura ya no lleva tu nombre de
  usuario.
- Arreglado: lo que corre como administrador se busca por su ruta absoluta
  y corre con un Python aislado, y el instalador nunca escribe a través de un
  enlace ni en una carpeta que no sea solo de root.
- Arreglado: los iconos que dibuja Silux ya no van a una carpeta de nombre
  fijo en /tmp, donde otro usuario del equipo podía dejar los suyos.

### AppImage y paquete

- Arreglado: con el AppImage de la 0.3, la ventana podía cerrarse sola al
  cambiar de forma (al dar permisos, al conectar un disco o un USB). Era Qt
  6.11 con Python 3.10, y ninguno de los dos AppImage lo lleva ya. Si
  instalas desde el código con Python 3.10 o 3.11, se pide Qt 6.10 o
  anterior.
- Cambiado: el AppImage normal lleva Python 3.14 y Qt 6.12 (antes, 3.10 y
  6.11). Funciona también con glibc 2.34, así que entran RHEL 9, Rocky 9 y
  Alma 9. Pesa 53 MB en vez de 43 y arranca antes: la ventana, un 15 %. El
  `-compat` sigue con Python 3.10 y Qt 6.9.
- Cambiado: los dos AppImage dejan fuera el plugin de Qt para servir la
  ventana por VNC, que se llevaba dentro una pieza de glibc (`libresolv`).
  Pesan 1,4 MB menos.
- Arreglado: los AppImage y el paquete llevan la licencia de Silux y los
  avisos de libcpuid y CPU-X, de donde sale la tabla de procesadores, como
  piden sus licencias. En Ajustes, «Acerca de» dice qué datos son de cada uno
  y el botón «Avisos de licencia» los enseña enteros.
- Arreglado: el AppImage salía sin los iconos de la barra lateral ni la
  marca.
- Arreglado: fuera del AppImage, instalado con pip, el programa salía sin sus
  textos: la interfaz enseñaba claves como `cpu.card.clocks`.
- Nuevo: el README también en inglés.

### Limitaciones conocidas

- El máximo oficial de memoria de cada procesador cubre los Ryzen de las
  series 3000 a 9000 (salvo once que AMD no publica en ninguna ficha) y, de
  Intel, solo las generaciones 10.ª y 11.ª y el i7-12700K. En los demás no se
  compara la velocidad de la memoria con el máximo.
- Los límites de potencia de AMD (PPT, TDC y EDC) no se leen.
- Gráficos está probado con una Radeon dedicada (amdgpu) y una integrada
  Intel (i915). NVIDIA, el driver `xe` de Intel, nouveau y `radeon` están
  escritos sin haberlos visto en un equipo real.
- Una Arc no enseña su enlace PCIe y, con `i915`, tampoco su uso: leer su
  contador pide un cambio en el ayudante de permisos que está propuesto.
- Que la dedicada de un portátil no se despierte está escrito con el código
  del kernel, sin un portátil con dos gráficas delante.
- En un procesador ARM, la página CPU está escrita sin haberla probado.
- El perfil XMP de un módulo DDR4 puede salir un grado por debajo del suyo
  (un DDR4-3600 como 3200).
- Dos discos del mismo modelo pueden mezclar su temperatura en Sensores.
- No hay navegación por teclado.

## 0.3 (16 de noviembre de 2026)

### Antes de actualizar

- Las pruebas de rendimiento guardadas con la 0.2.0 se quedan sin puntuación,
  porque la escala cambia (v6). Siguen en el historial; para tener cifra hay
  que repetirlas.
- La puntuación sale ahora de dos de las cinco cargas: el resumen
  criptográfico y la compresión pesada. Las otras tres dependían de la zlib de
  cada distribución; se siguen enseñando, pero no puntúan.
- Si diste permisos permanentes con la 0.2.0, pulsa «Actualizar el ayudante
  del sistema»: el de la 0.2.0 se instalaba por un camino que otro programa
  podía aprovechar para colar algo como administrador.
- La sección «Benchmark» se llama «Rendimiento»: en los guiones,
  `--page Benchmark` pasa a ser `--page Rendimiento`.

### Memoria

- Nuevo: ancho de banda de la RAM y latencia de cada nivel de caché, con el
  botón «Medir».
- Nuevo: cuánto tráfico mueve la memoria en este momento, en los Intel (con
  permisos).
- Arreglado: velocidades que no existen, como «2700 MT/s» en un DDR4-2666, y
  el aviso falso de «por debajo de su velocidad» que encendían.
- Arreglado: con módulos de dos velocidades, el consejo para la BIOS pedía
  algo imposible.
- Arreglado: zócalos con el mismo nombre, zócalos vacíos con tarjeta propia y,
  sin permisos, numerados con un número que no era el de la placa.
- Arreglado: un ThinkPad con dos módulos bien repartidos decía «canal único».

### Procesador

- Nuevo: el voltaje del núcleo en la ficha de CPU, en AMD e Intel (con
  permisos).
- Nuevo: dentro de una máquina virtual, el programa lo dice y nombra el
  hipervisor.
- Arreglado: el consumo seguía pidiendo permisos después de darlos.

### Gráficos

- Nuevo: punto caliente, voltajes y motivos de recorte en las Radeon
  integradas recientes, como la 740M.
- Nuevo: si la telemetría de una tarjeta viene en un formato que aún no se
  sabe leer, se dice cuál es y va al informe.
- Arreglado: una RTX 3050 decía tener 16 núcleos CUDA.
- Arreglado: una gráfica integrada enseñaba la memoria del sistema como si
  fuera VRAM propia.

### Batería

- Nuevo: sección de Batería en los portátiles, con salud, ciclos, autonomía y
  topes de carga.
- Arreglado: la batería salía dos veces en el árbol de sensores, y un rango de
  0 a 100 % se enseñaba como un tope puesto.

### Rendimiento

- Nuevo: la prueba vigila lo que hace el resto del equipo mientras mide, no
  solo antes de empezar.
- Arreglado: la puntuación premiaba tener poca caché.

### Interfaz

- Nuevo: una imagen del equipo para pegar en un chat, desde Inicio o Ajustes.
- Nuevo: el aviso de que falta un permiso lleva el botón para darlo, y lo que
  no tiene arreglo va en gris en todas las páginas.
- Arreglado: un equipo de marca se titulaba con un código interno de placa,
  como «Lenovo 316C» en un ThinkCentre M80q.
- Arreglado: en los Intel, el árbol de sensores empezaba por el disco.
- Arreglado: Rendimiento y Ajustes se cortaban por la derecha en una ventana
  estrecha.
- Arreglado: `--page` con un nombre de sección que no existe guardaba la
  captura de otra página; ahora da error.

### Privacidad

- Arreglado: el informe anónimo y las capturas con `--anonimo` dejaban ver el
  nombre del equipo dentro de los nombres de red y de sensores, y las
  interfaces con un nombre puesto a mano; ahora salen como «interfaz1»,
  «interfaz2»…
- Arreglado: las capturas anónimas enseñaban los números de serie de monitores
  y batería y los puntos de montaje de las memorias USB.

### AppImage

- Arreglado: el de la 0.2.0 no arrancaba en algunos escritorios X11; le
  faltaban siete bibliotecas gráficas.
- Arreglado: en un procesador demasiado antiguo, explica qué pasa y qué versión
  descargar en vez de cerrarse con «Instrucción ilegal».
- Arreglado: en ese mismo caso, `--report` funciona; el aviso salía en inglés
  con el sistema en español y mandaba a una ruta que no existía.
- Arreglado: fuera del AppImage, instalado con pip en Python 3.10 o 3.11, el
  programa se cerraba con PySide6 6.12.0.

---

## 0.2 (30 de agosto de 2026)

Primera versión con número propio. Hasta aquí todo se llamó 0.1.0, así que
esta entrada recoge lo que ha cambiado desde entonces.

### Ojo al actualizar

- **Las puntuaciones guardadas antes de esta versión se quedan sin cifra.** La
  escala con la que se calculan cambió, y una puntuación medida con la anterior
  no significa lo mismo que una de ahora: ponerlas en la misma tabla enseñaría
  una diferencia que no existe. Las pruebas siguen en el historial con sus
  medidas y sus condiciones; lo que no sale es su puntuación. Para volver a
  tenerla hay que repetir la prueba.

### Nuevo

- **Una puntuación que se puede comparar con la de otro equipo.** Cada carga se
  mide contra lo que da en una pieza de referencia, así que las cinco pesan lo
  mismo. Antes la cifra la decidía una sola carga y no servía fuera del propio
  equipo.
- **El programa dice si tu equipo rinde como se espera de esa pieza**, cuando
  hay medidas suficientes de ese mismo procesador.
- **La interfaz habla inglés**, y se cambia de idioma sin reiniciar.
- **Un clic en un valor lo copia**, en las fichas y en las tablas. Se copia el
  texto entero, no el recortado con puntos suspensivos.
- **Se puede grabar la sesión a un CSV**, fila a fila.
- **Buscador en el árbol de sensores**, y las ramas abiertas se recuerdan.
- **Los mejores núcleos salen marcados**: el firmware publica lo bien que salió
  cada núcleo de la oblea y hasta ahora no lo enseñaba nadie en Linux.
- **Los recortes de la gráfica dicen desde cuándo**: medio segundo contra el
  límite de potencia es normal; un minuto contra el térmico, no.
- **El informe lleva la puntuación** y las condiciones en que se midió.
- **El informe se ha completado** y ahora sirve para revisar casi todo sin
  necesidad de capturas: los discos con sus contadores de salud (faltaban
  enteros), los sensores con su nombre y su valor uno a uno, el SPD de la
  memoria con sus perfiles XMP, las ranuras de la placa y con qué compilador se
  hizo el kernel. Sigue sin publicar el nombre del equipo, las IP, las MAC, los
  números de serie ni las rutas de las particiones.
- **El AppImage se reparte en dos**: el normal y uno compatible con
  procesadores anteriores a 2008 (Intel) o 2011 (AMD).
- **Cada copia dice de qué commit salió**, para que una captura se pueda situar
  en el tiempo.

### Arreglado

- **La prueba de rendimiento daba cifras que bailaban un 5 % sin motivo.** Era
  una de las cinco cargas, que alternaba entre dos velocidades según cómo le
  cayera la memoria. Cambiada por otra que mide lo mismo sin ese sorteo: ahora
  dos pruebas seguidas del mismo equipo se llevan un 1 %.
- **La medida de un solo hilo salía penalizada**, y con ella la comparación
  entre un núcleo y todos: un procesador de ocho núcleos decía escalar catorce
  veces, que no es posible.
- Un **Ryzen 5 5600G** se identificaba como un Ryzen 9 PRO.
- Una **RTX 4060** decía tener 24 núcleos CUDA en vez de los que tiene.
- Las **fichas de disco** enseñaban los nombres de los campos y ningún dato.
- La **ficha de la gráfica** salía entera a guiones cuando el driver no
  contestaba, incluso sin el nombre de la tarjeta.
- Las **salidas de vídeo que la carcasa no trae** ocupaban una fila cada una,
  todas a guiones.
- Los **dos chiplets de un Ryzen X3D** se contaban como uno, y enseñaban la
  caché grande como si fuera la de todo el procesador.
- El **AppImage no arrancaba en procesadores anteriores a 2008**.
- El **AppImage se llevaba módulos de Python sin sus bibliotecas**, así que dos
  de las cargas de la prueba reventaban en muchas distribuciones.
- Los **colores de los sensores** no llegaban a la pantalla: el árbol salía
  entero del mismo gris, sin el rojo de lo que se pasa de vueltas.
- **Dejó de pedir la contraseña en cada arranque.**
- Varias cosas seguían **en español con la interfaz en inglés**.
- El **informe** enseñaba nombres internos en la lista de sensores
  (`cat.temperature`) en vez de «temperaturas».
