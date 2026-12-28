"""Un GitHub de mentira para probar el actualizador sin publicar nada.

Lo lanza tools/probar_actualizador.py; a mano:
mitmdump -s github_falso.py --set modo=bien|sha-mal|http|sin-arm|limite --set nuevo=RUTA

Como github.com: `/releases/latest` redirige a la página de una 2099.1.1, y
sus archivos son el AppImage de `nuevo` y su SHA256SUMS; la descarga pasa
por una redirección a objects.githubusercontent.com. Todo lo demás se corta
con un 403: nada sale a la red de verdad.

- `bien`: todo en orden.
- `sha-mal`: el SHA256SUMS no casa con el archivo.
- `http`: la redirección de la descarga va a http://, que se tiene que cortar.
- `sin-arm`: una versión publicada sin el archivo de ARM, ni en las sumas ni
  para bajar.
- `limite`: `/releases/latest` contesta como GitHub cuando limita las
  consultas de una dirección (403 y sus cabeceras), abierto otra vez en una
  hora.
"""

import hashlib
import pathlib
import time

from mitmproxy import ctx, http

# Los tres con el mismo archivo: así se prueba también el `-compat`, que busca
# el suyo y no el normal, y el de ARM, en una máquina ARM.
NOMBRES = ("silux-x86_64.AppImage", "silux-x86_64-compat.AppImage", "silux-aarch64.AppImage")
# Newer than any version under test: with a real date, the next release made
# the fake one look old and the updater offered nothing.
ETIQUETA = "2099.1.1"
RELEASES = "https://github.com/rcv11x/silux/releases"
DESCARGA = f"{RELEASES}/download/{ETIQUETA}"
OBJETOS = "https://objects.githubusercontent.com/github-production-release-asset/silux"


def load(loader):
    loader.add_option("modo", str, "bien", "bien, sha-mal, http, sin-arm o limite")
    loader.add_option("nuevo", str, "", f"el AppImage que se publica como {ETIQUETA}")


def request(flow: http.HTTPFlow) -> None:
    url = flow.request.pretty_url
    ctx.log.info(f"pide: {flow.request.method} {url}  UA={flow.request.headers.get('User-Agent')}")
    modo = ctx.options.modo
    published = [n for n in NOMBRES if modo != "sin-arm" or "aarch64" not in n]
    if url == f"{RELEASES}/latest" and modo == "limite":
        flow.response = http.Response.make(403, b"rate limit exceeded", {
            "x-ratelimit-limit": "60", "x-ratelimit-remaining": "0",
            "x-ratelimit-reset": str(int(time.time()) + 3600)})
    elif url == f"{RELEASES}/latest":
        flow.response = http.Response.make(302, b"", {"Location": f"{RELEASES}/tag/{ETIQUETA}"})
    elif url == f"{RELEASES}/tag/{ETIQUETA}":
        flow.response = http.Response.make(200, b"<html>la pagina de la version</html>",
                                           {"Content-Type": "text/html"})
    elif url == f"{DESCARGA}/SHA256SUMS":
        suma = hashlib.sha256(pathlib.Path(ctx.options.nuevo).read_bytes()).hexdigest()
        if modo == "sha-mal":
            suma = "0" * 64
        flow.response = http.Response.make(
            200, "".join(f"{suma}  {n}\n" for n in published).encode())
    elif url in {f"{DESCARGA}/{n}" for n in published}:
        nombre = url.rsplit("/", 1)[1]
        destino = (OBJETOS.replace("https://", "http://") if modo == "http" else OBJETOS) + "/" + nombre
        flow.response = http.Response.make(302, b"", {"Location": destino})
    elif url in {f"{OBJETOS}/{n}" for n in NOMBRES}:
        flow.response = http.Response.make(200, pathlib.Path(ctx.options.nuevo).read_bytes(),
                                           {"Content-Type": "application/octet-stream"})
    else:
        flow.response = http.Response.make(403, b"cortado por la prueba")
