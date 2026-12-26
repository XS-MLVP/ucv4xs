"""Functional coverage model and sampling interface for ICacheCtrlBuffer.

The model follows the behavior families, requirements and checkpoints in
ut_project/docs/spec/design/ICacheCtrlBuffer.md and
ut_project/docs/spec/verification/ICacheCtrlBuffer.md:

* G-A-BUFFER       -> a_buffer       (REQ-A-ORDER, REQ-A-CAPACITY,
                                      REQ-A-BACKPRESSURE, REQ-A-FIELDS,
                                      REQ-A-NO-BYPASS, REQ-A-SIMUL)
* G-D-BUFFER       -> d_buffer       (REQ-D-ORDER, REQ-D-CAPACITY,
                                      REQ-D-BACKPRESSURE, REQ-D-FIELDS,
                                      REQ-D-NO-BYPASS, REQ-D-SIMUL)
* G-RESET          -> reset          (REQ-RESET; observation only, open)
* G-INDEPENDENCE   -> independence   (REQ-INDEPENDENCE)
* G-FIELD-BOUNDARY -> field_boundary (REQ-FIELD-A-CROP, REQ-FIELD-D-ZERO;
                                      observation only, open)

Sampling method (one per group): the single Monitor consumer path captures an
immutable rising-edge snapshot (values stable just before the clock edge) of
the DUT ports and calls ICacheCtrlBufferCoverage.sample_cycle(snapshot).  The
snapshot is a mapping (or object) with these keys:

    reset
    a_in_valid, a_in_ready, a_in_opcode, a_in_param, a_in_size, a_in_source,
    a_in_address, a_in_mask, a_in_data, a_in_corrupt
    a_out_valid, a_out_ready, a_out_opcode, a_out_size, a_out_source,
    a_out_address, a_out_mask, a_out_data
    d_out_valid, d_out_ready, d_out_out_opcode/... (d_out_opcode, d_out_size,
    d_out_source, d_out_data)
    d_in_valid, d_in_ready, d_in_opcode, d_in_param, d_in_size, d_in_source,
    d_in_sink, d_in_denied, d_in_data, d_in_corrupt

The classifier only uses observed port values and its own accepted/delivered
handshake counters; it never reads DUT internal state.  Each cover point is
sampled with a category code; NOT_APPLICABLE (-1) means the point does not
apply on that edge (it matches no bin).  A bin hit is coverage evidence only,
never functional comparison credit.

All behavior requirements are inferred/open in derive mode.  C-RESET,
C-FIELD-A-CROP and C-FIELD-D-ZERO cover points only record structural
observations and are not evidence of PASS.
"""

from collections import deque
from collections.abc import Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef

# ---------------------------------------------------------------------------
# Traceability metadata (behavior family -> requirements -> checkpoints)
# ---------------------------------------------------------------------------

BEHAVIOR_GROUP_REQUIREMENTS = {
    "G-A-BUFFER": (
        "REQ-A-ORDER",
        "REQ-A-CAPACITY",
        "REQ-A-BACKPRESSURE",
        "REQ-A-FIELDS",
        "REQ-A-NO-BYPASS",
        "REQ-A-SIMUL",
    ),
    "G-D-BUFFER": (
        "REQ-D-ORDER",
        "REQ-D-CAPACITY",
        "REQ-D-BACKPRESSURE",
        "REQ-D-FIELDS",
        "REQ-D-NO-BYPASS",
        "REQ-D-SIMUL",
    ),
    "G-RESET": ("REQ-RESET",),
    "G-INDEPENDENCE": ("REQ-INDEPENDENCE",),
    "G-FIELD-BOUNDARY": ("REQ-FIELD-A-CROP", "REQ-FIELD-D-ZERO"),
}

# Exact checkpoint identities kept as standalone string literals so batch
# coverage checks can match design checkpoints directly to this model.
CHECKPOINT_IDS = (
    "C-A-ORDER",
    "C-A-CAPACITY",
    "C-A-BACKPRESSURE",
    "C-A-FIELDS",
    "C-A-NO-BYPASS",
    "C-A-SIMUL",
    "C-D-ORDER",
    "C-D-CAPACITY",
    "C-D-BACKPRESSURE",
    "C-D-FIELDS",
    "C-D-NO-BYPASS",
    "C-D-SIMUL",
    "C-RESET",
    "C-INDEPENDENCE",
    "C-FIELD-A-CROP",
    "C-FIELD-D-ZERO",
)

