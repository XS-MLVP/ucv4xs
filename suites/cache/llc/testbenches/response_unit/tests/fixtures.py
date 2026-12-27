"""Single pytest root for the response_unit verification project."""

from __future__ import annotations

import os

import pytest
from toffee import Scoreboard



@pytest.fixture
def response_unit_toffee_ut_sim_args():
    """Preserve the legacy helper signature for the current Toffee runtime.

    The generated wrapper accepts positional simulator arguments verbatim.
    Keeping this fixture at the project root lets existing tests construct and
    exercise the native fixture through the same public boundary.
    """

    def build_args(_dut_class, *args):
        return tuple(args)

    return build_args


@pytest.fixture
def response_unit_native_dut(request, toffee_register_dut, response_unit_toffee_ut_sim_args):
    """Create, register and always release one real ResponseUnit DUT per test."""
    from suites.cache.llc.dut.response_unit import DUTResponseUnitDut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    # Keep the native default dumpfile out of the suite root.
    request.getfixturevalue("monkeypatch").chdir(request.getfixturevalue("tmp_path"))
    dut = DUTResponseUnitDut(*response_unit_toffee_ut_sim_args(DUTResponseUnitDut, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def response_unit_ut_check(request):
    """Strict per-matrix-cell comparison with the Toffee Scoreboard.

    A cell must be a non-empty string.  The first mismatch is recorded as a
    failure and immediately re-raised so later cleanup cannot hide it.  The
    per-test matrix is attached to the pytest node at teardown.
    """
    matrix = {}

    def check(cell, *, expected, actual):
        if not isinstance(cell, str) or not cell.strip():
            raise ValueError("ut_check cell must be a non-empty string")
        try:
            Scoreboard(cell).check(expected=expected, actual=actual)
        except Exception:
            matrix[cell] = "FAIL"
            raise
        if matrix.get(cell) != "FAIL":
            matrix[cell] = "PASS"

    yield check
    if matrix:
        request.node.user_properties.append(
            ("toffee_ut_check_matrix", tuple(sorted(matrix.items())))
        )


@pytest.fixture
async def response_unit_env(response_unit_native_dut, response_unit_ut_check):
    """Provide the bound transaction environment for one real case."""
    from suites.cache.llc.testbenches.response_unit.coverage import create_coverage
    from suites.cache.llc.testbenches.response_unit.env import ResponseUnitEnv, ResponseUnitModel
    environment = ResponseUnitEnv(
        response_unit_native_dut,
        ut_check=response_unit_ut_check,
        coverage=create_coverage(),
    )
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()


def reference_model_lifecycle():
    """Yield a clean model and reset it on normal or exceptional exit."""
    from suites.cache.llc.testbenches.response_unit.env import ResponseUnitEnv, ResponseUnitModel
    model = ResponseUnitModel()
    model.reset()
    try:
        yield model
    finally:
        model.reset()


@pytest.fixture(name='response_unit_reference_model')
def reference_model_fixture():
    """Provide one isolated independent model per test and reset on teardown."""
    from suites.cache.llc.testbenches.response_unit.env import ResponseUnitEnv, ResponseUnitModel
    model = ResponseUnitModel()
    model.reset()
    try:
        yield model
    finally:
        model.reset()
