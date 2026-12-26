"""Offline regression cases for packaging 26.4. Run reviewed inputs only.

The supplied source executes with this process's permissions. This
observation harness has no isolation mechanism. See versions.md for scope.
"""

import copy
import hashlib
import importlib
import io
import json
import sys
import zipfile
from contextlib import contextmanager
from importlib.machinery import ModuleSpec
from importlib.util import module_from_spec
from pathlib import Path


def _read(suffix, digest):
    data = Path(__file__).with_suffix(suffix).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected versions{suffix} content")
    return data


# Resolve deferred standard-library imports before observing the first check.
for _dependency in ("__future__", "bisect", "inspect", "typing"):
    importlib.import_module(_dependency)


_METADATA = json.loads(
    _read(".json", "ca4250e01f35ed21cd251c5b7072acd4f21ecccae5a945efccc9018bbc00e4b1")
)
with zipfile.ZipFile(io.BytesIO(_read(".zip", _METADATA["archive_sha256"]))) as _zip:
    _FILES = {
        name: _zip.read(name).decode("utf-8")
        for name in _METADATA["files"]
        if name.endswith(".py")
    }
CASES = {
    key: {"file": case["file"], "issue_text": case["issue_text"]}
    for key, case in _METADATA["cases"].items()
}


def source(key, good=False):
    """Return a reconstructed starting module or the exact 26.4 source."""
    case = _METADATA["cases"][key]
    text = _FILES[case["file"]]
    if not good:
        lines = text.splitlines(keepends=True)
        for edit in reversed(case["reverse_edits"]):
            start = edit["start"] - 1
            lines[start : start + edit["remove"]] = [edit["insert"]]
        text = "".join(lines)
    digest = case["repaired_sha256" if good else "starting_sha256"]
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError(f"Source hash mismatch for {key}")
    return text


@contextmanager
def _package(key, source_text):
    """Use a fresh, private package with no filesystem search path."""
    prefix = "_versions_fixture"
    modules = ["__init__", "version"]
    if key not in ("v_replace_arguments", "v_subclass_repr"):
        modules.extend(("_ranges", "specifiers"))
    if key == "v_literal_prerelease":
        modules.append("ranges")
    if any(n == prefix or n.startswith(prefix + ".") for n in tuple(sys.modules)):
        raise RuntimeError("Version fixture namespace in use")
    registered = []
    try:
        for part in modules:
            package = part == "__init__"
            name = prefix if package else f"{prefix}.{part}"
            path = f"packaging/{part}.py"
            spec = ModuleSpec(name, loader=None, is_package=package)
            module = module_from_spec(spec)
            module.__file__ = f"<versions:{path}>"
            registered.append(name)
            sys.modules[name] = module
            if package:
                root = module
            else:
                setattr(root, part, module)
            text = source_text if path == CASES[key]["file"] else _FILES[path]
            code = compile(text, module.__file__, "exec", dont_inherit=True)
            exec(code, module.__dict__)
        yield root
    finally:
        for name in reversed(registered):
            sys.modules.pop(name, None)


def _subclass_repr(pkg):
    Version = pkg.version.Version

    class Preview(Version):
        pass

    class Nightly(Preview):
        pass

    class Label(Version):
        def __str__(self):
            return "editor's " + super().__str__()

    class Multiline(Version):
        def __str__(self):
            return 'build "test"\n' + super().__str__() + "\\end"

    class Formatted(Version):
        def __format__(self, spec):
            return "format-only"

    return (
        lambda: repr(Preview("1.0-rc1")),
        lambda: repr(Version("1.0-rc1")),
        lambda: repr(Nightly("02!1.0a2.dev0+Tag_1")),
        lambda: repr(Label("2.0-3")),
        lambda: repr(Multiline("1.2.3")),
        lambda: repr(Formatted("2.0")),
        lambda: repr(Preview.from_parts(release=(3, 0), pre=("beta", 2))),
        lambda: repr(copy.replace(Preview("1.2a1"), pre=None)),
        lambda: str(Preview("v1.1_POST-2+RC_1")),
        lambda: [Version("2.1"), Preview("2.1")],
        lambda: Preview("1.0") == Version("1"),
        lambda: repr(pkg.version.parse("1!1.0.dev3+build-02")),
    )


def _literal_equality(pkg):
    Set = pkg.specifiers.SpecifierSet
    Version = pkg.version.Version
    return (
        lambda: Set("===1.a1", prereleases=True).contains("1.a1"),
        lambda: Set("===1a1", prereleases=True).contains("1a1"),
        lambda: Set("===1.1").contains("1.01"),
        lambda: Set("===1.01").contains("1.01"),
        lambda: Set("===1.01").contains("1.1"),
        lambda: Set("===v2.0,>=2").contains("V2.0"),
        lambda: Set("===1.0-r2").contains("1.0-r2"),
        lambda: Set("===1.2+ci_01").contains("1.2+CI_01"),
        lambda: Set("===nightly").contains("Nightly"),
        lambda: Set("===1.1").contains(Version("1.01")),
        lambda: Set("==1.1").contains("1.01"),
        lambda: list(Set("===1.01").filter(["1.01", "1.1"])),
    )


