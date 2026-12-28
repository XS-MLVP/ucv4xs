"""Reproducible constrained-random scenarios for VecExcpDataMergeModule."""
import os

import random

import pytest

from suites.backend.vec_region.testbenches.exception_merge.transactions import ExceptionTxn, make_regmaps, make_vprf


_NORMAL_SEGMENT_CONFIGS = (
    (0, 0),
    (0, 1),
    (0, 2),
    (0, 3),
    (1, 0),
    (1, 1),
    (1, 2),
    (3, 0),
    (3, 1),
    (7, 0),
)


def _seed(request):
    return int(int(os.environ.get("UCV_SEED", "1")))


def _random_vprf(rng):
    make_vprf()
    return {addr: rng.getrandbits(128) for addr in range(128)}


def _random_regmaps(rng, *, zero_lreg=False):
    start_lreg = 0 if zero_lreg else rng.randint(1, 55)
    old_base = rng.randint(0, 55)
    new_base = rng.randint(64, 119)
    return make_regmaps(
        start_lreg=start_lreg,
        old_base=old_base,
        new_base=new_base,
    )


def _random_typed_txn(rng, *, nf, dvemul, eew, stride=False):
    max_vd_idx = (nf + 1) << dvemul
    groups = max_vd_idx // (nf + 1)
    total_elements = groups * (16 >> eew)
    return ExceptionTxn(
        vstart=rng.randrange(total_elements),
        vsew=eew,
        veew=eew,
        vlmul=dvemul,
        nf=nf,
        is_stride=stride,
    )


async def _run_checked(env, txn, matrix_id, rng, *, partial_scope=None, zero_lreg=False):
    regmaps = _random_regmaps(rng, zero_lreg=zero_lreg)
    vprf = _random_vprf(rng)
    result = await env.transact(txn, regmaps, vprf)
    assert result.observed.offered
    assert result.observed.accepted
    assert result.observed.completed
    env.finish_transaction(result, matrix_id)
    env.sample_coverage(txn, result, partial_scope=partial_scope)
    return result


