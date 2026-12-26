"""Real-DUT basic transaction API functional tests for AMOALU.

Each test drives one complete combinational input vector through the
transaction API (offer -> first same-phase response -> independent fixed
expected comparison -> finish conservation).  The fixed hand-computed expected
answers come from `checker.MINIMAL_LEGAL_API_CASES` and are not derived from
the DUT.  Every parameter node is tagged with the verification specification
scenario it exercises so the API acceptance can trace each executed node back
to `ut_project/docs/spec/verification/AMOALU.md` and its requirement.
"""

from __future__ import annotations

import pytest
from toffee import XEventKind, XPhase

from checker import MINIMAL_LEGAL_API_CASES
from transactions import AmoaluRequest

API_CASES = tuple(MINIMAL_LEGAL_API_CASES)


async def _offer_respond_check(env, request, expected_out):
    """Run one offered request through first response and independent check."""

    offer = await env.offer(request)
    assert offer.emitted is True
    assert offer.accepted is True
    assert offer.accept_event.kind is XEventKind.COMB_STABLE

    observation = await env.respond(offer)
    assert observation.io_mask == request.mask
    assert observation.io_cmd == request.cmd
    assert observation.io_lhs == request.lhs
    assert observation.io_rhs == request.rhs
    assert observation.phase is XPhase.COMB_STABLE
    assert observation.kind is XEventKind.COMB_STABLE

    result = env.complete(request, observation, expected_out=expected_out)
    assert result.expected_source == "fixed_independent_answer"
    assert result.expected_out == expected_out
    assert result.actual_out == observation.io_out
    return observation


@pytest.mark.api
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            case,
            id=case.case_id,
            marks=[pytest.mark.scenario(case.scenario)],
        )
        for case in API_CASES
    ],
)
async def test_basic_api_minimal_case_matches_fixed_expected(env, case):
    """Each active scenario's minimal legal case matches its fixed answer."""

    await env.reset()
    observation = await _offer_respond_check(
        env, case.request, case.expected_out
    )
    assert observation.io_out == case.expected_out
    summary = await env.finish()
    assert summary == {
        "offered": 1,
        "drive_completed": 1,
        "observed": 1,
        "checked": 1,
        "sampled": 1,
        "pending": 0,
    }


@pytest.mark.api
@pytest.mark.scenario("S-IFACE-COMBO")
async def test_basic_api_comb_stable_repeat_and_single_byte_change(env):
    """Repeated input is stable and a single-byte rhs change updates output."""

    await env.reset()
    base = AmoaluRequest(
        mask=0xFF,
        cmd=0x9,
        lhs=0x0F0F0F0F0F0F0F0F,
        rhs=0x0F0F0F0F0F0F0F0F,
    )
    first = await _offer_respond_check(env, base, 0x0000000000000000)
    second = await _offer_respond_check(env, base, 0x0000000000000000)
    assert first.io_out == second.io_out == 0x0000000000000000

    # Change only the low byte of io_rhs: 0x0F ^ 0x0E = 0x01, all other bytes 0.
    changed = AmoaluRequest(
        mask=0xFF,
        cmd=0x9,
        lhs=0x0F0F0F0F0F0F0F0F,
        rhs=0x0F0F0F0F0F0F0F0E,
    )
    third = await _offer_respond_check(env, changed, 0x0000000000000001)
    assert third.io_out == 0x0000000000000001

    summary = await env.finish()
    assert summary == {
        "offered": 3,
        "drive_completed": 3,
        "observed": 3,
        "checked": 3,
        "sampled": 3,
        "pending": 0,
    }
