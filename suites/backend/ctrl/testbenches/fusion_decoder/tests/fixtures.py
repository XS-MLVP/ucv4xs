"""Root pytest fixtures for the FusionDecoder verification project."""

import pytest
from toffee import Execution, XCommClockBackend

import suites.backend.ctrl.testbenches.fusion_decoder.coverage as cov
from suites.backend.ctrl.testbenches.fusion_decoder.checker import FusionDecoderChecker
from suites.backend.ctrl.testbenches.fusion_decoder.env import (
    FusionDecoderBundle,
    FusionDecoderDriver,
    FusionDecoderEnv,
    FusionDecoderMonitor,
    create_native_dut,
)


@pytest.fixture
def fusion_decoder__toffee_register_dut(request):
    """Expose the project's single explicit native DUT registration entry."""

    seed = request.config.getoption("toffee_ut_seed")

    def register(dut):
        request.node.user_properties.append(("toffee_ut_seed", seed))
        return dut

    return register


@pytest.fixture
def fusion_decoder__dut(request, fusion_decoder__toffee_register_dut):
    """Create, register and release one native FusionDecoder instance per case.

    Component and Execution fixtures must depend on this fixture so that they
    release the Execution and its clock backend before the DUT is finished.
    """

    toffee_register_dut = fusion_decoder__toffee_register_dut
    seed = request.config.getoption("toffee_ut_seed")
    native_dut = create_native_dut(seed)
    toffee_register_dut(native_dut)
    try:
        yield native_dut
    finally:
        native_dut.Finish()


@pytest.fixture
async def fusion_decoder__env(fusion_decoder__dut):
    """Own one Execution, its clock backend, driver, monitor and checker.

    Release order is Execution/components, then the clock backend, then the
    native DUT owned by the ``dut`` fixture.
    """

    dut = fusion_decoder__dut
    backend = XCommClockBackend(dut.GetXClock())
    try:
        bundle = FusionDecoderBundle(dut)
        driver = FusionDecoderDriver(bundle)
        monitor = FusionDecoderMonitor(bundle)
        checker = FusionDecoderChecker()
        signal_groups = cov.build_signal_coverage(dut)
        transaction_groups = cov.build_transaction_coverage()
        aux_group = cov.build_aux_selfcheck()
        execution = Execution(
            backend,
            drivers=[driver],
            monitors=[monitor],
            coverage=list(signal_groups),
        )
        async with execution:
            async with FusionDecoderEnv(
                dut,
                execution,
                driver,
                monitor,
                checker,
                transaction_groups,
                aux_group,
            ) as env_instance:
                yield env_instance
    finally:
        backend.close()
