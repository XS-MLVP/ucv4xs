"""Environment self-checks for the TLB_2 transaction environment.

Each test drives the real native DUT through the public ``env`` fixture,
compares a spec-derived known answer on the sampled same-edge snapshot, then
replays the identical expected/comparison path with exactly one constrained
observation changed to confirm the checker rejects it at the target comparison
point.  These nodes are environment self-checks, not DUT functional credit.
"""

import copy

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.dtlb_store.env.ucagent import build_inputs


CONFIG = {"priv_dmode": 2}  # data privilege level makes pmpMode non-trivial

REPLY_FIELDS = (
    "valid", "paddr_0", "fullva", "pbmt_0", "miss", "va_need_ext", "is_hyper",
    "gpf_ld", "gpf_st", "pf_ld", "pf_st", "af_ld", "af_st",
)


def _reply_actual(snapshot, lane):
    reply = snapshot[f"reply{lane}"]
    return {field: reply[field] for field in REPLY_FIELDS}


def _reply_expected(vaddr, fullva, valid=1):
    return {
        "valid": valid,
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


def _protect_actual(snapshot, lane):
    protect = snapshot[f"protect{lane}"]
    return {"valid": protect["valid"], "addr": protect["addr"],
            "cmd": protect["cmd"]}


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_known_answer_single_and_dual(uca_dtlb_store_env, ut_check):
    """Known-answer single/dual cycle plus paired negative controls."""
    env = uca_dtlb_store_env
    warm = await env.reset(config=CONFIG)

    # Empty warmup cycle produces neither response nor protect sideband.
    env.check(
        "M-PIPE-ALIGN-EMPTY",
        expected={"reply0_valid": 0, "reply1_valid": 0,
                  "protect0_valid": 0, "protect1_valid": 0,
                  "walk0_valid": 0, "walk1_valid": 0},
        actual={
            "reply0_valid": warm["reply0"]["valid"],
            "reply1_valid": warm["reply1"]["valid"],
            "protect0_valid": warm["protect0"]["valid"],
            "protect1_valid": warm["protect1"]["valid"],
            "walk0_valid": warm["walk0"]["valid"],
            "walk1_valid": warm["walk1"]["valid"],
        },
    )

    # Output widths from this binding must equal the specification widths.
    widths = env.check_widths(ut_check)
    wrong_widths = copy.deepcopy(widths)
    wrong_widths["reply0"]["paddr_0"] = 47
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-ALIGN-VALID"):
        env.check("M-PIPE-ALIGN-VALID", env.expected_output_widths(),
                  wrong_widths)

    # Single-lane translation-off load: known independent answer.
    single = await env.cycle(
        config=CONFIG,
        query0={"valid": 1, "vaddr": 0x1234, "fullva": 0x1234, "cmd": 0},
    )
    exp_single = {"reply0": _reply_expected(0x1234, 0x1234),
                  "protect0": {"valid": 1, "addr": 0x1234, "cmd": 0}}
    act_single = {"reply0": _reply_actual(single, 0),
                  "protect0": _protect_actual(single, 0)}
    env.check("M-PIPE-ALIGN-VALID", expected=exp_single, actual=act_single)

    # Single-error controls share the same expected and comparison path.
    wrong = copy.deepcopy(act_single)
    wrong["reply0"]["paddr_0"] ^= 1 << 20
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-ALIGN-VALID"):
        env.check("M-PIPE-ALIGN-VALID", expected=exp_single, actual=wrong)

    pmp_single = {"pmp_mode_0": single["protect0"]["pmp_mode"]}
    exp_pmp = {"pmp_mode_0": 2}
    env.check("M-PIPE-ALIGN-PMPMODE", expected=exp_pmp, actual=pmp_single)
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-ALIGN-PMPMODE"):
        env.check("M-PIPE-ALIGN-PMPMODE", expected=exp_pmp,
                  actual={"pmp_mode_0": 0})

    empty_actual = {
        "reply1_valid": single["reply1"]["valid"],
        "protect1_valid": single["protect1"]["valid"],
        "walk0_valid": single["walk0"]["valid"],
    }
    exp_empty = {"reply1_valid": 0, "protect1_valid": 0, "walk0_valid": 0}
    env.check("M-PIPE-ALIGN-EMPTY", expected=exp_empty, actual=empty_actual)
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-ALIGN-EMPTY"):
        wrong_empty = copy.deepcopy(empty_actual)
        wrong_empty["reply1_valid"] = 1
        env.check("M-PIPE-ALIGN-EMPTY", expected=exp_empty, actual=wrong_empty)

    perf_actual = {"perf_0": single["perf"]["perf_0"],
                   "perf_1": single["perf"]["perf_1"]}
    env.check("M-PERF-TRANS", expected={"perf_0": 0, "perf_1": 0},
              actual=perf_actual)
    with pytest.raises(ScoreboardMismatch, match="M-PERF-TRANS"):
        env.check("M-PERF-TRANS", expected={"perf_0": 0, "perf_1": 0},
                  actual={"perf_0": 1, "perf_1": 1})

    # Dual-lane cycle: both lanes sampled on the same edge, identity preserved.
    dual = await env.cycle(
        config=CONFIG,
        query0={"valid": 1, "vaddr": 0x1111, "fullva": 0x1111, "cmd": 0},
        query1={"valid": 1, "vaddr": 0x2222, "fullva": 0x2222, "cmd": 1},
    )
    exp_dual = {
        "reply0": _reply_expected(0x1111, 0x1111),
        "reply1": _reply_expected(0x2222, 0x2222),
        "protect0": {"valid": 1, "addr": 0x1111, "cmd": 0},
        "protect1": {"valid": 1, "addr": 0x2222, "cmd": 1},
    }
    act_dual = {
        "reply0": _reply_actual(dual, 0),
        "reply1": _reply_actual(dual, 1),
        "protect0": _protect_actual(dual, 0),
        "protect1": _protect_actual(dual, 1),
    }
    env.check("M-PIPE-ALIGN-VALID", expected=exp_dual, actual=act_dual)

    # Total count unchanged but lane attribution swapped must be rejected.
    swapped = copy.deepcopy(act_dual)
    swapped["reply0"], swapped["reply1"] = swapped["reply1"], swapped["reply0"]
    swapped["protect0"], swapped["protect1"] = (
        swapped["protect1"], swapped["protect0"])
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-ALIGN-VALID"):
        env.check("M-PIPE-ALIGN-VALID", expected=exp_dual, actual=swapped)

    exp_dual_pmp = {"pmp_mode_0": 2, "pmp_mode_1": 2}
    act_dual_pmp = {"pmp_mode_0": dual["protect0"]["pmp_mode"],
                    "pmp_mode_1": dual["protect1"]["pmp_mode"]}
    env.check("M-PIPE-ALIGN-PMPMODE", expected=exp_dual_pmp,
              actual=act_dual_pmp)

    exp_walk = {"walk0_valid": 0, "walk1_valid": 0}
    act_walk = {"walk0_valid": dual["walk0"]["valid"],
                "walk1_valid": dual["walk1"]["valid"]}
    env.check("M-PIPE-ALIGN-EMPTY", expected=exp_walk, actual=act_walk)

    # Completion path: offered/responded counts reconcile and finish does not
    # mutate state; a fabricated mismatch is rejected at the same checker.
    env.check_accounting([2, 1], [2, 1])
    with pytest.raises(ScoreboardMismatch, match="M-PIPE-ALIGN-VALID"):
        env.check_accounting([2, 1], [2, 0])
    accounting = env.finish(ut_check=ut_check)
    assert accounting == {"offered": [2, 1], "responded": [2, 1]}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_basic_api_input_validation():
    """Public input API rejects unknown, missing and out-of-range fields."""
    legal = build_inputs(
        query0={"valid": 1, "vaddr": 0x1234, "fullva": 0x1234, "cmd": 0},
    )
    assert legal["query0"]["vaddr"] == 0x1234
    assert legal["query0"]["checkfullva"] == 0
    assert legal["query0"]["kill"] == 0
    with pytest.raises(KeyError, match="unknown query0"):
        build_inputs(
            query0={"valid": 1, "vaddr": 0, "fullva": 0, "cmd": 0,
                    "bogus": 1},
        )
    with pytest.raises(ValueError, match="missing required query0"):
        build_inputs(query0={"vaddr": 0, "fullva": 0, "cmd": 0})
    with pytest.raises(ValueError, match="missing required"):
        build_inputs(query0={"valid": 1, "vaddr": 0, "fullva": 0})
    with pytest.raises(ValueError, match="unsigned range"):
        build_inputs(
            query0={"valid": 1, "vaddr": 1 << 50, "fullva": 0, "cmd": 0},
        )
    with pytest.raises(ValueError, match="unsigned range"):
        build_inputs(
            query0={"valid": 1, "vaddr": 0, "fullva": 0, "cmd": 8},
        )
    with pytest.raises(KeyError, match="unknown config"):
        build_inputs(config={"no_such_field": 1})


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_basic_api_four_phases(uca_dtlb_store_env, ut_check):
    """Distinguish issue, acceptance, response sampling and finish."""
    env = uca_dtlb_store_env
    await env.reset(config=CONFIG)
    request = env.send_request(
        query0={"valid": 1, "vaddr": 0x40, "fullva": 0x40, "cmd": 0},
    )
    assert not request.accepted
    before = env.cycle_index
    response = await env.accept(request)
    assert request.accepted
    assert env.cycle_index == before + 1
    assert response.accepted_lanes == [0]
    assert response.widths["reply0"]["paddr_0"] == 48
    reply = env.receive_response(0)["reply"]
    assert reply["valid"] == 1
    assert reply["paddr_0"] == 0x40
    assert reply["fullva"] == 0x40
    assert env.response_for(1)["reply"]["valid"] == 0
    accounting = env.finish(ut_check=ut_check)
    assert accounting == {"offered": [1, 0], "responded": [1, 0]}
