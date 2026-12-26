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
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QRadioButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from .. import desktop, history, registro, render, uninstall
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
    """A small dialog's size, fixed: a comfortable reading width, or what its
    buttons ask for, and the height its paragraphs need at it. Fixed, the
    window manager offers no maximize button. Worked out again before each
    showing, in case the theme or the letter changed.
    """
    # Qt gives a widget its style when it is first shown, which is after this:
    # measured without it, the letter and the buttons' room were smaller than
    # the ones painted, and the last button and line came out cut.
    for widget in (dialogo, *dialogo.findChildren(QWidget)):
        widget.ensurePolished()
    dialogo.layout().invalidate()
    # A dialog widens to what it needs: its buttons keep their text on one
    # line, which the height worked out below counts on.
    for boton in dialogo.findChildren(Button):
        boton.setMinimumWidth(boton.sizeHint().width())
    pide = dialogo.layout().minimumSize().width()
    narrowest = max(theme.METRICS.base_pt * 40, pide)
    widest = max(theme.METRICS.base_pt * 52, pide)
    ancho = min(max(dialogo.layout().sizeHint().width(), narrowest), widest)
    # The height the paragraphs take at that width: the minimum Qt works out
    # counts each as one line, and on Wayland the window opened that short,
    # paragraphs and buttons cut off. It doesn't show without a screen.
    dialogo.setFixedSize(ancho, dialogo.layout().totalHeightForWidth(ancho))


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
    """Before a shortcut to an AppImage outside ~/AppImages: its lasting home.

    ~/AppImages is recommended, another folder can be chosen instead, and the
    current one is the other option. Nothing is touched here: after «Create»,
    `choice` is "move" (into `folder`) or "leave"; otherwise it stays None.
    """

    def __init__(self, path: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._path = path
        self.folder = desktop.appimages_dir()
        self.choice: Optional[str] = None
        self.setWindowTitle(_("settings.shortcut.create.title"))
        self.setModal(True)
        m = theme.METRICS
        layout = QVBoxLayout(self)
        layout.setContentsMargins(m.page_margin + 6, m.page_margin + 4,
                                  m.page_margin + 6, m.page_margin + 2)
        layout.setSpacing(m.card_gap + 4)
        heading = Label(_("settings.shortcut.create.heading"))
        heading.setObjectName("Headline")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        self.hint = Label("")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        self.leave_radio = QRadioButton(_(
            "settings.shortcut.create.leave.fragile" if desktop.gets_emptied(path)
            else "settings.shortcut.create.leave"))
        self.leave_path = self._path_label()
        self._show_path(self.leave_path, path)
        self.move_radio = QRadioButton(_("settings.shortcut.create.move"))
        self.move_radio.setChecked(True)
        self.move_path = self._path_label()
        self._show_path(self.move_path, desktop.destination(path, self.folder))
        self.browse_button = Button(_("settings.shortcut.create.browse"))
        self.browse_button.clicked.connect(self._browse)

        # Each path under its option, lined up with the option's text.
        indent = m.indicator_px + 10
        for radio, label, button in ((self.move_radio, self.move_path, self.browse_button),
                                     (self.leave_radio, self.leave_path, None)):
            option = QVBoxLayout()
            option.setSpacing(2)
            option.addWidget(radio)
            row = QHBoxLayout()
            row.setContentsMargins(indent, 0, 0, 0)
            row.addWidget(label, 1)
            if button is not None:
                row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            option.addLayout(row)
            layout.addLayout(option)

        self.cancel_button = Button(_("settings.shortcut.create.cancel"))
        self.cancel_button.clicked.connect(self.reject)
        self.create_button = Button(_("settings.shortcut.create.create"))
        self.create_button.setObjectName("Primary")
        self.create_button.setDefault(True)
        self.create_button.clicked.connect(self._create)
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 6, 0, 0)
        buttons.addStretch(1)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.create_button)
        layout.addLayout(buttons)
        self.create_button.setFocus()
        self.move_radio.toggled.connect(self._update_hint)
        self._update_hint()

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        if visible:
            ajustar_tope(self)
        super().setVisible(visible)

    @staticmethod
    def _path_label() -> Label:
        label = Label("")
        label.setObjectName("Muted")
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        return label

    @staticmethod
    def _show_path(label: Label, path) -> None:
        # A path has no spaces to wrap at: a break point after each slash, or
        # a long one would widen the window.
        label.setText(render.home_path(path).replace("/", "/\u200b"))

    def _browse(self) -> None:
        # The proposed folder is only made on «Create»: start at home until then.
        start = self.folder if self.folder.is_dir() else pathlib.Path.home()
        chosen = QFileDialog.getExistingDirectory(
            self, _("settings.shortcut.create.title"), str(start))
        if not chosen:
            return
        self.folder = pathlib.Path(chosen)
        self.move_radio.setChecked(True)
        recommended = self.folder.resolve() == desktop.appimages_dir().resolve()
        self.move_radio.setText(_("settings.shortcut.create.move" if recommended
                                  else "settings.shortcut.create.chosen"))
        self._show_path(self.move_path, desktop.destination(self._path, self.folder))
        self._update_hint()

    def _moves(self) -> bool:
        # The folder it is in already: there is nothing to move.
        return (self.move_radio.isChecked()
                and desktop.destination(self._path, self.folder) != pathlib.Path(self._path))

    def _update_hint(self) -> None:
        # Moved, Silux opens again from there: said only when it will, on a
        # line of its own. And that the shortcut may stop working, only of a
        # folder that gets emptied: not of one the user chose for it.
        lines = [_("settings.shortcut.create.hint")]
        moves = self._moves()
        if moves:
            lines.append(_("settings.shortcut.create.reopen"))
        if desktop.gets_emptied(desktop.destination(self._path, self.folder) if moves else self._path):
            lines.append(_("settings.shortcut.fragile"))
        self.hint.setText("\n".join(lines))
        ajustar_tope(self)

    def _create(self) -> None:
        self.choice = "move" if self._moves() else "leave"
        self.accept()


