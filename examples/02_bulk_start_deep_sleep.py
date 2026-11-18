"""Start 5 phones, then put them all in deep sleep, then wake one. Needs a plan that
allows 5 phones at once. Removes the phones at the end.

    python examples/02_bulk_start_deep_sleep.py
"""
import time

from emulite import Emulite, LimitReached

emu = Emulite()
phones = [emu.create(mode="single", name=f"py-bulk-{i}") for i in range(1, 6)]
try:
    for p in phones:
        t = time.time()
        try:
            how = p.start()
        except LimitReached as e:
            print(f"{p.name}: not started, {e}")
            continue
        print(f"{p.name}: {how.split()[0]} start, usable after {time.time() - t:.1f} s")

    mem = lambda: {x["name"]: x for x in emu.status()["profiles"]}
    for p in phones:
        if p.status()["state"] == "running":
            print(f"{p.name}: deep sleep -> {p.deep_sleep()}")
    print("states:", {p.name: p.status()["state"] for p in phones})

    t = time.time()
    print(f"wake {phones[0].name}: {phones[0].wake()} ({time.time() - t:.1f} s)")
finally:
    for p in phones:
        p.delete()
    print("deleted", [p.name for p in phones])
