"""Environment fixture positive controls and coverage-path self-checks."""

import pytest

from transactions import S1Meta, S2Response


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_transaction_compares_real_output(env):
    """A real DUT transaction is accepted, compared and settled."""
    await env.reset()
    meta = S1Meta(
        bank_offset=0,
        fu_op_type=0x06,
        fp_wen=False,
        is_nc_replay=False,
        is_mmio_replay=False,
        is_unalign_head=False,
    )
    response = S2Response(dcache=0x112233445566778899AABBCCDDEEFF00)
    await env.offer(meta, response)
    await env.finish(timeout_cycles=4, observe_cycles=2)
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.passed == 1
    assert env.checker.failed == 0
    assert env.checker.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_back_to_back_pipeline_and_tail_pair(env):
    """Back-to-back transactions and head/tail pairing are compared."""
    await env.reset()
    txns = [
        (
            S1Meta(bank_offset=0, fu_op_type=0x06),
            S2Response(dcache=0x11111111111111111111111111111111),
        ),
        (
            S1Meta(bank_offset=8, fu_op_type=0x06, is_unalign_head=True),
            S2Response(dcache=0x8877665544332211AABBCCDDEEFF0011),
        ),
        (
            S1Meta(bank_offset=0, fu_op_type=0x06),
            S2Response(dcache=0x0F1E2D3C4B5A69788796A5B4C3D2E1F0),
        ),
    ]
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2)
    assert env.checker.accepted == 3
    assert env.checker.compared == 3
    assert env.checker.passed == 3
    assert env.checker.failed == 0
    tail_records = [r for r in env.checker.history if r.is_tail]
    assert len(tail_records) == 1
    assert tail_records[0].head_offset == 8


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_bubbles_and_merge_shift_extension(env):
    """Bubble insertion, forward priority, shift offsets and extension are checked."""
    await env.reset()
    from transactions import ForwardResponse

    sq = ForwardResponse(mask=0x00FF, data=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF)
    uncache = ForwardResponse(mask=0x0F00, data=0xAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA)
    sbuffer = ForwardResponse(mask=0xF000, data=0x55555555555555555555555555555555)
    mshr = ForwardResponse(mask=0x0001, data=0x33333333333333333333333333333333)
    txns = [
        (
            S1Meta(bank_offset=0, fu_op_type=0x06, is_nc_replay=True),
            S2Response(
                sq=sq,
                uncache=uncache,
                sbuffer=sbuffer,
                mshr=mshr,
                tld_valid=True,
                tld_data=0x77777777777777777777777777777777,
                uncache_bypass=0xCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC,
                dcache=0x22222222222222222222222222222222,
            ),
        ),
        (
            S1Meta(bank_offset=15, fu_op_type=0x04, fp_wen=True),
            S2Response(dcache=0x8877665544332211AABBCCDDEEFF0011),
        ),
        (
            S1Meta(bank_offset=1, fu_op_type=0x02, fp_wen=False),
            S2Response(dcache=0x8000000000000000000000000000FFFF),
        ),
    ]
    await env.run_transactions(txns, gaps=[1, 0])
    await env.finish(timeout_cycles=4, observe_cycles=2)
    assert env.checker.accepted == 3
    assert env.checker.compared == 3
    assert env.checker.passed == 3
    assert env.checker.failed == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_inflight_cancels_pending_transaction(env):
    """Reset during in-flight work cancels pending outputs without comparing."""
    await env.reset()
    from transactions import CycleInput

    meta = S1Meta(bank_offset=0, fu_op_type=0x06)
    response = S2Response(dcache=0x123456789ABCDEF0123456789ABCDEF0)
    # Accept one transaction, then assert reset before its S2 response cycle.
    await env.run_schedule(
        [
            CycleInput(s1_meta=meta),
            CycleInput(reset=True),
            CycleInput(),
        ]
    )
    assert env.checker.accepted == 1
    assert env.checker.compared == 0
    assert env.checker.cancelled == 1
    assert env.checker.outstanding == 0
    assert env.checker.last_reset_context == "inflight"
    # A post-reset transaction must compare normally.
    await env.offer(meta, response)
    await env.finish(timeout_cycles=4, observe_cycles=2)
    assert env.checker.accepted == 2
    assert env.checker.compared == 1
    assert env.checker.passed == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_formal_coverage_sampled_on_checked_transaction_path(env):
    """A legal scenario samples its formal group only after real comparison."""
    await env.reset()
    meta = S1Meta(
        bank_offset=15,
        fu_op_type=0x06,
        scenario="S-SHIFT-OFFSETS",
    )
    response = S2Response(dcache=0x0123456789ABCDEFFEDCBA9876543210)
    await env.offer(meta, response)
    await env.finish(timeout_cycles=4, observe_cycles=2)
    assert env.checker.accepted == 1
    assert env.checker.passed == 1
    assert env.checker.failed == 0
    assert env.coverage_recorder.samples >= 1
    assert env.coverage_recorder.group_counts["G-SHIFT"] == 1
    group = env.coverage_recorder.groups["G-SHIFT"]
    assert getattr(group, "_capture", None) is True
    assert group.report()["instance"] == "loadunitdatapath.shift"
    # Runner pauses managed functional capture during selftest nodes; local
    # report() counts are therefore not asserted here.  The recorder ledger
    # proves which formal helper ran after comparison, and later non-selftest
    # scenario runs are cross-checked through RunToffee functional JSON.
