"""Página de gráficos: qué tarjeta hay y qué está haciendo.

Es la sección que más fuentes junta de todo el programa, y por eso las tarjetas
están separadas por procedencia y no por tema: lo que dice el nodo PCI, lo que
dice el driver, lo que dicen las APIs. Cuando algo falta se ve dónde falta.

Con dos gráficas (una integrada y una dedicada, lo normal en un portátil) se
repite el bloque entero, igual que la pestaña de CPU repite el suyo para los
núcleos P y los E.
"""

from __future__ import annotations

import re
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ... import gpu_figures, render, thermal
from ...charts import ChartHistory, Series
from ...i18n import _
from ...model import Gpu, Need, Snapshot
from ...settings import Preferences
from ...throttling import ThrottleTracker
from .. import icons, theme
from ..brand import BrandLogo, LogoHeader
from ..labels import Label
from ..theme import Palette, ui_font
from ..widgets import (
    Card,
    Divider,
    InfoGrid,
    LevelList,
    Notice,
    NoticeBlock,
    Plegable,
    ResponsiveRow,
    ScrollPage,
    StatTile,
    Table,
    clear_layout,
    fit_the_tiles,
    follow_charts,
    guide_the_tiles,
    once_per_snapshot,
    paint_level,
    tone_for,
)

# Un símbolo se lee de un vistazo; un «No» hay que leerlo. Los dos son
# distintos por su forma, no solo por el color con que los pinta la tabla.
SI = "✓"
NO = "✗"

# A card's notices say two kinds their own way: permissions, not root, and
# the card's driver, not a kernel module.
NEED_TITLES = {**render.NEED_TITLES,
               Need.ROOT: "note.needsperm",
               Need.DRIVER: "note.needsdriver"}

# Qué tarjeta es y con qué driver va: lo que se mira.
CARD_FIELDS = (
    "gpu.field.vendor", "gpu.field.subsystem", "gpu.field.codename", "gpu.field.driver", "gpu.field.driverver",
    "gpu.field.compute", "gpu.field.rops", "gpu.field.shaders", "gpu.field.l2", "gpu.field.mall",
    # Worked out, not read: each value says so.
    "gpu.field.units", "gpu.field.tmus", "gpu.field.fp32", "gpu.field.pixels", "gpu.field.texels",
)
CALCULATED_FIELDS = ("gpu.field.units", "gpu.field.tmus", "gpu.field.fp32", "gpu.field.pixels",
                     "gpu.field.texels")
# Y con qué números la identifica el sistema: lo que se busca una vez, para
# un informe o un foro. Va plegado debajo.
INVENTORY_FIELDS = (
    "gpu.field.id", "gpu.field.subid", "gpu.field.isa", "gpu.field.slot", "gpu.field.drm",
    "gpu.field.vbios", "gpu.field.vbiosver", "gpu.field.uuid",
)
# For whoever tunes an AMD card: its DPM tables, power profile and
# OverDrive, folded under its clocks.
EXPERT_FIELDS = ("gpu.expert.sclk", "gpu.expert.mclk", "gpu.expert.fclk", "gpu.expert.socclk",
                 "gpu.expert.dcefclk", "gpu.expert.vclk", "gpu.expert.dclk",
                 "gpu.expert.profile", "gpu.expert.overdrive", "gpu.expert.odset",
                 "gpu.expert.powerfrom", "gpu.expert.counter",
                 "gpu.expert.engineflags")

# Rows only some drivers have a source for: hidden where there's none, and
# named only where the driver could give them.
ONLY_SOME = frozenset({"gpu.field.isa", "gpu.field.l2", "gpu.field.mall", "gpu.field.vbiosver",
                       *CALCULATED_FIELDS})

# What every graphics card has, whatever its driver publishes: a core clock
# and a memory clock. Where its driver gives no value and no rule names the
# row, it shows «—» with why instead of hiding (the author's decision):
# hidden, nouveau's clocks read as parts the card doesn't
# have. Only those two: a chipset GPU nouveau drives (nForce, MCP79, ION)
# passes for dedicated (`drm._is_integrated`) and has no memory of its own,
# radeon publishes no temperature on some chips, and «shader engines» is
# AMD's count, not every card's.
DEDICATED_ROWS = frozenset({"gpu.clock.core", "gpu.clock.memory"})

# The notes that only say what a card's driver doesn't give, or a library
# nobody expects on this machine (no OpenCL driver, VA-API on NVIDIA's):
# folded in a grey line under the header, not a notice (the author's
# decision).
FOLDED_NOTES = frozenset({"prov.drm.nouveau", "prov.apis.noopencl", "prov.apis.novaapi",
                          "prov.apis.novulkan", "prov.apis.novulkan.onsoc",
                          "deps.graphics.loader"})


def is_folded(note) -> bool:
    """Whether a note goes to the card's grey line: nouveau's, a library
    nobody expects here, and what is said of its temperature that asks for
    nothing (no sensor of its own; the processor's shown instead): they ask
    for nothing (docs/convenciones.md)."""
    return note.key in FOLDED_NOTES or (
        note.path.endswith(".temp_c") and render.is_informative(note))

# The page's notes about one driver's own library, by path: they go with
# that driver's card (`GraphicsPage._apply_notices`).
PAGE_NOTE_DRIVERS = {"gpus.packages.nvml": "nvidia"}

# Lo que está pasando ahora, en una barra por medida: cuánta memoria de video
# hay ocupada, cuánto consume de lo que puede y cuánto bus se mueve. Juntas
# debajo de las fichas: repartidas por las tarjetas de abajo, cada una con su
# leyenda, había que bajar a buscarlas.
NOW_FIELDS = ("gpu.now.vram", "gpu.now.power", "gpu.now.bus")

# El nombre de la barra de cada motor en «Ahora mismo» (render.engine_levels).
# Cada una dice qué cuenta: «Video» a secas no decía si era ver o grabar, y
# en AMD son las dos cosas en una sola cifra.
BARRAS_DE_MOTOR = {
    "engine.render": "gpu.now.engine.render",
    "engine.compute": "gpu.now.engine.compute",
    "engine.video": "gpu.now.engine.video",
    "engine.decode": "gpu.now.engine.decode",
    "engine.encode": "gpu.now.engine.encode",
    "engine.videoenhance": "gpu.now.engine.videoenhance",
    "engine.copy": "gpu.now.engine.copy",
}
# Y cómo se nombra al pie el que la gráfica no deja medir (render.engine_gaps).
MOTORES_AL_PIE = {
    "engine.render": "gpu.now.gap.render",
    "engine.video": "gpu.now.gap.video",
    "engine.decode": "gpu.now.gap.decode",
    "engine.encode": "gpu.now.gap.encode",
}

MEMORY_FIELDS = ("gpu.vram.total", "gpu.vram.type", "gpu.vram.bus", "gpu.vram.bandwidth", "gpu.vram.datarate",
                 "gpu.vram.visible", "gpu.vram.rebar", "gpu.vram.chips",
                 "gpu.vram.shared")

CLOCK_FIELDS = ("gpu.clock.core", "gpu.clock.coremax", "gpu.clock.coregame", "gpu.clock.coretop",
                "gpu.clock.silmax", "gpu.clock.efficient", "gpu.clock.silmin", "gpu.clock.limits",
                "gpu.clock.memory", "gpu.clock.memavg", "gpu.clock.memmax", "SoC",
                "gpu.clock.profile", "gpu.clock.pstate", "gpu.clock.link",
                "gpu.clock.linkmax", "gpu.clock.linkerrors")
# The highest clock the driver gives for the core, a row for each thing it can
# be (`render.gpu_core_top_row`).
CORE_TOPS = {"gpu.clock.coremax", "gpu.clock.coregame", "gpu.clock.coretop"}

# El estado y las temperaturas de dentro de la tarjeta. La del núcleo no
# está: es la de la ficha de arriba. Tampoco el consumo ni su límite, que
# van en «Ahora mismo» con su barra: repetidos aquí eran la misma cifra dos
# veces en la misma pantalla.
# The driver's power estimate has its row here: it is not the power, and goes
# in no tile, bar or chart.
# The main temperature first, the big figure's, named as its driver says
# where it measures (`render.gpu_temperature`).
SENSOR_FIELDS = ("gpu.sensor.temp",
                 "gpu.sensor.state", "gpu.sensor.powercap", "gpu.sensor.powerestimate",
                 "gpu.sensor.hotspot", "gpu.sensor.memtemp",
                 "gpu.sensor.vrgfx", "gpu.sensor.vrsoc", "gpu.sensor.vrmem",
                 "gpu.sensor.fan",
                 "gpu.sensor.voltage", "gpu.sensor.vsoc", "gpu.sensor.vmem", "gpu.sensor.vmemphy",
                 "gpu.sensor.videouse")

# Lo que en algunas tarjetas no está vacío: es que no existe.
#
# Un guion dice «no lo sé», y en una integrada eso era falso diez veces
# seguidas: no es que falte el tipo de memoria, es que no hay chip de memoria
# del que decirlo. La ficha de una Iris Xe salía con un dato de once en
# «Memoria de video» y dos de catorce en «Sensores», toda ella rayas.
#
# Aquí solo entra lo que se puede afirmar. Lo dudoso se queda en guion, que
# para eso está: el enlace PCIe no se esconde por ser integrada, porque la
# Radeon 740M lo es y publica su «PCIe 4.0 × 16». «Integrada» no implica «sin
# enlace»; «integrada de Intel» sí (`NA_INTEL_INTEGRADA`).
#
# Las claves van crudas y se traducen al usarlas: `_()` en una constante de
# módulo se resuelve al importar, cuando todavía no se sabe qué idioma quiere
# nadie.
# Cada tarjeta lleva su propia frase: en «Relojes» lo que se esconde es el
# reloj de memoria, no el bus, así que repetir ahí el texto de la memoria
# nombraba campos que en esa tarjeta no estaban.
NA_SIN_VRAM = {
    "memory": (("gpu.vram.total", "gpu.vram.type", "gpu.vram.bus",
                "gpu.vram.bandwidth", "gpu.vram.datarate", "gpu.vram.visible",
                "gpu.vram.rebar", "gpu.vram.chips"), "gpu.na.novram"),
    "clocks": (("gpu.clock.memory", "gpu.clock.memavg", "gpu.clock.memmax"),
               "gpu.na.novram.clocks"),
    "sensors": (("gpu.sensor.memtemp", "gpu.sensor.vmem", "gpu.sensor.vmemphy"),
                "gpu.na.novram.sensors"),
}

# A graphics device a hypervisor emulates has no silicon below: no units to
# count, no memory of its own, no clocks, link or sensors. A tester's VM read
# a page of dashes.
NA_VIRTUAL = {
    "card": (("gpu.field.codename", "gpu.field.driverver", "gpu.field.compute", "gpu.field.rops",
              "gpu.field.shaders"), "gpu.na.virtual.card"),
    "memory": (MEMORY_FIELDS, "gpu.na.virtual.memory"),
    "clocks": (CLOCK_FIELDS, "gpu.na.virtual.clocks"),
    "sensors": ((*SENSOR_FIELDS, "gpu.tile.power"), "gpu.na.virtual.sensors"),
}

# A card that is part of a SoC (vc4, panfrost, msm) isn't on PCI, where these
# come from. What its driver could give and doesn't stays a dash.
NA_ON_SOC = {
    "card": (("gpu.field.subsystem", "gpu.field.id", "gpu.field.subid", "gpu.field.slot",
              "gpu.field.vbios", "gpu.field.vbiosver"), "gpu.na.onsoc.card"),
    "clocks": (("gpu.clock.link", "gpu.clock.linkmax", "gpu.clock.linkerrors"),
               "gpu.na.onsoc.clocks"),
}

# The part of a chip that only puts the picture out: no graphics library
# speaks of it, and a driver's version is theirs to say.
NA_DISPLAY_ONLY = {"card": (("gpu.field.driverver",), None)}

# What NVML does not publish for the card, or NVIDIA does not have (a SoC
# clock, AMD's performance profile, rasterizer and shader engine counts,
# which come from amdgpu's ioctl). A tester's RTX 4060 read about twenty
# dashes; said at each card's foot, its driver is to blame and not the card.
NA_NVIDIA = {
    "card": (("gpu.field.rops", "gpu.field.shaders"), "gpu.na.nvidia.card"),
    "memory": (("gpu.vram.type", "gpu.vram.bandwidth", "gpu.vram.datarate",
                "gpu.vram.visible", "gpu.vram.rebar", "gpu.vram.chips",
                "gpu.vram.shared"), "gpu.na.nvidia.memory"),
    "clocks": (("gpu.clock.memavg", "SoC", "gpu.clock.profile"), "gpu.na.nvidia.clocks"),
    "sensors": (("gpu.sensor.hotspot", "gpu.sensor.memtemp", "gpu.sensor.vrgfx",
                 "gpu.sensor.vrsoc", "gpu.sensor.vrmem", "gpu.sensor.voltage",
                 "gpu.sensor.vsoc", "gpu.sensor.vmem", "gpu.sensor.vmemphy",
                 "gpu.sensor.videouse"),
                "gpu.na.nvidia.sensors"),
}

# Los reguladores los cuenta el microcontrolador de una tarjeta, y el
# ventilador es suyo. Una integrada se alimenta y se refrigera con el resto del
# equipo, así que esos sensores no son que falten: no son de ella. En una
# NVIDIA dedicada sí existen y NVML no los publica: NA_NVIDIA lo dice al pie.
NA_INTEGRADA = {
    "sensors": (("gpu.sensor.vrgfx", "gpu.sensor.vrsoc", "gpu.sensor.vrmem",
                 "gpu.sensor.fan"), "gpu.na.integrated"),
}

