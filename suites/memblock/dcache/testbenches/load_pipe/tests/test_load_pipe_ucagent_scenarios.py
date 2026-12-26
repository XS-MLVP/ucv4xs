"""Scenario tests for LoadPipe (batch 1: FP-003..008, RST-001, RTL-02..04)."""
from __future__ import annotations

import pytest

from suites.memblock.dcache.testbenches.load_pipe.checker.ucagent import (
    check_snapshot,
    compare_phases,
    sample_perf_coverage,
    sample_tx_coverage,
)


async def run_and_check(uca_load_pipe_env, ut_check, matrix_id, phases, **kw):
    tx = await uca_load_pipe_env.run_tx(**kw)
    compare_phases(ut_check, matrix_id, tx, phases)
    sample_tx_coverage(uca_load_pipe_env, tx)
    return tx


HIT_FIELDS = {
    "s0": ("req_ready", "tag_read_valid", "tag_read_idx", "meta_read_valid", "meta_read_idx"),
    "s1": ("bdata_read_valid", "bdata_way_en", "bdata_bank_mask", "bdata_addr", "bdata_addr_dup"),
    "s2": ("resp_data", "resp_miss", "resp_handled", "miss_valid", "miss_addr", "miss_vaddr"),
    "s3": ("access_flag_valid", "replace_valid", "resp_error_delayed", "resp_ecc_replay_delayed"),
}


@pytest.mark.scenario("S-LP-FP-003")
async def test_sc_lp_003(uca_load_pipe_env, ut_check):
    cmds = (0, 1, 3, 2)
    for way, cmd in enumerate(cmds):
        await run_and_check(
            uca_load_pipe_env, ut_check, "M-LP-FP-003-HIT", HIT_FIELDS,
            vaddr=0x1000 + way * 0x80, paddr=0x8000 + way * 0x1000,
            mask=0x00FF, tag_way=way, cmd=cmd,
            banks=[0x1000 + way * 0x100 + b for b in range(8)],
        )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-003-MISS",
        {"s0": ("tag_read_idx", "meta_read_idx"),
         "s2": ("resp_data", "resp_miss", "resp_handled", "miss_valid", "miss_addr", "miss_vaddr")},
        vaddr=0x2000, paddr=0x9000, mask=0x00FF, tag_match=False,
        banks=[0x10 + b for b in range(8)],
    )


MISS_FIELDS = {
    "s2": (
        "resp_miss", "resp_handled", "resp_mshr_id", "miss_valid",
        "miss_source", "miss_cmd", "miss_addr", "miss_vaddr",
        "miss_vaddr_alias", "miss_vaddr_set", "miss_coh", "miss_id",
        "miss_btot", "miss_occupy_way", "miss_cancel", "miss_is_spec",
        "s2_mq_nack",
    ),
    "s5": ("miss_valid", "mtrack_s2_valid", "resp_handled"),
}


@pytest.mark.scenario("S-LP-FP-004")
async def test_sc_lp_004(uca_load_pipe_env, ut_check):
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-004-FIELDS", MISS_FIELDS,
        vaddr=0x2400, paddr=0xA000, mask=0x00FF, tag_match=False,
        miss_resp_id=0x5, banks=[0x100 + b for b in range(8)],
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-004-SUPPRESS",
        {"s2": ("miss_valid", "resp_handled", "miss_cancel", "s2_mq_nack", "miss_is_spec")},
        vaddr=0x2400, paddr=0xA000, mask=0x00FF, tag_match=False,
        mshr_full=True, miss_resp_id=0x5,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-004-SUPPRESS",
        {"s2": ("miss_valid", "resp_handled", "miss_cancel", "s2_mq_nack", "miss_is_spec")},
        vaddr=0x2400, paddr=0xA000, mask=0x00FF, tag_match=False,
        wbq_block=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-004-SUPPRESS",
        {"s2": ("miss_valid", "resp_handled", "miss_cancel", "s2_mq_nack", "miss_is_spec")},
        vaddr=0x2400, paddr=0xA000, mask=0x00FF, tag_match=False,
        miss_resp_handled=False,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-004-SUPPRESS",
        {"s2": ("miss_valid", "resp_handled", "miss_cancel", "s2_mq_nack", "miss_is_spec")},
        vaddr=0x2400, paddr=0xA000, mask=0x00FF, tag_match=False,
        specmiss=True, grant_valid=False,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-004-SUPPRESS",
        {"s2": ("miss_valid", "resp_handled", "miss_cancel", "s2_mq_nack", "miss_is_spec")},
        vaddr=0x2400, paddr=0xA000, mask=0x00FF, tag_match=False,
        miss_req_ready=False,
    )


