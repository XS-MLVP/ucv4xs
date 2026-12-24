"""Real-DUT transaction-API functional tests for IssueQueueVialu.

These exercise the stable environment entry points only: tests never touch a
physical pin, never call ``dut.Step`` and never advance an ``Execution``
themselves.  Every expectation is a fixed answer or a property taken from the
accepted specification / the independent input history, never from the observed
DUT output:

* reset fixed answer from ``P-FLUSH-RESET`` (``R-RESET`` / ``S-RESET``):
  ``validNum=0``, ``canAccept=1`` and no issue request;
* acceptance and occupancy from ``P-ENQ-ADMIT`` (``R-ENQ-ACCEPT``): a legal
  offer raises ``validNum`` on the next stable edge;
* the first issue response from ``P-ISSUE-ARBITRATION`` (``R-ISSUE-READY`` /
  ``C-ENQ-ACCEPT``): after acceptance the first ``out_deq_0_valid`` rising edge
  is a later contract phase and must carry the accepted identity and payload
  unchanged, including ``imm[4:0]`` per ``R-ENQ-IMM-TRUNC``.

``finish`` is always reached through a bounded settle (success response or
flush of the recorded history) and refuses to close while an accepted identity
is still outstanding, so a green run also records that no ghost issue was
produced and that the accepted obligations were fully settled.
"""

import pytest

from suites.backend.vec_region.testbenches.iq_vialu.checker import CheckerError, ContractError


# Accepted enqueue payload fields that the specification documents as passing
# through unchanged to the issue request (C-ENQ-ACCEPT observation list and
# OB-ISSUE-PAYLOAD).  ``imm`` is compared separately because only its low five
# bits are exported (R-ENQ-IMM-TRUNC / C-ENQ-IMM-TRUNC).
_DEQ_FIELD_MAP = {
    "fuType": "deq_bits_fuType",
    "opcode": "deq_bits_opcode",
    "robIdx_flag": "deq_bits_robIdx_flag",
    "robIdx_value": "deq_bits_robIdx_value",
    "robIdx_isFormer": "deq_bits_robIdx_isFormer",
    "uopIdx": "deq_bits_uopIdx",
    "chanelIdx": "deq_bits_chanelIdx",
    "psrc_0": "deq_bits_psrc_0",
    "psrc_1": "deq_bits_psrc_1",
    "psrc_2": "deq_bits_psrc_2",
    "pdest": "deq_bits_pdest",
    "latency": "deq_bits_latency",
    "vm": "deq_bits_vm",
    "src12Rev": "deq_bits_src12Rev",
    "vpWen": "deq_bits_vpWen",
    "v0Wen": "deq_bits_v0Wen",
    "pdestV0": "deq_bits_pdestV0",
    "vxsatWen": "deq_bits_vxsatWen",
}


def _payload(robIdx_value, uopIdx=0, imm=None, **overrides):
    payload = {
        "robIdx_flag": 0,
        "robIdx_value": robIdx_value,
        "robIdx_isFormer": 0,
        "uopIdx": uopIdx,
        "fuType": 0x1,
        "opcode": 0x2,
        "chanelIdx": 0,
        "pdest": 0x11,
        "pdestV0": 0,
        "psrc_0": 0x21,
        "psrc_1": 0x22,
        "psrc_2": 0x23,
        "latency": 0,
        "imm": robIdx_value if imm is None else imm,
        "vm": 0,
        "src12Rev": 0,
        "vpWen": 0,
        "v0Wen": 0,
        "vxsatWen": 0,
        # A fully ready entry may issue as soon as it wins arbitration.
        "srcState_0": 1,
        "srcState_1": 1,
        "srcState_2": 1,
        "srcStateV0": 1,
        "srcStateVl": 1,
    }
    payload.update(overrides)
    return payload


def _identity_from_issue(snapshot):
    return (
        snapshot.get("deq_bits_robIdx_flag"),
        snapshot.get("deq_bits_robIdx_value"),
        snapshot.get("deq_bits_robIdx_isFormer"),
        snapshot.get("deq_bits_uopIdx"),
    )


def _expect_issue_payload(payload, snapshot):
    for name, field in _DEQ_FIELD_MAP.items():
        assert snapshot.get(field) == payload[name], (
            f"issue field {name}: expected {payload[name]!r} "
            f"observed {snapshot.get(field)!r} at tick {snapshot.tick}"
        )
    expected_imm = payload["imm"] & 0x1F
    assert snapshot.get("deq_bits_imm") == expected_imm, (
        f"issue field imm[4:0]: expected {expected_imm!r} "
        f"observed {snapshot.get('deq_bits_imm')!r} at tick {snapshot.tick}"
    )


async def _collect_issues(env, start, count, max_cycles=40):
    """Return the first ``count`` issue responses after snapshot index ``start``.

    The environment is the single lossless consumer of the rising-edge sampler,
    so every sampled edge is available in ``env.snapshots``.  Already-sampled
    edges are scanned first; additional bounded idle edges are read only while
    the budget lasts.  Each response is taken at the first ``deq_valid`` edge,
    never by polling until the payload happens to match the expectation.
    """
    issues = []
    scanned = start
    cycles = 0
    while len(issues) < count and cycles < max_cycles:
        while scanned < len(env.snapshots) and len(issues) < count:
            snapshot = env.snapshots[scanned]
            scanned += 1
            if snapshot.deq_valid:
                issues.append(snapshot)
        if len(issues) >= count:
            break
        await env.idle(1)
        cycles += 1
    return issues


