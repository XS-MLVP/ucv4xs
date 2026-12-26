"""Observation decoding and independent comparison for L2TlbPrefetch."""

from dataclasses import dataclass

from suites.memblock.mmu.testbenches.l2pf.transactions import CycleInputs


@dataclass(frozen=True)
class DecodedOutputs:
    valid: int
    vpn: int | None
    s2xlate: int
    valid_width: int
    vpn_width: int
    s2xlate_width: int


_WIDTH_FIELDS = (
    "reset",
    "sfence_valid",
    "satp_changed",
    "vsatp_mode",
    "vsatp_changed",
    "hgatp_mode",
    "hgatp_changed",
    "priv_virt",
    "priv_virt_changed",
    "in_valid",
    "in_vpn",
    "out_ready",
)


def _strict_int(word, name):
    try:
        return word.as_int()
    except Exception as exc:
        raise AssertionError(f"{name} contains unknown X/Z bits: {word!r}") from exc


def decode_outputs(snapshot):
    """Decode one immutable output snapshot without converting X/Z to zero."""
    valid_word = snapshot["out_valid"]
    vpn_word = snapshot["out_vpn"]
    s2xlate_word = snapshot["out_s2xlate"]
    valid = _strict_int(valid_word, "io_out_valid")
    s2xlate = _strict_int(s2xlate_word, "io_out_bits_req_info_s2xlate")
    try:
        vpn = vpn_word.as_int()
    except Exception:
        vpn = None
    return DecodedOutputs(
        valid=valid,
        vpn=vpn,
        s2xlate=s2xlate,
        valid_width=valid_word.width,
        vpn_width=vpn_word.width,
        s2xlate_width=s2xlate_word.width,
    )


def decode_inputs_snapshot(snapshot):
    """Decode the pre-edge input snapshot and validate its legal domain."""
    values = {name: _strict_int(snapshot[name], name) for name in _WIDTH_FIELDS}
    return CycleInputs(**values)


def output_fields(*, expected_valid, expected_vpn, expected_s2xlate, actual):
    """Build expected/actual field mappings respecting the invalid-address rule."""
    expected = {
        "out_valid": int(expected_valid),
        "out_s2xlate": int(expected_s2xlate),
    }
    actual_fields = {
        "out_valid": int(actual.valid),
        "out_s2xlate": int(actual.s2xlate),
    }
    if expected_valid:
        expected["out_vpn"] = int(expected_vpn)
        actual_fields["out_vpn"] = actual.vpn if actual.vpn is not None else "X/Z"
    return expected, actual_fields


def check_outputs(scoreboard, *, expected_valid, expected_vpn, expected_s2xlate, actual):
    """Compare expected pre/post outputs against one decoded DUT snapshot."""
    expected, actual_fields = output_fields(
        expected_valid=expected_valid,
        expected_vpn=expected_vpn,
        expected_s2xlate=expected_s2xlate,
        actual=actual,
    )
    scoreboard.check(expected=expected, actual=actual_fields)


def check_matrix_outputs(
    ut_check,
    matrix_id,
    *,
    expected_valid,
    expected_vpn,
    expected_s2xlate,
    actual,
):
    """Run the same comparison through ``ut_check`` for a declared matrix id."""
    expected, actual_fields = output_fields(
        expected_valid=expected_valid,
        expected_vpn=expected_vpn,
        expected_s2xlate=expected_s2xlate,
        actual=actual,
    )
    ut_check(matrix_id, expected=expected, actual=actual_fields)
