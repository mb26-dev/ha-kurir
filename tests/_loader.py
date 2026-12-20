"""Load Kurir modules without Home Assistant (python3 -m unittest discover tests)."""

import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "kurir"


def load(*names: str) -> dict:
    """Import the given pure modules of the integration (in order) and return them by name."""
    if "kurir_pkg" not in sys.modules:
        pkg = types.ModuleType("kurir_pkg")
        pkg.__path__ = [str(ROOT)]
        sys.modules["kurir_pkg"] = pkg
    out = {}
    for mod in names:
        full = f"kurir_pkg.{mod}"
        if full not in sys.modules:
            spec = importlib.util.spec_from_file_location(full, ROOT / f"{mod}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[full] = module
            spec.loader.exec_module(module)
        out[mod] = sys.modules[full]
    return out
