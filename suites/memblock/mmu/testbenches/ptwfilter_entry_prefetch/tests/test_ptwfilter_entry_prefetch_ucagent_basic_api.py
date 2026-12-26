"""Public transaction API and boundary-validation tests.

The pure selftest validates transaction admission rules.  The @pytest.mark.api
case exercises the real DUT through the public environment methods only and
checks the distinction between emission, acceptance, PTW issue and response
completion.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent import SPEC_WIDTHS
from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent.transactions import (
    Csr,
    Response,
    TlbRequest,
    TransactionValidationError,
)


REQUEST_FIELDS = {
    "valid": 1,
    "vpn": 0x12340,
    "s2xlate": 0,
    "getGpa": 1,
    "fromHwPrefetch": 0,
}

RESPONSE_FIELDS = {
    "valid": 1,
    "s2xlate": 0,
    "s1_entry_tag": 0x12340 >> 3,
    "s1_entry_asid": 3,
    "s1_entry_vmid": 0,
    "s1_entry_n": 0,
    "s1_entry_perm_g": 0,
    "s1_entry_level": 0,
    "s1_addr_low": 0,
    "s1_valididx": 1,
    "s2_entry_tag": 0,
    "s2_entry_vmid": 0,
    "s2_entry_n": 0,
    "s2_entry_level": 0,
}


def _mode0_response(vpn, *, asid=3, perm_g=0):
    """Build a legal mode-0 response whose tag/level/valididx match ``vpn``."""
    return {
        "valid": 1,
        "s2xlate": 0,
        "s1_entry_tag": vpn >> 3,
        "s1_entry_asid": asid,
        "s1_entry_vmid": 0,
        "s1_entry_n": 0,
        "s1_entry_perm_g": perm_g,
        "s1_entry_level": 0,
        "s1_addr_low": 0,
        "s1_valididx": 1 << (vpn & 0x7),
        "s2_entry_tag": 0,
        "s2_entry_vmid": 0,
        "s2_entry_n": 0,
        "s2_entry_level": 0,
    }


@pytest.mark.selftest
def test_transaction_mapping_validation():
    """Unknown, missing and out-of-range fields are rejected at admission."""
    req = TlbRequest.from_mapping(REQUEST_FIELDS)
    assert req.key == (0x12340, 0)
    missing = dict(REQUEST_FIELDS)
    missing.pop("fromHwPrefetch")
    with pytest.raises(TransactionValidationError) as excinfo:
        TlbRequest.from_mapping(missing)
    assert "missing=['fromHwPrefetch']" in str(excinfo.value)
    extra = dict(REQUEST_FIELDS, unknown=1)
    with pytest.raises(TransactionValidationError) as excinfo:
        TlbRequest.from_mapping(extra)
    assert "unknown=['unknown']" in str(excinfo.value)
    with pytest.raises(ValueError):
        TlbRequest.from_mapping(dict(REQUEST_FIELDS, vpn=1 << 38))
    with pytest.raises(ValueError):
        TlbRequest.from_mapping(dict(REQUEST_FIELDS, valid=2))
    with pytest.raises(TypeError):
        TlbRequest(**REQUEST_FIELDS, extra_field=0)

    resp = Response.from_mapping(RESPONSE_FIELDS)
    assert resp.s1_entry_asid == 3
    with pytest.raises(TransactionValidationError):
        Response.from_mapping(
            {k: v for k, v in RESPONSE_FIELDS.items() if k != "s1_valididx"}
        )
    with pytest.raises(TransactionValidationError):
        Response.from_mapping(dict(RESPONSE_FIELDS, s1_entry_unknown=0))
    with pytest.raises(ValueError):
        Response.from_mapping(dict(RESPONSE_FIELDS, s1_entry_tag=1 << 35))

    csr = Csr.from_mapping(
        {"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 0}
    )
    assert csr.satp_asid == 3
    with pytest.raises(TransactionValidationError):
        Csr.from_mapping({"satp_asid": 3})
    with pytest.raises(TransactionValidationError):
        Csr.from_mapping(
            {"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 0, "extra": 0}
        )
    with pytest.raises(ValueError):
        Csr.from_mapping(
            {"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 1 << 16}
        )


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-ATTR")
async def test_basic_api_offer_issue_response_finish(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Exercise offer/issue/response/finish and first-attribute retention."""
    env = uca_ptwfilter_entry_prefetch_env
    env.set_csr({"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 0})

    with pytest.raises(TransactionValidationError):
        env.set_csr({"satp_asid": 3})
    with pytest.raises(TransactionValidationError):
        await env.send_request(
            0,
            {
                "valid": 1,
                "vpn": 0x12340,
                "s2xlate": 0,
                "getGpa": 1,
            },
        )
    with pytest.raises(TransactionValidationError):
        await env.send_request(0, dict(REQUEST_FIELDS, extra=1))
    with pytest.raises(ValueError):
        await env.send_request(3, REQUEST_FIELDS)

    await env.reset()

    offered = await env.send_request(0, REQUEST_FIELDS)
    assert offered.emitted is True
    assert offered.accepted is True
    assert offered.suppression is None
    assert offered.result.actual.ptw_req_valid == 0

    duplicate = await env.send_request(
        0,
        {
            "valid": 1,
            "vpn": 0x12340,
            "s2xlate": 0,
            "getGpa": 0,
            "fromHwPrefetch": 1,
        },
    )
    assert duplicate.emitted is True
    assert duplicate.accepted is False
    assert duplicate.suppression == "duplicate"

    issue = await env.wait_issue(ready=1, timeout_cycles=4)
    assert issue.key == (0x12340, 0)
    assert issue.result.issue_fired is True

    first = await env.deliver_response(RESPONSE_FIELDS)
    assert first.refill == 1
    assert first.getGpa == 1
    assert first.fromHwPrefetch == 0
    ut_check(
        "M-ALLOC-PREFETCH-ATTR",
        expected={"refill": 1, "getGpa": 1, "fromHwPrefetch": 0},
        actual={
            "refill": first.refill,
            "getGpa": first.getGpa,
            "fromHwPrefetch": first.fromHwPrefetch,
        },
    )
    assert first.sampled_widths == {
        port: SPEC_WIDTHS[port] for port in first.sampled_widths
    }
    assert first.spec_widths == first.sampled_widths

    reaccepted = await env.send_request(
        0,
        {
            "valid": 1,
            "vpn": 0x12340,
            "s2xlate": 0,
            "getGpa": 0,
            "fromHwPrefetch": 1,
        },
    )
    assert reaccepted.accepted is True
    assert reaccepted.suppression is None

    second = await env.deliver_response(RESPONSE_FIELDS)
    assert second.refill == 1
    assert second.getGpa == 0
    assert second.fromHwPrefetch == 1

    report = await env.finish(observe_cycles=1, require_drained=True)
    assert report.conserved is True
    assert report.accepted_total == 2
    assert report.released_total == 2
    assert report.cancelled_total == 0
    assert report.outstanding == 0
    assert report.response_beats == 2
    assert report.refill_total == 2
    assert report.issued_total == 1


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-MATCH")
async def test_api_mode0_response_match_and_reissue(uca_ptwfilter_entry_prefetch_env, ut_check):
    """Mode-0 wrong-ASID miss, correct hit/release and reissue on the real DUT."""
    env = uca_ptwfilter_entry_prefetch_env
    env.set_csr({"satp_asid": 3, "vsatp_asid": 0, "hgatp_vmid": 0})
    await env.reset()

    request = {
        "valid": 1,
        "vpn": 0x12342,
        "s2xlate": 0,
        "getGpa": 1,
        "fromHwPrefetch": 0,
    }
    offered = await env.send_request(0, request)
    assert offered.emitted is True
    assert offered.accepted is True
    assert offered.suppression is None

    issue = await env.wait_issue(ready=1, timeout_cycles=4)
    assert issue.key == (0x12342, 0)
    assert issue.result.issue_fired is True

    wrong_asid = await env.deliver_response(
        _mode0_response(0x12342, asid=4)
    )
    assert wrong_asid.refill == 0
    still_occupied = await env.send_request(0, request)
    assert still_occupied.emitted is True
    assert still_occupied.accepted is False
    assert still_occupied.suppression == "duplicate"
    ut_check(
        "M-RETURN-WRONG-ASID",
        expected={
            "refill": 0,
            "reoffer_accepted": False,
            "reoffer_suppression": "duplicate",
        },
        actual={
            "refill": wrong_asid.refill,
            "reoffer_accepted": still_occupied.accepted,
            "reoffer_suppression": still_occupied.suppression,
        },
    )

    correct = await env.deliver_response(
        _mode0_response(0x12342, asid=3)
    )
    assert correct.refill == 1
    assert correct.getGpa == 1
    assert correct.fromHwPrefetch == 0
    assert correct.result.actual.ptw_req_valid == 0
    ut_check(
        "M-RETURN-CORRECT",
        expected={"refill": 1, "getGpa": 1, "fromHwPrefetch": 0},
        actual={
            "refill": correct.refill,
            "getGpa": correct.getGpa,
            "fromHwPrefetch": correct.fromHwPrefetch,
        },
    )

    reoffer = await env.send_request(
        0,
        {
            "valid": 1,
            "vpn": 0x12342,
            "s2xlate": 0,
            "getGpa": 0,
            "fromHwPrefetch": 1,
        },
    )
    assert reoffer.emitted is True
    assert reoffer.accepted is True
    assert reoffer.suppression is None

    reissue = await env.wait_issue(ready=1, timeout_cycles=4)
    assert reissue.key == (0x12342, 0)
    assert reissue.result.issue_fired is True
    ut_check(
        "M-RETURN-REISSUE",
        expected={
            "reoffer_accepted": True,
            "reissue_key": (0x12342, 0),
            "reissue_fired": True,
        },
        actual={
            "reoffer_accepted": reoffer.accepted,
            "reissue_key": reissue.key,
            "reissue_fired": reissue.result.issue_fired,
        },
    )

    released = await env.deliver_response(
        _mode0_response(0x12342, asid=3)
    )
    assert released.refill == 1
    assert released.getGpa == 0
    assert released.fromHwPrefetch == 1

    report = await env.finish(observe_cycles=1, require_drained=True)
    assert report.conserved is True
    assert report.accepted_total == 2
    assert report.released_total == 2
    assert report.cancelled_total == 0
    assert report.outstanding == 0
    assert report.issued_total == 2
    assert report.response_beats == 3
    assert report.refill_total == 2
