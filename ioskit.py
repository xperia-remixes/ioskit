#!/usr/bin/env python3
import sys
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("ioskit needs Python 3.10 or newer")

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ioskit.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