# checkpoint -> (behavior group, cover point, legal stimulus scenarios,
#                sampling edge, comparator/assertion location)
CHECKPOINT_TRACEABILITY = {
    "C-A-ORDER": ("G-A-BUFFER", "a_order_delivery",
                  "S-A-ORDER-BASIC S-A-ORDER-BACKPRESSURE S-A-POINTER-WRAP",
                  "auto_out_a_valid&&auto_out_a_ready rising edge",
                  "independent A FIFO checker"),
    "C-A-CAPACITY": ("G-A-BUFFER", "a_capacity",
                     "S-A-CAPACITY-FULL S-A-CAPACITY-EMPTY",
                     "every rising edge (occupancy / fifth rejected)",
                     "independent A FIFO checker"),
    "C-A-BACKPRESSURE": ("G-A-BUFFER", "a_backpressure_hold/a_backpressure_stability/a_backpressure_limit",
                         "S-A-BACKPRESSURE-HOLD S-A-BACKPRESSURE-LIMIT",
                         "auto_out_a_valid&&!auto_out_a_ready edges",
                         "independent A FIFO hold-stability checker"),
    "C-A-FIELDS": ("G-A-BUFFER", "a_field_pattern",
                   "S-A-FIELDS-PATTERNS",
                   "auto_out_a delivery edge",
                   "field-by-field A input-history checker"),
    "C-A-NO-BYPASS": ("G-A-BUFFER", "a_no_bypass",
                      "S-A-NO-BYPASS-EMPTY S-A-NO-BYPASS-FULL",
                      "empty enqueue / full dequeue / 2-cycle delivery edge",
                      "independent A FIFO phase checker"),
    "C-A-SIMUL": ("G-A-BUFFER", "a_simul",
                  "S-A-SIMUL-STEADY",
                  "same-cycle auto_in_a accept and auto_out_a delivery edge",
                  "independent A FIFO simultaneous enq/deq checker"),
    "C-D-ORDER": ("G-D-BUFFER", "d_order_delivery",
                  "S-D-ORDER-BASIC S-D-ORDER-BACKPRESSURE S-D-POINTER-WRAP",
                  "auto_in_d_valid&&auto_in_d_ready rising edge",
                  "independent D FIFO checker"),
    "C-D-CAPACITY": ("G-D-BUFFER", "d_capacity",
                     "S-D-CAPACITY-FULL S-D-CAPACITY-EMPTY",
                     "every rising edge (occupancy / fifth rejected)",
                     "independent D FIFO checker"),
    "C-D-BACKPRESSURE": ("G-D-BUFFER", "d_backpressure_hold/d_backpressure_stability/d_backpressure_limit",
                         "S-D-BACKPRESSURE-HOLD S-D-BACKPRESSURE-LIMIT",
                         "auto_in_d_valid&&!auto_in_d_ready edges",
                         "independent D FIFO hold-stability checker"),
    "C-D-FIELDS": ("G-D-BUFFER", "d_field_pattern",
                   "S-D-FIELDS-PATTERNS",
                   "auto_in_d delivery edge",
                   "field-by-field D input-history checker"),
    "C-D-NO-BYPASS": ("G-D-BUFFER", "d_no_bypass",
                      "S-D-NO-BYPASS-EMPTY S-D-NO-BYPASS-FULL",
                      "empty enqueue / full dequeue / 2-cycle delivery edge",
                      "independent D FIFO phase checker"),
    "C-D-SIMUL": ("G-D-BUFFER", "d_simul",
                  "S-D-SIMUL-STEADY",
                  "same-cycle auto_out_d accept and auto_in_d delivery edge",
                  "independent D FIFO simultaneous enq/deq checker"),
    "C-RESET": ("G-RESET", "reset_boundary",
                "S-RESET-BOUNDARY",
                "asynchronous reset assertion edge (observation only)",
                "structural observation only; open contract O-3"),
    "C-INDEPENDENCE": ("G-INDEPENDENCE", "channel_independence",
                       "S-INDEP-A-STALL-D-FLOW S-INDEP-D-STALL-A-FLOW",
                       "rising edge while one side stalled/full",
                       "two independent FIFO checker"),
    "C-FIELD-A-CROP": ("G-FIELD-BOUNDARY", "field_a_crop",
                       "S-FIELD-A-CROP",
                       "auto_out_a delivery after nonzero param/corrupt input",
                       "structural observation only; open contract O-2"),
    "C-FIELD-D-ZERO": ("G-FIELD-BOUNDARY", "field_d_zero_const/field_d_visible_varying",
                       "S-FIELD-D-ZERO",
                       "auto_in_d delivery edge",
                       "structural observation only; open contract O-2"),
}

# ---------------------------------------------------------------------------
# Sampling category codes (documented for the Monitor snapshot classifier)
# ---------------------------------------------------------------------------

NOT_APPLICABLE = -1

# C-A-ORDER / C-D-ORDER delivery history
ORDER_SINGLE = 1
ORDER_BURST = 2
ORDER_AFTER_BACKPRESSURE = 3
ORDER_POINTER_WRAP = 4

# C-A-CAPACITY / C-D-CAPACITY boundary states (0..4 = occupancy, 5 = fifth
# offer rejected while full)
CAP_EMPTY = 0
CAP_ONE = 1
CAP_TWO = 2
CAP_THREE = 3
CAP_FULL = 4
CAP_FIFTH_REJECTED = 5

# C-A-BACKPRESSURE / C-D-BACKPRESSURE observations
BP_HOLD_SINGLE_CYCLE = 1
BP_HOLD_MULTI_CYCLE = 2
BP_PAYLOAD_STABLE = 3
BP_ACCEPT_WITHIN_CAPACITY = 4
BP_RELEASE_DELIVER = 5

