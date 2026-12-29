"""Página de sistema: sobre qué software corre esto.

Es la única sección que no habla de hardware, y está aquí porque las preguntas
que responde (qué kernel, cuánta memoria queda, desde cuándo está encendido)
son las que uno se hace justo después de mirar los sensores.

El reparto de memoria se enseña como barra además de como cifras: que el
espacio «libre» de Linux sea pequeño no es un problema, es el diseño, y una
barra donde la caché ocupa su parte lo explica sin párrafos.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ... import harmless_errors, render
from ...i18n import _
from ...model import Snapshot, System
from ...settings import Preferences
from .. import theme
from ..brand import BrandLogo, LogoHeader
from ..labels import Label
from ..theme import Palette, ui_font
from ..widgets import (
    Card,
    InfoGrid,
    Notice,
    NoticeBlock,
    Plegable,
    ResponsiveRow,
    ScrollPage,
    Table,
    clear_layout,
    let_go,
    tone_for,
)

# Claves, no texto ni `_()`: estas tuplas se evalúan al importar el módulo,
# cuando todavía no se sabe qué idioma quiere el usuario. La traducción ocurre
# al montar cada rejilla.
OS_FIELDS = ("sys.field.distro", "sys.field.version", "sys.os.variant",
             "sys.os.id", "sys.field.hostname", "sys.os.packages", "sys.os.timezone",
             "sys.os.locale")
KERNEL_FIELDS = ("sys.kernel.name", "sys.kernel.arch", "sys.field.build",
                 "sys.kernel.init", "sys.kernel.container", "sys.kernel.desktop",
                 "sys.field.session",
                 "sys.kernel.shell", "sys.kernel.graphics", "sys.kernel.access",
                 "sys.kernel.tainted")
ACTIVITY_FIELDS = ("sys.field.since", "sys.field.uptime", "sys.act.load", "sys.act.processes",
                   "sys.act.threads", "sys.field.openfiles", "sys.act.failed",
                   "sys.act.kernelerrors")
SECURITY_FIELDS = ("sys.vuln.known", "sys.vuln.unaffected", "sys.vuln.mitigated",
                   "sys.vuln.open", "sys.vuln.unknown")
BOOT_FIELDS = ("sys.boot.loader", "sys.boot.entry") + tuple(
    clave for clave, _campo in render.BOOT_PHASES) + ("sys.boot.cmdline",)


# In `render`, where formatting lives: the terminal writes it too.
format_uptime = render.uptime


class HarmlessMessages(QWidget):
    """The kernel's messages that aren't a fault, in grey: each one and,
    under it, why it is normal."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._messages: tuple = ()
        self._rows = QVBoxLayout(self)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.setSpacing(theme.METRICS.card_gap)

    def set_messages(self, messages: tuple[tuple[str, int, str], ...]) -> None:
        if messages == self._messages:
            return
        self._messages = messages
        clear_layout(self._rows)
        for text, times, reason in messages:
            pair = QVBoxLayout()
            pair.setSpacing(2)
            pair.addWidget(self._line(render.kernel_message(text, times),
                                      theme.METRICS.small_pt))
            pair.addWidget(self._line(render.harmless_reason(reason),
                                      theme.METRICS.small_pt))
            self._rows.addLayout(pair)

    @staticmethod
    def _line(text: str, size: int) -> Label:
        label = Label(text)
        label.setObjectName("Muted")
        label.setWordWrap(True)
        label.setFont(ui_font(size))
        return label

    def report_lines(self) -> list[str]:
        """A list, each why under its message."""
        return [line for text, times, reason in self._messages
                for line in (f"- {render.kernel_message(text, times)}",
                             f"  - {render.harmless_reason(reason)}")]


