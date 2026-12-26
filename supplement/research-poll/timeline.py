"""Check a finite wait model with a caller pledged to repeat empty soft returns."""

import itertools
import json


def plain(events, termination, soft, hard, cancel):
    """Reference schedule with early terminal or cancellation break."""
    end = min(termination, cancel)
    rows = []
    step = soft
    previous = 0
    while True:
        at = min(step, end)
        tag = "running" if at < end else ("stop" if cancel < termination else "done")
        rows.append((at, tag, tuple(t for t in events if previous < t <= at)))
        previous = at
        if at == end:
            return rows
        step = hard if step == soft else step + hard


def buffered(events, termination, soft, hard, cancel):
    """Advance only on a tick, a hard boundary, a soft boundary with bytes, or stop."""
    rows = []
    pending = []
    for tick in range(1, termination + 1):
        if tick in events:
            pending.append(tick)
        end = tick == cancel or tick == termination
        if end or tick % hard == 0 or (tick == soft and pending):
            status = (
                "done"
                if tick == termination
                else "stop"
                if tick == cancel
                else "running"
            )
            rows.append((tick, status, tuple(pending)))
            pending = []
        if end:
            break
    return rows


def check():
    n = removed = interrupted = wrong = 0
    for soft, hard in ((1, 2), (2, 4), (3, 7), (6, 7)):
        for terminal in range(1, 10):
            for flags in itertools.product((False, True), repeat=terminal):
                events = [t for t in range(1, terminal + 1) if flags[t - 1]]
                for stop in range(1, 11):
                    old = plain(events, terminal, soft, hard, stop)
                    new = buffered(events, terminal, soft, hard, stop)
                    omit = old[0] == (soft, "running", ())
                    wrong += new != old[int(omit) :]
                    removed += omit
                    n += 1
                    interrupted += stop < terminal
    if wrong:
        raise ValueError("An observation changed after the empty return")
    return {
        "schedules": n,
        "deleted": removed,
        "interrupted": interrupted,
        "mismatches": wrong,
    }


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2))
