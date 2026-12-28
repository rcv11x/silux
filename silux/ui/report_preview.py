"""What the report will say, shown before it is sent or saved.

People are asked to send their report, and they should see what goes in it
first. Nothing leaves by itself: «Enviar» uploads this very text to the
author (`report_upload`), and the line above the buttons says where it goes;
«Guardar archivo…» keeps it, and the Discord link saves it, copies it and
opens Discord for them to paste it.

What goes in it: every page as the window shows it, without the machine's name,
addresses or serial numbers. When some data needs administrator rights, the
dialog says how many are missing and asks for them right there; when they
arrive, the window refreshes the text (rule 9).

The saved file ends with the annex (`annex.py`): this machine's dump, made in
another process while the dialog is open. The preview says how big it is and
that it goes in, not its two hundred kilobytes; or that it doesn't fit in what
the server takes, and only the saved file will have it.
"""

from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QPlainTextEdit,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .. import annex, render
from ..i18n import _
from . import theme
from .background import BackgroundCommand, CommandResult
from .labels import Label
from .widgets import Button


def github_breaks(markdown: str) -> str:
    """Each line on its own, as GitHub shows a comment, where the report is
    pasted: plain Markdown would join the lines of a card into a paragraph."""
    lines = markdown.split("\n")
    for n, line in enumerate(lines[:-1]):
        following = lines[n + 1]
        if (line.strip() and following.strip()
                and not line.lstrip().startswith(("|", "#"))
                and not following.lstrip().startswith("|")):
            lines[n] = line + "  "
    return "\n".join(lines)


