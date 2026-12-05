"""A routine to run every day on a group of phones (Task Scheduler, or by hand): wake each
phone, open your app, check that it shows what it should, keep a screenshot, and put the
phone back to sleep. Each phone is handled from start to end by one worker, 3 at a time,
with one retry; the report lists the phones that need a look.

    python examples/07_daily_routine.py "shop-*" com.example.app "Home"

Arguments: phone name pattern, the app's package, a text the app shows when all is well.
"""
import datetime
import os
import sys

from emulite import Emulite, EmuliteError

pattern, package, expected = (sys.argv[1:4] + [None, None, None])[:3]
if not (pattern and package and expected):
    sys.exit(__doc__)

emu = Emulite()
day = datetime.date.today().isoformat()
folder = os.path.join("routine", day)
os.makedirs(folder, exist_ok=True)


def routine(phone):
    phone.start(wait_queued=600, wait_ready=True)  # wakes a sleeping phone in about a second
    try:
        phone.stop_app(package)  # a clean start of the app
        phone.launch(package)
        phone.wait_for(text=expected, contains=True, timeout=45)
        return phone.screenshot(os.path.join(folder, f"{phone.name}.png"))
    except EmuliteError:
        phone.screenshot(os.path.join(folder, f"{phone.name}-PROBLEM.png"))
        raise
    finally:
        phone.sleep()


phones = emu.phones(name=pattern)
print(f"{day}: {len(phones)} phones match {pattern!r}")
result = emu.run(phones, routine, parallel=3, retries=1, action="daily routine", on_done=lambda n, v, e: print(f"  {n}: {'needs a look: ' + str(e) if e else 'ok'}"))
print(result.summary())
print("screenshots in", os.path.abspath(folder))
sys.exit(0 if result else 1)
