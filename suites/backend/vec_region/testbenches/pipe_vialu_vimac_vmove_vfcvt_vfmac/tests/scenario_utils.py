"""Shared timing and observation helpers for real-DUT scenario tests.

All helpers only drive the frozen top-level ports and sample immutable output
snapshots; no internal DUT signal is read and no expected value is derived from
the DUT output.
"""

from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.env import field_int


async def run_steps(env, steps, tail=0):
    """Drive each override dict on consecutive rising edges, then idle tail cycles."""
    snaps = []
    for overrides in steps:
        snaps.append(await env.step(**overrides))
    for _ in range(tail):
        snaps.append(await env.step())
    return snaps


def uop_payload(uop, **overrides):
    """Return the complete uop input mapping merged with named overrides."""
    payload = uop.to_inputs()
    payload.update({k: int(v) for k, v in overrides.items()})
    return payload


def is2_inputs(src0=None, src1=None, src2=None, vl=None, v0=None):
    """Inputs sampled at the is1->is2 edge (data register file responses)."""
    out = {}
    if src0 is not None:
        out["in_is2VpRdDataNext_0_data"] = int(src0)
    if src1 is not None:
        out["in_is2VpRdDataNext_1_data"] = int(src1)
    if src2 is not None:
        out["in_is2VpRdDataNext_2_data"] = int(src2)
    if vl is not None:
        out["in_is2VlRdDataNext_0_data"] = int(vl)
    return out


def bypass_inputs(vp_m1=None, vp0=None, vp1=None, fp0=None, fp_rd=None):
    """Inputs sampled at the is2->ex0 edge for VFEX0 bypass selection."""
    out = {}
    for prefix, mapping in (
        ("in_vpWbM1_", vp_m1),
        ("in_vpWb0_", vp0),
        ("in_vpWb1_", vp1),
        ("in_fpWb0_", fp0),
    ):
        if mapping:
            for idx, value in mapping.items():
                out[f"{prefix}{idx}"] = int(value)
    if fp_rd is not None:
        out["in_ex0FpRdDataNext_0_data"] = int(fp_rd)
    return out


def wb_valid_snaps(snaps):
    return [(i, s) for i, s in enumerate(snaps) if field_int(s, "out_robWbNext_valid") == 1]


def ex0_valid_snaps(snaps):
    return [(i, s) for i, s in enumerate(snaps) if field_int(s, "out_ex0_valid") == 1]


def snap_field(snap, name):
    return field_int(snap, name)


__all__ = [
    "run_steps",
    "uop_payload",
    "is2_inputs",
    "bypass_inputs",
    "wb_valid_snaps",
    "ex0_valid_snaps",
    "snap_field",
]
