"""Basic transaction API contract for the Uncache environment.

The validation tests exercise transaction field admission without touching the
DUT.  The real-DUT API tests use only the environment transaction API (no
physical pin writes and no extra Execution step) and compare against fixed or
property-based expected values derived from the verification specification.
"""

import pytest

from env import EnvTimeout
from transactions import (
    ForwardReq,
    LEGAL_MASKS,
    LsqReq,
    TlDResp,
    XRD,
    XWR,
    is_legal_mask,
)


# Minimal candidate-legal transactions (Q-LEGAL producer contract is open;
# these are the candidate-domain values recorded in the verification spec).
MINIMAL_LOAD = {
    "cmd": XRD,
    "addr": 0x1000,
    "vaddr": 0x1000,
    "data": 0x0,
    "mask": 0xFF,
    "id": 7,
    "nc": 1,
    "memBackTypeMM": 0,
}

MINIMAL_STORE = {
    "cmd": XWR,
    "addr": 0x2000,
    "vaddr": 0x2000,
    "data": 0x0123456789ABCDEF,
    "mask": 0xFF,
    "id": 3,
    "nc": 1,
    "memBackTypeMM": 0,
}


@pytest.mark.selftest
def test_minimal_legal_requests_and_mapping_roundtrip():
    load = LsqReq.from_mapping(MINIMAL_LOAD)
    assert load == LsqReq(**MINIMAL_LOAD)
    assert load.to_mapping() == MINIMAL_LOAD
    store = LsqReq.from_mapping(MINIMAL_STORE)
    assert store.cmd == XWR and store.memBackTypeMM == 0
    assert all(is_legal_mask(mask) for mask in LEGAL_MASKS)
    assert not any(
        is_legal_mask(mask) for mask in (0x00, 0x05, 0x07, 0x1F, 0x81)
    )


@pytest.mark.selftest
def test_unknown_and_missing_request_fields_are_rejected():
    legal = dict(MINIMAL_LOAD)
    with pytest.raises(TypeError):
        LsqReq(**{**legal, "unexpected": 1})
    missing = dict(legal)
    missing.pop("mask")
    with pytest.raises(TypeError):
        LsqReq(**missing)
    with pytest.raises(ValueError, match="unknown"):
        LsqReq.from_mapping({**legal, "unexpected": 1})
    with pytest.raises(ValueError, match="missing"):
        LsqReq.from_mapping(missing)
    with pytest.raises(TypeError, match="mapping"):
        LsqReq.from_mapping(list(legal.items()))


@pytest.mark.selftest
@pytest.mark.parametrize(
    "field,value",
    [
        ("cmd", 2),
        ("cmd", -1),
        ("mask", 0x00),
        ("mask", 0x05),
        ("mask", 0x07),
        ("addr", 1 << 48),
        ("vaddr", 1 << 50),
        ("data", 1 << 64),
        ("id", 1 << 7),
        ("nc", 2),
        ("memBackTypeMM", -1),
        ("addr", True),
    ],
)
def test_illegal_request_domain_rejected(field, value):
    fields = dict(MINIMAL_LOAD)
    fields[field] = value
    with pytest.raises((TypeError, ValueError)):
        LsqReq.from_mapping(fields)


@pytest.mark.selftest
def test_tl_d_and_forward_contract_validation():
    d = TlDResp.from_mapping(
        {"source": 3, "denied": 0, "data": 0xAA, "corrupt": 0}
    )
    assert d.source == 3
    with pytest.raises(ValueError, match="unknown"):
        TlDResp.from_mapping(
            {"source": 0, "denied": 0, "data": 0, "corrupt": 0, "extra": 1}
        )
    with pytest.raises(ValueError, match="missing"):
        TlDResp.from_mapping({"source": 0, "denied": 0, "data": 0})
    with pytest.raises(ValueError):
        TlDResp(source=16, denied=0, data=0, corrupt=0)
    with pytest.raises(ValueError):
        TlDResp(source=0, denied=2, data=0, corrupt=0)

    fwd = ForwardReq.from_mapping({"port": 2, "vaddr": 0x10, "paddr": 0x10})
    assert fwd.kill == 0
    with pytest.raises(ValueError, match="unknown"):
        ForwardReq.from_mapping(
            {"port": 0, "vaddr": 0, "paddr": 0, "bogus": 1}
        )
    with pytest.raises(ValueError, match="missing"):
        ForwardReq.from_mapping({"port": 0, "vaddr": 0})
    with pytest.raises(ValueError):
        ForwardReq(port=3, vaddr=0, paddr=0)
    with pytest.raises(ValueError):
        ForwardReq(port=0, vaddr=0, paddr=0, kill=2)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-SINGLE")
