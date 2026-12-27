import os
"""Register the model and native test fixtures for the arbiter leaf."""

from contextlib import asynccontextmanager

import pytest

from suites.cache.l2.testbenches.arbiter.model import ArbiterModel


@pytest.fixture(scope="function")
def arbiter_reference_model(request):
    """Give each case its own model. The caller must check finish explicitly."""
    return ArbiterModel(sample_budget=getattr(request, "param", 8))


@pytest.fixture
def arbiter_native_dut(pytestconfig, request, toffee_register_dut):
    """Register a fresh native DUT and release it at fixture teardown."""
    from suites.cache.l2.testbenches.arbiter.env import open_native_dut

    requested_seed = int(os.environ.get("UCV_SEED", "1"))
    seed = 1 if requested_seed is None else requested_seed
    if type(seed) is not int or not 1 <= seed <= 2_147_483_647:
        raise ValueError(f"Native seed must be an integer in 1..2147483647, got {seed!r}")

    with open_native_dut(seed) as dut:
        toffee_register_dut(dut)
        # CaseEvidence reads this pytest property as the declared native seed.
        request.node.user_properties.append(("toffee_ut_seed", seed))
        # The leaf has no clock or reset. The transaction environment will
        # initialize inputs and settle the combinational outputs.
        yield dut


@pytest.fixture
def arbiter_env(arbiter_native_dut, request):
    """Open one environment in the scenario's task via `async with arbiter_env(...)`."""
    from suites.cache.l2.testbenches.arbiter.env import open_environment

    capture = request.node.get_closest_marker("selftest") is None
    fixture_active = True
    opened = False

    @asynccontextmanager
    async def open_for_case(*, sample_budget):
        nonlocal opened
        if not fixture_active:
            raise RuntimeError("arbiter environment requires an active case fixture")
        if opened:
            raise RuntimeError("arbiter environment may only be opened once per case")
        opened = True
        # Run entry and unwind in the scenario's task. Execution and the
        # backend exit here before pytest tears down the arbiter_native_dut dependency.
        async with open_environment(arbiter_native_dut, sample_budget=sample_budget, capture=capture) as environment:
            yield environment

    try:
        yield open_for_case
    finally:
        fixture_active = False
