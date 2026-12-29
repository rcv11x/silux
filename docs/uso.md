[English](usage.md) · **Español**

# Uso

Cómo se abre Silux, qué hace en la terminal, cómo mandar un informe cuando algo
falla y qué datos necesitan permisos de administrador. Qué AppImage elegir está en
[compatibilidad](compatibilidad.md).

## Abrirlo

```
chmod +x silux-x86_64.AppImage
./silux-x86_64.AppImage
```

Funciona con [Linux 5.15](kernel.md) o posterior. En una Raspberry Pi u otro
equipo ARM de 64 bits el archivo es `silux-aarch64.AppImage`, todavía
experimental, y todo lo de abajo es igual con su nombre.

En KDE, el archivo enseña el logo de Silux si está instalada libappimage (en
Arch y derivadas, `sudo pacman -S libappimage`).

## Lo que necesita permisos de administrador

Algunos datos, como los módulos de memoria, la salud de los discos o el
voltaje, solo los puede leer el administrador. Silux los pide al pulsar un
candado y explica antes qué va a leer. Leer no cambia nada. Lo que sí cambia
el sistema (cargar un módulo del kernel, dejar los permisos instalados) lo dice
antes de hacerlo.

## Desde el código

Con [uv](https://docs.astral.sh/uv/), que trae Python 3.10 o posterior y
PySide6:

```
git clone https://github.com/rcv11x/silux.git && cd silux
uv run --extra gui python -m silux.ui.app
```

## En la terminal

```
./silux-x86_64.AppImage --cli                 # todo el hardware, por pantalla
./silux-x86_64.AppImage -s -w                 # los sensores, cada segundo
./silux-x86_64.AppImage -j                    # todo en JSON
./silux-x86_64.AppImage --cpu-test --duration 300
                                              # la prueba de procesador, la Estándar
./silux-x86_64.AppImage --help                # todas las opciones, también las de la ventana
```

Desde el código, lo mismo con `uv run python -m silux.cli`.

En una terminal, `--cpu-test` enseña cómo va la prueba y, al acabar, los puntos,
cómo se midió, si entra en la comparación y tus pruebas anteriores. Ctrl+C la
cancela y deja la terminal como estaba.

Con `--json`, o si la salida va a un archivo o a otro programa, el resultado
sale en JSON. Al final van los puntos (`score`) y si entra en la comparación
(`comparable`) o por qué no (`not_comparable_why`). Mientras mide, dice cómo va
por la salida de errores, así que `--cpu-test > prueba.json` guarda solo el
resultado.

### Que el tabulador complete las opciones

`--completion` escribe el autocompletado para bash, zsh o fish. Guárdalo una
vez, donde lo busca tu intérprete, y abre otra terminal:

```
# bash (necesita el paquete bash-completion)
mkdir -p ~/.local/share/bash-completion/completions
./silux-x86_64.AppImage --completion bash \
    > ~/.local/share/bash-completion/completions/silux-x86_64.AppImage

# fish
mkdir -p ~/.config/fish/completions
./silux-x86_64.AppImage --completion fish \
    > ~/.config/fish/completions/silux-x86_64.AppImage.fish

# zsh
mkdir -p ~/.local/share/zsh/site-functions
./silux-x86_64.AppImage --completion zsh \
    > ~/.local/share/zsh/site-functions/_silux
```

En zsh hace falta además esta línea en `~/.zshrc`, antes de la de `compinit`
(con Oh My Zsh, antes de la que lo carga):

```
fpath=(~/.local/share/zsh/site-functions $fpath)
```

Completa también las páginas de `--page` y las secciones de `--only`, una
detrás de otra separadas por comas. Si cambias el nombre del AppImage, repítelo
con el nuevo: el autocompletado va por el nombre del archivo.

## En un servidor

En un equipo sin escritorio, Silux se usa desde la terminal. Si el sistema es
mínimo, como el de muchos servidores, le pueden faltar tres cosas:

- **FUSE**, que es lo que usa la AppImage para abrirse. Sin él no arranca y
  dice «No suitable fusermount binary found». Instálalo (`sudo apt install
  fuse3` en Debian y Ubuntu) o pídele a la AppImage que se extraiga antes de
  arrancar, poniendo `--appimage-extract-and-run` delante de las demás
  opciones:

  ```
  ./silux-x86_64.AppImage --appimage-extract-and-run --cli
  ```

- **Las bibliotecas gráficas**, solo para el informe completo. `--cli`, `-j` y
  los sensores funcionan sin ellas, pero `--report` y `--send` sacan el
  informe corto y lo dicen («Faltan las bibliotecas gráficas del sistema»).
  Para el completo, en Debian y Ubuntu:

  ```
  sudo apt install libgl1 libegl1 libfreetype6 libfontconfig1 libdbus-1-3
  ```

- **pkexec**, que es lo que pide la contraseña para leer lo que solo ve el
  administrador (los módulos de memoria, el voltaje, el diagnóstico de los
  discos). Sin escritorio no suele estar. Ejecuta Silux con `sudo` y tendrá
  esos datos sin pedirlos:

  ```
  sudo ./silux-x86_64.AppImage --send
  ```

## Si algo falla

```
./silux-x86_64.AppImage --report informe.md
```

O desde la ventana: Ajustes → «Enviar mi informe…» te lo enseña primero.
Desde ahí eliges:
- **Enviar**: me manda el informe, anónimo, y lo guardo en mi servidor y en
  un canal privado de Discord. No se guarda tu IP. Te da un número para
  citarlo si preguntas por él.
- **Guardarlo** y adjuntarlo en un
  [issue](https://github.com/rcv11x/silux/issues) (con la plantilla
  [«Enviar tu informe»](https://github.com/rcv11x/silux/issues/new?template=send-your-report.yml)).
- **Pegarlo** en el canal #silux-app-chat del Discord de UniversoLinux.

No se envía nada hasta que pulsas «Enviar». Puede pedir la contraseña para
leer también lo que solo ve el administrador. Al final lleva los datos en
crudo que ha leído, que sirven para reproducir tu equipo en las pruebas de
Silux. No lleva el nombre del equipo, ni direcciones, ni números de serie.

Silux apunta lo que le falla en `~/.local/share/silux/silux.log`, también si se
cierra de golpe. Se abre en «Acerca de Silux» → «Abrir el registro». No se
envía ni va dentro del informe: si hace falta, cópialo tú. Silux tapa tu
nombre, el del equipo, las direcciones y los números de serie, pero no los
nombres de tus carpetas y archivos: échale un vistazo antes de compartirlo.
Con `--verbose`, la terminal enseña todo eso según pasa.
