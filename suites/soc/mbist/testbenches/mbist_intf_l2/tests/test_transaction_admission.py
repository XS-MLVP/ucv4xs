"""Verify admission of logical leaf transactions before any native drive."""

import pytest

from suites.soc.mbist.testbenches.mbist_intf_l2.env import MbistLevels
from suites.soc.mbist.testbenches.mbist_intf_l2.env.driver import WindowDriver


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


@pytest.fixture
def fields():
    return dict(
        array=0x41, all=0, req=1, writeen=1, be=1 << 63,
        addr=0x1123, indata=0x1234, readen=0, addr_rd=0x405,
        ack=0, outdata=1 << 255,
    )


def test_missing_field_is_rejected(fields, record_property):
    del fields["addr_rd"]
    with pytest.raises(TypeError, match="missing .*'addr_rd'") as caught:
        MbistLevels(**fields)
    record_property("expected_diagnostic", str(caught.value))


def test_unknown_field_is_rejected(fields, record_property):
    with pytest.raises(TypeError, match="unexpected keyword argument 'extra'") as caught:
        MbistLevels(**fields, extra=0)
    record_property("expected_diagnostic", str(caught.value))


@pytest.mark.parametrize(
    ("field", "invalid", "width"),
    [
        pytest.param("addr", -1, 13, id="negative_address"),
        pytest.param("req", 2, 1, id="control_overflow"),
        pytest.param("outdata", 1 << 256, 256, id="return_data_overflow"),
        pytest.param("be", "0x1", 64, id="noninteger_mask"),
    ],
)
def test_invalid_field_values_are_rejected(fields, field, invalid, width, record_property):
    fields[field] = invalid
    with pytest.raises(ValueError, match=rf"{field} must be an unsigned {width}-bit value") as caught:
        MbistLevels(**fields)
    record_property("expected_diagnostic", str(caught.value))


@pytest.mark.parametrize("empty", [True, False], ids=["empty", "mixed_types"])
def test_invalid_batch_is_rejected_before_claim(mbist_intf_l2_env, fields, monkeypatch, empty, record_property):
    vector = MbistLevels(**fields)
    batch = () if empty else (vector, fields)
    diagnostic = "requires one or more MbistLevels" if empty else "vector 2 has type dict"

    def unexpected_claim(_driver):
        pytest.fail("invalid batch reached the driver")

    with monkeypatch.context() as patch:
        patch.setattr(WindowDriver, "claim", unexpected_claim)
        with pytest.raises(ValueError, match=diagnostic) as caught:
            mbist_intf_l2_env.execute(batch)
    record_property("expected_diagnostic", str(caught.value))

    (observed,) = mbist_intf_l2_env.execute((vector,))
    assert observed.window_id == 1
    assert observed.inputs == observed.outputs == fields
