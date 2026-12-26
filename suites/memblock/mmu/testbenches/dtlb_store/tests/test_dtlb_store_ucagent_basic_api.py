"""Basic transaction-API functional tests on the real native TLB_2 DUT.

These nodes exercise the implemented public transaction API end to end:
``send_request`` (issue), ``accept`` (acceptance on the next non-reset rising
edge), ``response_for`` (contract first response sampled on the same edge) and
``finish`` (bounded accounting/width reconciliation without mutating the DUT).
Expected values come only from the confirmed TLB_2 specification (P-PIPE,
P-LOOKUP and the minimal translation-off transaction in
``docs/spec/verification/TLB_2.md``); they are never derived from the DUT output.
"""

import pytest

CONFIG = {"priv_dmode": 2}  # delayed data privilege level -> pmpMode == 2

_REPLY_FIELDS = (
    "valid", "paddr_0", "fullva", "pbmt_0", "miss", "va_need_ext", "is_hyper",
    "gpf_ld", "gpf_st", "pf_ld", "pf_st", "af_ld", "af_st",
)
_PROTECT_FIELDS = ("valid", "addr", "cmd")

EMPTY_EXPECTED = {
    "reply0_valid": 0,
    "reply1_valid": 0,
    "protect0_valid": 0,
    "protect1_valid": 0,
    "walk0_valid": 0,
    "walk1_valid": 0,
}


def _query(vaddr, cmd=0, fullva=None, **extra):
    fields = {
        "valid": 1,
        "vaddr": vaddr,
        "fullva": vaddr if fullva is None else fullva,
        "cmd": cmd,
    }
    fields.update(extra)
    return fields


def _expected_reply_translation_off(vaddr, fullva):
    """Independent P-LOOKUP expectation for a translation-off query."""
    return {
        "valid": 1,
        "paddr_0": vaddr & ((1 << 48) - 1),
        "fullva": fullva,
        "pbmt_0": 0,
        "miss": 0,
        "va_need_ext": 1,
        "is_hyper": 0,
        "gpf_ld": 0,
        "gpf_st": 0,
        "pf_ld": 0,
        "pf_st": 0,
        "af_ld": 0,
        "af_st": 0,
    }


def _reply_actual(response, lane):
    return {field: response[f"reply{lane}"][field] for field in _REPLY_FIELDS}


def _protect_actual(response, lane):
    return {field: response[f"protect{lane}"][field]
            for field in _PROTECT_FIELDS}


def _empty_actual(response):
    return {
        "reply0_valid": response["reply0"]["valid"],
        "reply1_valid": response["reply1"]["valid"],
        "protect0_valid": response["protect0"]["valid"],
        "protect1_valid": response["protect1"]["valid"],
        "walk0_valid": response["walk0"]["valid"],
        "walk1_valid": response["walk1"]["valid"],
    }


@pytest.mark.api
@pytest.mark.scenario("SC-PIPE-ALIGN")
@pytest.mark.asyncio
async def test_basic_api_single_lane_first_response(uca_dtlb_store_env, ut_check):
    """A minimal legal query is accepted and answered on the first cycle."""
    env = uca_dtlb_store_env
    warm = await env.reset(config=CONFIG)
    env.check("M-PIPE-ALIGN-EMPTY", expected=EMPTY_EXPECTED,
              actual=_empty_actual(warm))

    request = env.send_request(
        config=CONFIG,
        query0=_query(0x1234, cmd=0, fullva=0x1234),
    )
    assert not request.accepted  # issued, not yet accepted
    issue_cycle = env.cycle_index

    response = await env.accept(request)

    assert request.accepted
    assert response.cycle_index == issue_cycle + 1  # contract first response
    assert response.accepted_lanes == [0]

    expected = {
        "reply0": _expected_reply_translation_off(0x1234, 0x1234),
        "protect0": {"valid": 1, "addr": 0x1234, "cmd": 0},
    }
    actual = {
        "reply0": _reply_actual(response, 0),
        "protect0": _protect_actual(response, 0),
    }
    env.check("M-PIPE-ALIGN-VALID", expected=expected, actual=actual)
    env.check(
        "M-PIPE-ALIGN-PMPMODE",
        expected={"pmp_mode_0": 2},
        actual={"pmp_mode_0": response["protect0"]["pmp_mode"]},
    )
    env.check(
        "M-PIPE-ALIGN-EMPTY",
        expected={"reply1_valid": 0, "protect1_valid": 0,
                  "walk0_valid": 0, "walk1_valid": 0},
        actual={
            "reply1_valid": response["reply1"]["valid"],
            "protect1_valid": response["protect1"]["valid"],
            "walk0_valid": response["walk0"]["valid"],
            "walk1_valid": response["walk1"]["valid"],
        },
    )

    # Contract empty bubble: the next idle edge carries no result.
    idle = await env.cycle(config=CONFIG)
    assert idle.cycle_index == response.cycle_index + 1
    env.check("M-PIPE-ALIGN-EMPTY", expected=EMPTY_EXPECTED,
              actual=_empty_actual(idle))

    finish_cycle = env.cycle_index
    accounting = env.finish(ut_check=ut_check)
    assert env.cycle_index == finish_cycle  # finish never steps the DUT
    assert accounting == {"offered": [1, 0], "responded": [1, 0]}


