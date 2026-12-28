"""Optional native replay of generated ASCII data. Requires the pinned local macOS controls."""

from pathlib import Path
import json
import sys

if not (sys.flags.isolated and sys.dont_write_bytecode and __debug__):
    raise SystemExit("Use python3 -ISB")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import replay

sys.path.append(str(HERE))
from experiment import probe

probe.TITLE = "Validate a positional update"
probe.PROMPT = "Apply the reviewed text patch to the temporary sample and briefly report."


def configure(cfg, work, base):
    cfg["model"] = "lab/gpt-6.3-astra"
    cfg["providers"]["lab"]["models"]["gpt-6.3-astra"] = {"name": "gpt-6.3-astra"}


def native(files, body, out):
    text = {k: v.decode("ascii") for k, v in files.items()}
    req, calls, actual = probe.run(
        [[("patch", {"patchText": body})]], extension=False, files=text, custom=configure
    )
    assert len(req) == 2 and len(calls) == 1 and calls[0]["tool"] == "patch"
    assert calls[0]["state"]["status"] == "completed"
    assert {k: s.encode() for k, s in actual.items()} == out
    native.count += 1
    if native.count % 25 == 0:
        print("Checked", native.count, "requests", file=sys.stderr, flush=True)


def main(args):
    if args not in (["all"], ["smoke"]):
        raise SystemExit("Choose smoke (P06) or all (281 client invocations).")
    native.count = 0
    result = replay.replay(native, "P06" if args == ["smoke"] else None)
    assert native.count == result["historical_requests"] + result["trial_requests"]
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
