"""Run one task on many phones, a few at a time, and collect every result.

A failure on one phone never stops the others: it is recorded with its exception, and
the result tells you which phones succeeded and which did not.

    result = emu.run(emu.running(), lambda p: p.shell("getprop ro.build.version.release"))
    print(result.summary())
    for name, version in result.ok.items():
        print(name, version)
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .errors import EmuliteError


class BulkResult:
    """What a bulk run did. `ok`: name -> return value; `failed`: name -> exception."""

    def __init__(self, action):
        self.action = action
        self.ok = {}
        self.failed = {}
        self.seconds = 0.0
        self._lock = threading.Lock()

    def _add(self, name, value=None, error=None):
        with self._lock:
            if error is None:
                self.ok[name] = value
            else:
                self.failed[name] = error

    @property
    def succeeded(self):
        """Names that worked, sorted."""
        return sorted(self.ok)

    @property
    def total(self):
        return len(self.ok) + len(self.failed)

    def __bool__(self):
        """True when nothing failed."""
        return not self.failed

    def summary(self):
        """One line, plus one per failure."""
        lines = [f"{self.action}: {len(self.ok)} of {self.total} ok, {len(self.failed)} failed ({self.seconds:.1f} s)"]
        lines += [f"  {name}: {type(e).__name__}: {e}" for name, e in sorted(self.failed.items())]
        return "\n".join(lines)

    def raise_for_failures(self):
        """Raise an EmuliteError naming every phone that failed (if any did)."""
        if self.failed:
            raise EmuliteError(self.summary(), code="bulk_failed")
        return self

    def __repr__(self):
        return f"<BulkResult {self.action}: {len(self.ok)} ok, {len(self.failed)} failed>"


def run(phones, task, parallel=3, retries=0, retry_delay=3.0, action=None, on_done=None):
    """Run `task(phone)` for every phone, at most `parallel` at the same time.

    retries: run a failed task again this many times (after `retry_delay` seconds);
    errors that cannot change by waiting (wrong input, plan limit, unknown phone) are
    not retried. on_done(name, value, error): called as each phone finishes, from a
    worker thread (for progress output).
    """
    from .errors import LimitReached, ModeNotAllowed, PhoneNotFound, AbiNotSupported

    final = (LimitReached, ModeNotAllowed, PhoneNotFound, AbiNotSupported, ValueError, TypeError, FileNotFoundError)
    phones = list(phones)
    result = BulkResult(action or getattr(task, "__name__", "task"))
    started = time.time()

    def one(phone):
        for attempt in range(retries + 1):
            try:
                value = task(phone)
            except Exception as e:  # noqa: BLE001 - recorded per phone, never lost
                if attempt < retries and not isinstance(e, final):
                    time.sleep(retry_delay)
                    continue
                result._add(phone.name, error=e)
                if on_done:
                    on_done(phone.name, None, e)
                return
            result._add(phone.name, value=value)
            if on_done:
                on_done(phone.name, value, None)
            return

    if phones:
        with ThreadPoolExecutor(max_workers=max(1, int(parallel))) as pool:
            list(pool.map(one, phones))
    result.seconds = time.time() - started
    return result
