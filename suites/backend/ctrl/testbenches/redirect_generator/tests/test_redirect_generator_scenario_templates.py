"""Scenario entry implementations for the RedirectGenerator verification spec.

Stage 14.1 (test_case_implementation_in_batch) replaces the Stage-13 template
placeholders for the seven missing active scenarios with real stimulus,
independent expected values, actual field comparison and bounded completion.
The already-passing api cases in tests/test_api_functional.py are not rewritten.

Sources
-------
* verification spec: ut_project/docs/spec/verification/RedirectGenerator.md
  (sha256 c7d358121ad60e5f486d62a1c71f3455d91e727f0790625c8dfb6388ee5c8c43;
  30 scenarios = 27 active + 3 deferred)
* confirmed independent input: inputs/docs/RedirectGenerator.md
  (sha256 720897b30c54bb6b98361a3b979ce9d771095c53c5742a9d26b8c50e6e39b80c)
  sections P-OLDEST-SELECT, P-SOURCE-GATING, P-PIPELINE-REGISTER,
  P-FLUSH-AFTER-SUPPRESS, P-FLUSH-WINDOW, P-ROBFLUSH-MASK, P-RESET.
* transaction environment: ut_project/env/api.py (Request/emit/accept/
  response/finish and the EXU fixed-answer helper).

Every expected mapping is derived from the request bytes with an independent
model (_RedirectModel) built from the confirmed source properties, never from a
DUT snapshot.  The model reproduces the documented single-slot s1 register, the
one-cycle delay, the per-source ring/level/former suppression, the 7->3->1->0
flushAfter decay and the robFlush record priority.  It is checked against the
real DUT edge by edge through the environment Scoreboard.

Deferred by the verification spec (kept as explicit skips, never PASS):

* SC-LEVEL0-SAME (OPEN-LEVEL-01)
* SC-XSTATE-PAYLOAD (OPEN-XSTATE-01)
* SC-XSTATE-COUNTER (OPEN-XSTATE-01)
"""

import random

import pytest

from suites.backend.ctrl.testbenches.redirect_generator.env.api import (
    EXU_TABLE,
    REPLAY_TABLE,
    Request,
    expected_stage2_for_exu,
    minimal_exu_payload,
    to_input_transaction,
)


# ---------------------------------------------------------------------------
# Independent request builders (confirmed field lists from the design spec).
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
        "pc": 0x0F0E0D0C0BB,
        "ftqOffset": 0b01010,
        "isRVC": 1,
        "target": 0x0A0B0C0D0EE,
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


def _gated_expected(source, exu, replay):
    """Build the full 30-field stage2 mapping for the accepted source.

    EXU direction reuses the api fixed-answer property; the replay direction
    zeros the 12 EXU-only fields and sets the two source markers, taking the 15
    common fields from the replay request.
    """
    if source == "exu":
        return expected_stage2_for_exu(exu)
    expected = {name: 0 for name in EXU_ONLY_FIELDS}
    for name in COMMON_FIELDS:
        expected[name] = int(replay[name])
    expected["valid"] = 1
    expected["isFromLoad"] = 1
    expected["debugIsMemVio"] = 1
    return expected


# ---------------------------------------------------------------------------
# Independent RedirectGenerator model (from inputs/docs/RedirectGenerator.md).
# ---------------------------------------------------------------------------

def _ring_cmp(source, record):
    """P-OLDEST-SELECT ring comparison with the same-entry isFormer tie-break."""
    same_flag = int(source["robIdx_flag"]) == int(record["robIdx_flag"])
    same_value = int(source["robIdx_value"]) == int(record["robIdx_value"])
    same_index = same_flag and same_value
    ring = (
        int(source["robIdx_flag"])
        ^ int(record["robIdx_flag"])
        ^ int(int(source["robIdx_value"]) > int(record["robIdx_value"]))
    )
    tie = (
        same_index
        and not int(source["robIdx_isFormer"])
        and int(record["robIdx_isFormer"]) == 1
    )
    return int(bool(ring) or tie)


def _suppressed_by(source, record):
    """P-FLUSH-AFTER-SUPPRESS three-condition OR for one source."""
    same_flag = int(source["robIdx_flag"]) == int(record["flag"])
    same_value = int(source["robIdx_value"]) == int(record["value"])
    same_index = same_flag and same_value
    level_condition = (
        int(record["level"]) == 1
        and same_index
        and int(source["robIdx_isFormer"]) == int(record["isFormer"])
    )
    ring = (
        int(source["robIdx_flag"])
        ^ int(record["flag"])
        ^ int(int(source["robIdx_value"]) > int(record["value"]))
    )
    tie = (
        same_index
        and not int(source["robIdx_isFormer"])
        and int(record["isFormer"]) == 1
    )
    return bool(level_condition or ring or tie)


def _record_of(channel):
    return {
        "level": int(channel["level"]),
        "flag": int(channel["robIdx_flag"]),
        "value": int(channel["robIdx_value"]),
        "isFormer": int(channel["robIdx_isFormer"]),
    }


