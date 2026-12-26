"""Additional public API observations for the six offline versions exercises.

Each check has its own inputs. Observe only trusted, reviewed module text,
serially, since versions._package executes it in the current process.
"""

import copy

import versions


def _subclass_repr(pkg):
    Version = pkg.version.Version

    class Candidate(Version):
        __slots__ = ()

    class Archive:
        class Snapshot(Candidate):
            pass

    class Édition(Version):
        pass

    class Decorated(Version):
        def __repr__(self):
            return "saved " + super().__repr__()

    class Independent(Version):
        def __repr__(self):
            return "version=" + self.public

    class WithFormat(Version):
        def __str__(self):
            return "user's " + super().__str__()

        def __format__(self, spec):
            return "short:" + spec

    class NoFormat(Version):
        def __format__(self, spec):
            raise ValueError("no format supported")

    def labeled(text):
        class Labeled(Version):
            def __str__(self):
                return text

        return repr(Labeled("2!5"))

    def renamed():
        class Internal(Candidate):
            pass

        item = Internal("v4.5_rev1")
        old = repr(item)
        Internal.__name__ = "Published"
        return old, repr(item)

    def updated():
        original = Archive.Snapshot("2.4.post3.dev0+beta")
        return original, copy.replace(original, post=None, local="OS_2")

    return (
        # Look up the current concrete name, including in nested displays.
        lambda: repr(Candidate("  v03.04c02.post0  ")),
        lambda: repr(Archive.Snapshot("1!0+OS.003")),
        lambda: repr(Édition("01!2-3")),
        renamed,
        lambda: {"builds": (Candidate("4a2"), Archive.Snapshot("4rc2"))},
        lambda: sorted([Version("2"), Candidate("3"), Édition("1")]),
        lambda: repr(Decorated("1-1")),
        lambda: f"{Candidate('3.0.dev1')!r:>32}",
        # Python's string repr chooses delimiters and escapes control characters.
        lambda: labeled(""),
        lambda: labeled("""both 'single' and "double" quotes"""),
        lambda: labeled("trailing\\"),
        lambda: labeled("one\rtwo\r\n\tthree"),
        lambda: labeled("\x00\x08\x1b[0m"),
        lambda: labeled("β «東京» 🐍"),
        lambda: labeled("soft\u00adhyphen and\u2028break"),
        lambda: repr(WithFormat("4.2")),
        lambda: repr(NoFormat("1b1")),
        # Other construction paths, plus controls for base display and str/format.
        lambda: Édition.from_parts(epoch=3, release=(5,), local="LiNux_01"),
        updated,
        lambda: repr(Version("v01!03_pre-02-r03-dev04+ABC_005")),
        lambda: repr(Independent("5-3+local")),
        lambda: str(WithFormat("1.3_ALPHA")),
        lambda: format(WithFormat("1.0"), "compact"),
        lambda: (Candidate("2+local").public, Archive.Snapshot("1!3rc1").base_version),
    )


def _literal_equality(pkg):
    Set = pkg.specifiers.SpecifierSet
    Spec = pkg.specifiers.Specifier
    Version = pkg.version.Version

    class Text(str):
        pass

    def repeated():
        # Reuse one set while varying only the raw representation.
        constraint = Set("===2.02")
        return tuple(x in constraint for x in ("2.2", "2.02", Version("2.02"), "2.02"))

    return (
        # Normalization can lose spelling or create a spurious match.
        lambda: "V3.2" in Set("===v3.2"),
        lambda: "v3.2" in Set("===3.2"),
        lambda: Set("===0!2.3").contains("0!2.3"),
        lambda: Set("===2.3-alpha").contains("2.3-ALPHA"),
        lambda: Set("===2.4-009").contains("2.4-009"),
        lambda: Set("===8_dev").contains("8_DEV"),
        lambda: Set("===5.0+LINUX-0009").contains(Text("5.0+linux-0009")),
        lambda: Set("===3.0").contains(" 3.0\t"),
        lambda: Set("===6rc0").contains("6preview"),
        repeated,
        # Every member must still match, regardless of construction path.
        lambda: Set(">=2.0,===v2.08,!=2.7,<3").contains("v2.08"),
        lambda: Set("===0!4,!=4").contains("0!4"),
        lambda: Set("===v5,===V5").contains("V5"),
        lambda: Set("===3.00,===3.0").contains("3.00"),
        lambda: "1.0+Dev_07" in (Set("==1.*") & "===1.0+dev_07"),
        lambda: Set([Spec("===6-2"), ">=6"]).contains("6-2"),
        lambda: copy.replace(Set("<2"), specifiers="===v7").contains("v7"),
        # Policy overrides, already-parsed inputs and neighboring API behavior.
        lambda: Set("===2-beta", prereleases=False).contains("2-beta"),
        lambda: Set("===2-beta", prereleases=False).contains("2-beta", installed=True),
        lambda: Set("===3.dev", prereleases=False).contains("3.dev", prereleases=True),
        lambda: Set("===v03").contains(Version("v03")),
        lambda: Set("===stable-tip").contains("STABLE-tip"),
        lambda: Set(">=3,==3.1.*").contains("v03.001+LOCAL"),
        lambda: list(Set("===v1,>=1").filter(["V1", "1", "v1", Version("v1")])),
    )


