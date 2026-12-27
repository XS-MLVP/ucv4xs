"""L2Top BEU MMIO and the bounded five-report ICache history."""

from ucv.runtime import historical_path

import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_beu_held, check_beu_interrupts, check_beu_response
from ..env.beu import HISTORY_SHA, icache_report_history
from ..env.reri import ReriPort
from suites.cache.l2.testbenches.l2top.transactions import (
    BEU_ACCRUED, BEU_CAUSE, BEU_ENABLE, BEU_GLOBAL_MASK, BEU_LOCAL_MASK, BEU_VALUE, BeuMmio,
)


HISTORY = (
    historical_path("l2", "l2top") / "operator_inputs" /
    "beu-084-icache-20261215" / "icache-ecc-retry.fst"
)


@pytest.fixture(scope="module")
def icache_reports():
    return icache_report_history(HISTORY)


@pytest.mark.parametrize(("global_mask", "local_mask", "phase", "backpressure"), [
    pytest.param(0, 0, None, False, id="both-masked"),
    pytest.param(0, 1, None, False, id="local-only"),
    pytest.param(1, 0, None, False, id="global-only"),
    pytest.param(1, 1, None, False, id="both-enabled"),
    pytest.param(1, 1, -1, False, id="clear-before-ready"),
    pytest.param(1, 1, 0, False, id="clear-same-ready"),
    pytest.param(1, 1, 1, False, id="clear-after-ready"),
    pytest.param(1, 1, -1, True, id="clear-before-stalled"),
    pytest.param(1, 1, 0, True, id="clear-same-stalled"),
    pytest.param(1, 1, 1, True, id="clear-after-stalled"),
])
def test_beu_mmio(l2top_registered_l2top, record_property, icache_reports, global_mask, local_mask, phase, backpressure):
    """The same address aperture now routes to RERI record zero."""
    port = ReriPort(l2top_registered_l2top)
    reports = sorted(icache_reports.items())
    record_property("producer_fst_sha256", HISTORY_SHA)
    record_property("legacy_mask_pair", (global_mask, local_mask))
    # Drive the captured address sequence as a controlled source-0 stimulus.
    # The old BEU mask programming model is not part of this endpoint.
    control = 1 | (global_mask << 2) | (local_mask << 4)
    port.transfer(0x40, control, mask=1, stalls=2 if backpressure else 0)
    assert port.transfer(0x40) & 0xFF == control
    for index, (_, address) in enumerate(reports):
        if phase is not None and index == 4:
            port.wait(phase + 1)
        port.report(0, 1, address)
    assert port.transfer(0x48, stalls=int(backpressure)) & 3 == 3
    assert port.transfer(0x50) == reports[0][1]
    assert port.irq == global_mask
    assert port.transfer(0x88) & 1 == 0


@pytest.mark.parametrize("phase", [
    pytest.param(-1, id="enable-before-last-report"),
    pytest.param(0, id="enable-with-last-report"),
])
def test_beu_enable_capture(l2top_registered_l2top, record_property, icache_reports, phase):
    """Compare disabled capture against the first enabled event."""
    port = ReriPort(l2top_registered_l2top)
    record_property("producer_fst_sha256", HISTORY_SHA)
    port.transfer(0x40, 0, mask=1)
    first, *_, last = icache_reports.values()
    port.report(0, 1, first)
    assert not port.transfer(0x48) & 1
    port.transfer(0x40, 1, mask=1)
    port.wait(phase + 1)
    port.report(0, 1, last)
    assert port.transfer(0x48) & 1
    assert port.transfer(0x50) == last


@pytest.mark.selftest
def test_beu_checker_rejects_bad_observations():
    transfer = BeuMmio(BEU_ACCRUED)
    correct = dict(opcode=1, size=3, source=0, param=0, sink=0, denied=0, corrupt=0, data=0)
    check_beu_response(correct, transfer, 0)
    check_beu_held(correct, correct)
    check_beu_interrupts((1, 0), (1, 0))
    with pytest.raises(AssertionError, match="BEU D identity"):
        check_beu_response(dict(correct, source=1), transfer, 0)
    with pytest.raises(AssertionError, match="BEU read image"):
        check_beu_response(dict(correct, data=1), transfer, 0)
    with pytest.raises(AssertionError, match="BEU held D"):
        check_beu_held(correct, dict(correct, data=1))
    with pytest.raises(AssertionError, match="BEU IRQ"):
        check_beu_interrupts((0, 1), (1, 0))


@pytest.mark.parametrize("mode", ["allow", "disable", "lock", "quiet"])
def test_beu_software_capture_and_accumulation(
    l2top_registered_l2top, record_property, icache_reports, mode,
):
    """Exercise masked address storage and event capture in the RERI aperture."""
    port = ReriPort(l2top_registered_l2top)
    record_property("producer_fst_sha256", HISTORY_SHA)
    marker = 0x12345678
    port.transfer(0x50, marker, mask=0x0F)
    assert port.transfer(0x50) == marker
    port.transfer(0x40, int(mode != "disable"), mask=1)
    if mode == "lock":
        port.report(0, 1, 0xABCD)
    if mode != "quiet":
        port.report(0, 1, next(iter(icache_reports.values())))
    expected = {"quiet": marker, "disable": marker, "allow": 0xD000, "lock": 0xABCD}
    assert port.transfer(0x50) == expected[mode]
    assert port.transfer(0x48) & 1 == int(mode in ("allow", "lock"))
