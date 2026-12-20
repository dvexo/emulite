"""Emulite and Phone: control your own Emulite phones on this PC from Python.

Talks only to the Emulite app running on this PC, through its local automation endpoint
(127.0.0.1, with a token that Emulite writes to %LOCALAPPDATA%\\EmuManager\\automation.json
at each start). Every action goes through the same code as Emulite's window, so the same
plan limits and the same memory limiter apply. Standard library only.
"""

import base64
import fnmatch
import json
import os
import secrets
import shlex
import socket
import time
import urllib.error
import urllib.request

from . import bulk, profiles
from .errors import AuthenticationError, EmuliteError, EmuliteNotRunning, PhoneNotRunning, Queued, from_answer
from .ui import UiTree

MODES = ("single", "mid", "full")

#: Names accepted by Phone.key(), mapped to Android key codes. Any KEYCODE_* name or
#: number works too: phone.key("KEYCODE_CAMERA"), phone.key(27).
KEYS = {
    "home": 3, "back": 4, "call": 5, "endcall": 6, "up": 19, "down": 20, "left": 21, "right": 22,
    "center": 23, "volume_up": 24, "volume_down": 25, "power": 26, "camera": 27, "tab": 61,
    "space": 62, "enter": 66, "delete": 67, "backspace": 67, "menu": 82, "search": 84,
    "play_pause": 85, "page_up": 92, "page_down": 93, "escape": 111, "forward_delete": 112,
    "move_home": 122, "move_end": 123, "mute": 164, "recents": 187, "app_switch": 187,
    "sleep": 223, "wakeup": 224, "brightness_down": 220, "brightness_up": 221,
}


def _info_file():
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise EmuliteNotRunning("Emulite runs on Windows; LOCALAPPDATA is not set.")
    return os.path.join(base, "EmuManager", "automation.json")


def _read_info():
    path = _info_file()
    try:
        with open(path, encoding="utf-8") as f:
            info = json.load(f)
    except FileNotFoundError:
        raise EmuliteNotRunning("Emulite is not running (no automation.json). Open Emulite, then try again.") from None
    except (OSError, ValueError) as e:
        raise EmuliteNotRunning(f"Cannot read {path}: {e}") from None
    return int(info["port"]), str(info["token"])


def input_text_arg(text):
    """`text` as one argument for Android's `input text`, quoted for the device shell.
    `input text` types ASCII only and reads %s as a space."""
    text = str(text)
    if any(ord(c) > 126 or ord(c) < 32 for c in text):
        raise ValueError("Phone.type() types one line of plain ASCII text (the limit of Android's `input text`); press Enter with phone.key('enter').")
    return shlex.quote(text.replace(" ", "%s"))