class SystemPage(ScrollPage):
    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        m = theme.METRICS

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        root = QWidget()
        root.setObjectName("Root")
        self.setWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(m.page_margin, m.page_margin, m.page_margin, m.page_margin)
        layout.setSpacing(m.section_gap)

        layout.addWidget(self._build_header())
        # Every notice together under the header.
        self.notices = NoticeBlock()
        self._notices_host = self.notices.add_host()
        layout.addWidget(self.notices)
        self._notice_signature: tuple = ()

        # La memoria no está aquí: tenía su barra y su tabla entera, las
        # mismas que la página de Memoria, y era la tercera vez que salían.
        # Esta página empieza por lo que es suyo: qué sistema es.
        # Las tres en una fila que se reparte sola (ver `BoardPage`).
        row = ResponsiveRow(min_item_width=400, span_last=True)
        self.os = self._grid_card(row, _("sys.card.os"), OS_FIELDS, "nav.system")
        self.kernel = self._grid_card(row, _("sys.card.kernel"), KERNEL_FIELDS, "topic.kernel")
        activity_card = Card(_("sys.card.activity"), kind="nav.sensors", color=self._p.muted)
        self.activity = InfoGrid()
        for name in ACTIVITY_FIELDS:
            self.activity.add(_(name))
        activity_card.body.addWidget(self.activity)
        row.add(activity_card)
        layout.addWidget(row)

        self.kernel_errors_card = Card(_("sys.card.kernelerrors"), kind="topic.errors",
                                       color=self._p.muted)
        # The message cut where it doesn't fit; whole in its tooltip.
        self.kernel_errors = Table([_("sys.kerr.message"), _("sys.kerr.times")],
                                   numeric=(False, True), cede=(0,))
        self.kernel_errors_card.body.addWidget(self.kernel_errors)
        self.kernel_errors_pie = Label("")
        self.kernel_errors_pie.setObjectName("Muted")
        self.kernel_errors_pie.setWordWrap(True)
        self.kernel_errors_pie.setFont(ui_font(theme.METRICS.small_pt))
        self.kernel_errors_pie.hide()
        self.kernel_errors_card.body.addWidget(self.kernel_errors_pie)
        self.kernel_errors_card.hide()
        layout.addWidget(self.kernel_errors_card)

        # What the kernel wrote as an error and isn't a fault: in sight, in
        # grey and apart, each with why.
        self.harmless_card = Card(_("sys.card.kernelharmless"), kind="topic.kernel",
                                  color=self._p.muted)
        self.harmless_card.set_title_tooltip(_("sys.kerr.harmless.tip"))
        self.harmless = HarmlessMessages()
        self.harmless_card.body.addWidget(self.harmless)
        self.harmless_card.hide()
        layout.addWidget(self.harmless_card)

        # Las mitigaciones del procesador: el resumen a la vista y la lista,
        # con el texto del kernel tal cual, plegada.
        self.security_card = Card(_("sys.card.security"), kind="topic.security",
                                  color=self._p.muted)
        self.security = InfoGrid()
        for name in SECURITY_FIELDS:
            self.security.add(_(name))
        self.security_card.body.addWidget(self.security)
        self.vuln_fold = Plegable(_("sys.vuln.list"))
        self.vulns = InfoGrid()
        self.vuln_fold.body.addWidget(self.vulns)
        self.security_card.body.addWidget(self.vuln_fold)
        self.security_card.hide()
        self._vuln_signature: tuple = ()

        # The vulnerabilities and swap, one over the other beside the boot:
        # the swap alone took half the width for one line.
        abajo = ResponsiveRow(min_item_width=400, span_last=True)
        self.swap_card = Card(_("sys.card.swap"), kind="topic.swap", color=self._p.muted)
        self.swap = InfoGrid()
        self.swap_card.body.addWidget(self.swap)
        self._swap_signature: tuple = ()
        column = QWidget()
        stacked = QVBoxLayout(column)
        stacked.setContentsMargins(0, 0, 0, 0)
        stacked.setSpacing(m.section_gap)
        stacked.addWidget(self.security_card)
        stacked.addWidget(self.swap_card)
        stacked.addStretch(1)
        abajo.add(column)
        self.boot_card = Card(_("sys.card.boot"), kind="topic.boot", color=self._p.muted)
        self.boot = InfoGrid()
        for name in BOOT_FIELDS:
            self.boot.add(_(name))
        self.boot_card.body.addWidget(self.boot)
        # What the firmware of a machine described by a device tree has no
        # way to say, once and not on two dashes.
        self.boot_foot = Label(_("sys.boot.devicetree"))
        self.boot_foot.setObjectName("Muted")
        self.boot_foot.setWordWrap(True)
        self.boot_foot.setFont(ui_font(theme.METRICS.small_pt))
        self.boot_foot.hide()
        self.boot_card.body.addWidget(self.boot_foot)
        abajo.add(self.boot_card)
        layout.addWidget(abajo)
        # Lo que este equipo no publica, dicho: el arranque de un GRUB.
        self.extra_pie = Label("")
        self.extra_pie.setObjectName("Muted")
        self.extra_pie.setWordWrap(True)
        self.extra_pie.setFont(ui_font(theme.METRICS.small_pt))
        self.extra_pie.hide()
        layout.addWidget(self.extra_pie)

        layout.addStretch(1)

    def _grid_card(self, host: ResponsiveRow, title: str, fields: tuple[str, ...],
                   kind: str) -> InfoGrid:
        card = Card(title, kind=kind, color=self._p.muted)
        grid = InfoGrid()
        for name in fields:
            grid.add(_(name))
        card.body.addWidget(grid)
        host.add(card)
        return grid

    def _build_header(self) -> QWidget:
        card = Card()
        self.title = Label(_("sys.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        self.subtitle = Label("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)

        # The distribution's logo at the left of the header, as CPU's and
        # Graphics' makers; none until one is found.
        self.brand = BrandLogo("nav.system", self._p)
        self.brand.set_distribution(())
        header = LogoHeader(self.brand)
        header.column.setSpacing(card.body.spacing())
        header.column.addWidget(self.title)
        header.column.addWidget(self.subtitle)
        card.body.addWidget(header)
        return card

    # -- actualización ------------------------------------------------------

    def apply(self, snapshot: Snapshot) -> None:
        system = snapshot.system
        d = render.DASH

        self.title.setText(system.distribution or _("sys.unknown"))
        # The icon the system has for itself (os-release's LOGO=); nothing
        # where it names none or doesn't have it.
        self.brand.set_distribution(system.logo_files)
        # One line of what sets it apart (the author's review of the headers).
        self.subtitle.setText(render.system_header_line(system))
        self._apply_notices(snapshot)

        o = self.os.set
        o(_("sys.field.distro"), system.distribution or d)
        # A rolling distribution has no version, and hardly any declares a
        # variant: not a datum missing, so no row; which, on the card's title
        # (docs/convenciones.md).
        o(_("sys.field.version"), system.version_id or d)
        o(_("sys.os.variant"), system.variant or d)
        self.os.set_visible(_("sys.field.version"), bool(system.version_id))
        self.os.set_visible(_("sys.os.variant"), bool(system.variant))
        undeclared = [_(key).lower() for key, value in (
            ("sys.field.version", system.version_id), ("sys.os.variant", system.variant))
            if not value]
        self.os.parentWidget().set_title_tooltip(
            _("sys.os.undeclared").format(campos=_("sys.and").join(undeclared))
            if undeclared else "")
        o(_("sys.os.id"), system.distribution_id or d)
        o(_("sys.field.hostname"), system.hostname or d)
        for key, value in (("sys.os.packages", render.packages(system.packages)),
                           ("sys.os.timezone", system.timezone),
                           ("sys.os.locale", system.locale)):
            o(_(key), value or d)
            self.os.set_visible(_(key), bool(value))

        k = self.kernel.set
        k(_("sys.kernel.name"), system.kernel or d)
        k(_("sys.kernel.arch"), system.architecture or d)
        k(_("sys.field.build"), system.kernel_build or d)
        k(_("sys.kernel.init"), system.init or d)
        # Only inside one (docs/convenciones.md): its disks, sensors and
        # permissions are the host's.
        k(_("sys.kernel.container"),
          render.container_name(system.container) if system.container else d,
          tooltip=_("sys.tip.container") if system.container else None)
        self.kernel.set_visible(_("sys.kernel.container"), bool(system.container))
        k(_("sys.kernel.desktop"), render.desktop(system.desktop, system.desktop_version) or d)
        k(_("sys.field.session"), system.session_type or d)
        # Not declared by the environment Silux was opened from: there is a
        # desktop and a session, unknown here. «—», why in its tooltip.
        for key, value, what in (("sys.kernel.desktop", system.desktop, "sys.na.what.desktop"),
                                 ("sys.field.session", system.session_type,
                                  "sys.na.what.session")):
            if not value:
                k(_(key), d, tooltip=_("sys.na.desktop.one").format(what=_(what)))
        k(_("sys.kernel.shell"), system.shell or d)
        graficos = render.graphics_stack(snapshot)
        k(_("sys.kernel.graphics"), graficos or d)
        self.kernel.set_visible(_("sys.kernel.graphics"), bool(graficos))
        access = render.access_control(system.access_control)
        k(_("sys.kernel.access"), access or d, tooltip=_("sys.access.tip"))
        self.kernel.set_visible(_("sys.kernel.access"), access is not None)
        k(_("sys.kernel.tainted"), render.tainted(system.tainted, render.taint_culprits(snapshot)),
          tooltip=_("sys.taint.tip").format(mask=system.tainted or 0))
        self.kernel.set_visible(_("sys.kernel.tainted"), system.tainted is not None)

        a = self.activity.set
        a(_("sys.field.since"), system.boot_time or d)
        a(_("sys.field.uptime"), format_uptime(system.uptime_seconds))
        a(_("sys.act.processes"), render.thousands(system.processes))
        a(_("sys.act.threads"), render.thousands(system.threads))
        a(_("sys.field.openfiles"), render.thousands(system.open_files))
        cpu = snapshot.cpu
        load = (render.load_average(cpu.load_average, cpu.total_threads)
                if cpu is not None and cpu.load_average else None)
        for key, value, tip in (
                ("sys.act.load", load, "sys.load.tip"),
                ("sys.act.failed", render.failed_units(system.failed_units, snapshot.network), ""),
                ("sys.act.kernelerrors", render.kernel_errors(
                    system.kernel_errors, system.kernel_journal_readable,
                    system.cpu_vendor_id), "")):
            a(_(key), value or d, tooltip=_(tip) if tip else "")
            self.activity.set_visible(_(key), value is not None)
        self._apply_kernel_errors(system)

        self._apply_security(system)
        self._apply_swap(system)
        self._apply_boot(system, snapshot.board.named_by_device_tree)

    def _apply_kernel_errors(self, system: System) -> None:
        errors, harmless = harmless_errors.split(system.kernel_errors or (), system.cpu_vendor_id)
        self.harmless_card.setVisible(bool(harmless))
        self.harmless.set_messages(harmless)
        groups = sorted(errors, key=lambda g: -g[1])
        self.kernel_errors_card.setVisible(bool(groups))
        if not groups:
            return
        rows = [(text, render.thousands(times))
                for text, times in groups[:render.KERNEL_ERRORS_SHOWN]]
        self.kernel_errors.set_rows(rows, tooltips=[text for text, _times in rows])
        rest = len(groups) - render.KERNEL_ERRORS_SHOWN
        self.kernel_errors_pie.setText(render.counted("sys.kerr.more", rest) if rest > 0 else "")
        self.kernel_errors_pie.setVisible(rest > 0)

    def _apply_notices(self, snapshot: Snapshot) -> None:
        notes = snapshot.notes_for("system")
        signature = tuple((n.path, n.need, n.title, n.message, n.hint) for n in notes)
        if signature == self._notice_signature:
            return
        self._notice_signature = signature
        clear_layout(self._notices_host)
        for note in notes:
            self._notices_host.addWidget(
                Notice(render.note_title(note),
                       note.message, note.hint, tone=tone_for(note.need)))
        self.notices.settle()

    def _apply_security(self, system: System) -> None:
        todas = system.vulnerabilities
        self.security_card.setVisible(bool(todas))
        if not todas:
            return
        cuenta = {estado: sum(1 for v in todas if v.state == estado)
                  for estado in ("unaffected", "mitigated", "vulnerable", "unknown")}
        s = self.security.set
        s(_("sys.vuln.known"), str(len(todas)))
        s(_("sys.vuln.unaffected"), str(cuenta["unaffected"]))
        s(_("sys.vuln.mitigated"), str(cuenta["mitigated"]))
        s(_("sys.vuln.open"), str(cuenta["vulnerable"]) if cuenta["vulnerable"]
          else _("sys.vuln.none"))
        # What the kernel itself does not know («Unknown: No mitigations» in a
        # QEMU guest) counted nowhere: 17 known, 8 + 6 + 2 said.
        # Which ones, as the kernel words them, in its tooltip: the list below
        # is of those that affect this processor, and of these it isn't known.
        s(_("sys.vuln.unknown"), str(cuenta["unknown"]),
          tooltip="\n".join(f"{v.name}: {v.status}" for v in todas if v.state == "unknown"))
        self.security.set_visible(_("sys.vuln.unknown"), bool(cuenta["unknown"]))
        # In the list, those that affect it: the ones that don't, and those
        # the kernel doesn't know about, are counted above.
        firma = tuple((v.name, v.status) for v in todas
                      if v.state in ("mitigated", "vulnerable"))
        if firma != self._vuln_signature:
            self._vuln_signature = firma
            self.vulns = self._rejilla_nueva(self.vuln_fold.body, self.vulns, firma)
        self.vuln_fold.setVisible(bool(firma))

    def _apply_swap(self, system: System) -> None:
        filas = tuple((render.swap_name(s), render.swap_summary(s)) for s in system.swaps)
        if not filas:
            filas = ((_("sys.swap.label"), _("sys.swap.none")),)
        nombres = tuple(n for n, _v in filas)
        if nombres != self._swap_signature:
            self._swap_signature = nombres
            self.swap = self._rejilla_nueva(self.swap_card.body, self.swap, filas)
        else:
            for nombre, valor in filas:
                self.swap.set(nombre, valor)

    def _apply_boot(self, system: System, device_tree: bool = False) -> None:
        boot = system.boot
        phases = dict(render.boot_phases(boot))
        has_any = bool(boot.loader or boot.entry or phases or boot.cmdline)
        self.boot_card.setVisible(has_any)
        # Only what is really missing. Fedora's GRUB doesn't publish its
        # times, but the firmware does (FPDT), and from the kernel on systemd
        # gives them with any loader. A phase that took place and isn't
        # published: «—», why in its tooltip. Without a boot
        # card at all, the line under the page says why.
        whys: dict[str, str] = {}
        # systemd takes those two times from UEFI or ACPI, and such a machine
        # started with neither.
        untold = has_any and device_tree and boot.firmware_s is None
        self.boot_foot.setVisible(untold)
        if has_any:
            if boot.firmware_s is None and not untold:
                # Without a loader's name, not «Gestor de arranque no lo
                # publica» with the generic word standing in for one.
                why = (_("sys.boot.nofirmware").format(gestor=boot.loader)
                       if boot.loader else _("sys.boot.nofirmware.unknown"))
                whys.update(dict.fromkeys(("sys.boot.phase.firmware", "sys.boot.phase.loader"),
                                          why))
            if boot.kernel_s is None:
                # Only systemd measures those: on OpenRC there is nobody that
                # «did not answer».
                why = (_("sys.boot.nosystemd") if system.init in (None, "systemd")
                       else _("sys.boot.notsystemd").format(init=system.init))
                whys.update(dict.fromkeys(("sys.boot.phase.kernel", "sys.boot.phase.userspace"),
                                          why))
            elif boot.userspace_s is None:
                whys["sys.boot.phase.userspace"] = _("sys.boot.unfinished")
        line = "" if has_any else _("sys.boot.unpublished")
        self.extra_pie.setText(line)
        self.extra_pie.setVisible(bool(line))
        # One row per phase: in a single line the six figures didn't fit in
        # the card and were cut.
        values = {"sys.boot.loader": boot.loader, "sys.boot.entry": boot.entry, **phases,
                  "sys.boot.cmdline": " ".join(boot.cmdline)}
        # The total adds only the phases measured: with one missing it read as
        # the whole boot, under its «—». Then it isn't shown.
        if whys or untold:
            values.pop("sys.boot.phase.total", None)
        for key in BOOT_FIELDS:
            value = values.get(key)
            why = None if value else whys.get(key)
            self.boot.set(_(key), value or render.DASH, tooltip=why)
            self.boot.set_visible(_(key), bool(value) or why is not None)

    @staticmethod
    def _rejilla_nueva(donde, vieja: InfoGrid, filas) -> InfoGrid:
        """Una rejilla con esas filas en el sitio de la que había.

        Para las listas que cambian de forma: un intercambio que se activa,
        una entrada que desaparece. Se rehace solo cuando cambian los nombres.
        """
        nueva = InfoGrid()
        for nombre, valor in filas:
            nueva.add(nombre)
            nueva.set(nombre, valor)
        donde.replaceWidget(vieja, nueva)
        let_go(vieja)
        return nueva

