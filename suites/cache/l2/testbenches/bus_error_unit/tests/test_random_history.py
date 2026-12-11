"""Constrained histories on the existing native leaf-domain public API."""

from dataclasses import dataclass
from random import Random

import pytest

from .test_scenario_templates import SLOTS, SOURCES, Scenario
from ..transactions import Slot


@dataclass(frozen=True)
class Window:
    slot: Slot
    source: int
    bus: str
    readbacks: tuple[Slot, ...]
    report: tuple[str, int] | None = None
    held: int = 0
    report_at: int = 0
    idle_ready: bool = False
    neighbor: Slot | None = None


def _plan(seed):
    """Constrain the risks, not the schedule: no writes or adjacent reports."""
    rng = Random(seed)
    lanes = rng.sample(range(1, 256), 6 * 6)
    payloads = iter(int.from_bytes(bytes(lanes[i:i + 6]), "little") for i in range(0, len(lanes), 6))
    lock, new_bit, last = rng.sample(SOURCES[1:], 3)

    def window(slot, bus, reporter=None, *, neighbor=None):
        held = rng.randint(1, 3) if bus == "wait" else 0
        return Window(slot, rng.randrange(32), bus, tuple(rng.sample(SLOTS, len(SLOTS))),
                      (reporter, next(payloads)) if reporter else None, held,
                      rng.randrange(held) if held and reporter else 0,
                      rng.choice((False, True)) if bus == "idle" else False, neighbor)

    return (
        window(Slot.VALUE, "idle", "icache"),  # establish all six bytes
        window(Slot.VALUE, "wait", "icache"),  # live update, at a seeded held edge
        window(Slot.VALUE, "wait"),  # quiet hold with the same input-derived state
        # Neighbor uses exactly the same bus source as VALUE, but must get a
        # fresh UID and a distinguishable value on the very next fire.
        window(Slot.VALUE, "read", lock, neighbor=rng.choice((Slot.CAUSE, Slot.ENABLE, Slot.ACCRUED))),
        window(rng.choice((Slot.VALUE, Slot.ACCRUED)), rng.choice(("idle", "wait", "read")), lock),
        window(Slot.ACCRUED, rng.choice(("idle", "wait", "read")), new_bit),
        window(rng.choice((Slot.CAUSE, Slot.VALUE, Slot.ACCRUED)), rng.choice(("idle", "wait", "read")),
               rng.choice((last, "icache"))),
    )


def _registers(reports):
    """P-SELECT/CAPTURE/IRQ: first nonzero cause wins, or latest zero-code report.

    All sources are enabled by quiet reset; both masks are zero. The prefix
    set of report sources determines accrued irrespective of record selection.
    No call to State, no DUT observations, and no known low bytes before a report.
    """
    codes = {name: code for code, name in enumerate(SOURCES)}
    winner = next((r for r in reports if r[0] != "icache"), reports[-1] if reports else None)
    cause, value = (codes[winner[0]], winner[1]) if winner else (0, 0)
    accrued = sum(1 << codes[name] for name in {name for name, _ in reports})
    return dict(zip(SLOTS, (cause, value, 0xf, 0, accrued, 0), strict=True)), 0x3f if winner else 0


def _expectations(plan):
    prefix = ()
    for window in plan:
        before, known = _registers(prefix)
        if window.report:
            prefix += (window.report,)
        after, known_after = _registers(prefix)
        yield window, before, after, known, known_after


async def _execute_window(history, window, before, after, known, known_after):
    start = history.ledger.edge
    slot = window.slot
    reads = {read: after[read] for read in window.readbacks}
    if window.bus == "wait":
        current, current_known = before, known
        for offset in range(window.held):
            event = window.report if offset == window.report_at else None
            updated, updated_known = (after, known_after) if event else (current, current_known)
            await history.edge(slot, current[slot], after=updated[slot], bus="wait", source=window.source,
                               event=event, known=current_known, known_after=updated_known)
            current, current_known = updated, updated_known
        await history.edge(slot, after[slot], bus="read", source=window.source, known=known_after,
                           readbacks=reads)
    else:
        await history.edge(slot, before[slot], after=after[slot], bus=window.bus,
                           source=window.source if window.bus == "read" else 0,
                           ready_idle=window.idle_ready, event=window.report, known=known,
                           known_after=known_after, readbacks=None if window.neighbor else reads)
        if window.neighbor:
            assert before[slot] != after[window.neighbor], "adjacent same-source replies must differ"
            await history.edge(window.neighbor, after[window.neighbor], bus="read", source=window.source,
                               known=known_after, readbacks=reads)
    return start


@pytest.mark.random
@pytest.mark.scenario("S-LINK-FLOW", "S-WAIT-HOLD", "S-WAIT-EVENT", "S-READ-SLOTS", "S-CAP-HISTORY", "S-ACC-RAW")
async def test_seeded_get_and_report_history(bus_error_env, bus_error_simulation_seed):
    """Vary slot transitions, UID aliases, wait/ready and raw-report prefixes."""
    plan = tuple(_expectations(_plan(bus_error_simulation_seed)))
    live, locked, repeat, added = (plan[i] for i in (1, 3, 4, 5))
    # The sampled history must distinguish the intended wrong behaviours.
    assert live[1][Slot.VALUE] != live[2][Slot.VALUE] and live[2][Slot.CAUSE] == 0
    assert locked[1][Slot.VALUE] != locked[2][Slot.VALUE] and locked[2][Slot.CAUSE] != 0
    assert repeat[1] == repeat[2] and repeat[0].report[1] != repeat[2][Slot.VALUE]
    assert added[1][Slot.ACCRUED] != added[2][Slot.ACCRUED]
    assert added[2][Slot.VALUE] == added[1][Slot.VALUE] != added[0].report[1]
    print(f"stimulus PRNG=random.Random seed={bus_error_simulation_seed} windows={len(plan)}")
    for n, (window, pre, post, known, known_after) in enumerate(plan, 1):
        print(f"window={n} ({window.slot.name},{window.bus},source={window.source if window.bus != 'idle' else 0},"
              f"idle_ready={window.idle_ready},wait={window.held},report_at={window.report_at}) "
              f"report={window.report!r} neighbor={window.neighbor!r} "
              f"read_order={[s.name for s in window.readbacks]} "
              f"value={pre[Slot.VALUE]:012x}->{post[Slot.VALUE]:012x} known={known:02x}->{known_after:02x} "
              f"cause={pre[Slot.CAUSE]}->{post[Slot.CAUSE]} accrued={pre[Slot.ACCRUED]:x}->{post[Slot.ACCRUED]:x}")

    async def scenario(bench):
        history = Scenario(bench)
        await history.reset()  # includes a quiet first low edge; not a reset random test
        for index, (window, before, after, known, known_after) in enumerate(plan, 1):
            start = await _execute_window(history, window, before, after, known, known_after)
            if index < len(plan):
                await history.check_quiet_tail(start=start, first=(Slot.CAUSE, after[Slot.CAUSE]),
                                               second=(Slot.ACCRUED, after[Slot.ACCRUED]), known=known_after)
            else:
                await history.finish(start=start, cause=after[Slot.CAUSE], known=known_after)
            print(f"window={index} complete elapsed_edges={history.ledger.edge - start} "
                  f"A={len(history.ledger.accepted)} D={len(history.ledger.consumed)}")

    await bus_error_env.run(scenario)