class _RedirectModel:
    """Independent single-slot reference model for the RedirectGenerator.

    State: one s1 payload/valid slot, one flushAfter record and its 3-bit
    counter.  advance() consumes one clock edge (the values driven on the three
    input channels for that edge), returns the stage2 snapshot sampled before
    the register update, then applies the documented register update.  A
    payload of None means unknown/X; only valid is then checked.
    """

    def __init__(self):
        self.fa_valid = False
        self.fa = None
        self.counter = 0
        self.s1_valid = 0
        self.s1_payload = None
        # Coverage-side history: the sampled-class history is kept here so the
        # observation uses the same independent model decision as `expected`.
        self.prev_valid_out = 0
        self.prev_payload_out = None
        self.first_accept_after_reset = False
        self.coverage_observation = None

    def reset(self):
        """Model the asynchronous reset: valid + record cleared, payload X."""
        self.fa_valid = False
        self.fa = None
        self.counter = 0
        self.s1_valid = 0
        self.s1_payload = None
        self.prev_valid_out = 0
        self.prev_payload_out = None
        self.first_accept_after_reset = True

    @staticmethod
    def _active(channel):
        return channel is not None and int(channel["valid"]) == 1

    def _source_suppressed(self, source):
        return self.fa_valid and _suppressed_by(source, self.fa)

    def advance(self, exu=None, replay=None, rob_flush=None):
        exu_valid = self._active(exu)
        replay_valid = self._active(replay)
        rob_valid = self._active(rob_flush)
        s1_valid_before = int(bool(self.s1_valid))
        s1_payload_before = self.s1_payload

        # P-OLDEST-SELECT: one-hot selection (EXU priority on a full tie).
        cmp = _ring_cmp(exu, replay) if (exu_valid and replay_valid) else 0
        exu_selected = exu_valid and (not replay_valid or not cmp)
        replay_selected = replay_valid and (not exu_valid or cmp)

        # P-FLUSH-AFTER-SUPPRESS is computed per source, then ANDed with the
        # one-hot selection and the same-edge robFlush clear.
        suppress_exu = self._source_suppressed(exu) if exu_valid else False
        suppress_replay = self._source_suppressed(replay) if replay_valid else False
        accept_exu = exu_selected and not suppress_exu and not rob_valid
        accept_replay = replay_selected and not suppress_replay and not rob_valid
        any_accept = accept_exu or accept_replay

        # P-PIPELINE-REGISTER / P-ROBFLUSH-MASK: sampled output is the held s1
        # register masked combinationally by the current robFlush valid.
        valid_out = int(bool(self.s1_valid) and not rob_valid)
        if self.s1_payload is None:
            payload_out = None
        else:
            payload_out = dict(self.s1_payload)
            payload_out["valid"] = valid_out

        # Coverage frame: every value below comes from the same independent
        # decision used for the expected stage2 mapping, never from the DUT.
        selected = None
        selected_suppressed = False
        if exu_selected and exu is not None:
            selected = exu
            selected_suppressed = suppress_exu
        elif replay_selected and replay is not None:
            selected = replay
            selected_suppressed = suppress_replay
        same_index = False
        same_former = False
        ring_not_older = False
        former_rule = False
        level_val = 0
        former_relation = "00"
        if selected is not None and self.fa_valid and self.fa is not None:
            record = self.fa
            same_index = bool(
                int(selected["robIdx_flag"]) == int(record["flag"])
                and int(selected["robIdx_value"]) == int(record["value"])
            )
            same_former = int(selected["robIdx_isFormer"]) == int(record["isFormer"])
            ring_not_older = bool(
                int(selected["robIdx_flag"])
                ^ int(record["flag"])
                ^ int(int(selected["robIdx_value"]) > int(record["value"]))
            )
            former_rule = bool(
                same_index
                and not int(selected["robIdx_isFormer"])
                and int(record["isFormer"]) == 1
            )
            level_val = int(record["level"])
            former_relation = (
                str(int(selected["robIdx_isFormer"]))
                + str(int(record["isFormer"]))
            )
        older_passed = bool(
            selected is not None
            and self.fa_valid
            and not selected_suppressed
            and not ring_not_older
            and not same_index
        )
        if exu_valid and replay_valid:
            if suppress_exu and suppress_replay:
                per_source_result = "both_suppressed"
            elif suppress_exu:
                per_source_result = "exu_suppressed"
            elif suppress_replay:
                per_source_result = "replay_suppressed"
            else:
                per_source_result = "neither_suppressed"
        elif exu_valid:
            per_source_result = "exu_suppressed" if suppress_exu else "neither_suppressed"
        elif replay_valid:
            per_source_result = "replay_suppressed" if suppress_replay else "neither_suppressed"
        else:
            per_source_result = "neither_suppressed"

        selected_source = "exu" if exu_selected else ("replay" if replay_selected else "none")

        # Pipeline presentation classes use the model's own previous-cycle
        # sampled output, so a repeated presentation is a real observation.
        if valid_out:
            if (
                self.prev_valid_out
                and self.prev_payload_out is not None
                and payload_out == self.prev_payload_out
            ):
                presentation_class = "repeated_present"
            else:
                presentation_class = "single_present"
        elif rob_valid and s1_valid_before:
            presentation_class = "dropped_inflight"
        else:
            presentation_class = "no_present"
        if self.prev_valid_out and valid_out:
            valid_sequence_class = "valid1"
        elif (not self.prev_valid_out) and valid_out:
            valid_sequence_class = "valid_0_1"
        elif self.prev_valid_out and not valid_out:
            valid_sequence_class = "valid_1_0"
        else:
            valid_sequence_class = "valid0"
        if any_accept:
            hold_class = "overwrite_payload"
        elif s1_payload_before is not None:
            hold_class = "hold_payload"
        else:
            hold_class = "no_history"

        # P-FLUSH-WINDOW register update.
        flush_event = any_accept or rob_valid
        old_counter = self.counter
        if flush_event:
            self.fa_valid = True
            self.counter = 7
            if rob_valid:
                self.fa = _record_of(rob_flush)
            else:
                self.fa = _record_of(exu if accept_exu else replay)
        else:
            low_bit = old_counter & 1
            if low_bit:
                self.counter = old_counter >> 1
            self.fa_valid = bool(low_bit and self.fa_valid)

        # s1 payload / valid update (P-PIPELINE-REGISTER).
        if any_accept:
            self.s1_valid = 1
            if accept_exu:
                self.s1_payload = _gated_expected("exu", exu, replay)
            else:
                self.s1_payload = _gated_expected("replay", exu, replay)
        else:
            self.s1_valid = 0

        # G-GATING classes for the payload presented/held on this edge.
        if accept_exu:
            gate_source = "exu"
            gate_payload = exu
            is_from_load = 0
            debug_is_mem_vio = 0
        elif accept_replay:
            gate_source = "replay"
            gate_payload = replay
            is_from_load = 1
            debug_is_mem_vio = 1
        elif self.s1_payload is not None:
            gate_payload = self.s1_payload
            is_from_load = int(gate_payload.get("isFromLoad", 0))
            debug_is_mem_vio = int(gate_payload.get("debugIsMemVio", 0))
            gate_source = "replay" if (is_from_load or debug_is_mem_vio) else "exu"
        else:
            gate_payload = None
            is_from_load = 0
            debug_is_mem_vio = 0
            gate_source = "none"
        specials = (
            [int(gate_payload.get(name, 0)) for name in EXU_ONLY_FIELDS]
            if gate_payload is not None
            else []
        )
        special_zero = bool(specials) and all(value == 0 for value in specials)
        special_pass = bool(specials) and all(value != 0 for value in specials)

        # G-FLUSH-WINDOW classes from the post-edge register state.
        if rob_valid:
            window_event = "robflush_load"
        elif any_accept:
            window_event = "accept_load"
        else:
            window_event = "no_event"
        if rob_valid:
            record_source = "rob_flush"
        elif any_accept:
            record_source = "accepted_source"
        else:
            record_source = "none"
        if flush_event:
            decay_step = "loaded"
        elif old_counter & 1:
            decay_step = "decayed"
        else:
            decay_step = "held"
        if self.counter == 0:
            window_tail = "counter0_valid1" if self.fa_valid else "counter0_valid0"
        else:
            window_tail = "not_tail"
        if rob_valid:
            priority_class = "robflush_priority"
        elif any_accept:
            priority_class = "accept_priority"
        else:
            priority_class = "none"

        # G-ROBFLUSH classes from the pre-update inflight slot.
        if s1_valid_before:
            inflight_class = "pending_s1"
        elif exu_valid or replay_valid:
            inflight_class = "same_cycle_select"
        else:
            inflight_class = "none"
        if rob_valid and (exu_valid or replay_valid):
            record_priority = "rob_over_source"
        elif any_accept:
            record_priority = "source_only"
        else:
            record_priority = "none"
        if s1_payload_before is None:
            payload_keep = "no_payload"
        elif rob_valid:
            payload_keep = "kept"
        elif any_accept:
            payload_keep = "changed"
        else:
            payload_keep = "kept"

        first_after_reset = bool(any_accept and self.first_accept_after_reset)

        self.coverage_observation = {
            "exu_valid": int(exu_valid),
            "replay_valid": int(replay_valid),
            "input_stable": True,
            "flag_exu": int(exu["robIdx_flag"]) if exu is not None else 0,
            "flag_replay": int(replay["robIdx_flag"]) if replay is not None else 0,
            "value_exu": int(exu["robIdx_value"]) if exu is not None else 0,
            "value_replay": int(replay["robIdx_value"]) if replay is not None else 0,
            "exu_isformer": int(exu["robIdx_isFormer"]) if exu is not None else 0,
            "replay_isformer": int(replay["robIdx_isFormer"]) if replay is not None else 0,
            "selected_source": selected_source,
            "special_all_zero": special_zero,
            "special_passthrough": special_pass,
            "is_from_load": is_from_load,
            "debug_is_mem_vio": debug_is_mem_vio,
            "common_field_source": gate_source,
            "accepted": bool(any_accept),
            "stage2_valid": bool(valid_out),
            "latency": 1,
            "hold_class": hold_class,
            "presentation_class": presentation_class,
            "masked_by_robflush": bool(rob_valid and s1_valid_before),
            "valid_sequence_class": valid_sequence_class,
            "level": level_val,
            "same_index": same_index,
            "same_former": same_former,
            "ring_not_older": ring_not_older,
            "former_rule": former_rule,
            "level0_same": False,
            "suppressed": bool(selected_suppressed),
            "per_source_result": per_source_result,
            "older_passed": older_passed,
            "former_relation": former_relation,
            "window_event": window_event,
            "record_source": record_source,
            "counter": self.counter,
            "flushafter_valid": bool(self.fa_valid),
            "decay_step": decay_step,
            "window_tail": window_tail,
            "priority_class": priority_class,
            "robflush": int(rob_valid),
            "inflight_class": inflight_class,
            "masked_zero": bool(rob_valid and s1_valid_before),
            "record_priority": record_priority,
            "payload_keep": payload_keep,
            "accept_suppressed": bool(rob_valid),
            "reset": 0,
            "reset_phase": "deasserted_first_accept" if first_after_reset else "normal",
            "s1_valid_cleared": True,
            "flushafter_cleared": True,
            "post_reset_accept": bool(first_after_reset),
            "payload_has_x": False,
            "counter_has_x": False,
        }
        self.prev_valid_out = valid_out
        self.prev_payload_out = dict(payload_out) if payload_out is not None else None
        if any_accept:
            self.first_accept_after_reset = False
        return {"valid": valid_out, "payload": payload_out}


# ---------------------------------------------------------------------------
# Model-driven transaction helpers.
# ---------------------------------------------------------------------------

def _check_output(env, model_out, snapshot, where):
    expected = {"valid": int(model_out["valid"])}
    if model_out["payload"] is not None:
        expected = dict(model_out["payload"])
        expected["valid"] = int(model_out["valid"])
    try:
        env.checker.check_fields(expected, snapshot)
    except AssertionError as error:  # add the edge label for triage
        raise AssertionError(f"{where}: {error}") from error


