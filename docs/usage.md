**English** · [Español](uso.md)

# Usage

How to open Silux, what it does in the terminal, how to send a report when
something goes wrong, and which data need administrator rights. Which AppImage to
pick is in [compatibility](compatibility.md).

## Opening it

```
chmod +x silux-x86_64.AppImage
./silux-x86_64.AppImage
```

It works with [Linux 5.15](kernel.md) or later. On a Raspberry Pi or another
64-bit ARM machine the file is `silux-aarch64.AppImage`, still experimental, and
everything below is the same with its name.

On KDE, the file shows Silux's logo when libappimage is installed (on Arch and
derivatives, `sudo pacman -S libappimage`).

## What needs administrator rights

Some data, such as the memory modules, disk health or voltages, can only be
read by the administrator. Silux asks for it when you click a padlock and
explains first what it is going to read. Reading changes nothing. What does
change the system (loading a kernel module, leaving the permissions installed)
is said before it is done.

## From source

With [uv](https://docs.astral.sh/uv/), which brings Python 3.10 or later and
PySide6:

```
git clone https://github.com/rcv11x/silux.git && cd silux
uv run --extra gui python -m silux.ui.app
```

## In the terminal

```
./silux-x86_64.AppImage --cli                 # all the hardware, on screen
./silux-x86_64.AppImage -s -w                 # the sensors, every second
./silux-x86_64.AppImage -j                    # everything as JSON
./silux-x86_64.AppImage --cpu-test --duration 300
                                              # the processor test, the Standard one
./silux-x86_64.AppImage --help                # every option, the window's too
```

From source, the same with `uv run python -m silux.cli`.

On a terminal, `--cpu-test` shows how the test is going and, when it ends, its
score, how it was measured, whether it goes in the comparison and your earlier
tests. Ctrl+C cancels it and leaves the terminal as it was.

With `--json`, or when the output goes to a file or another program, the result
is JSON. At the end are its score (`score`) and whether it goes in the
comparison (`comparable`) or why not (`not_comparable_why`). While it runs, it
says how it is going on the standard error, so `--cpu-test > test.json` saves
only the result.

### Completing the options with Tab

`--completion` prints the completion script for bash, zsh or fish. Save it
once, where your shell looks for it, and open another terminal:

```
# bash (needs the bash-completion package)
mkdir -p ~/.local/share/bash-completion/completions
./silux-x86_64.AppImage --completion bash \
    > ~/.local/share/bash-completion/completions/silux-x86_64.AppImage

# fish
mkdir -p ~/.config/fish/completions
./silux-x86_64.AppImage --completion fish \
    > ~/.config/fish/completions/silux-x86_64.AppImage.fish

# zsh
mkdir -p ~/.local/share/zsh/site-functions
./silux-x86_64.AppImage --completion zsh \
    > ~/.local/share/zsh/site-functions/_silux
```

zsh also needs this line in `~/.zshrc`, before the `compinit` one (with Oh My
Zsh, before the one that loads it):

```
fpath=(~/.local/share/zsh/site-functions $fpath)
```

It also completes the pages of `--page` and the sections of `--only`, one after
another separated by commas. If you rename the AppImage, do it again with the
new name: completion goes by the file's name.

## On a server

On a computer without a desktop, Silux is used from the terminal. On a minimal
system, as many servers are, three things can be missing:

- **FUSE**, which the AppImage uses to open itself. Without it, it doesn't
  start and says "No suitable fusermount binary found". Install it (`sudo apt
  install fuse3` on Debian and Ubuntu), or have the AppImage extract itself
  before starting by putting `--appimage-extract-and-run` before the other
  options:

  ```
  ./silux-x86_64.AppImage --appimage-extract-and-run --cli
  ```

- **The graphics libraries**, only for the full report. `--cli`, `-j` and the
  sensors work without them, but `--report` and `--send` write the short
  report and say so ("The system's graphics libraries are missing"). For the
  full one, on Debian and Ubuntu:

  ```
  sudo apt install libgl1 libegl1 libfreetype6 libfontconfig1 libdbus-1-3
  ```

- **pkexec**, which asks for the password to read what only the administrator
  can (the memory modules, voltages, disk health). Without a desktop it's
  usually not there. Run Silux with `sudo` and it gets that data without
  asking:

  ```
  sudo ./silux-x86_64.AppImage --send
  ```

## If something goes wrong

```
./silux-x86_64.AppImage --report report.md
```

Or from the window: Settings → "Send my report…" shows you the report
first. From there you choose:
- **Send**: sends me the report, anonymous, and I keep it on my server and
  in a private Discord channel. Your IP isn't stored. You get a number to
  quote if you ask about it.
- **Save** it, and attach it to an
  [issue](https://github.com/rcv11x/silux/issues) (with the
  ["Send your report"](https://github.com/rcv11x/silux/issues/new?template=send-your-report.yml)
  template).
- **Paste** it in the #silux-app-chat channel on the UniversoLinux Discord.

Nothing is sent until you press "Send". It can ask for your password, so the
report also includes what only the administrator can read. At the end it
carries the raw data it read, which lets Silux's tests reproduce your
machine. It leaves out the machine's name, its addresses and every serial
number.

Silux writes down what goes wrong in `~/.local/share/silux/silux.log`, crashes
included. Open it from "About Silux" → "Open the log". It's never sent or put
in the report: if someone needs it, you copy it yourself. Silux hides your
name, the computer's, addresses and serial numbers, but not the names of your
folders and files: take a look before you share it. With `--verbose`, the
terminal shows it all as it happens.
