"""Register LLC Slice fixtures using the repository native package."""
import os

import pytest


@pytest.fixture
def slice_oracle():
    """Provide one independent SliceOracle instance for this test only.

    The model is pure and never reads a DUT snapshot.  A new instance isolates
    each case; teardown marks that instance closed even when the test raises.
    """
    from ..env import SliceOracle
    model = SliceOracle()
    try:
        yield model
    finally:
        model.close()


@pytest.fixture
def slice_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's DUT before the environment resets it."""
    from suites.cache.llc.dut.slice import DUTSlice_4Dut as dut_type
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = dut_type(*toffee_ut_sim_args(dut_type, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        # Establish idle inputs before async reset. Uninitialised ready/valid
        # levels can otherwise create a transaction before the first drive.
        ports = dut.GetXPort()
        keys = ports.GetKeys()
        for index in range(len(keys)):
            pin = ports[keys[index]]
            if pin.IsInIO():
                pin.ImmSet(0)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def slice_env(slice_native_dut, ut_check, slice_oracle):
    """Provide the public transaction interface for one real case.

    The native DUT is owned by ``native_dut``; this fixture binds the real
    ports once and wires drivers, monitors, the independent oracle, the
    ``ut_check`` matrix comparator and the functional coverage sampler into a
    single Execution when the case enters the environment.
    """
    from ..env import SliceEnv
    from ..coverage import SliceCoverage
    coverage = SliceCoverage(instance="slice")
    return SliceEnv(slice_native_dut, ut_check, coverage, oracle=slice_oracle)
