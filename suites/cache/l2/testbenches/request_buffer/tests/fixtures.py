"""Pytest ownership of the native DUT and isolated RequestBuffer model."""

from __future__ import annotations

import os
from dataclasses import asdict
from types import MappingProxyType

import pytest
import pytest_asyncio



@pytest.fixture
def request_buffer_native_dut(toffee_register_dut, record_property):
    """Register one seeded native instance before its first simulation step."""
    from suites.cache.l2.dut.request_buffer import DUTRequestBufferDut
    from suites.cache.l2.testbenches.request_buffer.env import reset_native_dut
    seed = int(os.environ.get("TOFFEE_SEED", os.environ.get("UCV_SEED", "1")))
    dut = None
    try:
        dut = DUTRequestBufferDut([f"+verilator+seed+{seed}"])
        toffee_register_dut(dut)
        record_property("toffee_ut_seed", seed)
        reset_native_dut(dut)
        yield dut
    finally:
        if dut is not None:
            dut.Finish()


@pytest_asyncio.fixture
async def request_buffer_env(request_buffer_native_dut, request):
    from suites.cache.l2.testbenches.request_buffer.env import RequestBufferEnvironment

    capture = request.node.get_closest_marker("selftest") is None
    async with RequestBufferEnvironment(request_buffer_native_dut, capture=capture) as agent:
        yield agent


@pytest.fixture
def request_buffer_model_ledger() -> Ledger:
    """Own one fresh model and unbound scoreboard per Python self-test.

    Both hold only test-local Python state. Pytest releases the references
    after each case, including cases that leave an obligation outstanding.
    """
    from suites.cache.l2.testbenches.request_buffer.checker import Ledger
    return Ledger()


@pytest.fixture
def request_buffer_model(request_buffer_model_ledger) -> RequestBufferModel:
    """Expose the independent input-side model used by this case's ledger."""
    from suites.cache.l2.testbenches.request_buffer.model import RequestBufferModel
    return request_buffer_model_ledger.model


@pytest.fixture
def request_buffer_check_model_edge(request_buffer_model_ledger):
    """Feed the real checker a frozen synthetic snapshot for a control case.

    Tests describe transactions and injected observations without driving
    physical ports or starting an Execution.
    """
    from suites.cache.l2.testbenches.request_buffer.env.monitor import Frame
    def check(cycle, window, expected, *, ingress_ready=False, presented=None):
        payload = window.request or window.idle_payload
        set_index, tag, opcode, param = (0, 0, 0, 0)
        if payload is not None:
            set_index, tag, opcode, param = payload.set, payload.tag, payload.opcode, payload.param
        pins = {
            "io_in_ready": int(ingress_ready),
            "io_in_bits_set": set_index,
            "io_in_bits_tag": tag,
            "io_in_bits_opcode": opcode,
            "io_in_bits_param": param,
            "io_ASet": set_index,
            "io_ATag": tag,
            "io_out_valid": int(presented is not None),
            "io_aMergeTask_valid": 0,
            "io_aMergeTask_bits_idOH": 0,
        }
        if presented is not None:
            pins.update({"io_out_bits_" + key: value for key, value in asdict(presented).items()})
        frame = Frame(cycle, cycle, MappingProxyType(pins), MappingProxyType({}))
        return request_buffer_model_ledger.check(frame, window, expected)

    return check
