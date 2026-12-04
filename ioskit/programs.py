import shutil
import subprocess
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Output:
    code: int
    out: str
    err: str


class Programs:
    def find(self, name):
        return shutil.which(name)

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

    def stream(self, argv, cwd=None):
        try:
            return subprocess.call(argv, cwd=cwd)
        except OSError as exc:
            print(f"could not run {argv[0]}: {exc}", file=sys.stderr)
            return 127
