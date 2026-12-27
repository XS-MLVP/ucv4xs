"""Exercise the TXSNP transaction API on the registered native leaf DUT."""

from dataclasses import replace

import pytest


@pytest.mark.api
@pytest.mark.scenario("S-TXSNP-STALL-RELEASE")
def test_stall_release(txsnp_env, txsnp_reference_model):
    """Compare five structural probes at their first stable observation."""
    reference_plan, _ = txsnp_reference_model
    blocked_a, held_a, released_a, released_b = reference_plan.samples[:4]
    # Withdraw valid while keeping B's payload and the consumer's ready.
    withdrawn_b = replace(
        released_b,
        ordinal=5,
        probe=replace(released_b.probe, request=replace(released_b.request, task_valid=0)),
        expected=replace(released_b.expected, snoop_valid=0),
    )
    phases = (blocked_a, held_a, released_a, released_b, withdrawn_b)

    permissions = []
    for phase in phases:
        submitted = txsnp_env.submit_port_probe(
            phase.probe, phase.expected, checkpoints=("C-TXSNP-READY",),
        )
        snapshot = txsnp_env.sample()
        permitted = txsnp_env.leaf_permitted
        compared = txsnp_env.compare()

        assert submitted == snapshot.ordinal == phase.ordinal
        assert snapshot.request == phase.request
        assert compared.snapshot == snapshot
        assert permitted == phase.expected_permission
        if permitted:
            permissions.append((snapshot.ordinal, snapshot.output.txn_id))
        print(
            f"TXSNP phase {snapshot.ordinal}: compared input={snapshot.request!r} "
            f"output={snapshot.output!r} leaf_permitted={permitted}"
        )

    assert permissions == [(3, 0x135), (4, 0xA36)]
    counts = txsnp_env.finish(expected_count=5)
    assert (counts.offered, counts.sampled, counts.compared, counts.matched) == (5, 5, 5, 5)
    assert counts.permission_snapshots == 2
    print(f"TXSNP finish: {counts!r}")
