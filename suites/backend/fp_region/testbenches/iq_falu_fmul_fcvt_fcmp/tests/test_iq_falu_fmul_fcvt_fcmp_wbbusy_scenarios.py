"""G-WBBUSY scenario implementation: fuType[14] reservation gating.

The int/fp/gpWen/no-issue variants live in ``tests/test_basic_api.py``; this
module adds ``S-WBBUSY-BIT14-SET``. Oracle: the independent reservation formula
(int needs ``gpWen & fuType[14]==0``; fp needs ``fuType[14]==0``; bits =
latency+3; no valid reservation -> bits 0), which ``QueueChecker`` also enforces
every sampled cycle.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item
from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.transactions import deq_identity


def _emission_snapshot(env, txn):
    for snapshot in reversed(env.history):
        if snapshot.deq_valid() and deq_identity(snapshot.deq) == txn.identity():
            return snapshot
    return None


@pytest.mark.scenario("S-WBBUSY-BIT14-SET")
async def test_wbbusy_bit14_set(iq_falu_fmul_fcvt_fcmp__env):
    """For fuType[14]=1 no int or fp reservation is made, regardless of gpWen/fpWen.

    Oracle: independent reservation formula gated by fuType[14]==0.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    variants = [(1, 1), (0, 1), (1, 0)]
    for index, (gp_wen, fp_wen) in enumerate(variants):
        await env.reset()
        payload = waiting_item(
            robIdx_value=30 + index,
            psrc_0=150 + 10 * index,
            psrc_1=151 + 10 * index,
            psrc_2=152 + 10 * index,
            opcode=0x930 + index,
            uopIdx=index,
            fuType=0x00004004,
            gpWen=gp_wen,
            fpWen=fp_wen,
        )
        assert (int(payload["fuType"]) >> 14) & 1 == 1
        txn = await env.offer(0, **payload)
        assert txn.accepted is True
        for lane, source in enumerate(sources(payload)):
            await env.wakeup("m2", lane, pdest=source)

        issued = await env.wait_issue(after=0, timeout_cycles=32)
        assert issued.identity() == identity(payload)
        emission = _emission_snapshot(env, issued)
        assert emission is not None, "no sampled emission cycle for the issued id"

        assert int(emission.wb_busy_int.get("valid", 0)) == 0
        assert int(emission.wb_busy_int.get("bits", 0)) == 0
        assert int(emission.wb_busy_fp.get("valid", 0)) == 0
        assert int(emission.wb_busy_fp.get("bits", 0)) == 0


@pytest.mark.scenario("S-WBBUSY-INT", "S-WBBUSY-FP")
async def test_wbbusy_latency_sweep(iq_falu_fmul_fcvt_fcmp__env):
    """Every representable 3-bit latency produces ``bits = latency + 3``.

    Oracle: the independent reservation formula, checked on both the int and fp
    reservation fields for a legal FP-read item with ``gpWen=1`` and
    ``fuType[14]=0``. Exercises the full bits3..bits10 range.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    for latency in range(8):
        await env.reset()
        payload = waiting_item(
            robIdx_value=40 + latency,
            psrc_0=32 + 3 * latency,
            psrc_1=33 + 3 * latency,
            psrc_2=34 + 3 * latency,
            opcode=0x940 + latency,
            uopIdx=latency % 8,
            latency=latency,
            fuType=0x00000004,
            gpWen=1,
            fpWen=0,
        )
        txn = await env.offer(0, **payload)
        assert txn.accepted is True
        for lane, source in enumerate(sources(payload)):
            await env.wakeup("m2", lane, pdest=source)

        issued = await env.wait_issue(after=0, timeout_cycles=32)
        assert issued.identity() == identity(payload)
        emission = _emission_snapshot(env, issued)
        assert emission is not None, f"latency {latency}: no emission snapshot"

        expected_bits = (latency + 3) & 0xF
        assert int(emission.wb_busy_int.get("valid", 0)) == 1
        assert int(emission.wb_busy_fp.get("valid", 0)) == 1
        assert int(emission.wb_busy_int.get("bits", 0)) == expected_bits, (
            f"latency {latency}: int bits expected {expected_bits}"
        )
        assert int(emission.wb_busy_fp.get("bits", 0)) == expected_bits, (
            f"latency {latency}: fp bits expected {expected_bits}"
        )
