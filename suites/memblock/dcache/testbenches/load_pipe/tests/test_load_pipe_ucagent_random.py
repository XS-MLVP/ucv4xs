"""Replayable constrained-random scenario tests for LoadPipe."""
from __future__ import annotations

import random

import pytest

from suites.memblock.dcache.testbenches.load_pipe.checker.ucagent import compare_phases, sample_tx_coverage


def rng_for(request, salt: int) -> random.Random:
    seed = request.config.getoption("toffee_ut_seed")
    return random.Random((int(seed) << 16) ^ salt)


@pytest.mark.random
@pytest.mark.scenario("S-LP-FP-003")
async def test_random_hit_miss_combinations(uca_load_pipe_env, ut_check, request):
    rng = rng_for(request, 0x3003)
    fields = {
        "s0": ("req_ready", "tag_read_valid", "tag_read_idx", "meta_read_valid", "meta_read_idx"),
        "s1": ("bdata_read_valid", "bdata_way_en", "bdata_bank_mask", "bdata_addr", "bdata_addr_dup"),
        "s2": ("resp_data", "resp_miss", "resp_handled", "miss_valid", "miss_addr", "miss_vaddr"),
        "s3": ("access_flag_valid", "replace_valid"),
    }
    for i in range(12):
        hit = rng.random() < 0.6
        way = rng.randrange(4)
        vaddr = rng.getrandbits(50)
        paddr = rng.getrandbits(48)
        mask = rng.choice((0x1, 0x18, 0x00FF, 0xFFFF))
        cmd = rng.choice((0, 1, 3, 2))
        banks = [rng.randrange(1 << 16) for _ in range(8)]
        tx = await uca_load_pipe_env.run_tx(
            vaddr=vaddr, paddr=paddr, mask=mask, cmd=cmd,
            tag_match=hit, tag_way=way, banks=banks,
        )
        matrix_id = "M-LP-FP-003-HIT" if hit else "M-LP-FP-003-MISS"
        compare_phases(ut_check, matrix_id, tx, fields)
        sample_tx_coverage(uca_load_pipe_env, tx)


@pytest.mark.random
@pytest.mark.scenario("S-LP-FP-004")
async def test_random_miss_suppression_combinations(uca_load_pipe_env, ut_check, request):
    rng = rng_for(request, 0x3004)
    fields = {
        "s2": ("miss_valid", "resp_handled", "miss_cancel", "s2_mq_nack", "miss_is_spec",
               "miss_addr", "miss_vaddr", "resp_mshr_id"),
    }
    for i in range(10):
        vaddr = rng.getrandbits(50)
        paddr = rng.getrandbits(48)
        tx = await uca_load_pipe_env.run_tx(
            vaddr=vaddr, paddr=paddr, mask=0x00FF, tag_match=False,
            mshr_full=rng.random() < 0.25,
            wbq_block=rng.random() < 0.25,
            miss_resp_handled=rng.random() < 0.7,
            miss_req_ready=rng.random() < 0.8,
            specmiss=rng.random() < 0.4,
            grant_valid=rng.random() < 0.5,
            grant_bits=rng.randrange(16),
            miss_resp_id=rng.randrange(16),
        )
        compare_phases(ut_check, "M-LP-FP-004-SUPPRESS", tx, fields)
        sample_tx_coverage(uca_load_pipe_env, tx)


@pytest.mark.random
@pytest.mark.scenario("S-LP-RTL-03")
async def test_random_coherence_btot_combinations(uca_load_pipe_env, ut_check, request):
    rng = rng_for(request, 0x3013)
    fields = {
        "s2": ("resp_miss", "resp_handled", "miss_valid", "miss_btot", "miss_coh",
               "miss_occupy_way", "miss_cancel", "s2_mq_nack"),
    }
    for i in range(10):
        vaddr = rng.getrandbits(50)
        paddr = rng.getrandbits(48)
        cmd = rng.choice((0, 1, 3, 2))
        coh = rng.choice((1, 2, 3))
        tx = await uca_load_pipe_env.run_tx(
            vaddr=vaddr, paddr=paddr, mask=0x00FF, tag_way=rng.randrange(4),
            cmd=cmd, coh=coh, occupy_fail=rng.random() < 0.4,
        )
        matrix_id = (
            "M-LP-RTL-03-BTOT"
            if tx["expected"]["s2"]["miss_btot"] == 1
            else "M-LP-RTL-03-NONBTOT"
        )
        compare_phases(ut_check, matrix_id, tx, fields)
        sample_tx_coverage(uca_load_pipe_env, tx)


@pytest.mark.random
@pytest.mark.scenario("S-LP-RTL-08")
async def test_random_ecc_delayed_combinations(uca_load_pipe_env, ut_check, request):
    rng = rng_for(request, 0x3018)
    fields = {
        "s2": ("tag_evict_valid", "tag_evict_way"),
        "s3": ("resp_error_delayed", "resp_ecc_replay_delayed", "resp_tl_denied",
               "resp_tl_corrupt", "data_evict_valid", "data_evict_addr",
               "data_evict_vaddr", "data_evict_way", "data_evict_clean_only"),
    }
    for i in range(10):
        vaddr = rng.getrandbits(50)
        paddr = rng.getrandbits(48)
        extra = [
            {
                "denied": int(rng.random() < 0.15),
                "corrupt": int(rng.random() < 0.15),
                "prefetch": rng.choice((0, 0, 2)),
            }
            for _ in range(4)
        ]
        tx = await uca_load_pipe_env.run_tx(
            vaddr=vaddr, paddr=paddr, mask=0x00FF, tag_way=rng.randrange(4),
            coh=rng.choice((1, 2, 3)),
            read_correctable=rng.random() < 0.4,
            read_uncorrectable=rng.random() < 0.4,
            extra_meta=extra,
        )
        compare_phases(ut_check, "M-LP-RTL-08-DELAYED", tx, fields)
        sample_tx_coverage(uca_load_pipe_env, tx)
