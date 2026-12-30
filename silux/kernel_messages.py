"""The kernel errors whose words are known, for `kernel_log`: with the whole
message, its text is the kernel's own and only its holes can hold a name.

Each one is the message from its first character to its last, as Linux writes
it (the file it is in, of Linux 6.16 where nothing else is said), and one with
another beginning, another end or another word isn't it. A hole says what may
be in it, and what it is worth if it isn't that:

    {device}  a device by the exact form of its name, or its driver's; if not, «…»
    {driver}  one of `kernel_log`'s; if not, «…»
    {n}       a number, in tens or «0x…», and nothing else
    {x}       up to eight hexadecimal digits: a register, an address in a card
    {long}    a hardware error's register, of up to sixteen
    {flags}   what that register says, by its short words: «UE|MiscV|PCC»
    {error}   «-ENOMEM» or ACPICA's «AE_NOT_FOUND»
    {acpi}    a name in the firmware's tables: capitals and digits, by four
    {where}   ACPICA's own place: «(20251212/psargs-365)»
    {a|b}     one of those words
    {…}       anything: always «…»

They are the messages the machines of the suite and the reports received have
had, and those that go with one of them in the kernel's code, as the ones its
NVMe driver has; no more:
another one goes by who wrote it. The ones that aren't a
fault are in `harmless_errors`, and stay as they are.
"""