@pytest.mark.random
@pytest.mark.scenario("S-MAP-NORMAL-SEGMENT")
async def test_random_normal_and_segment_mapping(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for idx in range(6):
            nf, dvemul = rng.choice(_NORMAL_SEGMENT_CONFIGS)
            if idx % 2:
                nf = 0
            eew = rng.randrange(4)
            txn = _random_typed_txn(rng, nf=nf, dvemul=dvemul, eew=eew)
            await _run_checked(env, txn, "M-MAP-NORMAL", rng)


@pytest.mark.random
@pytest.mark.scenario("S-MAP-WHOLE-MASK")
async def test_random_whole_and_mask_mapping(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for idx in range(6):
            if idx % 2 == 0:
                nf = rng.choice((0, 1, 3, 7))
                eew = rng.randrange(4)
                max_vd = nf + 1
                total = max_vd * (16 >> eew)
                txn = ExceptionTxn(
                    vstart=rng.randrange(total),
                    vsew=eew,
                    veew=eew,
                    vlmul=0,
                    nf=nf,
                    is_whole=True,
                )
            else:
                txn = ExceptionTxn(
                    vstart=rng.randrange(16),
                    vsew=0,
                    veew=0,
                    vlmul=0,
                    nf=0,
                    is_vlm=True,
                )
            await _run_checked(env, txn, "M-MAP-WHOLE-MASK", rng)


@pytest.mark.random
@pytest.mark.scenario("S-MAP-STRIDE")
async def test_random_stride_mapping(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for _ in range(6):
            nf, dvemul = rng.choice(_NORMAL_SEGMENT_CONFIGS)
            eew = rng.randrange(4)
            txn = _random_typed_txn(
                rng, nf=nf, dvemul=dvemul, eew=eew, stride=True
            )
            await _run_checked(env, txn, "M-MAP-STRIDE", rng)


@pytest.mark.random
@pytest.mark.scenario("S-PARTIAL-ELEMENT")
async def test_random_partial_element_boundary(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for _ in range(6):
            eew = rng.randrange(4)
            total = 4 * (16 >> eew)
            txn = ExceptionTxn(
                vstart=rng.randrange(total),
                vsew=eew,
                veew=eew,
                vlmul=2,
                nf=0,
            )
            await _run_checked(
                env,
                txn,
                "M-ARCH-ELEMENT",
                rng,
                partial_scope="element_boundary",
            )


@pytest.mark.random
@pytest.mark.scenario("S-PARTIAL-REGISTER")
async def test_random_partial_register_boundary(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for _ in range(6):
            eew = rng.randrange(4)
            total = 4 * (16 >> eew)
            txn = ExceptionTxn(
                vstart=rng.randrange(total),
                vsew=eew,
                veew=eew,
                vlmul=2,
                nf=0,
            )
            await _run_checked(
                env,
                txn,
                "M-ARCH-REGISTER",
                rng,
                partial_scope="register_boundary",
            )


@pytest.mark.random
@pytest.mark.scenario("S-BYTE-EEW")
async def test_random_byte_merge_across_eew(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for eew in range(4):
            total = 4 * (16 >> eew)
            txn = ExceptionTxn(
                vstart=rng.randrange(total),
                vsew=eew,
                veew=eew,
                vlmul=2,
                nf=0,
            )
            await _run_checked(env, txn, "M-BYTE-EEW", rng)


@pytest.mark.random
@pytest.mark.scenario("S-INDEX-REMAP")
async def test_random_indexed_remap(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for _ in range(6):
            dvemul = rng.randrange(4)
            delta = rng.randrange(4 - dvemul)
            vsew = rng.randrange(4 - delta)
            veew = vsew + delta
            total = (1 << dvemul) * (16 >> vsew)
            txn = ExceptionTxn(
                vstart=rng.randrange(total),
                vsew=vsew,
                veew=veew,
                vlmul=dvemul,
                nf=0,
                is_indexed=True,
            )
            await _run_checked(env, txn, "M-REMAP-INDEX", rng)


@pytest.mark.random
@pytest.mark.scenario("S-READ-ISV0")
async def test_random_read_addresses_and_isv0(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for idx in range(6):
            eew = rng.randrange(4)
            total = 4 * (16 >> eew)
            txn = ExceptionTxn(
                vstart=rng.randrange(total),
                vsew=eew,
                veew=eew,
                vlmul=2,
                nf=0,
            )
            await _run_checked(
                env,
                txn,
                "M-READ-ADDR",
                rng,
                zero_lreg=(idx % 2 == 0),
            )


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-BATCH")
async def test_random_write_batch(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for _ in range(6):
            nf, dvemul = rng.choice(((0, 2), (1, 1), (3, 0)))
            eew = rng.randrange(4)
            txn = _random_typed_txn(rng, nf=nf, dvemul=dvemul, eew=eew)
            await _run_checked(env, txn, "M-WRITE-ONCE", rng)


@pytest.mark.random
@pytest.mark.scenario("S-BUSY-COMPLETE")
async def test_random_busy_completion(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for _ in range(4):
            eew = rng.randrange(4)
            total = 8 * (16 >> eew)
            txn = ExceptionTxn(
                vstart=rng.randrange(total),
                vsew=eew,
                veew=eew,
                vlmul=0,
                nf=7,
            )
            await _run_checked(env, txn, "M-BUSY", rng)


@pytest.mark.random
@pytest.mark.scenario("S-NO-SPURIOUS")
async def test_random_no_spurious_side_effects(exception_merge_env, request):
    env = exception_merge_env
    rng = random.Random(_seed(request))
    async with env:
        assert (await env.reset())["quiet"]
        for _ in range(4):
            eew = rng.randrange(4)
            total = 4 * (16 >> eew)
            txn = ExceptionTxn(
                vstart=rng.randrange(total),
                vsew=eew,
                veew=eew,
                vlmul=2,
                nf=0,
            )
            await _run_checked(
                env,
                txn,
                "M-NO-SPURIOUS",
                rng,
                partial_scope="register_boundary",
            )
