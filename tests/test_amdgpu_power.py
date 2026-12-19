"""A dedicated Radeon's power, over the whole interval and not at an instant.

An RX 9070 XT in a game (December 2026) showed «427 W of 340 W (126 %)» while
the same page said it was throttling at its power limit, and MangoHud showed
343 W. hwmon's `power1_average` is the firmware's average over a few
milliseconds: read once a second it swung between 300 and 427 W around the
limit. Read every 100 ms for a minute, its mean was 336 W, and
`gpu_metrics`' energy counter, over the kernel's clock, gave 335 W at 1/64 J
a unit (and 50 W against 51.7 at rest), a unit no header documents.

The figure is the mean of every reading of the interval, where the card has a
1.1 to 1.3 table (swsmu: there it is cheap); elsewhere one reading a sample,
as before. The energy counter replaces the mean on a card once, on samples with
the card working, both have agreed for 30 s; after three windows that
disagree the mean stays for good. Sensors shows the same figure. The bar
stops at the limit, its percentage doesn't, and its tooltip says why.

Each dump as it is. What its table's counter says, and why (the kernel fills
it only on some firmware: smu_v14_0_2_ppt.c, smu_v13_0_0_ppt.c,
smu_v13_0_7_ppt.c, navi10_ppt.c, Linux 7.3):
- it counts: the RX 9070 XTs of `5800x3d` and `ryzen9-9950x3d` (RDNA4), the
  RX 7900 XTXs of `7800x3d` and `ryzen9-7950x` and the RX 7900 GRE of
  `core-ultra5-245k` (RDNA3), the RX 6900 XT of `ryzen9-3900x` (RDNA2): the
  mean first, the counter once it agrees;
- it is the filler, not filled on that firmware: the RX 9060 XTs of
  `ryzen5-9600x` and `ryzen7-5700x3d`, the RX 7800 XT of `ryzen7-5700x`, the
  RX 7600 of `i7-6700k`, the RX 7900 GRE of `ryzen7-5700x-7900gre`, the RX
  5500 XT of `ryzen5-5600g-rx5500xt` (RDNA1): the mean, always;
- it is 0: the RX 6600s of `i5-8600k` and `ryzen7-8700g` (RDNA2): three
  windows that disagree, and the mean for good;
- no 1.x table, only `power1_input`: the RX 580 of `ryzen7-5700x-rx580`
  (Polaris, powerplay): one reading a sample, nothing read between;
- beside an NVIDIA (`i7-6700k`) or an Intel (`core-ultra5-245k`), whose power
  doesn't change; an APU beside a Radeon (`ryzen7-8700g`,
  `ryzen5-5600g-rx5500xt`), no figure for the APU, as before.

The sequences are written over the dumps: readings between samples, the
counter's growth where the dump's counter counts. Cases with a sequence: the
first sample; at rest then at work; work stopping halfway; a window apart
then agreement; never agreeing; once taken, kept; the card reset (its
counter from 0) and the counter really going round; the machine suspended
for hours; asleep and woken.

Built on the RX 9070 XT's dump, as no dump has them: an RDNA card with only
`power1_input`, one with no `power1_*` (the table's figure), `gpu_metrics`
1.0 and 1.4+, two dedicated Radeons each with its own verdict, and another
card in a gone card's place. No dump has a Vega or a Fiji/Tonga (smu7)
dedicated card: Vega10 and smu7 have no table, Vega12 and Vega20 a 1.0 one,
which isn't read (the 1.0 test above), and all take Polaris's path.
"""

import pathlib
import struct
import unittest

from silux.i18n import _
from tests.test_equipos import EQUIPOS
from tests.test_volcar_equipo import _herramienta

RX_9070_XT = "5800x3d"
UNIT = 64
FILLER = 0xFFFFFFFFFFFFFFFF
# The counter a little above hwmon's mean, within the 10 % they may be
# apart: what is shown says which of the two it is.
COUNTER_OVER = 1.03


