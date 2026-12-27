"""Executable templates for active reri_error_adapter verification scenarios.

Each entry maps one active scenario to the real DUT environment and the isolated
reference model.  The templates are intentionally incomplete for this stage:
they perform a representative legal stimulus, derive expected values without
reading the live DUT, observe the actual receiver/status path, and seal the
transaction ledger before failing with an explicit placeholder.  They are not
DUT functional evidence until the placeholder is removed and the full scenario
history is implemented and executed.
"""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.reri_error_adapter import coverage as cov
from suites.cache.l2.testbenches.reri_error_adapter.model import (
    AddressKind,
    CONTROL_CECE,
    CONTROL_CES_SHIFT,
    CONTROL_ELSE,
    CONTROL_UECS_SHIFT,
    CONTROL_UEDS_SHIFT,
    RECORD_BASES,
    RECORD_OFFSETS,
    ReriErrorAdapterReferenceModel,
    STATUS_CECO,
    STATUS_CE,
    STATUS_CEC_SHIFT,
    STATUS_MO,
    STATUS_RDIP,
    STATUS_UEC,
    STATUS_UED,
    decode_address,
    routed_slot,
)
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    ErrorEvent,
    TlExpectedResponse,
    TlRequest,
    TlTransactionPhase,
)


def _decode_address_class(address: int) -> int:
    decoded = decode_address(address)
    if decoded.window != 0:
        return cov.ADDR_WINDOW_OUTSIDE
    if decoded.kind is AddressKind.HEAD:
        return cov.ADDR_HEAD
    if decoded.kind is AddressKind.RESERVED:
        return cov.ADDR_RESERVED_HEAD_WINDOW
    if decoded.kind is AddressKind.RECORD:
        return {
            0: cov.ADDR_CONTROL,
            8: cov.ADDR_STATUS,
            16: cov.ADDR_ADDRESS,
            24: cov.ADDR_RESERVED_18,
            32: cov.ADDR_RESERVED_20,
            40: cov.ADDR_TIMESTAMP,
        }[decoded.offset]
    if 8 <= decoded.word_index < 64:
        return cov.ADDR_RESERVED_SLOT_TAIL
    return cov.ADDR_UNMAPPED


def _record_slot_class(address: int) -> int:
    decoded = decode_address(address)
    return decoded.slot if decoded.slot is not None else 8


def _write_target_class(address: int) -> int:
    decoded = decode_address(address)
    if decoded.kind is AddressKind.RECORD:
        return {
            0: 0,
            8: 1,
            16: 2,
            24: 4,
            32: 4,
            40: 3,
        }.get(decoded.offset, 5)
    if decoded.kind is AddressKind.RESERVED:
        return 4
    return 5


def _csr_map_access_class(address: int, *, write: bool) -> int:
    decoded = decode_address(address)
    if decoded.kind is AddressKind.HEAD:
        return 1 if write else 0
    if decoded.kind is AddressKind.RECORD:
        return 3 if write else 2
    if decoded.kind is AddressKind.RESERVED:
        return 5 if write else 4
    return 7 if write else 6


def _csr_map_offset_class(address: int) -> int:
    decoded = decode_address(address)
    if decoded.kind is not AddressKind.RECORD:
        return 6
    return {0: 0, 8: 1, 16: 2, 24: 3, 32: 4, 40: 5}[decoded.offset]


def _sample_tl_snapshot(
    reri_error_adapter_env,
    snapshot,
    *,
    request_kind: int,
) -> None:
    cov.sample_tl_channel(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.channel"],
        a_valid=snapshot.a_valid,
        d_ready=snapshot.d_ready,
        request_kind=request_kind,
        d_valid=snapshot.d_valid,
        response_opcode=snapshot.d_opcode,
        size=snapshot.d_size,
        source=snapshot.d_source,
        response_count=int(snapshot.d_valid),
    )


def _sample_tl_request(reri_error_adapter_env, request: TlRequest, observation) -> None:
    _sample_tl_snapshot(
        reri_error_adapter_env,
        observation.snapshot,
        request_kind=0 if request.is_read else 1,
    )
    decoded = decode_address(request.address)
    cov.sample_tl_decode(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.decode"],
        address_class=_decode_address_class(request.address),
        window_select=decoded.window,
        record_slot=_record_slot_class(request.address),
        opcode_class=0 if request.is_read else 1,
    )


def _write_byte_effects(
    before: int,
    mask: int,
    after: int,
    *,
    accepted: bool,
) -> tuple[int, ...]:
    if not accepted:
        return (0,) if before == after else tuple()

    effects: list[int] = []
    if mask == 0 and before == after:
        effects.append(0)
    selected_changed = any(
        ((before >> (8 * byte)) & 0xFF) != ((after >> (8 * byte)) & 0xFF)
        for byte in range(8)
        if mask & (1 << byte)
    )
    if selected_changed:
        effects.append(1)
    unselected_preserved = all(
        ((before >> (8 * byte)) & 0xFF) == ((after >> (8 * byte)) & 0xFF)
        for byte in range(8)
        if not mask & (1 << byte)
    )
    if (mask != 0xFF) and unselected_preserved:
        effects.append(2)
    if not effects and before == after:
        effects.append(0)
    return tuple(effects)


def _sample_checked_write(
    reri_error_adapter_env,
    request: TlRequest,
    *,
    accepted: bool,
    before: int,
    after: int,
) -> None:
    cov.sample_tl_write(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.write"],
        mask=request.mask,
        write_target=_write_target_class(request.address),
        accepted=accepted,
        byte_effects=_write_byte_effects(
            before,
            request.mask,
            after,
            accepted=accepted,
        ),
    )


def _sample_csr_map_access(
    reri_error_adapter_env,
    address: int,
    *,
    write: bool,
    non_target_clean: bool,
) -> None:
    cov.sample_csr_map(
        reri_error_adapter_env.coverage["G-RECORD-CSR.map"],
        access_kind=_csr_map_access_class(address, write=write),
        record_slot=_record_slot_class(address),
        offset=_csr_map_offset_class(address),
        non_target_clean=non_target_clean,
    )


def _assert_settled(reri_error_adapter_env) -> None:
    status = reri_error_adapter_env.checker.finish()
    assert status.outstanding == 0
    assert status.completed == status.accepted
    assert status.responses_observed >= status.completed
    assert status.checked_responses == status.completed


@pytest.fixture(autouse=True)
def _align_reference_model_to_started_env(reri_error_adapter_env, reri_error_adapter_reference_model):
    """Match the isolated model to the timestamp phase left by env.start()."""

    reri_error_adapter_reference_model.step()
    reri_error_adapter_reference_model.step()
    return reri_error_adapter_reference_model


