# The reports' server

What receives the reports Silux sends with «Enviar»: a service in Python's
standard library (`silux-informes.py`), its systemd unit, and Nginx in
front. What it keeps and what it never writes is in
[SECURITY.md](../SECURITY.md); the tests are `tests/test_report_server.py`
(the service, with every kind of report Silux makes) and
`tests/test_nginx_config.py` (Nginx against the service).

| File | What it is |
|---|---|
| `silux-informes.py` | The service. Listens on the socket systemd passes it and takes only `POST /v1/informes`. |
| `silux-informes.socket` | That socket, `/run/silux-informes.sock`: only root and the nginx group (`www-data`) can open it. |
| `silux-informes.service` | Its unit: a user made at start that can write only its state folder. |
| `nginx-silux-informes.conf` | The site: HTTPS, the cap per address, no logs, the address to the service only in `X-Real-IP`. |
| `nginx-default.conf` | What arrives without the site's name, or before saying it: closed, and not logged. |

## Deploying it

On a Debian with Nginx and certbot. The webhook of the private Discord
channel goes only in `/etc/silux-informes/env`, which only root reads.

```bash
# The service
sudo install -D -m 0644 silux-informes.py /usr/local/lib/silux-informes/silux-informes.py
sudo install -m 0644 silux-informes.service silux-informes.socket /etc/systemd/system/
sudo install -d -m 0700 /etc/silux-informes
sudo install -m 0600 /dev/null /etc/silux-informes/env
# One line, DISCORD_WEBHOOK=…, typed in the editor: on the command line it
# would stay in sudo's log and the shell's history.
sudoedit /etc/silux-informes/env
sudo systemctl daemon-reload
sudo systemctl enable --now silux-informes.socket silux-informes

# The certificate first: the site names its files
sudo certbot certonly --nginx -d informes.universolinux.org

# The two sites; Debian's own default would take the default_server
sudo install -m 0644 nginx-silux-informes.conf /etc/nginx/sites-available/informes.universolinux.org
sudo install -m 0644 nginx-default.conf /etc/nginx/sites-available/00-default
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -sf ../sites-available/informes.universolinux.org /etc/nginx/sites-enabled/
sudo ln -sf ../sites-available/00-default /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot renew --dry-run
```

`certonly` leaves the site's file as it is, and so does renewing. The zone
of the cap per address (`limit_req_zone`) is declared in the site's file:
it can't be declared a second time anywhere else in `/etc/nginx`.

**From a service on 127.0.0.1:8081** (before the socket): install the new
`silux-informes.py`, both units and the site's file as above, then
`sudo systemctl daemon-reload` and `sudo systemctl enable silux-informes.socket`.
The socket starts only with the service stopped (with it running, systemd
refuses: «Socket service silux-informes.service already active»), so, one
after the other: `sudo systemctl stop silux-informes`,
`sudo systemctl start silux-informes.socket`, `sudo systemctl start silux-informes`
and `sudo nginx -t && sudo systemctl reload nginx`.
`ss -ltn | grep 8081` must then print nothing, and
`ls -l /run/silux-informes.sock` must say `srw-rw---- root www-data`.

To check it from another machine: `curl -i https://informes.universolinux.org/`
answers 404, and `curl -i -X POST --data 'not a report' https://informes.universolinux.org/v1/informes`
answers 400.
