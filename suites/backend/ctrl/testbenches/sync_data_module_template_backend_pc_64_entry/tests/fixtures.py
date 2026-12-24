"""Project-root pytest fixtures for the SyncDataModuleTemplate_BackendPC_64entry UT.

This file is the single fixture registration point declared by
`workspace.json` (`"fixtures": "conftest.py"`).  Every test receives its own
fresh native DUT instance, which is registered with the Toffee coverage
collector (and therefore with the toffee_ut case evidence) before the test can
advance simulation, and which is always finished on the normal and error
paths.
"""

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUT = _ucv_load_dut_class('sync_data_module_template_backend_pc_64_entry')
from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xspcomm = _ucv_load_xspcomm('sync_data_module_template_backend_pc_64_entry')

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import DUTEnv, functional_coverage

# RunToffee passes the requested native seed as --toffee-ut-seed; plain
# `toffee run` starts from the documented template default of 1.
SEED_OPTION = "--toffee-ut-seed"
DEFAULT_SEED = 1


def requested_seed(config):
    """Return the seed requested for this run, falling back to the default."""
    try:
        value = config.getoption(SEED_OPTION)
    except (AttributeError, ValueError):
        value = None
    return DEFAULT_SEED if value is None else int(value)


@pytest.fixture
def sync_data_module_template_backend_pc_64_entry__native_dut(request, toffee_register_dut):
    """Create, register and finish one real native DUT per test.

    The compiled picker model exposes only argc/argv native constructor
    overloads (no integer seed parameter) and the RTL has no seed port, so the
    requested seed is applied to the xspcomm RNG used for stimulus
    randomization.  That is a real native seed for the SDK RNG, not a claim
    that RTL-internal randomization is seeded.
    """
    seed = requested_seed(request.config)
    xspcomm.XSeed(seed)
    dut = DUT()
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def sync_data_module_template_backend_pc_64_entry__env(sync_data_module_template_backend_pc_64_entry__native_dut, request):
    """Return the transaction environment bound to the real native DUT.

    This is the single environment registration point; the environment owns the
    driver (only clock advancer), the validated port Bundle, the same-edge
    monitor and the independent checker.  Functional coverage is sampled for
    real DUT tests; selftests keep infrastructure stimulus out of the official
    functional coverage JSON.  Teardown only drops the reference: it never
    resets the DUT or fabricates a response to clear an obligation.
    """

    native_dut = sync_data_module_template_backend_pc_64_entry__native_dut
    covered = request.node.get_closest_marker("selftest") is None
    environment = DUTEnv(
        native_dut, coverage=functional_coverage() if covered else None
    )
    try:
        yield environment
    finally:
        environment.release()
