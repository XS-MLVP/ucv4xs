"""Environment negative controls: one injected error at a time.

Each case feeds a complete legal load transaction as immutable CycleSnapshots
into the independent checker, mutates exactly one field or obligation, and
asserts the mismatch is reported at the intended checkpoint.  The caught
mismatch is the expected outcome, so the self-check node itself PASSes.
"""

from dataclasses import replace

import pytest

from checker import UncacheChecker
from transactions import CycleSnapshot, ForwardSample, XRD


def _forward_zero() -> tuple[ForwardSample, ...]:
    sample = ForwardSample(
        s0_valid=0,
        s0_vaddr=0,
        s1_paddr=0,
        s1_kill=0,
        s2_valid=0,
        forward_mask=0,
        forward_data=(0,) * 16,
        match_invalid=0,
    )
    return (sample, sample, sample)


BASE = CycleSnapshot(
    tick=0,
    reset=0,
    enable_outstanding=0,
    flush_valid=0,
    flush_empty=1,
    lsq_req_valid=0,
    lsq_req_ready=0,
    lsq_req_cmd=0,
    lsq_req_addr=0,
    lsq_req_vaddr=0,
    lsq_req_data=0,
    lsq_req_mask=0xFF,
    lsq_req_id=0,
    lsq_req_nc=1,
    lsq_req_mm=0,
    idresp_valid=0,
    idresp_mid=0,
    idresp_sid=0,
    idresp_is2lq=0,
    resp_valid=0,
    resp_ready=0,
    resp_data=0,
    resp_id=0,
    resp_is2lq=0,
    resp_error=0,
    resp_nderr=0,
    tl_a_ready=0,
    tl_a_valid=0,
    tl_a_opcode=0,
    tl_a_size=0,
    tl_a_source=0,
    tl_a_address=0,
    tl_a_nc=0,
    tl_a_mm=0,
    tl_a_mask=0,
    tl_a_data=0,
    tl_d_valid=0,
    tl_d_source=0,
    tl_d_denied=0,
    tl_d_data=0,
    tl_d_corrupt=0,
    forward=_forward_zero(),
    wfi_req=0,
    wfi_safe=0,
    reri_valid=0,
    reri_error_paddr=0,
    reri_severity=0,
    reri_error_source=0,
)


def legal_sequence() -> list[CycleSnapshot]:
    """Return the legal pre-edge snapshot sequence for one full load."""

    return [
        replace(BASE, tick=0, reset=1),
        replace(
            BASE,
            tick=1,
            lsq_req_valid=1,
            lsq_req_ready=1,
            lsq_req_cmd=XRD,
            lsq_req_addr=0x1000,
            lsq_req_vaddr=0x1000,
            lsq_req_data=0x1122334455667788,
            lsq_req_mask=0xFF,
            lsq_req_id=7,
            lsq_req_nc=1,
            lsq_req_mm=0,
        ),
        replace(
            BASE,
            tick=2,
            flush_empty=0,
            idresp_valid=1,
            idresp_mid=7,
            idresp_sid=0,
            idresp_is2lq=1,
            tl_a_valid=1,
            tl_a_ready=1,
            tl_a_opcode=4,
            tl_a_size=3,
            tl_a_source=0,
            tl_a_address=0x1000,
            tl_a_nc=1,
            tl_a_mm=0,
            tl_a_mask=0xFF,
            tl_a_data=0,
        ),
        replace(
            BASE,
            tick=3,
            flush_empty=0,
            tl_d_valid=1,
            tl_d_source=0,
            tl_d_denied=0,
            tl_d_data=0xCAFEBABE,
            tl_d_corrupt=0,
        ),
        replace(
            BASE,
            tick=4,
            flush_empty=0,
            resp_valid=1,
            resp_ready=1,
            resp_data=0xCAFEBABE,
            resp_id=0,
            resp_is2lq=1,
            resp_error=0,
            resp_nderr=0,
        ),
        replace(BASE, tick=5, flush_empty=1),
    ]


def _check_sequence(sequence: list[CycleSnapshot]) -> None:
    checker = UncacheChecker()
    for snapshot in sequence:
        checker.on_snapshot(snapshot)
    checker.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_control_positive_sequence_passes():
    _check_sequence(legal_sequence())


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_wrong_field_tl_a_mask():
    sequence = legal_sequence()
    sequence[2] = replace(sequence[2], tl_a_mask=0x0F)
    with pytest.raises(AssertionError) as excinfo:
        _check_sequence(sequence)
    assert "tl_a_mask" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_wrong_identity_idresp_mid():
    sequence = legal_sequence()
    sequence[2] = replace(sequence[2], idresp_mid=8)
    with pytest.raises(AssertionError) as excinfo:
        _check_sequence(sequence)
    assert "idresp_mid" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_wrong_resp_data():
    sequence = legal_sequence()
    sequence[4] = replace(sequence[4], resp_data=0xDEADBEEF)
    with pytest.raises(AssertionError) as excinfo:
        _check_sequence(sequence)
    assert "resp_data" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_missing_response_obligation():
    sequence = legal_sequence()[:4]  # D completed, no LSQ response consumed
    checker = UncacheChecker()
    for snapshot in sequence:
        checker.on_snapshot(snapshot)
    with pytest.raises(AssertionError) as excinfo:
        checker.finish()
    assert "entries_empty" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_duplicate_response():
    sequence = legal_sequence()
    sequence.append(replace(sequence[4], tick=5, flush_empty=1))
    with pytest.raises(AssertionError) as excinfo:
        _check_sequence(sequence)
    assert "resp_entry_exists" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_zero_accept_idresp():
    sequence = legal_sequence()
    sequence[1] = replace(sequence[1], lsq_req_ready=0)
    with pytest.raises(AssertionError) as excinfo:
        _check_sequence(sequence)
    assert "unexpected_idresp" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_accepted_not_complete():
    sequence = legal_sequence()[:3]  # accepted and issued, no D response
    checker = UncacheChecker()
    for snapshot in sequence:
        checker.on_snapshot(snapshot)
    with pytest.raises(AssertionError) as excinfo:
        checker.finish()
    assert "entries_empty" in str(excinfo.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_negative_duplicate_idresp():
    sequence = legal_sequence()[:3]
    duplicate = replace(sequence[2], tick=3, tl_a_valid=0)
    sequence.append(duplicate)
    with pytest.raises(AssertionError) as excinfo:
        _check_sequence(sequence)
    assert "unexpected_idresp" in str(excinfo.value)
