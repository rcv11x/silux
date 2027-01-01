# Changes

What changes in each version, for whoever uses Silux: the English part of
each version's release notes. [CHANGELOG.md](CHANGELOG.md) has the same
versions in Spanish.

---

## 2027.1.2 (2027-01-02)

### 🚀 Highlights

- **Silux on ARM, experimental**: an AppImage for 64-bit ARM machines, such as the Raspberry Pi. Tested so far on a Raspberry Pi 3 B+, an Orange Pi 5 Pro and a Snapdragon X Plus
- **Raspberry Pi**: model, chip, temperature, voltages and firmware version, and whether it has been slowed down or short of power
- **The processor, memory and disk tests work on ARM**, and the processor's score can be compared with a PC's
- **DDR5 memory with XMP or EXPO**: the speed each module reaches with its profile and without it, and each profile's timings and voltage
- **Machines with several processors**: each one has its own group in Sensors and its own grid in CPU, with its temperatures, power and voltage

### ✨ Improved

- Memory: if DDR5 runs at its speed without a profile, it says there is a faster one and where to turn it on
- Memory: in the profiles table, identical modules share their rows instead of repeating them
- Memory and Home: without permissions, Home now says the type of memory. If every module could be read, the notice asks only for what is missing: each one's slot and speed
- CPU: when AMD sells a processor in several packages, it says which one this computer has, if that can be known
- Sensors: on a server with a management controller (BMC), it says the controller handles the fans and voltages, instead of asking for a driver
- Sensors: hovering over a Radeon's core voltage explains why it drops almost to zero at idle
- Sensors: if a firmware temperature never moves, it warns that it may not be a real reading
- Home: if a single service fails, it says which one
- Motherboard: an AZW SER8 mini PC shows its retail name, Beelink SER8
- Performance: the Ryzen 9 9950X3D is in the comparison table
- Network: for a Wi-Fi card, its link speed, channel and signal, and the card's maximum with the band it is reached in
- Storage: an SD card is listed as "SD card" and not as "SSD"
- Disk test: on an SD card, an eMMC or a USB stick it starts at 256 MiB and without writing, so as not to wear it out; you can change it
- Processor test: the comparison marks the results that heat slowed down
- Memory test: when something is missing, it says whether permissions would bring it or why there is nothing to read
- Report: if it doesn't fit, it is sent without the raw data and says so first. On machines with many threads it couldn't be sent
- Report: the errors of an NVMe drive and of PCI Express say what failed, with no personal data
- Report: the raw data includes why a service failed and, on a server, the errors ECC memory has corrected
- Terminal and report: the figures of each module's XMP and EXPO profiles
- System: Debian's logo
- Terminal: `--cpu-test` shows on screen how the test is going, with a chart of its rate, and when it ends, the score and how it was measured
- Terminal: on a terminal, the JSON of `--cpu-test` now needs `--json`. To a file or another program, it comes out as before. It also has the score and whether it goes in the comparison, or why not
- JSON: in `disks`, `kind` can be `SD`. In `network`, a connected Wi-Fi card has `wifi`, and its maximum is in `card_max_mbps` and `card_max_bands`
- JSON: in `modules` and `spd`, `stock_mts` gives a module's speed with no profile on. With several processors, `cpu.power` has `processors`, with each one's figures

### 🐛 Fixed

- Privacy: the names someone may have given to their memory's XMP profiles no longer go in the report's raw data
- CPU: with two processors, the first one's cores no longer show the second one's temperature
- CPU: with several processors, power is compared with the limit of all of them, not with one's
- Memory: with several processors, it no longer says "dual channel" or a bandwidth that isn't known, and the traffic says whose it is
- Home and CPU: it says how many processors there are, "2 × Intel Xeon E5-2640", and that name no longer ends in a 0
- Performance: the result of a machine with two processors is no longer compared as if it were one's
- CPU: the note about the factory maximum frequency no longer blames the processor: it's Silux that can't read it
- Graphics and Sensors: on more AMD integrated graphics, the voltage of the processor's cores no longer shows as the graphics' own. In Sensors it's called "Processor cores (VDDCR_VDD)"
- Graphics and Sensors: on recent AMD integrated graphics, the memory clock is now the same on both pages
- Graphics: an NVIDIA card that works fine no longer shows as "held back"
- Graphics: clock steps no longer show twice
- Enlarged charts: the "Now" button no longer moves the chart as it appears and disappears
- Home: a service that only waits for the network at startup is no longer a warning when the network is connected
- System: the message NVIDIA's driver introduces itself with no longer counts as a kernel error
- Sensors: when it can't find the Super I/O chip, it no longer claims the board has one
- Motherboard: some Gigabyte boards no longer show the name "Default string-WCP-ADO-XT2"
- Motherboard: some ASUS laptops no longer show "ASUS-NotebookSKU" as their SKU
- Devices: the USB-C notice of a monitor or a hub no longer shows as if it were missing a driver
- Storage: it recognizes EMTEC drives
- Memory test: it now measures on machines with less than 4 GB, where sometimes it couldn't
- Memory test: with little free memory, it no longer gives a wrong figure from using swap
- Processor test: on slow machines or with a single thread, the rays per second chart no longer repeats the same figure on its axis
- Processor test: if the clock drops below 1 GHz, the notice no longer mixes GHz and MHz
- Processor test: the notice that the clock dropped says whether it stayed down or came back up
- Processor test: if the speed sinks halfway through and then recovers, the result no longer says "Didn't drop": it says how low it went
- ARM: on boards like the Orange Pi 5, the NPU and the video output no longer show as graphics cards, and the GPU itself shows its Vulkan version
- ARM: the chip's maker no longer shows as the board's when somebody else makes the board
- Terminal: Ctrl+C stops `--cpu-test` right away
- Terminal: with the compat AppImage, Silux no longer stops with an error on a console that doesn't report its size, such as a serial one
- Disk test: an external SSD or hard disk is no longer called "a USB stick or a card"
- Storage: in some USB enclosures, an external SSD no longer shows as "Flash drive"
- Report: it can now be sent when Silux runs as root. Before, it might not fit
- Report: unplugging a network card while it is being made no longer leaves out the rest of the raw data
- Updates: before replacing itself, it checks that the download is for this processor
- From the source, with PySide6 6.6 to 6.8: the window might not open, and the processor test could close Silux

### ⚠️ Known issues

- ARM: there are no power readings, and graphics usage only shows on some boards

## 2026.12.28 (2026-12-28)

### ✨ Improved

- Settings: you can uninstall Silux and choose what to remove: shortcuts, the program, settings and history, recordings and reports, and administrator permissions. Your files go to the trash, and what isn't Silux's is left alone
- Settings: when you create a shortcut, you choose where Silux stays: `~/AppImages`, another folder or the current one
- Graphics: on Ryzen 4000 and 5000 integrated graphics, it says whether the graphics or the whole chip are held back, and why
- CPU, Graphics and Home: when you enlarge a usage, power or clock chart, it starts at zero and, if its limit is known, goes at least up to it
- JSON: in `gpus`, `chip_throttle_reasons` gives the limits that are the whole chip's, and `package_power_invalid` flags a power reading that isn't valid

### 🐛 Fixed

- Graphics: AMD integrated graphics no longer show as "held back" when the limit is the processor's
- Graphics and Motherboard: an idle graphics card with fewer PCIe lanes than it supports no longer says that's normal, and explains when it may not be
- Sensors: the graphics card's fan no longer shows 0 % while it's spinning
- Sensors: no more "Package (PPT)" of 0.1 W on processors like the Ryzen 9 9950X3D
- Storage: on some SSDs it said the drive doesn't publish how much life it has left; now it says it's Silux that can't read it
- Privacy: some displays keep their serial number in a second place, where it wasn't covered. It could go in the report's raw data
- Report: when several values on a Graphics or CPU card are missing for the same reason, the reason appears only once
- Report: on a machine set up with cloud-init, the boot line no longer includes the installation's ID or the computer's name
- Settings: creating the second shortcut no longer asks again where to put Silux
- Settings: if you edit Silux's shortcut (name, icon, options), moving the AppImage now only updates its path
- Settings: a shortcut that opens another copy of Silux is no longer changed without asking, even when it's on an unmounted drive
- Permissions and shortcuts: their windows no longer cut off the last button and the last line
- Sensors: with a wide font, the column titles and the "Curves" button are no longer cut off
- System: a Podman container with Ubuntu's image no longer shows as Docker

## 2026.12.26 (2026-12-26)

### ✨ Improved

