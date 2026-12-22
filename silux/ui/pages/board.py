"""Página de placa base.

Junta tres orígenes que responden a la misma pregunta: sobre qué está montado
esto. La tabla SMBIOS da la placa y la BIOS, el bus PCI identifica el chipset,
y `/sys/firmware` cuenta cómo arranca la máquina.

CPU-X enseña aquí seis campos. Aquí hay veinte, y ninguno inventado: todos
salen de ficheros que el kernel expone sin pedir permisos. Los que el
fabricante deja sin rellenar no se enseñan en vez de mostrar el «Default
string» que trae la BIOS de fábrica.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ... import render
from ...i18n import _
from ...model import SLOT_LIST_FAULTS, Board, Snapshot
from ...settings import Preferences
from .. import icons, theme
from ..brand import BrandLogo, LogoHeader
from ..labels import Label
from ..theme import Palette, ui_font
from ..widgets import (
    Button,
    Card,
    FoldingNotice,
    InfoGrid,
    Notice,
    NoticeBlock,
    ResponsiveRow,
    ScrollPage,
    Table,
    WrappingLine,
    clear_layout,
    let_go,
    tone_for,
)

BOARD_FIELDS = ("memory.field.vendor", "storage.col.model",
                "board.field.revision", "board.field.chassistype",
                "board.field.chassis")
FIRMWARE_FIELDS = ("memory.field.type", "memory.field.vendor",
                   "sys.field.version", "board.field.date",
                   "board.field.smbios", "board.field.secureboot", "TPM")
CHIPSET_FIELDS = ("board.field.chipset", "board.field.pciid",
                  "board.field.hostbridge")
SYSTEM_FIELDS = ("memory.field.vendor", "storage.col.model",
                 "sys.field.version", "cpu.field.family", "SKU")


PCI_HEADERS = ("board.pci.kind", "board.pci.device", "gpu.clock.link", "board.pci.max",
               "gpu.field.driver")
# The name after what the slot holds: it is what one comes to look for, its
# icon goes in the first column, and not every board gives the name.
SLOT_HEADERS = ("board.slot.holds", "board.pci.slot", "board.slot.size", "board.slot.lanes")
PCI_KINDS = {
    "gpu": "board.pci.kind.gpu", "nvme": "board.pci.kind.nvme", "sata": "board.pci.kind.sata",
    "ethernet": "board.pci.kind.ethernet", "wifi": "board.pci.kind.wifi",
    "usb": "board.pci.kind.usb", "audio": "board.pci.kind.audio",
}
PLATFORM_FIELDS = ("board.plat.iommu", "board.plat.virt", "board.plat.above4g",
                   "board.plat.sensors", "board.plat.codec")

# Cómo se nombra, en la frase del pie, cada campo que el firmware calla.
NO_DICE = {
    "memory.field.vendor": "board.na.vendor",
    "storage.col.model": "board.na.model",
    "board.field.revision": "board.na.revision",
    "board.field.chassistype": "board.na.chassistype",
    "board.field.chassis": "board.na.chassis",
}


def _board_and_bios(board: Board) -> str:
    """What tells one list of slots from another: the board's model and its
    BIOS's version. Empty without a model."""
    return " | ".join((board.vendor or "", board.name, board.bios_version or "")
                      ) if board.name else ""


