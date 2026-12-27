"""Contract checks for the public RXSNP transaction API."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.rxsnp.model import canonical_source_from_wire
from suites.cache.l2.testbenches.rxsnp.transactions import DriveFrame, IDLE_SLOTS, SlotState, Snoop

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


MINIMAL = Snoop(
    "api-minimal",
    0x123400,
    0x07,
    0x075,
    0x3EA,
    qos=0,
    fwd_nid=0,
    fwd_txn_id=0,
    ns=0,
    do_not_go_to_sd=1,
    ret_to_src=0,
    trace_tag=0,
    mpam_perf_mon_group=0,
    mpam_part_id=0,
    mpam_mpam_ns=0,
)


def test_transaction_api_rejects_missing_unknown_and_invalid_fields():
    with pytest.raises(TypeError, match="missing"):
        Snoop("missing-fields", 0, 0, 0, 0)
    with pytest.raises(TypeError, match="unexpected keyword"):
        replace(MINIMAL, unexpected_field=0)

    with pytest.raises(TypeError, match="missing"):
        SlotState(valid=False)
    with pytest.raises(TypeError, match="unexpected keyword"):
        replace(IDLE_SLOTS[0], unexpected_field=0)
    with pytest.raises(TypeError, match="MSHR valid must be boolean"):
        replace(IDLE_SLOTS[0], valid=1)
    with pytest.raises(ValueError, match="MSHR field meta_state"):
        replace(IDLE_SLOTS[0], meta_state=4)

    with pytest.raises(TypeError, match="missing"):
        DriveFrame()
    with pytest.raises(TypeError, match="unexpected keyword"):
        replace(DriveFrame(None, False), unexpected_field=0)
    with pytest.raises(ValueError, match="inactive payload requires an idle source"):
        DriveFrame(MINIMAL, False, inactive_payload=MINIMAL)


def test_wire_source_mapping_requires_exact_fields():
    wire = {
        "qos": 0,
        "src_id": 0x075,
        "txn_id": 0x3EA,
        "fwd_nid": 0,
        "fwd_txn_id": 0,
        "opcode": 0x07,
        "addr": MINIMAL.wire_address,
        "ns": 0,
        "do_not_go_to_sd": 1,
        "ret_to_src": 0,
        "trace_tag": 0,
        "mpam_perf_mon_group": 0,
        "mpam_part_id": 0,
        "mpam_mpam_ns": 0,
    }
    canonical = canonical_source_from_wire(wire)
    assert canonical["address"] == MINIMAL.wire_address

    missing = dict(wire)
    missing.pop("src_id")
    with pytest.raises(ValueError, match="missing=\\['src_id'\\]"):
        canonical_source_from_wire(missing)
    with pytest.raises(ValueError, match="unexpected=\\['unknown_field'\\]"):
        canonical_source_from_wire({**wire, "unknown_field": 0})


async def test_unknown_task_observation_field_is_rejected(rxsnp_env_with_observation_control):
    def add_unknown_task_field(snapshot):
        if snapshot.target_valid and snapshot.target_ready:
            return replace(snapshot, task={**snapshot.task, "unknown_field": 0})
        return snapshot

    with pytest.raises(AssertionError, match="unexpected=\\['unknown_field'\\]"):
        async with rxsnp_env_with_observation_control(add_unknown_task_field) as rxsnp_env:
            rxsnp_env.offer(MINIMAL)
            await rxsnp_env.step(ready=True)
            await rxsnp_env.step(ready=True)


async def test_minimal_transaction_lifecycle_and_independent_expected(rxsnp_env):
    async with rxsnp_env:
        rxsnp_env.offer(MINIMAL)
        with pytest.raises(ValueError, match="still awaits acceptance"):
            rxsnp_env.offer(MINIMAL)

        accepted = await rxsnp_env.step(ready=False)
        assert accepted.source_valid and accepted.source_ready
        assert accepted.accepted == MINIMAL.uid
        assert accepted.delivered is None
        assert accepted.pending == ()
        assert accepted.target_ready is False

        delivered = await rxsnp_env.step(ready=True)
        assert delivered.source_valid is False
        assert delivered.accepted is None
        assert delivered.delivered == MINIMAL.uid
        assert delivered.pending == (MINIMAL.uid,)
        assert delivered.task is not None

        # Independent literals: 0x123400 >> 3 = 0x24680, tag=4, set=0x234,
        # off=0; empty slots therefore report no release hit at index 15.
        assert (
            delivered.task["src_id"],
            delivered.task["txn_id"],
            delivered.task["chi_opcode"],
            delivered.task["tag"],
            delivered.task["set"],
            delivered.task["off"],
            delivered.task["ret_to_src"],
            delivered.task["trace_tag"],
        ) == (0x075, 0x3EA, 0x07, 4, 0x234, 0, 0, 0)
        assert (delivered.task["hit"], delivered.task["slot"]) == (0, 15)

        terminal = await rxsnp_env.finish(
            timeout_cycles=0,
            observe_cycles=2,
            minimum_accepted=1,
        )
        assert terminal.accepted == (MINIMAL.uid,)
        assert terminal.delivered == (MINIMAL.uid,)
        assert terminal.cancelled == ()

        with pytest.raises(RuntimeError, match="not open"):
            rxsnp_env.offer(MINIMAL)