- Devices: a UPS, a security key, a game controller or a touchscreen on USB is now called what it is
- Motherboard: if there is a TPM the system isn't using, it says so, instead of "not detected"
- Motherboard and Graphics: the PCIe link's maximum is the card's or the drive's own and, if it can't reach it, it says why
- Storage: it says whether the drive or the port is what limits an NVMe
- Storage: it counts the errors a SATA drive couldn't correct, and explains cable errors better
- Network and Motherboard: if the network card is asleep, it says so without waking it up
- Report: it no longer carries the names Docker gives its networks, or where your swap file starts
- Benchmark: the Ryzen 7 5700U is in the comparison
- JSON: in `usb_devices`, `kind` has new values (`ups`, `gamepad`, `security_key`…) where it used to say `input`
- JSON: in `pci_devices`, an NVMe's `max_generation` and `max_speed_gts` are now the drive's own, not what it reaches in its port

### 🐛 Fixed

- After moving Silux to `~/AppImages` from Settings, it opens again with its window
- Graphics: on Ryzen 4000 and 5000 integrated graphics, the memory speed and the voltage belonged to another part of the chip
- Graphics: on AMD integrated graphics, OverDrive no longer says the voltage can be changed when only the clock can
- CPU: with turbo off, some Ryzens showed a maximum that wasn't AMD's
- Memory: a blank chip on the board no longer brings up the notice that your modules can't be read
- Memory: with XMP, the voltage the BIOS gives is no longer shown as confirmed
- Storage: on Bazzite, Fedora Atomic and the like, the system drive no longer shows as mounted on `/etc`
- Storage: "Hottest" is now "Temperature", and it says which drive has the highest one
- Storage and Memory: some usage percentages were off by a point
- Battery: the power is no longer rounded in one place and shown with decimals in another
- Network: packets dropped while sending show under "Upload", not "Download"
- Devices: what doesn't say what it is, like a fan controller, no longer shows up as a "controller or input device"
- System: an empty zram no longer says how much it compresses
- System: on AMD, the message from Intel's virtualization module no longer counts as an error
- Home: video memory also shows when the graphics card doesn't give its usage or its power
- Report: two kernel errors about the TPM now include their text
- Short report (`--report` without the interface): a Ryzen's maximum is the one AMD gives, and it says so

## 2026.12.23 "Xmas" (2026-12-23)

### 🚀 Highlights

- **A new Home**: your computer at a glance, what each part is doing and whether anything is wrong
- **Charts with a scale** on Home, CPU and Graphics: tell 20% from 80% without guessing
- **Logos and icons**: the maker of your processor, graphics card and motherboard, your distribution, and an icon for every section
- **Large windows**: the content uses the space and, on "Automatic", the text size adjusts itself
- **"About Silux"** has its own page, with what's new, the licenses and the credits
- **A more private report**: no more drive names, and nothing of yours in the kernel errors
- **Error log**: if Silux fails, it's logged on your computer. Nothing is sent to anyone

### ✨ Improved

- Shorter notices, each with its button, and three at most at a time
- What can't be read shows "—", and hovering tells you why
- Large charts: smoother, with a steady scale, and gaps marked where nothing was measured
- CPU: an idle thread shows its last measured clock, in gray
- CPU: threads use a single color, stronger the busier they are
- CPU: your processor's x86-64 level (v1 to v4), which some distributions require
- CPU and Motherboard: whether virtualization is on, off or not supported
- CPU: on Intel, with Linux 7.1 or later, it says if there is newer microcode
- Graphics: more data on Intel Arc: power, limit, voltage, memory and PCIe link
- Graphics: on Radeon RX 7000 and 9000, the game clock is no longer shown as the maximum
- Graphics: it says where on the card the temperature is measured
- Graphics: missing OpenCL is no longer a notice
- Network: the top speed of your wired network card, even with no cable plugged in
- Storage: eMMC and SD cards now show their model
- Sensors: columns no longer move when the figures change
- System: kernel messages that look like errors but aren't are listed separately and explained
- System: it detects when you are inside a container (Docker, Distrobox…)
- System: release candidate kernels are shown as such ("7.4.0-rc5")
- Terminal: opening Silux only prints the version and any errors. `--verbose` prints everything
- If a library needed to open the window is missing, it tells you which one and what package to install
- JSON: missing OpenCL, VA-API or Vulkan moves from `gpus.apis.failed` to `gpus.apis.opencl`, `.vaapi` and `.vulkan`

### 🐛 Fixed

- Updating: if the new version doesn't start, Silux stays open and tells you what happened
- Updating: restarting no longer loses the last few minutes of history
- Updating: the same version can no longer be downloaded twice at once
- Silux could crash if you closed it in the middle of a reading
- If you closed Silux right after installing it, the welcome window could stay open
- The mouse wheel no longer changes settings by accident as you scroll down the page
- Looking back with the wheel on a small chart no longer scrolls the page
- After changing the language, some notices stayed in the old one
- Settings: "Reset" now returns every setting to its default
- Memory: without permissions, the rated speed no longer looks like the actual one
- Storage: some healthy SSDs (OCZ and others) showed errors they didn't have
- Graphics: Radeon power no longer jumps around: it's the average, not a single reading
- Graphics: with NVIDIA driver 615 or later, it now says what is limiting the card
- Sensors: with the view frozen, minimums, maximums and recording keep going
- Sensors: changing the theme or text size no longer stops a CSV recording
- Sensors: some stopped fans showed a maximum of 10 RPM
- History: no more lost data if the computer's clock goes back
- Benchmark: your choices are no longer lost when you change the theme or language
- CPU test: closing Silux with the large render open left it running, measuring nothing
- System: an application that crashes no longer counts as a failed service
- Battery: no more impossible voltages, such as 114 V
- Devices: motherboard lighting is no longer listed as a "keyboard"
- Motherboard: it now recognizes the Core Ultra 200S chipsets (Z890, B860)
- Motherboard: slots no longer show internal names such as "J10"
- The Steam Deck shows its own name
- Terminal: each monitor shows the refresh rate it's running at, not the one it supports
- Tables and text fit small screens better
- Privacy: `--json --anonymous` showed a VPN's name and a USB adapter's MAC address
- Privacy: `silux --anonymous` opened the window with nothing hidden. Now it tells you and doesn't open it
- Privacy: on ARM boards, the report included the serial number
- Privacy: in some cases, other users of the computer could open Silux's data folder

## 2026.12.19 (2026-12-19)

### ✨ Improved

