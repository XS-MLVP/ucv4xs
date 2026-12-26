"""Environment self-checks: bindings, transactions and comparison controls."""

from types import SimpleNamespace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwcache.coverage import selftest_coverage_model
from suites.memblock.mmu.testbenches.ptwcache.env.ucagent import PtwCacheEnv
from suites.memblock.mmu.testbenches.ptwcache.transactions import Request


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_binding_metadata(uca_ptwcache_native_dut):
    native_dut = uca_ptwcache_native_dut
    environment = PtwCacheEnv(native_dut)
    inventory = environment.port_inventory()
    assert inventory["total"] == 454
    assert inventory["inputs"] == 220
    assert inventory["outputs"] == 234
    assert environment.width_mismatches == {}
    assert environment.port_widths["io_resp_bits_toHptw_ppn"] == 36
    assert environment.port_widths["io_resp_bits_toHptw_resp_entry_ppn"] == 38


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_single_request(uca_ptwcache_env):
    env = uca_ptwcache_env
    await env.reset()
    await env.send_request(Request(vpn=0x12345, s2xlate=1, source=2, is_first=True))
    response = await env.recv_response(timeout_cycles=20)
    expected = {
        "vpn": 0x12345,
        "s2xlate": 1,
        "source": 2,
        "is_first": 1,
        "hit": 0,
    }
    actual = {
        "vpn": response.vpn,
        "s2xlate": response.s2xlate,
        "source": response.source,
        "is_first": response.is_first,
        "hit": response.hit,
    }
    env.check_response("SELFTEST-ENV-SINGLE", expected=expected, actual=actual)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_two_request_order(uca_ptwcache_env):
    env = uca_ptwcache_env
    await env.reset()
    await env.send_request(Request(vpn=0x111, source=1))
    await env.send_request(Request(vpn=0x222, source=2))
    first = await env.recv_response(timeout_cycles=20)
    second = await env.recv_response(timeout_cycles=20)
    expected = [("0x111", 1, 0), ("0x222", 2, 0)]
    actual = [
        (hex(first.vpn), first.source, first.hit),
        (hex(second.vpn), second.source, second.hit),
    ]
    env.compare_response(expected, actual)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_no_response_timeout(uca_ptwcache_env):
    env = uca_ptwcache_env
    await env.reset()
    with pytest.raises(TimeoutError):
        await env.recv_response(timeout_cycles=3)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_comparison_positive_negative(uca_ptwcache_native_dut):
    native_dut = uca_ptwcache_native_dut
    environment = PtwCacheEnv(native_dut)
    expected = SimpleNamespace(uid=0, payload=0x12, hit=1)
    good = SimpleNamespace(uid=0, payload=0x12, hit=1)
    environment.compare_response(expected, good)
    bad = SimpleNamespace(uid=0, payload=0x12, hit=0)
    with pytest.raises(ScoreboardMismatch, match="hit"):
        environment.compare_response(expected, bad)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_restored_width_controls(uca_ptwcache_native_dut):
    native_dut = uca_ptwcache_native_dut
    environment = PtwCacheEnv(native_dut)
    expected = {"toHptw_ppn": (0b11 << 36) | 0x123456789}
    good = {"toHptw_ppn": (0b11 << 36) | 0x123456789}
    environment.compare_response(expected, good)
    bad = {"toHptw_ppn": (0b01 << 36) | 0x123456789}
    with pytest.raises(ScoreboardMismatch, match="toHptw_ppn"):
        environment.compare_response(expected, bad)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_coverage_model_selftest():
    report = selftest_coverage_model()
    assert isinstance(report, dict) and report
