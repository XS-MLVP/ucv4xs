"""Basic transaction-API functional cases for the real RedirectGenerator DUT.

Stage 12 (basic_api_functional_test) uses only the stable logical API in
env/api.py.  No case writes a physical io_* pin and no case adds a Step inside
Execution: every emit/accept advances exactly one driver edge.

Every expected value is derived from the request bytes with the confirmed
source inputs/docs/RedirectGenerator.md (sha256
720897b30c54bb6b98361a3b979ce9d771095c53c5742a9d26b8c50e6e39b80c):

* P-OLDEST-SELECT (lines 115/117/121): the ring comparison
  flag_exu ^ flag_replay ^ (value_exu > value_replay), with the same-index
  isFormer tie-break and the EXU-priority tie-break.
* P-SOURCE-GATING (line 133): playback of the 12 EXU-only fields (zeroed for
  replay), the 15 common fields (taken from the selected source) and the two
  source markers isFromLoad/debugIsMemVio.
* P-PIPELINE-REGISTER (lines 151/153/155/157): one registered cycle, no
  combinational bypass, one presentation per acceptance, valid=0 and payload
  hold when there is no acceptance.
* P-FLUSH-AFTER-SUPPRESS (line 169): the three-condition suppression model.
* P-FLUSH-WINDOW (lines 185/187/193): 7->3->1->0 decay; counter==0 keeps the
  record valid for that cycle and the window closes one cycle later.
* P-ROBFLUSH-MASK (lines 203/205): same-edge accept clear, combinational output
  mask, record priority and no re-send.
* P-RESET (lines 221/223/225): reset clears stage2 valid and the flushAfter
  record; the first later acceptance uses the new payload only.

The expected mappings below never read a DUT snapshot.  The observed
acceptance.presented value is only an observation, not an oracle; the
env.checker Scoreboard compares the caller-supplied mapping field by field.
"""

import pytest

from suites.backend.ctrl.testbenches.redirect_generator.env.api import (
    Request,
    expected_stage2_for_exu,
    minimal_exu_payload,
)


# ---------------------------------------------------------------------------
# Independent request builders and oracles (from the confirmed source above).
# ---------------------------------------------------------------------------

EXU_ONLY_FIELDS = (
    "canTrain",
    "taken",
    "attribute_branchType",
    "attribute_rasAction",
    "backendIGPF",
    "backendIPF",
    "backendIAF",
    "interrupt",
    "isMisPred",
    "fullTarget",
    "satpFlush",
    "debugIsCtrl",
)

COMMON_FIELDS = (
    "ftqIdx_flag",
    "ftqIdx_value",
    "pc",
    "ftqOffset",
    "isRVC",
    "target",
    "level",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "stFtqIdx_flag",
    "stFtqIdx_value",
    "stFtqOffset",
    "stIsRVC",
)


def _exu_payload(**overrides):
    """Return a complete legal EXU request with optional field overrides."""
    payload = minimal_exu_payload()
    payload.update(overrides)
    return payload


def _replay_payload(**overrides):
    """Return a complete legal load-replay request (16 declared fields)."""
    payload = {
        "valid": 1,
        "ftqIdx_flag": 1,
        "ftqIdx_value": 0b010101,
        "pc": 0x0F0E0D0C0B,
        "ftqOffset": 0b01010,
        "isRVC": 1,
        "target": 0x0A0B0C0D0E,
        "level": 0,
        "robIdx_flag": 0,
        "robIdx_value": 0x11,
        "robIdx_isFormer": 0,
        "stFtqIdx_flag": 0,
        "stFtqIdx_value": 0b101010,
        "stFtqOffset": 0b10101,
        "stIsRVC": 0,
    }
    payload.update(overrides)
    return payload


def _flush_payload(*, level, flag, value, isFormer):
    """Return a complete legal robFlush request (5 declared fields)."""
    return {
        "valid": 1,
        "level": int(level),
        "robIdx_flag": int(flag),
        "robIdx_value": int(value),
        "robIdx_isFormer": int(isFormer),
    }


def _ring_cmp(source, record):
    """P-OLDEST-SELECT ring comparison, used also by P-FLUSH-AFTER-SUPPRESS."""
    same_entry_tie = (
        source["robIdx_flag"] == record["robIdx_flag"]
        and source["robIdx_value"] == record["robIdx_value"]
        and not source["robIdx_isFormer"]
        and record["robIdx_isFormer"]
    )
    ring = (
        source["robIdx_flag"]
        ^ record["robIdx_flag"]
        ^ int(source["robIdx_value"] > record["robIdx_value"])
    )
    return int(ring or same_entry_tie)


