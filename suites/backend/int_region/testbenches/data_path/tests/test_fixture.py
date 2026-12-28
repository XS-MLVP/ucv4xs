"""Fixture and environment wiring self-checks (not DUT functional credit)."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.data_path.env import IssueRequest
from toffee import ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_fixture_owns_real_datapath(data_path_env):
    """The env fixture must wrap the real compiled DataPath package."""
    env = data_path_env
    assert env.dut.__class__.__name__ == "DUTDataPath"
    assert len(env.channels) == 16
    await env.reset()
    snap = env.snapshot(["io_uopTopDown_uopsIssued", "io_uopTopDown_uopsIssuedCnt"])
    assert snap["io_uopTopDown_uopsIssued"] == 0
    assert snap["io_uopTopDown_uopsIssuedCnt"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_offer_snapshot(data_path_env):
    """A single legal OG0 offer is observed through the real handshake and stage-1 path."""
    env = data_path_env
    await env.reset()
    channel = env.channel(9, 0)
    snap = await env.offer(
        channel,
        {
            "fuType": 0x12345678,
            "robIdx_value": 0x5A,
            "dataSources_0_value": 0,
        },
        sample_channels=[channel],
        sample_globals=["io_uopTopDown_uopsIssued", "io_uopTopDown_uopsIssuedCnt"],
    )
    sample = snap.channel(9, 0)
    assert sample.ready == 1
    assert sample.accepted is True
    assert sample.og0_failed == 0
    assert sample.exu_valid == 1
    assert sample.exu["fuType"] == 0x12345678
    assert sample.exu["robIdx_value"] == 0x5A
    assert snap.globals["io_uopTopDown_uopsIssued"] == 1
    assert snap.globals["io_uopTopDown_uopsIssuedCnt"] == 1
    idle = await env.idle(1, sample_channels=[channel])
    assert idle.channel(9, 0).exu_valid == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rf_paths(data_path_env):
    """Integer writes/reads, unselected defaults and FP forwarding work through env APIs."""
    env = data_path_env
    await env.reset()
    v5 = 0x1122334455667788
    v6 = 0x8877665544332211
    await env.write_int(5, v5)
    await env.write_int(6, v6)

    ch4 = env.channel(4, 0)
    snap = await env.offer(
        ch4,
        {
            "dataSources_0_value": 8,
            "dataSources_1_value": 8,
            "rfBankRen_0_1": 1,
            "rfBankRen_1_2": 1,
        },
        payload={"psrc_0": 5, "psrc_1": 6},
        sample_channels=[ch4],
    )
    sample = snap.channel(4, 0)
    assert sample.accepted is True
    assert sample.exu_valid == 1
    assert sample.exu["src_0"] == v5
    assert sample.exu["src_1"] == v6

    unselected = await env.offer(
        ch4,
        {"dataSources_0_value": 0, "dataSources_1_value": 0},
        payload={"psrc_0": 5, "psrc_1": 6},
        sample_channels=[ch4],
    )
    u = unselected.channel(4, 0)
    assert u.accepted is True
    assert u.exu["src_0"] == 0
    assert u.exu["src_1"] == 0

    fp_value = 0xA5A5A5A55A5A5A5A
    ch12 = env.channel(12, 0)
    fp = await env.offer(
        ch12,
        {"fpRen_0": 1, "dataSources_0_value": 0},
        globals={"io_fpRfRdataIn_13": fp_value},
        sample_channels=[ch12],
    )
    f = fp.channel(12, 0)
    assert f.accepted is True
    assert f.exu["src_0"] == fp_value


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_vl_path(data_path_env):
    """VL write-back is observed by a subsequent VL read on channel 3_0."""
    env = data_path_env
    await env.reset()
    value = 0x5A
    await env.write_vl(3, value)
    ch3 = env.channel(3, 0)
    snap = await env.offer(
        ch3,
        {"vlRen": 1, "dataSources_0_value": 0},
        payload={"psrcVl": 3},
        sample_channels=[ch3],
    )
    sample = snap.channel(3, 0)
    assert sample.accepted is True
    assert sample.exu_valid == 1
    assert sample.exu["vl"] == value


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_bypass_probe(data_path_env):
    """Characterize the bypass write/read timing and wakeup index."""
    env = data_path_env
    await env.reset()
    await env.idle(2)
    data = 0xCAFEBABE12345678
    index = env.read("io_toWakeupQueueRCIdx_0")
    await env.idle(3)
    await env.write_bypass(data, settle_cycles=1)
    ch0 = env.channel(0, 0)
    snap = await env.offer(
        ch0,
        {"dataSources_0_value": 6, "rcIdx_0": index},
        sample_channels=[ch0],
        sample_globals=["io_toBypassNetworkRCData_0_0_0"],
    )
    rc_data = snap.globals["io_toBypassNetworkRCData_0_0_0"]
    assert rc_data == data, f"index={index} rc_data={rc_data:#x}"


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_flush_cancel(data_path_env):
    """Current/previous flush and load-cancel controls gate stage-1 transfer."""
    env = data_path_env
    await env.reset()
    ch = env.channel(9, 0)
    base = {"fuType": 0x10, "robIdx_value": 0x20, "robIdx_flag": 0, "robIdx_isFormer": 0}
    flush = {
        "io_flush_valid": 1,
        "io_flush_bits_level": 1,
        "io_flush_bits_robIdx_flag": 0,
        "io_flush_bits_robIdx_value": 0x20,
        "io_flush_bits_robIdx_isFormer": 0,
    }

    current = await env.offer(ch, base, globals=flush, sample_channels=[ch])
    assert current.channel(9, 0).accepted is True
    assert current.channel(9, 0).exu_valid == 0

    await env.reset()
    await env.pulse_flush(level=1, rob_flag=0, rob_value=0x20, is_former=0)
    previous = await env.offer(ch, base, sample_channels=[ch])
    assert previous.channel(9, 0).exu_valid == 0

    await env.reset()
    nomatch_flush = dict(flush)
    nomatch_flush["io_flush_bits_level"] = 0
    nomatch = await env.offer(
        ch,
        {**base, "robIdx_value": 0x01},
        globals=nomatch_flush,
        sample_channels=[ch],
    )
    assert nomatch.channel(9, 0).exu_valid == 1

    await env.reset()
    cancel_match = await env.offer(
        ch,
        {**base, "loadDependency_0": 2},
        globals={"io_ldCancel_0_ld2Cancel": 1},
        sample_channels=[ch],
    )
    assert cancel_match.channel(9, 0).exu_valid == 0

    cancel_nomatch = await env.offer(
        ch,
        {**base, "loadDependency_0": 1},
        globals={"io_ldCancel_0_ld2Cancel": 1},
        sample_channels=[ch],
    )
    assert cancel_nomatch.channel(9, 0).exu_valid == 1
    assert cancel_nomatch.channel(9, 0).exu["loadDependency_0"] == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_compare_positive_negative(data_path_env, data_path_check):
    """A correct snapshot passes and a one-field mutation fails at the same comparison path."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    channel = env.channel(9, 0)
    snap = await env.offer(
        channel,
        {"fuType": 0x0000_0042, "robIdx_value": 0x33, "dataSources_0_value": 0},
        sample_channels=[channel],
        sample_globals=["io_uopTopDown_uopsIssuedCnt"],
    )
    sample = snap.channel(9, 0)
    expected = {
        "ready": 1,
        "exu_valid": 1,
        "fuType": 0x0000_0042,
        "robIdx_value": 0x33,
        "issued_cnt": 1,
    }
    actual = {
        "ready": sample.ready,
        "exu_valid": sample.exu_valid,
        "fuType": sample.exu["fuType"],
        "robIdx_value": sample.exu["robIdx_value"],
        "issued_cnt": snap.globals["io_uopTopDown_uopsIssuedCnt"],
    }
    env.compare(expected, actual)
    ut_check("M-ISSUE-CLEAN", expected=expected, actual=actual)

    wrong = dict(actual)
    wrong["fuType"] ^= 1
    with pytest.raises(ScoreboardMismatch):
        env.compare(expected, wrong)
    with pytest.raises(ScoreboardMismatch):
        ut_check("M-ISSUE-CLEAN", expected=expected, actual=wrong)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_issue_api_validation(data_path_env):
    """The public issue API validates fields/widths and distinguishes offer, accept and tail."""
    env = data_path_env
    await env.reset()
    channel = env.channel(9, 0)
    request = IssueRequest(
        channel=channel,
        fu_type=0x0000_00A5,
        rob_idx_value=0x44,
        data_sources=(0,),
        load_dependencies=(1, 0, 0),
    )
    result = await env.issue(request)
    assert result.accepted is True
    assert result.exu_valid == 1
    assert result.exu["fuType"] == 0x0000_00A5
    assert result.exu["robIdx_value"] == 0x44
    assert result.exu["loadDependency_0"] == 2

    tail = await env.finish(observe_cycles=1)
    assert tail.channel(9, 0).exu_valid == 0

    with pytest.raises(ValueError):
        env.set_channel(channel, {"not_a_field": 1})
    with pytest.raises(ValueError):
        env.set("io_fromIntIQ_9_0_bits_fuType", 1 << 32)
    with pytest.raises(TypeError):
        IssueRequest(channel=channel, fu_type=0)  # missing rob_idx_value
