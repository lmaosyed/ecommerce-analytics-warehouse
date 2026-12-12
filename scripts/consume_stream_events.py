from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ecommerce_dw.config import Settings
from ecommerce_dw.streaming import consume_forever


if __name__ == "__main__":
    consume_forever(Settings.load())
