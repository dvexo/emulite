# emulite: automate your own Emulite phones from Python

Control the phones of the Emulite app on **this PC** from a script: create, start, sleep,
wake, stop, install and open apps, tap and type, find things on the screen by their text,
copy files, read logs, take screenshots, and run any of it on many phones at once.

```python
from emulite import Emulite

emu = Emulite()
with emu.create(mode="mid") as phone:           # started here, stopped at the end
    phone.wait_ready()                          # Android has booted
    phone.install("app.xapk")                   # .apk .xapk .apks .apkm
    phone.launch("com.example.app")
    phone.tap_on(text="Sign in")                # waits for it on screen, taps it
    phone.type("me@example.com", enter=True)
    phone.screenshot("signed-in.png")

# Many phones: 3 at a time, one failure never stops the others.
result = emu.start_all(emu.phones(name="shop-*"))
print(result.summary())                         # "start: 11 of 12 ok, 1 failed ..."
```

The package talks only to the Emulite app running on this PC. It does not contain the
emulator, does not talk to any server, and needs nothing beyond Python 3.8+.

## Install

1. Install and open Emulite (it must be running while your script runs).
2. In Emulite: Settings > Advanced > **Local automation** must be on (it is by default).
3. Install the package:

   ```powershell
   pip install "G:\MY Project\EMulatror\python-libary"
   ```

   (or put the `python-libary` folder on `PYTHONPATH`).

## API

### Emulite: the app and your phones

| | |
|---|---|
| `emu = Emulite()` | connect; `EmuliteNotRunning` if Emulite is not open. Reconnects by itself if Emulite is restarted |
| `emu.list()`, `for p in emu`, `len(emu)` | all phones, as `Phone` objects |
| `emu["name"]`, `emu.phone("name")` | one phone (`PhoneNotFound` if there is none) |
| `emu.get("name")`, `"name" in emu` | the phone or `None`; does it exist |
| `emu.phones(state=..., mode=..., name="shop-*", names=[...])` | phones filtered by state (`running`, `sleeping`, `deep_sleep`, `stopped`, or a list), mode, a name pattern (`*` `?`), or a list of names |
| `emu.running()` | the phones running now |
| `emu.create(mode="single", name=None, width=720, height=1280, dpi=320, memory_mb=512, cpus=4, props=None)` | a new phone, not started; `props` only the display properties (`ro.product.model` ...) |
| `emu.get_or_create("name", mode=...)` | the phone, created first if needed |
| `emu.create_many(10, prefix="shop")` | `shop-1` ... `shop-10` (existing ones reused) |
| `emu.limits`, `emu.memory`, `emu.status()` | your plan; the VM's memory; phones, queue, account |

### Many phones at once

Each returns a `BulkResult`: `.ok` (name -> value), `.failed` (name -> exception),
`.summary()`, `.raise_for_failures()`, and it is true when nothing failed. `phones` may
be `Phone` objects or names; `on_done(name, value, error)` is called as each finishes.

| | |
|---|---|
| `emu.run(phones, task, parallel=3, retries=0)` | `task(phone)` on every phone; your own code |
| `emu.start_all(phones=None, parallel=3, wait_ready=True)` | start (default: every phone not running); queued starts are waited for |
| `emu.stop_all(phones=None)`, `emu.sleep_all(phones=None, deep=False)` | shut down / freeze |
| `emu.install_all("app.apk", phones=None, parallel=2)` | install into the running phones |
| `emu.shell_all("getprop ...", phones=None)` | one command everywhere; `.ok` holds the outputs |

Why 3 at a time: an Android boot keeps about two CPU cores busy, and Emulite's own bulk
actions use the same limit. More at once makes every phone slower, not the batch faster.

### Phone: lifecycle

| | |
|---|---|
| `phone.start(wait_queued=0, wait_ready=False)`, `phone.wake()` | start, or wake from sleep; returns e.g. `"pool 170 170"` |
| `phone.wait_ready(timeout=120)` | wait until Android has booted and answers |
| `phone.sleep()`, `phone.deep_sleep()` | freeze, memory kept (wakes in about a second) / moved to swap |
| `phone.stop()`, `phone.restart()` | shut down for real / stop and boot again |
| `phone.unqueue()` | take a start that waits for memory out of the queue |
| `phone.reset()`, `phone.delete()` | wipe its data / delete it (both cannot be undone) |
| `phone.state`, `phone.is_running`, `phone.mode`, `phone.serial` | as of the last `phone.status()` / `phone.refresh()` |
| `with phone:` | starts on entry, stops on exit |

### Phone: touch, keys and the screen

| | |
|---|---|
| `phone.tap(x, y)`, `double_tap`, `long_press(x, y, ms=800)` | touch at pixels |
| `phone.swipe(x1, y1, x2, y2, ms=300)`, `phone.scroll("down")` | swipe; scroll `down` `up` `left` `right` |
| `phone.type("text", enter=False)` | type into the focused field (one line of ASCII) |
| `phone.key("enter")`, `home()`, `back()`, `recents()`, `enter()` | keys: see `emulite.KEYS`, or any `KEYCODE_*` |
| `phone.screen_size()` | `(width, height)` |
| `phone.ui()` | what is on screen: `.find(...)`, `.find_all(...)`, `.texts()` |
| `phone.find(text=, id=, desc=, cls=, contains=False)` | first matching element or `None`; `node.center`, `node.text`, `node.bounds` |
| `phone.wait_for(text=..., timeout=20, gone=False)` | wait until it appears (or disappears) |
| `phone.tap_on(text=..., timeout=10, scroll=False)` | wait for it (scroll=True: scroll it into view), tap its middle |
| `phone.scroll_to(text=..., direction="down")` | scroll until it is on screen; returns it |
| `phone.screenshot("a.png")`, `phone.screenshot_bytes()` | the screen as PNG |