@pytest.mark.scenario("S-TLRESP-DATA-NORMAL")
async def test_minimal_load_transaction_api_phases(env):
    await env.reset()
    request = LsqReq.from_mapping(MINIMAL_LOAD)
    await env.issue(request, timeout_cycles=8)

    # Issue/accept returns at the LSQ handshake; no response is implied.
    counts = env.transaction_counts()
    assert counts["accepted"] == 1
    assert counts["idresp"] == 0
    assert counts["tl_a"] == 0
    assert counts["resp"] == 0

    idresp = await env.next_idresp(timeout_cycles=8)
    assert idresp.valid == 1
    assert idresp.mid == 7
    assert idresp.is2lq == 1
    assert 0 <= idresp.sid <= 15
    sid = idresp.sid
    counts = env.transaction_counts()
    assert counts["idresp"] == 1
    assert counts["resp"] == 0

    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.opcode == 4  # Get
    assert tl_a.size == 3  # 8-byte mask -> log2(8) bytes
    assert tl_a.source == sid
    assert tl_a.address == 0x1000
    assert tl_a.mask == 0xFF
    assert tl_a.nc == 1
    assert tl_a.mm == 0
    assert env.transaction_counts()["resp"] == 0

    await env.send_tl_d(
        TlDResp(source=sid, denied=0, data=0xCAFEBABE, corrupt=0)
    )
    response = await env.response(timeout_cycles=16)
    assert response.id == sid
    assert response.data == 0xCAFEBABE
    assert response.is2lq == 1
    assert response.error == 0
    assert response.nderr == 0

    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.transaction_counts() == {
        "accepted": 1,
        "idresp": 1,
        "tl_a": 1,
        "tl_d": 1,
        "resp": 1,
        "pending": 0,
        "entries": 0,
        "inflight": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-SINGLE")
@pytest.mark.scenario("S-TLRESP-DATA-NORMAL")
async def test_minimal_store_transaction_api_phases(env):
    await env.reset()
    request = LsqReq.from_mapping(MINIMAL_STORE)
    # Mapping input is validated at the API boundary and accepted as a legal
    # transaction without touching physical pins.
    await env.issue(MINIMAL_STORE, timeout_cycles=8)

    idresp = await env.next_idresp(timeout_cycles=8)
    assert idresp.mid == 3
    assert idresp.is2lq == 0
    assert 0 <= idresp.sid <= 15
    sid = idresp.sid

    tl_a = await env.next_tl_a(timeout_cycles=8)
    assert tl_a.opcode == 1  # Put
    assert tl_a.size == 3
    assert tl_a.source == sid
    assert tl_a.address == 0x2000
    assert tl_a.mask == 0xFF
    assert tl_a.data == request.data
    assert tl_a.nc == 1
    assert tl_a.mm == 0

    # Store responses keep the request data; D.data is not applied to stores.
    await env.send_tl_d(
        TlDResp(source=sid, denied=0, data=0xDEADBEEFCAFEBABE, corrupt=0)
    )
    response = await env.response(timeout_cycles=16)
    assert response.id == sid
    assert response.data == request.data
    assert response.is2lq == 0
    assert response.error == 0
    assert response.nderr == 0

    await env.finish(timeout_cycles=16, observe_cycles=2)
    assert env.transaction_counts()["entries"] == 0
    assert env.transaction_counts()["inflight"] == 0


@pytest.mark.selftest
async def test_response_wait_timeout_is_bounded(env_selftest):
    env = env_selftest
    await env.reset()
    with pytest.raises(EnvTimeout):
        await env.next_resp(timeout_cycles=2)
    assert env.transaction_counts()["resp"] == 0


@pytest.mark.selftest
async def test_finish_reports_outstanding_obligation(env_selftest):
    env = env_selftest
    await env.reset()
    await env.issue(MINIMAL_LOAD, timeout_cycles=8)
    await env.next_idresp(timeout_cycles=8)
    await env.next_tl_a(timeout_cycles=8)

    # No TL D response and no LSQ response were supplied: finish must not
    # fabricate them or reset the DUT to clear the outstanding entry.
    with pytest.raises(AssertionError, match="entries_empty"):
        await env.finish(timeout_cycles=2, observe_cycles=0)
    assert env.transaction_counts()["entries"] == 1
