[English](README.md) · **Español**

<h1 align="center"><img src="silux/ui/assets/silux.svg" width="110" alt=""><br>Silux</h1>
<p align="center">Silux enseña qué hardware tiene un PC con Linux y qué está haciendo: procesador, memoria, gráficas, discos, red, batería y sensores.<br>Hace lo que en Windows hacen CPU-Z, GPU-Z y HWMonitor, en un solo programa, y cuando no puede leer un dato te dice por qué.</p>
<p align="center"><a href="https://github.com/rcv11x/silux/actions/workflows/appimage.yml"><img src="https://github.com/rcv11x/silux/actions/workflows/appimage.yml/badge.svg" alt="CI"></a> <a href="https://github.com/rcv11x/silux/releases/latest"><img src="https://img.shields.io/github/v/release/rcv11x/silux?label=release&color=B04E0C" alt="Última versión"></a> <a href="https://github.com/rcv11x/silux/releases"><img src="https://img.shields.io/github/downloads/rcv11x/silux/total?label=descargas&color=B04E0C" alt="Descargas"></a> <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-B04E0C" alt="Licencia: GPL-3.0-or-later"></a></p>
<p align="center"><a href="https://github.com/rcv11x/silux/releases/latest/download/silux-x86_64.AppImage"><img src="capturas/es/download.svg" alt="Descargar"></a></p>
<p align="center"><sub>¿PC o sistema antiguo? <a href="#descargar">Mira cuál te toca</a> · <a href="https://github.com/rcv11x/silux/releases">Todas las versiones</a></sub></p>

![El inicio de Silux](capturas/es/inicio.webp)

| CPU | Cachés |
|:---:|:---:|
| ![CPU](capturas/es/cpu.webp) | ![Cachés](capturas/es/caches.webp) |
| **Placa base** | **Gráficos** |
| ![Placa base](capturas/es/placa.webp) | ![Gráficos](capturas/es/graficos.webp) |
| **Almacenamiento** | **Sensores** |
| ![Almacenamiento](capturas/es/almacenamiento.webp) | ![Sensores](capturas/es/sensores.webp) |
| **Prueba de procesador** | **Prueba de memoria** |
| ![Prueba de procesador](capturas/es/prueba-cpu.webp) | ![Prueba de memoria](capturas/es/prueba-memoria.webp) |

## Qué hace

- El hardware: procesador, cachés, placa base, memoria, gráficos, almacenamiento, red, dispositivos, batería y sistema
- Sensores con su mínimo, máximo y media, y un registro en CSV
- Prueba del procesador: renderiza una escena, comprueba cada cuadro y da una puntuación que se compara entre equipos (experimental)
- Prueba de memoria: la latencia de cada nivel de caché y de la RAM, y el ancho de banda (experimental)
- Prueba de disco, comparada con fio (experimental)
- Español e inglés, y la terminal: el volcado, JSON, los sensores y el informe
- Compartir el resultado de la prueba de disco y de la de memoria como imagen
- Elegir un disco en las gráficas de lectura y escritura de Almacenamiento

## Descargar