class Card:
    """A dump's dedicated Radeon, its files written before each sample. Its
    table's counter grows only where the dump's counts; filler or 0, it
    stays as the dump has it."""

    def __init__(self, device: pathlib.Path):
        self.device = device
        self.hwmon = next((device / "hwmon").glob("hwmon*"))
        self.cap = int((self.hwmon / "power1_cap").read_text()) / 1e6
        self.metrics = bytearray((device / "gpu_metrics").read_bytes())
        self.energy = struct.unpack_from("<Q", self.metrics, 24)[0]
        self.counts = self.energy not in (0, FILLER)
        self.clock_ns = 10 ** 12
        self.file = "power1_average"

    def write(self, power_w=None, seconds=1.0, counter_w=None, version=(1, 3),
              asleep=False, energy=None):
        """One sample's files: hwmon's reading `power_w`, and the counter
        grown by `counter_w` (by the reading when not given)."""
        if energy is not None:
            self.energy = energy
        elif self.counts:
            grown = (counter_w if counter_w is not None else power_w or 0) * seconds * UNIT
            self.energy = (self.energy + round(grown)) % 2 ** 32
        self.clock_ns += round(seconds * 1e9)
        table = bytearray(self.metrics)
        table[2], table[3] = version
        struct.pack_into("<Q", table, 24, self.energy)
        struct.pack_into("<Q", table, 32, self.clock_ns)
        if power_w is not None:
            struct.pack_into("<H", table, 22, round(power_w))
        (self.device / "gpu_metrics").write_bytes(bytes(table))
        if power_w is not None and self.file:
            (self.hwmon / self.file).write_text(f"{round(power_w * 1e6)}\n")
        (self.device / "power" / "runtime_status").write_text(
            "suspended\n" if asleep else "active\n")

    def between(self, collector, *watts):
        if not self.file:
            return
        for value in watts:
            (self.hwmon / self.file).write_text(f"{round(value * 1e6)}\n")
            collector.between_samples()


def _dedicated(root: pathlib.Path) -> list[pathlib.Path]:
    """The dump's dedicated Radeons with a 1.x table, by their PCI node."""
    found = []
    for table in sorted(root.glob("sys/devices/**/gpu_metrics")):
        device = table.parent
        if table.read_bytes()[2] == 1 and (device / "driver").resolve().name == "amdgpu":
            found.append(device)
    return found


def _work(load: float = 0.985):
    """A second at work around `load` of the limit: three readings between
    samples and one at it, and the counter grown by their mean, 3 % more."""
    def step(card, collector):
        low, high = card.cap * (load - 0.1), card.cap * (load + 0.27)
        mean = (2 * low + card.cap * load + high) / 4
        card.between(collector, low, low, card.cap * load)
        card.write(high, counter_w=mean * COUNTER_OVER)
    return step


def _rest(card, collector):
    card.between(collector, 30, 30, 31)
    card.write(29, counter_w=30)


def _first(card, _collector):
    card.write(card.cap * 1.25)


def _run(dump, plan, prepare=None, others=False, sensors=False, snapshots=False):
    """Each sample's power of the dump's first dedicated Radeon with a 1.x
    table, with `plan` applied before each; with `others`, every other
    card's too; with `sensors`, its hwmon power sensor's; with `snapshots`,
    each sample's snapshot instead."""
    from silux.collector import Collector
    from tests.interval import fake_clock, next_snapshot

    powers, rest, tree, shots = [], [], [], []
    with _herramienta().mounted(EQUIPOS / dump) as root, fake_clock() as clock:
        device = _dedicated(root)[0]
        card = Card(device)
        if prepare is not None:
            prepare(card)
        collector = Collector()
        try:
            for n, step in enumerate(plan):
                step(card, collector)
                shot = collector.snapshot() if n == 0 else next_snapshot(collector, clock)
                shots.append(shot)
                gpu = next(g for g in shot.gpus if g.pci_slot == device.name)
                powers.append(None if gpu.suspended else gpu.power_w)
                rest.append([(g.name, g.integrated, g.power_w) for g in shot.gpus
                             if g.pci_slot != device.name])
                tree.append([s.value for s in shot.sensors
                             if s.chip == "amdgpu" and s.key.endswith("/power1")])
        finally:
            collector.close()
    if snapshots:
        return shots
    if sensors:
        return powers, tree
    return (powers, rest) if others else powers


def _mean_of(cap, load=0.985):
    low, high = cap * (load - 0.1), cap * (load + 0.27)
    return round((2 * low + cap * load + high) / 4, 1)


def _counter_of(cap, load=0.985):
    return _mean_of(cap, load) * COUNTER_OVER


