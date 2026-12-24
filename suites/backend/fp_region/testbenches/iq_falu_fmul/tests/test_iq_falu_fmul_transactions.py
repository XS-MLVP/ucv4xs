"""Facility self-check for the pure-Python transaction API.

These checks exercise legal-domain validation and the request/accept/response/
finish phase separation without driving the DUT.  They are ``selftest`` only and
are not DUT functional credit.
"""

import pytest

import suites.backend.fp_region.testbenches.iq_falu_fmul.transactions as tx


pytestmark = pytest.mark.selftest


def test_minimal_enqueue_is_width_legal_and_complete():
    request = tx.EnqRequest.minimal(robIdx_value=0x3F, psrc=(1, 2, 3), pdest=9)
    fields = request.to_port_fields()
    assert set(fields) == tx.ENQ_FIELDS
    assert fields["robIdx_value"] == 0x3F
    assert fields["psrc"] == [1, 2, 3]
    assert fields["pdest"] == 9
    # Every value fits its declared width; rebuilding via build() is identical.
    rebuilt = tx.EnqRequest.build(**dict(fields))
    assert rebuilt == request


def test_unknown_and_missing_fields_rejected():
    good = tx.EnqRequest.minimal().to_port_fields()

    with pytest.raises(tx.TransactionError) as unknown:
        tx.EnqRequest.build(**dict(good, bogus=1))
    assert "unknown enqueue fields" in str(unknown.value)

    incomplete = dict(good)
    incomplete.pop("opcode")
    with pytest.raises(tx.TransactionError) as missing:
        tx.EnqRequest.build(**incomplete)
    assert "missing enqueue fields" in str(missing.value)


def test_out_of_width_values_rejected():
    with pytest.raises(tx.TransactionError):
        tx.EnqRequest.minimal(robIdx_value=0x100)  # 9 bits for an 8-bit field
    with pytest.raises(tx.TransactionError):
        tx.EnqRequest.minimal(srcState=(0, 0, 2))  # 1-bit source state
    with pytest.raises(tx.TransactionError):
        tx.EnqRequest.minimal(fuType=-1)

    base = tx.EnqRequest.minimal().to_port_fields()
    with pytest.raises(tx.TransactionError):
        tx.EnqRequest.build(**dict(base, srcLoadDependency=((0, 0), (0, 0))))
    with pytest.raises(tx.TransactionError):
        tx.EnqRequest.build(**dict(base, srcType=(0, 0)))


def test_flush_response_busytable_and_wakeup_domains():
    tx.FlushRequest(level=1, robIdx_flag=1, robIdx_value=0x10, robIdx_isFormer=0)
    with pytest.raises(tx.TransactionError):
        tx.FlushRequest(level=2, robIdx_flag=0, robIdx_value=0, robIdx_isFormer=0)

    tx.Response(channel="is0", success=1)
    with pytest.raises(tx.TransactionError):
        tx.Response(channel="is9", success=1)
    with pytest.raises(tx.TransactionError):
        tx.Response(channel="ex0", success=1, fail=1)
    with pytest.raises(tx.TransactionError):
        tx.Response(channel="ex0", srcCancel=(0, 2, 0))

    tx.BusyTableRead(value=0xFFF)
    with pytest.raises(tx.TransactionError):
        tx.BusyTableRead(value=0x1000)

    tx.WakeupEvent(kind="m4", index=6, wen=1, pdest=3, isLoad=1)
    with pytest.raises(tx.TransactionError):
        tx.WakeupEvent(kind="m8", index=0)
    with pytest.raises(tx.TransactionError):
        tx.WakeupEvent(kind="m2", index=7)
    overlay = tx.WakeupEvent(kind="m2", index=2, wen=1, pdest=5).to_wakeup_override()
    assert overlay["wakeup"]["m2"][2] == {
        "wen": 1,
        "pdest": 5,
        "loadDependency": [0, 0, 0],
    }
    assert overlay["wakeup"]["m2"][0] == {}


def test_offer_accept_suppression_and_finish_accounting():
    first = tx.EnqRequest.minimal(robIdx_value=1)
    second = tx.EnqRequest.minimal(robIdx_value=2)

    offer = tx.contract_accepts([first, second], flush=None)
    assert [accept.index for accept in offer.accepted] == [0, 1]
    assert not offer.suppressed

    flush = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=0, robIdx_isFormer=0)
    suppressed = tx.contract_accepts([first], flush=flush)
    assert suppressed.accepted == ()
    assert suppressed.suppressed

    report = tx.FinishReport(accepted=3, completed=1, flushed=1)
    assert report.outstanding == 1
    assert not report.settled
    assert tx.FinishReport(accepted=2, completed=2).settled
    with pytest.raises(tx.TransactionError):
        tx.FinishReport(accepted=1, completed=1, flushed=1)
    assert tx.expected_valid_num(accepted=4, completed=1, flushed=2) == 1
    assert tx.RESET_STATUS == {
        "valid_num": 0,
        "can_accept": 1,
        "busytable_valid": 0,
    }
