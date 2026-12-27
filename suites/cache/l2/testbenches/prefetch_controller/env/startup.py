"""First-evaluation control for the native simulator, before normal agent clocks.

Only public inputs are initialized. The registered fixture owns seed, native
collection, waveform and Finish. Never run a second clock driver on this DUT.
"""

from suites.cache.l2.testbenches.prefetch_controller.transactions import DEGREE_NAMES

from .bundle import FIELDS, INPUT_FIELDS, PrefetchBundle
from .monitor import INPUT_SAMPLE_FIELDS


def observe_startup(dut, first_reset):
    """Capture tick, input tuple and (after reset) all six named degrees."""
    if first_reset not in (0, 1):
        raise ValueError("first reset level must be binary")
    bundle = PrefetchBundle(dut)
    owner = object()
    bundle.claim(owner, *INPUT_FIELDS)
    # Establish clock low before InitClock, exactly as in the fixture probe.
    dut.GetXPort().Get(FIELDS["clock"].pin).ImmSet(0)
    bundle.write(owner, **{field: first_reset if field == "reset" else 0
                           for field in INPUT_FIELDS})
    bundle.attach_clock(owner)
    dut.RefreshComb()
    clock = dut.GetXClock()
    first = (clock.GetHalfTick(), bundle.read(*INPUT_SAMPLE_FIELDS))
    samples = []
    for level, cycles in ((1, 3), (0, 2)):
        bundle.write(owner, reset=level)
        dut.RefreshComb()
        dut.Step(cycles)
        samples.append((clock.GetHalfTick(), bundle.read(*INPUT_SAMPLE_FIELDS),
                        bundle.read(*DEGREE_NAMES)))
    return first, tuple(samples)