@pytest.mark.scenario("S-LP-FP-005")
async def test_sc_lp_005(uca_load_pipe_env, ut_check):
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-005-S1KILL",
        {"s1": ("bdata_read_valid", "bdata_way_en"),
         "s2": ("resp_miss", "resp_handled", "miss_valid", "miss_cancel", "mtrack_s2_valid"),
         "s3": ("access_flag_valid", "replace_valid")},
        vaddr=0x2800, paddr=0xB000, mask=0x00FF, tag_way=0, s1_kill=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-005-S2KILL",
        {"s2": ("resp_miss", "resp_handled", "miss_valid", "miss_cancel", "mtrack_s2_valid"),
         "s3": ("access_flag_valid", "replace_valid")},
        vaddr=0x2800, paddr=0xB000, mask=0x00FF, tag_way=0, s2_kill=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-005-S2KILL",
        {"s2": ("resp_miss", "resp_handled", "miss_valid", "miss_cancel",
                "mtrack_s2_valid", "s2_mq_nack")},
        vaddr=0x2800, paddr=0xB000, mask=0x00FF, tag_match=False, s2_kill=True,
    )


@pytest.mark.scenario("S-LP-FP-006")
async def test_sc_lp_006(uca_load_pipe_env, ut_check):
    for kw in (
        {"bank_conflict": True},
        {"rr_bank_conflict": True},
        {},
    ):
        await run_and_check(
            uca_load_pipe_env, ut_check, "M-LP-FP-006-CONFLICT",
            {"s2": ("s2_bank_conflict", "s2_rr_bank_conflict")},
            vaddr=0x3000, paddr=0xC000, mask=0x00FF, tag_way=0, **kw,
        )


@pytest.mark.scenario("S-LP-FP-007")
async def test_sc_lp_007(uca_load_pipe_env, ut_check):
    for mask in (0x1, 0x18, 0xFFFF):
        await run_and_check(
            uca_load_pipe_env, ut_check, "M-LP-FP-007-MASK",
            {"s1": ("bdata_bank_mask", "bdata_addr", "bdata_addr_dup",
                    "bdata_lqidx_flag", "bdata_lqidx_value")},
            vaddr=0x1080, paddr=0x9000, mask=mask, tag_way=1,
        )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-007-MASK",
        {"s1": ("bdata_bank_mask", "bdata_addr", "bdata_addr_dup",
                "bdata_lqidx_flag", "bdata_lqidx_value")},
        vaddr=0x1080, paddr=0x9000, mask=0x00FF, tag_way=1, load128=True,
        lqidx_flag=1, lqidx_value=0x55,
    )


@pytest.mark.scenario("S-LP-FP-008")
async def test_sc_lp_008(uca_load_pipe_env, ut_check):
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-008-GRANT",
        {"s2": ("miss_valid", "miss_is_spec", "miss_id", "resp_handled", "miss_cancel")},
        vaddr=0x2800, paddr=0xB000, mask=0x00FF, tag_match=False,
        specmiss=True, grant_valid=True, grant_bits=0xA,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-008-GRANT",
        {"s2": ("miss_valid", "miss_is_spec", "miss_id", "resp_handled", "miss_cancel")},
        vaddr=0x2800, paddr=0xB000, mask=0x00FF, tag_match=False,
        specmiss=True, grant_valid=False, grant_bits=0x5,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-FP-008-GRANT",
        {"s2": ("miss_valid", "miss_is_spec", "miss_id", "resp_handled", "miss_cancel")},
        vaddr=0x2800, paddr=0xB000, mask=0x00FF, tag_match=False,
        specmiss=True, mshr_full=True, grant_valid=True, grant_bits=0x3,
    )


@pytest.mark.scenario("S-LP-RST-001")
async def test_sc_lp_rst_001(uca_load_pipe_env, ut_check):
    tx = await uca_load_pipe_env.reset_mid_tx(reset_phase="s1", vaddr=0x3000, paddr=0xC000, tag_way=1)
    expected = {
        "s0": {"tag_read_valid": 1, "tag_read_idx": tx["s0"]["tag_read_idx"]},
        "s1": {"bdata_read_valid": 1},
        "during": {"bdata_read_valid": 0, "miss_valid": 0, "mtrack_s2_valid": 0},
        "after": {"miss_valid": 0, "mtrack_s2_valid": 0, "access_flag_valid": 0,
                  "replace_valid": 0, "data_evict_valid": 0},
    }
    actual = {
        "s0": {k: tx["s0"][k] for k in expected["s0"]},
        "s1": {k: tx["s1"][k] for k in expected["s1"]},
        "during": {k: tx["during"][k] for k in expected["during"]},
        "after": {k: tx["after"][k] for k in expected["after"]},
    }
    check_snapshot(ut_check, "M-LP-RST-001-CLEAR", expected, actual)
    if uca_load_pipe_env.coverage is not None:
        uca_load_pipe_env.coverage.sample_reset()


