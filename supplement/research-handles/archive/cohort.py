"""Read-only access to the previous archive study's verified display cohort."""

import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def source(folder):
    """Use a local copy of research-toolrounds, without importing any archive file."""
    path = Path(folder).resolve()
    for name in ("gutters", "inputs", "qwen", "snapshots"):
        assert (path / f"{name}.py").is_file(), name
    sys.path.insert(0, str(path))
    import gutters
    import inputs
    import qwen
    import snapshots

    for module in (gutters, inputs, qwen, snapshots):
        assert Path(module.__file__).parent.resolve() == path
    return gutters, inputs, qwen, snapshots


@dataclass(frozen=True)
class View:
    index: int
    path: str
    header: str
    compact: str
    start: int
    values: tuple[str, ...]
    ranged: bool
    clipped: bool


def choose(messages, i, gutters, snapshots, counts):
    m = messages[i]
    if m["role"] != "tool" or not m["content"].startswith(snapshots.HEADER):
        return None
    counts["candidates"] += 1
    if i + 1 == len(messages) or messages[i + 1]["role"] != "assistant":
        counts["no_consumer"] += 1
        return None
    args = snapshots.read_args(messages, i)
    if not args or "\n" in args["path"]:
        counts["unexpected_call"] += 1
        return None
    result = gutters.unpad(m["content"], args["path"])
    if result is None:
        counts["unexpected_body"] += 1
        return None
    compact, n = result
    assert gutters.repad(compact) == m["content"]
    head, _, body = compact.partition("\n")
    labels = body.removesuffix("\n").split("\n")
    start = int(labels[0].partition("\t")[0])
    values = tuple(s.partition("\t")[2] for s in labels)
    assert n == len(values)
    counts["eligible"] += 1
    counts["rows"] += n
    return View(
        i,
        args["path"],
        head + "\n",
        compact,
        start,
        values,
        "view_range" in args,
        "<response clipped>" in compact,
    )
