"""Basic transaction API smoke tests on the real LoadPipe DUT."""
from __future__ import annotations

import pytest

from suites.memblock.dcache.testbenches.load_pipe.checker.ucagent import check_snapshot


@pytest.mark.api
@pytest.mark.scenario("S-LP-FP-001")
async def test_basic_hit_transaction(uca_load_pipe_env, ut_check):
    tx = await uca_load_pipe_env.run_tx(
        vaddr=0x1080,
        paddr=0x9000,
        mask=0x00FF,
        tag_way=0,
        banks=[0x100 + i for i in range(8)],
    )
    exp = tx["expected"]
    expected = {
        "s0": {k: exp["s0"][k] for k in ("req_ready", "tag_read_valid", "tag_read_idx", "meta_read_valid", "meta_read_idx")},
        "s1": {k: exp["s1"][k] for k in ("bdata_read_valid", "bdata_way_en", "bdata_bank_mask", "bdata_addr", "bdata_addr_dup")},
        "s2": {k: exp["s2"][k] for k in ("resp_data", "resp_miss", "resp_handled", "miss_valid", "miss_addr", "miss_vaddr")},
        "s3": {k: exp["s3"][k] for k in ("access_flag_valid", "replace_valid", "resp_error_delayed", "resp_ecc_replay_delayed")},
        "s5": {"miss_valid": 0, "mtrack_s2_valid": 0, "access_flag_valid": 0, "replace_valid": 0},
    }
    actual = {
        "s0": {k: tx["s0"][k] for k in expected["s0"]},
        "s1": {k: tx["s1"][k] for k in expected["s1"]},
        "s2": {k: tx["s2"][k] for k in expected["s2"]},
        "s3": {k: tx["s3"][k] for k in expected["s3"]},
        "s5": {k: tx["s5"][k] for k in expected["s5"]},
    }
    check_snapshot(ut_check, "M-LP-FP-001-TIMING", expected, actual)


@pytest.mark.api
@pytest.mark.scenario("S-LP-FP-002")
async def test_basic_miss_transaction(uca_load_pipe_env, ut_check):
    tx = await uca_load_pipe_env.run_tx(
        vaddr=0x2400,
        paddr=0xA000,
        mask=0x00FF,
        tag_match=False,
        miss_resp_id=0x5,
        banks=[0x200 + i for i in range(8)],
    )
    exp = tx["expected"]
    expected = {
        "s0": {k: exp["s0"][k] for k in ("tag_read_idx", "meta_read_idx")},
        "s1": {k: exp["s1"][k] for k in ("bdata_bank_mask", "bdata_addr", "bdata_addr_dup")},
        "s2": {k: exp["s2"][k] for k in (
            "resp_miss", "resp_handled", "resp_mshr_id", "miss_valid",
            "miss_addr", "miss_vaddr", "miss_vaddr_alias", "miss_vaddr_set",
        )},
        "s5": {"miss_valid": 0, "s2_mq_nack": 0},
    }
    actual = {
        "s0": {k: tx["s0"][k] for k in expected["s0"]},
        "s1": {k: tx["s1"][k] for k in expected["s1"]},
        "s2": {k: tx["s2"][k] for k in expected["s2"]},
        "s5": {k: tx["s5"][k] for k in expected["s5"]},
    }
    check_snapshot(ut_check, "M-LP-FP-002-ADDR", expected, actual)
