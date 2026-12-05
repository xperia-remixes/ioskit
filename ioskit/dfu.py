import re
import time
from dataclasses import dataclass

from . import chips
from .ui import launcher
from .usb import lookup

NORMAL = "NORMAL"
RECOVERY = "RECOVERY"
DFU = "DFU"

LABELS = {
    NORMAL: "normal (iOS running)",
    RECOVERY: "Recovery (iBoot)",
    DFU: "DFU (iBSS)",
}

HOME_CHIPS = (0x8960, 0x7000, 0x7001, 0x8000, 0x8001, 0x8003, 0x8010, 0x8011)

HOST_HINTS = (
    ("mode", "recovery and DFU are read without unlocking"),
    ("cable", "a data cable in a direct port, not a charge-only one or a hub"),
    ("usbmuxd", "a booted phone needs it: sudo systemctl enable --now usbmuxd"),
    ("udev", "replug the phone after installing, so the new rules apply"),
)


def ecid_number(text):
    if not text:
        return None
    found = re.search(r"0x([0-9a-f]+)", text.strip().lower())
    if not found:
        return None
    return int(found.group(1), 16)


def host_hints(console):
    console.rows([(label, detail) for label, detail in HOST_HINTS], label_width=8)


@dataclass(frozen=True)
class Report:
    mode: str | None = None
    source: str | None = None

    def label(self):
        if self.mode is None:
            return "no phone"
        return f"{LABELS[self.mode]} over {self.source}"


@dataclass(frozen=True)
class Buttons:
    hold: str
    release: str
    keep: str


@dataclass(frozen=True)
class Target:
    udid: str | None
    mode: str
    model: str | None
    cpid: int | None
    board: str | None


VOLUME_BUTTONS = Buttons("volume down + side button", "side button", "volume down button")
HOME_BUTTONS = Buttons("home + power button", "power button", "home button")


def buttons_for(cpid, board=None, model=None):
    if cpid is None:
        return None
    if cpid in HOME_CHIPS and not chips.volume_down_dfu(cpid, board, model):
        return HOME_BUTTONS
    return VOLUME_BUTTONS


class Detector:
    def __init__(self, usb):
        self.usb = usb

    def current(self):
        boot = self.usb.boot_device()
        if boot is not None:
            mode = DFU if (lookup(boot.boot, "MODE") or "").upper() == "DFU" else RECOVERY
            return Report(mode, "irecovery")
        if self.usb.normal_devices():
            return Report(NORMAL, "usbmuxd")
        seen = self.usb.visible_modes()
        if seen:
            for mode in (DFU, RECOVERY, NORMAL):
                if mode in seen:
                    return Report(mode, "lsusb")
        return Report()

    def wait(self, wanted, seconds=8.0, step=0.5):
        wanted = (wanted,) if isinstance(wanted, str) else tuple(wanted)
        deadline = time.monotonic() + seconds
        while True:
            report = self.current()
            if report.mode in wanted:
                return report
            if time.monotonic() >= deadline:
                return None
            time.sleep(step)

    def watch(self, seconds, step=1.0, callback=None):
        seen = "?"
        deadline = time.monotonic() + seconds
        while True:
            report = self.current()
            if report.mode != seen:
                seen = report.mode
                if callback is not None:
                    callback(report)
            if time.monotonic() >= deadline:
                return report
            time.sleep(step)


