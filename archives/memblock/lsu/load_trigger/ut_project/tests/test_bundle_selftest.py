"""Self-checks for the MemTrigger Bundle port map and ownership contract.

These tests are infrastructure self-checks (selftest/envcheck); they do not
count as DUT functional scenario coverage.
"""

import pytest

from toffee import Execution, XCommClockBackend
from toffee.signals import signal_identity

from env import MemTriggerEnv
from env.bundle import (
    BundleBindingError,
    INPUT_PORT_NAMES,
    OUTPUT_PORT_NAMES,
    PORT_SPECS,
    bind_memtrigger_ports,
)
from env.driver import MemTriggerInputDriver


class _DutProxy:
    """Expose a modified view of the real DUT to exercise negative controls."""

    def __init__(self, base, *, overrides=None, hide=()):
        self._base = base
        self._overrides = dict(overrides or {})
        self._hide = set(hide)

    def __dir__(self):
        names = (set(dir(self._base)) | set(self._overrides)) - self._hide
        return sorted(names)

    def __getattr__(self, name):
        if name in self._hide:
            raise AttributeError(name)
        if name in self._overrides:
            return self._overrides[name]
        return getattr(self._base, name)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_all_real_ports(native_dut):
    ports = bind_memtrigger_ports(native_dut)
    assert len(PORT_SPECS) == 39
    assert len(INPUT_PORT_NAMES) == 38
    assert len(OUTPUT_PORT_NAMES) == 1
    leaves = list(ports.full.leaves())
    assert len(leaves) == 39
    identities = [signal_identity(leaf) for _, leaf in leaves]
    assert len(set(identities)) == 39
    assert len(list(ports.inputs.leaves())) == 38
    assert len(list(ports.outputs.leaves())) == 1
    assert ports.output_names() == (
        "tdataVec_io_toLoadStore_triggerAction",
    )
    snapshot = ports.snapshot()
    assert set(snapshot["inputs"]) == {"csr", "loadStore"}
    assert set(snapshot["outputs"]) == {"toLoadStore"}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_missing_field(native_dut):
    hidden = "tdataVec_io_fromLoadStore_vaddr"
    proxy = _DutProxy(native_dut, hide={hidden})
    with pytest.raises(BundleBindingError, match="missing real MemTrigger port"):
        bind_memtrigger_ports(proxy)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_extra_field(native_dut):
    alias = native_dut.tdataVec_io_fromCsrTrigger_tdataVec_0_matchType
    proxy = _DutProxy(native_dut, overrides={"tdataVec_io_extra_port": alias})
    with pytest.raises(BundleBindingError, match="unexpected real MemTrigger port"):
        bind_memtrigger_ports(proxy)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_width_mismatch(native_dut):
    proxy = _DutProxy(
        native_dut,
        overrides={
            "tdataVec_io_fromCsrTrigger_tdataVec_0_matchType": (
                native_dut.tdataVec_io_fromLoadStore_mask
            )
        },
    )
    with pytest.raises(BundleBindingError, match="width mismatch"):
        bind_memtrigger_ports(proxy)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_direction_mismatch(native_dut):
    proxy = _DutProxy(
        native_dut,
        overrides={
            "tdataVec_io_isPrf": native_dut.tdataVec_io_toLoadStore_triggerAction
        },
    )
    with pytest.raises(BundleBindingError, match="direction mismatch"):
        bind_memtrigger_ports(proxy)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_input_driver_owns_only_inputs_and_output_not_drivable(native_dut):
    env = MemTriggerEnv(native_dut)
    driven = {signal_identity(sig) for sig in env.input_driver._driven_signals}
    assert len(driven) == 38
    assert signal_identity(native_dut.tdataVec_io_toLoadStore_triggerAction) not in driven
    with pytest.raises(ValueError, match="DUT output"):
        env.outputs.drive({"toLoadStore": {"triggerAction": 0}})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_duplicate_driver_claim_is_rejected(native_dut):
    env = MemTriggerEnv(native_dut)
    backend = XCommClockBackend(native_dut.GetXClock())
    second = MemTriggerInputDriver(env.ports)
    try:
        async with Execution(backend, drivers=[env.input_driver]):
            with pytest.raises(RuntimeError, match="already have a driver"):
                await second.__aenter__()
            assert getattr(second, "_claimed", False) is False
    finally:
        backend.close()
