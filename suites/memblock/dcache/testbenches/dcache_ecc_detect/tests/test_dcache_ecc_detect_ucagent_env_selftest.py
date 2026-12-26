import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch

from suites.memblock.dcache.testbenches.dcache_ecc_detect.model import ucagent as model
from suites.memblock.dcache.testbenches.dcache_ecc_detect.coverage.ucagent import _CLASS_IDS, classify_result
from suites.memblock.dcache.testbenches.dcache_ecc_detect.env.ucagent.bundle import PortBundle
from suites.memblock.dcache.testbenches.dcache_ecc_detect.transactions.ucagent import EccResponse


SELFTEST_COVERAGE = CoverGroupDef(
    "selftest.env",
    (
        CoverPointDef(
            "observed_class",
            {name: Bin.values(value) for name, value in _CLASS_IDS.items()},
            description="[SELFTEST] controlled environment observation class",
        ),
    ),
)
SELFTEST_GROUP = SELFTEST_COVERAGE.instantiate("selftest.env", capture=False)


class FakeWord:
    def __init__(self, value, width):
        self.value = value
        self.width = width

    def as_int(self):
        return self.value


class FakeOutputs:
    def __init__(self, mask, correctable, uncorrectable, widths=(16, 1, 1)):
        self.snapshot = {
            "error_mask": FakeWord(mask, widths[0]),
            "correctable": FakeWord(correctable, widths[1]),
            "uncorrectable": FakeWord(uncorrectable, widths[2]),
        }

    def sample(self):
        return self.snapshot


def fake_port_bundle(outputs):
    bundle = object.__new__(PortBundle)
    bundle.outputs = outputs
    return bundle


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_positive_control(uca_dcache_ecc_detect_env):
    encoded = model.encode(0x1234)
    expected = model.decode(encoded, 1)
    seen = []

    def on_observed(_encoded, valid, response):
        seen.append(response)
        kind = classify_result(
            valid,
            response.correctable,
            response.uncorrectable,
            response.error_mask,
        )
        assert kind is not None
        SELFTEST_GROUP.sample({"observed_class": _CLASS_IDS[kind]})

    response = await uca_dcache_ecc_detect_env.check(
        "M-ENV-SELFTEST-POS", encoded, 1, on_observed=on_observed
    )
    assert response.as_tuple() == expected == (0, 0, 0)
    assert seen == [response]


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_negative_control(uca_dcache_ecc_detect_env, monkeypatch):
    encoded = model.encode(0x1234)
    expected = model.decode(encoded, 1)
    original_sample = uca_dcache_ecc_detect_env.monitor.sample
    calls = []

    def altered_sample():
        response = original_sample()
        calls.append(response)
        return EccResponse(
            error_mask=response.error_mask,
            correctable=1 - response.correctable,
            uncorrectable=response.uncorrectable,
            widths=response.widths,
        )

    monkeypatch.setattr(uca_dcache_ecc_detect_env.monitor, "sample", altered_sample)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        await uca_dcache_ecc_detect_env.check("M-ENV-SELFTEST-NEG", encoded, 1)
    assert len(calls) == 1
    assert "[1]" in str(excinfo.value)

    monkeypatch.setattr(uca_dcache_ecc_detect_env.monitor, "sample", original_sample)
    recovered = await uca_dcache_ecc_detect_env.observe(encoded, 1)
    assert recovered.as_tuple() == expected


@pytest.mark.selftest
@pytest.mark.envcheck
def test_controlled_snapshot_comparison(ut_check):
    expected = (0, 0, 0)
    control_bundle = fake_port_bundle(FakeOutputs(0, 0, 0))
    control = control_bundle.sample_outputs()
    ut_check(
        "M-ENV-SELFTEST-SNAPSHOT-POS",
        expected=expected,
        actual=control.as_tuple(),
    )

    cropped_bundle = fake_port_bundle(FakeOutputs(0, 0, 0, widths=(8, 1, 1)))
    with pytest.raises(AssertionError, match="output widths"):
        cropped_bundle.sample_outputs()

    flipped_bundle = fake_port_bundle(FakeOutputs(1, 0, 0))
    flipped = flipped_bundle.sample_outputs()
    with pytest.raises(ScoreboardMismatch) as excinfo:
        ut_check(
            "M-ENV-SELFTEST-SNAPSHOT-NEG",
            expected=expected,
            actual=flipped.as_tuple(),
        )
    assert "[0]" in str(excinfo.value)
