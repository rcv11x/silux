"""Qt's own texts in the interface's language: the buttons of a standard
dialog («Sí», «No», «Cancelar»), a file dialog's labels.

Qt's source texts are English, so English needs no file. PySide6 from pip
keeps them in `PySide6/Qt/translations`, and the AppImage carries the ones
it needs in the same place; a Qt from the system has them where
`QLibraryInfo` says.
"""

from __future__ import annotations

import pathlib
from typing import Optional

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QTranslator

from .. import i18n

_installed: Optional[QTranslator] = None


def folders() -> list[pathlib.Path]:
    import PySide6

    return [pathlib.Path(PySide6.__file__).parent / "Qt" / "translations",
            pathlib.Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))]


def apply(language: str) -> bool:
    """Qt's texts in `language`; False if there is no file for it."""
    global _installed
    app = QCoreApplication.instance()
    if app is None:
        return False
    if _installed is not None:
        app.removeTranslator(_installed)
        _installed = None
    if language == "en":
        return True
    translator = QTranslator(app)
    for folder in folders():
        if translator.load(f"qtbase_{language}", str(folder)):
            app.installTranslator(translator)
            _installed = translator
            return True
    return False


def _on_language() -> None:
    apply(i18n.current())


def follow_the_interface() -> None:
    """Qt's texts in the interface's language, now and when it changes."""
    i18n.on_change(_on_language)
    _on_language()
