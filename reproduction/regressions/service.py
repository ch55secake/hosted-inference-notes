"""Disposable OpenCode service for the release checks. No existing profile is used."""

import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

if not (sys.flags.isolated and sys.dont_write_bytecode and __debug__):
    raise SystemExit("Use python3 -ISB")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "coding-corrections/returns"))
from server_trial import cleanup, options
from server_trial import probe as probe

os.umask(0o077)


@contextmanager
def service(folder, profile):
    """Have the pinned client create its own credentials on an ephemeral loopback port."""
    cmd, settings = options(folder, profile)
    registration = profile / "state/opencode/service.json"
    registration.parent.mkdir(exist_ok=True)
    assert not registration.exists()
    env = settings["env"].copy()
    del env["OPENCODE_PASSWORD"]
    proc = subprocess.Popen(
        cmd + ["serve", "--service", "--hostname", "127.0.0.1", "--port", "0"],
        stdin=subprocess.DEVNULL,
        **(settings | dict(cwd=registration.parent, env=env)),
    )
    try:
        for _ in range(250):
            if proc.poll() is not None:
                raise RuntimeError("The isolated OpenCode service exited.")
            try:
                rec = json.loads(registration.read_bytes())
            except (FileNotFoundError, ValueError):
                time.sleep(0.025)
                continue
            break
        else:
            raise RuntimeError("No registration in the disposable profile.")
        assert rec["pid"] == proc.pid and rec["version"] == "2.6.7"
        assert rec["url"].startswith("http://127.0.0.1:") and rec["password"]
        settings["env"]["OPENCODE_PASSWORD"] = rec["password"]
        yield cmd, settings
    finally:
        cleanup(proc)
        proc.communicate(timeout=4)
