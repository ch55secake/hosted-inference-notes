"""A generated two-file example. No files are written and no patch is run."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract import accept, extract, render

RATE = """diff --git a/rates.py b/rates.py
index bbd3c11..a12ee7d 100644
--- a/rates.py
+++ b/rates.py
@@ -1 +1 @@
-rate = 19
+rate = 20
"""
GUIDE = """diff --git a/guide.py b/guide.py
new file mode 100644
index 0000000..abc116f
--- /dev/null
+++ b/guide.py
@@ -0,0 +1 @@
+expect = 19
"""
# Displayed changes concern rates.py alone. The second submission also adds
# a contract in guide.py. The check is a pure predicate on these invented cases.
ONE = {"rates.py": "rate = 20"}
TWO = ONE | {"guide.py": "expect = 19"}


def check(rows):
    return (
        rows.get("guide.py", "expect = 20") == "expect = 20"
        and rows["rates.py"] == "rate = 20"
    )


def main():
    shown = RATE.encode()
    first = shown
    second = (GUIDE + RATE).encode()
    assert check(ONE) and not check(TWO) and first != second
    assert all(shown in p for p in (first, second))
    pieces = extract(second.decode())
    assert len(pieces) == 2 and render(pieces) == second.decode()
    assert accept(shown, first, True) and not accept(shown, second, True)
    assert not accept(shown, first, False)
    print("Both candidates show the same rate change. Only one meets the contract.")
    print(
        "The first verdict can be used only for the original submitted bytes under the same evaluation."
    )


if __name__ == "__main__":
    main()
