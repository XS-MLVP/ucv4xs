"""Environment and comparison-chain self-checks (no DUT functional credit)."""
from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.dcache.testbenches.load_pipe.checker.ucagent import check_snapshot


S0_FIELDS = ("req_ready", "tag_read_valid", "tag_read_idx", "meta_read_valid", "meta_read_idx")
S1_FIELDS = ("bdata_read_valid", "bdata_way_en", "bdata_bank_mask", "bdata_addr", "bdata_addr_dup")
S2_FIELDS = (
    "resp_data",
    "resp_miss",
    "resp_handled",
    "resp_mshr_id",
    "miss_valid",
    "miss_addr",
    "miss_vaddr",
    "miss_vaddr_alias",
    "miss_vaddr_set",
    "miss_coh",
)
S3_FIELDS = (
    "resp_error_delayed",
    "resp_ecc_replay_delayed",
    "access_flag_valid",
    "replace_valid",
    "data_evict_valid",
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_and_single_field_negative(uca_load_pipe_env, ut_check):
    tx = await uca_load_pipe_env.run_tx(
        vaddr=0x1080,
        paddr=0x9000,
        mask=0x00FF,
        tag_way=2,
        banks=[0x100 + i for i in range(8)],
    )
    exp = tx["expected"]
    expected = {
        "s0": {k: exp["s0"][k] for k in S0_FIELDS},
        "s1": {k: exp["s1"][k] for k in S1_FIELDS},
        "s2": {k: exp["s2"][k] for k in S2_FIELDS},
        "s3": {k: exp["s3"][k] for k in S3_FIELDS},
    }
    actual = {
        "s0": {k: tx["s0"][k] for k in S0_FIELDS},
        "s1": {k: tx["s1"][k] for k in S1_FIELDS},
        "s2": {k: tx["s2"][k] for k in S2_FIELDS},
        "s3": {k: tx["s3"][k] for k in S3_FIELDS},
    }
    check_snapshot(ut_check, "M-LP-FP-003-HIT", expected, actual)

    bad = {
        "s0": dict(actual["s0"]),
        "s1": dict(actual["s1"]),
        "s2": dict(actual["s2"]),
        "s3": dict(actual["s3"]),
    }
    bad["s2"]["resp_data"] ^= 1 << 17
    with pytest.raises(ScoreboardMismatch, match="M-LP-FP-003-HIT"):
        check_snapshot(ut_check, "M-LP-FP-003-HIT", expected, bad)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_completion_idle_and_miss_negative(uca_load_pipe_env, ut_check):
    tx = await uca_load_pipe_env.run_tx(
        vaddr=0x2400,
        paddr=0xA000,
        tag_match=False,
        miss_resp_id=0x5,
        banks=[0x200 + i for i in range(8)],
    )
    exp = tx["expected"]
    expected = {
        "resp_miss": exp["s2"]["resp_miss"],
        "resp_handled": exp["s2"]["resp_handled"],
        "miss_valid": exp["s2"]["miss_valid"],
        "miss_addr": exp["s2"]["miss_addr"],
        "miss_vaddr": exp["s2"]["miss_vaddr"],
        "resp_mshr_id": exp["s2"]["resp_mshr_id"],
        "s5_miss_valid": 0,
        "s5_mtrack_s2_valid": 0,
        "s5_resp_handled": 0,
    }
    actual = {
        "resp_miss": tx["s2"]["resp_miss"],
        "resp_handled": tx["s2"]["resp_handled"],
        "miss_valid": tx["s2"]["miss_valid"],
        "miss_addr": tx["s2"]["miss_addr"],
        "miss_vaddr": tx["s2"]["miss_vaddr"],
        "resp_mshr_id": tx["s2"]["resp_mshr_id"],
        "s5_miss_valid": tx["s5"]["miss_valid"],
        "s5_mtrack_s2_valid": tx["s5"]["mtrack_s2_valid"],
        "s5_resp_handled": tx["s5"]["resp_handled"],
    }
    check_snapshot(ut_check, "M-LP-FP-004-FIELDS", expected, actual)

    bad = dict(actual)
    bad["miss_addr"] ^= 1 << 6
    with pytest.raises(ScoreboardMismatch, match="M-LP-FP-004-FIELDS"):
        check_snapshot(ut_check, "M-LP-FP-004-FIELDS", expected, bad)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_path_known_answer(uca_load_pipe_env):
    tx = await uca_load_pipe_env.reset_mid_tx(
        reset_phase="s1",
        vaddr=0x3000,
        paddr=0xC000,
        tag_way=1,
    )
    assert tx["s0"]["tag_read_valid"] == 1
    assert tx["s1"]["bdata_read_valid"] == 1
    assert tx["during"]["bdata_read_valid"] == 0
    assert tx["after"]["miss_valid"] == 0
    assert tx["after"]["mtrack_s2_valid"] == 0
