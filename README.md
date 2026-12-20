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

**Contents:** [Install](#install) ·
[Creating a device](#creating-a-device) ([quick answers](#quick-answers),
[parameters](#parameters-of-emucreate), [device profiles](#device-profiles),
[memory, CPU and graphics](#memory-cpu-and-graphics), [name and ID](#name-and-id),
[creating many](#creating-many), [create vs start](#create-vs-start),
[errors](#errors-when-creating), [proxy](#proxy)) · [API](#api) ·
[Examples](#examples) · [Limits and security](#limits-and-security) · [Tests](#tests)

## Install

1. Install and open Emulite (it must be running while your script runs).
2. In Emulite: Settings > Advanced > **Local automation** must be on (it is by default).
3. Install the package:

   ```powershell
   pip install "G:\MY Project\EMulatror\python-libary"
   ```

   (or put the `python-libary` folder on `PYTHONPATH`).

## Creating a device

Everything the app's **New instance** wizard does (Device, Mode, Resources), in code.
Values below are checked against the library and Emulite 0.1.11.

### Quick answers

| Question | Answer |
|---|---|
| How do I choose the device? | `emu.create(device="s21")` or `device=profiles.S21`. Six profiles, the wizard's: see [Device profiles](#device-profiles) |
| How do I set the name? | `emu.create(name="shop-1")`. Without a name it is `py-` and 6 random hex digits |
| How do I set the memory in MB? | `emu.create(memory_mb=1024)`: the RAM limit, 256-8192, default 512 |
| How many CPUs? | `emu.create(cpus=2)`: 1-16, default 4 |
| How do I create N phones? | `emu.create_many(10, prefix="shop", device="small")` makes `shop-1` ... `shop-10`; then `emu.start_all(phones)` |
| Why does my phone say Preparing? | It is booting Android: 5-7 s at 720 x 1280, about 10 s at 1080 x 2400. Only a Generic phone with 512 MB and 4 cores starts from the warm pool (under a second). `phone.start(wait_ready=True)` waits through it |
| Does the profile change IMEI? | No. A profile sets the screen and the brand/model an app sees. Never the fingerprint, serial or IMEI |

### Parameters of `emu.create()`

`emu.create(mode="single", name=None, width=None, height=None, dpi=None, memory_mb=512, cpus=4, props=None, device=None)`
returns a `Phone`, **not started**.

| Parameter | Type | Default | Allowed | What it does | Wizard field | Notes |
|---|---|---|---|---|---|---|
| `mode` | str | `"single"` | `"single"`, `"mid"`, `"full"` | What the phone contains: Single has no apps (the APK you install is the whole device), Mid adds Files and Gallery, Full adds a browser | Mode | Must be in your plan (`emu.limits["modes"]`), else `ModeNotAllowed`. Anything else: `ValueError` before anything is sent |
| `name` | str | `None` | 1-40 letters, digits, `.` `_` `-`, starting with a letter or digit | The phone's name, which is also its id | Name | `None`: `py-` + 6 hex digits. Exists already: `PhoneExists`. Not allowed: `EmuliteError` (code `invalid`). The wizard allows only 31 characters |
| `device` | `profiles.Device` or str | `None` (Generic phone) | `profiles.GENERIC`, `S21`, `A52`, `REDMI_NOTE_11`, `SMALL`, `TABLET`, or a name: `generic`, `s21`, `a52`, `redmi`, `small`, `tablet` (the wizard's ids also work) | Sets `width`, `height`, `dpi` and `props` together | Device | Unknown name: `ValueError`. New in 0.3.0 |
| `width`, `height` | int | from `device` (720, 1280) | width 240-2160, height 320-3840 | Screen size in pixels | Device (no separate field) | Given here, they win over the device. Out of range: `EmuliteError` |
| `dpi` | int | from `device` (320) | 120-640 | Screen density | Device (no separate field) | Given here, it wins over the device |
| `memory_mb` | int | `512` | 256-8192 | RAM limit in MB; what does not fit goes to swap | Memory limit | Out of range: `EmuliteError` "Memory must be 256-8192 MB and cores 1-16." The wizard offers 256, 384, 512, 768, 1024, 2048 |
| `cpus` | int | `4` | 1-16 | CPU cores for Android | CPU cores | The wizard offers 2, 4, 6, 8 |
| `props` | dict | `None` | keys: `ro.product.model`, `ro.product.brand`, `ro.product.manufacturer`, `ro.product.device`, `ro.product.name` (`profiles.ALLOWED_PROPS`); values: letters, digits, `.` `_` `-`, no spaces | Display properties an app reads | (set by Device) | Added on top of the device's; a key in both: yours wins. Any other key or a space: `EmuliteError` |

There is **no** `graphics` and **no** `proxy` parameter: see below.

Errors are `EmuliteError` subclasses (see [API](#api)); range and name refusals come as
plain `EmuliteError` with the app's message, and `.code` tells them apart (`invalid`
for the name, `error` for the ranges).

### Device profiles

The wizard's six choices, in `emulite.profiles`. Passing `device=` is the same as
passing these values yourself:

| Wizard profile | `device=` | width x height | dpi | props (`ro.product.*`) |
|---|---|---|---|---|
| Generic phone | `profiles.GENERIC`, `"generic"` | 720 x 1280 | 320 | none (Android reports `redroid12_x86_64_only` as the model) |
| Galaxy S21 class | `profiles.S21`, `"s21"` | 1080 x 2400 | 420 | brand `samsung`, manufacturer `samsung`, model `SM-G991B` |
| Galaxy A52 class | `profiles.A52`, `"a52"` | 1080 x 2400 | 420 | brand `samsung`, manufacturer `samsung`, model `SM-A525F` |
| Redmi Note 11 class | `profiles.REDMI_NOTE_11`, `"redmi"` | 1080 x 2400 | 440 | brand `Redmi`, manufacturer `Xiaomi`, model `2201117TG` |
| Small phone | `profiles.SMALL`, `"small"` | 540 x 960 | 240 | none |
| Tablet | `profiles.TABLET`, `"tablet"` | 1200 x 1920 | 240 | none |

```python
from emulite import Emulite, profiles

emu = Emulite()
phone = emu.create(name="gen-1")                                         # Generic phone, all defaults
s21 = emu.create(name="s21-1", device=profiles.S21, memory_mb=1024, cpus=2)
tab = emu.create(name="tab-1", device="tablet")
same = emu.create(name="s21-2", width=1080, height=2400, dpi=420,        # S21 class by hand
                  props={"ro.product.brand": "samsung", "ro.product.manufacturer": "samsung", "ro.product.model": "SM-G991B"})
us = emu.create(name="s21-us", device="s21", props={"ro.product.model": "SM-G991U"})  # one value changed
```

- A profile does **not** change the build fingerprint, serial or IMEI. Emulite never sets
  them, and refuses those properties.
- Only the **Generic phone with 512 MB, 4 cores and no props** can start from the warm
  pool. Measured: `start()` returned `pool ...` and Android answered in 0.6 s. With 768 MB
  it booted in 4.9 s, and a Small phone in 6.2 s. Later starts of any phone are a resume
  of about a second if it was put to sleep.
- Model values cannot contain spaces (Android's boot properties split on them), which is
  why the profiles use model codes.

### Memory, CPU and graphics

- **`memory_mb` is a RAM cap, not a reservation.** The phone uses what it needs up to the
  cap; anything beyond goes to swap on disk, which is slower. One app needs about 490 MB
  with no cap, so the default 512 keeps swapping low. Measured with Facebook:
  about 780 MB.
  - 256 is the lowest tested stable.
  - 384 saves RAM and swaps more.
  - 768 lets one app fit without swap.
- **Since Emulite 0.1.11 the cap is elastic.** A running phone that keeps stalling on
  memory gets 256 MB more at a time. It grows up to the "Most memory for one instance"
  setting (default 1536 MB), and only while the PC has room. It gives the memory back
  after 5 calm minutes. `memory_mb` is where it starts and the least it is given back
  to. Low Memory Mode turns this off.
- **Low Memory Mode** (app Settings): a phone created with the default 512 MB is
  started with 384 MB instead. A phone created with another value keeps it. There is no
  warm pool in that mode.
- **`cpus`** is the number of cores Android may use; apps themselves always run on one of
  them. 4 is the default.
  Examples 08 and 09 use 2 cores for each phone.
- **Graphics: software rendering only.** The library has no `graphics` option because
  there is no choice to make: GPU pass-through is not available under WSL2 yet (the
  wizard's Graphics field is fixed to "Software rendering").
- See what a phone was given: `phone.info["memory"]` (for example `"1024m"`),
  `phone.info["cpus"]`, `phone.info["width"]`, `phone.info["height"]`,
  `phone.info["dpi"]`, and `phone.info["extra"]` (its props).

### Name and ID

- **The name is the id.** Every call takes it (`emu["shop-1"]`, `emu.phone("shop-1")`,
  `emu.get("shop-1")`, `"shop-1" in emu`); there is no other id. Names are case
  sensitive and unique.
- **The adb port** is `phone.port` (for example 5608) and `phone.serial` is
  `"127.0.0.1:5608"`, for your own tools such as scrcpy. Emulite picks it at creation;
  you cannot choose it. A Generic phone that takes a warm-pool phone takes over that
  phone's port at its first start, so read the port after `start()`. Find a phone by
  port with `next(p for p in emu if p.port == 5608)`.
- **By pattern:** `emu.phones(name="shop-*")` (`*` any text, `?` one character).
- **Rules:** 1-40 letters, digits, `.`, `_` or `-`, starting with a letter or digit. No
  spaces.
- **`create_many` names** are `<prefix>-1`, `<prefix>-2` ... without zero padding.
  The wizard's "How many" makes `name-01`, `name-02` ..., so the two do not collide
  but do not match either.

### Creating many

```python
phones = emu.create_many(10, prefix="small", device="small", memory_mb=384, cpus=2)
result = emu.start_all(phones)            # 3 at a time, waits until each has booted
print(result.summary())                   # "start: 10 of 10 ok, 0 failed (31.1 s)"
```

- **`create_many(count, prefix="py", mode="single", start_at=1, **create_kwargs)`**
  - It calls `get_or_create` for each name, so a name that exists is reused **as it
    is**, even with other settings, and nothing is created twice. Re-running a script is
    therefore safe.
  - It creates one phone at a time and stops at the first error; phones made before
    that error stay.
  - `start_at=11` continues a series.
  - A loop of your own (`[emu.create(name=f"shop-{i:02}") for i in ...]`) gives you
    other names, and raises `PhoneExists` on a re-run.
- **`start_all(phones, parallel=3, wait_ready=True, wait_queued=600)`**
  - It starts 3 at a time, because an Android boot keeps about two cores busy.
  - A start Emulite queues for memory is waited for up to `wait_queued` seconds.
  - Starts over your plan's limit of phones running at once are reported in
    `.failed` as `LimitReached`; the others still start.
  - Measured: 10 Small phones, ready in 31 s.
- **Costs**
  - **Disk:** a profile costs about 10 MB until it is first used.
  - **RAM:** each running phone uses its own RAM, about 340 MB idle (measured), more with an
    app. Emulite boots a phone only when the memory is there, otherwise it queues it.
- **Warm pool:** Emulite keeps a few booted Generic phones ready. Only Generic phones
  with the defaults use it, and only at their first start; the rest boot.

### Create vs start

`create()` only makes the profile. Nothing runs until you start it.

| You want | Code |
|---|---|
| Create only | `phone = emu.create(...)` |
| "Start it right away" | `phone = emu.create(...)`, then `phone.start(wait_ready=True)` |
| Start, wait for Android yourself | `phone.start()`, then `phone.wait_ready(timeout=120)` |
| Start, wait if memory is short | `phone.start(wait_queued=300, wait_ready=True)`; without `wait_queued` a queued start raises `Queued` at once (it still runs later by itself) |
| Start, use, stop | `with phone:` starts it on entry (if not running) and **stops** it on exit. It does not wait for Android, so call `phone.wait_ready()` first, and it does not delete the phone |
| Create, use, remove | see below |

```python
from emulite import Emulite

emu = Emulite()
phone = emu.create(device="s21", memory_mb=1024)
try:
    with phone:                          # started here
        phone.wait_ready()               # Android has booted (the app shows Preparing until then)
        print(phone.getprop("ro.product.model"))   # SM-G991B
finally:
    phone.delete()                       # stopped by `with`, removed here
```

`start()` returns Emulite's report, for example `pool 190 190` (from the warm pool) or
`absent 3960 4140` (a boot).

### Re-runnable scripts

```python
phone = emu.get_or_create("daily-1", device="a52", memory_mb=768)  # made the first time only
if not phone.is_running:
    phone.start(wait_ready=True)
```

`get_or_create` never changes an existing phone. To change the settings, delete the
phone and create it again; its apps and data go with it.

### Errors when creating

```python
from emulite import Emulite, EmuliteError, LimitReached, ModeNotAllowed, PhoneExists, Queued

emu = Emulite()
try:
    phone = emu.create(mode="full", name="shop-1", device="tablet")
    phone.start(wait_ready=True)
except ValueError as e:          # mode not single/mid/full, unknown device: nothing was sent
    print(e)
except ModeNotAllowed as e:      # mode not in your plan
    print(e)
except PhoneExists as e:         # "emu: profile exists: shop-1"
    print(e)
except LimitReached as e:        # plan's limit of phones running at once (from start)
    print(e)
except Queued as e:              # not enough memory now; it starts by itself later
    print(e)
except EmuliteError as e:        # a value out of range (e.code "error") or a bad name ("invalid")
    print(e.code, e)
```

### Proxy

The library cannot set a proxy: Emulite's local automation has no command for it. Set
it per phone in the app, in the phone's **Network** tab, after creating it.

### Examples for creating

```powershell
python examples\08_create_devices.py   # Generic, S21 (1 GB, 2 cores), Tablet, a changed profile, get_or_create, errors, start
python examples\09_create_many.py 10   # 10 Small phones: create_many, start_all 3 at a time, stop, delete
```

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
| `emu.create(mode="single", name=None, width=None, height=None, dpi=None, memory_mb=512, cpus=4, props=None, device=None)` | a new phone, not started. `device="s21"` etc. sets the screen and props; `props` only the display properties (`ro.product.model` ...). See [Creating a device](#creating-a-device) |
| `emu.get_or_create("name", mode=..., **create_kwargs)` | the phone, created first if needed (an existing one is not changed) |
| `emu.create_many(10, prefix="shop", **create_kwargs)` | `shop-1` ... `shop-10` (existing ones reused) |
| `emulite.profiles` | `GENERIC`, `S21`, `A52`, `REDMI_NOTE_11`, `SMALL`, `TABLET`, `ALL`, `ALLOWED_PROPS`, `get("s21")` |
| `emu.limits`, `emu.memory`, `emu.status()` | your plan; the VM's memory; phones, queue, account |

### Many phones at once

Each returns a `BulkResult`: `.ok` (name -> value), `.failed` (name -> exception),
`.summary()`, `.raise_for_failures()`, and it is true when nothing failed. `phones` may
be `Phone` objects or names; `on_done(name, value, error)` is called as each finishes.

| | |
|---|---|
| `emu.run(phones, task, parallel=3, retries=0)` | `task(phone)` on every phone; your own code |
| `emu.start_all(phones=None, parallel=3, wait_ready=True, wait_queued=600)` | start (default: every phone not running); queued starts are waited for up to `wait_queued` s |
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
| `phone.state`, `phone.is_running`, `phone.mode`, `phone.port`, `phone.serial`, `phone.info` | as of the last `phone.status()` / `phone.refresh()`; `info` also has `width`, `height`, `dpi`, `memory`, `cpus`, `extra` |
| `with phone:` | starts on entry (does not wait for Android: call `wait_ready()`), stops on exit (does not delete) |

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
$env:PYTHONPATH = (Get-Location).Path      # not needed after pip install
python examples\01_create_install_adb.py C:\apps\some-app.xapk   # create, install, adb, delete
python examples\02_bulk_start_deep_sleep.py                      # 5 phones, all to deep sleep, wake one
python examples\03_screenshot.py shot.png                        # Mid phone, Settings, screenshot
python examples\04_touch_type_and_find.py                        # tap by text, type, scroll (Mid)
python examples\05_many_phones.py "Profile-*" [app.apk package]  # start, install, open, screenshot, sleep
python examples\06_files_logs_and_info.py                        # push/pull, logcat, one command on all
python examples\07_daily_routine.py "shop-*" com.example.app Home  # wake, open, check, screenshot, sleep
python examples\08_create_devices.py                             # every create option, errors, start (see Creating a device)
python examples\09_create_many.py 10                             # 10 Small phones, started 3 at a time, then deleted
```

Examples 1-4, 6, 8 and 9 make their own phones and delete them. Examples 5 and 7 work on your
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

Without Emulite (text quoting, keys, the screen reader, bulk runs, device profiles,
what `create()` sends):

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
