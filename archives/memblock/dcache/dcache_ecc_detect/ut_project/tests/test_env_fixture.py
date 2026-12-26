"""Environment fixture positive and negative self-checks.

These tests exercise the current interaction and comparison chain
(bundle -> driver -> combinational settle -> monitor snapshot -> checker),
not the full DUT functional scenario suite. Every negative control identifies
a single injected error and checks that the designated boundary raises before
any cleanup or setup error can mask it.
"""

import pytest

from checker import CheckFailure, DetectChecker
from env.agent import DCacheEccDetectEnv
from env.bundle import (
    DCacheEccDetectBundle,
    DirectionMismatchError,
    MissingPortError,
    OwnershipConflictError,
    UnexpectedPortError,
    UnknownPortError,
    WidthMismatchError,
)
from env.driver import DCacheEccDetectDriver
from env.monitor import DCacheEccDetectMonitor
from model import SECDEDModel, encode_codeword, flip_bits
from transactions import (
    DetectRequest,
    DetectResponse,
    ExpectedResult,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


class FakePort:
    In = 0
    Out = 1

    def __init__(self, width, direction):
        self._width = width
        self.mIOType = direction
        self.value = 0

    def W(self):
        return self._width


class FakeXPort:
    def __init__(self, ports):
        self._ports = dict(ports)

    def GetKeys(self):
        return list(self._ports.keys())

    def Get(self, name):
        return self._ports.get(name)


class FakeDut:
    def __init__(self, ports):
        self._xport = FakeXPort(ports)

    def GetXPort(self):
        return self._xport


def _valid_fake_ports():
    return {
        "io_encoded": FakePort(22, FakePort.In),
        "io_valid": FakePort(1, FakePort.In),
        "io_errorMask": FakePort(16, FakePort.Out),
        "io_correctable": FakePort(1, FakePort.Out),
        "io_uncorrectable": FakePort(1, FakePort.Out),
    }


def _bundle():
    return DCacheEccDetectBundle()


@pytest.mark.envcheck
async def test_env_fixture_positive_comparison_chain(env):
    """Legal controls pass through the real fixture, checker and finish."""
    await env.reset()
    codeword = encode_codeword(0x1234)
    sample = await env.apply(
        encoded=codeword,
        valid=1,
        stimulus_error_domain=0,
    )
    assert sample.actual.correctable == 0
    assert sample.actual.uncorrectable == 0
    assert sample.actual.error_mask == 0
    assert sample.outcome.compared_fields == (
        "error_mask",
        "correctable",
        "uncorrectable",
    )

    single = DetectRequest(
        encoded=flip_bits(codeword, [0]),
        valid=1,
        stimulus_error_domain=1,
        single_error_bit=0,
    )
    sample2 = await env.evaluate(single)
    assert sample2.actual.correctable == 1
    assert sample2.actual.uncorrectable == 0
    assert sample2.actual.error_mask == 0x0001

    summary = await env.finish()
    assert summary["evaluations"] == 2
    assert summary["full_checks"] == 2
    assert summary["mutex_checks"] == 0
    assert summary["open_observations"] == 0


@pytest.mark.envcheck
def test_bundle_missing_port_is_rejected_not_zero_filled():
    ports = _valid_fake_ports()
    ports.pop("io_valid")
    with pytest.raises(MissingPortError, match="io_valid"):
        _bundle().bind(FakeDut(ports))


@pytest.mark.envcheck
def test_bundle_width_mismatch_is_rejected():
    ports = _valid_fake_ports()
    ports["io_encoded"] = FakePort(21, FakePort.In)
    with pytest.raises(WidthMismatchError, match="io_encoded"):
        _bundle().bind(FakeDut(ports))


@pytest.mark.envcheck
def test_bundle_direction_mismatch_is_rejected():
    ports = _valid_fake_ports()
    ports["io_errorMask"] = FakePort(16, FakePort.In)
    with pytest.raises(DirectionMismatchError, match="io_errorMask"):
        _bundle().bind(FakeDut(ports))


@pytest.mark.envcheck
def test_bundle_unexpected_extra_port_is_rejected():
    ports = _valid_fake_ports()
    ports["io_extra"] = FakePort(4, FakePort.Out)
    with pytest.raises(UnexpectedPortError, match="io_extra"):
        _bundle().bind(FakeDut(ports))


@pytest.mark.envcheck
def test_duplicate_driver_and_monitor_claims_rejected(env):
    with pytest.raises(OwnershipConflictError):
        DCacheEccDetectDriver(env.bundle, env.dut, owner="second_driver")
    with pytest.raises(OwnershipConflictError):
        DCacheEccDetectMonitor(env.bundle, owner="second_monitor")
    with pytest.raises(UnknownPortError):
        env.bundle.claim("io_missing", "second_driver", mode="drive")


@pytest.mark.envcheck
async def test_checker_rejects_wrong_expected_at_comparison_point(env):
    codeword = encode_codeword(0x0000)
    request = DetectRequest(encoded=codeword, valid=1)
    sample = await env.evaluate(request)
    independent = DetectChecker()
    wrong_expected = ExpectedResult(
        error_mask=0x0001,
        correctable=0,
        uncorrectable=0,
    )
    with pytest.raises(CheckFailure) as excinfo:
        independent.check_expected(request, wrong_expected, sample.actual)
    assert excinfo.value.field_diffs == [
        {"field": "error_mask", "expected": 1, "actual": 0}
    ]
    await env.finish()


@pytest.mark.envcheck
async def test_checker_rejects_wrong_actual_field(env):
    codeword = encode_codeword(0xAAAA)
    request = DetectRequest(
        encoded=flip_bits(codeword, [0]),
        valid=1,
        stimulus_error_domain=1,
        single_error_bit=0,
    )
    sample = await env.evaluate(request)
    independent = DetectChecker()
    corrupted = DetectResponse(
        request=request,
        error_mask=0,
        correctable=0,
        uncorrectable=0,
    )
    with pytest.raises(CheckFailure) as excinfo:
        independent.check(request, corrupted)
    fields = {diff["field"] for diff in excinfo.value.field_diffs}
    assert fields == {"error_mask", "correctable"}
    await env.finish()


@pytest.mark.envcheck
def test_checker_rejects_mutex_violation(env):
    request = DetectRequest(encoded=0x0, valid=1)
    independent = DetectChecker()
    both_high = DetectResponse(
        request=request,
        error_mask=0,
        correctable=1,
        uncorrectable=1,
    )
    with pytest.raises(CheckFailure, match="mutex"):
        independent.check_mutex(request, both_high)


@pytest.mark.envcheck
async def test_finish_rejects_unsettled_obligation_without_clearing(env):
    request = DetectRequest(encoded=0, valid=1)
    env.driver.drive(request)
    with pytest.raises(AssertionError, match="unsettled combinational obligations"):
        await env.finish()
    assert env.stats.evaluations == 0
    assert env.monitor.stats.captured == 0
