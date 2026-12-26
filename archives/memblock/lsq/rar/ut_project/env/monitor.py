"""Same-edge immutable snapshot monitor for LoadQueueRAR.

A Toffee `SamplingMonitor` triggers on the clock's `DriveStable` phase, after
the driver has updated every input and combinational outputs have settled, and
before the next rising edge commits state.  The capture callback synchronously
reads every exported port once and returns an immutable `CycleSnapshot`; it
never drives pins or reads internal RTL state.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import DriveStable, SamplingMonitor

from transactions import (
    CycleInputs,
    LANE_COUNT,
    LqPtr,
    QueryRequest,
    Redirect,
    Release,
    RobPtr,
)
from .bundle import INPUT_PORTS, OUTPUT_PORTS, PORT_SPECS, LoadQueueRARBundle


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable snapshot of every exported DUT output at one sample phase."""

    req_ready: tuple[int, int, int]
    resp_valid: tuple[int, int, int]
    resp_nuke: tuple[int, int, int]
    lq_full: int
    perf0: int
    perf1: int


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-cycle snapshot of actual DUT inputs and outputs."""

    cycle: int
    inputs: CycleInputs
    outputs: OutputSnapshot
    raw_inputs: Mapping[str, int]
    raw_outputs: Mapping[str, int]
    tick: int | None = None
    phase: str | None = None


def _as_int(value: Any, name: str) -> int:
    if hasattr(value, "as_int"):
        return int(value.as_int())
    return int(value)


def decode_inputs(raw: Mapping[str, int]) -> CycleInputs:
    """Decode actual input pin values back into a validated CycleInputs."""
    queries = []
    for lane in range(LANE_COUNT):
        prefix = f"io_query_{lane}_"
        if raw[prefix + "req_valid"]:
            queries.append(
                QueryRequest(
                    rob=RobPtr(
                        flag=raw[prefix + "req_bits_robIdx_flag"],
                        value=raw[prefix + "req_bits_robIdx_value"],
                        is_former=raw[prefix + "req_bits_robIdx_isFormer"],
                    ),
                    lq=LqPtr(
                        flag=raw[prefix + "req_bits_lqIdx_flag"],
                        value=raw[prefix + "req_bits_lqIdx_value"],
                    ),
                    paddr=raw[prefix + "req_bits_paddr"],
                    data_valid=raw[prefix + "req_bits_dataValid"],
                    nc=raw[prefix + "req_bits_nc"],
                )
            )
        else:
            queries.append(None)
    redirect = None
    if raw["io_redirect_valid"]:
        redirect = Redirect(
            level=raw["io_redirect_bits_level"],
            rob=RobPtr(
                flag=raw["io_redirect_bits_robIdx_flag"],
                value=raw["io_redirect_bits_robIdx_value"],
                is_former=raw["io_redirect_bits_robIdx_isFormer"],
            ),
        )
    release = None
    if raw["io_release_valid"]:
        release = Release(paddr=raw["io_release_bits_paddr"])
    return CycleInputs(
        queries=tuple(queries),
        revoke_last=tuple(
            raw[f"io_query_{lane}_revokeLastCycle"] for lane in range(LANE_COUNT)
        ),
        revoke_last_last=tuple(
            raw[f"io_query_{lane}_revokeLastLastCycle"] for lane in range(LANE_COUNT)
        ),
        redirect=redirect,
        release=release,
        ld_wb_ptr=LqPtr(
            flag=raw["io_ldWbPtr_flag"], value=raw["io_ldWbPtr_value"]
        ),
        reset=raw["reset"],
    )


def decode_outputs(raw: Mapping[str, int]) -> OutputSnapshot:
    return OutputSnapshot(
        req_ready=tuple(
            raw[f"io_query_{lane}_req_ready"] for lane in range(LANE_COUNT)
        ),
        resp_valid=tuple(
            raw[f"io_query_{lane}_resp_valid"] for lane in range(LANE_COUNT)
        ),
        resp_nuke=tuple(
            raw[f"io_query_{lane}_resp_bits_nuke"] for lane in range(LANE_COUNT)
        ),
        lq_full=raw["io_lqFull"],
        perf0=raw["io_perf_0_value"],
        perf1=raw["io_perf_1_value"],
    )


def capture_snapshot(
    bundle: LoadQueueRARBundle,
    counter: dict[str, int],
    event: Any = None,
) -> CycleSnapshot:
    """Read all exported ports once and build an immutable snapshot."""
    sampled = bundle.sample()
    raw = {
        name: _as_int(sampled[name], name)
        for name in PORT_SPECS
    }
    raw_inputs = MappingProxyType({name: raw[name] for name in INPUT_PORTS})
    raw_outputs = MappingProxyType({name: raw[name] for name in OUTPUT_PORTS})
    snapshot = CycleSnapshot(
        cycle=counter.get("cycle", 0),
        inputs=decode_inputs(raw),
        outputs=decode_outputs(raw),
        raw_inputs=raw_inputs,
        raw_outputs=raw_outputs,
        tick=int(getattr(event, "tick")) if event is not None and getattr(event, "tick", None) is not None else None,
        phase=str(getattr(event, "phase")) if event is not None and getattr(event, "phase", None) is not None else None,
    )
    counter["cycle"] = counter.get("cycle", 0) + 1
    return snapshot


def make_sampling_monitor(
    clock: Any, bundle: LoadQueueRARBundle
) -> SamplingMonitor[CycleSnapshot]:
    """Create the single-owner DriveStable snapshot monitor."""
    counter = {"cycle": 0}
    return SamplingMonitor(
        DriveStable(clock),
        capture=lambda event: capture_snapshot(bundle, counter, event),
        delivery="lossless",
        capacity=256,
    )