- CPU, on an AMD: when your processor came out ("April 2022 · per AMD"), in the window, the terminal and the report. It's the date of your exact model; where AMD doesn't give one, nothing shows
- CPU, on an Intel: when your processor came out ("Q2 2020 · per Intel"), from your model's page on Intel's site. For now it covers over 600 models, from 2nd generation Core to Core Ultra 200; on the rest nothing shows
- CPU test: while it runs it always counts the checks made, the same ones the result gives. It used to start counting tiles and switch halfway
- CPU test: a Standard test run in an energy-saving mode or with turbo off no longer goes into the comparison with other processors, and it says why and what to do. Reaching the temperature limit doesn't keep it out: some processors are built to work that way
- Terminal: completion for bash, zsh and fish with `--completion`. Tab completes the options, the pages of `--page` and the sections of `--only`. How to set it up is in the [usage guide](https://github.com/rcv11x/silux/blob/master/docs/usage.md#completing-the-options-with-tab)
- CPU test: each result keeps the version of the engine that measured it. If a Silux update changes how fast the engine is, results from before and after aren't mixed, and the ones you already had keep their score
- CPU test: what Silux's own window uses no longer counts as "other programs". On a computer with few threads, that alone could keep the test out of the comparison. When it's enough to matter, the result says how much it is
- CPU, memory and disk tests: a tidy-up inside the code that measures. Nothing you see changes, and results compare with the ones you already had
- Report: when it was made without administrator permissions and some data needed them, it says why: they weren't asked for, the password window was canceled, there was no polkit agent, the helper failed, or "Send without them" was chosen

### 🐛 Fixed

- CPU test: as it starts, there's no longer a sort of "8" beside the curve's axis. It was the marks for the lowest and highest points, one on top of the other
- Updating replaces only Silux's own AppImage, and the real file if you open it through a link. From the terminal of another program that was an AppImage too, a Silux run from source could have replaced that program
- Terminal: under "Missing data, and why", each missing item now has its name ("Core power", "Memory traffic"…), and long texts no longer break in the middle of a word
- Graphics: if the OpenGL, Vulkan and OpenCL query doesn't finish (it hangs or crashes), it says so, instead of saying the computer has no graphics libraries. How it ended goes in the report
- CPU, on Intel chips with LP E-cores (Core Ultra 200H): it no longer says the kernel caps them when it doesn't. Their silicon maximum isn't shown when the processor gives two core types the same figure
- CPU, on Intel chips without Hyper-Threading that have favoured cores: the star names the CPUs ("CPU 5 and CPU 7"), like the rest of the page, not a number internal to the kernel
- CPU and Caches: if the kernel says cores of different types share an L1 or L2 cache, which can't be, how many threads share it isn't shown
- Storage: a SATA disk's totals written and read are only shown when its unit is known or can be checked against what the disk holds. An unbranded SSD with nothing mounted said 2.4 MB written in 8,561 hours, and a Crucial MX500 showed another counter as its total read
- Storage: on a spinning disk, attribute 192 is named for what it counts there, heads retracted at power-off, not unsafe shutdowns
- Storage: a USB disk whose bridge splits its name between maker and model shows its full name ("EMTEC X150 240GB"), without making up a maker
- Sensors: it no longer suggests loading a Super I/O driver when the computer's fans are already read by the maker's firmware (Framework, Dell, HP, ThinkPad, System76)
- Sensors: System76's show under the computer's name, and Dell's WMI ones as "Dell WMI sensors", not under their driver's name
- Report: on a computer where Silux can't find pkexec, the "Permissions" line no longer says no data need them; it says how many are missing
- Storage: a SATA SSD's remaining life only shows when both halves of its wear counter agree with smartmontools' drive database. A Crucial BX500 could show the life it had already used up as the life it had left
- Terminal: an SSD that doesn't give its remaining life says why, as the window does
- Motherboard: a factory filler SKU ("System SKUNumber") no longer shows as if it were the computer's
- System: a vulnerability the kernel doesn't know whether it affects is no longer listed among those that affect the processor. It's still counted separately, and what the kernel says is in its tooltip
- Memory: with soldered memory (the LPDDR in many laptops, handhelds and mini PCs) it no longer suggests loading the SPD chip's driver, which that memory doesn't have, or asks for permissions for it. It says how it knows: from the BIOS or from the integrated graphics
- Memory: CAMM, LPCAMM2, CUDIMM and CSODIMM modules are recognized as modules, even when their memory is LPDDR
- Memory: inside a container (Docker, Podman, LXC, systemd-nspawn) it says the SPD chip can't be read from there, instead of suggesting its driver
- Memory: it no longer calls a module "Soldered" just because the BIOS doesn't call its slot "DIMM"

## 2026.12.17 "Thompson" (2026-12-17)

### 🚀 Highlights

- Chart history: Home, CPU, Graphics, Storage and Network keep what they show, so you can look back up to a year (Sensors, not yet). Click a chart to open it larger, from 15 minutes to 7 days, and move around by dragging and with the wheel. It never takes more than 64 MiB (128 with many series), and Settings can shorten it, clear it or turn it off
- Silux in the terminal and on servers: the view shows all the hardware, `--watch` works like `htop`, `--send` sends the report without opening the window, and as root it reads what used to need permissions

### ✨ Improved

- Terminal: now always in English, and the Spanish options (`--informe`, `--captura`…) no longer work. The report still follows the language in Settings
- The window no longer opens as root: open it as your normal user. As root, Silux runs in the terminal
- Disk test: each test has a name that makes sense ("Random, heavy load"), with its code underneath and an explanation on hover
- Disk test: compared with the previous run, it takes into account how much it varies on your computer, and a change within the usual range shows in grey
- Disk test: it warns when the limit may have been the processor and not the disk
- Disk test: the queue is set up the way fio does it, so the first test after updating isn't compared with earlier ones
- Memory test: latency samples the system interrupts are taken again, so the figures come out steadier
- CPU: "Show all (N)", beside the instructions, shows every one the processor has (it used to be in Settings)
- Silux uses less while it's open: it stops rereading what doesn't change
- Stability test: a test lasting hours no longer uses more memory the longer it runs
- Terminal: `--only` to show just some sections, and `--get` to print a single value for scripts
- Terminal: a single, clearer `--help` that works even without the graphics libraries
- Terminal: `--anonymous` covers the computer's name, addresses and serial numbers
- Terminal: options that don't go together give an error that says why, and with `NO_COLOR` set the output has no colors
- Terminal: `--cpu-test` no longer needs `render`, and its options are now `--threads` and `--duration`
- Proxmox: its network interfaces (`vmbr0`, `tap100i0`…) keep their names in the report

### 🐛 Fixed

- Memory and disk tests: if one of their threads fails, they say so instead of giving a lower figure
- The report's annex no longer carries the Bluetooth address of a connected PlayStation controller
- Graphics, on NVIDIA: the codecs table no longer says the card can't encode (it encodes with NVENC, and a note explains it)
- Graphics, on NVIDIA: if the driver doesn't give its version, the card is still read, and the fan shows its speed when the driver gives it
- Memory: the speed warning no longer mistakes two identical modules for a slower one when only one can be read
- Memory: two identical DDR3L modules no longer show as "DDR3 · DDR3L"
- Graphics: a monitor that doesn't give its year of manufacture no longer shows as "made in 2245"
- Storage: a mount folder with "#" or "\" in its name no longer shows odd codes
- Graphics, as root with no desktop: reading each screen's resolution no longer makes the kernel read the monitor again

## 2026.12.15 (2026-12-15)

### ✨ Improved

- "Copy as text", in the status bar: the page you're looking at, as the report writes it and always anonymous, to paste in a forum or a chat
- In Devices → Sound, each graphics card's HDMI says which card it is ("HDMI · Radeon 780M") and where it is, on the card or in the processor: with two graphics cards, the rows no longer look the same
- If window and terminal options are mixed (`--screenshot` with `--json`), Silux says which ones can't be combined and doesn't start anything
- `--watch` redraws in place, on a screen of its own, like `htop`, and leaves the terminal as it was when you quit (Ctrl+C). To a file or another program, each turn goes under the last, with its time

### 🐛 Fixed

- A SATA SSD's remaining life now comes from the right attribute for its family, from smartmontools' drive database (the system's copy if it's newer than Silux's, and it says which). A WD Blue showed its whole life left after years of writing. A model that database doesn't know shows no "Life left", and says why
- Silux no longer wakes the sound codecs to learn their names: it reads them from sysfs. On a hybrid laptop, reading them woke the dedicated graphics card too
- Sensors, on an AMD APU: the processor's counter (RAPL) says where the other count is, the PPT, and the `k10temp` note says it's a newer kernel that would bring it
- An output the kernel considers connected with no monitor data (a board's VGA converter, an adapter, a KVM switch) says "no monitor data (EDID)", and its tooltip explains why it has a resolution
- "Show appendix" wraps long sentences to the window
- CPU now warns when the system (TLP, cpupower, a power profile) holds a processor without turbo below its base, as it already did for those with turbo
- A network card with no cable no longer shows a link speed
- A memory module whose maker the BIOS gives as zeros no longer shows them as a name
- The report's appendix no longer leaves out files full of hexadecimal numbers for looking like a serial number: one made only of digits was found inside any long number
- With no display (a server, an ssh session), Silux works in the terminal instead of failing, unless you ask for something only the window can do, like a screenshot. And if the window can't open, it explains what's missing and how to use the terminal, instead of dumping a traceback
- About and the "Send" window speak in the first person, like the README: the report comes to me
- Closing the report preview just as it starts making the appendix can no longer close Silux abruptly
- In the terminal, "Maximum (silicon)" gives AMD's figure, as the window does; the driver, the governor and the energy preference each come with their name; and with `--sensors` the fans no longer show a decimal
- Security: opening Silux from a folder holding Python files or libraries (Downloads, say) can no longer make it load them instead of its own

## 2026.12.14 (2026-12-14)

### 🐛 Fixed

- On an AMD with integrated graphics, Sensors says where each "Package" comes from: "Package (RAPL)" for the processor's and "Package (PPT)" for the integrated GPU's, two different counts; and the PPT no longer says it counts the whole package, which isn't so on every APU
- When the processor's temperature comes from one of the firmware's ACPI zones and not its own sensor, the figure says so on hover; and CPU says what the running kernel says: that it doesn't know the processor yet, or that it has k10temp and it isn't loaded
- The processor test with turbo off no longer promises a score lower than stock: with the frequency set by hand in the BIOS it can come out higher. It says it isn't comparable
- With amd-pstate in passive mode and the performance or powersave governor, an idle thread no longer shows the frequency it was asked for, which isn't a measurement: it shows "at rest"
- On an Intel, `coretemp`'s 80 °C (or whatever it gives) is no longer called a "maximum": it is the point where the firmware turns every fan up. The processor test compares with its critical temperature and no longer marks the figure with ⚠ for passing it, and Home measures the room left to the critical one
- A pen drive or a card in a USB reader no longer asks for permissions for a temperature and SMART data it doesn't have
- On an AMD with two core types, the maximum frequency from AMD's sheet shows only on the fastest; the others show their own
- Board puts the integrated graphics' HDMI audio "in the processor" also when it doesn't share its device (Haswell, Broadwell)
- A USB device that gives its language code for a name ("Љ") shows usb.ids' name
- With no Vulkan for any graphics card, Graphics says so, as it does for OpenCL
- Kernel messages with control characters write them as codes ("\x7fELF") instead of drawing a box
- On Home, the Board card of a machine without a commercial chipset is no longer titled "UEFI (64 bits)": it says what the machine is ("Laptop")
- Memory says in one sentence what several modules' SPD don't declare
- A SATA disk's temperature is called "Composite", as an NVMe's
- The report and annex of a machine named after its distribution ("archlinux") no longer rewrite that distribution's `os-release` and `/proc/version`

---

## 2026.12.13 (2026-12-13)

### ✨ Improved

- On an AMD without the firmware's CPPC figures, CPU shows the maximum frequency from its sheet ("· per AMD") instead of saying the processor doesn't publish it

### 🐛 Fixed

- With acpi-cpufreq and turbo on, CPU no longer takes the BIOS limit, which doesn't hold turbo back, for the kernel's maximum: a laptop with its cores above it said "Maximum (kernel): 3.00 GHz"
- With no partition mounted (a live system from a USB disk), Home no longer says "0 B free" nor Storage "0 mounted partitions": both say that none is mounted

---

## 2026.12.12 (2026-12-12)

### ✨ Improved

- "Show appendix", in the report's preview, shows whole what goes at the end of the file and of what is sent
- The processor's base says where it comes from when the firmware gives it: "· per the firmware (CPPC)"
- On a Steam Deck, slowPPT and fastPPT say what they measure on hover
- Hovering a Chromebook's or a Steam Deck's embedded controller (EC) in Sensors says what it is and what it publishes

### 🐛 Fixed

- In a virtual machine, CPU no longer shows "Frequency: —" or "Temperature: —", nor Graphics "Video BIOS: —": what the hypervisor doesn't give is named at the foot
- In a virtual machine, Memory no longer asks for permissions to read modules it doesn't have
- A virtio network card shows its model and its PCI slot
- A virtio disk says its connection ("virtio-scsi", "virtio-blk")
- Sensors no longer names a device by its driver: a Corsair power supply shows by its model, and a Chromebook's or a Steam Deck's EC as such, with the Steam Deck's labels in words
- Corsair Commander PRO controllers give each fan's type ("Fan 5 · 4-pin") and what each voltage measures ("SATA 12 V"), and no longer say the driver doesn't know
- Sensors names the system memory a graphics card uses (GTT) as Graphics does: it said "memory lent to the system", backwards
- An integrated GPU's LPDDR5 memory no longer shows an "effective" rate with no source
- A maker that only repeats what's already said no longer shows twice: "Assembled by" equal to the maker, or an adapter with its name repeated
- A camera's name is no longer cut at its first colon, and one that writes none shows the name in `usb.ids` ("Webcam C310")
- The sound card of a USB device that writes no name, like a webcam's microphone, shows the name in `usb.ids`, as the USB list does
- When a test or the update check fails, what it wrote goes to the report on one line and without the user's folder, the computer's name or where a pen drive is mounted
- The report's annex no longer leaves out PCI and network files that identify no one: some digits of the IPv6 address matched hardware addresses
- The report saved or sent is the one of that moment: it no longer lacks the power that came with permissions after it was opened
- "Send" follows no redirect, and an odd wait from the server no longer breaks the retry button
- Board calls "Host bridge" what it called "Memory controller": a "Root Complex" is no memory controller
- CPU no longer says "Turbo: on" when turbo is off on every core though the global switch says otherwise; with acpi-cpufreq, the kernel's ceiling shows where it is known, instead of "it isn't known how high it goes"
- On SteamOS and other systems whose `/usr` is read-only, installing the helper is no longer offered, since it can't be done: it says so, and permissions are given each time. It used to show a raw error in English
- Installing the helper no longer leaves anything half done when it fails, and what older versions left (a helper without its polkit rule, on Silverblue) can be removed from Settings

## 2026.12.11 (2026-12-11)

### ✨ Improved

- The CPU test comparison takes one line per processor, and those from a laptop say so after the name, also in the report
- If the comparison has your processor, it shows one row, yours, highlighted; the table's figure and how many tests it comes from show on hover and in the report
- The tile charts on CPU, Graphics, Storage and Network glide without jerks: they show a shorter span
- A laptop's 4G modem shows as "Mobile broadband", with its card's slot and driver
- A ThinkPad's probes that read 0 °C the whole session are folded into "Firmware's fixed values", like the ACPI zones that measure nothing
- When sending a report without permissions, "Add and send" looks like the main button

### 🐛 Fixed

- The report's annex keeps the time zone as UTC: it carried the machine's
- Booting from ZFS, the report covers the pool's name, the dataset's and the machine's host id in the kernel line
- In the report, a network adapter with its address in its name (`wlx…`) carries the same example address in its name and as its hardware address
- Battery no longer shows a power the battery can't move, like a netbook's that claimed to fill in minutes: it's dropped and explained on hover
- A machine whose firmware gives a part code as its version shows by its brand and model ("Sony VAIO"), not that code
- ASUS boards with ATK0110 show their sensors under the board's name and no longer ask for the Super I/O driver, which would read the same chip
- An ASUS board with `asus-ec-sensors` is no longer taken as covered: it says the Super I/O driver would give the CPU and case fans
- A processor voltage the board gives no longer shows beside a notice that it's missing; on older AMDs, the notice says this version can't read it yet, not that it needs permissions
- A processor without turbo no longer claims to hide its factory maximum frequency
- With the memory controller in the chipset (Core 2 and older), the memory traffic notice says so instead of blaming the processor
- "Chassis Manufacture", AMI's filler, no longer shows as the chassis maker
- A graphics card running with fewer lanes than it and its slot allow (× 4 in a × 16) says so in its header, on Home and in Graphics; the maximum shows on hover
- The mains voltage a Corsair power supply measures (230 V) no longer shows as "—" in Sensors
- A Corsair power supply's sensors show by name ("Input voltage", "+12 V output", "Total power"…), not the driver's shorthand, and its voltages with the decimals that make sense (230 V, 12.11 V)
- Several Corsair controllers on one driver (two Commander PRO) show in Sensors each by its name, no longer together with their labels numbered
- The sensors of a USB device that isn't the board's (a Corsair controller or power supply) are now known by the port it's plugged into: anyone who pinned one will have to pin it again
- A monitor without an EDID shows the refresh rate it runs at
- nouveau's notice no longer promises the card's memory, which doesn't come on cards before Kepler
- Devices shows a USB device's maker even when `usb.ids` lacks its product
- A DDR5 module no longer counts as a high sensor past 55 °C, the warning it starts with: its critical temperature counts
- The CPU test no longer aborts as it closes when it ends: its result was right, but on systems that collect crashes, like Fedora, every test left a crash notice and its core dump on disk

## 2026.12.9 (2026-12-09)

### 🚀 Highlights

- **Compare your CPU test** with other processors, from the reports that come in; also in the report
- **Gigabyte boards' sensors, by their names** ("VRM MOS", "SYS_FAN1") with Frank Crawford's `it87` driver; with an `it87` from before September, by the board's name when it has a single table
- **"Send" without permissions asks first** whether to add them: "Add and send" asks for the password and sends it all, "Send without them" sends it as it is; the report says in its header whether it has them

### ✨ Improved

- "Buy me a coffee" in the sidebar opens the author's Ko-fi in the browser, and donors who want to appear by name are in Settings → About
- Ryzen AI 300 name their cores as AMD does, "4 Zen 5 + 8 Zen 5c", not "performance" and "efficiency" (experimental)
- Sensors points out, on hover, a temperature that hasn't moved in a minute while another of the same device does: some probes give a fixed number
- Graphics starts with the card that draws the screen, the one Home sums up
- Memory's heading says how much the firmware sets aside for the integrated Radeon ("3 GiB for the integrated graphics")
- LPDDR memory says how wide its channels are ("8 16-bit channels"), and an LPDDR4 at 0.6 V shows as LPDDR4X, marked as deduced, with the JEDEC standard on hover
- On an AMD APU, the graphics "Package" says on hover that it's the whole package's PPT, and why it doesn't match the processor's
- Without a frequency driver, turbo reads "on (deduced)" when a thread goes past AMD's base clock, and says what it's deduced from
- An AMD processor's "Maximum (silicon)" is the boost on its spec sheet; the kernel's figure, 1 or 2 % higher, shows on hover
- A Radeon that pci.ids names with several models ("RX 6600/6600 XT/6600M") shows its own, by its revision, from libdrm's table

### 🐛 Fixed

- Devices calls by their brand the makers `usb.ids` writes with an old name: "Microchip Technology", not "Microchip Technology, Inc. (formerly SMSC)"
- Braswell Celerons and Pentiums show their graphics by name, "HD Graphics 400" or "405", not "HD Graphics XXX"
- Each disk's model shows in full in the drive list and in the report: a long one was cut off and looked like another
- An eMMC no longer counts its two boot areas as two more drives
- A USB disk's adapter shows the enclosure's maker, not the disk's, which many enclosures repeat; if it isn't known, it doesn't show
- A DisplayLink adapter no longer shows as one or more extra graphics cards: its outputs go on one line under the card that draws
- On Intel hybrid processors, Sensors numbers P and E cores from 0, P cores first, not by the kernel's internal number
- A root or `/home` encrypted with LUKS, or on LVM, counts in its partition: it used to show as unmounted space
- Sensors names the processor like the rest of the window, without "w/ Radeon … Graphics" after it
- A laptop whose firmware doesn't give its name no longer shows as a "loose board"
- Meteor Lake, Arrow Lake-U and Lunar Lake LP-E cores show as LP-E, by their caches, not as E; if the kernel says otherwise, nothing is claimed (experimental)
- With permissions, if the processor's power doesn't come through, it says why instead of a bare dash
- An idle thread reads "at rest" with `amd-pstate-epp` and `intel_pstate`: the figure it gave was a kernel filler, not its frequency, and it pulled down Sensors' mean and minimum; how busy it was in the last interval shows on hover
- On Radeon RX 5000 and 6000, the average memory clock is on the same scale as the current one, not half of it
- An eMMC or an SD card no longer asks for permissions for a diagnosis it doesn't have: Storage says it keeps no SMART
- In English, a processor soldered to the board reads "BGA (soldered)", no longer in Spanish
- ZFS volumes no longer count as two more disks
- Docker's and virtual machines' bridges no longer claim 10 Gb/s: a bridge only has a speed with a real card behind it
- An encrypted swap counts as swap on its partition, not as unmounted space
- A failed service that repeats shows once, with how many times
- The note on why a dedicated Radeon has no TFLOPS no longer says its top step falls short of AMD's boost: on the RX 6000 it's above it
- A sleeping graphics card on a desktop or an all-in-one no longer talks about laptops or battery
- A SanDisk USB stick shows its brand, not "USB"
- If the laptop only says where it stops charging, Battery no longer shows "Starts charging below: —"
- The report no longer carries the ZeroTier interface's name, which comes from its network's; two encrypted volumes no longer get the same name in it, and with a sleeping card it carries what systemd and the kernel log say again
- LPDDR's theoretical bandwidth no longer comes out four times too high: each channel counts with its width
- Without a frequency driver or the data, CPU no longer shows "Maximum (silicon): —"
- A very long BIOS version no longer pushes Home off the right edge with the larger text
- A graphics card's clock steps are marked once, even when the driver's table repeats the figure
- In English, an integrated GPU's idle share reads "at rest", no longer "asleep", which is the word for a powered-off card
- What a disk tells you to watch depends on why it's being watched: with little life left, to back up, not "if the figure goes up"
- Motherboard explains that each slot's name comes with permissions only if the firmware gives it
- A graphics card without a driver no longer says it has no video outputs, doesn't publish its usage, or that Vulkan won't take it: "A driver is missing" already says why nothing is read
- A ZFS pool's partitions no longer count as unmounted space: they show apart, "In a ZFS pool"
- The fan the firmware describes shows in its own group, "Firmware fan (ACPI)", not as "acpi_fan"
- The report's annex no longer loses files for happening to hold a monitor's serial number bytes (the SPDs, the time zone): those bytes are only looked for inside an EDID, and elsewhere, the number
- On NixOS, the report no longer carries the machine's name, which was in the kernel's command line, and its annex can be turned into a dump
- Your CPU test shows once in the comparison, even when the table already has it from your report
- The processor has the same name on every page, in the report and in the comparison: no "11th Gen" in front, nor "with Radeon … Graphics" or "Eight-Core" after it

### ⚠️ Known issues

- On Phoenix and Hawk Point APUs (Ryzen 7040 and 8040), the graphics voltage is the rail it shares with the cores, though Graphics and Sensors show it as the GPU's

## 2026.12.8.1 (2026-12-08)

### 🐛 Fixed

- With an NVIDIA card and its driver, the report carries its raw data again: the card's identifier was keeping them out

## 2026.12.8 (2026-12-08)

### 🚀 Highlights

- **Send your report from Silux**: one button, without opening Discord or saving files; it sends the anonymous report you see first
- **Temperatures on Home**: the part closest to its limit on top, with how far it is from it; below, disks, memory, chipset and fans
- **Cores of each type** on hybrid processors, on Home and CPU, such as "14 cores (6 P + 8 E)"
- **Sensors no longer keeps lone false readings** in the minimum, maximum, mean or chart, as happened on some Gigabyte boards

### ✨ Improved

- The sidebar's ask to send your report says what it's for and that it's anonymous
- In a narrow window, the section picker sits at the top, full width
- Arrow Lake H's LP-E cores show as such (experimental)
- CPU reads the 3D V-Cache from the cache itself, so EPYCs without "X3D" in their name show it too
- In Monitors, "Refresh" says what each monitor is running at; what it supports shows on hover
- Monitors and video outputs update with Silux open, when you plug one in, unplug it or change its mode
- Sensors groups every ACPI zone that measures nothing under "Fixed firmware values"
- The kernel's maximum in CPU takes the system's cap into account (TLP, cpupower) and says so
- In a virtual machine with virtio-gpu, the GPU shows as emulated and with its driver
- With radeon, Graphics shows the GPU clock; with nouveau, its voltage
- The Spanish interface says "voltaje" everywhere, also in Sensors, Battery and USB-C
- Hikvision SSDs show their maker
- Graphics says when the system's Mesa comes without H.264 and HEVC, as on Fedora and openSUSE, and on Fedora which package adds them
- The CPU test says how much other programs used, and only goes into the comparison if it ran at rest; if not, it says why and what to do

### 🐛 Fixed

- The welcome no longer shrinks to an empty strip when you change the accent, the theme or the text size
- System no longer counts each line of a warning's trace as a kernel error, as with NVIDIA's
- The charts no longer leave a Silux failure in the report when one goes away between two readings
- A board voltage no longer warns over one odd reading: only a named one, and only if it stays out of range for several samples
- A reading no board part can give, such as −128 or 127 °C or a fan at −1 RPM, no longer counts in Sensors or Home
- A brand's machine built on another maker's board, such as an HP all-in-one, shows its model instead of being taken for a loose board
- Memory no longer says "0 modules" when the firmware lists every slot of a machine with memory as empty: it says it doesn't know
- Home switches to two columns when a headline doesn't fit on one line in three
- The report no longer repeats the current value as Sensors' minimum, maximum and mean
- A report made right after opening Silux no longer says "Calculating…"
- The short report no longer says "no" for Secure Boot and the TPM when they couldn't be read
- On AMD APUs from Renoir on, the GPU shows its own temperature, not "the CPU's"
- AMD processors before Zen and radeon GPUs no longer get temperature limits the part doesn't declare
- An Intel's power no longer turns red when it reaches its turbo limit
- In Graphics, "Memory bus" is now "Memory controller", without a GB/s figure nothing measured
- USB-C ports no longer show their charging contract's voltage and current as a measurement
- Integrated GPUs on radeon no longer show as separate cards
- An integrated GPU no longer says "Assembled by" with the maker of the PC or the board
- A Radeon's GDDR6 memory clock is the same figure in Graphics, Sensors, its steps and OverDrive
- The OpenCL row's compute units say they are OpenCL's, which doesn't count them as the card's specs do
- A board's sound with no codec shows as such in Devices, not under an ALSA name as if it played
- On Radeon RX 7000, the "Memory voltage" is named for what it is; on RX 5000 and 6000 it no longer shows
- With a virtual machine running, CPU usage is no longer counted twice
- On an AMD with its base clock changed in the BIOS, the minimum the kernel works out from it no longer shows either
- On Strix Point APUs, the GPU voltage no longer reads "idle" while the GPU is working
- A GPU's power no longer asks for permissions when they wouldn't bring it, as on Core 2 chipset graphics

> Arrow Lake H's LP-E cores need kernel 6.13 or later.

## 2026.12.7 (2026-12-07)

### ✨ Improved

- Whatever erases something (reset, remove the helper, clear the history) asks first, in a Silux dialog whose buttons say what they do
- If checking for updates fails, it says why: no network, no DNS, timed out, secure connection or GitHub's limit, with the time it opens again
- The report says what happened in the last update check
- The welcome screen no longer blocks Silux: the window can be used while it's open

### 🐛 Fixed

- Checking for updates no longer fails for people who share an IP address with many others, as with many fiber and mobile providers (CGNAT)
- The welcome screen, the Settings notices and the report preview no longer shrink to an empty strip, as happened on sway
- The anonymous report hides the serial number some Lenovo boards put in their revision
- With systemd-boot, the machine-id no longer shows in System → Boot or in the report, the anonymous one included
- Motherboard no longer says virtualization is "in use by KVM" on every PC: it says the KVM module is loaded, which is all it can actually tell
- A USB Bluetooth adapter that doesn't say its name shows the one from the USB list, not "Adapter"
- In English, About no longer has a Spanish "y"
- The report no longer repeats the distribution's version in its first line
- Some Gigabyte boards show their model instead of a factory code such as "-CF-WCP-IDO"
- An Intel's power limits show even when one of their two copies is at 0 W, as on some desktop Arrow Lake
- A USB device that says "Generic" as its maker shows the one from the USB list, such as Realtek hubs and card readers
- A TPM 1.x no longer shows as "TPM 1.0", a version that doesn't exist: it says its own if the chip publishes it
- The CPU test tab no longer shakes or can close Silux with some window sizes, such as those tiling window managers give
- With permissions, the drivetemp notice no longer says the SATA disks' temperature is missing when it's already shown; now it says that with it you'd have it without permissions too
- The report carries the figures of the CPU test's latest result (points, comparison, how it held, temperature and clock) also when the test wasn't the Standard one

## 2026.12.6.1 (2026-12-05)

### ✨ Improved

- After updating, a clear notice with Silux's icon and "Restart now" and "Later" buttons
- In Shortcuts, if the menu opens a different AppImage, Silux tells you which one, and the wording says AppImage instead of "copy"
- The CPU test picture comes out of the grain once, at the start, and stays clean until the end
- In "All and one", the picture says "Now with one thread" while it renders again
- The permissions helper can only read the processor registers Silux uses
- A disk on USB 2 or slower says so on its card, with what could speed it up
- The memory and disk tests explain what each figure means with a "?"

### 🐛 Fixed

- Qt's own dialog buttons follow the interface language instead of English
- A USB device that writes a code instead of its maker now shows its real maker
- On Home charts, the end dot stays on the tip of the line as it glides
- Snap mounts no longer show as /media/unidadN in the report or in anonymous screenshots

### ⚠️ Known issues

- If you granted permissions for good, Silux will ask you once to update the helper, with your password

## 2026.12.6 (2026-12-05)

### 🚀 Highlights

- **Revamped CPU test**: explains each run, marks the preferred cores and shows the curves of your last test
- **Revamped Sensors**: a clearer table, separated columns and a button to hide the curves

### ✨ Improved

- The CPU test result says how it compares to a Ryzen 7 5800X3D
- The CPU test picture comes out of the grain as it renders
- Hover over the CPU test curves to read them, with their low and high marked
- The cores' average clock, shown large during the CPU test
- The old CPU test is gone; your results stay in the data folder
- Card charts can be read by hovering anywhere on the card
- Home charts are taller and mark the peak only when it stands out
- After updating, Silux shows you what's new in the versions you skipped
- Click the version in the sidebar to see what's new in recent versions

### 🐛 Fixed

- A sleeping AMD graphics card no longer mentions NVIDIA
- Devices says "2 Bluetooth adapters", not "2 Bluetooth adapter"
- Where a reading is missing (a disk's temperature, memory voltage, a battery that reports nothing), Silux now says why instead of leaving the field empty

### ⚠️ Known issues

- The password window for updating the helper shows a python3 command
- On some boards, the firmware's boot time shows as several minutes
- Closing Silux right after opening it can crash it if the graphics libraries are slow
- On btrfs, the disk test comes out slightly below fio on random writes and sequential reads
- An 8BitDo Ultimate 2 controller shows as a keyboard
- On KDE, Dolphin may not show the AppImage's icon

## 2026.12.5 (2026-12-04)

### 🐛 Fixed

- The CPU test didn't start in the AppImage

## 2026.12.4 (2026-12-04)

### 🚀 Highlights

- **New CPU test** (experimental): a Rust renderer on all threads and on one, checks every frame and warns if the clock drops
- **Less memory and CPU**: 30 to 56 MB less RAM, and almost no CPU with the window minimized

### ✨ Improved

- The report includes the last CPU test
- Charts slide without gaps
- Home charts show the unit on hover
- A "Saved" notice when you change a setting
- Any text can be copied with the right mouse button
- 13 new Ryzen 8000 CPUs in the table
- The AppImage passes the AppImage catalog's check

### 🐛 Fixed

- Charts no longer empty when you change the theme, density or font
- Charts in °F
- Error in Storage when plugging in or removing a USB stick
- Network when removing a USB adapter
- OpenGL and VA-API with a recent Mesa
- "Kernel errors: none" when they couldn't be read
- Memory maker shown as "JEDEC 0000"
- Board details wrongly removed from the report run as root
- The "Refresh every" figure stuck to the edge of its box

### ⚠️ Known issues

- The password window for updating the helper shows a python3 command
- On some boards, the firmware's boot time shows as several minutes
- Closing Silux right after opening it can crash it if the graphics libraries are slow
- On btrfs, the disk test comes out slightly below fio on random writes and sequential reads
- An 8BitDo Ultimate 2 controller shows as a keyboard
- On KDE, Dolphin may not show the AppImage's icon

> Measured on an Intel Core i5-10400 and an AMD Ryzen 7 5800X3D. The CPU test's score takes the 5800X3D as 1000.

## 2026.12.1 (2026-12-01)

### Highlights

- A Kingston A400 with a Phison controller no longer says "Watch: 6 % left" when it has 94 % left
- Voltage is right on Ryzen CPUs with Zen 4 and Zen 5: a 7800X3D showed 0.294 V instead of 1.25 V

### Improved

- SATA drives show their full model and firmware, no longer cut at 16 and 4 characters
- When a drive reports two wear figures that disagree and there's no telling which is right, Storage says so instead of picking one
- Graphics says why OpenGL, OpenCL or VA-API don't show when they don't answer, and "No OpenCL" when none is installed
- Graphics explains why a dedicated RDNA Radeon has no TFLOPS
- Graphics shows the OverDrive values the card has in force, under "For experts"
- The chipset temperature of AMD 600 and 800 series boards shows on the motherboard, as "Chipset"
- System says it was amdgpu's OverDrive that marked the kernel as out of spec
- A connected output that gets no picture (a TV that's off) is said to be so
- Memory says the board's maximum memory is the BIOS's figure
- Memory warns that the voltage the BIOS reports may not be the real one when the memory runs above the CPU's official maximum

### Fixed

- Why a Radeon throttles: the reasons table wasn't the kernel's, and throttling on temperature showed as "the driver doesn't say why"
- GPU power and voltage are the same on Graphics and Sensors: they were read twice, and at idle gave 15 W and 32 W
- A Radeon's average memory clock was called "Memory (effective)": it's now "Memory (average)", which is what it is
- The memory's SPD no longer blames the board's firmware when there's no bus: it says what is known
- On an AMD, memory controller traffic no longer says only Intel publishes it
- A virtual sound card (Loopback) no longer shows as "on the board" or counts among the sound cards
- A virtual network interface (a VPN) no longer shows a 10 Gb/s link speed
- Asgard drives show their maker
- With a Mesa newer than the AppImage's libraries (built from git, for example), OpenGL and VA-API could be missing from Graphics: the driver loaded the bundled copies, and now loads the system's

### Known issues

- The OpenGL and VA-API fix for a Mesa newer than the AppImage's hasn't been confirmed yet on the PC that reported it
- The password window for updating the helper shows a python3 command instead of saying what it does: that command is Silux's installer
- On some boards the firmware's boot time shows as several minutes
- Closing Silux just as it starts, on a PC whose graphics libraries take long to answer, can make it quit abruptly
- Zen 5 and Zen 5c cores shown apart haven't been seen on a real machine yet: the dump didn't carry that CPUID leaf
- On btrfs, 4K random writes at queue depth 32 come out 12-15 % below fio
- On btrfs, sequential reads at queue depth 8 through io_uring come out 5 % below fio
- On CPUs with two core types or two CCDs, the memory benchmark measures only one
- The memory benchmark's AVX-512 path works but hasn't been checked against other tools yet
- An NVIDIA laptop GPU staying asleep has only been tested on one model
- An 8BitDo Ultimate 2 controller shows as a keyboard on Devices
- On KDE, Dolphin may not show the AppImage's icon

## 2026.11.30 (2026-11-30)

### Highlights

- Permanent permissions work again for anyone who installed or updated the helper with 2026.11.29

### Improved

- If the permissions helper fails as it starts, Silux shows why on Home, in "What happens when you grant permissions" and on Memory, instead of "it closed without answering"

### Fixed

- Permanent permissions work again: the helper installed or updated with 2026.11.29 closed as soon as it started. Silux notices and asks you to reinstall it once, with your password

### Known issues

- The password window for updating the helper shows a python3 command instead of saying what it does: that command is Silux's installer
- On some boards the firmware's boot time shows as several minutes
- Closing Silux just as it starts, on a PC whose graphics libraries take long to answer, can make it quit abruptly
- Zen 5 and Zen 5c cores shown apart haven't been seen on a real machine yet: the dump didn't carry that CPUID leaf
- On btrfs, 4K random writes at queue depth 32 come out 12-15 % below fio
- On btrfs, sequential reads at queue depth 8 through io_uring come out 5 % below fio
- On CPUs with two core types or two CCDs, the memory benchmark measures only one
- The memory benchmark's AVX-512 path works but hasn't been checked against other tools yet
- An NVIDIA laptop GPU staying asleep has only been tested on one model
- On KDE, Dolphin may not show the AppImage's icon

## 2026.11.29 (2026-11-29)

### Highlights

- The permanent permissions helper is safer: it runs with a Python only root can change, and loads nothing from outside
- Radeons before RDNA, AMD's integrated graphics and Intel show their FP32 TFLOPS, marked as calculated; NVIDIA only when its driver gives the official boost clock (or its default application clock), and dedicated RDNA Radeons no longer show them until Silux knows their official boost
- The Radeon 890M: its telemetry, the power of the graphics alone, and Zen 5 and Zen 5c cores shown apart
- Fixes from three reports: a Ryzen AI 9 HX 370 laptop, an i7-6700K with two graphics cards and a Xeon E3-1270 V2

### Improved

- In a short window, the sidebar's rows move a little closer instead of the list scrolling
- The report question in the sidebar fits on one line, "Send your report?", with its × inside
- The telemetry of the Radeon 890M and the other Strix Point integrated GPUs (version 3.0) is read, with the SoC clock
- The Radeon 890M shows its power, the graphics alone, apart from the whole processor's
- AMD processors with two core types (Zen 5 and Zen 5c) show their performance and efficiency cores apart, from what each core says
- When you save or send the report, the file is named after the day and the processor: `silux-report-2026-11-28-ryzen-ai-9-hx-370.md`
- A Radeon's memory shows its Gbps at its top speed too, and the terminal writes it as the window does
- With no monitor connected or no graphics libraries, Graphics says so in a sentence instead of a row of dashes
- An Intel integrated GPU handed to a virtual machine shows in Motherboard with its name and "in the processor"
- NVIDIA and Intel graphics show their FP32 TFLOPS, marked as calculated, with the clock and the formula on hover; on NVIDIA, only with the boost clock the maker declares or the driver's application clock, as its spec sheet
- Radeons before RDNA (RX 400 and 500, Vega) and AMD's integrated graphics show their calculated TFLOPS and fill rates, like the others
- On Hyprland, sway and niri, System shows the desktop's version
- The helper installed for permanent permissions runs with a Python only root can change, and loads nothing from outside; an already installed one asks once to be reinstalled, with your password

### Fixed

- While the sidebar asked about the report, the section list scrolled in windows under about 830 px tall
- The 3408 W and 4090 W limits some boards set when they're removed show as "no limit (removed in the BIOS)", and power no longer gives a percentage of them
- An AMD integrated GPU's temperature was cut off, "shared with the C…": it now says "the CPU's"
- An RX 7600 said its driver doesn't publish its regulators right below one regulator's temperature: it now names only the missing ones
- A graphics card with a single tile, such as a GeForce on nouveau, no longer stretches it across the page
- The names of Motorcomm network cards and Vestel monitors, without the trailing full stop or the company's legal form
- A board slot's name, without the firmware's semicolons
- A battery the firmware doesn't name no longer shows as "standard" by "OEM"
- On Fedora and openSUSE, System counts the packages (RPM) and shows the desktop's version, KDE's, XFCE's and the others' too
- A USB device's maker, without the legal form it writes itself ("MediaTek Inc.")
- Dedicated RDNA Radeons no longer give TFLOPS or fill rates worked out with a clock below AMD's boost: they came out up to 15 % under the spec sheet. Their units stay
- Xeon E3 v2 processors show their codename and package (LGA 1155) instead of asking for permissions to find out
- The report's annex could carry the real name of a network interface with a name of its own (a VPN), which the rest of the report hid
- An Intel without the memory traffic counter no longer reads "Only Intel processors publish it"
- Changing the theme, the text size or the language while the processor test runs no longer loses it: it carries on and its result is saved
- Closing Silux with the password window open no longer makes it quit abruptly

### Known issues

- On some boards the firmware's boot time shows as several minutes
- Closing Silux just as it starts, on a PC whose graphics libraries take long to answer, can make it quit abruptly
- Zen 5 and Zen 5c cores shown apart haven't been seen on a real machine yet: the dump didn't carry that CPUID leaf
- On btrfs, 4K random writes at queue depth 32 come out 12-15 % below fio
- On btrfs, sequential reads at queue depth 8 through io_uring come out 5 % below fio
- On CPUs with two core types or two CCDs, the memory benchmark measures only one
- The memory benchmark's AVX-512 path works but hasn't been checked against other tools yet
- An NVIDIA laptop GPU staying asleep has only been tested on one model
- On KDE, Dolphin may not show the AppImage's icon

## 2026.11.28 (2026-11-28)

### Highlights

- Silux becomes a rolling release: each version is named after the day it comes out, and the latest is the one to use
- Silux tells you when there's a new version: on opening it asks GitHub, sending nothing about your PC, and you can turn it off in Settings
- An accent colour in Settings: amber, blue, green, raspberry or purple, readable in light and dark, and everything changes at once
- "Send my report": it's saved, copied, and UniversoLinux's Discord opens for you to paste it in #silux-app-chat; nothing is sent by itself
- System shows how many packages there are, the desktop's version, failed services and the kernel's errors since boot
- Each drive's health at a glance in Storage, and a list to pick which drive its tiles show
- Devices says what has no driver and, for what it knows, what to install
- Everything grows with the text size in Settings, and changing theme or text size takes half the time
- Fixes from the prueba13 reports: turbo switched off in the BIOS, a GeForce on nouveau, laptops' firmware sensors

### Improved

- Disk and memory benchmark results can be shared as an image: "Copy as image" and "Save…" under the result, without the folder used or the machine's name
- The machine image has the same design as the benchmark ones: the CPU and the GPU as its title, and the version and where to get Silux at the bottom
- The sidebar folds down to its icons with the button next to the logo; hovering names each section, and it stays as you left it
- With "Smooth motion", the open section's mark in the sidebar and the open tab's line in Performance slide to the new one instead of jumping
- Changing theme, density or text size takes half the time: under a second on a desktop
- Accent colour in Settings → Appearance: amber, blue, green, raspberry or purple, each readable in light and dark; everything changes at once, with no restart, and with the blue accent, notices about what can be fixed and the padlocks turn purple so they aren't mistaken for it
- The light theme's amber is a little darker, so the text on main buttons and badges reads better
- Settings only explains the rows where the explanation changes what you pick, in a line or two
- Settings' drop-down lists all take the width of the longest one and line up
- "About Silux" is shorter: third-party licences are folded, Claude is listed as "AI assistant: Claude", and each name in the thanks gets its own badge in the accent colour
- In Storage, the reading, writing and temperature tiles can show a single drive: pick it in the "Drive" list above them or click its row in "Drives", with its chart since Silux opened, and it's remembered
- In Sensors, right-click a sensor to pin it at the top, in its own branch with its device's name; it's remembered
- Each drive's health at a glance on its Storage card (titled with its device and model): "Fine", "Watch" or "Back it up now", with the reason given once and a summary at the top of the drives that need attention, based only on what the drive itself reports or the NVMe spec; on SATA it goes no further than "Watch"
- Devices lists what has no kernel driver (a Wi-Fi card, a USB controller, sound, something plugged in by USB) with its ID and what can be done, and for the ones it knows, the missing driver and package (the Broadcom BCM43142 Wi-Fi); a driver that gets loaded shows up at once
- On a Radeon, Graphics works out the shader and texture units, FP32 TFLOPS and the pixel and texture fill rates, each marked as calculated, with the clock used ("41.3 TFLOPS (calculated at 2.52 GHz)") and its formula on hover
- The disk benchmark has a "Custom" profile: pattern, block size and queue depth of your choice, on one thread; comparisons with the last run and the history only use runs with the same tests
- Buttons, drop-down lists and check boxes use the same text size as the rest of the program on every page and grow with the text size in Settings; a button that doesn't fit wraps onto two lines
- Drop-down lists are as wide as their longest option, with a minimum and a maximum, and no longer stretch across the window
- The report and its annex carry the name and ID of USB devices and cameras (never their serial number), to recognise a fingerprint reader or an infrared camera
- "Check for updates at startup" is on by default, and turns itself on once for anyone who had it off in an earlier version; if you switch it off afterwards, it stays off
- Settings no longer has "Channel": there are no test or stable versions any more, only the latest
- The new-version notice in the sidebar, folded sidebar included, takes you to Settings → Updates, where you press "Update to…"
- "Smooth motion" is on by default
- Changing a setting shows "Setting saved" in the status bar for two seconds
- "Show all instructions" applies at once: only CPU's list is redone, and Settings stays where it was
- About Silux has the community: UniversoLinux on Discord (#silux-app-chat)
- On a Radeon, the memory clock reads the way GPU-Z and TechPowerUp give it, the same on the tile and in Clocks: "2516 MHz · 20.1 Gbps effective"
- A GPU's state says "not held back" or "held back: temperature" instead of "no limits" or "throttling: …"
- With the base clock set by hand, CPU's "Base" row says it was set in the BIOS and what the factory one is
- Whatever a page is missing for lack of permissions comes in one notice with one button, not one per item
- In a narrow window, the disk benchmark's drop-down lists line up in a column
- "Send my report…", in Settings → Sharing and reports: it shows you the report, saves it in your data folder, copies it and opens UniversoLinux's Discord for you to paste or drag it in #silux-app-chat; nothing is sent by itself
- After an update, the sidebar asks once "Will you send us this version's report?"; the × dismisses it until the next version, and a new-version notice comes first
- "Community" in the sidebar, above the version: it opens the Discord; with the sidebar folded, its icon
- The welcome has the accent colour next to the theme, a step that tells what the report holds (without the computer's name or serial numbers) with its button, and "Check for updates at startup" at the end
- Settings opens the data folder (benchmark history, logs and reports) and the settings one
- System shows the installed packages (pacman or dpkg, and Flatpak and Snap), the desktop's version ("KDE Plasma 6.8.3"), access control (SELinux, AppArmor), the time zone, language and region, the load average, failed services and the kernel's errors since boot, grouped with how many times each came up
- System no longer leaves gaps: the vulnerabilities and swap go one above the other, beside the boot
- On Home, each card has the grey icon of the section it leads to next to its title
- Benchmark → Processor looks like Memory and Disk: the options on the left and "Run the benchmark" in the accent colour on the right; each run's "Rename" and "Delete" are in its "⋯" menu
- In Sensors, the "Last minute" column always reaches the edge, also after dragging the others
- In Memory, why the modules' SPD chip can't be read goes in a shorter notice of its own
- In Motherboard, "Above 4G Decoding" is named as the BIOS names it, and explained on hover
- In Graphics, what the driver doesn't give is said in one short sentence per card, without counting items, and a card left empty doesn't show
- An NVIDIA card shows its performance state (P0 to P15) in "Clocks and link"
- A USB device that doesn't write its own name shows the one in usb.ids, or "USB device 046d:c52b"
- Permission notices say what they let Silux read ("The processor's power draw is read with administrator permissions"), without registers or CVEs

### Fixed

- In a narrow window, the section picker ("Stora…") and the status bar text no longer get cut off
- In the disk benchmark, "Where" is as wide as its text asks, up to a limit, instead of the whole window
- In Performance, the drop-down lists, their labels, "Measure writes too" and the history buttons used smaller text than the rest
- With the largest text size in Settings, buttons and drop-down lists stayed their usual size
- In Sensors, the CPU power tooltip said "intel-rapl · rapl/package_w", on a Ryzen too: it now says "The kernel's RAPL (powercap)"
- In Graphics, the line under an Intel integrated GPU's usage or clock came and went as it passed through 0, and the page jumped
- A Ryzen with turbo switched off in the BIOS showed "This processor has no turbo": it now says it's disabled
- With the base clock set by hand in the BIOS, CPU and the machine image gave the kernel's maximum worked out from that base (5.36 GHz on a Ryzen 7 5800X that tops out at 4.7): they no longer give it, and show AMD's base and boost instead
- On nouveau, a GeForce that publishes no sensor at all (an RTX 3070) showed "Temperature: —" under a notice promising the temperature: it now says nouveau doesn't publish it for that card
- Home says why a GPU shows no figures when it's down to its driver (nouveau), instead of showing just its name
- In the terminal, Sensors' categories came out as keys ("cat.temperature") and the GPU's maker with its full company name ("Micro-Star International Co., Ltd. [MSI]")
- An Atheros AR242x Wi-Fi card showed as "Ethernet" in Motherboard's PCIe devices: it declares that class, but it's wireless
- In Sensors, a laptop's firmware sensors showed as a device named after the kernel driver ("dell_smm", "thinkpad", "hp"), with two identical "CPU (dell_smm)": they now hang from the machine, numbered when they share a name, and the chip is named in words ("ACPI", "Dell") only when needed
- A laptop's fan showed as "cpu_fan": it's now "Processor fan"
- Motherboard said "Sensor chip: ASUS" on boards with no Super I/O driver: that was the board's firmware
- A battery that gives no voltage, or an impossible one, showed "0.000 V" or that voltage in Sensors, while Battery said it doesn't give one
- A GeForce of the "Lite Hash Rate" revision carried that in its name: it's now "GeForce RTX 3070 LHR", as NVIDIA sells it
- Thermal throttling counts had no thousands separator and showed "(0.0 s)" when the kernel counts them without their time: now "128,753 on the cores"
- In a SATA drive's diagnostics, the temperature in attribute 194 (and the airflow one, 190) showed as a huge number ("raw 176,094,576,668"): it now reads like smartctl, "28 °C, min 14, max 41"; and 192 has its name, "Unsafe shutdowns"
- An SSD that doesn't report its wear the standard way (a KIOXIA EXCERIA, with attribute 173 at 141 %) said "Life left —": it now says the drive doesn't report it
- An NVIDIA card with no power sensor (a GTX 1050 Ti on driver 535) showed a figure nobody measured: it now says "No sensor" with its limit apart, and "Estimated power" only shows where NVIDIA says the driver works it out, from the RTX 40 series on
- On nouveau, a GeForce showed more memory than it has (8.2 GiB on an 8 GB RTX 3070): the CPU's window into VRAM was counted twice
- On nouveau, Graphics' notice was titled "A driver is missing" on a card that has one: it's now "On nouveau, the open driver", with what NVIDIA's own driver adds
- A Dell's sensors (dell_smm) showed in English in the Spanish interface: "Processor Fan", "Other"
- "Wifi" is now spelt "Wi-Fi" in Motherboard and Devices
- The coloured stripe of notices drew a stepped hook at its corners

### Known issues

- On btrfs, 4K random writes at queue depth 32 come out 12-15 % below fio
- On btrfs, sequential reads at queue depth 8 through io_uring come out 5 % below fio
- On CPUs with two core types or two CCDs, the memory benchmark measures only one
- The memory benchmark's AVX-512 path works but hasn't been checked against other tools yet
- An NVIDIA laptop GPU staying asleep has only been tested on one model
- On KDE, Dolphin may not show the AppImage's icon
- On Fedora and openSUSE, System doesn't count packages or give the desktop's version yet (except GNOME's)
- In a window shorter than about 830 px, the section list scrolls while the report question is in the sidebar
