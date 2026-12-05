import os
import re
import shutil
import sys
import textwrap
import time

RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_GLYPHS = "\u256d\u256e\u2570\u256f\u2500\u2502"


def _plain(text):
    return _ANSI.sub("", text)


def _fits(text, encoding):
    try:
        text.encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def width():
    return max(60, min(shutil.get_terminal_size((80, 24)).columns, 100))


def launcher():
    argv = sys.argv[0] or "ioskit.py"
    name = os.path.basename(argv)
    if name == "ioskit":
        return "ioskit"
    if name.endswith(".py"):
        interpreter = "python3" if os.name == "posix" else "python"
        return f"{interpreter} {argv}"
    return argv


class Console:
    def __init__(self, color=None, stream=None):
        self.stream = stream or sys.stdout
        self.columns = width()
        self.color = bool(getattr(self.stream, "isatty", lambda: False)()) if color is None else color
        if os.environ.get("NO_COLOR"):
            self.color = False
        encoding = getattr(self.stream, "encoding", None)
        self.unicode = bool(encoding) and _fits(_GLYPHS, encoding)

    def paint(self, text, code):
        if not self.color or not code:
            return text
        return f"{code}{text}{RESET}"

    def say(self, text="", end="\n"):
        print(text, file=self.stream, end=end, flush=end != "\n")

    def blank(self):
        self.say()

    def heading(self, text):
        self.say(self.paint(text, BOLD))

    def interactive(self):
        return bool(getattr(self.stream, "isatty", lambda: False)())

    def countdown(self, text, seconds, at=0, action=None):
        if not self.interactive():
            self.say(f"{text} ({seconds})")
            return
        pad = max(40, len(text) + 8)
        for value in range(seconds, 0, -1):
            self.say(f"\r{f'{text} ({value})':<{pad}}", end="")
            if action is not None and value == at:
                action()
            time.sleep(1)
        self.say(f"\r{f'{text} (0)':<{pad}}")

    def enter(self, prompt):
        self.say(prompt)
        try:
            input()
        except EOFError:
            return False
        return True

    def ok(self, text):
        self.say(f"{self.paint('ok', GREEN)}   {text}")

    def warn(self, text):
        self.say(f"{self.paint('warn', YELLOW)} {text}")

    def fail(self, text):
        self.say(f"{self.paint('fail', RED)} {text}")

    def rows(self, pairs, label_width=16, indent=2):
        for label, value in pairs:
            gap = max(label_width, len(label) + 2)
            self.say(f"{' ' * indent}{label:<{gap}}{value}")

    def table(self, pairs, label_width=20, indent=2):
        for label, detail in pairs:
            width = max(20, self.columns - indent - label_width - 2)
            lines = textwrap.wrap(detail, width) or [""]
            pad = " " * indent
            self.say(f"{pad}{label:<{label_width}}  {lines[0]}")
            for line in lines[1:]:
                self.say(f"{pad}{'':<{label_width}}  {line}")

    def steps(self, title, items, indent=2):
        self.say(f"{' ' * indent}{title}")
        for number, item in enumerate(items, start=1):
            width = max(20, self.columns - indent - 4)
            lines = textwrap.wrap(item, width) or [""]
            self.say(f"{' ' * (indent + 2)}{number}. {lines[0]}")
            for line in lines[1:]:
                self.say(f"{' ' * (indent + 5)}{line}")

    def box(self, lines, title=None):
        limit = min(68, self.columns - 4)
        content = []
        for line in lines:
            content.extend(textwrap.wrap(line, limit - 2) or [""])

        label = title or ""
        inner = max([len(_plain(line)) for line in content] + [0]) + 2
        inner = max(inner, len(label) + 2)
        inner = min(inner, limit)

        if not self.unicode:
            edge = "+" + "-" * (inner + 2) + "+"
            block = [edge]
            if label:
                block.append(f"| {label:<{inner}} |")
                block.append(edge)
            block.extend(f"| {line:<{inner}} |" for line in content)
            block.append(edge)
            return "\n".join(block)

        block = []
        if label:
            head = f"\u2500 {label} "
            block.append("\u256d" + head + "\u2500" * (inner + 2 - len(head)) + "\u256e")
        else:
            block.append("\u256d" + "\u2500" * (inner + 2) + "\u256e")
        block.extend(f"\u2502 {line:<{inner}} \u2502" for line in content)
        block.append("\u2570" + "\u2500" * (inner + 2) + "\u256f")
        return "\n".join(block)

    def ask(self, prompt):
        self.say(prompt)
        try:
            return input("> ")
        except EOFError:
            return None

    def confirm(self, word):
        answer = self.ask(f"Type '{word}' to continue:")
        return (answer or "").strip().lower() == word
