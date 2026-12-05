"""Work on many of your phones at once: start them (3 at a time), install an app into
all of them (2 at a time), open it, take one screenshot each, then put them to sleep.
One phone failing never stops the others; the summary says which ones did not work.

    python examples/05_many_phones.py "Profile-*"                 start, screenshot, sleep
    python examples/05_many_phones.py "Profile-*" app.apk com.example.app

The pattern picks phones by name (* any text, ? one character).
"""
import os
import sys

from emulite import Emulite

pattern = sys.argv[1] if len(sys.argv) > 1 else "Profile-*"
apk = sys.argv[2] if len(sys.argv) > 2 else None
package = sys.argv[3] if len(sys.argv) > 3 else None

emu = Emulite()
phones = emu.phones(name=pattern)
if not phones:
    sys.exit(f"No phone matches {pattern!r}. Your phones: {[p.name for p in emu.list()][:10]} ...")
print(f"{len(phones)} phones match {pattern!r}")


def progress(name, value, error):
    print(f"  {name}: {'FAILED ' + str(error) if error else 'ok'}")


# 1. Start, 3 at a time. Starts Emulite queues for memory are waited for.
result = emu.start_all(phones, parallel=3, wait_ready=True, on_done=progress)
print(result.summary())
ready = [p for p in phones if p.name in result.ok or p.status()["state"] == "running"]

# 2. Install, 2 at a time (each install copies the whole package).
if apk:
    print(emu.install_all(apk, ready, parallel=2, on_done=progress).summary())

# 3. Anything of your own on each phone: here open the app and take a screenshot.
os.makedirs("shots", exist_ok=True)


def open_and_shoot(phone):
    if package:
        phone.launch(package)
        phone.wait_for(cls="android.widget.FrameLayout", timeout=15)
    return phone.screenshot(os.path.join("shots", f"{phone.name}.png"))


print(emu.run(ready, open_and_shoot, parallel=4, retries=1, action="screenshot").summary())

# 4. Sleep: memory kept, each wakes in about a second next time.
print(emu.sleep_all(ready).summary())
