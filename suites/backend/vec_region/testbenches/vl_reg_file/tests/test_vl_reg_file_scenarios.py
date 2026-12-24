"""Per-scenario entry points for the VlRegFile static interface scenarios.

Stage scope
-----------
This module supplies the still-missing *active* scenario entries that are static:
the interface shape (``S-IF-PORTS``) and the no-handshake / single-clock-domain
contract (``S-NO-HANDSHAKE``). The eleven dynamic behavioral scenarios are already
implemented once, on real transactions, in ``tests/test_api.py``; they are
deliberately not duplicated here so every active scenario has exactly one
registered entry (no duplicate, no orphan).

The assertions below are real static checks of the frozen ``VlRegFile`` native
DUT, not immediate-failure placeholders:

- the independent expected port table is transcribed from the confirmed design
  source (``VlRegFile_RTL/VlRegFile.md#附录-A``) and the accepted shape constants;
- constructing ``Env`` binds all declared ports to the live native pins and
  rejects a missing field or a wrong direction/width;
- the declared table is cross-checked against the independent expectation.

Static shape checks prove only the exported interface, not dynamic behavior, and
are not claimed as functional DUT evidence.

Scenarios not turned into dynamic tests:
- ``S-INPUT-HOLD`` is out-of-domain (environment/integration obligation).
- ``S-UNINIT`` is deferred/open (no independent expected value).
"""

import pytest

from suites.backend.vec_region.testbenches.vl_reg_file.env import (
    ADDR_WIDTH,
    DATA_WIDTH,
    READ_PORT_COUNT,
    REG_COUNT,
    Env,
    PORT_SPECS,
)

# Independent expected interface from VlRegFile_RTL/VlRegFile.md#附录-A.
# This is the oracle for the static check; it is never derived from the DUT.
EXPECTED_PORTS = {"clock": ("in", 1), "reset": ("in", 1)}
for _port in range(READ_PORT_COUNT):
    EXPECTED_PORTS["io_readPorts_{}_addr".format(_port)] = ("in", ADDR_WIDTH)
    EXPECTED_PORTS["io_readPorts_{}_data".format(_port)] = ("out", DATA_WIDTH)
EXPECTED_PORTS.update(
    {
        "io_writePorts_0_wen": ("in", 1),
        "io_writePorts_0_addr": ("in", ADDR_WIDTH),
        "io_writePorts_0_data": ("in", DATA_WIDTH),
        "io_debug_rports_0_addr": ("in", ADDR_WIDTH),
        "io_debug_rports_0_data": ("out", DATA_WIDTH),
    }
)

# Tokens whose presence would mean a handshake/cancel/second-clock obligation the
# spec explicitly says this DUT does not implement.
_HANDSHAKE_TOKENS = (
    "valid",
    "ready",
    "ack",
    "req",
    "error",
    "err",
    "interrupt",
    "irq",
    "flush",
    "cancel",
    "replay",
    "retry",
    "stall",
    "backpressure",
)
_CLOCK_TOKENS = ("clock", "clk")


def _declared_ports():
    """Declared (direction, width) table used by the environment Bundle."""
    return {spec.name: (spec.direction, spec.width) for spec in PORT_SPECS}


@pytest.mark.scenario("S-IF-PORTS")
def test_scenario_if_ports_static_shape(vl_reg_file__native_dut):
    """S-IF-PORTS: 15-port direction/width and 32x8 storage shape.

    Stimulus: static, no clock edges driven. ``Env(native_dut)`` binds every
    declared port to the live native pins and rejects a missing field or a
    mismatched direction/width.
    Expected: the declared table equals the independent appendix-A expectation;
    the 8-bit entries are exported through 8-bit read/debug outputs (no
    truncation), and the storage shape is 32 entries x 8 bits with 5-bit
    addresses.
    Completion: every declared port is reconciled against the independent table
    and the live native DUT; a static pass does not imply dynamic behavior.
    """
    # Binding validates presence, direction and width of all 15 real pins.
    native_dut = vl_reg_file__native_dut
    Env(native_dut)

    declared = _declared_ports()
    assert len(declared) == 15
    assert declared == EXPECTED_PORTS

    assert REG_COUNT == 32
    assert DATA_WIDTH == 8
    assert ADDR_WIDTH == 5
    for _port in range(READ_PORT_COUNT):
        assert declared["io_readPorts_{}_data".format(_port)] == (
            "out",
            DATA_WIDTH,
        )
    assert declared["io_debug_rports_0_data"] == ("out", DATA_WIDTH)
    assert declared["io_writePorts_0_data"] == ("in", DATA_WIDTH)


@pytest.mark.scenario("S-NO-HANDSHAKE")
def test_scenario_no_handshake_static_port_and_clock_domain(vl_reg_file__native_dut):
    """S-NO-HANDSHAKE: no ready/valid, error, second clock or cancel path.

    Stimulus: static; the exported port list is inspected through the same
    validated Bundle binding, with no dynamic sampling.
    Expected: the 15 declared ports expose no handshake/error/CDC/cancel tokens
    and exactly one clock input, so these capabilities are absent and are not
    outstanding verification obligations.
    Completion: the exported interface and clock-domain count are reconciled
    against the independent expectation; this scenario produces no dynamic
    sample.
    """
    native_dut = vl_reg_file__native_dut
    Env(native_dut)
    declared = _declared_ports()
    assert declared == EXPECTED_PORTS

    for name, (direction, width) in declared.items():
        hit = [token for token in _HANDSHAKE_TOKENS if token in name.lower()]
        assert not hit, "unexpected handshake-like port {} ({})".format(name, hit)
        assert direction in ("in", "out")
        assert width > 0

    clocks = [
        name
        for name in declared
        if any(token in name.lower() for token in _CLOCK_TOKENS)
    ]
    assert clocks == ["clock"]
    assert declared["clock"] == ("in", 1)
