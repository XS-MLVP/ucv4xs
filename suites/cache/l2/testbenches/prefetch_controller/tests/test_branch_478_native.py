"""Structural companion to deferred SC-RESET-BRANCH-478 in the leaf simulator."""

import pytest

from suites.cache.l2.testbenches.prefetch_controller.env.startup import observe_startup
from suites.cache.l2.testbenches.prefetch_controller.model import CHARACTERIZED_DEGREES
from suites.cache.l2.testbenches.prefetch_controller.transactions import DEGREE_NAMES


@pytest.mark.parametrize("first_reset", (0, 1), ids=("first-low", "first-high"))
def test_initial_reset_branch_observation(first_reset, prefetch_controller_native_dut, record_property):
    """Check first evaluation, three reset edges and two settled idle edges."""
    record_property("first_eval_reset", first_reset)
    first, settled = observe_startup(prefetch_controller_native_dut, first_reset)
    # Clock low, reset level, training low, four invalid lanes and zero payloads.
    quiet = (0,) * 9
    assert first == (0, (0, first_reset, *quiet))
    # P-RESET/P-DEGREE characterization starts only after explicit reset.
    degrees = tuple(getattr(CHARACTERIZED_DEGREES, name) for name in DEGREE_NAMES)
    # Picker Step ends at the high half-cycle (FST times 5 and 9).
    assert settled == ((6, (1, 1, *quiet), degrees), (10, (1, 0, *quiet), degrees))
