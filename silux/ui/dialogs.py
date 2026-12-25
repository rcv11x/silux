"""Los diálogos de la ventana que no son de una sola página."""

from __future__ import annotations

import html
import pathlib
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from .. import render, uninstall
from ..i18n import _
from . import theme
from .labels import Label
from .widgets import Button

# Los cuatro párrafos, en este orden: qué lee, qué pasa si se dan esta vez,
# qué pasa si se dan para siempre y quién pide la contraseña. Cortos: se leen
# justo antes de teclear una contraseña.
PARRAFOS = ("perm.explain.reads", "perm.explain.once", "perm.explain.always",
            "perm.explain.polkit")
# How many average letters wide a confirmation's explanation is at least.
EXPLANATION_CHARS = 52
# The least a window of text can be given: letters wide, lines tall.
READABLE_CHARS = 48
READABLE_LINES = 16


def keep_readable(window: QWidget) -> None:
    """A window of text at least so many letters and lines of its font. A
    window manager may give a window less than it asks for (a tiling one's
    rule), and with no minimum of its own it was left a strip."""
    metrics = QFontMetrics(window.font())
    window.setMinimumSize(metrics.averageCharWidth() * READABLE_CHARS,
                          metrics.lineSpacing() * READABLE_LINES)


def ajustar_tope(dialogo: QDialog) -> None:
    """El ancho máximo: el de leer a gusto, o lo que pida la orden.

    Con un tope más estrecho que la orden, el campo se sale por la
    derecha y los párrafos se quedan sin altura. Se vuelve a calcular
    justo antes de enseñarse, que es cuando Qt decide el tamaño y cuando
    el tema ya ha pasado por los botones.
    """
    # A dialog widens to what it needs: its buttons keep their text on one
    # line, which the height worked out below counts on.
    for boton in dialogo.findChildren(Button):
        boton.setMinimumWidth(boton.sizeHint().width())
    pide = dialogo.layout().minimumSize().width()
    # El mínimo también: uno puesto a mano manda sobre el del contenido,
    # y con él más bajo Qt deja el diálogo más estrecho que la orden.
    ancho = max(theme.METRICS.base_pt * 40, pide)
    dialogo.setMinimumWidth(ancho)
    dialogo.setMaximumWidth(max(theme.METRICS.base_pt * 52, pide))
    # Y el alto que piden los párrafos a ese ancho, que es el más
    # estrecho y por tanto el más alto. El mínimo que calcula Qt cuenta
    # cada párrafo como una línea: en Wayland la ventana abría con ese
    # tamaño (573x299 donde hacían falta 425) y salían cortados los
    # párrafos y los botones. Sin pantalla no pasa, y por eso no se veía
    # en las capturas.
    alto = dialogo.layout().totalHeightForWidth(ancho)
    dialogo.setMinimumHeight(alto)
    if dialogo.height() < alto or not dialogo.isVisible():
        dialogo.resize(max(dialogo.width(), ancho), alto)


