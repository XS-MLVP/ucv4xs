"""Independent checker for the IssuePipeFaluFmul environment.

The checker compares what the driver *offered* against immutable output
snapshots taken by the monitor.  It never builds an expected value by reading
the DUT: expected dispatch fields come from :mod:`model`, which encodes the
provided contract.

It also keeps a per-identity obligation ledger so a selftest can prove that a
matched dispatch really consumed the offered uop and that no extra or missing
completions are hidden.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Mapping, Tuple

from suites.backend.fp_region.testbenches.pipe_falu_fmul import model
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import Uop


class CheckerError(AssertionError):
    """Base class for environment comparison failures."""


class CheckerMismatch(CheckerError):
    """A checked field did not match the independent expected value."""


class CheckerIncomplete(CheckerError):
    """Offered work was never observed completing within the window."""


def _get(mapping: Mapping[str, int], key: str, where: str) -> int:
    try:
        return mapping[key]
    except KeyError as error:
        raise CheckerMismatch("%s: missing observed field %r" % (where, key)) from error


class IssueChecker:
    """Field comparison plus a small per-identity completion ledger."""

    def __init__(self, name: str = "falu.issue"):
        self.name = name
        self._offered: Dict[Tuple[int, int, int, int], Uop] = {}
        self._completed: Dict[Tuple[int, int, int, int], int] = {}
        self.checks = 0

    # -- expected construction -------------------------------------------------
    def expected_dispatch(self, uop: Uop, frm_live: int) -> Dict[str, int]:
        return model.expected_ex0_dispatch(uop, frm_live)

    # -- comparisons -----------------------------------------------------------
    def compare_fields(self, where: str, expected: Mapping[str, int],
                       actual: Mapping[str, int]) -> None:
        for key, want in expected.items():
            got = _get(actual, key, where)
            self.checks += 1
            if got != want:
                raise CheckerMismatch(
                    "%s: %s expected 0x%x, observed 0x%x" % (where, key, want, got)
                )

    def check_dispatch(self, uop: Uop, frm_live: int,
                       dispatch: Mapping[str, int]) -> None:
        """Compare every contract-owned ``out_ex0_bits_*`` field for one uop."""
        expected = self.expected_dispatch(uop, frm_live)
        self.compare_fields("ex0-dispatch[%r]" % (uop.identity(),), expected, dispatch)

    def check_success_constants(self, response: Mapping[str, int]) -> None:
        """``is0``/``is1`` success are defined constants 0 (R-RESP)."""
        for stage in model.SUCCESS_CONSTANT_STAGES:
            key = "out_%sResp_success" % stage
            self.checks += 1
            if _get(response, key, "success-const") != 0:
                raise CheckerMismatch(
                    "success-const: %s expected 0, observed %r"
                    % (key, response.get(key))
                )

    def check_fp_read(self, uop: Uop, fpread: Mapping[str, int],
                      source: int) -> None:
        score = "out_is0FpRdAddr_%d_" % source
        expected_ren = model.expected_fp_read_ren(uop, source)
        self.checks += 1
        got_ren = _get(fpread, score + "ren", "fpread")
        if got_ren != expected_ren:
            raise CheckerMismatch(
                "fpread: %sren expected %d, observed %d"
                % (score, expected_ren, got_ren)
            )
        if expected_ren:
            expected_addr = model.expected_fp_read_addr(uop, source)
            got_addr = _get(fpread, score + "addr", "fpread")
            self.checks += 1
            if got_addr != expected_addr:
                raise CheckerMismatch(
                    "fpread: %saddr expected 0x%x, observed 0x%x"
                    % (score, expected_addr, got_addr)
                )

    # -- obligation ledger -----------------------------------------------------
    def observe_offer(self, uop: Uop) -> None:
        identity = uop.identity()
        if identity in self._offered:
            raise CheckerError("duplicate offer identity %r" % (identity,))
        self._offered[identity] = uop

    def mark_completed(self, identity: Tuple[int, int, int, int]) -> None:
        if identity not in self._offered:
            raise CheckerError("completion for un-offered identity %r" % (identity,))
        self._completed[identity] = self._completed.get(identity, 0) + 1
        if self._completed[identity] > 1:
            raise CheckerError("duplicate completion for identity %r" % (identity,))

    def outstanding(self) -> List[Tuple[int, int, int, int]]:
        return [identity for identity in self._offered
                if identity not in self._completed]

    def finish(self, identities: Iterable[Tuple[int, int, int, int]] = ()) -> None:
        pending = self.outstanding()
        if identities:
            wanted = set(identities)
            pending = [identity for identity in pending if identity in wanted]
        if pending:
            raise CheckerIncomplete(
                "offered uops without observed completion: %r" % (pending,)
            )


__all__ = [
    "CheckerError",
    "CheckerIncomplete",
    "CheckerMismatch",
    "IssueChecker",
]
