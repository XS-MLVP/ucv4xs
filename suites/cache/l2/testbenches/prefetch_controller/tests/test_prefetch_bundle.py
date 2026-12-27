"""Validate the exported native port contract and claim boundary."""

import pytest

from suites.cache.l2.testbenches.prefetch_controller.env.bundle import PORTS, PrefetchBundle


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_native_port_contract(prefetch_controller_native_dut):
    bundle = PrefetchBundle(prefetch_controller_native_dut)
    assert len(PORTS) == 17
    owner = object()
    bundle.claim(owner, "training")
    bundle.write(owner, training=1)
    assert bundle.read("training") == (1,)
    with pytest.raises(RuntimeError, match="claim conflict.*training"):
        bundle.claim(object(), "training")
    with pytest.raises(RuntimeError, match="no data-drive ownership.*training"):
        bundle.write(object(), training=1)
    with pytest.raises(ValueError, match="cannot claim non-input.*stream"):
        bundle.claim(owner, "stream")
    with pytest.raises(RuntimeError, match="already has a bound bundle"):
        PrefetchBundle(prefetch_controller_native_dut)


class ExportView:
    """Expose one deliberately malformed view of the same native binding."""

    def __init__(self, dut, *, missing=None, aliases=None):
        self._dut = dut
        self._missing = missing
        self._aliases = aliases or {}

    def GetXPort(self):
        return self

    def GetKeys(self):
        return set(self._dut.GetXPort().GetKeys()) - {self._missing}

    def PortCount(self):
        return len(self.GetKeys())

    def __getattr__(self, name):
        return getattr(self._dut, self._aliases.get(name, name))


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("missing", "missing.*io_l2PfFbCtrl_pbopDegree"),
        ("width", "io_pfFeedbackVec_0_dataRefill_bits_latency: expected width 16"),
        ("direction", "io_l2PfFbCtrl_pbopDegree: expected output direction"),
        ("alias", "io_l2PfFbCtrl_pbopDegree: duplicate native pin handle"),
    ],
)
def test_bundle_rejects_malformed_native_metadata(prefetch_controller_native_dut, fault, reason):
    if fault == "missing":
        malformed = ExportView(prefetch_controller_native_dut, missing="io_l2PfFbCtrl_pbopDegree")
    elif fault == "direction":
        # Preserve the name and width while changing only the direction.
        output = getattr(prefetch_controller_native_dut, "io_l2PfFbCtrl_pbopDegree")
        pin = type(output)(2, output.In)
        malformed = ExportView(prefetch_controller_native_dut)
        malformed.io_l2PfFbCtrl_pbopDegree = pin
    else:
        aliases = {
            "width": {"io_pfFeedbackVec_0_dataRefill_bits_latency": "io_isDemandTrain"},
            "alias": {"io_l2PfFbCtrl_pbopDegree": "io_l2PfFbCtrl_streamDegree"},
        }
        malformed = ExportView(prefetch_controller_native_dut, aliases=aliases[fault])

    with pytest.raises(ValueError, match=reason):
        PrefetchBundle(malformed)
