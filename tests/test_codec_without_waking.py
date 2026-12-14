"""The sound codecs are named without waking them (R6).

Opening `/proc/asound/cardN/codec#M` makes the kernel build the codec's
whole dump by asking it, and `print_codec_info` powers it up
(sound/hda/common/proc.c, Linux 7.3). On this 5800X3D the Radeon's HDMI
codec went from «suspended» to «active» on reading one line, and an HDMI
codec on a graphics card is tied to the card: on a hybrid laptop it would
wake the dedicated one. The same name is in sysfs (`vendor_name` and
`chip_name`), which leaves it asleep, checked here too.

The trees are laid out as the kernel does: each codec on the HD Audio bus
under its controller, `/sys/class/sound/cardN` a link into the `sound/`
folder of the card's device, and that one's `device` link back. The first
is this machine's; the others an Intel laptop's with SOF, where the card
hangs from the machine driver's platform device, a child of the controller
(`sof_machine_register`), as in the dump `i3-1115g4`.
"""

import os
import pathlib
import unittest
from unittest import mock

from tests.arbol import arbol

DESKTOP_CARDS = (" 1 [HDMI           ]: HDA-Intel - HDA ATI HDMI\n"
                 "                      HDA ATI HDMI at 0xfcda0000 irq 138\n"
                 " 2 [Generic        ]: HDA-Intel - HD-Audio Generic\n"
                 "                      HD-Audio Generic at 0xfcc00000 irq 139\n")
RADEON = "/sys/devices/pci0000:00/0000:00:03.1/0000:0c:00.1"
BOARD = "/sys/devices/pci0000:00/0000:00:08.1/0000:0e:00.4"
SOF_CARDS = (" 0 [sofhdadsp      ]: sof-hda-dsp - sof-hda-dsp\n"
             "                      HP-HPLaptop15_dw3xxx-Type1ProductConfigId-881D\n")
SMART_SOUND = "/sys/devices/pci0000:00/0000:00:1f.3"
MACHINE = f"{SMART_SOUND}/skl_hda_dsp_generic"


def _codec(controller, folder, card, address, vendor, chip):
    """A codec's files: its name in sysfs and its dump in /proc/asound,
    whose «Codec:» line is vendor_name and chip_name (print_codec_core_info)."""
    return {f"{controller}/{folder}/vendor_name": f"{vendor}\n",
            f"{controller}/{folder}/chip_name": f"{chip}\n",
            f"/proc/asound/card{card}/codec#{address}": f"Codec: {vendor} {chip}\nAddress: 0\n"}


def _links(codecs, cards):
    """The bus's links to each codec, and each card's class link and the
    `device` link back from its folder."""
    links = {f"/sys/bus/hdaudio/devices/{os.path.basename(c)}": f"../../../..{c}"
             for c in codecs}
    for card, device in cards.items():
        links[f"/sys/class/sound/card{card}"] = f"../../..{device}/sound/card{card}"
        links[f"{device}/sound/card{card}/device"] = "../.."
    return links


def _tree(files, links):
    tree = arbol(files)
    root = tree.__enter__()
    for link, target in links.items():
        path = root / link.lstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, path)
    return tree, root


class _Watched(unittest.TestCase):

    FILES: dict = {}
    LINKS: dict = {}

    def setUp(self):
        self.opened = []
        tree, self.root = _tree(self.FILES, self.LINKS)
        self.addCleanup(tree.__exit__, None, None, None)
        real_open = os.open

        def watched(path, *args, **kwargs):
            self.opened.append(os.fspath(path))
            return real_open(path, *args, **kwargs)
        patcher = mock.patch("os.open", watched)
        patcher.start()
        self.addCleanup(patcher.stop)

    def node(self, path: str) -> pathlib.Path:
        return self.root / path.lstrip("/")

    def assert_no_codec_opened(self):
        self.assertFalse([p for p in self.opened if "codec#" in p])