def _input_types(pkg):
    Version = pkg.version.Version
    parse = pkg.version.parse
    Set = pkg.specifiers.SpecifierSet
    return (
        lambda: Version(None),
        lambda: Version("1.2"),
        lambda: parse(412),
        lambda: Version(b"1.4"),
        lambda: Version(["1", ".", "0"]),
        lambda: parse(()),
        lambda: Version(["test"]),
        lambda: list(
            Set(">=1").filter(
                [("alpha", None), ("beta", "1.2"), ("gamma", "0.5")],
                key=lambda item: item[1],
            )
        ),
        lambda: Set(">=1").contains(None),
        lambda: parse("v01.2-rc1+Foo"),
        lambda: Version(""),
        lambda: parse("1..2"),
    )


def _replace_arguments(pkg):
    Version = pkg.version.Version

    def unchanged():
        before = Version("1.0rc1")
        return (
            copy.replace(before) is before,
            copy.replace(before, pre=("preview", 1)) is before,
        )

    return (
        lambda: Version("2.3").__replace__(prerelease=("a", 1)),
        lambda: Version("2.3").__replace__(pre=("a", 1)),
        lambda: copy.replace(Version("3.1"), local="rc", build=5),
        lambda: Version("2!1.2").__replace__(Epoch=4),
        lambda: copy.replace(Version("3.0"), revision=None),
        lambda: Version("1.1").__replace__(**{"local-name": "ci"}),
        lambda: copy.replace(Version("1.0b2.dev1+tag"), pre=None, dev=None, local=None),
        lambda: copy.replace(Version("1.0"), epoch=2, release=(1, 4), post=0),
        lambda: Version("0").__replace__(pre=("Preview", 2), local="Build_005"),
        lambda: copy.replace(Version("1.0"), dev=-1),
        lambda: copy.replace(Version("1"), release=()),
        unchanged,
    )


def _specifier_inputs(pkg):
    Spec = pkg.specifiers.Specifier
    Set = pkg.specifiers.SpecifierSet

    def existing():
        original = Spec(">=1", prereleases=False)
        member = next(iter(Set([original])))
        return (member is original, member.prereleases)

    return (
        lambda: Set([">=1", "<3"]).contains("2.4"),
        lambda: Set(">=1,<3").contains("2.4"),
        lambda: list(Set((Spec(">=1"), "!=2", "<4")).filter(["0", "1", "2", "3"])),
        lambda: tuple((x.operator, x.version) for x in Set(iter([" == 2.1 "]))),
        lambda: Set(["===Milestone"]).contains("milestone"),
        lambda: Set([">=1.0a1"]).prereleases,
        lambda: str(copy.replace(Set(">=1"), specifiers=[" == 3.0 "])),
        lambda: str(Set([">=1", "not-a-constraint"])),
        lambda: str(Set([None])),
        lambda: str(Set(["<4,>2"])),
        existing,
        lambda: list(Set([]).filter(["1.2a1", "1.2"])),
    )


def _literal_prerelease(pkg):
    def ordinary():
        return pkg.specifiers.SpecifierSet(">=1,<2").to_range()

    def named(literal="1.5a1"):
        return pkg.specifiers.SpecifierSet("===" + literal).to_range()

    def combined():
        return ordinary() | named()

    def restored():
        removed = ordinary() - named()
        return list((removed | ordinary()).filter(["1.5a1", "1.6"]))

    return (
        lambda: list(combined().filter(["1.5a1", "1.6"])),
        lambda: list(ordinary().filter(["1.5a1", "1.6"])),
        lambda: list((named() | ordinary()).filter(["1.6", "1.5a1", "1.5b1"])),
        lambda: list(combined().filter(["1.5a1", "1.6", "1.5a1", "2.0"])),
        lambda: list((ordinary() | named("1.6.dev2")).filter(["1.6.DEV2", "1.7"])),
        lambda: list((ordinary() | named("2.1a1")).filter(["2.1a1", "1.6"])),
        lambda: list(combined().filter(["1.5a1", "1.6"], prereleases=False)),
        lambda: list(combined().filter(["1.5a1", "1.5b1", "1.6"], prereleases=True)),
        lambda: list((combined() & ordinary()).filter(["1.5a1", "1.6"])),
        lambda: list((combined() - named()).filter(["1.5a1", "1.6"])),
        restored,
        lambda: list((combined() | named("1.7rc1")).filter(["1.7rc1", "1.6", "1.5a1"])),
    )


_CHECKS = {
    "v_subclass_repr": _subclass_repr,
    "v_literal_equality": _literal_equality,
    "v_input_types": _input_types,
    "v_replace_arguments": _replace_arguments,
    "v_specifier_inputs": _specifier_inputs,
    "v_literal_prerelease": _literal_prerelease,
}


def _failure(exc, filename):
    frames = []
    tb = exc.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == filename:
            frames.append(tb.tb_lineno)
        tb = tb.tb_next
    return {"output": f"{type(exc).__name__}: {exc}", "frames": frames}


def observe(key, source_text):
    """Collect the public example, a control, then ten other checks."""
    filename = f"<versions:{CASES[key]['file']}>"
    results = []
    try:
        with _package(key, source_text) as pkg:
            for check in _CHECKS[key](pkg):
                try:
                    results.append({"output": repr(check()), "frames": []})
                except Exception as exc:
                    results.append(_failure(exc, filename))
    except Exception as exc:
        # If the module cannot initialize, every check encounters that failure.
        return [_failure(exc, filename) for _ in range(12)]
    return results
