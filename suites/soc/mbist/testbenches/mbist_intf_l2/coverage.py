"""Checked, stable-window functional coverage for the MBIST L2 leaf."""

from dataclasses import dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef


@dataclass(frozen=True)
class Field:
    name: str
    width: int
    requirement: str
    checkpoint: str
    scenario: str
    mixed: tuple[int, ...] = ()

    @property
    def description(self):
        return f"{self.requirement} / {self.checkpoint} / {self.scenario}"

    def point(self, checkpoint_id):
        bins = {"zero": Bin.values(0)}
        if self.width == 1:
            bins["one"] = Bin.values(1)
        else:
            bins["all_ones"] = Bin.values((1 << self.width) - 1)
            for bit in range(self.width):
                bins[f"bit_{bit}"] = Bin.values(1 << bit)
            for index, value in enumerate(self.mixed, start=1):
                bins[f"mixed_{index}"] = Bin.values(value)
        return CoverPointDef(self.name, bins, description=checkpoint_id)


def _data_pattern(base):
    return sum((base ^ (word * 0x01020408)) << (32 * word) for word in range(8))


# Logical monitor fields. The environment owns their physical pin bindings.
ARRAY = Field(
    "array", 7, "REQ-FWD-ARRAY", "C-FWD-ARRAY", "SC-SELECT-ARRAY", (0x25, 0x52),
)
ALL = Field("all", 1, "REQ-FWD-ALL", "C-FWD-ALL", "SC-SELECT-ALL")
REQ = Field("req", 1, "REQ-FWD-REQ", "C-FWD-REQ", "SC-SELECT-REQ")
WRITEEN = Field("writeen", 1, "REQ-FWD-WRITEEN", "C-FWD-WRITEEN", "SC-WRITE-ENABLE")
BE = Field(
    "be", 64, "REQ-FWD-BE", "C-FWD-BE", "SC-WRITE-MASK",
    (0x96E21740B509C36A, 0x35108D2F4AC7E9B6),
)
ADDR = Field(
    "addr", 13, "REQ-FWD-ADDR", "C-FWD-ADDR", "SC-WRITE-ADDR", (0x0123, 0x14C1),
)
INDATA = Field(
    "indata", 256, "REQ-FWD-INDATA", "C-FWD-INDATA", "SC-WRITE-DATA",
    (_data_pattern(0x96E2174B), _data_pattern(0x45A1C268)),
)
READEN = Field("readen", 1, "REQ-FWD-READEN", "C-FWD-READEN", "SC-READ-ENABLE")
ADDR_RD = Field(
    "addr_rd", 13, "REQ-FWD-ADDR-RD", "C-FWD-ADDR-RD", "SC-READ-ADDR", (0x1204, 0x06E2),
)
ACK = Field("ack", 1, "REQ-RET-ACK", "C-RET-ACK", "SC-RETURN-ACK")
OUTDATA = Field(
    "outdata", 256, "REQ-RET-OUTDATA", "C-RET-OUTDATA", "SC-RETURN-DATA",
    (_data_pattern(0x531DC8A6), _data_pattern(0x8B640FE3)),
)

# Each family uses the same complete snapshot and compares both interface directions.
FAMILIES = {
    "COV-SELECT": (ARRAY, ALL, REQ),          # G-SELECT / CK-SELECT
    "COV-WRITE": (WRITEEN, BE, ADDR, INDATA), # G-WRITE / CK-WRITE
    "COV-READ": (READEN, ADDR_RD),            # G-READ / CK-READ
    "COV-RETURN": (ACK, OUTDATA),            # G-RETURN / CK-RETURN
}

def _binary_cross(name, signal_names, description):
    bins = {}
    for value in range(1 << len(signal_names)):
        label = "_".join(
            f"{signal}={((value >> shift) & 1)}"
            for shift, signal in enumerate(signal_names)
        )
        bins[label] = Bin.values(value)
    return CoverPointDef(name, bins, description=description)


SELECT_CROSS = _binary_cross("req_all", ("req", "all"), "C-FWD-ARRAY / SC-SELECT-ARRAY")
WRITE_CROSS = _binary_cross("req_writeen", ("req", "writeen"), "C-FWD-BE / SC-WRITE-MASK")
READ_CROSS = _binary_cross(
    "req_readen_writeen", ("req", "readen", "writeen"),
    "C-FWD-ADDR-RD / SC-READ-ADDR",
)
RETURN_CROSS = _binary_cross("req_ack", ("req", "ack"), "C-RET-OUTDATA / SC-RETURN-DATA")

COVERAGE_GROUPS = {
    "COV-SELECT": CoverGroupDef("COV-SELECT", (
        ARRAY.point("C-FWD-ARRAY"),
        ALL.point("C-FWD-ALL"),
        REQ.point("C-FWD-REQ"),
        SELECT_CROSS,
    )),
    "COV-WRITE": CoverGroupDef("COV-WRITE", (
        WRITEEN.point("C-FWD-WRITEEN"),
        BE.point("C-FWD-BE"),
        ADDR.point("C-FWD-ADDR"),
        INDATA.point("C-FWD-INDATA"),
        WRITE_CROSS,
    )),
    "COV-READ": CoverGroupDef("COV-READ", (
        READEN.point("C-FWD-READEN"),
        ADDR_RD.point("C-FWD-ADDR-RD"),
        READ_CROSS,
    )),
    "COV-RETURN": CoverGroupDef("COV-RETURN", (
        ACK.point("C-RET-ACK"),
        OUTDATA.point("C-RET-OUTDATA"),
        RETURN_CROSS,
    )),
}