# Lo que una integrada de Intel no tiene o i915 no cuenta. Las unidades de
# rasterizado y los motores de sombreado salen de una consulta de `amdgpu`, y
# el recuento de Intel son las unidades de ejecución; no tiene reloj de SoC ni
# perfil de rendimiento; y el voltaje del núcleo, en Intel, solo lo publican
# las dedicadas (Arc). Las frases del pie no nombran a AMD: quien mira una
# Intel no tiene por qué saber qué cuenta otro driver. En una UHD no son
# datos que falten por leer: no hay de dónde. Tampoco el enlace: la integrada
# de Intel es un dispositivo del propio procesador (00:02.0) y no cuelga de
# ninguna ranura; la de AMD sí publica el suyo, y por eso esto no vale para
# cualquier integrada. El estado de limitación va aparte
# (`NA_INTEL_SIN_MOTIVOS`): `i915` lo publica en las generaciones recientes.
NA_INTEL_INTEGRADA = {
    "card": (("gpu.field.rops", "gpu.field.shaders"), "gpu.na.intel.card"),
    "clocks": (("SoC", "gpu.clock.profile", "gpu.clock.link", "gpu.clock.linkmax"),
               "gpu.na.intel.clocks"),
    "sensors": (("gpu.sensor.voltage", "gpu.sensor.vsoc"), "gpu.na.intel.sensors"),
}

# What some drivers only give through the graphics libraries: the driver's
# version (Mesa's) and an Intel's shared memory (Vulkan's heaps).
FROM_THE_APIS = {"gpu.field.driverver": "gpu.na.noapi.driverver",
                 "gpu.vram.shared": "gpu.na.noapi.shared",
                 "gpu.field.isa": "gpu.na.noapi.isa"}

# An Intel integrated GPU has no video BIOS of its own: its option ROM and
# its tables come with the machine's firmware.
NA_INTEL_VBIOS = {
    "card": (("gpu.field.vbios",), "gpu.na.intel.vbios"),
}

# Una Intel de las que no publican `throttle_reason_*` (un Comet Lake): no
# dice si se frena ni por qué. Las recientes sí, y entonces se enseña.
NA_INTEL_SIN_MOTIVOS = {
    "sensors": (("gpu.sensor.state",), "gpu.na.intel.throttle"),
}

# The silicon's frequencies, which only Intel publishes. Not through
# `not_applicable`: an AMD doesn't lack them, its driver counts the clock in
# steps, and the row of the last one already says that.
SILICIO = ("gpu.clock.silmax", "gpu.clock.efficient", "gpu.clock.silmin")

# Cuando «Consumo y temperaturas» se va entera, lo escondido se nombra al pie
# en una frase (regla 5) y el porqué de cada hueco va en el globo. Primero lo
# que una integrada no tiene; después lo que esta no publica.
SENSORES_AUSENTES = (
    (("gpu.sensor.vrgfx", "gpu.sensor.vrsoc", "gpu.sensor.vrmem"), "gpu.na.piece.vr"),
    (("gpu.sensor.fan",), "gpu.na.piece.fan"),
    (("gpu.sensor.vsoc",), "gpu.na.piece.soc"),
    (("gpu.sensor.memtemp", "gpu.sensor.vmem", "gpu.sensor.vmemphy"), "gpu.na.piece.vram"),
)
SENSORES_CALLADOS = (
    (("gpu.sensor.hotspot",), "gpu.na.piece.temp"),
    (("gpu.sensor.voltage",), "gpu.na.piece.voltage"),
    (("gpu.sensor.state",), "gpu.na.piece.state"),
)

# Una APU de AMD: el consumo que publica su driver es el del encapsulado
# entero, con los núcleos del procesador, y la segunda temperatura de su
# telemetría es la del SoC. Ninguna de las dos es de la gráfica, así que no
# se enseñan como suyas, y el pie lo dice. «gpu.tile.power» no es un campo de
# la ficha: es la de arriba, la del consumo.
NA_APU_AMD = {
    "sensors": (("gpu.sensor.hotspot", "gpu.tile.power"), "gpu.na.apu"),
    # Its link is the processor's own wiring, and the CPU sees all of its
    # memory: no slot and no Resizable BAR to speak of.
    "clocks": (("gpu.clock.link", "gpu.clock.linkmax", "gpu.clock.linkerrors"),
               "gpu.na.apu.link"),
    "memory": (("gpu.vram.rebar",), "gpu.na.apu.rebar"),
}

# The same APU when the firmware gives the graphics engine's own power
# (gpu_metrics 3.0): the power tile shows that one, said to be the graphics'
# alone, and only the SoC's temperature stays hidden.
NA_APU_AMD_OWN_POWER = dict(
    NA_APU_AMD, sensors=(("gpu.sensor.hotspot",), "gpu.na.apu.ownpower"))

# Most APUs (`Gpu.gives_vddcr_vdd`): what amdgpu gives as the graphics' voltage
# is a rail with another name.
NA_VDDCR_VDD = {
    "sensors": (("gpu.sensor.voltage",), "gpu.na.renoir.voltage"),
}
# A Ryzen 4000 or 5000's graphics (`Gpu.is_renoir`): what amdgpu gives as its
# memory's clock is the Infinity Fabric's. Its memory's rate needs the
# firmware's table.
NA_RENOIR = {
    "clocks": (("gpu.clock.memory", "gpu.clock.memmax"), "gpu.na.renoir.clocks"),
}
NA_RENOIR_RATE = {
    "memory": (("gpu.vram.bandwidth", "gpu.vram.datarate"), "gpu.na.renoir.memory"),
}

# An integrated card under the old radeon driver, in the processor (an
# A8-6410's Mullins) or in the chipset (an RS880): what is said of amdgpu's
# power and second temperature isn't true of it. Its hwmon gives one
# temperature and a clock: no power and no hotspot, named as what this driver
# doesn't give. The rule rests on the driver: radeon's hwmon has no power or
# hotspot channel. In a processor, what is true of any APU stays too.
NA_RADEON_INTEGRATED = {
    "sensors": (("gpu.sensor.hotspot", "gpu.tile.power"), "gpu.na.radeon.integrated"),
}
NA_APU_RADEON = dict(NA_APU_AMD, sensors=NA_RADEON_INTEGRATED["sensors"])

# The dedicated card of a laptop: its fans are the machine's, run by its
# embedded controller, and NVML gives none. A dash read as unread.
NA_VENTILADOR_DEL_EQUIPO = {
    "sensors": (("gpu.sensor.fan",), "gpu.na.laptop.fan"),
}

# Una Intel no publica su temperatura por ningún camino. Un guion ahí se lee
# como «no la he podido leer», y no va a poderse nunca.
NA_SIN_TEMPERATURA = {
    "sensors": (("gpu.sensor.hotspot",), "gpu.na.notemp"),
}

# What an AMD card's driver may not publish on a given generation (older
# ones have no firmware telemetry), by row and by how the foot names it.
# The video engine's use is said in «Right now» already: no name here.
AMD_SILENT = {
    "card": (),
    "memory": (("gpu.vram.chips", lambda g: g.memory.vendor, "gpu.na.piece.vramvendor"),),
    "clocks": (("SoC", lambda g: g.clocks.soc_hz, "gpu.na.piece.socclock"),),
    "sensors": (("gpu.sensor.state", lambda g: g.throttled, "gpu.na.piece.state"),
                ("gpu.sensor.hotspot", lambda g: g.hotspot_c, "gpu.na.piece.hotspot"),
                ("gpu.sensor.memtemp", lambda g: g.memory_temp_c, "gpu.na.piece.memtemp"),
                ("gpu.sensor.vrgfx", lambda g: g.vr_gfx_c, "gpu.na.piece.vrgfx"),
                ("gpu.sensor.vrsoc", lambda g: g.vr_soc_c, "gpu.na.piece.vrsoc"),
                ("gpu.sensor.vrmem", lambda g: g.vr_memory_c, "gpu.na.piece.vrmem"),
                ("gpu.sensor.voltage", lambda g: g.voltage_v, "gpu.na.piece.voltage"),
                ("gpu.sensor.vsoc", lambda g: g.voltage_soc_v, "gpu.na.piece.vsoc"),
                # Hidden whenever missing; named at the foot only when it's
                # not given, as a rail nobody knows has its own note.
                ("gpu.sensor.vmem", lambda g: g.voltage_memory_v, None),
                ("gpu.sensor.vmem",
                 lambda g: True if g.memory_voltage_rail_unknown else g.voltage_memory_v,
                 "gpu.na.piece.vmem"),
                # Only RDNA 3 has it: on any other card it's no gap to name.
                ("gpu.sensor.vmemphy", lambda g: g.voltage_memory_phy_v, None),
                ("gpu.sensor.videouse", lambda g: g.video_busy_percent, None)),
}

# Pieces named together when the card gives none of them, and the name for
# «the rest» when it gives some: an RX 7600 gives one regulator of three.
AMD_SILENT_GROUPS = (
    (("gpu.na.piece.vrgfx", "gpu.na.piece.vrsoc", "gpu.na.piece.vrmem"),
     "gpu.na.piece.vrs", "gpu.na.piece.vrs.rest"),
    (("gpu.na.piece.vsoc", "gpu.na.piece.vmem"), "gpu.na.piece.voltages", None),
)


def _grouped(names: list[str]) -> list[str]:
    """The missing pieces' names, a whole group in one name."""
    for members, whole, rest in AMD_SILENT_GROUPS:
        missing = [n for n in names if n in members]
        if len(missing) < 2:
            continue
        together = whole if len(missing) == len(members) else rest
        if together is None:
            continue
        at = names.index(missing[0])
        names = [n for n in names if n not in members]
        names.insert(at, together)
    return names


def _silent_on_this_amd(gpu: Gpu) -> dict:
    """The rows an awake AMD card's driver doesn't publish, hidden and named
    at the foot: «—» there would read as unread, and it never will be."""
    regla = {}
    for tarjeta, filas in AMD_SILENT.items():
        claves = tuple(clave for clave, valor, _nombre in filas if valor(gpu) is None)
        nombres = _grouped(list(dict.fromkeys(nombre for clave, valor, nombre in filas
                                              if valor(gpu) is None and nombre)))
        if claves:
            regla[tarjeta] = (claves, ("gpu.na.amd.silent", nombres) if nombres else None)
    return regla


ENGINE_HEADERS = ("gpu.engine.name", "gpu.engine.role", "gpu.tile.usage")
CODEC_HEADERS = ("gpu.codec.name", "gpu.codec.decode", "gpu.codec.encode", "gpu.codec.depth", "gpu.codec.profiles")

API_HEADERS = ("API", "gpu.api.version", "gpu.field.driver", "gpu.api.detail")
DISPLAY_HEADERS = ("gpu.display.output", "gpu.display.monitor", "gpu.display.res", "gpu.display.refresh", "gpu.display.size",
                   "gpu.display.color", "gpu.display.made")


# What a rule names that the card has, but its driver doesn't publish: the
# row stays, «—», with the rule's phrase in its tooltip. The rest of a rule's
# fields don't exist on that card: no row, the phrase in the card title's
# tooltip (docs/convenciones.md). By the rule's phrase,
# as a rule may name both kinds (NVIDIA's clocks: no SoC, and a memory clock
# NVML doesn't give).
UNPUBLISHED = {
    "gpu.na.nvidia.card": {"gpu.field.rops", "gpu.field.shaders"},
    # What its sentence names; Resizable BAR and the GTT it doesn't name, and
    # the GTT is a TTM driver's (amdgpu's), not NVIDIA's.
    "gpu.na.nvidia.memory": {"gpu.vram.type", "gpu.vram.bandwidth", "gpu.vram.datarate",
                             "gpu.vram.visible", "gpu.vram.chips"},
    "gpu.na.nvidia.clocks": {"gpu.clock.memavg"},
    # The PHY's rail is an RDNA 3 card's, not an NVIDIA's.
    "gpu.na.nvidia.sensors": {"gpu.sensor.hotspot", "gpu.sensor.memtemp", "gpu.sensor.vrgfx",
                              "gpu.sensor.vrmem", "gpu.sensor.voltage", "gpu.sensor.vmem"},
    # Intel's ROPs exist (the pixel back-ends), but i915 and xe don't count
    # them: «—» with its why. Shader engines are AMD's grouping and don't
    # exist on Intel: not named here, so hidden (docs/convenciones.md).
    "gpu.na.intel.card": {"gpu.field.rops"},
    "gpu.na.intel.sensors": {"gpu.sensor.voltage"},
    "gpu.na.intel.throttle": {"gpu.sensor.state"},
    # The graphics' own hotspot; its power is a big figure, and a big figure
    # with a dash looked broken: it stays hidden.
    "gpu.na.apu": {"gpu.sensor.hotspot"},
    "gpu.na.apu.ownpower": {"gpu.sensor.hotspot"},
    "gpu.na.radeon.integrated": {"gpu.sensor.hotspot"},
    "gpu.na.renoir.clocks": {"gpu.clock.memory", "gpu.clock.memmax"},
    "gpu.na.renoir.voltage": {"gpu.sensor.voltage"},
    "gpu.na.renoir.memory": {"gpu.vram.bandwidth", "gpu.vram.datarate"},
    # What `AMD_SILENT` names; what it hides unnamed (the PHY's voltage off
    # RDNA 3, the video engine's use) the card doesn't have.
    "gpu.na.amd.silent": {"gpu.vram.chips", "SoC", "gpu.sensor.state", "gpu.sensor.hotspot",
                          "gpu.sensor.memtemp", "gpu.sensor.vrgfx", "gpu.sensor.vrsoc",
                          "gpu.sensor.vrmem", "gpu.sensor.voltage", "gpu.sensor.vsoc",
                          "gpu.sensor.vmem"},
}


