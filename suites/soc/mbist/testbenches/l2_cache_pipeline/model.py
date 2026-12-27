"""Independent state model for the fixed L2Cache port cut.

Basis and scope
---------------
The model implements the local port relations recorded in
``docs/spec/design/l2_cache_pipeline.md`` and
``docs/spec/verification/l2_cache_pipeline.md`` for the fixed
``public-9b0eeb0a5 / DefaultConfig`` ``L2Cache`` slice.  Those relations are
``inferred`` local characterizations; this module does not turn them into a
confirmed MBIST contract and does not model target SRAM effects, acceptance,
response identity, cancellation, or system completion.

Identity, units, and granularity
--------------------------------
* Inputs are scripted upstream/peer pin levels only.  The model never accepts a
  DUT snapshot, coverage observation, or expected value as an input.
* Command fields are unsigned packed bit vectors.  ``array`` is a 7-bit group
  code, not a physical address; ``be``, ``addr``, ``indata``, and ``addr_rd``
  are raw bit vectors with no endian or byte-unit interpretation.
* State is the nine captured ingress registers plus the 256-bit return
  register.  ``return_reg=None`` means the value is not known and cannot be
  compared; it is never silently treated as zero.
* Time advances only through ``on_rising_edge``.  Inter-edge/falling-edge
  observation is combinational, and ``on_reset_assert`` asynchronously clears
  only the nine ingress registers while preserving the return register.
"""

from dataclasses import dataclass, replace

from suites.soc.mbist.testbenches.l2_cache_pipeline.env.transactions import (
    Command,
    PortsExpected,
    command_levels,
    feedback_levels,
    level,
)


# Closed intervals from the fixed interface table.  Entries are
# (low_code, high_code, output_lane_index).
LANE_ARRAY_INTERVALS = (
    (0x00, 0x10, 0),
    (0x11, 0x22, 1),
    (0x23, 0x34, 2),
    (0x35, 0x46, 3),
    (0x47, 0x58, 4),
)

# Per-lane visible widths: (array, be, address, indata, return_data).
LANE_VISIBLE_WIDTHS = (
    (5, 64, 9, 256, 256),
    (6, 8, 13, 148, 148),
    (6, 8, 13, 148, 148),
    (7, 8, 13, 148, 148),
    (7, 8, 13, 148, 148),
)

_FEEDBACK_WIDTHS = tuple(widths[4] for widths in LANE_VISIBLE_WIDTHS)


def _mask(width):
    return (1 << width) - 1


def _validated_feedback(feedback):
    return tuple(feedback_levels(feedback))


def array_lane(code):
    """Map a 7-bit array code to the fixed target lane, or ``None`` if empty."""
    level(code, 7, "array code")
    return next(
        (
            lane
            for low, high, lane in LANE_ARRAY_INTERVALS
            if low <= code <= high
        ),
        None,
    )


def is_sampling_eligible(command):
    """Return the local sampling predicate ``all | (req & hit(array))``."""
    if not isinstance(command, Command):
        raise TypeError("a complete upstream Command is required")
    command_levels(command)
    return bool(command.all or (command.req and array_lane(command.array) is not None))


def sampled_return(*, previous_lane, feedback):
    """Predict the 256-bit t+ return for a known pre-edge lane.

    The caller supplies the t- lane from independent input history and the
    five t- peer levels.  Lane 0 is observed at 256 bits; lanes 1..4 are
    observed at 148 bits and zero-extended.  This is the stateless helper used
    by model checks and by the environment return adapter.
    """
    if type(previous_lane) is not int or not 0 <= previous_lane < 5:
        raise ValueError("sampled return requires a known previous lane in 0..4")
    levels = _validated_feedback(feedback)
    width = _FEEDBACK_WIDTHS[previous_lane]
    return levels[previous_lane]["outdata"] & _mask(width)


def return_for_array(array_code, feedback):
    """Predict a t+ return using an independent pre-edge array history."""
    level(array_code, 7, "array code")
    levels = _validated_feedback(feedback)
    lane = array_lane(array_code)
    if lane is None:
        return 0
    return levels[lane]["outdata"] & _mask(_FEEDBACK_WIDTHS[lane])


@dataclass(frozen=True)
class ModelStep:
    """The next immutable model state and the t+ expected port levels."""

    model: "L2CacheModel"
    outputs: PortsExpected


