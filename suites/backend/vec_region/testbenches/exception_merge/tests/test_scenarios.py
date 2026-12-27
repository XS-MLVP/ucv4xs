"""Functional scenario tests for VecExcpDataMergeModule."""

import pytest

from suites.backend.vec_region.testbenches.exception_merge.transactions import ExceptionTxn, make_regmaps, make_vprf


async def _run_checked(
    env,
    txn,
    matrix_id,
    *,
    regmaps=None,
    vprf=None,
    partial_scope=None,
    active_override=None,
    active_override_valid=0,
    partial_maps=False,
):
    result = await env.transact(
        txn,
        regmaps or make_regmaps(),
        vprf or make_vprf(),
        active_override=active_override,
        active_override_valid=active_override_valid,
        partial_maps=partial_maps,
    )
    assert result.observed.offered
    assert result.observed.accepted
    assert result.observed.completed
    env.finish_transaction(result, matrix_id)
    env.sample_coverage(txn, result, partial_scope=partial_scope)
    return result


@pytest.mark.scenario("S-RESET-IDLE")
async def test_reset_idle_outputs(exception_merge_env):
    env = exception_merge_env
    async with env:
        result = await env.reset()
    env.check_reset(result)


@pytest.mark.scenario("S-TRIGGER-LATCH")
async def test_trigger_latches_initial_transaction(exception_merge_env):
    env = exception_merge_env
    txn = ExceptionTxn(vstart=3, vsew=1, veew=1, vlmul=0, nf=0)
    active_override = ExceptionTxn(vstart=0, vsew=0, veew=0, vlmul=2, nf=1)
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(
            env,
            txn,
            "M-TRIGGER",
            active_override=active_override,
            active_override_valid=0,
        )


@pytest.mark.scenario("S-MAP-NORMAL-SEGMENT")
async def test_normal_and_segment_mapping(exception_merge_env):
    env = exception_merge_env
    normal = ExceptionTxn(vstart=33, vsew=0, veew=0, vlmul=2, nf=0)
    segment = ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=0, nf=3)
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(env, normal, "M-MAP-NORMAL")
        await _run_checked(env, segment, "M-MAP-NORMAL")


@pytest.mark.scenario("S-MAP-WHOLE-MASK")
async def test_whole_and_mask_mapping(exception_merge_env):
    env = exception_merge_env
    whole = ExceptionTxn(
        vstart=17,
        vsew=0,
        veew=0,
        vlmul=0,
        nf=3,
        is_whole=True,
    )
    mask = ExceptionTxn(
        vstart=5,
        vsew=0,
        veew=0,
        vlmul=0,
        nf=0,
        is_vlm=True,
    )
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(env, whole, "M-MAP-WHOLE-MASK")
        await _run_checked(env, mask, "M-MAP-WHOLE-MASK")


@pytest.mark.scenario("S-MAP-STRIDE")
async def test_stride_mapping(exception_merge_env):
    env = exception_merge_env
    txn = ExceptionTxn(
        vstart=2,
        vsew=0,
        veew=0,
        vlmul=0,
        nf=3,
        is_stride=True,
    )
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(env, txn, "M-MAP-STRIDE")


@pytest.mark.scenario("S-PARTIAL-REGISTER")
async def test_partial_register_boundary(exception_merge_env):
    env = exception_merge_env
    txn = ExceptionTxn(vstart=20, vsew=0, veew=0, vlmul=2, nf=0)
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(
            env,
            txn,
            "M-ARCH-REGISTER",
            partial_scope="register_boundary",
        )


@pytest.mark.scenario("S-BYTE-EEW")
async def test_byte_merge_across_eew_and_offsets(exception_merge_env):
    env = exception_merge_env
    partial_vstarts = {0: 5, 1: 3, 2: 2, 3: 1}
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        for eew, vstart in partial_vstarts.items():
            partial = ExceptionTxn(
                vstart=vstart,
                vsew=eew,
                veew=eew,
                vlmul=2,
                nf=0,
            )
            zero = ExceptionTxn(
                vstart=0,
                vsew=eew,
                veew=eew,
                vlmul=2,
                nf=0,
            )
            await _run_checked(env, partial, "M-BYTE-EEW")
            await _run_checked(env, zero, "M-BYTE-EEW")


@pytest.mark.scenario("S-INDEX-REMAP")
async def test_indexed_remap_deltas(exception_merge_env):
    env = exception_merge_env
    cases = (
        (0, 0),
        (0, 1),
        (0, 2),
    )
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        for vsew, veew in cases:
            txn = ExceptionTxn(
                vstart=1,
                vsew=vsew,
                veew=veew,
                vlmul=0,
                nf=0,
                is_indexed=True,
            )
            await _run_checked(env, txn, "M-REMAP-INDEX")


@pytest.mark.scenario("S-READ-ISV0")
async def test_read_addresses_and_exported_isv0(exception_merge_env):
    env = exception_merge_env
    txn = ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=2, nf=0)
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(
            env,
            txn,
            "M-READ-ADDR",
            regmaps=make_regmaps(start_lreg=0),
        )


@pytest.mark.scenario("S-WRITE-BATCH")
async def test_four_way_write_batch(exception_merge_env):
    env = exception_merge_env
    txn = ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=0, nf=3)
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(env, txn, "M-WRITE-ONCE")


@pytest.mark.scenario("S-BUSY-COMPLETE")
async def test_two_batch_busy_completion(exception_merge_env):
    env = exception_merge_env
    txn = ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=0, nf=7)
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(env, txn, "M-BUSY")


@pytest.mark.scenario("S-NO-SPURIOUS")
async def test_no_spurious_side_effects(exception_merge_env):
    env = exception_merge_env
    txn = ExceptionTxn(vstart=20, vsew=0, veew=0, vlmul=2, nf=0)
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        await _run_checked(
            env,
            txn,
            "M-NO-SPURIOUS",
            partial_scope="register_boundary",
        )


@pytest.mark.scenario("S-MAP-NORMAL-SEGMENT")
async def test_partial_normal_map_valid_patterns(exception_merge_env):
    env = exception_merge_env
    transactions = (
        ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=0, nf=0),
        ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=0, nf=1),
        ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=0, nf=3),
        ExceptionTxn(vstart=2, vsew=0, veew=0, vlmul=0, nf=7),
    )
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        for txn in transactions:
            await _run_checked(env, txn, "M-MAP-NORMAL", partial_maps=True)


@pytest.mark.scenario("S-MAP-STRIDE")
async def test_partial_stride_map_valid_patterns(exception_merge_env):
    env = exception_merge_env
    transactions = (
        ExceptionTxn(
            vstart=2, vsew=0, veew=0, vlmul=0, nf=0, is_stride=True
        ),
        ExceptionTxn(
            vstart=2, vsew=0, veew=0, vlmul=0, nf=3, is_stride=True
        ),
        ExceptionTxn(
            vstart=2, vsew=0, veew=0, vlmul=0, nf=7, is_stride=True
        ),
    )
    async with env:
        reset = await env.reset()
        assert reset["quiet"]
        for txn in transactions:
            await _run_checked(env, txn, "M-MAP-STRIDE", partial_maps=True)
