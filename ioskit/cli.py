import argparse
import platform
import sys

from . import __version__
from .engine import Engine, Request
from .ui import CYAN, Console, launcher, width

COMMANDS = (
    ("install-dependencies", "install-dependencies", ("install_dependencies",), "", "install the USB tools"),
    ("device", "device", (), "", "list devices, modes, chips and pairing"),
    ("sideload", "sideload", ("sideloading",), "<ipa>", "install an IPA on the connected phone"),
    ("compatibility", "compatibility", (), "", "routes by chip family"),
    ("guide", "guide", ("dfu-guide",), "[dfu|recovery]", "step-by-step boot modes"),
    ("usbliter8", "usbliter8", (), "", "RP2350 backend status"),
    ("run", "run", (), "<backend>", "launch an installed backend"),
)

EXAMPLES = (
    "device",
    "sideload MyApp.ipa --sign",
    "guide dfu",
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
        "identify an iPhone over USB and see which exploit routes apply",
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
        "  -v, --version           version",
        "",
        "examples",
    ]
    lines.extend(f"  {launcher()} {example}" for example in EXAMPLES)
    console.say(console.paint(console.box(lines, title=f"ioskit {__version__}"), CYAN))


def build(console):
    parser = argparse.ArgumentParser(prog=launcher(), add_help=False)
    parser.add_argument("-h", "--help", action=Help, console=console)
    parser.add_argument("-v", "--version", action="version", version=f"ioskit {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="command", required=True, parser_class=Parser)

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

    parsers["device"].add_argument("--udid", help="only this device")
    parsers["guide"].add_argument(
        "topic",
        nargs="?",
        choices=("dfu", "recovery"),
        help="show one mode only",
    )
    parsers["sideload"].add_argument("ipa", help="path to the .ipa file")
    parsers["sideload"].add_argument("--udid", help="install on this device")
    parsers["sideload"].add_argument(
        "--sign",
        action="store_true",
        help="sign and install with Impactor (plumesign)",
    )
    parsers["run"].add_argument("backend", choices=("checkra1n",), help="backend to launch")
    return parser


def main(argv=None):
    console = Console()
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        help_page(console)
        return 2
    args = build(console).parse_args(argv)

    if platform.system() != "Linux":
        console.fail("this build runs on Linux only")
        return 2

    options = vars(args).copy()
    action = options.pop("action")
    options.pop("command", None)
    return Engine(console).handle(Request(action, options))
