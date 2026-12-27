"""Input-side characterization of L2Slice_1 for public-9b0eeb0a5 / DefaultConfig.

The five local relations in docs/spec/design/l2_slice1_pipeline.md are inferred
from the current RTL; they are not independently confirmed MBIST or downstream
contracts. This model predicts known-value cut-point levels from a deliberate
reset-to-idle input history only. It never reads DUT state or actual outputs
and makes no claim about production startup, legality or completion.
"""

from dataclasses import dataclass, replace

from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Command, ExpectedWindow, Forward, Inputs, Phase, _require_type


# Six-bit array pin codes in P-SELECT. None denotes the empty decode domain.
_ARRAY_LANE = {
    **dict.fromkeys(range(0x23, 0x2D), 0),
    **dict.fromkeys(range(0x2D, 0x35), 1),
}

# P-ACK, indexed by sampled request and the two current ACK levels (00, 01, 10, 11).
_ACK_BY_REQUEST = ((0, 0, 0, 0), (0, 1, 1, 1))

# Address, byte-enable and write-data widths in bits, for each physical lane.
# The same address width applies independently to addr and addr_rd.
_FORWARD_WIDTHS = ((10, 8, 148), (13, 1, 137))


@dataclass(frozen=True)
class _History:
    # The last control capture, last payload capture, and latest sampled request
    # can come from three different input windows.
    control: Command = Command()
    payload: Command = Command()
    request: int = 0
    readback: int | None = None


def _forward(history: _History, lane: int) -> Forward:
    control, payload = history.control, history.payload
    addr_bits, be_bits, data_bits = _FORWARD_WIDTHS[lane]
    expanded = control.all or _ARRAY_LANE.get(control.array) == lane
    # Only control and the two addresses are masked by expansion.
    visible = control if expanded else Command()
    return Forward(
        array=visible.array,
        all=visible.all,
        req=history.request,
        writeen=visible.writeen,
        be=payload.be % (1 << be_bits),
        addr=payload.addr % (1 << addr_bits) if expanded else 0,
        indata=payload.indata % (1 << data_bits),
        readen=visible.readen,
        addr_rd=payload.addr_rd % (1 << addr_bits) if expanded else 0,
    )


def _after_rise(history: _History, inputs: Inputs) -> _History:
    command = inputs.command
    domain = _ARRAY_LANE.get(command.array)
    active = bool(command.all or (command.req and domain is not None))
    if active:
        # Select with the previous array code. The unsigned lane-1 data already
        # fits 137 bits, so the integer embeds in 148 bits with zero high bits.
        old_domain = _ARRAY_LANE.get(history.control.array)
        words = {None: 0, 0: inputs.lane0.data, 1: inputs.lane1.data}
        history = replace(history, readback=words[old_domain])

    # Reset only affects the forward history. Assertion already cleared it.
    if inputs.reset:
        return history
    return replace(
        history,
        request=command.req,
        control=command if active else history.control,
        payload=command if active and (command.readen or command.writeen) else history.payload,
    )


class PipelineModel:
    """Predict local windows in stimulus order, starting at the fixture's idle cut point."""

    def __init__(self):
        self._history = _History()
        self._reset = 0

    def predict(
        self, phase: Phase, inputs: Inputs, *, checkpoints: frozenset[str] = frozenset()
    ) -> ExpectedWindow:
        """Advance the input history and return the expected settled window.

        Call once per window before passing the same phase and inputs to the
        environment. Checkpoint names are requested comparisons, defaulting to
        none. The return value records a prediction only.
        """
        _require_type("phase", phase, Phase)
        _require_type("inputs", inputs, Inputs)
        transition = (self._reset, inputs.reset)
        if phase is Phase.RESET_ASSERT:
            valid_transition = transition == (0, 1)
        elif phase is Phase.RESET_RELEASE:
            valid_transition = transition == (1, 0)
        else:
            valid_transition = self._reset == inputs.reset
        if not valid_transition:
            raise ValueError(f"{phase}: unexpected reset transition {self._reset}->{inputs.reset}")

        history = self._history
        if phase is Phase.RESET_ASSERT:
            history = _History(readback=history.readback)
        elif phase is Phase.RISING:
            history = _after_rise(history, inputs)

        ack_index = 2 * inputs.lane0.ack + inputs.lane1.ack
        expected = ExpectedWindow(
            _forward(history, 0),
            _forward(history, 1),
            _ACK_BY_REQUEST[history.request][ack_index],
            history.readback,
            checkpoints,
        )
        self._history = history
        self._reset = inputs.reset
        return expected
