"""Strict transaction API validation and minimal legal transaction self-checks.

These tests exercise only the transaction/domain boundary.  They never drive or
sample physical DUT pins directly and never advance the Execution clock.
"""

import pytest

from transactions import (
    CycleInput,
    ExpectedOutput,
    ForwardResponse,
    LoadTransaction,
    MASK64,
    MASK128,
    S1Meta,
    S2Response,
    S3Output,
)


@pytest.mark.selftest
def test_s1_meta_roundtrip_and_unknown_missing_field_rejection():
    meta = S1Meta(
        bank_offset=0xA,
        fu_op_type=0x706,
        fp_wen=True,
        is_nc_replay=True,
        is_mmio_replay=False,
        is_unalign_head=True,
        valid=True,
        scenario="S-DOMAIN-LEGAL",
    )
    assert S1Meta.from_snapshot(meta.drive_value()) == meta

    missing_top = meta.drive_value()
    del missing_top["valid"]
    with pytest.raises(ValueError, match="missing field.*valid"):
        S1Meta.from_snapshot(missing_top)

    extra_top = meta.drive_value()
    extra_top["unexpected"] = 1
    with pytest.raises(ValueError, match="unknown field.*unexpected"):
        S1Meta.from_snapshot(extra_top)

    missing_bits = meta.drive_value()
    del missing_bits["bits"]["fp_wen"]
    with pytest.raises(ValueError, match="missing field.*fp_wen"):
        S1Meta.from_snapshot(missing_bits)

    extra_bits = meta.drive_value()
    extra_bits["bits"]["extra_bit"] = 0
    with pytest.raises(ValueError, match="unknown field.*extra_bit"):
        S1Meta.from_snapshot(extra_bits)

    bad_valid = meta.drive_value()
    bad_valid["valid"] = 2
    with pytest.raises(ValueError, match="valid out of range"):
        S1Meta.from_snapshot(bad_valid)

    bad_meta = meta.drive_value()
    bad_meta["bits"]["bank_offset"] = True
    with pytest.raises(TypeError, match="bank_offset must be an integer"):
        S1Meta.from_snapshot(bad_meta)

    with pytest.raises(ValueError, match="bank_offset out of range"):
        S1Meta(bank_offset=16, fu_op_type=0x06)
    with pytest.raises(ValueError, match="fu_op_type out of range"):
        S1Meta(bank_offset=0, fu_op_type=0x1000)
    with pytest.raises(TypeError, match="must be a bool"):
        S1Meta(bank_offset=0, fu_op_type=0x06, fp_wen=1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="unexpected"):
        S1Meta(bank_offset=0, fu_op_type=0x06, unexpected=1)  # type: ignore[call-arg]


@pytest.mark.selftest
def test_s2_response_roundtrip_and_field_domain_validation():
    sq = ForwardResponse.from_bytes(
        mask=0x0003, data=bytes(range(16))
    )
    response = S2Response(
        sq=sq,
        sbuffer=ForwardResponse(mask=0xF000, data=(1 << 128) - 1),
        uncache=ForwardResponse(mask=0x00F0, data=0x123456789ABCDEF0FEDCBA9876543210),
        mshr=ForwardResponse(mask=0x0001, data=0x11111111111111111111111111111111),
        tld_valid=True,
        tld_data=0x0102030405060708090A0B0C0D0E0F10,
        uncache_bypass=0xAAAABBBBCCCCDDDDEEEEFFFF00001111,
        dcache=0x112233445566778899AABBCCDDEEFF00,
    )
    assert S2Response.from_snapshot(response.drive_value()) == response

    missing = response.drive_value()
    del missing["raw_data"]["dcache"]
    with pytest.raises(ValueError, match="missing field.*dcache"):
        S2Response.from_snapshot(missing)

    extra = response.drive_value()
    extra["forward"]["bogus"] = {"mask": [0] * 16, "data": [0] * 16}
    with pytest.raises(ValueError, match="unknown field.*bogus"):
        S2Response.from_snapshot(extra)

    bad_mask = response.drive_value()
    bad_mask["forward"]["sq"]["mask"] = list(bad_mask["forward"]["sq"]["mask"])
    bad_mask["forward"]["sq"]["mask"][0] = 2
    with pytest.raises(ValueError, match="out of range"):
        S2Response.from_snapshot(bad_mask)

    bad_byte = response.drive_value()
    bad_byte["forward"]["sq"]["data"] = list(bad_byte["forward"]["sq"]["data"])
    bad_byte["forward"]["sq"]["data"][15] = 256
    with pytest.raises(ValueError, match="out of range"):
        S2Response.from_snapshot(bad_byte)

    short_data = response.drive_value()
    short_data["tld"]["data"] = list(short_data["tld"]["data"][:15])
    with pytest.raises(ValueError, match="16 elements"):
        S2Response.from_snapshot(short_data)

    bad_tld_valid = response.drive_value()
    bad_tld_valid["tld"]["valid"] = 2
    with pytest.raises(ValueError, match="tld_valid out of range"):
        S2Response.from_snapshot(bad_tld_valid)

    with pytest.raises(ValueError, match="forward mask out of range"):
        ForwardResponse(mask=1 << 16, data=0)
    with pytest.raises(ValueError, match="forward data out of range"):
        ForwardResponse(mask=0, data=1 << 128)
    with pytest.raises(ValueError, match="uncache_bypass out of range"):
        S2Response(uncache_bypass=1 << 128)
    with pytest.raises(TypeError, match="sq must be ForwardResponse"):
        S2Response(sq={"mask": 0, "data": 0})  # type: ignore[arg-type]


