import re
import zipfile
from pathlib import Path

from .ui import launcher
from .usb import lookup


def check_ipa(path):
    if not path.is_file():
        return "doesn't exist"
    if path.suffix.lower() != ".ipa":
        return "isn't an .ipa"
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except zipfile.BadZipFile:
        return "isn't a valid zip"
    if not any(name.startswith("Payload/") and ".app/" in name for name in names):
        return "has no Payload/*.app inside"
    return None


class Sideloader:
    def __init__(self, console, programs, usb):
        self.console = console
        self.programs = programs
        self.usb = usb

    def run(self, ipa, udid=None, sign=False):
        path = Path(ipa).expanduser()
        problem = check_ipa(path)
        if problem:
            self.console.fail(f"{path}: {problem}")
            return 2

        devices = self.usb.normal_devices()
        if not devices:
            self.console.fail("no phone is booted")
            self.console.rows(
                [
                    ("mode", f"unlock the phone and run: {launcher()} device"),
                    ("usbmuxd", "needed to see a booted phone"),
                    ("pairing", "tap Trust when the phone asks"),
                ],
                label_width=8,
            )
            return 2

        device = self.pick(devices, udid)
        if device is None:
            return 2

        if sign:
            return self.sign(path, device)

        command = self.command(path, device.udid)
        if command is None:
            return 2

        self.pair(device.udid)
        self.console.say(f"install {path.name} on {self.label(device)}")
        if not self.console.confirm("install"):
            return 1

        self.console.blank()
        code = self.programs.stream(command)
        if code != 0:
            self.console.fail(f"installer exited with {code}")
            return 2
        self.console.ok(f"installed {path.name}")
        return 0

    def pick(self, devices, udid):
        if udid:
            for device in devices:
                if device.udid and device.udid.lower() == udid.lower():
                    return device
            self.console.fail(f"no booted phone has UDID {udid}")
            return None
        if len(devices) == 1:
            return devices[0]
        self.console.fail("more than one phone is connected; add --udid")
        self.console.rows(
            [(f"{index}.", self.label(device)) for index, device in enumerate(devices, start=1)],
            label_width=4,
        )
        return None

    def label(self, device):
        model = lookup(device.info, "ProductType") or "unknown"
        return f"{model} {device.udid or ''}".strip()

    def pair(self, udid):
        state = self.usb.paired(udid)
        if state is None:
            self.console.warn("idevicepair isn't installed, so the pairing check is off")
            return
        if state:
            return
        self.console.say("pairing now; tap Trust on the phone")
        code = self.usb.pair(udid)
        if code != 0 or self.usb.paired(udid) is not True:
            self.console.warn("pairing didn't finish; unlock the phone and try again")

    def command(self, path, udid):
        installer = self.programs.find("ideviceinstaller")
        if installer:
            probe = self.programs.run([installer, "--help"])
            text = f"{probe.out}{probe.err}"
            base = [installer]
            if udid:
                base += ["-u", udid]
            modern = "COMMANDS:" in text.upper() or re.search(r"(?i)\binstall\s+PATH\b", text)
            return base + (["install", str(path)] if modern else ["-i", str(path)])

        plumesign = self.programs.find("plumesign")
        if plumesign:
            command = [plumesign, "device", "-i", str(path)]
            return command + (["-u", udid] if udid else [])

        self.console.fail("neither ideviceinstaller nor plumesign is installed")
        self.console.rows(
            [
                ("Debian", "sudo apt install ideviceinstaller"),
                ("Fedora", "sudo dnf install ideviceinstaller"),
                ("Arch", "yay -S ideviceinstaller"),
                ("Impactor", "plumesign device -i app.ipa -u UDID"),
            ],
            label_width=10,
        )
        return None

    def sign(self, path, device):
        executable = self.programs.find("plumesign")
        if not executable:
            self.console.fail("plumesign (Impactor's CLI) isn't installed")
            self.console.rows(
                [
                    ("Linux", "plumesign-linux-* from github.com/claration/Impactor/releases"),
                    ("GUI", "flatpak install flathub dev.khcrysalis.PlumeImpactor"),
                ],
                label_width=8,
            )
            return 2

        if not self.logged_in(executable):
            self.console.say("plumesign hasn't got an Apple ID saved; logging in now")
            if self.programs.stream([executable, "account", "login"]) != 0:
                self.console.fail("the login didn't finish")
                return 2

        if not device.udid:
            self.console.fail("this phone has no UDID; plug it back in and try again")
            return 2

        self.pair(device.udid)
        command = [
            executable,
            "sign",
            "-p",
            str(path),
            "--apple-id",
            "--register-and-install",
            "--udid",
            device.udid,
        ]
        self.console.say(f"sign and install {path.name} on {self.label(device)}")
        if not self.console.confirm("install"):
            return 1

        self.console.blank()
        code = self.programs.stream(command)
        if code != 0:
            self.console.fail(f"plumesign exited with {code}")
            return 2
        self.console.ok(f"installed {path.name}")
        return 0

    def logged_in(self, executable):
        result = self.programs.run([executable, "account", "list"])
        text = f"{result.out}{result.err}".lower()
        return result.code == 0 and "(selected)" in text
