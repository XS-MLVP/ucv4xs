"""Functional coverage model for the real ICacheBuffer DUT.

The model follows the design and verification specifications in
`docs/spec/design/ICacheBuffer.md` and `docs/spec/verification/ICacheBuffer.md`.
Every group keeps traceable behavior-group, requirement, checkpoint and scenario
identifiers in its description. Only top-level observable ports are sampled:
A channel delivery handshakes (`auto_out_a_valid && auto_out_a_ready`), D channel
`auto_out_d` handshakes and no-ready per-cycle `auto_in_d_valid` beats, plus
rising-edge pin state for backpressure/concurrency/reset observation.

Residuals that have no legal top-level observation path (A internal mask/data,
D internal param/size/sink) and the open reset contract are kept as gaps/deferred
in the verification specification and are never sampled from internal signals.
"""

from __future__ import annotations

from collections.abc import Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, RisingEdge

# ---------------------------------------------------------------------------
# Transaction-path coverage groups (sampled by the single monitor/checker path
# with real port snapshots; see make_*_sample and sample_* helpers below).
# ---------------------------------------------------------------------------

A_FORWARD_OBS = CoverGroupDef(
    "icachebuffer.a_forward_obs",
    (
        CoverPointDef(
            "a_delivery_inflight_before",
            {
                "inflight_1": Bin.values(1),
                "inflight_2": Bin.values(2),
                "inflight_3": Bin.values(3),
                "inflight_4_plus": Bin.range(4, 64),
            },
            description=(
                "C-A-FORWARD; scenarios A-FWD-SINGLE, A-FWD-BURST-BACKPRESSURE: "
                "outstanding A requests at an out.a delivery handshake, from the "
                "independent accepted-minus-delivered ledger."
            ),
        ),
        CoverPointDef(
            "a_delivery_was_backpressured",
            {
                "not_backpressured": Bin.values(0),
                "backpressured": Bin.values(1),
            },
            description=(
                "C-A-FORWARD; scenarios A-FWD-SINGLE, A-FWD-BURST-BACKPRESSURE: "
                "whether the delivered head request observed out.a ready=0 before "
                "its delivery handshake."
            ),
        ),
    ),
    description=(
        "G-A-FORWARD; R-A-FORWARD; C-A-FORWARD; scenarios A-FWD-SINGLE, "
        "A-FWD-BURST-BACKPRESSURE; OOD-UPSTREAM-PROTOCOL out-of-domain is not "
        "modeled here. Sampled at real out.a valid&&ready delivery handshakes."
    ),
)

A_FIELDS_OBS = CoverGroupDef(
    "icachebuffer.a_fields_obs",
    (
        CoverPointDef(
            "a_out_opcode",
            {"const_4": Bin.values(4)},
            description="C-A-CONST; scenarios A-CONST, A-PASSTHRU: observed out.a opcode equals 4'h4.",
        ),
        CoverPointDef(
            "a_out_param",
            {"const_0": Bin.values(0)},
            description="C-A-CONST; scenarios A-CONST, A-PASSTHRU: observed out.a param equals 3'h0.",
        ),
        CoverPointDef(
            "a_out_size",
            {"const_6": Bin.values(6)},
            description="C-A-CONST; scenarios A-CONST, A-PASSTHRU: observed out.a size equals 3'h6.",
        ),
        CoverPointDef(
            "a_out_source",
            {
                "source_zero": Bin.values(0),
                "source_max": Bin.values(15),
                "source_mid": Bin.range(1, 14),
            },
            description="C-A-PASSTHRU; scenarios A-PASSTHRU, A-CONST: out.a source boundary values.",
        ),
        CoverPointDef(
            "a_out_address_class",
            {
                "address_zero": Bin.values("zero"),
                "address_all_ones": Bin.values("all_ones"),
                "address_single_bit": Bin.values("single_bit"),
                "address_alternating": Bin.values("alternating"),
                "address_other": Bin.values("other"),
            },
            description=(
                "C-A-PASSTHRU; scenarios A-PASSTHRU, A-CONST: out.a 48-bit address "
                "boundary classes (port-derived; no internal RAM read)."
            ),
        ),
        CoverPointDef(
            "a_out_user_alias",
            {
                "alias_0": Bin.values(0),
                "alias_1": Bin.values(1),
                "alias_2": Bin.values(2),
                "alias_3": Bin.values(3),
            },
            description="C-A-PASSTHRU; scenarios A-PASSTHRU, A-CONST: out.a user_alias values 0..3.",
        ),
        CoverPointDef(
            "a_out_user_reqsource",
            {"const_1": Bin.values(1)},
            description="C-A-CONST; scenarios A-CONST, A-PASSTHRU: observed out.a user_reqSource equals 5'h1.",
        ),
        CoverPointDef(
            "a_out_corrupt",
            {"const_0": Bin.values(0)},
            description="C-A-CONST; scenarios A-CONST, A-PASSTHRU: observed out.a corrupt equals 1'h0.",
        ),
    ),
    description=(
        "G-A-FIELDS; R-A-CONST, R-A-PASSTHRU; C-A-CONST, C-A-PASSTHRU; "
        "scenarios A-CONST, A-PASSTHRU. Sampled at out.a valid&&ready delivery. "
        "O-A-MASK/O-A-DATA residual gap A-INTERNAL-MASK-DATA is not top-observable "
        "and is deliberately not sampled from internals."
    ),
)

