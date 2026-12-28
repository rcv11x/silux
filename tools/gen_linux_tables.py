#!/usr/bin/env python3
"""Writes the three tables Silux takes from the kernel's source for machines
that have no CPUID or no DMI: `silux/db/arm_cores.json`,
`silux/db/device_tree.json` and `silux/db/network_cards.json`.

    git clone --depth 1 --branch v7.4 https://github.com/torvalds/linux.git
    uv run --with pyyaml python3 tools/gen_linux_tables.py linux

Only facts are taken, none of the kernel's text or code:

- From `arch/arm64/include/asm/cputype.h`, each ARM core's number (MIDR's
  implementer and part) and its name. `cpu_ids.json` has most of them, from
  libcpuid, with their codename and node: this is for the ones it lacks.
- From `Documentation/devicetree/bindings/vendor-prefixes.yaml`, who each
  maker's prefix is («raspberrypi», Raspberry Pi Foundation).
- From the schemas of each board's root node (`bindings/arm` and
  `bindings/riscv`), which `compatible` entries are a SoC: the last one of
  each list, after the board and the modules it carries, and before it the
  chip's own where the last is its family's («amlogic,s905x» before
  «amlogic,meson-gxl»).
- From `include/linux/mmc/sdio_ids.h` and `drivers/net/usb/lan78xx.c`, what
  the network cards of a board are called, by their two numbers: systemd's
  list and usb.ids lack some.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

DB = pathlib.Path(__file__).resolve().parent.parent / "silux" / "db"
CPUTYPE = "arch/arm64/include/asm/cputype.h"
BINDINGS = "Documentation/devicetree/bindings"
SDIO = "include/linux/mmc/sdio_ids.h"
LAN78XX = "drivers/net/usb/lan78xx.c"

# Every Apple's list ends in this one, after its SoC («apple,t8103»).
GENERIC = {"apple,arm-platform"}
# Arm's own and Marvell's «rd» are evaluation boards and reference designs,
# not SoCs.
NOT_SOCS = ("arm,", "marvell,rd")
# A chip's name between a board's and its family's: letters and a number, in
# one word, with a series before the number or not («x1p64100», «sama5d27»).
# The same makers' modules, boards and codenames in that place («p3701-0000»,
# «qcs8550-aim300», «cardhu») aren't written so.
CHIP = re.compile(r"[a-z]{1,6}(?:\d[a-z])?\d{2,}[a-z0-9]*")
# Not a maker's prefix but Linux's own («linux,dummy-virt», QEMU's machine).
NOT_VENDORS = {"linux"}
# Models that simulate a processor, not cores somebody has.
SIMULATORS = {"AEM_V8", "FOUNDATION"}
# How the makers write what the kernel has in capitals.
WORDS = {"ECORE": "E-core", "PCORE": "P-core", "MCORE": "M-core"}


def core_name(maker: str, name: str) -> str:
    """«C1_ULTRA» as «C1-Ultra», «M3_SAWTOOTH_PRO» as «M3 Sawtooth Pro»."""
    words = [WORDS.get(word) or (word if any(c.isdigit() for c in word) else word.capitalize())
             for word in name.split("_")]
    return ("-" if maker == "ARM" else " ").join(words)


def cores(source: str) -> dict[str, dict[str, str]]:
    """The parts `cpu_ids.json` lacks, by implementer, their numbers in
    decimal as it has them. Of two names for one number, the first."""
    known = json.loads((DB / "cpu_ids.json").read_text(encoding="utf-8"))["arm"]
    makers = {name: str(int(number, 16)) for name, number in
              re.findall(r"#define ARM_CPU_IMP_(\w+)\s+(0x[0-9A-Fa-f]+)", source)}
    found: dict[str, dict[str, str]] = {}
    for maker, name, number in re.findall(
            r"#define (\w+?)_CPU_PART_(\w+)\s+(0x[0-9A-Fa-f]+)", source):
        implementer, part = makers[maker], str(int(number, 16))
        if name not in SIMULATORS and part not in known.get(implementer, {}).get("parts", {}):
            found.setdefault(implementer, {}).setdefault(part, core_name(maker, name))
    return found


def vendors(source: str) -> dict[str, str]:
    import yaml

    patterns = yaml.safe_load(source)["patternProperties"]
    return {match.group(1): " ".join(entry["description"].split())
            for pattern, entry in patterns.items()
            if (match := re.fullmatch(r"\^([\w-]+),\.\*", pattern)) and "description" in entry
            and match.group(1) not in NOT_VENDORS}


def _lists(node):
    """Every list of a schema that gives its entries one by one."""
    if isinstance(node, dict):
        items = node.get("items")
        if isinstance(items, list) and all(isinstance(item, dict) for item in items):
            yield [[item["const"]] if "const" in item else item.get("enum", []) for item in items]
        for value in node.values():
            yield from _lists(value)
    elif isinstance(node, list):
        for value in node:
            yield from _lists(value)


def socs(schemas) -> list[str]:
    import yaml

    found = set()
    for text in schemas:
        properties = yaml.safe_load(text).get("properties", {})
        if (properties.get("$nodename") or {}).get("const") != "/":
            continue                                    # a device's, not a board's
        for entries in _lists(properties.get("compatible")):
            if len(entries) > 1 and set(entries[-1]) & GENERIC:
                entries = entries[:-1]
            if len(entries) > 1:
                found.update(entries[-1])
                makers = {entry.partition(",")[0] for entry in entries[-1]}
                found.update(entry for middle in entries[1:-1] for entry in middle
                             if entry.partition(",")[0] in makers
                             and CHIP.fullmatch(entry.partition(",")[2]))
    return sorted(entry for entry in found - GENERIC if not entry.startswith(NOT_SOCS))


# The makers of SDIO Wi-Fi cards as sdio_ids.h spells them, each with how its
# chips are called: what goes before the number the header gives, where the
# name lacks it. «BCM43455» and «CYW43439» are the kernel's own names for them
# (bindings/net/wireless/brcm,bcm4329-fmac.yaml).
SDIO_MAKERS = {
    "ATHEROS": ("Atheros", ""), "BROADCOM": ("Broadcom", "BCM"),
    "CYPRESS": ("Cypress", "CYW"), "MARVELL": ("Marvell", "88W"),
    "MEDIATEK": ("MediaTek", ""), "MICROCHIP_WILC": ("Microchip", ""),
    "MORSEMICRO": ("Morse Micro", ""), "NXP": ("NXP", ""), "REALTEK": ("Realtek", ""),
    "RSI": ("Redpine Signals", "RS"), "STE": ("ST-Ericsson", ""),
    "TI": ("Texas Instruments", ""), "TI_WL1251": ("Texas Instruments", ""),
}
# Not a Wi-Fi card, or one of its other functions.
NOT_WIFI = re.compile(r"(?:_BT|_BT_AMP|_F0|_BASE|_WII|_LIBERTAS)$|WIMAX|GPS|TOP")


def sdio_cards(source: str) -> dict[str, list[str]]:
    """Each SDIO Wi-Fi card's two numbers, «02d0:a9bf», and who makes it and
    what it is called. A name with two chips keeps both."""
    found, maker, vendor = {}, "", ""
    # The header lists each maker's cards under its number.
    for kind, name, number in re.findall(
            r"#define SDIO_(VENDOR|DEVICE)_ID_(\w+)\s+0x([0-9A-Fa-f]+)", source):
        if kind == "VENDOR":
            maker, vendor = name, number.lower()
            continue
        if maker not in SDIO_MAKERS or NOT_WIFI.search(name):
            continue
        chip = re.sub(r"^(?:BROADCOM|ATHEROS|MARVELL|MEDIATEK|MICROCHIP|MORSEMICRO|NXP|REALTEK"
                      r"|RSI|STE|TI)_|_WLAN$|_\dANT$|_[01]\d$", "", name)
        # Cypress bought Broadcom's Wi-Fi: most keep Broadcom's number.
        brand, prefix = SDIO_MAKERS["CYPRESS" if chip.startswith("CYPRESS_") else maker]
        chip = chip.removeprefix("CYPRESS_").replace("RTW", "RTL")
        found[f"{vendor}:{number.lower()}"] = [
            brand, "/".join((prefix if part[0].isdigit() else "") + part
                            for part in chip.split("_"))]
    return dict(sorted(found.items()))


def usb_cards(source: str) -> dict[str, str]:
    """What lan78xx.c calls the chips it drives, by their two numbers."""
    vendor = re.search(r"#define LAN78XX_USB_VENDOR_ID\s+\(0x([0-9A-Fa-f]+)\)", source)[1]
    return {f"{vendor.lower()}:{number.lower()}": name for name, number in re.findall(
        r"#define (LAN\w+?)_USB_PRODUCT_ID\s+\(0x([0-9A-Fa-f]+)\)", source)}


def write(name: str, data: dict) -> None:
    (DB / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("linux", type=pathlib.Path, help="a clone of Linux, at a release's tag")
    linux = parser.parse_args(argv).linux
    tag = subprocess.run(["git", "-C", str(linux), "describe", "--tags", "--exact-match"],
                         check=True, capture_output=True, text=True).stdout.strip()
    bindings = linux / BINDINGS
    write("arm_cores.json", {"linux": tag, "source": CPUTYPE,
                             "cores": cores((linux / CPUTYPE).read_text(encoding="utf-8"))})
    schemas = [path.read_text(encoding="utf-8") for folder in ("arm", "riscv")
               for path in sorted((bindings / folder).rglob("*.yaml"))]
    write("device_tree.json", {
        "linux": tag, "source": BINDINGS, "socs": socs(schemas),
        "vendors": vendors((bindings / "vendor-prefixes.yaml").read_text(encoding="utf-8"))})
    write("network_cards.json", {
        "linux": tag, "source": f"{SDIO}, {LAN78XX}",
        "sdio": sdio_cards((linux / SDIO).read_text(encoding="utf-8")),
        "usb": usb_cards((linux / LAN78XX).read_text(encoding="utf-8"))})
    return 0


if __name__ == "__main__":
    sys.exit(main())
