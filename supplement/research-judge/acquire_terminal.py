"""Optional read-only retrieval of only the selected Terminal-Bench Astra records."""

import argparse
import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from fetch import HERE, MODEL, check
from panels import expect, frozen, jobs, terminal_panel

SOURCE_DIGEST = "5ba3f45d91599f6ab32db1d83ad20f5c98773438c3eed45d6decafccebd42d6f"


def reader():
    # Import the checked-in reader from working paper 30. No remote Python.
    path = HERE.parent / "research-claude-bench" / "sources.py"
    expect(path.read_bytes(), SOURCE_DIGEST)
    spec = spec_from_file_location("_harbor", path)
    source = module_from_spec(spec)
    spec.loader.exec_module(source)
    return source


def obtain(root):
    check(
        root.resolve() != HERE and HERE not in root.resolve().parents,
        "use a private cache outside this directory",
    )
    frozen()
    groups, detail, ident = jobs()
    source = reader()
    client = None
    for group in groups.values():
        for trial in group.values():
            uid = trial["id"]
            dest = root / "atif" / "test" / MODEL / (uid + ".json")
            if dest.exists():
                expect(dest.read_bytes(), ident[uid]["sha256"])
                continue
            if client is None:
                client = source.ReadOnly(root).anonymous()
            d = json.loads(client.detail(uid))
            check(
                d["id"] == uid
                and d["job_visibility"] == "public"
                and d["job_id"] == trial["job_id"]
                and d["task_name"] == trial["task_name"],
                "not the pinned public trial",
            )
            check(
                d["trajectory_path"] == f"trials/{uid}/trajectory.json"
                and detail[uid]["has_trajectory"],
                "bad trial path",
            )
            source.write_once(dest, expect(client.trajectory(uid), ident[uid]["sha256"]))
    _, counts = terminal_panel(root)
    print(counts["trials"], "Terminal-Bench sessions verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    obtain(parser.parse_args().root)
