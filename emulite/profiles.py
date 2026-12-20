"""Device profiles: the six choices of the "Device" step in Emulite's New instance wizard.

    from emulite import Emulite, profiles
    emu = Emulite()
    phone = emu.create(device=profiles.S21, memory_mb=1024, cpus=2)
    phone = emu.create(device="tablet")          # the same, by id

A profile sets the screen size, the density and the brand and model an app sees (for
compatibility testing). It does not change the build fingerprint, the serial or the
IMEI: Emulite never sets those. Only GENERIC (with 512 MB and 4 cores, the defaults) can
start from the warm pool (about 2 s); every other profile boots Android on its first
start (5 to 7 s at 720 x 1280, about 10 s at 1080 x 2400).

The values are the wizard's own (Wizard.tsx in the app, Emulite 0.1.11).
"""

from collections import namedtuple

#: One device profile. `props` is a tuple of (property, value) pairs, the display
#: properties the profile reports (see ALLOWED_PROPS).
Device = namedtuple("Device", "id label width height dpi props")


def _product(brand, manufacturer, model):
    return (("ro.product.brand", brand), ("ro.product.manufacturer", manufacturer), ("ro.product.model", model))


GENERIC = Device("default", "Generic phone", 720, 1280, 320, ())
S21 = Device("galaxy-s21", "Galaxy S21 class", 1080, 2400, 420, _product("samsung", "samsung", "SM-G991B"))
A52 = Device("galaxy-a52", "Galaxy A52 class", 1080, 2400, 420, _product("samsung", "samsung", "SM-A525F"))
REDMI_NOTE_11 = Device("redmi-note11", "Redmi Note 11 class", 1080, 2400, 440, _product("Redmi", "Xiaomi", "2201117TG"))
SMALL = Device("small", "Small phone", 540, 960, 240, ())
TABLET = Device("tablet", "Tablet", 1200, 1920, 240, ())

#: Every profile, in the wizard's order.
ALL = (GENERIC, S21, A52, REDMI_NOTE_11, SMALL, TABLET)

#: Names accepted by emu.create(device=...): the wizard's ids plus short forms.
BY_NAME = {d.id: d for d in ALL}
BY_NAME.update({"generic": GENERIC, "s21": S21, "a52": A52, "redmi": REDMI_NOTE_11, "redmi-note-11": REDMI_NOTE_11, "redmi_note_11": REDMI_NOTE_11})

#: The only properties a phone may be given (anything else is refused by Emulite).
#: Values: letters, digits, ".", "_" and "-" only (no spaces).
ALLOWED_PROPS = ("ro.product.model", "ro.product.brand", "ro.product.manufacturer", "ro.product.device", "ro.product.name")


def get(device):
    """A Device from a Device, or from its name ("s21", "galaxy-s21", "tablet" ...; case ignored)."""
    if isinstance(device, Device):
        return device
    key = str(device).strip().lower()
    if key not in BY_NAME:
        raise ValueError(f"unknown device {device!r}: use one of {sorted(BY_NAME)} or an emulite.profiles.Device")
    return BY_NAME[key]
