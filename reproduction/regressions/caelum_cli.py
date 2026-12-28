"""Replay the required-check cases on Caelum CLI 0.1.395 with a private service."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "coding-corrections/returns")]
import host_trial
import pair_trial
from service import probe, service

CLI_SHA256 = "6b9c1b75983ff3ae5fcd639777b7db9632028c3a1ef1f91cd19ee7e21852983a"
disposable_project = probe.project


@contextmanager
def isolated_project():
    # Start only after the published driver has created the model configuration.
    with disposable_project() as folder, ExitStack() as stack:

        def start(where, profile):
            assert folder == where
            return stack.enter_context(service(where, profile))

        for driver in (host_trial, pair_trial):
            stack.enter_context(patch.object(driver, "options", start))
        yield folder


def run(driver, arguments):
    if "native" in arguments:
        return driver.measure(*arguments)
    with patch.object(probe, "project", isolated_project):
        return driver.measure(*arguments)


def cases(long):
    if long:
        for args in list(pair_trial.long_plan())[:2]:
            yield pair_trial, args
        return
    for bad in (False, True):
        for mode in ("foreground", "pending", "native", "early"):
            yield host_trial, (mode, bad, 650)
    for args in list(pair_trial.short_plan())[:24]:
        mode, _, _, reverse, _ = args
        if not reverse and mode in ("default", "short"):
            yield pair_trial, args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "binary", type=Path, help="Path to the extracted macOS arm64 caelum binary"
    )
    parser.add_argument(
        "--long", action="store_true", help="Run the two 124-second cases only"
    )
    args = parser.parse_args()
    content = args.binary.read_bytes()
    if hashlib.sha256(content).hexdigest() != CLI_SHA256:
        raise SystemExit("Expected the pinned Caelum CLI v0.1.395 executable.")
    # The macOS sandbox excludes the user's home. Stage only the verified CLI.
    with (
        tempfile.TemporaryDirectory(
            prefix="hin-cli-release-", dir="/private/tmp"
        ) as folder,
        ExitStack() as stack,
    ):
        target = Path(folder) / "caelum"
        target.write_bytes(content)
        target.chmod(0o700)
        stack.enter_context(
            patch.dict(os.environ, PATH=folder + ":/opt/homebrew/bin:/usr/bin:/bin")
        )
        assert Path(shutil.which("caelum")) == target
        # Both original drivers still check the selected executable on each run.
        for driver in (host_trial, pair_trial):
            stack.enter_context(patch.object(driver, "HOST", CLI_SHA256))
        for driver, arguments in cases(args.long):
            print(json.dumps(run(driver, arguments), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
