import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Output:
    code: int
    out: str
    err: str


def user_bin():
    folder = os.environ.get("XDG_BIN_HOME")
    return Path(folder) if folder else Path.home() / ".local" / "bin"


class Programs:
    def find(self, name):
        found = shutil.which(name)
        if found:
            return found
        candidate = user_bin() / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
        return None

    def run(self, argv, timeout=15):
        try:
            result = subprocess.run(
                argv,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except OSError as exc:
            return Output(127, "", str(exc))
        except subprocess.TimeoutExpired:
            return Output(124, "", f"{argv[0]} timed out after {timeout}s")
        return Output(result.returncode, result.stdout or "", result.stderr or "")

    def watched(self, argv, cwd=None):
        """Run argv, show its output live, and return the exit code and the text."""
        try:
            process = subprocess.Popen(
                argv,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except OSError as exc:
            print(f"could not run {argv[0]}: {exc}", file=sys.stderr)
            return 127, str(exc)
        lines = []
        for line in process.stdout:
            print(line, end="", flush=True)
            lines.append(line)
        return process.wait(), "".join(lines)

    def stream(self, argv, cwd=None):
        try:
            return subprocess.call(argv, cwd=cwd)
        except OSError as exc:
            print(f"could not run {argv[0]}: {exc}", file=sys.stderr)
            return 127