class ReportPreviewDialog(QDialog):
    save_requested = Signal()
    # Saved, copied and Discord opened: the person pastes it there.
    send_requested = Signal()
    # «Enviar»: the window uploads `report()` (`report_upload`) and answers
    # with `set_uploaded` or `set_upload_failed`.
    upload_requested = Signal()
    permissions_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("report.preview.title"))
        m = theme.METRICS
        layout = QVBoxLayout(self)
        layout.setContentsMargins(m.page_margin, m.page_margin, m.page_margin, m.page_margin)
        layout.setSpacing(m.card_gap)

        intro = Label(_("report.preview.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.missing = Label()
        self.missing.setObjectName("Muted")
        self.missing.setWordWrap(True)
        self.grant_button = Button(_("perm.read.button"))
        self.grant_button.setObjectName("GhostButton")
        self.grant_button.clicked.connect(self.permissions_requested.emit)
        missing_row = QHBoxLayout()
        missing_row.addWidget(self.missing, 1)
        missing_row.addWidget(self.grant_button)
        layout.addLayout(missing_row)

        # Formatted, as it reads once pasted in an issue; the file keeps the
        # Markdown exactly as it is (`report`).
        self.text = QTextBrowser()
        self.text.setOpenLinks(False)
        layout.addWidget(self.text, 1)
        self._report = ""
        self._annex_job: Optional[BackgroundCommand] = None
        # The block and why there is none; both None while it is made.
        self._annex: tuple[Optional[str], Optional[str]] = (None, None)

        # What «Enviar» does with it, and then how it went; Discord beside it,
        # for whoever prefers to paste it there.
        self.upload_line = Label(_("report.upload.privacy"))
        self.upload_line.setObjectName("Muted")
        self.upload_line.setWordWrap(True)
        self.send_button = Button(_("report.preview.send"))
        self.send_button.setObjectName("LinkAction")
        self.send_button.setToolTip(_("report.preview.send.tip"))
        self.send_button.clicked.connect(self.send_requested.emit)
        line = QHBoxLayout()
        line.addWidget(self.upload_line, 1)
        line.addWidget(self.send_button)
        layout.addLayout(line)

        self.save_button = Button(_("report.preview.save"))
        self.save_button.clicked.connect(self.save_requested.emit)
        self.upload_button = Button(_("report.upload.button"))
        self.upload_button.clicked.connect(self._upload)
        close = Button(_("perm.explain.close"))
        close.clicked.connect(self.close)
        # Where it shows whatever the reader is scrolled to: «Enviar» and
        # «Guardar…» wait for the annex, and a disabled button says nothing
        # about why.
        self.annex_status = Label()
        self.annex_status.setObjectName("Muted")
        # The preview says only the annex's size: this shows it whole, as it
        # is saved and sent.
        self.annex_button = Button(_("report.annex.show"))
        self.annex_button.setObjectName("LinkAction")
        self.annex_button.clicked.connect(self._show_annex)
        self.annex_window: Optional[QDialog] = None
        buttons = QHBoxLayout()
        buttons.addWidget(self.annex_status)
        buttons.addWidget(self.annex_button)
        buttons.addStretch(1)
        buttons.addWidget(close)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.upload_button)
        layout.addLayout(buttons)
        # "ready", "sending", "sent" or "failed".
        self.upload_state = "ready"
        # How many data need permissions, whether the helper is connected,
        # and whether «Añadir y enviar» waits for the permissions' answer.
        self._missing = 0
        self._connected = False
        self._send_after_permissions = False
        # «Enviar sin ellos» chosen: the report says so (`report._asked`).
        self.sent_without = False
        # When a failed one may be sent again (`set_upload_failed`), and what
        # turns «Reintentar» on then.
        self._retry_from: Optional[float] = 0.0
        self._retry_timer = QTimer(self)
        self._retry_timer.setSingleShot(True)
        self._retry_timer.timeout.connect(self._show_upload)
        self.set_sending(False)
        self._show_upload()
        self.resize(900, 700)
        from .dialogs import keep_readable
        keep_readable(self)

    def set_sending(self, sending: bool) -> None:
        """Whether it was opened to send it («Enviar mi informe») or only to
        see it. «Enviar» is the main button either way."""
        self.sending = sending
        self._default()

    def _default(self) -> None:
        """«Enviar» is the main button, the one Enter presses, until it
        fails: then «Guardar archivo…» is, as the way left."""
        main, other = ((self.save_button, self.upload_button) if self.upload_state == "failed"
                       else (self.upload_button, self.save_button))
        # Again once enabled: a disabled default button loses it on show.
        main.setDefault(True)
        other.setDefault(False)
        for button, name in ((main, "Primary"), (other, "")):
            if button.objectName() != name:
                button.setObjectName(name)
                button.style().unpolish(button)
                button.style().polish(button)

    # -- sending it -----------------------------------------------------------

    def _upload(self) -> None:
        if (self.annex_pending() or self.upload_state in ("sending", "sent")
                or self._send_after_permissions):
            return
        if self._missing and not self._connected:
            # Without permissions part of it is missing: added first, or sent
            # as it is, as the person chooses.
            choice = self._choose_permissions()
            if choice is None:
                return
            # The last choice, not the first: what was chosen this time.
            self.sent_without = choice == 1
            if choice == 0:
                self._send_after_permissions = True
                self.upload_line.setText(_("report.upload.permissions.waiting"))
                self.permissions_requested.emit()
                return
        self._send()

    def _choose_permissions(self) -> Optional[int]:
        """0, add the permissions and send; 1, send without them; None, not now."""
        from .dialogs import ChoiceDialog

        dialog = ChoiceDialog(
            render.counted("report.upload.permissions.title", self._missing),
            _("report.upload.permissions.text"),
            _("report.upload.permissions.add"), _("report.upload.permissions.without"), self)
        dialog.exec()
        return dialog.choice()

    def set_privileged(self, connected: bool) -> None:
        """Whether the helper is connected, after each sample. The first
        answer after «Añadir y enviar» decides: sent with them, or not sent
        and why, so nothing goes without the person seeing what."""
        self._connected = connected
        if not self._send_after_permissions:
            return
        self._send_after_permissions = False
        if connected:
            self._send()
        else:
            self.upload_line.setText(_("report.upload.permissions.not_added"))
            self._show_upload()

    def _send(self) -> None:
        self.upload_state = "sending"
        self.upload_line.setText(_("report.upload.privacy"))
        self._show_upload()
        self.upload_requested.emit()

    def set_uploaded(self, number: str) -> None:
        """Sent: its number, to speak of it without saying who sent it."""
        self.upload_state = "sent"
        self.upload_line.setText(_("report.upload.sent").format(id=number))
        self._show_upload()

    def set_upload_failed(self, reason: str, retry_from: Optional[float] = 0.0) -> None:
        """Not sent, why (`render.upload_reason`), and the file as the way
        left. «Reintentar» from `retry_from` (`report_upload.retry_from`): a
        time, as a limit says; 0.0, now; None, never, as the same text would
        fail again."""
        self.upload_state = "failed"
        self._retry_from = retry_from
        self.upload_line.setText(reason)
        if retry_from:
            self._retry_timer.start(max(0, int((retry_from - time.time()) * 1000)) + 500)
        self._show_upload()

    def _show_upload(self) -> None:
        text = {"sending": "report.upload.sending", "sent": "report.upload.sent.button",
                "failed": "report.upload.retry"}.get(self.upload_state, "report.upload.button")
        self.upload_button.setText(_(text))
        failed = self.upload_state == "failed"
        retry = self._retry_from
        self.upload_button.setVisible(not (failed and retry is None))
        self.upload_button.setEnabled(
            not self.annex_pending()
            and (self.upload_state == "ready"
                 or (failed and retry is not None and retry <= time.time())))
        self._default()

    def set_report(self, text: str, missing: int) -> None:
        """Show this report; `missing` is how many data need permissions."""
        self._report = text
        self._missing = missing
        self._show()
        self.missing.setText(render.counted("report.preview.missing", missing) if missing else "")
        self.missing.setVisible(bool(missing))
        self.grant_button.setVisible(bool(missing))

    def _show(self) -> None:
        # It is rebuilt when permissions arrive: the reader stays where they were.
        bar = self.text.verticalScrollBar()
        position = bar.value()
        block, reason = self._annex
        too_large = annex.too_large_to_send(self._report, block)
        self.text.setMarkdown(github_breaks(
            self._report.rstrip("\n") + "\n"
            + annex.section(block, reason, preview=True, too_large=too_large)))
        bar.setValue(position)
        self.save_button.setEnabled(not self.annex_pending())
        self.send_button.setEnabled(not self.annex_pending())
        self._show_upload()
        self.annex_status.setText(
            _("report.annex.preparing") if self.annex_pending()
            else _("report.annex.status.none") if not block
            else _("report.annex.status.onlysaved") if too_large is not None
            else _("report.annex.status").format(summary=annex.summary_of(block)))
        self.annex_button.setVisible(bool(block))

    def _show_annex(self) -> None:
        """The annex whole, as it goes at the end of what is saved and sent."""
        block, reason = self._annex
        if not block:
            return
        window = QDialog(self)
        window.setWindowTitle(_("report.annex.show"))
        layout = QVBoxLayout(window)
        text = QPlainTextEdit(window)
        text.setReadOnly(True)
        text.setFont(theme.mono_font())
        # Its sentences, long, fit the window: read without scrolling sideways.
        text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        text.setPlainText(annex.section(block, reason).lstrip("\n"))
        layout.addWidget(text)
        window.resize(900, 650)
        window.finished.connect(window.deleteLater)
        self.annex_window = window
        window.open()

    def annex_pending(self) -> bool:
        return self._annex == (None, None)

    def start_annex(self) -> None:
        """Make this machine's annex again, unless it is being made."""
        if self._annex_job is not None:
            return
        self._annex = (None, None)
        self._annex_job = BackgroundCommand(annex.command(), timeout=annex.TIMEOUT_S, parent=self,
                                            env=annex.child_environment())
        self._annex_job.done.connect(self._annex_done)
        self._annex_job.start()
        self._show()

    def _annex_done(self, result: CommandResult) -> None:
        job, self._annex_job = self._annex_job, None
        if job is not None:
            job.wait()
            job.deleteLater()
        self._annex = ((None, annex.covered_reason(result.error)) if result.error is not None
                       else annex.outcome(result.returncode, result.stdout, result.stderr))
        self._show()

    def cancel_annex(self) -> None:
        """For when the window closes: a running QThread cannot be destroyed."""
        job, self._annex_job = self._annex_job, None
        if job is not None:
            job.done.disconnect(self._annex_done)
            job.cancel()

    def report(self, to_send: bool = False) -> str:
        """What is saved: the report, and the annex once it is made. What is
        sent, the same, unless both weigh more than the server takes: then it
        goes without the annex, and says why, as the preview did before."""
        if self.annex_pending():
            return self._report
        block, reason = self._annex
        if to_send and (weight := annex.too_large_to_send(self._report, block)) is not None:
            block, reason = None, annex.why_too_large(weight)
        return self._report.rstrip("\n") + "\n" + annex.section(block, reason)
