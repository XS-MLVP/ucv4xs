"""Real-DUT scenarios for R-VPREAD (vector regfile read-address family).

``vp.rdAddr`` is a combinational output of the entry stage: ``ren =
advance_valid AND vpRen``, ``addr = psrc[6:0]`` and the ROB/chanel metadata pass
through.  The accept-edge snapshot carries the just-latched entry request, so the
field comparison uses that same-edge observation and the independent request
history (never a DUT output).
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd.tests.scenario_support import legal_request
from suites.backend.vec_region.testbenches.pipe_vstd.transactions import IssueStatus


def _check_vpread(snapshot, request):
    read = snapshot["vp_rd_addr"]
    assert int(read["ren"]) == 1, "vp.rdAddr.ren must be 1 for an advancing vpRen entry"
    assert int(read["addr"]) == (request.psrc & 0x7F), (
        f"addr should be psrc[6:0]: expected={request.psrc & 0x7F:#x} "
        f"actual={int(read['addr']):#x}"
    )
    assert int(read["robIdx_flag"]) == request.robIdx_flag
    assert int(read["robIdx_value"]) == request.robIdx_value
    assert int(read["robIdx_isFormer"]) == request.robIdx_isFormer
    assert int(read["chanelIdx"]) == request.chanelIdx


@pytest.mark.scenario("S-VPREAD-ADDR")
async def test_vpread_emits_low7_address_and_metadata(pipe_vstd__env):
    """R-VPREAD: ren/addr/metadata of the vector read request.

    Two entry transactions with psrc 0xA5 and 0x25 differ only in bit7, so both
    must emit addr 0x25 while ROB/chanel metadata pass through.  Bit7 is not part
    of the exported address (OBS-PSRC-ADDR).
    """
    env = pipe_vstd__env
    high_bit = legal_request(
        41,
        vpRen=1,
        psrc=0xA5,
        robIdx_flag=1,
        robIdx_value=0x37,
        robIdx_isFormer=1,
        chanelIdx=5,
        uopIdx=1,
        opcode=0x2A1,
    )
    await env.send(high_bit)
    await env.idle(1)
    _check_vpread(env.monitor.latest, high_bit)

    low_bit = legal_request(
        42,
        vpRen=1,
        psrc=0x25,
        robIdx_flag=1,
        robIdx_value=0x38,
        robIdx_isFormer=0,
        chanelIdx=6,
        uopIdx=2,
        opcode=0x2B2,
    )
    await env.send(low_bit)
    await env.idle(1)
    _check_vpread(env.monitor.latest, low_bit)

    assert (high_bit.psrc & 0x7F) == (low_bit.psrc & 0x7F)

    summary = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert summary["delivered_uids"] == (high_bit.uid, low_bit.uid)
    assert int(env.monitor.channel("vp_rd_addr")["ren"]) == 0


@pytest.mark.scenario("S-VPREAD-RENOFF")
async def test_vpread_ren_off_for_vpren_zero_or_no_is1_valid(pipe_vstd__env):
    """R-VPREAD: ren low when vpRen=0 or the second-stage advance is blocked.

    Case (a) drives vpRen=0 in a legal request; case (b) drives vpRen=1 while the
    entry-failure status blocks the second-stage advance.  Both must show ren=0
    at the accept edge; addr validity is not judged while ren=0.
    """
    env = pipe_vstd__env
    blocked = legal_request(51, vpRen=0, psrc=0x5A, robIdx_value=0x51)
    acceptance = await env.send(blocked)
    assert acceptance.accepted is True
    await env.idle(1)
    assert int(env.monitor.channel("vp_rd_addr")["ren"]) == 0
    await env.finish(timeout_cycles=20, observe_cycles=1)

    status = IssueStatus.create(is0RdFail=1, is0LdCancel=1)
    failed = legal_request(52, vpRen=1, psrc=0x5B, robIdx_value=0x52)
    acceptance = await env.send(failed, status=status)
    assert acceptance.accepted is True
    await env.suppress_edge(status)
    assert int(env.monitor.channel("vp_rd_addr")["ren"]) == 0
    await env.finish(timeout_cycles=20, observe_cycles=1)
