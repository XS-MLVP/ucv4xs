"""Targeted differential probes for static-review candidates.

These cases exist only to distinguish two static hypotheses whose behavior is
visible on exported ports:

* ``S-WAKEUP-NO-FLUSH`` - whether the fixed-latency wakeup still asserts on the
  same edge as a flush that hits the resident stage.
* ``S-FLUSH-WB-SAMECYCLE`` - whether a same-cycle flush that hits an instruction
  completing in the ex stages suppresses the ROB/vp writeback on that edge.

Both probes compare the same legal transaction with and without the flush and
record the actual exported values.  They do not turn an open external contract
into a confirmed defect; the requirement status stays in the static review and
the verification spec.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.transactions import FlushRequest, make_uop


@pytest.mark.scenario("S-WAKEUP-FIXED")
async def test_static_wakeup_fires_on_same_cycle_flush(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Differential probe for S-WAKEUP-NO-FLUSH.

    Confirmed R-WAKEUP derives the fixed wakeup from the resident stage valid,
    ``vpWen`` and the stage latency; it does not reference flush.  The control
    (no flush) and the probe (level-1 same-entry flush hitting the is0 stage on
    the same edge) therefore both expect ``wen=1``, ``pdest=pdest[6:0]`` and
    ``delay=0``.  The next edge must show ``wen=0`` because the flush cleared the
    stage valid.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x21
    pdest = 0x15

    def _uop():
        return make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_robIdx_isFormer=1,
            in_is0Next_bits_fuType=0,
            in_is0Next_bits_latency=0,
            in_is0Next_bits_vpWen=1,
            in_is0Next_bits_pdest=pdest,
        )

    # Control: the accepted uop is resident in is0 on the next edge; no flush.
    await env.reset()
    assert (await env.present(_uop())).accepted is True
    control = await env.idle_cycle()
    assert control.get("out_vpWbM3Wakeup_wen") == 1
    assert control.get("out_vpWbM3Wakeup_pdest") == pdest
    assert control.get("out_vpWbM3Wakeup_delay") == 0
    after_control = await env.idle_cycle()
    assert after_control.get("out_vpWbM3Wakeup_wen") == 0

    # Probe: identical accepted uop and edge, but a level-1 same-entry flush
    # hits the is0 stage on that edge.
    await env.reset()
    assert (await env.present(_uop())).accepted is True
    flush = FlushRequest(fields={
        "in_flush_bits_level": 1,
        "in_flush_bits_robIdx_flag": 0,
        "in_flush_bits_robIdx_value": rob,
        "in_flush_bits_robIdx_isFormer": 1,
    })
    probe = (await env.flush(flush)).snapshot
    assert probe.get("out_vpWbM3Wakeup_wen") == 1
    assert probe.get("out_vpWbM3Wakeup_pdest") == pdest
    assert probe.get("out_vpWbM3Wakeup_delay") == 0
    after_probe = await env.idle_cycle()
    assert after_probe.get("out_vpWbM3Wakeup_wen") == 0

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]


@pytest.mark.scenario("S-FLUSH-FILTER")
async def test_static_writeback_fires_on_same_cycle_flush(pipe_vialu_vidiv_vfmac_vfdiv__env):
    """Differential probe for S-FLUSH-WB-SAMECYCLE.

    A VFMAC uop with latency 1 writes back at ``present_cycle + 4 + 1`` under the
    confirmed fixed-latency rule.  The control drives that writeback edge with no
    flush; the probe drives the same edge with a level-1 same-entry flush that
    hits the completing robIdx.  The ex-stage valid registers are only filtered
    for the next edge, so the exported ROB writeback and vp wen are expected to
    remain asserted on the flush edge and clear on the following edge.
    """
    env = pipe_vialu_vidiv_vfmac_vfdiv__env
    rob = 0x31
    pdest = 0x22
    latency = 1

    def _uop():
        return make_uop(
            in_is0Next_bits_robIdx_value=rob,
            in_is0Next_bits_fuType=1 << 24,
            in_is0Next_bits_latency=latency,
            in_is0Next_bits_vpWen=1,
            in_is0Next_bits_pdest=pdest,
            in_is0Next_bits_imm=0x05,
            in_is0Next_bits_immType=8,
            in_is0Next_bits_vtype_vsew=2,
        )

    async def _run(flush_on_writeback):
        await env.reset()
        result = await env.present(_uop())
        assert result.accepted is True
        for _ in range(3 + latency):
            await env.idle_cycle()
        flush = FlushRequest(fields={
            "in_flush_bits_level": 1,
            "in_flush_bits_robIdx_flag": 0,
            "in_flush_bits_robIdx_value": rob,
            "in_flush_bits_robIdx_isFormer": 0,
        })
        if flush_on_writeback:
            snapshot = (await env.flush(flush)).snapshot
        else:
            snapshot = await env.idle_cycle()
        return snapshot

    control = await _run(False)
    assert control.get("out_robWbNext_valid") == 1
    assert control.get("out_robWbNext_bits_robIdx_value") == rob
    assert control.get("out_vpWbNext_wen") == 1

    probe = await _run(True)
    assert probe.get("out_robWbNext_valid") == 1
    assert probe.get("out_robWbNext_bits_robIdx_value") == rob
    assert probe.get("out_vpWbNext_wen") == 1

    summary = env.finish()
    assert summary["errors"] == 0, summary["errors"]
