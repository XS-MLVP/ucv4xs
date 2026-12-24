"""Environment fixture lifecycle smoke check (harness only).

Exercises the real Execution + issue driver + risen-edge monitor + independent
checker on the native DUT: reset, one accepted FALU-class request, drain, and
completion. This is an environment self-check, not DUT functional credit.
"""

from pathlib import Path

import pytest

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

#: RTL-observed dispatch bit for the FALU (FADD/FMA) path (fuType[11]).
#: This is inferred from FEX0.sv (OPEN-CFG-01 remains open); it only selects
#: which execution unit must produce the writeback for this harness smoke.
FALU_FU_TYPE = 1 << 11


async def test_env_reset_offer_and_complete(pipe_falu_fmul_fcvt_fcmp__env):
    """Reset, accept one request, and settle exactly-once writeback."""
    env = pipe_falu_fmul_fcvt_fcmp__env
    env.set_levels(
        "is1FpRdDataNext",
        {
            "in_is1FpRdDataNext_0_data": 0x10,
            "in_is1FpRdDataNext_1_data": 0x20,
            "in_is1FpRdDataNext_2_data": 0x30,
        },
    )
    env.set_levels(
        "fpWb0Next",
        {
            "in_fpWb0Next_0": 0xA0,
            "in_fpWb0Next_1": 0xA1,
            "in_fpWb0Next_2": 0xA2,
        },
    )
    env.set_levels(
        "fpWb0",
        {
            "in_fpWb0_0": 0xB0,
            "in_fpWb0_1": 0xB1,
            "in_fpWb0_2": 0xB2,
        },
    )
    env.set_levels("frm", {"in_frm": 0})

    await env.offer(
        rob_flag=0,
        rob_value=3,
        rob_is_former=0,
        fu_type=FALU_FU_TYPE,
        opcode=0,
        latency=1,
        frm=0,
        pdest=5,
        fp_wen=1,
        gp_wen=0,
        fp_ren=(1, 1, 1),
        bypass_delay=(0, 0, 0),
    )
    await env.idle(4)

    # Diagnostics: capture the first ex0 / writeback snapshots for review.
    lines = []
    for snap in env.observations():
        ex0 = snap.channel("ex0")
        wb = snap.channel("writeback")
        if ex0.get("out_ex0_valid") or wb.get("out_robWbNext_valid"):
            lines.append(
                f"tick={snap.tick} ex0_valid={ex0.get('out_ex0_valid')} "
                f"ex0_rob={ex0.get('out_ex0_bits_ctrl_robIdx_value')} "
                f"ex0_src=({ex0.get('out_ex0_bits_data_src_0')},"
                f"{ex0.get('out_ex0_bits_data_src_1')},"
                f"{ex0.get('out_ex0_bits_data_src_2')}) "
                f"wb_valid={wb.get('out_robWbNext_valid')} "
                f"wb_rob={wb.get('out_robWbNext_bits_robIdx_value')} "
                f"wb_fpwen={wb.get('out_fpWbNext_wen')}"
            )
    out = Path(__file__).resolve().parents[1] / "results" / "_env_smoke.txt"
    out.write_text("\n".join(lines), encoding="utf-8")

    await env.finish(observe_cycles=2)
    report = env.checker.report
    assert report.offers == 1
    assert report.ex0_checked == 1
    assert report.writeback_checked == 1