class Dfu:
    def __init__(self, console, usb, programs):
        self.console = console
        self.usb = usb
        self.programs = programs
        self.detector = Detector(usb)

    def mode(self):
        return self.detector.current().mode

    def find(self, udid=None):
        devices = self.usb.normal_devices()
        if udid:
            matching = [
                device
                for device in devices
                if device.udid and device.udid.lower() == udid.lower()
            ]
            if matching:
                return self.normal_target(matching[0]), None
            if devices or self.usb.boot_device() is not None:
                return None, "udid"
            return None, "none"
        boot = self.usb.boot_device()
        if boot is not None:
            return self.boot_target(boot), None
        if not devices:
            return None, "none"
        return self.normal_target(devices[0]), None

    def boot_target(self, boot):
        values = boot.boot
        mode = DFU if (lookup(values, "MODE") or "").upper() == "DFU" else RECOVERY
        return Target(
            None,
            mode,
            lookup(values, "PRODUCT"),
            chips.parse_cpid(lookup(values, "CPID")),
            chips.parse_cpid(lookup(values, "BDID")),
        )

    def normal_target(self, device):
        return Target(
            device.udid,
            NORMAL,
            lookup(device.info, "ProductType"),
            chips.decimal_cpid(lookup(device.info, "ChipID")),
            lookup(device.info, "HardwareModel"),
        )

    def mismatch(self, udid):
        report = self.detector.current()
        self.console.fail(f"no booted phone has UDID {udid}")
        if report.mode in (RECOVERY, DFU):
            self.console.say(f"there's a phone in {LABELS[report.mode]}, and it reports no UDID")
            self.console.say("--udid only matches a booted phone; unplug the others, or leave it off")
        else:
            self.console.say("a booted phone on USB has a different UDID")
            self.console.say(f"run {launcher()} device to see the UDIDs it reports")
        return 1

    def recovery_steps(self):
        self.console.heading("recovery mode")
        self.console.say("iBoot is running, and the screen shows the connect-to-computer graphic")
        self.console.blank()
        self.console.table(
            [
                ("iPhone 8 and later", "press and release Volume Up, press and release Volume Down, then hold Side until the graphic appears"),
                ("iPhone 7 / 7 Plus", "hold Volume Down and Side together until the graphic appears"),
                ("iPhone 6s and earlier", "hold Home and Side (or Top) together until the graphic appears"),
            ],
            label_width=21,
        )
        self.console.blank()
        self.console.say("with the phone booted, guide dfu moves it to recovery over usbmuxd")

    def table(self):
        self.console.table(
            [
                ("iPhone 8 and later", "hold Volume Down + Side for 4 seconds, release Side and keep Volume Down for 10 seconds"),
                ("iPhone 7 / 7 Plus", "hold Volume Down + Side for 4 seconds, release Side and keep Volume Down for 10 seconds"),
                ("iPhone 6s and earlier", "hold Home + Side (or Top) for 4 seconds, release Side (or Top) and keep Home for 10 seconds"),
            ],
            label_width=21,
        )
        self.console.blank()
        self.console.say("the screen has to stay black the whole time")
        self.console.say("if the Apple logo appears, start again")

    def manual(self, udid=None, title=True):
        if title:
            self.console.heading("DFU mode")
        self.console.say("the screen stays black, and iBoot isn't running")
        target, problem = self.find(udid)
        buttons = None
        if target is None:
            if problem == "udid":
                return self.mismatch(udid)
            self.console.fail("no phone showed up over USB")
            self.console.say("connect it, unlock it, tap Trust once, then run this again")
        else:
            buttons = buttons_for(target.cpid, target.board, target.model)
        if buttons is not None:
            self.console.blank()
            self.console.rows(
                [
                    ("this phone", target.model or "unknown"),
                    ("hold", f"{buttons.hold} for 4 seconds"),
                    ("then", f"release the {buttons.release} and keep the {buttons.keep} for 10"),
                ],
                label_width=12,
            )
        self.console.blank()
        self.table()
        self.console.blank()
        self.console.say(f"in a terminal, {launcher()} guide dfu counts for you")
        self.console.say(f"watch the mode with: {launcher()} detect --watch")
        return 0

    def ask_buttons(self):
        self.console.say("which button set does this phone have?")
        self.console.rows(
            [
                ("1.", "volume down + side button (iPhone 7 and later)"),
                ("2.", "home + power button (iPhone 6s and earlier; most iPads)"),
            ],
            label_width=3,
        )
        answer = (self.console.ask("pick one by number [1]:") or "").strip() or "1"
        if answer == "1":
            return VOLUME_BUTTONS
        if answer == "2":
            return HOME_BUTTONS
        self.console.fail(f"that's not one of the choices: {answer}")
        return None

    def missing(self, udid=None):
        report = self.detector.current()
        if report.mode in (RECOVERY, DFU):
            if udid:
                self.console.fail(f"no booted phone has UDID {udid}")
                self.console.say("the phone here is in recovery or DFU, and it reports no UDID")
                self.console.blank()
            self.console.fail(f"USB sees {report.label()}, but the phone tools didn't answer")
            self.console.rows(
                [
                    ("irecovery", self.usb.tool("irecovery") or "missing"),
                    ("usbmuxd", "not needed here"),
                    ("unlock", "not needed here"),
                ],
                label_width=9,
            )
            self.console.blank()
            self.console.say(f"run: {launcher()} install-dependencies")
            self.console.say(f"and watch it with: {launcher()} detect --watch")
            return 1

        self.console.fail("no phone showed up over USB")
        if udid:
            self.console.say(f"no booted phone has UDID {udid} either")
        host_hints(self.console)
        self.console.blank()
        self.console.say(f"run: {launcher()} diagnose")
        self.console.say(f"when the phone shows up, enter recovery by hand, then run guide dfu again")
        return 1

    def recovery(self, target):
        devices = self.usb.normal_devices()
        if len(devices) > 1 and not target.udid:
            self.console.fail("more than one phone is connected; pass --udid")
            return False
        if not target.udid:
            self.console.fail("this phone has no UDID")
            return False
        expected = ecid_number(self.usb.ecid(target.udid))
        if self.usb.paired(target.udid) is False:
            self.console.say("pairing now; tap Trust on the phone")
            if self.usb.pair(target.udid) not in (0, None):
                self.console.warn("pairing didn't finish")
        entered = self.usb.enter_recovery(target.udid)
        if entered is None:
            self.console.fail("ideviceenterrecovery is missing")
            self.console.say(f"run: {launcher()} install-dependencies")
            return False
        if not entered:
            self.console.fail("ideviceenterrecovery failed")
            self.console.say("unlock the phone, tap Trust, then run guide dfu again")
            return False
        report = self.detector.wait((RECOVERY,), 15)
        if report is None:
            self.console.warn("the command ran, but USB still shows no recovery")
            self.console.say(f"check it with: {launcher()} detect --watch")
            return False
        boot = self.usb.boot_device()
        if boot is not None:
            seen = ecid_number(lookup(boot.boot, "ECID"))
            if expected is not None and seen is not None and seen != expected:
                self.console.fail("a different phone switched to recovery")
                self.console.say(f"this phone has ECID 0x{expected:X}, USB shows 0x{seen:X}")
                self.console.say("disconnect the other phones, then run guide dfu again")
                return False
            model = lookup(boot.boot, "PRODUCT")
            if target.model and model and model != target.model:
                self.console.fail(f"a {model} switched to recovery, not a {target.model}")
                self.console.say("unplug the other phones, then run guide dfu again")
                return False
        self.console.ok(f"detector: {report.label()}")
        return True

    def reset(self):
        executable = self.usb.tool("irecovery")
        if not executable:
            self.console.warn("irecovery is missing, so the reset can't be sent")
            return False
        result = self.programs.run([executable, "-c", "reset"])
        if result.code != 0:
            self.console.warn("the reset failed; if the phone didn't move, run guide dfu again")
            return False
        return True

    def run(self, udid=None):
        self.console.heading("DFU mode")
        self.console.say("the screen stays black, and iBoot isn't running")
        self.console.blank()

        report = self.detector.current()
        if report.mode == DFU and udid is None:
            self.console.ok(f"detector: {report.label()}")
            self.console.say("the phone is already in DFU; no buttons needed")
            return 0

        if not self.console.interactive():
            code = self.manual(udid, title=False)
            if code != 0:
                return code
            self.console.blank()
            self.console.say("run this again in a terminal for the live countdown")
            return 0

        target, problem = self.find(udid)
        if target is None:
            if problem == "udid":
                return self.mismatch(udid)
            return self.missing(udid)

        buttons = buttons_for(target.cpid, target.board, target.model)
        if buttons is None:
            self.console.rows(
                [("model", target.model or "unknown"), ("chip", "not reported over USB")],
                label_width=7,
            )
            self.console.blank()
            buttons = self.ask_buttons()
            if buttons is None:
                return 1

        if target.mode == NORMAL:
            self.console.say("switching the phone to recovery over usbmuxd; no buttons needed")
            self.console.say("this doesn't erase anything; iBoot just reboots")
            self.console.blank()
            if not self.recovery(target):
                self.console.blank()
                self.recovery_steps()
                self.console.say(f"when the graphic appears, run: {launcher()} guide dfu")
                return 1
        report = self.detector.current()
        self.console.rows(
            [
                ("detector", report.label()),
                ("model", target.model or "unknown"),
                ("chip", chips.name_of(target.cpid)),
                ("hold", buttons.hold),
                ("then", f"release the {buttons.release} and keep the {buttons.keep}"),
            ],
            label_width=9,
        )
        self.console.blank()
        self.console.say("keep the phone connected; the countdown starts on Enter")
        self.console.blank()
        if not self.console.enter("Press Enter when ready for DFU"):
            self.console.warn("no Enter came, so here are the steps in print")
            self.console.blank()
            self.manual(udid)
            return 0
        self.console.blank()

        self.console.countdown(f"hold {buttons.hold}", 4, at=2, action=self.reset)
        self.console.blank()
        self.console.say(f"now release the {buttons.release} but keep holding the {buttons.keep}")
        self.console.blank()
        self.console.countdown(f"keep holding {buttons.keep}", 10)
        self.console.blank()

        checked = self.detector.wait((DFU,), 8)
        if checked is not None:
            self.console.ok(f"detector: {checked.label()}")
            self.console.say("the phone is waiting in DFU; start a backend when you're ready")
            return 0
        self.console.fail("the phone didn't show up in DFU")
        self.console.say("if the Apple logo showed up, the countdown started too late; try again")
        self.console.say(f"watch the mode with: {launcher()} detect --watch")
        return 1