async def _model_reset(env, model, cycles=3):
    observations = await env.api.reset(cycles)
    assert observations and all(obs.valid == 0 for obs in observations)
    model.reset()
    for index, observation in enumerate(observations):
        deasserted = index == len(observations) - 1
        env.sample_coverage({
            "exu_valid": 0,
            "replay_valid": 0,
            "input_stable": True,
            "selected_source": "none",
            "common_field_source": "none",
            "accepted": False,
            "stage2_valid": bool(observation.valid),
            "latency": 1,
            "hold_class": "no_history",
            "presentation_class": "no_present",
            "masked_by_robflush": False,
            "valid_sequence_class": "valid0",
            "level": 0,
            "suppressed": False,
            "per_source_result": "neither_suppressed",
            "older_passed": False,
            "former_relation": "00",
            "window_event": "no_event",
            "record_source": "none",
            "counter": 0,
            "flushafter_valid": False,
            "decay_step": "held",
            "window_tail": "counter0_valid0",
            "priority_class": "none",
            "robflush": 0,
            "inflight_class": "none",
            "masked_zero": False,
            "record_priority": "none",
            "payload_keep": "no_payload",
            "accept_suppressed": False,
            "reset": 0 if deasserted else 1,
            "reset_phase": "normal" if deasserted else "asserted",
            "s1_valid_cleared": observation.valid == 0,
            "flushafter_cleared": True,
            "post_reset_accept": False,
            "payload_has_x": False,
            "counter_has_x": False,
        })
    return observations


async def _model_emit(env, model, *, exu=None, replay=None, rob_flush=None):
    expected = model.advance(exu=exu, replay=replay, rob_flush=rob_flush)
    emission = await env.api.emit(exu=exu, replay=replay, rob_flush=rob_flush)
    _check_output(env, expected, emission.pre_sample, "emit pre-update")
    env.sample_coverage(model.coverage_observation)
    return emission


async def _model_accept(env, model, emission, *, response_inputs=None):
    channels = dict(response_inputs or {})
    expected = model.advance(
        exu=channels.get("exu"),
        replay=channels.get("replay"),
        rob_flush=channels.get("rob_flush"),
    )
    active = {key: value for key, value in channels.items() if value is not None}
    request = env.api.request(**active) if active else None
    acceptance = await env.api.accept(emission, response_inputs=request)
    snapshot = env.api.response(emission)
    assert acceptance.stage2 is snapshot
    _check_output(env, expected, snapshot, "accept response")
    env.sample_coverage(model.coverage_observation)
    return acceptance, snapshot


async def _model_observe(env, model, cycles):
    results = []
    for _ in range(int(cycles)):
        expected = model.advance()
        observation = (await env.api.observe(1))[0]
        _check_output(env, expected, observation.stage2, "idle observe")
        env.sample_coverage(model.coverage_observation)
        results.append(observation)
    return results


async def _finish(env):
    await env.api.finish()
    counts = env.api.counts()
    assert counts["outstanding"] == 0
    assert counts["pending"] == 0


# ---------------------------------------------------------------------------
# Producer-side input snapshot checks (ORACLE-INPUT).
# ---------------------------------------------------------------------------

_EXU_PHYSICAL_PREFIX = "io_oldestExuRedirect_"
_REPLAY_PHYSICAL_PREFIX = "io_loadReplay_"


def _physical_name(prefix, logical):
    if logical == "valid":
        return prefix + "valid"
    return prefix + "bits_" + logical


def _check_producer_snapshot(producer_payload, emission, channel):
    """Compare the frozen driven snapshot with the producer values.

    This is a producer-premise check (ORACLE-INPUT), not a DUT output oracle:
    the request is driven exactly once at the acceptance edge and held through
    it, so emission.request (canonical logical form) and emission.physical
    (frozen physical pin values) are the stable sample.  Every declared field
    must be present with the driven value; no field is dropped, zero-filled or
    truncated.
    """
    request = getattr(emission.request, channel)
    assert request is not None
    assert set(request) == set(producer_payload), (
        f"{channel}: canonical request field set differs from producer payload"
    )
    for name, value in producer_payload.items():
        assert int(request[name]) == int(value), f"{channel}.{name} changed"

    physical = emission.physical.get(channel)
    assert physical is not None
    prefix = (
        _EXU_PHYSICAL_PREFIX if channel == "exu" else _REPLAY_PHYSICAL_PREFIX
    )
    expected_physical = {
        _physical_name(prefix, name): int(value)
        for name, value in producer_payload.items()
    }
    assert set(physical) == set(expected_physical), (
        f"{channel}: driven pin set differs from the declared channel"
    )
    for pin, value in expected_physical.items():
        assert int(physical[pin]) == value, f"{channel} pin {pin} changed"


# ===========================================================================
# SC-INPUT-EXU-STABLE / SC-INPUT-REPLAY-STABLE (ORACLE-INPUT)
# ===========================================================================

@pytest.mark.api
@pytest.mark.scenario("SC-INPUT-EXU-STABLE")
async def test_input_exu_snapshot_stable(redirect_generator__env):
    """EXU producer drives all 28 fields stable through the acceptance edge."""
    env = redirect_generator__env
    api = env.api
    await api.reset()

    exu = _exu_payload(
        ftqIdx_flag=1,
        ftqIdx_value=0b101010,
        canTrain=1,
        pc=0x123456789AB,
        taken=1,
        ftqOffset=0b10101,
        isRVC=1,
        attribute_branchType=0b10,
        attribute_rasAction=0b01,
        target=0x543216789AB,
        level=1,
        backendIGPF=1,
        backendIPF=1,
        backendIAF=1,
        robIdx_flag=1,
        robIdx_value=0xA5,
        robIdx_isFormer=1,
        interrupt=1,
        isMisPred=1,
        fullTarget=0x0123456789ABCDEF,
        satpFlush=1,
        stFtqIdx_flag=1,
        stFtqIdx_value=0b010101,
        stFtqOffset=0b01010,
        stIsRVC=1,
        debugIsCtrl=1,
    )

    emission = await api.emit(exu=exu)
    assert emission.request.active_sources == ("exu",)
    _check_producer_snapshot(exu, emission, "exu")
    # No combinational bypass: the driving edge is not yet a presentation.
    assert emission.pre_sample.valid == 0

    acceptance = await api.accept(emission)
    snapshot = api.response(emission)
    assert acceptance.stage2 is snapshot
    env.checker.check_fields(expected_stage2_for_exu(exu), snapshot)
    assert snapshot.valid == 1

    await _finish(env)