@pytest.mark.scenario("S-LP-RTL-02")
async def test_sc_lp_rtl_02(uca_load_pipe_env, ut_check):
    ce_fields = {
        "s2": ("resp_miss", "resp_handled", "miss_valid", "miss_cancel", "s2_mq_nack",
               "tag_evict_valid", "tag_evict_way", "tag_evict_addr", "tag_evict_vaddr"),
        "s3": ("resp_error_delayed", "resp_ecc_replay_delayed"),
    }
    for way in range(4):
        await run_and_check(
            uca_load_pipe_env, ut_check, "M-LP-RTL-02-CE", ce_fields,
            vaddr=0x3800, paddr=0xD000, mask=0x00FF, tag_way=way,
            tag_error_way=way, tag_error_kind="single",
        )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-02-UE",
        {"s2": ("resp_miss", "resp_handled", "miss_valid", "miss_cancel", "s2_mq_nack",
                "tag_evict_valid", "tag_evict_way"),
         "s3": ("resp_error_delayed", "resp_ecc_replay_delayed")},
        vaddr=0x3800, paddr=0xD000, mask=0x00FF, tag_way=0,
        tag_error_way=0, tag_error_kind="double",
    )


@pytest.mark.scenario("S-LP-RTL-03")
async def test_sc_lp_rtl_03(uca_load_pipe_env, ut_check):
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-03-BTOT",
        {"s2": ("resp_miss", "resp_handled", "miss_valid", "miss_btot", "miss_coh",
                "miss_occupy_way", "miss_cancel", "s2_mq_nack")},
        vaddr=0x4000, paddr=0xE000, mask=0x00FF, tag_way=0,
        cmd=0x1, coh=1, occupy_fail=False,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-03-BTOT",
        {"s2": ("resp_miss", "resp_handled", "miss_valid", "miss_btot", "miss_coh",
                "miss_occupy_way", "miss_cancel", "s2_mq_nack")},
        vaddr=0x4000, paddr=0xE000, mask=0x00FF, tag_way=0,
        cmd=0x1, coh=1, occupy_fail=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-03-NONBTOT",
        {"s2": ("resp_miss", "resp_handled", "miss_valid", "miss_btot",
                "miss_cancel", "s2_mq_nack")},
        vaddr=0x4000, paddr=0xE000, mask=0x00FF, tag_way=0,
        cmd=0, coh=3, occupy_fail=True,
    )


@pytest.mark.scenario("S-LP-RTL-04")
async def test_sc_lp_rtl_04(uca_load_pipe_env, ut_check):
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-04-MISSKILL",
        {"s2": ("resp_miss", "resp_handled", "miss_valid", "miss_cancel",
                "s2_mq_nack", "mtrack_s2_valid")},
        vaddr=0x4800, paddr=0xF000, mask=0x00FF, tag_match=False,
        s2_kill=True, miss_req_ready=True, miss_resp_handled=True, miss_resp_id=0x7,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-04-MISSKILL",
        {"s0": ("req_ready", "tag_read_valid"),
         "s2": ("resp_miss", "resp_handled", "miss_valid", "miss_cancel",
                "mtrack_s2_valid")},
        vaddr=0x4800, paddr=0xF000, mask=0x00FF, tag_way=1,
    )


