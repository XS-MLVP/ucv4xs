"""Toffee functional coverage definitions for TXSNP structural observations.

Each functional group corresponds to one TXSNP behavior family. Samples are
restricted to stable, compared snapshots supplied by the verification flow.
OPEN integration requirements intentionally have no bins here.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


def _cross_value(*fields):
    """Use one supported scalar for each fixed-order tuple of coverage values."""
    return "|".join(str(field) for field in fields)


READY_VALID_BINS = {
    "ready_valid_00": Bin.values("00"),
    "ready_valid_01": Bin.values("01"),
    "ready_valid_10": Bin.values("10"),
    "ready_valid_11": Bin.values("11"),
}

IDENTITY_BINS_12 = {
    "zero": Bin.values(0),
    "base": Bin.values(0x135),
    "single_bit": Bin.values(
        *(1 << bit for bit in range(12))
    ),
    "all_ones": Bin.values(0xFFF),
}

IDENTITY_BINS_11 = {
    "zero": Bin.values(0),
    "base": Bin.values(0x2A6),
    "single_bit": Bin.values(
        *(1 << bit for bit in range(11))
    ),
    "all_ones": Bin.values(0x7FF),
}

ATTRIBUTE_CROSS_BINS = {
    f"control_{control_pair}_handshake_{handshake}_opcode_{opcode:02x}":
        Bin.values(_cross_value(control_pair, handshake, opcode))
    for control_pair in ("00", "01", "10", "11")
    for handshake in ("00", "01", "10", "11")
    for opcode in (0x01, 0x12)
}

MASK_HANDSHAKE_CROSS_BINS = {
    f"mask_{mask}_handshake_{handshake}":
        Bin.values(_cross_value(mask, handshake))
    for mask in (0, 1)
    for handshake in ("00", "01", "10", "11")
}

OPCODE_RESULT_BINS = {
    f"input_{opcode:02x}_output_{opcode & 0x1f:02x}":
        Bin.values(_cross_value(opcode, opcode & 0x1F))
    for opcode in (0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x15, 0x1F, 0x35, 0x55)
}

ADDRESS_CROSS_BINS = {
    "zero": Bin.values(_cross_value(0, 0, 0)),
    "asymmetric_1": Bin.values(_cross_value(0x0123456, 0x1555, 2)),
    "asymmetric_2": Bin.values(_cross_value(0x0400001, 0x0801, 1)),
    "all_ones": Bin.values(_cross_value(0x7FFFFFF, 0x1FFF, 3)),
}

GROUPS = (
    CoverGroupDef(
        "txsnp.handoff",
        (
            CoverPointDef(
                "ready_valid",
                READY_VALID_BINS,
                description="G-TXSNP-HANDOFF C-TXSNP-READY C-TXSNP-VALID",
            ),
        ),
    ),
    CoverGroupDef(
        "txsnp.identity",
        (
            CoverPointDef(
                "txn_id",
                IDENTITY_BINS_12,
                description="G-TXSNP-IDENTITY C-TXSNP-TXNID",
            ),
            CoverPointDef(
                "fwd_nid",
                IDENTITY_BINS_11,
                description="G-TXSNP-IDENTITY C-TXSNP-FWDNID",
            ),
            CoverPointDef(
                "fwd_txn_id",
                {**IDENTITY_BINS_12, "base": Bin.values(0xC59)},
                description="G-TXSNP-IDENTITY C-TXSNP-FWDTXNID",
            ),
        ),
    ),
    CoverGroupDef(
        "txsnp.opcode",
        (
            CoverPointDef(
                "opcode_low",
                {
                    "zero": Bin.values(0),
                    "single_bit": Bin.values(*(1 << bit for bit in range(5))),
                    "asymmetric": Bin.values(0x15),
                    "all_ones": Bin.values(0x1F),
                },
                description="G-TXSNP-OPCODE C-TXSNP-OPCODE S-TXSNP-OPCODE-LOW",
            ),
            CoverPointDef(
                "opcode_high5_pair",
                {
                    "low": Bin.values(0x15),
                    "high5_set": Bin.values(0x35),
                },
                description="S-TXSNP-OPCODE-HIGH5",
            ),
            CoverPointDef(
                "opcode_high6_pair",
                {
                    "low": Bin.values(0x15),
                    "high6_set": Bin.values(0x55),
                },
                description="S-TXSNP-OPCODE-HIGH6",
            ),
            CoverPointDef(
                "opcode_input_output",
                OPCODE_RESULT_BINS,
                description="C-TXSNP-OPCODE compared input/output pairs",
            ),
        ),
    ),
    CoverGroupDef(
        "txsnp.address",
        (
            CoverPointDef(
                "tag",
                {
                    "zero": Bin.values(0),
                    "low_bit": Bin.values(1),
                    "high_bit": Bin.values(1 << 26),
                    "all_ones": Bin.values(0x7FFFFFF),
                    "asymmetric": Bin.values(0x123456),
                },
                description="G-TXSNP-ADDRESS C-TXSNP-ADDR tag[26:0]",
            ),
            CoverPointDef(
                "set",
                {
                    "zero": Bin.values(0),
                    "low_bit": Bin.values(1),
                    "high_bit": Bin.values(1 << 12),
                    "all_ones": Bin.values(0x1FFF),
                    "asymmetric": Bin.values(0x1555),
                },
                description="G-TXSNP-ADDRESS C-TXSNP-ADDR set[12:0]",
            ),
            CoverPointDef(
                "bank",
                {
                    "zero": Bin.values(0),
                    "low_bit": Bin.values(1),
                    "high_bit": Bin.values(2),
                    "all_ones": Bin.values(3),
                },
                description="G-TXSNP-ADDRESS C-TXSNP-ADDR bank[1:0]",
            ),
            CoverPointDef(
                "packed_low_bits",
                {
                    "zero": Bin.values(0),
                },
                description="C-TXSNP-ADDR addr[2:0]",
            ),
            CoverPointDef(
                "address_components",
                ADDRESS_CROSS_BINS,
                description="C-TXSNP-ADDR address component combinations",
            ),
        ),
    ),
    CoverGroupDef(
        "txsnp.attributes",
        (
            CoverPointDef(
                "control_pair",
                {
                    "00": Bin.values("00"),
                    "01": Bin.values("01"),
                    "10": Bin.values("10"),
                    "11": Bin.values("11"),
                },
                description="G-TXSNP-ATTRIBUTES C-TXSNP-DONOTGOTOSD C-TXSNP-RETTOSRC",
            ),
            CoverPointDef(
                "handshake_context",
                READY_VALID_BINS,
                description="S-TXSNP-DONOTGOTOSD S-TXSNP-RETTOSRC",
            ),
            CoverPointDef(
                "opcode_context",
                {
                    "opcode_01": Bin.values(0x01),
                    "opcode_12": Bin.values(0x12),
                },
                description="S-TXSNP-DONOTGOTOSD S-TXSNP-RETTOSRC",
            ),
            CoverPointDef(
                "control_handshake_opcode",
                ATTRIBUTE_CROSS_BINS,
                description="C-TXSNP-DONOTGOTOSD C-TXSNP-RETTOSRC",
            ),
        ),
    ),
    CoverGroupDef(
        "txsnp.target",
        (
            CoverPointDef(
                "mask",
                {
                    "masked": Bin.values(0),
                    "selected": Bin.values(1),
                },
                description="G-TXSNP-TARGET C-TXSNP-MASK",
            ),
            CoverPointDef(
                "ready_valid",
                READY_VALID_BINS,
                description="S-TXSNP-MASK",
            ),
            CoverPointDef(
                "mask_handshake",
                MASK_HANDSHAKE_CROSS_BINS,
                description="C-TXSNP-MASK",
            ),
        ),
    ),
)

SELFTEST_GROUP = CoverGroupDef(
    "txsnp.coverage_selftest",
    (
        CoverPointDef(
            "ready_valid",
            READY_VALID_BINS,
            description="coverage definition self-test only",
        ),
    ),
)


def functional_group_definitions():
    """Return the functional groups in stable behavior-family order."""
    return GROUPS


CHECKPOINTS = {
    "C-TXSNP-READY": {
        "group": "txsnp.handoff",
        "point": "ready_valid",
        "scenarios": ("S-TXSNP-READY-QUADRANTS", "S-TXSNP-STALL-RELEASE"),
        "fields": ("io_snp_ready", "io_task_ready", "io_task_valid", "io_snp_valid"),
        "status": "active_structural",
    },
    "C-TXSNP-VALID": {
        "group": "txsnp.handoff",
        "point": "ready_valid",
        "scenarios": ("S-TXSNP-VALID-QUADRANTS",),
        "fields": ("io_task_valid", "io_snp_valid", "io_snp_ready", "io_task_ready"),
        "status": "active_structural",
    },
    "C-TXSNP-TXNID": {
        "group": "txsnp.identity",
        "point": "txn_id",
        "scenarios": ("S-TXSNP-TXNID",),
        "fields": ("io_task_bits_txnID", "io_snp_bits_txnID"),
        "status": "active_structural",
    },
    "C-TXSNP-FWDNID": {
        "group": "txsnp.identity",
        "point": "fwd_nid",
        "scenarios": ("S-TXSNP-FWDNID",),
        "fields": ("io_task_bits_fwdNID", "io_snp_bits_fwdNID"),
        "status": "active_structural",
    },
    "C-TXSNP-FWDTXNID": {
        "group": "txsnp.identity",
        "point": "fwd_txn_id",
        "scenarios": ("S-TXSNP-FWDTXNID",),
        "fields": ("io_task_bits_fwdTxnID", "io_snp_bits_fwdTxnID"),
        "status": "active_structural",
    },
    "C-TXSNP-OPCODE": {
        "group": "txsnp.opcode",
        "points": ("opcode_low", "opcode_high5_pair", "opcode_high6_pair", "opcode_input_output"),
        "scenarios": ("S-TXSNP-OPCODE-LOW", "S-TXSNP-OPCODE-HIGH5", "S-TXSNP-OPCODE-HIGH6"),
        "fields": ("io_task_bits_chiOpcode", "io_snp_bits_opcode"),
        "status": "active_structural",
    },
    "C-TXSNP-ADDR": {
        "group": "txsnp.address",
        "points": ("tag", "set", "bank", "packed_low_bits", "address_components"),
        "scenarios": ("S-TXSNP-ADDR",),
        "fields": (
            "io_task_bits_tag", "io_task_bits_set", "io_task_bits_bank",
            "io_snp_bits_addr",
        ),
        "status": "active_structural",
    },
    "C-TXSNP-DONOTGOTOSD": {
        "group": "txsnp.attributes",
        "points": (
            "control_pair", "handshake_context", "opcode_context",
            "control_handshake_opcode",
        ),
        "scenarios": ("S-TXSNP-DONOTGOTOSD",),
        "fields": (
            "io_task_bits_doNotGoToSD", "io_snp_bits_doNotGoToSD",
            "io_task_bits_retToSrc", "io_task_bits_chiOpcode",
            "io_snp_ready", "io_task_valid",
        ),
        "status": "active_structural",
    },
    "C-TXSNP-RETTOSRC": {
        "group": "txsnp.attributes",
        "points": (
            "control_pair", "handshake_context", "opcode_context",
            "control_handshake_opcode",
        ),
        "scenarios": ("S-TXSNP-RETTOSRC",),
        "fields": (
            "io_task_bits_retToSrc", "io_snp_bits_retToSrc",
            "io_task_bits_doNotGoToSD", "io_task_bits_chiOpcode",
            "io_snp_ready", "io_task_valid",
        ),
        "status": "active_structural",
    },
    "C-TXSNP-MASK": {
        "group": "txsnp.target",
        "points": ("mask", "ready_valid", "mask_handshake"),
        "scenarios": ("S-TXSNP-MASK",),
        "fields": ("io_task_bits_snpVec_0", "io_snpMask_0", "io_snp_ready", "io_task_valid"),
        "status": "active_structural",
    },
    "C-TXSNP-LEGAL-DOMAIN": {
        "group": "txsnp.handoff",
        "points": (),
        "scenarios": ("S-TXSNP-LEGAL-DOMAIN",),
        "fields": (),
        "status": "open",
        "missing": "Versioned LLC writer, task types, and publication-permission matrix.",
    },
    "C-TXSNP-ACCEPT-HOLD": {
        "group": "txsnp.handoff",
        "points": (),
        "scenarios": ("S-TXSNP-ACCEPT-HOLD",),
        "fields": (),
        "status": "open",
        "missing": "Parent wiring, acceptance phase, backpressure hold, reset/cancel, and completion contract.",
    },
    "C-TXSNP-CONSUME": {
        "group": "txsnp.attributes",
        "points": (),
        "scenarios": ("S-TXSNP-CONSUME",),
        "fields": (),
        "status": "open",
        "missing": "Consumer valid-field matrix, reader path, and sampling contract.",
    },
    "C-TXSNP-OPCODE-PRECISION": {
        "group": "txsnp.opcode",
        "points": (),
        "scenarios": ("S-TXSNP-OPCODE-PRECISION",),
        "fields": (),
        "status": "open",
        "missing": "CHI encoding version, writer high-bit constraints, and consumer decode path.",
    },
    "C-TXSNP-ADDR-PRECISION": {
        "group": "txsnp.address",
        "points": (),
        "scenarios": ("S-TXSNP-ADDR-PRECISION",),
        "fields": (),
        "status": "open",
        "missing": "Address decomposition parameters, read/write paths, units, and alignment contract.",
    },
    "C-TXSNP-ROUTE-OBSERVATION": {
        "group": "txsnp.target",
        "points": (),
        "scenarios": ("S-TXSNP-ROUTE-OBSERVATION",),
        "fields": (),
        "status": "open",
        "missing": "Parent routing topology, mask semantics, full-flit observation, and response completion contract.",
    },
}


def checkpoint_map():
    """Return checkpoint traceability without implying runtime evidence."""
    return CHECKPOINTS

coverage_checks = CHECKPOINTS

PIN_FIELDS = (
    "io_snp_ready",
    "io_task_valid",
    "io_task_bits_txnID",
    "io_task_bits_fwdNID",
    "io_task_bits_fwdTxnID",
    "io_task_bits_chiOpcode",
    "io_task_bits_tag",
    "io_task_bits_set",
    "io_task_bits_bank",
    "io_task_bits_doNotGoToSD",
    "io_task_bits_retToSrc",
    "io_task_bits_snpVec_0",
    "io_task_ready",
    "io_snp_valid",
    "io_snp_bits_txnID",
    "io_snp_bits_fwdNID",
    "io_snp_bits_fwdTxnID",
    "io_snp_bits_opcode",
    "io_snp_bits_addr",
    "io_snp_bits_doNotGoToSD",
    "io_snp_bits_retToSrc",
    "io_snpMask_0",
)


def _point_values(checkpoint_id, snapshot):
    """Build coverpoint values from an actual stable pin snapshot."""
    if checkpoint_id in ("C-TXSNP-READY", "C-TXSNP-VALID"):
        return {
            "ready_valid": f'{snapshot["io_snp_ready"]}{snapshot["io_task_valid"]}'
        }
    if checkpoint_id in ("C-TXSNP-TXNID", "C-TXSNP-FWDNID", "C-TXSNP-FWDTXNID"):
        # Toffee samples all three points in the group together. Each identity
        # checkpoint already requires these three outputs to pass comparison.
        return {
            "txn_id": snapshot["io_snp_bits_txnID"],
            "fwd_nid": snapshot["io_snp_bits_fwdNID"],
            "fwd_txn_id": snapshot["io_snp_bits_fwdTxnID"],
        }
    if checkpoint_id == "C-TXSNP-OPCODE":
        value = snapshot["io_task_bits_chiOpcode"]
        return {
            "opcode_low": value & 0x1F,
            "opcode_high5_pair": value,
            "opcode_high6_pair": value,
            "opcode_input_output": _cross_value(value, snapshot["io_snp_bits_opcode"]),
        }
    if checkpoint_id == "C-TXSNP-ADDR":
        address = snapshot["io_snp_bits_addr"]
        return {
            "tag": (address >> 18) & 0x7FFFFFF,
            "set": (address >> 5) & 0x1FFF,
            "bank": (address >> 3) & 0x3,
            "packed_low_bits": address & 0x7,
            "address_components": _cross_value(
                snapshot["io_task_bits_tag"],
                snapshot["io_task_bits_set"],
                snapshot["io_task_bits_bank"],
            ),
        }
    if checkpoint_id in ("C-TXSNP-DONOTGOTOSD", "C-TXSNP-RETTOSRC"):
        control_pair = (
            f'{snapshot["io_task_bits_doNotGoToSD"]}{snapshot["io_task_bits_retToSrc"]}'
        )
        handshake_pair = f'{snapshot["io_snp_ready"]}{snapshot["io_task_valid"]}'
        opcode = snapshot["io_task_bits_chiOpcode"] & 0x1F
        return {
            "control_pair": control_pair,
            "handshake_context": handshake_pair,
            "opcode_context": opcode,
            "control_handshake_opcode": _cross_value(control_pair, handshake_pair, opcode),
        }
    if checkpoint_id == "C-TXSNP-MASK":
        handshake_pair = f'{snapshot["io_snp_ready"]}{snapshot["io_task_valid"]}'
        return {
            "mask": snapshot["io_snpMask_0"],
            "ready_valid": handshake_pair,
            "mask_handshake": _cross_value(snapshot["io_snpMask_0"], handshake_pair),
        }
    raise ValueError(f"No functional sampling points for {checkpoint_id}")


def sample_compared_snapshot(group_instances, checkpoint_id, snapshot, comparisons):
    """Sample after a stable snapshot passed its required output comparisons.

    snapshot contains actual pin values from one stable combinational observation.
    comparisons maps each required output field to a completed boolean result.
    Open integration checkpoints are deliberately not sampleable.
    """
    check = CHECKPOINTS[checkpoint_id]
    if check["status"] != "active_structural":
        raise ValueError(f"{checkpoint_id} is open and has no functional bins")

    missing_fields = [field for field in PIN_FIELDS if field not in snapshot]
    if missing_fields:
        raise ValueError(f"Incomplete TXSNP pin snapshot: {missing_fields}")

    required_outputs = {
        "C-TXSNP-READY": ("io_task_ready", "io_snp_valid"),
        "C-TXSNP-VALID": ("io_task_ready", "io_snp_valid"),
        "C-TXSNP-TXNID": (
            "io_snp_bits_txnID", "io_snp_bits_fwdNID", "io_snp_bits_fwdTxnID",
        ),
        "C-TXSNP-FWDNID": (
            "io_snp_bits_txnID", "io_snp_bits_fwdNID", "io_snp_bits_fwdTxnID",
        ),
        "C-TXSNP-FWDTXNID": (
            "io_snp_bits_txnID", "io_snp_bits_fwdNID", "io_snp_bits_fwdTxnID",
        ),
        "C-TXSNP-OPCODE": ("io_snp_bits_opcode",),
        "C-TXSNP-ADDR": ("io_snp_bits_addr",),
        "C-TXSNP-DONOTGOTOSD": (
            "io_snp_bits_doNotGoToSD", "io_snp_bits_retToSrc",
        ),
        "C-TXSNP-RETTOSRC": (
            "io_snp_bits_doNotGoToSD", "io_snp_bits_retToSrc",
        ),
        "C-TXSNP-MASK": ("io_snpMask_0",),
    }[checkpoint_id]
    if not all(comparisons.get(field) is True for field in required_outputs):
        return False

    group = group_instances[check["group"]]
    group.sample(_point_values(checkpoint_id, snapshot))
    return True
