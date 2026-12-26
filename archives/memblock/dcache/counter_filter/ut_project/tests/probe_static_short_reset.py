"""Diagnostic probe for static candidate S-CF-RESET-PIPE-1.

This file is intentionally not named test_*.py so the registered full regression
selection (tests directory) does not collect it.  It is only executed as an
explicit targeted experiment for the static candidate review:

    RunToffee(targets=["tests/probe_static_short_reset.py"])

The probe seeds the un-reset last3CycleAlloc pipeline with a pre-reset alloc=3,
asserts reset without clock edges, releases it without idle flush edges, then
enqueues one unique line.  Expected responses come from the clean-reset
independent model already attached to the environment; short reset is outside
the clean-reset precondition and CF-RESET-PIPELINE is basis=open.  Any observed
mismatch is retained as raw diagnostic FAIL evidence for the static candidate,
not as a confirmed rtl requirement.
"""

from __future__ import annotations

from transactions import EnqBatch, QueryBatch, QueryPortRequest


async def test_short_reset_pipeline_probe(env):
    await env.reset()

    # Seed the pre-reset pipeline with alloc=3; only REG stage keeps this value
    # across the following asynchronous reset (the later stages are reset/zero).
    seed = [(0xE0, 0), (0xE1, 1), (0xE2, 2)]
    await env.cycle(
        EnqBatch.from_ports({port: seed[port] for port in range(3)}),
        QueryBatch.idle(),
    )

    # Short reset: assert asynchronously, hold zero idle rising edges, release
    # without an extra edge so last3CycleAlloc_REG/_1/_2 retain residual state.
    await env.assert_reset()
    await env.hold_reset(0)
    await env.release_reset(advance=False)

    line = (0xD1, 2)
    control = (0xD2, 3)

    # First post-reset edge E1: offer a unique line and check same-cycle
    # invisibility on all three query ports.
    obs = await env.cycle(
        EnqBatch.single(*line, port=0),
        QueryBatch.from_ports(
            {
                0: line,
                1: control,
                2: QueryPortRequest(0, *line),
            }
        ),
    )
    assert obs.responses == (0, 0, 0)

    # Clean lifetime expects age0..3 hits; the residual pipeline is expected to
    # cause the first observable divergence during these post-enqueue cycles.
    query = QueryBatch.from_ports({0: line, 1: control, 2: line})
    for cycle in range(5):
        obs = await env.cycle(query=query)
        print(
            f"short-reset probe cycle {cycle}: "
            f"responses={obs.responses} cycle_index={obs.cycle_index} "
            f"edge_index={obs.edge_index}"
        )
