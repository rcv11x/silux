"""Una orden que tarda, fuera del hilo de la interfaz.

`pkexec` abre el diálogo de la contraseña y no vuelve hasta que alguien la
escribe o lo cierra. Lanzado con `subprocess.run` desde un botón, la ventana
se queda sin repintar todo ese rato: las gráficas paradas, y el gestor de
ventanas ofreciendo matar el programa. Aquí la espera ocurre en otro hilo y el
resultado vuelve por una señal, que Qt entrega en el hilo de quien la escucha.

Solo cambia dónde se espera. Qué se ejecuta lo decide quien construye la
orden, igual que antes.
"""

from __future__ import annotations

import atexit
import subprocess
import threading
from dataclasses import dataclass
from typing import Optional, Sequence

from PySide6.QtCore import QThread, Signal

from ..system_env import system_environment

# Cancelled commands whose thread outlived `cancel`'s wait, kept here with no
# parent until they finish: the window that goes would otherwise destroy them
# running, and a QThread destroyed while it runs aborts the whole process.
_OUTLIVING: set = set()


@atexit.register
def _wait_for_the_outliving() -> None:
    """At exit, those still running are waited for: destroyed with the
    interpreter, they would abort it as well. Their command is already
    killed, so it is a moment; registered after PySide's own clean-up, it
    runs before it."""
    for thread in list(_OUTLIVING):
        thread.wait(10000)


@dataclass(frozen=True)
class CommandResult:
    """Cómo acabó la orden. `error` va relleno cuando ni siquiera arrancó o
    hubo que cortarla; entonces no hay código de salida."""

    returncode: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    error: Optional[str] = None


class BackgroundCommand(QThread):
    """Ejecuta una orden y avisa con `done` cuando termina."""

    done = Signal(object)

    def __init__(self, argv: Sequence[str], stdin: Optional[str] = None,
                 timeout: float = 180.0, parent=None,
                 env: Optional[dict[str, str]] = None) -> None:
        super().__init__(parent)
        self._argv = list(argv)
        # The system's, unless it is Silux's own Python (`annex`), which
        # needs the AppImage's.
        self._env = env
        self._stdin = stdin
        self._timeout = timeout
        self._proceso: Optional[subprocess.Popen] = None
        self._cancelada = False
        # Between `run`, which starts the process, and `cancel`, which may
        # come before the process exists.
        self._lock = threading.Lock()

    def run(self) -> None:  # noqa: D102 - el de QThread
        with self._lock:
            if self._cancelada:
                # Nothing started: a `pkexec` started only to be killed
                # would show its password dialog for an instant.
                return
        try:
            proceso = subprocess.Popen(
                self._argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True,
                env=self._env if self._env is not None else system_environment())
        except OSError as error:
            if not self._cancelada:
                self.done.emit(CommandResult(error=str(error)))
            return
        with self._lock:
            self._proceso = proceso
            cancelada = self._cancelada
        if cancelada:
            # Cancelled while it was being started: `cancel` found nothing to
            # kill, so it is killed here, and nobody is left to tell.
            proceso.kill()
            proceso.communicate()
            return
        try:
            salida, errores = self._proceso.communicate(self._stdin, timeout=self._timeout)
        except subprocess.TimeoutExpired as error:
            self._proceso.kill()
            self._proceso.communicate()
            self.done.emit(CommandResult(error=str(error)))
            return
        if self._cancelada:
            # Quien la cortó ya no está para escuchar: la ventana se cierra.
            return
        self.done.emit(CommandResult(self._proceso.returncode, salida or "", errores or ""))

    def cancel(self) -> None:
        """Corta la orden y espera al hilo. Para cuando se cierra la ventana.

        Destruir un QThread que sigue corriendo aborta el proceso entero, y
        esperar a que alguien escriba una contraseña para poder cerrar no es
        una opción.

        If the thread still runs after the wait (cancelled while its process
        was being started, on a loaded machine), it is let go of its parent
        and kept until it finishes, so that whoever owned it can go.
        """
        with self._lock:
            self._cancelada = True
            proceso = self._proceso
        if proceso is not None and proceso.poll() is None:
            proceso.kill()
        if not self.wait(5000):
            self.setParent(None)
            _OUTLIVING.add(self)
            self.finished.connect(self._let_go)

    def _let_go(self) -> None:
        _OUTLIVING.discard(self)
