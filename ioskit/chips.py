from dataclasses import dataclass

CHECKM8 = "checkm8"
USBLITER8 = "usbliter8"
UNSUPPORTED = "none"

ROUTES = {
    CHECKM8: "checkm8: checkra1n up to iOS 14.8.1, palera1n for A8-A11; surrealra1n can downgrade",
    USBLITER8: "usbliter8: needs an RP2350 board wired to the phone",
    UNSUPPORTED: "no exploit route set up for this chip",
}


@dataclass(frozen=True)
class Chip:
    name: str
    found_on: str
    route: str


CHIPS = {
    0x8900: Chip("S5L8900", "iPhone 2G, iPhone 3G", UNSUPPORTED),
    0x8720: Chip("S5L8720", "iPod touch (2nd gen)", UNSUPPORTED),
    0x8920: Chip("S5L8920", "iPhone 3GS", UNSUPPORTED),
    0x8922: Chip("S5L8922", "iPod touch (3rd gen)", UNSUPPORTED),
    0x8930: Chip("A4", "iPhone 4", UNSUPPORTED),
    0x8940: Chip("A5", "iPhone 4S", UNSUPPORTED),
    0x8942: Chip("A5 (rev A)", "iPad mini, iPod touch (5th gen)", UNSUPPORTED),
    0x8945: Chip("A5X", "iPad (3rd gen)", UNSUPPORTED),
    0x8947: Chip("A5 (rev B)", "Apple TV (3rd gen)", UNSUPPORTED),
    0x8950: Chip("A6", "iPhone 5, iPhone 5c", UNSUPPORTED),
    0x8955: Chip("A6X", "iPad (4th gen)", UNSUPPORTED),
    0x8960: Chip("A7", "iPhone 5s, iPad Air, iPad mini 2", CHECKM8),
    0x7000: Chip("A8", "iPhone 6, iPhone 6 Plus", CHECKM8),
    0x7001: Chip("A8X", "iPad Air 2", CHECKM8),
    0x8000: Chip("A9 (Samsung)", "iPhone 6s, iPhone 6s Plus", CHECKM8),
    0x8001: Chip("A9X", "iPad Pro 12.9-inch (1st gen)", CHECKM8),
    0x8003: Chip("A9 (TSMC)", "iPhone 6s, iPhone SE (1st gen)", CHECKM8),
    0x8010: Chip("A10", "iPhone 7, iPhone 7 Plus", CHECKM8),
    0x8011: Chip(
        "A10X",
        "iPad Pro 10.5-inch, iPad Pro 12.9-inch (2nd gen)",
        CHECKM8,
    ),
    0x8012: Chip("T2", "Intel Macs, not an iPhone", UNSUPPORTED),
    0x8015: Chip("A11", "iPhone 8, iPhone 8 Plus, iPhone X", CHECKM8),
    0x8020: Chip("A12", "iPhone XS, iPhone XR", USBLITER8),
    0x8027: Chip("A12X / A12Z", "iPad Pro (3rd and 4th gen)", UNSUPPORTED),
    0x8030: Chip("A13", "iPhone 11 series, iPhone SE (2nd gen)", USBLITER8),
    0x8101: Chip("A14", "iPhone 12 series, iPad Air (4th gen)", UNSUPPORTED),
    0x8110: Chip("A15", "iPhone 13 series, iPhone SE (3rd gen)", UNSUPPORTED),
    0x8120: Chip("A16", "iPhone 14 Pro series, iPhone 15", UNSUPPORTED),
    0x8130: Chip("A17 Pro", "iPhone 15 Pro series", UNSUPPORTED),
    0x8140: Chip("A18 / A18 Pro", "iPhone 16 series", UNSUPPORTED),
    0x8150: Chip("A19 / A19 Pro", "iPhone 17 series", UNSUPPORTED),
}


def parse_cpid(text):
    if not text:
        return None
    value = text.strip().lower()
    if value.startswith("0x"):
        digits, base = value[2:], 16
    elif len(value) <= 4 and all(char in "0123456789abcdef" for char in value):
        digits, base = value, 16
    else:
        digits, base = value, 10
    try:
        return int(digits, base)
    except ValueError:
        return None


def volume_down_dfu(cpid, board=None, model=None):
    if cpid == 0x8015:
        return True
    if cpid != 0x8010:
        return False
    if isinstance(model, str) and model:
        return model.startswith("iPhone9,")
    if isinstance(board, str):
        return board.startswith(("D10", "D11", "D20", "D21"))
    return board in (0x08, 0x0A, 0x0C, 0x0E, 0x16)


def decimal_cpid(text):
    if not text:
        return None
    try:
        return int(text.strip(), 10)
    except ValueError:
        return None


def name_of(cpid):
    if cpid is None:
        return "not reported"
    chip = CHIPS.get(cpid)
    label = chip.name if chip else "unmapped chip"
    return f"{label} (0x{cpid:04X})"


def route_of(cpid):
    chip = CHIPS.get(cpid) if cpid is not None else None
    return ROUTES[chip.route if chip else UNSUPPORTED]


def names_for(route):
    names = []
    for chip in CHIPS.values():
        if chip.route == route and chip.name not in names:
            names.append(chip.name)
    return names


def products_for(route):
    products = set()
    for chip in CHIPS.values():
        if chip.route == route:
            products.update(chip.found_on.split(", "))
    return ", ".join(sorted(products))