def _card_of(dump: str) -> tuple[float, bool, int]:
    """The dump's card: its limit, whether its counter counts, and the
    counter as the dump has it."""
    with _herramienta().mounted(EQUIPOS / dump) as root:
        card = Card(_dedicated(root)[0])
        return card.cap, card.counts, card.energy


class TestEachDumpAsItIs(unittest.TestCase):

    def _counts(self, dump):
        cap, counts, _energy = _card_of(dump)
        self.assertTrue(counts, "the dump's counter counts")
        powers = _run(dump, [_first] + [_work()] * 31)
        self.assertEqual(powers[0], round(cap * 1.25, 1), "the first sample: its one reading")
        self.assertEqual(powers[1], _mean_of(cap), "then the interval's mean, not a reading")
        self.assertTrue(all(p == _mean_of(cap) for p in powers[1:30]), "29 s: still checking")
        self.assertAlmostEqual(powers[-1], _counter_of(cap), delta=0.1)

    def _does_not_count(self, dump, energy):
        cap, counts, as_dumped = _card_of(dump)
        self.assertEqual((counts, as_dumped), (False, energy))
        powers = _run(dump, [_first] + [_work()] * 100)
        self.assertEqual(set(powers[1:]), {_mean_of(cap)})

    def test_counting_rdna4(self):
        for dump in (RX_9070_XT, "ryzen9-9950x3d"):
            with self.subTest(dump=dump):
                self._counts(dump)

    def test_counting_rdna3(self):
        for dump in ("7800x3d", "ryzen9-7950x", "core-ultra5-245k"):
            with self.subTest(dump=dump):
                self._counts(dump)

    def test_counting_rdna2(self):
        self._counts("ryzen9-3900x")

    def test_the_filler_the_mean_always(self):
        for dump in ("ryzen5-9600x", "ryzen7-5700x3d", "ryzen7-5700x", "i7-6700k",
                     "ryzen7-5700x-7900gre", "ryzen5-5600g-rx5500xt"):
            with self.subTest(dump=dump):
                self._does_not_count(dump, FILLER)

    def test_a_counter_at_0_the_mean_for_good(self):
        # Three windows of 30 s at work that disagree (0 W), then the mean.
        for dump in ("i5-8600k", "ryzen7-8700g"):
            with self.subTest(dump=dump):
                self._does_not_count(dump, 0)

    def test_polaris_one_reading_a_sample(self):
        """No 1.x table: hwmon's power is a message to the firmware each
        reading (on smu7, a 500 ms wait). One a sample, as before; nothing is
        read between, and what is there is ignored."""
        from silux.collector import Collector
        from silux.providers.drm import GpuState
        from tests.interval import fake_clock, next_snapshot

        hwmon = "sys/devices/pci0000:00/0000:00:03.1/0000:08:00.0/hwmon/hwmon2"
        with _herramienta().mounted(EQUIPOS / "ryzen7-5700x-rx580") as root, \
                fake_clock() as clock:
            power = root / hwmon / "power1_input"
            collector = Collector()
            try:
                shots = []
                for n, microwatts in enumerate((140_123_000, 90_456_000, 120_789_000)):
                    for between in (30, 30, 30):
                        power.write_text(f"{between * 1_000_000}\n")
                        collector.between_samples()
                    power.write_text(f"{microwatts}\n")
                    shots.append(collector.snapshot() if n == 0
                                 else next_snapshot(collector, clock))
                state = next(p for p in collector.providers if isinstance(p, GpuState))
                self.assertEqual(state._with_amd_power, [])
            finally:
                collector.close()
        gpu = lambda shot: next(g for g in shot.gpus if g.driver == "amdgpu")
        self.assertEqual([gpu(s).power_w for s in shots], [140.1, 90.5, 120.8])
        # Its sensor as read, to the milliwatt: it read 6.2 for 6.193.
        sensor = lambda shot: next(s.value for s in shot.sensors
                                   if s.chip == "amdgpu" and s.key.endswith("/power1"))
        self.assertEqual([sensor(s) for s in shots], [140.123, 90.456, 120.789])


