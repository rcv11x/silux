"""Nginx in front of the reports' service (`server/nginx-*.conf`).

What README.md and SECURITY.md promise about a report's sender (the address
is written nowhere and reaches the service only to count its cap) rests on
the Nginx configuration as much as on the service. Each promise here is
checked against the service's own numbers and against where «Enviar»
sends.
"""

import importlib.util
import pathlib
import re
import unittest
import urllib.parse

from silux import report_upload

ROOT = pathlib.Path(__file__).resolve().parent.parent
SERVER = ROOT / "server"
spec = importlib.util.spec_from_file_location("silux_informes", SERVER / "silux-informes.py")
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


def _socket_unit() -> dict[str, str]:
    """The [Socket] section of the service's socket unit, as name → value."""
    section, values = None, {}
    for line in (SERVER / "silux-informes.socket").read_text().splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif section == "Socket" and line and not line.startswith("#"):
            name, _, value = line.partition("=")
            values[name] = value
    return values


def _blocks(text: str, keyword: str) -> list[str]:
    """The body of each `keyword {…}` block in `text`, nested blocks and
    all."""
    text = re.sub(r"#[^\n]*", "", text)
    found = []
    for match in re.finditer(rf"(?<![\w-]){re.escape(keyword)}\s*{{", text):
        depth, start = 1, match.end()
        for end in range(start, len(text)):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            if depth == 0:
                found.append(text[start:end])
                break
    return found


def _directives(block: str) -> list[str]:
    """`block`'s own directives, one line each, without what its nested
    blocks hold."""
    flat, depth = [], 0
    for char in block:
        depth += {"{": 1, "}": -1}.get(char, 0)
        if depth == 0:
            # A nested block ends its directive as «;» would.
            flat.append(";" if char == "}" else char)
    return [" ".join(d.split()) for d in "".join(flat).split(";") if d.strip()]


class TestTheReportsSite(unittest.TestCase):

    def setUp(self):
        self.text = (SERVER / "nginx-silux-informes.conf").read_text()
        self.servers = _blocks(self.text, "server")
        self.url = urllib.parse.urlsplit(report_upload.URL)

    def test_no_server_block_writes_who_connects(self):
        self.assertEqual(len(self.servers), 2)
        for server in self.servers:
            with self.subTest(server=_directives(server)[:2]):
                self.assertIn("access_log off", _directives(server))
                self.assertIn("error_log /dev/null", _directives(server))

    def test_it_is_where_enviar_sends(self):
        https = [s for s in self.servers if "listen 443 ssl" in _directives(s)]
        self.assertEqual(len(https), 1)
        self.assertIn(f"server_name {self.url.hostname}", _directives(https[0]))
        self.assertEqual(self.url.path, service.PATH)
        self.assertIn(f"location = {service.PATH} {{", " ".join(https[0].split()))

    def test_the_address_goes_to_the_service_only_for_its_cap(self):
        location = _blocks(self.text, f"location = {service.PATH}")
        self.assertEqual(len(location), 1)
        directives = _directives(location[0])
        self.assertIn(f"proxy_pass http://unix:{_socket_unit()['ListenStream']}", directives)
        self.assertIn("proxy_set_header X-Real-IP $remote_addr", directives)
        self.assertIn('proxy_set_header X-Forwarded-For ""', directives)
        self.assertEqual(" ".join(_blocks(location[0], "limit_except POST")[0].split()),
                         "deny all;")

    def test_its_limits_are_the_services(self):
        directives = _directives(_blocks(self.text, f"location = {service.PATH}")[0])
        size = [d for d in directives if d.startswith("client_max_body_size ")]
        self.assertEqual(size, ["client_max_body_size 1m"])
        self.assertEqual(service.MAX_BODY, 1024 * 1024)
        self.assertTrue(any(d.startswith("limit_req zone=informes ") for d in directives))
        self.assertIn("limit_req_status 429", directives)

    def test_slow_clients_and_many_connections_are_cut(self):
        https = next(s for s in self.servers if "listen 443 ssl" in _directives(s))
        for directive in ("client_header_timeout 10s", "client_body_timeout 10s",
                          "send_timeout 10s", "keepalive_timeout 10s"):
            self.assertIn(directive, _directives(https))
        directives = _directives(_blocks(self.text, f"location = {service.PATH}")[0])
        self.assertIn("limit_conn informes_cada 4", directives)
        self.assertIn("limit_conn informes_todas 64", directives)
        self.assertIn("limit_conn_status 429", directives)
        zones = [d for d in _directives(re.sub(r"#[^\n]*", "", self.text))
                 if d.startswith("limit_conn_zone ")]
        self.assertEqual(zones, ["limit_conn_zone $binary_remote_addr zone=informes_cada:1m",
                                 "limit_conn_zone $server_name zone=informes_todas:1m"])

    def test_only_nginx_can_connect_to_the_service(self):
        # S16: no port on 127.0.0.1, which any local process could reach,
        # but a Unix socket systemd makes for the nginx group alone, and
        # hands the service already open.
        unit = _socket_unit()
        self.assertTrue(unit["ListenStream"].startswith("/run/"))
        self.assertEqual(unit["SocketMode"], "0660")
        # Debian's nginx runs its workers as www-data.
        self.assertEqual(unit["SocketGroup"], "www-data")
        service_unit = (SERVER / "silux-informes.service").read_text()
        self.assertIn("Requires=silux-informes.socket", service_unit)
        self.assertIn("After=silux-informes.socket", service_unit)


