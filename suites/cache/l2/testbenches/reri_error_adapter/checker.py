"""Independent TL response properties and completion ledger for the environment."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque

from toffee.scoreboard import Scoreboard

from suites.cache.l2.testbenches.reri_error_adapter.model import (
    ModelPrediction,
    ReriErrorAdapterReferenceModel,
    saturating_ce_count,
)
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    CycleSnapshot,
    TlExpectedResponse,
    TlRequest,
    TlResponse,
)


class EnvironmentCheckError(AssertionError):
    """A transaction conservation or completion obligation failed."""


@dataclass(frozen=True, slots=True)
class CheckerStatus:
    offered: int
    accepted: int
    responses_observed: int
    completed: int
    outstanding: int
    checked_responses: int


class ReriErrorAdapterResponseOracle:
    """Property oracle for TL response identity derived from the request.

    The oracle intentionally does not manufacture CSR data. Full payload
    correctness requires an independently supplied ``TlExpectedResponse``;
    otherwise only opcode, size, source, and handshake properties are checked.
    """

    @staticmethod
    def expected_opcode(request: TlRequest) -> int:
        if not isinstance(request, TlRequest):
            raise EnvironmentCheckError(
                f"response oracle requires TlRequest, got {type(request).__name__}"
            )
        return request.expected_response_opcode

    @classmethod
    def expected_identity(cls, request: TlRequest) -> dict[str, int]:
        return {
            "opcode": cls.expected_opcode(request),
            "size": request.size,
            "source": request.source,
        }


class ReriErrorAdapterChecker:
    """Track accepted TL obligations and compare with independent expected data.

    The checker never reads live DUT pins to construct expected data. Callers
    pass an immutable ``CycleSnapshot`` captured by the monitor and, where an
    oracle is available, an independently supplied ``TlExpectedResponse``.
    """

    def __init__(self) -> None:
        self.scoreboard = Scoreboard("reri_error_adapter.tl")
        self._offered = 0
        self._accepted = 0
        self._responses_observed = 0
        self._completed = 0
        self._checked_responses = 0
        self._outstanding: Deque[tuple[TlRequest, int]] = deque()

    @property
    def status(self) -> CheckerStatus:
        return CheckerStatus(
            offered=self._offered,
            accepted=self._accepted,
            responses_observed=self._responses_observed,
            completed=self._completed,
            outstanding=len(self._outstanding),
            checked_responses=self._checked_responses,
        )

    def _check_request_encoding(
        self,
        snapshot: CycleSnapshot,
        request: TlRequest,
    ) -> None:
        actual = {
            "a_valid": snapshot.tl.a_valid,
            "opcode": snapshot.tl.a_opcode,
            "size": snapshot.tl.a_size,
            "source": snapshot.tl.a_source,
            "address": snapshot.tl.a_address,
            "mask": snapshot.tl.a_mask,
            "data": snapshot.tl.a_data,
            "d_ready": snapshot.tl.d_ready,
        }
        expected = {
            "a_valid": 1,
            "opcode": request.opcode,
            "size": request.size,
            "source": request.source,
            "address": request.address,
            "mask": request.mask,
            "data": request.data,
            "d_ready": request.d_ready,
        }
        self.scoreboard.check(expected=expected, actual=actual)

    def _check_accept_relation(
        self,
        snapshot: CycleSnapshot,
        request: TlRequest,
    ) -> None:
        # R-TL-CHANNEL candidate property: a_ready mirrors the driven d_ready.
        self.scoreboard.check(
            expected={"a_ready": request.d_ready},
            actual={"a_ready": snapshot.tl.a_ready},
        )

    def _check_response(
        self,
        expected: TlExpectedResponse,
        actual: TlResponse,
        *,
        compare_data: bool,
    ) -> None:
        expected_fields = {
            "opcode": expected.opcode,
            "size": expected.size,
            "source": expected.source,
        }
        actual_fields = {
            "opcode": actual.opcode,
            "size": actual.size,
            "source": actual.source,
        }
        if compare_data:
            expected_fields["data"] = expected.data
            actual_fields["data"] = actual.data
        self.scoreboard.check(expected=expected_fields, actual=actual_fields)

    def _check_response_identity(
        self,
        request: TlRequest,
        response: TlResponse,
    ) -> None:
        self.scoreboard.check(
            expected=ReriErrorAdapterResponseOracle.expected_identity(request),
            actual={
                "opcode": response.opcode,
                "size": response.size,
                "source": response.source,
            },
        )

    def observe(
        self,
        snapshot: CycleSnapshot,
        *,
        offered_request: TlRequest | None = None,
        expected_response: TlExpectedResponse | None = None,
        require_completion: bool = False,
        require_response_offer: bool = False,
    ) -> None:
        """Consume one same-edge snapshot and update all per-cycle obligations."""

        if offered_request is not None:
            if not isinstance(offered_request, TlRequest):
                raise EnvironmentCheckError(
                    "offered_request must be TlRequest, got "
                    f"{type(offered_request).__name__}"
                )
            self._check_request_encoding(snapshot, offered_request)
            self._check_accept_relation(snapshot, offered_request)
            if require_response_offer and not snapshot.tl.response_observed:
                raise EnvironmentCheckError(
                    "offered TL request did not produce a D response at cycle "
                    f"{snapshot.sequence}"
                )
        if expected_response is not None and not isinstance(
            expected_response, TlExpectedResponse
        ):
            raise EnvironmentCheckError(
                "expected_response must be TlExpectedResponse, got "
                f"{type(expected_response).__name__}"
            )

        if snapshot.tl.offered:
            self._offered += 1
        if snapshot.tl.response_observed:
            self._responses_observed += 1
        if snapshot.tl.accepted:
            self._accepted += 1
            self._outstanding.append(
                (snapshot.tl.request(), snapshot.sequence)
            )

        if snapshot.tl.completed:
            if not self._outstanding:
                raise EnvironmentCheckError(
                    "unexpected TL completion at cycle "
                    f"{snapshot.sequence}: no accepted request is outstanding"
                )
            request, accepted_sequence = self._outstanding.popleft()
            response = snapshot.tl.response()
            self._check_response_identity(request, response)
            if expected_response is not None:
                self._check_response(
                    expected_response,
                    response,
                    compare_data=request.is_read,
                )
                self._checked_responses += 1
            self._completed += 1
            _ = accepted_sequence
        elif snapshot.tl.response_observed and offered_request is not None:
            # The response is visible before completion; check its independent
            # identity property without treating it as a settled transaction.
            self._check_response_identity(offered_request, snapshot.tl.response())

        if expected_response is not None and not snapshot.tl.completed:
            raise EnvironmentCheckError(
                "expected TL completion was not observed at cycle "
                f"{snapshot.sequence}"
            )

        if require_completion and not snapshot.tl.completed:
            raise EnvironmentCheckError(
                f"TL request did not complete at cycle {snapshot.sequence}"
            )

    def finish(self) -> CheckerStatus:
        """Seal the ledger without resetting, injecting, or fabricating responses."""

        status = self.status
        if self._outstanding:
            request, sequence = self._outstanding[0]
            raise EnvironmentCheckError(
                f"{len(self._outstanding)} accepted TL request(s) remain outstanding; "
                f"first source={request.source} accepted_at_cycle={sequence}"
            )
        return status


class ModelPropertyError(AssertionError):
    """An independent property rejected an observed model result."""


class ReriErrorAdapterModelOracle:
    """Elementary model properties that can be checked without DUT history."""

    @staticmethod
    def check_ce_count_update(
        *,
        current_count: int,
        current_overflow: int | bool,
        enabled: int | bool,
        observed_count: int,
        observed_overflow: int | bool,
    ) -> tuple[int, int]:
        """Reject an incorrect wrapping or non-saturating CE-count result."""

        expected_count, overflow_event = saturating_ce_count(
            current_count,
            bool(enabled),
        )
        expected_overflow = int(bool(current_overflow) or overflow_event)
        if (
            observed_count != expected_count
            or int(bool(observed_overflow)) != expected_overflow
        ):
            raise ModelPropertyError(
                "CE saturation property mismatch (basis=inferred_requirement, "
                "R-ERR-COUNT): "
                f"current=0x{current_count:04x}, enabled={int(bool(enabled))}, "
                f"expected=(count=0x{expected_count:04x}, "
                f"overflow={expected_overflow}), "
                f"observed=(count=0x{observed_count:04x}, "
                f"overflow={int(bool(observed_overflow))})"
            )
        return expected_count, expected_overflow


class ReriErrorAdapterModelChecker:
    """Compare same-edge snapshots with predictions from explicit inputs only.

    ``request`` and ``error_events`` are the planned stimuli.  They are checked
    against the captured input pins before the model advances, so a wiring or
    driver error cannot be mistaken for a DUT mismatch.  Expected outputs and
    the next state are produced solely by ``ReriErrorAdapterReferenceModel``.
    """

    def __init__(
        self,
        model: ReriErrorAdapterReferenceModel | None = None,
    ) -> None:
        if model is not None and not isinstance(
            model, ReriErrorAdapterReferenceModel
        ):
            raise TypeError(
                "model must be ReriErrorAdapterReferenceModel, got "
                f"{type(model).__name__}"
            )
        self.model = model or ReriErrorAdapterReferenceModel()
        self.scoreboard = Scoreboard("reri_error_adapter.reference_model")
        self._observations = 0

    @property
    def observations(self) -> int:
        return self._observations

    def _check_tl_inputs(
        self,
        snapshot: CycleSnapshot,
        request: TlRequest | None,
    ) -> None:
        if request is None:
            self.scoreboard.check(
                expected={"a_valid": 0},
                actual={"a_valid": snapshot.tl.a_valid},
            )
            return
        expected = {
            "a_valid": 1,
            "opcode": request.opcode,
            "size": request.size,
            "source": request.source,
            "address": request.address,
            "mask": request.mask,
            "data": request.data,
            "d_ready": request.d_ready,
        }
        actual = {
            "a_valid": snapshot.tl.a_valid,
            "opcode": snapshot.tl.a_opcode,
            "size": snapshot.tl.a_size,
            "source": snapshot.tl.a_source,
            "address": snapshot.tl.a_address,
            "mask": snapshot.tl.a_mask,
            "data": snapshot.tl.a_data,
            "d_ready": snapshot.tl.d_ready,
        }
        self.scoreboard.check(expected=expected, actual=actual)

    def _check_error_inputs(
        self,
        snapshot: CycleSnapshot,
        events: tuple,
    ) -> None:
        by_source = {event.source: event for event in events}
        for source in range(4):
            event = by_source.get(source)
            captured = snapshot.errors[source]
            if event is None:
                expected = {"valid": 0}
                actual = {"valid": captured.valid}
            else:
                expected = {
                    "valid": 1,
                    "paddr": event.paddr,
                    "severity": event.severity,
                    "error_source": event.error_source,
                }
                actual = {
                    "valid": captured.valid,
                    "paddr": captured.paddr,
                    "severity": captured.severity,
                    "error_source": captured.error_source,
                }
            self.scoreboard.check(expected=expected, actual=actual)

    def observe(
        self,
        snapshot: CycleSnapshot,
        *,
        request: TlRequest | None = None,
        error_events: tuple = (),
    ) -> ModelPrediction:
        """Validate one planned cycle and return its independent prediction."""

        if not isinstance(snapshot, CycleSnapshot):
            raise TypeError(
                f"snapshot must be CycleSnapshot, got {type(snapshot).__name__}"
            )
        events = tuple(error_events)
        self._check_tl_inputs(snapshot, request)
        self._check_error_inputs(snapshot, events)
        prediction = self.model.step(
            request=request,
            error_events=events,
        )

        expected = {
            "a_ready": prediction.a_ready,
            "d_valid": prediction.d_valid,
            "nmi": prediction.nmi,
            "extern_interrupt": prediction.extern_interrupt,
        }
        actual = {
            "a_ready": snapshot.tl.a_ready,
            "d_valid": snapshot.tl.d_valid,
            "nmi": snapshot.nmi,
            "extern_interrupt": snapshot.extern_interrupt,
        }
        if prediction.d_valid:
            expected.update(
                {
                    "d_opcode": prediction.response_opcode,
                    "d_size": prediction.response_size,
                    "d_source": prediction.response_source,
                }
            )
            actual.update(
                {
                    "d_opcode": snapshot.tl.d_opcode,
                    "d_size": snapshot.tl.d_size,
                    "d_source": snapshot.tl.d_source,
                }
            )
            if request is not None and request.is_read:
                expected["d_data"] = prediction.response_data
                actual["d_data"] = snapshot.tl.d_data
        self.scoreboard.check(expected=expected, actual=actual)
        self._observations += 1
        return prediction

    def check_read(self, address: int, actual_data: int) -> int:
        """Compare a later CSR read against state derived from prior history."""

        expected = self.model.read(address)
        self.scoreboard.check(
            expected={"data": expected},
            actual={"data": actual_data},
        )
        return expected


__all__ = [
    "CheckerStatus",
    "EnvironmentCheckError",
    "ModelPropertyError",
    "ReriErrorAdapterChecker",
    "ReriErrorAdapterModelChecker",
    "ReriErrorAdapterModelOracle",
    "ReriErrorAdapterResponseOracle",
]
