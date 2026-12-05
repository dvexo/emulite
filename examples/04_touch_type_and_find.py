"""Drive a phone by what is on its screen: open Settings, read the screen, scroll to an
entry and tap it by its text, wait for the next screen, go back. Uses a throwaway MID phone.

    python examples/04_touch_type_and_find.py
"""
from emulite import Emulite

emu = Emulite()
phone = emu.create(mode="mid", name="py-touch-demo")
try:
    phone.start(wait_ready=True)  # returns once Android has booted
    print("screen", phone.screen_size(), "| app on screen:", phone.current_app())

    phone.launch("com.android.settings")
    phone.wait_for(text="Settings", contains=True, timeout=20)
    print("Settings shows:", phone.ui().texts()[:8])

    # Tap an entry by its text; scroll=True scrolls the list until it is on screen.
    entry = phone.tap_on(text="Display", contains=True, scroll=True)
    print("tapped", entry)
    phone.wait_for(text="Brightness", contains=True)
    phone.screenshot("py-touch-display.png")
    phone.back()

    # Typing goes into whatever field has the focus, e.g. after tapping one:
    #   phone.tap_on(id="username"); phone.type("me@example.com", enter=True)

    phone.scroll("down")
    phone.home()
    print("saved py-touch-display.png")
finally:
    phone.delete()
    print("deleted", phone.name)
