"""Public transaction API validation and four-phase separation self-checks."""

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import (
    ENTRY_FIELDS,
    H_RESP_FIELDS,
    RESP_PORT_SPEC_WIDTHS,
    HResponse,
    PtwRequest,
    PtwResponse,
    RequestAcceptance,
    RequestOffer,
    Stage1Entry,
    minimal_mode0_leaf_expectation,
)


def _entry_dict(**overrides):
    data = {name: 0 for name in ENTRY_FIELDS}
    data.update({"tag": 0x80402, "ppn": 0x8000, "level": 2, "v": 1})
    data.update(overrides)
    return data


class _Word:
    def __init__(self, value, width):
        self._value = value
        self.width = width

    def as_int(self):
        return self._value


def _response_snapshot(*, override_widths=None):
    widths = dict(RESP_PORT_SPEC_WIDTHS)
    if override_widths:
        widths.update(override_widths)
    snapshot = {name: _Word(0, width) for name, width in widths.items()}
    snapshot["io_resp_bits_source"] = _Word(1, widths["io_resp_bits_source"])
    snapshot["io_resp_bits_resp_pteidx_0"] = _Word(1, widths["io_resp_bits_resp_pteidx_0"])
    return snapshot


@pytest.mark.selftest
def test_request_from_dict_rejects_unknown_and_missing_fields():
    request = PtwRequest.from_dict({"vpn": 0x10, "s2xlate": 0, "source": 1})
    assert request.vpn == 0x10 and request.s2xlate == 0 and request.source == 1
    assert len(request.entries) == 8 and all(isinstance(e, Stage1Entry) for e in request.entries)

    with pytest.raises(ValueError, match="unknown PtwRequest field"):
        PtwRequest.from_dict({"vpn": 0x10, "s2xlate": 0, "source": 1, "bogus": 1})
    with pytest.raises(ValueError, match="missing required PtwRequest field"):
        PtwRequest.from_dict({"vpn": 0x10, "s2xlate": 0})
    with pytest.raises(TypeError, match="mapping"):
        PtwRequest.from_dict([("vpn", 0x10)])
    with pytest.raises(TypeError):
        PtwRequest(vpn=0x10)

    entry = Stage1Entry.from_dict(_entry_dict())
    assert entry.tag == 0x80402
    with pytest.raises(ValueError, match="unknown Stage1Entry field"):
        Stage1Entry.from_dict({**_entry_dict(), "bogus": 1})
    missing = _entry_dict()
    missing.pop("ppn")
    with pytest.raises(ValueError, match="missing required Stage1Entry field"):
        Stage1Entry.from_dict(missing)

    full_entries = [_entry_dict() for _ in range(8)]
    request_with_entries = PtwRequest.from_dict(
        {"vpn": 0x10, "s2xlate": 0, "source": 1, "entries": full_entries}
    )
    assert request_with_entries.entries[0].ppn == 0x8000
    with pytest.raises(ValueError, match="missing required Stage1Entry field"):
        PtwRequest.from_dict(
            {"vpn": 0x10, "s2xlate": 0, "source": 1, "entries": [missing] * 8}
        )


@pytest.mark.selftest
def test_request_ranges_and_relations_are_validated():
    base = {"vpn": 0x10, "s2xlate": 0, "source": 0}
    for bad in (
        {"vpn": 1 << 38},
        {"s2xlate": 4},
        {"l3_hit": 2},
        {"l2_hit": 2},
        {"ppn": 1 << 44},
        {"stage1_hit": 2},
        {"not_super": 2},
        {"jmp_bitmap_check": 2},
        {"bitmap_pte": 1 << 64},
        {"sp_level": 4},
        {"pteidx_slot": 8},
        {"pteidx_slot": -1},
    ):
        with pytest.raises(ValueError):
            PtwRequest(**{**base, **bad})

    with pytest.raises(ValueError, match="exactly 8 stage1 entries"):
        PtwRequest(**base, entries=[Stage1Entry()] * 7)
    with pytest.raises(TypeError, match="Stage1Entry"):
        PtwRequest(**base, entries=[object()] * 8)

    with pytest.raises(ValueError, match="entry.tag"):
        Stage1Entry(tag=1 << 35)
    with pytest.raises(ValueError, match="h_resp.ppn"):
        HResponse(ppn=1 << 38)
    assert HResponse.from_dict({name: 0 for name in H_RESP_FIELDS}).ppn == 0
    with pytest.raises(ValueError, match="missing required HResponse field"):
        HResponse.from_dict({"tag": 0})

    encoded = PtwRequest(**base, pteidx_slot=5).encode()
    for slot in range(8):
        assert encoded[f"io_req_bits_stage1_pteidx_{slot}"] == (1 if slot == 5 else 0)