class PermissionsDialog(QDialog):
    """«Qué hace esto»: lo que pasa al dar permisos, antes de darlos.

    El botón pide la contraseña de administrador, y eso no se le da a un
    programa que no dice para qué la quiere. Aquí lo dice: qué lee el
    ayudante, que solo lee, cuánto dura y que la contraseña no pasa por silux.
    """

    grant_requested = Signal()
    permanent_requested = Signal()

    def __init__(self, permanente: bool = True, concedidos: bool = False,
                 failure=None, parent: Optional[QWidget] = None, read_only: bool = False):
        super().__init__(parent)
        # Where /usr can't be written the helper can't be installed: only
        # «this time» is offered, and what installing would do isn't told.
        permanente = permanente and not read_only
        self.setWindowTitle(_("perm.explain.title"))
        self.setModal(True)
        m = theme.METRICS

        layout = QVBoxLayout(self)
        layout.setContentsMargins(m.page_margin + 6, m.page_margin + 4,
                                  m.page_margin + 6, m.page_margin + 2)
        layout.setSpacing(m.card_gap + 4)

        titulo = Label(_("perm.explain.title"))
        titulo.setObjectName("Headline")
        titulo.setWordWrap(True)
        layout.addWidget(titulo)

        # Asked again after the helper closed without answering: what it said
        # comes first, before explaining what giving them does.
        self.failure = Label(render.helper_failure(failure) if failure is not None else "")
        self.failure.setObjectName("WarnText")
        self.failure.setWordWrap(True)
        self.failure.setTextFormat(Qt.TextFormat.PlainText)
        self.failure.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.failure.setVisible(failure is not None)
        layout.addWidget(self.failure)

        self.paragraphs: list[QLabel] = []
        for clave in PARRAFOS:
            if read_only and clave == "perm.explain.always":
                clave = "perm.readonly"
            parrafo = Label(_(clave))
            parrafo.setWordWrap(True)
            parrafo.setTextFormat(Qt.TextFormat.PlainText)
            parrafo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(parrafo)
            self.paragraphs.append(parrafo)

        self.grant_button = Button(_("perm.explain.grant"))
        self.grant_button.clicked.connect(self._dar)
        # Sin la regla de polkit, la ventana de la contraseña enseña la orden
        # de `python3` con código dentro, y no se puede cambiar: pkexec elige
        # su texto por la ruta del programa (docs/privilegios.md). Se dice en
        # pequeño debajo de los botones y en el globo del de «esta vez».
        self.window_note = Label(_("perm.explain.window"))
        self.window_note.setObjectName("Muted")
        self.window_note.setWordWrap(True)
        self.window_note.setFont(theme.ui_font(theme.METRICS.small_pt))
        # Without the helper installed the window shows the command, and
        # where it can't be installed it always will.
        self.window_note.setVisible(permanente or read_only)
        if permanente or read_only:
            self.grant_button.setToolTip(_("perm.explain.window"))
        # Con los permisos ya concedidos, «Dar permisos esta vez» no hace
        # nada: no se ofrece. Se dice que ya están, y queda «para siempre»
        # si el ayudante no está instalado.
        self.grant_button.setVisible(not concedidos)
        self.granted_label = Label(_("perm.explain.granted"))
        self.granted_label.setObjectName("FieldName")
        self.granted_label.setVisible(concedidos)
        # Con los puntos suspensivos: abre otro diálogo, el de polkit, y no
        # es lo mismo que el de al lado.
        self.permanent_button = Button(_("perm.explain.permanent"))
        self.permanent_button.clicked.connect(self._para_siempre)
        # Si el ayudante ya está instalado, «para siempre» ya está hecho.
        self.permanent_button.setVisible(permanente)
        # «Para siempre» es la forma recomendada: desde la segunda vez, la
        # ventana de la contraseña dice con nuestras palabras qué se lee. Si
        # ya está hecho, el principal es dar los permisos.
        principal = self.permanent_button if permanente else self.grant_button
        principal.setObjectName("Primary")
        principal.setDefault(True)
        self.close_button = Button(_("perm.explain.close"))
        self.close_button.setObjectName("TextButton")
        self.close_button.setFlat(True)
        self.close_button.clicked.connect(self.reject)

        botones = QHBoxLayout()
        botones.setContentsMargins(0, 6, 0, 0)
        botones.addWidget(self.grant_button)
        botones.addWidget(self.granted_label)
        botones.addWidget(self.permanent_button)
        botones.addStretch(1)
        botones.addWidget(self.close_button)
        layout.addLayout(botones)
        layout.addWidget(self.window_note)

        ajustar_tope(self)

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            ajustar_tope(self)
        super().setVisible(visible)

    def _dar(self) -> None:
        self.accept()
        self.grant_requested.emit()

    def _para_siempre(self) -> None:
        self.accept()
        self.permanent_requested.emit()