class TestTheCheck(unittest.TestCase):

    def _verdict(self, plan, prepare=None):
        return _run(RX_9070_XT, [_first] + plan, prepare)

    def _apart(self, card, collector):
        card.between(collector, 300, 300, 331)
        card.write(427, counter_w=335.4 / 1000)

    def test_a_window_apart_is_not_the_last_word(self):
        powers = self._verdict([self._apart] * 30 + [_work()] * 30)
        self.assertEqual(powers[30 + 29], _mean_of(340))
        self.assertAlmostEqual(powers[-1], _counter_of(340), delta=0.1)

    def test_three_windows_apart_and_it_stops_checking(self):
        powers = self._verdict([self._apart] * 90 + [_work()] * 60)
        self.assertEqual(set(powers[91:]), {_mean_of(340)})

    def test_starting_at_rest_it_waits_for_work(self):
        powers = self._verdict([_rest] * 40 + [_work()] * 31)
        self.assertEqual(powers[40], 30.0, "at rest: the mean, nothing checked")
        self.assertEqual(powers[40 + 29], _mean_of(340), "29 s of work: still checking")
        self.assertAlmostEqual(powers[40 + 30], _counter_of(340), delta=0.1)

    def test_work_that_stops_halfway_goes_on_later(self):
        powers = self._verdict([_work()] * 20 + [_rest] * 20 + [_work()] * 10)
        # 20 + 9 s of work before the last sample; the rest in between, not.
        self.assertEqual(powers[-2], _mean_of(340))
        self.assertAlmostEqual(powers[-1], _counter_of(340), delta=0.1)

    def test_once_taken_it_does_not_go_back(self):
        def later_apart(card, collector):
            card.between(collector, 300, 300, 331)
            card.write(427, counter_w=200.0)
        powers = self._verdict([_work()] * 31 + [later_apart] * 40)
        self.assertEqual(set(powers[-40:]), {200.0})


class TestTheCounter(unittest.TestCase):

    def test_going_round_its_32_bits_counts_once(self):
        def near_the_end(card):
            card.energy = 2 ** 32 - 5_000
        powers = _run(RX_9070_XT, [_first] + [_work()] * 31, prepare=near_the_end)
        self.assertAlmostEqual(powers[-1], _counter_of(340), delta=0.1)

    def test_a_reset_card_is_dropped_not_megawatts(self):
        # Its counter from 0 in the middle of the check: 2³² more would
        # have been 67 MJ in a second.
        def reset(card, collector):
            card.between(collector, 300, 300, 331)
            card.write(427, energy=1_000)
        powers = _run(RX_9070_XT, [_first] + [_work()] * 15 + [reset] + [_work()] * 16)
        self.assertEqual(powers[16], round((300 + 300 + 331 + 427) / 4, 1))
        self.assertTrue(all(p < 2 * 340 for p in powers))
        # The reset sample doesn't count: the check needs one more second.
        self.assertEqual(powers[30], _mean_of(340))
        self.assertAlmostEqual(powers[31], _counter_of(340), delta=0.1)

    def test_a_machine_suspended_for_hours(self):
        """The kernel's clock counts the suspension and the firmware's
        counter starts again on resuming: from its last 29 % after 8 h, it
        read as one turn, 487.9 W for a sample. Over two intervals and a
        second apart, the sample is dropped."""
        def near_the_end(card):
            card.energy = 2 ** 32 - 900_000_000
        def resumed(card, collector):
            card.between(collector, 30, 30, 31)
            card.write(29, seconds=8 * 3600, energy=50_000)
        powers = _run(RX_9070_XT, [_first] + [_work()] * 31 + [resumed, _work()],
                      prepare=near_the_end)
        # Its one reading: with the counter taken nothing is read between,
        # and that one sample has no counter to show.
        self.assertEqual(powers[-2], 29.0, "the reading, not 487.9 W from the counter")
        self.assertAlmostEqual(powers[-1], _counter_of(340), delta=0.1)

    def test_asleep_and_woken(self):
        sleep = lambda c, _col: c.write(30, seconds=120.0, asleep=True)
        woken = lambda c, _col: c.write(427, counter_w=30)
        powers = _run(RX_9070_XT, [_first] + [_work()] * 31 + [sleep, woken, _work()])
        self.assertIsNone(powers[-3])
        # Its one reading, not the sleep's mean over the counter.
        self.assertEqual(powers[-2], 427.0)
        self.assertAlmostEqual(powers[-1], _counter_of(340), delta=0.1)


