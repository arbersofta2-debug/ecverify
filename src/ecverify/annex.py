"""Run the same existing check against two selected factor sets."""

from __future__ import annotations

from collections.abc import Callable

from ecverify.core import CheckResult, NationalAnnex, get_national_annex


def compare_national_annexes(
    check: Callable[[NationalAnnex], CheckResult],
    first: str | NationalAnnex,
    second: str | NationalAnnex,
) -> tuple[CheckResult, CheckResult]:
    """Return both full results, in input order, for a check with identical inputs.

    Pass a preset code or a caller-supplied NationalAnnex object. The caller
    supplies a check that uses its annex argument; the formulas are unchanged.
    """
    left = get_national_annex(first) if isinstance(first, str) else first
    right = get_national_annex(second) if isinstance(second, str) else second
    return check(left), check(right)
