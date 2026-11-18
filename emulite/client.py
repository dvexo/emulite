"""Emulite and Phone: control your own Emulite phones on this PC from Python.

Talks only to the Emulite app running on this PC, through its local automation endpoint
(127.0.0.1, with a token that Emulite writes to %LOCALAPPDATA%\\EmuManager\\automation.json
at each start). Every action goes through the same code as Emulite's window, so the same
plan limits apply. Standard library only.
"""

import base64
import json
import os
import secrets
import shlex
import socket
import time
import urllib.error
import urllib.request

from .errors import EmuliteError, EmuliteNotRunning, Queued, from_answer

MODES = ("single", "mid", "full")


def _info_file():
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise EmuliteNotRunning("Emulite runs on Windows; LOCALAPPDATA is not set.")
    return os.path.join(base, "EmuManager", "automation.json")


class Emulite:
    """A connection to the Emulite app on this PC.

    >>> emu = Emulite()
    >>> [p.name for p in emu.list()]
    """

    def __init__(self, timeout=600.0):
        path = _info_file()
        try:
            with open(path, encoding="utf-8") as f:
                info = json.load(f)
        except FileNotFoundError:
            raise EmuliteNotRunning("Emulite is not running (no automation.json). Open Emulite, then try again.") from None
        except (OSError, ValueError) as e:
            raise EmuliteNotRunning(f"Cannot read {path}: {e}") from None
        self._port = int(info["port"])
        self._token = str(info["token"])
        self.timeout = timeout
        try:
            self.info = self._call("ping", timeout=10)
        except EmuliteNotRunning:
            raise
        self.version = self.info.get("version")

    # -- transport -----------------------------------------------------------------
    def _call(self, command, timeout=None, **args):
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

    def phone(self, name):
        """The phone called `name` (raises PhoneNotFound)."""
        return Phone(self, name, self._call("profile", name=name, timeout=60))

    def status(self):
        """Phones, the start queue, the account's limits and the VM's memory."""
        return self._call("status", timeout=60)

    def create(self, mode="single", name=None, width=720, height=1280, dpi=320, memory_mb=512, cpus=4, props=None):
        """Create a phone and return it (not started). `mode`: single, mid or full.
        `props`: display properties only, e.g. {"ro.product.model": "Pixel6"}."""
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        name = name or f"py-{secrets.token_hex(3)}"
        self._call("create", name=name, mode=mode, width=width, height=height, dpi=dpi, memoryMb=memory_mb, cpus=cpus, props=sorted((props or {}).items()), timeout=120)
        return self.phone(name)

    @property
    def limits(self):
        """The plan's limits in force: maxInstances (running at once), maxDevices, modes."""
        return self._call("status", timeout=60)["account"]["limits"]


class Phone:
    """One phone. Use as a context manager to start it on entry and stop it on exit:

    >>> with emu.create() as phone:
    ...     phone.install("app.apk")
    """

    def __init__(self, emu, name, info=None):
        self._emu = emu
        self.name = name
        self.info = info or {}

    def __repr__(self):
        return f"<Phone {self.name} {self.info.get('mode', '?')} {self.state}>"

    @property
    def state(self):
        """running, sleeping, deep_sleep or stopped (as of the last status())."""
        s = self.info.get("state")
        if s == "running":
            return "running"
        if s == "paused":
            return "deep_sleep" if self.info.get("deep") else "sleeping"
        return "stopped"

    def status(self):
        """Fresh details from Emulite (mode, adb port, state ...); also updates .state."""
        self.info = self._emu._call("profile", name=self.name, timeout=60)
        return dict(self.info, state=self.state)

    # -- lifecycle -------------------------------------------------------------------
    def start(self, wait_queued=0):
        """Start (or wake) the phone. Returns Emulite's report, e.g. "pool 170 170".
        If memory is short Emulite queues the start: then Queued is raised, unless
        `wait_queued` seconds are given to wait for it to run."""
        r = self._emu._call("start", name=self.name)
        if r == "queued":
            deadline = time.time() + wait_queued
            while time.time() < deadline:
                time.sleep(2)
                if self.status()["state"] == "running":
                    return "started from the queue"
            raise Queued(f"{self.name}: not enough memory now; the start is queued and runs by itself when there is room.", code="queued")
        self.status()
        return r

    wake = start

    def stop(self):
        """Shut the phone down for real (frees its memory; the next start is a boot)."""
        r = self._emu._call("poweroff", name=self.name)
        self.status()
        return r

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

    def delete(self):
        """Delete the phone and its data."""
        return self._emu._call("delete", name=self.name)

    # -- apps and adb -----------------------------------------------------------------
    def install(self, path):
        """Install .apk, .xapk, .apks or .apkm. Raises AbiNotSupported for 32-bit-only apps."""
        path = os.path.abspath(path)
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        if not path.lower().endswith((".apk", ".xapk", ".apks", ".apkm")):
            raise ValueError("Emulite installs .apk, .xapk, .apks and .apkm files")
        return self._emu._call("install", name=self.name, path=path)

    def adb(self, command):
        """Run an adb command on this phone and return its output, e.g.
        phone.adb("shell getprop ro.build.version.release"). Raises EmuliteError when adb
        reports a failure (the output is in the message)."""
        args = shlex.split(command, posix=True) if isinstance(command, str) else list(command)
        r = self._emu._call("adb", name=self.name, args=args)
        if r["exitCode"] != 0:
            raise EmuliteError(r["output"] or "adb failed", code="adb_failed")
        return r["output"]

    def shell(self, command):
        """Run a shell command inside the phone and return its output."""
        return self.adb(["shell", command])

    def screenshot(self, path):
        """Save the screen as a PNG file. Returns the path."""
        png = base64.b64decode(self._emu._call("screenshot", name=self.name, timeout=60)["png"])
        with open(path, "wb") as f:
            f.write(png)
        return path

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
