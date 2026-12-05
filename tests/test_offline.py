"""Checks that need no Emulite: text quoting, keys, the screen-element reader, bulk runs.

    python -m unittest discover -s tests -p "test_offline.py" -v
"""

import threading
import time
import unittest

from emulite import BulkResult, EmuliteError, LimitReached, UiTree
from emulite.bulk import run
from emulite.client import input_text_arg, keycode
from emulite.ui import parse_bounds

DUMP = """UI hierchary dumped to: /sdcard/ui.xml
<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation="0">
<node index="0" text="" resource-id="" class="android.widget.FrameLayout" package="com.app" content-desc="" clickable="false" bounds="[0,0][720,1280]">
<node index="0" text="Sign in" resource-id="com.app:id/login" class="android.widget.Button" package="com.app" content-desc="" clickable="true" enabled="true" bounds="[100,200][300,260]" />
<node index="1" text="" resource-id="com.app:id/menu" class="android.widget.ImageButton" package="com.app" content-desc="More options" clickable="true" bounds="[640,0][720,80]" />
<node index="2" text="Welcome back, Sam" resource-id="" class="android.widget.TextView" package="com.app" content-desc="" bounds="[0,300][720,360]" />
</node></hierarchy>"""


class Phoneish:
    def __init__(self, name):
        self.name = name


class Offline(unittest.TestCase):
    def test_text_is_one_quoted_argument(self):
        self.assertEqual(input_text_arg("hello world"), "hello%sworld")
        self.assertEqual(input_text_arg("it's; rm -rf /"), "'it'\"'\"'s;%srm%s-rf%s/'")
        with self.assertRaises(ValueError):
            input_text_arg("নমস্কার")
        with self.assertRaises(ValueError):
            input_text_arg("two\nlines")

    def test_keys(self):
        self.assertEqual(keycode("home"), "3")
        self.assertEqual(keycode("BACK"), "4")
        self.assertEqual(keycode("KEYCODE_CAMERA"), "KEYCODE_CAMERA")
        self.assertEqual(keycode(66), "66")
        with self.assertRaises(ValueError):
            keycode("rm -rf")

    def test_ui_tree(self):
        tree = UiTree(DUMP)
        self.assertEqual(len(tree), 4)
        self.assertEqual(tree.find(text="sign in").center, (200, 230))
        self.assertEqual(tree.find(id="login").text, "Sign in")
        self.assertEqual(tree.find(id="com.app:id/menu").desc, "More options")
        self.assertEqual(tree.find(desc="more", contains=True).resource_id, "com.app:id/menu")
        self.assertIsNone(tree.find(text="Sign"))
        self.assertEqual(tree.find(text="welcome", contains=True).cls, "android.widget.TextView")
        self.assertEqual(len(tree.find_all(clickable=True)), 2)
        self.assertEqual(tree.texts(), ["Sign in", "More options", "Welcome back, Sam"])
        self.assertEqual(parse_bounds("garbage"), (0, 0, 0, 0))
        with self.assertRaises(ValueError):
            UiTree("ERROR: could not get idle state.")

    def test_bulk_keeps_going_and_limits_parallel(self):
        live = [0]
        most = [0]
        lock = threading.Lock()

        def task(p):
            with lock:
                live[0] += 1
                most[0] = max(most[0], live[0])
            time.sleep(0.05)
            with lock:
                live[0] -= 1
            if p.name == "b":
                raise EmuliteError("boom")
            return p.name.upper()

        r = run([Phoneish(n) for n in "abcdef"], task, parallel=2, action="test")
        self.assertIsInstance(r, BulkResult)
        self.assertEqual(r.ok, {"a": "A", "c": "C", "d": "D", "e": "E", "f": "F"})
        self.assertEqual(list(r.failed), ["b"])
        self.assertFalse(r)
        self.assertLessEqual(most[0], 2)
        self.assertIn("5 of 6 ok", r.summary())
        with self.assertRaises(EmuliteError):
            r.raise_for_failures()

    def test_bulk_retries_only_what_can_change(self):
        tries = {"flaky": 0, "limit": 0}

        def task(p):
            tries[p.name] += 1
            if p.name == "flaky" and tries["flaky"] < 2:
                raise EmuliteError("adb not ready")
            if p.name == "limit":
                raise LimitReached("plan allows 2")
            return "ok"

        r = run([Phoneish("flaky"), Phoneish("limit")], task, retries=2, retry_delay=0)
        self.assertEqual(r.ok, {"flaky": "ok"})
        self.assertEqual((tries["flaky"], tries["limit"]), (2, 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
