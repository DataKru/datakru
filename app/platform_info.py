from __future__ import annotations

import os
import platform
import sys
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

_TOOLCHAIN_PATH = Path(__file__).resolve().parents[1] / "platform" / "toolchain.yaml"


@lru_cache(maxsize=1)
def load_toolchain() -> Dict[str, Any]:
    if not _TOOLCHAIN_PATH.is_file():
        return {"platform_bundle": "unknown", "python": sys.version.split()[0]}
    with _TOOLCHAIN_PATH.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return data


def _pkg_version(name: str) -> Optional[str]:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def platform_version_payload() -> Dict[str, Any]:
    tc = load_toolchain()
    bundle = tc.get("platform_bundle") or os.environ.get("DATAKRU_PLATFORM_BUNDLE") or "unknown"
    return {
        "platform_bundle": bundle,
        "python_version": platform.python_version(),
        "python_image_target": tc.get("base_image"),
        "toolchain_python": tc.get("python"),
        "packages": {
            "mlflow": _pkg_version("mlflow"),
            "scikit-learn": _pkg_version("scikit-learn"),
            "pandas": _pkg_version("pandas"),
            "numpy": _pkg_version("numpy"),
        },
    }