async def _offer_and_observe(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
    reri_error_adapter_model_checker,
    request: TlRequest,
    *,
    expect_accepted: bool = True,
):
    """Drive one real TL offer and compare it with the isolated model."""

    if expect_accepted:
        probe = ReriErrorAdapterReferenceModel()
        probe.load_state(reri_error_adapter_reference_model.state)
        probe_prediction = probe.step(request)
        expected_data = probe_prediction.response_data
        assert expected_data is not None
        expected_response = TlExpectedResponse.for_request(
            request,
            data=expected_data,
        )
    else:
        expected_data = None
        expected_response = None

    observation = await reri_error_adapter_env.offer_tl(
        request,
        expected_response=expected_response,
        require_completion=expect_accepted,
        timeout_cycles=4,
    )
    assert observation.offered
    assert observation.accepted is expect_accepted
    assert observation.response_observed
    assert observation.completed is expect_accepted
    assert observation.settled
    assert observation.response is not None
    if expect_accepted:
        assert observation.phase is TlTransactionPhase.COMPLETED
        assert observation.completed_response == observation.response
        if request.is_read:
            assert observation.response.data == expected_data
    else:
        assert observation.phase is TlTransactionPhase.OFFERED

    prediction = reri_error_adapter_model_checker.observe(reri_error_adapter_env.history[-1], request=request)
    assert prediction.accepted is expect_accepted
    assert prediction.completed is expect_accepted
    if request.is_read and expected_data is not None:
        assert prediction.response_data == expected_data
    _sample_tl_request(reri_error_adapter_env, request, observation)
    return observation, prediction, expected_data


async def _read_and_observe(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
    reri_error_adapter_model_checker,
    address: int,
    *,
    source: int,
    size: int = 2,
):
    request = TlRequest.read(address=address, source=source, size=size)
    return await _offer_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        request,
    )


async def _write_and_observe(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
    reri_error_adapter_model_checker,
    address: int,
    data: int,
    *,
    mask: int = 0xFF,
    source: int = 0,
    size: int = 2,
):
    request = TlRequest.write(
        address=address,
        data=data,
        mask=mask,
        source=source,
        size=size,
    )
    return await _offer_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        request,
    )


async def _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, *, cycles: int = 1):
    snapshots = await reri_error_adapter_env.idle(cycles=cycles)
    predictions = []
    for snapshot in snapshots:
        prediction = reri_error_adapter_model_checker.observe(snapshot)
        assert prediction.request is None
        predictions.append(prediction)
        _sample_tl_snapshot(
            reri_error_adapter_env,
            snapshot.tl,
            request_kind=0 if snapshot.tl.a_opcode == 4 else 1,
        )
    return snapshots, predictions


async def _reset_and_observe(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
    *,
    assert_cycles: int = 1,
):
    snapshots = await reri_error_adapter_env.reset(assert_cycles=assert_cycles)
    reri_error_adapter_reference_model.reset()
    # The assert edge clears the counter and the release edge increments it.
    reri_error_adapter_reference_model.step()
    assert reri_error_adapter_reference_model.state.timestamp_counter == 1
    assert all(snapshot.nmi == 0 for snapshot in snapshots)
    assert all(snapshot.extern_interrupt == 0 for snapshot in snapshots)
    return snapshots


async def _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, events):
    planned = tuple(events)
    snapshot = await reri_error_adapter_env.pulse_errors(planned, timeout_cycles=4)
    prediction = reri_error_adapter_model_checker.observe(snapshot, error_events=planned)
    assert prediction.request is None
    return snapshot, prediction


async def _read_all_statuses(
    reri_error_adapter_env,
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
    reri_error_adapter_model_checker,
    *,
    source_base: int,
) -> tuple[int, ...]:
    values: list[int] = []
    for slot, base in enumerate(RECORD_BASES):
        observation, _, data = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            base + 0x08,
            source=(source_base + slot) % 32,
            size=slot % 4,
        )
        assert observation.response is not None
        values.append(data)
    return tuple(values)


@pytest.mark.scenario("S-TL-HANDSHAKE")
async def test_template_tl_valid_ready_read_write_matrix(reri_error_adapter_env):
    """S-TL-HANDSHAKE: compare all valid/ready and read/write combinations."""

    source_classes = (0, 1, 2, 31)
    for index, (a_valid, d_ready, opcode) in enumerate(
        (
            (0, 0, 0),
            (0, 0, 4),
            (0, 1, 0),
            (0, 1, 4),
            (1, 0, 0),
            (1, 0, 4),
            (1, 1, 0),
            (1, 1, 4),
        )
    ):
        size = index % 4
        source = source_classes[index % len(source_classes)]
        snapshot = await reri_error_adapter_env.probe_tl_channel(
            a_valid=a_valid,
            d_ready=d_ready,
            opcode=opcode,
            size=size,
            source=source,
            address=0x00,
            mask=0xFF if opcode == 4 else 0x00,
            data=0,
        )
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
        _sample_tl_snapshot(
            reri_error_adapter_env,
            snapshot,
            request_kind=0 if opcode == 4 else 1,
        )

    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-TL-BACKPRESSURE")
async def test_template_tl_backpressure_hold_release_and_idle(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-TL-BACKPRESSURE / R-TL-CHANNEL.

    Hold one complete write offer while ``d_ready=0``, release it on a later
    rising edge, then read the target back.  Expected acceptance and payload
    come from the isolated model history; completion requires no outstanding
    accepted request and no side effect from the unaccepted offer.
    """

    address = 0x50
    held_before = reri_error_adapter_reference_model.read(address)
    held = TlRequest.write(
        address=address,
        data=0x1122334455667788,
        mask=0xFF,
        source=9,
        size=2,
        d_ready=0,
    )
    held_observation, _, _ = await _offer_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        held,
        expect_accepted=False,
    )
    assert not held_observation.accepted
    assert not held_observation.completed

    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    held_readback, _, held_after = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        address,
        source=10,
        size=1,
    )
    assert held_readback.response is not None
    assert held_after == held_before
    _sample_checked_write(
        reri_error_adapter_env,
        held,
        accepted=False,
        before=held_before,
        after=held_after,
    )

    released = TlRequest.write(
        address=address,
        data=0x1122334455667788,
        mask=0xFF,
        source=10,
        size=2,
        d_ready=1,
    )
    accepted, _, expected_after = await _offer_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        released,
    )
    assert accepted.response is not None

    readback, _, _ = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        address,
        source=11,
    )
    assert readback.response is not None
    assert readback.response.data == expected_after

    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-TL-WRITE-MASK")
async def test_template_tl_all_byte_masks_and_readback(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-TL-WRITE-MASK: compare every declared mask against a readback."""

    all_ones = (1 << 64) - 1
    masks = (0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x55, 0xAA, 0xFF)
    source_classes = (0, 1, 2, 31)
    for index, mask in enumerate(masks):
        address = 0x50
        before = reri_error_adapter_reference_model.read(address)
        write_data = before ^ all_ones
        request = TlRequest.write(
            address=address,
            data=write_data,
            mask=mask,
            source=source_classes[index % len(source_classes)],
            size=index % 4,
        )
        write_observation, _, _ = await _offer_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            request,
        )
        read_observation, _, expected_after = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=(index + 11) % 32,
            size=(index + 1) % 4,
        )
        assert read_observation.response is not None
        assert read_observation.response.data == expected_after
        _sample_checked_write(
            reri_error_adapter_env,
            request,
            accepted=write_observation.accepted,
            before=before,
            after=read_observation.response.data,
        )

    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-TL-READ-MAP")