class TestTheUnit(unittest.TestCase):
    """The service's unit: it comes back however often a flood brings it
    down, and memory is held back before it is killed."""

    def setUp(self):
        self.sections: dict[str, list[str]] = {}
        current = None
        for line in (SERVER / "silux-informes.service").read_text().splitlines():
            line = line.strip()
            if line.startswith("[") and line.endswith("]"):
                current = self.sections.setdefault(line[1:-1], [])
            elif line and not line.startswith("#") and current is not None:
                current.append(line)

    def test_it_comes_back(self):
        self.assertIn("StartLimitIntervalSec=0", self.sections["Unit"])
        self.assertIn("Restart=on-failure", self.sections["Service"])
        self.assertIn("RestartSec=2", self.sections["Service"])

    def test_memory_is_held_back_before_it_is_killed(self):
        limits = dict(line.split("=", 1) for line in self.sections["Service"]
                      if line.startswith(("MemoryHigh=", "MemoryMax=")))
        self.assertEqual(limits, {"MemoryHigh": "192M", "MemoryMax": "256M"})


class TestWhatArrivesWithoutTheName(unittest.TestCase):
    """Before a client names the site, what fails is logged by the default
    site, with the address: that one writes nothing either."""

    def test_the_default_site_closes_and_writes_nothing(self):
        servers = _blocks((SERVER / "nginx-default.conf").read_text(), "server")
        self.assertEqual(len(servers), 1)
        directives = _directives(servers[0])
        for listen in ("listen 80 default_server", "listen [::]:80 default_server",
                       "listen 443 ssl default_server", "listen [::]:443 ssl default_server",
                       "ssl_reject_handshake on", "access_log off", "error_log /dev/null",
                       "return 444"):
            with self.subTest(directive=listen):
                self.assertIn(listen, directives)


class TestWhatSecurityMdPromises(unittest.TestCase):
    """SECURITY.md gives the service's figures to whoever sends a report:
    each is the service's own, so neither can change alone."""

    def test_its_figures_are_the_services(self):
        text = " ".join((ROOT / "SECURITY.md").read_text().split())
        for promise in (
                f"for {service.KEEP_DAYS} days, then deletes it",
                f"({service.PER_HOUR} an hour, {service.PER_DAY} a day; IPv6 by its /64)",
                f"up to {service.MAX_REPORT // 1024 ** 2} MiB",
                f"at most {service.ALL_PER_DAY} a day in all"):
            with self.subTest(promise=promise):
                self.assertIn(promise, text)


if __name__ == "__main__":
    unittest.main()