def _selected_source(exu, replay):
    """Return the unique selected source for two same-edge valid requests."""
    assert exu["valid"] == 1 and replay["valid"] == 1
    cmp = _ring_cmp(exu, replay)
    exu_selected = not cmp
    replay_selected = bool(cmp)
    assert exu_selected != replay_selected
    return "exu" if exu_selected else "replay"


def _suppressed_by_window(source, record, level):
    """P-FLUSH-AFTER-SUPPRESS three-condition OR for one selected source."""
    same_flag = source["robIdx_flag"] == record["robIdx_flag"]
    same_value = source["robIdx_value"] == record["robIdx_value"]
    same_index = same_flag and same_value
    level_condition = (
        int(level) == 1
        and same_index
        and source["robIdx_isFormer"] == record["robIdx_isFormer"]
    )
    ring_condition = bool(_ring_cmp(source, record))
    former_condition = (
        same_index
        and not source["robIdx_isFormer"]
        and bool(record["robIdx_isFormer"])
    )
    return bool(level_condition or ring_condition or former_condition)


def _expected_stage2(source, exu, replay):
    """Build the full 30-field stage2 mapping for the selected source."""
    if source == "exu":
        return expected_stage2_for_exu(exu)
    assert source == "replay"
    expected = {name: 0 for name in EXU_ONLY_FIELDS}
    for name in COMMON_FIELDS:
        expected[name] = int(replay[name])
    expected["valid"] = 1
    expected["isFromLoad"] = 1
    expected["debugIsMemVio"] = 1
    return expected


async def _accept_and_check(env, emission, expected):
    """Read the first contract response, compare it, and consume the obligation."""
    acceptance = await env.api.accept(emission)
    snapshot = env.api.response(emission)
    assert acceptance.stage2 is snapshot
    env.checker.check_fields(expected, snapshot)
    return acceptance, snapshot


async def _load_flush_window(env, flush):
    """Emit one robFlush event and consume its (valid=0) response cycle."""
    api = env.api
    emission = await api.emit(rob_flush=flush)
    await _accept_and_check(env, emission, {"valid": 0})
    return emission


async def _finish(env):
    await env.api.finish()
    counts = env.api.counts()
    assert counts["outstanding"] == 0
    assert counts["pending"] == 0


# ---------------------------------------------------------------------------
# Single-source gating, pipeline latency, one-shot presentation and hold.
# ---------------------------------------------------------------------------

