"""Input-side RXRSP obligations for public-292ba8ef6 / DefaultConfig.

The model has no DUT handle or cross-history state. The literal response
table transcribes the verification spec's leaf characterization vectors.
Each answer applies to the complete request in its row.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from types import MappingProxyType

from suites.cache.l2.testbenches.rxrsp.transactions import Drive, RxrspRequest, RxrspResponse


@dataclass(frozen=True, slots=True)
class RxrspObservationObligation:
    """One complete request readback and one first stable response at drive.position.

    repeat_of requires the same stable response as an earlier submission of
    the identical full request in this history. Both positions require their
    own observation. A missing literal expected leaves only the applicable
    observation obligations.
    """

    drive: Drive
    expected: RxrspResponse | None
    repeat_of: int | None


# RXRSP-S-TXNID-VIEW / I2. The pair changes only TxnID bit 8. The
# identical eight-bit views are candidate answers for this fixed pair.
_VIEW_BASE = RxrspRequest(
    valid=1, src_id=0x415, txn_id=0x05A, opcode=0x10,
    resp_err=1, resp=4, db_id=0xA69, pcrd_type=8, trace_tag=0,
)
_VIEW_ALIAS = replace(_VIEW_BASE, txn_id=0x15A)
_VIEW_EXPECTED = RxrspResponse(
    valid=1, mshr_id=0x5A, chi_opcode=0x10, src_id=0x415,
    db_id=0xA69, resp=4, pcrd_type=8, resp_err=1, trace_tag=0,
)

# H1-H3 fixed A/B witnesses at both valid levels. The distinct responses
# expose stale samples, valid gating, and swapped Resp/RespErr fields.
_REQUEST_A = replace(_VIEW_BASE, txn_id=0x9C3)
_EXPECTED_A = replace(_VIEW_EXPECTED, mshr_id=0xC3)
_REQUEST_B = RxrspRequest(
    valid=1, src_id=0x26A, txn_id=0x16E, opcode=0x0F,
    resp_err=2, resp=1, db_id=0x356, pcrd_type=7, trace_tag=1,
)
_EXPECTED_B = RxrspResponse(
    valid=1, mshr_id=0x6E, chi_opcode=0x0F, src_id=0x26A,
    db_id=0x356, resp=1, pcrd_type=7, resp_err=2, trace_tag=1,
)

_CHARACTERIZATION = MappingProxyType({
    _VIEW_BASE: _VIEW_EXPECTED,
    _VIEW_ALIAS: _VIEW_EXPECTED,
    _REQUEST_A: _EXPECTED_A,
    replace(_REQUEST_A, valid=0): replace(_EXPECTED_A, valid=0),
    _REQUEST_B: _EXPECTED_B,
    replace(_REQUEST_B, valid=0): replace(_EXPECTED_B, valid=0),
})


def plan_history(
    requests: Iterable[RxrspRequest], *, first_position: int
) -> tuple[RxrspObservationObligation, ...]:
    """Freeze test submissions in order before driving or observing any of them.

    A fresh initialized environment starts test submissions at position 1.
    The caller supplies the next software position for a later segment.
    Position counts complete vectors, in units of one stable observation.
    """
    if type(first_position) is not int or first_position < 1:
        raise ValueError("first_position must be a positive software position")

    first_seen: dict[RxrspRequest, int] = {}
    obligations = []
    for position, request in enumerate(requests, start=first_position):
        if not isinstance(request, RxrspRequest):
            raise TypeError("RXRSP history requires a complete RxrspRequest at every position")
        repeat_of = first_seen.setdefault(request, position)
        obligations.append(
            RxrspObservationObligation(
                drive=Drive(position, request),
                expected=_CHARACTERIZATION.get(request),
                repeat_of=repeat_of if repeat_of != position else None,
            )
        )
    return tuple(obligations)


class RxrspModelSession:
    """Per-test history owner for preissued, immutable observation obligations."""

    def __init__(self):
        self._requests = []
        self._checked_positions = []

    @property
    def requests(self):
        return tuple(self._requests)

    def plan(self, request):
        history = [*self._requests, request]
        obligation = plan_history(history, first_position=1)[-1]
        self._requests.append(request)
        return obligation

    def check(self, obligation, actual):
        if obligation.expected is None:
            raise AssertionError("model has no fixed response for this request")
        if actual != obligation.expected:
            raise AssertionError(
                f"model response mismatch at position {obligation.drive.position}: "
                f"expected {obligation.expected!r}, actual {actual!r}"
            )
        self._checked_positions.append(obligation.drive.position)

    def finish(self, obligations, *, observed_positions):
        expected_positions = tuple(item.drive.position for item in obligations)
        if tuple(observed_positions) != expected_positions:
            raise AssertionError(
                f"missing model observation: expected {expected_positions}, "
                f"observed {tuple(observed_positions)}"
            )
        if tuple(self._checked_positions) != expected_positions:
            raise AssertionError(
                f"model comparisons incomplete: expected {expected_positions}, "
                f"checked {tuple(self._checked_positions)}"
            )
