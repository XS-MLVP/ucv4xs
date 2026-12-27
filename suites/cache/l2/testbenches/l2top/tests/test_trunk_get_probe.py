"""L2Top public Get against a dirty DCache line, with two B acceptance schedules."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import hashlib
import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import TrunkGetLedger, check_trunk_access_data, check_trunk_probe
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.trunk_get import TrunkGetDriver


ADDRESS = 0x80200100
LIBRARY_SHA256 = "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"


@pytest.mark.parametrize('address,hold', [
    pytest.param(ADDRESS, 0, id="immediate"),
    pytest.param(ADDRESS, 8, id="wait-eight"),
    pytest.param(0xE1000180, 8, id="slice-two-high-address"),
])
def test_get_probes_trunk(l2top_registered_l2top, record_property, address, hold):
    library = SUITE_ROOT / "dut/l2top/libUTL2TopDut.so"
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(library, LIBRARY_SHA256)

    ledger = TrunkGetLedger(address, hold)
    driver = TrunkGetDriver(ledger)
    try:
        # Each case owns its reset and leaves a quiet observation window after D.
        replay_public_inputs(
            l2top_registered_l2top, driver.reset_inputs(l2top_registered_l2top), 1200,
            ledger.observe, drive=driver.prepare,
        )
        ledger.finish()
    finally:
        print("Get + Probe public transfers", ledger.events)
        record_property("trunk_get_events", json.dumps(ledger.events))


@pytest.mark.selftest
def test_trunk_get_checker_rejects_address_permission_and_stale_data():
    check_trunk_probe(ADDRESS, (1, ADDRESS, 0))
    check_trunk_access_data(0, (1, 0, 6, 0, 0, 0, 1))
    check_trunk_access_data(1, (1, 0, 6, 0, 0, 0, 0))
    with pytest.raises(AssertionError, match="B toB/address/alias"):
        check_trunk_probe(ADDRESS, (1, ADDRESS + 64, 0))
    with pytest.raises(AssertionError, match="B toB/address/alias"):
        check_trunk_probe(ADDRESS, (2, ADDRESS, 0))
    with pytest.raises(AssertionError, match="ICache AccessAckData"):
        check_trunk_access_data(0, (1, 0, 6, 0, 0, 0, 0))
