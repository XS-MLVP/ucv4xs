"""Environment-facility self-checks (not DUT functional credit).

These tests exercise the current interaction and comparison chain:

* the Bundle port contract rejects a missing field, a width mismatch and a
  duplicate physical port claim;
* the source driver rejects a second owner of the same input leaves;
* a legal single-source run passes the direct comparison and settles the
  reset/completion path;
* two single-error controls (corrupted observation and corrupted expected) are
  detected by the direct ``Scoreboard`` at the registered payload field, while
  the self-check itself still passes.

They are marked ``selftest`` and ``envcheck`` so their PASS is not counted as a
DUT functional scenario.
"""

import pytest

from toffee import Bundle, Field, ScoreboardMismatch

from suites.backend.fp_region.testbenches.flt_wb_data_path.env.bundle import (
    CONTROL_LAYOUT,
    ClaimConflictError,
    FltWbDataPathPorts,
    PortContractError,
    _duplicate_ports,
    _field,
)
from suites.backend.fp_region.testbenches.flt_wb_data_path.env.driver import FltWbSourceDriver


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_contract_rejects_missing_and_duplicate(flt_wb_data_path__dut):
    dut = flt_wb_data_path__dut
    with pytest.raises(PortContractError):
        _field(dut, "definitely_missing_port", 1, "in", "probe")
    with pytest.raises(ValueError):
        Bundle.bind(dut, {"bad": Field(dut.in_fromExus_1_1_0_data, 8)})
    duplicates = _duplicate_ports(CONTROL_LAYOUT, {"shadow": ("clock", 1, "in")})
    assert duplicates == ("clock",)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_source_claim_conflict_rejected(flt_wb_data_path__dut):
    dut = flt_wb_data_path__dut
    ports = FltWbDataPathPorts(dut)
    first = FltWbSourceDriver(ports, name="first")
    second = FltWbSourceDriver(ports, name="second")
    ports.claim_inputs(first)
    try:
        with pytest.raises(ClaimConflictError):
            ports.claim_inputs(second)
    finally:
        ports.release_inputs(first)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_path_passes(flt_wb_data_path__env):
    env = flt_wb_data_path__env
    env.record_port_contract()
    await env.reset()
    assert [env.registered(slot).wen for slot in range(7)] == [0] * 7

    env.drive_source("eu1_1", wen=1, pdest=0x21, data=0x1122334455667788)
    await env.step(2)
    wb = env.registered(1)
    assert (wb.wen, wb.pdest, wb.data) == (1, 0x21, 0x1122334455667788)
    assert env.bypass(1) == 0x1122334455667788

    env.clear_inputs()
    await env.step(2)
    held = env.registered(1)
    assert (held.wen, held.pdest, held.data) == (0, 0x21, 0x1122334455667788)

    env.drive_source("eu0_2", wen=1, pdest=0x05, data=0xDEADBEEF)
    await env.step(2)
    wb0 = env.registered(0)
    assert (wb0.wen, wb0.pdest, wb0.data) == (1, 0x05, 0xDEADBEEF)

    env.clear_inputs()
    await env.step(2)
    env.drive_source("eu2_0", wen=1, pdest=0x06, data=0xCAFEBABE)
    await env.step(2)
    wb6 = env.registered(6)
    assert (wb6.wen, wb6.pdest, wb6.data) == (1, 0x06, 0xCAFEBABE)

    await env.reset()
    assert [env.registered(slot).wen for slot in range(7)] == [0] * 7
    status = await env.finish()
    assert status.failed == 0
    assert status.checked > 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_wrong_observation_rejected(flt_wb_data_path__env):
    env = flt_wb_data_path__env
    await env.reset()
    original = env.ports.registered_fields

    def corrupted(slot):
        wen, pdest, data = original(slot)
        if slot == 1:
            pdest = (pdest ^ 0x5A) & 0xFF
        return wen, pdest, data

    env.ports.registered_fields = corrupted
    try:
        env.drive_source("eu1_1", wen=1, pdest=0x21, data=0x1122334455667788)
        with pytest.raises(ScoreboardMismatch) as caught:
            await env.step(2)
        assert "pdest" in str(caught.value)
    finally:
        env.ports.registered_fields = original


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_wrong_expected_rejected(flt_wb_data_path__env):
    env = flt_wb_data_path__env
    await env.reset()
    original = env._expected_registered

    def corrupted(slot, inputs):
        wen, pdest, data = original(slot, inputs)
        if slot == 1 and wen:
            data = (data ^ 0x1) & ((1 << 64) - 1)
        return wen, pdest, data

    env._expected_registered = corrupted
    try:
        env.drive_source("eu1_1", wen=1, pdest=0x21, data=0x1122334455667788)
        with pytest.raises(ScoreboardMismatch) as caught:
            await env.step(2)
        assert "data" in str(caught.value)
    finally:
        env._expected_registered = original
