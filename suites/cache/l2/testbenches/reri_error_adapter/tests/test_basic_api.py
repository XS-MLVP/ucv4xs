"""Real-DUT basic transaction API scenarios for reri_error_adapter.

The cases map the minimal canonical TL domain to the verification contract:

* ``S-TL-HANDSHAKE`` -> ``R-TL-CHANNEL`` -> ``C-TL-CHANNEL``
* ``S-TL-WRITE-MASK`` -> ``R-TL-WRITE`` -> ``C-TL-WRITE``
* ``S-TL-WRITE-NOACCEPT`` -> ``R-TL-WRITE`` -> ``C-TL-WRITE``

Expected response data comes from the isolated reference model, never from
live DUT values. The environment checker and model checker consume the same
immutable first-response snapshot, and every case seals its accepted-request
ledger with a bounded ``finish``.
"""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.reri_error_adapter.coverage import ADDR_ADDRESS, sample_tl_channel, sample_tl_write
from suites.cache.l2.testbenches.reri_error_adapter.model import merge_bytes
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    TlExpectedResponse,
    TlRequest,
    TlTransactionPhase,
)


def _assert_first_completed_response(
    observation,
    request: TlRequest,
    expected_data: int,
) -> None:
    expected = TlExpectedResponse.for_request(request, data=expected_data)

    assert observation.offered
    assert observation.accepted
    assert observation.response_observed
    assert observation.completed
    assert observation.settled
    assert observation.phase is TlTransactionPhase.COMPLETED
    assert observation.response is not None
    assert observation.completed_response == observation.response
    assert observation.response.opcode == expected.opcode
    assert observation.response.size == expected.size
    assert observation.response.source == expected.source
    if request.is_read:
        assert observation.response.data == expected.data


def _assert_no_additional_response(reri_error_adapter_env) -> None:
    final_snapshot = reri_error_adapter_env.history[-1]
    assert final_snapshot.tl.a_valid == 0
    assert final_snapshot.tl.d_ready == 0
    assert final_snapshot.tl.d_valid == 0


