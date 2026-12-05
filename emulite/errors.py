"""Exceptions raised by the emulite package. All derive from EmuliteError."""


class EmuliteError(Exception):
    """Something Emulite refused or could not do. `code` is the endpoint's error code."""

    def __init__(self, message, code="error", status=None):
        super().__init__(message)
        self.code = code
        self.status = status


class EmuliteNotRunning(EmuliteError):
    """Emulite is not open on this PC (or its local automation is not reachable)."""


class AutomationDisabled(EmuliteError):
    """Local automation is turned off in Emulite's Settings."""


class AuthenticationError(EmuliteError):
    """The token was refused. After a restart of Emulite the connection reads the new one by itself."""


class LimitReached(EmuliteError):
    """Your plan's limit of phones running at once is reached. Stop one first."""


class ModeNotAllowed(EmuliteError):
    """Your plan does not include this mode (single, mid or full)."""


class AbiNotSupported(EmuliteError):
    """The app is 32-bit only (or has no ABI this phone runs). Emulite runs 64-bit apps."""


class PhoneNotFound(EmuliteError):
    """No phone (profile) with that name."""


class PhoneNotRunning(EmuliteError):
    """The phone has to be running for this (start it first)."""


class PhoneExists(EmuliteError):
    """A phone with that name exists already."""


class Queued(EmuliteError):
    """Not enough memory right now: the start is queued and happens by itself later."""


_BY_CODE = {
    "automation_off": AutomationDisabled,
    "unauthorized": AuthenticationError,
    "limit_reached": LimitReached,
    "mode_not_allowed": ModeNotAllowed,
    "abi_not_supported": AbiNotSupported,
    "not_found": PhoneNotFound,
    "not_running": PhoneNotRunning,
    "exists": PhoneExists,
}


def from_answer(status, body):
    code = (body or {}).get("code", "error")
    message = (body or {}).get("error", f"HTTP {status}")
    return _BY_CODE.get(code, EmuliteError)(message, code=code, status=status)