def _input_types(pkg):
    Version = pkg.version.Version
    parse = pkg.version.parse
    InvalidVersion = pkg.version.InvalidVersion
    Spec = pkg.specifiers.Specifier
    Set = pkg.specifiers.SpecifierSet

    class NumericLabel:
        def __str__(self):
            return "7.2"

        def __repr__(self):
            return "Label('7.2')"

    class Text(str):
        pass

    def batch():
        # A caller should need only one handler, and can resume after each failure.
        accepted, rejected = [], []
        for value in ("v1", False, "bad", [], ["2a"], 2.5, "2b3"):
            try:
                accepted.append(parse(value))
            except InvalidVersion as exc:
                rejected.append(str(exc))
        return accepted, rejected

    return (
        # Non-iterables, including a value whose str would itself be valid.
        lambda: Version(False),
        lambda: parse(3.25),
        lambda: Version(2 + 4j),
        lambda: parse(Version("1.4rc1")),
        lambda: Version(NumericLabel()),
        # Empty and digit-only iterables can pass the simple-version screen.
        lambda: parse(frozenset({"3"})),
        lambda: Version([]),
        lambda: parse(("9", ".", "8")),
        lambda: Version({"2": "ignored"}),
        lambda: parse(range(0)),
        # Other iterables fail at an unhashable element or a text-only operation.
        lambda: Version([["1"], ["2"]]),
        lambda: parse((".", {"nested": 1})),
        lambda: Version(bytearray(b"3.4")),
        lambda: parse((3, 5)),
        lambda: Version({"release": "2.0"}),
        lambda: Version(range(3)),
        # Exercise real error recovery in a batch, membership and filtering.
        batch,
        lambda: Spec("~=3.0").contains(3.2),
        lambda: list(Set(">=2,<4").filter([[], "2.4", 3.2, "5"])),
        lambda: list(Spec("==3.*").filter(
            [("a", b"3.1"), ("b", "3.2"), ("c", ["3"])], key=lambda row: row[1]
        )),
        # Preserve string subclasses, ordinary normalization and malformed strings.
        lambda: parse(Text("02.000.1")),
        lambda: Version(Text("  v3!01.2-post02+CI_04 ")),
        lambda: parse("12."),
        lambda: Version("v1.2+broken..tag"),
    )


def _replace_arguments(pkg):
    Version = pkg.version.Version

    class Snapshot(Version):
        pass

    def full():
        return Version("3!1.2rc1.post4.dev2+ci.3")

    def equivalent():
        original = full()
        same = copy.replace(
            original, epoch=3, release=(1, 2), pre=("C", 1),
            post=4, dev=2, local="CI_003"
        )
        return same is original, same

    def chain():
        # Force comparison and hashing, replace twice, then inspect both versions.
        old = Snapshot("3rc1")
        index = {old: "old"}
        new = copy.replace(copy.replace(old, pre=None), post=0)
        return old, new, old < new, new in index, index[Snapshot("3rc1")]

    return (
        # Misspellings exercise Python's keyword suggestions. Check both entry points.
        lambda: full().__replace__(relese=(2, 0)),
        lambda: copy.replace(full(), locl="dev"),
        lambda: full().__replace__(pree=None, post=None),
        lambda: copy.replace(full(), epoch=0, release=(4,), devs=3),
        lambda: copy.replace(full(), public="1"),
        lambda: full().__replace__(kwargs={"post": 2}),
        lambda: Snapshot("1.0").__replace__(release=(1,), build_id="ci"),
        lambda: copy.replace(full(), **{"": 3}),
        lambda: full().__replace__(**{"révision": None}),
        # The first unknown name wins even with other unknown or invalid values.
        lambda: full().__replace__(zzz=1, aaa=2),
        lambda: copy.replace(full(), release=(), extra=False),
        lambda: full().__replace__(epoch=-1, lcoal="release"),
        # Explicit None clears the selected fields. Omission retains all others.
        lambda: copy.replace(full(), epoch=None),
        lambda: full().__replace__(release=None),
        lambda: copy.replace(full(), post=None),
        lambda: full().__replace__(
            epoch=None, release=None, pre=None, post=None, dev=None, local=None
        ),
        lambda: full().__replace__(epoch=0, pre=("alpha", 0), dev=0, post=0),
        lambda: copy.replace(
            Version("0"), epoch=1, release=(2, 5), pre=("beta", 1),
            post=1, dev=3, local="ARM-02"
        ),
        equivalent,
        chain,
        # Reject malformed data on known fields and retain keyword-only calling.
        lambda: copy.replace(full(), pre=("nightly", 2)),
        lambda: full().__replace__(local="abc..def"),
        lambda: copy.replace(full(), release=(1, -1)),
        lambda: full().__replace__(3),
    )


