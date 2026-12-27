"""Native contract checks for the TXDAT binding and claim registry."""

import pytest

from suites.cache.l2.testbenches.txdat.env.bundle import BY_NAME, CONTROL, DRIVEN, PORTS, BindingError, TxdatBundle


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_export_and_claim(txdat_native_dut):
    assert len(PORTS) == 138 and len(BY_NAME) == 138
    assert set(txdat_native_dut.xport.GetKeys()) == set(BY_NAME)
    binding = TxdatBundle.connect(txdat_native_dut)
    try:
        owner = object()
        binding.claim(owner, DRIVEN)
        binding.claim(object(), (CONTROL['clock'],), role='clock')
        assert binding.read(CONTROL['in_ready']) == 1
        with pytest.raises(BindingError, match='already claimed'):
            binding.claim(object(), (CONTROL['reset'],))
        with pytest.raises(BindingError, match='without stimulus ownership'):
            binding.write(object(), CONTROL['reset'], 1)
        with pytest.raises(BindingError, match='cannot claim'):
            binding.claim(owner, (CONTROL['in_ready'],))
        with pytest.raises(BindingError, match='read requires a bound TXDAT pin'):
            binding.read('not_a_txdat_pin')
        with pytest.raises(BindingError, match='already has a binding'):
            TxdatBundle.connect(txdat_native_dut)
        binding.write(owner, CONTROL['reset'], 1)
        binding.write(owner, CONTROL['reset'], 0)
    finally:
        binding.close()
    TxdatBundle.connect(txdat_native_dut).close()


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
