"""Online ordering of rewrite, trusted local search and optional feedback calls.

This library submits nothing. The caller owns read access, model requests,
the evaluator, candidate isolation and an independent final acceptance step.
Visible passes are proposals, including when the generation cost is zero.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum


class Rule(str, Enum):
    FEEDBACK = "retry"
    LOCAL = "rewrite-retry"
    UNIQUE = "rewrite1-retry"
    SOURCE = "source-retry"
    SOURCE_UNIQUE = "source1-retry"
    BEFORE = "before-call"
    BEFORE_UNIQUE = "before-call-unique"
    DEFER = "late"
    UNIQUE_DEFER = "unique-then-late"


@dataclass(frozen=True)
class Reply:
    """A parsed proposal and the result of running the visible examples."""

    text: str | None
    passed: bool
    feedback: str = ""

    def __post_init__(self):
        if self.passed and self.text is None:
            raise ValueError("An accepted reply needs a candidate")


@dataclass(frozen=True)
class Search:
    """A summary of distinct visible passes, in the fixed enumeration order."""

    first: str | None
    count: int

    def __post_init__(self):
        if (
            type(self.count) is not int
            or self.count < 0
            or (self.first is None) != (self.count == 0)
        ):
            raise ValueError("Search count disagrees with first survivor")

    def choose(self, unique: bool) -> str | None:
        return None if unique and self.count != 1 else self.first


@dataclass(frozen=True)
class Decision:
    proposal: str | None
    route: str
    requests: int


def propose(
    rule: Rule,
    *,
    rewrite: Callable[[], Reply],
    retry: Callable[[Reply], Reply],
    on_source: Callable[[], Search],
    on_rewrite: Callable[[Reply], Search],
    has_examples: bool,
) -> Decision:
    """Depend only on visible results. The callbacks retain the original exchange.

    Run this on one immutable task. The client must preserve the unparsed
    first message for any feedback request. A search callback checks the
    permitted budget and returns no survivor when the search is inapplicable.
    Source search additionally requires a failed check of the original.
    """
    rule = Rule(rule)
    if has_examples and rule in (Rule.BEFORE, Rule.BEFORE_UNIQUE):
        early = on_source().choose(rule == Rule.BEFORE_UNIQUE)
        if early is not None:
            return Decision(early, "source", 0)
    initial = rewrite()
    if initial.passed:
        return Decision(initial.text, "rewrite", 1)
    saved = None
    if has_examples and rule in (Rule.SOURCE, Rule.SOURCE_UNIQUE):
        found = on_source().choose(rule == Rule.SOURCE_UNIQUE)
        if found is not None:
            return Decision(found, "source", 1)
    if has_examples and rule in (Rule.LOCAL, Rule.UNIQUE, Rule.UNIQUE_DEFER):
        saved = on_rewrite(initial)
        found = saved.choose(rule != Rule.LOCAL)
        if found is not None:
            return Decision(found, "local", 1)
    second = retry(initial)
    if second.passed:
        return Decision(second.text, "retry", 2)
    if has_examples and rule in (Rule.DEFER, Rule.UNIQUE_DEFER):
        if saved is None:
            saved = on_rewrite(initial)
        if saved.first is not None:
            return Decision(saved.first, "local", 2)
    return Decision(None, "no-acceptance", 2)
