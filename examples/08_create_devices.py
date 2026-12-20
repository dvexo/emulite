"""Creating devices: every option of the New instance wizard, in code.

    python examples/08_create_devices.py

Makes phones named ex8-*, shows them, starts one, and deletes them all at the end.
Needs Single mode in your plan (every plan has it) and room to run 1 phone.
"""
from emulite import Emulite, EmuliteError, LimitReached, ModeNotAllowed, PhoneExists, Queued, profiles

emu = Emulite()
print(f"Emulite {emu.version}: modes {emu.limits['modes']}, {emu.limits['maxInstances']} running at once")
made = []


def show(phone):
    i = phone.info  # what Emulite stored for it
    print(f"  {phone.name}: {i['mode']} {i['width']}x{i['height']} {i['dpi']} dpi, {i['memory']}, {i['cpus']} cores, port {phone.port}, props {i['extra'] or '-'}")


try:
    # 1. A Generic phone with every default: 720x1280, 320 dpi, 512 MB, 4 cores, Single.
    #    The only kind that can start from the warm pool (about 2 s).
    generic = emu.create(name="ex8-generic")
    made.append(generic)

    # 2. A Galaxy S21 class phone with 1 GB and 2 cores.
    s21 = emu.create(name="ex8-s21", device=profiles.S21, memory_mb=1024, cpus=2)
    made.append(s21)

    # 3. A tablet, by the profile's name.
    tablet = emu.create(name="ex8-tablet", device="tablet")
    made.append(tablet)

    # 4. A profile with one value changed: an S21 screen at 400 dpi, another model code.
    custom = emu.create(name="ex8-custom", device="s21", dpi=400, props={"ro.product.model": "SM-G991U"})
    made.append(custom)

    print("created:")
    for p in made:
        show(p)

    # 5. Safe to run again: get_or_create returns the phone if it exists already.
    again = emu.get_or_create("ex8-s21", device="s21", memory_mb=1024, cpus=2)
    print("get_or_create found the same phone:", again == s21)

    # 6. Errors, with the library's own exception classes.
    try:
        emu.create(name="ex8-s21")
    except PhoneExists as e:
        print("PhoneExists:", e)
    try:
        emu.create(mode="pro")
    except ValueError as e:
        print("ValueError:", e)
    try:
        emu.create(name="ex8-big", memory_mb=16384)
    except EmuliteError as e:
        print(f"EmuliteError ({e.code}):", e)
    try:
        emu.create(name="ex8 has spaces")
    except EmuliteError as e:
        print(f"EmuliteError ({e.code}):", e)
    if "full" not in emu.limits["modes"]:
        try:
            emu.create(mode="full", name="ex8-full")
        except ModeNotAllowed as e:
            print("ModeNotAllowed:", e)

    # 7. "Start it right away": create, then start and wait until Android answers.
    #    `with` starts the phone on entry and stops it (not deletes it) on exit.
    try:
        with generic:
            generic.wait_ready()
            print("running:", generic, "| Android", generic.getprop("ro.build.version.release"), "| model", generic.getprop("ro.product.model"))
        with s21:
            s21.wait_ready()
            print("running:", s21, "| brand", s21.getprop("ro.product.brand"), "| model", s21.getprop("ro.product.model"), "|", s21.shell("wm size").strip())
    except LimitReached as e:
        print("LimitReached (stop a phone first):", e)
    except Queued as e:
        print("Queued (not enough memory now):", e)
finally:
    for p in made:
        p.delete()
    print("deleted", ", ".join(p.name for p in made))
