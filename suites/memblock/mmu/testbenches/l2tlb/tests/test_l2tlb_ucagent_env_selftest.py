"""Environment and checker self-checks with known good/bad samples.

These cases validate the sampling, independent comparison and completion
infrastructure. They are not DUT functional coverage credit.
"""

from types import SimpleNamespace

import pytest
from toffee import ScoreboardMismatch

from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import L2TLBModel, L2TLBScoreboard


class _Word:
    def __init__(self, value, width=1):
        self._value = value
        self.width = width

    def as_int(self, *, strict=True):
        return self._value


def _channel(**fields):
    return {name: _Word(value) for name, value in fields.items()}


def _snapshot(**overrides):
    base = {
        "sys": _channel(reset=0),
        "q0": _channel(valid=0, ready=0, vpn=0, s2xlate=0),
        "q1": _channel(valid=0, ready=0, vpn=0, s2xlate=0),
        "r0": _channel(valid=0, ready=0),
        "r1": _channel(valid=0),
        "a": _channel(valid=0, ready=0, source=0, address=0),
        "d": _channel(valid=0, opcode=0, size=0, source=0, data=0),
        "wfi": _channel(req=0, safe=0),
        "ctl": _channel(
            sfence_valid=0,
            satp_changed=0,
            vsatp_changed=0,
            hgatp_changed=0,
            priv_virtChanged=0,
        ),
    }
    for name, fields in overrides.items():
        base[name] = _channel(**{**{k: v._value for k, v in base[name].items()}, **fields})
    return SimpleNamespace(**base)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_model_accepts_good_and_rejects_single_field_errors():
    """Good samples pass; one-field counterexamples fail at the intended checkpoint."""
    good = _snapshot()
    model = L2TLBModel()
    assert model.observe(good) == []

    # Misaligned A address -> CK-READ
    bad = _snapshot(a={"valid": 1, "ready": 1, "source": 0, "address": 0x41})
    violations = L2TLBModel().observe(bad)
    assert [v.checkpoint for v in violations] == ["CK-READ"]

    # Both request channels accepted in one cycle -> CK-HOLD
    bad = _snapshot(
        q0={"valid": 1, "ready": 1, "vpn": 1, "s2xlate": 0},
        q1={"valid": 1, "ready": 1, "vpn": 2, "s2xlate": 0},
    )
    violations = L2TLBModel().observe(bad)
    assert "CK-HOLD" in {v.checkpoint for v in violations}

    # Request dropped while waiting -> CK-HOLD (second sample)
    model = L2TLBModel()
    assert model.observe(
        _snapshot(q1={"valid": 1, "ready": 0, "vpn": 0x55, "s2xlate": 1})
    ) == []
    violations = model.observe(_snapshot(q1={"valid": 0, "ready": 0}))
    assert [v.checkpoint for v in violations] == ["CK-HOLD"]

    # Unregistered D source -> CK-TRACK
    bad = _snapshot(d={"valid": 1, "opcode": 0, "size": 0, "source": 3, "data": 0xAA})
    violations = L2TLBModel().observe(bad)
    assert [v.checkpoint for v in violations] == ["CK-TRACK"]

    # Response without an outstanding accepted request -> CK-RETIRE
    bad = _snapshot(r0={"valid": 1, "ready": 1})
    violations = L2TLBModel().observe(bad)
    assert "CK-RETIRE" in {v.checkpoint for v in violations}


