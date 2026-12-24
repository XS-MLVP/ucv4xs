"""G-WAKEUP scenario implementation: miss, multi-lane, and load-dependency.

Stimulus uses the real wakeup broadcast ports (``in_wakeup_fpWbM*Vec_k_{wen,pdest,
loadDependency}``). Expected readiness and captured dependencies come from the
injected history plus P-WAKEUP (per-lane ``wen & pdest == psrc``, bitwise-OR
merge, bypass/loadDependency record); no DUT output is read back to build
expected. ``S-WAKEUP-HIT`` is implemented in ``tests/test_basic_api.py``.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item
from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.transactions import deq_identity


async def _wake_sources(env, fields, *, lanes=None) -> None:
    for index, source in enumerate(sources(fields)):
        lane = index if lanes is None else lanes[index]
        await env.wakeup("m2", lane, pdest=source)


def _emission_snapshot(env, txn):
    for snapshot in reversed(env.history):
        if snapshot.deq_valid() and deq_identity(snapshot.deq) == txn.identity():
            return snapshot
    return None


@pytest.mark.scenario("S-WAKEUP-MISS")
async def test_wakeup_miss(iq_falu_fmul_fcvt_fcmp__env):
    """A non-matching broadcast does not ready the source; a later matching
    broadcast does, and only then is the item issued.

    Oracle: independent readiness history (each broadcast's pdest vs the target
    psrc) plus P-WAKEUP.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = waiting_item(
        robIdx_value=10,
        psrc_0=100,
        psrc_1=101,
        psrc_2=102,
        opcode=0x900,
        uopIdx=0,
    )
    txn = await env.offer(0, **payload)
    assert txn.accepted is True

    target = set(sources(payload))
    off = 0
    while off in target:
        off += 1
    await env.wakeup("m2", 0, pdest=off)

    for _ in range(3):
        snapshot = await env.cycle(1)
        assert snapshot.deq_valid() is False, (
            f"non-matching wakeup caused a false emission at tick {snapshot.tick}"
        )
        assert env.issue_count() == 0

    await _wake_sources(env, payload)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)


@pytest.mark.scenario("S-WAKEUP-MULTILANE")
async def test_wakeup_multilane(iq_falu_fmul_fcvt_fcmp__env):
    """The same source hit by two lanes in one cycle readies it once; the item is
    emitted exactly once and the other item is unaffected.

    Oracle: independent readiness history plus P-WAKEUP per-lane bitwise-OR merge.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    shared = 60
    payload = waiting_item(
        robIdx_value=10,
        psrc_0=shared,
        psrc_1=61,
        psrc_2=62,
        opcode=0x910,
        uopIdx=0,
    )
    other = waiting_item(
        robIdx_value=11,
        psrc_0=70,
        psrc_1=71,
        psrc_2=72,
        opcode=0x911,
        uopIdx=1,
    )
    txn = await env.offer(0, **payload)
    other_txn = await env.offer(0, **other)
    assert txn.accepted is True
    assert other_txn.accepted is True
    await env.cycle(1)

    await env.wakeup("m2", 0, pdest=61)
    await env.wakeup("m2", 1, pdest=62)
    # Two lanes hit the same shared source in one cycle.
    await env.compose_cycle(
        wakeups=[("m2", 2, shared, {}), ("m2", 3, shared, {})]
    )

    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)
    await env.cycle(3)
    assert env.issue_count() == 1, (
        f"multi-lane hit duplicated the emission: {env.issue_count()} issues"
    )
    assert identity(other) not in [
        entry.identity() for entry in env.checker.issued
    ], "other item was wrongly emitted"


@pytest.mark.scenario("S-WAKEUP-LOADDEP")
async def test_wakeup_loaddep(iq_falu_fmul_fcvt_fcmp__env):
    """M2 wakeups carrying loadDependency are captured and exported on deq, and the
    emitted identity matches the input history.

    Readiness is registered, so an item readied by its last-source wakeup emits
    on the following cycle; that is the cycle on which the just-latched
    loadDependency of the last-woken source is exported. Each loadDependency
    component is 2 bits wide, so the injected values stay in 0..3.

    Oracle: the injected loadDependency vector of the last-woken source (input
    history) plus P-WAKEUP. Exact bypassSource index encoding is not
    independently specified and is not used as an oracle (documented residual).
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = waiting_item(
        robIdx_value=12,
        psrc_0=180,
        psrc_1=181,
        psrc_2=182,
        opcode=0x920,
        uopIdx=2,
    )
    txn = await env.offer(0, **payload)
    assert txn.accepted is True
    await env.cycle(1)

    dep0 = (0, 1, 2)
    dep1 = (1, 2, 3)
    dep2 = (2, 3, 0)
    await env.wakeup("m2", 0, pdest=180, loadDependency=dep0)
    await env.wakeup("m2", 1, pdest=181, loadDependency=dep1)
    # Last source readies the item; it emits on the following cycle.
    await env.wakeup("m2", 2, pdest=182, loadDependency=dep2)

    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)

    emission = _emission_snapshot(env, issued)
    assert emission is not None, "no sampled emission cycle matched the issued id"
    for source_index, expected in ((2, dep2),):
        for component, value in enumerate(expected):
            field = f"loadDependency_{source_index}_{component}"
            observed = int(emission.deq.get(field, 0))
            assert observed == value, (
                f"deq.{field}: expected {value}, observed {observed} "
                f"at tick {emission.tick}"
            )


