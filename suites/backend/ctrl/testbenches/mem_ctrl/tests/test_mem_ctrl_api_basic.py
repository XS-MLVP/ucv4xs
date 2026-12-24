"""Basic transaction API self-checks for the real MemCtrl environment.

The pure tests pin the admission rules (unknown key, missing key, illegal
lane/width, duplicate lane).  The two real-DUT cases exercise the minimum
legal transactions that this stage needs:

* one store allocation followed by a non-store query, compared with the
  independent LFST expectation;
* one SSIT update followed by two reads, compared with the shared new ssid
  that the independent model predicts for a pair of aliasing endpoints after
  the confirmed 1024-edge reset scrub.

Neither case claims the full MemCtrl functional template.  Every edge is
driven through the existing single Execution; the tests never touch a pin or
call Step.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.api import (
    IllegalEncodingError,
    MemCtrlApiMixin,
    MissingFieldError,
    UnknownFieldError,
    validate_many,
    validate_transaction,
)
from suites.backend.ctrl.testbenches.mem_ctrl.env.model import (
    SsitExpectation,
    dispatch_hit_after_allocation,
    folded_pc_ssid,
    ssit_hit_after_update,
)


def _accepted_image(receipt):
    """The accepting edge must carry exactly the non-idle issued pins."""

    driven = {name: value for name, value in receipt.issue.image.items() if value}
    assert driven, "an issued transaction must drive at least one non-idle pin"
    sampled = {name: receipt.accept.snapshot.pin(name) for name in driven}
    assert sampled == driven


@pytest.mark.selftest
def test_api_rejects_unknown_missing_illegal_and_duplicate_fields():
    with pytest.raises(UnknownFieldError):
        validate_transaction(
            "update", {"valid": 1, "ldpc": 1, "stpc": 2, "bogus": 0}
        )
    with pytest.raises(MissingFieldError):
        validate_transaction("update", {"valid": 1, "ldpc": 1})
    with pytest.raises(IllegalEncodingError):
        validate_transaction("read", {"lane": 8, "ren": 1, "raddr": 0})
    with pytest.raises(IllegalEncodingError):
        validate_transaction(
            "dispatch",
            {
                "lane": 0,
                "valid": 2,
                "isstore": 0,
                "ssid": 0,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0,
            },
        )
    with pytest.raises(IllegalEncodingError):
        validate_many(
            "dispatch",
            [
                {
                    "lane": 0,
                    "valid": 1,
                    "isstore": 1,
                    "ssid": 1,
                    "first_flag": 0,
                    "second_flag": 0,
                    "value": 1,
                },
                {
                    "lane": 0,
                    "valid": 1,
                    "isstore": 1,
                    "ssid": 2,
                    "first_flag": 0,
                    "second_flag": 0,
                    "value": 2,
                },
            ],
        )
    with pytest.raises(IllegalEncodingError):
        validate_many("read", [{"lane": 0, "ren": 0, "raddr": 0}])


@pytest.mark.selftest
async def test_typed_api_reports_missing_and_unknown_fields():
    api = MemCtrlApiMixin()
    with pytest.raises(MissingFieldError):
        await api.set_csr(
            lvpred_disable=0, no_spec_load=0, storeset_wait_store=0
        )
    with pytest.raises(UnknownFieldError):
        await api.set_csr(
            lvpred_disable=0,
            no_spec_load=0,
            storeset_wait_store=0,
            lvpred_timeout=0,
            bogus=1,
        )


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_folded_pc_ssid_fixed_answers():
    assert folded_pc_ssid(0x000) == 0x00
    assert folded_pc_ssid(0x0A5) == 0x27
    assert folded_pc_ssid(0x0E4) == 0x27  # different PC, same folded ssid
    assert folded_pc_ssid(0x200) == 0x08
    assert folded_pc_ssid(0x3FF) == 0x30
    assert ssit_hit_after_update(0x0A5, 0x0E4) == SsitExpectation(
        valid=1, ssid=0x27, strict=0
    )
    # The both-miss shared value is not documented for mismatched folds, so
    # the oracle refuses to invent one.
    with pytest.raises(ValueError):
        ssit_hit_after_update(0x0A5, 0x14A)


@pytest.mark.api
@pytest.mark.scenario("S-DISPATCH-HIT")
async def test_api_lfst_allocation_then_query_hit(env):
    await env.reset(cycles=2)
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )

    allocation = await env.dispatch(
        lane=0,
        valid=1,
        isstore=1,
        ssid=0x2A,
        first_flag=0,
        second_flag=1,
        value=0x11,
    )
    assert allocation.issue.kind == "dispatch"
    _accepted_image(allocation)
    assert allocation.response is not None  # combinational same-edge resp
    assert allocation.response.latency_edges == 0

    # The allocation is visible from the next edge.
    await env.advance(1)
    query = await env.dispatch(
        lane=0,
        valid=1,
        isstore=0,
        ssid=0x2A,
        first_flag=0,
        second_flag=0,
        value=0,
    )
    _accepted_image(query)
    expected = dispatch_hit_after_allocation(0, 1, 0x11)
    assert query.response is not None
    assert query.response.latency_edges == 0
    actual = query.response.results[0]
    assert actual["should_wait"] == expected.should_wait
    assert actual["strict_should_wait"] == expected.strict_should_wait
    assert (
        actual["first_flag"],
        actual["second_flag"],
        actual["value"],
    ) == expected.sqidx

    await env.advance(1)
    status = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.api
@pytest.mark.scenario("S-SSIT-READ-HIT")
async def test_api_ssit_update_then_read_response(env):
    await env.reset(cycles=2)
    # R-RESET is confirmed: the release starts a 1024-edge valid-bit scrub.
    # Let it finish before writing, so the read is not exposed to R-UNINIT.
    await env.advance(1024)

    # Two distinct addresses that fold to the same ssid.  P-SSIT-UPDATE does
    # not name which folded PC the shared both-miss "new allocated ssid" comes
    # from, so equal folds keep the independent expectation unambiguous while
    # still exercising both write ports.
    pc = 0x0A5
    other = 0x0E4
    assert folded_pc_ssid(pc) == folded_pc_ssid(other)
    update = await env.update(valid=1, ldpc=pc, stpc=other)
    _accepted_image(update)
    assert update.response is None
    assert update.effect_after_edges == 5

    await env.advance(5)
    expected = ssit_hit_after_update(pc, other)
    for raddr in (pc, other):
        read = await env.read(lane=0, ren=1, raddr=raddr)
        _accepted_image(read)
        assert read.response is not None
        assert read.response.latency_edges == 1
        actual = read.response.results[0]
        assert actual["valid"] == expected.valid
        assert actual["ssid"] == expected.ssid
        assert actual["strict"] == expected.strict

    await env.advance(1)
    status = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert status.failed == 0
    assert not status.violations
