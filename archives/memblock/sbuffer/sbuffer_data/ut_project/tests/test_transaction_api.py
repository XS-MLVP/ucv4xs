"""Targeted validation of the public SbufferData transaction API.

These checks verify request validation, the four distinct API events (issue,
accepted, response, completion), sampled-width recording vs specification
precision expected, and finish obligations.  They are selftest/envcheck and do
not claim DUT functional coverage credit; the minimal active scenario handoff
is recorded in the stage journal for the basic API functional test stage.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardIncompleteError

from ut_project.env import SPEC_WIDTHS
from ut_project.transactions import (
    Acceptance,
    Completion,
    CycleRequest,
    FlushRequest,
    RequestTicket,
    Response,
    TransactionAPI,
    WriteRequest,
    sampled_widths_from_snapshot,
)


class _DummyAPI(TransactionAPI):
    """Validation-only API whose clocked hooks must never run on bad input."""

    def __init__(self):
        super().__init__()
        self.advanced = 0

    async def _api_advance(self, request, *, check_id=None):
        self.advanced += 1
        raise AssertionError("validation should fail before advancing the DUT")

    def _api_pending_count(self):
        return 0

    def _api_cycle_index(self):
        return 0

    def _api_spec_widths(self):
        return SPEC_WIDTHS


def _write_fields(**overrides):
    fields = {
        "valid": 1,
        "wvec": 1,
        "mask": 1,
        "data": 0xAB,
        "vword_offset": 0,
        "wline": 0,
    }
    fields.update(overrides)
    return fields


@pytest.mark.selftest
def test_transaction_field_validation_boundaries():
    """Missing, unknown, wrong-type and out-of-range fields are rejected."""
    assert WriteRequest.idle() == WriteRequest(
        valid=0, wvec=0, mask=0, data=0, vword_offset=0, wline=0
    )
    assert FlushRequest.idle() == FlushRequest(valid=0, wvec=0)
    assert CycleRequest.idle() == CycleRequest(
        WriteRequest.idle(), WriteRequest.idle(), FlushRequest.idle()
    )

    # Missing fields: direct construction and mapping parser both fail loudly.
    with pytest.raises(TypeError):
        WriteRequest(valid=1)
    with pytest.raises(ValueError, match="missing required field"):
        WriteRequest.from_mapping({"valid": 1, "wvec": 1})
    with pytest.raises(TypeError):
        FlushRequest(valid=1)

    # Unknown fields are rejected instead of being ignored.
    with pytest.raises(ValueError, match="unknown field"):
        WriteRequest.from_mapping({**_write_fields(), "bogus": 1})
    with pytest.raises(TypeError):
        WriteRequest(**_write_fields(), bogus=1)
    with pytest.raises(ValueError, match="unknown field"):
        FlushRequest.from_mapping({"valid": 1, "wvec": 1, "extra": 0})
    with pytest.raises(ValueError, match="unknown field"):
        CycleRequest.from_mapping({"write0": _write_fields(), "bogus": None})

    # Out-of-range values are rejected per field.
    bad_ranges = {
        "valid": [2, -1],
        "wvec": [-1, 1 << 16],
        "mask": [-1, 1 << 16],
        "data": [-1, 1 << 128],
        "vword_offset": [-1, 1 << 44],
        "wline": [2, -1],
    }
    for field_name, values in bad_ranges.items():
        for value in values:
            with pytest.raises(ValueError, match=field_name):
                WriteRequest.from_mapping(_write_fields(**{field_name: value}))
    for value in (-1, 1 << 16):
        with pytest.raises(ValueError, match="wvec"):
            FlushRequest.from_mapping({"valid": 1, "wvec": value})

    # Wrong value types are rejected, not silently coerced.
    with pytest.raises(TypeError, match="data"):
        WriteRequest.from_mapping(_write_fields(data=1.5))
    with pytest.raises(TypeError, match="wvec"):
        WriteRequest.from_mapping(_write_fields(wvec="1"))
    with pytest.raises(TypeError, match="mapping"):
        WriteRequest.from_mapping([("valid", 1)])


@pytest.mark.selftest
@pytest.mark.asyncio
async def test_transaction_api_validation_before_advance():
    """Public send methods reject bad arguments before touching the DUT."""
    api = _DummyAPI()
    with pytest.raises(ValueError, match="port"):
        await api.send_write(port=2, **_write_fields())
    with pytest.raises(ValueError, match="not both"):
        await api.send_write(fields=_write_fields(), data=0xAB)
    with pytest.raises(ValueError, match="missing required field"):
        await api.send_write(valid=1)
    with pytest.raises(ValueError, match="unknown field"):
        await api.send_write(**_write_fields(), extra=1)
    with pytest.raises(ValueError, match="outside"):
        await api.send_flush(valid=1, wvec=1 << 16)
    with pytest.raises(TypeError):
        await api.send("not a request")
    assert api.advanced == 0


class _OverrideLeaf:
    def __init__(self, base, *, width):
        self.base = base
        self.width = width

    @property
    def is_known(self):
        return self.base.is_known

    def as_int(self):
        return self.base.as_int()


class _OverrideSection:
    def __init__(self, base, overrides):
        self.base = base
        self.overrides = overrides

    def __getitem__(self, key):
        if key in self.overrides:
            return self.overrides[key]
        return self.base[key]


class _OverrideSnapshot:
    def __init__(self, base, *, data=None, mask=None):
        self.base = base
        self.data = _OverrideSection(base["data"], data or {})
        self.mask = _OverrideSection(base["mask"], mask or {})

    def __getitem__(self, key):
        return self.data if key == "data" else self.mask


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_send_accept_response_finish(env):
    """One minimal legal write traverses issue, accept, response and finish."""
    await env.reset(cycles=2)
    ticket = await env.send_write(
        valid=1, wvec=1, mask=0x0001, data=0xAB, vword_offset=0, wline=0
    )
    assert isinstance(ticket, RequestTicket)
    assert ticket.accepted is True
    assert ticket.channels == ("write0",)
    assert ticket.issued_cycle == env.cycle_count
    assert ticket.accepted_cycle == ticket.issued_cycle
    assert ticket.commit_cycle == ticket.issued_cycle + 1
    # Capture edge: output must not update yet (model and DUT comparison passed).
    assert ticket.issue_result.expected.mask[0] == 0
    assert ticket.issue_result.expected.known[0] is False

    acceptance = await env.wait_accepted(ticket)
    assert isinstance(acceptance, Acceptance)
    assert acceptance.accepted is True
    assert acceptance.cycle == ticket.issued_cycle
    assert acceptance.channels == ("write0",)

    response = await env.wait_response(ticket)
    assert isinstance(response, Response)
    assert response.uid == ticket.uid
    assert response.cycle == ticket.issued_cycle + 1
    assert response.width_gaps == ()
    assert response.has_width_gaps is False
    # Response records this sample's actual readable widths.
    assert response.sampled_widths["io_dataOut_0_0_0"] == 8
    assert response.sampled_widths["io_maskOut_0_0_0"] == 1
    assert response.min_data_width == 8
    assert response.min_mask_width == 1
    assert response.spec_widths["io_dataOut_0_0_0"] == 8
    assert response.spec_widths["io_maskOut_0_0_0"] == 1
    # Independent expected keeps specification precision and fixed answer.
    assert response.expected.data_at(0, 0, 0) == (0xAB, True)
    assert response.expected.mask_at(0, 0, 0) == 1
    assert response.expected.mask_at(0, 0, 1) == 0
    assert response.expected.known[1] is False
    assert response.snapshot["data"]["d_0_0_0"].as_int() == 0xAB
    assert response.snapshot["mask"]["m_0_0_0"].as_int() == 1

    completion = await env.finish(observe_cycles=1)
    assert isinstance(completion, Completion)
    assert completion.completed is True
    assert completion.outstanding == 0
    assert completion.observed_cycles == 1
    assert completion.cycle == response.cycle + 1

    # finish() must not auto-commit or reset an unreturned accepted request.
    pending_ticket = await env.send_write(
        valid=1, wvec=1, mask=0x0002, data=0xCD00, vword_offset=0, wline=0
    )
    with pytest.raises(ScoreboardIncompleteError):
        await env.finish()
    assert env.model.pending_count == 1
    assert env.model.mask[1] == 0
    pending_response = await env.wait_response(pending_ticket)
    assert pending_response.expected.data_at(0, 0, 1) == (0xCD, True)
    assert pending_response.expected.mask_at(0, 0, 1) == 1
    assert pending_response.snapshot["data"]["d_0_0_1"].as_int() == 0xCD
    assert (await env.finish(observe_cycles=1)).completed is True

    # valid=0 is not accepted and produces no side effect or delayed update.
    invalid_ticket = await env.send_write(
        valid=0, wvec=1, mask=0xFFFF, data=0xDEAD, vword_offset=0, wline=0
    )
    assert invalid_ticket.accepted is False
    assert invalid_ticket.channels == ()
    assert invalid_ticket.commit_cycle is None
    invalid_acceptance = await env.wait_accepted(invalid_ticket)
    assert invalid_acceptance.accepted is False
    assert invalid_acceptance.cycle is None
    invalid_response = await env.wait_response(invalid_ticket)
    assert invalid_response.cycle == invalid_ticket.issued_cycle
    assert invalid_response.expected.mask_at(0, 0, 0) == 1
    assert invalid_response.expected.mask_at(0, 0, 1) == 1
    assert invalid_response.snapshot["data"]["d_0_0_0"].as_int() == 0xAB
    assert (await env.finish(observe_cycles=1)).completed is True


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_sampled_width_vs_spec_expected(env):
    """Sampled width is recorded separately; expected stays at spec precision."""
    await env.reset(cycles=2)
    ticket = await env.send_write(
        valid=1, wvec=1, mask=0x0001, data=0xAB, vword_offset=0, wline=0
    )
    response = await env.wait_response(ticket)
    assert response.expected.data_at(0, 0, 0) == (0xAB, True)

    truncated_snapshot = _OverrideSnapshot(
        response.snapshot,
        data={"d_0_0_0": _OverrideLeaf(response.snapshot["data"]["d_0_0_0"], width=4)},
    )
    widths = sampled_widths_from_snapshot(truncated_snapshot)
    assert widths["io_dataOut_0_0_0"] == 4
    assert widths["io_dataOut_0_0_1"] == 8
    assert widths["io_maskOut_0_0_0"] == 1

    # The independent expected is not truncated to the sampled width.
    truncated_response = Response(
        uid=response.uid,
        cycle=response.cycle,
        snapshot=truncated_snapshot,
        sampled_widths=widths,
        expected=response.expected,
        spec_widths=SPEC_WIDTHS,
        width_gaps=response.width_gaps,
        outstanding=response.outstanding,
    )
    assert truncated_response.min_data_width == 4
    assert truncated_response.spec_widths["io_dataOut_0_0_0"] == 8
    assert truncated_response.expected.data_at(0, 0, 0) == (0xAB, True)
    assert (await env.finish(observe_cycles=1)).completed is True
