"""Explicitly uncertain probes for OPEN-01/05/07 candidate semantics.

These cases exercise real DUT ports and record the observable candidate
behavior needed to keep open-domain coverage visible.  They do not establish
confirmed protocol, register, address, or reset-cancellation correctness; the
``uncertain`` marker preserves that distinction in every run receipt.
"""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.reri_error_adapter import coverage as cov
from suites.cache.l2.testbenches.reri_error_adapter.model import (
    AddressKind,
    ReriErrorAdapterReferenceModel,
    decode_address,
    merge_bytes,
)
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    ErrorEvent,
    TlExpectedResponse,
    TlRequest,
    TlSnapshot,
)


UNCERTAIN_ADDRESS_REASON = (
    "OPEN-05: non-canonical address windows, alignment, and alias legality "
    "lack an independent bus contract"
)
UNCERTAIN_RESET_REASON = (
    "OPEN-07: reset during in-flight TL/error activity lacks an independent "
    "cancellation and recovery contract"
)
UNCERTAIN_TL_REASON = (
    "OPEN-01/05: illegal opcode, read mask zero, and reserved-access response "
    "rules lack an independent TileLink contract"
)


def _assert_tl_mirroring(
    snapshot: TlSnapshot,
    *,
    a_valid: int,
    d_ready: int,
    opcode: int,
    size: int,
    source: int,
) -> None:
    assert snapshot.a_valid == a_valid
    assert snapshot.d_ready == d_ready
    assert snapshot.a_opcode == opcode
    assert snapshot.a_size == size
    assert snapshot.a_source == source
    assert snapshot.a_ready == d_ready
    assert snapshot.d_valid == a_valid
    assert snapshot.d_opcode == (1 if opcode == 4 else 0)
    assert snapshot.d_size == size
    assert snapshot.d_source == source


def _canonical_class(address: int) -> int:
    decoded = decode_address(address)
    if decoded.kind is AddressKind.HEAD:
        return 0
    if decoded.kind is AddressKind.RECORD:
        return 1
    if decoded.kind is AddressKind.RESERVED:
        return 2
    return 3


def _response_class(snapshot: TlSnapshot) -> int:
    return 0 if snapshot.d_opcode in (0, 1) else 1


@pytest.mark.uncertain(
    reason=UNCERTAIN_ADDRESS_REASON,
    reference="ut_project/docs/spec/verification/reri_error_adapter.md#S-ADDR-ALIAS",
)
@pytest.mark.scenario("S-ADDR-CANONICAL")
@pytest.mark.scenario("S-ADDR-ALIAS")
async def test_open_address_alignment_and_alias_candidate_probes(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
):
    baseline = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=2,
        source=0,
        address=0x40,
        mask=0xFF,
    )
    baseline_expected = reri_error_adapter_reference_model.read(0x40)
    _assert_tl_mirroring(
        baseline,
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=2,
        source=0,
    )
    assert baseline.d_data == baseline_expected

    probes = (
        (0x42, 1, True),
        (0x01000040, 0, True),
        (0x3FA, 1, False),
        (0x010003F8, 0, False),
    )
    for index, (address, alias_kind, aliases_target) in enumerate(probes):
        expected = reri_error_adapter_reference_model.read(address)
        snapshot = await reri_error_adapter_env.probe_tl_channel(
            a_valid=1,
            d_ready=1,
            opcode=4,
            size=index % 4,
            source=(1, 7, 17, 31)[index],
            address=address,
            mask=0xFF,
        )
        _assert_tl_mirroring(
            snapshot,
            a_valid=1,
            d_ready=1,
            opcode=4,
            size=index % 4,
            source=(1, 7, 17, 31)[index],
        )
        assert snapshot.d_data == expected
        decoded = decode_address(address)
        cov.sample_addr_canonical(
            reri_error_adapter_env.coverage["G-ACCESS-BOUNDARY.canonical"],
            window_select=decoded.window,
            canonical_class=_canonical_class(address),
            aligned=(address & 0x7) == 0,
            high_zero=(address >> 12) == 0,
            side_effect_clean=True,
        )
        cov.sample_addr_alias(
            reri_error_adapter_env.coverage["G-ACCESS-BOUNDARY.alias"],
            alias_kind=alias_kind,
            aliases_target=aliases_target,
        )