def _phrase_key(phrase) -> str:
    return phrase if isinstance(phrase, str) else phrase[0]


def not_applicable(gpu: Gpu) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Which fields don't exist on this card, and the phrase that says so.

    Gives, for each of the section's cards, the keys to hide and the text
    that explains it. They are hidden rather than marked one by one because
    ten «doesn't apply» leave a card as empty as ten dashes did, with more
    to read. The text keeps anything from disappearing in silence: whoever
    misses a field their card does have reads it there and can report it.

    `integrated` is None when it couldn't be decided (nouveau doesn't give
    the VRAM, and a GTX 1050 ended up as integrated), and then nothing is
    hidden: taking its memory from a dedicated card would be worse than one
    dash too many.

    What the card has but its driver doesn't publish isn't hidden: it's
    `unpublished`'s, a «—» with its why.
    """
    cards = ("card", "memory", "clocks", "sensors")
    hidden: dict[str, set[str]] = {card: set() for card in cards}
    phrases: dict[str, list[str]] = {card: [] for card in cards}
    for rule in _rules(gpu):
        for card, (keys, phrase) in rule.items():
            shown = _unpublished_of(phrase, keys)
            absent = tuple(k for k in keys if k not in shown)
            hidden[card].update(absent)
            # amdgpu's rule names only what it doesn't publish (on its «—»);
            # what it hides besides, it hides unnamed (`AMD_SILENT`).
            if phrase and absent and _phrase_key(phrase) != "gpu.na.amd.silent":
                phrases[card].append(phrase)
    return hidden, {card: " ".join(_phrase_text(p) for p in said)
                    for card, said in phrases.items()}


def gives_no_figures(gpu: Gpu) -> bool:
    """Whether this is a SoC's GPU with none of what the page's four figures
    say: one line tells it instead."""
    return gpu.on_soc and not gpu.usage_published and all(value is None for value in (
        gpu.busy_percent, gpu.clocks.core_hz, gpu.temp_c, gpu.package_temp_c,
        gpu.power_w, gpu.graphics_power_w))


def unpublished(gpu: Gpu) -> dict[str, dict[str, str]]:
    """By card, the fields this card has and its driver doesn't publish, each
    with its rule's phrase: their row shows «—» with it in the tooltip."""
    dashes: dict[str, dict[str, str]] = {}
    for rule in _rules(gpu):
        for card, (keys, phrase) in rule.items():
            for key in _unpublished_of(phrase, keys):
                dashes.setdefault(card, {})[key] = _phrase_text(phrase)
    return dashes


# The «—» whose why says where its datum is: with permissions, or on another
# page or section under its own name. Said in the folded line too, as a
# tooltip has to be looked for; the rest only say there is none.
FOUND_ELSEWHERE = frozenset({"gpu.na.renoir.clocks", "gpu.na.renoir.voltage",
                             "gpu.na.renoir.memory"})


def found_elsewhere(gpu: Gpu) -> list[str]:
    """«Bandwidth and Data rate: …», one line per reason (`FOUND_ELSEWHERE`)."""
    return [f"{render.enumeration([_(key) for key in keys])}: {_phrase_text(phrase)}"
            for rule in _rules(gpu) for keys, phrase in rule.values()
            if phrase and _phrase_key(phrase) in FOUND_ELSEWHERE]


def _unpublished_of(phrase, keys) -> tuple:
    if not phrase or _phrase_key(phrase) not in UNPUBLISHED:
        return ()
    named = UNPUBLISHED[_phrase_key(phrase)]
    return tuple(k for k in keys if named is None or k in named)


def _phrase_text(phrase) -> str:
    # A key, a key with the pieces it names, or a key with its values.
    if isinstance(phrase, str):
        return _(phrase)
    key, names = phrase
    if isinstance(names, dict):
        return _(key).format(**names)
    return _(key).format(campos=render.enumeration([_(n) for n in names], "list.nor"))


def _rules(gpu: Gpu) -> list:
    """The rules that apply to this card (`not_applicable`)."""
    rules = []
    if gpu.on_soc:
        rules.append(NA_ON_SOC)
        if gpu.display_only:
            rules.append(NA_DISPLAY_ONLY)
        if not gpu.memory.total_bytes:
            rules.append(NA_SIN_VRAM)
    if gpu.virtual:
        rules.append(NA_VIRTUAL)
    if gpu.driver == "nvidia":
        rules.append(NA_NVIDIA)
    if gpu.integrated and not gpu.memory.total_bytes:
        rules.append(NA_SIN_VRAM)
    if gpu.integrated:
        rules.append(NA_INTEGRADA)
    if gpu.no_temperature_sensor and gpu.temp_c is None:
        rules.append(NA_SIN_TEMPERATURA)
    # An APU under amdgpu; under radeon, an APU or a chipset's graphics.
    if gpu.built_in == "cpu" and gpu.vendor == "AMD" and gpu.driver == "amdgpu":
        rules.append(NA_APU_AMD if gpu.graphics_power_w is None else NA_APU_AMD_OWN_POWER)
    elif gpu.integrated and gpu.driver == "radeon":
        rules.append(NA_APU_RADEON if gpu.built_in == "cpu" else NA_RADEON_INTEGRATED)
    renoir = gpu.is_renoir and not gpu.resting
    if renoir:
        rules.append(NA_RENOIR)
    if gpu.gives_vddcr_vdd and not gpu.resting:
        rules.append(NA_VDDCR_VDD)
    if renoir and gpu.memory.data_rate_hz is None:
        rules.append(NA_RENOIR_RATE)
    if gpu.fan_of_the_machine:
        rules.append(NA_VENTILADOR_DEL_EQUIPO)
    if (gpu.driver == "amdgpu" and gpu.integrated is False and not gpu.suspended
            and gpu.temp_c is not None):
        rules.append(_silent_on_this_amd(gpu))
    if gpu.integrated and gpu.driver in ("i915", "xe"):
        rule = dict(NA_INTEL_INTEGRADA)
        # Its ROPs' why names the driver that has it: i915 or xe.
        keys, phrase = rule["card"]
        rule["card"] = (keys, (phrase, {"driver": gpu.driver}))
        if render.pcie_link(gpu.link) != render.DASH:
            # Should one publish a real link, it shows.
            keys, phrase = rule["clocks"]
            rule["clocks"] = (tuple(k for k in keys if not k.startswith("gpu.clock.link")),
                              "gpu.na.intel.clocks.link")
        rules.append(rule)
        rules.append(NA_INTEL_VBIOS)
        if gpu.throttled is None:
            rules.append(NA_INTEL_SIN_MOTIVOS)
    return rules


def sensors_foot(hidden: set[str]) -> str:
    """What «Consumo y temperaturas» lacks, named in one sentence."""
    absent = [_(key) for fields, key in SENSORES_AUSENTES if hidden & set(fields)]
    silent = [_(key) for fields, key in SENSORES_CALLADOS if hidden & set(fields)]
    parts = []
    if absent:
        parts.append(_("gpu.na.sensors.absent").format(
            campos=render.enumeration(absent, "list.nor")))
    if silent:
        parts.append(_("gpu.na.sensors.silent").format(
            campos=render.enumeration(silent, "list.nor")))
    return " ".join(parts)


