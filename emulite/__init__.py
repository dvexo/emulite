"""Automate your own Emulite phones on this PC.

    from emulite import Emulite
    emu = Emulite()
    with emu.create(mode="single", device="s21") as phone:
        phone.wait_ready()
        phone.install("app.apk")
        phone.launch("com.example.app")
        phone.tap_on(text="Sign in")

    # many phones, 3 at a time; one failure never stops the others
    result = emu.start_all(emu.phones(name="shop-*"))
    print(result.summary())
"""

from . import profiles
from .bulk import BulkResult
from .client import KEYS, MODES, Emulite, Phone
from .errors import (
    AbiNotSupported,
    AuthenticationError,
    AutomationDisabled,
    EmuliteError,
    EmuliteNotRunning,
    LimitReached,
    ModeNotAllowed,
    PhoneExists,
    PhoneNotFound,
    PhoneNotRunning,
    Queued,
)
from .ui import Node, UiTree

__version__ = "0.3.0"
__all__ = [
    "Emulite", "Phone", "MODES", "KEYS", "BulkResult", "UiTree", "Node", "profiles",
    "EmuliteError", "EmuliteNotRunning", "AutomationDisabled", "AuthenticationError", "LimitReached",
    "ModeNotAllowed", "AbiNotSupported", "PhoneNotFound", "PhoneNotRunning", "PhoneExists", "Queued",
]