@pytest.mark.api
@pytest.mark.scenario("SC-INPUT-REPLAY-STABLE")
async def test_input_replay_snapshot_stable(redirect_generator__env):
    """Load-replay producer drives all 16 fields stable through the edge."""
    env = redirect_generator__env
    api = env.api
    await api.reset()

    replay = _replay_payload(
        ftqIdx_flag=0,
        ftqIdx_value=0b110001,
        pc=0x0A0B0C0D0EE,
        ftqOffset=0b00111,
        isRVC=0,
        target=0x0B0C0D0E0FF,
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
    _check_producer_snapshot(replay, emission, "replay")
    assert emission.pre_sample.valid == 0

    acceptance = await api.accept(emission)
    snapshot = api.response(emission)
    assert acceptance.stage2 is snapshot
    env.checker.check_fields(_gated_expected("replay", None, replay), snapshot)
    assert snapshot.valid == 1

    await _finish(env)


# ===========================================================================
# SC-SELECT-SINGLE-NONE (ORACLE-RING single / double-invalid)
# ===========================================================================

@pytest.mark.api
@pytest.mark.scenario("SC-SELECT-SINGLE-NONE")
async def test_single_and_no_source_selection(redirect_generator__env):
    """Only-EXU, only-replay and both-invalid selection groups."""
    env = redirect_generator__env
    model = _RedirectModel()

    # Group (a): only EXU valid -> EXU gating, one-cycle presentation.
    await _model_reset(env, model)
    exu_a = _exu_payload(
        pc=0x0A00000001,
        target=0x0B00000002,
        robIdx_flag=1,
        robIdx_value=0x21,
    )
    emission = await _model_emit(env, model, exu=exu_a)
    assert emission.request.active_sources == ("exu",)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    assert snapshot.as_logical()["pc"] == exu_a["pc"]
    assert snapshot.as_logical()["isFromLoad"] == 0

    # Group (b): only replay valid -> replay gating, EXU-only fields zero.
    await _model_reset(env, model)
    replay_b = _replay_payload(
        pc=0x0C00000003,
        target=0x0D00000004,
        robIdx_flag=0,
        robIdx_value=0x42,
        level=1,
    )
    emission = await _model_emit(env, model, replay=replay_b)
    assert emission.request.active_sources == ("replay",)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    for name in EXU_ONLY_FIELDS:
        assert snapshot.as_logical()[name] == 0, name
    assert snapshot.as_logical()["isFromLoad"] == 1
    assert snapshot.as_logical()["debugIsMemVio"] == 1
    assert snapshot.as_logical()["pc"] == replay_b["pc"]

    # Group (c): a known historical acceptance A, then two double-invalid
    # cycles must keep valid=0 while the diagnostic payload holds A.
    await _model_reset(env, model)
    a_payload = _exu_payload(
        pc=0x0E00000005,
        target=0x0F00000006,
        robIdx_flag=1,
        robIdx_value=0x63,
    )
    a_emission = await _model_emit(env, model, exu=a_payload)
    _, a_snapshot = await _model_accept(env, model, a_emission)
    assert a_snapshot.valid == 1
    a_expected = expected_stage2_for_exu(a_payload)

    for observation in await _model_observe(env, model, 2):
        assert observation.valid == 0
        held = dict(a_expected)
        held["valid"] = 0
        env.checker.check_fields(held, observation.stage2)

    await _finish(env)


# ===========================================================================
# SC-PIPE-NO-BYPASS (ORACLE-PIPE)
# ===========================================================================

@pytest.mark.api
@pytest.mark.scenario("SC-PIPE-NO-BYPASS")
async def test_no_combinational_bypass(redirect_generator__env):
    """Output payload follows only the previous-cycle s1 register."""
    env = redirect_generator__env
    model = _RedirectModel()
    await _model_reset(env, model)

    payload = _exu_payload(
        pc=0x13572468AD,
        target=0x246813579B,
        ftqIdx_value=0b111000,
        robIdx_flag=1,
        robIdx_value=0x5C,
    )
    emission = await _model_emit(env, model, exu=payload)
    # Same edge: input is active but the output still shows the old s1 slot.
    assert emission.pre_sample.valid == 0

    # Response cycle: all source inputs are idle (valid=0, payload=0) while
    # the non-valid robFlush payload fields are toggled; robFlush.valid=0, so
    # no acceptance and no flush event.
    response_inputs = {
        "rob_flush": {
            "valid": 0,
            "level": 1,
            "robIdx_flag": 1,
            "robIdx_value": 0xEE,
            "robIdx_isFormer": 1,
        }
    }
    acceptance, snapshot = await _model_accept(
        env, model, emission, response_inputs=response_inputs
    )
    assert acceptance.output_flush is False
    assert acceptance.response_inputs.active_sources == ()
    assert snapshot.valid == 1
    # If there were a combinational bypass the idle current inputs would show
    # zero; the real (non-zero) accepted payload is the register value.
    assert snapshot.as_logical()["pc"] == payload["pc"] != 0
    assert snapshot.as_logical()["robIdx_value"] == payload["robIdx_value"]

    for observation in await _model_observe(env, model, 1):
        assert observation.valid == 0

    await _finish(env)


# ===========================================================================
# SC-SUPPRESS-PER-SOURCE (ORACLE-SUPPRESS)
# ===========================================================================

@pytest.mark.api
@pytest.mark.scenario("SC-SUPPRESS-PER-SOURCE")
async def test_per_source_suppression(redirect_generator__env):
    """Per-source suppression: a suppressed peer must not drop a passable one."""
    env = redirect_generator__env
    model = _RedirectModel()
    record = _flush_payload(level=1, flag=0, value=0x80, isFormer=0)
    rec = _record_of(record)

    async def reload_record():
        await _model_reset(env, model)
        em = await _model_emit(env, model, rob_flush=record)
        await _model_accept(env, model, em)

    # Group (a): replay is suppressed, EXU is older/passable and selected.
    await reload_record()
    exu_a = _exu_payload(
        pc=0x0A1100001,
        target=0x0B1100002,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    replay_a = _replay_payload(
        pc=0x0C1100003,
        target=0x0D1100004,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=0,
    )
    assert _suppressed_by(replay_a, rec) is True
    assert _suppressed_by(exu_a, rec) is False
    emission = await _model_emit(env, model, exu=exu_a, replay=replay_a)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    assert snapshot.as_logical()["pc"] == exu_a["pc"]
    assert snapshot.as_logical()["isFromLoad"] == 0

    # Group (b): EXU is suppressed, replay is older/passable and selected.
    await reload_record()
    exu_b = _exu_payload(
        pc=0x0A2200001,
        target=0x0B2200002,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=0,
    )
    replay_b = _replay_payload(
        pc=0x0C2200003,
        target=0x0D2200004,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    assert _suppressed_by(exu_b, rec) is True
    assert _suppressed_by(replay_b, rec) is False
    emission = await _model_emit(env, model, exu=exu_b, replay=replay_b)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    assert snapshot.as_logical()["pc"] == replay_b["pc"]
    assert snapshot.as_logical()["isFromLoad"] == 1

    # Group (c): both sources suppressed -> no acceptance, next cycle valid=0.
    await reload_record()
    exu_c = _exu_payload(
        pc=0x0A3300001,
        target=0x0B3300002,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=0,
    )
    replay_c = _replay_payload(
        pc=0x0C3300003,
        target=0x0D3300004,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=0,
    )
    assert _suppressed_by(exu_c, rec) is True
    assert _suppressed_by(replay_c, rec) is True
    emission = await _model_emit(env, model, exu=exu_c, replay=replay_c)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    await _finish(env)


# ===========================================================================
# SC-WINDOW-LOAD (ORACLE-WINDOW / ORACLE-ROBFLUSH priority)
# ===========================================================================

@pytest.mark.api
@pytest.mark.scenario("SC-WINDOW-LOAD")
async def test_window_load_source_and_priority(redirect_generator__env):
    """ROB-flush load, live-acceptance load and record priority."""
    env = redirect_generator__env
    model = _RedirectModel()

    # Group (a): robFlush R loads the window even with a same-edge source S.
    await _model_reset(env, model)
    r_a = _flush_payload(level=1, flag=0, value=0x60, isFormer=0)
    s_a = _exu_payload(
        pc=0x0A4400001,
        target=0x0B4400002,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, rob_flush=r_a, exu=s_a)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    # A source equal to R is inside the R-bounded window -> suppressed.
    same_r = _exu_payload(
        pc=0x0A4400003,
        target=0x0B4400004,
        robIdx_flag=0,
        robIdx_value=0x60,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=same_r)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    # 0x50 is passable under R (<=0x60) but suppressed under S (>0x40); an
    # S-bounded window would wrongly reject it.
    d_a = _exu_payload(
        pc=0x0A4400005,
        target=0x0B4400006,
        robIdx_flag=0,
        robIdx_value=0x50,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=d_a)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    assert snapshot.as_logical()["pc"] == d_a["pc"]

    # Group (b): a live acceptance A loads the window.
    await _model_reset(env, model)
    accept_a = _exu_payload(
        pc=0x0A5500001,
        target=0x0B5500002,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=accept_a)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1

    later = _exu_payload(
        pc=0x0A5500003,
        target=0x0B5500004,
        robIdx_flag=0,
        robIdx_value=0x60,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=later)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    older = _exu_payload(
        pc=0x0A5500005,
        target=0x0B5500006,
        robIdx_flag=0,
        robIdx_value=0x20,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=older)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    assert snapshot.as_logical()["pc"] == older["pc"]

    # Group (c): record priority - ROB R wins over same-edge selected S.
    await _model_reset(env, model)
    r_c = _flush_payload(level=1, flag=0, value=0x40, isFormer=0)
    s_c = _exu_payload(
        pc=0x0A6600001,
        target=0x0B6600002,
        robIdx_flag=0,
        robIdx_value=0x60,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, rob_flush=r_c, exu=s_c)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    # 0x50 is suppressed under R (>0x40) but passable under S (<=0x60).
    d_c = _exu_payload(
        pc=0x0A6600003,
        target=0x0B6600004,
        robIdx_flag=0,
        robIdx_value=0x50,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=d_c)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    await _finish(env)


# ===========================================================================
# SC-ROBFLUSH-RECORD-KEEP (ORACLE-ROBFLUSH record / keep / reload)
# ===========================================================================

@pytest.mark.api
@pytest.mark.scenario("SC-ROBFLUSH-RECORD-KEEP")
async def test_robflush_record_priority_and_keep(redirect_generator__env):
    """Record priority R, window reload and diagnostic payload keep."""
    env = redirect_generator__env
    model = _RedirectModel()
    await _model_reset(env, model)

    a_payload = _exu_payload(
        pc=0x0A7700001,
        target=0x0B7700002,
        robIdx_flag=0,
        robIdx_value=0x20,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=a_payload)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1

    r = _flush_payload(level=1, flag=0, value=0x40, isFormer=0)
    s = _exu_payload(
        pc=0x0A7700003,
        target=0x0B7700004,
        robIdx_flag=0,
        robIdx_value=0x60,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, rob_flush=r, exu=s)
    # Diagnostic payload hold: s1 payload A is not cleared, but it is not
    # presented as valid data.
    assert emission.pre_sample.valid == 0
    held = expected_stage2_for_exu(a_payload)
    held["valid"] = 0
    env.checker.check_fields(held, emission.pre_sample)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    # Same-as-R source: suppressed by R but passable by S.  Counting the
    # suppressed attempts shows the counter was reloaded to 7; a non-reloaded
    # counter (continuing from the pre-flush value) would pass after one.
    same_r = _exu_payload(
        pc=0x0A7700005,
        target=0x0B7700006,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    suppressed_attempts = 0
    accepted = False
    snapshot = None
    for _ in range(5):
        emission = await _model_emit(env, model, exu=same_r)
        _, snapshot = await _model_accept(env, model, emission)
        if snapshot.valid == 1:
            accepted = True
            break
        suppressed_attempts += 1
    assert accepted is True
    assert suppressed_attempts == 2
    assert snapshot.as_logical()["robIdx_value"] == same_r["robIdx_value"]

    await _finish(env)


# ---------------------------------------------------------------------------
# Functional-coverage refinement: remaining legal G-SELECT / G-GATING /
# G-PIPELINE / G-FLUSH-SUPPRESS bins that the keyword scenarios never sampled.
# Every case below is legal dual/single-source stimulus, uses the independent
# _RedirectModel for expected values and the real DUT through env.api; no
# assertion is relaxed to make a bin pass.
# ---------------------------------------------------------------------------


def _cmp_selects_replay(flag_exu, flag_replay, value_exu, value_replay):
    """Documented cmp bit: 1 selects replay, 0 selects EXU (P-OLDEST-SELECT)."""
    return int(
        bool(flag_exu)
        ^ bool(flag_replay)
        ^ (int(value_exu) > int(value_replay))
    )


@pytest.mark.scenario("SC-SELECT-SINGLE-NONE", "SC-PIPE-NO-BYPASS")
async def test_selection_flag_value_and_former_matrix(redirect_generator__env):
    """G-SELECT: all flag/value branches and all same-index isFormer pairs.

    Legal stimulus only: two sources are valid on the same edge, payloads are
    held stable through the acceptance edge, robFlush is low and reset has
    cleared the flushAfter window before every case.  The expected selected
    source comes from the documented cmp expression; the acceptance response is
    also compared field by field against the independent model.
    """
    env = redirect_generator__env
    model = _RedirectModel()

    # flag pair (exu, replay) x value relation (exu greater/less/equal).
    flag_value_cases = [
        (flag_exu, flag_replay, relation)
        for flag_exu, flag_replay in ((0, 1), (1, 0), (1, 1))
        for relation in ("exu_gt", "exu_lt", "exu_eq")
    ]
    for index, (flag_exu, flag_replay, relation) in enumerate(flag_value_cases):
        await _model_reset(env, model)
        if relation == "exu_gt":
            value_exu, value_replay = 0x60, 0x20
        elif relation == "exu_lt":
            value_exu, value_replay = 0x20, 0x60
        else:
            value_exu = value_replay = 0x40
        exu = _exu_payload(
            pc=0x0A0000000 + index,
            target=0x0B0000000 + index,
            robIdx_flag=flag_exu,
            robIdx_value=value_exu,
            robIdx_isFormer=0,
        )
        replay = _replay_payload(
            pc=0x0C0000000 + index,
            target=0x0D0000000 + index,
            robIdx_flag=flag_replay,
            robIdx_value=value_replay,
            robIdx_isFormer=0,
        )
        expect_replay = bool(
            _cmp_selects_replay(flag_exu, flag_replay, value_exu, value_replay)
        )
        emission = await _model_emit(env, model, exu=exu, replay=replay)
        _, snapshot = await _model_accept(env, model, emission)
        assert snapshot.valid == 1
        logical = snapshot.as_logical()
        assert logical["pc"] == (replay["pc"] if expect_replay else exu["pc"])
        assert logical["isFromLoad"] == (1 if expect_replay else 0)

    # Same index (flag/value) with every isFormer pair.  isFormer=1 wins a
    # differing tie; equal isFormer falls back to EXU priority.
    former_cases = (
        (0, 0, "exu"),
        (0, 1, "replay"),
        (1, 0, "exu"),
        (1, 1, "exu"),
    )
    for index, (exu_former, replay_former, expect_source) in enumerate(former_cases):
        await _model_reset(env, model)
        exu = _exu_payload(
            pc=0x0E0000000 + index,
            target=0x0F0000000 + index,
            robIdx_flag=0,
            robIdx_value=0x30,
            robIdx_isFormer=exu_former,
        )
        replay = _replay_payload(
            pc=0x100000000 + index,
            target=0x110000000 + index,
            robIdx_flag=0,
            robIdx_value=0x30,
            robIdx_isFormer=replay_former,
        )
        emission = await _model_emit(env, model, exu=exu, replay=replay)
        _, snapshot = await _model_accept(env, model, emission)
        assert snapshot.valid == 1
        logical = snapshot.as_logical()
        if expect_source == "replay":
            assert logical["pc"] == replay["pc"]
            assert logical["isFromLoad"] == 1
        else:
            assert logical["pc"] == exu["pc"]
            assert logical["isFromLoad"] == 0

    await _finish(env)


@pytest.mark.scenario(
    "SC-GATING-EXU",
    "SC-PIPE-SINGLE",
    "SC-ROBFLUSH-OUTPUT",
    "SC-PIPE-OUTPUT-DROP",
)
async def test_gating_passthrough_and_pipeline_drop(redirect_generator__env):
    """G-GATING passthrough plus G-PIPELINE repeated/dropped/masked bins.

    A legal EXU request with all twelve EXU-special fields non-zero proves the
    pass-through profile.  Two back-to-back acceptances produce consecutive
    stage2 valid=1 presentations.  A robFlush on the response cycle of an
    in-flight acceptance must combinationally clear stage2 valid, keep the s1
    payload and never re-send it.
    """
    env = redirect_generator__env
    model = _RedirectModel()
    await _model_reset(env, model)

    exu_a = _exu_payload(
        pc=0x0A4000001,
        target=0x0B4000002,
        canTrain=1,
        taken=1,
        attribute_branchType=0b11,
        attribute_rasAction=0b11,
        backendIGPF=1,
        backendIPF=1,
        backendIAF=1,
        interrupt=1,
        isMisPred=1,
        fullTarget=0xFEDCBA9876543210,
        satpFlush=1,
        debugIsCtrl=1,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=0,
    )
    emission = await _model_emit(env, model, exu=exu_a)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    logical = snapshot.as_logical()
    for name in EXU_ONLY_FIELDS:
        assert logical[name] != 0, name
    assert logical["isFromLoad"] == 0
    assert logical["debugIsMemVio"] == 0

    # Two consecutive acceptances: the second acceptance edge still presents
    # the first transaction, then the following edge presents the second one.
    exu_b = _exu_payload(
        pc=0x0A4000003,
        target=0x0B4000004,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )
    emission_b = await _model_emit(env, model, exu=exu_b)
    _, snapshot_b = await _model_accept(env, model, emission_b)
    assert snapshot_b.valid == 1
    assert snapshot_b.as_logical()["pc"] == exu_b["pc"]

    # Accept C, then robFlush on its response cycle: the in-flight payload is
    # dropped, not presented, and not re-sent on later cycles.
    exu_c = _exu_payload(
        pc=0x0A4000005,
        target=0x0B4000006,
        robIdx_flag=0,
        robIdx_value=0x20,
        robIdx_isFormer=0,
    )
    rob = _flush_payload(level=1, flag=0, value=0x20, isFormer=0)
    emission_c = await _model_emit(env, model, exu=exu_c)
    _, dropped = await _model_accept(
        env, model, emission_c, response_inputs={"rob_flush": rob}
    )
    assert dropped.valid == 0
    for observation in await _model_observe(env, model, 2):
        assert observation.valid == 0
        assert observation.stage2.as_logical()["pc"] == exu_c["pc"]

    await _finish(env)


@pytest.mark.scenario("SC-SUPPRESS-PER-SOURCE")
async def test_suppression_former_relation_matrix(redirect_generator__env):
    """G-FLUSH-SUPPRESS: former_rule and all source-vs-record isFormer pairs.

    A level=1 record sharing flag/value with the selected source suppresses it
    when the source is isFormer=0 and the record isFormer=1 (former_rule), and
    also when both are isFormer=1 (same_index).  The opposite relation
    (source isFormer=1, record isFormer=0) must pass as the older source.
    """
    env = redirect_generator__env
    model = _RedirectModel()

    async def load_record(record):
        await _model_reset(env, model)
        emission = await _model_emit(env, model, rob_flush=record)
        await _model_accept(env, model, emission)

    record_former = _flush_payload(level=1, flag=0, value=0x80, isFormer=1)
    rec_former = _record_of(record_former)

    # Source isFormer=0 under a isFormer=1 record: former_rule suppression.
    await load_record(record_former)
    source_zero = _exu_payload(
        pc=0x0A5000001,
        target=0x0B5000002,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=0,
    )
    assert _suppressed_by(source_zero, rec_former) is True
    emission = await _model_emit(env, model, exu=source_zero)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    # Source isFormer=1 under a isFormer=1 record: same_index suppression.
    await load_record(record_former)
    source_one = _exu_payload(
        pc=0x0A5000003,
        target=0x0B5000004,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=1,
    )
    assert _suppressed_by(source_one, rec_former) is True
    emission = await _model_emit(env, model, exu=source_one)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 0

    # Source isFormer=1 under a isFormer=0 record: the documented tie-break
    # makes this source older, so it must pass and be accepted.
    record_plain = _flush_payload(level=1, flag=0, value=0x80, isFormer=0)
    await load_record(record_plain)
    source_former = _exu_payload(
        pc=0x0A5000005,
        target=0x0B5000006,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=1,
    )
    assert _suppressed_by(source_former, _record_of(record_plain)) is False
    emission = await _model_emit(env, model, exu=source_former)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    assert snapshot.as_logical()["pc"] == source_former["pc"]
    assert snapshot.as_logical()["robIdx_isFormer"] == 1

    await _finish(env)


@pytest.mark.scenario("SC-PIPE-SINGLE")
async def test_consecutive_acceptance_produces_valid1_sequence(redirect_generator__env):
    """SC-PIPE-SINGLE sample B: two consecutive accepted transactions.

    api.accept() deliberately forbids a new source on the response cycle, so
    this case advances the same single driver for two consecutive drive edges
    (A then B) and one idle edge.  Both presentation edges carry valid=1, which
    is the legal valid1 sequence class in G-PIPELINE; the independent model
    supplies every expected payload one cycle ahead.  No second driver and no
    direct DUT pin write is used.
    """
    env = redirect_generator__env
    model = _RedirectModel()
    await _model_reset(env, model)
    exu_a = _exu_payload(
        pc=0x0A6000001,
        target=0x0B6000002,
        robIdx_flag=0,
        robIdx_value=0x80,
        robIdx_isFormer=0,
    )
    exu_b = _exu_payload(
        pc=0x0A6000003,
        target=0x0B6000004,
        robIdx_flag=0,
        robIdx_value=0x40,
        robIdx_isFormer=0,
    )

    expected_a = model.advance(exu=exu_a)
    obs_a = await env._advance(to_input_transaction(Request(exu=exu_a)))
    _check_output(env, expected_a, obs_a.stage2, "consecutive drive A")
    env.sample_coverage(model.coverage_observation)

    # A is presented on this edge while B is accepted on the same edge.
    expected_b = model.advance(exu=exu_b)
    obs_b = await env._advance(to_input_transaction(Request(exu=exu_b)))
    _check_output(env, expected_b, obs_b.stage2, "consecutive drive B")
    assert obs_b.stage2.valid == 1
    assert obs_b.stage2.as_logical()["pc"] == exu_a["pc"]
    env.sample_coverage(model.coverage_observation)

    # B is presented here: two consecutive valid=1 cycles.
    expected_c = model.advance()
    obs_c = await env._advance(to_input_transaction(Request()))
    _check_output(env, expected_c, obs_c.stage2, "consecutive present B")
    assert obs_c.stage2.valid == 1
    assert obs_c.stage2.as_logical()["pc"] == exu_b["pc"]
    env.sample_coverage(model.coverage_observation)

    expected_d = model.advance()
    obs_d = await env._advance(to_input_transaction(Request()))
    _check_output(env, expected_d, obs_d.stage2, "consecutive tail")
    assert obs_d.stage2.valid == 0
    env.sample_coverage(model.coverage_observation)

    await env.api.finish()


# ---------------------------------------------------------------------------
# Deferred by the verification spec: preserved as explicit entries, no fake
# expected and no PASS credit.
# ---------------------------------------------------------------------------

@pytest.mark.scenario("SC-LEVEL0-SAME")
async def test_level0_same_index_boundary(redirect_generator__env):
    """SC-LEVEL0-SAME / R-LEVEL-BOUNDARY / FP-LEVEL0-SAME (deferred).

    Planned legal stimulus
        Establish a record with flush.rob.level=0 whose robIdx shares
        flag/value/isFormer with the selected source S, then select S inside the
        window with flush.rob.valid=0.

    Why it is not implemented
        The current candidate clause predicts no suppression, but the upstream
        ROB flush level=0 encoding is unconfirmed (OPEN-LEVEL-01).  No
        independent oracle exists, so the expected result cannot be decided and
        the scenario must not be reported as PASS.

    Completion condition (not closeable this round)
        Obtain the upstream ROB flush level encoding contract, rewrite expected
        and completion, add paired same-index observations, and only then
        implement.  Until that external input arrives this entry stays deferred.
    """
    env = redirect_generator__env
    pytest.skip(
        "deferred SC-LEVEL0-SAME: OPEN-LEVEL-01 missing upstream level=0 semantics"
    )


@pytest.mark.scenario("SC-XSTATE-PAYLOAD")
async def test_xstate_payload_after_reset(redirect_generator__env):
    """SC-XSTATE-PAYLOAD / R-XSTATE / FP-XSTATE-PAYLOAD (deferred).

    Planned legal stimulus
        After a reset, do not initialize s1 payload (keep the pre-reset value or
        leave it uninitialized) and sample with redirect.stage2.valid=0 and then
        valid=1.  Do not inject an illegal payload as a functional counterexample.

    Why it is not implemented
        OPEN-XSTATE-01: there is no X-check or formal evidence.  While valid=0
        the payload must not be compared; when valid=1 an X-bearing payload may
        only be recorded as an X state, never accepted as functional PASS.

    Completion condition (not closeable this round)
        Add X-check/formal evidence that defines the trustworthy post-reset
        payload range, then rewrite expected and completion before implementing.
    """
    env = redirect_generator__env
    pytest.skip(
        "deferred SC-XSTATE-PAYLOAD: OPEN-XSTATE-01 missing X-check/formal evidence"
    )


@pytest.mark.scenario("SC-XSTATE-COUNTER")
async def test_xstate_counter_after_reset(redirect_generator__env):
    """SC-XSTATE-COUNTER / R-XSTATE / FP-XSTATE-COUNTER (deferred).

    Planned legal stimulus
        After a reset the counter may be X; while flushAfter_valid=0 apply a
        source selection, then trigger one window load and follow its decay and
        suppression cycle by cycle.

    Why it is not implemented
        OPEN-XSTATE-01: the counter has no direct observable port and there is no
        X-check or formal evidence.  The existence of X cannot be proven from the
        ports, so only indirect behavior could be recorded and no functional PASS
        is allowed.

    Completion condition (not closeable this round)
        Add X-check/formal evidence for the counter or a defensible indirect
        proof, then rewrite expected and completion before implementing.
    """
    env = redirect_generator__env
    pytest.skip(
        "deferred SC-XSTATE-COUNTER: OPEN-XSTATE-01 missing counter X evidence"
    )


# ===========================================================================
# Stage 17: constrained random (real DUT, fixed seed, independent oracle)
# ===========================================================================
#
# Applicability is decided per declared scenario in
# docs/reviews/RedirectGenerator-stage-evidence.md (random.strategies).  Only
# the scenarios whose input/history/composition space is genuinely larger than
# the directed matrix are run here.  Both nodes:
#   * use the real native DUT through the existing `env` fixture (the
#     `native_dut` fixture seeds xsp with the requested seed and records
#     `declared_native_seed`);
#   * derive the Python RNG deterministically from that declared seed, so a
#     rerun with the same requested seed regenerates the same stimulus;
#   * build every expected stage2 value with `_RedirectModel` (the independent
#     model from the confirmed input document), never from a DUT snapshot;
#   * compare the whole 30-field stage2 mapping at every advanced edge through
#     `_check_output` and settle every emission/response with `_finish`.
# Level=0 records are deliberately excluded: their upstream encoding is
# OPEN-LEVEL-01 and has no independent oracle, so random must not turn that
# deferred boundary into an accidental PASS.

_RANDOM_ARBITRATION_MODES = (
    "exu_only",
    "replay_only",
    "dual_random",
    "tie_former",
    "full_tie",
)


def _random_exu(rng):
    """A complete legal EXU request with every declared field randomized."""
    payload = _exu_payload()
    for name, field in EXU_TABLE.items():
        if name != "valid":
            payload[name] = rng.getrandbits(field.width)
    payload["valid"] = 1
    return payload


def _random_replay(rng):
    """A complete legal load-replay request with every declared field random."""
    payload = _replay_payload()
    for name, field in REPLAY_TABLE.items():
        if name != "valid":
            payload[name] = rng.getrandbits(field.width)
    payload["valid"] = 1
    return payload


def _random_flush(rng):
    """A legal level=1 robFlush record (level=0 stays deferred/open)."""
    return _flush_payload(
        level=1,
        flag=rng.getrandbits(1),
        value=rng.getrandbits(8),
        isFormer=rng.getrandbits(1),
    )


def _relation_index(rng, record, relation):
    """Return a robIdx (flag, value, isFormer) with the requested relation."""
    flag_r = int(record["flag"])
    value_r = int(record["value"])
    if relation == "same_same_former":
        return flag_r, value_r, int(record["isFormer"])
    if relation == "same_diff_former":
        return flag_r, value_r, 1 - int(record["isFormer"])
    if relation == "older_pass":
        if value_r > 0:
            return flag_r, value_r - 1, rng.getrandbits(1)
        # Different flag with a larger value is still ring-older (cmp = 0).
        return 1 - flag_r, 0xFF, rng.getrandbits(1)
    if relation == "newer_suppress":
        if value_r < 0xFF:
            return flag_r, value_r + 1, rng.getrandbits(1)
        # Different flag with a smaller/equal value is ring-not-older (cmp = 1).
        return 1 - flag_r, 0x00, rng.getrandbits(1)
    if relation == "random":
        return rng.getrandbits(1), rng.getrandbits(8), rng.getrandbits(1)
    raise AssertionError(f"unknown relation {relation!r}")


def _relation_source(rng, record, relation, channel):
    """A random legal source whose robIdx relation to `record` is constrained."""
    payload = _random_exu(rng) if channel == "exu" else _random_replay(rng)
    flag, value, is_former = _relation_index(rng, record, relation)
    payload["robIdx_flag"] = flag
    payload["robIdx_value"] = value
    payload["robIdx_isFormer"] = is_former
    return payload


async def _random_arbitration_edge(env, model, rng, mode, former=None):
    """Drive one randomized selection edge and return its model frame/snapshot."""
    exu = _random_exu(rng)
    replay = _random_replay(rng)
    expected = None
    if mode == "exu_only":
        replay = None
        expected = "exu"
    elif mode == "replay_only":
        exu = None
        expected = "replay"
    elif mode == "tie_former":
        if former is None:
            former = "exu" if rng.getrandbits(1) else "replay"
        flag = rng.getrandbits(1)
        value = rng.getrandbits(8)
        for channel, payload in (("exu", exu), ("replay", replay)):
            payload["robIdx_flag"] = flag
            payload["robIdx_value"] = value
            payload["robIdx_isFormer"] = 1 if channel == former else 0
        expected = former
    elif mode == "full_tie":
        flag = rng.getrandbits(1)
        value = rng.getrandbits(8)
        is_former = rng.getrandbits(1)
        for payload in (exu, replay):
            payload["robIdx_flag"] = flag
            payload["robIdx_value"] = value
            payload["robIdx_isFormer"] = is_former
        expected = "exu"
    elif mode != "dual_random":
        raise AssertionError(f"unknown mode {mode!r}")
    emission = await _model_emit(env, model, exu=exu, replay=replay)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    return frame, snapshot, expected


async def _random_request(
    env, model, *, exu=None, replay=None, rob_flush=None, response_flush=None
):
    """Drive one randomized request with an optional response-cycle robFlush."""
    emission = await _model_emit(env, model, exu=exu, replay=replay, rob_flush=rob_flush)
    if response_flush is not None:
        _, snapshot = await _model_accept(
            env, model, emission, response_inputs={"rob_flush": response_flush}
        )
    else:
        _, snapshot = await _model_accept(env, model, emission)
    return snapshot


@pytest.mark.random
@pytest.mark.scenario(
    "SC-SELECT-DUAL-CMP",
    "SC-SELECT-TIE-FORMER",
    "SC-SELECT-EXU-PRIORITY",
    "SC-SELECT-SINGLE-NONE",
    "SC-GATING-REPLAY",
    "SC-GATING-EXU",
    "SC-GATING-COMMON",
    "SC-PIPE-LATENCY",
    "SC-PIPE-NO-BYPASS",
    "SC-PIPE-SINGLE",
    "SC-HOLD-VALID0",
    "SC-HOLD-PAYLOAD-OVERWRITE",
)
async def test_random_selection_gating_pipeline(redirect_generator__env):
    """Constrained random over selection, gating, pipeline and payload hold.

    Random space that directed samples do not reach: the full 2x2x256 robIdx
    space of both sources, random pc/target/offset/attribute/fullTarget/
    checkpoint payloads, and arbitrary interleavings of single/dual/tie/idle
    edges.  Each accepted edge is checked as the whole 30-field stage2 mapping
    by `_RedirectModel`, so a wrong source, a truncated/zeroed EXU-only field,
    a mixed common field, a bypassed or repeated presentation, or a stale hold
    is a real assertion failure, not a coverage miss.
    """
    env = redirect_generator__env
    seed = int(getattr(env, "dut").declared_native_seed)
    python_seed = (seed << 8) ^ 0xA11CE
    rng = random.Random(python_seed)
    print(
        "[random] node=selection_gating_pipeline "
        f"declared_native_seed={seed} python_rng_seed={python_seed}"
    )
    model = _RedirectModel()
    await _model_reset(env, model)
    modes = set()
    selected_sources = set()
    presentations = 0

    # Deterministic prologue: guarantee each arbitration equivalence class is
    # exercised at least once; data values are still randomized.
    for mode, former in (
        ("exu_only", None),
        ("replay_only", None),
        ("tie_former", "exu"),
        ("tie_former", "replay"),
        ("full_tie", None),
        ("dual_random", None),
    ):
        # The previous accepted edge arms the flush-after window with its own
        # index; a following random source can then be legitimately suppressed.
        # Reset to a clean window so each arbitration class sees a real
        # acceptance, which makes the valid==1 assertion non-vacuous.
        await _model_reset(env, model)
        frame, snapshot, expected = await _random_arbitration_edge(
            env, model, rng, mode, former
        )
        modes.add(mode)
        selected_sources.add(frame["selected_source"])
        if expected is not None:
            assert frame["selected_source"] == expected
            assert snapshot.valid == 1
            logical = snapshot.as_logical()
            if expected == "exu":
                assert logical["isFromLoad"] == 0
            else:
                assert logical["isFromLoad"] == 1
        if snapshot.valid:
            presentations += 1

    for _ in range(90):
        if rng.random() < 0.12:
            await _model_observe(env, model, rng.randint(1, 3))
            modes.add("idle")
            continue
        mode = _RANDOM_ARBITRATION_MODES[rng.randrange(len(_RANDOM_ARBITRATION_MODES))]
        frame, snapshot, expected = await _random_arbitration_edge(
            env, model, rng, mode
        )
        modes.add(mode)
        selected_sources.add(frame["selected_source"])
        if expected is not None:
            assert frame["selected_source"] == expected
        if snapshot.valid:
            presentations += 1
            if expected == "exu":
                logical = snapshot.as_logical()
                assert logical["isFromLoad"] == 0
            elif expected == "replay":
                logical = snapshot.as_logical()
                assert logical["isFromLoad"] == 1

    assert selected_sources == {"exu", "replay"}, selected_sources
    assert {
        "exu_only",
        "replay_only",
        "tie_former",
        "full_tie",
        "dual_random",
    } <= modes, modes
    assert presentations > 0
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario(
    "SC-SUPPRESS-SAME-LEVEL1",
    "SC-SUPPRESS-RING",
    "SC-SUPPRESS-FORMER",
    "SC-SUPPRESS-PER-SOURCE",
    "SC-WINDOW-LOAD",
    "SC-WINDOW-DECAY",
    "SC-ROBFLUSH-NOACCEPT",
    "SC-ROBFLUSH-OUTPUT",
    "SC-ROBFLUSH-RECORD-KEEP",
    "SC-PIPE-OUTPUT-DROP",
    "SC-RESET-VALID",
    "SC-RESET-WINDOW",
    "SC-RESET-FIRST",
)
async def test_random_suppression_window_robflush_reset(redirect_generator__env):
    """Constrained random over flush windows, suppression, robFlush and reset.

    Random space that directed samples do not reach: arbitrary record indexes
    against arbitrary source indexes, all three suppression clauses and their
    per-source combination, decay interleaved with new accepts/robFlush, and
    reset at arbitrary points of a non-empty history.  Every edge is still
    compared against the independent model over the whole stage2 mapping, and
    the prologue asserts the observed class frame so a vacuous random run
    cannot be mistaken for verification.
    """
    env = redirect_generator__env
    seed = int(getattr(env, "dut").declared_native_seed)
    python_seed = (seed << 8) ^ 0x5EED
    rng = random.Random(python_seed)
    print(
        "[random] node=suppression_window_robflush_reset "
        f"declared_native_seed={seed} python_rng_seed={python_seed}"
    )
    model = _RedirectModel()
    await _model_reset(env, model)
    seen = set()

    # (1) robFlush load + same-index/same-isFormer suppression (level=1).
    record = _random_flush(rng)
    await _random_request(env, model, rob_flush=record)
    source = _relation_source(rng, _record_of(record), "same_same_former", "exu")
    emission = await _model_emit(env, model, exu=source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["same_index"] and frame["same_former"] and frame["level"] == 1
    assert frame["suppressed"] is True
    assert snapshot.valid == 0
    seen.add("level1_same")

    # (2) ring suppression plus the older/equal paired control.
    source = _relation_source(rng, model.fa, "newer_suppress", "replay")
    emission = await _model_emit(env, model, replay=source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["ring_not_older"] is True and frame["same_index"] is False
    assert snapshot.valid == 0
    seen.add("ring")
    # Re-arm the window: the random history above can decay the counter to zero,
    # which legitimately clears `fa_valid` before this probe.  Reload a level=1
    # record so the older source is compared against a live window and the
    # paired older/equal control is meaningful.
    await _random_request(env, model, rob_flush=record)
    source = _relation_source(rng, model.fa, "older_pass", "exu")
    emission = await _model_emit(env, model, exu=source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["older_passed"] is True
    assert snapshot.valid == 1
    seen.add("older_pass")

    # (3) former tie-break: record former=1 suppresses a former=0 source; the
    # mirrored record-0/source-1 pair passes (paired control).
    record = _flush_payload(
        level=1, flag=rng.getrandbits(1), value=rng.getrandbits(8), isFormer=1
    )
    await _random_request(env, model, rob_flush=record)
    source = _relation_source(rng, model.fa, "same_diff_former", "exu")
    emission = await _model_emit(env, model, exu=source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["former_rule"] is True
    assert snapshot.valid == 0
    seen.add("former_suppress")
    record = _flush_payload(
        level=1, flag=rng.getrandbits(1), value=rng.getrandbits(8), isFormer=0
    )
    await _random_request(env, model, rob_flush=record)
    source = _relation_source(rng, model.fa, "same_diff_former", "replay")
    emission = await _model_emit(env, model, replay=source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["same_index"] is True and frame["same_former"] is False
    assert snapshot.valid == 1
    seen.add("former_pass")

    # (4) per-source combination: exactly one of two valid sources suppressed.
    await _random_request(
        env,
        model,
        rob_flush=_flush_payload(level=1, flag=0, value=0x40, isFormer=0),
    )
    exu = _relation_source(rng, model.fa, "same_same_former", "exu")
    replay = _relation_source(rng, model.fa, "older_pass", "replay")
    emission = await _model_emit(env, model, exu=exu, replay=replay)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["per_source_result"] == "exu_suppressed"
    assert snapshot.valid == 1
    seen.add("per_source_exu_suppressed")
    await _random_request(
        env,
        model,
        rob_flush=_flush_payload(level=1, flag=0, value=0x40, isFormer=0),
    )
    exu = _relation_source(rng, model.fa, "older_pass", "exu")
    replay = _relation_source(rng, model.fa, "same_same_former", "replay")
    emission = await _model_emit(env, model, exu=exu, replay=replay)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["per_source_result"] == "replay_suppressed"
    assert snapshot.valid == 1
    seen.add("per_source_replay_suppressed")

    # (5) same-edge robFlush R and source S: no source acceptance, record=R.
    record_r = _flush_payload(level=1, flag=0, value=0x60, isFormer=0)
    source_s = _random_exu(rng)
    source_s["robIdx_flag"] = 0
    source_s["robIdx_value"] = 0x50
    source_s["robIdx_isFormer"] = 1
    emission = await _model_emit(env, model, rob_flush=record_r, exu=source_s)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["accepted"] is False
    assert frame["record_source"] == "rob_flush"
    assert frame["record_priority"] == "rob_over_source"
    assert snapshot.valid == 0
    seen.add("robflush_no_accept")
    # The stored record is R: S's own index (0x50) is older than R (0x60) and
    # passes.  If the record had wrongly been S, level=1/same-index would
    # suppress this identical-index source.
    probe = _random_replay(rng)
    probe["robIdx_flag"] = 0
    probe["robIdx_value"] = 0x50
    probe["robIdx_isFormer"] = 1
    emission = await _model_emit(env, model, replay=probe)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    seen.add("record_keep")

    # (6) response-cycle robFlush drops an in-flight presentation, keeps the
    # payload unmasked for diagnosis and never re-sends it.  Reset first so the
    # probe source is accepted; a lingering window could otherwise suppress it
    # and leave no in-flight presentation to drop.
    await _model_reset(env, model)
    source = _random_exu(rng)
    emission = await _model_emit(env, model, exu=source)
    drop_record = _random_flush(rng)
    _, dropped = await _model_accept(
        env, model, emission, response_inputs={"rob_flush": drop_record}
    )
    drop_frame = dict(model.coverage_observation)
    assert drop_frame["inflight_class"] == "pending_s1"
    assert drop_frame["payload_keep"] == "kept"
    assert dropped.valid == 0
    assert dropped.as_logical()["pc"] == source["pc"]
    tail = await _model_observe(env, model, 1)
    assert tail[0].valid == 0
    assert tail[0].stage2.as_logical()["pc"] == source["pc"]
    seen.add("output_drop")

    # (7) window decay 7->3->1->0: suppressed at counter=0, then the window
    # closes and a same-index source is accepted.
    await _model_reset(env, model)
    seed_source = _random_exu(rng)
    # The accepted source arms the window with its own level; suppression only
    # applies to a level=1 record, so pin the legal level to exercise the tail.
    seed_source["level"] = 1
    emission = await _model_emit(env, model, exu=seed_source)
    _, snapshot = await _model_accept(env, model, emission)
    assert snapshot.valid == 1
    # Two idle edges decay 7->3->1->0.  The second decay edge itself lands on
    # counter=0 while the window is still valid (the suppression tail).
    for _ in range(2):
        await _model_observe(env, model, 1)
    assert dict(model.coverage_observation)["window_tail"] == "counter0_valid1"
    source = _relation_source(rng, model.fa, "same_same_former", "exu")
    emission = await _model_emit(env, model, exu=source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["suppressed"] is True
    assert frame["flushafter_valid"] is False
    assert snapshot.valid == 0
    seen.add("window_decay_tail")
    source = _relation_source(rng, model.fa, "same_same_former", "exu")
    emission = await _model_emit(env, model, exu=source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    # The old window had closed, so the same-index source is accepted now and
    # re-arms a fresh window from this acceptance.
    assert frame["accepted"] is True
    assert frame["flushafter_valid"] is True
    assert snapshot.valid == 1
    seen.add("window_decay_close")

    # (8) reset with a live payload and window: valid stays 0, the old window
    # is cleared and the first post-reset accept presents the new payload.
    old_source = _random_exu(rng)
    await _random_request(env, model, exu=old_source)
    old_record = _random_flush(rng)
    await _random_request(env, model, rob_flush=old_record)
    old_index = _record_of(old_record)
    await _model_reset(env, model, cycles=3)
    seen.add("reset_valid")
    new_source = _random_exu(rng)
    new_source["pc"] = (int(old_source["pc"]) + 1) & ((1 << 51) - 1)
    new_source["robIdx_flag"] = old_index["flag"]
    new_source["robIdx_value"] = old_index["value"]
    new_source["robIdx_isFormer"] = old_index["isFormer"]
    emission = await _model_emit(env, model, exu=new_source)
    frame = dict(model.coverage_observation)
    _, snapshot = await _model_accept(env, model, emission)
    assert frame["post_reset_accept"] is True
    assert snapshot.valid == 1
    assert snapshot.as_logical()["pc"] == new_source["pc"]
    assert snapshot.as_logical()["pc"] != old_source["pc"]
    seen.add("reset_window_clear")
    seen.add("reset_first_accept")

    for _ in range(40):
        pick = rng.random()
        if pick < 0.12:
            await _model_reset(env, model, cycles=2)
            seen.add("random_reset")
        elif pick < 0.34:
            await _model_observe(env, model, rng.randint(1, 4))
        elif pick < 0.56:
            flush = _random_flush(rng)
            source = _random_exu(rng) if rng.random() < 0.5 else None
            await _random_request(env, model, rob_flush=flush, exu=source)
        elif pick < 0.80 and model.fa_valid:
            relation = rng.choice(
                (
                    "same_same_former",
                    "same_diff_former",
                    "older_pass",
                    "newer_suppress",
                    "random",
                )
            )
            channel = "exu" if rng.getrandbits(1) else "replay"
            source = _relation_source(rng, model.fa, relation, channel)
            response_flush = _random_flush(rng) if rng.random() < 0.18 else None
            await _random_request(
                env,
                model,
                **{channel: source},
                response_flush=response_flush,
            )
        else:
            exu = _random_exu(rng)
            replay = _random_replay(rng)
            await _random_request(env, model, exu=exu, replay=replay)

    assert {
        "level1_same",
        "ring",
        "older_pass",
        "former_suppress",
        "former_pass",
        "per_source_exu_suppressed",
        "per_source_replay_suppressed",
        "robflush_no_accept",
        "record_keep",
        "output_drop",
        "window_decay_tail",
        "window_decay_close",
        "reset_valid",
        "reset_window_clear",
        "reset_first_accept",
    } <= seen, seen
    await _finish(env)
