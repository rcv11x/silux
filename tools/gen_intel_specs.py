#!/usr/bin/env python3
"""Make `silux/db/intel_specs.json`, what Intel's ARK says of each of its
processors, from the pages saved by hand: so far, when it was launched.

    python3 tools/gen_intel_specs.py ~/Descargas/intel-ark           # what it would change
    python3 tools/gen_intel_specs.py --write ~/Descargas/intel-ark   # and change it

intel.com answers 403 to anything but a browser, and this doesn't try to get
round it. From a browser: a series' page in ARK, «Compare all», and the
comparison saved, its HTML alone or complete. It reads the table's cells,
each with its product's number, and never the page's scripts.

The table grows: a model of an earlier folder stays, so the pages can be
saved little by little and on more than one computer. A comparison lists every
product ticked so far, and shows two hundred: the ones it doesn't show have to
be in another page, or it says which are missing.

Each row is a model by its name in a processor's brand string
(`silux.db.intel_model_key`), with its page in ARK as its source. A name sold
twice with two dates (the i5-8305G, with one Radeon or another) has none: the
processor doesn't say which it is.
"""

from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys
from typing import NamedTuple, Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from silux.db import INTEL_SPECS, intel_model_key  # noqa: E402

FORMAT = 1
_CELL = re.compile(r'<td[^>]*\bdata-product-id="(\d+)"[^>]*\bdata-key="BornOnDate"[^>]*>(.*?)</td>',
                   re.S)
# Some saved comparisons link each product from intel.com's own root
# («/content/www/…»): the source is written in full either way.
_PRODUCT = re.compile(r'<a[^>]+href="((?:https://www\.intel\.com)?/[^"]*/products/sku/(\d+)/[^"]*)"'
                      r"[^>]*>(.*?)</a>", re.S)
_SITE = "https://www.intel.com"
_ADDRESS = re.compile(r"saved from url=\(\d+\)\S*?productIds=([\d,]+)")
_QUARTER = re.compile(r"Q([1-4])'(\d\d)")


class Product(NamedTuple):
    name: str
    source: str
    launched: Optional[str]


def _text(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def launch(text: str) -> Optional[str]:
    """«2020-Q2» from ARK's «Q2'20»; None where the page has none. Any other
    shape stops the tool."""
    if not text:
        return None
    if match := _QUARTER.fullmatch(text):
        century = "19" if match[2] >= "70" else "20"
        return f"{century}{match[2]}-Q{match[1]}"
    raise ValueError(f"a launch date it doesn't understand: {text!r}")


def read_page(page: str) -> tuple[dict[str, Product], set[str]]:
    """The products of a saved comparison by their number in ARK, and the
    numbers its address asks for."""
    links = {number: (_text(name), source if source.startswith(_SITE) else _SITE + source)
             for source, number, name in _PRODUCT.findall(page) if _text(name)}
    products = {number: Product(*links[number], launch(_text(cell)))
                for number, cell in _CELL.findall(page) if number in links}
    asked = _ADDRESS.search(page)
    return products, set(asked[1].split(",")) if asked else set()


def rows(products: dict[str, Product]) -> dict[str, dict]:
    """A row a model, without a date where its name has more than one."""
    found: dict[str, dict] = {}
    for _number, product in sorted(products.items(), key=lambda item: int(item[0])):
        key = intel_model_key(product.name)
        row = {"model": key, "launched": product.launched, "source": product.source}
        if key in found and found[key]["launched"] != product.launched:
            row = {**found[key], "launched": None}
        elif key in found:
            row = found[key]
        found[key] = row
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=pathlib.Path, help="where the pages were saved")
    parser.add_argument("--write", action="store_true", help="change the table")
    args = parser.parse_args()
    products: dict[str, Product] = {}
    asked: set[str] = set()
    for path in sorted(args.folder.glob("*.htm*")):
        found, ids = read_page(path.read_text(encoding="utf-8", errors="replace"))
        print(f"{len(found):4} products  {path.name}" if found
              else f"   — not a comparison, skipped: {path.name}")
        products.update(found)
        asked |= ids
    if missing := asked - set(products):
        print(f"asked for and on no page: {', '.join(sorted(missing, key=int))}", file=sys.stderr)
        return 1
    try:
        table = {row["model"]: row for row in
                 json.loads(INTEL_SPECS.read_text(encoding="utf-8"))["models"]}
    except FileNotFoundError:
        table = {}
    new = rows(products)
    changed = [key for key, row in new.items() if key in table and table[key] != row]
    print(f"{len(products)} products, {len(new)} models: {len(set(new) - set(table))} new, "
          f"{len(changed)} changed{': ' + ', '.join(changed[:8]) if changed else ''}")
    table.update(new)
    if args.write:
        lines = ",\n".join(json.dumps(table[key], ensure_ascii=False) for key in sorted(table))
        INTEL_SPECS.write_text(f'{{"format": {FORMAT}, "models": [\n{lines}\n]}}\n',
                               encoding="utf-8")
        print(f"{len(table)} models in {INTEL_SPECS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