Silux es rolling release: cada versión se llama por el día en que sale (2026.12.26), y la [última](https://github.com/rcv11x/silux/releases/latest) es la que hay que usar ([descarga directa](https://github.com/rcv11x/silux/releases/latest/download/silux-x86_64.AppImage)). Trae tres AppImage:

| Archivo | Cuál |
|---|---|
| `silux-x86_64.AppImage` | Este: casi cualquier PC. Un procesador desde 2008 en Intel o desde 2011 en AMD, y Ubuntu 22.04, Debian 12, RHEL 9 o más nuevo. |
| `silux-x86_64-compat.AppImage` | Para procesadores más viejos (Core 2, Atom anteriores a 2013, Athlon II, Phenom II, Llano, Bobcat) o sistemas más viejos (Ubuntu 20.04, Debian 11). Con un procesador viejo, el normal te lo dice; con un sistema viejo no, así que baja este directamente. |
| `silux-aarch64.AppImage` | Experimental. Raspberry Pi y otros equipos ARM de 64 bits, con un sistema de 64 bits: Debian 11, Ubuntu 20.04 o más nuevo. Probado por ahora en una Raspberry Pi 3 B+, una Orange Pi 5 Pro y un Snapdragon X Plus. Para saber cómo es tu sistema, `getconf LONG_BIT` tiene que decir 64: en Raspberry Pi OS de 32 bits no funciona. |

Los dos primeros son para PC con procesador Intel o AMD, y el tercero, solo para ARM. El que no es no se abre, y en la terminal Linux solo dice «Formato de ejecutable incorrecto» («Exec format error»): baja el de tu equipo.

```
chmod +x silux-x86_64.AppImage
./silux-x86_64.AppImage
```

En un servidor o un sistema mínimo puede necesitar FUSE, unas bibliotecas gráficas para el informe completo y `sudo` para los datos que solo ve el administrador: [en un servidor](docs/uso.md#en-un-servidor).

Avisa cuando hay una versión nueva: al abrirse pregunta a GitHub por la última, sin mandar nada de tu equipo. Se puede apagar en Ajustes, y solo se actualiza cuando pulsas el botón.

Lo otro que manda, solo cuando pulsas «Enviar» en el informe: el informe anónimo que ves en esa ventana me llega a mí, y queda en mi servidor y en un canal privado de Discord. No se guarda tu IP.

<sub>El normal pide glibc 2.34 o posterior, y el compat y el de ARM, glibc 2.30 o posterior, todos con [Linux 5.15](docs/kernel.md) o posterior. En qué procesadores funciona cada uno: [compatibilidad](docs/compatibilidad.md). La terminal, el informe y cómo ejecutarlo desde el código: [uso](docs/uso.md).</sub>

## Hoja de ruta

- [ ] Grabar una sesión: empezar, pausar y parar
- [ ] La última hora en Sensores, y un modo bandeja
- [ ] Una prueba de la gráfica
- [ ] Los límites de potencia de AMD (PPT, TDC, EDC)
- [ ] Que ARM deje de ser experimental, probado en más equipos (por ahora, una Raspberry Pi 3 B+, una Orange Pi 5 Pro y un Snapdragon X Plus)

## Cómo se hace Silux

Soy rcv11x, desarrollador de Python, y Silux es mi proyecto. Lo desarrollo con ayuda de IA, sobre todo Claude Code, que escribe buena parte del código. Yo decido qué se hace y reviso cada cambio antes de que entre.

Cada cambio pasa miles de tests automáticos, contra el hardware grabado de decenas de equipos reales, y cada versión se prueba en hardware de verdad, el mío y el de los testers, antes de publicarla.

## Gracias

A quienes mandan informes: con ellos Silux se prueba en equipos que no son los nuestros. Aquí sale quien ha dado permiso, y lo mismo en «Acerca de Silux», dentro de la aplicación.

<!-- thanks:start -->
- Anianin27
- Erziok
- Felix Lara
- jwpitr
- widecoocaa23_
<!-- thanks:end -->

## Donadores

Si Silux te sirve, puedes [invitarme a un café en Ko-fi](https://ko-fi.com/rcv11x). Quien quiere salir con su nombre sale aquí, y en «Acerca de Silux», dentro de la aplicación.

<!-- donors:start -->
<!-- donors:end -->

## Más

- [Uso](docs/uso.md): la terminal, el informe para avisar de un fallo, cómo ejecutarlo desde el código y lo que necesita permisos de administrador.
- [Compatibilidad](docs/compatibilidad.md): qué AppImage, y el hardware en el que se ha probado Silux.
- [Lo que usa del sistema](docs/dependencias.md), [lo que falta](docs/pendientes.md) y [los cambios de cada versión](CHANGELOG.md).
- En inglés: [la arquitectura en corto](ARCHITECTURE.md), [cómo contribuir](CONTRIBUTING.md) y [cómo avisar de un problema de seguridad](SECURITY.md). El resto de `docs/` está en español, empezando por la [arquitectura](docs/arquitectura.md).

## Licencia

GPL-3.0 o posterior: [LICENSE](LICENSE). La tabla de procesadores lleva datos de libcpuid y CPU-X; sus avisos, en [THIRD_PARTY_NOTICES.md](silux/db/THIRD_PARTY_NOTICES.md).
