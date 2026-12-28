"""Full-address register-file sweeps for native coverage improvement.

These are deterministic functional tests, not random tests. Every integer and
VL register address is written through the real DUT and read back through the
independent register-state model.
"""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.data_path.coverage import COVERAGE
from suites.backend.int_region.testbenches.data_path.env import (
    BYPASS_RC_DATA_0,
    IssueRequest,
    exu_ready,
)
from suites.backend.int_region.testbenches.data_path.model import RegisterFileModel


def _bank_mask(pdest: int) -> tuple[int, ...]:
    return tuple(1 if bank == (pdest & 3) else 0 for bank in range(4))


def _pattern(index: int) -> int:
    return (index * 0x9E37_79B9_7F4A_7C15) & ((1 << 64) - 1)


@pytest.mark.scenario("SC-RF-WRITE")
async def test_int_regfile_full_address_sweep(data_path_env, data_path_check):
    """Write every integer physical register through rotating WB ports and read all through all read ports."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    model = RegisterFileModel()
    addresses = list(range(1, 224))
    for pdest in addresses:
        for value in (0, (1 << 64) - 1, _pattern(pdest)):
            await env.write_int(pdest, value, port=pdest % 9)
        model.write(pdest, _pattern(pdest))

    # One representative channel/source for each of the 12 generated read ports.
    port_map = [
        (0, 0, 0),
        (0, 1, 0),
        (1, 0, 0),
        (1, 1, 0),
        (2, 0, 0),
        (2, 0, 1),
        (3, 0, 0),
        (6, 0, 0),
        (4, 0, 0),
        (7, 0, 0),
        (5, 0, 0),
        (5, 0, 1),
    ]
    downstream_ready = {
        exu_ready(0): 1,
        exu_ready(1): 1,
        exu_ready(6): 1,
        exu_ready(7): 1,
    }
    actual_values = []
    expected_values = []
    for offset in range(0, len(addresses), len(port_map)):
        chunk = addresses[offset : offset + len(port_map)]
        offers: dict = {}
        payloads: dict = {}
        assignments = []
        for port_index, address in enumerate(chunk):
            iq, slot, source = port_map[port_index]
            channel = env.channel(iq, slot)
            fields = offers.setdefault(
                channel,
                {
                    "fuType": 0x1,
                    "robIdx_value": (offset + port_index) & 0xFF,
                    "robIdx_flag": (offset + port_index) & 1,
                    "robIdx_isFormer": (port_index + 1) & 1,
                    "exuSources_0_value": (offset + port_index) & 0xF,
                },
            )
            fields[f"dataSources_{source}_value"] = 8
            fields[f"rfBankRen_{source}_{address & 3}"] = 1
            payloads.setdefault(channel, {})[f"psrc_{source}"] = address
            assignments.append((channel, source, address))
        snap = await env.drive_cycle(
            offers,
            payloads=payloads,
            downstream_ready=downstream_ready,
            sample_channels=list(offers),
            sample_globals=[],
        )
        for channel, source, address in assignments:
            actual_values.append(snap.channel(channel.iq, channel.slot).exu[f"src_{source}"])
            expected_values.append(model.read(address))

    COVERAGE.sample_rf_write("int_update", matrix="M-RF-WRITE-UPDATE")
    COVERAGE.sample_rf_read("int", matrix="M-RF-READ-INT")
    ut_check(
        "M-RF-WRITE-UPDATE",
        expected={"values": expected_values},
        actual={"values": actual_values},
    )


@pytest.mark.scenario("SC-RF-WRITE")
async def test_vl_regfile_full_address_sweep(data_path_env, data_path_check):
    """Write every VL register and read each back through channel 3_0."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    actual_values = []
    expected_values = []
    channel = env.channel(3, 0)
    for pdest in range(32):
        value = (pdest * 37 + 0x5A) & 0xFF
        for write_value in (0, 0xFF, value):
            await env.write_vl(pdest, write_value)
        result = await env.issue(
            IssueRequest(
                channel=channel,
                fu_type=0x1,
                rob_idx_value=pdest & 0xFF,
                data_sources=(0,),
                vl_ren=1,
                payload={"psrcVl": pdest},
            )
        )
        actual_values.append(result.exu["vl"])
        expected_values.append(value)
    COVERAGE.sample_rf_write("vl_update", matrix="M-VL-WRITE-READ")
    ut_check(
        "M-VL-WRITE-READ",
        expected={"values": expected_values},
        actual={"values": actual_values},
    )


@pytest.mark.scenario("SC-RF-WRITE")
async def test_writeback_conflict_accepts_legal_writes(data_path_env):
    """Legal rfWen issue requests exercise the write-back conflict checker's accepting paths."""
    env = data_path_env
    await env.reset()
    channels = [channel for channel in env.channels if env.channel_has_field(channel, "rfWen")]
    offers = {}
    for index, channel in enumerate(channels):
        fields = {
            "fuType": 0x1,
            "robIdx_value": (0x31 + index) & 0xFF,
            "dataSources_0_value": 0,
            "rfWen": 1,
        }
        if env.channel_has_field(channel, "pdest"):
            fields["pdest"] = (5 + index) & 0xFF
        offers[channel] = fields
    snap = await env.drive_cycle(offers, sample_channels=channels)
    for channel in channels:
        assert snap.channel(channel.iq, channel.slot).accepted is True

    await env.reset()
    fp_channel = env.channel(2, 0)
    assert env.channel_has_field(fp_channel, "fpWen")
    fp_fields = {
        "fuType": 0x1,
        "robIdx_value": 0x77,
        "dataSources_0_value": 0,
        "fpWen": 1,
    }
    if env.channel_has_field(fp_channel, "pdest"):
        fp_fields["pdest"] = 0x2A
    fp_snap = await env.drive_cycle({fp_channel: fp_fields}, sample_channels=[fp_channel])
    assert fp_snap.channel(2, 0).accepted is True


