"""Advisory only. A trusted host supplies complete input identities and job links.

Pass immutable bytes identifying each input including relevant configuration,
dependencies and version of the check itself. Missing knowledge is 'unknown'.
Never derive the receipt from a model response or an arbitrary command's log.
Recheck at every use. This module neither runs a check nor authorises one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


def freeze(parts: Mapping[str, bytes] | None):
    if not parts or any(
        type(k) is not str or not k or type(v) is not bytes for k, v in parts.items()
    ):
        return None
    return tuple(sorted(parts.items()))


@dataclass(frozen=True, slots=True)
class Receipt:
    job: str
    status: int
    inputs: tuple[tuple[str, bytes], ...] | None

    @classmethod
    def capture(cls, job, status, observed, *, complete):
        if type(job) is not str or not job or type(status) is not int:
            raise ValueError("invalid receipt identity")
        return cls(job, status, freeze(observed) if complete is True else None)

    def compare(self, job, current, *, complete):
        if not self.inputs or self.job != job or complete is not True:
            return "unknown"
        now = freeze(current)
        if not now or tuple(k for k, _ in now) != tuple(k for k, _ in self.inputs):
            return "unknown"
        return "current" if self.inputs == now else "different"


def advisory(relation, *, changed=False):
    if relation == "current":
        return "This check used the current inputs."
    if relation == "different":
        return "This check used different inputs. The current result is unverified."
    if relation == "unknown" and changed:
        return "An edit preceded this notice. Check which version was tested."
    return "The tested version is unverified."
