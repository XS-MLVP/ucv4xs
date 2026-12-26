"""Shared scenario-level helpers for NewLoadUnit real-DUT tests.

These helpers only drive the existing environment level drivers and ldin
transaction API and read same-edge snapshots.  They do not access DUT
internals; every expected value is derived from the input transaction history
or from the candidate rules recorded in the verification specification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from transactions import LdinRequest


MASK48 = (1 << 48) - 1
MASK64 = (1 << 64) - 1


@dataclass
class BeatResult:
    accept: Any
    s0: Any
    s1: Any
    s2: Any
    after: list = field(default_factory=list)

    @property
    def writeback(self):
        return self.s2


def snap(env):
    snapshot = env.last_snapshot
    assert snapshot is not None, "no rising-edge snapshot was captured"
    return snapshot


def value(snapshot, name: str) -> int:
    return snapshot.require_known(name)


def drive(env, owner: str, fields: Mapping[str, int]) -> None:
    env.drivers[owner].drive(dict(fields))


def quiesce(env, owner: str) -> None:
    env.drivers[owner].quiesce()


def drive_ldin(env, request: LdinRequest) -> None:
    """Drive one ldin payload+valid at level for arbitration scenarios.

    Uses the environment's own ldin driver signals (no direct DUT access) so
    tests can hold valid across backpressure/competition cycles without
    blocking inside the ready/valid driver.  The caller records acceptance in
    the same ledger when the handshake snapshot is observed.
    """
    from toffee.signals import write_signal

    driver = env.drivers["ldin_driver"]
    driver.payload_bundle.drive(request.payload())
    write_signal(driver.valid, 1, "io_ldin_valid")


def tlb_hit(paddr: int = 0x1000, fullva: int = 0x4000, pbmt: int = 0, **overrides):
    """Candidate TLB hit response for one S1 cycle."""
    fields = {
        "io_tlb_resp_valid": 1,
        "io_tlb_resp_bits_miss": 0,
        "io_tlb_resp_bits_paddr_0": paddr & MASK48,
        "io_tlb_resp_bits_paddr_1": paddr & MASK48,
        "io_tlb_resp_bits_fullva": fullva & MASK64,
        "io_tlb_resp_bits_pbmt_0": pbmt,
        "io_tlb_resp_bits_gpaddr_0": 0,
    }
    fields.update(overrides)
    return fields


def tlb_miss(paddr: int = 0x1000, fullva: int = 0x4000, **overrides):
    fields = tlb_hit(paddr=paddr, fullva=fullva, **overrides)
    fields["io_tlb_resp_bits_miss"] = 1
    return fields


def tlb_noquery(**overrides):
    fields = {
        "io_tlb_resp_valid": 1,
        "io_tlb_resp_bits_miss": 0,
        "io_tlb_resp_bits_paddr_0": 0,
        "io_tlb_resp_bits_paddr_1": 0,
        "io_tlb_resp_bits_fullva": 0,
        "io_tlb_resp_bits_pbmt_0": 0,
    }
    fields.update(overrides)
    return fields


def dcache_resp(data: int = 0, **overrides):
    fields = {
        "io_dcache_resp_bits_data": data & ((1 << 128) - 1),
        "io_dcache_resp_bits_miss": 0,
        "io_dcache_resp_bits_mshr_id": 0,
    }
    for key, val in overrides.items():
        full = key if key.startswith("io_") else f"io_dcache_resp_bits_{key}"
        fields[full] = val
    return fields


def forward_fields(prefix: str, mask: int, data: bytes, *, valid: bool = True, **extra):
    """Build mask/data fields for one S2 forward source.

    prefix is the exact port prefix without leading io_, e.g.
    'sqForward_s2Resp', 'mshrForward_s2Resp' or 'tldForward_0_s2Resp'.
    The tld forward response exposes forwardData only (no forwardMask).
    """
    fields = {f"io_{prefix}_valid": 1 if valid else 0}
    has_mask = not prefix.startswith("tldForward")
    for index in range(16):
        if has_mask:
            fields[f"io_{prefix}_bits_forwardMask_{index}"] = (mask >> index) & 1
        byte = data[index] if index < len(data) else 0
        fields[f"io_{prefix}_bits_forwardData_{index}"] = byte
    for key, val in extra.items():
        full = key if key.startswith("io_") else f"io_{prefix}_bits_{key}"
        fields[full] = val
    return fields


def with_fields(request: LdinRequest, **changes) -> LdinRequest:
    """Return a copy of an ldin request with explicit field overrides."""
    from dataclasses import replace

    return replace(request, **changes)


async def beat(
    env,
    request: LdinRequest,
    *,
    pre: Mapping[str, Mapping[str, int]] | None = None,
    tlb: Mapping[str, int] | None = None,
    s2: Mapping[str, Mapping[str, int]] | None = None,
    s3: Mapping[str, Mapping[str, int]] | None = None,
    extra_steps: int = 0,
) -> BeatResult:
    """Send one ldin beat and capture S0/S1/S2/S3-phase snapshots.

    Observed timing (calibrated on the real DUT):
      * writes before offer are visible when the beat enters S1 (s0 snapshot);
      * writes right after accept commit at the S1 edge and are sampled by S2;
      * writes after the first step commit at the S2 edge and affect S3
        combinational outputs in the s2 snapshot.
    """
    if pre:
        for owner, fields in pre.items():
            drive(env, owner, fields)
    if tlb is not None:
        drive(env, "tlb_driver", tlb)
    accept = await env.offer(request)
    s0 = snap(env)
    if tlb is not None:
        quiesce(env, "tlb_driver")
    if s2:
        for owner, fields in s2.items():
            drive(env, owner, fields)
    await env.step(1)
    s1 = snap(env)
    if s3:
        for owner, fields in s3.items():
            drive(env, owner, fields)
    await env.step(1)
    s2_snap = snap(env)
    if s2:
        for owner in s2:
            quiesce(env, owner)
    if s3:
        for owner in s3:
            quiesce(env, owner)
    after = []
    for _ in range(extra_steps):
        await env.step(1)
        after.append(snap(env))
    return BeatResult(accept=accept, s0=s0, s1=s1, s2=s2_snap, after=after)


def replay_payload(
    request: LdinRequest,
    *,
    entrance: int = 0x02,
    access_instr_type: int = 1,
    pft_type: int = 0,
    pft_coh: int = 0,
    vaddr: int = 0,
    fullva: int = 0,
    size: int = 0,
    mask: int = 1,
    extra: Mapping[str, int] | None = None,
) -> dict:
    """Build one complete replay input payload from an input transaction."""
    fields = {
        "io_replay_valid": 1,
        "io_replay_bits_entrance": entrance,
        "io_replay_bits_accessType_instrType": access_instr_type,
        "io_replay_bits_vaddr": vaddr & ((1 << 50) - 1),
        "io_replay_bits_fullva": fullva & MASK64,
        "io_replay_bits_size": size,
        "io_replay_bits_mask": mask,
        "io_replay_bits_uop_fuOpType": request.fuOpType,
        "io_replay_bits_uop_rfWen": request.rfWen,
        "io_replay_bits_uop_fpWen": request.fpWen,
        "io_replay_bits_uop_vecWen": request.vecWen,
        "io_replay_bits_uop_v0Wen": request.v0Wen,
        "io_replay_bits_uop_pdest": request.pdest,
        "io_replay_bits_uop_robIdx_flag": request.robIdx_flag,
        "io_replay_bits_uop_robIdx_value": request.robIdx_value,
        "io_replay_bits_uop_robIdx_isFormer": request.robIdx_isFormer,
        "io_replay_bits_uop_storeSetHit": request.storeSetHit,
        "io_replay_bits_uop_lqIdx_flag": request.lqIdx_flag,
        "io_replay_bits_uop_lqIdx_value": request.lqIdx_value,
        "io_replay_bits_uop_sqIdx_first_flag": request.sqIdx_first_flag,
        "io_replay_bits_uop_sqIdx_second_flag": request.sqIdx_second_flag,
        "io_replay_bits_uop_sqIdx_value": request.sqIdx_value,
        "io_replay_bits_uop_waitSqIdx_first_flag": request.waitSqIdx_first_flag,
        "io_replay_bits_uop_waitSqIdx_second_flag": request.waitSqIdx_second_flag,
        "io_replay_bits_uop_waitSqIdx_value": request.waitSqIdx_value,
        "io_replay_bits_uop_loadWaitBit": request.loadWaitBit,
        "io_replay_bits_uop_loadWaitStrict": request.loadWaitStrict,
        "io_replay_bits_uop_isRVC": request.isRVC,
        "io_replay_bits_uop_ftqPtr_flag": request.ftqIdx_flag,
        "io_replay_bits_uop_ftqPtr_value": request.ftqIdx_value,
        "io_replay_bits_uop_ftqOffset": request.ftqOffset,
        "io_replay_bits_uop_exceptionVec_19": 0,
        "io_replay_bits_uop_exceptionVec_15": 0,
        "io_replay_bits_uop_exceptionVec_7": 0,
        "io_replay_bits_uop_exceptionVec_6": 0,
        "io_replay_bits_uncacheReplay": 0,
        "io_replay_bits_ncReplay": 0,
        "io_replay_bits_forwardDChannel": 0,
        "io_replay_bits_mshrId": 0,
        "io_replay_bits_replayQueueIdx": 0,
    }
    fields.update(extra or {})
    return fields


async def drive_replay(
    env,
    request: LdinRequest,
    *,
    entrance: int = 0x02,
    access_instr_type: int = 1,
    pft_type: int = 0,
    pft_coh: int = 0,
    vaddr: int = 0,
    fullva: int = 0,
    size: int = 0,
    mask: int = 1,
    extra: Mapping[str, int] | None = None,
) -> Any:
    """Drive one legal replay input transaction and await one edge.

    Returns the snapshot captured at the edge where replay valid was asserted;
    the caller checks io_replay_ready on that snapshot.
    """
    fields = replay_payload(
        request,
        entrance=entrance,
        access_instr_type=access_instr_type,
        pft_type=pft_type,
        pft_coh=pft_coh,
        vaddr=vaddr,
        fullva=fullva,
        size=size,
        mask=mask,
        extra=extra,
    )
    drive(env, "replay_driver", fields)
    await env.step(1)
    return snap(env)


async def replay_beat(
    env,
    request: LdinRequest,
    *,
    pre: Mapping[str, Mapping[str, int]] | None = None,
    tlb: Mapping[str, int] | None = None,
    replay_kwargs: Mapping[str, Any] | None = None,
    s2: Mapping[str, Mapping[str, int]] | None = None,
    s3: Mapping[str, Mapping[str, int]] | None = None,
    extra_steps: int = 0,
    register: bool = True,
) -> BeatResult:
    """Send one replay beat through S0..S3 and capture phase snapshots.

    When register is true the input transaction is entered in the same
    offered/accepted ledger and expected-identity checker as ldin requests, so
    the checker validates replay writeback identity and conservation too.
    """
    if pre:
        for owner, fields in pre.items():
            drive(env, owner, fields)
    if tlb is not None:
        drive(env, "tlb_driver", tlb)
    if register:
        env.emit(request)
    drive(env, "replay_driver", replay_payload(request, **(replay_kwargs or {})))
    # First edge commits the manual level-driver writes; the replay handshake
    # is captured on the following edge (calibrated on the real DUT).
    await env.step(1)
    ready_snap = snap(env)
    assert value(ready_snap, "io_replay_ready") == 1, "replay beat was not accepted"
    quiesce(env, "replay_driver")
    await env.step(1)
    s0 = snap(env)
    if register:
        env.ledger.record_accepted(request.uid, s0.tick)
    if tlb is not None:
        quiesce(env, "tlb_driver")
    if s2:
        for owner, fields in s2.items():
            drive(env, owner, fields)
    await env.step(1)
    s1 = snap(env)
    if s3:
        for owner, fields in s3.items():
            drive(env, owner, fields)
    await env.step(1)
    s2_snap = snap(env)
    if s2:
        for owner in s2:
            quiesce(env, owner)
    if s3:
        for owner in s3:
            quiesce(env, owner)
    after = []
    for _ in range(extra_steps):
        await env.step(1)
        after.append(snap(env))
    return BeatResult(accept=s0, s0=s0, s1=s1, s2=s2_snap, after=after)


async def replay_handshake_beat(
    env,
    request: LdinRequest,
    *,
    pre: Mapping[str, Mapping[str, int]] | None = None,
    replay_kwargs: Mapping[str, Any] | None = None,
    s2: Mapping[str, Mapping[str, int]] | None = None,
    extra_steps: int = 2,
) -> BeatResult:
    """Drive a level replay and capture its S0 handshake plus settled writeback.

    Unlike replay_beat (which steps twice before its s0 snapshot and is used
    to observe registered pipeline stages), this helper snapshots the cycle of
    the replay handshake while the level replay valid is still asserted, so
    combinational S0 request outputs are observable.  The replay payload is
    then withdrawn, S2 response fields are driven, and snapshots are taken
    until io_lqWrite_valid is observed (up to 8 cycles), followed by
    extra_steps tail snapshots.  The caller records the accepted uid in the
    ledger at the handshake snapshot.
    """
    env.emit(request)
    if pre:
        for owner, fields in pre.items():
            drive(env, owner, fields)
    drive(env, "replay_driver", replay_payload(request, **(replay_kwargs or {})))
    await env.step(1)
    s0 = snap(env)
    assert value(s0, "io_replay_ready") == 1, "replay beat was not accepted"
    env.ledger.record_accepted(request.uid, s0.tick)
    quiesce(env, "replay_driver")
    if s2:
        for owner, fields in s2.items():
            drive(env, owner, fields)
    snaps = []
    writeback = None
    for _ in range(8):
        await env.step(1)
        current = snap(env)
        snaps.append(current)
        if value(current, "io_lqWrite_valid") == 1:
            writeback = current
            break
    if s2:
        for owner in s2:
            quiesce(env, owner)
    for _ in range(extra_steps):
        await env.step(1)
        snaps.append(snap(env))
    last = snaps[-1] if snaps else s0
    return BeatResult(
        accept=s0,
        s0=s0,
        s1=snaps[0] if snaps else s0,
        s2=writeback if writeback is not None else last,
        after=snaps,
    )


def completion_events(env):
    return [event for event in env.events if event.has_completion]


def assert_lq_identity(snapshot, request: LdinRequest) -> None:
    assert value(snapshot, "io_lqWrite_valid") == 1, "expected lqWrite_valid"
    assert value(snapshot, "io_lqWrite_bits_uop_robIdx_flag") == request.robIdx_flag
    assert value(snapshot, "io_lqWrite_bits_uop_robIdx_value") == request.robIdx_value
    assert (
        value(snapshot, "io_lqWrite_bits_uop_robIdx_isFormer")
        == request.robIdx_isFormer
    )
    assert value(snapshot, "io_lqWrite_bits_uop_lqIdx_flag") == request.lqIdx_flag
    assert value(snapshot, "io_lqWrite_bits_uop_lqIdx_value") == request.lqIdx_value
    assert value(snapshot, "io_lqWrite_bits_uop_pdest") == request.pdest


def assert_ldout_identity(snapshot, request: LdinRequest) -> None:
    assert value(snapshot, "io_ldout_toRob_valid") == 1, "expected ldout_toRob_valid"
    assert value(snapshot, "io_ldout_toRob_bits_robIdx_flag") == request.robIdx_flag
    assert value(snapshot, "io_ldout_toRob_bits_robIdx_value") == request.robIdx_value
    assert (
        value(snapshot, "io_ldout_toRob_bits_robIdx_isFormer")
        == request.robIdx_isFormer
    )


async def settle_all_completed(env, *, offered: int, timeout: int = 6):
    summary = await env.finish(timeout_cycles=timeout, observe_cycles=2)
    assert summary == {
        "offered": offered,
        "accepted": offered,
        "completed": offered,
        "cancelled": 0,
        "outstanding": 0,
    }, f"unexpected ledger summary {summary}"
    assert env.checker.unexpected_events == []
    assert env.checker.scoreboard.status.failed == 0
    return summary


async def settle_cancelled(env, *, offered: int, cancelled: int, timeout: int = 4):
    summary = await env.finish(timeout_cycles=timeout, observe_cycles=2)
    assert summary == {
        "offered": offered,
        "accepted": offered,
        "completed": offered - cancelled,
        "cancelled": cancelled,
        "outstanding": 0,
    }, f"unexpected ledger summary {summary}"
    assert env.checker.unexpected_events == []
    assert env.checker.scoreboard.status.failed == 0
    return summary