class GpuSection(QWidget):
    """El bloque completo de una tarjeta."""

    # El uso y el consumo de una Intel salen de contadores del kernel que
    # piden permisos. Sin botón aquí había que ir a Memoria o a
    # Almacenamiento a darlos y volver, que es pedirle al usuario que adivine.
    elevation_requested = Signal()

    def __init__(self, palette: Palette, prefs: Preferences, parent=None):
        super().__init__(parent)
        # Whether some card of this machine has a graphics API: without any, the
        # libraries are missing; with one, they just do not see this card.
        self._apis_en_el_equipo = False
        self._apis_not_asked = False
        self._apis_no_answer = False
        self._p = palette
        self._prefs = prefs
        m = theme.METRICS

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(m.section_gap)

        layout.addWidget(self._build_header())
        # The card's notices together under its header, before its figures:
        # at the end of the page nobody read why the four tiles were empty.
        self.notices = NoticeBlock()
        self._notices_host = self.notices.add_host()
        layout.addWidget(self.notices)
        self._notice_signature: tuple = ()
        # What this card's driver doesn't give, folded in one grey line: not a
        # notice, it asks for nothing (`_apply_unread`).
        self._unread_host = QVBoxLayout()
        # In line with the sections' content, as in Memory.
        side = theme.METRICS.card_pad_h
        self._unread_host.setContentsMargins(side, 0, side, 0)
        layout.addLayout(self._unread_host)
        self._folded_notes: tuple = ()
        # The page's, about no card in particular: the graphics libraries'.
        self._folded_libraries: tuple = ()
        self._now_gap = ""
        self._temp_gap = ""
        self._elsewhere: list[str] = []
        self._unread_signature: tuple = ()
        self._unread_line: Optional[Plegable] = None
        self.tiles_row = self._build_tiles()
        layout.addWidget(self.tiles_row)
        # In the tiles' place, on a SoC's GPU whose driver gives none of
        # their figures (`_apply_not_applicable`).
        self.no_figures = Label("")
        self.no_figures.setObjectName("Muted")
        self.no_figures.setWordWrap(True)
        self.no_figures.setContentsMargins(side, 0, side, 0)
        self.no_figures.hide()
        layout.addWidget(self.no_figures)

        self.now_card = Card(_("gpu.card.now"), kind="nav.sensors", color=self._p.muted)
        self.now = LevelList(self._p)
        for name in NOW_FIELDS:
            self.now.add(_(name))
        self.now_card.body.addWidget(self.now)
        self.now_pie = self._pie(self.now_card)
        # El tope con que se reservó el ancho de cada cifra (`_reservar`).
        self._reservas: dict[str, float] = {}
        layout.addWidget(self.now_card)
        self.elevation_buttons: list = []

        fila = ResponsiveRow(min_item_width=280)
        self.card, self.card_pie = self._grid_card(fila, _("gpu.card.card"), CARD_FIELDS,
                                                   "dev.gpu")
        self.inventory_fold = Plegable(_("gpu.card.inventory"))
        self.inventory = InfoGrid()
        for name in INVENTORY_FIELDS:
            self.inventory.add(_(name))
        self.inventory_fold.body.addWidget(self.inventory)
        self.card.parentWidget().body.addWidget(self.inventory_fold)
        fila.add(self._build_memory_card())
        layout.addWidget(fila)

        fila = ResponsiveRow(min_item_width=280)
        self.clocks, self.clocks_pie = self._grid_card(
            fila, _("gpu.card.clocks"), CLOCK_FIELDS, "topic.clocks")
        self.expert_fold = Plegable(_("gpu.card.expert"))
        self.expert = InfoGrid()
        for name in EXPERT_FIELDS:
            self.expert.add(_(name))
        self.expert_fold.body.addWidget(self.expert)
        self.expert_pie = Label("")
        self.expert_pie.setObjectName("Muted")
        self.expert_pie.setWordWrap(True)
        self.expert_pie.setFont(ui_font(theme.METRICS.small_pt))
        self.expert_pie.hide()
        self.expert_fold.body.addWidget(self.expert_pie)
        self.clocks.parentWidget().body.addWidget(self.expert_fold)
        fila.add(self._build_sensor_card())
        layout.addWidget(fila)
        # What «Consumo y temperaturas» would explain, when that card has
        # nothing of its own to show and goes (`_apply_not_applicable`).
        self.sensors_outside = Label("")
        self.sensors_outside.setObjectName("Muted")
        self.sensors_outside.setWordWrap(True)
        self.sensors_outside.setFont(ui_font(theme.METRICS.small_pt))
        self.sensors_outside.setVisible(False)
        # In line with the sections' content, as the folded grey line.
        self.sensors_outside.setContentsMargins(side, 0, side, 0)
        # Its whole, on hover, goes under it in the report.
        self.sensors_outside.setProperty("report_tooltip", True)
        layout.addWidget(self.sensors_outside)

        # Una tarjeta moderna no es un bloque «al 40 %»: son varias unidades
        # independientes, y saber cuál va cargada distingue «no da más» de
        # «solo está saturado el decodificador de video».
        self.engine_card = Card(_("gpu.card.engines"), kind="topic.engines", color=self._p.muted)
        self.engine_summary = InfoGrid()
        self.engine_summary.add(_("gpu.engines.idle"))
        self.engines = Table([_(h) for h in ENGINE_HEADERS], numeric=(False, False, True))
        self.engines.locked_clicked.connect(self.elevation_requested)
        self.engine_card.body.addWidget(self.engine_summary)
        # El reposo habla de la tarjeta entera y la tabla de cada motor: son
        # dos cosas distintas. Pegadas, «En reposo» se leía como una fila más
        # de la tabla, justo encima de su cabecera.
        self.engine_card.body.addSpacing(theme.METRICS.card_gap)
        self.engine_card.body.addWidget(Divider())
        self.engine_card.body.addSpacing(theme.METRICS.card_gap)
        self.engine_card.body.addWidget(self.engines)
        layout.addWidget(self.engine_card)

        # Lo que decide si un vídeo se ve gastando dos vatios o quemando la
        # CPU. Y decodificar no es codificar: casi todas leen AV1 y muy pocas
        # lo escriben.
        self.codec_card = Card(_("gpu.card.codecs"), kind="dev.video", color=self._p.muted)
        self.codecs = Table([_(h) for h in CODEC_HEADERS],
                            numeric=(False, False, False, True, False), cede=(4,))
        self.codec_card.body.addWidget(self.codecs)
        self.codecs_note = Label("")
        self.codecs_note.setObjectName("Muted")
        self.codecs_note.setWordWrap(True)
        self.codecs_note.setFont(ui_font(theme.METRICS.small_pt))
        self.codec_card.body.addWidget(self.codecs_note)
        layout.addWidget(self.codec_card)

        self.api_card = api_card = Card(_("gpu.card.apis"), kind="topic.3d", color=self._p.muted)
        self.apis = Table([_(h) for h in API_HEADERS], numeric=(False, True, False, False),
                          cede=(2, 3))
        api_card.body.addWidget(self.apis)
        # Nothing to list is a sentence, not a row of dashes.
        self.apis_none = self._empty_note()
        api_card.body.addWidget(self.apis_none)
        layout.addWidget(api_card)

        self.display_card = display_card = Card(_("gpu.card.displays"), kind="dev.monitor",
                                                color=self._p.muted)
        # Where it doesn't fit, when it was made is left out, and its size;
        # then the name or the colour is cut, whole on hover, and last the
        # note after a resolution or a refresh («48–240 Hz (admite)»), never
        # the figure.
        self.displays = Table([_(h) for h in DISPLAY_HEADERS],
                              numeric=(False, False, True, True, True, False), cede=(1, 5),
                              cut_last=(2, 3), legible=18, spare=(4, 6),
                              icon_color=self._p.muted)
        display_card.body.addWidget(self.displays)
        self.displays_none = self._empty_note()
        display_card.body.addWidget(self.displays_none)
        # Las salidas sin nada enchufado, en una línea. Un MacBook Air de 11"
        # enseñaba cuatro filas seguidas —DP-1, DP-2, HDMI-A-1, HDMI-A-2— con
        # los seis campos a guiones y solo la quinta con datos: cuatro quintas
        # partes de la tabla eran conectores que esa carcasa ni siquiera trae.
        self.displays_free = Label("")
        self.displays_free.setObjectName("Muted")
        self.displays_free.setWordWrap(True)
        self.displays_free.setFont(ui_font(theme.METRICS.small_pt))
        display_card.body.addWidget(self.displays_free)
        # A USB display adapter's outputs, under the GPU that draws them.
        self.displays_usb = Label("")
        self.displays_usb.setObjectName("Muted")
        self.displays_usb.setWordWrap(True)
        self.displays_usb.setFont(ui_font(theme.METRICS.small_pt))
        display_card.body.addWidget(self.displays_usb)
        self.displays_note = Label("")
        self.displays_note.setObjectName("Muted")
        self.displays_note.setWordWrap(True)
        self.displays_note.setFont(ui_font(theme.METRICS.small_pt))
        display_card.body.addWidget(self.displays_note)
        layout.addWidget(display_card)

        self._usb_outputs: tuple = ()

    # -- construcción -------------------------------------------------------

    def _grid_card(self, host: ResponsiveRow, title: str, fields: tuple[str, ...],
                   kind: str) -> tuple[InfoGrid, QLabel]:
        card = Card(title, kind=kind, color=self._p.muted)
        grid = InfoGrid()
        for name in fields:
            grid.add(_(name))
        card.body.addWidget(grid)
        pie = self._pie(card)
        host.add(card)
        return grid, pie

    def _build_header(self) -> QWidget:
        card = Card()
        self.title = Label(_("gpu.loading"))
        self.title.setObjectName("Headline")
        self.title.setWordWrap(True)
        # The report writes each card's name as the heading of its section.
        self.title.setProperty("report_title", True)
        self.report_title_label = self.title
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.subtitle = Label("")
        self.subtitle.setObjectName("Subhead")
        self.subtitle.setWordWrap(True)

        # The maker's logo at the left of the whole header.
        self.brand = BrandLogo("nav.graphics", self._p)
        header = LogoHeader(self.brand)
        header.column.setSpacing(card.body.spacing())
        for widget in (self.title, self.subtitle):
            header.column.addWidget(widget)
        self.recorte = Label()
        self.recorte.setObjectName("NoticeHint")
        self.recorte.setWordWrap(True)
        self.recorte.hide()
        header.column.addWidget(self.recorte)
        # What permissions would bring, a line of the header, as on Memory.
        self._permission_host = QVBoxLayout()
        self._permission_host.setContentsMargins(0, 0, 0, 0)
        header.column.addLayout(self._permission_host)
        card.body.addWidget(header)
        return card

    def _build_tiles(self) -> QWidget:
        fila = ResponsiveRow(min_item_width=150, lone_keeps_its_column=True)
        self.tile_usage = StatTile(_("gpu.tile.usage"), "%", self._p)
        self.tile_temp = StatTile(_("gpu.tile.temp"), render.temperature_unit(), self._p)
        self.tile_power = StatTile(_("gpu.tile.power"), "W", self._p)
        # La frecuencia del núcleo es la primera cifra que se mira de una
        # gráfica y estaba solo en la ficha de relojes, sin curva. Sin ella no
        # se distingue una tarjeta que va al máximo de una que se está
        # frenando, que es lo que las otras cuatro dejan a medio explicar.
        self.tile_clock = StatTile(_("gpu.tile.clock"), "MHz", self._p)
        for tile in (self.tile_usage, self.tile_power):
            tile.locked_clicked.connect(self.elevation_requested)
        # Cuatro, las de la tarjeta entera. La memoria tenía aquí otras dos
        # —ocupada y bus— y justo debajo su tarjeta con lo mismo: ahora está
        # toda allí, con su barra.
        self.tiles = (self.tile_usage, self.tile_clock, self.tile_temp, self.tile_power)
        guide_the_tiles(self.tiles, lambda: self._prefs.fahrenheit)
        for tile in self.tiles:
            fila.add(tile)
        # The widest each one can write: the usage up to «100.0» (an Intel's
        # has its decimal), three figures for the watts, the degrees with
        # theirs (in Fahrenheit too) and four figures for the megahertz.
        self.tile_usage.reserve([render.percent_figure(100.0)])
        self.tile_power.reserve([render.figure(999)])
        self.tile_temp.reserve([render.temperature_figure(999.9)])
        self.tile_clock.reserve([render.figure(9999)])
        self.tile_usage.chart.set_range(0, 100)

        intervalo = self._prefs.interval_s
        self.tile_usage.chart.set_formatter(render.percent, intervalo)
        self.tile_power.chart.set_formatter(render.watts, intervalo)
        self.tile_clock.chart.set_formatter(render.gpu_clock, intervalo)
        self.tile_temp.chart.set_formatter(
            lambda v: render.temperature(v, self._prefs.fahrenheit), intervalo)
        return fila

    @staticmethod
    def _empty_note() -> QLabel:
        """What a table says when it has nothing to list, as Devices says it
        of the cameras."""
        label = Label("")
        label.setObjectName("Muted")
        label.setWordWrap(True)
        label.setFont(ui_font(theme.METRICS.small_pt))
        label.setVisible(False)
        return label

    @staticmethod
    def _pie(card: Card) -> QLabel:
        """La línea que dice qué campos no aplican y por qué.

        Misma forma que la de las salidas libres, que resuelve lo mismo un
        poco más abajo en esta página.
        """
        etiqueta = Label("")
        etiqueta.setObjectName("Muted")
        etiqueta.setWordWrap(True)
        etiqueta.setFont(ui_font(theme.METRICS.small_pt))
        etiqueta.setVisible(False)
        card.body.addWidget(etiqueta)
        # A card with a line of these has rows that share a why: once in the
        # report, not after each «—» (`full_report._why_once`).
        card.setProperty("report_why_once", True)
        return etiqueta

    def _build_sensor_card(self) -> Card:
        card = Card(_("gpu.card.sensors"), kind="topic.power", color=self._p.muted)
        self.sensors = InfoGrid()
        for name in SENSOR_FIELDS:
            self.sensors.add(_(name))
        card.body.addWidget(self.sensors)
        self.sensors.locked_clicked.connect(self.elevation_requested)
        self.sensors_pie = self._pie(card)
        self.sensor_card = card
        return card

    def _build_memory_card(self) -> Card:
        card = Card(_("gpu.card.vram"), kind="nav.memory", color=self._p.muted)
        self.memory = InfoGrid()
        for name in MEMORY_FIELDS:
            self.memory.add(_(name))
        card.body.addWidget(self.memory)
        self.memory_pie = self._pie(card)
        return card

    # -- actualización ------------------------------------------------------

    def set_notes(self, notes, page_notes=()) -> None:
        """The card's notes. What permissions would bring stays, with its
        button, even with Home's notice put away: it is a line of the page.
        `page_notes`, those about no card in particular (the graphics
        libraries'): under the first card's header, like the rest, not above
        its name. What only says what the driver doesn't give goes to the
        folded grey line (`is_folded`)."""
        self._folded_notes = tuple(n for n in notes if is_folded(n))
        self._folded_libraries = tuple(n for n in page_notes if is_folded(n))
        self._apply_unread()
        notes = [n for n in (*notes, *page_notes) if not is_folded(n)]
        signature = tuple((n.path, n.need, n.title, n.message, n.hint, n.helper_outdated)
                          for n in notes)
        if signature == self._notice_signature:
            return
        self._notice_signature = signature

        clear_layout(self._notices_host)
        clear_layout(self._permission_host)
        self.elevation_buttons = []
        for note in render.one_permission_notice(notes):
            aviso = Notice(
                render.permission_title(note, render.note_title(note, NEED_TITLES)),
                note.message, note.hint,
                tone=tone_for(note.need),
                action=(render.permission_action(note)
                        if note.need is Need.ROOT else None),
            )
            if aviso.action_button is not None:
                aviso.action_clicked.connect(self.elevation_requested)
                self.elevation_buttons.append(aviso.action_button)
                # What permissions would bring, a line of the header with its
                # button, as on every page, not a boxed notice.
                aviso.make_inline()
                self._permission_host.addWidget(aviso)
            else:
                self._notices_host.addWidget(aviso)
        self.notices.settle()

    def apply(self, gpu: Gpu, recorte: str = "", apis_on_this_machine: bool = False,
              apis_not_asked: bool = False, codecs_note: str = "",
              usb_outputs: tuple = (), apis_no_answer: bool = False,
              nvml_missing: bool = False, nvml_answered: bool = False,
              several: bool = False, processor: Optional[str] = None) -> None:
        """`apis_not_asked`: OpenGL and Vulkan weren't asked yet, to keep a
        card asleep; that a card has none of them says nothing then.
        `apis_no_answer`: they were asked and didn't answer, which isn't
        having none either. `nvml_missing`: NVIDIA's library isn't installed,
        so its driver's cards have no bar to show. `nvml_answered`: it
        answered this sample, so engines it gave none of aren't published.
        `codecs_note` goes under the codecs (`render.patented_codecs`), and
        `usb_outputs` under the outputs: a USB adapter's, which this GPU
        draws. `several`: another card is there, so «principal» says which
        one this is. `processor`: the short name of the processor an
        integrated GPU is in, when that is known."""
        self._apis_en_el_equipo = apis_on_this_machine
        self._apis_not_asked = apis_not_asked
        self._apis_no_answer = apis_no_answer
        self._nvml_missing = nvml_missing
        self._nvml_answered = nvml_answered
        self._usb_outputs = usb_outputs
        d = render.DASH
        self.title.setText(render.gpu_name(gpu))
        # An emulated card (QEMU's, VirtualBox's, VMware's) has no maker's
        # silicon below: the section's own icon. A card passed through to a
        # virtual machine is real, and keeps its maker's.
        self.brand.set_vendor(None if gpu.virtual else gpu.vendor)
        # Va arriba, debajo del nombre: es lo que explica por qué las cifras de
        # al lado no llegan a donde deberían, y escondido en una fila de la
        # ficha de sensores no lo lee quien no sabía que existía.
        # Una tarjeta suspendida no se frena: duerme, y es lo que se dice.
        recorte = render.gpu_asleep(gpu, self._prefs.fahrenheit) or recorte
        self.recorte.setText(recorte)
        self.recorte.setVisible(bool(recorte))
        # `pcie_link` devuelve un guion cuando no hay enlace que contar, y una
        # integrada no lo tiene: el subtítulo salía «Apple Inc. · —». Un guion
        # entre dos datos se lee como si faltara algo en medio.
        # One line of what sets it apart (the author's review of the
        # headers); driver, Mesa, units and codename are in the tables.
        self.subtitle.setText(render.gpu_header_line(gpu, several=several,
                                                     processor=processor))
        self.subtitle.setToolTip(render.gpu_link_tip(gpu) or "")
        self._apply_tiles(gpu)

        c = self.card.set
        c(_("gpu.field.vendor"), render.maker(gpu.vendor) or d)
        c(_("gpu.field.subsystem"), render.gpu_card_maker(gpu) or d)
        c(_("gpu.field.codename"), gpu.codename or d)
        c(_("gpu.field.driver"), gpu.driver or d)
        c(_("gpu.field.driverver"), render.gpu_driver_version(gpu) or d)
        c(_("gpu.field.compute"), render.compute_units(gpu),
          tooltip=_("gpu.tip.compute"))
        c(_("gpu.field.rops"), str(gpu.rops) if gpu.rops else d,
          tooltip=_("gpu.tip.rops"))
        c(_("gpu.field.shaders"), str(gpu.shader_engines) if gpu.shader_engines else d)
        c(_("gpu.field.l2"), render.size(gpu.l2_cache_bytes) if gpu.l2_cache_bytes else d)
        c(_("gpu.field.mall"), render.size(gpu.infinity_cache_bytes)
          if gpu.infinity_cache_bytes else d, tooltip=_("gpu.tip.mall"))
        figures = gpu_figures.of(gpu)
        calculated = {field: (value, tip) for field, value, tip
                      in (render.gpu_figure_rows(figures) if figures is not None else ())}
        for field in CALCULATED_FIELDS:
            value, tip = calculated.get(field, (d, ""))
            c(_(field), value, tooltip=tip)
        # That they are worked out, said once under the card, not in each
        # value; `_apply_not_applicable` puts it there.
        self._figures_line = render.gpu_figures_line(figures)
        self._figures_tip = render.gpu_figures_tip(figures)
        # Un identificador todo a ceros no identifica nada: es lo que da un
        # driver que no lo tiene, y lo que deja una captura anónima. La fila
        # se va entera; con un guion parecería un dato que falta.
        identificador = render.unique_id(gpu.unique_id)
        i = self.inventory.set
        i(_("gpu.field.id"), gpu.pci_id or d)
        i(_("gpu.field.subid"), gpu.subsystem_id or d)
        i(_("gpu.field.isa"), gpu.isa or d, tooltip=_("gpu.tip.isa"))
        i(_("gpu.field.slot"), gpu.pci_slot or d)
        i(_("gpu.field.drm"), gpu.drm_node or d)
        i(_("gpu.field.vbios"), gpu.vbios or d)
        i(_("gpu.field.vbiosver"), " · ".join(p for p in (gpu.vbios_version, gpu.vbios_date) if p)
          or d)
        i(_("gpu.field.uuid"), identificador or d)

        self._apply_memory(gpu)

        k = self.clocks.set
        # Parado no es una frecuencia: «0 MHz» se lee como un fallo de lectura.
        k(_("gpu.clock.core"), render.gpu_clock(gpu.clocks.core_hz))
        # The same clock in three rows, of which one shows (`_relojes_de_mas`).
        top = render.hz(gpu.clocks.core_max_hz)
        k(_("gpu.clock.coremax"), top)
        k(_("gpu.clock.coregame"), top, tooltip=_("gpu.tip.coregame"))
        k(_("gpu.clock.coretop"), top, tooltip=_("gpu.tip.coretop"))
        k(_("gpu.clock.silmax"), render.hz(gpu.clocks.silicon_max_hz),
          tooltip=_("gpu.tip.silmax"))
        k(_("gpu.clock.efficient"), render.hz(gpu.clocks.efficient_hz),
          tooltip=_("gpu.tip.efficient"))
        k(_("gpu.clock.silmin"), render.hz(gpu.clocks.silicon_min_hz),
          tooltip=(_("gpu.tip.silmin.efficient").format(eficiente=_("gpu.tip.efficient"))
                   if gpu.clocks.efficient_hz == gpu.clocks.silicon_min_hz else None))
        k(_("gpu.clock.limits"), render.gpu_clock_limits(gpu.clocks) or d,
          tooltip=_("gpu.tip.limits"))
        k(_("gpu.clock.memory"), render.gpu_memory_clock(gpu, gpu.clocks.memory_hz, rate=True))
        k(_("gpu.clock.memavg"), render.hz(gpu.memory_average_hz),
          tooltip=_("gpu.tip.memavg"))
        k(_("gpu.clock.memmax"), render.gpu_memory_clock(gpu, gpu.clocks.memory_max_hz, rate=True))
        k("SoC", render.hz(gpu.clocks.soc_hz))
        k(_("gpu.clock.profile"), gpu.clocks.performance_level or d)
        k(_("gpu.clock.pstate"), render.performance_state(gpu.clocks.performance_state),
          tooltip=_("gpu.tip.pstate"))
        k(_("gpu.clock.link"), render.pcie_link(gpu.link),
          tooltip=render.pcie_note(gpu.link) or "")
        limit, supports = render.pcie_limit_note(gpu.link), render.pcie_device_max(gpu.link)
        k(_("gpu.clock.linkmax"), supports, tooltip=limit or "")
        self.clocks.set_report_text(_("gpu.clock.linkmax"),
                                    f"{supports} ({limit})" if limit else "")
        k(_("gpu.clock.linkerrors"), render.pcie_errors(gpu.link), tooltip=_("pcie.errors.tip"))

        self._apply_now(gpu)

        s = self.sensors.set
        fahrenheit = self._prefs.fahrenheit
        name, celsius = render.gpu_temperature(gpu)
        self.sensors.set_name_text(_("gpu.sensor.temp"), name)
        s(_("gpu.sensor.temp"), render.temperature(celsius, fahrenheit))
        s(_("gpu.sensor.state"), render.throttle_state(gpu),
          tooltip=render.throttle_tip(gpu))
        s(_("gpu.sensor.hotspot"), render.temperature(gpu.hotspot_c, fahrenheit),
          tooltip=_("gpu.tip.hotspot"))
        s(_("gpu.sensor.memtemp"), render.temperature(gpu.memory_temp_c, fahrenheit))
        s(_("gpu.sensor.powercap"), render.gpu_factory_power_limit(gpu),
          tooltip=render.gpu_power_limit_tip(gpu))
        s(_("gpu.sensor.powerestimate"), render.gpu_power_estimate(gpu),
          tooltip=_("gpu.tip.powerestimate"))
        s(_("gpu.sensor.fan"), render.fan(gpu.fan_rpm, gpu.fan_percent, gpu.fan_count),
          tooltip=render.fan_tip(gpu))
        s(_("gpu.sensor.vrgfx"), render.temperature(gpu.vr_gfx_c, fahrenheit),
          tooltip=_("gpu.tip.vr"))
        s(_("gpu.sensor.vrsoc"), render.temperature(gpu.vr_soc_c, fahrenheit))
        s(_("gpu.sensor.vrmem"), render.temperature(gpu.vr_memory_c, fahrenheit))
        s(_("gpu.sensor.voltage"), render.gpu_voltage(gpu.voltage_v))
        s(_("gpu.sensor.vsoc"), render.volts(gpu.voltage_soc_v))
        s(_("gpu.sensor.vmem"), render.volts(gpu.voltage_memory_v))
        s(_("gpu.sensor.vmemphy"), render.volts(gpu.voltage_memory_phy_v),
          tooltip=_("gpu.tip.vmemphy"))
        candado = getattr(self, "_candado", None)
        if gpu.video_busy_percent is None and candado is not None:
            # Sale del mismo contador que el uso: con candado, no con guion.
            self.sensors.set_locked(_("gpu.sensor.videouse"), self._p.info,
                                    render.lock_tooltip(candado))
        else:
            s(_("gpu.sensor.videouse"), render.gpu_usage(gpu, gpu.video_busy_percent),
              tooltip=_("gpu.tip.videouse"))

        self._apply_not_applicable(gpu)
        self._apply_expert(gpu)
        self._apply_engines(gpu)
        self._apply_codecs(gpu, codecs_note)
        # A driver that is installed and rejects this card says so, with its
        # reason when it gave one.
        rejected = [(name, d, d, _("gpu.apis.rejected") + (f": {reason}" if reason else ""))
                    for name, reason in gpu.api_rejections]
        api_rows = [
            (api.name, api.version or d, render.api_driver(api, gpu) or d, api.extra or d)
            for api in gpu.apis
        ] or rejected
        if api_rows:
            # OpenCL's units are its own grouping, not the card's figure.
            self.apis.set_rows(api_rows, cell_tips={
                (row, 3): _("gpu.tip.opencl.units") for row, api in enumerate(gpu.apis)
                if api.name == "OpenCL" and api.extra})
        self.apis.setVisible(bool(api_rows))
        self.apis_none.setText("" if api_rows else
                               _("gpu.apis.notasked") if self._apis_not_asked
                               else _("gpu.apis.noanswer") if self._apis_no_answer
                               else _("gpu.apis.notseen") if self._apis_en_el_equipo
                               else _("gpu.apis.none"))
        self.apis_none.setVisible(not api_rows)

        connected = [s for s in gpu.displays if s.connected]
        free = [s.connector for s in gpu.displays if not s.connected]
        if gpu.displays:
            none_text = _("gpu.displays.nothing")
        elif gpu.driver == "nvidia":
            # Without nvidia-drm's modesetting the kernel lists no connector
            # for the card, though its ports work.
            none_text = _("gpu.displays.unpublished")
        elif not gpu.driver:
            # With no driver bound, no connector is listed either: the card
            # may well have outputs.
            none_text = _("gpu.displays.nodriver")
        elif not gpu.drm_node:
            # A driver that registers no DRM node: vfio-pci or pci-stub,
            # keeping it for a virtual machine, or an old fbdev one.
            none_text = _("gpu.displays.nodrm").format(driver=gpu.driver)
        else:
            # Its section hides (`_apply_not_applicable`): it has no outputs.
            none_text = ""
        # A card whose running modes couldn't be asked gives each monitor's
        # preferred one: the column says so, and not just the foot.
        preferred = bool(connected) and all(
            not s.resolution and s.preferred_resolution for s in connected)
        self.displays.set_header(DISPLAY_HEADERS.index("gpu.display.res"),
                                 _("gpu.display.res.preferred" if preferred else "gpu.display.res"),
                                 two_lines=preferred)
        if connected:
            refresh = DISPLAY_HEADERS.index("gpu.display.refresh")
            tips = {(row, refresh): tip for row, s in enumerate(connected)
                    if s.monitor is not None and (tip := render.display_refresh(s)[1])}
            # Connected without an EDID: why it has a resolution all the same.
            monitor_column = DISPLAY_HEADERS.index("gpu.display.monitor")
            tips.update({(row, monitor_column): _("gpu.tip.noedid")
                         for row, s in enumerate(connected) if s.monitor is None})
            self.displays.set_rows([_fila_de_salida(s, gpu.virtual, preferred)
                                    for s in connected], cell_tips=tips,
                                   kinds=[icons.display_icon(s.connector) for s in connected])
        self.displays.setVisible(bool(connected))
        self.displays_none.setText("" if connected else none_text)
        self.displays_none.setVisible(not connected)
        self.displays_free.setText(
            _("gpu.displays.free.one" if len(free) == 1
              else "gpu.displays.free").format(n=len(free), salidas=", ".join(free))
            if free else "")
        self.displays_free.setVisible(bool(free))
        usb = render.usb_display_outputs(self._usb_outputs)
        self.displays_usb.setText(usb)
        self.displays_usb.setVisible(bool(usb))
        note = render.displays_resolution_note(gpu.displays, gpu.driver) or ""
        self.displays_note.setText(note)
        self.displays_note.setVisible(bool(note))

    def _apply_not_applicable(self, gpu: Gpu) -> None:
        """Hides what this card doesn't have, and says so on its titles.

        Every field is gone through, not just the hidden ones: a section is
        reused between samples, and what was hidden has to show again if the
        card in its place changes.
        """
        absent, feet = not_applicable(gpu)
        # What doesn't show either, without being something the card lacks:
        # in the same set, so that each row is decided once. Shown and then
        # hidden in the same sample, it laid the whole page out again every
        # second, and a scrolled page jumped.
        hidden = {name: set(keys) for name, keys in absent.items()}
        hidden["clocks"] |= self._relojes_de_mas(gpu)
        # The video engine's use is already a bar of «Ahora mismo» (or a
        # padlock of the engines' table): here again, the same datum showed
        # twice.
        if any(key == "engine.video" for key, _v in render.engine_levels(gpu)):
            hidden["sensors"].add("gpu.sensor.videouse")
        # Without AER (an integrated GPU, a kernel without it) there's no count.
        if gpu.link is None or gpu.link.correctable_errors is None:
            hidden["clocks"].add("gpu.clock.linkerrors")
        # Only NVML gives a performance state.
        if gpu.clocks.performance_state is None:
            hidden["clocks"].add("gpu.clock.pstate")
        # Only cards whose driver publishes a factory limit have one to show;
        # or one with no power sensor and a limit in force, which its power
        # tile, gone, no longer says (a GTX 1050 Ti's 75 W).
        no_power_sensor = gpu.power_w is None and gpu.power_sensor is False
        if (gpu.power_cap_default_w is None and gpu.power_cap_max_w is None
                and not (no_power_sensor and gpu.power_cap_w is not None)):
            hidden["sensors"].add("gpu.sensor.powercap")
        # Only where the driver estimates what it does not measure.
        if gpu.power_estimate_w is None:
            hidden["sensors"].add("gpu.sensor.powerestimate")
        if render.unique_id(gpu.unique_id) is None:
            hidden["card"].add("gpu.field.uuid")
        # Where the card publishes no temperature, its tile goes and the foot
        # of this card says why: its row goes with it, unnamed. An integrated
        # card without a sensor of its own has no row either: its tile shows
        # the processor package's, which isn't a sensor of the card (the
        # author's decision), and with nothing else the card hides whole. Nor
        # does an APU whose driver reads the whole chip's register, the
        # processor's too (`temp_is_the_chips`): its tile says so.
        no_temperature = ((gpu.no_temperature_sensor or gpu.temperature_unpublished
                           or gpu.virtual or gpu.resting)
                          and gpu.temp_c is None and gpu.package_temp_c is None)
        if (no_temperature or gpu.temp_is_the_chips
                or (gpu.temp_c is None and gpu.package_temp_c is not None)):
            hidden["sensors"].add("gpu.sensor.temp")
        # «Ensamblada por» repeating «Fabricante» says nothing more (a Virtio
        # GPU: Red Hat and Red Hat).
        if gpu.built_in is not None or render.gpu_card_maker(gpu) == gpu.vendor:
            hidden["card"].add("gpu.field.subsystem")

        groups = (("card", (self.card, self.inventory), CARD_FIELDS + INVENTORY_FIELDS,
                   self.card_pie),
                  ("memory", (self.memory,), MEMORY_FIELDS, self.memory_pie),
                  ("clocks", (self.clocks,), CLOCK_FIELDS, self.clocks_pie),
                  ("sensors", (self.sensors,), SENSOR_FIELDS, self.sensors_pie))

        def grid_of(grids, key):
            return next(g for g in grids if _(key) in g._values)

        # What the card has and its driver doesn't publish: «—», its why in
        # the tooltip (docs/convenciones.md). What it doesn't have is hidden, and
        # its why goes to the card title's tooltip (`feet`).
        dashes = unpublished(gpu)
        # The memory's voltage is the PHY's on an RDNA 3 card, and no rail
        # anyone knows on some: there, no row of its own (`AMD_SILENT`).
        if gpu.voltage_memory_phy_v is not None or gpu.memory_voltage_rail_unknown:
            if dashes.get("sensors", {}).pop("gpu.sensor.vmem", None) is not None:
                hidden["sensors"].add("gpu.sensor.vmem")
        # What no rule above names and still holds a dash on an awake card:
        # this driver or the PCI database doesn't give it (a GT1 Ivy Bridge's
        # unit count, a G98M under nouveau). Hidden, its why on the title.
        # What only some drivers give goes when empty, on any card: asleep
        # or emulated, the rule below doesn't run.
        hidden["card"].update(c for c in ONLY_SOME
                              if grid_of(groups[0][1], c).is_blank(_(c)))
        if gpu.resting:
            # Asleep or left alone, what only a card that is read says isn't
            # asked: its rows go, and the notice says why, once.
            for name, grids, fields, _foot in groups:
                hidden[name].update(c for c in fields if grid_of(grids, c).is_blank(_(c)))
        # An emulated card too: a field its driver gives nothing for (a
        # Virtio GPU's video BIOS) goes and is named, like on any other.
        if not gpu.resting:
            # The units without a clock: what `gpu_figures` decides for a
            # dedicated RDNA card, whose top step isn't AMD's boost. Its
            # worked-out figures exist and can't be worked out: «—» with why.
            if (figures := gpu_figures.of(gpu)) is not None and figures.clock_hz is None:
                for key in CALCULATED_FIELDS:
                    if grid_of(groups[0][1], key).is_blank(_(key)):
                        hidden["card"].discard(key)
                        dashes.setdefault("card", {})[key] = _("gpu.na.amd.noboost")
            for name, grids, fields, _foot in groups:
                silent = [c for c in fields if c not in hidden[name]
                          and c not in dashes.get(name, {})
                          and grid_of(grids, c).is_blank(_(c))]
                # No library uses the card: theirs is the reason, not the driver.
                # The ISA is only read from them on an AMD.
                without_apis = [c for c in silent if c in FROM_THE_APIS and not gpu.apis
                                and (c != "gpu.field.isa" or gpu.driver == "amdgpu")]
                if without_apis:
                    api_fields = render.enumeration([_(FROM_THE_APIS[c]) for c in without_apis])
                    phrase = (_("gpu.na.noapi.noanswer").format(fields=api_fields)
                              if self._apis_no_answer
                              else _("gpu.na.noapi.notasked" if self._apis_not_asked
                                     else "gpu.na.noapi").format(campos=api_fields))
                    dashes.setdefault(name, {}).update(dict.fromkeys(without_apis, phrase))
                silent = [c for c in silent if c not in ONLY_SOME and c not in without_apis]
                # What a dedicated card has for sure: «—», with why. Not on
                # NVIDIA's own driver: there what is missing is NVML, a
                # library, and its notice says so.
                if gpu.integrated is False and not gpu.virtual and gpu.driver != "nvidia":
                    has_them = [c for c in silent if c in DEDICATED_ROWS]
                    why = render.unpublished_by_driver(gpu.driver)
                    dashes.setdefault(name, {}).update(dict.fromkeys(has_them, why))
                    silent = [c for c in silent if c not in has_them]
                if silent:
                    # What no rule names can't be told apart: a datum the card
                    # has and its driver doesn't give, or one it doesn't have
                    # at all (an AMD SoC clock on nouveau, an RDNA 3 rail on an
                    # Arc, a carve-out's VRAM maker on an APU). Hidden, as
                    # before, the driver's sentence on the card's title.
                    phrase, _tip = render.silent_gpu_rows(
                        [_(c) for c in silent], gpu.driver, name)
                    hidden[name].update(silent)
                    feet[name] = " ".join(p for p in (feet[name], phrase) if p)

        # The temperature's tile, where the card doesn't publish it: a large
        # tile with a dash for ever was the page's most visible gap. What
        # «Consumo y temperaturas» says of it stays.
        asleep = gpu.resting
        self.tile_temp.setVisible(not no_temperature and not (
            gpu.on_soc and gpu.temp_c is None and gpu.package_temp_c is None))
        # nouveau gives no usage, clock or power, and the notice above the
        # card says so: three big dashes said nothing more. Nor do most
        # SoCs' drivers, whose one line says it (`no_figures`).
        blind = gpu.driver == "nouveau" or gpu.on_soc
        blind = blind or asleep
        # A card with no power sensor (a GTX 1050 Ti) has no tile for it: not
        # «Sin sensor» where a figure goes (docs/convenciones.md).
        no_power_sensor = gpu.power_w is None and gpu.power_sensor is False
        self.tile_power.setVisible("gpu.tile.power" not in absent["sensors"]
                                   and not (blind and gpu.power_w is None)
                                   and not no_power_sensor)
        # An emulated device has no usage or clock to follow either.
        self.tile_usage.setVisible(not gpu.virtual and not (
            blind and gpu.busy_percent is None and not gpu.usage_published))
        self.tile_clock.setVisible(not gpu.virtual
                                   and not (blind and gpu.clocks.core_hz is None))
        no_figures = gives_no_figures(gpu)
        self.tiles_row.setVisible(not no_figures)
        self.no_figures.setText("" if not no_figures else _("gpu.na.onsoc.display")
                                if gpu.display_only else
                                _("gpu.na.onsoc.figures").format(driver=gpu.driver))
        self.no_figures.setVisible(no_figures)

        for name, grids, fields, foot in groups:
            for key in fields:
                grid = grid_of(grids, key)
                shown = key not in hidden[name]
                grid.set_visible(_(key), shown)
                # Only a blank: a value from another source stays, as it is.
                if (shown and (why := dashes.get(name, {}).get(key)) is not None
                        and grid.is_blank(_(key))):
                    grid.set(_(key), render.DASH, tooltip=why)
            # No paragraph under the card: what it doesn't have, on
            # its title's tooltip; what it has and isn't published, on its «—».
            # Under «Tarjeta», only what of it is worked out.
            line = ""
            # Only while some worked-out figure shows with its value.
            if name == "card" and any(
                    c not in hidden[name] and not grid_of(grids, c).is_blank(_(c))
                    for c in CALCULATED_FIELDS):
                line = getattr(self, "_figures_line", "")
            foot.setText(line)
            # Short in view; the clock it's worked out with, on hover, and
            # under it in the report, which has no hover.
            foot.setToolTip(getattr(self, "_figures_tip", "") if line else "")
            foot.setProperty("report_tooltip", True)
            foot.setVisible(bool(line))
            card = grids[0].parentWidget()
            while card is not None and not isinstance(card, Card):
                card = card.parentWidget()
            if card is not None:
                card.set_title_tooltip(feet[name])
        # A card with no row left goes: the notice above says why. Nor does a
        # card whose rows are all «—» with their why stay (an integrated GPU's
        # memory, with nothing of its own): dashes alone said nothing.
        empty = {name for name, grids, fields, _foot in groups
                 if all(c in hidden[name]
                        or (c in dashes.get(name, {}) and grid_of(grids, c).is_blank(_(c)))
                        for c in fields)}

        # On an integrated Intel, all that is left of «Consumo y temperaturas»
        # is the video engine's use, already a row of the engines' table: a
        # card for a repeated datum and a paragraph of what there isn't. It
        # goes, and one sentence under the row names what there isn't, each
        # why on hover. It comes back as soon as it has something of its own
        # (a recent Intel's state, or any AMD).
        # A row with only a «—» isn't one of its own: a card of dashes alone
        # said nothing more than the line.
        dashed = set(dashes.get("sensors", {}))
        its_own = [c for c in SENSOR_FIELDS
                   if c not in hidden["sensors"] and c not in dashed
                   and c != "gpu.sensor.videouse"]
        only_the_video = bool(gpu.engines) and not its_own
        self.sensor_card.setVisible(not only_the_video and not asleep and "sensors" not in empty)
        # Asleep, the cards that would only hold dashes wait for it to wake.
        self.memory.parentWidget().setVisible(not asleep and "memory" not in empty)
        self.clocks.parentWidget().setVisible(not asleep and "clocks" not in empty)
        self.api_card.setVisible(not (asleep and not gpu.apis))
        # A card its DRM driver lists no connector for has no video outputs
        # (a compute card, a laptop's render-only GPU): no section for them
        # (docs/convenciones.md). Not NVIDIA's driver without modesetting, a
        # card with no driver, nor one bound to vfio-pci or pci-stub, with no
        # DRM node: their outputs are there, unlisted.
        no_outputs = (not gpu.displays and bool(gpu.driver) and gpu.driver != "nvidia"
                      and bool(gpu.drm_node))
        self.display_card.setVisible(not (asleep and not gpu.displays) and not no_outputs)
        outside = sensors_foot(absent["sensors"] | dashed) if only_the_video else ""
        # One short line in view; what it doesn't have and doesn't publish,
        # and why, on hover.
        self.sensors_outside.setText(_("gpu.na.sensors.short") if outside else "")
        # Each sentence once: two rules' whys can say the same one.
        whys = " ".join(dict.fromkeys(
            sentence for p in (outside, feet["sensors"], *dashes.get("sensors", {}).values()) if p
            for sentence in re.split(r"(?<=[.!?])\s+", p.strip()) if sentence))
        self.sensors_outside.setToolTip(whys if outside else "")
        self.sensors_outside.setVisible(bool(outside))

    def _apply_expert(self, gpu: Gpu) -> None:
        """The DPM tables, power profile and OverDrive, where amdgpu has them,
        where a dedicated Radeon's power comes from, and the flags Intel's
        kernel drivers put on each engine."""
        clocks = gpu.clocks
        tables = {"gpu.expert.sclk": clocks.core_levels, "gpu.expert.mclk": clocks.memory_levels}
        tables.update({f"gpu.expert.{name}": levels for name, levels in clocks.other_levels})
        values = {key: render.dpm_levels(
                      levels, gpu.memory_clock_scale if key == "gpu.expert.mclk" else 1)
                  for key, levels in tables.items() if levels}
        if clocks.power_profile:
            values["gpu.expert.profile"] = render.power_profile(clocks.power_profile)
        if clocks.overdrive is not None:
            values["gpu.expert.overdrive"] = _(render.overdrive_key(clocks) if clocks.overdrive
                                               else "gpu.expert.off")
        if clocks.overdrive and (settings := render.overdrive_settings(
                clocks, gpu.memory_clock_scale)):
            values["gpu.expert.odset"] = settings
        if origin := render.gpu_power_origin(gpu):
            values["gpu.expert.powerfrom"] = origin
        if counter := render.gpu_energy_counter(gpu):
            values["gpu.expert.counter"] = counter
        if flags := render.engine_flags(gpu.engines):
            values["gpu.expert.engineflags"] = flags
        tips = {"gpu.expert.odset": _("gpu.tip.odset"),
                "gpu.expert.powerfrom": render.gpu_power_origin_tip(gpu),
                "gpu.expert.counter": _("gpu.tip.counter"),
                "gpu.expert.engineflags": _("gpu.tip.engineflags")}
        for key in EXPERT_FIELDS:
            if key in values:
                self.expert.set(_(key), values[key], tooltip=tips.get(key))
            self.expert.set_visible(_(key), key in values)
        self.expert_fold.setVisible(bool(values))
        off = clocks.overdrive is False
        foot = " ".join(p for p in (
            _("gpu.expert.marker").format(marker=render.ACTIVE_STEP) if tables.get(
                "gpu.expert.sclk") or clocks.other_levels or clocks.memory_levels else "",
            _("gpu.expert.off.how") if off else "") if p)
        self.expert_pie.setText(foot)
        self.expert_pie.setVisible(bool(foot))

    @staticmethod
    def _relojes_de_mas(gpu: Gpu) -> set[str]:
        """Las filas de relojes que esta tarjeta tiene pero sobran."""
        sobran = set()
        # Con las del silicio, el máximo puesto no va solo: si es el de
        # fábrica ya lo dice «Máxima (silicio)», y si alguien lo cambió va en
        # «Límites puestos», con el mínimo.
        silicio = gpu.clocks.silicon_max_hz is not None
        if silicio:
            sobran.add("gpu.clock.coremax")
        else:
            sobran.update(SILICIO)
        sobran.update(CORE_TOPS - {render.gpu_core_top_row(gpu.clocks)})
        # La UHD 630 tiene la eficiente y la mínima en 350 MHz: la misma cifra
        # dos veces. Queda la mínima, y lo de eficiente pasa a su globo.
        if silicio and gpu.clocks.efficient_hz == gpu.clocks.silicon_min_hz:
            sobran.add("gpu.clock.efficient")
        if render.gpu_clock_limits(gpu.clocks) is None:
            sobran.add("gpu.clock.limits")
        # The firmware's average memory clock next to the current one is a
        # third figure beside the data rate: one is enough.
        if gpu.clocks.memory_hz is not None:
            sobran.add("gpu.clock.memavg")
        return sobran

    def _apply_engines(self, gpu: Gpu) -> None:
        """Los motores de la tarjeta, si el driver los publica.

        La tarjeta se esconde entera cuando no hay ninguno: en AMD y NVIDIA el
        kernel no los enumera, y una tabla vacía no explica nada.
        """
        self.engine_card.setVisible(bool(gpu.engines))
        if not gpu.engines:
            return
        # RC6 residency subtracts two readings too.
        self.engine_summary.set(_("gpu.engines.idle"), render.first_or(
            gpu.sleep_percent if gpu.sleep_enabled is not False else 0,
            render.gpu_sleep(gpu), getattr(self, "first_reading", False)))
        # i915 creates `rc6_enable` only on a GPU with RC6: without it (before
        # Sandy Bridge: an Atom's, a GMA X4500) the row isn't there, not «—»
        # (docs/convenciones.md). Decided by that file, the same every
        # sample, not by the figure, which the first sample lacks. Only i915:
        # xe has RC6 and publishes no `rc6_enable`, though its engines aren't
        # read yet, so this card doesn't show for it (docs/pendientes.md).
        self.engine_summary.set_visible(
            _("gpu.engines.idle"), not (gpu.driver == "i915" and gpu.sleep_enabled is None))
        # El uso de cada motor sale del contador que piden los permisos: con
        # candado, como en la ficha de arriba, y no con guion.
        candado = getattr(self, "_candado", None)
        bloqueadas = {} if candado is None else {
            (fila, 2): (self._p.info, render.lock_tooltip(candado))
            for fila, motor in enumerate(gpu.engines) if motor.busy_percent is None}
        self.engines.set_rows([
            # What the kernel flags on each engine goes «For experts»
            # (`_apply_expert`): in the table, «hevc» read as the only codec.
            (motor.name,
             _(motor.kind) if motor.kind else render.DASH,
             render.percent(motor.busy_percent))
            for motor in gpu.engines
        ], locked=bloqueadas)

    def _apply_codecs(self, gpu: Gpu, note: str = "") -> None:
        """Qué códecs acelera la tarjeta, y en qué sentido.

        Se esconde entera si no hay VA-API que preguntar: una tabla vacía se
        lee como «esta tarjeta no acelera nada», que es justo lo contrario de
        lo que quiere decir.
        """
        self.codec_card.setVisible(bool(gpu.codecs))
        if not gpu.codecs:
            return
        self.codecs_note.setText(note)
        self.codecs_note.setVisible(bool(note))
        # A driver that only decodes says nothing of encoding: the note says why.
        encoding_known = not gpu.codecs_decode_only
        self.codecs.set_rows([
            (codec.name,
             SI if codec.decode else NO,
             (SI if codec.encode else NO) if encoding_known else render.DASH,
             f"{codec.max_bit_depth} bits" if codec.max_bit_depth else render.DASH,
             ", ".join(codec.profiles) or render.DASH)
            for codec in gpu.codecs
        ])
        for fila, codec in enumerate(gpu.codecs):
            for columna, puede in ((1, codec.decode), (2, codec.encode)):
                if columna == 2 and not encoding_known:
                    self.codecs.set_cell_tone(fila, columna, "")
                    self.codecs.set_cell_tooltip(fila, columna, "")
                    continue
                self.codecs.set_cell_tone(fila, columna, "yes" if puede else "no")
                self.codecs.set_cell_tooltip(
                    fila, columna, _("gpu.codec.yes" if puede else "gpu.codec.no"))

    def set_lock(self, nota, power=None) -> None:
        """The permission notes that hold its usage and its power, or None
        (`Snapshot.gpu_power_lock`): not the same, as a chipset GPU's power
        waits for nothing.

        The page sets them before `apply`, as it has the snapshot.
        """
        self._candado = nota
        self._power_lock = power

    def record(self, gpu: Gpu, at: int) -> None:
        """The tiles' points from the sample taken `at`: the page calls it
        once per snapshot, also out of sight. Each chart is this card's: a
        section can get another card when the list changes, and its history
        is not that one's."""
        lock = getattr(self, "_candado", None)
        card = gpu.pci_slot or f"gpu{gpu.index}"
        locked = gpu.busy_percent is None and lock is not None
        waiting = gpu.busy_percent is None and getattr(self, "first_reading", False)
        if not locked and not waiting:
            self.tile_usage.chart.add(Series(f"{card}/usage", "%"), gpu.busy_percent, at=at)
        # From zero to a round figure over what is measured
        # (`charts.guided_ends`): the driver's highest clock can be one the
        # card goes past (a Radeon's game clock).
        self.tile_clock.chart.add(Series(f"{card}/clock", "Hz"), gpu.clocks.core_hz,
                                  (0.0, None), at)
        package, temperature = self._temperature(gpu)
        # The package's and its own are two series, not one.
        self.tile_temp.chart.add(
            Series(f"{card}/temp/{'package' if package else 'own'}", "°C"), temperature, at=at)
        if gpu.graphics_power_w is not None:
            # An APU's graphics alone: never the package's `power_w`, and a
            # series of its own. The cap, if there is one, is the package's.
            self.tile_power.chart.add(Series(f"{card}/power/graphics", "W"),
                                      gpu.graphics_power_w, (0.0, None), at)
        elif not (gpu.power_w is None and lock is not None):
            self.tile_power.chart.add(Series(f"{card}/power", "W"), gpu.power_w,
                                      (0.0, gpu.power_cap_w or None), at)

    @staticmethod
    def _temperature(gpu: Gpu) -> tuple[bool, float | None]:
        """Whether it is the package's, and the figure in °C: without a
        sensor of its own, the package's, said to be that."""
        package = gpu.temp_c is None and gpu.package_temp_c is not None
        return package, gpu.package_temp_c if package else gpu.temp_c

    def _apply_tiles(self, gpu: Gpu) -> None:
        candado = getattr(self, "_candado", None)
        if gpu.busy_percent is None and candado is not None:
            # Con candado y no con guion: este dato está, y tiene arreglo.
            self.tile_usage.set_locked(_("lock.detail"), render.lock_tooltip(candado))
        else:
            self._apply_usage(gpu)
        self._apply_tiles_rest(gpu, candado)

    def _apply_usage(self, gpu: Gpu) -> None:
        if gpu.busy_percent is None and getattr(self, "first_reading", False):
            self.tile_usage.update_value(render.calculating(), word=True)
        else:
            self.tile_usage.update_value(render.gpu_usage_figure(gpu, gpu.busy_percent))
        # El detalle del uso deja de repetir la memoria: ahora tiene su cuadro.
        self.tile_usage.set_detail(
            _("gpu.tile.video").format(
                pct=render.gpu_usage(gpu, gpu.video_busy_percent))
            if gpu.video_busy_percent is not None else "")

    def _apply_tiles_rest(self, gpu: Gpu, candado) -> None:
        clocks = gpu.clocks
        core_mhz = clocks.core_hz / 1e6 if clocks.core_hz is not None else None
        at_rest = clocks.core_hz == 0
        # At 0 the driver read 0: the figure, and «en reposo» under it.
        self.tile_clock.update_value(render.figure(core_mhz))
        if gpu.driver in ("vc4-drm", "v3d") and core_mhz is not None:
            self.tile_clock.set_tooltip(_("gpu.tip.clock.firmware"))
        memory = None
        # The same figure as Clocks' memory row, as GPU-Z writes it.
        if clocks.memory_hz:
            memory = _("gpu.tile.memclock").format(
                valor=render.gpu_memory_clock(gpu, clocks.memory_hz))
        elif gpu.memory_average_hz:
            # Where the instant isn't, the firmware's average of the same clock.
            memory = _("gpu.tile.memclock").format(valor=render.hz(gpu.memory_average_hz))
        if at_rest:
            # At rest, and its memory's clock still: both are readings. In a
            # narrow tile, at rest: the memory's is in its own row below.
            self.tile_clock.set_detail(" · ".join(
                p for p in (_("gpu.clock.idle"), memory) if p), shorter=_("gpu.clock.idle"))
        elif memory:
            self.tile_clock.set_detail(memory)
        elif gpu.sleep_percent is not None:
            # Awake, its clock is the mean of when it ran; how long it slept
            # is told here, not averaged into it as 0 MHz. Short, «99.0 % en
            # reposo»: «…el 99.0 % del tiempo» was cut in a narrow tile.
            self.tile_clock.set_detail(_("gpu.tile.asleep").format(
                pct=render.percent(gpu.sleep_percent)))
        else:
            self.tile_clock.set_detail("")

        del_paquete, temperatura = self._temperature(gpu)
        temperatura = render.in_temperature_unit(temperatura, self._prefs.fahrenheit)
        self.tile_temp.set_unit(render.temperature_unit(self._prefs.fahrenheit))
        self.tile_temp.update_value(render.temperature_figure(temperatura))
        # Its own sensor's limits; the package's figure is the processor's.
        paint_level(self.tile_temp.value, thermal.OK if del_paquete else gpu.temp_level)
        # Named as the package's, so neither the figure nor the report can be
        # read as the GPU's own; and back to its name if it gets a sensor.
        self.tile_temp.set_label(_("gpu.tile.temp.package") if del_paquete
                                 else _("gpu.tile.temp"))
        if del_paquete or gpu.temp_is_the_chips:
            self.tile_temp.set_detail(_("gpu.tile.package"))
        else:
            self.tile_temp.set_detail(
                _("gpu.tile.hotspot").format(valor=render.temperature(
                    gpu.hotspot_c, self._prefs.fahrenheit))
                if gpu.hotspot_c is not None else "")

        if gpu.graphics_power_w is not None:
            self.tile_power.update_value(render.power_figure(gpu.graphics_power_w))
            self.tile_power.set_detail(_("gpu.tile.power.graphics"))
        elif (power_lock := getattr(self, "_power_lock", None)) is not None:
            self.tile_power.set_locked(_("lock.detail"), render.lock_tooltip(power_lock))
        else:
            # Without a power sensor the tile hides (`_apply_not_applicable`).
            self.tile_power.update_value(render.power_figure(gpu.power_w))
            # Without a measurement the limit goes by its name: «— of 115 W»
            # read as a figure out of 115 W.
            if not gpu.power_cap_w:
                detail = ""
            elif gpu.power_w is None:
                detail = _("gpu.tile.limit").format(limit=render.limit_watts(gpu.power_cap_w))
            else:
                detail = _("gpu.tile.of").format(valor=render.limit_watts(gpu.power_cap_w))
            self.tile_power.set_detail(detail)
            self.tile_power.setToolTip(render.gpu_power_tip(gpu))

    def _apply_now(self, gpu: Gpu) -> None:
        """The bars of «Ahora mismo». One without a figure doesn't show, and
        without any the card goes: an integrated GPU with no VRAM of its own
        and no permissions has nothing to put here."""
        de = _("gpu.now.of")
        memoria = gpu.memory
        self._reservar(_("gpu.now.vram"), memoria.total_bytes, render.size)
        self._reservar(_("gpu.now.power"), gpu.power_cap_w, render.watts)
        if memoria.total_bytes and memoria.used_bytes is not None:
            self.now.set(_("gpu.now.vram"), memoria.used_bytes / memoria.total_bytes,
                         de.format(actual=render.size(memoria.used_bytes),
                                   total=render.size(memoria.total_bytes)))
        else:
            self.now.set(_("gpu.now.vram"), None)
        if gpu.power_w is not None and gpu.power_cap_w:
            # The bar full at the limit, not past it; the figure and its
            # percentage say by how much, and the tooltip why a mean can go
            # over it.
            share = gpu.power_w / gpu.power_cap_w
            self.now.set(_("gpu.now.power"), min(share, 1.0),
                         de.format(actual=render.watts(gpu.power_w),
                                   total=render.limit_watts(gpu.power_cap_w)),
                         tooltip=_("gpu.tip.power.over") if share > 1 else "", share=share)
        else:
            self.now.set(_("gpu.now.power"), None)
        # The share of time the memory controller was busy (amdgpu, NVML), not
        # of the bandwidth: no GB/s comes out of it. A full VRAM with an idle
        # controller has data loaded and isn't touching it.
        busy = gpu.memory_busy_percent
        if busy is not None:
            self.now.set(_("gpu.now.bus"), busy / 100, "", tooltip=_("gpu.tip.busy"))
        else:
            self.now.set(_("gpu.now.bus"), None)
        self._apply_engine_bars(gpu)
        gaps = [_(MOTORES_AL_PIE[key])
                for key in render.engine_gaps(gpu, nvml_answered=self._nvml_answered)]
        foot = (_("gpu.now.gap").format(motores=render.enumeration(gaps, "list.nor"))
                if gaps else "")
        # Without a bar the card goes (the author's decision):
        # what it would say of the engines it can't measure goes to the
        # folded grey line, so it isn't lost. Not on NVIDIA's driver with its
        # library installed: its bars come from NVML, which can fail one
        # sample, and that doesn't swap the card for the line. Without NVML
        # there is never a bar, and its notice says why. Decided from this
        # sample alone, as a page opened now would.
        keep = bool(self.now.visible_rows()) or (
            gpu.driver == "nvidia" and not gpu.resting and not self._nvml_missing)
        self.now_pie.setText(foot if keep else "")
        self.now_pie.setVisible(bool(foot) and keep)
        self.now_card.setVisible(keep)
        # Nor where one line already says it of the whole card.
        self._now_gap = "" if keep or gives_no_figures(gpu) else foot
        # A driver that doesn't publish the card's temperature (radeon
        # without hwmon): its tile and row go, and this says why.
        self._temp_gap = (_("gpu.unread.temp").format(driver=gpu.driver)
                          if gpu.temperature_unpublished and gpu.temp_c is None else "")
        self._elsewhere = found_elsewhere(gpu)
        self._apply_unread()

    def _apply_unread(self) -> None:
        """The folded grey line, why some data is missing. Its heading speaks
        of neither the card nor its driver, as a library that isn't installed
        is neither's fault. Under it, what this card's driver doesn't give
        (`FOLDED_NOTES`), the temperature it doesn't publish unless one of
        those says it (nouveau's), what «Ahora mismo» would have said had it
        any bar, what is somewhere else (`found_elsewhere`), and the libraries
        nobody expects here. Rebuilt only when what it says changes."""
        def told(notes) -> list[str]:
            return [" ".join(p for p in (n.message, n.hint) if p) for n in notes]

        whys = told(self._folded_notes)
        if self._temp_gap and not self._folded_notes:
            whys.append(self._temp_gap)
        if self._now_gap:
            whys.append(self._now_gap)
        whys += self._elsewhere
        whys += told(self._folded_libraries)
        signature = tuple(whys)
        if signature == self._unread_signature:
            return
        self._unread_signature = signature
        # Opened, it stays open when what it says changes.
        was_open = self._unread_line is not None and self._unread_line.abierto()
        clear_layout(self._unread_host)
        self._unread_line = None
        if not whys:
            return
        line = Plegable(_("gpu.unread"))
        line.setObjectName("UnreadLine")
        for why in whys:
            row = Label(why)
            row.setObjectName("Muted")
            row.setWordWrap(True)
            line.body.addWidget(row)
        line.set_abierto(was_open)
        self._unread_host.addWidget(line)
        self._unread_line = line

    def _reservar(self, nombre: str, tope, formato) -> None:
        """El ancho de lo más largo que puede decir la cifra de esa barra
        («1023.9 MB de 15.9 GB»), para que el fondo de las barras no cambie
        de largo con los números. Se mide una vez por tope."""
        if not tope:
            return
        if self._reservas.get(nombre) == tope:
            return
        self._reservas[nombre] = tope
        de, total = _("gpu.now.of"), formato(tope)
        self.now.reserve(nombre, [de.format(actual=t, total=total)
                                  for t in render.possible_texts(formato, tope)])

    def _apply_engine_bars(self, gpu: Gpu) -> None:
        """One bar per engine, under the memory's, the power's and the bus's.

        Only those with a figure. What a permission holds has no bar here:
        the header's line already says what permissions bring, with its
        button, and the engines' table keeps each one's padlock. What the
        driver doesn't publish is named at the foot.
        """
        presentes = set()
        for clave, valor in render.engine_levels(gpu):
            nombre = _(BARRAS_DE_MOTOR[clave])
            presentes.add(nombre)
            if not self.now.has(nombre):
                self.now.add(nombre)
            self.now.set(nombre, None if valor is None else valor / 100)
        for nombre in getattr(self, "_barras_de_motor", set()) - presentes:
            self.now.set(nombre, None)
        self._barras_de_motor = presentes

    def _apply_memory(self, gpu: Gpu) -> None:
        d = render.DASH
        memoria = gpu.memory
        m = self.memory.set
        m(_("gpu.vram.total"), render.size(memoria.total_bytes), tooltip=render.vram_tip(gpu))
        m(_("gpu.vram.type"), render.vram_kind(memoria))
        m(_("gpu.vram.bus"), render.vram_bus(memoria))
        # A Renoir's come from the modules, not from the driver.
        source = "\n\n" + _("gpu.tip.rate.modules") if gpu.is_renoir else ""
        m(_("gpu.vram.bandwidth"), render.bandwidth(memoria.bandwidth_bytes),
          tooltip=_("gpu.tip.bandwidth") + source)
        m(_("gpu.vram.datarate"), render.data_rate(memoria.data_rate_hz),
          tooltip=_("gpu.tip.datarate") + source)
        m(_("gpu.vram.visible"), render.size(memoria.visible_bytes)
          if memoria.visible_bytes else d,
          tooltip=_("gpu.tip.visible"))
        m(_("gpu.vram.rebar"), render.resizable_bar(memoria),
          tooltip=_("gpu.tip.rebar"))
        m(_("gpu.vram.chips"), render.vram_maker(memoria.vendor) or d)
        prestada = d
        if memoria.gtt_total_bytes:
            # El total es lo que el driver podría tomar, no lo que toma: sin
            # lo usado, «11.6 GB» a secas se leía como 11.6 GB ya tomados.
            total = render.size(memoria.gtt_total_bytes)
            if memoria.gtt_used_bytes is not None:
                prestada = _("gpu.vram.of").format(
                    usado=render.size(memoria.gtt_used_bytes), total=total)
            else:
                prestada = _("gpu.vram.shared.upto").format(total=total)
        m(_("gpu.vram.shared"), prestada,
          tooltip=_("gpu.tip.shared"))


