from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ecommerce_dw.config import Settings
from ecommerce_dw.postgres import consolidate_stream_events


def main() -> None:
    summary = consolidate_stream_events(Settings.load())
    print(summary)


if __name__ == "__main__":
    main()
