"""Observe the fixed prefixes through the same registered native fixture."""
import pytest


PREFIX_BITS = (
    ("bestIdx_bestSelect", 4, 1),
    ("bestIdx_bestSelect", 7, 1),
    ("worstIdx_worstSelect", 4, 2),
    ("worstIdx_worstSelect", 7, 2),
    ("worstIdx_worstSelect", 10, 2),
    ("worstIdx_worstSelect", 16, 2),
    ("victimIdx_victimSelect", 1, 2),
    ("victimIdx_victimSelect", 4, 2),
    ("victimIdx_victimSelect", 7, 2),
)
# operator_inputs/pbop-native-reference-20261211/review.md, prefix proof.
# The four input pairs (0,1), (2,3), (4,5), (6,7) fix bit 1 or 2
# independent of their winner. REG_16 selects between the last two pairs
# one edge later, so its bit 2 is fixed only after the second rise.
SETTLED = (1, 0, 0, 1, 1, 1, 0, 0, 1)


@pytest.mark.parametrize('p_best_offset_prefetch_native_dut', [0, 1, 2], indirect=True)
def test_index_startup(p_best_offset_prefetch_native_dut, request):
    dut = p_best_offset_prefetch_native_dut
    mode = request.node.callspec.params['p_best_offset_prefetch_native_dut']
    prefix = "PBestOffsetPrefetchDut_top.PBestOffsetPrefetch.student"
    pins = [(dut.GetInternalSignal(f"{prefix}.{unit}.REG_{reg}"), bit)
            for unit, reg, bit in PREFIX_BITS]
    assert all(pin is not None for pin, _ in pins), "missing native index register"

    def bits():
        return tuple((int(pin.value) >> bit) & 1 for pin, bit in pins)

    ports = dut.GetXPort()
    for name in ports.GetKeys():
        pin = ports.Get(name)
        if pin.IsInIO():
            pin.ImmSet(0)
    dut.InitClock("clock")
    dut.reset.ImmSet(1)
    if mode in (0, 1):
        assert bits() == (mode,) * 9
    for edge in (1, 2, 3):
        dut.Step(1)
        assert dut.GetXClock().GetHalfTick() == 2 * edge and dut.reset.value == 1
        observed = bits()
        if edge == 1:
            assert observed[:5] + observed[6:] == SETTLED[:5] + SETTLED[6:]
            if mode in (0, 1):
                assert observed[5] == mode
        else:
            assert observed == SETTLED
    dut.reset.ImmSet(0)
    dut.RefreshComb()
    assert bits() == SETTLED
    dut.Step(1)
    assert dut.GetXClock().GetHalfTick() == 8 and dut.reset.value == 0
    assert bits() == SETTLED
