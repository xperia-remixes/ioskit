from dataclasses import dataclass, field

from . import chips
from .chips import CHECKM8, UNSUPPORTED, USBLITER8
from .installer import Installer, is_root
from .programs import Programs
from .sideload import Sideloader
from .ui import launcher
from .usb import Usb, lookup

BACKENDS = ("checkra1n",)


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
        self.routes = {
            "install-dependencies": self.install_dependencies,
            "device": self.device,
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
                ("checkm8", "checkra1n is launched only on native Linux, usually as root"),
                ("usbliter8", "needs an RP2350 board wired to the phone's data lines"),
            ],
            label_width=12,
        )
        return 0

    def guide(self, request):
        topic = request.text("topic")
        self.console.say("restoring from DFU erases the phone.")
        self.console.say("ioskit never starts a restore, update or downgrade.")
        self.console.blank()

        if topic in (None, "recovery"):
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

        if topic in (None, "dfu"):
            self.console.heading("DFU mode")
            self.console.say("the screen stays black and iBoot is not running")
            self.console.blank()
            self.console.steps(
                "iPhone 8 and later",
                [
                    "connect by cable and press and release Volume Up",
                    "press and release Volume Down",
                    "hold Side until the screen goes black, keep holding",
                    "while still holding Side, hold Volume Down for 5 seconds",
                    "release Side but keep Volume Down for about 10 seconds",
                    "the screen must stay black",
                ],
            )
            self.console.table(
                [
                    ("iPhone 7 / 7 Plus", "hold Side and Volume Down for about 8 seconds, release Side, keep Volume Down for about 5 more seconds"),
                    ("iPhone 6s and earlier", "hold Home and Side (or Top) for about 8 seconds, release Side (or Top), keep Home for about 5 more seconds"),
                ],
                label_width=21,
            )
            self.console.blank()

        self.console.say("leave either mode: hold Side (or Home) until the Apple logo appears")
        self.console.say(f"check the mode with: {launcher()} device")
        return 0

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

        executable = self.programs.find(backend)
        if not executable:
            self.console.fail(f"{backend} is not installed")
            self.console.rows([("builds", "https://checkra.in/")], label_width=8)
            return 2

        self.console.say(f"launch: {executable}")
        if not self.console.confirm("launch"):
            return 1
        if not is_root():
            self.console.warn("checkra1n normally needs root; use sudo if it refuses")
        code = self.programs.stream([executable])
        return 0 if code == 0 else 2
