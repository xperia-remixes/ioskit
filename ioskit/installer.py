import os

REQUIRED = ("irecovery", "ideviceinfo")
EXTRAS = ("ideviceinstaller", "plumesign", "lsusb")

PACKAGES = {
    "apt-get": ["usbmuxd", "libimobiledevice-utils", "irecovery", "ideviceinstaller", "usbutils"],
    "dnf": ["usbmuxd", "libimobiledevice-utils", "libirecovery-utils", "ideviceinstaller", "usbutils"],
    "pacman": ["usbmuxd", "libimobiledevice", "usbutils"],
}

AUR = {"pacman": ("libirecovery", "irecovery")}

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


def aur_helper(programs):
    for name in ("yay", "paru"):
        executable = programs.find(name)
        if executable:
            return executable
    return None


def sudo_prefix(programs):
    if is_root():
        return []
    sudo = programs.find("sudo")
    if not sudo:
        return None
    return [sudo]


def package_manager(programs):
    release = os_release()
    names = [release.get("ID", "")]
    names += release.get("ID_LIKE", "").split()
    preferred = [DISTROS[name] for name in names if name in DISTROS]
    order = preferred + [name for name in ("apt-get", "dnf", "pacman") if name not in preferred]
    for name in order:
        if programs.find(name):
            return name
    return None


class Installer:
    def __init__(self, console, programs, usb):
        self.console = console
        self.programs = programs
        self.usb = usb
        self.aur_hint = False

    def helper(self):
        return aur_helper(self.programs)

    def daemon(self):
        if self.programs.find("usbmuxd"):
            return True
        if any(os.path.exists(path) for path in ("/usr/sbin/usbmuxd", "/usr/bin/usbmuxd")):
            return True
        executable = self.programs.find("systemctl")
        if not executable:
            return False
        result = self.programs.run([executable, "list-unit-files", "usbmuxd.service"])
        return "usbmuxd.service" in result.out

    def report(self):
        pairs = [(name, self.programs.find(name) or "missing") for name in REQUIRED + EXTRAS]
        state = self.usb.usbmuxd()
        if state is None:
            running = "unknown"
        else:
            running = "running" if state else "not running"
        pairs.append(("usbmuxd", running))
        self.console.rows(pairs, label_width=18)

    def manager(self):
        return package_manager(self.programs)

    def command(self, manager):
        prefix = sudo_prefix(self.programs)
        if prefix is None:
            return None
        packages = PACKAGES[manager]
        if manager == "pacman":
            return prefix + [manager, "-S", "--needed", "--noconfirm", *packages]
        return prefix + [manager, "install", "-y", *packages]

    def hints(self):
        no_recovery = not self.programs.find("irecovery")
        missing = not (self.programs.find("ideviceinstaller") or self.programs.find("plumesign"))
        stopped = self.usb.usbmuxd() is False
        if not no_recovery and not missing and not stopped:
            return
        self.console.blank()
        if no_recovery:
            self.console.warn("irecovery is missing, and DFU and recovery reports need it")
            if self.manager() == "pacman":
                if not self.aur_hint:
                    self.console.rows([("Arch", "yay -S libirecovery")], label_width=8)
            else:
                self.console.say("install irecovery with your package manager")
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
            self.console.warn("usbmuxd isn't running")
            self.console.say("start it with: sudo systemctl enable --now usbmuxd")

    def install(self):
        if all(self.programs.find(name) for name in REQUIRED) and self.daemon():
            self.console.ok("the USB tools are already installed")
            self.report()
            self.hints()
            return 0

        manager = self.manager()
        if manager is None:
            self.console.fail("no supported package manager")
            self.console.rows(
                [
                    ("Debian", "sudo apt install usbmuxd libimobiledevice-utils irecovery usbutils"),
                    ("Fedora", "sudo dnf install usbmuxd libimobiledevice-utils libirecovery-utils usbutils"),
                    ("Arch", "sudo pacman -S usbmuxd libimobiledevice usbutils"),
                    ("Arch AUR", "yay -S libirecovery"),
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
        entry = AUR.get(manager)
        if entry and not self.programs.find(entry[1]):
            helper = self.helper()
            if helper:
                self.console.say(f"  {helper} -S --needed --noconfirm {entry[0]}")
            else:
                self.console.say(f"  (then install {entry[0]} from the AUR)")
        self.console.blank()
        if not self.console.confirm("install"):
            return 1

        code = self.programs.stream(command)
        if code != 0:
            self.console.blank()
            self.console.fail(f"{manager} exited with {code}")
            return 2

        self.aur(manager)
        self.console.blank()
        self.report()
        self.hints()
        return 0 if self.programs.find("ideviceinfo") and self.daemon() else 2

    def aur(self, manager):
        entry = AUR.get(manager)
        if not entry or self.programs.find(entry[1]):
            return
        package = entry[0]
        helper = self.helper()
        if helper is None:
            return
        self.console.blank()
        if is_root():
            self.console.warn("run the AUR step as your user, not root")
            self.console.rows([("install", f"yay -S {package}")], label_width=8)
            self.aur_hint = True
            return
        command = [helper, "-S", "--needed", "--noconfirm", package]
        code = self.programs.stream(command)
        if code != 0:
            self.console.warn(f"{helper} exited with {code}")