KNOWN = r"""
# arch/x86/kernel/cpu/feat_ctl.c, apic/apic.c
x86/cpu: VMX (outside TXT) disabled by BIOS
[Firmware Bug]: TSC_DEADLINE disabled due to Errata; please update microcode to version: {n} (or later)
# arch/x86/kvm: svm/svm.c, vmx/vmx.c, x86.h
kvm_amd: SVM not supported by CPU {n}
kvm_intel: VMX not supported by CPU {n}
kvm [{n}]: vcpu{n}, guest rIP: {…} Unhandled WRMSR({n}) = {n}
# kernel/module/main.c, kernel/sched/ext.c
Module {…} is blacklisted
Invalid ELF header magic: != \x7fELF
sched_ext: Failed to register kfunc sets ({n})
# drivers/base/dd.c
{driver} {device}: probe with driver {driver} failed with error {n}
# lib/devres.c, __devm_ioremap_resource(), of Linux 7.0 and, without the error, up to 6.9
{driver} {device}: error {error}: can't request region for resource {…}
{driver} {device}: can't request region for resource {…}
# drivers/char/tpm/tpm_crb.c, crb_fixup_cmd_size(), of Linux 7.0
tpm_crb {device}: [Firmware Bug]: ACPI region does not cover the entire command/response buffer. {…}
# security/integrity: digsig.c, ima/ima_crypto.c
integrity: Problem loading X.509 certificate {n}
ima: Error Communicating to TPM chip

# drivers/acpi/acpica: utprefix.c and uterror.c, psparse.c, psobject.c, dspkginit.c, dsopcode.c,
# exoparg2.c, evregion.c, exfldio.c
ACPI BIOS Error (bug): Could not resolve symbol [{acpi}], {error} {where}
ACPI BIOS Error (bug): Failure creating named object [{acpi}], {error} {where}
ACPI BIOS Error (bug): Attempt to CreateField of length zero {where}
ACPI BIOS Error (bug): {error}, Index ({n}) is beyond end of object (length {n}) {where}
ACPI BIOS Error (bug): {error}, Field [{acpi}] at bit offset/length {n}/{n} exceeds size of target Buffer ({n} bits) {where}
ACPI Error: Aborting method {acpi} due to previous error ({error}) {where}
ACPI Error: {error}, During name lookup/catalog {where}
ACPI Error: {error}, While resolving a named reference package element - {acpi} {where}
ACPI Error: No handler for Region [{acpi}] ({…}) [{SystemMemory|SystemIO|PCI_Config|EmbeddedControl|SMBus|SystemCMOS|PCIBARTarget|IPMI|GeneralPurposeIo|GenericSerialBus|PCC}] {where}
ACPI Error: Region {SystemMemory|SystemIO|PCI_Config|EmbeddedControl|SMBus|SystemCMOS|PCIBARTarget|IPMI|GeneralPurposeIo|GenericSerialBus|PCC} (ID={n}) has no handler {where}
# drivers/acpi: acpi_processor.c, platform_profile.c; drivers/pnp/pnpacpi/rsparser.c
acpi {device}: Failed to get unique processor _UID ({n})
faux_driver {…}: platform_profile probe failed
pnp {device}: can't evaluate {_CRS|_PRS}: {n}
# drivers/iommu: intel/dmar.c, amd/iommu.c
DMAR: DRHD: handling fault status reg {n}
DMAR: [{DMA Read|DMA Write|DMA Read NO_PASID|DMA Write NO_PASID}] Request device [{device}] fault addr {…} [fault reason {n}] {…}
platform {device}: AMD-Vi: [Firmware Bug]: No ACPI device matched UID, but {n} {device|devices} matched HID.

# drivers/edac/mce_amd.c
[Hardware Error]: {System Fatal error|Uncorrected, software restartable error|Uncorrected, software containable error|Corrected error, no action required|Deferred error, no action required}.
[Hardware Error]: CPU:{n} ({x}:{x}:{x}) MC{n}_STATUS[{flags}]: {long}
[Hardware Error]: Error Addr: {long}
[Hardware Error]: IPID: {long}, Syndrome: {long}
[Hardware Error]: IPID: {long}
[Hardware Error]: Bank {n} is reserved.
[Hardware Error]: cache level: {RESV|L1|L2|L3/GEN}, tx: {INSN|DATA|GEN|RESV}

# drivers/usb/core: generic.c, hub.c; drivers/usb/serial/ch341.c; drivers/usb/host/xhci.c
usb {device}: can't set config #{n}, error {n}
usb {device}: device not accepting address {n}, error {n}
usb {device}: device descriptor read/{64|8|all}, error {n}
usb {device}: unable to enumerate USB device
usb {device}: failed to send control message: {n}
xhci_hcd {device}: ERROR: unexpected setup {address|context} command completion code {n}.
# sound/usb/clock.c
usb {device}: {n}:{n}: cannot get freq at ep {n}
usb {device}: {n}:{n}: cannot set freq {n} to ep {n}
# drivers/hid: usbhid/hid-core.c, hid-logitech-dj.c, hid-steam.c, hid-multitouch.c;
# drivers/input: misc/powermate.c, serio/i8042.c
usbhid {device}: can't add hid device: {n}
logitech-djreceiver {device}: logi_dj_recv_query_paired_devices error:{n}
hid-steam {device}: steam_register:steam_get_attributes failed with error {n}
hid-multitouch {device}: Returned feature report did not match the request
powermate {device}: powermate_irq - usb_submit_urb failed with result: {n}
i8042: Can't read CTR while initializing i8042
# drivers/bluetooth: btintel.c, btbcm.c; net/bluetooth: hci_core.c, hci_sync.c
Bluetooth: {device}: No support for _PRR ACPI method
Bluetooth: {device}: BCM: firmware Patch file not found, tried:
Bluetooth: {device}: BCM: '{…}'
Bluetooth: {device}: {ACL|SCO|ISO} packet for unknown connection handle {n}
Bluetooth: {device}: command {n} tx timeout
Bluetooth: {device}: Opcode {n} failed: {n}
# drivers/net/wireless: ath/ath9k/mac.c and hw.c, realtek/rtw88/tx.c
ath: {device}: RX failed to go idle in {n} ms RXSM={n}
ath: {device}: Could not kill baseband RX
{driver} {device}: failed to write TX skb to HCI
{driver} {device}: failed to pusk skb, ret {n}

# sound/hda: hda_controller.c, hda_intel.c, hdac_controller.c; sound/soc/amd/acp/acp-legacy-common.c
snd_hda_intel {device}: no codecs found!
snd_hda_intel {device}: no codecs initialized
snd_hda_intel {device}: CORB reset timeout#{n}, CORBRP = {n}
platform {…}: warning: No matching ASoC machine driver found
# drivers/i2c: busses/i2c-designware-common.c, i2c-core-base.c; drivers/spi/spi.c; drivers/iio/light/opt3001.c
i2c_designware {device}: i2c_dw_handle_tx_abort: {lost arbitration|data not acknowledged|slave address not acknowledged (7bit mode)|trying to use disabled adapter}
i2c {device}: adapter quirk: {msg too long|no zero length} (addr {n}, size {n}, {read|write})
spi_master {device}: failed to transfer one message from queue
opt3001 {device}: failed to read register {x}
opt3001 {device}: error {error}: failed to read register {x}
# drivers/nvme/host: core.c, pci.c, of Linux 7.0. A disk's NQN has its serial number in it, and what
# follows a command's result can be a program's: neither is ever said
{device}: {…}({n}) @ LBA {n}, {n} blocks, {…} (sct {n} / sc {n}) {…}
{device}: {…}({n}), {…} (sct {n} / sc {n}) {…}
nvme {device}: Device not ready; aborting {initialisation|reset|shutdown}, CSTS={n}
nvme {device}: Could not set queue count ({n})
nvme {device}: Reading {CAP|CRTO|VS} failed ({n})
nvme {device}: Identify Controller failed ({n})
nvme {device}: Minimum device page size {n} too large for host ({n})
nvme {device}: failed to set APST feature ({n})
nvme {device}: failed to register subsystem device.
nvme {device}: failed to create sysfs link from subsystem.
nvme {device}: Subsystem does not support multiple controllers
nvme {device}: Duplicate cntlid {n} with {device}, subsys {…}, rejecting
nvme {device}: ignoring nsid {n} because of duplicate IDs
nvme {device}: clearing duplicate IDs for nsid {n}
nvme {device}: use of /dev/disk/by-id/ may cause data corruption
nvme {device}: duplicate IDs in subsystem for nsid {n}
nvme {device}: Duplicate unshared namespace {n}
nvme {device}: IDs don't match for shared namespace {n}
nvme {device}: identifiers changed for nsid {n}
nvme {device}: detected PM1725 NVMe controller, set queue depth={n}
nvme {device}: Incorrectly formed request for payload:{n} nents:{n}
nvme {device}: VID:DID {x}:{x} model:{…} firmware:{…}
# drivers/pci: pcie/aer.c, pci.c, of Linux 7.0, signed by the driver of the device that has the error
{driver} {device}: {PCIe|CXL} Bus Error: severity={Uncorrectable (Non-Fatal)|Uncorrectable (Fatal)|Correctable}, type={Physical Layer|Data Link Layer|Transaction Layer}, ({Receiver ID|Requester ID|Completer ID|Transmitter ID})
{driver} {device}: {PCIe|CXL} Bus Error: severity={Uncorrectable (Non-Fatal)|Uncorrectable (Fatal)|Correctable}, type=Inaccessible, (Unregistered Agent ID)
{driver} {device}:   device [{x}:{x}] error status/mask={x}/{x}
{driver} {device}:    [{n}] {Undefined|DLP|SDES|TLP|FCP|CmpltTO|CmpltAbrt|UnxCmplt|RxOF|MalfTLP|ECRC|UnsupReq|ACSViol|UncorrIntErr|BlockedTLP|AtomicOpBlocked|TLPBlockedErr|PoisonTLPBlocked|DMWrReqBlocked|IDECheck|MisIDETLP|TLPXlatBlocked} {…}
{driver} {device}:    [ {n}] {Undefined|DLP|SDES} {…}
{driver} {device}:   TLP Header: {…}
{driver} {device}: Unable to change power state from {error|D0|D1|D2|D3hot|D3cold|unknown} to {D0|D1|D2|D3hot|D3cold}, device inaccessible
# drivers/pci/hotplug/shpchp_core.c
shpchp {device}: pci_hp_register failed with error {n}
shpchp {device}: Slot initialization failed
# drivers/thermal/thermal_core.c, drivers/cpufreq: cpufreq.c, amd-pstate.c; drivers/platform/x86/hp
thermal {device}: Unable to get temperature, disabling!
thermal {device}: Disabled thermal zone with critical trip point
cpufreq: cpufreq_boost_trigger_state: Cannot {enable|disable} BOOST
cpufreq: store_boost: Cannot {enable|disable} BOOST!
amd_pstate: failed to register with return {n}
hp_bioscfg: Unable to set BIOS settings on HP systems

# block/blk-mq.c, with block/blk-core.c's kinds and operations; block/partitions/ldm.c; mm/page_io.c
{I/O|critical medium|critical target|critical space allocation|reservation conflict|timeout|recoverable transport|protection|device offline|device resource|kernel resource|operation not supported} error, dev {device}, sector {n} op {n}:({READ|WRITE|FLUSH|DISCARD|SECURE_ERASE|WRITE_ZEROES|DRV_IN|DRV_OUT}) flags {n} phys_seg {n} prio class {n}
ldm_parse_tocblock(): Cannot find TOCBLOCK, database may be corrupt.
Write-error on swap-device ({n}:{n}:{n})
# fs/btrfs/volumes.c: a disk that is missing; fs/nfs/nfs4state.c
BTRFS {error|warning} (device {device}): devid {n} uuid {…} is missing
nfs4_schedule_state_manager: kthread_run: {n}

# drivers/gpu/drm/amd: amdgpu/amdgpu_drv.c and amdgpu_amdkfd_gpuvm.c, amdgpu_dm/amdgpu_dm_plane.c (7.3),
# display/dc/link/protocols/link_dp_training.c; drivers/accel/amdxdna/aie2_pci.c
amdgpu: Overdrive is enabled, please disable it before reporting any bugs unrelated to overdrive.
amdgpu: Failed to reserve buffers in ttm.
amdgpu {device}: {…} pin failed
amdgpu {device}: [drm] *ERROR* Unsupported screen format {…} {little|big}-endian ({n})
amdgpu {device}: [drm] *ERROR* dpcd_set_link_settings:{n}: core_link_write_dpcd ({DP_DOWNSPREAD_CTRL|DP_LANE_COUNT_SET|DP_LINK_BW_SET|DP_LINK_RATE_SET}) failed
[drm:amdgpu_dm_plane_helper_prepare_fb [amdgpu]] *ERROR* Failed to pin framebuffer: {error}
[drm:amdgpu_dm_plane_helper_prepare_fb [amdgpu]] *ERROR* Failed to pin framebuffer with error {n}
amdxdna {device}: [drm] *ERROR* aie2_get_info: Not supported request parameter {n}
# drivers/gpu/drm/nouveau: nouveau_chan.c, nouveau_connector.c, nvkm/core/subdev.c, nvkm/engine/gr/nv50.c,
# nvkm/engine/disp; the «firmware» ones, Debian's patch to drivers/base/firmware_loader
nouveau {device}: {…}: channel failed to initialise, {n}
nouveau {device}: drm: DDC responded, but no EDID for {device}
nouveau {device}: drm: [{…}] [LOAD_DETECT data:{x}] load:{x} (ret:{n})
nouveau {device}: {vp|bsp|msvld|msppp|mspdec|sec2|gr|ce|pmu|acr}: init failed, {n}
nouveau {device}: {msvld|msppp|mspdec|gr}: unable to load firmware data
nouveau {device}: gr: TRAP_PROP - TP {n} - {x} [{…}] - Address {…}
nouveau {device}: gr: TRAP_PROP - TP {n} - e0c: {x}, e18: {x}, e1c: {x}, e20: {x}, e24: {x}
nouveau {device}: gr: {x} [{…}] ch {n} [{…}] subc {n} class {x} mthd {x} data {x}
nouveau {device}: firmware: failed to load {…} ({n})
firmware_class: See https://wiki.debian.org/Firmware for information about missing firmware
# NVIDIA's open-gpu-kernel-modules 620: nvidia-drm/nvidia-drm-modeset.c, src/nvidia (nv.c, osapi.c)
NVRM: loading NVIDIA UNIX Open Kernel Module for {x86_64|aarch64}  {…}
NVRM: GPU at PCI:{device}: {…}
NVRM: Xid (PCI:{device}): {n}, {…}
[drm:nv_drm_atomic_commit [nvidia_drm]] *ERROR* [nvidia-drm] [GPU ID {n}] Flip event timeout on head {n}
"""
