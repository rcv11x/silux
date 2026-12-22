"""La suite corre en una caja: nada de lo que escribe cae en la carpeta personal.

El programa guarda preferencias en `XDG_CONFIG_HOME`, el historial de pruebas
y los registros en `XDG_DATA_HOME` y las copias del ayudante en
`XDG_CACHE_HOME`. La ventana guarda sus preferencias al cerrarse, así que un
test que la monta sin aislar reescribía las de quien ejecuta la suite, y los
que montan la página de Rendimiento leían su historial real. Se aísla aquí, al
importar el paquete, para que valga para todos los tests sin que cada uno
tenga que acordarse: `unittest` importa este archivo antes que cualquier
módulo de `tests/`, se lance la suite entera o uno suelto.

Los tests que necesitan un directorio propio lo siguen poniendo con
`mock.patch.dict(os.environ, …)`, que se apila encima de este.
"""

import atexit
import errno
import os
import pathlib
import shutil
import tempfile
import urllib.error

CAJA = tempfile.mkdtemp(prefix="silux-tests-")
atexit.register(shutil.rmtree, CAJA, ignore_errors=True)
# And in it every folder a test makes with `mkdtemp` and leaves behind. /tmp
# is often in memory: a night of runs left 30,000 there, and with it full the
# reports' server refused every report of its tests.
tempfile.tempdir = os.path.join(CAJA, "tmp")
os.makedirs(tempfile.tempdir)

# The interface language now follows the system's, and the suite reads
# Spanish: this is what a Spanish system says, here and in the CI.
os.environ["LANGUAGE"] = "es"

# A monitor's maker comes from the system's pnp.ids (hwdata): «LGD» was LG
# Display on a Fedora and stayed «LGD» on the CI's Ubuntu 22.04,
# and a dump's reference depended on the machine running the suite. It reads
# one copy, hwdata 0.413's, wherever it runs.
from silux import edid as _edid  # noqa: E402

_edid.PNP_CANDIDATES = (str(pathlib.Path(__file__).resolve().parent / "fixtures" / "pnp.ids"),)

# A SATA disk's family comes from smartmontools' drivedb.h, the system's when
# it is newer than Silux's: the suite reads only Silux's, wherever it runs.
# The tests of the system's copy point at their own.
from silux import drivedb as _drivedb  # noqa: E402

_drivedb.SYSTEM_PATHS = ()

for _variable, _carpeta in (("XDG_CONFIG_HOME", "config"),
                            ("XDG_DATA_HOME", "data"),
                            ("XDG_CACHE_HOME", "cache")):
    os.makedirs(os.path.join(CAJA, _carpeta))
    os.environ[_variable] = os.path.join(CAJA, _carpeta)

# The home folder too: the desktop folder and ~/AppImages come from it, and
# a test of the shortcuts left one on the real desktop of whoever ran it.
os.environ["HOME"] = os.path.join(CAJA, "home")
os.makedirs(os.path.join(CAJA, "home", "Escritorio"))
with open(os.path.join(CAJA, "config", "user-dirs.dirs"), "w", encoding="utf-8") as _dirs:
    _dirs.write('XDG_DESKTOP_DIR="$HOME/Escritorio"\n')

# The window asks GitHub for a new version on opening, and the suite never
# reaches the network: here that question fails as with no connection. A
# test with its own fake opener passes it, or patches `_opener`, as before.
from silux import updates as _updates  # noqa: E402


class _Offline:
    def open(self, request, timeout=None):
        # Refused, as the children's proxy refuses: both are «offline».
        raise urllib.error.URLError(
            ConnectionRefusedError(errno.ECONNREFUSED, "the tests run offline"))


OFFLINE = _Offline()
_updates._opener_built = OFFLINE
_updates._opener_strict = OFFLINE
# And in the child that asks for the window: through a proxy on a port where
# nothing listens.
for _variable in ("https_proxy", "HTTPS_PROXY"):
    os.environ[_variable] = "http://127.0.0.1:9"
for _variable in ("no_proxy", "NO_PROXY"):
    os.environ.pop(_variable, None)

# The helper installed in this machine's system says whether the window
# offers «Update the helper», and with it which buttons each page shows. The
# suite looks for it inside the box, where there's none: a test that needs one
# installed patches these paths, as before. The real ones stay here for the
# test that checks the client and the installer agree on them.
from silux.privileged import client as _client  # noqa: E402

SYSTEM_HELPER = _client.INSTALLED_HELPER
SYSTEM_POLICY = _client.INSTALLED_POLICY
_client.INSTALLED_HELPER = pathlib.Path(CAJA, "system", SYSTEM_HELPER.relative_to("/"))
_client.INSTALLED_POLICY = pathlib.Path(CAJA, "system", SYSTEM_POLICY.relative_to("/"))

# Whether this machine's /usr can be written decides whether installing the
# helper is offered: a suite run on SteamOS or in a read-only container
# showed other buttons. Here it always can; a test that needs it otherwise
# patches it, and the real one stays here for the tests of it.
from silux.privileged import instalar as _instalar  # noqa: E402

SYSTEM_READ_ONLY_DESTINATION = _instalar.read_only_destination
_instalar.read_only_destination = lambda: None
