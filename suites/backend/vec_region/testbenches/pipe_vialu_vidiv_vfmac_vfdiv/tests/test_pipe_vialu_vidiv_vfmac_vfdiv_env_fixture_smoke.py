"""Environment fixture smoke check: enter Execution and run idle/uop cycles.

This validates that the root fixture enters the single Execution, the driver
advances exactly one clock per snapshot, the monitor delivers same-edge
snapshots and the checker observes constants, responses, read requests and ex0
identity. It is an environment self-check, not DUT functional credit.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import make_uop


@pytest.mark.selftest
async def test_env_fixture_smoke(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    snapshot = await env.idle_cycle()
    assert snapshot.cycle >= 1
    assert snapshot.get("out_is0Resp_success") == 0
    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
    assert summary["checks"] > 0
    assert summary["cycles"] >= 3


@pytest.mark.selftest
async def test_env_uop_chain_smoke(pipe_vialu_vidiv_vfmac_vfdiv__env):
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    uop = make_uop(
        in_is0Next_bits_robIdx_value=1,
        in_is0Next_bits_fpRen_0=1,
        in_is0Next_bits_vpRen_0=1,
        in_is0Next_bits_vpRen_1=1,
        in_is0Next_bits_psrc_0=5,
        in_is0Next_bits_psrc_1=6,
        in_is0Next_bits_bypassDelay_0=2,
        in_is0Next_bits_latency=0,
        in_is0Next_bits_vpWen=1,
        in_is0Next_bits_pdest=3,
        in_is0Next_bits_vtype_vsew=2,
        in_is0Next_bits_immType=8,
    )
    await env.issue(uop)
    read_snapshot = await env.idle_cycle()
    assert read_snapshot.get("out_is1FpRdAddrNext_0_ren") == 1
    assert read_snapshot.get("out_is1FpRdAddrNext_0_addr") == 5
    assert read_snapshot.get("out_is1VpRdAddrNext_0_ren") == 1
    assert read_snapshot.get("out_is1VpRdAddrNext_0_addr") == 5
    assert read_snapshot.get("out_is1VpRdAddrNext_1_ren") == 1
    assert read_snapshot.get("out_is1VpRdAddrNext_1_addr") == 6
    for _ in range(4):
        await env.idle_cycle()
    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
    assert summary["offered"] == 1
    assert summary["accepted"] == 1
    assert summary["checks"] > 0