def _processor_of_integrated(snapshot: Snapshot) -> Optional[str]:
    """The short name of the processor an integrated GPU is in, «Core
    i5-10400»: one socket, named, and not a virtual machine's (whose name is
    the hypervisor's). Without its maker, which the GPU's own logo says."""
    cpu = snapshot.cpu
    primary = cpu.types[0] if cpu.types else None
    if cpu.sockets != 1 or primary is None or not primary.brand or primary.in_virtual_machine:
        return None
    name = render.cpu_short_name(primary.brand)
    maker = f"{primary.vendor} " if primary.vendor else None
    return name[len(maker):] if maker and name.startswith(maker) else name


def _fila_de_salida(salida, virtual: bool = False, preferred: bool = False) -> tuple[str, ...]:
    """Una línea de la tabla de monitores; la mitad se queda vacía si no hay.

    A hypervisor's monitor has no size or date of manufacture of its own:
    those cells stay empty. `preferred`: the column is named for the
    preferred resolution, and the cell needn't say it again.
    """
    d = render.DASH
    resolution = (salida.preferred_resolution if preferred
                  else render.display_resolution(salida)) or d
    if not salida.connected:
        return (salida.connector, _("gpu.display.free"), d, d, d, d, d)
    monitor = salida.monitor
    if monitor is None:
        # Conectada pero sin EDID legible: pasa con algunos adaptadores y KVM.
        # The refresh in use is the mode's, which the kernel knows anyway;
        # the monitor's cell says why in its tooltip (gpu.tip.noedid).
        return (salida.connector, _("gpu.display.unknown"), resolution,
                render.display_refresh(salida)[0], d, d, d)
    return (
        salida.connector,
        render.monitor_name(monitor),
        resolution,
        render.display_refresh(salida)[0],
        "" if virtual else render.monitor_size(monitor) or d,
        render.monitor_color(monitor),
        "" if virtual else render.made(monitor.year, monitor.week) or d,
    )


