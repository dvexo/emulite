"""Create a phone, install an app, ask it things over adb, then remove the phone.

    python examples/01_create_install_adb.py path\\to\\app.apk   (.apk .xapk .apks .apkm)
"""
import sys
import time

from emulite import AbiNotSupported, Emulite

app = sys.argv[1] if len(sys.argv) > 1 else None
emu = Emulite()
print(f"Emulite {emu.version}; plan allows {emu.limits['maxInstances']} phones at once, modes {emu.limits['modes']}")

phone = emu.create(mode="single")
try:
    with phone:  # starts it here, stops it at the end of the block
        print("started:", phone)
        print("Android", phone.shell("getprop ro.build.version.release"), "| ABIs", phone.shell("getprop ro.product.cpu.abilist"))
        if app:
            try:
                t = time.time()
                r = phone.install(app)
                print(f"installed {r['Package']} in {time.time() - t:.1f} s ({r['ApksInstalled']} APKs)")
                print("third-party apps:", phone.shell("pm list packages -3").replace("package:", "").split())
            except AbiNotSupported as e:
                print("refused:", e)
        print("adb devices sees:", phone.adb("get-state"))
finally:
    phone.delete()
    print("deleted", phone.name)
