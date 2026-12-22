# Security

## Reporting a vulnerability

Please report it privately, not in a public issue: use **Report a
vulnerability** in the repository's
[Security tab](https://github.com/rcv11x/silux/security). Say what it
affects, how to reproduce it and which version (`silux --version` gives the
version and the commit). You will get an answer within a week.

A report that still identifies someone (a machine's name, an address, a
serial number) is a vulnerability too.

## Supported versions

The latest release. Silux is a rolling release: each version is named after
the day it comes out (`2026.12.8`), and only the newest is supported.

## What leaves the machine

Silux goes on the network for two things only, and nothing else is sent
anywhere.

1. **The updater.** On opening, it asks GitHub for the latest version,
   sending nothing but its own version; Settings turns that off. It
   downloads only when the user presses "Update", and verifies the AppImage
   against the release's checksums before putting it in place.
2. **A report, only when the user presses "Send".** The user sees the whole
   report first, and the raw annex with "Show appendix". From a terminal,
   `--send` writes the anonymous report to a file only the user can read
   (`~/.cache/silux/send/`), says where it is, and sends it only if they
   answer "y" at that terminal and the file hasn't changed since; without a
   terminal it sends nothing, and there is no option to skip the question.
   Once sent, that copy is deleted; if it isn't sent, it stays there and
   Silux says so.
   `--send FILE` sends a report saved before, only if it is a whole,
   anonymous Silux report with nothing in it that identifies the machine;
   otherwise nothing of it is shown or sent. As root it works the same,
   from a folder of root's. Either way it goes over HTTPS to my server, the service in
   [`server/`](server/), which:
   - keeps it for 90 days, then deletes it;
   - posts it, with a notice, to my private Discord channel;
   - writes nothing about who sent it: the client's address is used only to
     count the per-person cap (5 an hour, 20 a day; IPv6 by its /64), as an
     HMAC with a key kept in memory and changed every day;
   - accepts only Silux reports, up to 1 MiB, at most 200 a day in all, and
     answers with a short number the user can quote.

   I keep anonymous copies of the reports I review, in my private notes
   and in that channel, to turn them into test cases. Those copies are not
   deleted after 90 days.

## Reports and privacy

The report (`--report`, or "Send my report…" in Settings) and its annex, the
raw data that lets the tests reproduce a machine, cover the machine's name,
the user's name, addresses, serial numbers and mount points. Before anything
is published, `tools/comprobar_privacidad.py` checks it, and the tests send
every kind of report Silux makes through the server
(`tests/test_report_server.py`).

## The failure log

What breaks in Silux is written to `silux.log`, in `~/.local/share/silux`,
readable only by the user. It is for the user to look at: nothing sends it,
and neither the report nor its annex carries it.

- It has the version, the distribution, the kernel, the desktop, and the
  versions of Python and Qt; then each warning and error, with its
  traceback.
- The machine's name, the user's name, home folders, mount points, MAC and
  IP addresses, UUIDs, email addresses and serial numbers are covered before
  a line is written (`Cover` in `silux/privacidad.py`,
  `tests/test_log_privacy.py`). If that can't be done, the text isn't written.
  The names of folders and files inside the home folder stay
  (`~/Downloads/…`), and a real name is only known whole, as the system has
  it: the user is told to look at the log before sharing it.
- When native code crashes, Python writes the traceback on the spot, to a
  file of its own next to the log (`crash-….txt`, also readable only by the
  user), and there it can't be cleaned: it can name the home folder. The next
  time the window opens, it is cleaned, added to the log and deleted.
- At most two files of 512 KiB, `silux.log` and `silux.log.1`.
- As root it isn't written: Silux says in the terminal what fails.

"About Silux" → "Open the log" opens it. Deleting it breaks nothing.

## What runs with privileges

Silux reads most data as the user. What only the administrator can read
(memory modules, disk health, core voltage, some power and usage counters)
goes through a small helper started with `pkexec`:

- It understands eight requests and nothing else: no paths, no commands, no
  arguments on its command line.
- It only reads: devices are opened read-only, the disk commands are the
  fixed diagnostic ones, and the performance counters count without
  sampling. The one exception is asked for with a button: loading one of
  four sensor modules (`drivetemp`, `spd5118`, `ee1004`, `at24`) or `msr`
  (which only lets root open the processor's registers) with `modprobe`,
  until the next boot. It writes no file.
- It talks only to the process that started it, through a pipe.
- It can run once (the password is asked every time) or be installed in
  `/usr/local/libexec/silux/`, owned by root, with its own polkit action.

How it works and why: [docs/privilegios.md](docs/privilegios.md) (in
Spanish).

## Running Silux as root

On a server there is often no one but root (the console of a Proxmox, say).
Silux runs as root too, under these rules:

- Only in the terminal. The window refuses, and says to open it as the
  user: in X11 any program of the session can click a window, and as root
  that window could load modules or write a test file.
- Start it with root's own environment (`sudo` without `-E`, or `su -`),
  from a file only root can write (the AppImage owned by root in
  `/usr/local/bin`, say, not the copy in your Downloads folder). Whatever
  runs as your user can change a file of yours, and root would then run
  it: no cleaning of the environment helps with that.
- Past that, Silux keeps only an environment it chose. What comes with
  `sudo -E`, `su` without a dash or `doas` with keepenv is dropped: the
  AppImage's launcher starts again, before Python, with the terminal's and
  the language's variables (only without a path in them, as `sudo` keeps
  them), a fixed `PATH` and root's own `HOME`, and Silux does the same for
  everything it starts. What acts before the launcher can't be undone by
  it: the AppImage's runtime reads `TARGET_APPIMAGE` and
  `APPIMAGE_EXTRACT_AND_RUN`, and from pip or the source Python itself
  starts with what it was given. `SILUX_SYSROOT` is refused.
- What the helper reads, it reads in Silux's own process, with the helper's
  own functions and the same closed lists and limits. The disks' diagnosis
  only with `--report` or `--send`: in the plain view or `--watch` it
  would be read again and again and wake a sleeping disk, and the view
  says where it is. Nothing loads a kernel module, and inside a container
  no disk is asked for its diagnosis, and a note says why: a privileged
  container's disks are the host's.
- `--report FILE` as root is written as the person who became root, with
  their permissions: a link in the way can't take it anywhere they can't
  write, and the file is theirs. Logged in as root, with nobody behind,
  only into a plain file with no other name (not a link, a hard link, a
  device or a FIFO).
- The report covers the person behind root (who logged in and became root),
  not root itself.
- Never use `--appimage-extract-and-run` as root: it extracts to a folder in
  `/tmp` that another user could have prepared. Extract it once in root's
  own folder (`--appimage-extract`) and run `squashfs-root/AppRun --cli`.

Everything Silux parses as root (the SMBIOS table, the monitors' EDID, the
disks' SMART pages) is parsed in Python; the graphics drivers it asks are C,
and run as root then. Prefer running it as your user when you can.