class TestWhatACardPublishes(unittest.TestCase):
    """Built on the RX 9070 XT's dump: no dump has them."""

    def test_only_power1_input(self):
        def input_only(card):
            (card.hwmon / "power1_average").unlink()
            card.file = "power1_input"
        powers = _run(RX_9070_XT, [_first] + [_work()] * 3, prepare=input_only)
        self.assertEqual(powers[1:], [_mean_of(340)] * 3)

    def test_no_power1_its_table_s_figure(self):
        # Without hwmon's figure, gpu_metrics' average_socket_power, one a
        # sample, until the counter agrees with it.
        def none(card):
            (card.hwmon / "power1_average").unlink()
            card.file = ""
        socket = lambda c, _col: c.write(335, counter_w=335 * COUNTER_OVER)
        powers = _run(RX_9070_XT, [_first] + [socket] * 31, prepare=none)
        self.assertEqual(powers[1], 335.0)
        self.assertAlmostEqual(powers[-1], 335 * COUNTER_OVER, delta=0.1)

    def test_tables_whose_counter_is_not_read(self):
        for version in ((1, 0), (1, 4)):
            with self.subTest(version=version):
                step = lambda c, col, v=version: (
                    c.between(col, 300, 300, 331), c.write(427, version=v))
                first = lambda c, _col, v=version: c.write(427, version=v)
                powers = _run(RX_9070_XT, [first] + [step] * 35)
                # Not a table it reads: one reading a sample, nothing between.
                self.assertEqual(set(powers[1:]), {427.0})


class TestSensorsSaysTheSame(unittest.TestCase):

    def test_the_tree_s_power_is_the_page_s(self):
        # The same figure; the page rounds it to a tenth.
        powers, tree = _run(RX_9070_XT, [_first] + [_work()] * 31, sensors=True)
        for power, values in zip(powers, tree):
            self.assertEqual(len(values), 1)
            # Half a tenth either way, and a hair for the microwatts' float.
            self.assertLessEqual(abs(values[0] - power), 0.05 + 1e-6)


class TestBesideOtherCards(unittest.TestCase):

    def test_beside_an_nvidia_or_an_intel_theirs_does_not_change(self):
        for dump in ("i7-6700k", "core-ultra5-245k"):
            with self.subTest(dump=dump):
                _plain, plain_others = _run(dump, [_first], others=True)
                _powers, others = _run(dump, [_first] + [_work()] * 31, others=True)
                self.assertEqual(others[0], plain_others[0])
                self.assertTrue(all(o == others[0] for o in others))

    def test_an_apu_keeps_no_figure(self):
        for dump in ("ryzen7-8700g", "ryzen5-5600g-rx5500xt"):
            with self.subTest(dump=dump):
                _powers, others = _run(dump, [_first] + [_work()] * 3, others=True)
                apus = [o for sample in others for o in sample if o[1]]
                self.assertTrue(apus)
                self.assertEqual({power for _name, _integrated, power in apus}, {None})


class TestEachCardItsVerdict(unittest.TestCase):
    """No dump has two dedicated Radeons: GpuState itself, with two cards."""

    def _sample(self, state, gpu, device, second, energy):
        from silux import gpumetrics
        from silux.providers.base import Draft

        table = gpumetrics.Metrics(energy_accumulator=energy % 2 ** 32,
                                   clock_counter_ns=(second + 1) * 10 ** 9)
        gpu = dict(gpu, power_w=300.0 + (second % 2) * 70, power_cap_w=340.0)
        state._amd_power(gpu, device, table, Draft())
        return gpu["power_w"]

    def test_two_cards_each_its_own(self):
        from silux.providers.drm import GpuState

        state = GpuState()
        cards = [({"pci_slot": "0000:03:00.0", "vendor_id": 0x1002, "device_id": 0x7550},
                  pathlib.Path("/nonexistent/card1"), 1.0),
                 ({"pci_slot": "0000:0c:00.0", "vendor_id": 0x1002, "device_id": 0x744C},
                  pathlib.Path("/nonexistent/card2"), 1000.0)]
        energy = [0, 0]
        shown = [[], []]
        for second in range(40):
            for n, (gpu, device, factor) in enumerate(cards):
                energy[n] += round(335 * UNIT * factor)
                shown[n].append(self._sample(state, gpu, device, second, energy[n]))
        self.assertEqual(shown[0][-1], 335.0)
        self.assertIn(shown[1][-1], (300.0, 370.0))

    def test_another_card_in_a_gone_card_s_place_checks_its_own(self):
        """An eGPU unplugged and another Radeon on its DRM node: the verdict
        went by the node, and the new card took the old one's «yes»."""
        from silux.providers.base import Draft
        from silux.providers.drm import GpuState

        state = GpuState()
        node = pathlib.Path("/nonexistent/card1")
        first = {"pci_slot": "0000:03:00.0", "vendor_id": 0x1002, "device_id": 0x7550}
        energy = 0
        for second in range(32):
            energy += 335 * UNIT
            self._sample(state, first, node, second, energy)
        self.assertEqual(self._sample(state, first, node, 32, energy + 335 * UNIT), 335.0)
        # Gone, then another card on the same node, its counter a thousand off.
        state._forget_gone(Draft())
        other = {"pci_slot": "0000:05:00.0", "vendor_id": 0x1002, "device_id": 0x7480}
        shown = []
        for second in range(33, 40):
            energy += 335 * UNIT * 1000
            shown.append(self._sample(state, other, node, second, energy))
        self.assertTrue(all(p in (300.0, 370.0) for p in shown))