class GraphicsPage(ScrollPage):
    elevation_requested = Signal()

    def __init__(self, palette: Palette, prefs: Preferences,
                 charts: Optional[ChartHistory] = None, parent=None):
        super().__init__(parent)
        self._p = palette
        # Lleva la cuenta de cuánto tiempo lleva frenándose cada tarjeta. Es
        # estado entre muestreos, así que vive en la página y no en el modelo.
        self._recortes = ThrottleTracker()
        self._charts = charts
        self._prefs = prefs
        m = theme.METRICS

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        root = QWidget()
        root.setObjectName("Root")
        self.setWidget(root)

        self._layout = QVBoxLayout(root)
        self._layout.setContentsMargins(m.page_margin, m.page_margin,
                                        m.page_margin, m.page_margin)
        self._layout.setSpacing(m.section_gap)

        self._empty = Label(_("gpu.none"))
        self._empty.setObjectName("Subhead")
        self._empty.setWordWrap(True)
        self._empty.hide()
        self._layout.addWidget(self._empty)

        # What isn't about any one card, at the top, before them.
        self.notices = NoticeBlock()
        self._notices_host = self.notices.add_host()
        self._layout.addWidget(self.notices)

        self._sections_host = QVBoxLayout()
        self._sections_host.setSpacing(m.section_gap)
        self._layout.addLayout(self._sections_host)

        self._layout.addStretch(1)

        self._sections: list[GpuSection] = []
        self._notice_signature: tuple = ()

    @once_per_snapshot
    def record(self, snapshot: Snapshot) -> None:
        """Each card's charts and its throttling episodes, also with the page
        out of sight."""
        self._make_sections(len(snapshot.gpus))
        now = snapshot.monotonic_ns
        for index, (section, gpu) in enumerate(zip(self._sections, snapshot.gpus)):
            # If this card's usage or power is missing for want of
            # permissions, its tile gets a lock instead of a dash.
            section.set_lock(snapshot.permission_note(f"gpus.{index}.usage"),
                             snapshot.gpu_power_lock(index))
            section.first_reading = snapshot.first_reading
            # The PCI slot is the one thing that doesn't change between
            # samples: the index moves if a card appears or goes.
            card = gpu.pci_slot or f"gpu{gpu.index}"
            self._recortes.update(card, gpu.throttled, gpu.throttle_reasons, now)
            section.record(gpu, now)

    def _make_sections(self, count: int) -> None:
        # Sections are made once and then rewritten: on a page repainted every
        # second, remaking them would leave widgets alive by the thousand.
        while len(self._sections) < count:
            section = GpuSection(self._p, self._prefs)
            section.elevation_requested.connect(self.elevation_requested)
            # By its place, which is what the section keeps across samples.
            place = f"graphics/{len(self._sections)}"
            follow_charts(self._charts, {f"{place}/usage": section.tile_usage.chart,
                                         f"{place}/clock": section.tile_clock.chart,
                                         f"{place}/temperature": section.tile_temp.chart,
                                         f"{place}/power": section.tile_power.chart})
            self._sections.append(section)
            self._sections_host.addWidget(section)
            fit_the_tiles(section.tiles, self.height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        # Before the page is laid out at its new size (see `CpuPage`).
        for section in getattr(self, "_sections", ()):
            fit_the_tiles(section.tiles, self.height())
        super().resizeEvent(event)

    def _put_working_first(self, snapshot: Snapshot) -> None:
        """The card that draws the screen, first on the page and in the
        report: an all-in-one's sleeping Radeon came before its UHD 630.
        The sections keep the cards' order; only where they show moves, and
        only when it changes."""
        working = snapshot.working_gpu
        order = list(range(len(snapshot.gpus)))
        if working is not None and 0 < working < len(order):
            order.remove(working)
            order.insert(0, working)
        shown = [self._sections[i] for i in order]
        if [self._sections_host.itemAt(i).widget() for i in range(len(shown))] == shown:
            return
        for position, section in enumerate(shown):
            self._sections_host.removeWidget(section)
            self._sections_host.insertWidget(position, section)

    def apply(self, snapshot: Snapshot) -> None:
        self.record(snapshot)
        self._put_working_first(snapshot)
        self._empty.setVisible(not snapshot.gpus)
        for sobrante in self._sections[len(snapshot.gpus):]:
            sobrante.hide()
        ahora = snapshot.monotonic_ns
        for seccion, gpu in zip(self._sections, snapshot.gpus):
            clave = gpu.pci_slot or f"gpu{gpu.index}"
            seccion.show()
            seccion.apply(gpu, render.throttle_episode(
                self._recortes.relevant(clave, ahora), ahora) or "",
                apis_on_this_machine=any(g.apis for g in snapshot.gpus),
                apis_not_asked=any(n.key == "prov.apis.asleep" for n in snapshot.notes),
                apis_no_answer=any(n.key == "prov.apis.noanswer" for n in snapshot.notes),
                nvml_missing=any(n.path == "gpus.packages.nvml" for n in snapshot.notes),
                nvml_answered="nvml" in snapshot.capabilities,
                codecs_note=render.codecs_note(gpu, snapshot.system),
                usb_outputs=(snapshot.usb_display_outputs
                             if gpu.index == snapshot.working_gpu else ()),
                # «Principal» only where another card is there to tell it from.
                several=len(snapshot.gpus) > 1,
                processor=_processor_of_integrated(snapshot))

        self._apply_notices(snapshot)

    @property
    def elevation_buttons(self) -> list:
        """Los botones de permisos que haya vivos ahora mismo en la página.

        Se crean y se destruyen con los avisos, así que no vale guardarse uno:
        hay que preguntarlo cada vez.
        """
        return [boton for seccion in self._sections
                for boton in seccion.elevation_buttons]

    def _apply_notices(self, snapshot: Snapshot) -> None:
        """Each notice, beside the card it's about.

        They come with the path «gpus.N», which says whose they are. Those
        without a number, about every card or none, go with the page's.
        """
        unplaced = []
        by_section: dict[int, list] = {}
        for note in snapshot.notes_for("gpus"):
            rest = note.path[len("gpus"):].lstrip(".")
            index = int(rest.split(".")[0]) if rest.split(".")[0].isdigit() else None
            if index is not None and index < len(self._sections):
                by_section.setdefault(index, []).append(note)
            else:
                unplaced.append(note)

        # What is about no card in particular goes under the first card's
        # header, with its notices, not above its name (the author's
        # decision): only without any card does it stay at the top.
        first = (self._sections_host.itemAt(0).widget()
                 if snapshot.gpus and self._sections_host.count() else None)
        # One about a driver's own library goes with that driver's card: NVML
        # with the GeForce, not under a laptop's UHD that draws the screen.
        page_notes: dict[int, list] = {}
        for note in unplaced:
            driver = PAGE_NOTE_DRIVERS.get(note.path)
            owner = next((i for i, gpu in enumerate(snapshot.gpus)
                          if driver is not None and gpu.driver == driver
                          and i < len(self._sections)), None)
            if owner is None and first is not None:
                owner = self._sections.index(first)
            if owner is not None:
                page_notes.setdefault(owner, []).append(note)
        for index, section in enumerate(self._sections):
            section.set_notes(by_section.get(index, []),
                              page_notes=page_notes.get(index, ()))
        if first is not None:
            unplaced = []

        signature = tuple((n.path, n.need, n.title, n.message, n.hint) for n in unplaced)
        if signature == self._notice_signature:
            return
        self._notice_signature = signature

        clear_layout(self._notices_host)
        for note in unplaced:
            self._notices_host.addWidget(
                Notice(render.note_title(note, NEED_TITLES),
                       note.message, note.hint, tone=tone_for(note.need))
            )
        self.notices.settle()
