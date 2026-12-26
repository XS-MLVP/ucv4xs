"""Comparison wrappers binding DUT snapshots to verification matrix ids."""


def ex0_payload_from_snapshot(snapshot):
    """Extract directly passed-through ex0 ctrl fields from a DUT snapshot."""
    names = [
        "robIdx_flag", "robIdx_value", "robIdx_isFormer", "uopIdx",
        "fuType", "opcode", "latency", "gpWen", "fpWen", "vpWen",
        "pdest", "v0Wen", "pdestV0", "vxsatWen", "frm", "vm",
        "vtype_vma", "vtype_vta", "vtype_vsew",
        "gpRen_0", "gpRen_1", "gpRen_2",
        "fpRen_0", "fpRen_1", "fpRen_2",
        "vpRen_0", "vpRen_1", "vpRen_2",
        "bypassSource_0_idx", "bypassSource_1_idx", "bypassSource_2_idx",
        "bypassDelay_0", "bypassDelay_1", "bypassDelay_2",
    ]
    return {n: int(snapshot[f"out_ex0_bits_ctrl_{n}"].as_int()) if f"out_ex0_bits_ctrl_{n}" in snapshot else int(snapshot[f"out_ex0_bits_bypassCtrl_{n}"].as_int()) for n in names}


def check_pipe_basic(ut_check, env, snapshot, expected_payload, expected_valid=1):
    """Compare one observed ex0 beat with independent input-derived expectation."""
    actual_valid = int(snapshot["out_ex0_valid"].as_int())
    ut_check("M-PIPE-EX0-VALID", expected=expected_valid, actual=actual_valid)
    actual_payload = ex0_payload_from_snapshot(snapshot)
    ut_check("M-PIPE-EX0-PAYLOAD", expected=expected_payload, actual=actual_payload)
    # coverage sample from real snapshot
    env.coverage.sample_pipe(
        in_valid=1,
        ex0_valid=actual_valid,
        latency=expected_payload.get("latency", 0),
    )
