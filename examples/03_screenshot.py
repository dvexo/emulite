"""Start a phone, open Settings, save a screenshot, remove the phone.

    python examples/03_screenshot.py [out.png]
"""
import sys
import time

from emulite import Emulite

out = sys.argv[1] if len(sys.argv) > 1 else "emulite-screenshot.png"
emu = Emulite()
phone = emu.create(mode="mid")
try:
    with phone:
        phone.shell("am start -a android.settings.SETTINGS")
        time.sleep(2)
        print("saved", phone.screenshot(out))
finally:
    phone.delete()
