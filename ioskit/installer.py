import os

REQUIRED = ("irecovery", "ideviceinfo")
EXTRAS = ("ideviceinstaller", "plumesign")

PACKAGES = {
    "apt-get": ["libimobiledevice-utils", "irecovery", "ideviceinstaller"],
    "dnf": ["libimobiledevice-utils", "libirecovery-utils", "ideviceinstaller"],
    "pacman": ["libimobiledevice", "libirecovery"],
}

DISTROS = {
    "debian": "apt-get",
    "ubuntu": "apt-get",
    "linuxmint": "apt-get",
    "pop": "apt-get",
    "elementary": "apt-get",
    "kali": "apt-get",
    "raspbian": "apt-get",
    "devuan": "apt-get",
    "fedora": "dnf",
    "rhel": "dnf",
    "centos": "dnf",
    "rocky": "dnf",
    "almalinux": "dnf",
    "arch": "pacman",
    "manjaro": "pacman",
    "endeavouros": "pacman",
    "cachyos": "pacman",
}


def is_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def os_release():
    values = {}
    try:
        with open("/etc/os-release", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                key, separator, value = line.partition("=")
                if separator:
                    values[key.strip()] = value.strip().strip('"')
    except OSError:
        pass
    return values


class Installer:
    def __init__(self, console, programs, usb):
        self.console = console
        self.programs = programs
        self.usb = usb

    def report(self):
        self.console.rows(
            [(name, self.programs.find(name) or "missing") for name in REQUIRED + EXTRAS],
            label_width=18,
        )

    def manager(self):
        release = os_release()
        names = [release.get("ID", "")]
        names += release.get("ID_LIKE", "").split()
        preferred = [DISTROS[name] for name in names if name in DISTROS]
        order = preferred + [name for name in ("apt-get", "dnf", "pacman") if name not in preferred]
        for name in order:
            if self.programs.find(name):
                return name
        return None

    def command(self, manager):
        packages = PACKAGES[manager]
        if manager == "pacman":
            command = [manager, "-S", "--needed", "--noconfirm", *packages]
        else:
            command = [manager, "install", "-y", *packages]
        if not is_root():
            sudo = self.programs.find("sudo")
            if not sudo:
                return None
            command.insert(0, sudo)
        return command

    def hints(self):
        missing = not (self.programs.find("ideviceinstaller") or self.programs.find("plumesign"))
        stopped = self.usb.usbmuxd() is False
        if not missing and not stopped:
            return
        self.console.blank()
        if missing:
            self.console.say("no sideloading tool yet; pick one:")
            self.console.rows(
                [
                    ("Debian", "sudo apt install ideviceinstaller"),
                    ("Fedora", "sudo dnf install ideviceinstaller"),
                    ("Arch", "yay -S ideviceinstaller"),
                    ("Impactor", "flatpak install flathub dev.khcrysalis.PlumeImpactor"),
                ],
                label_width=10,
            )
        if stopped:
            self.console.warn("usbmuxd is not running")
            self.console.say("start it with: sudo systemctl enable --now usbmuxd")

    def install(self):
        if all(self.programs.find(name) for name in REQUIRED):
            self.console.ok("the USB tools are already installed")
            self.report()
            self.hints()
            return 0

        manager = self.manager()
        if manager is None:
            self.console.fail("no supported package manager")
            self.console.rows(
                [
                    ("Debian", "sudo apt install libimobiledevice-utils irecovery"),
                    ("Fedora", "sudo dnf install libimobiledevice-utils libirecovery-utils"),
                    ("Arch", "sudo pacman -S libimobiledevice libirecovery"),
                ],
                label_width=8,
            )
            return 2

        command = self.command(manager)
        if command is None:
            self.console.fail("root or sudo is needed to install packages")
            return 2

        self.console.say(f"package manager: {manager}")
        self.console.say("this will run:")
        self.console.say(f"  {' '.join(command)}")
        self.console.blank()
        if not self.console.confirm("install"):
            return 1

        code = self.programs.stream(command)
        if code != 0:
            self.console.blank()
            self.console.fail(f"{manager} exited with {code}")
            return 2

        self.console.blank()
        self.report()
        self.hints()
        return 0 if all(self.programs.find(name) for name in REQUIRED) else 2
