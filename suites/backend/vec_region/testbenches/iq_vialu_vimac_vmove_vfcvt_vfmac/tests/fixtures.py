"""Root pytest fixtures for the IssueQueueVialuVimacVmoveVfcvtVfmac unit test.

This is the single fixture registration point for the project (see
``workspace.json`` -> ``fixtures``).  Every test case gets its own freshly
constructed native DUT, registers it with Toffee before the simulation is
advanced, and releases it through ``Finish`` on both the normal and the error
path.  Clock ownership and pin-level reset belong to the transaction
environment built on top of this fixture; constructing a new DUT per case
guarantees an isolated reset state.

``toffee_register_dut`` is the Toffee pytest plugin fixture that records the
native DUT for managed native coverage; it is requested as a fixture and called
with the real device.  The run seed is supplied through ``--toffee-ut-seed`` by
the ToffeeUT runner and forwarded to the native constructor as a Verilator
command-line seed (the Picker wrapper passes argv to ``VerilatedContext``).
The seed is also declared on the case through the ``toffee_ut_seed`` user
property so the run receipt can be cross-checked; that declaration alone is not
treated as proof that randomized RTL state changed.
"""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVialuVimacVmoveVfcvtVfmac = _ucv_load_dut_class('iq_vialu_vimac_vmove_vfcvt_vfmac')
from suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.env import IssueQueueEnvironment


DUT_CLASS = DUTIssueQueueVialuVimacVmoveVfcvtVfmac
PROGRAM_NAME = "ut_dut"


def _requested_seed(request):
    """Return the seed requested for the current managed run."""

    seed = request.config.getoption("toffee_ut_seed", default=None)
    return seed if isinstance(seed, int) else None


def _construct_native(seed):
    """Build the real DUT, forwarding a requested seed as a native argument."""

    if seed is None:
        return DUT_CLASS()
    argv = [PROGRAM_NAME, f"+verilator+seed+{seed}"]
    return DUT_CLASS(argv)


@pytest.fixture
def iq_vialu_vimac_vmove_vfcvt_vfmac__native_dut(request, toffee_register_dut):
    """Create, register and release one real native DUT for each test case."""

    seed = _requested_seed(request)
    native = _construct_native(seed)
    if seed is not None:
        request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(native)
    try:
        yield native
    finally:
        native.Finish()


@pytest.fixture
def iq_vialu_vimac_vmove_vfcvt_vfmac__dut(iq_vialu_vimac_vmove_vfcvt_vfmac__native_dut):
    """Alias exposing the same registered native DUT to transaction tests."""

    native_dut = iq_vialu_vimac_vmove_vfcvt_vfmac__native_dut
    return native_dut


@pytest.fixture
async def iq_vialu_vimac_vmove_vfcvt_vfmac__env(iq_vialu_vimac_vmove_vfcvt_vfmac__native_dut):
    """Provide the owned real environment for one isolated native DUT case."""

    native_dut = iq_vialu_vimac_vmove_vfcvt_vfmac__native_dut
    async with IssueQueueEnvironment(native_dut) as environment:
        yield environment
