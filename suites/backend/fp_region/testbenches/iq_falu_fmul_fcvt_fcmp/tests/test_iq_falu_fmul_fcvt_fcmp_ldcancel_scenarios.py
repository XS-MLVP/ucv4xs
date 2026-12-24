"""G-LDCANCEL scenarios: mapping-independent load-cancel properties.

These two active scenarios use only the mapping-independent properties (issued
items ignored, non-load sources untouched); the channel-to-source mapping stays
``open`` (R-LDCANCEL-CH, S-LDCANCEL-CH-MAP deferred). The channel mapping is
therefore never used as an oracle here.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.oracle import identity, sources, waiting_item


async def _wake_all(env, fields) -> None:
    for lane, source in enumerate(sources(fields)):
        await env.wakeup("m2", lane, pdest=source)


@pytest.mark.scenario("S-LDCANCEL-ISSUED-IGNORE")
async def test_ldcancel_issued_ignore(iq_falu_fmul_fcvt_fcmp__env):
    """ldCancel cannot affect an already-issued item: no re-issue, no collateral
    clear of another queued item.

    Oracle: P-LDCANCEL "issued items unaffected" plus the independent occupancy
    model and the enqueue history.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    issued_payload = waiting_item(
        robIdx_value=10,
        psrc_0=100,
        psrc_1=101,
        psrc_2=102,
        opcode=0x600,
        uopIdx=0,
    )
    other_payload = waiting_item(
        robIdx_value=11,
        psrc_0=110,
        psrc_1=111,
        psrc_2=112,
        opcode=0x601,
        uopIdx=1,
    )
    issued_txn = await env.offer(0, **issued_payload)
    other_txn = await env.offer(0, **other_payload)
    assert issued_txn.accepted is True
    assert other_txn.accepted is True

    await _wake_all(env, issued_payload)
    await env.wait_issue(after=0, timeout_cycles=32)
    assert issued_txn in env.checker.issued

    settle = await env.cycle(1)
    valid_before = settle.valid_num()
    issues_before = env.issue_count()
    assert valid_before == 2, f"expected 2 occupants, observed {valid_before}"

    # Single-cycle pulse on all three ldCancel channels while the item is issued.
    _, _ = await env.compose_cycle(ld2cancel=[0, 1, 2])
    after = await env.cycle(1)
    assert env.issue_count() == issues_before, "issued item was re-issued"
    assert after.valid_num() == valid_before, (
        "ldCancel wrongly changed occupancy: "
        f"expected {valid_before}, observed {after.valid_num()}"
    )

    for _ in range(3):
        await env.cycle(1)
    assert env.issue_count() == issues_before, "secondary emission after ldCancel"
    assert identity(other_payload) not in [
        entry.identity() for entry in env.checker.issued
    ], "unrelated waiting item was wrongly emitted"

    result = await env.finish()
    assert result.cancelled == 0
    assert result.cancel_injections == 1


@pytest.mark.scenario("S-LDCANCEL-NONLOAD")
async def test_ldcancel_nonload(iq_falu_fmul_fcvt_fcmp__env):
    """An unissued item whose bypass source is not a load is not cancelled by a
    three-channel ldCancel pulse; it later issues normally.

    Oracle: P-LDCANCEL "non-matching bypass source unaffected" plus the
    mapping-independent bypass/cancel model (channel mapping open). The item is
    never woken by a load path, so its bypass source index is not the load marker.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()

    payload = waiting_item(
        robIdx_value=20,
        psrc_0=200,
        psrc_1=201,
        psrc_2=202,
        opcode=0x610,
        uopIdx=2,
    )
    other = waiting_item(
        robIdx_value=21,
        psrc_0=210,
        psrc_1=211,
        psrc_2=212,
        opcode=0x611,
        uopIdx=3,
    )
    assert (await env.offer(0, **payload)).accepted is True
    assert (await env.offer(0, **other)).accepted is True
    settled = await env.cycle(1)
    valid_before = settled.valid_num()
    assert valid_before == 2, f"expected 2 occupants, observed {valid_before}"

    # All three ldCancel channels for a single cycle; no load source matches.
    await env.compose_cycle(ld2cancel=[0, 1, 2])
    after = await env.cycle(1)
    assert after.valid_num() == valid_before, (
        "non-load item was cancelled by ldCancel: "
        f"expected {valid_before}, observed {after.valid_num()}"
    )
    assert env.issue_count() == 0

    await _wake_all(env, payload)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload), (
        "surviving non-load item did not issue with its own identity"
    )


@pytest.mark.scenario("S-LDCANCEL-NONLOAD")
async def test_ldcancel_isolated_channels(iq_falu_fmul_fcvt_fcmp__env):
    """Each ldCancel channel alone leaves non-load waiting items untouched.

    Oracle: the mapping-independent P-LDCANCEL property (an item whose bypass
    source is not a load is not cancelled) plus the independent occupancy model.
    Exercise ch0, ch1 and ch2 in separate single-channel pulses so the channel
    code is observed without claiming the open mapping.
    """
    env = iq_falu_fmul_fcvt_fcmp__env
    await env.reset()
    payload = waiting_item(
        robIdx_value=22,
        psrc_0=220,
        psrc_1=221,
        psrc_2=222,
        opcode=0x620,
        uopIdx=4,
    )
    other = waiting_item(
        robIdx_value=23,
        psrc_0=230,
        psrc_1=231,
        psrc_2=232,
        opcode=0x621,
        uopIdx=5,
    )
    assert (await env.offer(0, **payload)).accepted is True
    assert (await env.offer(0, **other)).accepted is True
    before = await env.cycle(1)
    assert before.valid_num() == 2
    assert env.issue_count() == 0

    for channel in (0, 1, 2):
        await env.compose_cycle(ld2cancel=[channel])
        after = await env.cycle(1)
        assert after.valid_num() == 2, (
            f"ldCancel ch{channel} wrongly changed occupancy to {after.valid_num()}"
        )
        assert env.issue_count() == 0

    await _wake_all(env, payload)
    issued = await env.wait_issue(after=0, timeout_cycles=32)
    assert issued.identity() == identity(payload)