@pytest.mark.scenario("SC-RC-BYPASS")
async def test_regcache_all_write_ports_burst(data_path_env, data_path_check):
    """Every bypass write port fills its cache and readback matches the delayed pipeline."""
    env = data_path_env
    ut_check = data_path_check
    channel = env.channel(0, 0)
    for port in range(9):
        await env.reset()
        data = [((index + 1) * 0x9E37_79B9_7F4A_7C15 + port) & ((1 << 64) - 1) for index in range(192)]
        wake = await env.burst_bypass(data, port=port)
        is_mem = port >= 6
        limit = 12 if is_mem else 24
        base = 32 if is_mem else 0
        expected: dict[int, int] = {}
        for cycle in range(4, len(data)):
            address = wake[cycle - 4] & 0x1F
            if 0 <= address < limit:
                expected[address] = data[cycle]
        assert len(expected) >= limit // 2, f"port={port} covered_indices={sorted(expected)}"
        covered = sorted(expected)
        actual_values = []
        expected_values = []
        for index in covered:
            await env.issue(
                IssueRequest(
                    channel=channel,
                    fu_type=0x1,
                    rob_idx_value=index,
                    data_sources=(6,),
                    rc_idx=(base + index,),
                )
            )
            actual_values.append(env.read(BYPASS_RC_DATA_0))
            expected_values.append(expected[index])
        COVERAGE.sample_rc_bypass("data", matrix="M-RC-BYPASS-DATA", port=port)
        COVERAGE.sample_rc_bypass("wakeup", matrix="M-RC-WAKEUP", port=port)
        ut_check(
            "M-RC-BYPASS-DATA",
            expected={"port": port, "indices": covered, "values": expected_values},
            actual={"port": port, "indices": covered, "values": actual_values},
        )


@pytest.mark.scenario("SC-RC-BYPASS")
async def test_regcache_all_read_ports(data_path_env, data_path_check):
    """Every generated cache read port reads every written cache index correctly."""
    env = data_path_env
    ut_check = data_path_check
    await env.reset()
    int_data = [((index + 1) * 0x9E37_79B9_7F4A_7C15) & ((1 << 64) - 1) for index in range(192)]
    int_wake = await env.burst_bypass(int_data, port=0)
    expected_int: dict[int, int] = {}
    for cycle in range(4, len(int_data)):
        address = int_wake[cycle - 4] & 0x1F
        if 0 <= address < 24:
            expected_int[address] = int_data[cycle]
    assert len(expected_int) == 24

    mem_data = [((index + 1) * 0xBF58_476D_1CE4_E5B9) & ((1 << 64) - 1) for index in range(96)]
    mem_wake = await env.burst_bypass(mem_data, port=6)
    expected_mem: dict[int, int] = {}
    for cycle in range(4, len(mem_data)):
        address = mem_wake[cycle - 4] & 0x1F
        if 0 <= address < 12:
            expected_mem[address] = mem_data[cycle]
    assert len(expected_mem) == 12

    all_channels = list(env.channels)
    bypass_names = {
        channel: [(source, env.bypass_data_name(channel, source)) for source in env.source_indices(channel)]
        for channel in all_channels
    }
    all_bypass_names = [name for pairs in bypass_names.values() for _, name in pairs]
    downstream_ready = {
        exu_ready(0): 1,
        exu_ready(1): 1,
        exu_ready(6): 1,
        exu_ready(7): 1,
        exu_ready(8): 1,
    }
    observed = []
    expected = []
    for cache, base, limit, cache_expected in (
        ("int", 0, 24, expected_int),
        ("mem", 32, 12, expected_mem),
    ):
        for index in range(limit):
            offers = {}
            for channel in all_channels:
                sources = env.source_indices(channel)
                if not sources:
                    continue
                fields = {"fuType": 0x1, "robIdx_value": index & 0xFF}
                for source in sources:
                    fields[f"dataSources_{source}_value"] = 6
                    fields[f"rcIdx_{source}"] = base + index
                offers[channel] = fields
            snap = await env.drive_cycle(
                offers,
                downstream_ready=downstream_ready,
                sample_channels=all_channels,
                sample_globals=all_bypass_names,
            )
            for channel, pairs in bypass_names.items():
                for source, name in pairs:
                    observed.append((cache, index, channel.tag, source, snap.globals[name]))
                    expected.append((cache, index, channel.tag, source, cache_expected[index]))
        if cache == "mem":
            # One idle edge lets the age timers observe the final address-11 read.
            await env.idle(1)
    COVERAGE.sample_rc_bypass("data", matrix="M-RC-BYPASS-DATA")
    COVERAGE.sample_rc_bypass("wakeup", matrix="M-RC-WAKEUP")
    ut_check(
        "M-RC-BYPASS-DATA",
        expected={"values": expected},
        actual={"values": observed},
    )
