"""Independent checker, identity ledger and coverage sampling for InstrUncacheBuffer.

Expected values come only from the accepted input history (an independent FIFO
built from `env` transactions), never from DUT internals or actual outputs.
Every `DriveStable(clock)` snapshot is processed in one path:

1. verify reset state, readiness properties and input stimulus identity;
2. update independent A/D FIFOs in the same cycle (deliver before accept);
3. compare each output payload with Toffee `Scoreboard.check`;
4. sample monitor-based functional coverage only after the comparison.

Per-channel ledgers record offered, accepted, completed, cancelled and
outstanding identities.  `assert_conservation()` fails on any unaccounted
identity, unmatched expectation or unresolved hold.
"""

from collections import deque
from dataclasses import dataclass
from typing import Any

from toffee import Scoreboard

import coverage as cov
from transactions import (
    ADelivery,
    AExpectation,
    AObservation,
    ARequest,
    DDelivery,
    DExpectation,
    DObservation,
    DRequest,
)


@dataclass
class _AcceptedA:
    expectation: AExpectation
    accept_tick: int
    wait_cycles: int = 0


@dataclass
class _AcceptedD:
    expectation: DExpectation
    accept_tick: int
    accept_run: int = 1


class InstrUncacheChecker:
    """Independent reference FIFO, comparators and coverage consumer."""

    def __init__(self, monitor_groups=None):
        self.a_scoreboard = Scoreboard("a_channel")
        self.d_scoreboard = Scoreboard("d_channel")
        self.groups = (
            cov.instantiate_monitor_groups()
            if monitor_groups is None
            else dict(monitor_groups)
        )
        expected_keys = set(cov.MONITOR_GROUP_DEFS)
        if set(self.groups) != expected_keys:
            raise ValueError(
                f"monitor coverage groups mismatch: missing={sorted(expected_keys - set(self.groups))}, "
                f"extra={sorted(set(self.groups) - expected_keys)}"
            )
        self.sample_counts = {key: 0 for key in expected_keys}

        # A channel ledger
        self._a_offered: dict[int, ARequest] = {}
        self._a_state: dict[int, str] = {}
        self._a_pending: deque[ARequest] = deque()
        self._a_expected: deque[_AcceptedA] = deque()
        self._a_accepted_ids: set[int] = set()
        self._a_completed: dict[int, ADelivery] = {}
        self._a_cancelled: dict[int, str] = {}
        self._a_delivery_queue: deque[ADelivery] = deque()
        self._a_delivery_count = 0
        self._a_hold: dict[str, int] | None = None
        self._a_activity_since_reset = 0

        # D channel ledger
        self._d_offered: dict[int, DRequest] = {}
        self._d_state: dict[int, str] = {}
        self._d_pending: deque[DRequest] = deque()
        self._d_expected: deque[_AcceptedD] = deque()
        self._d_accepted_ids: set[int] = set()
        self._d_completed: dict[int, DDelivery] = {}
        self._d_cancelled: dict[int, str] = {}
        self._d_delivery_queue: deque[DDelivery] = deque()
        self._d_delivery_count = 0
        self._d_activity_since_reset = 0
        self._d_last_accept_tick: int | None = None
        self._d_accept_run = 0

        self._in_reset = False
        self._post_reset_a = False
        self._post_reset_d = False
        self._reset_assert_count = 0
        self._reset_release_count = 0

        self._error: BaseException | None = None
        self._last_snapshot: Any = None
        self._cycle_count = 0

    # ------------------------------------------------------------------
    # Public ledger / transaction registration hooks
    # ------------------------------------------------------------------

    @property
    def a_delivery_queue(self) -> deque[ADelivery]:
        return self._a_delivery_queue

    @property
    def d_delivery_queue(self) -> deque[DDelivery]:
        return self._d_delivery_queue

    @property
    def last_snapshot(self) -> Any:
        return self._last_snapshot

    @property
    def cycle_count(self) -> int:
        return self._cycle_count

    def raise_if_error(self) -> None:
        if self._error is not None:
            raise self._error

    def register_offered_a(self, request: ARequest) -> None:
        if request.uid in self._a_state:
            raise AssertionError(f"duplicate A uid {request.uid}")
        self._a_offered[request.uid] = request
        self._a_state[request.uid] = "offered"
        self._a_pending.append(request)

    def register_offered_d(self, request: DRequest) -> None:
        if request.did in self._d_state:
            raise AssertionError(f"duplicate D did {request.did}")
        self._d_offered[request.did] = request
        self._d_state[request.did] = "offered"
        self._d_pending.append(request)

    def cancel_offered_a(self, uid: int, reason: str = "cancelled_before_accept") -> bool:
        if self._a_state.get(uid) != "offered":
            return False
        for index, request in enumerate(self._a_pending):
            if request.uid == uid:
                del self._a_pending[index]
                break
        self._a_state[uid] = "cancelled"
        self._a_cancelled[uid] = reason
        return True

    def cancel_offered_d(self, did: int, reason: str = "cancelled_before_accept") -> bool:
        if self._d_state.get(did) != "offered":
            return False
        for index, request in enumerate(self._d_pending):
            if request.did == did:
                del self._d_pending[index]
                break
        self._d_state[did] = "cancelled"
        self._d_cancelled[did] = reason
        return True

    # ------------------------------------------------------------------
    # Coverage and process entry
    # ------------------------------------------------------------------

    def _sample(self, key: str, payload: dict[str, Any]) -> None:
        cov.sample_snapshot(self.groups[key], payload)
        self.sample_counts[key] += 1

    def process(self, snapshot: Any) -> None:
        self._last_snapshot = snapshot
        self._cycle_count += 1
        try:
            self._process(snapshot)
        except BaseException as exc:
            if self._error is None:
                self._error = exc
            raise

    def _process(self, snapshot: Any) -> None:
        if snapshot.reset:
            if not self._in_reset:
                self._on_reset_asserted(snapshot)
            else:
                self._check_reset_controls(snapshot)
            return
        if self._in_reset:
            self._on_reset_released(snapshot)

        pre_a_inflight = len(self._a_expected)
        pre_d_inflight = len(self._d_expected)
        self._check_ready_properties(snapshot, pre_a_inflight, pre_d_inflight)
        self._check_input_stimulus_identity(snapshot)
        self._check_a_stability(snapshot)

        a_accept = snapshot.a_in_fire
        a_deliver = snapshot.a_out_fire
        d_accept = snapshot.d_in_fire
        d_deliver = snapshot.d_out_fire

        # Same cycle: compare delivered outputs before recording new accepts.
        if a_deliver:
            self._accept_a_delivery(snapshot)
        if a_accept:
            self._accept_a_input(snapshot)
        if d_deliver:
            self._accept_d_delivery(snapshot)
        if d_accept:
            self._accept_d_input(snapshot)

        self._sample(
            "a_cycle",
            cov.a_cycle_payload(
                accepted=a_accept,
                delivered=a_deliver,
                inflight=len(self._a_expected),
                ready=bool(snapshot.a_in_ready),
            ),
        )
        self._sample(
            "d_cycle",
            cov.d_cycle_payload(
                accepted=d_accept,
                delivered=d_deliver,
                inflight=len(self._d_expected),
            ),
        )

    # ------------------------------------------------------------------
    # Reset handling
    # ------------------------------------------------------------------

    def _reset_controls_ok(self, snapshot: Any) -> bool:
        return (
            snapshot.a_out_valid == 0
            and snapshot.d_out_valid == 0
            and snapshot.a_in_ready == 1
            and snapshot.d_in_ready == 1
        )

    def _check_reset_controls(self, snapshot: Any) -> None:
        if not self._reset_controls_ok(snapshot):
            raise AssertionError(
                f"R-RESET-STATE violation at tick {snapshot.tick}: reset asserted but "
                f"auto_out_a_valid={snapshot.a_out_valid}, auto_in_d_valid={snapshot.d_out_valid}, "
                f"auto_in_a_ready={snapshot.a_in_ready}, auto_out_d_ready={snapshot.d_in_ready}; "
                "expected 0, 0, 1, 1"
            )

    def _cancel_inflight_for_reset(self) -> None:
        for item in self._a_expected:
            uid = item.expectation.uid
            if self._a_state.get(uid) == "accepted":
                self._a_state[uid] = "cancelled"
                self._a_cancelled[uid] = "reset"
        self._a_expected.clear()
        for request in self._a_pending:
            uid = request.uid
            if self._a_state.get(uid) == "offered":
                self._a_state[uid] = "cancelled"
                self._a_cancelled[uid] = "reset"
        self._a_pending.clear()
        for item in self._d_expected:
            did = item.expectation.did
            if self._d_state.get(did) == "accepted":
                self._d_state[did] = "cancelled"
                self._d_cancelled[did] = "reset"
        self._d_expected.clear()
        for request in self._d_pending:
            did = request.did
            if self._d_state.get(did) == "offered":
                self._d_state[did] = "cancelled"
                self._d_cancelled[did] = "reset"
        self._d_pending.clear()
        self._a_hold = None
        self._d_last_accept_tick = None
        self._d_accept_run = 0

    def _on_reset_asserted(self, snapshot: Any) -> None:
        pre_a = len(self._a_expected)
        pre_d = len(self._d_expected)
        controls_ok = self._reset_controls_ok(snapshot)
        # Sample the real observed control outcome (0 is unmatched, not a hit).
        self._sample(
            "reset_state",
            cov.reset_payload(
                phase="asserted",
                a_occupancy=pre_a,
                d_occupancy=pre_d,
                controls_ok=controls_ok,
            ),
        )
        self._check_reset_controls(snapshot)
        self._cancel_inflight_for_reset()
        self._in_reset = True
        self._a_activity_since_reset = 0
        self._d_activity_since_reset = 0
        self._reset_assert_count += 1

    def _on_reset_released(self, snapshot: Any) -> None:
        controls_ok = self._reset_controls_ok(snapshot)
        self._sample(
            "reset_state",
            cov.reset_payload(
                phase="released",
                a_occupancy=len(self._a_expected),
                d_occupancy=len(self._d_expected),
                controls_ok=controls_ok,
            ),
        )
        self._check_reset_controls(snapshot)
        self._in_reset = False
        self._post_reset_a = True
        self._post_reset_d = True
        self._reset_release_count += 1

    # ------------------------------------------------------------------
    # Properties and stimulus identity
    # ------------------------------------------------------------------

    def _check_ready_properties(
        self, snapshot: Any, pre_a_inflight: int, pre_d_inflight: int
    ) -> None:
        if snapshot.d_in_ready != 1:
            raise AssertionError(
                f"R-D-READY violation at tick {snapshot.tick}: "
                f"auto_out_d_ready={snapshot.d_in_ready}, expected constant 1"
            )
        if pre_d_inflight > 2:
            raise AssertionError(
                f"R-D-READY capacity violation at tick {snapshot.tick}: "
                f"independent D in-flight count {pre_d_inflight} exceeds inferred reachable maximum 2"
            )
        if pre_a_inflight > 4:
            raise AssertionError(
                f"R-A-BACKPRESSURE capacity violation at tick {snapshot.tick}: "
                f"independent A in-flight count {pre_a_inflight} exceeds inferred capacity 4"
            )
        if pre_a_inflight == 0 and snapshot.a_in_ready != 1:
            raise AssertionError(
                f"R-A-BACKPRESSURE violation at tick {snapshot.tick}: "
                "auto_in_a_ready=0 while independent A in-flight is empty"
            )
        if pre_a_inflight == 4 and snapshot.a_in_ready != 0:
            raise AssertionError(
                f"R-A-BACKPRESSURE capacity violation at tick {snapshot.tick}: "
                "auto_in_a_ready=1 while 4 accepted A items are outstanding"
            )

    def _check_input_stimulus_identity(self, snapshot: Any) -> None:
        if snapshot.a_in_valid:
            if not self._a_pending:
                raise AssertionError(
                    f"tick {snapshot.tick}: auto_in_a_valid=1 with no offered A request"
                )
            request = self._a_pending[0]
            actual = (
                snapshot.a_in_address,
                snapshot.a_in_nc,
                snapshot.a_in_mm,
            )
            expected = (
                request.address,
                request.user_memPageType_NC,
                request.user_memBackType_MM,
            )
            if actual != expected:
                raise AssertionError(
                    f"tick {snapshot.tick}: auto_in_a driven payload {actual} does not match "
                    f"offered uid={request.uid} fields {expected}"
                )
        if snapshot.d_in_valid:
            if not self._d_pending:
                raise AssertionError(
                    f"tick {snapshot.tick}: auto_out_d_valid=1 with no offered D response"
                )
            request = self._d_pending[0]
            actual = (
                snapshot.d_in_opcode,
                snapshot.d_in_param,
                snapshot.d_in_size,
                snapshot.d_in_source,
                snapshot.d_in_sink,
                snapshot.d_in_denied,
                snapshot.d_in_data,
                snapshot.d_in_corrupt,
            )
            expected = (
                request.opcode,
                request.param,
                request.size,
                request.source,
                request.sink,
                request.denied,
                request.data,
                request.corrupt,
            )
            if actual != expected:
                raise AssertionError(
                    f"tick {snapshot.tick}: auto_out_d driven payload {actual} does not match "
                    f"offered did={request.did} fields {expected}"
                )

    def _a_output_payload(self, snapshot: Any) -> dict[str, int]:
        return {
            "address": snapshot.a_out_address,
            "user_memPageType_NC": snapshot.a_out_nc,
            "user_memBackType_MM": snapshot.a_out_mm,
            "param": snapshot.a_out_param,
            "corrupt": snapshot.a_out_corrupt,
        }

    def _check_a_stability(self, snapshot: Any) -> None:
        payload = self._a_output_payload(snapshot)
        if self._a_hold is not None:
            if snapshot.a_out_valid != 1:
                raise AssertionError(
                    f"R-A-STABLE violation at tick {snapshot.tick}: "
                    "auto_out_a_valid dropped while waiting for ready"
                )
            if payload != self._a_hold:
                raise AssertionError(
                    f"R-A-STABLE violation at tick {snapshot.tick}: A output payload changed "
                    f"while valid && !ready: held={self._a_hold}, now={payload}"
                )
        if snapshot.a_out_valid == 1:
            if not self._a_expected:
                raise AssertionError(
                    f"tick {snapshot.tick}: auto_out_a_valid=1 with no accepted A expectation"
                )
            if snapshot.a_out_ready == 0:
                if self._a_hold is None:
                    self._a_hold = dict(payload)
                self._a_expected[0].wait_cycles += 1

    # ------------------------------------------------------------------
    # A channel processing
    # ------------------------------------------------------------------

    def _accept_a_input(self, snapshot: Any) -> None:
        if not self._a_pending:
            raise AssertionError(
                f"tick {snapshot.tick}: A input handshake with no offered request"
            )
        request = self._a_pending.popleft()
        if self._a_state.get(request.uid) != "offered":
            raise AssertionError(
                f"tick {snapshot.tick}: offered A uid={request.uid} is in state "
                f"{self._a_state.get(request.uid)!r}"
            )
        expectation = request.expectation()
        self._a_expected.append(
            _AcceptedA(expectation=expectation, accept_tick=snapshot.tick)
        )
        self._a_state[request.uid] = "accepted"
        self._a_accepted_ids.add(request.uid)
        self._a_activity_since_reset += 1

    def _accept_a_delivery(self, snapshot: Any) -> ADelivery:
        if not self._a_expected:
            raise AssertionError(
                f"tick {snapshot.tick}: A delivery with no accepted expectation"
            )
        item = self._a_expected.popleft()
        expectation = item.expectation
        observation = AObservation(
            address=snapshot.a_out_address,
            user_memPageType_NC=snapshot.a_out_nc,
            user_memBackType_MM=snapshot.a_out_mm,
            param=snapshot.a_out_param,
            corrupt=snapshot.a_out_corrupt,
        )
        self.a_scoreboard.check(
            expected=expectation.payload(), actual=observation.payload()
        )
        delta = snapshot.tick - item.accept_tick
        if delta < 0 or delta % 2:
            raise AssertionError(
                f"tick {snapshot.tick}: invalid A latency tick delta {delta} "
                f"for uid={expectation.uid}"
            )
        latency_cycles = delta // 2
        if latency_cycles < 2:
            raise AssertionError(
                f"R-A-ORDER timing violation at tick {snapshot.tick}: "
                f"A delivery latency {latency_cycles} < inferred minimum 2 cycles "
                f"(uid={expectation.uid})"
            )
        self._a_delivery_count += 1
        delivery = ADelivery(
            uid=expectation.uid,
            address=observation.address,
            user_memPageType_NC=observation.user_memPageType_NC,
            user_memBackType_MM=observation.user_memBackType_MM,
            param=observation.param,
            corrupt=observation.corrupt,
            tick=snapshot.tick,
            latency_cycles=latency_cycles,
            wait_cycles=item.wait_cycles,
            delivery_count=self._a_delivery_count,
        )
        self._a_completed[expectation.uid] = delivery
        self._a_state[expectation.uid] = "completed"
        self._a_delivery_queue.append(delivery)
        self._a_activity_since_reset += 1
        self._a_hold = None
        self._sample(
            "a_delivery",
            cov.a_delivery_payload(
                address=observation.address,
                user_nc=observation.user_memPageType_NC,
                user_mm=observation.user_memBackType_MM,
                param=observation.param,
                corrupt=observation.corrupt,
                wait_cycles=item.wait_cycles,
                latency_cycles=latency_cycles,
                delivery_count=self._a_delivery_count,
            ),
        )
        if self._post_reset_a:
            self._sample("reset_recovery", cov.reset_recovery_payload(channel="a"))
            self._post_reset_a = False
        return delivery

    # ------------------------------------------------------------------
    # D channel processing
    # ------------------------------------------------------------------

    def _accept_d_input(self, snapshot: Any) -> None:
        if not self._d_pending:
            raise AssertionError(
                f"tick {snapshot.tick}: D input handshake with no offered response"
            )
        request = self._d_pending.popleft()
        if self._d_state.get(request.did) != "offered":
            raise AssertionError(
                f"tick {snapshot.tick}: offered D did={request.did} is in state "
                f"{self._d_state.get(request.did)!r}"
            )
        if (
            self._d_last_accept_tick is not None
            and snapshot.tick - self._d_last_accept_tick == 2
        ):
            self._d_accept_run += 1
        else:
            self._d_accept_run = 1
        self._d_last_accept_tick = snapshot.tick
        expectation = request.expectation()
        self._d_expected.append(
            _AcceptedD(
                expectation=expectation,
                accept_tick=snapshot.tick,
                accept_run=self._d_accept_run,
            )
        )
        self._d_state[request.did] = "accepted"
        self._d_accepted_ids.add(request.did)
        self._d_activity_since_reset += 1

    def _accept_d_delivery(self, snapshot: Any) -> DDelivery:
        if not self._d_expected:
            raise AssertionError(
                f"tick {snapshot.tick}: auto_in_d_valid=1 with no accepted D expectation"
            )
        item = self._d_expected.popleft()
        expectation = item.expectation
        observation = DObservation(
            source=snapshot.d_out_source,
            denied=snapshot.d_out_denied,
            data=snapshot.d_out_data,
            corrupt=snapshot.d_out_corrupt,
        )
        self.d_scoreboard.check(
            expected=expectation.payload(), actual=observation.payload()
        )
        delta = snapshot.tick - item.accept_tick
        if delta < 0 or delta % 2:
            raise AssertionError(
                f"tick {snapshot.tick}: invalid D latency tick delta {delta} "
                f"for did={expectation.did}"
            )
        latency_cycles = delta // 2
        if latency_cycles < 2:
            raise AssertionError(
                f"R-D-ORDER timing violation at tick {snapshot.tick}: "
                f"D delivery latency {latency_cycles} < inferred minimum 2 cycles "
                f"(did={expectation.did})"
            )
        self._d_delivery_count += 1
        delivery = DDelivery(
            did=expectation.did,
            source=observation.source,
            denied=observation.denied,
            data=observation.data,
            corrupt=observation.corrupt,
            tick=snapshot.tick,
            latency_cycles=latency_cycles,
            accept_run=item.accept_run,
            delivery_count=self._d_delivery_count,
        )
        self._d_completed[expectation.did] = delivery
        self._d_state[expectation.did] = "completed"
        self._d_delivery_queue.append(delivery)
        self._d_activity_since_reset += 1
        self._sample(
            "d_delivery",
            cov.d_delivery_payload(
                source=observation.source,
                denied=observation.denied,
                corrupt=observation.corrupt,
                data=observation.data,
                delivery_count=self._d_delivery_count,
                accept_run=item.accept_run,
                latency_cycles=latency_cycles,
            ),
        )
        if self._post_reset_d:
            self._sample("reset_recovery", cov.reset_recovery_payload(channel="d"))
            self._post_reset_d = False
        return delivery

    # ------------------------------------------------------------------
    # Channel independence and conservation
    # ------------------------------------------------------------------

    def sample_channel_indep(self, mode: str) -> None:
        """Sample the channel-independence mode after both FIFOs checked traffic."""

        self.raise_if_error()
        if self._a_activity_since_reset <= 0 or self._d_activity_since_reset <= 0:
            raise AssertionError(
                "channel independence requires observed A and D traffic since reset"
            )
        self._sample("channel_indep", cov.channel_indep_payload(mode=mode))

    def _channel_counts(
        self,
        offered: dict[int, Any],
        state: dict[int, str],
        accepted_ids: set[int],
        completed: dict[int, Any],
        cancelled: dict[int, str],
        pending: deque[Any],
        expected: deque[Any],
    ) -> dict[str, int]:
        return {
            "offered": len(offered),
            "accepted": len(accepted_ids),
            "completed": len(completed),
            "cancelled": len(cancelled),
            "outstanding": sum(
                1 for value in state.values() if value in {"offered", "accepted"}
            ),
            "pending_offers": len(pending),
            "pending_expected": len(expected),
        }

    def counts(self) -> dict[str, dict[str, int]]:
        return {
            "a": self._channel_counts(
                self._a_offered,
                self._a_state,
                self._a_accepted_ids,
                self._a_completed,
                self._a_cancelled,
                self._a_pending,
                self._a_expected,
            ),
            "d": self._channel_counts(
                self._d_offered,
                self._d_state,
                self._d_accepted_ids,
                self._d_completed,
                self._d_cancelled,
                self._d_pending,
                self._d_expected,
            ),
        }

    def assert_conservation(self) -> None:
        """Fail unless every offered identity is completed or cancelled."""

        self.raise_if_error()
        for channel, data in (
            (
                "A",
                (
                    self._a_offered,
                    self._a_state,
                    self._a_completed,
                    self._a_cancelled,
                    self._a_pending,
                    self._a_expected,
                    self.a_scoreboard,
                ),
            ),
            (
                "D",
                (
                    self._d_offered,
                    self._d_state,
                    self._d_completed,
                    self._d_cancelled,
                    self._d_pending,
                    self._d_expected,
                    self.d_scoreboard,
                ),
            ),
        ):
            offered, state, completed, cancelled, pending, expected, board = data
            unresolved = sorted(
                uid for uid, value in state.items() if value in {"offered", "accepted"}
            )
            if unresolved:
                raise AssertionError(
                    f"{channel} channel has unresolved identities {unresolved}; "
                    f"counts={self.counts()[channel.lower()]}"
                )
            if pending:
                raise AssertionError(
                    f"{channel} channel still has {len(pending)} pending offered requests"
                )
            if expected:
                raise AssertionError(
                    f"{channel} channel still has {len(expected)} accepted expectations"
                )
            if len(offered) != len(completed) + len(cancelled):
                raise AssertionError(
                    f"{channel} channel conservation failed: offered={len(offered)} "
                    f"completed={len(completed)} cancelled={len(cancelled)}"
                )
            status = board.status
            if status.failed:
                raise AssertionError(
                    f"{channel} scoreboard {board.name} recorded {status.failed} failed comparisons"
                )
            if status.checked != len(completed):
                raise AssertionError(
                    f"{channel} scoreboard checked={status.checked} but completed={len(completed)}"
                )
        if self._a_hold is not None:
            raise AssertionError(
                "A output remains in valid&&!ready hold state at finish"
            )

    @staticmethod
    def _status_dict(status: Any) -> dict[str, Any]:
        return {
            "name": status.name,
            "mode": getattr(status.mode, "value", status.mode),
            "submitted": status.submitted,
            "accepted": status.accepted,
            "observed": status.observed,
            "checked": status.checked,
            "passed": status.passed,
            "failed": status.failed,
            "pending": status.pending,
            "processing": status.processing,
            "completed": status.completed,
            "cancelled": status.cancelled,
            "unmatched_requests": status.unmatched_requests,
            "unmatched_observations": status.unmatched_observations,
            "first_failure": (
                None if status.first_failure is None else repr(status.first_failure)
            ),
        }

    def summary(self) -> dict[str, Any]:
        return {
            "counts": self.counts(),
            "a_scoreboard": self._status_dict(self.a_scoreboard.status),
            "d_scoreboard": self._status_dict(self.d_scoreboard.status),
            "cycles": self._cycle_count,
            "reset_asserted": self._reset_assert_count,
            "reset_released": self._reset_release_count,
            "sample_counts": dict(self.sample_counts),
        }
