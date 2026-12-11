"""Functional coverage for stable RXRSP leaf-port observations.

See docs/spec/design/rxrsp.md and docs/spec/verification/rxrsp.md for the
behavior families, checkpoints and histories. The consumer that checks a
transaction must sample the same stable native snapshot once per position.
Candidate comparisons and completion accounting stay in the checker.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


# RXRSP-VALID / RXRSP-S-VALID-LEVEL
_VALID_TRACE = "RXRSP-CP-VALID"
# RXRSP-MSHR-PROJECTION / RXRSP-S-TXNID-VIEW
_IDENTITY_TRACE = "RXRSP-CP-MSHR-PROJECTION"
# RXRSP-OPCODE-EXTENSION / RXRSP-S-OPCODE-WIDTH
_OPCODE_TRACE = "RXRSP-CP-OPCODE-EXTENSION"

# name, native pin suffix, width, checkpoint
_RESPONSE_FIELDS = (
    # RXRSP-SRCID / RXRSP-S-SRCID-BITS
    ("src_id", "srcID", 11, "RXRSP-CP-SRCID"),
    # RXRSP-DBID / RXRSP-S-DBID-BITS
    ("db_id", "dbID", 12, "RXRSP-CP-DBID"),
    # RXRSP-RESP / RXRSP-S-RESP-BITS
    ("resp", "resp", 3, "RXRSP-CP-RESP"),
    # RXRSP-PCRDTYPE / RXRSP-S-PCRDTYPE-BITS
    ("pcrd_type", "pCrdType", 4, "RXRSP-CP-PCRDTYPE"),
    # RXRSP-RESPERR / RXRSP-S-RESPERR-BITS
    ("resp_err", "respErr", 2, "RXRSP-CP-RESPERR"),
    # RXRSP-TRACETAG / RXRSP-S-TRACETAG-BIT
    ("trace_tag", "traceTag", 1, "RXRSP-CP-TRACETAG"),
)
_INPUT_WIDTHS = {
    "io_out_valid": 1,
    "io_out_bits_txnID": 12,
    "io_out_bits_opcode": 5,
    **{f"io_out_bits_{pin}": width for _, pin, width, _ in _RESPONSE_FIELDS},
}
_OUTPUT_WIDTHS = {
    "io_in_valid": 1,
    "io_in_mshrId": 8,
    "io_in_respInfo_chiOpcode": 7,
    **{f"io_in_respInfo_{pin}": width for _, pin, width, _ in _RESPONSE_FIELDS},
}
_WIDE_BACKGROUND = {"src_id": (0x415, 0x26A), "db_id": (0xA69, 0x356)}
_NO_ADJACENT_EVENT = -1


def _values(count):
    return {f"value_{value:02x}": value for value in range(count)}


def _wide_patterns(width):
    return {
        "zero": 0,
        "all_ones": (1 << width) - 1,
        **{f"bit_{bit}": 1 << bit for bit in range(width)},
    }


def _point(name, values, trace):
    return CoverPointDef(
        name, {label: Bin.values(value) for label, value in values.items()},
        description=trace,
    )


def _valid_cross(name, width, values, trace):
    # A native point with exact bins for the joint observation. The high bit
    # encodes observed output valid and the lower bits preserve the other axis.
    return _point(f"valid_x_{name}", {
        f"v{valid}_{label}": (valid << width) | value
        for valid in (0, 1)
        for label, value in values.items()
    }, trace)


# RXRSP-G-VALID: observed io_in_valid and adjacent native snapshots from H1–H3.
VALID = CoverGroupDef("rxrsp.valid", (
    _point("valid", _values(2), _VALID_TRACE),
    _point("valid_only_transition", {"rising": 1, "falling": 2}, _VALID_TRACE),
    _point("repeat_input_valid", _values(2), _VALID_TRACE),
    _point("fields_update_at_valid", _values(2), _VALID_TRACE),
))

# RXRSP-G-VISIBLE-IDENTITY: I1 boundaries and I2 actual high-bit perturbations.
_MSHR_PATTERNS = {**_wide_patterns(8), "below_msb": 0x7F, "alias_base": 0x5A}
VISIBLE_IDENTITY = CoverGroupDef("rxrsp.visible_identity", (
    _point("mshr_id", _MSHR_PATTERNS, _IDENTITY_TRACE),
    _valid_cross("mshr_id", 8, _MSHR_PATTERNS, _IDENTITY_TRACE),
    _valid_cross("txn_high_bit", 2, {f"bit_{bit}": bit - 8 for bit in range(8, 12)}, _IDENTITY_TRACE),
))

# RXRSP-G-OPCODE-FORMAT: O1 observed seven-bit value and its two segments.
_OPCODE_VALUES = _values(32)
OPCODE_FORMAT = CoverGroupDef("rxrsp.opcode_format", (
    _point("opcode_low", _OPCODE_VALUES, _OPCODE_TRACE),
    _point("opcode_upper", {"zero": 0}, _OPCODE_TRACE),
    _valid_cross("opcode", 7, _OPCODE_VALUES, _OPCODE_TRACE),
    _point("opcode_boundary_transition", {
        "below_to_msb": (0x0F << 7) | 0x10,
        "msb_to_max": (0x10 << 7) | 0x1F,
        "max_to_below": (0x1F << 7) | 0x0F,
    }, _OPCODE_TRACE),
))


def _field_points():
    for name, _, width, trace in _RESPONSE_FIELDS:
        if name in _WIDE_BACKGROUND:
            a, b = _WIDE_BACKGROUND[name]
            values = {**_wide_patterns(width), "background_a": a, "background_b": b}
        else:
            values = _values(1 << width)
        yield _point(name, values, trace)
        yield _valid_cross(name, width, values, trace)


# RXRSP-G-RESPONSE-FIELDS: F1–F3 raw outputs and selected joint values.
RESPONSE_FIELDS = CoverGroupDef("rxrsp.response_fields", (
    *_field_points(),
    _point("resp_x_resp_err", {
        "resp4_err1": (4 << 2) | 1,
        "resp1_err2": (1 << 2) | 2,
        "resp4_err2": (4 << 2) | 2,
    }, "RXRSP-CP-RESP / RXRSP-S-RESP-BITS / RXRSP-CP-RESPERR / RXRSP-S-RESPERR-BITS"),
))

# Deferred checkpoints and their missing observation. These entries support
# coverage-to-contract reconciliation and are outside the native capture groups.
OPEN_CHECKPOINTS = {
    # RXRSP-G-PRODUCER-ADMISSION
    "RXRSP-CP-PROTOCOL-LEGALITY": (
        "RXRSP-PROTOCOL-LEGALITY",
        "RXRSP-S-PRODUCER-ENCODING",
        "Producer emit event and CHI encoding and admission contract",
    ),
    "RXRSP-CP-PRODUCER-VALID": (
        "RXRSP-PRODUCER-VALID",
        "RXRSP-S-PRODUCER-HISTORY",
        "Producer and slice history, actual sampling point, and timing contract",
    ),
    # RXRSP-G-IDENTITY-OWNERSHIP
    "RXRSP-CP-IDENTITY-CONTRACT": (
        "RXRSP-IDENTITY-CONTRACT",
        "RXRSP-S-INFLIGHT-IDENTITY",
        "Allocation and matching contract with actual match and release",
    ),
    # RXRSP-G-CONSUMER-HANDOFF
    "RXRSP-CP-FIELD-SEMANTICS": (
        "RXRSP-FIELD-SEMANTICS",
        "RXRSP-S-FIELD-CONSUMPTION",
        "Field validity contract with actual consumer read enable and bits",
    ),
    "RXRSP-CP-CONSUMER-COMPLETION": (
        "RXRSP-CONSUMER-COMPLETION",
        "RXRSP-S-CONSUMER-TERMINAL",
        "Consumer completion contract and actual route, side effects and terminal state",
    ),
}


def _copy_ports(ports, widths):
    readings = {}
    for pin, width in widths.items():
        value = ports[pin]
        if not isinstance(value, int) or not 0 <= value < (1 << width):
            raise ValueError(f"{pin}: expected a {width}-bit native readback, got {value!r}")
        readings[pin] = value
    return readings


def _adjacent_values(previous, inputs, outputs):
    fields = {
        "valid_only_transition": _NO_ADJACENT_EVENT,
        "repeat_input_valid": _NO_ADJACENT_EVENT,
        "fields_update_at_valid": _NO_ADJACENT_EVENT,
        "valid_x_txn_high_bit": _NO_ADJACENT_EVENT,
        "opcode_boundary_transition": _NO_ADJACENT_EVENT,
    }
    if previous is None:
        return fields

    old_inputs, old_outputs = previous
    valid = outputs["io_in_valid"]
    old_valid = old_outputs["io_in_valid"]
    changed = {pin for pin, value in inputs.items() if old_inputs[pin] != value}
    if changed == {"io_out_valid"}:
        fields["valid_only_transition"] = (old_valid << 1) | valid
    if old_valid == valid:
        if not changed:
            fields["repeat_input_valid"] = valid
        elif "io_out_valid" not in changed and old_outputs != outputs:
            fields["fields_update_at_valid"] = valid

    if changed == {"io_out_bits_txnID"}:
        old_txn = old_inputs["io_out_bits_txnID"]
        txn = inputs["io_out_bits_txnID"]
        delta = old_txn ^ txn
        if txn & 0xFF == 0x5A and delta in (0x100, 0x200, 0x400, 0x800):
            high_bit = delta.bit_length() - 9
            fields["valid_x_txn_high_bit"] = (valid << 2) | high_bit

    if changed == {"io_out_bits_opcode"}:
        old_opcode = old_outputs["io_in_respInfo_chiOpcode"]
        opcode = outputs["io_in_respInfo_chiOpcode"]
        fields["opcode_boundary_transition"] = (old_opcode << 7) | opcode
    return fields


class RxrspCoverage:
    """Manual Toffee sampler for one native transaction stream.

    The monitor supplies complete native pin readbacks after combination
    settles. The caller verifies the stable position and consumes it through
    the checker and this sampler in the same path. Pass actual readbacks even
    when the candidate comparison fails, and preserve that failure separately.
    Call start_history() between unrelated input histories. For local self-checks
    instantiate with capture=False, then inspect report() locally.
    """

    def __init__(self, *, capture=True):
        prefix = "rxrsp" if capture else "rxrsp.selftest"
        self._valid = VALID.instantiate(f"{prefix}.valid", capture=capture)
        self._identity = VISIBLE_IDENTITY.instantiate(f"{prefix}.visible_identity", capture=capture)
        self._opcode = OPCODE_FORMAT.instantiate(f"{prefix}.opcode_format", capture=capture)
        self._fields = RESPONSE_FIELDS.instantiate(f"{prefix}.response_fields", capture=capture)
        self.start_history()

    def start_history(self):
        """Break adjacency while retaining accumulated bin counts."""
        self._previous = None

    def sample(self, *, inputs, outputs):
        """Sample actual values keyed by native pin name after stable observation."""
        inputs = _copy_ports(inputs, _INPUT_WIDTHS)
        outputs = _copy_ports(outputs, _OUTPUT_WIDTHS)
        adjacent = _adjacent_values(self._previous, inputs, outputs)
        valid = outputs["io_in_valid"]
        mshr_id = outputs["io_in_mshrId"]
        opcode = outputs["io_in_respInfo_chiOpcode"]

        self._valid.sample({
            "valid": valid,
            "valid_only_transition": adjacent["valid_only_transition"],
            "repeat_input_valid": adjacent["repeat_input_valid"],
            "fields_update_at_valid": adjacent["fields_update_at_valid"],
        })
        self._identity.sample({
            "mshr_id": mshr_id,
            "valid_x_mshr_id": (valid << 8) | mshr_id,
            "valid_x_txn_high_bit": adjacent["valid_x_txn_high_bit"],
        })
        self._opcode.sample({
            "opcode_low": opcode & 0x1F,
            "opcode_upper": opcode >> 5,
            "valid_x_opcode": (valid << 7) | opcode,
            "opcode_boundary_transition": adjacent["opcode_boundary_transition"],
        })
        fields = {}
        for name, pin, width, _ in _RESPONSE_FIELDS:
            observed = outputs[f"io_in_respInfo_{pin}"]
            fields[name] = observed
            fields[f"valid_x_{name}"] = (valid << width) | observed
        fields["resp_x_resp_err"] = (fields["resp"] << 2) | fields["resp_err"]
        self._fields.sample(fields)
        self._previous = inputs, outputs

    def report(self):
        """Return each underlying native report for local self-check assertions."""
        return {
            "valid": self._valid.report(),
            "visible_identity": self._identity.report(),
            "opcode_format": self._opcode.report(),
            "response_fields": self._fields.report(),
        }