async def test_template_tl_read_map_mapped_reserved_and_outside_window(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-TL-READ-MAP / R-TL-DECODE.

    Read mapped head/record words plus reserved, unmapped, and outside-window
    controls.  The isolated decoder supplies every expected payload; every
    accepted read must complete once with mirrored identity and no side effect.
    """

    addresses = (0x00, 0x40, 0x48, 0x50, 0x68, 0x58, 0x70, 0x400)
    for source, address in enumerate(addresses):
        observation, _, expected_data = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=source,
            size=source % 4,
        )
        assert observation.response is not None
        assert observation.response.data == expected_data

    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-CSR-READ-MAP")
async def test_template_csr_read_map_full_record_and_boundary_traversal(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-CSR-READ-MAP / R-CSR-MAP.

    Traverse the three head words, all eight record slots and six candidate
    offsets, then reserved/unmapped/outside-window controls.  Expected values
    come from the isolated address map and every read is a real TL completion.
    """

    addresses = (
        (0x00, 0x08, 0x10)
        + tuple(
            base + offset
            for base in RECORD_BASES
            for offset in RECORD_OFFSETS
        )
        + (0x18, 0x70, 0x400)
    )
    for index, address in enumerate(addresses):
        observation, _, expected_data = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=index % 32,
            size=index % 4,
        )
        assert observation.response is not None
        assert observation.response.data == expected_data
        _sample_csr_map_access(
            reri_error_adapter_env,
            address,
            write=False,
            non_target_clean=True,
        )

    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-CSR-WRITE-MAP")
async def test_template_csr_write_map_targets_and_isolation_readback(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-CSR-WRITE-MAP / R-CSR-MAP.

    Write every candidate record offset plus head and unmatched addresses,
    then read each target and the head valid bitmap back.  The isolated model
    decides which writes persist; every accepted write must complete once.
    """

    all_ones = (1 << 64) - 1
    targets = (
        (0x00, 0x08, 0x10, 0x18, 0x70)
        + tuple(
            base + offset
            for base in RECORD_BASES
            for offset in RECORD_OFFSETS
        )
    )
    for index, address in enumerate(targets):
        decoded = decode_address(address)
        sentinel_slot = (decoded.slot + 1) % 8 if decoded.slot is not None else 0
        sentinel_address = RECORD_BASES[sentinel_slot] + 0x28
        sentinel_before_obs, _, sentinel_before = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            sentinel_address,
            source=(index + 3) % 32,
            size=(index + 1) % 4,
        )
        assert sentinel_before_obs.response is not None
        _sample_csr_map_access(
            reri_error_adapter_env,
            sentinel_address,
            write=False,
            non_target_clean=True,
        )

        data = (0x0102030405060708 * (index + 1)) & all_ones
        before_target = reri_error_adapter_reference_model.read(address)
        write_observation, _, _ = await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            data,
            mask=0xFF,
            source=index % 32,
            size=index % 4,
        )
        readback, _, _ = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=(index + 7) % 32,
            size=index % 4,
        )
        assert readback.response is not None
        sentinel_after_obs, _, sentinel_after = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            sentinel_address,
            source=(index + 13) % 32,
            size=(index + 2) % 4,
        )
        assert sentinel_after_obs.response is not None
        assert sentinel_after == sentinel_before
        _sample_csr_map_access(
            reri_error_adapter_env,
            address,
            write=True,
            non_target_clean=True,
        )
        _sample_csr_map_access(
            reri_error_adapter_env,
            address,
            write=False,
            non_target_clean=True,
        )
        _sample_checked_write(
            reri_error_adapter_env,
            write_observation.request,
            accepted=write_observation.accepted,
            before=before_target,
            after=readback.response.data,
        )

    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x10,
        source=31,
    )

    # A pending EID completes in slot 7 while two unrelated slot-0 Control
    # reads advance time.  The independently checked Status side effect proves
    # that the non-target slot changed during the map-access window.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        RECORD_BASES[7],
        2 << 32,
        mask=0x30,
        source=28,
    )
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        source=29,
    )
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        source=30,
    )
    _, _, completed_non_target_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        RECORD_BASES[7] + 0x08,
        source=31,
    )
    assert completed_non_target_status & STATUS_RDIP
    assert completed_non_target_status & 0x1
    _sample_csr_map_access(
        reri_error_adapter_env,
        0x40,
        write=False,
        non_target_clean=False,
    )

    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-CSR-CONTROL")
@pytest.mark.scenario("S-CSR-STATUS")
@pytest.mark.scenario("S-CSR-ADDR-TIME")
async def test_template_csr_control_fields_masks_and_event_side_effect(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-CSR-CONTROL/STATUS/ADDR-TIME: complete field-pattern-occupancy matrix.

    Candidate Control storage includes SRDP/SINV along with CUSTOM, EID and
    [7:0].  Every cell compares target readback and the command patterns also
    exercise the independently modeled RDIP/V side effect; the field contract
    remains open and the readback mismatch is retained as a real FAIL.
    """

    fields = (
        (0, 0x40),
        (1, 0x48),
        (2, 0x50),
        (3, 0x68),
    )
    patterns = (
        (0x0000000000000000, 0xFF),
        ((1 << 64) - 1, 0xFF),
        (1 << 17, 0xFF),
        (0x00F0000000000F00, 0xFF),
        (0x135400002468ACE0, 0xFF),
    )
    for field, address in fields:
        for pattern, (data, mask) in enumerate(patterns):
            for occupancy in (0, 1):
                await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
                if occupancy:
                    await _write_and_observe(
                        reri_error_adapter_env,
                        reri_error_adapter_reference_model,
                        reri_error_adapter_model_checker,
                        0x48,
                        1,
                        mask=0xFF,
                        source=(field * 10 + pattern + occupancy) % 32,
                        size=(field + pattern + occupancy) % 4,
                    )
                    assert reri_error_adapter_reference_model.state.records[0].valid
                before = reri_error_adapter_reference_model.read(address)
                write_observation, _, _ = await _write_and_observe(
                    reri_error_adapter_env,
                    reri_error_adapter_reference_model,
                    reri_error_adapter_model_checker,
                    address,
                    data,
                    mask=mask,
                    source=(field * 10 + pattern + occupancy) % 32,
                    size=(field + pattern + occupancy) % 4,
                )
                assert write_observation.accepted

                accepted = field == 0 or occupancy == 0
                expected_after = reri_error_adapter_reference_model.read(address)
                read_observation, _, read_data = await _read_and_observe(
                    reri_error_adapter_env,
                    reri_error_adapter_reference_model,
                    reri_error_adapter_model_checker,
                    address,
                    source=(field * 10 + pattern + occupancy + 17) % 32,
                    size=(pattern + occupancy + 1) % 4,
                )
                assert read_observation.response is not None
                assert read_data == expected_after
                if not accepted:
                    assert read_data == before
                if field == 0 and pattern == 1:
                    status_observation, _, expected_status = (
                        await _read_and_observe(
                            reri_error_adapter_env,
                            reri_error_adapter_reference_model,
                            reri_error_adapter_model_checker,
                            0x48,
                            source=(field * 10 + pattern + occupancy + 17) % 32,
                            size=(pattern + occupancy) % 4,
                        )
                    )
                    assert status_observation.response is not None
                    assert status_observation.response.data == expected_status
                    assert expected_status & STATUS_RDIP
                    assert not expected_status & 0x1
                cov.sample_csr_fields(
                    reri_error_adapter_env.coverage["G-RECORD-CSR.fields"],
                    field=field,
                    pattern=pattern,
                    occupancy=occupancy,
                    accepted=accepted,
                )

    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        CONTROL_ELSE | (1 << CONTROL_UECS_SHIFT),
        mask=0xFF,
        source=25,
    )
    event = ErrorEvent(
        source=0,
        paddr=0x12340,
        severity=3,
        error_source=1,
    )
    event_snapshot, prediction = await _pulse_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_model_checker,
        (event,),
    )
    assert event_snapshot.nmi == prediction.nmi == 1
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=26,
    )

    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-CSR-STATUS")