@pytest.mark.selftest
@pytest.mark.envcheck
def test_model_tracks_good_double_beat_and_rejects_format_change():
    """Double-beat D is assembled low-then-high; changing one beat format fails."""
    model = L2TLBModel()
    # Register source 6 via an A handshake.
    assert model.observe(
        _snapshot(a={"valid": 1, "ready": 1, "source": 6, "address": 0x40})
    ) == []
    # First beat: double-beat format (opcode[0]=1, size=6), low half.
    assert model.observe(
        _snapshot(d={"valid": 1, "opcode": 1, "size": 6, "source": 6, "data": 0x11})
    ) == []
    # Second beat: same format, high half, tail clears waiting.
    assert model.observe(
        _snapshot(d={"valid": 1, "opcode": 1, "size": 6, "source": 6, "data": 0x22})
    ) == []
    assert model.assembled[6] == (0x11 | (0x22 << 128))
    assert model.waiting[6] is False

    # Negative control: change only the second beat format to single-beat.
    model = L2TLBModel()
    model.observe(_snapshot(a={"valid": 1, "ready": 1, "source": 6, "address": 0x40}))
    model.observe(
        _snapshot(d={"valid": 1, "opcode": 1, "size": 6, "source": 6, "data": 0x11})
    )
    violations = model.observe(
        _snapshot(d={"valid": 1, "opcode": 0, "size": 0, "source": 6, "data": 0x22})
    )
    assert [v.checkpoint for v in violations] == ["CK-READ"]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_model_credit_bound_and_wfi_history():
    """Credit 40 blocks ready; wfiSafe stays low with request low."""
    model = L2TLBModel()
    for _ in range(40):
        assert model.observe(
            _snapshot(q0={"valid": 1, "ready": 1, "vpn": 7, "s2xlate": 0})
        ) == []
    assert model.credit == 40
    violations = model.observe(_snapshot(q0={"valid": 0, "ready": 1}))
    assert "CK-COUNT" in {v.checkpoint for v in violations}

    model = L2TLBModel()
    for _ in range(3):
        assert model.observe(_snapshot(wfi={"req": 0, "safe": 0})) == []
    violations = model.observe(_snapshot(wfi={"req": 0, "safe": 1}))
    assert [v.checkpoint for v in violations] == ["CK-WFI"]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_scoreboard_rejects_single_field_mismatch():
    """The comparison wrapper passes a good sample and rejects one changed field."""
    sb = L2TLBScoreboard("env-selftest")
    expected = {"uid": 1, "payload": 0x1234}
    sb.check(expected=expected, actual={"uid": 1, "payload": 0x1234})
    with pytest.raises(ScoreboardMismatch):
        sb.check(expected=expected, actual={"uid": 1, "payload": 0x1235})


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_reset_sampling_and_widths(uca_l2tlb_env):
    """Reset leaves a clean sampled state and preserves the bound widths."""
    env = uca_l2tlb_env
    await env.reset()
    snap = env.last_cycle()

    env.scoreboard.check(
        expected=(0, 0, 0, 0, 0),
        actual=(
            snap.q0["valid"].as_int(),
            snap.q1["valid"].as_int(),
            snap.a["valid"].as_int(),
            snap.r0["valid"].as_int(),
            snap.r1["valid"].as_int(),
        ),
    )
    env.scoreboard.check(
        expected=(38, 48, 256, 41, 38),
        actual=(
            snap.q0["vpn"].width,
            snap.a["address"].width,
            snap.d["data"].width,
            snap.r0["s1_entry_ppn"].width,
            snap.r0["s2_entry_ppn"].width,
        ),
    )
    env.scoreboard.check(expected=0, actual=snap.wfi["safe"].as_int())

    violations = env.observe_model()
    env.scoreboard.check_no_violations(violations)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_request_accept_and_d_sampling(uca_l2tlb_env):
    """A request is accepted through the driver and D beats are captured intact."""
    env = uca_l2tlb_env
    await env.reset()
    env.set_a_ready(0)
    env.set_r0_ready(0)

    event = await env.request("q0", 0x1234, 0)
    assert event is not None
    await env.wait_cycles(2)

    accepted = [
        snap
        for snap in env.cycles
        if snap.q0["valid"].as_int() == 1 and snap.q0["ready"].as_int() == 1
    ]
    env.scoreboard.check(expected=True, actual=bool(accepted))

    beat_data = (0x0123456789ABCDEF << 128) | 0xFEDCBA9876543210
    await env.send_d(opcode=0, size=0, source=0, data=beat_data)
    await env.wait_cycles(1)
    seen = [
        snap for snap in env.cycles if snap.d["valid"].as_int() == 1
    ]
    env.scoreboard.check(expected=True, actual=bool(seen))
    env.scoreboard.check(
        expected=(0, 0, 0, beat_data),
        actual=(
            seen[-1].d["opcode"].as_int(),
            seen[-1].d["size"].as_int(),
            seen[-1].d["source"].as_int(),
            seen[-1].d["data"].as_int(),
        ),
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_completion_obligation():
    """Completion passes only after accepted requests and waiting reads are settled."""
    from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import L2TLBChecker

    checker = L2TLBChecker()
    # Accepted request with no response yet -> incomplete.
    checker.observe(_snapshot(q0={"valid": 1, "ready": 1, "vpn": 3, "s2xlate": 0}))
    with pytest.raises(ScoreboardMismatch):
        checker.check_complete()
    # Complete the request through an R1 valid consumption.
    checker.observe(_snapshot(r1={"valid": 1}))
    checker.check_complete()
    checker.check_clean()

    # Waiting read source must also be released before completion.
    checker = L2TLBChecker()
    checker.observe(_snapshot(a={"valid": 1, "ready": 1, "source": 6, "address": 0x40}))
    with pytest.raises(ScoreboardMismatch):
        checker.check_complete()
    checker.observe(
        _snapshot(d={"valid": 1, "opcode": 0, "size": 0, "source": 6, "data": 0x5})
    )
    checker.check_complete()
    checker.check_clean()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_sampling_and_mapping_selfcheck():
    """Coverage bins count observed samples; mapping check reports missing CKs."""
    from suites.memblock.mmu.testbenches.l2tlb.env.ucagent.coverage import (
        ADMIT,
        CHECKPOINT_GROUPS,
        check_checkpoint_associations,
        instantiate_selftest_group,
        sample_admit,
    )

    aux = instantiate_selftest_group()
    aux.sample({"sampling_entry": "admit"})
    aux.sample({"sampling_entry": "admit"})
    report = aux.report()
    counts = report["points"][0]["counts"]
    assert counts["admit"] == 2
    assert counts["lookup"] == 0

    admit = ADMIT.instantiate("l2tlb.admit.selftest", capture=False)
    sample_admit(
        admit,
        q0_accept=1,
        priority="q0_only",
    )
    admit_report = admit.report()
    points = {point["name"]: point["counts"] for point in admit_report["points"]}
    assert points["q0_accept"]["accepted"] == 1
    assert points["q0_accept"]["wait"] == 0
    assert points["priority"]["q0_only"] == 1
    assert points["q1_accept"].get("accepted", 0) == 0

    required = list(CHECKPOINT_GROUPS)
    assert check_checkpoint_associations(required) == []
    assert check_checkpoint_associations(required + ["CK-MISSING"]) == ["CK-MISSING"]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_transaction_field_validation():
    """Legal ranges pass; unknown, missing and out-of-range fields are rejected."""
    from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import (
        validate_control_fields,
        validate_d_fields,
        validate_request_fields,
    )

    assert validate_request_fields({"channel": "q0", "vpn": (1 << 38) - 1, "s2xlate": 3}) == (
        "q0",
        (1 << 38) - 1,
        3,
    )
    with pytest.raises(ValueError, match="missing"):
        validate_request_fields({"channel": "q0", "vpn": 0})
    with pytest.raises(ValueError, match="unknown"):
        validate_request_fields({"channel": "q0", "vpn": 0, "s2xlate": 0, "extra": 0})
    for bad in (
        {"channel": "q2", "vpn": 0, "s2xlate": 0},
        {"channel": "q0", "vpn": 1 << 38, "s2xlate": 0},
        {"channel": "q0", "vpn": -1, "s2xlate": 0},
        {"channel": "q0", "vpn": 0, "s2xlate": 4},
    ):
        with pytest.raises(ValueError):
            validate_request_fields(bad)

    valid_d = {"opcode": 15, "size": 7, "source": 15, "data": (1 << 256) - 1}
    assert validate_d_fields(valid_d) == valid_d
    with pytest.raises(ValueError, match="missing"):
        validate_d_fields({"opcode": 0, "size": 0, "source": 0})
    with pytest.raises(ValueError, match="unknown"):
        validate_d_fields({**valid_d, "extra": 0})
    for field, bad_value in (
        ("opcode", 16),
        ("size", 8),
        ("source", 16),
        ("data", 1 << 256),
    ):
        with pytest.raises(ValueError):
            validate_d_fields({**valid_d, field: bad_value})

    assert validate_control_fields({"satp_mode": 15}) == {"satp_mode": 15}
    with pytest.raises(ValueError, match="unknown"):
        validate_control_fields({"not_a_control": 0})
    with pytest.raises(ValueError, match="missing"):
        validate_control_fields({"satp_mode": 0}, required=["satp_mode", "satp_asid"])
    with pytest.raises(ValueError, match="out of"):
        validate_control_fields({"satp_mode": 16})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_expected_response_widths_and_field_validation():
    """Expected retains spec precision; sampled width is reported separately."""
    from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import (
        RESPONSE_FIELDS,
        SPEC_RESPONSE_WIDTHS,
        ResponseRecord,
        evaluate_response,
        make_expected_response,
        validate_expected_response,
    )

    widths = dict(SPEC_RESPONSE_WIDTHS)
    values = {field: 0 for field in RESPONSE_FIELDS}
    record = ResponseRecord(channel="r0", tick=4, values=values, widths=widths)
    assert evaluate_response({"s1_entry_ppn": 0}, record) == ([], [])
    assert evaluate_response({"s1_entry_ppn": 0}, record, require_all=False) == ([], [])

    value_bad = dict(values)
    value_bad["s1_entry_ppn"] = 1
    value_record = ResponseRecord(channel="r1", tick=5, values=value_bad, widths=widths)
    assert evaluate_response({"s1_entry_ppn": 0}, value_record) == (
        [("s1_entry_ppn", 0, 1)],
        [],
    )

    width_bad = dict(widths)
    width_bad["s1_entry_ppn"] = 40
    width_record = ResponseRecord(channel="r1", tick=6, values=values, widths=width_bad)
    assert evaluate_response({"s1_entry_ppn": 0}, width_record) == (
        [],
        [("s1_entry_ppn", 41, 40)],
    )

    with pytest.raises(ValueError, match="unknown"):
        validate_expected_response({"not_a_field": 0})
    with pytest.raises(ValueError, match="missing"):
        validate_expected_response({"s2xlate": 0}, require_all=True)
    with pytest.raises(ValueError, match="out of spec"):
        validate_expected_response({"s1_entry_ppn": 1 << 41})
    assert make_expected_response({"s2xlate": 1}, s1_entry_ppn=3) == {
        "s2xlate": 1,
        "s1_entry_ppn": 3,
    }
    with pytest.raises(ValueError, match="duplicate"):
        make_expected_response({"s2xlate": 1}, s2xlate=1)

    with pytest.raises(ValueError, match="missing"):
        ResponseRecord(channel="r0", tick=1, values={"s2xlate": 0}, widths=widths)
    unknown_values = dict(values)
    unknown_values["unknown_field"] = 0
    with pytest.raises(ValueError, match="unknown"):
        ResponseRecord(channel="r0", tick=1, values=unknown_values, widths=widths)
    with pytest.raises(ValueError, match="invalid response channel"):
        ResponseRecord(channel="r2", tick=1, values=values, widths=widths)