# C-A-FIELDS / C-D-FIELDS visible field patterns
FIELD_ZERO = 1
FIELD_ALL_ONES = 2
FIELD_WALK_ONE = 3
FIELD_ALTERNATING = 4
FIELD_UNIQUE_IDENTITY = 5

# C-A-NO-BYPASS / C-D-NO-BYPASS boundaries
NOBYPASS_EMPTY_ENQ_NO_OUT_VALID = 1
NOBYPASS_FULL_DEQ_ENQ_READY_ZERO = 2
NOBYPASS_MIN_LATENCY_TWO = 3

# C-A-SIMUL / C-D-SIMUL concurrent events
SIMUL_SAME_CYCLE_ENQ_DEQ = 1
SIMUL_STEADY_ONE_PER_CYCLE = 2
SIMUL_OUTPUT_STAGE_NONEMPTY = 3

# C-RESET structural observations (open, not PASS)
RESET_EMPTY_OBSERVED = 1
RESET_INFLIGHT_OBSERVED = 2

# C-INDEPENDENCE cross-channel activity
INDEP_A_STALL_D_FLOW = 1
INDEP_D_STALL_A_FLOW = 2

# C-FIELD-A-CROP / C-FIELD-D-ZERO structural observations (open, not PASS)
FIELD_A_CROP_OBSERVED = 1
FIELD_D_ZERO_OBSERVED = 1
FIELD_D_VARYING_VISIBLE = 2

A_VISIBLE_WIDTHS = (4, 2, 5, 30, 8, 64)  # opcode,size,source,address,mask,data
D_VISIBLE_WIDTHS = (4, 2, 5, 64)          # opcode,size,source,data
A_PAYLOAD_WIDTH = sum(A_VISIBLE_WIDTHS)
D_PAYLOAD_WIDTH = sum(D_VISIBLE_WIDTHS)

# ---------------------------------------------------------------------------
# Formal functional coverage groups (one group per behavior family)
# ---------------------------------------------------------------------------

A_BUFFER_COVERAGE = CoverGroupDef(
    "a_buffer",
    (
        CoverPointDef(
            "a_order_delivery",
            {
                "single": Bin.values(ORDER_SINGLE),
                "burst": Bin.values(ORDER_BURST),
                "after_backpressure": Bin.values(ORDER_AFTER_BACKPRESSURE),
                "pointer_wrap": Bin.values(ORDER_POINTER_WRAP),
            },
            description=(
                "C-A-ORDER REQ-A-ORDER S-A-ORDER-BASIC "
                "S-A-ORDER-BACKPRESSURE S-A-POINTER-WRAP; sampled on "
                "auto_out_a_valid&&auto_out_a_ready rising edge; observes A "
                "accept/delivery order, history and payload compared by checker"
            ),
        ),
        CoverPointDef(
            "a_capacity",
            {
                "empty": Bin.values(CAP_EMPTY),
                "one": Bin.values(CAP_ONE),
                "two": Bin.values(CAP_TWO),
                "three": Bin.values(CAP_THREE),
                "full": Bin.values(CAP_FULL),
                "fifth_rejected": Bin.values(CAP_FIFTH_REJECTED),
            },
            description=(
                "C-A-CAPACITY REQ-A-CAPACITY S-A-CAPACITY-FULL "
                "S-A-CAPACITY-EMPTY; sampled each rising edge from "
                "auto_in_a_ready/auto_out_a_valid and observed occupancy"
            ),
        ),
        CoverPointDef(
            "a_backpressure_hold",
            {
                "hold_single_cycle": Bin.values(BP_HOLD_SINGLE_CYCLE),
                "hold_multi_cycle": Bin.values(BP_HOLD_MULTI_CYCLE),
            },
            description=(
                "C-A-BACKPRESSURE REQ-A-BACKPRESSURE S-A-BACKPRESSURE-HOLD; "
                "sampled while auto_out_a_valid&&!auto_out_a_ready"
            ),
        ),
        CoverPointDef(
            "a_backpressure_stability",
            {
                "payload_stable": Bin.values(BP_PAYLOAD_STABLE),
            },
            description=(
                "C-A-BACKPRESSURE REQ-A-BACKPRESSURE S-A-BACKPRESSURE-HOLD; "
                "sampled on multi-cycle hold when auto_out_a_bits_* is "
                "bitwise identical to the previous held edge"
            ),
        ),
        CoverPointDef(
            "a_backpressure_limit",
            {
                "accept_within_capacity": Bin.values(BP_ACCEPT_WITHIN_CAPACITY),
                "release_deliver": Bin.values(BP_RELEASE_DELIVER),
            },
            description=(
                "C-A-BACKPRESSURE REQ-A-BACKPRESSURE S-A-BACKPRESSURE-LIMIT; "
                "sampled on accept during hold and on delivery after hold"
            ),
        ),
        CoverPointDef(
            "a_field_pattern",
            {
                "zero": Bin.values(FIELD_ZERO),
                "all_ones": Bin.values(FIELD_ALL_ONES),
                "walk_one": Bin.values(FIELD_WALK_ONE),
                "alternating": Bin.values(FIELD_ALTERNATING),
                "unique_identity": Bin.values(FIELD_UNIQUE_IDENTITY),
            },
            description=(
                "C-A-FIELDS REQ-A-FIELDS S-A-FIELDS-PATTERNS; sampled on "
                "auto_out_a delivery edge from "
                "opcode/size/source/address/mask/data compared by checker"
            ),
        ),
        CoverPointDef(
            "a_no_bypass",
            {
                "empty_enq_no_out_valid": Bin.values(
                    NOBYPASS_EMPTY_ENQ_NO_OUT_VALID
                ),
                "full_deq_enq_ready_zero": Bin.values(
                    NOBYPASS_FULL_DEQ_ENQ_READY_ZERO
                ),
                "min_latency_two": Bin.values(NOBYPASS_MIN_LATENCY_TWO),
            },
            description=(
                "C-A-NO-BYPASS REQ-A-NO-BYPASS S-A-NO-BYPASS-EMPTY "
                "S-A-NO-BYPASS-FULL; sampled on empty enqueue edge, full "
                "same-cycle dequeue edge and two-cycle delivery edge"
            ),
        ),
        CoverPointDef(
            "a_simul",
            {
                "same_cycle_enq_deq": Bin.values(SIMUL_SAME_CYCLE_ENQ_DEQ),
                "steady_one_per_cycle": Bin.values(SIMUL_STEADY_ONE_PER_CYCLE),
                "output_stage_nonempty": Bin.values(SIMUL_OUTPUT_STAGE_NONEMPTY),
            },
            description=(
                "C-A-SIMUL REQ-A-SIMUL S-A-SIMUL-STEADY; sampled on rising "
                "edge with same-cycle auto_in_a accept and auto_out_a delivery"
            ),
        ),
    ),
    description=(
        "G-A-BUFFER: C-A-ORDER, C-A-CAPACITY, C-A-BACKPRESSURE, C-A-FIELDS, "
        "C-A-NO-BYPASS, C-A-SIMUL; observation: auto_in_a_* and auto_out_a_*"
    ),
)