@pytest.mark.selftest
def test_minimal_transaction_oracle_uses_spec_precision():
    expectation = minimal_mode0_leaf_expectation()
    assert expectation["pte"] == (0x40000 << 10) | 0xDF
    assert expectation["mem_addr"] == 0x1000080
    response = expectation["response"]
    assert response["source"] == 1 and response["s2xlate"] == 0
    assert response["pteidx"] == 0x1 and response["not_super"] == 0
    entry = response["entries"][0]
    assert all(response["entries"][slot] == entry for slot in range(8))
    assert entry == {
        "tag": 0x80402,
        "asid": 0x1234,
        "vmid": 0,
        "n": 0,
        "pbmt": 0,
        "perm_d": 1,
        "perm_a": 1,
        "perm_g": 0,
        "perm_u": 1,
        "perm_x": 1,
        "perm_w": 1,
        "perm_r": 1,
        "level": 2,
        "v": 1,
        "ppn": 0x8000,
        "ppn_low": 0,
        "af": 0,
        "pf": 0,
        "cf": 0,
    }
    assert expectation["spec_widths"]["io_resp_bits_source"] == 2
    assert expectation["spec_widths"]["io_resp_bits_resp_entry_0_tag"] == 35
    assert expectation["spec_widths"]["io_resp_bits_resp_entry_0_ppn"] == 41
    assert expectation["spec_widths"]["io_resp_bits_h_resp_entry_tag"] == 38
    assert expectation["spec_widths"]["io_resp_bits_h_resp_entry_ppn"] == 38


@pytest.mark.selftest
def test_response_records_sampled_widths_and_detects_truncation():
    response = PtwResponse.from_snapshot(_response_snapshot())
    assert response.sampled_widths == RESP_PORT_SPEC_WIDTHS
    assert response.width_mismatches() == {}

    truncated = PtwResponse.from_snapshot(
        _response_snapshot(override_widths={"io_resp_bits_resp_entry_0_tag": 34})
    )
    assert truncated.sampled_widths["io_resp_bits_resp_entry_0_tag"] == 34
    assert truncated.width_mismatches() == {
        "io_resp_bits_resp_entry_0_tag": (35, 34),
    }

    missing = _response_snapshot()
    missing.pop("io_resp_bits_resp_entry_0_tag")
    with pytest.raises(ValueError, match="missing required response port"):
        PtwResponse.from_snapshot(missing)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_api_separates_offer_accept_response_and_finish(uca_ptw_env):
    env = uca_ptw_env
    expectation = minimal_mode0_leaf_expectation()
    request = expectation["request"]
    await env.reset()
    env.mem.set_read_fn(lambda addr: expectation["pte"])
    env.set_csr(**expectation["csr"])

    offer = env.offer_request(request)
    assert isinstance(offer, RequestOffer)
    assert offer.uid == 1 and offer.offer_edge == env.edge_index
    assert env.req_accepts == [] and env.pending_request is request
    assert env.pending_offer is offer
    with pytest.raises(RuntimeError, match="already offered/pending"):
        env.offer_request(PtwRequest(vpn=0x10, s2xlate=0, source=0))

    accept = await env.wait_accepted(timeout_cycles=20)
    assert isinstance(accept, RequestAcceptance)
    assert accept.uid == offer.uid and accept.offer_edge == offer.offer_edge
    assert accept.accept_edge >= offer.offer_edge
    assert accept["request"] is request and accept["edge"] == accept.accept_edge
    assert env.pending_request is None and len(env.req_accepts) == 1
    assert len(env.outstanding) == 1 and len(env.responses) == 0

    response = await env.wait_response(timeout_cycles=60)
    assert isinstance(response, PtwResponse)
    assert response.sampled_edge is not None and response.sampled_edge > accept.accept_edge
    assert response.sampled_widths == RESP_PORT_SPEC_WIDTHS
    assert env.response_width_mismatches(response) == {}
    assert env.mem_requests[0]["addr"] == expectation["mem_addr"]
    observed = {
        key: response.as_dict()[key]
        for key in ("source", "s2xlate", "entries", "pteidx", "not_super")
    }
    env.check("M-ENV-API-MIN", expected=expectation["response"], actual=observed)
    assert env.outstanding == [] and len(env.ll_transfers) == 0
    await env.step(1)
    assert env.output_value("io_req_ready") == 1 and len(env.responses) == 1
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_finish_flags_accepted_request_without_completion(uca_ptw_env):
    env = uca_ptw_env
    await env.reset()
    env.offer_request(PtwRequest(vpn=0x00402010, s2xlate=0, source=1))
    accept = await env.wait_accepted(timeout_cycles=20)
    assert accept.accept_edge >= 0 and len(env.outstanding) == 1
    with pytest.raises(RuntimeError, match="no RESP/LL completion"):
        await env.finish()


@pytest.mark.selftest
@pytest.mark.asyncio
async def test_csr_and_control_range_validation(uca_ptw_env):
    env = uca_ptw_env
    env.set_csr(satp_mode=0, satp_ppn=0x1000, satp_asid=0x1234)
    with pytest.raises(ValueError, match="io_csr_satp_mode"):
        env.set_csr(satp_mode=16)
    with pytest.raises(ValueError, match="io_csr_satp_asid"):
        env.set_csr(satp_asid=1 << 16)
    with pytest.raises(ValueError, match="io_csr_satp_ppn"):
        env.set_csr(satp_ppn=1 << 44)
    with pytest.raises(KeyError, match="unknown control pin"):
        env.set_control(io_req_valid=1)
    with pytest.raises(ValueError, match="reset"):
        env.set_control(reset=2)
