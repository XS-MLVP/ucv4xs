"""Exercise the Bundle against the registered native export."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.p_best_offset_prefetch.env.bundle import PORTS, PrefetchBundle


@pytest.mark.selftest
def test_native_bundle_contract(p_best_offset_prefetch_native_dut):
    ports = PrefetchBundle(p_best_offset_prefetch_native_dut)
    assert sum(1 for _ in ports.channels.leaves()) == 173
    assert len(ports.driven) == 154
    assert ports.channels.train.tag.W() == 32
    assert ports.channels.req.vaddr.W() == 44
    assert ports.channels.bank0.wmask.IsInIO()
    assert ports.channels.bank8.rdata.IsOutIO()


@pytest.mark.selftest
@pytest.mark.parametrize(("change", "message"), [
    ({"name": "absent_train_tag"}, "missing=.*absent_train_tag"),
    ({"width": 31}, "expected 31 bits"),
    ({"driven": False}, "expected DUT output"),
    ({"name": "io_train_bits_set"}, "duplicate pin"),
])
def test_bundle_rejects_invalid_mapping(p_best_offset_prefetch_native_dut, monkeypatch, change, message):
    monkeypatch.setitem(PORTS["train"], "tag", replace(PORTS["train"]["tag"], **change))
    with pytest.raises(ValueError, match=message):

        PrefetchBundle(p_best_offset_prefetch_native_dut)