def _specifier_inputs(pkg):
    Spec = pkg.specifiers.Specifier
    Set = pkg.specifiers.SpecifierSet
    Version = pkg.version.Version

    class Custom(Spec):
        pass

    class Text(str):
        pass

    class LooksValid:
        def __str__(self):
            return ">=1"

        def __repr__(self):
            return "LooksValid()"

    def construct(elements):
        # Merely constructing the set should detect invalid iterable members.
        Set(elements)
        return "constructed"

    def early_failure():
        def elements():
            yield Spec(">=2")
            yield "~=4"
            raise RuntimeError("read beyond invalid element")

        return construct(elements())

    def reuse():
        existing = Custom("!=2.2", prereleases=True)
        constraint = Set(item for item in ("~=2.0", existing, "<2.5"))
        return (
            any(member is existing for member in constraint),
            existing.prereleases,
            tuple(isinstance(member, Spec) for member in constraint),
            list(constraint.filter(["2.1", "2.2", "2.6"])),
        )

    def replaced():
        original = Set("==1", prereleases=False)
        new = copy.replace(
            original, specifiers=iter([Spec(">=2a1"), "<3"]), prereleases=None
        )
        return str(original), new.prereleases, list(new.filter(["2a2", "2.1"]))

    def existing_only():
        custom = Custom("==4.*", prereleases=True)
        constraint = Set(iter([custom, Spec("!=4.1")]))
        return any(member is custom for member in constraint), "4.2" in constraint

    return (
        # Parse individual strings exactly once, including one-shot and mixed input.
        lambda: list(Set([" == 4.* ", " != 4.1 "]).filter(["4.0", "4.1", "4.2", "5"])),
        lambda: Version("2.4") in Set(item for item in ("~=2.0", "!=2.3")),
        lambda: tuple(sorted(map(repr, Set((Text(">= 4"), Spec("<=6")))))),
        reuse,
        lambda: str(Set([" >= 2 ", Spec(">=2"), "<4", "< 4"])),
        lambda: Set(["==1.0", "!=1.1"]) == "!=1.1,==1",
        lambda: (Set(["<3", Spec(">=1")]) & "!=2").contains("2"),
        lambda: Set(["<4", ">=5"]).is_unsatisfiable(),
        lambda: Set(["===V2.01", ">=2"]).contains("v2.01"),
        lambda: list(Set(["===Snapshot"]).filter(
            [("a", "SNAPSHOT"), ("b", "other")], key=lambda row: row[1]
        )),
        lambda: Set(["==3.*", ">=3.1a1"]).prereleases,
        lambda: Set(["==2.*"], prereleases=False).contains("2.1rc2"),
        replaced,
        # These should fail on construction, before any membership/iteration.
        lambda: construct([""]),
        lambda: construct([Spec("<5"), "   "]),
        lambda: construct(["==2.*", ">=1,!=2"]),
        early_failure,
        lambda: construct([b"!=1.0"]),
        lambda: construct((">=2", 4)),
        lambda: construct([LooksValid()]),
        lambda: copy.replace(Set("<=4"), specifiers=[Spec(">3"), "=>4"]),
        # Preserve already-parsed members, the empty iterator and comma syntax.
        existing_only,
        lambda: (str(Set(iter(()))), Set(iter(())).prereleases),
        lambda: list(Set(" , >=1, , <3, ").filter(["1.1", "2.9", "3.1"])),
    )


