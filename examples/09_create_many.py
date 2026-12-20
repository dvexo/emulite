"""Create 10 small phones, start them 3 at a time, then delete them.

    python examples/09_create_many.py [count]

The plan's limit of phones running at once applies: starts beyond it are reported as
LimitReached in the summary (the others still start). Unused profiles cost about 10 MB
of disk each; a running phone uses about 340 MB of RAM idle (measured), more with an app.
"""
import sys

from emulite import Emulite

count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
emu = Emulite()

# ex9-1 ... ex9-10 (existing names are reused, not created again).
phones = emu.create_many(count, prefix="ex9", device="small", memory_mb=384, cpus=2)
print("created:", ", ".join(p.name for p in phones))

try:
    result = emu.start_all(phones, parallel=3, wait_ready=True, wait_queued=120,
                           on_done=lambda name, value, error: print(f"  {name}: {'FAILED ' + type(error).__name__ if error else 'ready'}"))
    print(result.summary())
    for name in result.succeeded:
        print(f"  {name}: {emu[name].shell('wm size').strip()}")
finally:
    print(emu.stop_all([p for p in phones if p.status()["state"] != "stopped"]).summary())
    for p in phones:
        p.delete()
    print(f"deleted {len(phones)} phones")