@dataclass(frozen=True)
class L2CacheModel:
    """Immutable local model state for the fixed L2Cache port cut.

    Default ingress values are the post-reset zeros.  The return register is
    intentionally unknown by default because the DUT has no reset branch for
    it.  Callers establish a known return history before comparing data.
    """

    array_reg: int = 0
    all_reg: int = 0
    req_reg: int = 0
    writeen_reg: int = 0
    readen_reg: int = 0
    be_reg: int = 0
    addr_reg: int = 0
    indata_reg: int = 0
    addr_rd_reg: int = 0
    return_reg: int | None = None

    def __post_init__(self):
        captured = Command(
            array=self.array_reg,
            all=self.all_reg,
            req=self.req_reg,
            writeen=self.writeen_reg,
            readen=self.readen_reg,
            be=self.be_reg,
            addr=self.addr_reg,
            indata=self.indata_reg,
            addr_rd=self.addr_rd_reg,
        )
        command_levels(captured)
        if self.return_reg is not None:
            level(self.return_reg, 256, "return_reg")

    @classmethod
    def post_reset(cls, *, return_data=None):
        """Create the known post-reset ingress state with optional return history."""
        if return_data is not None:
            level(return_data, 256, "return_data")
        return cls(return_reg=return_data)

    def apply_async_reset(self):
        """Asynchronously clear ingress state while preserving return history."""
        return replace(
            self,
            array_reg=0,
            all_reg=0,
            req_reg=0,
            writeen_reg=0,
            readen_reg=0,
            be_reg=0,
            addr_reg=0,
            indata_reg=0,
            addr_rd_reg=0,
        )

    def on_reset_assert(self, feedback):
        """Return the state and port levels immediately after reset assertion."""
        next_model = self.apply_async_reset()
        return ModelStep(next_model, next_model.observe(feedback))

    def on_reset_release(self, feedback):
        """Return port levels after reset release; release does not sample."""
        return self.observe(feedback)

    def observe(self, feedback):
        """Compute combinational t-/inter-edge/t+ outputs for this state."""
        validated = _validated_feedback(feedback)
        ack_bits = tuple(item["ack"] for item in validated)
        ack = self.req_reg & int(any(ack_bits))
        selected_lane = array_lane(self.array_reg)
        lanes = tuple(
            self._lane_command(lane, selected_lane=selected_lane)
            for lane in range(5)
        )
        return PortsExpected(lanes=lanes, ack=ack, data=self.return_reg)

    def _lane_command(self, lane, *, selected_lane):
        """Build one visible lane command using the fixed width table."""
        array_width, be_width, addr_width, data_width, _ = (
            LANE_VISIBLE_WIDTHS[lane]
        )
        selected = bool(self.all_reg) or selected_lane == lane
        be = self.be_reg & _mask(be_width)
        indata = self.indata_reg & _mask(data_width)
        if not selected:
            return Command(
                array=0,
                all=0,
                req=self.req_reg,
                writeen=0,
                readen=0,
                be=be,
                addr=0,
                indata=indata,
                addr_rd=0,
            )
        return Command(
            array=self.array_reg & _mask(array_width),
            all=self.all_reg,
            req=self.req_reg,
            writeen=self.writeen_reg,
            readen=self.readen_reg,
            be=be,
            addr=self.addr_reg & _mask(addr_width),
            indata=indata,
            addr_rd=self.addr_rd_reg & _mask(addr_width),
        )

    def on_rising_edge(self, command, feedback, *, reset=0):
        """Advance one rising-edge sample from scripted t- inputs.

        ``reset=1`` reflects a rising edge while reset remains asserted: the
        ingress registers are asynchronously held at zero, while an eligible
        edge can still update return data from the cleared old array (lane 0).
        The returned ``outputs`` use the same t- feedback for the newly
        computed ack and return levels.
        """
        if not isinstance(command, Command):
            raise TypeError("a complete upstream Command is required")
        validated_command = Command(**command_levels(command))
        validated_feedback = _validated_feedback(feedback)
        level(reset, 1, "reset")

        pre_state = self.apply_async_reset() if reset else self
        eligible = bool(
            validated_command.all
            or (
                validated_command.req
                and array_lane(validated_command.array) is not None
            )
        )
        return_next = (
            return_for_array(pre_state.array_reg, feedback)
            if eligible
            else pre_state.return_reg
        )

        if reset:
            next_model = replace(pre_state, return_reg=return_next)
        else:
            updates = {
                "req_reg": validated_command.req,
                "return_reg": return_next,
            }
            if eligible:
                updates.update(
                    array_reg=validated_command.array,
                    all_reg=validated_command.all,
                    writeen_reg=validated_command.writeen,
                    readen_reg=validated_command.readen,
                )
                if validated_command.readen or validated_command.writeen:
                    updates.update(
                        be_reg=validated_command.be,
                        addr_reg=validated_command.addr,
                        indata_reg=validated_command.indata,
                        addr_rd_reg=validated_command.addr_rd,
                    )
            next_model = replace(pre_state, **updates)

        ack_bits = tuple(item["ack"] for item in validated_feedback)
        ack = next_model.req_reg & int(any(ack_bits))
        lanes = tuple(
            next_model._lane_command(lane, selected_lane=array_lane(next_model.array_reg))
            for lane in range(5)
        )
        outputs = PortsExpected(lanes=lanes, ack=ack, data=next_model.return_reg)
        return ModelStep(next_model, outputs)