class TestItsBar(unittest.TestCase):
    """Full at the limit and no further; its percentage, the real one; over
    it, the tooltip says why, on the name, the bar and the figure."""

    def _bar(self, watts):
        import dataclasses

        from tests import geometry, pantalla, qt
        from tests.test_equipos import shared_snapshot

        snapshot = shared_snapshot(EQUIPOS / RX_9070_XT)
        gpus = tuple(dataclasses.replace(g, power_w=watts) if g.driver == "amdgpu" else g
                     for g in snapshot.gpus)
        with pantalla.Ventana(dataclasses.replace(snapshot, gpus=gpus)) as window:
            window.select_section("Gráficos")
            geometry.settle(qt.app())
            levels = window.graphics_page._sections[0].now
            name, bar, figure, percent = levels._rows[_("gpu.now.power")]
            return (percent.text(), figure.text(),
                    {w.toolTip() for w in (name, bar, figure, percent)})

    def test_over_the_limit_full_and_said_why(self):
        # It said «126 %», and then «100 %» for 343 W of 340.
        percent, figure, tips = self._bar(343.0)
        self.assertEqual(percent, "101 %")
        self.assertIn("343", figure)
        self.assertEqual(tips, {_("gpu.tip.power.over")})

    def test_under_it_as_before(self):
        percent, _figure, tips = self._bar(170.0)
        self.assertEqual((percent, tips), ("50 %", {""}))


