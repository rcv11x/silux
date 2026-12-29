#!/usr/bin/env python3
"""Looks for a real machine's data in what is about to be published.

Written after finding the machine's name, the network card's hardware address
and the graphics card's serial number in the test files, put there without a
thought while setting up a case. One of those files was the very one that
checks that a bug report publishes none of it.

    python3 tools/comprobar_privacidad.py

It looks at two things, each catching what the other doesn't see:

- **What is this machine's**: its name, its IPv4 and IPv6 addresses (half of
  one too, which already identifies), its MACs, the serial numbers read
  without permissions (disks, USB, monitors, the graphics card), the
  `machine-id`, the interfaces named by hand and the home folder. Only of use
  where the work is done: on a runner GitHub hosts it isn't looked for, since
  the machine is no one's.
- **What isn't for documentation**, whatever machine it's from: private IPs,
  MACs, global or link-local IPv6 with an identifier, keys and tokens, email
  addresses, and in the dumps of `tests/fixtures`, serial numbers, EDIDs and
  machine names that aren't zeroed. Everywhere else (tests, code, docs), what
  reads like one unit's number: a serial by its label, a UUID or a long run
  of digits, unless it is made up at a glance or listed by hand in
  `made_up_identifiers.txt`. This is what the CI watches.

And at both in the messages of the commits that aren't in `master` yet, which
can still be written again; with `--messages`, only there (before a push).

It always looks at the repository this file is in, wherever it is run from,
and with nothing versioned there it exits with 2: a pass without looking is
no pass. It returns 1 if it finds something.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import pathlib
import re
import subprocess
import sys
from typing import Optional

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from silux import privacidad  # noqa: E402  (lo que pone el anonimizado)
from silux.privacidad import _edid_serials, _read  # noqa: E402

_CORREO = privacidad.EMAIL
_CORREOS_PERMITIDOS = privacidad.ALLOWED_EMAILS
# Addresses that are part of someone else's copyright line, which their
# licence asks to be kept as it is: only in the notices, nowhere else. In
# two pieces, so that this file doesn't carry one itself.
_CORREOS_DE_AVISOS = {"silux/db/THIRD_PARTY_NOTICES.md": ("quininer@" + "live.com",)}

# Lo que el anonimizado pone en lugar de lo de cada uno: parece de verdad a
# propósito, y por eso se nombra. Cualquier otra IPv4 privada es de alguien.
_SUSTITUTOS = {privacidad.IPV4, privacidad.GATEWAY}
_NOMBRES_DE_EQUIPO_FALSOS = {"", privacidad.HOST_NAME, *privacidad.OLD_SUBSTITUTES}

RANGOS_DE_DOCUMENTACION = (
    re.compile(r"^192\.0\.2\."), re.compile(r"^198\.51\.100\."),
    re.compile(r"^203\.0\.113\."), re.compile(r"^2001:db8", re.I),
    re.compile(r"^00:00:5e:00:53:", re.I),
)

def _versionados() -> list[pathlib.Path]:
    salida = subprocess.run(["git", "-C", str(RAIZ), "ls-files", "-z"],
                            capture_output=True, text=True)
    return [RAIZ / l for l in salida.stdout.split("\0") if l]


def _privados() -> dict[str, str]:
    """Lo que alguien no quiere publicado y no está en esta máquina.

    El nombre de otro equipo suyo, por ejemplo. No puede escribirse en el
    repositorio, que es justo donde se busca, así que sale de `.privado`
    (ignorado por git; un dato por línea) o de `SILUX_PRIVADO` (separados por
    comas).
    """
    datos: list[str] = os.environ.get("SILUX_PRIVADO", "").split(",")
    datos += _read(RAIZ / ".privado").splitlines()
    return {d.strip(): "un dato de .privado" for d in datos if len(d.strip()) >= 4}



def _on_a_github_runner() -> bool:
    """Whether this runs on a machine GitHub hosts for the CI.

    What identifies such a runner identifies no one, and looking for it only
    finds noise: a runner's virtual disk with a filler serial matched dozens
    of versioned files. A self-hosted runner is someone's machine, so it is
    still looked at."""
    return (os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted")


def _de_esta_maquina() -> dict[str, str]:
    """What is this machine's, and what `.privado` lists."""
    own = {} if _on_a_github_runner() else privacidad.of_this_machine()
    return {**own, **_privados()}


