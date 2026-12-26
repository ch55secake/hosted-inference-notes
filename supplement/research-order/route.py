"""Select proposals using visible outcomes only. No evaluator or write action."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, Literal, TypeVar

T = TypeVar("T")
Placement = Literal["base", "late", "early"]


@dataclass(frozen=True)
class Proposal(Generic[T]):
    value: T
    passed: bool

    def __post_init__(self):
        if type(self.passed) is not bool:
            raise ValueError("Expected a visible pass flag")


@dataclass(frozen=True)
class Result(Generic[T]):
    selection: Proposal[T]
    steps: tuple[str, ...]

    @property
    def calls(self):
        return sum(s != "search" for s in self.steps)


def route(
    placement: Placement,
    *,
    search: Callable[[], Proposal[T] | None],
    rewrite: Callable[[], Proposal[T]],
    retry: Callable[[Proposal[T]], Proposal[T]] | None,
) -> Result[T]:
    """All callbacks must refer to one frozen source and visible suite.

    The search callback always starts on the supplied program, even
    when invoked after a failed rewrite. A passing proposal still needs
    review. The caller controls the search limits and confirmation.
    """
    if placement not in ("base", "late", "early"):
        raise ValueError("Unknown order")
    steps = []

    def local():
        steps.append("search")
        answer = search()
        if answer is not None and not answer.passed:
            raise ValueError("Return only confirmed local answers or None")
        return answer

    if placement == "early":
        suggestion = local()
        if suggestion is not None:
            return Result(suggestion, tuple(steps))
    steps.append("rewrite")
    first = rewrite()
    if first.passed:
        return Result(first, tuple(steps))
    if placement == "late":
        suggestion = local()
        if suggestion is not None:
            return Result(suggestion, tuple(steps))
    if retry is None:
        return Result(first, tuple(steps))
    steps.append("retry")
    return Result(retry(first), tuple(steps))