D_FORWARD_OBS = CoverGroupDef(
    "icachebuffer.d_forward_obs",
    (
        CoverPointDef(
            "d_in_back_to_back",
            {
                "spaced": Bin.values(0),
                "back_to_back": Bin.values(1),
            },
            description=(
                "C-D-FORWARD; scenarios D-FWD-SINGLE, D-FWD-BURST: whether in.d "
                "valid is asserted on the cycle immediately after a prior in.d "
                "valid beat, observed per rising edge without any ready."
            ),
        ),
    ),
    description=(
        "G-D-FORWARD; R-D-FORWARD; C-D-FORWARD; scenarios D-FWD-SINGLE, "
        "D-FWD-BURST. Sampled per auto_in_d_valid beat with no ready; "
        "OOD-DOWNSTREAM-RESPONSE out-of-domain is not modeled."
    ),
)

D_FIELDS_OBS = CoverGroupDef(
    "icachebuffer.d_fields_obs",
    (
        CoverPointDef(
            "d_out_opcode",
            {
                "opcode_zero": Bin.values(0),
                "opcode_max": Bin.values(15),
                "opcode_mid": Bin.range(1, 14),
            },
            description="C-D-FIELDS; scenario D-FIELDS: in.d opcode boundary classes.",
        ),
        CoverPointDef(
            "d_out_source",
            {
                "source_zero": Bin.values(0),
                "source_max": Bin.values(15),
                "source_mid": Bin.range(1, 14),
            },
            description="C-D-FIELDS; scenario D-FIELDS: in.d source boundary classes.",
        ),
        CoverPointDef(
            "d_out_denied",
            {"denied_0": Bin.values(0), "denied_1": Bin.values(1)},
            description="C-D-FIELDS; scenario D-FIELDS: in.d denied 0/1 pass-through observation.",
        ),
        CoverPointDef(
            "d_out_corrupt",
            {"corrupt_0": Bin.values(0), "corrupt_1": Bin.values(1)},
            description="C-D-FIELDS; scenario D-FIELDS: in.d corrupt 0/1 pass-through observation.",
        ),
        CoverPointDef(
            "d_out_data_class",
            {
                "data_zero": Bin.values("zero"),
                "data_all_ones": Bin.values("all_ones"),
                "data_single_bit": Bin.values("single_bit"),
                "data_alternating": Bin.values("alternating"),
                "data_other": Bin.values("other"),
            },
            description=(
                "C-D-FIELDS; scenario D-FIELDS: in.d 256-bit data boundary classes "
                "derived from the top-level output port."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "d_denied_x_corrupt",
            ("d_out_denied", "d_out_corrupt"),
            description="C-D-FIELDS; scenario D-FIELDS: denied/corrupt result-domain cross (0/1 x 0/1).",
        ),
    ),
    description=(
        "G-D-FIELDS; R-D-FIELDS; C-D-FIELDS; scenario D-FIELDS. Sampled at each "
        "auto_in_d_valid beat (no ready). O-D-PARAM/O-D-SIZE/O-D-SINK residual gap "
        "D-INTERNAL-PARAM-SIZE-SINK is not top-observable and is not sampled from internals."
    ),
)

# ---------------------------------------------------------------------------
# Pin-level coverage groups (bound to real DUT XData pins and sampled by
# Execution-owned rising-edge collectors).
# ---------------------------------------------------------------------------

A_BUFFER_OBS = CoverGroupDef(
    "icachebuffer.a_buffer_obs",
    (
        CoverPointDef(
            "a_in_valid",
            {"valid_0": Bin.values(0), "valid_1": Bin.values(1)},
            description="C-A-BUFFER; scenario A-BUFFER: auto_in_a_valid level at rising clock edge.",
        ),
        CoverPointDef(
            "a_in_ready",
            {"ready_0": Bin.values(0), "ready_1": Bin.values(1)},
            description="C-A-BUFFER; scenario A-BUFFER: auto_in_a_ready level; ready_0 marks full/backpressure candidate.",
        ),
        CoverPointDef(
            "a_out_valid",
            {"valid_0": Bin.values(0), "valid_1": Bin.values(1)},
            description="C-A-BUFFER; scenario A-BUFFER: auto_out_a_valid level at rising clock edge.",
        ),
        CoverPointDef(
            "a_out_ready",
            {"ready_0": Bin.values(0), "ready_1": Bin.values(1)},
            description="C-A-BUFFER; scenario A-BUFFER: auto_out_a_ready level used for downstream backpressure.",
        ),
    ),
    crosses=(
        CrossDef(
            "a_accept_handshake",
            ("a_in_valid", "a_in_ready"),
            description="C-A-BUFFER; scenario A-BUFFER: in.a valid x ready handshake/idle/backpressure cross.",
        ),
        CrossDef(
            "a_deliver_handshake",
            ("a_out_valid", "a_out_ready"),
            description="C-A-BUFFER; scenario A-BUFFER: out.a valid x ready delivery/backpressure cross.",
        ),
    ),
    description=(
        "G-A-BUFFER; R-A-BUFFER; C-A-BUFFER; scenario A-BUFFER. Rising-edge pin "
        "sample of real A handshake levels; candidate capacity 4/full condition "
        "stays inferred gap until confirmed."
    ),
)

D_BUFFER_OBS = CoverGroupDef(
    "icachebuffer.d_buffer_obs",
    (
        CoverPointDef(
            "d_out_valid",
            {"valid_0": Bin.values(0), "valid_1": Bin.values(1)},
            description="C-D-BUFFER; scenario D-BUFFER: auto_out_d_valid level at rising clock edge.",
        ),
        CoverPointDef(
            "d_out_ready",
            {
                "ready_high": Bin.values(1),
                "ready_not_high_observation": Bin.default(),
            },
            description=(
                "C-D-BUFFER; scenario D-BUFFER: auto_out_d_ready observed level; "
                "candidate constant high is inferred, any non-high value increments "
                "the non-normal default observation bin rather than assuming an oracle."
            ),
        ),
        CoverPointDef(
            "d_in_valid",
            {"valid_0": Bin.values(0), "valid_1": Bin.values(1)},
            description=(
                "C-D-BUFFER; scenario D-BUFFER: auto_in_d_valid per-cycle beat with "
                "no ready port; every valid beat is an output event."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "d_accept_handshake",
            ("d_out_valid", "d_out_ready"),
            description=(
                "C-D-BUFFER; scenario D-BUFFER: out.d valid x ready accept/idle "
                "cross for the observable ready-high domain."
            ),
        ),
    ),
    description=(
        "G-D-BUFFER; R-D-BUFFER; C-D-BUFFER; scenario D-BUFFER. Rising-edge pin "
        "sample. Candidate out.d ready constant 1/full unreachable is an inferred "
        "gap; non-high ready is preserved as default observation, not an oracle."
    ),
)

CHANNEL_OBS = CoverGroupDef(
    "icachebuffer.channel_independence_obs",
    (
        CoverPointDef(
            "a_out_valid",
            {"valid_0": Bin.values(0), "valid_1": Bin.values(1)},
            description="C-CHANNEL-INDEPENDENCE; scenario INDEP-CONCURRENT: A channel delivery-valid activity.",
        ),
        CoverPointDef(
            "a_out_ready",
            {"ready_0": Bin.values(0), "ready_1": Bin.values(1)},
            description="C-CHANNEL-INDEPENDENCE; scenario INDEP-CONCURRENT: A channel downstream backpressure level.",
        ),
        CoverPointDef(
            "d_out_valid",
            {"valid_0": Bin.values(0), "valid_1": Bin.values(1)},
            description="C-CHANNEL-INDEPENDENCE; scenario INDEP-CONCURRENT: D channel out.d offer activity.",
        ),
        CoverPointDef(
            "d_in_valid",
            {"valid_0": Bin.values(0), "valid_1": Bin.values(1)},
            description="C-CHANNEL-INDEPENDENCE; scenario INDEP-CONCURRENT: D channel in.d output beat activity (no ready).",
        ),
    ),
    crosses=(
        CrossDef(
            "a_delivery_d_output_cross",
            ("a_out_valid", "d_in_valid"),
            description="C-CHANNEL-INDEPENDENCE; scenario INDEP-CONCURRENT: concurrent A delivery-valid and D output beat cross.",
        ),
        CrossDef(
            "a_backpressure_d_output_cross",
            ("a_out_ready", "d_in_valid"),
            description="C-CHANNEL-INDEPENDENCE; scenario INDEP-CONCURRENT: A backpressure observed together with D output activity.",
        ),
    ),
    description=(
        "G-CHANNEL-INDEPENDENCE; R-CHANNEL-INDEPENDENCE; "
        "C-CHANNEL-INDEPENDENCE; scenario INDEP-CONCURRENT. Rising-edge pin "
        "sample of both channels; system-level cross-channel arbitration remains "
        "out-of-domain for INDEP-CONCURRENT."
    ),
)

RESET_OBS = CoverGroupDef(
    "icachebuffer.reset_observation_obs",
    (
        CoverPointDef(
            "reset_level",
            {"reset_0": Bin.values(0), "reset_1": Bin.values(1)},
            description=(
                "C-RESET; scenario RESET-INFLIGHT deferred: external reset pin level "
                "as a precondition observation only; does not assert in-flight "
                "cancel/retain semantics."
            ),
        ),
    ),
    description=(
        "G-RESET; R-RESET; C-RESET; scenario RESET-INFLIGHT deferred. R-RESET is "
        "open; this group only samples the real reset pin level and makes no "
        "correctness claim about in-flight cancellation, retention or release."
    ),
)

# Public registries used by the environment and consistency self-checks.
TRANSACTION_GROUP_SPECS = {
    "a_forward_obs": (A_FORWARD_OBS, "icachebuffer.a_forward_obs"),
    "a_fields_obs": (A_FIELDS_OBS, "icachebuffer.a_fields_obs"),
    "d_forward_obs": (D_FORWARD_OBS, "icachebuffer.d_forward_obs"),
    "d_fields_obs": (D_FIELDS_OBS, "icachebuffer.d_fields_obs"),
}

PIN_GROUP_SPECS = {
    "a_buffer_obs": (
        A_BUFFER_OBS,
        "icachebuffer.a_buffer_obs",
        {
            "a_in_valid": "auto_in_a_valid",
            "a_in_ready": "auto_in_a_ready",
            "a_out_valid": "auto_out_a_valid",
            "a_out_ready": "auto_out_a_ready",
        },
    ),
    "d_buffer_obs": (
        D_BUFFER_OBS,
        "icachebuffer.d_buffer_obs",
        {
            "d_out_valid": "auto_out_d_valid",
            "d_out_ready": "auto_out_d_ready",
            "d_in_valid": "auto_in_d_valid",
        },
    ),
    "channel_independence_obs": (
        CHANNEL_OBS,
        "icachebuffer.channel_independence_obs",
        {
            "a_out_valid": "auto_out_a_valid",
            "a_out_ready": "auto_out_a_ready",
            "d_out_valid": "auto_out_d_valid",
            "d_in_valid": "auto_in_d_valid",
        },
    ),
    "reset_observation_obs": (
        RESET_OBS,
        "icachebuffer.reset_observation_obs",
        {"reset_level": "reset"},
    ),
}

ALL_GROUP_DEFS = tuple(
    definition for definition, _ in TRANSACTION_GROUP_SPECS.values()
) + tuple(spec[0] for spec in PIN_GROUP_SPECS.values())

# Exact checkpoint ID -> (coverage group instance, sampling entry). String
# constants are kept literal so structural checkpoint-link checks can match
# every signed design checkpoint without evaluating project code.
CHECKPOINT_LINKS = {
    "C-A-FORWARD": ("icachebuffer.a_forward_obs", "sample_a_delivery"),
    "C-A-CONST": ("icachebuffer.a_fields_obs", "sample_a_delivery"),
    "C-A-PASSTHRU": ("icachebuffer.a_fields_obs", "sample_a_delivery"),
    "C-A-BUFFER": ("icachebuffer.a_buffer_obs", "bind_pin_groups"),
    "C-D-FORWARD": ("icachebuffer.d_forward_obs", "sample_d_in"),
    "C-D-FIELDS": ("icachebuffer.d_fields_obs", "sample_d_in"),
    "C-D-BUFFER": ("icachebuffer.d_buffer_obs", "bind_pin_groups"),
    "C-CHANNEL-INDEPENDENCE": ("icachebuffer.channel_independence_obs", "bind_pin_groups"),
    "C-RESET": ("icachebuffer.reset_observation_obs", "bind_pin_groups"),
}
CHECKPOINT_IDS = tuple(CHECKPOINT_LINKS)

# Explicit traceability metadata for legal stimulus, sampling phase/condition and
# the independent comparison path (the environment/checker wiring is implemented
# in the environment stage; these entries do not claim an executed comparison).
SAMPLING_CONTRACTS = {
    "C-A-FORWARD": {
        "scenarios": ("A-FWD-SINGLE", "A-FWD-BURST-BACKPRESSURE"),
        "phase": "posedge clock at auto_out_a_valid && auto_out_a_ready delivery handshake",
        "valid_condition": "A delivery fire; snapshot from real out.a ports and independent in.a history",
        "comparison_owner": "A input-history FIFO checker in shared monitor/consumer path",
    },
    "C-A-CONST": {
        "scenarios": ("A-CONST",),
        "phase": "posedge clock at auto_out_a_valid && auto_out_a_ready delivery handshake",
        "valid_condition": "A delivery fire; five exported constant fields sampled from out.a",
        "comparison_owner": "constant answer table checker (4/0/6/1/0) in shared consumer path",
    },
    "C-A-PASSTHRU": {
        "scenarios": ("A-PASSTHRU", "A-CONST"),
        "phase": "posedge clock at auto_out_a_valid && auto_out_a_ready delivery handshake",
        "valid_condition": "A delivery fire; source/address/user_alias sampled from out.a",
        "comparison_owner": "A input-history FIFO bitwise field checker in shared consumer path",
    },
    "C-A-BUFFER": {
        "scenarios": ("A-BUFFER",),
        "phase": "posedge clock pin levels of in.a and out.a handshake signals",
        "valid_condition": "in.a accept = valid&&ready; out.a deliver = valid&&ready; backpressure via out.a ready=0",
        "comparison_owner": "port handshake conservation and capacity observation in shared checker",
    },
    "C-D-FORWARD": {
        "scenarios": ("D-FWD-SINGLE", "D-FWD-BURST"),
        "phase": "posedge clock at every auto_in_d_valid=1 beat; no ready port",
        "valid_condition": "in.d valid beat is an unconditional output event; out.d accept is valid&&ready",
        "comparison_owner": "D input-history FIFO order/exactly-once checker in shared consumer path",
    },
    "C-D-FIELDS": {
        "scenarios": ("D-FIELDS",),
        "phase": "posedge clock at every auto_in_d_valid=1 beat; no ready port",
        "valid_condition": "in.d valid beat; five exported fields sampled from auto_in_d",
        "comparison_owner": "D input-history FIFO bitwise field checker in shared consumer path",
    },
    "C-D-BUFFER": {
        "scenarios": ("D-BUFFER",),
        "phase": "posedge clock pin levels of out.d valid/ready and in.d valid",
        "valid_condition": "out.d accept = auto_out_d_valid && auto_out_d_ready; in.d valid is per-cycle event",
        "comparison_owner": "port handshake conservation and D full-reachability observation in shared checker",
    },
    "C-CHANNEL-INDEPENDENCE": {
        "scenarios": ("INDEP-CONCURRENT",),
        "phase": "posedge clock same-cycle sampling of both A and D channel pins",
        "valid_condition": "concurrent A valid/ready and D out.d/in.d activity levels from real ports",
        "comparison_owner": "two independent per-channel history FIFOs in shared consumer path",
    },
    "C-RESET": {
        "scenarios": ("RESET-INFLIGHT",),
        "phase": "posedge clock external reset pin level observation only",
        "valid_condition": "reset pin 0/1 observation as precondition; in-flight semantics remain open/deferred",
        "comparison_owner": "no independent in-flight reset oracle yet (R-RESET open)",
    },
}

# ---------------------------------------------------------------------------
# Snapshot classification and sampling helpers.
# ---------------------------------------------------------------------------


def _bit_is_alternating(value: int, width: int) -> bool:
    even = sum(1 << bit for bit in range(0, width, 2))
    odd = sum(1 << bit for bit in range(1, width, 2))
    return value == even or value == odd


def classify_address(value: int) -> str:
    """Classify a top-level 48-bit A address into boundary classes."""
    value = int(value) & ((1 << 48) - 1)
    if value == 0:
        return "zero"
    if value == (1 << 48) - 1:
        return "all_ones"
    if value & (value - 1) == 0:
        return "single_bit"
    if _bit_is_alternating(value, 48):
        return "alternating"
    return "other"


def classify_data(value: int) -> str:
    """Classify a top-level 256-bit D data beat into boundary classes."""
    value = int(value) & ((1 << 256) - 1)
    if value == 0:
        return "zero"
    if value == (1 << 256) - 1:
        return "all_ones"
    if value & (value - 1) == 0:
        return "single_bit"
    if _bit_is_alternating(value, 256):
        return "alternating"
    return "other"


def make_a_delivery_sample(
    *,
    opcode: int,
    param: int,
    size: int,
    source: int,
    address: int,
    user_alias: int,
    user_reqsource: int,
    corrupt: int,
    was_backpressured: int | bool = 0,
    inflight_before: int = 1,
) -> dict:
    """Build the A delivery-handshake snapshot from real out.a port values."""
    return {
        "a_out_opcode": int(opcode) & 0xF,
        "a_out_param": int(param) & 0x7,
        "a_out_size": int(size) & 0x7,
        "a_out_source": int(source) & 0xF,
        "a_out_address_class": classify_address(address),
        "a_out_user_alias": int(user_alias) & 0x3,
        "a_out_user_reqsource": int(user_reqsource) & 0x1F,
        "a_out_corrupt": int(corrupt) & 0x1,
        "a_delivery_was_backpressured": int(bool(was_backpressured)),
        "a_delivery_inflight_before": int(inflight_before),
    }


def make_d_in_sample(
    *,
    opcode: int,
    source: int,
    denied: int,
    data: int,
    corrupt: int,
    back_to_back: int | bool = 0,
) -> dict:
    """Build the D in.d valid-beat snapshot from real auto_in_d port values."""
    return {
        "d_out_opcode": int(opcode) & 0xF,
        "d_out_source": int(source) & 0xF,
        "d_out_denied": int(bool(denied)),
        "d_out_corrupt": int(bool(corrupt)),
        "d_out_data_class": classify_data(data),
        "d_in_back_to_back": int(bool(back_to_back)),
    }


def _iter_groups(groups) -> tuple:
    if isinstance(groups, Mapping):
        return tuple(groups.values())
    return tuple(groups)


def sample_a_delivery(groups, **values) -> dict:
    """Sample A transaction coverage groups for one real delivery handshake."""
    snapshot = make_a_delivery_sample(**values)
    for group in _iter_groups(groups):
        group.sample(snapshot)
    return snapshot


def sample_d_in(groups, **values) -> dict:
    """Sample D transaction coverage groups for one real in.d valid beat."""
    snapshot = make_d_in_sample(**values)
    for group in _iter_groups(groups):
        group.sample(snapshot)
    return snapshot


def instantiate_transaction_groups(*, capture: bool = True) -> dict:
    """Create the transaction-sampled official coverage group instances."""
    return {
        key: definition.instantiate(instance, capture=capture)
        for key, (definition, instance) in TRANSACTION_GROUP_SPECS.items()
    }


def bind_pin_groups(dut, *, capture: bool = True) -> dict:
    """Create and bind pin-level groups to the real DUT clock and XData ports.

    The returned groups are passed to `Execution(backend, coverage=[...])` by
    the environment. Transaction groups are sampled separately by the monitor
    that already consumes the checked snapshots.
    """
    clock = (
        dut.GetXClock()
        if callable(getattr(dut, "GetXClock", None))
        else getattr(dut, "xclock")
    )
    groups = {}
    for key, (definition, instance, field_map) in PIN_GROUP_SPECS.items():
        fields = {source: getattr(dut, port) for source, port in field_map.items()}
        group = definition.instantiate(instance, capture=capture)
        group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
        groups[key] = group
    return groups


def build_coverage_groups(dut, *, capture: bool = True) -> tuple[dict, dict]:
    """Return (bound pin groups, manual transaction groups) for env integration."""
    return (
        bind_pin_groups(dut, capture=capture),
        instantiate_transaction_groups(capture=capture),
    )
