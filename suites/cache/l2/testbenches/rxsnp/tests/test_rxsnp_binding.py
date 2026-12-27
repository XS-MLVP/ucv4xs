"""Exercise real Bundle shape validation and Toffee's exclusive signal claim."""

from types import SimpleNamespace

import pytest
from toffee import Agent, Execution, SignalDriver, XCommClockBackend

from suites.cache.l2.testbenches.rxsnp.env.bundle import RxsnpBundle

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_native_binding_interfaces(rxsnp_native_dut):
    ports = RxsnpBundle(rxsnp_native_dut)
    assert len(ports.slots) == 16
    assert len(ports.driven) == RxsnpBundle.EXPECTED_DRIVEN_COUNT == 449

    class MissingClockExport:
        def __getattr__(self, name):
            if name == "clock":
                raise AttributeError(name)
            return getattr(rxsnp_native_dut, name)

    class MissingPayloadField:
        def __getattr__(self, name):
            if name == "io_rxsnp_bits_traceTag":
                raise AttributeError(name)
            return getattr(rxsnp_native_dut, name)

    class MissingSlotField:
        def __getattr__(self, name):
            if name == "io_msInfo_15_bits_metaTag":
                raise AttributeError(name)
            return getattr(rxsnp_native_dut, name)

    with pytest.raises((AttributeError, ValueError), match="clock"):
        RxsnpBundle(MissingClockExport())
    with pytest.raises((AttributeError, ValueError), match="traceTag"):
        RxsnpBundle(MissingPayloadField())
    with pytest.raises((AttributeError, ValueError), match="metaTag"):
        RxsnpBundle(MissingSlotField())
    with pytest.raises(ValueError, match="width mismatch"):
        RxsnpBundle(SimpleNamespace(clock=ports.source.payload.qos))
    with pytest.raises(ValueError, match="direction mismatch"):
        ports._check_shape((ports.source.ready,), ())
    with pytest.raises(ValueError, match="duplicate physical signals"):
        ports._check_shape((ports.control.reset, ports.control.reset), ())


class ClaimOnlyDriver(SignalDriver):
    async def send(self, request):
        raise TypeError("claim-only selftest does not send transactions")


async def test_native_exclusive_claim(rxsnp_native_dut):
    ports = RxsnpBundle(rxsnp_native_dut)
    backend = XCommClockBackend(rxsnp_native_dut.GetXClock())
    owner = ClaimOnlyDriver(ports.driven, name="rxsnp")
    contender = ClaimOnlyDriver((ports.control.reset,), name="contender")
    try:
        async with Execution(backend, agents=[Agent("rxsnp", driver=owner)]):
            with pytest.raises((ValueError, RuntimeError), match="claim|driv|owner"):
                async with contender:
                    pytest.fail("the same reset pin acquired a second owner")
    finally:
        backend.close()
