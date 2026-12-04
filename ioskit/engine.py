import time
from dataclasses import dataclass, field

from . import chips
from .chips import CHECKM8, UNSUPPORTED, USBLITER8
from .dfu import DFU, LABELS, NORMAL, RECOVERY, Dfu
from .installer import Installer
from .jailbreaks import NAMES as BACKENDS, Jailbreaks
from .programs import Programs
from .sideload import Sideloader
from .ui import launcher
from .usb import Usb, lookup


@dataclass(frozen=True)
class Request:
    action: str
    options: dict = field(default_factory=dict)

    def text(self, name):
        value = self.options.get(name)
        return str(value) if value else None

    def flag(self, name):
        return bool(self.options.get(name))

    def number(self, name, default=None):
        value = self.options.get(name)
        if value is None:
            return default
        try:
            return int(value)
        except (TypeError, ValueError):
            return default


def checkra1n_ios(version):
    if not version:
        return True
    try:
        major, minor = (int(part) for part in version.split(".")[:2])
    except ValueError:
        return True
    return (major, minor) <= (14, 8)


class Engine:
    def __init__(self, console):
        self.console = console
        self.programs = Programs()
        self.usb = Usb(self.programs)
        self.installer = Installer(console, self.programs, self.usb)
        self.sideloader = Sideloader(console, self.programs, self.usb)
        self.jailbreaks = Jailbreaks(console, self.programs)
        self.dfu = Dfu(console, self.usb, self.programs)
        self.routes = {
            "install-dependencies": self.install_dependencies,
            "install": self.install,
            "launch": self.launch,
            "device": self.device,
            "detect": self.detect,
            "diagnose": self.diagnose,
            "compatibility": self.compatibility,
            "guide": self.guide,
            "usbliter8": self.usbliter8,
            "sideload": self.sideload,
            "run": self.launch,
        }

    def handle(self, request):
        route = self.routes.get(request.action)
        if route is None:
            self.console.fail(f"unknown request: {request.action}")
            return 2
        return route(request)

    def install_dependencies(self, request):
        return self.installer.install()

    def install(self, request):
        backend = request.text("backend")
        if not backend:
            self.console.fail("missing the backend")
            return 2
        return self.jailbreaks.install(backend)

    def launch(self, request):
        backend = request.text("backend")
        if backend is None:
            backend = self.pick_backend()
        if backend is None:
            return 1
        if backend not in BACKENDS:
            self.console.fail(f"unknown backend: {backend}")
            return 2

        if not self.jailbreaks.installed(backend):
            self.console.warn(f"{backend} is not installed")
            if not self.console.interactive():
                self.console.say(f"run: {launcher()} install {backend}")
                return 2
            self.console.say("it is installed first, then launched")
            code = self.jailbreaks.install(backend)
            if code != 0 or not self.jailbreaks.installed(backend):
                return code or 2
            self.console.blank()

        if backend == "checkra1n":
            version = self.normal_version()
            if version and not checkra1n_ios(version):
                self.console.fail(
                    f"checkra1n supports iOS 14.8.1 or older; this phone reports {version}"
                )
                self.console.say("use palera1n on iOS 15 or newer")
                return 2
        if backend == "palera1n":
            state = self.passcode_state()
            if state:
                self.console.fail("palera1n needs the passcode off on A11")
                self.console.say("disable the passcode, then run it again")
                return 2
            if state is None and self.usb.normal_devices():
                self.console.warn("could not read whether the passcode is off")
            if self.dfu.mode() == NORMAL:
                self.console.say("palera1n needs the phone in DFU first")
                answer = self.console.ask("run the DFU guide now? [Y/n]:") if self.console.interactive() else None
                if answer is None:
                    self.console.say(f"run it first: {launcher()} guide dfu")
                elif answer.strip().lower() not in ("n", "no"):
                    code = self.dfu.run()
                    if code != 0:
                        return code
                    self.console.blank()
        return self.jailbreaks.run(backend)

    def pick_backend(self):
        self.console.heading("launch a backend")
        self.console.say("a backend that is not installed is installed first")
        self.console.blank()
        for index, name in enumerate(BACKENDS, start=1):
            state = "installed" if self.jailbreaks.installed(name) else "not installed"
            self.console.say(f"  {index}. {name:<13} {state}")
        self.console.blank()
        if not self.console.interactive():
            self.console.say(f"pick one, then run: {launcher()} launch <backend>")
            return None
        answer = self.console.ask("pick a backend by number [1]:").strip()
        if not answer:
            return BACKENDS[0]
        if not answer.isdigit() or not 1 <= int(answer) <= len(BACKENDS):
            self.console.fail(f"not in the list: {answer}")
            return None
        return BACKENDS[int(answer) - 1]

    def device(self, request):
        udid = request.text("udid")
        boot = self.usb.boot_device()
        devices = self.usb.normal_devices()

        if udid:
            matching = [
                device
                for device in devices
                if device.udid and device.udid.lower() == udid.lower()
            ]
            if not matching:
                if boot is not None:
                    mode = (lookup(boot.boot, "MODE") or "").upper()
                    label = LABELS[DFU if mode == "DFU" else RECOVERY]
                    self.console.fail(f"no normal-mode device with UDID {udid}")
                    self.console.say(f"a phone is in {label}; --udid picks a booted phone")
                    self.console.blank()
                    self.boot_device(boot)
                    return 1
                return self.no_device()
            devices = matching
            boot = None

        if not devices and boot is None:
            return self.no_device()

        for index, device in enumerate(devices, start=1):
            self.normal_device(device)
            if index < len(devices) or boot is not None:
                self.console.blank()
        if boot is not None:
            self.boot_device(boot)
        return 0

    def no_device(self):
        self.console.heading("device")
        report = self.dfu.detector.current()
        if report.mode == NORMAL:
            self.console.fail(f"USB reports {report.label()} but ideviceinfo did not answer")
            self.console.rows(
                [
                    ("ideviceinfo", self.usb.tool("ideviceinfo") or "missing"),
                    ("usbmuxd", "a booted phone needs it"),
                    ("pairing", "unlock the phone and tap Trust once"),
                ],
                label_width=11,
            )
            self.console.blank()
            self.console.say(f"run: {launcher()} install-dependencies")
            self.console.say("then: sudo systemctl enable --now usbmuxd")
            return 1

        if report.mode in (RECOVERY, DFU):
            self.console.fail(f"USB reports {report.label()} but the phone tools did not answer")
            self.console.rows(
                [
                    ("irecovery", self.usb.tool("irecovery") or "missing"),
                    ("usbmuxd", "not needed for recovery or DFU"),
                    ("unlock", "not needed for recovery or DFU"),
                ],
                label_width=9,
            )
            self.console.blank()
            self.console.say(f"run: {launcher()} install-dependencies")
            self.console.say(f"and watch it with: {launcher()} detect --watch")
            return 1

        if not self.usb.has_tools():
            self.console.fail("no USB tools installed")
            self.console.say(f"run: {launcher()} install-dependencies")
            return 2

        self.console.fail("no device found")
        self.console.rows(
            [
                ("mode", "recovery and DFU are read without unlocking"),
                ("cable", "data cable in a direct port, not charge-only or a hub"),
                ("usbmuxd", "a booted phone needs it; start it if it is off"),
                ("udev", "replug after installing so the new rules apply"),
            ],
            label_width=8,
        )
        self.console.blank()
        self.console.say(f"run: {launcher()} diagnose to name the missing host check")
        self.console.say(f"when the phone appears, run: {launcher()} launch")
        return 1

    def normal_device(self, device):
        info = device.info
        version = lookup(info, "ProductVersion")
        build = lookup(info, "BuildVersion")
        if version and build:
            ios = f"{version} ({build})"
        else:
            ios = version or "unknown"

        state = self.usb.paired(device.udid)
        if state is None:
            pairing = "idevicepair missing"
        elif state:
            pairing = "paired"
        else:
            pairing = "not paired"

        cpid = chips.decimal_cpid(lookup(info, "ChipID"))
        ecid = self.usb.ecid(device.udid) or "not reported"
        self.console.heading("device")
        self.console.rows(
            [
                ("udid", device.udid or "unknown"),
                ("mode", "normal (iOS running)"),
                ("model", lookup(info, "ProductType") or "unknown"),
                ("ios", ios),
                ("name", lookup(info, "DeviceName") or "-"),
                ("board", lookup(info, "HardwareModel") or "-"),
                ("chip", chips.name_of(cpid)),
                ("ecid", ecid),
                ("route", chips.route_of(cpid)),
                ("pairing", pairing),
            ],
            label_width=9,
        )

    def boot_device(self, device):
        values = device.boot
        mode = (lookup(values, "MODE") or "").upper()
        if mode == "DFU":
            label = "DFU (iBSS)"
        elif mode == "RECOVERY":
            label = "Recovery (iBoot)"
        else:
            label = "Recovery or DFU"

        cpid = chips.parse_cpid(lookup(values, "CPID"))
        self.console.heading("device")
        self.console.rows(
            [
                ("mode", label),
                ("chip", chips.name_of(cpid)),
                ("route", chips.route_of(cpid)),
                ("model", lookup(values, "PRODUCT") or "-"),
                ("ecid", lookup(values, "ECID") or "-"),
            ],
            label_width=9,
        )

    def detect(self, request):
        self.console.heading("DFU detector")
        self.console.say("the mode is read over USB; no buttons and no unlock are needed")
        self.console.blank()

        if not request.flag("watch"):
            report = self.dfu.detector.current()
            self.console.rows(
                [
                    ("mode", report.label()),
                    ("irecovery", self.usb.tool("irecovery") or "missing"),
                    ("lsusb", self.usb.tool("lsusb") or "missing"),
                ],
                label_width=10,
            )
            self.console.blank()
            if report.mode is None:
                self.console.fail("no phone on USB")
                self.console.say(f"run: {launcher()} diagnose")
                return 1
            self.console.ok(f"the phone is in {LABELS[report.mode]}")
            if report.mode == DFU:
                self.console.say(f"start a backend with: {launcher()} launch")
            return 0

        seconds = max(1, request.number("seconds", 30))
        self.console.say(f"watching USB for {seconds} seconds; change the phone's mode")
        self.console.blank()
        seen = "?"
        report = None
        deadline = time.monotonic() + seconds
        while True:
            report = self.dfu.detector.current()
            if report.mode != seen:
                seen = report.mode
                if report.mode is None:
                    self.console.say("waiting for a phone")
                else:
                    self.console.say(f"{report.label()} seen")
                if report.mode == DFU:
                    self.console.ok("the phone is in DFU")
            if time.monotonic() >= deadline:
                break
            time.sleep(1)
        self.console.blank()
        if report is None or report.mode is None:
            self.console.fail("no phone was seen while watching")
            self.console.say("check the cable, then run diagnose")
            return 1
        return 0

    def compatibility(self, request):
        self.console.say("a chip family sets a route, not a promise.")
        self.console.say("The backend decides which models and iOS builds it supports.")
        for route in (CHECKM8, USBLITER8, UNSUPPORTED):
            self.console.blank()
            self.console.heading(chips.ROUTES[route])
            self.console.table(
                [
                    ("chips", ", ".join(chips.names_for(route))),
                    ("products", chips.products_for(route)),
                ],
                label_width=10,
            )
        self.console.blank()
        self.console.heading("back end")
        self.console.table(
            [
                ("checkm8", "checkra1n up to iOS 14.8.1; palera1n adds A8-A11; surrealra1n downgrades"),
                ("usbliter8", "needs an RP2350 board wired to the phone's data lines"),
            ],
            label_width=12,
        )
        return 0

    def guide(self, request):
        topic = request.text("topic")
        udid = request.text("udid")
        self.console.say("restoring from DFU erases the phone.")
        self.console.say("ioskit never starts a restore or update itself.")
        self.console.say("a backend can downgrade after you confirm.")
        self.console.blank()

        if topic in (None, "recovery"):
            self.dfu.recovery_steps()
        if topic == "dfu":
            return self.dfu.run(udid)
        if topic is None:
            self.dfu.manual(udid)
        return 0

    def diagnose(self, request):
        info = self.usb.tool("ideviceinfo")
        recovery = self.usb.tool("irecovery")
        enter = self.usb.tool("ideviceenterrecovery")
        udevadm = self.usb.tool("udevadm")
        rules = self.usb.udev()
        devices = self.usb.normal_devices()
        state = self.usb.usbmuxd()
        visible = self.usb.visible()
        report = self.dfu.detector.current()

        if visible is None:
            usb = "lsusb missing"
        elif visible:
            usb = "Apple device visible"
        else:
            usb = "no Apple device visible"
        if state is None:
            daemon = "state unknown"
        elif state:
            daemon = "running"
        else:
            daemon = "not running"

        self.console.heading("USB checks")
        self.console.rows(
            [
                ("ideviceinfo", info or "missing"),
                ("irecovery", recovery or "missing"),
                ("enter recovery", enter or "missing"),
                ("usbmuxd", daemon),
                ("lsusb", usb),
                ("udevadm", udevadm or "missing"),
                ("udev rules", "installed" if rules else "missing"),
                ("detector", report.label() if report.mode else "no phone"),
                ("normal mode", str(len(devices)) if devices else "none"),
            ],
            label_width=14,
        )
        self.console.blank()

        if not info:
            self.console.warn("ideviceinfo is missing")
            self.console.say(f"run: {launcher()} install-dependencies")
        if visible is None:
            self.console.say("lsusb is missing; install usbutils, then rerun diagnose")
        if udevadm is None:
            self.console.say("udevadm is missing; install udev (usually part of systemd)")
        if rules is False:
            self.console.say("udev rules are missing; reinstall usbmuxd, then replug")
        if enter is None:
            self.console.say("ideviceenterrecovery is missing; guide dfu falls back to the buttons")
        if report.mode in (RECOVERY, DFU):
            self.console.ok(f"the detector sees {LABELS[report.mode]}")
            if not recovery:
                self.console.warn("irecovery is missing; the chip and route need it")
                self.console.say(f"run: {launcher()} install-dependencies")
            return 0
        if devices:
            self.console.ok("the phone is reachable")
            return 0

        self.console.fail("no phone over USB")
        if visible is False:
            self.console.say("lsusb sees no Apple device: use a data cable in a direct port, not a hub")
        self.console.say("unlock the phone and tap Trust when it asks")
        self.console.say("replug after installing so the udev rules apply")
        self.console.say("start usbmuxd: sudo systemctl enable --now usbmuxd")
        return 1

    def usbliter8(self, request):
        self.console.heading("usbliter8")
        self.console.table(
            [
                ("target chips", "A12 (0x8020) and A13 (0x8030)"),
                ("hardware", "an RP2350 board wired to the phone's USB data lines"),
                ("desktop role", "control only; a PC USB port cannot trigger it"),
            ],
            label_width=14,
        )
        self.console.blank()
        executable = self.programs.find("usbliter8ctl")
        self.console.rows([("usbliter8ctl", executable or "missing")], label_width=14)
        self.console.blank()
        self.console.say("firmware flashing and boot chains stay out of scope")
        return 0

    def sideload(self, request):
        ipa = request.text("ipa")
        if not ipa:
            self.console.fail("missing the IPA path")
            return 2
        return self.sideloader.run(ipa, request.text("udid"), request.flag("sign"))

    def normal_version(self):
        devices = self.usb.normal_devices()
        if not devices:
            return None
        return lookup(devices[0].info, "ProductVersion")

    def passcode_state(self):
        devices = self.usb.normal_devices()
        if not devices:
            return None
        return self.usb.password_protected(devices[0].udid)