def create_args(mode="single", name=None, width=None, height=None, dpi=None, memory_mb=512, cpus=4, props=None, device=None):
    """The request emu.create() sends, as a dict (no Emulite needed: used by the tests).

    `device` (a profiles.Device or its name) gives width, height, dpi and props; any of
    width, height or dpi given here wins over it, and `props` are added to the device's
    (a key in both: yours wins). Without a device the Generic phone's values are used."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    d = profiles.get(device) if device is not None else profiles.GENERIC
    merged = dict(d.props)
    merged.update(props or {})
    return {
        "name": name or f"py-{secrets.token_hex(3)}",
        "mode": mode,
        "width": d.width if width is None else width,
        "height": d.height if height is None else height,
        "dpi": d.dpi if dpi is None else dpi,
        "memoryMb": memory_mb,
        "cpus": cpus,
        "props": sorted(merged.items()),
    }


def keycode(key):
    """A key name ("home", "back", "enter" ...), a KEYCODE_* name, or a number -> code."""
    if isinstance(key, int):
        return str(key)
    k = str(key).strip()
    if k.isdigit():
        return k
    if k.upper().startswith("KEYCODE_"):
        return k.upper()
    if k.lower() in KEYS:
        return str(KEYS[k.lower()])
    raise ValueError(f"unknown key {key!r}: use one of {sorted(KEYS)}, a KEYCODE_* name or a number")


class Emulite:
    """A connection to the Emulite app on this PC.

    >>> emu = Emulite()
    >>> [p.name for p in emu.list()]
    >>> phone = emu["Profile-1"]
    """

    def __init__(self, timeout=600.0):
        self._port, self._token = _read_info()
        self.timeout = timeout
        self.info = self._call("ping", timeout=10)
        self.version = self.info.get("version")

    def __repr__(self):
        return f"<Emulite {self.version} on 127.0.0.1:{self._port}>"

    # -- transport -----------------------------------------------------------------
    def _call(self, command, timeout=None, **args):
        try:
            return self._send(command, timeout, args)
        except AuthenticationError:
            # Emulite was restarted: it wrote a new port and token. Read them and try once more.
            port, token = _read_info()
            if (port, token) == (self._port, self._token):
                raise
            self._port, self._token = port, token
            return self._send(command, timeout, args)

    def _send(self, command, timeout, args):
        url = f"http://127.0.0.1:{self._port}/v1/{command}"
        body = json.dumps(args).encode()
        req = urllib.request.Request(url, data=body, method="POST", headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                return json.loads(r.read() or b"{}").get("ok")
        except urllib.error.HTTPError as e:
            try:
                answer = json.loads(e.read() or b"{}")
            except (ValueError, OSError):
                answer = {}
            finally:
                e.close()
            raise from_answer(e.code, answer) from None
        except (urllib.error.URLError, ConnectionError, socket.timeout) as e:
            reason = getattr(e, "reason", e)
            if isinstance(reason, (ConnectionRefusedError, ConnectionResetError)) or "refused" in str(reason).lower():
                raise EmuliteNotRunning("Emulite is not running (its local automation does not answer). Open Emulite, then try again.") from None
            raise EmuliteError(f"No answer from Emulite: {reason}") from None

    # -- phones --------------------------------------------------------------------
    def list(self):
        """All phones (profiles), as Phone objects."""
        return [Phone(self, p["name"], p) for p in self._call("status", timeout=60)["profiles"]]

    def phones(self, state=None, mode=None, name=None, names=None):
        """Phones filtered by any of:
        state: "running", "sleeping", "deep_sleep", "stopped" (or a list of them);
        mode: "single", "mid", "full"; name: a pattern such as "Profile-*" or "shop-?";
        names: an explicit list of names (kept in that order)."""
        states = [state] if isinstance(state, str) else state
        found = self.list()
        if names is not None:
            by_name = {p.name: p for p in found}
            missing = [n for n in names if n not in by_name]
            if missing:
                from .errors import PhoneNotFound

                raise PhoneNotFound(f"No such phone: {', '.join(missing)}", code="not_found")
            found = [by_name[n] for n in names]
        return [
            p
            for p in found
            if (states is None or p.state in states) and (mode is None or p.info.get("mode") == mode) and (name is None or fnmatch.fnmatchcase(p.name, name))
        ]

    def running(self):
        """The phones that are running now."""
        return self.phones(state="running")

    def phone(self, name):
        """The phone called `name` (raises PhoneNotFound)."""
        return Phone(self, name, self._call("profile", name=name, timeout=60))

    __getitem__ = phone

    def get(self, name, default=None):
        """The phone called `name`, or `default` if there is none."""
        from .errors import PhoneNotFound

        try:
            return self.phone(name)
        except PhoneNotFound:
            return default

    def exists(self, name):
        return self.get(name) is not None

    def __contains__(self, name):
        return self.exists(name)

    def __iter__(self):
        return iter(self.list())

    def __len__(self):
        return len(self.list())

    def status(self):
        """Phones, the start queue, the account's limits and the VM's memory."""
        return self._call("status", timeout=60)

    def create(self, mode="single", name=None, width=None, height=None, dpi=None, memory_mb=512, cpus=4, props=None, device=None):
        """Create a phone (a profile) and return it as a Phone. It is NOT started: call
        phone.start(), or use `with emu.create(...) as phone:`. The same as the New
        instance wizard; the same checks apply.

        mode       "single" | "mid" | "full" (wizard: Mode). Must be in your plan
                   (emu.limits["modes"]), else ModeNotAllowed.
        name       1-40 letters, digits, ".", "_" or "-", starting with a letter or digit
                   (wizard: Name). None: "py-" and 6 random hex digits. A name that
                   exists: PhoneExists.
        device     a device profile (wizard: Device): emulite.profiles.GENERIC, S21, A52,
                   REDMI_NOTE_11, SMALL, TABLET, or its name ("s21", "tablet" ...).
                   None: the Generic phone. It sets width, height, dpi and props.
        width, height, dpi
                   screen in pixels and density; given here they win over the device.
                   Allowed: width 240-2160, height 320-3840, dpi 120-640.
        memory_mb  RAM limit in MB, 256-8192 (wizard: Memory limit; default 512). What
                   does not fit goes to swap. One app needs about 490 MB uncapped.
        cpus       CPU cores for Android, 1-16 (wizard: CPU cores; default 4; the
                   wizard offers 2, 4, 6, 8). Apps always run on one of them.
        props      extra display properties, e.g. {"ro.product.model": "Pixel6"}; added
                   to the device's. Only emulite.profiles.ALLOWED_PROPS; values letters,
                   digits, ".", "_", "-" (no spaces). Never fingerprint, serial or IMEI.

        Graphics is always software rendering (no option: GPU pass-through is not
        available under WSL2). A proxy is set later in the app's Network tab (no option
        here). Only the Generic phone with 512 MB and 4 cores, no props, can start from
        the warm pool. Out of range or a refused value: EmuliteError.

        >>> phone = emu.create(device="s21", name="shop-1", memory_mb=1024, cpus=2)
        >>> phone.start(wait_ready=True)
        """
        args = create_args(mode, name, width, height, dpi, memory_mb, cpus, props, device)
        self._call("create", timeout=120, **args)
        return self.phone(args["name"])

    def get_or_create(self, name, mode="single", **kwargs):
        """The phone called `name`; created first if it does not exist, with `mode` and
        any create() keyword (device, memory_mb, cpus, width, height, dpi, props).
        Safe to run again: an existing phone is returned as it is, even if its settings
        differ from these (they are not changed). Not started.

        >>> phone = emu.get_or_create("shop-1", device="s21")
        """
        return self.get(name) or self.create(mode=mode, name=name, **kwargs)

    def create_many(self, count, prefix="py", mode="single", start_at=1, **kwargs):
        """Create `count` phones named <prefix>-<n> for n = start_at ... (default
        "py-1", "py-2" ...; no zero padding: the wizard's "How many" makes name-01 ...).
        Each goes through get_or_create(): names that exist are reused as they are, not
        created again. Takes the create() keywords (device, memory_mb, cpus ...).
        Returns the phones in order; none is started (see start_all()). Created one at a
        time; a failure (PhoneExists cannot happen, but ModeNotAllowed or a bad value
        can) raises, and the phones made before it stay.

        >>> phones = emu.create_many(10, prefix="small", device="small", memory_mb=384)
        >>> emu.start_all(phones).summary()
        """
        out = []
        for i in range(start_at, start_at + count):
            out.append(self.get_or_create(f"{prefix}-{i}", mode=mode, **kwargs))
        return out

    @property
    def limits(self):
        """The plan's limits in force: maxInstances (running at once), maxDevices, modes."""
        return self._call("status", timeout=60)["account"]["limits"]

    @property
    def memory(self):
        """The Android VM's memory now: {"memTotalMb", "memAvailableMb", "cpus", ...}."""
        return self._call("status", timeout=60)["vm"]

    # -- many phones at once -----------------------------------------------------------
    def _resolve(self, phones):
        if phones is None:
            return self.list()
        if isinstance(phones, (str, Phone)):
            phones = [phones]
        return [p if isinstance(p, Phone) else self.phone(p) for p in phones]

    def run(self, phones, task, parallel=3, retries=0, on_done=None, action=None):
        """Run `task(phone)` on every phone, `parallel` at a time; a failure on one
        phone does not stop the others. Returns a BulkResult (.ok, .failed, .summary()).
        phones: Phone objects, names, or None for all phones."""
        return bulk.run(self._resolve(phones), task, parallel=parallel, retries=retries, on_done=on_done, action=action)

    def start_all(self, phones=None, parallel=3, wait_ready=True, wait_queued=600, on_done=None):
        """Start phones, `parallel` at a time, and return a BulkResult (.ok, .failed,
        .summary()); one failure never stops the others.

        phones       Phone objects or names; None: every phone that is stopped,
                     sleeping or in deep sleep.
        parallel     how many start at once (3: an Android boot keeps about two CPU
                     cores busy; more makes each slower, not the batch faster).
        wait_ready   True: each is reported only once Android has booted.
        wait_queued  seconds to wait for a start Emulite queued for memory (default
                     600); after that the phone is reported failed with Queued.
        on_done      on_done(name, value, error), called as each one finishes.

        The plan's limit of phones running at once applies: starts beyond it are
        reported failed with LimitReached (not retried).

        >>> print(emu.start_all(emu.phones(name="shop-*")).summary())
        """

        def go(p):
            r = p.start(wait_queued=wait_queued)
            if wait_ready:
                p.wait_ready()
            return r

        return self.run(phones if phones is not None else self.phones(state=["stopped", "sleeping", "deep_sleep"]), go, parallel=parallel, on_done=on_done, action="start")

    def stop_all(self, phones=None, parallel=4, on_done=None):
        """Shut phones down for real (default: every phone that is not stopped)."""
        return self.run(phones if phones is not None else self.phones(state=["running", "sleeping", "deep_sleep"]), Phone.stop, parallel=parallel, on_done=on_done, action="stop")

    def sleep_all(self, phones=None, parallel=4, deep=False, on_done=None):
        """Freeze running phones (deep=True: and move their memory to swap)."""
        return self.run(phones if phones is not None else self.running(), Phone.deep_sleep if deep else Phone.sleep, parallel=parallel, on_done=on_done, action="deep sleep" if deep else "sleep")

    def install_all(self, apk, phones=None, parallel=2, on_done=None):
        """Install one package into every running phone (default: all running ones).
        Phones that are not running are reported as failed with PhoneNotRunning."""
        return self.run(phones if phones is not None else self.running(), lambda p: p.install(apk), parallel=parallel, on_done=on_done, action="install")

    def shell_all(self, command, phones=None, parallel=6, on_done=None):
        """Run one shell command on every running phone; .ok maps name -> output."""
        return self.run(phones if phones is not None else self.running(), lambda p: p.shell(command), parallel=parallel, on_done=on_done, action="shell")


class Phone:
    """One phone. Use as a context manager to start it on entry and stop it on exit:

    >>> with emu.create() as phone:
    ...     phone.install("app.apk")
    """

    def __init__(self, emu, name, info=None):
        self._emu = emu
        self.name = name
        self.info = info or {}
        self._size = None

    def __repr__(self):
        return f"<Phone {self.name} {self.info.get('mode', '?')} {self.state}>"

    def __eq__(self, other):
        return isinstance(other, Phone) and other.name == self.name

    def __hash__(self):
        return hash(self.name)

    # -- what it is --------------------------------------------------------------------
    @property
    def state(self):
        """running, sleeping, deep_sleep or stopped (as of the last status())."""
        s = self.info.get("state")
        if s == "running":
            return "running"
        if s == "paused":
            return "deep_sleep" if self.info.get("deep") else "sleeping"
        return "stopped"

    @property
    def is_running(self):
        return self.state == "running"

    @property
    def mode(self):
        """single, mid or full."""
        return self.info.get("mode")

    @property
    def port(self):
        """The phone's adb port on 127.0.0.1."""
        return self.info.get("port")

    @property
    def serial(self):
        """The adb serial ("127.0.0.1:<port>"), for tools of your own such as scrcpy."""
        return f"127.0.0.1:{self.port}" if self.port else None

    def status(self):
        """Fresh details from Emulite (mode, adb port, state ...); also updates .state."""
        self.info = self._emu._call("profile", name=self.name, timeout=60)
        return dict(self.info, state=self.state)

    refresh = status

    # -- lifecycle -------------------------------------------------------------------
    def start(self, wait_queued=0, wait_ready=False):
        """Start (or wake) the phone; the same as Start in the app. Returns Emulite's
        report, e.g. "pool 170 170" (taken from the warm pool) or "absent ..." (a boot).

        wait_queued  if memory is short Emulite queues the start (the app shows it as
                     queued) and Queued is raised at once; give seconds to wait for it
                     to run instead (then Queued only after that time).
        wait_ready   True: return only once Android has finished booting (see
                     wait_ready()); False: return once the phone is running, which can
                     be before Android answers (the app shows Preparing meanwhile).

        Raises LimitReached when the plan's limit of phones running at once is reached,
        PhoneNotFound for an unknown name.

        >>> phone.start(wait_ready=True)          # "Start it right away" in the wizard
        """
        r = self._emu._call("start", name=self.name)
        if r == "queued":
            deadline = time.time() + wait_queued
            while time.time() < deadline:
                time.sleep(2)
                if self.status()["state"] == "running":
                    r = "started from the queue"
                    break
            else:
                raise Queued(f"{self.name}: not enough memory now; the start is queued and runs by itself when there is room.", code="queued")
        self.status()
        if wait_ready:
            self.wait_ready()
        return r

    wake = start

    def wait_ready(self, timeout=120):
        """Wait until Android has finished booting and answers adb. Returns the phone.
        Raises PhoneNotRunning if it is not running, EmuliteError after `timeout` s."""
        deadline = time.time() + timeout
        last = None
        while True:
            try:
                if self.shell("getprop sys.boot_completed").strip() == "1":
                    return self
            except PhoneNotRunning:
                if self.status()["state"] != "running":
                    raise
            except EmuliteError as e:
                last = e
            if time.time() >= deadline:
                raise EmuliteError(f"{self.name}: Android not ready after {timeout} s ({last or 'still booting'})", code="not_ready")
            time.sleep(1)

    def stop(self):
        """Shut the phone down for real (frees its memory; the next start is a boot)."""
        r = self._emu._call("poweroff", name=self.name)
        self.status()
        return r

    def restart(self, wait_ready=True):
        """Stop, then start again (a fresh boot)."""
        self.stop()
        return self.start(wait_ready=wait_ready)

    def sleep(self):
        """Freeze it and keep its memory: wakes in about a second."""
        r = self._emu._call("sleep", name=self.name)
        self.status()
        return r

    def deep_sleep(self):
        """Freeze it and move its memory to swap (about 80 MB stays in RAM)."""
        r = self._emu._call("deepsleep", name=self.name)
        self.status()
        return r

    def unqueue(self):
        """Take a start that waits for memory out of Emulite's queue."""
        return self._emu._call("unqueue", name=self.name)

    def reset(self):
        """Wipe this phone's data (apps, logins, files) and keep the phone. Cannot be undone."""
        r = self._emu._call("reset", name=self.name)
        self.status()
        return r

    def delete(self):
        """Delete the phone and its data. Cannot be undone."""
        return self._emu._call("delete", name=self.name)

    # -- adb and shell -----------------------------------------------------------------
    def adb(self, command):
        """Run an adb command on this phone and return its output, e.g.
        phone.adb("shell getprop ro.build.version.release"). Raises EmuliteError when adb
        reports a failure (the output is in the message)."""
        args = shlex.split(command, posix=True) if isinstance(command, str) else [str(a) for a in command]
        r = self._emu._call("adb", name=self.name, args=args)
        if r["exitCode"] != 0:
            raise EmuliteError(r["output"] or "adb failed", code="adb_failed")
        return r["output"]

    def shell(self, command):
        """Run a shell command inside the phone and return its output."""
        return self.adb(["shell", command])

    def getprop(self, name):
        """One Android system property, e.g. phone.getprop("ro.build.version.release")."""
        return self.shell("getprop " + shlex.quote(name)).strip()

    # -- touch and keys ----------------------------------------------------------------
    def screen_size(self):
        """(width, height) of the screen in pixels."""
        if self._size is None:
            out = self.shell("wm size")
            # "Physical size: 720x1280" (and maybe "Override size: ...", which wins)
            sizes = [line.split(":")[1].strip() for line in out.splitlines() if "size:" in line]
            w, h = sizes[-1].split("x")
            self._size = (int(w), int(h))
        return self._size

    def tap(self, x, y):
        """Tap the screen at (x, y) pixels."""
        self.shell(f"input tap {int(x)} {int(y)}")
        return self

    def double_tap(self, x, y):
        self.shell(f"input tap {int(x)} {int(y)}; input tap {int(x)} {int(y)}")
        return self

    def long_press(self, x, y, ms=800):
        """Press and hold at (x, y) for `ms` milliseconds."""
        self.shell(f"input swipe {int(x)} {int(y)} {int(x)} {int(y)} {int(ms)}")
        return self

    def swipe(self, x1, y1, x2, y2, ms=300):
        """Swipe from (x1, y1) to (x2, y2) in `ms` milliseconds."""
        self.shell(f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {int(ms)}")
        return self

    def scroll(self, direction="down", amount=0.5, ms=350):
        """Scroll the content: "down" shows what is below (the finger moves up), "up",
        "left" or "right". `amount`: part of the screen to move (0-1)."""
        w, h = self.screen_size()
        cx, cy = w // 2, h // 2
        dy, dx = int(h * amount / 2), int(w * amount / 2)
        moves = {"down": (cx, cy + dy, cx, cy - dy), "up": (cx, cy - dy, cx, cy + dy), "right": (cx + dx, cy, cx - dx, cy), "left": (cx - dx, cy, cx + dx, cy)}
        if direction not in moves:
            raise ValueError("direction must be down, up, left or right")
        return self.swipe(*moves[direction], ms=ms)

    def type(self, text, enter=False):
        """Type text into the focused field (ASCII). enter=True presses Enter after."""
        self.shell("input text " + input_text_arg(text))
        if enter:
            self.key("enter")
        return self

    def key(self, key):
        """Press a key: "home", "back", "enter", "recents", "delete", "power" ...
        (see emulite.KEYS), a KEYCODE_* name or a key code."""
        self.shell("input keyevent " + keycode(key))
        return self

    def home(self):
        return self.key("home")

    def back(self):
        return self.key("back")

    def recents(self):
        return self.key("recents")

    def enter(self):
        return self.key("enter")

    # -- apps --------------------------------------------------------------------------
    def install(self, path):
        """Install .apk, .xapk, .apks or .apkm. Raises AbiNotSupported for 32-bit-only apps."""
        path = os.path.abspath(path)
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        if not path.lower().endswith((".apk", ".xapk", ".apks", ".apkm")):
            raise ValueError("Emulite installs .apk, .xapk, .apks and .apkm files")
        return self._emu._call("install", name=self.name, path=path)

    def packages(self, third_party=True):
        """Installed package names; third_party=False includes the system's own."""
        out = self.shell("pm list packages" + (" -3" if third_party else ""))
        return sorted(line[8:].strip() for line in out.splitlines() if line.startswith("package:"))

    def is_installed(self, package):
        return package in self.packages(third_party=False)

    def launch(self, package, activity=None):
        """Open an app: its launcher screen, or `activity` (".MainActivity" or full name)."""
        _check_package(package)
        if activity:
            component = activity if "/" in activity else f"{package}/{activity}"
            out = self.shell("am start -n " + shlex.quote(component))
        else:
            # The app's launcher screen, as Android resolves it ("pkg/.Main" on the last line).
            found = self.shell(f"cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER {package}").strip().splitlines()
            component = found[-1].strip() if found else ""
            if "/" not in component:
                # No launcher entry (e.g. Settings in some builds): Android's main entry of the package.
                found = self.shell(f"cmd package resolve-activity --brief -a android.intent.action.MAIN {package}").strip().splitlines()
                component = found[-1].strip() if found else ""
            if "/" not in component:
                raise EmuliteError(f"{package}: no app with a screen to open by that name is installed", code="not_found")
            out = self.shell("am start -n " + shlex.quote(component))
        if "Error" in out:
            raise EmuliteError(out.strip(), code="launch_failed")
        return self

    def stop_app(self, package):
        """Force-stop an app (its data stays)."""
        _check_package(package)
        self.shell("am force-stop " + package)
        return self

    def clear_app_data(self, package):
        """Wipe one app's data: it starts as if just installed (logins are lost)."""
        _check_package(package)
        return self.shell("pm clear " + package).strip()

    def uninstall(self, package):
        _check_package(package)
        return self.adb(["uninstall", package]).strip()

    def current_app(self):
        """The package of the app on screen now (or None)."""
        out = self.shell("dumpsys window 2>/dev/null | grep -m1 mCurrentFocus")
        # mCurrentFocus=Window{43279b9 u0 com.app/com.app.Main}
        for part in out.replace("}", " ").split():
            if "/" in part:
                return part.split("/")[0]
        return None

    def open_url(self, url):
        """Open a web address (or any link an app handles) in the phone. Raises
        EmuliteError when no app on the phone opens it (SINGLE and MID have no browser:
        install one first)."""
        out = self.shell("am start -a android.intent.action.VIEW -d " + shlex.quote(url))
        if "unable to resolve" in out or out.lstrip().startswith("Error"):
            raise EmuliteError(f"{self.name}: no app on this phone opens {url} (install a browser or the app first)", code="no_handler")
        return self

    # -- what is on screen -------------------------------------------------------------
    def ui(self):
        """The elements on the screen now (a UiTree: find(), find_all(), texts())."""
        out = self.shell("uiautomator dump /sdcard/emulite-ui.xml >/dev/null 2>&1; cat /sdcard/emulite-ui.xml; rm -f /sdcard/emulite-ui.xml")
        return UiTree(out)

    def find(self, text=None, id=None, desc=None, cls=None, contains=False):
        """The first element on screen that matches (see UiTree.find), or None."""
        return self.ui().find(text=text, id=id, desc=desc, cls=cls, contains=contains)

    def wait_for(self, text=None, id=None, desc=None, cls=None, contains=False, timeout=20, gone=False):
        """Wait until an element matching these appears (gone=True: disappears).
        Returns the element (or True for gone); raises EmuliteError after `timeout` s."""
        deadline = time.time() + timeout
        while True:
            node = self.find(text=text, id=id, desc=desc, cls=cls, contains=contains)
            if gone and node is None:
                return True
            if not gone and node is not None:
                return node
            if time.time() >= deadline:
                what = ", ".join(f"{k}={v!r}" for k, v in (("text", text), ("id", id), ("desc", desc), ("cls", cls)) if v is not None)
                raise EmuliteError(f"{self.name}: {what} {'still on screen' if gone else 'not on screen'} after {timeout} s", code="timeout")
            time.sleep(0.7)

    def scroll_to(self, text=None, id=None, desc=None, cls=None, contains=False, direction="down", max_scrolls=10):
        """Scroll until an element matching these is on screen; returns it. Stops early
        when the screen no longer changes (the end of the list)."""
        last = None
        for _ in range(max_scrolls + 1):
            tree = self.ui()
            node = tree.find(text=text, id=id, desc=desc, cls=cls, contains=contains)
            if node is not None:
                return node
            seen = tree.texts()
            if seen == last:
                break
            last = seen
            self.scroll(direction)
            time.sleep(0.4)
        what = ", ".join(f"{k}={v!r}" for k, v in (("text", text), ("id", id), ("desc", desc), ("cls", cls)) if v is not None)
        raise EmuliteError(f"{self.name}: {what} not found after scrolling {direction}", code="not_found")

    def tap_on(self, text=None, id=None, desc=None, cls=None, contains=False, timeout=10, scroll=False):
        """Wait for an element (see wait_for), tap its middle, and return it. With
        scroll=True it is first scrolled into view (see scroll_to)."""
        if scroll:
            node = self.scroll_to(text=text, id=id, desc=desc, cls=cls, contains=contains)
            self.tap(*node.center)
            return node
        node = self.wait_for(text=text, id=id, desc=desc, cls=cls, contains=contains, timeout=timeout)
        self.tap(*node.center)
        return node

    def screenshot(self, path):
        """Save the screen as a PNG file. Returns the path."""
        with open(path, "wb") as f:
            f.write(self.screenshot_bytes())
        return path

    def screenshot_bytes(self):
        """The screen as PNG bytes."""
        return base64.b64decode(self._emu._call("screenshot", name=self.name, timeout=60)["png"])

    # -- files and logs ----------------------------------------------------------------
    def push(self, local_path, remote_path="/sdcard/Download/"):
        """Copy a file from this PC into the phone (default: its Download folder)."""
        local_path = os.path.abspath(local_path)
        if not os.path.exists(local_path):
            raise FileNotFoundError(local_path)
        return self.adb(["push", local_path, remote_path]).strip()

    def pull(self, remote_path, local_path="."):
        """Copy a file from the phone to this PC. Returns the local path."""
        local_path = os.path.abspath(local_path)
        self.adb(["pull", remote_path, local_path])
        return os.path.join(local_path, os.path.basename(remote_path)) if os.path.isdir(local_path) else local_path

    def logcat(self, lines=200, grep=None):
        """The last `lines` lines of the phone's log; grep: keep only lines containing it."""
        out = self.adb(["logcat", "-d", "-t", str(int(lines))])
        rows = out.splitlines()
        if grep:
            rows = [r for r in rows if grep.lower() in r.lower()]
        return "\n".join(rows)

    def clear_logcat(self):
        self.adb(["logcat", "-c"])
        return self

    # -- with ... as phone ----------------------------------------------------------
    def __enter__(self):
        if self.status()["state"] != "running":
            self.start()
        return self

    def __exit__(self, *exc):
        try:
            self.stop()
        except EmuliteError:
            if exc[0] is None:
                raise
        return False


def _check_package(package):
    ok = package and all(c.isalnum() or c in "._" for c in package) and "." in package
    if not ok:
        raise ValueError(f"not a package name: {package!r} (e.g. com.example.app)")
