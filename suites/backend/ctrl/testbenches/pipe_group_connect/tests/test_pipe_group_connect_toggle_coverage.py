"""Native toggle-coverage refinement for PipeGroupConnect.

The published full run leaves most payload bits un-toggled because the
deterministic payload builder keeps wide fields' high bits constant.  This
module adds legal transaction stimulus that drives every payload bit of all
eight lanes through both directions, on the real native DUT, while the
independent expected value still comes only from the offered ingress snapshot
(`env.model`) and the same-edge checker.

Stimulus is a legal ingress payload: the design spec states the DUT does not
decode, validate or transform `bits`; it only latches and forwards them.  The
checker compares every field of every valid lane, so an all-zeros/all-ones
payload is a normal transaction payload, not an out-of-domain probe.  No pin is
written directly and no DUT output is used to build the expected value.
"""
from __future__ import annotations

import pytest


LANES = 8
ALL_READY = 0xFF


def _payload(env, lane: int, kind: str) -> dict:
    """Return a full-width ingress payload with every field at 0 or all ones."""
    widths = env.lane_widths[lane]
    fields = env.egress_fields[lane]
    if kind == "zero":
        return {name: 0 for name in fields}
    if kind == "one":
        return {
            name: (1 << int(widths[name])) - 1
            for name in fields
        }
    raise ValueError("unknown payload kind: %r" % (kind,))


def _assert_egress(env, edge, payloads) -> None:
    """Every accepted lane shows its own offered payload, field by field."""
    for lane, payload in payloads.items():
        assert edge.out_valid[lane] == 1, "lane %d must be valid" % lane
        seen = {
            name: int(edge.out_bits[lane][name])
            for name in env.egress_fields[lane]
        }
        wanted = {name: int(value) for name, value in payload.items()}
        assert seen == wanted, "lane %d payload mismatch" % lane
    expected = env.model.snapshot()
    for lane, payload in payloads.items():
        assert expected.valid[lane] == 1, "model lane %d must be valid" % lane
        assert expected.bits[lane] == {
            name: int(value) for name, value in payload.items()
        }, "model lane %d payload" % lane


def _accept_all(env, kind: str):
    payloads = {lane: _payload(env, lane, kind) for lane in range(LANES)}
    for lane, payload in payloads.items():
        env.offer(lane, payload)
    env.set_ready(0x00)
    edge = env.step()
    assert edge.out_all_fire == 0
    assert edge.out_valid_mask == ALL_READY
    _assert_egress(env, edge, payloads)
    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    return payloads


@pytest.mark.api
@pytest.mark.scenario("SC-LATCH-MULTI")
def test_all_payload_bits_toggle_both_directions(pipe_group_connect__env):
    """Drive 0 -> all-ones -> 0 on all eight lanes and settle the ledger.

    This is the legal-stimulus gap identified from the published full run's
    native toggle zeros: every payload bit in the ingress ports, the internal
    dataVec and the egress ports sees both a 0->1 and a 1->0 transition.  The
    independent oracle is still the offered snapshot, compared field by field
    by the environment checker; nothing here reads a DUT output as expected.
    """
    env = pipe_group_connect__env
    env.reset()
    assert env.is_idle

    for kind in ("zero", "one", "zero"):
        _accept_all(env, kind)

    ledger = env.ledger()
    assert ledger["offered"] == 3 * LANES
    assert ledger["accepted"] == 3 * LANES
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0

    # A final all-ones pass proves the last settle did not leave the DUT
    # holding a different identity, and gives the second direction of every
    # bit one more time through the real path.
    _accept_all(env, "one")
    assert env.is_idle
