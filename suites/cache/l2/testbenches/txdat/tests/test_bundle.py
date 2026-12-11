"""Native contract checks for the TXDAT binding."""

import json
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.txdat.env.bundle import BY_NAME, CONTROL, DRIVEN, BindingError, TxdatBundle

pytestmark = pytest.mark.selftest


def test_export_and_claim(txdat_native_dut):
    source = Path(__file__).resolve().parents[3] / 'manifest/txdat-ucagent-v2.json'
    rows = json.loads(source.read_text())['port_contract']['ports']
    assert len(rows) == 138
    assert {r['name']: (r['direction'], int(r['width'])) for r in rows} == {
        name: (pin.direction, pin.width) for name, pin in BY_NAME.items()
    }
    binding = TxdatBundle.connect(txdat_native_dut)
    try:
        owner = object()
        binding.claim(owner, DRIVEN)
        binding.claim(object(), (CONTROL['clock'],), role='clock')
        with pytest.raises(BindingError, match='already claimed'):
            binding.claim(object(), (CONTROL['reset'],))
        with pytest.raises(BindingError, match='without stimulus ownership'):
            binding.write(object(), CONTROL['reset'], 1)
        with pytest.raises(BindingError, match='cannot claim'):
            binding.claim(owner, (CONTROL['in_ready'],))
        with pytest.raises(BindingError, match='already has a binding'):
            TxdatBundle.connect(txdat_native_dut)
    finally:
        binding.close()


def test_missing_and_incompatible_field(txdat_native_dut, monkeypatch):
    name = CONTROL['block']
    with monkeypatch.context() as patch:
        patch.delattr(txdat_native_dut, name)
        with pytest.raises(BindingError, match=f'missing DUT field {name}'):
            TxdatBundle.connect(txdat_native_dut)
    # Temporarily alter metadata only. No native read or write while altered.
    pin = getattr(txdat_native_dut, name)
    width = pin.mWidth
    try:
        pin.mWidth = width - 1
        with pytest.raises(BindingError, match='expected input/512'):
            TxdatBundle.connect(txdat_native_dut)
    finally:
        pin.mWidth = width
    TxdatBundle.connect(txdat_native_dut).close()
