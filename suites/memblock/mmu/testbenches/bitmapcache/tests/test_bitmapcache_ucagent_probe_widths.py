"""Self-check that live Picker port metadata matches the specification table."""

import json

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent import PORT_TABLE


def _flatten_metadata(tree, prefix=""):
    """Flatten Picker's nested port metadata into full port names."""
    ports = {}
    for name, node in tree.items():
        full = f"{prefix}_{name}" if prefix else name
        if node.get("_"):
            high = node["High"]
            low = node["Low"]
            width = 1 if high < 0 else high - low + 1
            direction = "in" if node["Pin"] == "input" else "out"
            ports[full] = (direction, width)
        children = {
            key: value for key, value in node.items() if isinstance(value, dict)
        }
        if children:
            ports.update(_flatten_metadata(children, full))
    return ports


@pytest.mark.selftest
def test_port_metadata_matches_spec_table(uca_bitmapcache_native_dut):
    """All 67 declared ports exist with matching direction and width."""
    native_dut = uca_bitmapcache_native_dut
    live = _flatten_metadata(json.loads(native_dut.xcfg.Metadata("ports")))
    expected = {
        port: (direction, width)
        for port, direction, width, _channel in PORT_TABLE
    }
    assert live == expected