@pytest.mark.scenario("S-LP-RTL-05")
async def test_sc_lp_rtl_05(uca_load_pipe_env, ut_check):
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-05-QUERY",
        {"s1": ("spec_query_valid", "spec_query_vaddr", "spec_query_paddr", "spec_query_grow"),
         "s2": ("miss_valid", "miss_id", "miss_is_spec", "miss_cancel")},
        vaddr=0x5000, paddr=0x11000, mask=0x00FF, tag_match=False,
        cmd=0x1, specmiss=True, mshr_full=False, grant_valid=True, grant_bits=0x9,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-05-QUERY",
        {"s1": ("spec_query_valid", "spec_query_vaddr", "spec_query_paddr", "spec_query_grow"),
         "s2": ("miss_valid", "miss_id", "miss_is_spec", "miss_cancel")},
        vaddr=0x5000, paddr=0x11000, mask=0x00FF, tag_match=False,
        cmd=0x0, specmiss=True, mshr_full=True, grant_valid=True, grant_bits=0x4,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-05-QUERY",
        {"s1": ("spec_query_valid", "spec_query_vaddr", "spec_query_paddr", "spec_query_grow"),
         "s2": ("miss_valid", "miss_id", "miss_is_spec", "miss_cancel")},
        vaddr=0x5000, paddr=0x11000, mask=0x00FF, tag_match=False,
        cmd=0x0, specmiss=True, mshr_full=False, s1_kill=True, grant_valid=True, grant_bits=0x2,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-05-QUERY",
        {"s1": ("spec_query_valid", "spec_query_vaddr", "spec_query_paddr", "spec_query_grow"),
         "s2": ("miss_valid", "miss_id", "miss_is_spec", "miss_cancel")},
        vaddr=0x5000, paddr=0x11000, mask=0x00FF, tag_match=False,
        cmd=0x1, specmiss=True, mshr_full=False, grant_valid=False, grant_bits=0x7,
    )


@pytest.mark.scenario("S-LP-RTL-06")
async def test_sc_lp_rtl_06(uca_load_pipe_env, ut_check):
    fields = {
        "s0": ("mtrack_s0_valid", "mtrack_s0_vaddr"),
        "s2": ("mtrack_s2_valid", "mtrack_s2_vaddr", "mtrack_s2_way"),
    }
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-06-MTRACK", fields,
        vaddr=0x6000, paddr=0x12000, mask=0x00FF, tag_way=0, cmd=0, instrtype=0,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-06-MTRACK", fields,
        vaddr=0x6000, paddr=0x12000, mask=0x00FF, tag_match=False, cmd=0, instrtype=0,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-06-MTRACK", fields,
        vaddr=0x6080, paddr=0x12000, mask=0x00FF, tag_way=0, cmd=0, instrtype=0, load128=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-06-MTRACK", fields,
        vaddr=0x6000, paddr=0x12000, mask=0x00FF, tag_way=0, cmd=0, instrtype=3,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-06-MTRACK", fields,
        vaddr=0x6000, paddr=0x12000, mask=0x00FF, tag_way=0, cmd=1, instrtype=0,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-06-MTRACK", fields,
        vaddr=0x6000, paddr=0x12000, mask=0x00FF, tag_way=0, cmd=0, instrtype=0, s2_kill=True,
    )


@pytest.mark.scenario("S-LP-RTL-07")
async def test_sc_lp_rtl_07(uca_load_pipe_env, ut_check):
    fields = {
        "s1": ("bdata_addr", "bdata_addr_dup", "bdata_bank_mask"),
        "s2": ("miss_vaddr", "miss_vaddr_alias", "miss_vaddr_set", "occupy_set"),
    }
    vaddr = 0x1234567890
    paddr = 0xABCDE000
    vdup = (vaddr & 0xFFF) | (0x321 << 12)
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-07-ADDR", fields,
        vaddr=vaddr, vaddr_dup=vdup, paddr=paddr, mask=0x00FF, tag_way=1,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-07-ADDR", fields,
        vaddr=vaddr, paddr=paddr, mask=0x00FF, tag_way=2,
    )
    vaddr128 = 0x1090
    paddr128 = 0x22000
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-07-ADDR", fields,
        vaddr=vaddr128, paddr=paddr128,
        paddr_lsu=(paddr128 & ~0x3F) | 0x30,
        paddr_dc=(paddr128 & ~0x3F) | 0x30,
        mask=0x00FF, tag_way=1, load128=True,
    )