@pytest.mark.selftest
def test_s3_cycle_and_transaction_snapshot_validation():
    legal_meta = S1Meta(bank_offset=0, fu_op_type=0x06)
    legal_response = S2Response(dcache=0x112233445566778899AABBCCDDEEFF00)
    cycle = CycleInput(s1_meta=legal_meta, s2_response=legal_response)
    transaction = LoadTransaction(legal_meta, legal_response)
    assert transaction.meta == legal_meta
    assert transaction.response == legal_response

    with pytest.raises(ValueError, match="valid=True"):
        LoadTransaction(S1Meta.idle(), legal_response)
    with pytest.raises(TypeError, match="s1_meta must be S1Meta"):
        CycleInput(s1_meta={"valid": 1})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="S1Meta"):
        CycleInput(s1_meta=S1Meta.idle().drive_value())  # type: ignore[arg-type]

    output = S3Output(shift_data=MASK128, shift_and_ext_data=MASK64)
    snapshot = {
        "shift_data": output.shift_data,
        "shift_and_ext_data": output.shift_and_ext_data,
    }
    assert S3Output.from_snapshot(snapshot) == output

    missing = dict(snapshot)
    del missing["shift_data"]
    with pytest.raises(ValueError, match="missing field.*shift_data"):
        S3Output.from_snapshot(missing)

    extra = dict(snapshot)
    extra["internal_debug"] = 0
    with pytest.raises(ValueError, match="unknown field.*internal_debug"):
        S3Output.from_snapshot(extra)

    out_of_range = dict(snapshot)
    out_of_range["shift_data"] = 1 << 128
    with pytest.raises(ValueError, match="shift_data out of range"):
        S3Output.from_snapshot(out_of_range)

    assert ExpectedOutput(shift_data=0, shift_and_ext_data=0).shift_data == 0


@pytest.mark.selftest
def test_minimal_legal_transaction_and_independent_fixed_expected():
    """Document the minimal API transaction and a non-RTL fixed expectation.

    Verification spec S-DOMAIN-LEGAL / S-SHIFT-OFFSETS / S-EXT-PASS64:
    non-tail bankOffset=0, fuOpType=0x06 (64-bit pass-through), rawData-only
    selects dcache.  The expected values are a fixed arithmetic answer from the
    public inputs, not read from the DUT or generated from actual outputs.
    """
    meta = S1Meta(
        bank_offset=0,
        fu_op_type=0x06,
        fp_wen=False,
        is_nc_replay=False,
        is_mmio_replay=False,
        is_unalign_head=False,
        valid=True,
    )
    response = S2Response(dcache=0x112233445566778899AABBCCDDEEFF00)
    transaction = LoadTransaction(meta, response)
    assert transaction.meta.valid is True
    assert meta.is_nc_replay is False and meta.is_mmio_replay is False
    assert meta.is_unalign_head is False
    assert response.sq.mask == 0 and response.sbuffer.mask == 0
    assert response.uncache.mask == 0 and response.mshr.mask == 0
    assert response.tld_valid is False

    # Independent fixed answer for this minimal legal transaction.
    expected = ExpectedOutput(
        shift_data=0x112233445566778899AABBCCDDEEFF00,
        shift_and_ext_data=0x000000000000000099AABBCCDDEEFF00,
    )
    assert expected.shift_data == response.dcache
    assert expected.shift_and_ext_data == (response.dcache & MASK64)
    assert expected.shift_and_ext_data >> 64 == 0
