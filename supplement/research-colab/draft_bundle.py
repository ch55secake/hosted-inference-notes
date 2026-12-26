"""Pack the fixed tool-choice prompts, protocol and checks. No original answers."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from bundle import HOME, checked, digest

DRAFT = HOME / "research-draft"


def package(packet, destination):
    record = json.loads((DRAFT / "contexts.json").read_text())["test"]
    body = packet.read_bytes()
    assert digest(body) == record["sha"]
    cases = list(map(json.loads, body.splitlines()))
    assert len(cases) == 192
    for r, m in zip(cases, record["items"], strict=True):
        assert set(r) == {"key", "preamble", "path", "text"}
        assert r["key"] == m["key"]
        assert all(isinstance(t, str) for t in r.values())
    inputs = {"inputs/test.jsonl": body}
    names = {"pilot.sha256", "live.sha256", "transitions.py", "archive_score.py"}
    for manifest in ("pilot.sha256", "live.sha256"):
        names.update(checked(DRAFT / manifest, DRAFT, HOME))
    for name in names:
        source = (DRAFT / name).resolve()
        assert source.is_relative_to(HOME)
        key = source.relative_to(HOME).as_posix()
        assert key.startswith(
            ("research-handles/", "research-address/", "research-draft/")
        )
        inputs[key] = source.read_bytes()
    with ZipFile(destination, "x") as z:
        for key in sorted(inputs):
            info = ZipInfo(key, (2026, 12, 26, 0, 0, 0))
            info.external_attr = 0o600 << 16
            z.writestr(info, inputs[key], compress_type=ZIP_DEFLATED, compresslevel=6)
    with ZipFile(destination) as z:
        assert all(z.read(k) == v for k, v in inputs.items())
    print(
        json.dumps(
            {
                "archive": digest(destination.read_bytes()),
                "files": len(inputs),
                "bytes": destination.stat().st_size,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    package(args.packet, args.destination)