@pytest.mark.api
@pytest.mark.scenario("S-TL-HANDSHAKE")
async def test_basic_read_checks_acceptance_and_first_response(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-TL-HANDSHAKE / R-TL-CHANNEL / C-TL-CHANNEL.

    A canonical accepted read must produce one paired first response with the
    independently modeled head constant and mirrored size/source identity.
    """

    request = TlRequest.read(address=0x00, source=17, size=2)
    expected_data = reri_error_adapter_reference_model.read(request.address)
    expected = TlExpectedResponse.for_request(request, data=expected_data)

    observation = await reri_error_adapter_env.offer_tl(
        request,
        expected_response=expected,
        require_completion=True,
        timeout_cycles=8,
    )
    cycle_snapshot = reri_error_adapter_env.history[-1]
    prediction = reri_error_adapter_model_checker.observe(cycle_snapshot, request=request)

    _assert_first_completed_response(observation, request, expected_data)
    assert prediction.accepted
    assert prediction.completed
    assert reri_error_adapter_model_checker.observations == 1
    assert reri_error_adapter_env.status.offered == 1
    assert reri_error_adapter_env.status.accepted == 1
    assert reri_error_adapter_env.status.responses_observed == 1
    assert reri_error_adapter_env.status.completed == 1
    assert reri_error_adapter_env.status.outstanding == 0
    assert reri_error_adapter_env.status.checked_responses == 1

    print(
        "S-TL-HANDSHAKE "
        f"sequence={cycle_snapshot.sequence} "
        f"tick={cycle_snapshot.tick} "
        f"accepted={observation.accepted} "
        f"completed={observation.completed} "
        f"source={observation.response.source} "
        f"size={observation.response.size} "
        f"opcode={observation.response.opcode} "
        f"data=0x{observation.response.data:x}"
    )

    response = observation.response
    sample_tl_channel(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.channel"],
        a_valid=observation.snapshot.a_valid,
        d_ready=observation.snapshot.d_ready,
        request_kind=0,
        d_valid=observation.snapshot.d_valid,
        response_opcode=response.opcode,
        size=observation.snapshot.d_size,
        source=observation.snapshot.d_source,
        response_count=1,
    )

    await reri_error_adapter_env.idle(cycles=1)
    status = reri_error_adapter_env.checker.finish()
    assert status.outstanding == 0
    assert status.completed == 1
    assert status.checked_responses == 1
    _assert_no_additional_response(reri_error_adapter_env)


@pytest.mark.api
@pytest.mark.scenario("S-TL-WRITE-MASK")
async def test_basic_masked_write_then_readback(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-TL-WRITE-MASK / R-TL-WRITE / C-TL-WRITE.

    A canonical accepted write must complete once and preserve unselected
    bytes; the following read must match the model-derived merged value.
    """

    address = 0x50
    mask = 0x55
    write_data = 0x1122334455667788
    write_request = TlRequest.write(
        address=address,
        data=write_data,
        mask=mask,
        source=8,
        size=1,
    )
    before_data = reri_error_adapter_reference_model.read(address)
    expected_after_write = merge_bytes(before_data, mask, write_data)
    expected_write = TlExpectedResponse.for_request(
        write_request,
        data=expected_after_write,
    )

    write_observation = await reri_error_adapter_env.offer_tl(
        write_request,
        expected_response=expected_write,
        require_completion=True,
        timeout_cycles=8,
    )
    write_cycle = reri_error_adapter_env.history[-1]
    write_prediction = reri_error_adapter_model_checker.observe(
        write_cycle,
        request=write_request,
    )

    _assert_first_completed_response(
        write_observation,
        write_request,
        expected_after_write,
    )
    assert write_prediction.accepted
    assert write_prediction.completed
    assert write_prediction.response_data == expected_after_write
    assert reri_error_adapter_reference_model.read(address) == expected_after_write

    read_request = TlRequest.read(address=address, source=19, size=3)
    expected_read = TlExpectedResponse.for_request(
        read_request,
        data=expected_after_write,
    )
    read_observation = await reri_error_adapter_env.offer_tl(
        read_request,
        expected_response=expected_read,
        require_completion=True,
        timeout_cycles=8,
    )
    read_cycle = reri_error_adapter_env.history[-1]
    read_prediction = reri_error_adapter_model_checker.observe(
        read_cycle,
        request=read_request,
    )

    _assert_first_completed_response(
        read_observation,
        read_request,
        expected_after_write,
    )
    assert read_prediction.accepted
    assert read_prediction.completed
    reri_error_adapter_model_checker.check_read(address, read_observation.response.data)
    assert reri_error_adapter_model_checker.observations == 2
    assert reri_error_adapter_env.status.offered == 2
    assert reri_error_adapter_env.status.accepted == 2
    assert reri_error_adapter_env.status.responses_observed == 2
    assert reri_error_adapter_env.status.completed == 2
    assert reri_error_adapter_env.status.outstanding == 0
    assert reri_error_adapter_env.status.checked_responses == 2

    byte_effects = []
    selected_changed = any(
        ((before_data >> (8 * byte)) & 0xFF)
        != ((expected_after_write >> (8 * byte)) & 0xFF)
        for byte in range(8)
        if mask & (1 << byte)
    )
    if selected_changed:
        byte_effects.append(1)
    unselected_preserved = all(
        ((before_data >> (8 * byte)) & 0xFF)
        == ((expected_after_write >> (8 * byte)) & 0xFF)
        for byte in range(8)
        if not mask & (1 << byte)
    )
    if unselected_preserved:
        byte_effects.append(2)

    print(
        "S-TL-WRITE-MASK "
        f"write_sequence={write_cycle.sequence} "
        f"write_tick={write_cycle.tick} "
        f"read_sequence={read_cycle.sequence} "
        f"read_tick={read_cycle.tick} "
        f"mask=0x{mask:02x} "
        f"before=0x{before_data:x} "
        f"expected_after=0x{expected_after_write:x} "
        f"observed_after=0x{read_observation.response.data:x}"
    )

    sample_tl_channel(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.channel"],
        a_valid=write_observation.snapshot.a_valid,
        d_ready=write_observation.snapshot.d_ready,
        request_kind=1,
        d_valid=write_observation.snapshot.d_valid,
        response_opcode=write_observation.response.opcode,
        size=write_observation.snapshot.d_size,
        source=write_observation.snapshot.d_source,
        response_count=1,
    )
    sample_tl_channel(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.channel"],
        a_valid=read_observation.snapshot.a_valid,
        d_ready=read_observation.snapshot.d_ready,
        request_kind=0,
        d_valid=read_observation.snapshot.d_valid,
        response_opcode=read_observation.response.opcode,
        size=read_observation.snapshot.d_size,
        source=read_observation.snapshot.d_source,
        response_count=1,
    )
    sample_tl_write(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.write"],
        mask=mask,
        write_target=ADDR_ADDRESS,
        accepted=write_observation.accepted,
        byte_effects=byte_effects,
    )

    await reri_error_adapter_env.idle(cycles=1)
    status = reri_error_adapter_env.checker.finish()
    assert status.outstanding == 0
    assert status.completed == 2
    assert status.checked_responses == 2
    _assert_no_additional_response(reri_error_adapter_env)


@pytest.mark.api
@pytest.mark.scenario("S-TL-WRITE-NOACCEPT")
async def test_basic_backpressured_write_has_no_side_effect(
    reri_error_adapter_env,
    reri_error_adapter_reference_model,
    reri_error_adapter_model_checker,
):
    """S-TL-WRITE-NOACCEPT / R-TL-WRITE / C-TL-WRITE.

    A write offered while D is backpressured is not accepted, creates no
    completion obligation, and must leave the addressed CSR unchanged.
    """

    address = 0x50
    write_request = TlRequest.write(
        address=address,
        data=0xAAAAAAAAAAAAAAAA,
        mask=0xFF,
        source=3,
        size=0,
        d_ready=0,
    )

    backpressured = await reri_error_adapter_env.offer_tl(
        write_request,
        require_completion=False,
        timeout_cycles=8,
    )
    backpressure_cycle = reri_error_adapter_env.history[-1]

    # OPEN-01 leaves D payload undefined for an unaccepted, backpressured
    # offer. Check acceptance and response identity here, then resume model
    # comparison on the accepted readback that proves no write committed.
    assert backpressured.offered
    assert not backpressured.accepted
    assert backpressured.response_observed
    assert not backpressured.completed
    assert backpressured.settled
    assert backpressured.phase is TlTransactionPhase.OFFERED
    assert backpressured.response is not None

    read_request = TlRequest.read(address=address, source=5, size=1)
    read_expected_data = reri_error_adapter_reference_model.read(address)
    read_expected = TlExpectedResponse.for_request(
        read_request,
        data=read_expected_data,
    )
    read_observation = await reri_error_adapter_env.offer_tl(
        read_request,
        expected_response=read_expected,
        require_completion=True,
        timeout_cycles=8,
    )
    read_cycle = reri_error_adapter_env.history[-1]
    read_prediction = reri_error_adapter_model_checker.observe(
        read_cycle,
        request=read_request,
    )

    _assert_first_completed_response(
        read_observation,
        read_request,
        read_expected_data,
    )
    assert read_prediction.accepted
    assert read_prediction.completed
    reri_error_adapter_model_checker.check_read(address, read_observation.response.data)
    assert reri_error_adapter_model_checker.observations == 1
    assert reri_error_adapter_env.status.offered == 2
    assert reri_error_adapter_env.status.accepted == 1
    assert reri_error_adapter_env.status.responses_observed == 2
    assert reri_error_adapter_env.status.completed == 1
    assert reri_error_adapter_env.status.outstanding == 0
    assert reri_error_adapter_env.status.checked_responses == 1

    print(
        "S-TL-WRITE-NOACCEPT "
        f"offer_sequence={backpressure_cycle.sequence} "
        f"offer_tick={backpressure_cycle.tick} "
        f"accepted={backpressured.accepted} "
        f"completed={backpressured.completed} "
        f"backpressure_data=0x{backpressured.response.data:x} "
        f"read_sequence={read_cycle.sequence} "
        f"read_tick={read_cycle.tick} "
        f"unchanged_data=0x{read_observation.response.data:x}"
    )

    sample_tl_channel(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.channel"],
        a_valid=backpressured.snapshot.a_valid,
        d_ready=backpressured.snapshot.d_ready,
        request_kind=1,
        d_valid=backpressured.snapshot.d_valid,
        response_opcode=backpressured.response.opcode,
        size=backpressured.snapshot.d_size,
        source=backpressured.snapshot.d_source,
        response_count=1,
    )
    sample_tl_channel(
        reri_error_adapter_env.coverage["G-TL-INTERFACE.channel"],
        a_valid=read_observation.snapshot.a_valid,
        d_ready=read_observation.snapshot.d_ready,
        request_kind=0,
        d_valid=read_observation.snapshot.d_valid,
        response_opcode=read_observation.response.opcode,
        size=read_observation.snapshot.d_size,
        source=read_observation.snapshot.d_source,
        response_count=1,
    )

    await reri_error_adapter_env.idle(cycles=1)
    status = reri_error_adapter_env.checker.finish()
    assert status.outstanding == 0
    assert status.completed == 1
    assert status.checked_responses == 1
    _assert_no_additional_response(reri_error_adapter_env)
