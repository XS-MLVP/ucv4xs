"""Register fixtures for the native RequestArb testbench and reference model."""

from __future__ import annotations

import os

import sys
from collections.abc import Iterator

import pytest



@pytest.fixture
def request_arb_model() -> Iterator[RequestArbModel]:
    """Provide one model per case; the scenario checks its own completion."""
    from suites.cache.l2.testbenches.request_arb.model import RequestArbModel
    model = RequestArbModel()
    try:
        yield model
    finally:
        model.reset()


@pytest.fixture
def request_arb_toffee_seed(pytestconfig) -> int:
    """Obtain the native seed requested by the runner."""
    return int(pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))


@pytest.fixture
def request_arb_native_dut(request_arb_toffee_seed: int, toffee_register_dut, record_property) -> Iterator[DUTRequestArbDut]:
    """Own one seeded native simulator for the duration of a test."""
    # Include argv[0] so Verilator reads the seed as a simulator argument.
    from suites.cache.l2.dut.request_arb import DUTRequestArbDut
    from suites.cache.l2.testbenches.request_arb.env import create_environment, reset_to_idle
    dut = DUTRequestArbDut(["request_arb", f"+verilator+seed+{request_arb_toffee_seed}"])
    try:
        toffee_register_dut(dut)
        record_property("toffee_ut_seed", request_arb_toffee_seed)
        dut.clock.ImmSet(0)
        dut.InitClock("clock")
        reset_to_idle(dut)
        yield dut
    finally:
        active_error = sys.exception()
        try:
            dut.Finish()
        except Exception as finish_error:
            if active_error is None:
                raise
            active_error.add_note(f"RequestArb Finish also failed: {finish_error!r}")


@pytest.fixture
async def request_arb_env(request_arb_native_dut, request):
    """Run the transaction monitor and agent on one native Execution."""
    from suites.cache.l2.testbenches.request_arb.env import create_environment, reset_to_idle
    capture = request.node.get_closest_marker("selftest") is None
    agent = create_environment(request_arb_native_dut, capture=capture)
    async with agent:
        yield agent
