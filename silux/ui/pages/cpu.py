"""Página de CPU: qué procesador es este.

Responde a una sola pregunta, y por eso todo lo que cambia con el tiempo se
mudó a la página de Monitor. Lo único vivo que queda es una tira compacta
arriba con cuatro cifras: ver el reloj actual de reojo forma parte de lo que
se espera de una herramienta de identificación, pero una gráfica de un minuto
no pinta nada entre la familia y el stepping.

El árbol de widgets se construye una vez y después solo se actualizan textos:
repintar es barato, recrear widgets cada segundo hace parpadear la ventana y
pierde la selección del usuario. Las filas de tarjetas son `ResponsiveRow`,
así que al encoger la ventana pasan a menos columnas en vez de recortarse.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ... import render
from ...charts import ChartHistory
from ...features import for_architecture
from ...i18n import _
from ...model import CpuType, Need, Platform, Snapshot
from ...settings import Preferences
from .. import theme
from ..brand import BrandLogo, LogoHeader
from ..labels import Label
from ..theme import Palette, ui_font
from ..widgets import (
    Card,
    ChipRow,
    Divider,
    InfoGrid,
    ModuleNotices,
    Notice,
    NoticeBlock,
    Plegable,
    ResponsiveRow,
    ScrollPage,
    StackedBar,
    clear_layout,
    fit_the_tiles,
    tone_for,
)
from .cpulive import CpuLiveSection

# El orden va de lo que identifica al procesador a lo que solo interesa
# para depurar. Antes había cuatro filas de familia y modelo (dos de ellas
# con los bits en crudo, que por sí solos no significan nada) y ahora se
# enseñan los valores compuestos, con el desglose en el tooltip de la firma.
LIMIT_FIELDS = ("cpu.limit.tdp", "cpu.limit.pl1", "cpu.limit.pl2", "cpu.throttle")
HEAT_FIELDS = ("cpu.heat.limits", "cpu.heat.brake", "cpu.heat.firmware", "cpu.heat.firmware.boot")
PROCESSOR_FIELDS = (
    "cpu.field.vendor", "cpu.field.spec", "cpu.field.codename", "cpu.field.launch",
    "cpu.field.process",
    "cpu.field.package", "cpu.field.arch", "cpu.field.level", "cpu.field.cores",
    "cpu.field.threads", "cpu.field.vcache", "cpu.field.virt", "cpu.field.voltage",
    "cpu.field.voltage.chip",
)
# Con qué números se identifica el silicio. Hacen falta para un informe o
# para buscar una errata, y casi nunca para otra cosa: van plegados.
IDENTITY_FIELDS = (
    "cpu.field.family", "cpu.field.model", "cpu.field.stepping", "cpu.field.signature",
    "cpu.field.midr", "cpu.field.microcode", "cpu.field.address",
)

CLOCK_FIELDS = (
    "cpu.clock.current", "cpu.clock.measured", "cpu.clock.multiplier", "cpu.clock.base",
    "cpu.clock.base.tdp", "cpu.clock.min",
    "cpu.clock.maxk", "cpu.clock.maxs", "cpu.clock.bus", "cpu.clock.turbo",
    "cpu.clock.driver", "bench.cond.governor", "bench.cond.epp",
)


def table_fields(cpu_type: CpuType) -> tuple:
    """The three fields that come from the CPU table and not from the chip:
    (row, value, notes that explain it missing). An unknown chip has one
    note for the three."""
    return (("cpu.field.codename", cpu_type.codename, ("cpu.codename",)),
            ("cpu.field.process", cpu_type.technology, ("cpu.codename", "cpu.technology")),
            ("cpu.field.package", cpu_type.socket, ("cpu.codename", "cpu.socket")))


# The page's data an informative note can be about, by the note's path. Not
# `cpu.codename`: a processor missing from the table asks for its report, for
# three rows at once, and stays a notice.
TOLD_PATHS = frozenset({
    "cpu.technology", "cpu.socket", "cpu.voltage_v", "cpu.clocks.base_hz",
    "cpu.clocks.bus_hz", "cpu.clocks.max_turbo_hz", "cpu.clocks.max_hz", "cpu.power",
    "cpu.cpuid", "cpu.caches",
})


def told_on_the_page(snapshot) -> dict:
    """The informative notes (`render.is_informative`) about a datum of this
    page, by path: they go to its «—»'s tooltip, not to a notice. So do those
    of what doesn't apply to this platform, which ask for nothing either."""
    return {n.path: n for n in snapshot.notes_for("cpu")
            if n.path in TOLD_PATHS
            and (render.is_informative(n) or n.need is Need.PLATFORM)}