async def test_template_csr_status_empty_and_occupied_write_semantics(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-CSR-STATUS / R-CSR-FIELDS.

    Compare direct Status writes in an empty record against writes after a
    legal CE event occupies the record, then read Status, AddressInfo,
    Timestamp, and notification outputs.  The model supplies all expected
    fields and occupancy transitions.
    """

    all_ones = (1 << 64) - 1
    for index, data in enumerate((0, STATUS_CE)):
        await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x48,
            data,
            mask=0xFF,
            source=index,
        )
        await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x48,
            source=8 + index,
        )

    event = ErrorEvent(
        source=0,
        paddr=0x22220,
        severity=1,
        error_source=1,
    )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (event,))
    assert reri_error_adapter_reference_model.state.records[0].valid

    for index, data in enumerate((0, all_ones, 1 << 10)):
        await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x48,
            data,
            mask=0xFF,
            source=10 + index,
        )
        await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x48,
            source=14 + index,
        )

    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x50,
        source=20,
    )
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x68,
        source=21,
    )
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-CSR-ADDR-TIME")
async def test_template_csr_address_timestamp_empty_and_occupied_writes(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-CSR-ADDR-TIME / R-CSR-FIELDS.

    Write AddressInfo and Timestamp in empty and occupied records with full,
    walking, and partial masks, then inject a legal event and verify the
    candidate overwrite/timestamp history through later CSR reads.
    """

    all_ones = (1 << 64) - 1
    patterns = (
        (0x50, 0x0000000000000000, 0xFF),
        (0x50, all_ones, 0xFF),
        (0x50, 0x0102040810204080, 0x55),
        (0x68, 0x0000000000000000, 0xFF),
        (0x68, all_ones, 0xFF),
        (0x68, 0x8040201008040201, 0xAA),
    )
    for index, (address, data, mask) in enumerate(patterns):
        await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            data,
            mask=mask,
            source=index,
        )
        await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=8 + index,
        )

    event = ErrorEvent(
        source=0,
        paddr=0x33330,
        severity=2,
        error_source=1,
    )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (event,))
    assert reri_error_adapter_reference_model.state.records[0].valid

    for index, address in enumerate((0x50, 0x68)):
        await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            0xAAAAAAAAAAAAAAAA,
            mask=0xFF,
            source=14 + index,
        )
        await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=16 + index,
        )

    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=18,
    )
    _assert_settled(reri_error_adapter_env)


def _canonical_class_from_address(address: int) -> int:
    decoded = decode_address(address)
    if decoded.kind is AddressKind.HEAD:
        return 0
    if decoded.kind is AddressKind.RECORD:
        return 1
    if decoded.kind is AddressKind.RESERVED:
        return 2
    return 3


def _sample_canonical_address(
    reri_error_adapter_env,
    address: int,
    *,
    side_effect_clean: bool,
) -> None:
    decoded = decode_address(address)
    cov.sample_addr_canonical(
        reri_error_adapter_env.coverage["G-ACCESS-BOUNDARY.canonical"],
        window_select=decoded.window,
        canonical_class=_canonical_class_from_address(address),
        aligned=(address & 0x7) == 0,
        high_zero=(address >> 12) == 0,
        side_effect_clean=side_effect_clean,
    )


def _notify_class_from_statuses(statuses: tuple[int, ...]) -> int:
    classes = {
        severity
        for status in statuses
        for severity, bit in (
            (1, STATUS_CE),
            (2, STATUS_UED),
            (3, STATUS_UEC),
        )
        if status & bit
    }
    if not classes:
        return 0
    if len(classes) > 1:
        return 4
    return next(iter(classes))


def _notify_scope_from_statuses(statuses: tuple[int, ...]) -> int:
    active = sum(
        int(bool(status & (STATUS_CE | STATUS_UED | STATUS_UEC)))
        for status in statuses
    )
    if active == 0:
        return 0
    return 1 if active == 1 else 2


def _eid_value_class(value: int) -> int:
    if value == 0:
        return 0
    if value == 1:
        return 1
    if value == 2:
        return 2
    if value == 0xFFFF:
        return 3
    return 4