@pytest.mark.scenario("S-LP-RTL-08")
async def test_sc_lp_rtl_08(uca_load_pipe_env, ut_check):
    fields = {
        "s2": ("tag_evict_valid", "tag_evict_way"),
        "s3": ("resp_error_delayed", "resp_ecc_replay_delayed", "resp_tl_denied",
               "resp_tl_corrupt", "data_evict_valid", "data_evict_addr",
               "data_evict_vaddr", "data_evict_way", "data_evict_clean_only"),
    }
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-08-DELAYED", fields,
        vaddr=0x7000, paddr=0x13000, mask=0x00FF, tag_way=0, coh=3,
        read_correctable=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-08-DELAYED", fields,
        vaddr=0x7000, paddr=0x13000, mask=0x00FF, tag_way=0, coh=1,
        read_uncorrectable=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-08-DELAYED", fields,
        vaddr=0x7000, paddr=0x13000, mask=0x00FF, tag_way=0, coh=3,
        read_uncorrectable=True,
    )
    denied = [{"denied": 1, "corrupt": 0, "prefetch": 0}] + [
        {"denied": 0, "corrupt": 0, "prefetch": 0} for _ in range(3)
    ]
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-08-DELAYED", fields,
        vaddr=0x7000, paddr=0x13000, mask=0x00FF, tag_way=0, coh=3,
        extra_meta=denied,
    )
    corrupt = [{"denied": 0, "corrupt": 1, "prefetch": 0}] + [
        {"denied": 0, "corrupt": 0, "prefetch": 0} for _ in range(3)
    ]
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-08-DELAYED", fields,
        vaddr=0x7000, paddr=0x13000, mask=0x00FF, tag_way=0, coh=3,
        extra_meta=corrupt,
    )


@pytest.mark.scenario("S-LP-RTL-09")
async def test_sc_lp_rtl_09(uca_load_pipe_env, ut_check):
    fields = {
        "s2": ("resp_meta_prefetch", "prefetch_stat_total", "prefetch_stat_late"),
        "s3": ("access_flag_valid", "access_flag_idx", "access_flag_way",
               "prefetch_flag_valid", "prefetch_flag_idx", "prefetch_flag_way",
               "latency_flag_valid", "latency_flag_idx", "latency_flag_way",
               "cf_query_valid", "cf_query_idx", "cf_query_way",
               "cf_enq_valid", "cf_enq_idx", "cf_enq_way",
               "prefetch_stat_hit_pf", "prefetch_stat_hit_source",
               "replace_valid", "replace_set", "replace_way"),
    }
    prefetch = [{"denied": 0, "corrupt": 0, "prefetch": 2}] + [
        {"denied": 0, "corrupt": 0, "prefetch": 0} for _ in range(3)
    ]
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-09-FLAGS", fields,
        vaddr=0x7800, paddr=0x14000, mask=0x00FF, tag_way=0, coh=3,
        instrtype=0, extra_meta=prefetch, cf_query_resp=False,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-09-FLAGS", fields,
        vaddr=0x7800, paddr=0x14000, mask=0x00FF, tag_way=0, coh=3,
        instrtype=0, extra_meta=prefetch, cf_query_resp=True,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-09-FLAGS", fields,
        vaddr=0x7800, paddr=0x14000, mask=0x00FF, tag_way=0, coh=3,
        instrtype=3, extra_meta=None,
    )
    await run_and_check(
        uca_load_pipe_env, ut_check, "M-LP-RTL-09-FLAGS", fields,
        vaddr=0x7800, paddr=0x14000, mask=0x00FF, tag_way=0, coh=3,
        instrtype=0, extra_meta=prefetch, cf_query_resp=False, s2_kill=True,
    )


@pytest.mark.scenario("S-LP-RTL-10")
async def test_sc_lp_rtl_10(uca_load_pipe_env, ut_check):
    cases = [
        dict(vaddr=0x8000, paddr=0x15000, mask=0x00FF, tag_way=0, cmd=0, instrtype=0),
        dict(vaddr=0x8000, paddr=0x15000, mask=0x00FF, tag_match=False, cmd=0, instrtype=0),
        dict(vaddr=0x8000, paddr=0x15000, mask=0x00FF, tag_match=False, cmd=0, instrtype=0,
             miss_req_ready=False),
        dict(vaddr=0x8000, paddr=0x15000, mask=0x00FF, tag_match=False, cmd=0, instrtype=0,
             banked_ready=False),
        dict(vaddr=0x8000, paddr=0x15000, mask=0x00FF, tag_way=0, cmd=0, instrtype=0,
             bank_conflict=True),
    ]
    for kw in cases:
        tx = await uca_load_pipe_env.run_tx(**kw)
        expected = {
            "s2": {"perf_0": tx["expected"]["perf0"]["perf_0"]},
            "s4": {f"perf_{i}": tx["expected"]["s4"][f"perf_{i}"] for i in range(1, 7)},
        }
        actual = {
            "s2": {"perf_0": tx["s2"]["perf_0"]},
            "s4": {f"perf_{i}": tx["s4"][f"perf_{i}"] for i in range(1, 7)},
        }
        check_snapshot(ut_check, "M-LP-RTL-10-PERF", expected, actual)
        sample_tx_coverage(uca_load_pipe_env, tx)
        sample_perf_coverage(uca_load_pipe_env, tx)
