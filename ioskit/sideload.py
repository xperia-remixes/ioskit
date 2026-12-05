import re
import zipfile
from pathlib import Path

from .ui import launcher
from .usb import lookup


def inspect_ipa(path):
    """Return (problem, signature) for an .ipa; the signature is None without one."""
    if not path.is_file():
        return "doesn't exist", None
    if path.suffix.lower() != ".ipa":
        return "isn't an .ipa", None
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except zipfile.BadZipFile:
        return "isn't a valid zip", None
    if not any(name.startswith("Payload/") and ".app/" in name for name in names):
        return "has no Payload/*.app inside", None
    return None, signature(names)


def signature(names):
    """Return "store", "developer" or None for an .ipa's file names."""
    app = next(
        (
            name.split("/")[1]
            for name in names
            if name.startswith("Payload/")
            and name.count("/") >= 2
            and name.split("/")[1].endswith(".app")
        ),
        None,
    )
    if app is None:
        return None
    root = f"Payload/{app}"
    if any(
        name.startswith(f"{root}/SC_Info/") and name.endswith(".sinf") for name in names
    ):
        return "store"
    if f"{root}/embedded.mobileprovision" in names:
        return "developer"
    return None


class Sideloader:
    def __init__(self, console, programs, usb):
        self.console = console
        self.programs = programs
        self.usb = usb

    def run(self, ipa, udid=None, sign=False):
        path = Path(ipa).expanduser()
        problem, kind = inspect_ipa(path)
        if problem:
            self.console.fail(f"{path}: {problem}")
            return 2

        executable = self.programs.find("plumesign")
        if kind is None:
            self.console.warn(f"{path.name} isn't signed with an Apple ID")
            self.console.say("iOS refuses unsigned apps (ApplicationVerificationFailed)")
            if not sign and not executable:
                return self.unsigned(path)

        if sign and kind == "store":
            self.console.fail("a re-signed App Store app won't launch; FairPlay stays on it")
            self.console.say("install it with the Apple ID that bought it, without --sign")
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

        if kind is None or sign:
            return self.sign(path, device, executable)
        return self.install(path, device, kind)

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

    def plan(self, path, device, verb):
        self.pair(device.udid)
        self.console.say(f"{verb} {path.name} on {self.label(device)}")
        if not self.console.confirm("install"):
            return 1
        self.console.blank()
        return 0

    def install(self, path, device, kind):
        command = self.command(path, device.udid)
        if command is None:
            return 2

        stopped = self.plan(path, device, "install")
        if stopped:
            return stopped
        code, output = self.programs.watched(command)
        if code != 0:
            self.console.fail(f"installer exited with {code}")
            self.refused(output, kind)
            return 2
        self.console.ok(f"installed {path.name}")
        return 0

    def refused(self, output, kind):
        text = output.lower()
        if kind == "store":
            if "applicationverificationfailed" in text or "0xe80080" in text:
                self.console.say("the phone refused Apple's store signature; use the account")
                self.console.say("that bought the app, or install it from the App Store")
        elif "applicationverificationfailed" not in text and "0xe80080" not in text:
            self.console.say("if the phone refused the signature, sign it with your Apple ID")
        elif "0xe800801c" in text or "no code signature found" in text:
            self.console.say("the phone found no signature; sign it with your Apple ID")
        elif "0xe8008017" in text or "signed resource has been added" in text:
            self.console.say("the signature doesn't match the app; sign it again")
        else:
            self.console.say("the phone didn't accept the signature; sign it with your Apple ID")

    def impactor_steps(self, path=None):
        rows = [
            ("Linux", "plumesign-linux-* from github.com/claration/Impactor/releases"),
            ("GUI", "flatpak install flathub dev.khcrysalis.PlumeImpactor"),
            ("sign in", "plumesign account login"),
        ]
        if path is not None:
            rows.append(("retry", f"{launcher()} sideload {path.name} --sign"))
        self.console.rows(rows, label_width=8)

    def unsigned(self, path):
        self.console.fail("sign it with Impactor's command line first:")
        self.impactor_steps(path)
        return 2

    def sign(self, path, device, executable):
        if not executable:
            self.console.fail("plumesign (Impactor's CLI) isn't installed")
            self.impactor_steps()
            return 2

        if not device.udid:
            self.console.fail("this phone has no UDID; plug it back in and try again")
            return 2

        self.console.say("Impactor signs it with your Apple ID; free accounts last 7 days")
        if not self.logged_in(executable):
            self.console.say("plumesign hasn't got an Apple ID saved; logging in now")
            if self.programs.stream([executable, "account", "login"]) != 0:
                self.console.fail("the login didn't finish")
                return 2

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
        stopped = self.plan(path, device, "sign and install")
        if stopped:
            return stopped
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