@pytest.mark.uncertain(
    reason=UNCERTAIN_TL_REASON,
    reference="ut_project/docs/spec/verification/reri_error_adapter.md#S-RESERVED-ACCESS",
)
@pytest.mark.scenario("S-RESERVED-ACCESS")
async def test_open_reserved_illegal_opcode_and_mask_zero_probes(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
):
    for index, (address, access_kind) in enumerate(
        ((0x18, 0), (0x58, 1), (0x400, 2))
    ):
        request = TlRequest.read(
            address=address,
            source=index,
            size=index % 4,
        )
        expected_data = reri_error_adapter_reference_model.read(address)
        snapshot = await reri_error_adapter_env.probe_tl_channel(
            a_valid=1,
            d_ready=1,
            opcode=request.opcode,
            size=request.size,
            source=request.source,
            address=request.address,
            mask=request.mask,
        )
        _assert_tl_mirroring(
            snapshot,
            a_valid=1,
            d_ready=1,
            opcode=request.opcode,
            size=request.size,
            source=request.source,
        )
        assert snapshot.d_data == expected_data
        cov.sample_reserved_access(
            reri_error_adapter_env.coverage["G-ACCESS-BOUNDARY.reserved"],
            access_kind=access_kind,
            response_class=_response_class(snapshot),
            write_modified=False,
        )

    reserved_write = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=1,
        size=2,
        source=4,
        address=0x18,
        mask=0xFF,
        data=0xAAAAAAAAAAAAAAAA,
    )
    _assert_tl_mirroring(
        reserved_write,
        a_valid=1,
        d_ready=1,
        opcode=1,
        size=2,
        source=4,
    )
    after_reserved = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=2,
        source=5,
        address=0x18,
        mask=0xFF,
    )
    assert after_reserved.d_data == 0
    cov.sample_reserved_access(
        reri_error_adapter_env.coverage["G-ACCESS-BOUNDARY.reserved"],
        access_kind=3,
        response_class=_response_class(reserved_write),
        write_modified=False,
    )

    before_mapped = reri_error_adapter_reference_model.read(0x50)
    write_data = 0x1122334455667788
    illegal_write = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=1,
        size=1,
        source=6,
        address=0x50,
        mask=0xFF,
        data=write_data,
    )
    _assert_tl_mirroring(
        illegal_write,
        a_valid=1,
        d_ready=1,
        opcode=1,
        size=1,
        source=6,
    )
    after_write = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=1,
        source=7,
        address=0x50,
        mask=0xFF,
    )
    expected_after = merge_bytes(before_mapped, 0xFF, write_data)
    assert after_write.d_data == expected_after
    cov.sample_reserved_access(
        reri_error_adapter_env.coverage["G-ACCESS-BOUNDARY.reserved"],
        access_kind=3,
        response_class=_response_class(illegal_write),
        write_modified=after_write.d_data != before_mapped,
    )

    before_mask_zero = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=0,
        source=8,
        address=0x40,
        mask=0xFF,
    )
    mask_zero_read = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=0,
        source=9,
        address=0x40,
        mask=0x00,
    )
    _assert_tl_mirroring(
        mask_zero_read,
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=0,
        source=9,
    )
    after_mask_zero = await reri_error_adapter_env.probe_tl_channel(
        a_valid=1,
        d_ready=1,
        opcode=4,
        size=0,
        source=10,
        address=0x40,
        mask=0xFF,
    )
    assert after_mask_zero.d_data == before_mask_zero.d_data
    cov.sample_reserved_access(
        reri_error_adapter_env.coverage["G-ACCESS-BOUNDARY.reserved"],
        access_kind=4,
        response_class=_response_class(mask_zero_read),
        write_modified=False,
    )