class BoardPage(ScrollPage):
    elevation_requested = Signal()
    # The board whose list of slots is of no use, to be kept, or an empty
    # text when it turns out to be (`Preferences.board_without_slots`).
    slots_read = Signal(str)

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        self._without_slots = prefs.board_without_slots
        m = theme.METRICS

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        root = QWidget()
        root.setObjectName("Root")
        self.setWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(m.page_margin, m.page_margin, m.page_margin, m.page_margin)
        layout.setSpacing(m.section_gap)

        header = self._build_header()
        layout.addWidget(header)
        # Every notice together under the header.
        self.notices = NoticeBlock()
        self._notices_host = self.notices.add_host()
        layout.addWidget(self.notices)

        # Todas en una fila que se reparte sola: tres columnas cuando hay
        # sitio, dos y la última a lo ancho cuando no. En dos filas fijas, a
        # 2560 px la página era dos tarjetas medio vacías y otra debajo.
        top = bottom = ResponsiveRow(min_item_width=400, span_last=True)
        self.board = self._grid_card(top, _("nav.board"), BOARD_FIELDS)
        self.firmware = self._grid_card(top, _("storage.field.firmware"), FIRMWARE_FIELDS)
        self.chipset = self._grid_card(bottom, _("board.field.chipset"),
                                       CHIPSET_FIELDS)
        self.board_pie = Label("")
        self.board_pie.setObjectName("Muted")
        self.board_pie.setWordWrap(True)
        self.board_pie.setFont(ui_font(theme.METRICS.small_pt))
        self.board_pie.hide()
        self.board.parentWidget().body.addWidget(self.board_pie)
        self.system = self._grid_card(bottom, _("board.card.system"),
                                      SYSTEM_FIELDS)
        self.system_card = self.system.parentWidget()
        layout.addWidget(bottom)

        # The board's slots, with permissions, or a sentence where the
        # firmware's list of them can't be believed (`providers/slots.py`).
        self.slots_card = Card(_("board.card.slots"))
        self.slots_card.set_title_tooltip(_("board.card.slots.tip"))
        self.slots_summary = Label("")
        self.slots_summary.setWordWrap(True)
        self.slots_summary.setFont(ui_font(theme.METRICS.base_pt, QFont.Weight.DemiBold))
        self.slots_card.body.addWidget(self.slots_summary)
        self.slots_doubt = Label("")
        self.slots_doubt.setWordWrap(True)
        self.slots_card.body.addWidget(self.slots_doubt)
        self._slot_headers = SLOT_HEADERS
        self.slots = self._slots_table()
        self.slots_card.body.addWidget(self.slots)
        self.slots_notes = Label("")
        self.slots_notes.setObjectName("Muted")
        self.slots_notes.setWordWrap(True)
        self.slots_notes.setFont(ui_font(theme.METRICS.small_pt))
        self.slots_card.body.addWidget(self.slots_notes)
        self.slots_card.hide()
        layout.addWidget(self.slots_card)

        # Lo que cuelga del bus PCI: una sola tabla, con lo que va en una
        # ranura primero y los controladores de la placa después.
        self.pci_card = Card(_("board.card.pci"))
        self.pci = Table([_(h) for h in PCI_HEADERS], cede=(1, 4), icon_color=self._p.muted)
        self.pci_card.body.addWidget(self.pci)
        self._pci_con_ranura = False
        self.pci_pie = WrappingLine("")
        self.pci_pie.setObjectName("Muted")
        self.pci_pie.setFont(ui_font(theme.METRICS.small_pt))
        # «…comes out once permissions are given», with the button that
        # gives them: with the notices put away, nothing else here asked.
        self.elevation_button = Button(_("perm.read.button"))
        self.elevation_button.clicked.connect(self.elevation_requested)
        self.elevation_button.hide()
        self.pci_foot = FoldingNotice(self.pci_pie, tone="action")
        self.pci_foot.make_inline()
        self.pci_foot.add_button(self.elevation_button)
        # A line of the header, as what permissions would bring on every page.
        self.brand_header.column.addWidget(self.pci_foot)
        self.pci_card.hide()
        layout.addWidget(self.pci_card)

        self.platform_card = Card(_("board.card.platform"))
        self.platform = InfoGrid()
        for name in PLATFORM_FIELDS:
            self.platform.add(_(name), tooltip=_("board.tip.above4g")
                              if name == "board.plat.above4g" else "")
        self.platform_card.body.addWidget(self.platform)
        bottom.add(self.platform_card)
        layout.addStretch(1)

        self._notice_signature: tuple = ()

    @staticmethod
    def _grid_card(host: ResponsiveRow, title: str, fields: tuple[str, ...]) -> InfoGrid:
        card = Card(title)
        grid = InfoGrid()
        for name in fields:
            grid.add(_(name))
        card.body.addWidget(grid)
        host.add(card)
        return grid

    def _build_header(self) -> Card:
        card = Card()
        self.title = Label(_("board.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.subtitle = Label("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)

        # The maker's logo at the left of the whole header, as on CPU's.
        self.brand = BrandLogo("nav.board", self._p)
        self.brand_header = LogoHeader(self.brand)
        self.brand_header.column.setSpacing(card.body.spacing())
        self.brand_header.column.addWidget(self.title)
        self.brand_header.column.addWidget(self.subtitle)
        card.body.addWidget(self.brand_header)
        return card

    # -- actualización ------------------------------------------------------

    def apply(self, snapshot: Snapshot) -> None:
        board = snapshot.board

        self.title.setText(render.board_name(board))
        # Whoever makes what the title names. A virtual machine's firmware
        # may carry its host's names: the section's own icon.
        self.brand.set_board(None if snapshot.cpu.in_virtual_machine else board)
        self.subtitle.setText(self._subtitle(board))
        self.subtitle.setVisible(bool(self.subtitle.text()))

        d = render.DASH
        # What the firmware leaves unfilled the board still has (a revision,
        # a chassis maker): «—», and why in its tooltip. A
        # virtual machine has no board: there the rows go, and the line under
        # the card says why.
        virtual = snapshot.cpu.in_virtual_machine
        for clave, valor in (
                ("memory.field.vendor", render.maker(board.vendor)),
                ("storage.col.model", board.name),
                ("board.field.revision", board.version),
                ("board.field.chassistype", _(board.chassis) if board.chassis else None),
                ("board.field.chassis", render.maker(board.chassis_vendor))):
            why = None if valor else _("board.unfilled").format(campos=_(NO_DICE[clave]))
            self.board.set(_(clave), valor or d, tooltip=why)
            self.board.set_visible(_(clave), bool(valor) or not virtual)
        pie = [_("board.virtual")] if virtual else []

        f = self.firmware.set
        f(_("memory.field.type"), render.firmware_type(board) or d)
        f(_("memory.field.vendor"), render.maker(board.bios_vendor) or d)
        f(_("sys.field.version"), board.bios_version or d)
        f(_("board.field.date"), render.bios_date(board.bios_date) or d)
        # SeaBIOS writes «0.0»: a field left at zero, not a release.
        revision = board.bios_release if board.bios_release not in (None, "", "0.0") else None
        f(_("board.field.smbios"), revision or d, tooltip=_("board.tip.bios"))
        self.firmware.set_visible(_("board.field.smbios"), revision is not None)
        f(_("board.field.secureboot"), self._secure_boot(board))
        # Secure Boot is UEFI's: with a legacy BIOS there is none. What doesn't
        # exist has no row; why, on the card's title (docs/convenciones.md).
        legacy_bios = board.secure_boot is None and not board.firmware_uefi
        self.firmware.set_visible(_("board.field.secureboot"), not legacy_bios)
        self.firmware.parentWidget().set_title_tooltip(
            _("board.na.secureboot.legacy") if legacy_bios else "")
        f("TPM", board.tpm_version or _("board.notdetected"))

        c = self.chipset.set
        c(_("board.field.chipset"), render.board_chipset(board))
        c(_("board.field.pciid"), board.chipset_full or d,
          tooltip=_("board.tip.chipset"))
        # 00:00.0 by its class: a host bridge, which pci.ids names as its
        # maker does («Root Complex», «Host Bridge/DRAM Registers»), not
        # always a memory controller.
        c(_("board.field.hostbridge"), board.host_bridge or d,
          tooltip=_("board.tip.memctl"))
        # pci.ids gives some PCHs only their codename («Wildcat Point-LP»),
        # and doesn't know one newer than the file at all. No «—»: on a SoC
        # (an APU's FCH, an N100's PCH) and in a virtual machine there is no
        # separate chipset to be missing. The row hides, why on the card's
        # title.
        codename_only = not board.chipset and bool(board.chipset_full)
        unknown = not board.chipset and not board.chipset_full
        self.chipset.set_visible(_("board.field.chipset"), not (codename_only or unknown))
        self.chipset.set_visible(_("board.field.pciid"), not unknown)
        self.chipset.parentWidget().set_title_tooltip(
            _("board.na.chipset.codename") if codename_only
            else _("board.na.chipset.unknown") if unknown else "")

        # «Equipo» es para los de marca, donde el firmware dice qué equipo es
        # («ThinkCentre M80q»). En una placa suelta esos campos son códigos de
        # fábrica («-CF», «MS-7D23», «1.0») que repiten la placa o no dicen
        # nada: la tarjeta se va y se dice por qué. En crudo siguen en el
        # informe, que es donde sirven.
        de_marca = bool(board.system_display_name)
        self.system_card.setVisible(de_marca)
        if de_marca:
            for clave, valor in (
                    ("memory.field.vendor", render.maker(board.system_vendor)),
                    ("storage.col.model", board.system_name),
                    ("sys.field.version", board.system_version),
                    ("cpu.field.family", board.system_family),
                    ("SKU", board.system_sku)):
                nombre = _(clave) if clave != "SKU" else clave
                self.system.set(nombre, valor or d)
                self.system.set_visible(nombre, bool(valor))
        # Without it, the card «Equipo» isn't there: why, on the board card's
        # title.
        self.board.parentWidget().set_title_tooltip(
            "" if de_marca or virtual
            else _("board.nosystem.built" if board.maker_built else "board.nosystem"))
        self.board_pie.setText(" ".join(pie))
        self.board_pie.setVisible(bool(pie))

        self._apply_slots(snapshot)
        self._apply_pci(snapshot)
        self._apply_platform(snapshot)
        self._apply_notices(snapshot)

    def _slots_table(self) -> Table:
        return Table([_(h) for h in self._slot_headers], cede=(0, 1), icon_color=self._p.muted)

    def _apply_slots(self, snapshot: Snapshot) -> None:
        slots, doubts = snapshot.board_slots, snapshot.board_slots_doubts
        board = _board_and_bios(snapshot.board)
        if board and (slots or doubts):
            useless = board if not slots and doubts & SLOT_LIST_FAULTS else ""
            if useless != self._without_slots:
                self._without_slots = useless
                self.slots_read.emit(useless)
        known_useless = bool(board) and board == self._without_slots
        doubt = (None if slots else render.slots_doubt(doubts)
                 or (_("board.slots.doubt") if known_useless else None))
        self.slots_card.setVisible(bool(slots or doubt))
        self.slots_doubt.setText(doubt or "")
        self.slots_doubt.setVisible(bool(doubt))
        for piece in (self.slots_summary, self.slots, self.slots_notes):
            piece.setVisible(bool(slots))
        # Asked for only where it may bring something: not of a laptop or a
        # virtual machine, nor of a board already read.
        locked = (bool(snapshot.pci_devices and snapshot.permission_notes)
                  and not (slots or doubts or known_useless))
        self.pci_pie.setText(_("board.pci.slots.locked") if locked else "")
        self.pci_pie.setToolTip(_("board.pci.slots.locked.tip"))
        self.pci_foot.setVisible(locked)
        state = snapshot.privileged
        self.elevation_button.setVisible(
            locked and state.supported and not (state.already_root or state.outdated))
        if slots:
            self._fill_slots(snapshot)

    def _fill_slots(self, snapshot: Snapshot) -> None:
        slots = snapshot.board_slots
        headers = tuple(h for h in SLOT_HEADERS
                        if h != "board.pci.slot" or any(slot.name for slot in slots))
        if headers != self._slot_headers:
            self._slot_headers = headers
            table = self._slots_table()
            self.slots_card.body.replaceWidget(self.slots, table)
            let_go(self.slots)
            self.slots = table
        self.slots_summary.setText(render.slots_summary(slots))
        size, lanes = headers.index("board.slot.size"), headers.index("board.slot.lanes")
        rows, tips = [], {}
        for number, slot in enumerate(slots):
            cells = {"board.slot.holds": render.slot_contents(slot),
                     "board.pci.slot": slot.name or "",
                     "board.slot.size": render.slot_size(slot),
                     "board.slot.lanes": render.slot_lanes(slot)}
            rows.append([cells[h] for h in headers])
            if slot.why:
                tips[number, 0] = render.slot_unknown_why(slot)
            if cells["board.slot.size"] == render.DASH:
                tips[number, size] = _("board.slot.size.unknown")
            if slot.lanes is None:
                tips[number, lanes] = _("board.slot.lanes.unknown")
        icons_by_address = self._pci_icons(snapshot)
        self.slots.set_rows(
            rows, tooltips=[_("board.pci.address").format(direccion=slot.address)
                            if slot.address else "" for slot in slots], cell_tips=tips,
            kinds=[next(filter(None, map(icons_by_address.get, slot.device_addresses)), None)
                   for slot in slots])
        for number, slot in enumerate(slots):
            # What is free is what one comes to look for.
            self.slots.set_cell_tone(number, 0, "yes" if slot.state == "free" else "",
                                     symbol=False)
        notes = " ".join(render.slots_notes(slots))
        self.slots_notes.setText(notes)
        self.slots_notes.setVisible(bool(notes))

    @staticmethod
    def _pci_icons(snapshot: Snapshot) -> dict[str, Optional[str]]:
        """The icon of each device of the PCI table, by its address."""
        interfaces = {i.pci_slot: i for i in snapshot.network if i.pci_slot}
        return {d.slot: icons.pci_icon(d, interfaces.get(d.slot), snapshot.cpu.in_virtual_machine)
                for d in snapshot.pci_devices}

    def _apply_pci(self, snapshot: Snapshot) -> None:
        dispositivos = snapshot.pci_devices
        self.pci_card.setVisible(bool(dispositivos))
        if not dispositivos:
            return
        # La columna «Ranura» solo existe cuando hay algún nombre que poner:
        # sale de la tabla del firmware, que pide permisos. Sin ellos, una
        # línea al pie en vez de una columna de guiones o de candados.
        con_ranura = any(d.slot_name for d in dispositivos)
        if con_ranura != self._pci_con_ranura:
            self._pci_con_ranura = con_ranura
            cabeceras = PCI_HEADERS + (("board.pci.slot",) if con_ranura else ())
            nueva = Table([_(h) for h in cabeceras], cede=(1, 4), icon_color=self._p.muted)
            self.pci_card.body.replaceWidget(self.pci, nueva)
            let_go(self.pci)
            self.pci = nueva
        # El sonido que comparte tarjeta con una gráfica (misma dirección,
        # otra función) es su salida HDMI: no está «en la placa».
        de_graficas = {d.slot.rsplit(".", 1)[0] for d in dispositivos if d.kind == "gpu"}
        # What a hypervisor emulates is not on a board or in a processor.
        virtual = snapshot.cpu.in_virtual_machine
        graficas = {g.pci_slot: g for g in snapshot.gpus}
        # On an APU the processor's USB and sound share the integrated GPU's
        # PCI device: they are the processor's, not the GPU's.
        integrated_by_device = {slot.rsplit(".", 1)[0]: g for slot, g in graficas.items()
                                if slot and g.built_in}
        filas, pistas = [], []
        for d in dispositivos:
            grafica = graficas.get(d.slot)
            if grafica is None and d.kind == "gpu":
                # A second function of the same GPU (an old Intel's «secondary»).
                grafica = next((g for slot, g in graficas.items()
                                if slot and slot.rsplit(".", 1)[0] == d.slot.rsplit(".", 1)[0]),
                               None)
            built = grafica is not None and bool(grafica.built_in) and not grafica.suspended
            if virtual:
                donde = _("board.pci.virtual")
            elif grafica is not None and grafica.suspended:
                # A laptop's dedicated card asleep: its link is not read so as
                # not to wake it. It used to say «en el procesador».
                donde = _("board.pci.asleep")
            elif grafica is not None and grafica.built_in:
                donde = render.built_in(grafica.built_in)
            elif d.kind == "gpu":
                donde = render.built_in(d.built_in) if d.built_in else _("board.pci.onboard")
            elif (integrated := integrated_by_device.get(d.slot.rsplit(".", 1)[0])) is not None:
                donde = render.built_in(integrated.built_in)
            elif d.slot.rsplit(".", 1)[0] in de_graficas:
                donde = _("board.pci.ongpu")
            elif (owner := render.sound_graphics(
                    d.slot, d.hdmi_audio, snapshot.gpus, snapshot.pci_devices)) is not None:
                # Sound apart from any card's device: the card the kernel
                # links it to (an Arc's, behind its own switch port), or, all
                # HDMI, the integrated graphics' (Haswell's at 00:03.0, its
                # GPU at 00:02.0), by the same rule as Devices. Without one,
                # it stays as it was.
                donde = render.graphics_where(owner)
            else:
                donde = _("board.pci.onboard")
            nombre = d.name or render.pci_unnamed(d) or render.DASH
            if d.kind == "gpu" and d.slot in graficas:
                # As on Graphics: an integrated GPU nobody names isn't
                # titled by its pci.ids codename here either.
                nombre = render.gpu_name(graficas[d.slot])
            if d.kind in ("ethernet", "wifi") and d.name:
                nombre = render.with_maker(d.vendor, d.name)
            fila = [_(PCI_KINDS[d.kind]), nombre,
                    render.pcie_link(d.link) if d.link and not built else donde,
                    render.pcie_link(d.link, maximum=True) if d.link and not built else "",
                    d.driver or render.DASH]
            if con_ranura:
                fila.append(d.slot_name or "")
            filas.append(fila)
            pistas.append(_("board.pci.address").format(direccion=d.slot))
        icons_by_address = self._pci_icons(snapshot)
        self.pci.set_rows(filas, tooltips=pistas,
                          kinds=[icons_by_address[d.slot] for d in dispositivos])

    def _apply_platform(self, snapshot: Snapshot) -> None:
        plataforma = snapshot.platform
        chip = render.chip_name(plataforma.sensor_chip).upper() if plataforma.sensor_chip else None
        filas = (
            ("board.plat.iommu", render.iommu(plataforma)),
            ("board.plat.virt", render.virtualization(plataforma)),
            ("board.plat.above4g", render.above_4g(plataforma)),
            ("board.plat.sensors", chip),
            ("board.plat.codec", plataforma.audio_codec),
        )
        for clave, valor in filas:
            self.platform.set(_(clave), valor or render.DASH)
            self.platform.set_visible(_(clave), bool(valor))

    @staticmethod
    def _subtitle(board: Board) -> str:
        # One line of what sets it apart: «Sobremesa · AMD X570». The
        # firmware, TPM and Secure Boot are in their card's rows (the
        # author's review of the headers).
        parts = [_(board.chassis) if board.chassis else None, board.chipset]
        if any(parts):
            return " · ".join(p for p in parts if p)
        if render.firmware_type(board):
            return ""
        return _("board.nofirmware")

    @staticmethod
    def _secure_boot(board: Board) -> str:
        return {True: _("board.on"), False: _("board.off"),
                None: _("board.unreadable")}[board.secure_boot]

    def _apply_notices(self, snapshot: Snapshot) -> None:
        notes = snapshot.notes_for("board")
        signature = tuple((n.path, n.need, n.title, n.message, n.hint) for n in notes)
        if signature == self._notice_signature:
            return
        self._notice_signature = signature

        clear_layout(self._notices_host)
        for note in notes:
            self._notices_host.addWidget(
                Notice(render.note_title(note),
                       note.message, note.hint, tone=tone_for(note.need))
            )
        self.notices.settle()