def _literal_prerelease(pkg):
    Set = pkg.specifiers.SpecifierSet
    Range = pkg.ranges.VersionRange
    Version = pkg.version.Version

    def bounds(spec="==4.*", policy=None):
        return Set(spec, prereleases=policy).to_range()

    def named(text="4.2rc1", policy=None):
        return bounds("===" + text, policy)

    def combined(policy=None):
        return bounds(policy=policy).union(named(policy=policy))

    def select(r, *values):
        return list(r.filter(iter(values)))

    def keyed():
        records = [
            ("local", Version("4.2rc1+ci")), ("alias", Version("4.2c1")),
            ("tag", "4.2RC1"), ("final", Version("4.4")),
        ]
        return list(combined().filter(records, key=lambda record: record[1]))

    def membership():
        interval = combined()
        return (
            "4.2rc2" in interval,
            interval.contains("4.2rc1", prereleases=False),
            interval.contains("4.2rc1", prereleases=False, installed=True),
        )

    return (
        # Name the precise spelling, leaving aliases, neighboring versions and
        # other local tags subject to the ordinary policy.
        lambda: select(bounds() | named("v4.2-preview1"),
                       "4.2rc1", "V4.2-PREVIEW1", "4.2-preview1", "4.3"),
        lambda: select(named("4.3.post2.dev1+ci.4") | bounds(),
                       "4.3.post2.dev1+ci.5", "4.3.post2.DEV1+CI.4", "4.4"),
        lambda: select(Range.full(admit_arbitrary=False) | named("0.dev0"),
                       Version("0.dev0"), "0.dev1", "0", "tag"),
        keyed,
        # Named releases yield immediately even when ordinary prereleases are
        # buffered and flushed at the end because no in-range final was found.
        lambda: select(combined(), "4.1b1", "4.2rc1", "4.3a1", "5.0"),
        lambda: select(combined() | bounds(">=6a1,<7"),
                       "4.8a2", "6b1", "4.2rc1", "6.1", "7.1rc2"),
        lambda: select(Range.full() | named(), "tip", "4.2rc1", "4.2rc2", "9"),
        # Retain the named version through intersection and subtraction.
        lambda: select(bounds(">=4.1,!=4.4") & combined(),
                       "4.4", "4.2rc1", "4.2a2", "4.1"),
        lambda: select(combined().difference(bounds("==4.3.*")),
                       "4.3", "4.2rc1", "4.2"),
        lambda: select((combined() | named("4.6b2")) - named(),
                       "4.2rc1", "4.6b2", "4.5a1", "4.3"),
        lambda: select(combined() | named("nightly"), "4.2rc1", "Nightly", "4.3"),
        lambda: select(Range.from_bounds("4.2rc1", "4.5") | named(),
                       "4.1", "4.2rc1", "4.2rc2", "4.5"),
        lambda: select(bounds(">=1!1,<1!3") | named("1!2a1"),
                       "2a1", "1!2a1", "1!2b2", "1!2"),
        # Different default filters affect structural equality and conversion.
        lambda: combined() == bounds(),
        lambda: combined().to_specifier_set(),
        # Restoring by bounds alone grants no preference. Explicit re-admission
        # does. Removing the name by complement also removes that preference.
        lambda: select(bounds("==4.2.*") | (bounds() - named()),
                       "4.2rc1", "4.3", "4.2rc2"),
        lambda: select((bounds() - named()) | named(), "4.2rc1", "4.3", "4.2rc2"),
        lambda: select(combined() & ~named(), "4.2rc1", "4.2rc2"),
        lambda: ((Range.full() - named()) | bounds()) == Range.full(),
        # Explicit policy, final releases and single-item membership are controls.
        lambda: select(combined(False), "4.2rc1", "4.3rc2", "4.5"),
        lambda: select(combined(True), "4.2rc1", "4.3rc2", "4.5"),
        lambda: bounds(policy=True) | named(),
        lambda: (bounds() | named("4.2.post1")) == bounds(),
        membership,
    )


_CHECKS = {
    "v_subclass_repr": _subclass_repr,
    "v_literal_equality": _literal_equality,
    "v_input_types": _input_types,
    "v_replace_arguments": _replace_arguments,
    "v_specifier_inputs": _specifier_inputs,
    "v_literal_prerelease": _literal_prerelease,
}


def _failure(exc):
    return f"{type(exc).__name__}: {exc}"


def observe(key, source_text):
    """Return 24 result strings in declaration order, without traceback details."""
    checks = _CHECKS[key]
    outputs = []
    try:
        with versions._package(key, source_text) as pkg:
            for check in checks(pkg):
                try:
                    outputs.append(repr(check()))
                except Exception as exc:
                    outputs.append(_failure(exc))
    except Exception as exc:
        # Match versions.observe when the input module cannot initialize.
        return [_failure(exc)] * 24
    return outputs
