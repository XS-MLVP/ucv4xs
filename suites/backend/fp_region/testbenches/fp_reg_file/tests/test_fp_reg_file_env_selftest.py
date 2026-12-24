"""Positive and single-error self-checks for the FpRegFile environment.

These are infrastructure checks (``selftest`` + ``envcheck``), not DUT
functional-verification credit.  The positive controls prove the real driver,
monitor, oracle and comparison chain agree on legal transactions.  The negative
controls prove a wrong answer algorithm and an illegal transaction are rejected
at the expected checkpoint instead of passing silently.
"""

import pytest

from suites.backend.fp_region.testbenches.fp_reg_file.env import FpRegFileEnv
from suites.backend.fp_region.testbenches.fp_reg_file.env.checker import FpRegFileCheckError, FpRegFileChecker
from suites.backend.fp_region.testbenches.fp_reg_file.env.oracle import FpRegFileOracle
from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import (
    WriteRequest,
    normalize_read_addresses,
    normalize_writes,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

ALL_ONES = 0xFFFFFFFFFFFFFFFF
ALT_A = 0xAAAAAAAAAAAAAAAA
ALT_5 = 0x5555555555555555


class LastWriterOracle(FpRegFileOracle):
    """Wrong algorithm control: same-address writes keep the last writer."""

    def apply(self, writes):
        grouped = {}
        for item in writes:
            if item.wen:
                grouped.setdefault(item.addr, []).append(item)
        newly = []
        for addr, requests in grouped.items():
            if self._memory[addr] is None:
                newly.append(addr)
            self._memory[addr] = requests[-1].data
            self._last_writer[addr] = requests[-1].port
            self._last_data[addr] = requests[-1].data
        return tuple(newly)


@pytest.mark.asyncio
async def test_positive_write_read_and_persistence(fp_reg_file__env):
    env = fp_reg_file__env
    data = 0x0123456789ABCDEF
    await env.write(0, 5, data)
    for _ in range(3):
        observation = await env.settle(1, [5] * 14)
        assert observation[0].post_read_data == (data,) * 14
    stats = await env.finish()
    assert stats["cycles"] == 4
    assert stats["checked"] > 0


@pytest.mark.asyncio
async def test_positive_same_cycle_old_then_new(fp_reg_file__env):
    env = fp_reg_file__env
    old, new = 0x11, 0x22
    await env.write(0, 9, old)
    observation = await env.cycle([WriteRequest(1, 9, new)], [9] * 14)
    assert observation.pre_read_data == (old,) * 14
    assert observation.post_read_data == (new,) * 14
    assert observation.debug[9] == new


@pytest.mark.asyncio
async def test_positive_same_address_or_merge(fp_reg_file__env):
    env = fp_reg_file__env
    await env.write(0, 7, 0)
    observation = await env.cycle(
        [WriteRequest(0, 7, ALT_A), WriteRequest(1, 7, ALT_5)], [7] * 14
    )
    assert observation.post_read_data[0] == ALL_ONES

    parts = [0x0F0F0F0F0F0F0F0F, 0xF0F0F0F0F0F0F0F0, 0x00000000000000FF]
    expected = 0
    for item in parts:
        expected |= item
    observation = await env.cycle(
        [WriteRequest(port, 7, item) for port, item in enumerate(parts)],
        [7] * 14,
    )
    assert observation.post_read_data[0] == expected

    seven = [1 << bit for bit in range(7)]
    expected = 0
    for item in seven:
        expected |= item
    observation = await env.cycle(
        [WriteRequest(port, 7, item) for port, item in enumerate(seven)],
        [7] * 14,
    )
    assert observation.post_read_data[0] == expected

    assert env.coverage is not None
    report = env.coverage.groups["merge"].report()
    assert report["samples"] >= 1
    merge_width = next(
        item for item in report["points"] if item["name"] == "merge_width"
    )
    assert merge_width["counts"]["ports_2"] >= 1


@pytest.mark.asyncio
async def test_positive_debug_mirror_without_read(fp_reg_file__env):
    env = fp_reg_file__env
    data = 0xDEADBEEFCAFEF00D
    await env.write(3, 200, data)
    observation = await env.cycle((), [0] * 14)
    assert observation.debug[200] == data
    assert observation.checked > 0


@pytest.mark.asyncio
async def test_positive_uninitialized_values_are_not_compared(fp_reg_file__env):
    env = fp_reg_file__env
    observation = await env.cycle((), [13] * 14)
    assert observation.checked == 0
    assert observation.skipped_uninitialized >= 14


@pytest.mark.asyncio
async def test_positive_all_14_read_ports_independent(fp_reg_file__env):
    env = fp_reg_file__env
    values = [0x1000 + (index * 0x0101010101010101) for index in range(14)]
    for index, value in enumerate(values):
        await env.write(index % 7, index, value)
    observation = await env.cycle((), list(range(14)))
    assert observation.post_read_data == tuple(values)


@pytest.mark.asyncio
async def test_positive_finish_does_not_reset_or_redebt(fp_reg_file__env):
    env = fp_reg_file__env
    await env.write(0, 1, 0xABC)
    first = await env.finish()
    second = await env.finish()
    assert first == second
    observation = await env.read(1)
    assert observation.post_read_data == (0xABC,) * 14
    assert (await env.finish())["cycles"] == first["cycles"] + 1


def test_negative_input_domain_is_rejected():
    for port, addr, data in ((7, 0, 0), (0, 256, 0), (0, 0, 1 << 64)):
        with pytest.raises((TypeError, ValueError)):
            WriteRequest(port, addr, data)
    with pytest.raises((TypeError, ValueError)):
        WriteRequest(0, 0, 0, wen=1)
    with pytest.raises(ValueError):
        normalize_read_addresses([0] * 13)
    with pytest.raises(ValueError):
        normalize_writes([WriteRequest(0, 1, 1), WriteRequest(0, 2, 2)])


def test_negative_scoreboard_rejects_a_single_wrong_value():
    checker = FpRegFileChecker()
    checker.check(0x10, 0x10, "control.equal")
    assert checker.checked == 1
    with pytest.raises(FpRegFileCheckError) as excinfo:
        checker.check(0x10, 0x11, "control.mismatch")
    assert "control.mismatch" in str(excinfo.value)
    assert "expected" in str(excinfo.value)
    assert "actual" in str(excinfo.value)


@pytest.mark.asyncio
async def test_negative_wrong_merge_algorithm_is_caught(fp_reg_file__native_dut):
    native_dut = fp_reg_file__native_dut
    environment = FpRegFileEnv(
        native_dut, oracle=LastWriterOracle(), record_coverage=False
    )
    async with environment:
        await environment.write(0, 7, 0)
        with pytest.raises(FpRegFileCheckError) as excinfo:
            await environment.cycle(
                [WriteRequest(0, 7, ALT_A), WriteRequest(1, 7, ALT_5)],
                [7] * 14,
            )
        message = str(excinfo.value)
        assert "read_post[0]" in message
        assert "expected" in message and "actual" in message
        stats = await environment.finish()
    assert stats["cycles"] == 1
