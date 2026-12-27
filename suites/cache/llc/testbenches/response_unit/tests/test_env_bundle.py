"""Port binding, direction and width checks for the ResponseUnit environment.

These are environment self-checks (not DUT functional scenarios).  They verify
that the validated Bundle path reaches every real Picker port, that direction
and single-owner rules are enforced, and that specification widths are checked
independently from the functional binding path (guide_doc/ut_environment.md and
docs/spec/design/response_unit.md).
"""

from types import SimpleNamespace

import pytest
from toffee import Bundle, Field

from suites.cache.llc.testbenches.response_unit.env import (
    PortBinder,
    PortBindingError,
    width_check_bundles,
)
from suites.cache.llc.testbenches.response_unit.env.bundle import INPUT_SCHEMAS, OUTPUT_SCHEMAS, iter_leaves

INPUT_CHANNELS = list(INPUT_SCHEMAS)
OUTPUT_CHANNELS = list(OUTPUT_SCHEMAS)
TOTAL_LEAVES = sum(len(list(iter_leaves(s))) for s in INPUT_SCHEMAS.values()) + sum(
    len(list(iter_leaves(s))) for s in OUTPUT_SCHEMAS.values()
)


def _bind_all(dut):
    binder = PortBinder(dut)
    for channel in INPUT_CHANNELS:
        binder.bind_input(channel)
    for channel in OUTPUT_CHANNELS:
        binder.bind_output(channel)
    return binder


class _MissingDut:
    """No pins at all: binding must fail on the first unresolved field."""


class _DirectionSwapDut:
    """Proxy that swaps one named pin for a pin with the opposite direction."""

    def __init__(self, real, name, replacement):
        self._real = real
        self._name = name
        self._replacement = replacement

    @property
    def xcfg(self):
        return getattr(self._real, "xcfg", None)

    def __getattr__(self, name):
        if name == self._name:
            return getattr(self._real, self._replacement)
        return getattr(self._real, name)


class _WidthOverrideXcfg:
    def __init__(self, real, pin, width):
        self._real = real
        self._pin = pin
        self._width = width

    def GetSignalNames(self):
        return self._real.GetSignalNames()

    def At(self, name):
        cfg = self._real.At(name)
        if cfg is not None and name.endswith("." + self._pin):
            return SimpleNamespace(rtl_width=self._width)
        return cfg


class _WidthOverrideDut:
    def __init__(self, real, pin, width):
        self._real = real
        self.xcfg = _WidthOverrideXcfg(real.xcfg, pin, width)

    def __getattr__(self, name):
        return getattr(self._real, name)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_resolves_every_port_with_spec_width(response_unit_native_dut):
    """Every declared field resolves; direction, ownership and widths match spec."""
    binder = _bind_all(response_unit_native_dut)
    assert len(binder.width_review) == TOTAL_LEAVES
    assert binder.width_mismatches() == []
    assert {entry["width_source"] for entry in binder.width_review.values()} == {
        "xcfg.rtl_width"
    }
    for channel in INPUT_CHANNELS + OUTPUT_CHANNELS:
        assert binder.actual_widths(channel) == binder.spec_widths(channel), channel
    # one-bit and wide ports must both be resolved from the DUT metadata
    review = binder.width_review
    assert review["txrsp.valid"]["actual_width"] == 1
    assert review["txrsp.txnID"]["actual_width"] == 12
    assert review["txdat.data_0"]["actual_width"] == 256
    assert review["s4.task.set"]["actual_width"] == 13
    assert review["ready.txrsp"]["direction"] == "in"
    assert review["txrsp.valid"]["direction"] == "out"


@pytest.mark.selftest
@pytest.mark.envcheck
def test_spec_width_binding_accepts_full_width_ports(response_unit_native_dut):
    """The independent spec-width Bundle path accepts the delivered ports."""
    bundles = width_check_bundles(response_unit_native_dut)
    assert set(bundles) == set(INPUT_CHANNELS) | set(OUTPUT_CHANNELS)
    snap = bundles["txrsp"].sample()
    assert isinstance(snap["txnID"].as_int(), int)
    assert "data_0" in bundles["txdat"].sample()
    for index in range(16):
        assert bundles[f"respinfo_{index}"].sample()["valid"].as_int() in (0, 1)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_missing_port():
    """A schema field with no generated pin raises instead of defaulting to zero."""
    binder = PortBinder(_MissingDut())
    with pytest.raises(PortBindingError, match="missing"):
        binder.bind_input("ready")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_wrong_direction(response_unit_native_dut):
    """Claiming an output pin as an input (or vice versa) raises."""
    input_as_output = PortBinder(
        _DirectionSwapDut(response_unit_native_dut, "io_txrsp_ready", "io_txrsp_valid")
    )
    with pytest.raises(PortBindingError, match="not an input"):
        input_as_output.bind_input("ready")

    output_as_input = PortBinder(
        _DirectionSwapDut(response_unit_native_dut, "io_txrsp_valid", "io_txrsp_ready")
    )
    with pytest.raises(PortBindingError, match="not an output"):
        output_as_input.bind_output("txrsp")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_binding_rejects_duplicate_ownership(response_unit_native_dut):
    """One physical pin may be claimed by only one bundle field."""
    binder = PortBinder(response_unit_native_dut)
    binder.bind_input("ready")
    with pytest.raises(PortBindingError, match="drive conflict"):
        binder.bind_input("ready")


@pytest.mark.selftest
@pytest.mark.envcheck
def test_spec_width_binding_rejects_narrow_field(response_unit_native_dut):
    """Binding a spec-width Field to a narrower port fails loudly."""
    with pytest.raises(ValueError, match="width mismatch"):
        Bundle.bind(response_unit_native_dut, {"txnID": Field("io_txrsp_bits_txnID", width=11)})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_truncated_port_is_reported_not_fatal_and_restore_is_accepted(response_unit_native_dut):
    """A narrowed output is reported separately; the same path accepts full width.

    The functional binding never embeds the observed width, so a truncated
    port does not block environment initialisation and restoring the spec width
    is accepted by the identical binding path.
    """
    truncated_binder = PortBinder(
        _WidthOverrideDut(response_unit_native_dut, "io_txrsp_bits_txnID", 11)
    )
    truncated_binder.bind_output("txrsp")  # binding itself succeeds
    mismatches = truncated_binder.width_mismatches()
    assert [
        (m["pin"], m["spec_width"], m["actual_width"]) for m in mismatches
    ] == [("io_txrsp_bits_txnID", 12, 11)]

    restored_binder = PortBinder(
        _WidthOverrideDut(response_unit_native_dut, "io_txrsp_bits_txnID", 12)
    )
    restored_binder.bind_output("txrsp")
    assert restored_binder.width_mismatches() == []
    assert restored_binder.actual_widths("txrsp") == restored_binder.spec_widths(
        "txrsp"
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_binds_without_width_gaps(response_unit_env):
    """The fixture-level env carries the same binding and reports no width gap."""
    assert len(response_unit_env.width_report()) == TOTAL_LEAVES
    assert response_unit_env.width_gaps() == []
    snapshot = await response_unit_env.reset()
    assert snapshot.respinfo.valid_mask == 0
    assert snapshot.txrsp.valid == 0
    assert snapshot.txdat.valid == 0
    assert snapshot.urgentRead.valid == 0
    assert snapshot.widths["txrsp.txnID"] == 12
    assert snapshot.widths["respinfo_0.valid"] == 1
    assert response_unit_env.spec_widths()["txrsp.txnID"] == 12
