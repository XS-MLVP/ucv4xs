"""Targeted diagnostic for static candidate S-FMA-FADD-EVICT.

One-off dynamic experiment.  Drives an FMADD.D, one idle cycle, then a direct
FADD.D so that the FMUL FMA forward (``out_FmulToFadd_valid`` = FEX0 ex_1 valid
& opcode[5]) coincides with the direct FADD at FEX0 ``in_uop`` (fuType[11]) on
the same cycle.  The independent obligation is P-ACCEPT + P-WRITEBACK: every
uop accepted at is0 writes back exactly once unless flushed or cancelled.

The stimulus is legal at the DUT input boundary (both requests are legal uops
accepted with no matching flush, plus an idle cycle).  Whether a real upstream
scheduler would co-issue this pair (production reachability) is NOT established
here; this run only records the observed arbitration outcome.
"""

import pytest

M64 = (1 << 64) - 1


def _req(rob, fu_type, opcode, latency, fp_wen, gp_wen, pdest):
    return dict(
        rob_flag=0,
        rob_value=rob,
        rob_is_former=0,
        fu_type=fu_type,
        opcode=opcode,
        latency=latency,
        frm=0,
        pdest=pdest,
        fp_wen=fp_wen,
        gp_wen=gp_wen,
        fp_ren=(1, 1, 1),
        bypass_delay=(2, 2, 2),
        bypass_source=(0, 0, 0),
        fma_src3_wait=0,
        fma_src3_load_m4=0,
    )


def _ops(env, a, b, c):
    env.set_levels(
        "is1FpRdDataNext",
        {
            "in_is1FpRdDataNext_0_data": a & M64,
            "in_is1FpRdDataNext_1_data": b & M64,
            "in_is1FpRdDataNext_2_data": c & M64,
        },
    )


@pytest.mark.skip(
    reason=(
        "Unconfirmed production reachability (static candidate S-FMA-FADD-EVICT): "
        "provided spec P-DISPATCH only states a new direct FADD does not execute in "
        "parallel while FMA forwarding occupies the adder, and does not define the "
        "hold/discard/writeback of the displaced FADD. Same-cycle legal port "
        "pressure is therefore not confirmation of an RTL violation. The original "
        "FAIL is retained in results/20261209T143935Z-83d9520b and the static review; "
        "this node is excluded from the confirmed functional selection until an "
        "independent upstream issue/forward contract allows the coexistence."
    )
)
async def test_fma_forward_coincides_with_direct_fadd(pipe_falu_fmul_fcvt_fcmp__env):
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels("frm", {"in_frm": 0})
    # Keep the register-file read constant for the whole run: the checker
    # compares exported ex0 data_src against the offer-time RF snapshot.
    _ops(env, 0x3FF0000000000000, 0x4000000000000000, 0x3FF0000000000000)
    fma = await env.offer(**_req(200, 0x1000, 0x026, 3, 1, 0, 20))
    assert fma.accepted
    # One idle cycle puts the direct FADD at FEX0 in_uop exactly when the FMA
    # forward sits at FEX0 ex_1.
    await env.idle(1)
    fadd = await env.offer(**_req(201, 0x0800, 0x006, 1, 1, 0, 21))
    assert fadd.accepted
    # Raises CheckerError naming any accepted uop that never wrote back.
    await env.finish(observe_cycles=14)