class MoveAppImageDialog(QDialog):
    """Before a shortcut to an AppImage outside ~/AppImages: move it there?

    Two answers, as asked: «Mover y añadir» (the default) and «Dejarlo donde
    está». Closing it (Esc, the X) changes nothing: `choice` stays None.
    """

    def __init__(self, path: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        import html

        from .. import render

        self.choice: Optional[str] = None
        self.setWindowTitle(_("settings.shortcut.move.title"))
        self.setModal(True)
        m = theme.METRICS
        layout = QVBoxLayout(self)
        layout.setContentsMargins(m.page_margin + 6, m.page_margin + 4,
                                  m.page_margin + 6, m.page_margin + 2)
        layout.setSpacing(m.card_gap + 4)
        title = Label(_("settings.shortcut.move.title"))
        title.setObjectName("Headline")
        title.setWordWrap(True)
        layout.addWidget(title)
        self.paragraphs: list[QLabel] = []
        for key in ("settings.shortcut.move.text", "settings.shortcut.move.detail"):
            texto = html.escape(_(key).format(ruta=render.home_path(path)))
            # «~/AppImages» in one piece: the line broke after the slash.
            texto = texto.replace("~/AppImages", "<nobr>~/AppImages</nobr>")
            paragraph = Label(texto)
            paragraph.setWordWrap(True)
            paragraph.setTextFormat(Qt.TextFormat.RichText)
            paragraph.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(paragraph)
            self.paragraphs.append(paragraph)

        self.leave_button = Button(_("settings.shortcut.move.no"))
        self.leave_button.clicked.connect(lambda: self._answer("leave"))
        self.move_button = Button(_("settings.shortcut.move.yes"))
        self.move_button.setObjectName("Primary")
        self.move_button.setDefault(True)
        self.move_button.clicked.connect(lambda: self._answer("move"))
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 6, 0, 0)
        buttons.addStretch(1)
        buttons.addWidget(self.leave_button)
        buttons.addWidget(self.move_button)
        layout.addLayout(buttons)
        ajustar_tope(self)

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            ajustar_tope(self)
        super().setVisible(visible)

    def _answer(self, choice: str) -> None:
        self.choice = choice
        self.accept()


class UninstallDialog(QDialog):
    """«Uninstall Silux…»: what to remove, ticked by the user. The program is
    offered only from an AppImage, and the administrator permissions only
    with the helper installed. Keeping Silux is the default, and Esc."""

    def __init__(self, program: Optional[pathlib.Path] = None, helper: bool = False,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle(_("uninstall.title"))
        self.setModal(True)
        self._program = program
        m = theme.METRICS
        layout = QVBoxLayout(self)
        layout.setContentsMargins(m.page_margin + 6, m.page_margin + 4,
                                  m.page_margin + 6, m.page_margin + 2)
        layout.setSpacing(m.card_gap + 4)
        title = Label(_("uninstall.title"))
        title.setObjectName("Headline")
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(Label(_("uninstall.choose")))

        def box(key: str, ticked: bool) -> QCheckBox:
            check = QCheckBox(_(key))
            check.setChecked(ticked)
            check.toggled.connect(self._sync)
            layout.addWidget(check)
            return check

        self.shortcuts_box = box("uninstall.shortcuts", True)
        self.program_box = self.program_path = None
        if program is not None:
            self.program_box = box("uninstall.program", True)
            # It may break after any slash: a long path has no spaces.
            self.program_path = Label(str(program).replace("/", "/\u200b"))
            self.program_path.setObjectName("Muted")
            self.program_path.setFont(theme.ui_font(m.small_pt))
            self.program_path.setTextFormat(Qt.TextFormat.PlainText)
            self.program_path.setWordWrap(True)
            # Under the box's text, past its indicator.
            self.program_path.setContentsMargins(24, 0, 0, 0)
            layout.addWidget(self.program_path)
        self.data_box = box("uninstall.data", False)
        self.helper_box = box("uninstall.helper", True) if helper else None

        self.cancel = Button(_("uninstall.cancel"))
        self.cancel.setDefault(True)
        self.cancel.clicked.connect(self.reject)
        self.action = Button(_("uninstall.do"))
        self.action.setAutoDefault(False)
        self.action.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 6, 0, 0)
        buttons.addStretch(1)
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.action)
        layout.addLayout(buttons)
        ajustar_tope(self)

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            ajustar_tope(self)
        super().setVisible(visible)

    def choices(self) -> uninstall.Choices:
        def ticked(check: Optional[QCheckBox]) -> bool:
            return check is not None and check.isChecked()

        return uninstall.Choices(
            shortcuts=ticked(self.shortcuts_box),
            program=self._program if ticked(self.program_box) else None,
            data=ticked(self.data_box),
            helper=ticked(self.helper_box))

    def _sync(self, *_args) -> None:
        if hasattr(self, "action"):
            self.action.setEnabled(self.choices() != uninstall.Choices())


