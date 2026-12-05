import argparse
import platform
import sys

from . import __version__
from .engine import Engine, Request
from .jailbreaks import NAMES
from .ui import CYAN, Console, launcher, width

COMMANDS = (
    ("install-dependencies", "install-dependencies", ("install_dependencies",), "", "install the USB tools (asks first)"),
    ("install", "install", (), "<backend>", "install a jailbreak backend"),
    ("launch", "launch", (), "[backend]", "pick a backend and start it"),
    ("device", "device", (), "", "list the phone: chip, ECID, pairing"),
    ("detect", "detect", ("detector",), "", "read the boot mode, or watch it"),
    ("diagnose", "diagnose", (), "", "find out why the phone isn't seen"),
    ("sideload", "sideload", ("sideloading",), "<ipa>", "install an IPA, signing unsigned ones"),
    ("compatibility", "compatibility", (), "", "what each chip family can use"),
    ("guide", "guide", ("dfu-guide",), "[dfu|recovery]", "boot-mode steps, with a DFU timer"),
    ("usbliter8", "usbliter8", (), "", "what the RP2350 route needs"),
    ("run", "run", (), "<backend>", "start an installed backend"),
)

EXAMPLES = (
    "device",
    "detect --watch",
    "guide dfu",
    "launch palera1n",
)


class Formatter(argparse.HelpFormatter):
    def __init__(self, prog):
        super().__init__(prog, width=width(), max_help_position=26)


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, console, **kwargs):
        self.console = console
        kwargs.setdefault("formatter_class", Formatter)
        super().__init__(*args, **kwargs)

    def format_help(self):
        lines = super().format_help().rstrip("\n").splitlines()
        return self.console.box(lines, title=self.prog) + "\n"


class Help(argparse.Action):
    def __init__(self, option_strings, dest, console, **kwargs):
        super().__init__(option_strings, dest, nargs=0, **kwargs)
        self.console = console

    def __call__(self, parser, namespace, values, option_string=None):
        help_page(self.console)
        parser.exit()


def help_page(console):
    lines = [
        "find an iPhone on USB, follow its boot mode, start a jailbreak",
        "",
        f"usage: {launcher()} <command> [options]",
        "",
        "commands",
    ]
    for name, _, _, usage, summary in COMMANDS:
        row = f"{name} {usage}".strip()
        lines.append(f"  {row:<26}{summary}")
    lines += [
        "",
        "options",
        "  -h, --help              this page",
        "  -v, --version           the version",
    ]
    flags = [(f"--install-{name}", f"install {name}") for name in NAMES]
    flags += [(f"--launch-{name}", f"launch {name}") for name in NAMES]
    pad = max(len(flag) for flag, _ in flags) + 2
    lines.extend(f"  {flag:<{pad}}{summary}" for flag, summary in flags)
    lines += [
        "",
        "examples",
    ]
    lines.extend(f"  {launcher()} {example}" for example in EXAMPLES)
    console.say(console.paint(console.box(lines, title=f"ioskit {__version__}"), CYAN))


def build(console):
    parser = argparse.ArgumentParser(prog=launcher(), add_help=False)
    parser.add_argument("-h", "--help", action=Help, console=console)
    parser.add_argument("-v", "--version", action="version", version=f"ioskit {__version__}")
    for name in NAMES:
        parser.add_argument(
            f"--install-{name}",
            action="store_true",
            help=f"install {name}",
        )
    for name in NAMES:
        parser.add_argument(
            f"--launch-{name}",
            action="store_true",
            help=f"launch {name}",
        )
    sub = parser.add_subparsers(
        dest="command", metavar="command", required=False, parser_class=Parser
    )

    parsers = {}
    for name, action, aliases, _, summary in COMMANDS:
        command = sub.add_parser(
            name,
            console=console,
            help=summary,
            description=summary,
            aliases=list(aliases),
        )
        command.set_defaults(action=action)
        parsers[name] = command

    parsers["install"].add_argument(
        "backend", choices=NAMES, metavar="backend", help="backend to install"
    )
    parsers["device"].add_argument("--udid", help="only this phone")
    parsers["detect"].add_argument(
        "--watch",
        action="store_true",
        help="poll until the mode changes",
    )
    parsers["detect"].add_argument(
        "--seconds",
        type=int,
        default=30,
        metavar="N",
        help="how long --watch watches (30)",
    )
    parsers["guide"].add_argument(
        "topic",
        nargs="?",
        choices=("dfu", "recovery"),
        help="show one mode only",
    )
    parsers["guide"].add_argument("--udid", help="switch this phone")
    parsers["sideload"].add_argument("ipa", help="path to the .ipa file")
    parsers["sideload"].add_argument("--udid", help="install on this phone")
    parsers["sideload"].add_argument(
        "--sign",
        action="store_true",
        help="sign and install with Impactor (plumesign)",
    )
    parsers["run"].add_argument(
        "backend", choices=NAMES, metavar="backend", help="backend to launch"
    )
    parsers["launch"].add_argument(
        "backend",
        nargs="?",
        choices=NAMES,
        metavar="backend",
        help="backend to launch; asked for when left out",
    )
    return parser


def main(argv=None):
    console = Console()
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        help_page(console)
        return 2
    args = build(console).parse_args(argv)
    installs = [name for name in NAMES if getattr(args, f"install_{name}", False)]
    launches = [name for name in NAMES if getattr(args, f"launch_{name}", False)]
    action = getattr(args, "action", None)

    if platform.system() != "Linux":
        console.fail("this build runs on Linux only")
        return 2

    if installs and launches:
        console.fail("install and launch cannot mix in one call")
        return 2

    if installs:
        if len(installs) > 1:
            console.fail("pick one backend to install")
            return 2
        if action is not None:
            console.fail("use install <backend> or --install-<backend>, not both")
            return 2
        return Engine(console).handle(Request("install", {"backend": installs[0]}))

    if launches:
        if len(launches) > 1:
            console.fail("pick one backend to launch")
            return 2
        if action is not None:
            console.fail("use launch <backend> or --launch-<backend>, not both")
            return 2
        return Engine(console).handle(Request("launch", {"backend": launches[0]}))

    options = vars(args).copy()
    action = options.pop("action", None)
    options.pop("command", None)
    for name in NAMES:
        options.pop(f"install_{name}", None)
        options.pop(f"launch_{name}", None)
    if action is None:
        help_page(console)
        return 2
    return Engine(console).handle(Request(action, options))
