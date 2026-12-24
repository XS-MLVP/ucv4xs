"""Data-pattern class coverage for the 50-bit payload (RD-DATA-PATTERNS).

Every expected value is a literal written by this test; the DUT output is
compared full-width through the environment's independent model.  The four
documented special classes (zero, all ones, 0xA5A5 alternating, bit-49 only)
plus one arbitrary "other" pattern are exercised on distinct addresses.
"""

import pytest

from suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.env import DATA_LIMIT, READ_PORT_COUNT


DATA_MASK = DATA_LIMIT - 1


def _patterns():
    return {
        0x01: 0,                              # zero
        0x02: DATA_MASK,                      # all_ones
        0x03: 0xA5A5A5A5A5A5 & DATA_MASK,     # alt_a5a5
        0x04: 1 << 49,                        # bit49_only
        0x05: 0x2AAAAAAAAAAAA & DATA_MASK,    # other
    }


@pytest.mark.scenario("RD-DATA-PATTERNS")
def test_data_pattern_classes_roundtrip(sync_data_module_template_backend_pc_64_entry__env):
    """Write and read back each documented 50-bit payload class."""

    env = sync_data_module_template_backend_pc_64_entry__env
    env.reset()
    patterns = _patterns()
    assert len(set(patterns.values())) == len(patterns)
    for address, value in patterns.items():
        env.write_transaction(address, value)
    for address, value in patterns.items():
        tx = env.read_transaction(address % READ_PORT_COUNT, address)
        assert tx.response.compared is True
        assert tx.response.bypass is False
        assert tx.response.expected == value
        assert tx.data == value
    summary = env.finish()
    assert summary["mismatches"] == 0
