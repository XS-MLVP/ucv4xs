"""Targeted public-API contract self-checks for the SnoopUnit environment.

These nodes exercise the transaction API surface added for stage 9: the
distinction between sending a request, hardware acceptance, a returned
response and settlement, response sampled-width recording, strict field
validation, and an independent expected output built from the request plus
specification constants.  They are ``selftest``/``envcheck`` nodes so their
hits never enter formal DUT functional coverage.
"""

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.cache.llc.testbenches.snoop_unit.env import (
    INPUT_WIDTHS,
    OUTPUT_WIDTHS,
    Ack,
    CycleFrame,
    IncompleteTransactionError,
    OutputSnapshot,
    PortContractError,
    Request,
    RespInfo,
    SnoopUnitEnvironmentError,
    resp_info_table,
)


REQUEST_A = Request(
    set=0x1A2B,
    bank=0b10,
    tag=0x4C5D6E7,
    repl_snp=1,
    snp_vec_0=1,
    txn_id=0x321,
    chi_opcode=0x26,
    ret_to_src=1,
)

REQUEST_B = Request(
    set=0x0555,
    bank=0b01,
    tag=0x1234567,
    repl_snp=0,
    snp_vec_0=0,
    txn_id=0x777,
    chi_opcode=0x07,
    ret_to_src=0,
)


def _exported_request(request: Request) -> tuple[int, ...]:
    return (
        request.set,
        request.bank,
        request.tag,
        request.snp_vec_0,
        request.txn_id,
        request.chi_opcode,
        request.ret_to_src,
    )


