#!/usr/bin/env python3
"""Prueba el actualizador de punta a punta, sin publicar ninguna release.

    python3 tools/probar_actualizador.py VIEJO.AppImage NUEVO.AppImage

VIEJO es el AppImage que se actualiza (uno con el actualizador: el de
`build_appimage.py --container` o el del CI); NUEVO, cualquier otro AppImage
de silux, que se publica como una 2099.1.1 de mentira. Hace falta mitmproxy
(`uv tool install mitmproxy`), que hace de GitHub (`actualizador/github_falso.py`):
redirige `/releases/latest` a la página de la versión, contesta el SHA256SUMS
y la descarga, la pasa por una redirección a objects.githubusercontent.com
como GitHub, y corta con un 403 todo lo demás. Nada sale a la red de verdad.
Su modo `limite`, a mano, contesta como GitHub cuando limita las consultas.

Para cada caso, una copia de VIEJO en una carpeta temporal, con su entrada
de menú, y la ventana sin pantalla dentro del Python del propio AppImage
(`actualizador/conductor.py`): «Buscar ahora», «Actualizar» y «Reiniciar»,
contestando que sí. Los casos:

- bien: queda NUEVO en la misma ruta, ejecutable, y es lo que corre tras
  reiniciar; la entrada de menú sigue apuntando ahí, y lo que ha bajado es el
  archivo de su clase (el normal, el `-compat` o el de ARM);
- sha-mal: el SHA256SUMS no casa: se avisa y VIEJO no se toca;
- http: la descarga se redirige a http://: se corta y VIEJO no se toca;
- solo-lectura: la carpeta no se puede escribir: solo se da el enlace;
- sin-arm: solo con uno de ARM, en un ARM: la versión ha salido sin él. Se
  dice que no hay para este equipo, y no se baja nada, tampoco el de x86.

En un ARM hace falta que VIEJO sea el que se publica, y no uno de prueba, que
nunca se actualiza. El CI lo hace en cada construcción con los tres
(`.github/update-itself.sh`), y sin eso no hay de qué hacer la release.

Sale con código 1 si algún caso no da lo que debe.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from silux import updates  # noqa: E402

AQUI = pathlib.Path(__file__).resolve().parent / "actualizador"
PUERTO = 8089


def version(appimage: pathlib.Path) -> str:
    salida = subprocess.run([str(appimage), "--version"], capture_output=True, text=True)
    return salida.stdout.strip().splitlines()[-1] if salida.stdout.strip() else ""


def downloaded(asked: list[str]) -> set[str]:
    """The AppImages among what was asked for, by their name: each is asked
    for twice, at github.com and where that one sends."""
    return {url.rsplit("/", 1)[1] for url in asked if url.endswith(".AppImage")}


def its_own_file(said: str, asked: list[str]) -> bool:
    """Whether a copy, by what its `--version` says, took the AppImage of its
    kind and no other: the normal one doesn't open where the compat one is
    needed, and here both are the same file."""
    return downloaded(asked) == {updates.asset_name(said.rstrip(")"))}


def nothing_for_arm(log: list[str], asked: list[str], untouched: bool) -> tuple[bool, str]:
    """Whether a copy for ARM said there is nothing for it, and downloaded
    nothing, not even another's."""
    downloads = sorted(downloaded(asked))
    said = next((line for line in log if line.startswith("Ajustes dice:")), "sin respuesta")
    return (untouched and bool(asked) and not downloads and "encuentra: elsewhere" in log,
            f"{said}; baja: {', '.join(downloads) or 'nada'}")


