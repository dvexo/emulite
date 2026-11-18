"""Automate your own Emulite phones on this PC.

    from emulite import Emulite
    emu = Emulite()
    with emu.create(mode="single") as phone:
        phone.install("app.apk")
        print(phone.shell("getprop ro.build.version.release"))
"""

from .client import MODES, Emulite, Phone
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

__version__ = "0.1.0"
__all__ = [
    "Emulite", "Phone", "MODES",
    "EmuliteError", "EmuliteNotRunning", "AutomationDisabled", "AuthenticationError", "LimitReached",
    "ModeNotAllowed", "AbiNotSupported", "PhoneNotFound", "PhoneNotRunning", "PhoneExists", "Queued",
]
