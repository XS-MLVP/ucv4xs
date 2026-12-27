"""Register the single suite fixtures that own the real refill_unit DUT."""
from __future__ import annotations

import os

from typing import Any

import pytest
from toffee import Scoreboard



_TEST_PHASES: dict[str, str] = {}


def pytest_runtest_setup(item: pytest.Item) -> None:
    """Track the active pytest phase for the call-only matrix checker."""
    _TEST_PHASES[item.nodeid] = "setup"


def pytest_runtest_call(item: pytest.Item) -> None:
    """Mark the beginning of the pytest call phase for this node."""
    _TEST_PHASES[item.nodeid] = "call"


def pytest_runtest_teardown(
    item: pytest.Item, nextitem: pytest.Item | None
) -> None:
    """Mark teardown so matrix checks cannot run while fixtures are releasing."""
    _TEST_PHASES[item.nodeid] = "teardown"


@pytest.fixture
def refill_unit_toffee_ut_sim_args():
    """Adapt the removed ToffeeUT helper without changing native arguments.

    The generated wrapper forwards these positional strings directly to the
    native ``DutUnifiedBase`` constructor.  Keep every caller-supplied argument
    in order, including ``+verilator+seed+<seed>``, so the requested seed is
    actually delivered to Verilator.
    """

    def build(dut_cls: type, *args: str) -> tuple[str, ...]:
        simulator = getattr(dut_cls, "SIMULATOR", None)
        if simulator != "verilator":
            raise RuntimeError(
                f"unexpected simulator {simulator!r} for {dut_cls!r}; "
                "the registered refill_unit package is Verilator-only"
            )
        if not all(isinstance(arg, str) and arg for arg in args):
            raise ValueError("native simulator arguments must be non-empty strings")
        return tuple(args)

    return build


@pytest.fixture
def refill_unit_ut_check(request):
    """Return a strict, call-phase matrix-cell comparator.

    Each comparison goes through Toffee's real ``Scoreboard`` so the first
    mismatch raises immediately and is never converted into a pass.  The
    matrix identity and outcome are attached to the pytest node so a failing
    cell remains visible in the run evidence as well as in the exception.
    """
    node = request.node
    nodeid = node.nodeid

    def check(matrix_id: str, *, expected: Any, actual: Any) -> None:
        if _TEST_PHASES.get(nodeid) != "call":
            raise RuntimeError(
                f"ut_check({matrix_id!r}) may only run during pytest call phase"
            )
        if not isinstance(matrix_id, str) or not matrix_id.strip():
            raise ValueError("ut_check matrix_id must be a non-empty string")

        record = {
            "matrix_id": matrix_id,
            "nodeid": nodeid,
            "status": "running",
        }
        node.user_properties.append(('ut_check', record))
        try:
            Scoreboard(matrix_id).check(expected=expected, actual=actual)
        except BaseException:
            record["status"] = "FAIL"
            raise
        else:
            record["status"] = "PASS"

    return check


@pytest.fixture
def refill_unit_native_dut(request, toffee_register_dut, refill_unit_toffee_ut_sim_args):
    """Create, register and release one real DUT per test case."""
    from suites.cache.llc.dut.refill_unit import DUTRefillUnitDut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = DUTRefillUnitDut(*refill_unit_toffee_ut_sim_args(DUTRefillUnitDut, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def refill_unit_env(request, refill_unit_native_dut, refill_unit_ut_check):
    """Provide the public transaction interface for one real case.

    The environment owns the single ``Execution`` and ``XCommClockBackend``
    for the test.  ``close`` releases components/Execution and then the
    backend before ``native_dut`` calls ``Finish()``.  Selftest/envcheck
    nodes disable formal functional sampling so they cannot contribute DUT
    coverage credit.
    """
    from suites.cache.llc.testbenches.refill_unit.env import RefillEnv
    markers = {marker.name for marker in request.node.iter_markers()}
    enable_functional_coverage = not bool(
        markers & {"selftest", "envcheck", "modelcheck", "mockcheck"}
    )
    environment = RefillEnv(
        refill_unit_native_dut,
        ut_check=refill_unit_ut_check,
        enable_functional_coverage=enable_functional_coverage,
    )
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()


@pytest.fixture
def refill_unit_reference_model():
    """Provide one fresh independent reference model for one test case.

    Each case receives its own ``RefillUnitReferenceModel`` so buffer and
    arbiter state never leaks between cases; teardown applies the same
    asynchronous reset so the instance is clean when the case ends.
    """
    from suites.cache.llc.testbenches.refill_unit.model import RefillUnitReferenceModel
    model = RefillUnitReferenceModel()
    model.async_reset()
    try:
        yield model
    finally:
        model.async_reset()


@pytest.fixture
def refill_unit_reference_model_factory():
    """Build isolated reference models (canonical or wrong-rule variants).

    Model self-checks compare the canonical model against frozen variants in
    one test, so the factory hands out fresh instances with independent state
    and resets every instance it created during teardown.
    """
    from suites.cache.llc.testbenches.refill_unit.model import RefillUnitReferenceModel
    created = []

    def make(model_cls=RefillUnitReferenceModel):
        instance = model_cls()
        instance.async_reset()
        created.append(instance)
        return instance

    try:
        yield make
    finally:
        for instance in created:
            instance.async_reset()
        created.clear()