D_BUFFER_COVERAGE = CoverGroupDef(
    "d_buffer",
    (
        CoverPointDef(
            "d_order_delivery",
            {
                "single": Bin.values(ORDER_SINGLE),
                "burst": Bin.values(ORDER_BURST),
                "after_backpressure": Bin.values(ORDER_AFTER_BACKPRESSURE),
                "pointer_wrap": Bin.values(ORDER_POINTER_WRAP),
            },
            description=(
                "C-D-ORDER REQ-D-ORDER S-D-ORDER-BASIC "
                "S-D-ORDER-BACKPRESSURE S-D-POINTER-WRAP; sampled on "
                "auto_in_d_valid&&auto_in_d_ready rising edge; observes D "
                "accept/delivery order, history and payload compared by checker"
            ),
        ),
        CoverPointDef(
            "d_capacity",
            {
                "empty": Bin.values(CAP_EMPTY),
                "one": Bin.values(CAP_ONE),
                "two": Bin.values(CAP_TWO),
                "three": Bin.values(CAP_THREE),
                "full": Bin.values(CAP_FULL),
                "fifth_rejected": Bin.values(CAP_FIFTH_REJECTED),
            },
            description=(
                "C-D-CAPACITY REQ-D-CAPACITY S-D-CAPACITY-FULL "
                "S-D-CAPACITY-EMPTY; sampled each rising edge from "
                "auto_out_d_ready/auto_in_d_valid and observed occupancy"
            ),
        ),
        CoverPointDef(
            "d_backpressure_hold",
            {
                "hold_single_cycle": Bin.values(BP_HOLD_SINGLE_CYCLE),
                "hold_multi_cycle": Bin.values(BP_HOLD_MULTI_CYCLE),
            },
            description=(
                "C-D-BACKPRESSURE REQ-D-BACKPRESSURE S-D-BACKPRESSURE-HOLD; "
                "sampled while auto_in_d_valid&&!auto_in_d_ready"
            ),
        ),
        CoverPointDef(
            "d_backpressure_stability",
            {
                "payload_stable": Bin.values(BP_PAYLOAD_STABLE),
            },
            description=(
                "C-D-BACKPRESSURE REQ-D-BACKPRESSURE S-D-BACKPRESSURE-HOLD; "
                "sampled on multi-cycle hold when auto_in_d_bits_* is "
                "bitwise identical to the previous held edge"
            ),
        ),
        CoverPointDef(
            "d_backpressure_limit",
            {
                "accept_within_capacity": Bin.values(BP_ACCEPT_WITHIN_CAPACITY),
                "release_deliver": Bin.values(BP_RELEASE_DELIVER),
            },
            description=(
                "C-D-BACKPRESSURE REQ-D-BACKPRESSURE S-D-BACKPRESSURE-LIMIT; "
                "sampled on accept during hold and on delivery after hold"
            ),
        ),
        CoverPointDef(
            "d_field_pattern",
            {
                "zero": Bin.values(FIELD_ZERO),
                "all_ones": Bin.values(FIELD_ALL_ONES),
                "walk_one": Bin.values(FIELD_WALK_ONE),
                "alternating": Bin.values(FIELD_ALTERNATING),
                "unique_identity": Bin.values(FIELD_UNIQUE_IDENTITY),
            },
            description=(
                "C-D-FIELDS REQ-D-FIELDS S-D-FIELDS-PATTERNS; sampled on "
                "auto_in_d delivery edge from opcode/size/source/data "
                "compared by checker"
            ),
        ),
        CoverPointDef(
            "d_no_bypass",
            {
                "empty_enq_no_out_valid": Bin.values(
                    NOBYPASS_EMPTY_ENQ_NO_OUT_VALID
                ),
                "full_deq_enq_ready_zero": Bin.values(
                    NOBYPASS_FULL_DEQ_ENQ_READY_ZERO
                ),
                "min_latency_two": Bin.values(NOBYPASS_MIN_LATENCY_TWO),
            },
            description=(
                "C-D-NO-BYPASS REQ-D-NO-BYPASS S-D-NO-BYPASS-EMPTY "
                "S-D-NO-BYPASS-FULL; sampled on empty enqueue edge, full "
                "same-cycle dequeue edge and two-cycle delivery edge"
            ),
        ),
        CoverPointDef(
            "d_simul",
            {
                "same_cycle_enq_deq": Bin.values(SIMUL_SAME_CYCLE_ENQ_DEQ),
                "steady_one_per_cycle": Bin.values(SIMUL_STEADY_ONE_PER_CYCLE),
                "output_stage_nonempty": Bin.values(SIMUL_OUTPUT_STAGE_NONEMPTY),
            },
            description=(
                "C-D-SIMUL REQ-D-SIMUL S-D-SIMUL-STEADY; sampled on rising "
                "edge with same-cycle auto_out_d accept and auto_in_d delivery"
            ),
        ),
    ),
    description=(
        "G-D-BUFFER: C-D-ORDER, C-D-CAPACITY, C-D-BACKPRESSURE, C-D-FIELDS, "
        "C-D-NO-BYPASS, C-D-SIMUL; observation: auto_out_d_* and auto_in_d_*"
    ),
)