@pytest.mark.scenario("S-CSR-EID")
async def test_template_csr_eid_load_decrement_completion_and_occupied_reload(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-CSR-EID: compare all EID values and candidate lifecycle phases."""

    async def write_eid(value: int, *, source: int):
        return await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x40,
            (value << 32) | CONTROL_ELSE,
            mask=0x30,
            source=source,
        )

    async def read_control(source: int):
        observation, _, data = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x40,
            source=source,
        )
        assert observation.response is not None
        return (data >> 32) & 0xFFFF

    # Cleared EID on an empty record.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    assert await read_control(0) == 0
    cov.sample_csr_inject(
        reri_error_adapter_env.coverage["G-RECORD-CSR.inject"],
        eid_value=_eid_value_class(0),
        phase=4,
        occupancy=0,
        eid_write=False,
    )

    # EID=1 completes through the inferred completion side effect.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await write_eid(1, source=1)
    assert reri_error_adapter_reference_model.state.records[0].eid == 1
    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    assert reri_error_adapter_reference_model.state.records[0].valid
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=2,
    )
    assert await read_control(3) == 0
    cov.sample_csr_inject(
        reri_error_adapter_env.coverage["G-RECORD-CSR.inject"],
        eid_value=_eid_value_class(1),
        phase=2,
        occupancy=0,
        eid_write=True,
    )
    cov.sample_csr_inject(
        reri_error_adapter_env.coverage["G-RECORD-CSR.inject"],
        eid_value=_eid_value_class(0),
        phase=4,
        occupancy=1,
        eid_write=False,
    )

    # EID=2 decrements before completion is observed.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await write_eid(2, source=4)
    assert reri_error_adapter_reference_model.state.records[0].eid == 2
    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    assert reri_error_adapter_reference_model.state.records[0].eid == 1
    await read_control(5)
    cov.sample_csr_inject(
        reri_error_adapter_env.coverage["G-RECORD-CSR.inject"],
        eid_value=_eid_value_class(2),
        phase=1,
        occupancy=0,
        eid_write=True,
    )

    # Other and maximum EID encodings follow the same independently modeled
    # decrement path; the later readback compares every resulting value.
    for index, value in enumerate((3, 0xFFFF), start=6):
        await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
        await write_eid(value, source=index)
        assert reri_error_adapter_reference_model.state.records[0].eid == value
        await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
        assert reri_error_adapter_reference_model.state.records[0].eid == value - 1
        await read_control(index + 2)
        await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x48,
            source=index + 4,
        )
        cov.sample_csr_inject(
            reri_error_adapter_env.coverage["G-RECORD-CSR.inject"],
            eid_value=_eid_value_class(value),
            phase=0,
            occupancy=0,
            eid_write=True,
        )

    # EID=1 loaded into an occupied record decrements without completion side
    # effect and exposes the occupied-blocked phase.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        1,
        mask=0xFF,
        source=10,
    )
    assert reri_error_adapter_reference_model.state.records[0].valid
    await write_eid(1, source=11)
    cov.sample_csr_inject(
        reri_error_adapter_env.coverage["G-RECORD-CSR.inject"],
        eid_value=_eid_value_class(1),
        phase=0,
        occupancy=1,
        eid_write=True,
    )
    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    assert reri_error_adapter_reference_model.state.records[0].eid == 0
    assert reri_error_adapter_reference_model.state.records[0].valid
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=12,
    )
    cov.sample_csr_inject(
        reri_error_adapter_env.coverage["G-RECORD-CSR.inject"],
        eid_value=_eid_value_class(0),
        phase=3,
        occupancy=1,
        eid_write=False,
    )

    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-ERR-FILTER")
async def test_template_error_filter_valid_severity_and_enable_controls(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-ERR-FILTER: source x severity x enable filtering matrix."""

    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, ())
    empty_statuses = await _read_all_statuses(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        source_base=0,
    )
    assert empty_statuses == (0,) * 8
    cov.sample_err_enable(
        reri_error_adapter_env.coverage["G-ERR-EVENT.enable"],
        source=0,
        severity=0,
        enable=1,
        outcome=3,
    )

    for source in range(4):
        error_source = None if source == 2 else 1
        for enabled in (0, 1):
            for severity in range(4):
                await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
                event = ErrorEvent(
                    source=source,
                    paddr=0x44000 + source * 0x100 + severity * 0x10 + enabled,
                    severity=severity,
                    error_source=error_source,
                )
                slot = routed_slot(event)
                await _write_and_observe(
                    reri_error_adapter_env,
                    reri_error_adapter_reference_model,
                    reri_error_adapter_model_checker,
                    RECORD_BASES[slot],
                    CONTROL_ELSE if enabled else 0,
                    mask=0xFF,
                    source=(source * 8 + enabled * 4 + severity) % 32,
                )
                snapshot, prediction = await _pulse_and_observe(
                    reri_error_adapter_env,
                    reri_error_adapter_model_checker,
                    (event,),
                )
                assert prediction.request is None
                statuses = await _read_all_statuses(
                    reri_error_adapter_env,
                    reri_error_adapter_reference_model,
                    reri_error_adapter_model_checker,
                    source_base=12 + source,
                )
                if severity == 0:
                    outcome = 1
                    assert statuses == (0,) * 8
                elif not enabled:
                    outcome = 2
                    assert statuses == (0,) * 8
                else:
                    outcome = 0
                    assert statuses[slot] & 0x1
                    assert all(
                        status == 0
                        for index, status in enumerate(statuses)
                        if index != slot
                    )
                    await _read_and_observe(
                        reri_error_adapter_env,
                        reri_error_adapter_reference_model,
                        reri_error_adapter_model_checker,
                        RECORD_BASES[slot] + 0x10,
                        source=(24 + source) % 32,
                    )
                    await _read_and_observe(
                        reri_error_adapter_env,
                        reri_error_adapter_reference_model,
                        reri_error_adapter_model_checker,
                        RECORD_BASES[slot] + 0x28,
                        source=(28 + source) % 32,
                    )
                assert snapshot.nmi == prediction.nmi
                assert snapshot.extern_interrupt == prediction.extern_interrupt
                cov.sample_err_enable(
                    reri_error_adapter_env.coverage["G-ERR-EVENT.enable"],
                    source=source,
                    severity=severity,
                    enable=enabled,
                    outcome=outcome,
                )

    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-ERR-ROUTE-SINGLE")