class TestADesktop(_Watched):

    FILES = {"/proc/asound/cards": DESKTOP_CARDS,
             **_codec(RADEON, "hdaudioC1D0", 1, 0, "ATI", "R6xx HDMI"),
             **_codec(BOARD, "hdaudioC2D0", 2, 0, "Realtek", "ALCS1200A")}
    LINKS = _links((f"{RADEON}/hdaudioC1D0", f"{BOARD}/hdaudioC2D0"),
                   {1: RADEON, 2: BOARD})

    def test_the_boards_codec(self):
        from silux.providers.pci import PlatformInfo

        self.assertEqual(PlatformInfo._codec(), "Realtek ALCS1200A")
        self.assert_no_codec_opened()

    def test_the_sound_cards_on_devices(self):
        from silux.providers.devices import ConnectedDevices

        cards = ConnectedDevices._read_sound(DESKTOP_CARDS)
        self.assertEqual([(c.kind, c.codec) for c in cards],
                         [("hdmi", "ATI R6xx HDMI"), ("board", "Realtek ALCS1200A")])
        self.assert_no_codec_opened()

    def test_a_graphics_cards_sound(self):
        from silux.providers.pci import _hdmi_audio

        self.assertTrue(_hdmi_audio(self.node(RADEON)))
        self.assertFalse(_hdmi_audio(self.node(BOARD)))
        self.assert_no_codec_opened()


class TestALaptopWithSof(_Watched):
    """The card hangs from the machine driver, and the codecs from the
    controller above it: the card has both codecs, as /proc says."""

    FILES = {"/proc/asound/cards": SOF_CARDS,
             **_codec(SMART_SOUND, "ehdaudio0D0", 0, 0, "Realtek", "ALC236"),
             **_codec(SMART_SOUND, "ehdaudio0D2", 0, 2, "Intel", "Tigerlake HDMI")}
    LINKS = _links((f"{SMART_SOUND}/ehdaudio0D0", f"{SMART_SOUND}/ehdaudio0D2"),
                   {0: MACHINE})

    def test_its_card_has_its_codecs(self):
        from silux.providers.devices import ConnectedDevices
        from silux.providers.pci import PlatformInfo

        cards = ConnectedDevices._read_sound(SOF_CARDS)
        self.assertEqual([(c.kind, c.codec) for c in cards], [("board", "Realtek ALC236")])
        self.assertEqual(PlatformInfo._codec(), "Realtek ALC236")
        self.assert_no_codec_opened()

    def test_its_controller_isnt_the_graphics_one(self):
        from silux.providers.pci import _hdmi_audio

        self.assertFalse(_hdmi_audio(self.node(SMART_SOUND)))


class TestALaptopWithSoundWire(_Watched):
    """sof_sdw: the analog side goes over SoundWire, and the only HD Audio
    codec is the integrated graphics' HDMI. The controller still isn't the
    graphics' sound: it drives SoundWire and the microphones too."""

    FILES = {"/proc/asound/cards": SOF_CARDS,
             **_codec(SMART_SOUND, "ehdaudio0D2", 0, 2, "Intel", "Tigerlake HDMI")}
    LINKS = _links((f"{SMART_SOUND}/ehdaudio0D2",), {0: f"{SMART_SOUND}/sof_sdw"})

    def test_its_controller_isnt_the_graphics_one(self):
        from silux.providers.pci import _hdmi_audio

        self.assertFalse(_hdmi_audio(self.node(SMART_SOUND)))
        self.assert_no_codec_opened()


class TestAnOldDump(unittest.TestCase):

    def test_without_the_bus_list_it_reads_proc_as_before(self):
        # Dumps made before keep no /sys/bus/hdaudio/devices.
        from silux.providers.devices import ConnectedDevices
        from silux.providers.pci import PlatformInfo

        with arbol(TestADesktop.FILES):
            self.assertEqual(PlatformInfo._codec(), "Realtek ALCS1200A")
            self.assertEqual([c.codec for c in ConnectedDevices._read_sound(DESKTOP_CARDS)],
                             ["ATI R6xx HDMI", "Realtek ALCS1200A"])


if __name__ == "__main__":
    unittest.main()
