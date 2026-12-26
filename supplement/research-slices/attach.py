"""Print a bounded excerpt from one trusted module and two named unittest cases.

The specified tests run locally with normal process permissions. Use a clean
checkout and a trusted, non-sensitive target. This adapter runs independently
of the paper's experimental task host. No network or model calls here.
"""
import argparse
import contextlib
import os
from pathlib import Path
import sys
import tokenize
import unittest

from packet import PathRecorder, packet


class Capture(unittest.TestResult):
    """Record only target-module frames from the failure."""
    def __init__(self, filename):
        super().__init__()
        self.filename = filename
        self.frames = []
        self.outcome = None

    def record(self, outcome, err=None):
        if self.outcome is not None:
            raise ValueError("multiple test outcomes")
        self.outcome = outcome
        if err is not None:
            frame = err[2]
            while frame is not None:
                if frame.tb_frame.f_code.co_filename == self.filename:
                    self.frames.append(frame.tb_lineno)
                frame = frame.tb_next

    def addSuccess(self, test):
        self.record("pass")

    def addFailure(self, test, err):
        self.record("fail", err)

    def addError(self, test, err):
        self.record("error", err)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            self.record("subtest")

    def addSkip(self, test, reason):
        self.record("skip")

    def addUnexpectedSuccess(self, test):
        self.record("unexpected success")

    def addExpectedFailure(self, test, err):
        self.record("expected failure")


def observe(test_name, filename):
    result = Capture(filename)
    trace = PathRecorder(filename)
    with (open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink),
          contextlib.redirect_stderr(sink)):
        suite = unittest.TestLoader().loadTestsFromName(test_name)
        if suite.countTestCases() != 1:
            raise ValueError("expected one named test method")
        with trace:
            suite.run(result)
    if result.testsRun != 1 or not trace.lines or trace.overflow:
        raise ValueError("no complete execution of the selected file")
    return result, trace


def excerpt(target, failing, passing, description, budget):
    target = Path(target).resolve(strict=True)
    if target.suffix != ".py" or not target.is_relative_to(Path.cwd().resolve()):
        raise ValueError("select a Python source file in the current project")
    if not 1 <= budget <= 2048:
        raise ValueError("choose a source budget between 1 and 2048 bytes")
    with tokenize.open(target) as handle:
        source = handle.read()
    bad, trace = observe(failing, str(target))
    if bad.outcome not in {"fail", "error"}:
        raise ValueError("expected one failing check")
    good, reference = observe(passing, str(target))
    if good.outcome != "pass":
        raise ValueError("comparison check did not pass")
    with tokenize.open(target) as handle:
        if source != handle.read():
            raise ValueError("selected source changed during the checks")
    return packet(source, description, bad.frames, trace, reference, budget)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("module", help="relative path to a trusted .py file")
    p.add_argument("failing", help="dotted name of a failing unittest method")
    p.add_argument("passing", help="dotted name of a related passing method")
    p.add_argument("--issue", required=True, help="public description or failure summary")
    p.add_argument("--budget", type=int, default=2048)
    args = p.parse_args()
    sys.path.insert(0, str(Path.cwd().resolve()))
    try:
        result = excerpt(args.module, args.failing, args.passing, args.issue, args.budget)
    except (ValueError, OSError, RuntimeError) as exc:
        p.error(str(exc))
    if not result:
        p.error("no source line fits this budget")
    print(result, end="")


if __name__ == "__main__":
    main()
