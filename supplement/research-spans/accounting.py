"""Correction of the frozen one-request-late sensitivity. See erratum.md."""

from policy import savings as planned


def savings(future, prelude, header, delta, lost):
    amounts = planned(future, prelude, header, delta, lost)
    amounts["planned_late10"] = amounts["late10"]
    if future >= 2:
        # On the first cache miss, removing D tokens also saves D fresh
        # tokens. The planned expression charged the previous suffix length
        # as a miss and left out this fresh-versus-reused difference.
        amounts["late10"] += 9 * delta
    return amounts