async def test_template_error_single_source_routing_topology(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-ERR-ROUTE-SINGLE / R-ERR-ROUTE.

    Drive one source at a time across every candidate source/errorSource route
    and all three nonzero severities, then read all eight slot statuses and
    selected field/timestamp values.  Expected physical slots come solely from
    the isolated routing model.
    """

    routes = (
        (0, 0, 1),
        (0, 1, 0),
        (1, 0, 3),
        (1, 1, 2),
        (2, None, 4),
        (3, 0, 6),
        (3, 1, 7),
    )
    previous_statuses = await _read_all_statuses(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        source_base=0,
    )
    # Seed a non-target slot with an in-flight EID.  Its independently checked
    # completion during the first event's observation window exercises the
    # observed "non-target changed" coverage class without attributing the
    # change to event routing.
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        RECORD_BASES[6],
        2 << 32,
        mask=0x30,
        source=31,
    )
    for index, (source, error_source, slot) in enumerate(routes):
        severity = (index % 3) + 1
        event = ErrorEvent(
            source=source,
            paddr=0x50000 + index * 0x10,
            severity=severity,
            error_source=error_source,
        )
        _, prediction = await _pulse_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_model_checker,
            (event,),
        )
        assert prediction.routed_slots == ((source, slot),)
        statuses = await _read_all_statuses(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            source_base=12 + index * 3,
        )
        non_target_clean = all(
            statuses[other] == previous_statuses[other]
            for other in range(8)
            if other != slot
        )
        if index == 0:
            assert not non_target_clean
            assert statuses[6] & STATUS_RDIP
            assert statuses[6] & 0x1
        else:
            assert non_target_clean
        cov.sample_err_route(
            reri_error_adapter_env.coverage["G-ERR-EVENT.route"],
            source=source,
            error_source=2 if error_source is None else error_source,
            routed_slot=slot,
            severity=severity,
            non_target_clean=non_target_clean,
        )
        previous_statuses = statuses

    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x50,
        source=8,
    )
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x68,
        source=9,
    )
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-ERR-SEVERITY")
async def test_template_error_severity_upgrade_downgrade_and_same_rank_history(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-ERR-SEVERITY: full previous-class x new-severity transition matrix."""

    for previous_class in range(4):
        for new_severity in (1, 2, 3):
            await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
            if previous_class:
                previous_event = ErrorEvent(
                    source=0,
                    paddr=0x60000 + previous_class * 0x100,
                    severity=previous_class,
                    error_source=1,
                )
                await _pulse_and_observe(
                    reri_error_adapter_env,
                    reri_error_adapter_model_checker,
                    (previous_event,),
                )
                await _read_and_observe(
                    reri_error_adapter_env,
                    reri_error_adapter_reference_model,
                    reri_error_adapter_model_checker,
                    0x48,
                    source=0,
                )
            before_address = reri_error_adapter_reference_model.read(0x50)
            new_event = ErrorEvent(
                source=0,
                paddr=0x61000 + previous_class * 0x100 + new_severity * 0x10,
                severity=new_severity,
                error_source=1,
            )
            _, prediction = await _pulse_and_observe(
                reri_error_adapter_env,
                reri_error_adapter_model_checker,
                (new_event,),
            )
            assert prediction.routed_slots == ((0, 0),)
            status_observation, _, status_data = await _read_and_observe(
                reri_error_adapter_env,
                reri_error_adapter_reference_model,
                reri_error_adapter_model_checker,
                0x48,
                source=1,
            )
            assert status_observation.response is not None
            address_observation, _, address_data = await _read_and_observe(
                reri_error_adapter_env,
                reri_error_adapter_reference_model,
                reri_error_adapter_model_checker,
                0x50,
                source=2,
            )
            assert address_observation.response is not None
            await _read_and_observe(
                reri_error_adapter_env,
                reri_error_adapter_reference_model,
                reri_error_adapter_model_checker,
                0x68,
                source=3,
            )

            if previous_class == 0:
                transition = 0
                address_overwrite = True
            elif new_severity == previous_class:
                transition = 1
                address_overwrite = False
            elif new_severity > previous_class:
                transition = 2
                address_overwrite = True
            else:
                transition = 3
                address_overwrite = False
            assert address_overwrite is (address_data != before_address)
            mo_observed = bool(status_data & STATUS_MO)
            assert mo_observed is bool(
                prediction.state_after.records[0].status & STATUS_MO
            )
            cov.sample_err_priority(
                reri_error_adapter_env.coverage["G-ERR-EVENT.priority"],
                previous_class=previous_class,
                new_severity=new_severity,
                transition=transition,
                address_overwrite=address_overwrite,
                mo_observed=mo_observed,
            )

    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-ERR-CE-COUNT")
async def test_template_error_ce_saturating_count_and_overflow_history(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-ERR-CE-COUNT: compare CE increment, saturation, and overflow history."""

    # Initial zero and disabled CECE path.
    initial_observation, _, initial_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=0,
    )
    assert initial_observation.response is not None
    assert ((initial_status >> STATUS_CEC_SHIFT) & 0xFFFF) == 0
    cov.sample_err_count(
        reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
        event_class=0,
        count_enable=False,
        count_bucket=0,
        overflow=False,
        incremented=False,
    )
    disabled_ce = ErrorEvent(
        source=0,
        paddr=0x6F000,
        severity=1,
        error_source=1,
    )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (disabled_ce,))
    _, _, disabled_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=1,
    )
    assert ((disabled_status >> STATUS_CEC_SHIFT) & 0xFFFF) == 0
    cov.sample_err_count(
        reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
        event_class=0,
        count_enable=False,
        count_bucket=0,
        overflow=False,
        incremented=False,
    )

    # Re-establish the low-count buckets one and small before saturation.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        CONTROL_ELSE | CONTROL_CECE,
        mask=0xFF,
        source=0,
    )
    for expected_count in (1, 2):
        low_ce = ErrorEvent(
            source=0,
            paddr=0x6F100 + expected_count * 0x10,
            severity=1,
            error_source=1,
        )
        await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (low_ce,))
        _, _, low_status = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            0x48,
            source=expected_count,
        )
        assert ((low_status >> STATUS_CEC_SHIFT) & 0xFFFF) == expected_count
        cov.sample_err_count(
            reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
            event_class=0,
            count_enable=True,
            count_bucket=expected_count,
            overflow=False,
            incremented=True,
        )

    # Start clean, enable CECE, preload near saturation, and verify every count
    # observation through an independently derived CSR read.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        CONTROL_ELSE | CONTROL_CECE,
        mask=0xFF,
        source=0,
    )
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        0xFFFE << STATUS_CEC_SHIFT,
        mask=0xC0,
        source=1,
    )
    _, _, preload_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=2,
    )
    assert ((preload_status >> STATUS_CEC_SHIFT) & 0xFFFF) == 0xFFFE
    cov.sample_err_count(
        reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
        event_class=0,
        count_enable=True,
        count_bucket=3,
        overflow=False,
        incremented=False,
    )

    first_ce = ErrorEvent(
        source=0,
        paddr=0x70000,
        severity=1,
        error_source=1,
    )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (first_ce,))
    status_observation, _, status_data = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=3,
    )
    assert status_observation.response is not None
    assert ((status_data >> STATUS_CEC_SHIFT) & 0xFFFF) == 0xFFFF
    assert not (status_data & STATUS_CECO)
    cov.sample_err_count(
        reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
        event_class=0,
        count_enable=True,
        count_bucket=4,
        overflow=False,
        incremented=True,
    )

    # Non-CE event classes must not increment the slot-0 counter; use distinct
    # routed slots so the pending saturation reproducer keeps its exact state.
    ued_event = ErrorEvent(
        source=1,
        paddr=0x70040,
        severity=2,
        error_source=1,
    )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (ued_event,))
    _, _, after_ued = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        RECORD_BASES[2] + 0x08,
        source=4,
    )
    assert ((after_ued >> STATUS_CEC_SHIFT) & 0xFFFF) == 0
    cov.sample_err_count(
        reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
        event_class=1,
        count_enable=True,
        count_bucket=0,
        overflow=False,
        incremented=False,
    )

    uec_event = ErrorEvent(
        source=2,
        paddr=0x70080,
        severity=3,
    )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (uec_event,))
    _, _, after_uec = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        RECORD_BASES[4] + 0x08,
        source=5,
    )
    assert ((after_uec >> STATUS_CEC_SHIFT) & 0xFFFF) == 0
    cov.sample_err_count(
        reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
        event_class=2,
        count_enable=True,
        count_bucket=0,
        overflow=False,
        incremented=False,
    )

    another_ce = ErrorEvent(
        source=0,
        paddr=0x70010,
        severity=1,
        error_source=1,
    )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (another_ce,))
    overflow_observation, _, overflow_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=6,
    )
    assert overflow_observation.response is not None
    assert ((overflow_status >> STATUS_CEC_SHIFT) & 0xFFFF) == 0xFFFF
    assert overflow_status & STATUS_CECO
    cov.sample_err_count(
        reri_error_adapter_env.coverage["G-ERR-EVENT.count"],
        event_class=0,
        count_enable=True,
        count_bucket=5,
        overflow=True,
        incremented=False,
    )


@pytest.mark.scenario("S-IRQ-AGGREGATE")
async def test_template_irq_aggregate_ce_ued_uec_and_multi_slot_hold(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-IRQ-AGGREGATE: compare all class x single/multi notification bins."""

    control = (
        CONTROL_ELSE
        | (1 << CONTROL_CES_SHIFT)
        | (1 << CONTROL_UEDS_SHIFT)
        | (1 << CONTROL_UECS_SHIFT)
    )
    event_by_slot = {
        0: ErrorEvent(source=0, paddr=0x80000, severity=1, error_source=1),
        2: ErrorEvent(source=1, paddr=0x80010, severity=2, error_source=1),
        4: ErrorEvent(source=2, paddr=0x80020, severity=3),
        6: ErrorEvent(source=3, paddr=0x80030, severity=3, error_source=0),
    }

    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    empty_statuses = await _read_all_statuses(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        source_base=0,
    )
    assert _notify_class_from_statuses(empty_statuses) == 0
    assert _notify_scope_from_statuses(empty_statuses) == 0
    assert reri_error_adapter_env.history[-1].nmi == 0
    assert reri_error_adapter_env.history[-1].extern_interrupt == 0
    cov.sample_notify(
        reri_error_adapter_env.coverage["G-NOTIFY.output"],
        notify_class=0,
        nmi=0,
        extern_irq=0,
        scope=0,
        history=0,
    )

    cases = (
        (((1,),), 1),
        (((1,), (1,)), 1),
        (((2,),), 2),
        (((2,), (2,)), 2),
        (((3,),), 3),
        (((3,), (3,)), 3),
        (((1, 2, 3),), 4),
        (((1,), (3,)), 4),
    )
    for severities_per_slot, expected_class in cases:
        await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
        selected_slots: list[int] = []
        slot_cursor = 0
        for severities in severities_per_slot:
            slot = (0, 2, 4, 6)[slot_cursor]
            slot_cursor += 1
            selected_slots.extend([slot] * len(severities))
            await _write_and_observe(
                reri_error_adapter_env,
                reri_error_adapter_reference_model,
                reri_error_adapter_model_checker,
                RECORD_BASES[slot],
                control,
                mask=0xFF,
                source=slot_cursor,
            )
            for sequence_index, severity in enumerate(severities):
                event = ErrorEvent(
                    source={0: 0, 2: 1, 4: 2, 6: 3}[slot],
                    paddr=0x81000 + slot_cursor * 0x100 + sequence_index * 0x10,
                    severity=severity,
                    error_source=None if slot == 4 else (1 if slot in (0, 2) else 0),
                )
                await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (event,))
        statuses = await _read_all_statuses(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            source_base=14,
        )
        notify_class = _notify_class_from_statuses(statuses)
        scope = _notify_scope_from_statuses(statuses)
        assert notify_class == expected_class
        non_empty_slots = len({slot for slot in selected_slots})
        if non_empty_slots == 1:
            assert scope == 1
        else:
            assert scope == 2
        snapshot = reri_error_adapter_env.history[-1]
        expected_nmi = int(expected_class in (3, 4))
        expected_extern = int(expected_class in (1, 2, 4))
        assert snapshot.nmi == expected_nmi
        assert snapshot.extern_interrupt == expected_extern
        cov.sample_notify(
            reri_error_adapter_env.coverage["G-NOTIFY.output"],
            notify_class=notify_class,
            nmi=snapshot.nmi,
            extern_irq=snapshot.extern_interrupt,
            scope=scope,
            history=0,
        )

    # Hold the multi-slot UEC/CE outputs across an idle edge.
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    for slot in (0, 4):
        await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            RECORD_BASES[slot],
            control,
            mask=0xFF,
            source=slot,
        )
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (event_by_slot[0],))
    await _pulse_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, (event_by_slot[4],))
    held_snapshots, _ = await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker)
    assert held_snapshots[-1].extern_interrupt == 1
    assert held_snapshots[-1].nmi == 1
    statuses = await _read_all_statuses(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        source_base=18,
    )
    snapshot = reri_error_adapter_env.history[-1]
    cov.sample_notify(
        reri_error_adapter_env.coverage["G-NOTIFY.output"],
        notify_class=_notify_class_from_statuses(statuses),
        nmi=snapshot.nmi,
        extern_irq=snapshot.extern_interrupt,
        scope=_notify_scope_from_statuses(statuses),
        history=1,
    )

    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-IRQ-CLEAR")
