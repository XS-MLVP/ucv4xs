"""Root pytest fixtures for the Bitmap ToffeeUT project."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.bitmap.env.ucagent import BitmapEnv


@pytest.fixture
def uca_bitmap_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real Bitmap DUT, releasing it on every exit path."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTBitmap = ucagent_native_class("bitmap", "BitmapDut")
    dut = DUTBitmap(*toffee_ut_sim_args(DUTBitmap, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_bitmap_env(uca_bitmap_native_dut, ut_check, request):
    """Provide the public Bitmap transaction environment for one real case."""
    native_dut = uca_bitmap_native_dut
    markers = {marker.name for marker in request.node.iter_markers()}
    environment = BitmapEnv(
        native_dut,
        ut_check=ut_check,
        functional_coverage="selftest" not in markers,
    )
    async with environment.session():
        yield environment
