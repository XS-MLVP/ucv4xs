"""Targeted dynamic probes for the static-review candidates (stage 16).

These tests only exercise the two static candidates recorded in
``docs/reviews/IssueQueueFaluFmul-static-review.md``; they drive the real native
DUT through the validated ``env`` API with legal stimulus and compare against an
independent expected derived from the accepted spec clause, never from the RTL
or from the observed output.

* ``S-FLUSH-XOR-1``  -- ``IssueQueueFaluFmul.sv:2892-2898`` writes the second
  flush branch as ``differentFlag ^ compare``; the confirmed P-FLUSH branch 2 is
  ``differentFlag | compare``.  The two agree except when the item's flag differs
  *and* its ``robIdx_value`` is greater than the flush value, where the XOR
  misses the hit.  The probe drives exactly that combination together with a
  same-flag older "keep" control.
* ``S-PROMOTE-PORTBIND-1`` is not probed here: it has no clean exported-port
  observable of staging-lane membership, so it stays ``unconfirmed`` in the
  review (see that document for the required next experiment).
"""

import pytest

import suites.backend.fp_region.testbenches.iq_falu_fmul.transactions as tx


BUSY_CONFLICT = 0x10


def _outputs(snapshot):
    return snapshot.outputs_plain()


def _staged(robidx, *, pdest, flag=0, is_former=0):
    """A valid but non-issuable staged item (srcState all zero -> never issues)."""

    return tx.EnqRequest.minimal(
        robIdx_flag=flag,
        robIdx_value=robidx,
        robIdx_isFormer=is_former,
        pdest=pdest,
        srcState=(0, 0, 0),
    )


@pytest.mark.scenario("SC-FLUSH-BRANCH")
async def test_flush_flag_different_newer_item_is_cleared(iq_falu_fmul__env):
    """R-FLUSH branch 2: a flag-different item is cleared regardless of value.

    Control (must pass): same flag and item ``robIdx_value`` greater than the
    flush value is a branch-2 hit for both the OR spec and the RTL XOR.

    Probe (S-FLUSH-XOR-1): item flag differs from the flush flag *and* its
    ``robIdx_value`` is greater than the flush value.  Independent P-FLUSH
    expected: cleared (the "flag 不同" branch is unconditional on level/value).
    An older same-flag item is retained as the out-of-range control, so exactly
    one item must remain.  The XOR misses this hit and leaves two items.
    """

    env = iq_falu_fmul__env
    busy = tx.BusyTableRead(BUSY_CONFLICT)

    # Control: same flag, newer value -> cleared by branch 2 (OR and XOR agree).
    await env.reset()
    w = _staged(0x50, pdest=1, flag=0)
    await env.apply_cycle(enq=(w,), busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    before = await env.apply_cycle(busy_table=busy)
    assert _outputs(before.snapshot)["validNum"] == 1

    control = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=16,
                              robIdx_isFormer=0)
    await env.apply_cycle(flush=control, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    after_control = await env.apply_cycle(busy_table=busy)
    assert _outputs(after_control.snapshot)["validNum"] == 0, (
        "control (same flag, newer item) must be cleared by branch 2; got "
        f"{_outputs(after_control.snapshot)['validNum']}"
    )

    # Probe: flag differs AND item value greater than the flush value.
    await env.reset()
    x = _staged(0x50, pdest=1, flag=1)  # flag differs, value 0x50 > 0x10
    z = _staged(0x08, pdest=2, flag=0)  # same flag, value 0x08 < 0x10 -> kept
    await env.apply_cycle(enq=(x, z), busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    pre = await env.apply_cycle(busy_table=busy)
    assert _outputs(pre.snapshot)["validNum"] == 2

    flush = tx.FlushRequest(level=0, robIdx_flag=0, robIdx_value=16,
                            robIdx_isFormer=0)
    await env.apply_cycle(flush=flush, busy_table=busy)
    await env.apply_cycle(busy_table=busy)
    post = await env.apply_cycle(busy_table=busy)
    assert _outputs(post.snapshot)["validNum"] == 1, (
        "R-FLUSH branch 2: a flag-different item must be cleared even when its "
        "robIdx_value is greater than the flush value; expected 1 (only the "
        f"same-flag older item retained), got {_outputs(post.snapshot)['validNum']}"
    )
