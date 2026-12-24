"""Transaction-API interface self-checks.

These exercise the API contract itself: legal-domain and unknown/missing-field
rejection, the independent expected mapping, and the offer -> accept -> issue ->
complete lifecycle on the real native DUT.  They are marked ``selftest`` and
``envcheck`` so they are not counted as DUT functional coverage; the dedicated
``@pytest.mark.api`` functional cases are added in the API functional stage.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.env.api import (
    IllegalDomainError,
    IssueQueueAPI,
    MissingFieldError,
    UnknownFieldError,
    expected_issued_fields,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_rejects_unknown_and_missing_identity_fields():
    api = IssueQueueAPI(None)

    with pytest.raises(MissingFieldError):
        api.make_request(0)
    with pytest.raises(MissingFieldError):
        api.make_request(0, opcode=0x1)
    with pytest.raises(UnknownFieldError):
        api.make_request(0, opcode=0x1, robIdx_value=2, not_a_field=3)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_rejects_out_of_range_and_illegal_vp_psrc():
    api = IssueQueueAPI(None)

    with pytest.raises(IllegalDomainError):
        api.make_request(0, opcode=0x1, robIdx_value=256)
    with pytest.raises(IllegalDomainError):
        api.make_request(0, opcode=0x1, robIdx_value=1, imm=1 << 32)
    with pytest.raises(IllegalDomainError):
        api.make_request(0, opcode=0x1, robIdx_value=1, srcType_0=0x4, psrc_0=0x80)

    legal = api.make_request(0, opcode=0x1, robIdx_value=1, srcType_0=0x4, psrc_0=0x7F)
    assert legal.payload["psrc_0"] == 0x7F


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_expected_mapping_is_independent():
    api = IssueQueueAPI(None)
    request = api.make_request(
        0,
        opcode=0x123,
        robIdx_value=5,
        selImm=0xA,
        imm=0xFFFFFFE5,
        srcType_0=0b111,
        psrc_0=0x3C,
        v0Ren=1,
        psrcV0=0x11,
    )

    expected = expected_issued_fields(request)
    assert expected["opcode"] == 0x123
    assert expected["robIdx_value"] == 5
    assert expected["imm"] == 0x05
    assert expected["immType"] == 0xA
    assert expected["gpRen_0"] == 1
    assert expected["fpRen_0"] == 1
    assert expected["vpRen_0"] == 1
    assert expected["psrc_0"] == 0x3C
    assert expected["psrcV0_valid"] == 1
    assert expected["psrcV0_bits"] == 0x11


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_minimal_legal_transaction_offer_accept_issue_complete(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    await env.reset()

    request = env.make_request(0, opcode=0x123, robIdx_value=5, latency=2)
    handle = (await env.offer(request))[0]

    assert handle.offered is True
    assert handle.accepted is True
    assert handle.suppressed is False
    assert int(handle.accept_snapshot.group("status")["validNum"]) == 1

    issue = await env.wait_issue(timeout_cycles=8)
    assert issue.identity == (0, 5, 0x123)
    env.bind_issue(handle, issue)
    env.check_issue(request, issue)

    settled = await env.respond_success(handle, channel="is1")
    assert int(settled.group("status")["validNum"]) == 0
    assert handle.completed is True
    env.finish_transactions()
