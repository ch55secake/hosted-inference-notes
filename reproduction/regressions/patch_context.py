"""Show the file after four native patch calls. The Python fixture is never executed."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service import probe

BEFORE = """def price(enabled):
    value = 1
    if enabled:
        flag = "old"
        value = 2
    return value
"""
EDIT = '-        flag = "old"\n+        flag = "new"\n'
CONTEXT = " " + "    value = 2\n"
CASES = {
    "exact": EDIT + " " + "        value = 2\n",
    "relaxed": EDIT + CONTEXT,
    "context_only": CONTEXT,
    "explicit": "-        value = 2\n+    value = 2\n",
}


def configure(cfg, work, base):
    # A local model identifier selects OpenCode's native patch tool.
    cfg["model"] = "lab/gpt-6.3-astra"
    cfg["providers"]["lab"]["models"]["gpt-6.3-astra"] = {"name": "gpt-6.3-astra"}
    cfg["agents"]["build"]["permissions"].append(
        dict(action="patch", resource="*", effect="allow")
    )


def main():
    probe.TITLE = "Context line preservation"
    probe.PROMPT = (
        "Update the label in the test file. Leave the branch logic unchanged."
    )
    for name, body in CASES.items():
        request = (
            "*** Begin Patch\n*** Update File: sample.py\n@@\n" + body + "*** End Patch"
        )
        req, calls, files = probe.run(
            [[("patch", {"patchText": request})]],
            extension=False,
            files={"sample.py": BEFORE},
            custom=configure,
        )
        assert len(req) == 2 and len(calls) == 1 and calls[0]["tool"] == "patch"
        status = calls[0]["state"]["status"]
        print(json.dumps(dict(case=name, status=status, after=files["sample.py"])))


if __name__ == "__main__":
    main()
