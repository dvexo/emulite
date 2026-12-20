"""Tests against the real Emulite on this PC (it must be open). They create phones named
test-py-*, and delete them. Run:  python -m unittest discover -s tests -v

Environment:
  EMULITE_APK    a 64-bit app to install (optional; the install test is skipped without)
  EMULITE_APK32  a 32-bit-only APK (optional; checks the clear refusal)
"""
import json
import os
import socket
import unittest
import urllib.error
import urllib.request

from emulite import (AbiNotSupported, Phone, AuthenticationError, Emulite, EmuliteNotRunning, LimitReached,
                     PhoneNotFound, PhoneNotRunning)
from emulite.client import _info_file


def raw(port, path, token=None, headers=None, host=None):
    """A request the library would never send, to check what the endpoint refuses."""
    h = dict(headers or {})
    if token:
        h["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"http://{host or '127.0.0.1'}:{port}{path}", data=b"{}", method="POST", headers=h)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        with e:
            return e.code, json.loads(e.read() or b"{}")


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.emu = Emulite()
        except EmuliteNotRunning as e:
            raise unittest.SkipTest(str(e))
        with open(_info_file(), encoding="utf-8") as f:
            cls.info = json.load(f)

    def tearDown(self):
        for p in self.emu.list():
            if p.name.startswith("test-py-"):
                p.delete()

    # -- local only, token ---------------------------------------------------------------
    def test_listens_on_loopback_only(self):
        port = self.info["port"]
        others = {a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)} - {"127.0.0.1"}
        self.assertTrue(others, "this PC has no other IPv4 address to try")
        for ip in others:
            with self.assertRaises(OSError, msg=f"port {port} answered on {ip}"):
                socket.create_connection((ip, port), timeout=3).close()

    def test_token_required(self):
        port = self.info["port"]
        self.assertEqual(raw(port, "/v1/status")[0], 401)
        self.assertEqual(raw(port, "/v1/status", token="0" * 64)[0], 401)
        status, body = raw(port, "/v1/ping", token=self.info["token"])
        self.assertEqual((status, body["ok"]["product"]), (200, "Emulite"))

    def test_browser_requests_refused(self):
        port, token = self.info["port"], self.info["token"]
        self.assertEqual(raw(port, "/v1/status", token, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(raw(port, "/v1/status", token, headers={"Host": f"evil.example:{port}"})[0], 403)

    def test_old_token_after_restart_is_read_again(self):
        # A token from before a restart of Emulite: the library reads the new one by itself.
        e = Emulite()
        e._token = "f" * 64
        self.assertIsInstance(e.list(), list)

    def test_a_token_still_refused_is_a_clear_error(self):
        from emulite import client

        e = Emulite()
        e._token = "f" * 64
        real = client._read_info
        client._read_info = lambda: (e._port, "f" * 64)  # the file holds the refused token too
        try:
            with self.assertRaises(AuthenticationError):
                e.list()
        finally:
            client._read_info = real

    # -- phones -----------------------------------------------------------------------------
    def test_lifecycle_and_shell(self):
        p = self.emu.create(mode="single", name="test-py-life")
        self.assertEqual(p.status()["state"], "stopped")
        with self.assertRaises(PhoneNotRunning):
            p.shell("echo hi")
        with p:
            self.assertEqual(p.state, "running")
            self.assertEqual(p.shell("echo hi"), "hi")
            self.assertEqual(p.adb("shell getprop ro.product.cpu.abi"), "x86_64")
            p.sleep()
            self.assertEqual(p.state, "sleeping")
            p.wake()
            p.deep_sleep()
            self.assertEqual(p.state, "deep_sleep")
            p.wake()
            self.assertEqual(p.shell("echo back"), "back")
        self.assertEqual(p.state, "stopped")

    def test_unknown_phone(self):
        with self.assertRaises(PhoneNotFound):
            self.emu.phone("test-py-does-not-exist")
        # A start of an unknown name is refused, not queued for memory.
        with self.assertRaises(PhoneNotFound):
            Phone(self.emu, "test-py-does-not-exist").start()

    def test_adb_cannot_reach_other_devices(self):
        with self.emu.create(name="test-py-adb") as p:
            for bad in ("devices", "connect 10.0.0.1:5555", "-s 127.0.0.1:5600 shell id", "kill-server"):
                with self.assertRaises(Exception, msg=bad):
                    p.adb(bad)

    @unittest.skipUnless(os.environ.get("EMULITE_APK"), "set EMULITE_APK to a 64-bit app")
    def test_install(self):
        with self.emu.create(mode="single", name="test-py-inst") as p:
            r = p.install(os.environ["EMULITE_APK"])
            self.assertIn(r["Package"], p.shell("pm list packages -3"))

    @unittest.skipUnless(os.environ.get("EMULITE_APK32"), "set EMULITE_APK32 to a 32-bit-only APK")
    def test_32bit_refused(self):
        with self.emu.create(mode="single", name="test-py-abi") as p:
            with self.assertRaises(AbiNotSupported) as cm:
                p.install(os.environ["EMULITE_APK32"])
            self.assertIn("32-bit", str(cm.exception))

    # -- the plan's limit -------------------------------------------------------------------
    def test_limit_is_enforced(self):
        lim = self.emu.limits["maxInstances"]
        running = sum(1 for p in self.emu.list() if p.state == "running")
        if lim - running > 3:
            self.skipTest(f"the plan allows {lim} at once and {running} run: log out (signed-out limit 2) to test the limit")
        started = []
        try:
            with self.assertRaises(LimitReached) as cm:
                for i in range(lim - running + 1):
                    p = self.emu.create(name=f"test-py-lim{i}")
                    p.start()
                    started.append(p)
            self.assertIn("plan allows", str(cm.exception))
            self.assertEqual(len(started), lim - running)
        finally:
            for p in started:
                p.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