class TestWhereItComesFrom(unittest.TestCase):
    """«For experts» says where a dedicated Radeon's power comes from and how
    its energy counter checked, with the why in the tooltip; the terminal
    says it under the power, a single reading being no fault there."""

    @staticmethod
    def _radeon(shot):
        return next(g for g in shot.gpus if g.power_origin is not None)

    @staticmethod
    def _expert(shot):
        """Its page's rows: where from, its tooltip, and the counter's."""
        from silux.ui.pages.graphics import GpuSection
        from tests import pantalla

        with pantalla.Ventana(shot) as window:
            window.select_section("Gráficos")
            for section in window.stack.currentWidget().findChildren(GpuSection):
                rows = section.expert._values
                origin = rows[_("gpu.expert.powerfrom")]
                if origin.isHidden():
                    continue
                counter = rows[_("gpu.expert.counter")]
                # The cell's tooltip has its whole text first.
                tip = origin.toolTip().removeprefix(origin.full_text() + "\n\n")
                return (origin.full_text(), tip,
                        None if counter.isHidden() else counter.full_text())
        return None

    @staticmethod
    def _terminal(shot):
        from silux import cli

        return cli.dump(shot, cli.Style(enabled=False), ["graphics"])

    def test_a_counting_card_step_by_step(self):
        shots = _run(RX_9070_XT, [_first] + [_work()] * 31, snapshots=True)
        seen = [(g.power_origin, g.energy_counter) for g in map(self._radeon, shots)]
        self.assertEqual(seen[0], ("one", "checking"))
        self.assertEqual(set(seen[1:30]), {("mean", "checking")})
        self.assertEqual(seen[-1], ("counter", "agrees"))
        self.assertEqual(self._expert(shots[0]), (
            _("gpu.expert.powerfrom.one"), _("gpu.tip.powerfrom.one"),
            _("gpu.expert.counter.checking")))
        self.assertEqual(self._expert(shots[1]), (
            _("gpu.expert.powerfrom.mean"), _("gpu.tip.powerfrom.mean"),
            _("gpu.expert.counter.checking")))
        self.assertEqual(self._expert(shots[-1]), (
            _("gpu.expert.powerfrom.counter"), _("gpu.tip.powerfrom.counter"),
            _("gpu.expert.counter.agrees")))
        # The terminal: one reading said to be usual, the check left out
        # until it has a verdict, as in `--watch`.
        first, last = self._terminal(shots[0]), self._terminal(shots[-1])
        self.assertIn(_("cli.dump.power.one"), first)
        self.assertNotIn(_("gpu.expert.counter.checking"), first)
        self.assertIn(_("gpu.expert.powerfrom.counter") + " · " + _("cli.dump.power.counter")
                      .format(state=_("gpu.expert.counter.agrees")), last)

    def test_a_counter_that_never_agrees(self):
        # The RX 6600's counter, at 0 in its dump.
        shots = _run("i5-8600k", [_first] + [_work()] * 100, snapshots=True)
        last = self._radeon(shots[-1])
        self.assertEqual((last.power_origin, last.energy_counter), ("mean", "disagrees"))
        self.assertEqual(self._expert(shots[-1])[::2], (
            _("gpu.expert.powerfrom.mean"), _("gpu.expert.counter.disagrees")))

    def test_a_counter_left_empty(self):
        # The RX 9060 XT's, the filler in its dump.
        shots = _run("ryzen5-9600x", [_first] + [_work()] * 2, snapshots=True)
        self.assertEqual([(g.power_origin, g.energy_counter) for g in map(self._radeon, shots)],
                         [("one", "absent"), ("mean", "absent"), ("mean", "absent")])
        self.assertEqual(self._expert(shots[-1])[2], _("gpu.expert.counter.absent"))
        self.assertIn(_("cli.dump.power.counter").format(state=_("gpu.expert.counter.absent")),
                      self._terminal(shots[0]))

    def test_polaris_read_once_a_sample(self):
        from tests.test_equipos import shared_snapshot

        shot = shared_snapshot(EQUIPOS / "ryzen7-5700x-rx580")
        radeon = self._radeon(shot)
        self.assertEqual((radeon.power_origin, radeon.energy_counter), ("per_sample", None))
        # «Single reading», as the first sample says, and why in its tooltip;
        # nothing of a counter it has no table for.
        self.assertEqual(self._expert(shot), (
            _("gpu.expert.powerfrom.one"), _("gpu.tip.powerfrom.per_sample"), None))
        terminal = self._terminal(shot)
        self.assertIn(_("gpu.expert.powerfrom.one"), terminal)
        self.assertNotIn(_("cli.dump.power.one"), terminal)

    def test_other_cards_say_nothing(self):
        # An NVIDIA, an Intel, and APUs beside a Radeon.
        from tests.test_equipos import shared_snapshot

        for dump in ("i7-6700k", "core-ultra5-245k", "ryzen7-8700g", "ryzen5-5600g-rx5500xt"):
            with self.subTest(dump=dump):
                for gpu in shared_snapshot(EQUIPOS / dump).gpus:
                    if gpu.vendor != "AMD" or gpu.integrated:
                        self.assertEqual((gpu.power_origin, gpu.energy_counter), (None, None))


class TestTheTerminalWatches(unittest.TestCase):
    """`--watch` reads between samples, as the window does."""

    def test_it_reads_between(self):
        from unittest import mock

        from silux import cli
        from tests.interval import fake_clock

        collector = mock.Mock()
        collector.wants_between_samples.return_value = True
        with fake_clock() as clock:
            def wait(seconds):
                clock.advance(seconds)
                return True
            self.assertTrue(cli._wait_reading(collector, 1.0, wait))
        self.assertEqual(collector.between_samples.call_count, 3)

    def test_nothing_to_read_one_wait(self):
        from unittest import mock

        from silux import cli
        from tests.interval import fake_clock

        collector = mock.Mock()
        collector.wants_between_samples.return_value = False
        waits = []
        with fake_clock() as clock:
            def wait(seconds):
                waits.append(seconds)
                clock.advance(seconds)
                return True
            cli._wait_reading(collector, 1.0, wait)
        self.assertEqual((waits, collector.between_samples.call_count), ([1.0], 0))


if __name__ == "__main__":
    unittest.main()