# Checkpoint-to-sample contract for the future monitor. A sample is eligible
# only after the complete stable-window snapshot passed all 11 CK comparisons
# and its input readback matched the frozen driver vector.
CHECKPOINT_TO_GROUP = {
    field.checkpoint: group_name
    for group_name, fields in FAMILIES.items()
    for field in fields
}
CHECKPOINT_TO_SCENARIO = {
    field.checkpoint: field.scenario
    for fields in FAMILIES.values()
    for field in fields
}
CHECKPOINT_TO_POINT = {
    field.checkpoint: field.name
    for fields in FAMILIES.values()
    for field in fields
}

# Explicit inventory consumed by stage audits and later environment wiring.
coverage_checks = {
    "C-FWD-ARRAY": ("COV-SELECT", "array", "SC-SELECT-ARRAY", "G-SELECT", "CK-SELECT"),
    "C-FWD-ALL": ("COV-SELECT", "all", "SC-SELECT-ALL", "G-SELECT", "CK-SELECT"),
    "C-FWD-REQ": ("COV-SELECT", "req", "SC-SELECT-REQ", "G-SELECT", "CK-SELECT"),
    "C-FWD-WRITEEN": ("COV-WRITE", "writeen", "SC-WRITE-ENABLE", "G-WRITE", "CK-WRITE"),
    "C-FWD-BE": ("COV-WRITE", "be", "SC-WRITE-MASK", "G-WRITE", "CK-WRITE"),
    "C-FWD-ADDR": ("COV-WRITE", "addr", "SC-WRITE-ADDR", "G-WRITE", "CK-WRITE"),
    "C-FWD-INDATA": ("COV-WRITE", "indata", "SC-WRITE-DATA", "G-WRITE", "CK-WRITE"),
    "C-FWD-READEN": ("COV-READ", "readen", "SC-READ-ENABLE", "G-READ", "CK-READ"),
    "C-FWD-ADDR-RD": ("COV-READ", "addr_rd", "SC-READ-ADDR", "G-READ", "CK-READ"),
    "C-RET-ACK": ("COV-RETURN", "ack", "SC-RETURN-ACK", "G-RETURN", "CK-RETURN"),
    "C-RET-OUTDATA": ("COV-RETURN", "outdata", "SC-RETURN-DATA", "G-RETURN", "CK-RETURN"),
    "C-OPEN-PROTOCOL-01": ("OPEN", None, "SC-OPEN-PROTOCOL", None, None),
    "C-OPEN-PARENT-01": ("OPEN", None, "SC-OPEN-PARENT", None, None),
    "C-OPEN-X-01": ("OPEN", None, "SC-OPEN-X", None, None),
}

OPEN_CHECKS = {
    "C-OPEN-PROTOCOL-01": {
        "requirement": "OPEN-PROTOCOL-01",
        "status": "open",
        "reason": "Independent MBIST protocol and legal producer history are unavailable.",
        "sample": None,
    },
    "C-OPEN-PARENT-01": {
        "requirement": "OPEN-PARENT-01",
        "status": "open",
        "reason": "Current parent connectivity, acceptance, storage effect, and return observation are unavailable.",
        "sample": None,
    },
    "C-OPEN-X-01": {
        "requirement": "OPEN-X-01",
        "status": "open",
        "reason": "Independent four-state rules and X/Z-preserving observation are unavailable.",
        "sample": None,
    },
}

# All 11 field-level obligations belong to one settled combinational snapshot.
FIELD_CHECKPOINTS = tuple(
    field.checkpoint for fields in FAMILIES.values() for field in fields
)


class CheckedWindowCoverage:
    """Sample formal groups only from one complete, compared stable window."""

    def __init__(self, *, capture=True):
        self.groups = {
            name: definition.instantiate(f"mbist_intf_l2.{name}", capture=capture)
            for name, definition in COVERAGE_GROUPS.items()
        }

    def sample(self, snapshot, compared_checkpoints):
        """Sample logical input values after every CK check passed.

        snapshot contains the frozen/read-back input fields and output fields
        captured after RefreshComb. compared_checkpoints contains the exact CK
        IDs whose full-width comparisons succeeded in this same window.
        """
        if set(compared_checkpoints) != set(FIELD_CHECKPOINTS):
            raise ValueError("coverage requires all 11 same-window CK comparisons")
        missing = set(CHECKPOINT_TO_POINT.values()) - set(snapshot)
        if missing:
            raise ValueError(f"stable snapshot is missing fields: {sorted(missing)}")

        for group_name, fields in FAMILIES.items():
            values = {field.name: snapshot[field.name] for field in fields}
            if group_name == "COV-SELECT":
                values["req_all"] = snapshot["req"] | (snapshot["all"] << 1)
            elif group_name == "COV-WRITE":
                values["req_writeen"] = snapshot["req"] | (snapshot["writeen"] << 1)
            elif group_name == "COV-READ":
                values["req_readen_writeen"] = (
                    snapshot["req"] | (snapshot["readen"] << 1) | (snapshot["writeen"] << 2)
                )
            elif group_name == "COV-RETURN":
                values["req_ack"] = snapshot["req"] | (snapshot["ack"] << 1)
            self.groups[group_name].sample(values)
