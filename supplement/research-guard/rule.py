"""Prospective routing using visible search metadata only. No model or judge."""

from dataclasses import dataclass

POLICIES = (
    "always",
    "unique",
    "two",
    "guard",
    "stable",
    "all",
    "probe",
    "nonempty",
    "first",
)


@dataclass(frozen=True)
class Plan:
    """Counters denote required measurements even when a check fails."""

    search: bool = True
    deletions: int = 0
    probe: bool = False
    confirm: bool = False

    def skip(self, confirmation):
        if not self.confirm:
            return False
        if confirmation is None:
            raise ValueError("Missing required confirmation")
        return bool(confirmation["same"] and confirmation["green"])


def clean(search):
    return not (search["timeouts"] or search["aborted"] or search["outer"])


def consistent(search, drop, policy):
    if not clean(drop) or not drop["n"]:
        return False
    if policy == "nonempty":
        return True
    if drop["sha"] != search["sha"]:
        return False
    return policy == "first" or drop["n"] == search["n"]


def plan(policy, search, deletions=(), probe=None, *, prefix=False):
    if policy not in POLICIES or (prefix and policy != "guard"):
        raise ValueError("Unknown decision rule")
    if policy == "always":
        return Plan(search=False)
    if not clean(search) or not search["n"]:
        return Plan()
    n = search["n"]
    if n == 1 or policy == "all":
        return Plan(confirm=True)
    if policy == "unique":
        return Plan()
    if policy == "probe":
        if probe is None:
            raise ValueError("Missing behavioral measurement")
        agree = (
            not probe["outer"]
            and not probe["timeouts"]
            and probe["n"] == n
            and probe["probes"] > 0
            and probe["classes"] == 1
        )
        return Plan(probe=True, confirm=agree)
    if n == 2 and policy != "stable":
        return Plan(confirm=True)
    if policy == "two":
        return Plan()
    if len(deletions) != 4:
        raise ValueError("Missing deletion trial")
    for index, trial in enumerate(deletions, 1):
        if not consistent(search, trial, policy):
            return Plan(deletions=index if prefix else 4)
    return Plan(deletions=4, confirm=True)
