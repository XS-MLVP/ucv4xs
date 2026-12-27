"""Validate public transaction schemas, sampled widths and independent predicates."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.env.agent import CoupledL2Env
from suites.cache.l2.testbenches.coupled_l2.transactions import (
    ChannelSample,
    EdgeSnapshot,
    L1_RESPONSE_FIELDS,
    L1Request,
    L1Response,
    L1ResponseExpectation,
    MMIO_RESPONSE_FIELDS,
    MMIORequest,
    MMIOResponse,
    MMIOResponseExpectation,
    ReadyMarkers,
    RequestAcceptance,
    RequestOffer,
)


def _l1_mapping():
    request = L1Request.get(
        lane=0,
        source=0x42,
        address=0x80000040,
        user_reqSource=2,
        user_alias=1,
        user_vaddr=0x200001,
        user_needHint=1,
    )
    return {
        "lane": request.lane,
        "opcode": request.opcode,
        "param": request.param,
        "size": request.size,
        "source": request.source,
        "address": request.address,
        "user_reqSource": request.user_reqSource,
        "user_alias": request.user_alias,
        "user_vaddr": request.user_vaddr,
        "user_needHint": request.user_needHint,
        "corrupt": request.corrupt,
    }


def _mmio_mapping():
    request = MMIORequest.read(source=0x1F, address=0x80200008, size=3)
    return {
        "opcode": request.opcode,
        "param": request.param,
        "size": request.size,
        "source": request.source,
        "address": request.address,
        "user_memBackType_MM": request.user_memBackType_MM,
        "user_memPageType_NC": request.user_memPageType_NC,
        "mask": request.mask,
        "data": request.data,
        "corrupt": request.corrupt,
    }


def _payload(fields, values):
    return tuple((name, values.get(name, 0)) for name, _ in fields)


@pytest.mark.selftest
def test_l1_request_requires_exact_fields_and_legal_shape():
    values = _l1_mapping()
    request = L1Request.from_mapping(values)
    assert request.response_beats == 2
    assert request == L1Request.get(
        lane=0,
        source=0x42,
        address=0x80000040,
        user_reqSource=2,
        user_alias=1,
        user_vaddr=0x200001,
        user_needHint=1,
    )

    with pytest.raises(ValueError, match=r"unknown=\['extra'\]"):
        L1Request.from_mapping({**values, "extra": 0})
    with pytest.raises(ValueError, match=r"missing=\['corrupt'\]"):
        L1Request.from_mapping({key: value for key, value in values.items()
                                if key != "corrupt"})
    with pytest.raises(TypeError):
        L1Request(**{key: value for key, value in values.items() if key != "source"})

    for field, bad, match in (
        ("lane", 4, "L1Request.lane"),
        ("opcode", 16, "L1Request.opcode"),
        ("source", 256, "L1Request.source"),
        ("corrupt", 2, "L1Request.corrupt"),
        ("corrupt", True, "L1Request.corrupt"),
        ("size", 7, "64-byte cache line"),
        ("address", 0x80000041, "64-byte aligned"),
        ("user_vaddr", 1 << 44, "L1Request.user_vaddr"),
    ):
        with pytest.raises(ValueError, match=match):
            L1Request.from_mapping({**values, field: bad})


@pytest.mark.selftest
def test_mmio_request_requires_exact_fields_and_legal_shape():
    values = _mmio_mapping()
    request = MMIORequest.from_mapping(values)
    assert request == MMIORequest.read(source=0x1F, address=0x80200008, size=3)

    with pytest.raises(ValueError, match=r"unknown=\['extra'\]"):
        MMIORequest.from_mapping({**values, "extra": 0})
    with pytest.raises(ValueError, match=r"missing=\['mask'\]"):
        MMIORequest.from_mapping({key: value for key, value in values.items()
                                  if key != "mask"})
    for field, bad, match in (
        ("size", 4, "MMIORequest.size"),
        ("source", 32, "MMIORequest.source"),
        ("address", 0x8020000A, "8-byte aligned"),
        ("mask", 1 << 8, "MMIORequest.mask"),
    ):
        with pytest.raises(ValueError, match=match):
            MMIORequest.from_mapping({**values, field: bad})

    values0 = {**values, "size": 0, "address": 0x80200008, "mask": 2}
    with pytest.raises(ValueError, match="byte enables"):
        MMIORequest.from_mapping(values0)


@pytest.mark.selftest
def test_l1_response_keeps_sampled_width_and_checks_independent_expectation():
    values = {
        "opcode": 1,
        "param": 0,
        "source": 0x42,
        "sink": 3,
        "denied": 0,
        "data": 1 << 255,
        "echo_isKeyword": 0,
        "corrupt": 0,
    }
    response = L1Response(
        uid=7,
        lane=0,
        cycle=3,
        rise_tick=9,
        payload=_payload(L1_RESPONSE_FIELDS, values),
        sampled_widths=L1_RESPONSE_FIELDS,
    )
    assert response.source == 0x42
    assert response.width("data") == 256
    assert response.sampled_widths == L1_RESPONSE_FIELDS

    edge = EdgeSnapshot(0, 0, ReadyMarkers(0, 0), (), (), (), ())
    request = L1Request.get(
        lane=0,
        source=0x42,
        address=0x80000040,
        user_reqSource=2,
        user_alias=1,
        user_vaddr=0x200001,
    )
    offer = RequestOffer(7, request, 0, 4, 0, edge)
    expectation = L1ResponseExpectation.from_offer(offer)
    expectation.check(response)

    wrong_source = replace(
        response,
        payload=_payload(L1_RESPONSE_FIELDS, {**values, "source": 0x43}),
    )
    with pytest.raises(AssertionError, match="source observed=67, expected=66"):
        expectation.check(wrong_source)

    wide_widths = tuple((name, width + (1 if name == "data" else 0))
                        for name, width in L1_RESPONSE_FIELDS)
    wide = replace(response, payload=_payload(L1_RESPONSE_FIELDS, {**values, "data": 0}),
                   sampled_widths=wide_widths)
    assert wide.width("data") == 257
    expectation.check(wide)

    narrow_widths = tuple((name, width - (128 if name == "data" else 0))
                          for name, width in L1_RESPONSE_FIELDS)
    narrow = replace(response, payload=_payload(L1_RESPONSE_FIELDS, {**values, "data": 0}),
                     sampled_widths=narrow_widths)
    with pytest.raises(AssertionError, match=r"width\[data\] observed=128"):
        expectation.check(narrow)

    for field, bad in (("denied", 1), ("corrupt", 1), ("data", None)):
        changed = replace(response, payload=_payload(L1_RESPONSE_FIELDS, {**values, field: bad}))
        with pytest.raises(AssertionError, match=field):
            expectation.check(changed)

    with pytest.raises(ValueError, match=r"unknown=\['extra'\]"):
        L1Response(
            uid=1,
            lane=0,
            cycle=0,
            rise_tick=1,
            payload=(*response.payload, ("extra", 0)),
            sampled_widths=response.sampled_widths,
        )


@pytest.mark.selftest
def test_mmio_response_keeps_sampled_width_and_checks_independent_expectation():
    values = {
        "opcode": 1,
        "param": 0,
        "size": 3,
        "source": 0x1F,
        "sink": 0,
        "denied": 0,
        "data": 0xDEADBEEF,
        "corrupt": 0,
    }
    response = MMIOResponse(
        uid=9,
        cycle=4,
        rise_tick=11,
        payload=_payload(MMIO_RESPONSE_FIELDS, values),
        sampled_widths=MMIO_RESPONSE_FIELDS,
    )
    expectation = MMIOResponseExpectation(uid=9, source=0x1F)
    expectation.check(response)
    assert response.width("data") == 64

    wrong_source = replace(
        response,
        payload=_payload(MMIO_RESPONSE_FIELDS, {**values, "source": 0x1E}),
    )
    with pytest.raises(AssertionError, match="source observed=30, expected=31"):
        expectation.check(wrong_source)

    missing_width = tuple((name, width) for name, width in MMIO_RESPONSE_FIELDS
                          if name != "data")
    with pytest.raises(ValueError, match=r"missing=\['data'\]"):
        replace(response, sampled_widths=missing_width)


@pytest.mark.selftest
def test_response_ledger_keeps_two_beats_until_transaction_completion():
    request = L1Request.get(
        lane=0,
        source=0x42,
        address=0x80000040,
        user_reqSource=2,
        user_alias=1,
        user_vaddr=0x200001,
    )
    acceptance = RequestAcceptance(1, request, 0, 0, 1)
    coupled_l2_env = object.__new__(CoupledL2Env)
    coupled_l2_env._accepted = {1: acceptance}
    coupled_l2_env._pending_acceptances = {1: acceptance}
    coupled_l2_env._responses = {1: []}
    coupled_l2_env._delivered_counts = {1: 0}
    coupled_l2_env._remaining_responses = {1: request.response_beats}
    coupled_l2_env._responded_count = 0
    coupled_l2_env._response_beat_count = 0

    values = {
        "opcode": 1,
        "param": 0,
        "source": 0x42,
        "sink": 0,
        "denied": 0,
        "data": 0,
        "echo_isKeyword": 0,
        "corrupt": 0,
    }
    channel = ChannelSample(
        "l1.0.d",
        1,
        1,
        _payload(L1_RESPONSE_FIELDS, values),
        L1_RESPONSE_FIELDS,
    )
    edge = EdgeSnapshot(0, 0, ReadyMarkers(0, 0), (channel,), (), (), ())
    handshakes = coupled_l2_env._response_handshakes(edge)
    assert tuple(item[0].uid for item in handshakes) == (1,)

    first = coupled_l2_env._record_response(acceptance, channel, edge.cycle, 1)
    assert first.beat_index == 0
    assert coupled_l2_env.pending_acceptances == (1,)
    assert coupled_l2_env.responded == ()
    assert coupled_l2_env._take_unread_response(1) is first
    assert coupled_l2_env._take_unread_response(1) is None

    second = coupled_l2_env._record_response(acceptance, channel, 1, 3)
    assert second.beat_index == 1
    assert coupled_l2_env.pending_acceptances == ()
    assert coupled_l2_env.responded == (1,)
    assert coupled_l2_env.response_beats == 2
    assert coupled_l2_env._take_unread_response(1) is second


@pytest.mark.api
async def test_finish_interface_is_quiet_with_no_transaction(coupled_l2_env):
    async with coupled_l2_env:
        with pytest.raises(TypeError, match="offer requires an L1Request or MMIORequest"):
            await coupled_l2_env.offer(object())
        result = await coupled_l2_env.finish(timeout_cycles=20, observe_cycles=2)

    assert result.offered == result.accepted == result.responded == 0
    assert result.response_beats == 0
    assert result.observe_cycles == 2
    assert coupled_l2_env.pending_offers == coupled_l2_env.pending_acceptances == coupled_l2_env.responded == ()