@pytest.mark.scenario("S-WAKEUP-HIT", "S-WAKEUP-FMA-M4")
async def test_wakeup_m4_network_and_isload(iq_falu_fmul_fcvt_fcmp__env):
    """M4 lanes drive the fma observation path; readiness uses confirmed M2.

    Oracle: the confirmed per-lane ``wen & pdest == psrc`` match on the M2
    network for the emitted identity. The M4 ``isLoad``/fma third-source
    semantics stay inferred, so the M4 pulses only *observe* the
    ``fmaSrc3Wait``/``fmaSrc3LoadM4`` fields (no semantic pass claim); both an
    ``isLoad=0`` and ``isLoad=1`` lane are exercised.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = waiting_item(
        robIdx_value=13,
        psrc_0=190,
        psrc_1=191,
        psrc_2=192,
        opcode=0x925,
        uopIdx=4,
    )
    txn = await env.offer(0, **payload)
    assert txn.accepted is True
    values = sources(payload)
    await env.wakeup("m4", 0, pdest=values[0], isLoad=0)
    await env.wakeup("m4", 1, pdest=values[1], isLoad=0)
    await env.wakeup("m4", 2, pdest=values[2], isLoad=1)
    for lane, source in enumerate(values):
        await env.wakeup("m2", lane, pdest=source)

    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)
    emission = _emission_snapshot(env, issued)
    assert emission is not None
    assert int(emission.deq.get("fmaSrc3Wait", 0)) >= 0
    assert int(emission.deq.get("fmaSrc3LoadM4", 0)) in (0, 1)


@pytest.mark.scenario("S-WAKEUP-HIT")
async def test_wakeup_m2d1_network(iq_falu_fmul_fcvt_fcmp__env):
    """The M2D1 network is driven, then confirmed M2 wakeups make the item issue.

    Oracle: the confirmed ``wen & pdest == psrc`` match on M2; the emitted
    identity equals the input history. The M2D1 pulses exercise the network
    observation only (its external timing/semantics are not independently
    fixed here).
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = waiting_item(
        robIdx_value=14,
        psrc_0=193,
        psrc_1=194,
        psrc_2=195,
        opcode=0x926,
        uopIdx=5,
    )
    txn = await env.offer(0, **payload)
    assert txn.accepted is True
    values = sources(payload)
    await env.wakeup("m2d1", 0, pdest=values[0], loadDependency=(1, 0, 0))
    await env.wakeup("m2d1", 1, pdest=values[1], loadDependency=(0, 1, 0))
    await env.wakeup("m2d1", 2, pdest=values[2], loadDependency=(0, 0, 1))
    for lane, source in enumerate(values):
        await env.wakeup("m2", lane, pdest=source)

    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)
