import re
from dataclasses import dataclass
from pathlib import Path

APPLE = "05ac"
MODE_IDS = {
    "1227": "DFU",
    "1280": "RECOVERY",
    "1281": "RECOVERY",
    "12a8": "NORMAL",
    "12ab": "NORMAL",
}
MODE_LINE = re.compile(r"05ac:([0-9a-f]{4})", re.IGNORECASE)


@dataclass(frozen=True)
class Device:
    udid: str | None
    info: dict
    boot: dict | None = None


def parse_pairs(text):
    pairs = {}
    for line in text.splitlines():
        key, separator, value = line.partition(":")
        label = key.strip()
        if separator and label and " " not in label:
            pairs.setdefault(label, value.strip())
    return pairs


def lookup(values, *names):
    wanted = {name.lower() for name in names}
    for key, value in values.items():
        if key.lower() in wanted and value:
            return value
    return None


class Usb:
    def __init__(self, programs):
        self.programs = programs

    def tool(self, name):
        return self.programs.find(name)

    def has_tools(self):
        return any(self.tool(name) for name in ("ideviceinfo", "irecovery"))

    def udids(self):
        executable = self.tool("idevice_id")
        if not executable:
            return []
        result = self.programs.run([executable, "-l"])
        if result.code != 0:
            return []
        return [line.strip() for line in result.out.splitlines() if line.strip()]

    def info(self, udid=None):
        executable = self.tool("ideviceinfo")
        if not executable:
            return None
        command = [executable]
        if udid:
            command += ["-u", udid]
        result = self.programs.run(command)
        if result.code != 0:
            return None
        pairs = parse_pairs(result.out)
        return pairs or None

    def value(self, udid, key):
        executable = self.tool("ideviceinfo")
        if not executable:
            return None
        command = [executable]
        if udid:
            command += ["-u", udid]
        command += ["-k", key]
        result = self.programs.run(command)
        if result.code != 0 or not result.out.strip():
            return None
        text = result.out.strip()
        found = lookup(parse_pairs(text), key)
        if found:
            return found
        return text.splitlines()[0].strip()

    def ecid(self, udid):
        value = self.value(udid, "UniqueChipID")
        if not value:
            return None
        try:
            number = int(value, 10)
        except ValueError:
            try:
                number = int(value, 16)
            except ValueError:
                return value
        return f"{number} (0x{number:X})"

    def visible(self):
        executable = self.tool("lsusb")
        if not executable:
            return None
        result = self.programs.run([executable])
        if result.code != 0:
            return None
        return f"{APPLE}:" in result.out.lower()

    def visible_modes(self):
        executable = self.tool("lsusb")
        if not executable:
            return None
        result = self.programs.run([executable])
        if result.code != 0:
            return None
        modes = set()
        for product in MODE_LINE.findall(result.out):
            mode = MODE_IDS.get(product.lower())
            if mode:
                modes.add(mode)
        return modes

    def boot(self):
        executable = self.tool("irecovery")
        if not executable:
            return None
        result = self.programs.run([executable, "-q"])
        if result.code != 0:
            return None
        pairs = parse_pairs(result.out)
        return pairs or None

    def normal_devices(self):
        devices = []
        for udid in self.udids():
            info = self.info(udid)
            if info:
                devices.append(Device(udid, info))
        if devices:
            return devices
        info = self.info()
        if info:
            devices.append(Device(lookup(info, "UniqueDeviceID"), info))
        return devices

    def boot_device(self):
        boot = self.boot()
        return Device(None, {}, boot) if boot else None

    def paired(self, udid):
        executable = self.tool("idevicepair")
        if not executable:
            return None
        command = [executable]
        if udid:
            command += ["-u", udid]
        command.append("validate")
        return self.programs.run(command).code == 0

    def password_protected(self, udid):
        value = self.value(udid, "PasswordProtected")
        if value is None:
            return None
        return value.strip().lower() == "true"

    def udev(self):
        for folder in ("/etc/udev/rules.d", "/usr/lib/udev/rules.d", "/lib/udev/rules.d"):
            path = Path(folder)
            if path.is_dir() and any(path.glob("*usbmuxd*")):
                return True
        return False

    def enter_recovery(self, udid):
        executable = self.tool("ideviceenterrecovery")
        if not executable:
            return None
        return self.programs.run([executable, udid]).code == 0

    def pair(self, udid):
        executable = self.tool("idevicepair")
        if not executable:
            return None
        command = [executable]
        if udid:
            command += ["-u", udid]
        command.append("pair")
        return self.programs.stream(command)

    def usbmuxd(self):
        if self.programs.find("systemctl"):
            result = self.programs.run(["systemctl", "is-active", "usbmuxd"])
            state = result.out.strip().splitlines()
            if state:
                return state[0].strip() == "active"
            return False
        if self.programs.find("pgrep"):
            result = self.programs.run(["pgrep", "-x", "usbmuxd"])
            if result.code == 124:
                return False
            return result.code == 0
        return None
