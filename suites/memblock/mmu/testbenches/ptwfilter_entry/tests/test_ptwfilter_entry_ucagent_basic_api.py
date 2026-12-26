"""Basic transaction-API functional tests on the real PTWFilterEntry_1 DUT.

Each test drives the DUT only through the public transaction API exposed by
``env.transactions`` (never raw pins), waits for the contract-defined first
response, compares it with the independent fixed-answer expectations derived
from ``PTWFilterEntry_1/component_spec.md``, and closes with a bounded
``finish()`` check.  Matrix ids follow the verification specification.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry.env.ucagent.transactions import (
    PTWFilterEntryTransactions,
    minimal_independent_expectations,
    minimal_legal_early,
    minimal_legal_ingress,
    minimal_legal_reply,
)


def _expectation(name):
    for expectation in minimal_independent_expectations():
        if expectation.name == name:
            return expectation
    raise AssertionError(f"missing independent expectation {name}")


def _subset(expected, keys):
    return {key: expected[key] for key in keys}


def _project_issue(exchange):
    return {
        "io_ptw_req_0_valid": exchange.issue.valid,
        "io_ptw_req_0_bits_vpn": exchange.issue.vpn,
        "io_ptw_req_0_bits_s2xlate": exchange.issue.s2xlate,
    }


def _project_tickets(exchange):
    return {
        "io_hint_req_0_id": exchange.tickets[0].ticket_id,
        "io_hint_req_0_full": exchange.tickets[0].ticket_full,
        "io_hint_req_1_id": exchange.tickets[1].ticket_id,
        "io_hint_req_1_full": exchange.tickets[1].ticket_full,
        "io_hint_req_2_id": exchange.tickets[2].ticket_id,
        "io_hint_req_2_full": exchange.tickets[2].ticket_full,
    }


def _project_result(exchange):
    return {
        "io_refill": exchange.result.refill,
        "io_hint_resp_valid": exchange.result.hint_resp_valid,
        "io_fastHint_valid": exchange.notice.valid,
    }


@pytest.mark.api
@pytest.mark.scenario("SC-SEND-BASIC")
@pytest.mark.scenario("SC-ALLOC-BASIC")
@pytest.mark.asyncio
async def test_basic_api_issue_roundtrip(uca_ptwfilter_entry_env, ut_check):
    """Offer one ingress request, wait for its Issue handshake and settle."""
    env = uca_ptwfilter_entry_env
    api = env.transactions
    assert isinstance(api, PTWFilterEntryTransactions)

    empty = _expectation("MIN-EMPTY-IDLE")
    ingress_expected = _expectation("MIN-INGRESS-OFFER-EMPTY")
    issue_expected = _expectation("MIN-ISSUE-NEXT-CYCLE")

    release = await api.reset()
    ut_check(
        "M-SEND-BASIC-01",
        expected=_subset(empty.expected, ("io_ptw_req_0_valid",)),
        actual=_subset(_project_issue(release), ("io_ptw_req_0_valid",)),
    )

    offer = await api.offer_ingress(minimal_legal_ingress())
    assert len(offer.offers) == 1 and offer.offers[0].kind == "ingress"
    assert offer.offers[0].driven["io_tlb_req_0_bits_vpn"] == ingress_expected.stimulus[
        "io_tlb_req_0_bits_vpn"
    ]
    ut_check(
        "M-ALLOC-BASIC-01",
        expected=_subset(
            ingress_expected.expected, ("io_hint_req_0_id", "io_hint_req_0_full")
        ),
        actual=_subset(
            _project_tickets(offer), ("io_hint_req_0_id", "io_hint_req_0_full")
        ),
    )
    ut_check(
        "M-SEND-BASIC-01",
        expected=_subset(empty.expected, ("io_ptw_req_0_valid",)),
        actual=_subset(_project_issue(offer), ("io_ptw_req_0_valid",)),
    )

    issue = await api.wait_issue(1, ready=1)
    assert issue.issue_accepted is True
    assert len(issue.handshake_acceptances) == 1
    issue_keys = (
        "io_ptw_req_0_valid",
        "io_ptw_req_0_bits_vpn",
        "io_ptw_req_0_bits_s2xlate",
    )
    ut_check(
        "M-SEND-BASIC-02",
        expected=_subset(issue_expected.expected, issue_keys),
        actual=_subset(_project_issue(issue), issue_keys),
    )

    (idle,) = await api.idle(1)
    duplicate = await api.offer_ingress(minimal_legal_ingress())
    (after_duplicate,) = await api.idle(1)
    expected_settled = {
        "io_ptw_req_0_valid": empty.expected["io_ptw_req_0_valid"],
        "io_hint_req_0_id": ingress_expected.expected["io_hint_req_0_id"],
        "io_hint_req_0_full": ingress_expected.expected["io_hint_req_0_full"],
    }
    actual_settled = {
        "io_ptw_req_0_valid": after_duplicate.issue.valid,
        "io_hint_req_0_id": duplicate.tickets[0].ticket_id,
        "io_hint_req_0_full": duplicate.tickets[0].ticket_full,
    }
    ut_check("M-SEND-BASIC-03", expected=expected_settled, actual=actual_settled)
    assert idle.issue.valid == empty.expected["io_ptw_req_0_valid"]

    report = await api.finish(timeout_cycles=4, observe_cycles=2, expect_quiescent=True)
    assert report.ok is True
    assert report.quiescent is True
    assert report.outstanding_notice_observations == 0
    assert report.accepted["issue_handshakes"] == 1


@pytest.mark.api
@pytest.mark.scenario("SC-RETURN-NOMATCH")
@pytest.mark.asyncio
async def test_basic_api_reply_nomatch(uca_ptwfilter_entry_env, ut_check):
    """A valid Reply on an empty table yields no refill or hint."""
    env = uca_ptwfilter_entry_env
    api = env.transactions
    reply_expected = _expectation("MIN-REPLY-NOMATCH-EMPTY")

    await api.reset()
    reply_exchange = await api.send_reply(minimal_legal_reply())
    assert len(reply_exchange.offers) == 1 and reply_exchange.offers[0].kind == "reply"
    keys = ("io_refill", "io_hint_resp_valid", "io_fastHint_valid")
    ut_check(
        "M-RET-NOM-03",
        expected=_subset(reply_expected.expected, keys),
        actual=_subset(_project_result(reply_exchange), keys),
    )
    assert reply_exchange.result.observed_fields() == {
        "refill": 0,
        "hint_resp_valid": 0,
    }

    report = await api.finish(timeout_cycles=4, observe_cycles=1, expect_quiescent=True)
    assert report.ok is True
    assert report.quiescent is True


@pytest.mark.api
@pytest.mark.scenario("SC-FAST-EXACT")
@pytest.mark.asyncio
async def test_basic_api_early_nohit(uca_ptwfilter_entry_env, ut_check):
    """A valid Early on an empty table produces no Notice in sample or next cycle."""
    env = uca_ptwfilter_entry_env
    api = env.transactions
    sample_expected = _expectation("MIN-EARLY-NOHIT-SAMPLE")
    next_expected = _expectation("MIN-EARLY-NOHIT-NEXT")

    await api.reset()
    pair = await api.send_early(minimal_legal_early())
    assert pair.output_exchange.cycle == pair.sample_exchange.cycle + 1
    keys = ("io_refill", "io_hint_resp_valid", "io_fastHint_valid")
    ut_check(
        "M-FAST-EXACT-02",
        expected=[
            ("sample", _subset(sample_expected.expected, keys)),
            ("next", _subset(next_expected.expected, keys)),
        ],
        actual=[
            ("sample", _subset(_project_result(pair.sample_exchange), keys)),
            ("next", _subset(_project_result(pair.output_exchange), keys)),
        ],
    )
    assert pair.response.observed_fields() == {"valid": 0}
    assert api.ledger["pending_notice_observations"] == 0

    report = await api.finish(timeout_cycles=4, observe_cycles=1, expect_quiescent=True)
    assert report.ok is True
    assert report.quiescent is True
