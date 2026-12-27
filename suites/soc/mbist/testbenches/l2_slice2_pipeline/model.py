"""Explicit candidate oracle for the fixed L2Slice_2 leaf interface.

The model is derived from the inferred ``P-SELECT``, ``P-PAYLOAD``, ``P-ACK``,
``P-RETURN`` and ``P-RESET`` clauses in the current design specification.  It
never reads native DUT output to form an expectation.  There is no confirmed
product-interface document in this workspace, so these predictions are leaf
diagnostic properties, not a product-level correctness oracle.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Literal

from .transactions import Inputs, Outputs, ParentCommand, Phase, TransactionContractError

Lane = Literal[-1, 0, 1]

# Raw array codes are partitioned by the inferred route table.  Keeping this
# as a lookup table avoids deriving expected propagation from live DUT values
# and preserves the explicit empty route for every other 7-bit encoding.
_LANE0_CODES = range(0x35, 0x3F)
_LANE1_CODES = range(0x3F, 0x47)
_ROUTE_BY_ARRAY = MappingProxyType({
    **{code: 0 for code in _LANE0_CODES},
    **{code: 1 for code in _LANE1_CODES},
})

_CLEARED_COMMAND = ParentCommand(
    array=0,
    all=0,
    req=0,
    writeen=0,
    be=0,
    addr=0,
    indata=0,
    readen=0,
    addr_rd=0,
)

_LANE0_ARRAY_MASK = (1 << 6) - 1
_LANE0_ADDR_MASK = (1 << 10) - 1
_LANE1_DATA_MASK = (1 << 137) - 1

ORACLE_SCOPE = MappingProxyType({
    "configuration": "public-9b0eeb0a5 / DefaultConfig / fixed zero-parameter L2Slice_2",
    "basis": "inferred from the current design specification; not a confirmed product oracle",
    "sources": MappingProxyType({
        "selection": "ut_project/docs/spec/design/l2_slice2_pipeline.md#P-SELECT",
        "payload": "ut_project/docs/spec/design/l2_slice2_pipeline.md#P-PAYLOAD",
        "ack": "ut_project/docs/spec/design/l2_slice2_pipeline.md#P-ACK",
        "return": "ut_project/docs/spec/design/l2_slice2_pipeline.md#P-RETURN",
        "reset": "ut_project/docs/spec/design/l2_slice2_pipeline.md#P-RESET",
        "clock_windows": "ut_project/docs/spec/verification/l2_slice2_pipeline.md#L27-L35",
    }),
    "identity": "raw leaf-port levels; no transaction uid, tag, source, or parent-consumption identity exists",
    "units": "array/address values are unscaled port encodings; be and data are bit vectors",
    "state_boundary": (
        "asynchronous reset clears command history; readback is unknown until an active "
        "rising edge and is not cleared by reset assertion; product acceptance, target "
        "submission, response validity, cancellation, and four-state behavior are excluded"
    ),
    "open_boundaries": (
        "OPEN-CTRL-01",
        "OPEN-ACK-01",
        "OPEN-DATA-01",
        "OPEN-RESET-01",
        "OPEN-X-01",
        "OPEN-EXEC-01",
    ),
})


def window_clock_position(phase: Phase, half_tick: int) -> tuple[int, int]:
    """Return the expected rising-edge index and clock level for a planned phase.

    On the initialized XClock, positive even half-ticks are stable rising
    edges and odd half-ticks are stable low phases. PRE names the upcoming
    edge, POST names the current edge, and other windows name the last edge.
    The half-tick is a simulator coordinate. No MBIST pin enters this property.
    """
    if phase not in ("PRE", "POST", "MID", "ASSERT", "RELEASE"):
        raise AssertionError(f"Unknown observation phase: {phase!r}")
    if type(half_tick) is not int or half_tick < 1:
        raise AssertionError("A planned observation needs an initialized native clock")

    completed_edges, low_phase = divmod(half_tick, 2)
    if phase == "POST":
        if low_phase:
            raise AssertionError(f"POST requires a native rising half-tick, got {half_tick}")
        return completed_edges, 1

    if not low_phase:
        raise AssertionError(f"{phase} requires a native low half-tick, got {half_tick}")
    if phase == "PRE":
        return completed_edges + 1, 0
    return completed_edges, 0


def route_for_array(array: int) -> Lane:
    """Return the prior/current readback route for one raw 7-bit array code."""
    if type(array) is not int or not 0 <= array < 1 << 7:
        raise TransactionContractError(f"array={array!r} does not fit 7 bits")
    return _ROUTE_BY_ARRAY.get(array, -1)


def edge_is_active(command: ParentCommand) -> bool:
    """Apply the inferred activity property to one parent command level."""
    if not isinstance(command, ParentCommand):
        raise TypeError("edge activity requires a ParentCommand")
    return bool(command.all or (command.req and route_for_array(command.array) >= 0))


def _validate_reset_level(reset: int) -> None:
    if type(reset) is not int or reset not in (0, 1):
        raise TransactionContractError("reset must be a one-bit integer level")


def _selected_readback(route: Lane, inputs: Inputs) -> int:
    if route == 0:
        return inputs.child0.outdata
    if route == 1:
        return inputs.child1.outdata & _LANE1_DATA_MASK
    return 0


@dataclass(frozen=True)
class ReferenceState:
    """Known-value model history before the next observed leaf window."""

    command: ParentCommand
    outdata: int | None

    def __post_init__(self):
        if not isinstance(self.command, ParentCommand):
            raise TypeError("model command history requires a ParentCommand")
        if self.outdata is not None and (
            type(self.outdata) is not int
            or not 0 <= self.outdata < 1 << 148
        ):
            raise TransactionContractError("model outdata does not fit 148 bits")


@dataclass(frozen=True)
class ReferenceModel:
    """Immutable input-history oracle for the inferred known-value leaf rules.

    Start from ``after_reset()`` when command history is known to have been
    established by reset.  The readback word deliberately starts as ``None``
    because power-up readback is outside the confirmed contract.
    """

    state: ReferenceState

    def __post_init__(self):
        if not isinstance(self.state, ReferenceState):
            raise TypeError("reference model requires a ReferenceState")

    @classmethod
    def after_reset(cls) -> "ReferenceModel":
        """Create the known post-reset state without inventing readback data."""
        return cls(ReferenceState(_CLEARED_COMMAND, None))

    def reset_asserted(self) -> "ReferenceModel":
        """Apply an asynchronous command clear while preserving readback history."""
        return ReferenceModel(ReferenceState(_CLEARED_COMMAND, self.state.outdata))

    def outputs(self, inputs: Inputs, *, reset: int = 0) -> Outputs:
        """Predict every leaf output for one settled level without advancing time.

        ``reset=1`` predicts the asynchronously cleared command state at the
        asserted level.  Child ACK inputs remain live combinational inputs;
        child data is used only by :meth:`step`.
        """
        if not isinstance(inputs, Inputs):
            raise TypeError("reference model requires typed Inputs")
        _validate_reset_level(reset)

        command = _CLEARED_COMMAND if reset else self.state.command
        route = route_for_array(command.array)
        lane0_enabled = bool(command.all or route == 0)
        lane1_enabled = bool(command.all or route == 1)

        child0 = ParentCommand(
            array=(command.array & _LANE0_ARRAY_MASK) if lane0_enabled else 0,
            all=command.all if lane0_enabled else 0,
            req=command.req,
            writeen=command.writeen if lane0_enabled else 0,
            be=command.be,
            addr=(command.addr & _LANE0_ADDR_MASK) if lane0_enabled else 0,
            indata=command.indata,
            readen=command.readen if lane0_enabled else 0,
            addr_rd=(command.addr_rd & _LANE0_ADDR_MASK) if lane0_enabled else 0,
        )
        child1 = ParentCommand(
            array=command.array if lane1_enabled else 0,
            all=command.all if lane1_enabled else 0,
            req=command.req,
            writeen=command.writeen if lane1_enabled else 0,
            be=command.be & 1,
            addr=command.addr if lane1_enabled else 0,
            indata=command.indata & _LANE1_DATA_MASK,
            readen=command.readen if lane1_enabled else 0,
            addr_rd=command.addr_rd if lane1_enabled else 0,
        )
        ack = command.req & (inputs.child0.ack | inputs.child1.ack)
        return Outputs(
            child0=child0,
            child1=child1,
            ack=ack,
            outdata=self.state.outdata,
        )

    def step(
        self,
        inputs: Inputs,
        *,
        reset: int = 0,
    ) -> tuple["ReferenceModel", Outputs]:
        """Advance one observed rising edge and return ``(next_model, post)``.

        The caller must separately obtain any PRE level with :meth:`outputs`.
        When ``reset=1``, the asynchronous command clear is applied before the
        edge while readback still follows its independent active-edge rule.
        """
        if not isinstance(inputs, Inputs):
            raise TypeError("reference model requires typed Inputs")
        _validate_reset_level(reset)

        prior_command = _CLEARED_COMMAND if reset else self.state.command
        active = edge_is_active(inputs.parent)
        outdata = self.state.outdata
        if active:
            outdata = _selected_readback(route_for_array(prior_command.array), inputs)

        if reset:
            next_command = _CLEARED_COMMAND
        else:
            # The sampled request is independent of activity and propagation.
            next_command = replace(prior_command, req=inputs.parent.req)
            if active:
                next_command = replace(
                    next_command,
                    array=inputs.parent.array,
                    all=inputs.parent.all,
                    writeen=inputs.parent.writeen,
                    readen=inputs.parent.readen,
                )
                if inputs.parent.writeen or inputs.parent.readen:
                    next_command = replace(
                        next_command,
                        be=inputs.parent.be,
                        addr=inputs.parent.addr,
                        indata=inputs.parent.indata,
                        addr_rd=inputs.parent.addr_rd,
                    )

        next_state = ReferenceState(next_command, outdata)
        next_model = ReferenceModel(next_state)
        return next_model, next_model.outputs(inputs)
