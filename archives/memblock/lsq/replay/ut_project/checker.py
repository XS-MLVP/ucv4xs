"""Protocol-level environment checker for LoadQueueReplay.

This module checks snapshot completeness and protocol invariants that follow
from the verification contract (for example, replay valid/payload stability
under backpressure). Functional expected values come from the independent
reference model in later stages; this checker never reads DUT internal state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from env.monitor import CycleSample


class LqrCheckerError(AssertionError):
    """Raised when an observed snapshot violates the protocol contract."""


@dataclass(frozen=True)
class FireRecord:
    cycle: int
    lane: int
    sample: CycleSample


@dataclass
class CheckerSummary:
    cycles: int = 0
    fires: int = 0
    reset_cycles: int = 0
    fires_by_lane: dict[int, int] = field(default_factory=lambda: {0: 0, 1: 0, 2: 0})

    def as_dict(self) -> dict[str, Any]:
        return {
            "cycles": self.cycles,
            "fires": self.fires,
            "reset_cycles": self.reset_cycles,
            "fires_by_lane": dict(self.fires_by_lane),
        }


def _replay_payload_ports() -> dict[int, tuple[str, ...]]:
    fields: dict[int, tuple[str, ...]] = {}
    for lane in range(3):
        prefix = f"io_replay_{lane}_"
        fields[lane] = (
            f"{prefix}bits_entrance",
            f"{prefix}bits_accessType_instrType",
            f"{prefix}bits_uop_exceptionVec_23",
            f"{prefix}bits_uop_exceptionVec_19",
            f"{prefix}bits_uop_exceptionVec_15",
            f"{prefix}bits_uop_exceptionVec_7",
            f"{prefix}bits_uop_exceptionVec_6",
            f"{prefix}bits_uop_isRVC",
            f"{prefix}bits_uop_ftqPtr_flag",
            f"{prefix}bits_uop_ftqPtr_value",
            f"{prefix}bits_uop_ftqOffset",
            f"{prefix}bits_uop_fuOpType",
            f"{prefix}bits_uop_rfWen",
            f"{prefix}bits_uop_fpWen",
            f"{prefix}bits_uop_vecWen",
            f"{prefix}bits_uop_v0Wen",
            f"{prefix}bits_uop_pdest",
            f"{prefix}bits_uop_robIdx_flag",
            f"{prefix}bits_uop_robIdx_value",
            f"{prefix}bits_uop_robIdx_isFormer",
            f"{prefix}bits_uop_storeSetHit",
            f"{prefix}bits_uop_waitSqIdx_first_flag",
            f"{prefix}bits_uop_waitSqIdx_second_flag",
            f"{prefix}bits_uop_waitSqIdx_value",
            f"{prefix}bits_uop_loadWaitBit",
            f"{prefix}bits_uop_loadWaitStrict",
            f"{prefix}bits_uop_lqIdx_flag",
            f"{prefix}bits_uop_lqIdx_value",
            f"{prefix}bits_uop_sqIdx_first_flag",
            f"{prefix}bits_uop_sqIdx_second_flag",
            f"{prefix}bits_uop_sqIdx_value",
            f"{prefix}bits_vaddr",
            f"{prefix}bits_fullva",
            f"{prefix}bits_size",
            f"{prefix}bits_mask",
            f"{prefix}bits_mshrId",
            f"{prefix}bits_replayQueueIdx",
            f"{prefix}bits_forwardDChannel",
            f"{prefix}bits_uncacheReplay",
            f"{prefix}bits_ncReplay",
        )
    return fields


REPLAY_PAYLOAD_PORTS = _replay_payload_ports()
EXPECTED_INPUT_PORTS = 414
EXPECTED_OUTPUT_PORTS = 146


class LqrEnvironmentChecker:
    """Record snapshots and check protocol invariants on the single path."""

    def __init__(self, *, check_hold: bool = True):
        self.check_hold = check_hold
        self.samples: list[CycleSample] = []
        self.fires: list[FireRecord] = []
        self.summary = CheckerSummary()
        self._previous: CycleSample | None = None

    def reset_history(self) -> None:
        self.samples.clear()
        self.fires.clear()
        self.summary = CheckerSummary()
        self._previous = None

    def _validate_snapshot(self, sample: CycleSample) -> None:
        if not isinstance(sample, CycleSample):
            raise LqrCheckerError(
                f"checker expected CycleSample, got {type(sample).__name__}"
            )
        if len(sample.inputs) != EXPECTED_INPUT_PORTS:
            raise LqrCheckerError(
                f"cycle {sample.cycle}: input snapshot has {len(sample.inputs)} ports, "
                f"expected {EXPECTED_INPUT_PORTS}"
            )
        if len(sample.outputs) != EXPECTED_OUTPUT_PORTS:
            raise LqrCheckerError(
                f"cycle {sample.cycle}: output snapshot has {len(sample.outputs)} ports, "
                f"expected {EXPECTED_OUTPUT_PORTS}"
            )
        for lane in range(3):
            valid_name = f"io_replay_{lane}_valid"
            ready_name = f"io_replay_{lane}_ready"
            if valid_name not in sample.outputs:
                raise LqrCheckerError(
                    f"cycle {sample.cycle}: output snapshot missing {valid_name!r}"
                )
            if ready_name not in sample.inputs:
                raise LqrCheckerError(
                    f"cycle {sample.cycle}: input snapshot missing {ready_name!r}"
                )
            for port in REPLAY_PAYLOAD_PORTS[lane]:
                if port not in sample.outputs:
                    raise LqrCheckerError(
                        f"cycle {sample.cycle}: output snapshot missing {port!r}"
                    )

    def _check_hold(self, previous: CycleSample, current: CycleSample) -> None:
        if not self.check_hold:
            return
        if previous.input("reset") or current.input("reset"):
            return
        if previous.input("io_redirect_valid") or current.input("io_redirect_valid"):
            return
        for lane in range(3):
            if previous.replay_valid(lane) and not previous.replay_ready(lane):
                if not current.replay_valid(lane):
                    raise LqrCheckerError(
                        f"cycle {current.cycle}: lane {lane} dropped valid under "
                        f"backpressure from cycle {previous.cycle}"
                    )
                for port in REPLAY_PAYLOAD_PORTS[lane]:
                    if current.outputs[port] != previous.outputs[port]:
                        raise LqrCheckerError(
                            f"cycle {current.cycle}: lane {lane} payload {port!r} "
                            f"changed under backpressure: previous="
                            f"{previous.outputs[port]}, current={current.outputs[port]}"
                        )

    def observe(self, sample: CycleSample) -> CycleSample:
        self._validate_snapshot(sample)
        if self._previous is not None:
            self._check_hold(self._previous, sample)
        self.samples.append(sample)
        self.summary.cycles += 1
        if sample.input("reset"):
            self.summary.reset_cycles += 1
        for lane in sample.fires():
            self.fires.append(FireRecord(sample.cycle, lane, sample))
            self.summary.fires += 1
            self.summary.fires_by_lane[lane] += 1
        self._previous = sample
        return sample

    def latest(self) -> CycleSample | None:
        return self.samples[-1] if self.samples else None

    def finish(self) -> CheckerSummary:
        return self.summary