RESET_COVERAGE = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_boundary",
            {
                "empty_observed": Bin.values(RESET_EMPTY_OBSERVED),
                "inflight_observed": Bin.values(RESET_INFLIGHT_OBSERVED),
            },
            description=(
                "C-RESET REQ-RESET S-RESET-BOUNDARY; sampled on asynchronous "
                "reset assertion edge from auto_in_a_ready/auto_out_a_valid/"
                "auto_out_d_ready/auto_in_d_valid (observation only, open O-3)"
            ),
        ),
    ),
    description="G-RESET: C-RESET; observation only, open contract O-3",
)

INDEPENDENCE_COVERAGE = CoverGroupDef(
    "independence",
    (
        CoverPointDef(
            "channel_independence",
            {
                "a_stall_d_flow": Bin.values(INDEP_A_STALL_D_FLOW),
                "d_stall_a_flow": Bin.values(INDEP_D_STALL_A_FLOW),
            },
            description=(
                "C-INDEPENDENCE REQ-INDEPENDENCE S-INDEP-A-STALL-D-FLOW "
                "S-INDEP-D-STALL-A-FLOW; sampled on rising edge while one "
                "channel is stalled/full and the other accepts or delivers"
            ),

        ),
    ),
    description="G-INDEPENDENCE: C-INDEPENDENCE; both channels' valid/ready",
)

FIELD_BOUNDARY_COVERAGE = CoverGroupDef(
    "field_boundary",
    (
        CoverPointDef(
            "field_a_crop",
            {
                "param_corrupt_cropped_observed": Bin.values(
                    FIELD_A_CROP_OBSERVED
                ),
            },
            description=(
                "C-FIELD-A-CROP REQ-FIELD-A-CROP S-FIELD-A-CROP; sampled on "
                "auto_out_a delivery after an A request with nonzero "
                "param/corrupt (observation only, open O-2)"
            ),
        ),
        CoverPointDef(
            "field_d_zero_const",
            {
                "zero_fields_observed": Bin.values(FIELD_D_ZERO_OBSERVED),
            },
            description=(
                "C-FIELD-D-ZERO REQ-FIELD-D-ZERO S-FIELD-D-ZERO; sampled on "
                "auto_in_d delivery when param/sink/denied/corrupt are all 0 "
                "(observation only, open O-2)"
            ),
        ),
        CoverPointDef(
            "field_d_visible_varying",
            {
                "varying_visible_fields": Bin.values(FIELD_D_VARYING_VISIBLE),
            },
            description=(
                "C-FIELD-D-ZERO REQ-FIELD-D-ZERO S-FIELD-D-ZERO; sampled on "
                "auto_in_d delivery with nonzero visible opcode/size/source/"
                "data (observation only, open O-2)"
            ),
        ),
    ),
    description=(
        "G-FIELD-BOUNDARY: C-FIELD-A-CROP, C-FIELD-D-ZERO; observation only, "
        "open contract O-2"
    ),
)

# Ordered registry used by coverage self-checks and environment wiring.
FORMAL_COVERAGE_GROUPS = {
    "G-A-BUFFER": A_BUFFER_COVERAGE,
    "G-D-BUFFER": D_BUFFER_COVERAGE,
    "G-RESET": RESET_COVERAGE,
    "G-INDEPENDENCE": INDEPENDENCE_COVERAGE,
    "G-FIELD-BOUNDARY": FIELD_BOUNDARY_COVERAGE,
}