@pytest.mark.api
@pytest.mark.scenario("SC-PIPE-ALIGN")
@pytest.mark.asyncio
async def test_basic_api_dual_lane_with_response_cycle_kill(uca_dtlb_store_env, ut_check):
    """Both lanes are sampled together; response-cycle kill keeps reply/protect."""
    env = uca_dtlb_store_env
    await env.reset(config=CONFIG)

    query0 = _query(0x11112, cmd=0, fullva=0x11112)
    query1 = _query(0x22224, cmd=1, fullva=0x22224, kill=1)

    request = env.send_request(config=CONFIG, query0=query0, query1=query1)
    issue_cycle = env.cycle_index
    response = await env.accept(request)

    assert request.accepted
    assert response.cycle_index == issue_cycle + 1
    assert response.accepted_lanes == [0, 1]

    expected = {
        "reply0": _expected_reply_translation_off(0x11112, 0x11112),
        "reply1": _expected_reply_translation_off(0x22224, 0x22224),
        "protect0": {"valid": 1, "addr": 0x11112, "cmd": 0},
        "protect1": {"valid": 1, "addr": 0x22224, "cmd": 1},
    }
    actual = {
        "reply0": _reply_actual(response, 0),
        "reply1": _reply_actual(response, 1),
        "protect0": _protect_actual(response, 0),
        "protect1": _protect_actual(response, 1),
    }
    env.check("M-PIPE-ALIGN-VALID", expected=expected, actual=actual)
    env.check(
        "M-PIPE-ALIGN-PMPMODE",
        expected={"pmp_mode_0": 2, "pmp_mode_1": 2},
        actual={
            "pmp_mode_0": response["protect0"]["pmp_mode"],
            "pmp_mode_1": response["protect1"]["pmp_mode"],
        },
    )
    env.check(
        "M-PIPE-ALIGN-KILL",
        expected={"reply1_valid": 1, "protect1_valid": 1,
                  "protect1_addr": 0x22224, "protect1_cmd": 1},
        actual={
            "reply1_valid": response["reply1"]["valid"],
            "protect1_valid": response["protect1"]["valid"],
            "protect1_addr": response["protect1"]["addr"],
            "protect1_cmd": response["protect1"]["cmd"],
        },
    )
    env.check(
        "M-PIPE-ALIGN-EMPTY",
        expected={"walk0_valid": 0, "walk1_valid": 0},
        actual={"walk0_valid": response["walk0"]["valid"],
                "walk1_valid": response["walk1"]["valid"]},
    )

    idle = await env.cycle(config=CONFIG)
    env.check("M-PIPE-ALIGN-EMPTY", expected=EMPTY_EXPECTED,
              actual=_empty_actual(idle))

    accounting = env.finish(ut_check=ut_check)
    assert accounting == {"offered": [1, 1], "responded": [1, 1]}


@pytest.mark.api
@pytest.mark.scenario("SC-RESET")
@pytest.mark.asyncio
async def test_basic_api_reset_warmup_first_transaction(uca_dtlb_store_env, ut_check):
    """Reset keeps results cleared; after two warmup edges the first query works."""
    env = uca_dtlb_store_env
    for _ in range(2):
        request = env.send_request(reset=1, config=CONFIG)
        snapshot = await env.accept(request)
        assert snapshot.accepted_lanes == []
        env.check("M-RESET-WARMUP", expected=EMPTY_EXPECTED,
                  actual=_empty_actual(snapshot))

    for _ in range(2):
        snapshot = await env.cycle(config=CONFIG)
        env.check("M-RESET-WARMUP", expected=EMPTY_EXPECTED,
                  actual=_empty_actual(snapshot))

    request = env.send_request(
        config=CONFIG,
        query0=_query(0x800, cmd=0, fullva=0x800),
    )
    issue_cycle = env.cycle_index
    response = await env.accept(request)
    assert response.cycle_index == issue_cycle + 1
    assert response.accepted_lanes == [0]

    expected = {
        "reply0": _expected_reply_translation_off(0x800, 0x800),
        "protect0": {"valid": 1, "addr": 0x800, "cmd": 0},
    }
    actual = {
        "reply0": _reply_actual(response, 0),
        "protect0": _protect_actual(response, 0),
    }
    env.check("M-RESET-WARMUP", expected=expected, actual=actual)

    accounting = env.finish(ut_check=ut_check, matrix_id="M-RESET-WARMUP")
    assert accounting == {"offered": [1, 0], "responded": [1, 0]}