Text matches ignore case; `id` may be the full resource id (`com.app:id/login`) or only
its end (`login`); `contains=True` accepts part of a text.

### Phone: apps, files, logs, adb

| | |
|---|---|
| `phone.install(path)` | `.apk` `.xapk` `.apks` `.apkm`; `AbiNotSupported` for 32-bit-only apps |
| `phone.launch("com.app")`, `launch("com.app", ".Main")` | open an app (its launcher screen, or an activity) |
| `phone.stop_app(pkg)`, `phone.clear_app_data(pkg)`, `phone.uninstall(pkg)` | force-stop / wipe one app's data / remove it |
| `phone.packages(third_party=True)`, `phone.is_installed(pkg)`, `phone.current_app()` | installed apps; the app on screen |
| `phone.open_url("https://...")` | open a link |
| `phone.push(local, "/sdcard/Download/")`, `phone.pull(remote, local=".")` | copy files in and out |
| `phone.logcat(lines=200, grep=None)`, `phone.clear_logcat()` | the phone's log |
| `phone.getprop("ro.build.version.release")` | a system property |
| `phone.shell("...")`, `phone.adb("...")` | any shell / adb command for this phone; returns the output |

Errors are exceptions, all subclasses of `EmuliteError` (with `.code`):
`EmuliteNotRunning`, `AutomationDisabled`, `AuthenticationError` (the token was refused; after a
restart of Emulite the connection picks up the new one by itself), `LimitReached`, `ModeNotAllowed`, `AbiNotSupported`,
`PhoneNotFound`, `PhoneNotRunning`, `PhoneExists`, `Queued` (not enough memory now; the
start runs by itself later, or pass `start(wait_queued=seconds)`).

## Examples

```powershell
cd python-libary
python examples\01_create_install_adb.py C:\apps\some-app.xapk   # create, install, adb, delete
python examples\02_bulk_start_deep_sleep.py                      # 5 phones, all to deep sleep, wake one
python examples\03_screenshot.py shot.png                        # Mid phone, Settings, screenshot
python examples\04_touch_type_and_find.py                        # tap by text, type, scroll (Mid)
python examples\05_many_phones.py "Profile-*" [app.apk package]  # start, install, open, screenshot, sleep
python examples\06_files_logs_and_info.py                        # push/pull, logcat, one command on all
python examples\07_daily_routine.py "shop-*" com.example.app Home  # wake, open, check, screenshot, sleep
```

Examples 1-4 and 6 make their own phones and delete them. Examples 5 and 7 work on your
phones whose names match the pattern and leave them asleep. Example 2 needs a plan that
allows 5 phones at once; examples 3 and 4 need Mid mode in your plan.

## Limits and security

- **Your plan applies.** Every call goes through the same code as Emulite's own window:
  starts through its memory limiter and the plan's limit of phones running at once,
  creation through the plan's modes, installs through the same 32-bit check. Over the
  limit you get `LimitReached`, not a crash. Automation is not a way past the plan.
- **Local only.** Emulite listens on `127.0.0.1` on a port it picks at each start; it is
  not reachable from the network. Every request needs a token: 32 random bytes made at
  each start and written, with the port, to `%LOCALAPPDATA%\EmuManager\automation.json`,
  which only your Windows account can read. The file is deleted when Emulite closes.
- **Not from web pages.** Requests a browser would make (an `Origin` header, or a `Host`
  other than 127.0.0.1 / localhost) are refused, so a web page cannot drive your phones.
- **adb is scoped to the phone.** Commands always go to that phone; `devices`,
  `connect`, `-s`, `kill-server` and similar are refused.
- **Turn it off** in Settings > Advanced > Local automation: requests are then refused.
- What it does not protect against: other programs running as your Windows user can
  read the token, like they can read your other files. Anything that already runs as
  you could also control WSL directly; the endpoint adds no new access for it.

Not included, on purpose: store or payment integration, scraping, and any change of
what a phone reports about its hardware (IMEI, serial, build fingerprint).

## Tests

Without Emulite (text quoting, keys, the screen reader, bulk runs):

```powershell
python -m unittest discover -s tests -p "test_offline.py" -v
```

Against the real Emulite on this PC (it must be open; phones named `test-py-*` are made
and deleted):

```powershell
cd python-libary
$env:EMULITE_APK = "C:\apps\some-app.xapk"       # optional: the install test
$env:EMULITE_APK32 = "C:\apps\some-32bit.apk"    # optional: the 32-bit refusal
python -m unittest discover -s tests -v
```

`test_limit_is_enforced` needs a plan with a small limit (signed out: 2 phones at once);
on a large plan it is skipped.
