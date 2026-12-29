"""Combinational SinkA boundary for the current slice."""

from suites.cache.l2.testbenches.shared.env import SinkAKeyword


def test_keyword_qualifies_only_valid_a(slice3_native_dut):
    """Check propagation with both hint values, including an idle high hint."""
    boundary = SinkAKeyword(slice3_native_dut, "Slice_3Dut_top.Slice_3")
    for valid, keyword, expected in ((0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 1), (0, 1, 0)):
        assert boundary.sample(valid, keyword) == expected, (valid, keyword)
