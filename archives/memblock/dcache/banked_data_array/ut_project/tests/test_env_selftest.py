"""Environment self-tests for BankedDataArray (selftest / envcheck).

These nodes verify the environment interaction and comparison chain against
the real native DUT.  They are `@pytest.mark.selftest` and
`@pytest.mark.envcheck`: infrastructure self-checks, not DUT functional
scenario credit.
"""

from __future__ import annotations

import pytest

import env.bundle as bundle_module
from checker import CheckerMismatch
from env.bundle import BundleContractError, PORT_SPECS, discover_dut_ports, validate_ports
from env.driver import ReadDriver
from transactions import (
    ReadlineRequest,
    ReadRequest,
    WriteRequest,
    low_addr,
    way_en_for,
)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_write_read_positive(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(0), 0, 0x1234))
    await env.write(WriteRequest.single_bank(0, low_addr(0), 1, 0xABCD))
    req0 = ReadRequest(
        port=0,
        addr=low_addr(0),
        addr_dup=low_addr(0),
        way_en=way_en_for(0),
        bank_mask=1 << 0,
        lqidx_flag=0,
        lqidx_value=0,
    )
    await env.read(req0)
    req2 = ReadRequest(
        port=2,
        addr=low_addr(0),
        addr_dup=low_addr(0),
        way_en=way_en_for(1),
        bank_mask=1 << 0,
        lqidx_flag=0,
        lqidx_value=0,
    )
    await env.read(req2)
    await env.finish()
    counts = env.checker.counts
    assert counts["write_beats"] >= 2
    assert counts["write_commits"] >= 2
    assert counts["read_accepts"] >= 2
    assert counts["read_slots_compared"] >= 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_readline_positive(env):
    await env.idle(1)
    req = WriteRequest.multi_bank(
        {
            0: (low_addr(0), 0, 0x5A5A),
            1: (low_addr(0), 0, 0xA5A5),
        }
    )
    await env.write(req)
    line = ReadlineRequest(addr=low_addr(0), rmask=0b11, way=0)
    await env.readline(line, capture=True, hold_update=True, hold_read=True)
    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= 1
    assert counts["line_compared_banks"] >= 2
    assert counts["line_ecc_checks"] >= 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_blocked_read_and_recovery(env):
    await env.idle(1)
    wreq = WriteRequest.single_bank(0, low_addr(0), 0, 0x7777)
    # Write valid beat only; commit is scheduled for the next edge.
    await env.write(wreq, wait_commit=False)
    rreq = ReadRequest(
        port=0,
        addr=low_addr(0),
        addr_dup=low_addr(0),
        way_en=way_en_for(0),
        bank_mask=1 << 0,
        lqidx_flag=0,
        lqidx_value=0,
    )
    # Next beat read must be blocked by the registered write mask.
    ready = await env.read_cycle([rreq, None, None])
    assert ready[0] is False
    # After the blocked beat the write has committed; a fresh read sees new data.
    await env.read(rreq, wait_response=True)
    await env.finish()
    assert env.checker.counts["ready_checks"] >= 2
    assert env.checker.counts["read_slots_compared"] >= 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_rejects_wrong_expected(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(0), 0, 0x1111))
    # Single-error control: corrupt the independent model expectation only.
    env.model.write_row(0, 0, 0, 0x2222)
    rreq = ReadRequest(
        port=0,
        addr=low_addr(0),
        addr_dup=low_addr(0),
        way_en=way_en_for(0),
        bank_mask=1 << 0,
        lqidx_flag=0,
        lqidx_value=0,
    )
    with pytest.raises(CheckerMismatch) as excinfo:
        await env.read(rreq, wait_response=True)
    message = str(excinfo.value)
    assert "expected=0x2222" in message
    assert "observed=0x1111" in message


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_rejects_unobserved_response(env):
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(0), 0, 0x2468))
    rreq = ReadRequest(
        port=0,
        addr=low_addr(0),
        addr_dup=low_addr(0),
        way_en=way_en_for(0),
        bank_mask=1 << 0,
        lqidx_flag=0,
        lqidx_value=0,
    )
    await env.read(rreq, wait_response=False)
    with pytest.raises(CheckerMismatch) as excinfo:
        await env.finish(observe_cycles=0)
    assert "response not observed" in str(excinfo.value)
    # Observing the contract response settles the obligation; no auto-clear.
    await env.idle(1)
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_duplicate_driver_claim_rejected(env):
    duplicate = ReadDriver(env.bundle, env.dut.clock, name="duplicate_read_driver")
    with pytest.raises(Exception) as excinfo:
        await duplicate.__aenter__()
    message = str(excinfo.value).lower()
    assert "claim" in message or "driver" in message or "own" in message


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_bundle_contract_negative_controls(native_dut):
    ports = discover_dut_ports(native_dut)
    assert len(ports) == len(PORT_SPECS) == 563
    validate_ports(native_dut)

    class EmptyDut:
        pass

    with pytest.raises(BundleContractError):
        validate_ports(EmptyDut())

    with pytest.raises(BundleContractError):
        bundle_module._field("clock", 1, "in", "duplicate")

    class WrongDirection:
        def __init__(self, inner, out):
            self.inner = inner
            self.out = out

        def IsOutIO(self):
            return self.out

        def IsInIO(self):
            return not self.out

        def W(self):
            return self.inner.W()

        def BindNativeData(self, *args, **kwargs):
            return None

    proxy = type("ProxyDut", (), {})()
    proxy.__dict__.update(ports)
    proxy.__dict__["clock"] = WrongDirection(ports["clock"], True)
    with pytest.raises(BundleContractError) as excinfo:
        validate_ports(proxy)
    assert "clock: direction" in str(excinfo.value)

    class WrongWidth:
        def __init__(self, inner):
            self.inner = inner

        def IsOutIO(self):
            return self.inner.IsOutIO()

        def IsInIO(self):
            return self.inner.IsInIO()

        def W(self):
            return 2

        def BindNativeData(self, *args, **kwargs):
            return None

    proxy2 = type("ProxyDut2", (), {})()
    proxy2.__dict__.update(ports)
    proxy2.__dict__["clock"] = WrongWidth(ports["clock"])
    with pytest.raises(BundleContractError) as excinfo:
        validate_ports(proxy2)
    assert "clock: width" in str(excinfo.value)