async def test_template_irq_clear_control_disable_status_write_and_reset(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-IRQ-CLEAR / R-IRQ-OUTPUT.

    Create a UEC record, disable and re-enable the Control notification
    selector, attempt a Status clear while occupied, and finally apply reset.
    Expected output changes come from the isolated status/control model.
    """

    enabled = (
        CONTROL_ELSE
        | (1 << CONTROL_CES_SHIFT)
        | (1 << CONTROL_UEDS_SHIFT)
        | (1 << CONTROL_UECS_SHIFT)
    )
    disabled_uec = (
        CONTROL_ELSE
        | (1 << CONTROL_CES_SHIFT)
        | (1 << CONTROL_UEDS_SHIFT)
    )
    await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        enabled,
        mask=0xFF,
        source=0,
    )
    event = ErrorEvent(
        source=0,
        paddr=0x90000,
        severity=3,
        error_source=1,
    )
    event_snapshot, _ = await _pulse_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_model_checker,
        (event,),
    )
    assert event_snapshot.nmi == 1
    cov.sample_notify(
        reri_error_adapter_env.coverage["G-NOTIFY.output"],
        notify_class=3,
        nmi=1,
        extern_irq=0,
        scope=1,
        history=0,
    )

    _, disable_prediction, _ = await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        disabled_uec,
        mask=0xFF,
        source=1,
    )
    assert disable_prediction.nmi == 0
    assert reri_error_adapter_env.history[-1].nmi == 0
    _, _, disabled_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=2,
    )
    cov.sample_notify(
        reri_error_adapter_env.coverage["G-NOTIFY.output"],
        notify_class=_notify_class_from_statuses((disabled_status,)),
        nmi=reri_error_adapter_env.history[-1].nmi,
        extern_irq=reri_error_adapter_env.history[-1].extern_interrupt,
        scope=1,
        history=2,
    )

    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        0,
        mask=0xFF,
        source=3,
    )
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=4,
    )
    assert reri_error_adapter_env.history[-1].nmi == 0

    _, enable_prediction, _ = await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        enabled,
        mask=0xFF,
        source=5,
    )
    assert enable_prediction.nmi == 1
    assert reri_error_adapter_env.history[-1].nmi == 1

    # SRDP+SINV clears V through the independently modeled Status side effect.
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        CONTROL_ELSE | (1 << 48) | (1 << 49),
        mask=0xFF,
        source=6,
    )
    _, _, cleared_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=7,
    )
    assert cleared_status & STATUS_RDIP
    assert not (cleared_status & 0x1)
    assert reri_error_adapter_env.history[-1].nmi == 0
    cov.sample_notify(
        reri_error_adapter_env.coverage["G-NOTIFY.output"],
        notify_class=_notify_class_from_statuses((cleared_status,)),
        nmi=reri_error_adapter_env.history[-1].nmi,
        extern_irq=reri_error_adapter_env.history[-1].extern_interrupt,
        scope=1,
        history=3,
    )

    reset_snapshots = await _reset_and_observe(reri_error_adapter_env, reri_error_adapter_reference_model)
    assert all(snapshot.nmi == 0 for snapshot in reset_snapshots)
    assert all(snapshot.extern_interrupt == 0 for snapshot in reset_snapshots)
    cleared_after_reset = await _read_all_statuses(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        source_base=8,
    )
    cov.sample_notify(
        reri_error_adapter_env.coverage["G-NOTIFY.output"],
        notify_class=_notify_class_from_statuses(cleared_after_reset),
        nmi=reri_error_adapter_env.history[-1].nmi,
        extern_irq=reri_error_adapter_env.history[-1].extern_interrupt,
        scope=_notify_scope_from_statuses(cleared_after_reset),
        history=4,
    )

    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        source=16,
    )
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=17,
    )
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-RESET-STATE")
async def test_template_reset_state_async_clear_and_first_post_reset_access(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-RESET-STATE / R-RESET-STATE.

    Establish a nonzero timestamp, non-default Control, an occupied record,
    and an active notification, then assert asynchronous reset and issue the
    first legal read/write after release.  Expected reset state comes from the
    isolated reset model.
    """

    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        CONTROL_ELSE | (1 << CONTROL_UECS_SHIFT),
        mask=0xFF,
        source=0,
    )
    event = ErrorEvent(
        source=0,
        paddr=0xA0000,
        severity=3,
        error_source=1,
    )
    event_snapshot, _ = await _pulse_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_model_checker,
        (event,),
    )
    assert event_snapshot.nmi == 1
    await _idle_and_observe(reri_error_adapter_env, reri_error_adapter_model_checker, cycles=2)
    _, _, dirty_status = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x48,
        source=6,
    )
    _, _, dirty_control = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x40,
        source=7,
    )
    assert dirty_status & 0x1
    assert dirty_control != CONTROL_ELSE
    assert reri_error_adapter_env.history[-1].nmi == 1
    cov.sample_reset_state(
        reri_error_adapter_env.coverage["G-RESET.state"],
        phase=0,
        observed_conditions=(0,),
    )

    reset_snapshots = await reri_error_adapter_env.reset(assert_cycles=2)
    reri_error_adapter_reference_model.reset()
    reri_error_adapter_reference_model.step()
    assert len(reset_snapshots) == 3
    assert all(snapshot.nmi == 0 for snapshot in reset_snapshots)
    assert all(snapshot.extern_interrupt == 0 for snapshot in reset_snapshots)

    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x00,
        source=1,
    )
    for slot, base in enumerate(RECORD_BASES):
        for index, offset in enumerate((0, 8, 16, 40)):
            await _read_and_observe(
                reri_error_adapter_env,
                reri_error_adapter_reference_model,
                reri_error_adapter_model_checker,
                base + offset,
                source=(2 + slot + index) % 32,
            )

    clean_statuses = await _read_all_statuses(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        source_base=10,
    )
    assert clean_statuses == (0,) * 8
    assert reri_error_adapter_reference_model.state.records[0].control == CONTROL_ELSE
    cov.sample_reset_state(
        reri_error_adapter_env.coverage["G-RESET.state"],
        phase=1,
        observed_conditions=(1,),
    )
    cov.sample_reset_state(
        reri_error_adapter_env.coverage["G-RESET.state"],
        phase=2,
        observed_conditions=(1,),
    )
    cov.sample_reset_state(
        reri_error_adapter_env.coverage["G-RESET.state"],
        phase=3,
        observed_conditions=(2, 3, 4),
    )

    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x50,
        0x123456789ABCDEF0,
        mask=0xFF,
        source=5,
    )
    await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x50,
        source=6,
    )
    _assert_settled(reri_error_adapter_env)