# -- lo que no es de documentación, sea de quien sea -----------------------------

_IPV4_PRIVADA = re.compile(
    r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")
# sysfs names a USB device by its bus and the ports down to it («3-1.4»
# behind one hub): behind three hubs, its last four numbers read like an
# address. It's a device's name only where what comes before says so and
# every number is a port: 1 to 31 (USB_MAXCHILDREN, include/linux/usb.h).
_USB_DEVICE_BEFORE = re.compile(r'[/\s"]\d{1,3}-(?:\d{1,3}\.)*\Z')
_USB_PORT = range(1, 32)
# A device's name is shorter than this: what comes before it, in it.
_USB_NAME_LENGTH = 40


def _usb_device_name(texto: str, start: int, match: str) -> bool:
    """Whether the address found at `start` is a USB device's ports."""
    if not all(int(n) in _USB_PORT for n in match.split(".")):
        return False
    before = texto[max(0, start - _USB_NAME_LENGTH):start]
    # At the start of the text, as after a line break.
    return bool(_USB_DEVICE_BEFORE.search(("\n" if start < _USB_NAME_LENGTH else "") + before))
_MAC = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")
_PXE_MAC = re.compile(r"\b01-((?:[0-9A-Fa-f]{2}-){5}[0-9A-Fa-f]{2})\b")
_IPV6_TEXTO = re.compile(r"(?<![0-9A-Za-z:.])(?:fe80|[23][0-9a-f]{3}):[0-9a-f:]*[0-9a-f](?![0-9A-Za-z:])", re.I)
_IPV6_HEXA = re.compile(r"\b(?:fe80[0-9a-f]{28}|[23][0-9a-f]{31})\b")
# A board's serial in /proc/cpuinfo (a Raspberry Pi's, a 32-bit ARM board's,
# letters too), as a dump holds it or as a report's annex quotes it
# («| Serial : …»); a zeroed one names nobody.
_CPUINFO_SERIAL = re.compile(r"^(?:\|[ \"]?)?Serial[ \t]*:[ \t]*(\S.*?)[ \t]*$", re.M)
_BUILD_HOST = "mockbuild@"
_SECRETOS = (
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "una clave privada"),
    (re.compile(r"PrivateKey\s*=\s*[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]="), "una clave de WireGuard"),
    (re.compile(r"\bssh-(?:ed25519|rsa|dss) AAAA[0-9A-Za-z+/]{20,}"), "una clave SSH"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}"), "un token de GitHub"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), "un token de Slack"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "una clave de AWS"),
    (re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{30,}"), "una clave de API"),
)


def _ipv6_con_identificador(texto: str) -> bool:
    """Una IPv6 global o de enlace que identifica algo, no un `fe80::1` de ejemplo."""
    try:
        direccion = ipaddress.IPv6Address(texto if ":" in texto else int(texto, 16))
    except ValueError:
        return False
    if any(r.match(direccion.compressed) for r in RANGOS_DE_DOCUMENTACION):
        return False
    if not (direccion.is_link_local or direccion.is_global):
        return False
    identificador = direccion.exploded.split(":")[4:]
    return sum(1 for g in identificador if int(g, 16)) >= 2


def _en_el_texto(texto: str, de_aviso: tuple[str, ...] = ()) -> list[tuple[int, str]]:
    """Lo que no es de documentación, venga de la máquina que venga.

    Cada hallazgo es (línea, qué es), sin el dato: esto se imprime en el
    registro del CI, que es público.
    """
    def linea(posicion: int) -> int:
        return texto.count("\n", 0, posicion) + 1

    hallazgos = []
    for m in _CPUINFO_SERIAL.finditer(texto):
        if m.group(1).strip("0"):
            hallazgos.append((linea(m.start()), "el número de serie de la placa"))
    for m in _IPV4_PRIVADA.finditer(texto):
        if m.group() in _SUSTITUTOS:
            continue
        if _usb_device_name(texto, m.start(), m.group()):
            continue
        if not any(r.match(m.group()) for r in RANGOS_DE_DOCUMENTACION):
            hallazgos.append((linea(m.start()), "una dirección IPv4 privada"))
    for m in _MAC.finditer(texto):
        baja = m.group().lower()
        if not (any(r.match(baja) for r in RANGOS_DE_DOCUMENTACION)
                or baja in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff")):
            hallazgos.append((linea(m.start()), "una dirección física"))
    # The one PXE booted from, as its BOOTIF writes it: «01-» and dashes.
    for m in _PXE_MAC.finditer(texto):
        if m.group(1).lower().replace("-", ":") not in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff"):
            hallazgos.append((linea(m.start()), "una dirección física"))
    for patron in (_IPV6_TEXTO, _IPV6_HEXA):
        for m in patron.finditer(texto):
            # The container Fedora's builders compile a kernel in: in its
            # version string, the same for whoever runs that kernel.
            if texto.endswith(_BUILD_HOST, 0, m.start()):
                continue
            if _ipv6_con_identificador(m.group()):
                hallazgos.append((linea(m.start()), "una dirección IPv6 con identificador"))
    for m in _CORREO.finditer(texto):
        if not _CORREOS_PERMITIDOS.search(m.group()) and m.group() not in de_aviso:
            hallazgos.append((linea(m.start()), "un correo"))
    for patron, que_es in _SECRETOS:
        for m in patron.finditer(texto):
            hallazgos.append((linea(m.start()), que_es))
    return hallazgos


# -- one unit's numbers, outside the dumps ---------------------------------------

# As udev, the DMI and people write it: «ID_SERIAL_SHORT=», «board_serial =»,
# «Serial No.:», «SN:», «nº de serie:», a table's «| Serial Number | … |».
# Not a call or an attribute of a variable: `serial = path.read_text()`.
_LABELLED_SERIAL = re.compile(
    r"""(?<![A-Z0-9])(?:(?:[A-Z]+[_-])*serial(?:[ _-]?(?:number|num|no|short))?"""
    r"""|(?:n[úu]m(?:ero)?|n[º°])\.? de serie|s/?n|(?:[A-Z]+[_-])*(?:asset|service)[ _-]tag)"""
    r"""(?![A-Z0-9])\.?\s?\#?["'`»*]*(?:\s*[:=,(|]+\**\s*|(?<=/n)\s+)[bfr]?["'`«*]*"""
    r"""([A-Z0-9][A-Z0-9._/-]{5,})(?![A-Z0-9._/-]*\()""", re.IGNORECASE)
_UUID = re.compile(r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b", re.IGNORECASE)
# A disk's own name, as udev and SCSI write it.
_WORLD_WIDE_NAME = re.compile(r"\b(?:wwn-0x|naa\.|eui\.)[0-9a-f]{16,32}\b", re.IGNORECASE)
# As `privacidad.SERIAL_IN_VERSION`, and longer than a date with its time.
# Not after a «#», a kernel's build, nor a piece of a longer number or name.
_LONG_NUMBER = re.compile(r"(?<![\w.#-])\d{12,20}(?!\w|\.\d)")
# Tables of figures, where every long number is a size or a rate.
_FIGURES_ONLY = (".json", ".lock", ".svg")
DUMPS = "tests/fixtures/equipos/"
_MADE_UP = frozenset(
    line.strip().lower()
    for line in _read(RAIZ / "tools" / "made_up_identifiers.txt").splitlines()
    if line.strip() and not line.startswith("#"))


def _is_made_up(value: str) -> bool:
    """Whether a number is no unit's, by itself or by the list: zeros, one or
    two figures repeated, or a plain sequence (1234567890123)."""
    value = value.lower()
    if value in _MADE_UP or not any(c.isdigit() for c in value):
        return True
    plain = re.sub(r"[^0-9a-z]", "", value)
    return len(set(plain) - {"0"}) <= 2 or (plain.isdigit() and plain in "1234567890" * 3)


def _unit_numbers(text: str, relative: str) -> list[tuple[int, str]]:
    """What reads like one unit's number, as (line, what it is): never the
    number, which would be printed in the CI's public log."""
    rules = [(_LABELLED_SERIAL, 1, "un número de serie"), (_UUID, 0, "un UUID"),
             (_WORLD_WIDE_NAME, 0, "el identificador único de un disco")]
    if not relative.endswith(_FIGURES_ONLY):
        rules.append((_LONG_NUMBER, 0, "un número largo que puede ser de serie"))
    return [(text.count("\n", 0, m.start(group)) + 1, what)
            for pattern, group, what in rules for m in pattern.finditer(text)
            if not _is_made_up(m.group(group))]


# En un volcado, estos archivos son de la pieza y no de quien la tiene: el
# volcado los deja a ceros o con un valor inventado, y uno que no lo esté se
# escapó al anonimizar.
_SERIES_EN_VOLCADOS = {"serial", "unique_id", "product_uuid", "product_serial",
                       "board_serial", "chassis_serial", "wwid", "eui", "nguid",
                       "uuid", "machine-id", "boot_id",
                       # A board's: the device tree's and the SoC's.
                       "serial-number", "serial_number"}


# What the dumper puts in a UUID's place: zeros and its number (`_uuid`).
_SUBSTITUTE_UUID = re.compile(r"00000000-0000-0000-0000-0{8}[0-9a-f]{4}")


def _is_a_covered_layer(value: str) -> bool:
    """Whether a device-mapper's identifier is as the dumper leaves it: what
    kind of layer it is stays («CRYPT-LUKS2»), so it isn't zeros all through."""
    from silux import volcado

    return (volcado.dm_uuid_without_ids(value) == value
            and all(_SUBSTITUTE_UUID.fullmatch(uuid) for uuid in volcado.UUID.findall(value)))


def _en_un_volcado(ruta: pathlib.Path, relativa: str) -> list[str]:
    if not relativa.startswith("tests/fixtures/"):
        return []
    nombre = ruta.name
    if relativa.endswith("/dm/uuid"):
        return [] if _is_a_covered_layer(_read(ruta).strip()) else ["un dm/uuid sin tapar"]
    if nombre == "edid" or nombre.endswith(".bin") and "edid" in relativa:
        try:
            edid = ruta.read_bytes()
        except OSError:
            return []
        if len(edid) >= 16 and int.from_bytes(edid[12:16], "little") != 0:
            return ["un número de serie de monitor (EDID, bytes 12-15)"]
        if _edid_serials(edid):
            return ["un número de serie de monitor (EDID, descriptor 0xFF)"]
        if privacidad.edid_extension_serials(edid):
            return ["un número de serie de monitor (EDID, en una extensión)"]
        return []
    if nombre in _SERIES_EN_VOLCADOS:
        valor = _read(ruta)
        # A SCSI serial is padded with NUL (a USB card reader's, zeroed, ends
        # in four), and str.strip() doesn't take NUL for whitespace.
        if valor.strip("0-: \n\x00"):
            return [f"un {nombre} sin poner a cero"]
    if nombre == "hostname" and relativa.endswith("kernel/hostname"):
        if _read(ruta) not in _NOMBRES_DE_EQUIPO_FALSOS:
            return [f"un nombre de equipo que no es «{privacidad.HOST_NAME}»"]
    if nombre in privacidad.DMI_VERSION_FILES and "/dmi/id/" in relativa:
        # As the dumper leaves it: a run of digits, or a row of codes, covered.
        if privacidad.version_without_serial(version := _read(ruta)) != version:
            return [f"un {nombre} con lo que parece un número de serie"]
    if nombre == "+dmi:id" and "/run/udev/data/" in relativa:
        # What systemd publishes of the firmware also carries the machine's
        # UUID, serials and names: a dump keeps only the memory's form.
        from silux.volcado import UDEV_MEMORY_KEYS

        keys = {line.removeprefix("E:").partition("=")[0]
                for line in _read(ruta).splitlines() if line.strip()}
        if others := sorted(key for key in keys if not UDEV_MEMORY_KEYS.fullmatch(key)):
            return [f"un registro de udev del firmware con {', '.join(others)}"]
    from silux.volcado import ONLY_THERE

    if "/" + relativa.split("/", 4)[-1] in ONLY_THERE and ruta.stat().st_size:
        # Podman's mark names the container, its id and its image.
        return [f"una marca de contenedor ({nombre}) con contenido"]
    return []


# Lo que el programa escribe dentro del PNG al hacer una captura, diciendo si
# tapó lo que identifica al equipo. Va como chunk `tEXt`, que en un PNG es
# texto plano y se encuentra sin descomprimir nada.
MARCA = b"silux-anonimo"
ANONIMA = MARCA + b"\x00anonima"
# A WebP can't carry a PNG text chunk: its copy of the marker goes in the XMP
# chunk (`webpmux -set xmp`), and the search over the bytes finds it the same.
SCREENSHOT_SUFFIXES = (".png", ".webp")


def screenshots(paths: list[pathlib.Path]) -> list[pathlib.Path]:
    return [p for p in paths if p.suffix.lower() in SCREENSHOT_SUFFIXES]


def _capturas_delatoras(rutas: list[pathlib.Path] | None = None) -> list[str]:
    """Imágenes publicadas que no se hicieron con `--anonymous`.

    Lo de arriba busca texto, y una captura es un mapa de píxeles: la MAC que
    se ve en pantalla no está escrita en ninguna parte del archivo. Así que
    esta comprobación no mira lo que enseña la imagen sino cómo se hizo, que
    es lo que sí se puede saber. Mira todos los PNG versionados, no solo los
    del README: la primera captura que se publicó, en la raíz, llevaba el
    nombre del equipo.
    """
    if rutas is None:
        rutas = screenshots(_versionados())
    avisos = []
    for ruta in sorted(rutas):
        try:
            crudo = ruta.read_bytes()
        except OSError:
            continue
        nombre = ruta.relative_to(RAIZ) if ruta.is_relative_to(RAIZ) else ruta
        if ANONIMA in crudo:
            continue
        if MARCA in crudo:
            avisos.append(f"{nombre}: hecha sin --anonymous")
        else:
            # Las de antes de que se escribiera la marca. No se puede afirmar
            # que lleven nada, pero tampoco que no: hay que rehacerlas.
            avisos.append(f"{nombre}: no dice cómo se hizo; rehacerla con --anonymous")
    return avisos


# Authors of other projects, named in their notices (THIRD_PARTY_NOTICES.md):
# public, even when whoever uses this machine shares a name with one.
_PUBLIC_NAMES = ("Alex Crichton",)


def _without_public_names(text: str) -> str:
    # Blanked, not removed: a finding's line number counts what is before it.
    for name in _PUBLIC_NAMES:
        text = text.replace(name, " " * len(name))
    return text


def revisar(rutas: list[pathlib.Path], propios: dict[str, str],
            where=None) -> list[str]:
    """Cada hallazgo como «archivo: qué es». No dice el dato: se publicaría.

    `where(ruta)`, dónde acabará en el repositorio lo que aún no está en él
    (lo que importa un informe).
    """
    hallazgos: list[str] = []
    for ruta in rutas:
        if where is not None:
            relativa = where(ruta)
        else:
            relativa = str(ruta.relative_to(RAIZ)) if ruta.is_relative_to(RAIZ) else str(ruta)
        hallazgos += [f"{relativa}: {q}" for q in _en_un_volcado(ruta, relativa)]
        try:
            crudo = ruta.read_bytes()
        except OSError:
            continue
        if b"\0" in crudo[:8192]:
            # Binario: solo lo de esta máquina, byte a byte.
            for dato, que_es in propios.items():
                if dato.encode() in crudo:
                    hallazgos.append(f"{relativa}: {que_es}")
            continue
        texto = crudo.decode("utf-8", errors="ignore")
        without_public = _without_public_names(texto)
        for dato, que_es in propios.items():
            if (posicion := without_public.find(dato)) >= 0:
                hallazgos.append(f"{relativa}:{texto.count(chr(10), 0, posicion) + 1}: {que_es}")
        hallazgos += [f"{relativa}:{n}: {q}" for n, q in
                      _en_el_texto(texto, _CORREOS_DE_AVISOS.get(str(relativa), ()))]
        # A dump's own rules know which of its files are one unit's.
        if not str(relativa).startswith(DUMPS):
            hallazgos += [f"{relativa}:{n}: {q}" for n, q in _unit_numbers(texto, str(relativa))]
    return hallazgos


# GitHub's own committers: the web interface and its apps' bots, such as the
# one the monthly CPU table job commits as. A person's noreply address
# («12345+name@…») identifies them and still counts.
_GITHUB_ITSELF = re.compile(r"noreply@github\.com|\d+\+[\w.-]+\[bot\]@users\.noreply\.github\.com")

# Whoever contributed a commit signs it with the address their pull request
# already shows. Each one in full, added with the author's word: any other
# still counts, so a second address of somebody's never slips in.
CONTRIBUTORS = {"31968352+Zarrapo" + "@users.noreply.github.com"}


def people_emails(emails) -> set[str]:
    """The history's author and committer addresses that are a person's, out
    of the contributors'."""
    return {email for email in emails
            if email not in CONTRIBUTORS and not _GITHUB_ITSELF.fullmatch(email)}


def new_messages(root: pathlib.Path = RAIZ) -> list[tuple[str, str]]:
    """(short hash, message) of each commit that isn't in the published
    `master` yet: once there it can't be taken back. Without that branch (the
    CI's clone has only the last commit), the last one's."""
    def log(*which: str) -> Optional[str]:
        done = subprocess.run(["git", "-C", str(root), "log", "--format=%h%x00%B%x01", *which],
                              capture_output=True, text=True)
        return done.stdout if done.returncode == 0 else None

    said = log("HEAD", "--not", "origin/master", "--")
    if said is None:
        said = log("-1") or ""
    return [tuple(entry.strip("\n").split("\0", 1)) for entry in said.split("\x01")
            if "\0" in entry]


def check_messages(messages, own: dict[str, str]) -> list[str]:
    """What a commit's message would tell, as `revisar` says it of a file."""
    found = []
    for commit, message in messages:
        text = _without_public_names(message)
        said = [(text.count("\n", 0, text.find(datum)) + 1, what)
                for datum, what in own.items() if datum in text]
        said += _en_el_texto(message) + _unit_numbers(message, "")
        found += [f"commit {commit}, línea {line} del mensaje: {what}" for line, what in said]
    return found


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Busca datos de una máquina de verdad en lo que se va a publicar: los "
                    "archivos versionados y los mensajes de los commits que aún no están en master.")
    parser.add_argument("--messages", action="store_true",
                        help="solo los mensajes de los commits, para antes de un push")
    args = parser.parse_args(argv)
    propios = _de_esta_maquina()
    messages = new_messages()
    hallazgos = check_messages(messages, propios)
    if args.messages:
        if not hallazgos:
            print(f"Nada que delate a una máquina en {len(messages)} mensajes de commit.")
            return 0
        print("Esto se publicaría:", file=sys.stderr)
        for linea in sorted(set(hallazgos)):
            print(f"  {linea}", file=sys.stderr)
        return 1

    rutas = _versionados()
    if not rutas:
        print(f"No hay nada versionado en {RAIZ}: no se ha mirado nada.", file=sys.stderr)
        return 2

    imagenes = screenshots(rutas)
    hallazgos += revisar([r for r in rutas if r not in imagenes], propios)
    hallazgos += _capturas_delatoras(imagenes)

    autores = subprocess.run(
        ["git", "-C", str(RAIZ), "log", "--all", "--format=%ae%n%ce"],
        capture_output=True, text=True).stdout.split()
    autores = people_emails(autores)
    if len(autores) > 1:
        hallazgos.append(f"el historial tiene {len(autores)} correos "
                         f"distintos: {', '.join(sorted(autores))}")

    if not hallazgos:
        print(f"Nada que delate a una máquina en lo que se va a publicar "
              f"({len(rutas)} archivos, {len(messages)} mensajes de commit, "
              f"{len(propios)} datos de este equipo).")
        return 0

    print("Esto se publicaría:", file=sys.stderr)
    for linea in sorted(set(hallazgos)):
        print(f"  {linea}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
