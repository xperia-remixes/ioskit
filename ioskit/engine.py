from dataclasses import dataclass, field

from . import chips
from .chips import CHECKM8, UNSUPPORTED, USBLITER8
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


class Engine:
    def __init__(self, console):
        self.console = console
        self.programs = Programs()
        self.usb = Usb(self.programs)
        self.installer = Installer(console, self.programs, self.usb)
        self.sideloader = Sideloader(console, self.programs, self.usb)
        self.jailbreaks = Jailbreaks(console, self.programs)
        self.routes = {
            "install-dependencies": self.install_dependencies,
            "install": self.install,
            "device": self.device,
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

    def device(self, request):
        udid = request.text("udid")
        devices = self.usb.normal_devices()
        boot = None if udid else self.usb.boot_device()

        if udid:
            devices = [device for device in devices if device.udid and device.udid.lower() == udid.lower()]
            if not devices:
                self.console.fail(f"no normal-mode device with UDID {udid}")
                return 1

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
        if not self.usb.has_tools():
            self.console.fail("no USB tools installed")
            self.console.say(f"run: {launcher()} install-dependencies")
            return 2

        self.console.fail("no device found")
        self.console.rows(
            [
                ("mode", "unlock the phone; recovery and DFU are supported"),
                ("cable", "data cable in a direct port, not charge-only or a hub"),
                ("usbmuxd", "needed for a booted phone; start it if it is off"),
                ("udev", "replug after installing so the new rules apply"),
            ],
            label_width=8,
        )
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
        else:
            pairing = "paired" if state else "not paired"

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
                ("checkm8", "checkra1n and palera1n launch on native Linux; surrealra1n downgrades"),
                ("usbliter8", "needs an RP2350 board wired to the phone's data lines"),
            ],
            label_width=12,
        )
        return 0

    def guide(self, request):
        topic = request.text("topic")
        self.console.say("restoring from DFU erases the phone.")
        self.console.say("ioskit never starts a restore or update itself.")
        self.console.say("a backend can downgrade after you confirm.")
        self.console.blank()

        if topic in (None, "recovery"):
            self.recovery_guide()
        if topic == "dfu":
            return self.dfu_guide(True)
        if topic is None:
            self.dfu_guide(False)
        return 0

    def recovery_guide(self):
        self.console.heading("recovery mode")
        self.console.say("iBoot runs and the screen shows the connect-to-computer graphic")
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

    def dfu_guide(self, timer):
        self.console.heading("DFU mode")
        self.console.say("the screen stays black and iBoot is not running")
        self.console.blank()
        if timer and self.dfu_mode() == "DFU":
            self.console.ok("the phone is already in DFU; no buttons needed")
            return 0
        buttons = self.dfu_buttons()

        if buttons is None:
            self.console.say("connect the phone, then use the set that matches its buttons")
            self.console.blank()
            self.console.table(
                [
                    ("iPhone 8 and later", "hold Volume Down and Side for 4 seconds, release Side and keep Volume Down for 10 seconds"),
                    ("iPhone 7 / 7 Plus", "hold Volume Down and Side for 4 seconds, release Side and keep Volume Down for 10 seconds"),
                    ("iPhone 6s and earlier", "hold Home and Side (or Top) for 4 seconds, release Side (or Top) and keep Home for 10 seconds"),
                ],
                label_width=21,
            )
            self.console.blank()
            self.console.say("the screen must stay black")
            self.console.say(f"check the mode with: {launcher()} device")
            return 0

        first, second, release = buttons
        if timer:
            if self.dfu_mode() != "RECOVERY":
                self.console.say("start from recovery: the timer then enters DFU reliably")
                self.console.blank()
                self.recovery_guide()
                self.console.say(f"when the graphic appears, run: {launcher()} guide dfu")
                return 0
            self.console.say("keep the phone connected; the countdown starts now")
            self.console.blank()
            self.console.countdown(f"hold {first}", 4)
            self.console.blank()
            self.console.say(f"release {release}, keep holding {second}")
            self.console.blank()
            self.console.countdown(f"keep holding {second}", 10)
            self.console.blank()
            mode = self.dfu_mode()
            if mode == "DFU":
                self.console.ok("the phone is in DFU")
            else:
                self.console.warn("the phone did not report DFU; check the cable and try again")
        else:
            self.console.steps(
                first,
                [
                    f"hold {first} for 4 seconds",
                    f"release {release}, then keep holding the {second} for 10 seconds",
                    "the screen must stay black the whole time",
                ],
            )
        self.console.blank()
        self.console.say("if the Apple logo appears, start again")
        self.console.say(f"check the mode with: {launcher()} device")
        return 0

    def dfu_mode(self):
        boot = self.usb.boot_device()
        if boot is None:
            return None
        return (lookup(boot.boot, "MODE") or "").upper()

    def dfu_buttons(self):
        boot = self.usb.boot_device()
        if boot is not None:
            values = boot.boot
            cpid = chips.parse_cpid(lookup(values, "CPID"))
            bdid = chips.parse_cpid(lookup(values, "BDID"))
            if cpid is None:
                return None
            volume = cpid == 0x8015 or (
                cpid == 0x8010 and bdid in (0x08, 0x0A, 0x0C, 0x0E, 0x16)
            )
        else:
            devices = self.usb.normal_devices()
            if not devices:
                return None
            info = devices[0].info
            cpid = chips.decimal_cpid(lookup(info, "ChipID"))
            board = lookup(info, "HardwareModel") or ""
            if cpid is None:
                return None
            volume = cpid == 0x8015 or (
                cpid == 0x8010 and board.startswith(("D10", "D11", "D20", "D21"))
            )

        if volume:
            return "volume down + side button", "volume down button", "Side"
        return "home + power button", "home button", "Power (or Top)"

    def diagnose(self, request):
        info = self.usb.tool("ideviceinfo")
        recovery = self.usb.tool("irecovery")
        devices = self.usb.normal_devices()
        boot = self.usb.boot_device()
        visible = self.usb.visible()
        state = self.usb.usbmuxd()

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
                ("usbmuxd", daemon),
                ("lsusb", usb),
                ("devices", str(len(devices)) if devices else "none"),
                ("boot mode", "yes" if boot else "no"),
            ],
            label_width=12,
        )
        self.console.blank()

        if not info:
            self.console.warn("ideviceinfo is missing")
            self.console.say(f"run: {launcher()} install-dependencies")
        if visible is None:
            self.console.say("lsusb is missing; install usbutils, then rerun diagnose")
        if devices or boot:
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

    def launch(self, request):
        backend = request.text("backend") or "checkra1n"
        if backend not in BACKENDS:
            self.console.fail(f"unknown backend: {backend}")
            return 2
        return self.jailbreaks.run(backend)
