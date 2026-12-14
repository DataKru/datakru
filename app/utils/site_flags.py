"""Public-site launch flags.

``SHIFT_PUBLIC_ACCESS`` is the single switch for the Shift launch. Off: the site says "Launching soon" and
``/shift`` is not served. On: the site says "New", the nav / footer / hero link to ``/shift`` and ``/shift`` is live.
"""
from __future__ import annotations

import os

_TRUTHY = ("1", "true", "yes", "on")


def shift_public() -> bool:
    return os.getenv("SHIFT_PUBLIC_ACCESS", "").strip().lower() in _TRUTHY
