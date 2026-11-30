"""Keep runtime state outside source control and integration credentials out of reports."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
ROOT = Path(os.getenv("PARCEL_PROJECT_ROOT", Path(__file__).resolve().parents[2])).resolve()
RUNTIME = Path(os.getenv("PARCEL_RUNTIME", ROOT / "runtime")).resolve()
AS_OF = "2026-11-29"


def runtime() -> Path:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    return RUNTIME
