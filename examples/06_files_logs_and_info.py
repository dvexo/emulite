"""Files, logs and facts: copy a file in and back out, read the log, list the apps, ask
every running phone the same question. Uses a throwaway SINGLE phone.

    python examples/06_files_logs_and_info.py
"""
import os
import tempfile

from emulite import Emulite

emu = Emulite()
print(emu, "| VM memory:", emu.memory["memAvailableMb"], "MB free")

with emu.create(mode="single", name="py-files-demo") as phone:  # stopped at the end
    phone.wait_ready()
    print("Android", phone.getprop("ro.build.version.release"), "| adb serial", phone.serial)

    # A file from this PC into the phone's Download folder, and back again.
    src = os.path.join(tempfile.gettempdir(), "emulite-hello.txt")
    with open(src, "w") as f:
        f.write("hello from the PC\n")
    print(phone.push(src))
    print("in the phone:", phone.shell("cat /sdcard/Download/emulite-hello.txt").strip())
    back = phone.pull("/sdcard/Download/emulite-hello.txt", tempfile.gettempdir())
    print("pulled to", back)

    print("apps you installed:", phone.packages() or "none")
    print("last 5 log lines with 'adbd':")
    print(phone.logcat(lines=300, grep="adbd").splitlines()[-5:])

# The same command on every running phone, 6 at a time: .ok maps name -> output.
answers = emu.shell_all("getprop ro.build.version.release")
for name, out in sorted(answers.ok.items()):
    print(f"{name}: Android {out.strip()}")
if answers.failed:
    print(answers.summary())

emu["py-files-demo"].delete()
print("deleted py-files-demo")