class TypeSection(QWidget):
    """Las tarjetas de un tipo de núcleo. En una CPU híbrida hay dos."""

    # «Ver todas» (True) or «Solo las que importan» (False) pressed.
    features_asked = Signal(bool)

    def __init__(self, palette: Palette, prefs: Preferences, title: Optional[str], parent=None):
        super().__init__(parent)
        self._prefs = prefs
        m = theme.METRICS

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(m.section_gap)

        # The report writes it as the heading of what follows.
        self.report_title_label: Optional[QLabel] = None
        if title:
            heading = Label(title)
            heading.setObjectName("SectionTitle")
            heading.setWordWrap(True)
            heading.setProperty("report_title", True)
            # Its own row, the whole width: beside a rule, a wrapping label
            # takes a guessed width, and without wrapping it can't narrow
            # with the largest font. The rule under it sets the group apart
            # from the cards above; both begin where the cards' titles do.
            block = QVBoxLayout()
            block.setContentsMargins(m.card_pad_h, m.section_gap, 0, 0)
            block.setSpacing(max(2, m.section_gap // 3))
            block.addWidget(heading)
            # It ends where the cards' rules do. The heading may go on to the
            # edge: with the largest font that is what keeps it on one line.
            rule = QHBoxLayout()
            rule.setContentsMargins(0, 0, m.card_pad_h, 0)
            rule.addWidget(Divider())
            block.addLayout(rule)
            layout.addLayout(block)
            self.report_title_label = heading

        processor_card = Card(_("cpu.card.processor"), kind="nav.cpu", color=palette.muted)
        self.processor = InfoGrid()
        for name in PROCESSOR_FIELDS:
            self.processor.add(_(name))
        processor_card.body.addWidget(self.processor)
        self.virtual_foot = Label(_("cpu.virtual.foot"))
        self.virtual_foot.setObjectName("Muted")
        self.virtual_foot.setWordWrap(True)
        self.virtual_foot.setFont(ui_font(m.small_pt))
        self.virtual_foot.hide()
        processor_card.body.addWidget(self.virtual_foot)
        self.identity_fold = Plegable(_("cpu.card.identity"))
        self.identity = InfoGrid()
        for name in IDENTITY_FIELDS:
            self.identity.add(_(name))
        self.identity_fold.body.addWidget(self.identity)
        processor_card.body.addWidget(self.identity_fold)

        clocks_card = self.clocks_card = Card(_("cpu.card.clocks"), kind="topic.clocks",
                                              color=palette.muted)
        # The kernel's minimum and maximum are missing for one reason: once
        # in the report (`full_report._why_once`).
        clocks_card.setProperty("report_why_once", True)
        self.clocks = InfoGrid()
        # The highest clock seen, for `render.turbo_deduction`.
        self._reached_hz: Optional[float] = None
        for name in CLOCK_FIELDS:
            self.clocks.add(_(name))
        clocks_card.body.addWidget(self.clocks)
        self.turbo_hint = Label("")
        self.turbo_hint.setObjectName("Accent")
        self.turbo_hint.setWordWrap(True)
        self.turbo_hint.setFont(ui_font(m.small_pt))
        self.turbo_hint.hide()
        clocks_card.body.addWidget(self.turbo_hint)
        self.favoured_hint = Label("")
        self.favoured_hint.setObjectName("Muted")
        self.favoured_hint.setWordWrap(True)
        self.favoured_hint.setFont(ui_font(m.small_pt))
        self.favoured_hint.hide()
        clocks_card.body.addWidget(self.favoured_hint)
        # What a machine without a frequency driver has not (rule 5).
        self.clocks_foot = Label("")
        self.clocks_foot.setObjectName("Muted")
        self.clocks_foot.setWordWrap(True)
        self.clocks_foot.setFont(ui_font(m.small_pt))
        self.clocks_foot.hide()
        clocks_card.body.addWidget(self.clocks_foot)

        columns = ResponsiveRow(min_item_width=270)
        columns.add(processor_card)
        columns.add(clocks_card)
        layout.addWidget(columns)

        cache_card = Card(_("cpu.card.cache"), kind="nav.caches", color=palette.muted)
        self.caches = InfoGrid()
        cache_card.body.addWidget(self.caches)
        self._cache_card = cache_card
        layout.addWidget(cache_card)

        features_card = Card(_("cpu.card.features"), kind="topic.instructions",
                             color=palette.muted)
        self.chips = ChipRow()
        features_card.body.addWidget(self.chips)
        self.feature_count = Label("")
        self.feature_count.setObjectName("Muted")
        self.feature_count.setWordWrap(True)
        self.feature_count.setFont(ui_font(m.small_pt))
        # «Ver todas (N)» or «Solo las que importan», beside the count: where
        # the list is, not in Settings (decided by the author on 16
        # December). A button, which the report leaves out: it is no datum.
        self.features_toggle = QPushButton("")
        self.features_toggle.setObjectName("LinkAction")
        self.features_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.features_toggle.clicked.connect(self._features_clicked)
        count_row = QHBoxLayout()
        count_row.setContentsMargins(0, 0, 0, 0)
        count_row.setSpacing(0)
        count_row.addWidget(self.feature_count, 1)
        count_row.addWidget(self.features_toggle, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(features_card)
        features_card.body.addLayout(count_row)

        self._cache_rows: list[str] = []
        self._voltaje = None
        self._socket = None
        self._base_hz = None
        self._base_texto = render.DASH
        self._chip_signature: tuple = ()

    def lock_voltage(self, nota, color: str) -> None:
        """El voltaje falta por permisos (`nota`) o por otra cosa (None)."""
        nombre = _("cpu.field.voltage")
        if nota is not None and self._voltaje is None:
            self.processor.set_locked(nombre, color, render.lock_tooltip(nota))
        elif self.processor.is_locked(nombre):
            self.processor.set(nombre, render.volts(self._voltaje),
                               tooltip=_("cpu.tip.voltage"))

    def lock_package(self, note, color: str) -> None:
        """The package missing from the CPU table, which the firmware's table
        may declare: read with permissions (`note`)."""
        name = _("cpu.field.package")
        if note is not None and not self._socket:
            self.processor.set_locked(name, color, render.lock_tooltip(note))
        elif self.processor.is_locked(name):
            self.processor.set(name, render.cpu_socket(self._socket))

    def lock_base(self, nota, color: str) -> None:
        """The base clock missing for permissions (`nota`): a Zen states it in
        its P0, which only the administrator reads."""
        nombre = _("cpu.clock.base")
        if nota is not None and self._base_hz is None:
            self.clocks.set_locked(nombre, color, render.lock_tooltip(nota))
        elif self.clocks.is_locked(nombre):
            self.clocks.set(nombre, self._base_texto)

    def apply(self, cpu_type: CpuType, explained: frozenset = frozenset(),
              absent: frozenset = frozenset(), fastest: bool = True,
              why: Optional[dict] = None, platform: Platform = Platform()) -> None:
        """`explained`: the paths of the notes on the page about the CPU table;
        `absent`, of those saying this machine doesn't publish a value;
        `fastest`, whether this type has the processor's highest ceiling,
        which AMD's sheet gives (`render.silicon_ceiling`); `why`, the
        informative notes by path (`render.is_informative`): a row whose datum
        one of them explains isn't hidden but shows «—», the why in its
        tooltip; `platform`, for how its virtualization is, which Motherboard
        says too."""
        why = why or {}
        # The rows this call left at «—» with a note's why, by row key, for
        # the folded line that sums them up (`CpuPage._apply_unread`).
        self.told_rows: dict = {}
        p = self.processor.set  # noqa: E741
        p(_("cpu.field.vendor"), cpu_type.vendor or render.DASH)
        p(_("cpu.field.spec"), cpu_type.brand or render.DASH)
        virtual = cpu_type.in_virtual_machine
        self.virtual_foot.setVisible(virtual)
        self._socket = cpu_type.socket
        lacked = render.rows_it_lacks(cpu_type)
        for key, value, notes in table_fields(cpu_type):
            # Not in the CPU table: «—», and the note that says why in its
            # tooltip. A virtual CPU is not looked up: its foot says so.
            told = next((why[n] for n in notes if n in why), None)
            hidden = virtual or key in lacked or (
                not value and not explained.isdisjoint(notes) and told is None)
            self.processor.set_visible(_(key), not hidden)
            if not hidden and not value and told is not None:
                p(_(key), render.DASH, tooltip=render.note_tip(told))
                self.told_rows[key] = told
                continue
            # A padlock stays until the value arrives (`lock_package`).
            if not hidden and (value or not self.processor.is_locked(_(key))):
                p(_(key), render.cpu_socket(value) if key == "cpu.field.package"
                  else render.from_cpu_table(value))
        # Only where its maker says it for this exact model.
        launch = render.cpu_launch(cpu_type)
        self.processor.set_visible(_("cpu.field.launch"), launch is not None)
        if launch is not None:
            p(_("cpu.field.launch"), launch, tooltip=_("cpu.tip.launch"))
        p(_("cpu.field.arch"), cpu_type.architecture or render.DASH)
        level = render.x86_64_level(cpu_type)
        self.processor.set_visible(_("cpu.field.level"), level is not None)
        if level is not None:
            p(_("cpu.field.level"), level, tooltip=_("cpu.tip.level"))
        p(_("cpu.field.cores"), str(cpu_type.cores))
        p(_("cpu.field.threads"), f"{cpu_type.threads}" + (_("cpu.smt.on") if cpu_type.smt else ""))
        # Only on a part that has it.
        vcache = render.vcache_field(cpu_type)
        self.processor.set_visible(_("cpu.field.vcache"), vcache is not None)
        if vcache is not None:
            p(_("cpu.field.vcache"), vcache)
        virtualization = render.virtualization(platform)
        self.processor.set_visible(_("cpu.field.virt"), virtualization is not None)
        if virtualization is not None:
            p(_("cpu.field.virt"), virtualization, tooltip=render.virtualization_tip(platform))
        i = self.identity.set
        i(_("cpu.field.family"), render.hex_id(cpu_type.disp_family))
        i(_("cpu.field.model"), render.hex_id(cpu_type.disp_model))
        i(_("cpu.field.stepping"), render.dec(cpu_type.stepping))
        i(_("cpu.field.signature"), render.signature(cpu_type.signature),
          tooltip=render.signature_tooltip(cpu_type))
        i(_("cpu.field.microcode"), render.microcode(cpu_type),
          tooltip=_("cpu.microcode.old.tip") if cpu_type.microcode_old else "")
        address = render.physical_addresses(cpu_type)
        self.identity.set_visible(_("cpu.field.address"), address is not None)
        if address is not None:
            i(_("cpu.field.address"), address, tooltip=_("cpu.address.tip"))
        # A virtual CPU has no microcode or voltage of its own, and when the
        # hypervisor gives no clock at all the card would be all dashes: the
        # notice below the cards says why.
        for key in ("cpu.field.family", "cpu.field.model", "cpu.field.stepping",
                    "cpu.field.signature"):
            self.identity.set_visible(_(key), key not in lacked)
        self.identity.set_visible(_("cpu.field.microcode"),
                                  "cpu.field.microcode" not in lacked
                                  and not (virtual and cpu_type.microcode is None))
        midr = render.midr(cpu_type)
        self.identity.set_visible(_("cpu.field.midr"), midr is not None)
        self.identity_fold.set_title(
            _("cpu.card.identity" if midr is None else "cpu.card.identity.midr"))
        if midr is not None:
            i(_("cpu.field.midr"), midr, tooltip=_("cpu.tip.midr"))
        # A processor that publishes no voltage: «—», with the why in its
        # tooltip (`why`); hidden only where nothing says why.
        voltage_why = why.get("cpu.voltage_v")
        self.processor.set_visible(_("cpu.field.voltage"), "cpu.field.voltage" not in lacked
                                   and not ((virtual or ("cpu.voltage_v" in absent
                                                         and voltage_why is None))
                                            and cpu_type.voltage_v is None))
        self.clocks_card.setVisible(not (virtual and cpu_type.clocks.current_hz is None))
        # El voltaje va con los demás datos del silicio y no con los relojes:
        # es lo que la pieza pide para sostener la frecuencia que tiene puesta.
        # Si falta por permisos lleva candado, que lo pone la página después:
        # aquí solo se sabe del procesador, no de por qué falta algo.
        self._voltaje = cpu_type.voltage_v
        if self._voltaje is not None or not self.processor.is_locked(_("cpu.field.voltage")):
            told_voltage = cpu_type.voltage_v is None and voltage_why is not None and not virtual
            p(_("cpu.field.voltage"), render.cpu_voltage(cpu_type),
              tooltip=render.note_tip(voltage_why) if told_voltage else _("cpu.tip.voltage"))
            if told_voltage:
                self.told_rows["cpu.field.voltage"] = voltage_why
        chip = cpu_type.chip_voltage_v
        self.processor.set_visible(_("cpu.field.voltage.chip"), chip is not None)
        if chip is not None:
            p(_("cpu.field.voltage.chip"), render.volts(chip), tooltip=_("cpu.tip.voltage.chip"))

        c = self.clocks.set
        clocks = cpu_type.clocks
        # At rest, the last clock there was and its multiplier, in grey.
        old_hz = clocks.last_hz if clocks.at_rest else None
        old_multiplier = render.last_multiplier(clocks)
        for key, old, now, why_none in (
                ("cpu.clock.current", render.hz(old_hz) if old_hz else None,
                 render.cpu_clock(clocks.current_hz, clocks.at_rest),
                 render.cpu_clock_why(clocks.at_rest)),
                ("cpu.clock.multiplier", old_multiplier,
                 render.multiplier(clocks.multiplier), "")):
            self.clocks.set_old(_(key), f"{old} ({_('cli.at_rest.last')})" if old else "")
            c(_(key), old or now, tooltip=(render.last_clock_why(old_hz) if old
                                           else why_none) or None)
        measured = render.measured_clock(clocks)
        self.clocks.set_visible(_("cpu.clock.measured"), measured is not None)
        if measured:
            c(_("cpu.clock.measured"), measured[0], tooltip=measured[1])
        self._base_hz = clocks.base_hz
        self._base_texto = render.base_clock(clocks)
        if self._base_hz is not None or not self.clocks.is_locked(_("cpu.clock.base")):
            c(_("cpu.clock.base"), self._base_texto)
        configured = render.configured_base(clocks)
        self.clocks.set_visible(_("cpu.clock.base.tdp"), configured is not None)
        if configured:
            c(_("cpu.clock.base.tdp"), configured, tooltip=_("cpu.tip.base.tdp"))
        c(_("cpu.clock.min"), render.clock_and_multiplier(
            clocks.min_hz, clocks.min_multiplier))
        c(_("cpu.clock.maxkernel"), render.clock_and_multiplier(
            clocks.max_hz, clocks.max_multiplier))
        ceiling, ceiling_tip = render.silicon_ceiling(cpu_type, fastest)
        c(_("cpu.clock.maxsilicon"), ceiling, tooltip=ceiling_tip)
        c(_("cpu.clock.bus"), render.hz(clocks.bus_hz, 0))
        # Without a switch to read, the highest clock seen can say turbo is
        # on: kept, so that the row doesn't come and go with the load.
        if not clocks.at_rest and clocks.current_hz:
            self._reached_hz = max(self._reached_hz or 0, clocks.current_hz)
        if (deduction := render.turbo_deduction(clocks, cpu_type.brand, self._reached_hz)):
            c(_("cpu.clock.turbo"), _("cpu.turbo.deduced"), tooltip=deduction)
        else:
            c(_("cpu.clock.turbo"), render.turbo(clocks))
        c(_("cpu.clock.driver"), clocks.driver or render.DASH)
        c(_("cpu.clock.governor"), clocks.governor or render.DASH)
        c(_("cpu.clock.epp"), clocks.energy_preference or render.DASH)
        # Without cpufreq these do not exist, and without turbo neither do
        # the turbo and a silicon ceiling above the base: the foot says why,
        # and where the frequency above comes from.
        sin_driver = render.without_frequency_driver(clocks) is not None
        # The silicon's ceiling comes from cpufreq or CPPC, or else from
        # AMD's sheet: a Ryzen 9 3900X with none showed it as a dash. Also
        # with a base set by hand, even above AMD's turbo (a Ryzen 3 3100 at
        # 4.08 GHz, whose turbo is 3.90): it's the maker's figure, said so.
        silicon = clocks.max_turbo_hz or (render.sheet_boost_hz(cpu_type) if fastest else None)
        hidden = set(lacked)
        if sin_driver:
            hidden |= {"cpu.clock.min", "cpu.clock.maxkernel", "cpu.clock.driver",
                       "cpu.clock.governor", "cpu.clock.epp"}
            if silicon is None:
                hidden.add("cpu.clock.maxsilicon")
        if clocks.turbo_supported is False:
            hidden |= {"cpu.clock.turbo", "cpu.clock.maxsilicon"}
        # What this machine doesn't publish: «—», with the why in its tooltip
        # (`why`); hidden only where nothing says why.
        told: dict[str, object] = {}
        for key, value, note in (
                ("cpu.clock.base", clocks.base_hz, "cpu.clocks.base_hz"),
                ("cpu.clock.bus", clocks.bus_hz, "cpu.clocks.bus_hz"),
                ("cpu.clock.multiplier", clocks.multiplier, "cpu.clocks.bus_hz"),
                ("cpu.clock.maxsilicon", silicon, "cpu.clocks.max_turbo_hz"),
                # Both maximums and the minimum go when the kernel's come
                # from a base set by hand.
                ("cpu.clock.maxsilicon", silicon, "cpu.clocks.max_hz"),
                ("cpu.clock.maxkernel", clocks.max_hz, "cpu.clocks.max_hz"),
                ("cpu.clock.min", clocks.min_hz, "cpu.clocks.max_hz")):
            # The multiplier is worked out from the BCLK, not what its note
            # is about: without the BCLK it hides, as before.
            if value is None and note in why and key != "cpu.clock.multiplier":
                told.setdefault(key, why[note])
            elif value is None and note in absent:
                hidden.add(key)
        if render.without_energy_preference(clocks):
            hidden.add("cpu.clock.epp")
        # Every core of the type at rest and no clock before: the frequency
        # row says so, and a multiplier of no clock isn't a dash (a 225H's
        # two LP E-cores).
        if clocks.at_rest and old_multiplier is None:
            hidden.add("cpu.clock.multiplier")
        # Once per row and sample: shown and hidden again, the page moved.
        for key in ("cpu.clock.base", "cpu.clock.min", "cpu.clock.maxkernel",
                    "cpu.clock.driver", "cpu.clock.governor", "cpu.clock.epp",
                    "cpu.clock.turbo", "cpu.clock.maxsilicon", "cpu.clock.bus",
                    "cpu.clock.multiplier"):
            self.clocks.set_visible(_(key), key not in hidden)
        for key, note in told.items():
            if key in lacked:
                # Its row goes with what this kind of processor lacks; its
                # why stays, in the folded line.
                self.told_rows[key] = note
            elif key not in hidden and not self.clocks.is_locked(_(key)):
                self.clocks.set(_(key), render.DASH, tooltip=render.note_tip(note))
                self.told_rows[key] = note
        foot = render.clocks_footnote(clocks, cpu_type.midr)
        self.clocks_foot.setText(foot or "")
        self.clocks_foot.setVisible(foot is not None)

        for label, note in ((self.turbo_hint, render.turbo_note(
                                clocks, render.silicon_hz(cpu_type, fastest))),
                            (self.favoured_hint, render.favoured_note(clocks))):
            label.setText(note or "")
            label.setVisible(note is not None)

        self._apply_caches(cpu_type)
        self._apply_features(cpu_type)

    def _apply_caches(self, cpu_type: CpuType) -> None:
        # One row per level and kind. A 7950X3D has two L3 of different sizes,
        # and two rows with the same name made the second one replace the first.
        grupos: dict[str, list] = {}
        for cache in cpu_type.caches:
            grupos.setdefault(render.cache_label(cache), []).append(cache)
        labels = list(grupos)
        if labels != self._cache_rows:
            self.caches.reset()
            for label in labels:
                self.caches.add(label)
            self._cache_rows = labels
        # An ARM kernel may not say how big they are: the page's notice does.
        self._cache_card.setVisible(bool(labels))

        for label, caches in grupos.items():
            cache = caches[0]
            tooltip = _("cpu.cache.tip").format(
                total=render.size(sum(c.total_bytes for c in caches)), sets=cache.sets)
            if len(caches) > 1 and cache.level == 3 and (reparto := render.asymmetric_l3(cpu_type)):
                tooltip = f"{reparto}\n\n{tooltip}"
            self.caches.set(
                label,
                render.caches_summary(caches) + "    " + render.cache_line(cache),
                tooltip=tooltip,
            )

    def _apply_features(self, cpu_type: CpuType) -> None:
        destacadas, bonitos = for_architecture(cpu_type.architecture)
        present = set(cpu_type.features)
        if self._prefs.show_all_features:
            shown = [bonitos.get(f, f.upper()) for f in cpu_type.features]
        else:
            shown = [bonitos.get(f, f.upper()) for f in destacadas if f in present]
        if cpu_type.smt:
            shown.insert(0, "HT" if cpu_type.vendor == "Intel" else "SMT")

        signature = tuple(shown)
        if signature != self._chip_signature:
            self.chips.set_chips(shown)
            self._chip_signature = signature

        rest = len(cpu_type.features) - len(shown)
        self.feature_count.setText(
            _("cpu.flags.count" if cpu_type.midr is None else "cpu.flags.count.kernel").format(
                n=len(cpu_type.features))
            + (_("cpu.flags.rest").format(n=rest) if rest > 0 else "")
        )
        self.features_toggle.setText(
            _("cpu.flags.few") if self._prefs.show_all_features
            else _("cpu.flags.all").format(n=len(cpu_type.features)))

    def _features_clicked(self) -> None:
        """«Ver todas» or «Solo las que importan»: the window keeps it with
        the preferences and redoes the list."""
        self.features_asked.emit(not self._prefs.show_all_features)


class CpuPage(ScrollPage):
    # La pide la ventana para lanzar el ayudante, igual que Memoria, Gráficos
    # y Almacenamiento. Todos los botones piden lo mismo y se lanza un solo
    # ayudante, así que pulsar cualquiera desbloquea todo.
    elevation_requested = Signal()
    # «Ver todas» or «Solo las que importan» under the instructions: the
    # window keeps it with the preferences.
    features_asked = Signal(bool)

    def __init__(self, palette: Palette, prefs: Preferences,
                 charts: Optional[ChartHistory] = None, parent=None):
        super().__init__(parent)
        self._p = palette
        self._prefs = prefs
        m = theme.METRICS

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        root = QWidget()
        root.setObjectName("Root")
        self.setWidget(root)

        self._layout = QVBoxLayout(root)
        self._layout.setContentsMargins(m.page_margin, m.page_margin, m.page_margin, m.page_margin)
        self._layout.setSpacing(m.section_gap)

        self._layout.addWidget(self._build_header())
        # Every other notice, together under the header.
        self.notices = NoticeBlock()
        self._notices_host = self.notices.add_host()
        self.module_notices = ModuleNotices(frozenset({"msr"}))
        self.notices.add_widget(self.module_notices)
        self._layout.addWidget(self.notices)
        # What can't be read on this machine, folded in one grey line: not a
        # notice, it asks for nothing (`told_on_the_page`).
        self._unread_host = QVBoxLayout()
        # In line with the sections' content (design A: no box around them).
        self._unread_host.setContentsMargins(m.card_pad_h, 0, m.card_pad_h, 0)
        self._layout.addLayout(self._unread_host)

        # Lo que el procesador está haciendo ahora, antes que sus fichas: aquí
        # es donde se busca a cuánto va, y en Sensores dejaba el árbol —que es
        # lo propio de esa página— reducido a una rendija.
        self.live = CpuLiveSection(palette, prefs, charts)
        self.live.locked_clicked.connect(self.elevation_requested)
        self._layout.addWidget(self.live)

        # Cuánto puede gastar y cuánto descansa: lo que explica un consumo en
        # reposo alto o un procesador que no llega a su frecuencia.
        self.energy_card = Card(_("cpu.card.energy"), kind="topic.power", color=palette.muted)
        self.limits = InfoGrid()
        for name in LIMIT_FIELDS:
            self.limits.add(_(name))
        self.energy_card.body.addWidget(self.limits)
        self.idle_title = Label(_("cpu.idle.title"))
        self.idle_title.setObjectName("FieldName")
        self.idle_title.setFont(ui_font(theme.METRICS.small_pt))
        self.energy_card.body.addWidget(self.idle_title)
        self.idle_bar = StackedBar(palette)
        self.energy_card.body.addWidget(self.idle_bar)
        self.idle_note = Label("")
        self.idle_note.setObjectName("Muted")
        self.idle_note.setWordWrap(True)
        self.idle_note.setFont(ui_font(theme.METRICS.small_pt))
        # The deepest state and its share, on hover, go under it in the
        # report, which has no hover.
        self.idle_note.setProperty("report_tooltip", True)
        self.energy_card.body.addWidget(self.idle_note)
        self.energy_card.hide()
        self._layout.addWidget(self.energy_card)

        # From where the board slows the processor down for the heat, and
        # whether it is doing it: only where it declares it.
        self.heat_card = Card(_("cpu.card.heat"), kind="topic.power", color=palette.muted)
        self.heat = InfoGrid()
        for name in HEAT_FIELDS:
            self.heat.add(_(name))
        self.heat_card.body.addWidget(self.heat)
        self.heat_card.hide()
        self._layout.addWidget(self.heat_card)

        self._sections_host = QVBoxLayout()
        self._sections_host.setSpacing(m.section_gap)
        self._layout.addLayout(self._sections_host)

        self._layout.addStretch(1)

        self._sections: dict[str, TypeSection] = {}
        self._signature: tuple = ()
        self._notice_signature: tuple = ()
        self._unread_signature: tuple = ()

    # -- construcción -------------------------------------------------------

    def _build_header(self) -> QWidget:
        card = Card()
        self.title = Label(_("cpu.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.subtitle = Label("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)

        # The maker's logo at the left of the whole header.
        self.brand = BrandLogo("nav.cpu", self._p)
        header = LogoHeader(self.brand)
        header.column.setSpacing(card.body.spacing())
        for widget in (self.title, self.subtitle):
            header.column.addWidget(widget)
        # What permissions would bring, a line of the header, as on Memory.
        self._permission_host = QVBoxLayout()
        self._permission_host.setContentsMargins(0, 0, 0, 0)
        header.column.addLayout(self._permission_host)
        card.body.addWidget(header)
        return card

    # -- actualización ------------------------------------------------------

    def set_preferences(self, prefs: Preferences) -> None:
        """New preferences for what the page writes; shown with the next
        `apply`."""
        self._prefs = prefs
        for section in self._sections.values():
            section._prefs = prefs

    def resizeEvent(self, event) -> None:  # noqa: N802
        # Before the page is laid out at its new size, not after: it would be
        # laid out twice, and seen halfway.
        if hasattr(self, "live"):
            fit_the_tiles(self.live.tiles, self.height())
        super().resizeEvent(event)

    def record(self, snapshot: Snapshot) -> None:
        """With the page out of sight, only its charts and the core matrix's
        history."""
        self.live.record(snapshot)

    def apply(self, snapshot: Snapshot) -> None:
        self.live.apply(snapshot)
        cpu = snapshot.cpu
        # Los avisos van antes de rendirse: si no se reconoce el procesador,
        # que es cuando más falta hace decir por qué, la página se plantaba y
        # no pintaba ninguno. Justo el caso de un equipo raro o de un ARM sin
        # entrada en la base de datos, donde el usuario se queda mirando una
        # pantalla vacía sin nada que le explique qué ha pasado.
        self._apply_notices(snapshot)
        self.module_notices.apply(snapshot.driver_hints)
        self.notices.settle()
        self._apply_energy(snapshot)
        self._apply_heat(snapshot)
        if not cpu.types:
            self._apply_unread(snapshot)
            return

        primary = cpu.types[0]
        # El titular va sin la coletilla, como en Inicio: «AMD Ryzen 7 7445HS»
        # y no «AMD Ryzen 7 7445HS w/ Radeon 740M Graphics», que ocupa dos
        # líneas para hablar de la gráfica en la página del procesador. La
        # cadena entera sigue estando en «Especificación», que es el dato tal
        # y como lo dice el silicio.
        self.title.setText(render.processors_name(cpu)
                           if primary.brand else _("cpu.unknown"))
        # A virtual CPU's vendor is what the hypervisor declares, and the
        # host may be of another make: the section's own icon, as on
        # Graphics for an emulated card.
        self.brand.set_vendor(None if primary.in_virtual_machine else primary.vendor)
        # One line of what sets this machine apart; the rest is in the tables
        # (the author's review of the headers).
        self.subtitle.setText(render.cpu_header_line(cpu))
        self._apply_sections(snapshot)
        # After the sections: it names the rows they left at «—».
        self._apply_unread(snapshot)

    def _temp(self, celsius: float) -> float:
        return render.in_temperature_unit(celsius, self._prefs.fahrenheit)

    def _apply_sections(self, snapshot: Snapshot) -> None:
        cpu = snapshot.cpu
        signature = tuple(t.key for t in cpu.types)
        if signature != self._signature:
            clear_layout(self._sections_host)
            self._sections.clear()
            for cpu_type in cpu.types:
                title = render.core_type_label(cpu_type, cpu.hybrid) if cpu.hybrid else None
                section = TypeSection(self._p, self._prefs, title)
                # El candado del voltaje pide lo mismo que el botón del aviso.
                section.processor.locked_clicked.connect(self.elevation_requested)
                section.clocks.locked_clicked.connect(self.elevation_requested)
                section.features_asked.connect(self.features_asked)
                self._sections[cpu_type.key] = section
                self._sections_host.addWidget(section)
            self._signature = signature

        explained = frozenset(n.path for n in snapshot.notes if n.need == Need.DATABASE)
        absent = frozenset(n.path for n in snapshot.notes
                           if n.need in (Need.HARDWARE, Need.KERNEL))
        why = told_on_the_page(snapshot)
        for cpu_type in cpu.types:
            if section := self._sections.get(cpu_type.key):
                section.apply(cpu_type, explained, absent,
                              fastest=render.has_top_ceiling(cpu.types, cpu_type), why=why,
                              platform=snapshot.platform)
                section.lock_voltage(snapshot.permission_note("cpu.voltage_v"), self._p.info)
                section.lock_base(snapshot.permission_note("cpu.clocks.base_hz"), self._p.info)
                section.lock_package(snapshot.permission_note("cpu.socket"), self._p.info)

    def _apply_energy(self, snapshot: Snapshot) -> None:
        """Los límites de potencia y el reposo. Lo que no hay no sale."""
        cpu = snapshot.cpu
        potencia, estados = cpu.power, cpu.idle_states
        limites = (("cpu.limit.pl1", potencia.limit_long_w, potencia.window_long_s,
                    potencia.limit_long_other_w, potencia.limit_long_unlimited),
                   ("cpu.limit.pl2", potencia.limit_short_w, potencia.window_short_s,
                    potencia.limit_short_other_w, potencia.limit_short_unlimited))
        kinds = {"cpu.limit.pl1": "long", "cpu.limit.pl2": "short"}
        for clave, valor, ventana, otro, unlimited in limites:
            shown = render.has_cpu_power_limit(potencia, kinds[clave])
            texto = render.cpu_power_limit(potencia, kinds[clave]) if shown else render.DASH
            pista = _("cpu.limit.window.tip") if ventana else ""
            if unlimited:
                pista = _("cpu.limit.unlimited.tip")
            if valor and otro:
                # Two copies of the limit: the lower is enforced.
                texto += " · " + _("cpu.limit.lowest").format(otro=render.limit_watts(otro))
                pista = " ".join(p for p in (_("cpu.limit.lowest.tip"), pista) if p)
            self.limits.set(_(clave), texto, tooltip=pista or None)
            self.limits.set_visible(_(clave), shown)
        hay_limites = any(render.has_cpu_power_limit(potencia, kind) for kind in kinds.values())
        # On AMD the limits aren't missing a read: the kernel doesn't publish
        # them. Said on hover, not as a paragraph: in the TDP's
        # tooltip, or the card title's without a TDP.
        es_amd = bool(cpu.types) and cpu.types[0].vendor == "AMD"
        unpublished = _("cpu.limit.amd") if es_amd and not hay_limites else ""
        self.limits.set(_("cpu.limit.tdp"),
                        render.limit_watts(potencia.tdp_w) if potencia.tdp_w else render.DASH,
                        tooltip=" ".join(t for t in (_("cpu.limit.tdp.tip"), unpublished) if t))
        self.limits.set_visible(_("cpu.limit.tdp"), bool(potencia.tdp_w))
        self.energy_card.set_title_tooltip("" if potencia.tdp_w else unpublished)
        frenos = cpu.thermal_throttle
        self.limits.set(_("cpu.throttle"), render.thermal_throttle(frenos),
                        tooltip=_("cpu.throttle.tip"))
        self.limits.set_visible(_("cpu.throttle"), frenos is not None)
        self.limits.setVisible(hay_limites or frenos is not None or bool(potencia.tdp_w))

        for widget in (self.idle_title, self.idle_bar, self.idle_note):
            widget.setVisible(bool(estados))
        if estados:
            # One decimal, as every share of time at rest (docs/convenciones.md).
            self.idle_bar.set_segments(render.idle_segments(estados), 100.0,
                                       formatter=render.percent)
            # What the states are, short, in view; how long the deepest
            # lasts (the bar shows it too) and an ACPI table's numbering, on
            # hover.
            self.idle_note.setText(render.idle_line(estados) or "")
            self.idle_note.setToolTip(render.idle_deepest(estados) or "")
        self.energy_card.setVisible(hay_limites or bool(estados) or frenos is not None
                                    or bool(potencia.tdp_w))

    def _apply_heat(self, snapshot: Snapshot) -> None:
        rows = dict(render.cpu_heat(snapshot.cpu, self._prefs.fahrenheit)
                    + render.pi_firmware_brake(snapshot.pi_firmware))
        for key in HEAT_FIELDS:
            value, tip = rows.get(key, ("", ""))
            self.heat.set(_(key), value or render.DASH, tooltip=tip or None)
            self.heat.set_visible(_(key), key in rows)
        self.heat_card.setVisible(bool(rows))

    def _apply_unread(self, snapshot: Snapshot) -> None:
        """«5 datos de este procesador no se pueden leer en este equipo»,
        folded; open, each note's why after the rows it left at «—». It
        counts rows, not notes: a base set by hand empties three. A note that
        left none at «—» (its row hidden for another reason) still says why,
        or it would be said nowhere."""
        rows: dict = {}
        for section in self._sections.values():
            rows.update(getattr(section, "told_rows", {}))
        power = next((n for n in told_on_the_page(snapshot).values() if n.path == "cpu.power"),
                     None)
        if power is not None and snapshot.cpu.power.package_w is None:
            rows["gpu.tile.power"] = power
        by_note: dict = {}
        for key, note in rows.items():
            by_note.setdefault(id(note), (note, []))[1].append(_(key))
        for note in told_on_the_page(snapshot).values():
            by_note.setdefault(id(note), (note, []))
        count = sum(len(names) or 1 for _note, names in by_note.values())
        signature = tuple((note.message, tuple(names)) for note, names in by_note.values())
        if signature == self._unread_signature:
            return
        self._unread_signature = signature
        # Opened, it stays open when what it says changes.
        was_open = any(p.abierto() for p in self.findChildren(Plegable)
                       if p.objectName() == "UnreadLine")
        clear_layout(self._unread_host)
        if not by_note:
            return
        line = Plegable(render.counted("cpu.unread", count))
        line.set_abierto(was_open)
        line.setObjectName("UnreadLine")
        for note, names in by_note.values():
            # The hint too: the report reads this, not the tooltips.
            why = " ".join(part for part in (note.message, note.hint) if part)
            row = Label(f"{render.enumeration(names)}: {why}" if names else why)
            row.setObjectName("Muted")
            row.setWordWrap(True)
            row.setToolTip(render.note_tip(note))
            line.body.addWidget(row)
        self._unread_host.addWidget(line)

    def _apply_notices(self, snapshot: Snapshot) -> None:
        # Solo las de esta pestaña: la de los módulos de memoria salía aquí
        # porque se enseñaban todas, y no pinta nada junto al procesador.
        # What permissions would bring stays, with its button, even with
        # Home's notice put away: it is a line of the page, and the page's
        # only way to ask for them.
        notes = snapshot.notes_for("cpu")
        signature = tuple((n.path, n.need, n.title, n.message, n.hint, n.helper_outdated)
                          for n in notes)
        if signature == self._notice_signature:
            return
        self._notice_signature = signature

        clear_layout(self._notices_host)
        clear_layout(self._permission_host)
        # What only says a datum can't be read goes to its «—»'s tooltip, and
        # one folded grey line sums them up (`_apply_unread`).
        told = told_on_the_page(snapshot)
        notes = tuple(n for n in notes if n.path not in told)
        for note in render.one_permission_notice(notes):
            # Con el botón dentro, como en Gráficos. Quien lee por qué falta el
            # consumo del procesador es quien quiere arreglarlo, y hasta ahora
            # el aviso salía aquí y el botón estaba en Memoria, en Gráficos y
            # en Almacenamiento. Lo trajo la captura de un usuario con los
            # vatios en blanco: el aviso lo tenía delante y la salida en otra
            # sección.
            aviso = Notice(
                render.permission_title(note, render.note_title(note)),
                note.message, note.hint,
                action=(render.permission_action(note)
                        if note.need is Need.ROOT else None),
                tone=tone_for(note.need),
            )
            if aviso.action_button is not None:
                aviso.action_clicked.connect(self.elevation_requested)
                # What permissions would bring, a line of the header with its
                # button, as on every page, not a boxed notice.
                aviso.make_inline()
                self._permission_host.addWidget(aviso)
            else:
                self._notices_host.addWidget(aviso)