def caso(nombre: str, viejo: pathlib.Path, nuevo: pathlib.Path, raiz: pathlib.Path,
         confdir: pathlib.Path) -> tuple[bool, str]:
    modo = "bien" if nombre == "solo-lectura" else nombre
    base = pathlib.Path(tempfile.mkdtemp(prefix=f"silux-actualizar-{nombre}-"))
    app = base / "app"
    app.mkdir()
    destino = app / updates.FILES[updates.architecture_of(viejo)][0]
    shutil.copy2(viejo, destino)
    antes = hashlib.sha256(destino.read_bytes()).hexdigest()
    if nombre == "solo-lectura":
        app.chmod(0o555)
    proxy = subprocess.Popen(
        ["mitmdump", "--set", f"confdir={confdir}", "-p", str(PUERTO), "-s",
         str(AQUI / "github_falso.py"), "--set", f"modo={modo}", "--set", f"nuevo={nuevo}"],
        stdout=open(base / "proxy.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(3)
    usr = raiz / "usr"
    entorno = dict(
        os.environ, PYTHONHOME=str(usr), PYTHONPATH=str(usr / "lib" / "python"),
        LD_LIBRARY_PATH=f"{usr / 'lib'}:{usr / 'lib' / 'python' / 'PySide6' / 'Qt' / 'lib'}",
        QT_PLUGIN_PATH=str(usr / "lib" / "qt" / "plugins"),
        QT_QPA_PLATFORM_PLUGIN_PATH=str(usr / "lib" / "qt" / "plugins" / "platforms"),
        # As the runtime and the AppRun set them: the folder the code is in.
        QT_QPA_PLATFORM="offscreen", APPIMAGE=str(destino),
        APPDIR=str(raiz), SILUX_APPDIR=str(raiz),
        XDG_CONFIG_HOME=str(base / "conf"), XDG_DATA_HOME=str(base / "datos"),
        https_proxy=f"http://127.0.0.1:{PUERTO}", HTTPS_PROXY=f"http://127.0.0.1:{PUERTO}",
        no_proxy="", SSL_CERT_FILE=str(confdir / "mitmproxy-ca-cert.pem"))
    conductor = subprocess.Popen([str(usr / "bin" / "python3"), str(AQUI / "conductor.py")],
                                 env=entorno, stdout=open(base / "conductor.log", "w"),
                                 stderr=subprocess.STDOUT)
    time.sleep(40)
    corre = subprocess.run(["pgrep", "-f", str(destino)], capture_output=True, text=True).stdout.split()
    registro = (base / "conductor.log").read_text(errors="replace")
    asked = re.findall(r"pide: \S+ (\S+)", (base / "proxy.log").read_text(errors="replace"))
    conductor.kill()
    for pid in corre:
        subprocess.run(["kill", pid])
    proxy.terminate()
    proxy.wait()
    app.chmod(0o755)

    despues = hashlib.sha256(destino.read_bytes()).hexdigest()
    restos = [p.name for p in app.iterdir() if p.name != destino.name]
    dialogos = [l for l in registro.splitlines() if l.startswith("DIÁLOGO")]
    entrada = (base / "datos" / "applications" / "silux.desktop")
    exec_ = next((l for l in entrada.read_text().splitlines() if l.startswith("Exec=")), "") \
        if entrada.is_file() else ""
    nuevo_sha = hashlib.sha256(nuevo.read_bytes()).hexdigest()
    if nombre == "bien":
        bien = (despues == nuevo_sha and os.access(destino, os.X_OK) and not restos
                and bool(corre) and str(destino) in exec_ and its_own_file(version(viejo), asked))
        detalle = (f"baja: {', '.join(sorted(downloaded(asked))) or 'nada'}; "
                   f"{version(destino)}; reinicia: {'sí' if corre else 'no'}; "
                   f"entrada: {'apunta ahí' if str(destino) in exec_ else exec_}")
    elif nombre == "sin-arm":
        shutil.rmtree(base, ignore_errors=True)
        return nothing_for_arm(registro.splitlines(), asked,
                               untouched=despues == antes and not restos and not dialogos)
    else:
        # Con su motivo de verdad: un corte a http:// salía como «no hay
        # conexión», y eso no es lo que pasa.
        motivo = {"sha-mal": "SHA-256", "http": "HTTPS", "solo-lectura": "/releases/tag/"}[nombre]
        bien = despues == antes and not restos and any(motivo in d for d in dialogos)
        detalle = (dialogos[-1] if dialogos else "sin aviso") + f"; AppImage {'intacto' if despues == antes else 'CAMBIADO'}"
    if restos:
        detalle += f"; quedan {restos}"
    shutil.rmtree(base, ignore_errors=True)
    return bien, detalle


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("viejo", type=pathlib.Path)
    parser.add_argument("nuevo", type=pathlib.Path)
    parser.add_argument("--casos", help="los que se quieran, separados por comas")
    args = parser.parse_args(argv)
    cases = ["bien", "sha-mal", "http", "solo-lectura"]
    if updates.architecture_of(args.viejo) == "aarch64":
        cases.append("sin-arm")
    if args.casos:
        cases = args.casos.split(",")
    if shutil.which("mitmdump") is None:
        print("falta mitmproxy: uv tool install mitmproxy", file=sys.stderr)
        return 2
    trabajo = pathlib.Path(tempfile.mkdtemp(prefix="silux-actualizador-"))
    confdir = trabajo / "mitm"
    # El primer arranque de mitmproxy crea su certificado, que solo se le da a
    # este proceso por SSL_CERT_FILE: no se instala en ningún sitio.
    subprocess.run(["timeout", "6", "mitmdump", "--set", f"confdir={confdir}", "-p", str(PUERTO)],
                   capture_output=True)
    subprocess.run([str(args.viejo.resolve()), "--appimage-extract"], cwd=trabajo,
                   capture_output=True)
    raiz = trabajo / "squashfs-root"
    print(f"viejo: {version(args.viejo)}   nuevo (como 2099.1.1): {version(args.nuevo)}")
    fallos = 0
    for nombre in cases:
        bien, detalle = caso(nombre, args.viejo.resolve(), args.nuevo.resolve(), raiz, confdir)
        fallos += not bien
        print(f"{'bien ' if bien else 'MAL  '} {nombre:13} {detalle}")
    shutil.rmtree(trabajo, ignore_errors=True)
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
