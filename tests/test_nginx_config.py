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
        self.assertIn("proxy_pass http://127.0.0.1:8081", directives)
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

    def test_the_service_listens_where_nginx_passes(self):
        source = (SERVER / "silux-informes.py").read_text()
        self.assertIn('os.environ.get("SILUX_INFORMES_PORT", "8081")', source)
        self.assertIn('os.environ.get("SILUX_INFORMES_ADDRESS", "127.0.0.1")', source)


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


if __name__ == "__main__":
    unittest.main()
