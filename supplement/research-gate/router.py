"""Decide when to request a rewrite. No evaluator, model or submission rights."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Search:
    first: str | None
    count: int
    timeouts: int = 0
    interrupted: bool = False

    def __post_init__(self):
        if type(self.count) is not int or type(self.timeouts) is not int:
            raise ValueError("Expected integer counters")
        if self.count < 0 or self.timeouts < 0:
            raise ValueError("Negative counter")
        if bool(self.first) != (self.count > 0):
            raise ValueError("A nonempty search requires a first program")


@dataclass(frozen=True)
class Proposal:
    text: str | None
    accepted: bool

    def __post_init__(self):
        if type(self.accepted) is not bool or (
            self.accepted and (not self.text or not self.text.strip())
        ):
            raise ValueError("Visible acceptance requires a nonempty proposal")


@dataclass(frozen=True)
class Decision:
    proposal: Proposal
    requested: bool

    def __post_init__(self):
        if not self.requested and not self.proposal.accepted:
            raise ValueError("A skipped request requires a confirmed candidate")


def first_pass(
    search: Callable[[], Search],
    confirm: Callable[[str], Proposal],
    rewrite: Callable[[], Proposal],
    *,
    has_examples: bool,
) -> Decision:
    """Bind the three callbacks to one task, revision and example set."""
    if has_examples:
        result = search()
        if result.count == 1 and result.timeouts == 0 and not result.interrupted:
            candidate = result.first
            assert candidate
            reply = confirm(candidate)
            if reply.accepted and reply.text.rstrip() == candidate.rstrip():
                return Decision(reply, requested=False)
    return Decision(rewrite(), requested=True)


def retry_indices(decisions: Iterable[Decision]) -> list[int]:
    """Indices of visible failures affordable with the skipped requests."""
    pending = []
    credit = 0
    for i, d in enumerate(decisions):
        if not d.requested:
            credit += 1
        elif not d.proposal.accepted:
            pending.append(i)
    return pending[:credit]
