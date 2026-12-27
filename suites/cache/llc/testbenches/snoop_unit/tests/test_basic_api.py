"""Basic real-DUT transaction API scenario for SnoopUnit."""

import pytest

from suites.cache.llc.testbenches.snoop_unit.env import OUTPUT_WIDTHS, Request


REQUEST = Request(
    set=0x1A2B,
    bank=0b10,
    tag=0x4C5D6E7,
    repl_snp=0,
    snp_vec_0=1,
    txn_id=0x321,
    chi_opcode=0x26,
    ret_to_src=1,
)


def _expected_payload(request: Request) -> tuple[int, ...]:
    """Independent O-HIST payload derived from the accepted request only."""
    return (
        request.set,
        request.bank,
        request.tag,
        request.snp_vec_0,
        request.txn_id,
        request.chi_opcode,
        request.ret_to_src,
    )


def _observed_payload(response) -> tuple[int, ...]:
    output = response.output
    return (
        output.set,
        output.bank,
        output.tag,
        output.snp_vec_0,
        output.txn_id,
        output.chi_opcode,
        output.ret_to_src,
    )


@pytest.mark.api
@pytest.mark.scenario("S-BYPASS-EMPTY-READY")
async def test_basic_bypass_transaction_offer_response_and_settle(snoop_unit_env):
    """Run one complete bypass request through response and bounded settlement."""
    await snoop_unit_env.reset()

    offer = await snoop_unit_env.offer(REQUEST, out_ready=1)
    assert offer.accepted is True
    assert offer.prediction.bypass_handshake is True
    assert offer.response is not None

    response = offer.response
    assert response.cycle_index == offer.cycle_index
    assert response.accepted_cycle == offer.cycle_index
    assert response.source == "bypass"
    assert response.output.valid == 1
    assert dict(response.sampled_widths) == OUTPUT_WIDTHS

    snoop_unit_env.compare(
        "M-BYPASS-PAYLOAD",
        expected=_expected_payload(REQUEST),
        actual=_observed_payload(response),
    )
    snoop_unit_env.compare(
        "M-BYPASS-CONST",
        expected=(0, 0, 1),
        actual=(
            response.output.fwd_nid,
            response.output.fwd_txn_id,
            response.output.do_not_go_to_sd,
        ),
    )

    idle_results = await snoop_unit_env.drain(16)
    idle_responses = [result for result in idle_results if result.response is not None]
    assert idle_responses == []

    snoop_unit_env.compare(
        "M-BYPASS-SAMECYCLE",
        expected=(1, 1, 1, 0),
        actual=(
            response.output.valid,
            int(offer.accepted),
            len(snoop_unit_env.handshakes),
            len(idle_responses),
        ),
    )

    entries = snoop_unit_env.ledger_entries()
    assert len(entries) == 1
    assert entries[0].uid == response.uid
    assert entries[0].status == "completed"

    summary = await snoop_unit_env.finish()
    assert summary.offered == 1
    assert summary.accepted == 1
    assert summary.completed == 1
    assert summary.cancelled == 0
    assert summary.outstanding == 0
