"""Checks that need no Emulite: text quoting, keys, the screen-element reader, bulk runs,
device profiles and what create() sends.

    python -m unittest discover -s tests -p "test_offline.py" -v
"""

import threading
import time
import unittest

import inspect

from emulite import BulkResult, Emulite, EmuliteError, LimitReached, UiTree, profiles
from emulite.bulk import run
from emulite.client import create_args, input_text_arg, keycode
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


class FakeEmulite(Emulite):
    """An Emulite that records requests instead of sending them."""

    def __init__(self):
        self.sent = []
        self.existing = {}

    def _call(self, command, timeout=None, **args):
        self.sent.append((command, args))
        if command == "create":
            self.existing[args["name"]] = dict(args, state="absent")
            return "created"
        if command == "profile":
            if args["name"] not in self.existing:
                from emulite import PhoneNotFound

                raise PhoneNotFound("No such profile: " + args["name"], code="not_found")
            return self.existing[args["name"]]
        raise AssertionError(command)


class Creating(unittest.TestCase):
    def test_defaults_are_the_generic_phone(self):
        a = create_args()
        self.assertEqual((a["mode"], a["width"], a["height"], a["dpi"], a["memoryMb"], a["cpus"], a["props"]), ("single", 720, 1280, 320, 512, 4, []))
        self.assertRegex(a["name"], r"^py-[0-9a-f]{6}$")

    def test_profiles_match_the_wizard(self):
        want = {
            "default": (720, 1280, 320, {}),
            "galaxy-s21": (1080, 2400, 420, {"ro.product.brand": "samsung", "ro.product.manufacturer": "samsung", "ro.product.model": "SM-G991B"}),
            "galaxy-a52": (1080, 2400, 420, {"ro.product.brand": "samsung", "ro.product.manufacturer": "samsung", "ro.product.model": "SM-A525F"}),
            "redmi-note11": (1080, 2400, 440, {"ro.product.brand": "Redmi", "ro.product.manufacturer": "Xiaomi", "ro.product.model": "2201117TG"}),
            "small": (540, 960, 240, {}),
            "tablet": (1200, 1920, 240, {}),
        }
        self.assertEqual([d.id for d in profiles.ALL], list(want))
        for d in profiles.ALL:
            self.assertEqual((d.width, d.height, d.dpi, dict(d.props)), want[d.id], d.id)
            for k, v in d.props:
                self.assertIn(k, profiles.ALLOWED_PROPS)
                self.assertNotIn(" ", v)

    def test_device_by_object_or_name(self):
        self.assertEqual(create_args(device=profiles.S21, name="a"), create_args(device="S21", name="a"))
        self.assertEqual(create_args(device="galaxy-s21", name="a"), create_args(device="s21", name="a"))
        self.assertIs(profiles.get("redmi"), profiles.REDMI_NOTE_11)
        with self.assertRaises(ValueError):
            profiles.get("pixel")

    def test_explicit_values_win_and_props_merge(self):
        a = create_args(device="s21", dpi=400, memory_mb=1024, cpus=2, props={"ro.product.model": "SM-G991U", "ro.product.device": "o1q"})
        self.assertEqual((a["width"], a["height"], a["dpi"], a["memoryMb"], a["cpus"]), (1080, 2400, 400, 1024, 2))
        self.assertEqual(dict(a["props"])["ro.product.model"], "SM-G991U")
        self.assertEqual(dict(a["props"])["ro.product.brand"], "samsung")
        self.assertEqual(dict(a["props"])["ro.product.device"], "o1q")

    def test_bad_mode_is_refused_before_sending(self):
        with self.assertRaises(ValueError):
            create_args(mode="pro")

    def test_old_calls_still_work(self):
        # 0.2.0 signature: positional width/height/dpi, props without a device.
        a = create_args("mid", "x", 1080, 1920, 480, 768, 2, {"ro.product.model": "Pixel6"})
        self.assertEqual((a["mode"], a["width"], a["height"], a["dpi"], a["memoryMb"], a["cpus"], a["props"]), ("mid", 1080, 1920, 480, 768, 2, [("ro.product.model", "Pixel6")]))
        params = list(inspect.signature(Emulite.create).parameters)
        self.assertEqual(params[:9], ["self", "mode", "name", "width", "height", "dpi", "memory_mb", "cpus", "props"])

    def test_create_sends_one_request_and_returns_the_phone(self):
        emu = FakeEmulite()
        phone = emu.create(device="tablet", name="tab-1")
        self.assertEqual(phone.name, "tab-1")
        command, args = emu.sent[0]
        self.assertEqual(command, "create")
        self.assertEqual((args["width"], args["height"], args["dpi"]), (1200, 1920, 240))

    def test_create_many_names_and_reuse(self):
        emu = FakeEmulite()
        emu.create(name="shop-2")
        made = emu.create_many(3, prefix="shop", device="small")
        self.assertEqual([p.name for p in made], ["shop-1", "shop-2", "shop-3"])
        creates = [a["name"] for c, a in emu.sent if c == "create"]
        self.assertEqual(creates, ["shop-2", "shop-1", "shop-3"])  # shop-2 reused, not made again
        self.assertEqual([p.name for p in emu.create_many(2, prefix="shop", start_at=4)], ["shop-4", "shop-5"])

    def test_docstrings_explain_create(self):
        for fn in (Emulite.create, Emulite.create_many, Emulite.get_or_create, Emulite.start_all):
            self.assertIn(">>>", fn.__doc__, fn.__name__)
        for word in ("memory_mb", "cpus", "device", "warm pool", "Graphics", "proxy", "PhoneExists"):
            self.assertIn(word, Emulite.create.__doc__)


if __name__ == "__main__":
    unittest.main(verbosity=2)