class UpdatedDialog(QMessageBox):
    """After an update: what happened, and restart now or later."""

    def __init__(self, version: str, icon: QIcon, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle(_("updates.done.title"))
        self.setText(_("updates.done").format(version=render.version(version)))
        side = self.style().pixelMetric(QStyle.PixelMetric.PM_MessageBoxIconSize)
        self.setIconPixmap(icon.pixmap(side, side))
        self.restart = Button(_("updates.done.restart"))
        self.restart.setObjectName("Primary")
        self.later = Button(_("updates.done.later"))
        self.addButton(self.restart, QMessageBox.ButtonRole.AcceptRole)
        self.addButton(self.later, QMessageBox.ButtonRole.RejectRole)
        self.setDefaultButton(self.restart)
        self.setEscapeButton(self.later)

    def wants_restart(self) -> bool:
        return self.clickedButton() is self.restart


class ConfirmDialog(QMessageBox):
    """Before anything that deletes: what, in bold, and what it means under
    it, with a button that says what it does. Cancel is the default, and
    what Esc does. The same buttons and sizes as `UpdatedDialog`."""

    def __init__(self, title: str, text: str, action: str,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Silux")
        self.setIcon(QMessageBox.Icon.Warning)
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setText(f"<b>{html.escape(title)}</b>")
        self.setInformativeText(html.escape(text))
        # A message box is as wide as its first line, here the short title:
        # the explanation would wrap every few words. As wide as a line of
        # the dialog after an update, in letters of the font in use.
        explanation = self.findChild(QLabel, "qt_msgbox_informativelabel")
        if explanation is not None:
            explanation.setMinimumWidth(
                QFontMetrics(explanation.font()).averageCharWidth() * EXPLANATION_CHARS)
        self.action = Button(action)
        self.cancel = Button(_("confirm.cancel"))
        self.addButton(self.action, QMessageBox.ButtonRole.AcceptRole)
        self.addButton(self.cancel, QMessageBox.ButtonRole.RejectRole)
        self.setDefaultButton(self.cancel)
        self.setEscapeButton(self.cancel)

    def confirmed(self) -> bool:
        return self.clickedButton() is self.action


def confirm(parent: Optional[QWidget], title: str, text: str, action: str) -> bool:
    """Ask with a `ConfirmDialog`; whether the action was pressed."""
    dialog = ConfirmDialog(title, text, action, parent)
    dialog.exec()
    return dialog.confirmed()


class ChoiceDialog(QMessageBox):
    """A question with two ways on, each a button that says what it does,
    and Cancel, which Esc presses. The first is the default, drawn as the
    main one: the default alone looked like the other two."""

    def __init__(self, title: str, text: str, first: str, second: str,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Silux")
        self.setIcon(QMessageBox.Icon.Question)
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setText(f"<b>{html.escape(title)}</b>")
        self.setInformativeText(html.escape(text))
        explanation = self.findChild(QLabel, "qt_msgbox_informativelabel")
        if explanation is not None:
            explanation.setMinimumWidth(
                QFontMetrics(explanation.font()).averageCharWidth() * EXPLANATION_CHARS)
        self.first = Button(first)
        self.first.setObjectName("Primary")
        self.second = Button(second)
        self.cancel = Button(_("confirm.cancel"))
        self.addButton(self.first, QMessageBox.ButtonRole.AcceptRole)
        self.addButton(self.second, QMessageBox.ButtonRole.ActionRole)
        self.addButton(self.cancel, QMessageBox.ButtonRole.RejectRole)
        self.setDefaultButton(self.first)
        self.setEscapeButton(self.cancel)

    def choice(self) -> Optional[int]:
        """0 or 1, the button pressed; None, cancelled."""
        clicked = self.clickedButton()
        return 0 if clicked is self.first else 1 if clicked is self.second else None