@pytest.mark.api
@pytest.mark.scenario(
    "SC-GATING-EXU",
    "SC-GATING-COMMON",
    "SC-PIPE-LATENCY",
    "SC-PIPE-SINGLE",
    "SC-HOLD-VALID0",
)
async def test_exu_single_source_pipeline_gating_and_hold(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    reset = await api.reset()
    assert reset and all(observation.valid == 0 for observation in reset)

    payload = _exu_payload(
        pc=0x123456789AB,
        target=0x23456789ABC,
        ftqIdx_value=0b100011,
        ftqOffset=0b10011,
        robIdx_flag=1,
        robIdx_value=0x5A,
        robIdx_isFormer=1,
        fullTarget=0xFEDCBA9876543210,
        attribute_branchType=0b11,
        attribute_rasAction=0b10,
    )
    emission = await api.emit(exu=payload)
    assert emission.request.active_sources == ("exu",)
    # No combinational bypass: the input edge itself is not yet a presentation.
    assert emission.pre_sample.valid == 0

    expected = expected_stage2_for_exu(payload)
    acceptance, observed = await _accept_and_check(env, emission, expected)
    assert acceptance.presented is True
    assert acceptance.output_flush is False
    assert observed.valid == 1

    # One presentation only; later no-accept cycles keep valid=0 and payload
    # unchanged (diagnostic hold, not a new valid transaction).
    for observation in await api.observe(2):
        assert observation.valid == 0
        held = dict(expected)
        held["valid"] = 0
        env.checker.check_fields(held, observation.stage2)

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-GATING-REPLAY", "SC-GATING-COMMON")
async def test_replay_single_source_zeroes_exu_fields_and_sets_markers(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    replay = _replay_payload(
        ftqIdx_flag=0,
        ftqIdx_value=0b110001,
        pc=0x0A0B0C0D0E,
        ftqOffset=0b00111,
        isRVC=0,
        target=0x0B0C0D0E0F,
        level=1,
        robIdx_flag=1,
        robIdx_value=0x33,
        robIdx_isFormer=1,
        stFtqIdx_flag=1,
        stFtqIdx_value=0b000111,
        stFtqOffset=0b11000,
        stIsRVC=1,
    )
    emission = await api.emit(replay=replay)
    assert emission.request.active_sources == ("replay",)
    assert emission.pre_sample.valid == 0

    expected = _expected_stage2("replay", _exu_payload(), replay)
    # The 12 EXU-only fields are zero even though a complete EXU request exists,
    # because replay is the only selected source.
    acceptance, observed = await _accept_and_check(env, emission, expected)
    assert acceptance.presented is True

    for name in EXU_ONLY_FIELDS:
        assert observed.as_logical()[name] == 0, name
    assert observed.as_logical()["isFromLoad"] == 1
    assert observed.as_logical()["debugIsMemVio"] == 1
    for name in COMMON_FIELDS:
        assert observed.as_logical()[name] == replay[name], name

    await api.observe(1)
    await _finish(env)


# ---------------------------------------------------------------------------
# Two-source ring comparison matrix (flag pairs x value relations).
# ---------------------------------------------------------------------------

_DUAL_CASES = []
for exu_flag in (0, 1):
    for replay_flag in (0, 1):
        for relation, exu_value, replay_value in (
            ("lt", 0x20, 0x40),
            ("eq", 0x40, 0x40),
            ("gt", 0x80, 0x20),
        ):
            _DUAL_CASES.append(
                pytest.param(
                    exu_flag,
                    replay_flag,
                    exu_value,
                    replay_value,
                    id=f"xf{exu_flag}-rf{replay_flag}-{relation}",
                )
            )


@pytest.mark.api
@pytest.mark.scenario("SC-SELECT-DUAL-CMP", "SC-GATING-COMMON")
@pytest.mark.parametrize(
    "exu_flag,replay_flag,exu_value,replay_value", _DUAL_CASES
)
async def test_dual_source_ring_comparison_selects_one_source(
    redirect_generator__env, exu_flag, replay_flag, exu_value, replay_value
):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    exu = _exu_payload(
        pc=0x100000001,
        target=0x200000002,
        ftqIdx_flag=1,
        ftqIdx_value=0b010101,
        ftqOffset=0b01010,
        robIdx_flag=exu_flag,
        robIdx_value=exu_value,
        robIdx_isFormer=0,
    )
    replay = _replay_payload(
        pc=0x300000003,
        target=0x400000004,
        ftqIdx_flag=0,
        ftqIdx_value=0b101010,
        ftqOffset=0b10101,
        robIdx_flag=replay_flag,
        robIdx_value=replay_value,
        robIdx_isFormer=0,
    )

    source = _selected_source(exu, replay)
    expected = _expected_stage2(source, exu, replay)

    emission = await api.emit(exu=exu, replay=replay)
    assert emission.request.active_sources == ("exu", "replay")
    assert emission.pre_sample.valid == 0
    acceptance, observed = await _accept_and_check(env, emission, expected)
    assert acceptance.presented is True

    # The non-selected source must not leak any field into the response.
    other = replay if source == "exu" else exu
    identity_fields = ("pc", "target", "ftqIdx_flag", "ftqIdx_value", "robIdx_value")
    for name in identity_fields:
        if exu[name] != replay[name]:
            assert observed.as_logical()[name] == (exu if source == "exu" else replay)[name]
            assert observed.as_logical()[name] != other[name]

    await _finish(env)


# ---------------------------------------------------------------------------
# Same-entry isFormer tie-break and EXU priority.
# ---------------------------------------------------------------------------

@pytest.mark.api
@pytest.mark.scenario("SC-SELECT-TIE-FORMER")
@pytest.mark.parametrize(
    "exu_former,replay_former",
    [(0, 1), (1, 0)],
    ids=["replay-is-former", "exu-is-former"],
)
async def test_tie_break_uses_the_former_source(
    redirect_generator__env, exu_former, replay_former
):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    exu = _exu_payload(
        pc=0x111111111,
        target=0x222222222,
        robIdx_flag=0,
        robIdx_value=0x55,
        robIdx_isFormer=exu_former,
    )
    replay = _replay_payload(
        pc=0x333333333,
        target=0x444444444,
        robIdx_flag=0,
        robIdx_value=0x55,
        robIdx_isFormer=replay_former,
    )
    source = _selected_source(exu, replay)
    expected_source = "replay" if replay_former == 1 else "exu"
    assert source == expected_source
    expected = _expected_stage2(source, exu, replay)

    emission = await api.emit(exu=exu, replay=replay)
    acceptance, observed = await _accept_and_check(env, emission, expected)
    assert acceptance.presented is True
    assert observed.as_logical()["robIdx_isFormer"] == (
        replay_former if source == "replay" else exu_former
    )
    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SELECT-EXU-PRIORITY")
@pytest.mark.parametrize("former", [0, 1], ids=["both-zero", "both-one"])
async def test_identical_entries_give_exu_priority(redirect_generator__env, former):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    exu = _exu_payload(
        pc=0x555555555,
        target=0x666666666,
        robIdx_flag=1,
        robIdx_value=0xA5,
        robIdx_isFormer=former,
    )
    replay = _replay_payload(
        pc=0x777777777,
        target=0x888888888,
        robIdx_flag=1,
        robIdx_value=0xA5,
        robIdx_isFormer=former,
    )
    source = _selected_source(exu, replay)
    assert source == "exu"
    expected = _expected_stage2("exu", exu, replay)

    emission = await api.emit(exu=exu, replay=replay)
    acceptance, observed = await _accept_and_check(env, emission, expected)
    assert acceptance.presented is True
    assert observed.as_logical()["pc"] == exu["pc"]
    assert observed.as_logical()["isFromLoad"] == 0
    assert observed.as_logical()["debugIsMemVio"] == 0
    await _finish(env)


# ---------------------------------------------------------------------------
# Payload hold and overwrite by a later acceptance.
# ---------------------------------------------------------------------------

@pytest.mark.api
@pytest.mark.scenario("SC-HOLD-PAYLOAD-OVERWRITE", "SC-PIPE-SINGLE")
async def test_payload_is_held_then_overwritten_by_next_acceptance(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    first = _exu_payload(
        pc=0x0A0A0A0A0A,
        target=0x0B0B0B0B0B,
        robIdx_value=0x40,
        ftqIdx_value=0b000001,
    )
    first_expected = expected_stage2_for_exu(first)
    first_emission = await api.emit(exu=first)
    _, first_observed = await _accept_and_check(env, first_emission, first_expected)
    assert first_observed.valid == 1

    # Two no-accept cycles: valid=0, payload remains the first acceptance.
    for observation in await api.observe(2):
        assert observation.valid == 0
        held = dict(first_expected)
        held["valid"] = 0
        env.checker.check_fields(held, observation.stage2)

    # The second payload is older than the first record so the still-open
    # one-cycle window (P-FLUSH-WINDOW) does not suppress it.
    second = _exu_payload(
        pc=0x0C0C0C0C0C,
        target=0x0D0D0D0D0D,
        robIdx_value=0x20,
        ftqIdx_value=0b000010,
    )
    second_expected = expected_stage2_for_exu(second)
    second_emission = await api.emit(exu=second)
    assert second_emission.pre_sample.valid == 0
    _, second_observed = await _accept_and_check(
        env, second_emission, second_expected
    )
    assert second_observed.valid == 1
    assert second_observed.as_logical()["pc"] == second["pc"]
    assert second_observed.as_logical()["pc"] != first["pc"]

    await api.observe(1)
    await _finish(env)


# ---------------------------------------------------------------------------
# robFlush same-edge acceptance clear and output mask.
# ---------------------------------------------------------------------------

@pytest.mark.api
@pytest.mark.scenario("SC-ROBFLUSH-NOACCEPT")
async def test_robflush_same_edge_blocks_acceptance_against_control(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    control = _exu_payload(
        pc=0x13572468AD,
        target=0x246813579B,
        robIdx_value=0x21,
    )
    control_emission = await api.emit(exu=control)
    control_expected = expected_stage2_for_exu(control)
    _, control_observed = await _accept_and_check(
        env, control_emission, control_expected
    )
    assert control_observed.valid == 1

    # Reset clears the control transaction's window before the paired sample.
    await api.reset()

    flush = _flush_payload(level=1, flag=0, value=0x31, isFormer=0)
    blocked = _exu_payload(
        pc=0x35792468BD,
        target=0x46813579AC,
        robIdx_value=0x21,
    )
    blocked_emission = await api.emit(exu=blocked, rob_flush=flush)
    assert blocked_emission.request.active_sources == ("exu",)
    assert blocked_emission.request.has_rob_flush is True
    # robFlush has priority over the same-edge selected source: no new s1
    # payload, so the next cycle is not this request's presentation.
    blocked_acceptance, blocked_observed = await _accept_and_check(
        env, blocked_emission, {"valid": 0}
    )
    assert blocked_acceptance.presented is False
    assert blocked_observed.valid == 0
    for observation in await api.observe(2):
        assert observation.valid == 0

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-ROBFLUSH-OUTPUT", "SC-PIPE-OUTPUT-DROP")
async def test_robflush_masks_inflight_output_without_resend(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    payload = _exu_payload(
        pc=0x246813579C,
        target=0x135792468A,
        robIdx_value=0x41,
    )
    emission = await api.emit(exu=payload)
    flush = _flush_payload(level=1, flag=1, value=0x99, isFormer=1)

    acceptance = await api.accept(
        emission,
        response_inputs=Request(rob_flush=flush),
    )
    assert acceptance.output_flush is True
    assert acceptance.presented is False
    snapshot = api.response(emission)
    assert snapshot.valid == 0
    # accept() advanced exactly the one response edge; the backend tick counter
    # spans both half-cycles, so only the API's next-edge semantics are claimed.
    assert acceptance.response_cycle > emission.accept_cycle

    # The in-flight payload must not be re-presented after the mask cycle.
    for observation in await api.observe(2):
        assert observation.valid == 0

    await _finish(env)


# ---------------------------------------------------------------------------
# flushAfter suppression and window phases observable through the basic API.
# ---------------------------------------------------------------------------

@pytest.mark.api
@pytest.mark.scenario("SC-SUPPRESS-SAME-LEVEL1")
async def test_same_entry_is_suppressed_and_older_source_passes(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    record = _flush_payload(level=1, flag=0, value=0x40, isFormer=0)
    await _load_flush_window(env, record)

    same_entry = _exu_payload(
        pc=0x0AAA000001,
        target=0x0BBB000002,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    assert _suppressed_by_window(same_entry, record, record["level"]) is True
    same_emission = await api.emit(exu=same_entry)
    same_acceptance, same_observed = await _accept_and_check(
        env, same_emission, {"valid": 0}
    )
    assert same_acceptance.presented is False
    assert same_observed.valid == 0

    older = _exu_payload(
        pc=0x0CCC000003,
        target=0x0DDD000004,
        robIdx_flag=0,
        robIdx_value=0x20,
        robIdx_isFormer=0,
    )
    assert _suppressed_by_window(older, record, record["level"]) is False
    older_emission = await api.emit(exu=older)
    older_expected = expected_stage2_for_exu(older)
    _, older_observed = await _accept_and_check(
        env, older_emission, older_expected
    )
    assert older_observed.valid == 1
    assert older_observed.as_logical()["robIdx_value"] == older["robIdx_value"]

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SUPPRESS-RING")
async def test_ring_not_earlier_source_is_suppressed_and_older_passes(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    record = _flush_payload(level=1, flag=0, value=0x80, isFormer=0)
    await _load_flush_window(env, record)

    # flag changes across the ring boundary; this source is not earlier.
    not_earlier = _exu_payload(
        pc=0x0EEE000005,
        target=0x0FFF000006,
        robIdx_flag=1,
        robIdx_value=0x00,
        robIdx_isFormer=0,
    )
    assert _suppressed_by_window(not_earlier, record, record["level"]) is True
    ne_emission = await api.emit(exu=not_earlier)
    _, ne_observed = await _accept_and_check(env, ne_emission, {"valid": 0})
    assert ne_observed.valid == 0

    older = _exu_payload(
        pc=0x0ABC000007,
        target=0x0DEF000008,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    assert _suppressed_by_window(older, record, record["level"]) is False
    older_emission = await api.emit(exu=older)
    _, older_observed = await _accept_and_check(
        env, older_emission, expected_stage2_for_exu(older)
    )
    assert older_observed.valid == 1

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-SUPPRESS-FORMER")
@pytest.mark.parametrize(
    "record_former,source_former,expect_suppressed",
    [(1, 0, True), (0, 1, False)],
    ids=["source-not-former-is-suppressed", "source-former-passes"],
)
async def test_same_entry_former_condition(
    redirect_generator__env, record_former, source_former, expect_suppressed
):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    record = _flush_payload(
        level=1, flag=1, value=0x77, isFormer=record_former
    )
    await _load_flush_window(env, record)

    source = _exu_payload(
        pc=0x0FED000009,
        target=0x0CBA00000A,
        robIdx_flag=1,
        robIdx_value=0x77,
        robIdx_isFormer=source_former,
    )
    assert (
        _suppressed_by_window(source, record, record["level"])
        is expect_suppressed
    )

    emission = await api.emit(exu=source)
    if expect_suppressed:
        _, observed = await _accept_and_check(env, emission, {"valid": 0})
        assert observed.valid == 0
    else:
        _, observed = await _accept_and_check(
            env, emission, expected_stage2_for_exu(source)
        )
        assert observed.valid == 1

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-WINDOW-DECAY", "SC-SUPPRESS-SAME-LEVEL1")
async def test_window_tail_keeps_suppression_then_closes(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    record = _flush_payload(level=1, flag=0, value=0x40, isFormer=0)
    await _load_flush_window(env, record)

    source = _exu_payload(
        pc=0x0BEE00000B,
        target=0x0CAF00000C,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )

    # counter==3 cycle (after the load response edge): suppressed.
    first = await api.emit(exu=source)
    _, first_observed = await _accept_and_check(env, first, {"valid": 0})
    assert first_observed.valid == 0

    # counter==0 cycle: the record is still valid for this cycle, suppressed.
    tail = await api.emit(exu=source)
    _, tail_observed = await _accept_and_check(env, tail, {"valid": 0})
    assert tail_observed.valid == 0

    # After the counter==0 cycle the window is closed: the same source passes.
    after_close = await api.emit(exu=source)
    _, after_observed = await _accept_and_check(
        env, after_close, expected_stage2_for_exu(source)
    )
    assert after_observed.valid == 1

    await _finish(env)


# ---------------------------------------------------------------------------
# Reset: window clear and first acceptance after reset.
# ---------------------------------------------------------------------------

@pytest.mark.api
@pytest.mark.scenario("SC-RESET-WINDOW", "SC-SUPPRESS-SAME-LEVEL1")
async def test_reset_clears_flush_window_and_allows_same_entry(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    record = _flush_payload(level=1, flag=0, value=0x40, isFormer=0)
    await _load_flush_window(env, record)

    same_entry = _exu_payload(
        pc=0x0DAD00000D,
        target=0x0BEE00000E,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    suppressed_emission = await api.emit(exu=same_entry)
    _, suppressed_observed = await _accept_and_check(
        env, suppressed_emission, {"valid": 0}
    )
    assert suppressed_observed.valid == 0

    # The old record is still inside the window.  Asserting reset clears it.
    reset_observations = await api.reset()
    assert reset_observations and all(
        observation.valid == 0 for observation in reset_observations
    )

    accepted_emission = await api.emit(exu=same_entry)
    _, accepted_observed = await _accept_and_check(
        env, accepted_emission, expected_stage2_for_exu(same_entry)
    )
    assert accepted_observed.valid == 1

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-RESET-FIRST", "SC-RESET-VALID")
async def test_reset_first_acceptance_uses_new_payload_only(redirect_generator__env):
    env = redirect_generator__env
    api = env.api
    await api.reset()

    old_payload = _exu_payload(
        pc=0x0E0E0E0E0E,
        target=0x0F0F0F0F0F,
        robIdx_value=0x60,
    )
    old_emission = await api.emit(exu=old_payload)
    _, old_observed = await _accept_and_check(
        env, old_emission, expected_stage2_for_exu(old_payload)
    )
    assert old_observed.valid == 1

    reset_observations = await api.reset()
    assert reset_observations and all(
        observation.valid == 0 for observation in reset_observations
    )

    new_payload = _exu_payload(
        pc=0x0101010101,
        target=0x0202020202,
        robIdx_value=0x30,
    )
    new_emission = await api.emit(exu=new_payload)
    assert new_emission.pre_sample.valid == 0
    _, new_observed = await _accept_and_check(
        env, new_emission, expected_stage2_for_exu(new_payload)
    )
    assert new_observed.valid == 1
    assert new_observed.as_logical()["pc"] == new_payload["pc"]

    # The pre-reset transaction must not come back as a valid presentation.
    for observation in await api.observe(2):
        assert observation.valid == 0

    await _finish(env)