def _expected_output(request: Request) -> OutputSnapshot:
    """Independent O-HIST/O-OUT expectation from the request and spec constants."""
    return OutputSnapshot(
        valid=1,
        set=request.set,
        bank=request.bank,
        tag=request.tag,
        snp_vec_0=request.snp_vec_0,
        txn_id=request.txn_id,
        fwd_nid=0,
        fwd_txn_id=0,
        chi_opcode=request.chi_opcode,
        ret_to_src=request.ret_to_src,
        do_not_go_to_sd=1,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_send_accept_receive_finish_distinction(snoop_unit_env):
    """Send, accepted, returned response and settlement are distinct events."""
    await snoop_unit_env.reset()

    # Bypass: offered, accepted and responded within one cycle.
    bypass = await snoop_unit_env.offer(REQUEST_A, out_ready=1)
    assert bypass.accepted is True
    assert bypass.response is not None
    assert bypass.response.uid == bypass.prediction.offer_uid
    assert bypass.response.source == "bypass"
    assert bypass.response.output == _expected_output(REQUEST_A)
    assert dict(bypass.response.sampled_widths) == OUTPUT_WIDTHS
    with pytest.raises(TypeError):
        bypass.response.sampled_widths["io_out_bits_tag"] = 1
    Scoreboard("selftest.api.bypass").check(
        expected=_exported_request(REQUEST_A),
        actual=_exported_request(bypass.response.payload),
    )

    # Buffered: offered and accepted, but no response has been returned yet.
    buffered = await snoop_unit_env.offer(REQUEST_B, out_ready=0)
    assert buffered.accepted is True
    assert buffered.handshake is None
    assert buffered.response is None
    assert snoop_unit_env.outstanding_uids() == (buffered.prediction.offer_uid,)

    # receive() waits for the real output response and records sampled widths.
    response = await snoop_unit_env.receive(timeout_cycles=4)
    assert response.uid == buffered.prediction.offer_uid
    assert response.source == "buffer"
    assert response.output == _expected_output(REQUEST_B)
    assert dict(response.sampled_widths) == OUTPUT_WIDTHS
    Scoreboard("selftest.api.receive").check(
        expected=_exported_request(REQUEST_B),
        actual=_exported_request(response.payload),
    )

    # finish() settles the per-identity ledger only after all work is resolved.
    entries = snoop_unit_env.ledger_entries()
    assert [entry.uid for entry in entries] == [
        bypass.prediction.offer_uid,
        buffered.prediction.offer_uid,
    ]
    assert [entry.status for entry in entries] == ["completed", "completed"]
    summary = await snoop_unit_env.finish()
    assert summary.offered == 2
    assert summary.accepted == 2
    assert summary.completed == 2
    assert summary.cancelled == 0
    assert summary.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_receive_timeout_and_finish_rejection(snoop_unit_env):
    """Bounded receive times out; finish rejects unresolved accepted work."""
    await snoop_unit_env.reset()
    empty = await snoop_unit_env.finish()
    assert empty.offered == 0
    assert empty.outstanding == 0

    with pytest.raises(SnoopUnitEnvironmentError, match="no output response"):
        await snoop_unit_env.receive(timeout_cycles=2)

    buffered = await snoop_unit_env.offer(REQUEST_A, out_ready=0)
    assert buffered.accepted is True
    assert snoop_unit_env.outstanding_uids() == (buffered.prediction.offer_uid,)
    with pytest.raises(IncompleteTransactionError, match="outstanding"):
        await snoop_unit_env.finish()

    response = await snoop_unit_env.receive(timeout_cycles=4)
    assert response.uid == buffered.prediction.offer_uid
    settled = await snoop_unit_env.finish()
    assert settled.accepted == 1
    assert settled.completed == 1
    assert settled.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_field_validation_unknown_missing_and_range(snoop_unit_env):
    """Illegal ranges, unknown fields and missing fields raise clear errors."""
    await snoop_unit_env.reset()
    valid_request = {
        "set": 0x1A2B,
        "bank": 0b10,
        "tag": 0x4C5D6E7,
        "repl_snp": 1,
        "snp_vec_0": 1,
        "txn_id": 0x321,
        "chi_opcode": 0x26,
        "ret_to_src": 1,
    }
    assert Request.from_mapping(valid_request) == REQUEST_A

    with pytest.raises(ValueError, match="unknown fields"):
        Request.from_mapping({**valid_request, "bogus": 0})
    with pytest.raises(ValueError, match="missing fields"):
        Request.from_mapping(
            {key: value for key, value in valid_request.items() if key != "tag"}
        )
    with pytest.raises(ValueError, match="does not fit"):
        Request.from_mapping({**valid_request, "set": 1 << 13})
    with pytest.raises(TypeError, match="must be an int"):
        Request.from_mapping({**valid_request, "bank": "10"})

    valid_resp = {
        "valid": 1,
        "set": 0x1A2B,
        "tag": 0x4C5D6E7,
        "opcode": 0x26,
        "req_id": 0x321,
        "w_compack": 0,
    }
    assert RespInfo.from_mapping(valid_resp) == RespInfo(
        valid=1, set=0x1A2B, tag=0x4C5D6E7, opcode=0x26, req_id=0x321, w_compack=0
    )
    with pytest.raises(ValueError, match="unknown fields"):
        RespInfo.from_mapping({**valid_resp, "extra": 1})
    with pytest.raises(ValueError, match="missing fields"):
        RespInfo.from_mapping(
            {key: value for key, value in valid_resp.items() if key != "opcode"}
        )

    valid_ack = {"valid": 1, "txn_id": 0x321, "opcode": 0x02}
    assert Ack.from_mapping(valid_ack) == Ack(valid=1, txn_id=0x321, opcode=0x02)
    with pytest.raises(ValueError, match="missing fields"):
        Ack.from_mapping({"valid": 1, "txn_id": 0x321})
    with pytest.raises(ValueError, match="does not fit"):
        Ack.from_mapping({**valid_ack, "opcode": 1 << 7})

    with pytest.raises(ValueError, match="respInfo index out of range"):
        resp_info_table({16: RespInfo()})
    with pytest.raises(TypeError, match="must be RespInfo"):
        resp_info_table({0: object()})
    with pytest.raises(ValueError, match="must have 16 entries"):
        CycleFrame(resp_info=tuple(RespInfo() for _ in range(15)))
    with pytest.raises(TypeError):
        CycleFrame(bogus=1)

    with pytest.raises(PortContractError, match="clock is owned"):
        snoop_unit_env.bundles.drive({"clock": 1})
    with pytest.raises(PortContractError, match="unknown SnoopUnit input pins"):
        snoop_unit_env.bundles.drive({"not_a_pin": 1})
    expanded = CycleFrame().to_input_values()
    assert set(expanded) == set(INPUT_WIDTHS) - {"clock"}

    # A response expectation keeps spec precision even if a sampled pin differs.
    expected = _expected_output(REQUEST_A)
    wrong = OutputSnapshot(
        **{**expected.__dict__, "tag": expected.tag ^ (1 << 26)}
    )
    with pytest.raises(ScoreboardMismatch, match="selftest.api.precision"):
        Scoreboard("selftest.api.precision").check(expected=expected, actual=wrong)
