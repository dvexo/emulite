# emulite: automate your own Emulite phones from Python

Control the phones of the Emulite app on **this PC** from a script: create, start, sleep,
deep sleep, wake, stop, install apps, run adb and shell commands, take screenshots.

```python
from emulite import Emulite

emu = Emulite()
with emu.create(mode="single") as phone:        # started here, stopped at the end
    phone.install("app.xapk")                   # .apk .xapk .apks .apkm
    print(phone.shell("getprop ro.build.version.release"))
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

| | |
|---|---|
| `emu = Emulite()` | connect; raises `EmuliteNotRunning` if Emulite is not open |
| `emu.list()` | all phones, as `Phone` objects |
| `emu.phone("name")` | one phone (`PhoneNotFound` if there is none) |
| `emu.create(mode="single", name=None, width=720, height=1280, dpi=320, memory_mb=512, cpus=4, props=None)` | a new phone, not started; `mode` is `single`, `mid` or `full`; `props` only the display properties (`ro.product.model` ...) |
| `emu.limits` | your plan: `maxInstances` (running at once), `modes` |
| `emu.status()` | phones, start queue, account, VM memory |
| `phone.start()` / `phone.wake()` | start, or wake from sleep / deep sleep; returns e.g. `"pool 170 170"` (how, ms to usable) |
| `phone.sleep()` | freeze, keep memory (wakes in about a second) |
| `phone.deep_sleep()` | freeze, memory to swap (about 80 MB stays in RAM) |
| `phone.stop()` | shut down for real (frees the memory) |
| `phone.delete()` | delete the phone and its data |
| `phone.install(path)` | install `.apk` `.xapk` `.apks` `.apkm`; `AbiNotSupported` for 32-bit-only apps |
| `phone.adb("shell ls /sdcard")` | any adb command for this phone; returns its output |
| `phone.shell("...")` | a shell command inside the phone; returns its output |
| `phone.screenshot("shot.png")` | save the screen as PNG |
| `phone.status()`, `phone.state` | `running`, `sleeping`, `deep_sleep` or `stopped` |
| `with phone:` / `with emu.create() as phone:` | starts on entry, stops on exit |

Errors are exceptions, all subclasses of `EmuliteError` (with `.code`):
`EmuliteNotRunning`, `AutomationDisabled`, `AuthenticationError` (Emulite was restarted:
make a new `Emulite()`), `LimitReached`, `ModeNotAllowed`, `AbiNotSupported`,
`PhoneNotFound`, `PhoneNotRunning`, `PhoneExists`, `Queued` (not enough memory now; the
start runs by itself later, or pass `start(wait_queued=seconds)`).

## Examples

```powershell
cd python-libary
python examples\01_create_install_adb.py C:\apps\some-app.xapk   # create, install, adb, delete
python examples\02_bulk_start_deep_sleep.py                      # 5 phones, all to deep sleep, wake one
python examples\03_screenshot.py shot.png                        # Mid phone, Settings, screenshot
```

Each example deletes the phones it made. Example 2 needs a plan that allows 5 phones at
once; on a smaller plan it shows `LimitReached` for the ones over the limit. Example 3
needs Mid mode in your plan.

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