class UninstallDialog(QDialog):
    """«Uninstall Silux…»: what to remove, ticked by the user. The program is
    offered only from an AppImage, the administrator permissions only with
    the helper installed, the shortcuts only if they open this copy, and the
    recordings and reports only if there are any. Keeping Silux is the
    default, and Esc.

    `saved`: how many recordings and reports there are. `other_copy`: where
    another Silux is (`desktop.other_copy`)."""

    def __init__(self, program: Optional[pathlib.Path] = None, helper: bool = False,
                 parent: Optional[QWidget] = None, *,
                 shortcuts: desktop.Shortcuts = desktop.Shortcuts(own=True),
                 saved: tuple[int, int] = (0, 0), other_copy: str = ""):
        super().__init__(parent)
        self.setWindowTitle(_("uninstall.title"))
        self.setModal(True)
        self._program = program
        # As it is when its path is shown: only that file goes.
        self._program_seen = uninstall.identity(program) if program is not None else None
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

        def box(text: str, ticked: bool) -> QCheckBox:
            check = QCheckBox(text)
            check.setChecked(ticked)
            check.toggled.connect(self._sync)
            layout.addWidget(check)
            return check

        def small(text: str) -> Label:
            # It may break after any slash: a long path has no spaces.
            label = Label(text.replace("/", "/\u200b"))
            label.setObjectName("Muted")
            label.setFont(theme.ui_font(m.small_pt))
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            # Under the box's text, past its indicator.
            label.setContentsMargins(24, 0, 0, 0)
            layout.addWidget(label)
            return label

        self.shortcuts_box = box(_("uninstall.shortcuts"), True) if shortcuts.own else None
        self.other_shortcut = small(_("uninstall.shortcuts.other").format(
            path=render.home_path(shortcuts.other))) if shortcuts.other else None
        if self.other_shortcut is not None and self.shortcuts_box is None:
            self.other_shortcut.setContentsMargins(0, 0, 0, 0)
        self.program_box = self.program_path = None
        if program is not None:
            self.program_box = box(_("uninstall.program"), True)
            self.program_path = small(render.home_path(program))
        # Every Silux of this user's keeps its things in the same folders, and
        # the helper is one: said once, before all of them.
        self.shared_note = None
        if other_copy:
            self.shared_note = small(_("uninstall.shared").format(path=render.home_path(other_copy)))
            self.shared_note.setContentsMargins(0, 6, 0, 0)
        self.data_box = box(_("uninstall.data"), False)
        self.saved_box = box(_("uninstall.saved").format(
            recordings=saved[0], reports=saved[1]), False) if any(saved) else None
        if self.saved_box is not None:
            # Those kept elsewhere aren't counted, and stay.
            self.saved_box.setToolTip("\n".join(
                render.home_path(folder) for folder in (registro.folder(), history.reports_dir())))
        # The whole machine's: they go by default only with the program, and
        # not with another copy that uses them.
        self.helper_box = box(_("uninstall.helper"),
                              program is not None and not other_copy) if helper else None
        if self.helper_box is not None and self.program_box is not None and not other_copy:
            self.program_box.toggled.connect(self.helper_box.setChecked)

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
        self._sync()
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
            program_seen=self._program_seen if ticked(self.program_box) else None,
            data=ticked(self.data_box),
            saved=ticked(self.saved_box),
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