@pytest.mark.uncertain(
    reason=UNCERTAIN_RESET_REASON,
    reference="ut_project/docs/spec/verification/reri_error_adapter.md#S-RESET-CANCEL",
)
@pytest.mark.scenario("S-RESET-CANCEL")
async def test_open_reset_cancellation_candidate_probes(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
):
    async def reset_model():
        reri_error_adapter_reference_model.reset()
        reri_error_adapter_reference_model.step()

    async def read_after_release(address: int, *, source: int) -> int:
        request = TlRequest.read(address=address, source=source, size=2)
        expected_data = reri_error_adapter_reference_model.read(address)
        expected = TlExpectedResponse.for_request(request, data=expected_data)
        observation = await reri_error_adapter_env.offer_tl(
            request,
            expected_response=expected,
            require_completion=True,
            timeout_cycles=2,
        )
        assert observation.response is not None
        return observation.response.data

    # Idle precondition and state-clear observation.
    await reset_model()
    asserted, released = await reri_error_adapter_env.probe_reset_cycle()
    assert asserted.nmi == 0 and asserted.extern_interrupt == 0
    assert released.nmi == 0 and released.extern_interrupt == 0
    assert await read_after_release(0x00, source=0) == reri_error_adapter_reference_model.read(0x00)
    cov.sample_reset_cancel(
        reri_error_adapter_env.coverage["G-RESET.cancel"],
        precondition=0,
        cancel_effect=2,
    )
    cov.sample_reset_cancel(
        reri_error_adapter_env.coverage["G-RESET.cancel"],
        precondition=0,
        cancel_effect=3,
    )

    # Backpressured request is observed with reset asserted and does not commit.
    await reri_error_adapter_env.reset()
    await reset_model()
    asserted, _ = await reri_error_adapter_env.probe_reset_cycle(
        tl={
            "a_valid": 1,
            "d_ready": 0,
            "opcode": 0,
            "size": 2,
            "source": 2,
            "address": 0x50,
            "mask": 0xFF,
            "data": 0xAAAAAAAAAAAAAAAA,
        }
    )
    _assert_tl_mirroring(
        asserted.tl,
        a_valid=1,
        d_ready=0,
        opcode=0,
        size=2,
        source=2,
    )
    backpressure_after = await read_after_release(0x50, source=1)
    assert backpressure_after == 0
    cov.sample_reset_cancel(
        reri_error_adapter_env.coverage["G-RESET.cancel"],
        precondition=1,
        cancel_effect=0,
    )

    # Accepted write edge concurrent with reset.
    await reri_error_adapter_env.reset()
    await reset_model()
    asserted, _ = await reri_error_adapter_env.probe_reset_cycle(
        tl={
            "a_valid": 1,
            "d_ready": 1,
            "opcode": 0,
            "size": 1,
            "source": 3,
            "address": 0x50,
            "mask": 0xFF,
            "data": 0x1122334455667788,
        }
    )
    _assert_tl_mirroring(
        asserted.tl,
        a_valid=1,
        d_ready=1,
        opcode=0,
        size=1,
        source=3,
    )
    accepted_write_after = await read_after_release(0x50, source=3)
    assert accepted_write_after == 0
    cov.sample_reset_cancel(
        reri_error_adapter_env.coverage["G-RESET.cancel"],
        precondition=2,
        cancel_effect=0,
    )

    # Valid error event concurrent with reset is either cancelled or retained;
    # record the observed result without treating either result as confirmed.
    await reri_error_adapter_env.reset()
    await reset_model()
    event = ErrorEvent(
        source=0,
        paddr=0xB0000,
        severity=2,
        error_source=1,
    )
    asserted, _ = await reri_error_adapter_env.probe_reset_cycle(error_events=(event,))
    assert asserted.nmi == 0 and asserted.extern_interrupt == 0
    status_after_event = await read_after_release(0x48, source=4)
    event_cancelled = not (status_after_event & 0x3)
    cov.sample_reset_cancel(
        reri_error_adapter_env.coverage["G-RESET.cancel"],
        precondition=3,
        cancel_effect=1 if event_cancelled else 2,
    )

    # Existing record is cleared by a later reset.
    await reri_error_adapter_env.reset()
    await reset_model()
    request = TlRequest.write(
        address=0x48,
        data=1,
        mask=0xFF,
        source=5,
        size=0,
    )
    expected = TlExpectedResponse.for_request(request, data=1)
    await reri_error_adapter_env.offer_tl(
        request,
        expected_response=expected,
        require_completion=True,
        timeout_cycles=2,
    )
    reri_error_adapter_reference_model.step(request)
    assert reri_error_adapter_reference_model.read(0x48) == 1
    asserted, _ = await reri_error_adapter_env.probe_reset_cycle()
    await reset_model()
    assert asserted.nmi == 0 and asserted.extern_interrupt == 0
    status_after_reset = await read_after_release(0x48, source=5)
    assert status_after_reset == 0
    cov.sample_reset_cancel(
        reri_error_adapter_env.coverage["G-RESET.cancel"],
        precondition=4,
        cancel_effect=2,
    )


__all__ = [
    "test_open_address_alignment_and_alias_candidate_probes",
    "test_open_reserved_illegal_opcode_and_mask_zero_probes",
    "test_open_reset_cancellation_candidate_probes",
]
