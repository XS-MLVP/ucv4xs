"""Self-checks for the public transaction API and its validation logic.

These verify constructor validation (unknown/missing fields, legal ranges),
specification-precision fixed answers, and that the public methods are callable
on the real DUT.  They are marked selftest/envcheck and do not claim DUT
functional coverage credit.
"""

import pytest
from toffee import Scoreboard, ScoreboardMismatch

from suites.memblock.mmu.testbenches.ptwfilter_entry.env.ucagent.transactions import (
    ContextSelection,
    EarlyTransaction,
    IngressRequest,
    MINIMAL_VPN,
    PTWFilterEntryTransactions,
    ReplyTransaction,
    TransactionNotSettled,
    TransactionTimeout,
    TransactionValidationError,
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


def _project(exchange, expected):
    values = {}
    for port in expected:
        if port == "io_ptw_req_0_valid":
            values[port] = exchange.issue.valid
        elif port == "io_ptw_req_0_bits_vpn":
            values[port] = exchange.issue.vpn
        elif port == "io_ptw_req_0_bits_s2xlate":
            values[port] = exchange.issue.s2xlate
        elif port == "io_hint_req_0_id":
            values[port] = exchange.tickets[0].ticket_id
        elif port == "io_hint_req_0_full":
            values[port] = exchange.tickets[0].ticket_full
        elif port == "io_hint_req_1_id":
            values[port] = exchange.tickets[1].ticket_id
        elif port == "io_hint_req_1_full":
            values[port] = exchange.tickets[1].ticket_full
        elif port == "io_hint_req_2_id":
            values[port] = exchange.tickets[2].ticket_id
        elif port == "io_hint_req_2_full":
            values[port] = exchange.tickets[2].ticket_full
        elif port == "io_refill":
            values[port] = exchange.result.refill
        elif port == "io_hint_resp_valid":
            values[port] = exchange.result.hint_resp_valid
        elif port == "io_fastHint_valid":
            values[port] = exchange.notice.valid
        else:
            raise AssertionError(f"unhandled expected port {port}")
    return values


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_validation_controls():
    request = minimal_legal_ingress()
    assert request == IngressRequest.from_mapping(request.as_dict())
    assert request.lane == 0 and request.vpn == MINIMAL_VPN and request.valid == 1

    fields = request.as_dict()
    unknown = dict(fields)
    unknown["bogus"] = 1
    with pytest.raises(TransactionValidationError, match="unknown fields"):
        IngressRequest.from_mapping(unknown)

    missing = dict(fields)
    missing.pop("vpn")
    with pytest.raises(TransactionValidationError, match="missing fields"):
        IngressRequest.from_mapping(missing)

    with pytest.raises(TransactionValidationError, match="38-bit"):
        IngressRequest(lane=0, vpn=1 << 38, s2xlate=0, get_gpa=0, from_hw_prefetch=0, valid=1)
    with pytest.raises(TransactionValidationError, match="unsigned"):
        IngressRequest(lane=0, vpn=-1, s2xlate=0, get_gpa=0, from_hw_prefetch=0, valid=1)
    with pytest.raises(TransactionValidationError, match="integer"):
        IngressRequest(lane=0, vpn="12", s2xlate=0, get_gpa=0, from_hw_prefetch=0, valid=1)
    with pytest.raises(TypeError):
        IngressRequest(lane=0, vpn=1, s2xlate=0, get_gpa=0, from_hw_prefetch=0)

    reply = minimal_legal_reply()
    assert ReplyTransaction.from_mapping(reply.as_dict()) == reply
    reply_bad = dict(reply.as_dict())
    reply_bad["s1_entry_vmid"] = 1 << 14
    with pytest.raises(TransactionValidationError, match="s1_entry_vmid"):
        ReplyTransaction.from_mapping(reply_bad)

    early = minimal_legal_early()
    assert EarlyTransaction.from_mapping(early.as_dict()) == early
    with pytest.raises(TransactionValidationError):
        EarlyTransaction(valid=1, s2xlate=4, s1_entry_tag=0, s1_addr_low=0, s2_entry_tag=0)

    context = ContextSelection(satp_asid=0xFFFF, vsatp_asid=0, hgatp_vmid=0x3FFF)
    assert ContextSelection.from_mapping(context.as_dict()) == context
    with pytest.raises(TransactionValidationError):
        ContextSelection(satp_asid=1 << 16, vsatp_asid=0, hgatp_vmid=0)

    expectations = minimal_independent_expectations()
    assert {item.name for item in expectations} >= {
        "MIN-EMPTY-IDLE",
        "MIN-INGRESS-OFFER-EMPTY",
        "MIN-ISSUE-NEXT-CYCLE",
        "MIN-REPLY-NOMATCH-EMPTY",
        "MIN-EARLY-NOHIT-SAMPLE",
        "MIN-EARLY-NOHIT-NEXT",
    }
    for expectation in expectations:
        expectation.validate_spec_precision()
    issue_expected = _expectation("MIN-ISSUE-NEXT-CYCLE")
    assert issue_expected.spec_widths["io_ptw_req_0_bits_vpn"] == 38
    assert issue_expected.expected["io_ptw_req_0_bits_vpn"] == MINIMAL_VPN


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_transaction_api_minimal_roundtrip(uca_ptwfilter_entry_env):
    env = uca_ptwfilter_entry_env
    assert isinstance(env.transactions, PTWFilterEntryTransactions)
    assert env.api is env.transactions
    api = env.transactions

    await api.reset()
    with pytest.raises(TransactionTimeout, match="Issue valid not observed"):
        await api.wait_issue(1, ready=1)

    ingress_expected = _expectation("MIN-INGRESS-OFFER-EMPTY")
    offer = await api.offer_ingress(minimal_legal_ingress())
    assert len(offer.offers) == 1 and offer.offers[0].kind == "ingress"
    assert offer.offers[0].fields["vpn"] == MINIMAL_VPN
    assert offer.offers[0].driven["io_tlb_req_0_bits_vpn"] == MINIMAL_VPN
    assert len(offer.edge_sampled_ingress) == 1
    assert offer.handshake_acceptances == ()
    assert offer.width_mismatches == {}
    assert offer.tickets[0].sampled_widths == {"ticket_id": 4, "ticket_full": 1}
    assert offer.tickets[0].spec_widths == {"ticket_id": 4, "ticket_full": 1}
    assert offer.tickets[0].width_mismatches == {}
    Scoreboard("API-MIN-INGRESS").check(
        expected=dict(ingress_expected.expected),
        actual=_project(offer, ingress_expected.expected),
    )
    with pytest.raises(TransactionValidationError, match="not exported"):
        offer.ticket(3)

    with pytest.raises(ScoreboardMismatch, match="API-WIDTH-NEG"):
        Scoreboard("API-WIDTH-NEG").check(
            expected=offer.tickets[0].spec_widths,
            actual={"ticket_id": 3, "ticket_full": 1},
        )

    issue_expected = _expectation("MIN-ISSUE-NEXT-CYCLE")
    issue = await api.wait_issue(1, ready=1)
    assert issue.issue_accepted is True
    assert len(issue.handshake_acceptances) == 1
    assert issue.handshake_acceptances[0].kind == "issue_handshake"
    Scoreboard("API-MIN-ISSUE").check(
        expected=dict(issue_expected.expected),
        actual=_project(issue, issue_expected.expected),
    )

    reply_expected = _expectation("MIN-REPLY-NOMATCH-EMPTY")
    reply_exchange = await api.send_reply(minimal_legal_reply())
    assert len(reply_exchange.offers) == 1 and reply_exchange.offers[0].kind == "reply"
    assert reply_exchange.result.observed_fields() == {"refill": 0, "hint_resp_valid": 0}
    Scoreboard("API-MIN-REPLY").check(
        expected=dict(reply_expected.expected),
        actual=_project(reply_exchange, reply_expected.expected),
    )

    sample_expected = _expectation("MIN-EARLY-NOHIT-SAMPLE")
    next_expected = _expectation("MIN-EARLY-NOHIT-NEXT")
    early_pair = await api.send_early(minimal_legal_early())
    assert early_pair.output_exchange.cycle == early_pair.sample_exchange.cycle + 1
    assert early_pair.response.observed_fields() == {"valid": 0}
    Scoreboard("API-MIN-EARLY-SAMPLE").check(
        expected=dict(sample_expected.expected),
        actual=_project(early_pair.sample_exchange, sample_expected.expected),
    )
    Scoreboard("API-MIN-EARLY-NEXT").check(
        expected=dict(next_expected.expected),
        actual=_project(early_pair.output_exchange, next_expected.expected),
    )
    assert api.ledger["pending_notice_observations"] == 0

    await api.offer_early(minimal_legal_early())
    with pytest.raises(TransactionNotSettled, match="Notice window"):
        await api.finish()
    resolved = await api.wait_notice()
    assert resolved.pending_notice_before is True
    assert resolved.pending_notice_after is False
    report = await api.finish(observe_cycles=0)
    assert report.ok is True
    assert report.outstanding_notice_observations == 0