@pytest.mark.scenario("S-ADDR-CANONICAL")
async def test_template_address_canonical_window_and_alignment_boundaries(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-ADDR-CANONICAL / R-ADDR-ALIAS.

    Exercise canonical aligned head/record addresses plus paired reads and
    writes for windows 1..3 and an unmapped boundary word.  The isolated
    address decoder supplies expected payloads and no-side-effect behavior.
    """

    for index, address in enumerate((0x00, 0x40)):
        observation, _, expected_data = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=index,
        )
        assert observation.response is not None
        assert observation.response.data == expected_data
        _sample_canonical_address(reri_error_adapter_env, address, side_effect_clean=True)

    reserved_read, _, reserved_data = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x18,
        source=2,
    )
    assert reserved_read.response is not None
    assert reserved_data == 0
    _sample_canonical_address(reri_error_adapter_env, 0x18, side_effect_clean=True)

    before_write = reri_error_adapter_reference_model.read(0x50)
    await _write_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x50,
        0x0123456789ABCDEF,
        mask=0xFF,
        source=3,
    )
    readback, _, expected_after_write = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x50,
        source=4,
    )
    assert readback.response is not None
    assert readback.response.data == expected_after_write
    _sample_canonical_address(
        reri_error_adapter_env,
        0x50,
        side_effect_clean=readback.response.data == before_write,
    )

    for window in (1, 2, 3):
        address = window << 10
        read_before, _, expected_before = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=4 + window,
        )
        assert read_before.response is not None
        assert read_before.response.data == expected_before
        _sample_canonical_address(reri_error_adapter_env, address, side_effect_clean=True)
        await _write_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            0xAAAAAAAAAAAAAAAA,
            mask=0xFF,
            source=8 + window,
        )
        read_after, _, expected_after = await _read_and_observe(
            reri_error_adapter_env,
            reri_error_adapter_reference_model,
            reri_error_adapter_model_checker,
            address,
            source=12 + window,
        )
        assert read_after.response is not None
        assert read_after.response.data == expected_after
        assert read_after.response.data == read_before.response.data
        _sample_canonical_address(reri_error_adapter_env, address, side_effect_clean=True)

    unmapped_read, _, unmapped_data = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x3F8,
        source=16,
    )
    assert unmapped_read.response is not None
    assert unmapped_data == 0
    _sample_canonical_address(reri_error_adapter_env, 0x3F8, side_effect_clean=True)
    final_read, _, final_data = await _read_and_observe(
        reri_error_adapter_env,
        reri_error_adapter_reference_model,
        reri_error_adapter_model_checker,
        0x50,
        source=17,
    )
    assert final_read.response is not None
    assert final_data == expected_after_write
    _sample_canonical_address(reri_error_adapter_env, 0x50, side_effect_clean=True)
    _assert_settled(reri_error_adapter_env)
