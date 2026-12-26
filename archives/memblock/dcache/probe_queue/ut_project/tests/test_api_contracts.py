"""API admission and four-phase transaction API self-checks.

These are environment/API selftests (@pytest.mark.selftest +
@pytest.mark.envcheck): they prove the transaction API rejects illegal inputs
at its admission boundary and reports offered/emitted/accepted/completed
phases distinctly.  They are not DUT functional-API credit and do not count
as executed verification scenarios.
"""

import pytest

from checker import CheckerIncomplete
from env.driver import (
    EvictDoneRequest,
    LevelRequest,
    LrscRequest,
    ResetRequest,
    RespRequest,
)
from transactions import (
    EvictRequest,
    ProbeRequest,
    ProtocolError,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_constructors_reject_missing_unknown_and_illegal_fields():
    """Transaction constructors fail fast; legal boundary values are accepted."""

    with pytest.raises(TypeError):
        ProbeRequest(uid="missing", param=0, address=0)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        ProbeRequest(uid="unknown", param=0, address=0, data=0, extra=1)  # type: ignore[call-arg]
    with pytest.raises(ProtocolError):
        ProbeRequest(uid="param", param=3, address=0, data=0)
    with pytest.raises(ProtocolError):
        ProbeRequest(uid="bool-param", param=True, address=0, data=0)
    with pytest.raises(ProtocolError):
        ProbeRequest(uid="addr", param=0, address=1 << 48, data=0)
    with pytest.raises(ProtocolError):
        ProbeRequest(uid="data", param=0, address=0, data=1 << 256)

    with pytest.raises(TypeError):
        EvictRequest(uid="missing", kind="tag", addr=0)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        EvictRequest(  # type: ignore[call-arg]
            uid="unknown",
            kind="tag",
            addr=0,
            vaddr=0,
            way_en=0,
            clean_only=0,
            probe=0,
            probe_id=0,
            extra=1,
        )
    with pytest.raises(ProtocolError):
        EvictRequest(
            uid="kind",
            kind="other",
            addr=0,
            vaddr=0,
            way_en=0,
            clean_only=0,
            probe=0,
            probe_id=0,
        )
    with pytest.raises(ProtocolError):
        EvictRequest(
            uid="range",
            kind="tag",
            addr=1 << 48,
            vaddr=0,
            way_en=0,
            clean_only=0,
            probe=0,
            probe_id=0,
        )
    with pytest.raises(ProtocolError):
        EvictRequest(
            uid="bits",
            kind="data",
            addr=0,
            vaddr=0,
            way_en=0,
            clean_only=0,
            probe=2,
            probe_id=0,
        )

    with pytest.raises(ProtocolError):
        RespRequest(id=8, replay=0)
    with pytest.raises(ProtocolError):
        RespRequest(id=0, replay=2)
    with pytest.raises(ProtocolError):
        RespRequest(id=0, replay=0, cycles=0)
    with pytest.raises(ProtocolError):
        ResetRequest(level=2, cycles=1)
    with pytest.raises(ProtocolError):
        ResetRequest(level=1, cycles=-1)
    with pytest.raises(ProtocolError):
        LevelRequest(value=2, cycles=1)
    with pytest.raises(ProtocolError):
        LrscRequest(valid=1, block=1 << 48, cycles=1)
    with pytest.raises(ProtocolError):
        EvictDoneRequest(bits=2, cycles=1)

    # Legal boundary controls construct with full-width maximum encodings.
    ProbeRequest(
        uid="legal-max",
        param=2,
        address=(1 << 48) - 1,
        data=(1 << 256) - 1,
    )
    EvictRequest(
        uid="legal-max",
        kind="data",
        addr=(1 << 48) - 1,
        vaddr=(1 << 50) - 1,
        way_en=0xF,
        clean_only=1,
        probe=1,
        probe_id=7,
    )
    RespRequest(id=7, replay=1, cycles=1)
    ResetRequest(level=1, cycles=0)
    LrscRequest(valid=1, block=(1 << 48) - 1, cycles=1)
    EvictDoneRequest(bits=1, cycles=1)
    LevelRequest(value=1, cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_probe_handle_phases(env):
    """A probe handle separates emit, accept, complete and settled phases."""

    await env.pipe_ready(1)
    handle = await env.submit_probe(
        param=1, address=0x40, data=0b110, uid="api-probe-phase"
    )
    assert handle.offered
    assert handle.emitted
    assert handle.phase == "offered"
    assert not handle.accepted

    record = await handle.wait_accepted()
    assert record.accepted
    assert record.uid == "api-probe-phase"
    assert record.slot == 0
    assert record.snapshot is not None
    assert record.snapshot.mem_probe_valid == 1
    assert record.snapshot.mem_probe_ready == 1
    assert handle.phase == "accepted"
    assert handle.accepted and not handle.settled
    assert handle.status().outstanding
    assert env.find_handle("api-probe-phase") is handle
    assert env.transaction_status("api-probe-phase") == handle.status()

    await env.wait_cycles(4)
    await env.respond(record.slot, 0)
    status = await handle.wait_completed(timeout_cycles=10)
    assert status.phase == "completed"
    assert status.completed and not status.outstanding
    assert handle.completed and handle.settled

    final = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert final.settled
    assert final.completed == 1
    assert final.accepted == 1
    assert final.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_probe_emits_before_accept_when_entries_full(env):
    """valid can be emitted while ready=0; acceptance waits for a free slot."""

    await env.pipe_ready(1)
    handles = []
    for index in range(8):
        address = (index + 1) * 0x40
        handle = await env.submit_probe(
            param=0, address=address, data=0, uid=f"fill-{index}"
        )
        record = await handle.wait_accepted()
        assert record.accepted
        assert record.slot == index
        assert record.snapshot is not None
        assert record.snapshot.mem_probe_ready == 1
        handles.append(handle)

    # Let all eight accepted probes reach the waiting-response state so the
    # entries stay occupied and io_mem_probe_ready becomes combinational 0.
    await env.wait_cycles(12)
    overflow = await env.submit_probe(
        param=1, address=9 * 0x40, data=0b001, uid="overflow-probe"
    )
    assert overflow.emitted
    assert overflow.phase == "offered"
    assert not overflow.accepted
    await env.wait_cycles(2)
    assert not overflow.accepted
    assert overflow.phase == "offered"
    ledger = env.ledger_status()
    assert "overflow-probe" in ledger.pending_uids
    snapshot = env.latest_snapshot()
    assert snapshot is not None
    assert snapshot.mem_probe_valid == 1
    assert snapshot.mem_probe_ready == 0

    # Free slot 0; the pending offer must be accepted into the lowest free slot.
    await env.respond(0, 0)
    record = await overflow.wait_accepted()
    assert record.accepted
    assert record.slot == 0
    assert record.snapshot is not None
    assert record.snapshot.mem_probe_ready == 1

    await env.wait_cycles(4)
    for slot in range(1, 8):
        await env.respond(slot, 0)
    await env.respond(0, 0)

    status = await overflow.wait_completed(timeout_cycles=10)
    assert status.completed and status.phase == "completed"
    for handle in handles[1:]:
        assert (await handle.wait_completed(timeout_cycles=10)).completed
    final = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert final.settled
    assert final.completed == 9
    assert final.outstanding == 0
    assert final.pending_offer == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_evict_handle_phases_and_completion(env):
    """Tag and data evict handles report acceptance and done completion."""

    await env.pipe_ready(1)
    tag = await env.submit_evict(
        "tag",
        addr=0x83,
        vaddr=0x183,
        way_en=0xF,
        clean_only=1,
        probe=0,
        probe_id=3,
        uid="api-tag-evict",
    )
    assert tag.emitted
    tag_record = await tag.wait_accepted()
    assert tag_record.accepted and tag_record.slot is None
    assert tag_record.snapshot is not None
    assert tag_record.snapshot.tag_valid == 1
    assert tag_record.snapshot.tag_ready == 1
    await env.wait_cycles(4)
    await env.evict_done(1)
    tag_status = await tag.wait_completed(timeout_cycles=10)
    assert tag_status.completed and tag_status.phase == "completed"

    data = await env.submit_evict(
        "data",
        addr=0x103,
        vaddr=0x203,
        way_en=0x3,
        clean_only=0,
        probe=1,
        probe_id=2,
        uid="api-data-evict",
    )
    data_record = await data.wait_accepted()
    assert data_record.accepted and data_record.slot is None
    assert data_record.snapshot is not None
    assert data_record.snapshot.data_valid == 1
    assert data_record.snapshot.data_ready == 1
    await env.wait_cycles(4)
    await env.evict_done(0)
    data_status = await data.wait_completed(timeout_cycles=10)
    assert data_status.completed and data_status.phase == "completed"

    final = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert final.settled
    assert final.completed == 2
    assert final.outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_admission_rejects_illegal_duplicate_and_same_block(env):
    """Illegal offers fail before driving; legal reuse after completion works."""

    with pytest.raises(ProtocolError):
        await env.submit_probe(param=3, address=0x40, data=0)
    with pytest.raises(ProtocolError):
        await env.submit_probe(param=0, address=1 << 48, data=0)
    with pytest.raises(ProtocolError):
        await env.submit_probe(param=0, address=0x40, data=1 << 256)
    with pytest.raises(ProtocolError):
        await env.submit_evict(
            "bogus",
            addr=0,
            vaddr=0,
            way_en=0,
            clean_only=0,
            probe=0,
            probe_id=0,
        )
    with pytest.raises(ProtocolError):
        await env.submit_evict(
            "tag",
            addr=1 << 48,
            vaddr=0,
            way_en=0,
            clean_only=0,
            probe=0,
            probe_id=0,
        )
    with pytest.raises(ProtocolError):
        await env.submit_evict(
            "tag",
            addr=0,
            vaddr=0,
            way_en=0,
            clean_only=2,
            probe=0,
            probe_id=0,
        )

    await env.pipe_ready(1)
    first = await env.submit_probe(
        param=0, address=0x40, data=0, uid="dup-uid-probe"
    )
    with pytest.raises(ProtocolError):
        await env.submit_probe(
            param=0, address=0x80, data=0, uid="dup-uid-probe"
        )
    with pytest.raises(ProtocolError):
        await env.submit_probe(
            param=0, address=0x41, data=0, uid="same-block-probe"
        )

    record = await first.wait_accepted()
    assert record.slot == 0
    await env.wait_cycles(4)
    await env.respond(record.slot, 0)
    await first.wait_completed(timeout_cycles=10)

    # Legal control: the same block is allowed again once the obligation ended.
    reused = await env.submit_probe(
        param=0, address=0x40, data=0, uid="reused-block-probe"
    )
    reused_record = await reused.wait_accepted()
    assert reused_record.slot == 0
    await env.wait_cycles(4)
    await env.respond(reused_record.slot, 0)
    await reused.wait_completed(timeout_cycles=10)

    final = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert final.settled
    assert final.completed == 2


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_control_admission_rejects_illegal_encodings(env):
    """Control inputs validate bit widths, encodings and cycle counts."""

    with pytest.raises(ProtocolError):
        await env.respond(-1, 0)
    with pytest.raises(ProtocolError):
        await env.respond(0, 2)
    with pytest.raises(ProtocolError):
        await env.respond(0, 0, cycles=0)
    with pytest.raises(ProtocolError):
        await env.evict_done(2)
    with pytest.raises(ProtocolError):
        await env.evict_done(1, cycles=0)
    with pytest.raises(ProtocolError):
        await env.set_lrsc(valid=2, block=0)
    with pytest.raises(ProtocolError):
        await env.set_lrsc(valid=1, block=1 << 48)
    with pytest.raises(ProtocolError):
        await env.update_resv_set(2)
    with pytest.raises(ProtocolError):
        await env.pipe_ready(2)
    with pytest.raises(ProtocolError):
        await env.wait_cycles(0)
    with pytest.raises(ProtocolError):
        await env.reset(cycles=0)
    with pytest.raises(ProtocolError):
        await env.reset(release_settle=-1)

    final = await env.finish(timeout_cycles=1, observe_cycles=1)
    assert final.settled
    assert final.offered == 0


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_api_wait_completed_bounded_timeout(env):
    """Bounded handle completion reports the unresolved phase honestly."""

    await env.pipe_ready(1)
    handle = await env.submit_probe(
        param=0, address=0x40, data=0, uid="api-timeout-probe"
    )
    record = await handle.wait_accepted()
    await env.wait_cycles(4)
    with pytest.raises(CheckerIncomplete, match="accepted=True"):
        await handle.wait_completed(timeout_cycles=2)
    assert handle.phase == "accepted"
    assert not handle.settled

    await env.respond(record.slot, 0)
    status = await handle.wait_completed(timeout_cycles=10)
    assert status.completed and status.phase == "completed"

    final = await env.finish(timeout_cycles=10, observe_cycles=1)
    assert final.settled
    assert final.completed == 1
