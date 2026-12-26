"""Independent checker over immutable PhysicalStoreQueue monitor snapshots.

The checker consumes only the immutable snapshot produced by the environment
monitor (the single monitor consumer path).  It never reads DUT internal state.
Expected values and obligations are derived from the public input history and
the interface contract in the design/verification specifications:

* PSQ-IFACE-001: Decoupled output transfers happen only on valid&&ready and
  hold valid plus the whole payload while ready=0; Valid-only inputs have no
  ready obligation.
* PSQ-FORWARD-001: each lane query launched by s0Req at cycle T has its
  s2Resp at T+2 unless s1Kill at T+1 cancels it; no unsolicited response.
* PSQ-RESET-001: reset cancels outstanding obligations; after reset is seen,
  the startup unknown window is not treated as a completed transaction.

Open items in the design specification (for example forward alias semantics,
special completion identity ordering and missing Uncache error fields) are not
fabricated here; this checker records the public event ledger for later model
and scenario stages and enforces only the contract properties above.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Mapping

from toffee.data import LogicValue
from toffee.scoreboard import Scoreboard

from env.bundle import (
    BundleSample,
    CHANNEL_SPECS_BY_NAME,
    ChannelSample,
    INPUT,
    OUTPUT,
    PortSpec,
)
from env.monitor import PhysicalStoreQueueSnapshot


class CheckerError(AssertionError):
    """Base error for independent snapshot comparison failures."""


class CheckerContractError(CheckerError):
    """A public protocol or snapshot-shape contract was violated."""


class CheckerIncompleteError(CheckerError):
    """Outstanding obligations remained at checker finish."""


@dataclass(frozen=True)
class DecoupledOutputContract:
    channel: str
    valid_field: str
    ready_field: str
    payload_fields: tuple[str, ...]


OUTPUT_DECOUPLED: tuple[DecoupledOutputContract, ...] = (
    DecoupledOutputContract(
        "sbuffer_req_0", "valid", "ready", ("vaddr", "data", "mask", "addr", "wline")
    ),
    DecoupledOutputContract(
        "sbuffer_req_1", "valid", "ready", ("vaddr", "data", "mask", "addr", "wline")
    ),
    DecoupledOutputContract(
        "dcache", "req_valid", "req_ready", ("req_opcode", "req_address")
    ),
    DecoupledOutputContract(
        "uncache",
        "req_valid",
        "req_ready",
        (
            "req_robIdx_flag",
            "req_robIdx_value",
            "req_robIdx_isFormer",
            "req_addr",
            "req_vaddr",
            "req_data",
            "req_mask",
            "req_id",
            "req_nc",
            "req_memBackTypeMM",
        ),
    ),
    DecoupledOutputContract(
        "writeback",
        "valid",
        "ready",
        (
            "robIdx_flag",
            "robIdx_value",
            "robIdx_isFormer",
            "exceptionVec_19",
            "exceptionVec_7",
            "debugInfo_isMMIO",
            "debugInfo_isNCIO",
        ),
    ),
)

INPUT_READY_VALID: tuple[tuple[str, str, str], ...] = (
    ("unalign_queue_req_0", "valid", "ready"),
    ("unalign_queue_req_1", "valid", "ready"),
)

FORWARD_LANES = (0, 1, 2)


def _compare_exact(expected: Any, actual: Any) -> None:
    if expected != actual:
        raise AssertionError(f"expected={expected!r} actual={actual!r}")


def _known_int(value: LogicValue, path: str) -> int:
    if not isinstance(value, LogicValue):
        raise CheckerContractError(
            f"snapshot field {path} is {type(value).__name__}, expected LogicValue"
        )
    if not value.is_known:
        raise CheckerContractError(
            f"snapshot field {path} has unknown bits value={value.value} "
            f"x_mask={value.x_mask}"
        )
    return int(value.value)


class PhysicalStoreQueueChecker:
    """Independent snapshot checker and public event ledger."""

    def __init__(
        self,
        *,
        name: str = "psq_checker",
        require_reset: bool = True,
        check_reset_outputs: bool = True,
        startup_window_cycles: int = 2,
        history_limit: int | None = 8192,
    ):
        self.name = name
        self.require_reset = require_reset
        self.check_reset_outputs = check_reset_outputs
        self.startup_window_cycles = startup_window_cycles
        self.history_limit = history_limit
        self._scoreboard = Scoreboard(f"{name}.compare", compare=_compare_exact)
        self._cycle = 0
        self._last_tick: int | None = None
        self._reset_seen = False
        self._reset_edges = 0
        self._post_reset_cycles = 0
        self._prev_snapshot: PhysicalStoreQueueSnapshot | None = None
        self._prev_reset = False
        self._hold_obligations: dict[str, tuple[int, dict[str, int]]] = {}
        self._forward_pending: dict[int, dict[str, Any]] = {}
        self._forward_due: dict[tuple[int, int], dict[str, Any]] = {}
        self._offered = Counter()
        self._accepted = Counter()
        self._fired = Counter()
        self._first_response: dict[str, dict[str, Any]] = {}
        self._events: list[dict[str, Any]] = []
        self._snapshot_count = 0

    # ------------------------------------------------------------------
    # Snapshot shape / immutable value helpers
    # ------------------------------------------------------------------
    def _validate_snapshot_shape(self, snapshot: PhysicalStoreQueueSnapshot) -> None:
        sample = getattr(snapshot, "sample", None)
        if not isinstance(sample, BundleSample):
            raise CheckerContractError("snapshot has no BundleSample payload")
        expected_channels = set(CHANNEL_SPECS_BY_NAME)
        actual_channels = set(sample.channels)
        missing = sorted(expected_channels - actual_channels)
        extra = sorted(actual_channels - expected_channels)
        if missing or extra:
            raise CheckerContractError(
                f"snapshot channel mismatch: missing={missing}, extra={extra}"
            )
        for name, spec in CHANNEL_SPECS_BY_NAME.items():
            channel = sample.channels[name]
            if not isinstance(channel, ChannelSample):
                raise CheckerContractError(
                    f"snapshot channel {name!r} is not a ChannelSample"
                )
            expected_in = set(spec.input_fields)
            expected_out = set(spec.output_fields)
            actual_in = set(channel.inputs)
            actual_out = set(channel.outputs)
            if actual_in != expected_in or actual_out != expected_out:
                raise CheckerContractError(
                    f"snapshot channel {name!r} field mismatch: "
                    f"inputs_missing={sorted(expected_in - actual_in)} "
                    f"inputs_extra={sorted(actual_in - expected_in)} "
                    f"outputs_missing={sorted(expected_out - actual_out)} "
                    f"outputs_extra={sorted(actual_out - expected_out)}"
                )

    def _input_int(self, snapshot: PhysicalStoreQueueSnapshot, channel: str, field: str) -> int:
        return _known_int(snapshot.input(channel, field), f"{channel}.{field}")

    def _output_int(self, snapshot: PhysicalStoreQueueSnapshot, channel: str, field: str) -> int:
        return _known_int(snapshot.output(channel, field), f"{channel}.{field}")

    def _output_payload(
        self,
        snapshot: PhysicalStoreQueueSnapshot,
        contract: DecoupledOutputContract,
    ) -> dict[str, int]:
        return {
            field: self._output_int(snapshot, contract.channel, field)
            for field in contract.payload_fields
        }

    def _record_event(self, kind: str, **fields: Any) -> None:
        event = {"cycle": self._cycle, "kind": kind}
        event.update(fields)
        self._events.append(event)
        if self.history_limit is not None and len(self._events) > self.history_limit:
            del self._events[: len(self._events) - self.history_limit]

    # ------------------------------------------------------------------
    # Main single consumption path
    # ------------------------------------------------------------------
    def observe(self, snapshot: PhysicalStoreQueueSnapshot) -> None:
        """Consume one immutable rising-edge snapshot and update obligations."""
        self._validate_snapshot_shape(snapshot)
        self._cycle += 1
        self._snapshot_count += 1
        tick = int(snapshot.tick)
        if self._last_tick is not None and tick < self._last_tick:
            raise CheckerContractError(
                f"snapshot tick moved backwards: previous={self._last_tick}, current={tick}"
            )
        self._last_tick = tick

        reset = self._input_int(snapshot, "reset", "reset")
        if reset:
            self._reset_seen = True
            if not self._prev_reset:
                self._reset_edges += 1
                self._record_event("reset_assert", tick=tick)
            self._clear_obligations()
            self._post_reset_cycles = 0
            if self.check_reset_outputs:
                self._check_reset_outputs(snapshot)
            self._prev_snapshot = snapshot
            self._prev_reset = True
            return

        self._prev_reset = False
        self._post_reset_cycles += 1
        startup = self._post_reset_cycles <= self.startup_window_cycles
        active = self._reset_seen or not self.require_reset
        if active:
            self._check_decoupled_outputs(snapshot, tick)
            self._check_input_handshakes(snapshot)
            self._check_forward_pipeline(snapshot, tick, startup=startup)
        self._prev_snapshot = snapshot

    def _clear_obligations(self) -> None:
        self._hold_obligations.clear()
        self._forward_pending.clear()
        self._forward_due.clear()

    def _check_reset_outputs(self, snapshot: PhysicalStoreQueueSnapshot) -> None:
        for contract in OUTPUT_DECOUPLED:
            valid = self._output_int(snapshot, contract.channel, contract.valid_field)
            if valid:
                raise CheckerContractError(
                    f"reset cycle {self._cycle}: {contract.channel}.{contract.valid_field} "
                    "must be 0 while reset is active"
                )
        empty = self._output_int(snapshot, "queue_status", "empty")
        if not empty:
            raise CheckerContractError(
                f"reset cycle {self._cycle}: io_empty must be 1 after reset clears pointers"
            )

    def _check_decoupled_outputs(
        self, snapshot: PhysicalStoreQueueSnapshot, tick: int
    ) -> None:
        # EnterSbufferQueue is a two-entry ordered window, not two independent
        # request channels: when port 0 fires (valid&&ready), the queue shifts
        # and the item that was shown on port 1 becomes the next port-0 item.
        # Therefore a port-0 fire releases any previous port-1 hold and port 1
        # is allowed to present the following entry on the next cycle.  The
        # stability obligation still applies while port 0 does not fire.
        sbuffer0_fired = (
            self._output_int(snapshot, "sbuffer_req_0", "valid") == 1
            and self._input_int(snapshot, "sbuffer_req_0", "ready") == 1
        )
        for contract in OUTPUT_DECOUPLED:
            channel = contract.channel
            valid = self._output_int(snapshot, channel, contract.valid_field)
            ready = self._input_int(snapshot, channel, contract.ready_field)
            payload = self._output_payload(snapshot, contract)

            shift_exempt = channel == "sbuffer_req_1" and sbuffer0_fired
            previous_hold = self._hold_obligations.get(channel)
            if shift_exempt and previous_hold is not None:
                self._hold_obligations.pop(channel, None)
                self._record_event(
                    "backpressure_hold_shifted",
                    tick=tick,
                    channel=channel,
                )
                previous_hold = None
            if previous_hold is not None:
                hold_cycle, hold_payload = previous_hold
                if not valid:
                    raise CheckerContractError(
                        f"cycle {self._cycle}: {channel}.{contract.valid_field} dropped "
                        f"while ready=0 (held since cycle {hold_cycle})"
                    )
                self._compare_payload(
                    f"{channel}.{contract.valid_field}.hold", hold_payload, payload
                )

            if valid and not ready:
                if previous_hold is None and not shift_exempt:
                    self._hold_obligations[channel] = (self._cycle, payload)
                    self._record_event(
                        "backpressure_hold",
                        tick=tick,
                        channel=channel,
                        payload=payload,
                    )
            elif valid and ready:
                self._hold_obligations.pop(channel, None)
                self._fired[channel] += 1
                if channel not in self._first_response:
                    self._first_response[channel] = {
                        "cycle": self._cycle,
                        "tick": tick,
                        "payload": payload,
                    }
                self._record_event(
                    "output_fire",
                    tick=tick,
                    channel=channel,
                    payload=payload,
                )
            else:
                # valid == 0 resolves any previous hold only if it was already fired
                # above; a hold that disappeared is reported at the next cycle.
                if previous_hold is not None and not shift_exempt:
                    raise CheckerContractError(
                        f"cycle {self._cycle}: {channel} hold vanished without fire"
                    )

    def _check_input_handshakes(self, snapshot: PhysicalStoreQueueSnapshot) -> None:
        for channel, valid_field, ready_field in INPUT_READY_VALID:
            valid = self._input_int(snapshot, channel, valid_field)
            ready = self._output_int(snapshot, channel, ready_field)
            if valid:
                self._offered[channel] += 1
                self._record_event("input_offered", channel=channel)
            if valid and ready:
                self._accepted[channel] += 1
                self._record_event("input_accepted", channel=channel)
            elif ready and not valid:
                # ready may legally be asserted without valid; record for ledger only.
                pass

    def _check_forward_pipeline(
        self, snapshot: PhysicalStoreQueueSnapshot, tick: int, *, startup: bool = False
    ) -> None:
        cycle = self._cycle
        for lane in FORWARD_LANES:
            channel = f"forward_{lane}"
            # 1. Check response due at this cycle.
            due_key = (lane, cycle)
            due = self._forward_due.pop(due_key, None)
            response_valid = self._output_int(snapshot, channel, "s2Resp_valid")
            if due is not None:
                if not response_valid:
                    raise CheckerContractError(
                        f"cycle {cycle}: {channel} missing s2Resp_valid for query "
                        f"launched at cycle {due['launch_cycle']}"
                    )
                if channel not in self._first_response:
                    self._first_response[channel] = {
                        "cycle": cycle,
                        "tick": tick,
                        "payload": {"s2Resp_valid": response_valid},
                    }
                self._record_event(
                    "forward_response",
                    tick=tick,
                    channel=channel,
                    query_cycle=due["launch_cycle"],
                    vaddr=due["vaddr"],
                    sqIdx_value=due["sqIdx_value"],
                )
            elif response_valid:
                if startup:
                    # ForwardModule pipeline registers have no reset; the first
                    # cycles after reset are the recorded startup unknown window.
                    self._record_event(
                        "startup_forward_response_ignored",
                        tick=tick,
                        channel=channel,
                    )
                else:
                    raise CheckerContractError(
                        f"cycle {cycle}: {channel} unsolicited s2Resp_valid without a query due"
                    )

            # 2. Complete S1 stage for a query launched at previous cycle.
            pending = self._forward_pending.pop(lane, None)
            if pending is not None:
                s1_kill = self._input_int(snapshot, channel, "s1Kill")
                if s1_kill:
                    self._record_event(
                        "forward_killed",
                        tick=tick,
                        channel=channel,
                        query_cycle=pending["launch_cycle"],
                    )
                else:
                    self._forward_due[(lane, cycle + 1)] = pending

            # 3. Capture a new S0 query for the next S1 stage.
            s0_valid = self._input_int(snapshot, channel, "s0Req_valid")
            if s0_valid:
                self._forward_pending[lane] = {
                    "launch_cycle": cycle,
                    "vaddr": self._input_int(snapshot, channel, "s0Req_vaddr"),
                    "sqIdx_value": self._input_int(snapshot, channel, "s0Req_sqIdx_value"),
                    "size": self._input_int(snapshot, channel, "s0Req_size"),
                }
                self._record_event(
                    "forward_query",
                    tick=tick,
                    channel=channel,
                    vaddr=self._input_int(snapshot, channel, "s0Req_vaddr"),
                    sqIdx_value=self._input_int(snapshot, channel, "s0Req_sqIdx_value"),
                )

    def _compare_payload(self, label: str, expected: Mapping[str, int], actual: Mapping[str, int]) -> None:
        try:
            self._scoreboard.check(expected=dict(expected), actual=dict(actual))
        except Exception as exc:
            raise CheckerContractError(
                f"{label} payload changed under backpressure: {exc}"
            ) from exc

    def compare_values(self, label: str, expected: Any, actual: Any) -> None:
        """Direct expected/actual comparison through a Toffee Scoreboard."""
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except Exception as exc:
            raise CheckerContractError(f"{label} mismatch: {exc}") from exc

    # ------------------------------------------------------------------
    # Obligations / reporting
    # ------------------------------------------------------------------
    def outstanding(self) -> dict[str, Any]:
        return {
            "backpressure_holds": {
                channel: cycle for channel, (cycle, _) in self._hold_obligations.items()
            },
            "forward_pending": {
                lane: record["launch_cycle"]
                for lane, record in self._forward_pending.items()
            },
            "forward_due": {
                f"lane{lane}@cycle{due_cycle}": record["launch_cycle"]
                for (lane, due_cycle), record in self._forward_due.items()
            },
        }

    def finish(
        self,
        *,
        allow_outstanding: bool = False,
        timeout_cycles: int | None = None,
        observe_cycles: int | None = None,
    ) -> dict[str, Any]:
        """Verify that no bounded completion obligation remains outstanding."""
        if timeout_cycles is not None:
            self._record_event("finish_timeout_budget", timeout_cycles=timeout_cycles)
        if observe_cycles is not None:
            self._record_event("finish_observe_cycles", observe_cycles=observe_cycles)
        pending = self.outstanding()
        if not allow_outstanding and any(pending.values()):
            raise CheckerIncompleteError(
                f"checker {self.name!r} finished with outstanding obligations: {pending}"
            )
        self._record_event("finish")
        return self.status()

    def status(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "snapshots": self._snapshot_count,
            "cycles": self._cycle,
            "reset_seen": self._reset_seen,
            "reset_edges": self._reset_edges,
            "offered": dict(self._offered),
            "accepted": dict(self._accepted),
            "fired": dict(self._fired),
            "first_response": dict(self._first_response),
            "outstanding": self.outstanding(),
            "events": len(self._events),
        }

    @property
    def events(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._events)