# ---------------------------------------------------------------------------
# Sampling interface (Monitor unique consumption path)
# ---------------------------------------------------------------------------


def _get(snapshot, key):
    if isinstance(snapshot, Mapping):
        return snapshot[key]
    return getattr(snapshot, key)


def _classify_pattern(fields, widths):
    """Classify visible payload fields into the documented pattern bins."""
    combined = 0
    for value, width in zip(fields, widths):
        combined = (combined << width) | (int(value) & ((1 << width) - 1))
    if combined == 0:
        return FIELD_ZERO
    if combined == (1 << sum(widths)) - 1:
        return FIELD_ALL_ONES
    if combined & (combined - 1) == 0:
        return FIELD_WALK_ONE
    data = int(fields[-1])
    if data in (0xAAAAAAAAAAAAAAAA, 0x5555555555555555):
        return FIELD_ALTERNATING
    return FIELD_UNIQUE_IDENTITY


class _ChannelTracker:
    """Observed handshake history for one direction (no DUT internal reads)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.accepted = 0
        self.delivered = 0
        self.accept_cycles = deque()
        self.accept_meta = deque()
        self.hold_cycles = 0
        self.hold_payload = None
        self.was_backpressured = False
        self.prev_same_cycle = False


class ICacheCtrlBufferCoverage:
    """Instantiate formal coverage groups and sample rising-edge snapshots.

    The Monitor captures one immutable snapshot per rising edge and calls
    sample_cycle(snapshot); comparison/checker consumes the same snapshot in
    the same path.  Instance names are stable for the functional coverage
    report (e.g. ICacheCtrlBuffer.a_buffer).
    """

    def __init__(self, instance_prefix="ICacheCtrlBuffer", capture=True):
        self.a_buffer = A_BUFFER_COVERAGE.instantiate(
            f"{instance_prefix}.a_buffer", capture=capture
        )
        self.d_buffer = D_BUFFER_COVERAGE.instantiate(
            f"{instance_prefix}.d_buffer", capture=capture
        )
        self.reset_group = RESET_COVERAGE.instantiate(
            f"{instance_prefix}.reset", capture=capture
        )
        self.independence = INDEPENDENCE_COVERAGE.instantiate(
            f"{instance_prefix}.independence", capture=capture
        )
        self.field_boundary = FIELD_BOUNDARY_COVERAGE.instantiate(
            f"{instance_prefix}.field_boundary", capture=capture
        )
        self.groups = (
            self.a_buffer,
            self.d_buffer,
            self.reset_group,
            self.independence,
            self.field_boundary,
        )
        self._a = _ChannelTracker()
        self._d = _ChannelTracker()
        self._cycle = 0
        self._in_reset = False

    # -- per-group sampling entry points ------------------------------------

    def sample_a_buffer(self, sample):
        return self.a_buffer.sample(sample)

    def sample_d_buffer(self, sample):
        return self.d_buffer.sample(sample)

    def sample_reset(self, sample):
        return self.reset_group.sample(sample)

    def sample_independence(self, sample):
        return self.independence.sample(sample)

    def sample_field_boundary(self, sample):
        return self.field_boundary.sample(sample)

    # -- snapshot classifier ------------------------------------------------

    def sample_cycle(self, snapshot):
        """Classify one rising-edge port snapshot and sample all groups."""
        self._cycle += 1
        reset_level = int(_get(snapshot, "reset"))

        if reset_level:
            if not self._in_reset:
                outstanding = (
                    self._a.accepted - self._a.delivered
                    + self._d.accepted - self._d.delivered
                )
                value = (
                    RESET_INFLIGHT_OBSERVED
                    if outstanding > 0
                    else RESET_EMPTY_OBSERVED
                )
                self.sample_reset({"reset_boundary": value})
                self._a.reset()
                self._d.reset()
            self._in_reset = True
            return None

        self._in_reset = False

        # A channel ports: accept at auto_in_a, deliver at auto_out_a
        a_in_valid = int(_get(snapshot, "a_in_valid"))
        a_in_ready = int(_get(snapshot, "a_in_ready"))
        a_out_valid = int(_get(snapshot, "a_out_valid"))
        a_out_ready = int(_get(snapshot, "a_out_ready"))
        a_accept = a_in_valid and a_in_ready
        a_deliver = a_out_valid and a_out_ready
        a_hold = a_out_valid and not a_out_ready
        a_occ = self._a.accepted - self._a.delivered
        a_offer_rejected = a_in_valid and not a_in_ready and a_occ >= 4
        a_out_payload = (
            _get(snapshot, "a_out_opcode"),
            _get(snapshot, "a_out_size"),
            _get(snapshot, "a_out_source"),
            _get(snapshot, "a_out_address"),
            _get(snapshot, "a_out_mask"),
            _get(snapshot, "a_out_data"),
        )
        a_in_meta = (
            _get(snapshot, "a_in_param"),
            _get(snapshot, "a_in_corrupt"),
        )

        a_head_latency = None
        a_head_meta = None
        if a_deliver and self._a.accept_cycles:
            a_head_latency = self._cycle - self._a.accept_cycles[0]
            a_head_meta = self._a.accept_meta[0]

        total_a_accepted = self._a.accepted + int(bool(a_accept))
        a_order = NOT_APPLICABLE
        if a_deliver:
            if total_a_accepted >= 8:
                a_order = ORDER_POINTER_WRAP
            elif self._a.was_backpressured:
                a_order = ORDER_AFTER_BACKPRESSURE
            elif total_a_accepted == 1:
                a_order = ORDER_SINGLE
            else:
                a_order = ORDER_BURST

        a_capacity = (
            CAP_FIFTH_REJECTED if a_offer_rejected else a_occ
        )

        a_bp_hold = NOT_APPLICABLE
        a_bp_stable = NOT_APPLICABLE
        a_bp_limit = NOT_APPLICABLE
        if a_hold:
            current_hold = self._a.hold_cycles + 1
            a_bp_hold = (
                BP_HOLD_SINGLE_CYCLE
                if current_hold == 1
                else BP_HOLD_MULTI_CYCLE
            )
            if (
                self._a.hold_payload is not None
                and a_out_payload == self._a.hold_payload
            ):
                a_bp_stable = BP_PAYLOAD_STABLE
        if a_deliver and self._a.was_backpressured:
            a_bp_limit = BP_RELEASE_DELIVER
        elif a_accept and a_hold:
            a_bp_limit = BP_ACCEPT_WITHIN_CAPACITY

        a_no_bypass = NOT_APPLICABLE
        if a_occ == 0 and a_accept and not a_out_valid:
            a_no_bypass = NOBYPASS_EMPTY_ENQ_NO_OUT_VALID
        elif (
            a_occ >= 4
            and a_in_valid
            and a_out_valid
            and a_out_ready
            and not a_in_ready
        ):
            a_no_bypass = NOBYPASS_FULL_DEQ_ENQ_READY_ZERO
        elif a_deliver and a_head_latency == 2:
            a_no_bypass = NOBYPASS_MIN_LATENCY_TWO

        a_same_cycle = bool(a_accept and a_deliver)
        a_simul = NOT_APPLICABLE
        if a_same_cycle:
            a_simul = (
                SIMUL_STEADY_ONE_PER_CYCLE
                if self._a.prev_same_cycle
                else SIMUL_SAME_CYCLE_ENQ_DEQ
            )
        elif a_deliver:
            a_simul = SIMUL_OUTPUT_STAGE_NONEMPTY

        a_field = NOT_APPLICABLE
        if a_deliver:
            a_field = _classify_pattern(a_out_payload, A_VISIBLE_WIDTHS)

        a_crop = NOT_APPLICABLE
        if a_deliver and a_head_meta is not None:
            param, corrupt = a_head_meta
            if int(param) != 0 or int(corrupt) != 0:
                a_crop = FIELD_A_CROP_OBSERVED

        # D channel ports: accept at auto_out_d, deliver at auto_in_d
        d_out_valid = int(_get(snapshot, "d_out_valid"))
        d_out_ready = int(_get(snapshot, "d_out_ready"))
        d_in_valid = int(_get(snapshot, "d_in_valid"))
        d_in_ready = int(_get(snapshot, "d_in_ready"))
        d_accept = d_out_valid and d_out_ready
        d_deliver = d_in_valid and d_in_ready
        d_hold = d_in_valid and not d_in_ready
        d_occ = self._d.accepted - self._d.delivered
        d_offer_rejected = d_out_valid and not d_out_ready and d_occ >= 4
        d_in_payload = (
            _get(snapshot, "d_in_opcode"),
            _get(snapshot, "d_in_size"),
            _get(snapshot, "d_in_source"),
            _get(snapshot, "d_in_data"),
        )

        d_head_latency = None
        if d_deliver and self._d.accept_cycles:
            d_head_latency = self._cycle - self._d.accept_cycles[0]

        total_d_accepted = self._d.accepted + int(bool(d_accept))
        d_order = NOT_APPLICABLE
        if d_deliver:
            if total_d_accepted >= 8:
                d_order = ORDER_POINTER_WRAP
            elif self._d.was_backpressured:
                d_order = ORDER_AFTER_BACKPRESSURE
            elif total_d_accepted == 1:
                d_order = ORDER_SINGLE
            else:
                d_order = ORDER_BURST

        d_capacity = CAP_FIFTH_REJECTED if d_offer_rejected else d_occ

        d_bp_hold = NOT_APPLICABLE
        d_bp_stable = NOT_APPLICABLE
        d_bp_limit = NOT_APPLICABLE
        if d_hold:
            current_hold = self._d.hold_cycles + 1
            d_bp_hold = (
                BP_HOLD_SINGLE_CYCLE
                if current_hold == 1
                else BP_HOLD_MULTI_CYCLE
            )
            if (
                self._d.hold_payload is not None
                and d_in_payload == self._d.hold_payload
            ):
                d_bp_stable = BP_PAYLOAD_STABLE
        if d_deliver and self._d.was_backpressured:
            d_bp_limit = BP_RELEASE_DELIVER
        elif d_accept and d_hold:
            d_bp_limit = BP_ACCEPT_WITHIN_CAPACITY

        d_no_bypass = NOT_APPLICABLE
        if d_occ == 0 and d_accept and not d_in_valid:
            d_no_bypass = NOBYPASS_EMPTY_ENQ_NO_OUT_VALID
        elif (
            d_occ >= 4
            and d_out_valid
            and d_in_valid
            and d_in_ready
            and not d_out_ready
        ):
            d_no_bypass = NOBYPASS_FULL_DEQ_ENQ_READY_ZERO
        elif d_deliver and d_head_latency == 2:
            d_no_bypass = NOBYPASS_MIN_LATENCY_TWO

        d_same_cycle = bool(d_accept and d_deliver)
        d_simul = NOT_APPLICABLE
        if d_same_cycle:
            d_simul = (
                SIMUL_STEADY_ONE_PER_CYCLE
                if self._d.prev_same_cycle
                else SIMUL_SAME_CYCLE_ENQ_DEQ
            )
        elif d_deliver:
            d_simul = SIMUL_OUTPUT_STAGE_NONEMPTY

        d_field = NOT_APPLICABLE
        if d_deliver:
            d_field = _classify_pattern(d_in_payload, D_VISIBLE_WIDTHS)

        d_zero = NOT_APPLICABLE
        d_varying = NOT_APPLICABLE
        if d_deliver:
            zero_fields = (
                int(_get(snapshot, "d_in_param")),
                int(_get(snapshot, "d_in_sink")),
                int(_get(snapshot, "d_in_denied")),
                int(_get(snapshot, "d_in_corrupt")),
            )
            if all(value == 0 for value in zero_fields):
                d_zero = FIELD_D_ZERO_OBSERVED
            if any(int(value) != 0 for value in d_in_payload):
                d_varying = FIELD_D_VARYING_VISIBLE

        # Independence: one side stalled/full, the other side progresses
        a_stall = bool(
            a_hold or (a_occ >= 4 and a_in_valid and not a_in_ready)
        )
        d_stall = bool(
            d_hold or (d_occ >= 4 and d_out_valid and not d_out_ready)
        )
        indep = NOT_APPLICABLE
        if a_stall and (d_accept or d_deliver):
            indep = INDEP_A_STALL_D_FLOW
        elif d_stall and (a_accept or a_deliver):
            indep = INDEP_D_STALL_A_FLOW

        # Update observed history after classification.
        if a_accept:
            self._a.accept_cycles.append(self._cycle)
            self._a.accept_meta.append(a_in_meta)
            self._a.accepted += 1
        if a_deliver:
            if self._a.accept_cycles:
                self._a.accept_cycles.popleft()
                self._a.accept_meta.popleft()
            self._a.delivered += 1
            self._a.was_backpressured = False
        if a_hold:
            self._a.hold_cycles += 1
            if self._a.hold_payload is None:
                self._a.hold_payload = a_out_payload
            self._a.was_backpressured = True
        else:
            self._a.hold_cycles = 0
            self._a.hold_payload = None
        self._a.prev_same_cycle = a_same_cycle

        if d_accept:
            self._d.accept_cycles.append(self._cycle)
            self._d.accepted += 1
        if d_deliver:
            if self._d.accept_cycles:
                self._d.accept_cycles.popleft()
            self._d.delivered += 1
            self._d.was_backpressured = False
        if d_hold:
            self._d.hold_cycles += 1
            if self._d.hold_payload is None:
                self._d.hold_payload = d_in_payload
            self._d.was_backpressured = True
        else:
            self._d.hold_cycles = 0
            self._d.hold_payload = None
        self._d.prev_same_cycle = d_same_cycle

        self.sample_a_buffer({
            "a_order_delivery": a_order,
            "a_capacity": a_capacity,
            "a_backpressure_hold": a_bp_hold,
            "a_backpressure_stability": a_bp_stable,
            "a_backpressure_limit": a_bp_limit,
            "a_field_pattern": a_field,
            "a_no_bypass": a_no_bypass,
            "a_simul": a_simul,
        })
        self.sample_d_buffer({
            "d_order_delivery": d_order,
            "d_capacity": d_capacity,
            "d_backpressure_hold": d_bp_hold,
            "d_backpressure_stability": d_bp_stable,
            "d_backpressure_limit": d_bp_limit,
            "d_field_pattern": d_field,
            "d_no_bypass": d_no_bypass,
            "d_simul": d_simul,
        })
        self.sample_independence({"channel_independence": indep})
        self.sample_field_boundary({
            "field_a_crop": a_crop,
            "field_d_zero_const": d_zero,
            "field_d_visible_varying": d_varying,
        })
        return None


__all__ = [
    "A_BUFFER_COVERAGE",
    "D_BUFFER_COVERAGE",
    "RESET_COVERAGE",
    "INDEPENDENCE_COVERAGE",
    "FIELD_BOUNDARY_COVERAGE",
    "FORMAL_COVERAGE_GROUPS",
    "BEHAVIOR_GROUP_REQUIREMENTS",
    "ICacheCtrlBufferCoverage",
    "NOT_APPLICABLE",
]