@pytest.mark.api
@pytest.mark.scenario("S-RESET")
async def test_api_reset_fixed_answer(iq_vialu__env):
    """R-RESET / S-RESET: confirmed reset answer, no ghost issue while idle."""
    env = iq_vialu__env
    snapshot = env.last_snapshot
    assert snapshot is not None
    assert snapshot.valid_num == 0
    assert snapshot.can_accept == 1
    assert snapshot.deq_valid == 0

    # Releasing reset must not leave a pending request behind.
    for _ in range(3):
        idle = (await env.idle(1))[0]
        assert idle.valid_num == 0
        assert idle.can_accept == 1
        assert idle.deq_valid == 0

    summary = await env.finish(require_empty=True)
    assert summary["offered"] == 0
    assert summary["accepted"] == 0
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-ACCEPT-SINGLE")
@pytest.mark.scenario("S-ENQ-IMM-LOW5")
async def test_api_single_accept_first_issue_fields_and_bounded_finish(iq_vialu__env):
    """A single legal offer is accepted and yields exactly one issue response.

    The first ``out_deq_0_valid`` edge is a later phase than the accept edge and
    its identity/payload equal the independent input history (including
    ``imm[4:0]``).  The entry is not re-issued, the queue returns to idle, and a
    bounded flush settles the remaining obligation before ``finish``.
    """
    env = iq_vialu__env
    payload = _payload(robIdx_value=0x2A, uopIdx=3, imm=0xABCDE1F)
    start = len(env.snapshots)
    result = await env.submit(0, payload)

    assert result.offered is True
    assert result.accepted is True
    assert result.identity == (0, 0x2A, 0, 3)

    # Acceptance raises the independently modelled occupancy on the next edge.
    accepted_edge = (await env.idle(1))[0]
    assert accepted_edge.valid_num == 1

    issues = await _collect_issues(env, start, 1)
    assert len(issues) == 1, "the accepted entry was never issued within the bound"
    first_issue = issues[0]
    assert first_issue.tick > result.snapshot.tick, (
        "the first issue response must be a later contract phase than acceptance"
    )
    assert _identity_from_issue(first_issue) == (0, 0x2A, 0, 3)
    _expect_issue_payload(payload, first_issue)

    # The issued entry is still an outstanding obligation: a bare finish must
    # refuse to close rather than silently drop it.
    with pytest.raises(CheckerError, match="unretired"):
        await env.finish(require_empty=True)

    # Forbidden side effect: the issued entry must not be issued a second time.
    for _ in range(3):
        idle = (await env.idle(1))[0]
        assert idle.deq_valid == 0

    await env.flush(level=0, robIdx_flag=0, robIdx_value=0, isFormer=0)
    settled = (await env.idle(1))[0]
    assert settled.valid_num == 0
    assert settled.can_accept == 1
    assert settled.deq_valid == 0

    summary = await env.finish(require_empty=True)
    assert summary["offered"] == 1
    assert summary["accepted"] == 1
    assert summary["cancelled"] == 1
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-ACCEPT-DUAL")
async def test_api_dual_accept_both_issue_once(iq_vialu__env):
    """Two legal same-edge offers are both accepted and each issues exactly once."""
    env = iq_vialu__env
    payload_0 = _payload(robIdx_value=0x31, uopIdx=1, pdest=0x41, imm=0x00000011)
    payload_1 = _payload(robIdx_value=0x32, uopIdx=2, pdest=0x42, imm=0x00000022)
    expected = {
        (0, 0x31, 0, 1): payload_0,
        (0, 0x32, 0, 2): payload_1,
    }
    start = len(env.snapshots)
    result_0, result_1 = await env.submit_pair(payload_0, payload_1)

    assert result_0.accepted is True
    assert result_1.accepted is True
    assert {result_0.identity, result_1.identity} == set(expected)

    accepted_edge = (await env.idle(1))[0]
    assert accepted_edge.valid_num == 2

    issues = await _collect_issues(env, start, 2)
    assert len(issues) == 2, "both accepted entries were not issued within the bound"
    seen = set()
    for snapshot in issues:
        identity = _identity_from_issue(snapshot)
        assert identity in expected, f"unexpected issued identity {identity}"
        assert identity not in seen, f"identity {identity} issued twice"
        seen.add(identity)
        _expect_issue_payload(expected[identity], snapshot)
    assert seen == set(expected)

    for _ in range(3):
        idle = (await env.idle(1))[0]
        assert idle.deq_valid == 0

    await env.flush(level=0, robIdx_flag=0, robIdx_value=0, isFormer=0)
    settled = (await env.idle(1))[0]
    assert settled.valid_num == 0
    assert settled.deq_valid == 0

    summary = await env.finish(require_empty=True)
    assert summary["offered"] == 2
    assert summary["accepted"] == 2
    assert summary["cancelled"] == 2
    assert summary["outstanding"] == 0


@pytest.mark.api
async def test_api_rejects_unknown_missing_and_out_of_range_fields(iq_vialu__env):
    """The API validates its legal domain before any pin is driven."""
    env = iq_vialu__env
    with pytest.raises(ContractError, match="unknown enqueue field"):
        await env.submit(0, {"robIdx_value": 1, "uopIdx": 0, "not_a_field": 1})

    with pytest.raises(ContractError, match="missing required enqueue field"):
        await env.submit(0, {"uopIdx": 0})

    with pytest.raises(ContractError, match="outside the 8-bit domain"):
        await env.submit(0, {"robIdx_value": 256, "uopIdx": 0})

    summary = await env.finish(require_empty=True)
    assert summary["offered"] == 0
