"""Native leaf scenarios for the fixed O1/O2/O3 schedules in the UT spec."""

from dataclasses import replace
from itertools import product

import pytest

from .scenarios.schedule import IDLE_IMAGE, Schedule, beats, match, read_is, task


ADMIT = [(4, None), (3, False), (3, True), (4, False), (4, True)]


@pytest.mark.scenario("S-SC-ADMIT-LEVEL")
@pytest.mark.parametrize(
    "count,m_hit,op",
    [pytest.param(count, hit, op, id=prefix + name)
     for op, prefix in ((2, ""), (6, "release-"))
     for (count, hit), name in zip(ADMIT, ("even", "occ3-miss", "occ3-hit", "occ4-miss", "occ4-hit"),
                                  strict=True)],
)
async def test_admit_level(sink_c_env, count, m_hit, op):
    s = Schedule(sink_c_env, 18)
    old = await s.fill(count, opcodes=(op,) * count)
    tx = ("new", beats(op if m_hit is None else 7, 8))
    m = match(9, 8) if m_hit else None
    selected = old[2]
    if m_hit is None:
        # O2 occupancy comes from these fixed fills, all checked at N-.
        for occ in range(count):
            s.cover("ADMIT-LEVEL", s.fills[occ][0], occupancy=occ, expected=f"occ{occ}_accept")
    focus = await s.edge(tx=tx, selected=selected, accept=count < 4, mshr=m)
    if m_hit is None:
        s.cover("ADMIT-LEVEL", focus, occupancy=4, expected="occ4_blocked")
    else:
        history = "mshr_hit" if m_hit else "mshr_miss"
        s.cover("ADMIT-LEVEL", focus, occupancy=count, history=history,
                expected=f"{history}_occ{count}_{'accept' if count < 4 else 'blocked'}")
    if count == 4:
        await s.take(old[2], tx=tx, accept=False, mshr=m)
        accepted = await s.edge(tx=tx, selected=old[0], mshr=m)
        assert accepted.pre.c_ready == 1
        if m_hit is not None:
            await s.edge(tx=tx, pos=1, selected=old[0])
        await s.drain(old, (0, 3, 1))
        await s.take(task(tx, 2))
    else:
        await s.edge(tx=tx, pos=1, selected=old[2])
        await s.drain(old | {3: task(tx, 3)}, (2, 0, 3, 1))
    await s.tail(read_due=count == 4 and m_hit is not None)
    s.finish()


@pytest.mark.scenario("S-SC-ADMIT-FULL-PATH")
@pytest.mark.parametrize(
    "held,paired",
    [pytest.param(held, paired, id=prefix + name)
     for paired, prefix in ((3, ""), (7, "release-"))
     for held, name in ((False, "continue-bypass"), (True, "held-new"))],
)
async def test_admit_full_path(sink_c_env, held, paired):
    s = Schedule(sink_c_env, 18)
    old = await s.fill(3, opcodes=(paired - 1,) * 3)
    pair = ("partial", beats(paired, 7))
    lo, hi = await s.send(pair, selected=old[2])
    old[3] = task(pair, 3)
    s.cover("ADMIT-FULL-PATH", hi, occupancy=4, history="continuation", prior=lo,
            expected="continuation_accept")
    if held:
        new = ("held", beats(6, 8))
        blocked = await s.edge(tx=new, accept=False, selected=old[2])
        await s.take(old[2], tx=new, accept=False)
        await s.edge(tx=new, selected=old[0])
        s.cover("ADMIT-FULL-PATH", blocked, occupancy=4, history="new", expected="new_blocked")
        await s.drain(old, (0, 3, 1))
        await s.take(task(new, 2))
    else:
        for op in (4, 5):
            for edge in await s.send((f"bypass-{op}", beats(op, 8 + op)), selected=old[2]):
                s.cover("ADMIT-FULL-PATH", edge, occupancy=4, history="bypass", expected="bypass_accept")
        await s.drain(old, (2, 0, 3, 1))
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-BEAT-HISTORY")
@pytest.mark.parametrize("op,bubble", [*product((1, 3, 5), (False, True)), (7, False)],
                         ids=["op1-adjacent", "op1-bubble", "op3-adjacent", "op3-bubble",
                              "op5-adjacent", "op5-bubble", "op7-blocked"])
async def test_beat_history(sink_c_env, op, bubble):
    s = Schedule(sink_c_env, 18)
    tx = ("pair", beats(op, 8))
    if op == 7:
        old = await s.fill(4)
        block = await s.edge(tx=tx, accept=False, selected=old[2])
        await s.edge(tx=tx, accept=False, selected=old[2])
        await s.take(old[2], tx=tx, accept=False)
        lo = await s.edge(tx=tx, selected=old[0])
        hi = await s.edge(tx=tx, pos=1, selected=old[0])
        s.cover("BEAT-HISTORY", block, follow=lo, c_pair=(lo, hi), history="blocked",
                expected="blocked_then_paired")
        await s.drain(old, (0, 3, 1))
        await s.take(task(tx, 2))
    else:
        lo = await s.edge(tx=tx)
        if bubble:
            invalid = await s.edge(idle_c=IDLE_IMAGE)
            assert not invalid.pre.accepts_c
        hi = await s.edge(tx=tx, pos=1)
        assert lo.post.task_valid == 0
        assert hi.post.task_valid == int(op == 3)
        s.cover("BEAT-HISTORY", lo, history="first", expected=f"op{op}_first")
        s.cover("BEAT-HISTORY", hi, prior=lo, expected=f"op{op}_{'bubble' if bubble else 'continuous'}_last")
        if op == 3:
            await s.take(task(tx, 0))
    await s.tail(read_due=op in (3, 7))
    s.finish()


STORE_SLOT_ORDER = ((0,), (0, 1), (2, 0, 1), (2, 0, 3, 1))


@pytest.mark.scenario("S-SC-STORE-HALVES")
@pytest.mark.parametrize(
    "slot,release_data",
    [*(pytest.param(slot, False, id=f"slot{slot}") for slot in range(4)),
     *(pytest.param(slot, True, id=f"release-data-slot{slot}") for slot in range(4))],
)
async def test_store_halves(sink_c_env, slot, release_data):
    """Read both distinct halves from each lowest empty slot at E+1+."""
    s = Schedule(sink_c_env, 20)
    old = await s.fill(slot, opcodes=(6,) * slot if release_data else None)
    data = ("stored", beats(7 if release_data else (3, 7, 3, 7)[slot], 8))
    selected = old.get(2 if slot == 3 else 0)
    pair = await s.send(data, selected=selected)
    order = STORE_SLOT_ORDER[slot]
    taken = await s.drain(old | {slot: task(data, slot)}, order)
    await s.tail(read_due=order[-1] == slot)
    s.cover("STORE-HALVES", taken[order.index(slot)], c_pair=pair, expected_slot=slot,
            expected=f"slot{slot}_halves")
    s.finish()


@pytest.mark.scenario("S-SC-STORE-HALVES")
@pytest.mark.parametrize("history", ["saved-slot1", "bypass", "bubble", "even", "blocked"])
async def test_store_guard(sink_c_env, history):
    """Check ownership across a freed lower slot and distinct guard images."""
    s = Schedule(sink_c_env, 20)
    data = ("guarded", beats(7 if history == "saved-slot1" else 3, 8))
    slot = 0
    if history == "saved-slot1":
        old = await s.fill(1)
        slot = 1
        first = await s.edge(tx=data, selected=old[0])
        guard = await s.take(old[0])
        await s.edge(idle_c=IDLE_IMAGE)
        last = await s.edge(tx=data, pos=1)
        taken = await s.take(task(data, slot))
        await s.tail(read_due=True)
        s.cover("STORE-HALVES", taken, prior=guard, c_pair=(first, last), expected_slot=slot,
                history="lower_slot_freed", expected="saved_slot1")
        s.finish()
        return

    selected = task(data, slot)
    first = await s.edge(tx=data)
    if history == "bubble":
        guard = await s.edge(idle_c=IDLE_IMAGE)
    last = await s.edge(tx=data, pos=1)
    if history == "bypass":
        guard, _ = await s.send(("bypass", beats(5, 9)), selected=selected)
        taken = await s.take(selected)
        await s.tail(read_due=True)
    elif history == "bubble":
        taken = await s.take(selected)
        await s.tail(read_due=True)
    elif history == "even":
        (beat,) = beats(6, 9)
        even = ("even-image", (replace(beat, data=IDLE_IMAGE.data),))
        guard = await s.edge(tx=even, selected=selected)
        taken = await s.take(selected)
        await s.take(task(even, 1))
        await s.tail()
    else:
        # Fill slots 1–3 while the data UID stays visible until slot 2 arrives.
        old = {0: selected}
        for n in (1, 2, 3):
            filler = (f"filler-{n}", beats(2, n))
            await s.send(filler, selected=old[0 if n < 3 else 2])
            old[n] = task(filler, n)
        held = ("held-pair", beats(7, 9))
        guard = await s.edge(tx=held, selected=old[2], accept=False)
        await s.take(old[2], tx=held, accept=False)
        await s.send(held, selected=selected)
        taken = await s.take(selected)
        await s.drain(old | {2: task(held, 2)}, (3, 1, 2))
        await s.tail(read_due=True)
    s.cover("STORE-HALVES", taken, prior=guard, c_pair=(first, last), expected_slot=slot,
            history=f"{history}_guard", expected=f"{history}_guard")
    s.finish()


@pytest.mark.scenario("S-SC-SELECT-ELIGIBILITY")
@pytest.mark.parametrize("hit", [False, True], ids=["miss", "match"])
async def test_select_eligibility(sink_c_env, hit):
    s = Schedule(sink_c_env, 8)
    tx = ("eligible", beats(7, 8))
    m = match(6, 8) if hit else None
    suffix = "match" if hit else "miss"
    empty = await s.edge(ready=True, mshr=m)
    first = await s.edge(tx=tx, ready=True, mshr=m)
    bubble = await s.edge(ready=True, mshr=m)
    last = await s.edge(tx=tx, pos=1, ready=True, mshr=m)
    take = await s.take(task(tx, 0), mshr=m, lane=6 if hit else None)
    read_is(await s.edge(), tx)
    await s.tail()
    s.cover("SELECT-ELIGIBILITY", empty, history="empty", expected="empty_invalid")
    s.cover("SELECT-ELIGIBILITY", bubble, prior=first, history="first_only",
            expected=f"first_only_{suffix}")
    s.cover("SELECT-ELIGIBILITY", take, prior=first, c_pair=(first, last),
            history="registered", expected_slot=0, expected=f"registered_{suffix}")
    s.finish()


@pytest.mark.scenario("S-SC-SELECT-LOCAL")
@pytest.mark.parametrize(
    "history,op",
    [pytest.param(history, op, id=history if op == 2 else f"release-{history}")
     for op, history in product((2, 6), ("low_present", "low_arrives", "high_present",
                                         "high_arrives", "other_group"))],
)
async def test_select_local(sink_c_env, history, op):
    s = Schedule(sink_c_env, 16)
    new = ("reused", beats(op, 8))
    if history.startswith("low"):
        present = history == "low_present"
        queued = await s.fill(2 if present else 1, opcodes=(op,) * 4)
        if present:
            await s.take(queued[0])
        else:
            arrival = ("arrives", beats(op, 1))
            await s.take(queued[0], tx=arrival)
            queued[1] = task(arrival, 1)
        await s.send(new, selected=queued[1])
        queued[0] = task(new, 0)
        focus = await s.take(queued[1 if present else 0])
        await s.take(queued[0 if present else 1])
    elif history.startswith("high"):
        present = history == "high_present"
        queued = await s.fill(4 if present else 3, opcodes=(op,) * 4)
        if present:
            await s.take(queued[2])
        else:
            arrival = ("arrives", beats(op, 3))
            await s.take(queued[2], tx=arrival)
            queued[3] = task(arrival, 3)
        await s.take(queued[0], tx=new)
        queued[2] = task(new, 2)
        focus = await s.take(queued[3 if present else 2])
        await s.drain(queued, (1, 2 if present else 3))
    else:
        queued = await s.fill(4, opcodes=(op,) * 4)
        await s.drain(queued, (2, 0))
        again = ("reused-high", beats(op, 9))
        await s.send(new, selected=queued[3])
        await s.send(again, selected=queued[3])
        queued[0], queued[2] = task(new, 0), task(again, 2)
        _, focus = await s.drain(queued, (3, 1))
        await s.drain(queued, (2, 0))
    s.cover("SELECT-LOCAL", focus, history=history, expected=history)
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-SELECT-GLOBAL")
@pytest.mark.parametrize(
    "history,op",
    [pytest.param(history, op, id=history if op == 2 else f"release-{history}")
     for op, history in product((2, 6), ("reset_three", "low_before_three", "reset_full"))],
)
async def test_select_global(sink_c_env, history, op):
    s = Schedule(sink_c_env, 12)
    if history == "low_before_three":
        seed = ("low-seed", beats(op, 8))
        await s.send(seed)
        await s.take(task(seed, 0))
    queued = await s.fill(4 if history == "reset_full" else 3, opcodes=(op,) * 4)
    if history == "low_before_three":
        focus, *_ = await s.drain(queued, (0, 2, 1))
    else:
        order = (2, 0, 3, 1) if history == "reset_full" else (2, 0, 1)
        accepted = await s.drain(queued, order)
        focus = accepted[-1] if history == "reset_full" else accepted[0]
    s.cover("SELECT-GLOBAL", focus, history=history, expected=history)
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-WAIT-HISTORY")
@pytest.mark.parametrize(
    "kind,extra,op",
    [pytest.param(kind, extra, op, id=f"{prefix}{kind}_{'extra' if extra else 'control'}")
     for op, prefix in ((2, ""), (6, "release-"))
     for kind, extra in product(("local", "global", "empty"), (False, True))],
)
async def test_wait_history(sink_c_env, kind, extra, op):
    """Pair identical UID histories with and without one non-accepting edge."""
    s = Schedule(sink_c_env, 14)
    if kind == "empty":
        seed = ("low-seed", beats(op, 8))
        await s.send(seed)
        await s.take(task(seed, 0))
        if extra:
            focus = await s.edge(ready=True)
        queued = await s.fill(3, opcodes=(op,) * 3, prefer_high=False)
        if not extra:
            focus = s.fills[0][0]
        order = (0, 2, 1)
    else:
        count = 2 if kind == "local" else 3
        order = (0, 1) if kind == "local" else (2, 0, 1)
        queued = await s.fill(count, opcodes=(op,) * count)
        focus = await s.edge(selected=queued[order[0]]) if extra else s.fills[count - 1][0]
    first, *_ = await s.drain(queued, order)
    history = f"{kind}_{'extra' if extra else 'control'}"
    s.cover("WAIT-HISTORY", focus, follow=first, history=history, expected=history)
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-WAIT-HISTORY")
async def test_wait_new_candidate(sink_c_env):
    await _check_wait_new_candidate(sink_c_env, 2)


@pytest.mark.scenario("S-SC-WAIT-HISTORY")
async def test_release_wait_new_candidate(sink_c_env):
    await _check_wait_new_candidate(sink_c_env, 6)


async def _check_wait_new_candidate(sink_c_env, op):
    """Slot 2 may become visible while ready stays low and no task fires."""
    s = Schedule(sink_c_env, 14)
    queued = await s.fill(3, opcodes=(op,) * 3)
    arrival = s.fills[2][0]
    waiting = await s.edge(selected=queued[2])
    s.cover("WAIT-HISTORY", waiting, prior=arrival, history="new_candidate",
            expected="selection_changes_waiting")
    await s.drain(queued, (2, 0, 1))
    await s.tail()
    s.finish()


PROBE = [(op, error, occ, gap) for op, error, occ in product((0, 1, 4, 5), (0, 1), (0, 4))
         for gap in ((False, True) if op & 1 else (False,))]


@pytest.mark.scenario("S-SC-PROBE-PROJECTION")
@pytest.mark.parametrize("op,error,occ,gap", [*PROBE, (2, 0, 0, False)],
                         ids=[*(f"op{o}-err{e}-occ{n}-{'gap' if g else 'adj'}" for o,e,n,g in PROBE),
                              "task-invalid-controls"])
async def test_probe_projection(sink_c_env, op, error, occ, gap):
    s = Schedule(sink_c_env, 14)
    old = await s.fill(occ)
    selected = old.get(2)
    tx = ("response", beats(op, 8, corrupt=error, param=2))
    lo = await s.edge(tx=tx, selected=selected)
    if op == 2:
        s.cover("PROBE-PROJECTION", lo, expected="task_quiet")
        await s.take(task(tx, 0))
    else:
        prefix = f"op{op}_error{error}_occ{occ}"
        s.cover("PROBE-PROJECTION", lo, occupancy=occ, history="first",
                expected=f"{prefix}_{'first' if op & 1 else 'last'}")
        if op & 1:
            if gap:
                invalid = await s.edge(idle_c=IDLE_IMAGE, selected=selected)
                s.cover("PROBE-PROJECTION", invalid, expected="invalid_quiet")
            hi = await s.edge(tx=tx, pos=1, selected=selected)
            s.cover("PROBE-PROJECTION", hi, occupancy=occ, prior=lo, expected=f"{prefix}_last")
        if old:
            await s.drain(old, (2, 0, 3, 1))
    tail = await s.tail()
    if op == 2:
        s.cover("PROBE-PROJECTION", tail, expected="invalid_quiet")
    s.finish()


@pytest.mark.scenario("S-SC-RELEASE-PAIR")
@pytest.mark.parametrize("history", ["occ0-adjacent", "occ0-bubble", "occ4-adjacent", "occ4-bubble", "after-task7"])
async def test_release_pair(sink_c_env, history):
    s = Schedule(sink_c_env, 16)
    occ = 4 if history.startswith("occ4") else 0
    gap = history.endswith("bubble")
    queued = await s.fill(occ)
    selected = queued.get(2)
    if history == "after-task7":
        old_release = ("old-release", beats(5, 6))
        await s.send(old_release)
        ordinary = ("ordinary", beats(7, 7))
        for edge in await s.send(ordinary):
            s.cover("RELEASE-PAIR", edge, expected="task7_quiet")
        await s.take(task(ordinary, 0))
        read_is(await s.edge(), ordinary)
    release = ("release", beats(5, 8))
    first = await s.edge(tx=release, selected=selected)
    s.cover("RELEASE-PAIR", first, expected="first_quiet")
    if gap:
        bubble = await s.edge(idle_c=IDLE_IMAGE, selected=selected)
        s.cover("RELEASE-PAIR", bubble, expected="bubble_quiet")
    last = await s.edge(tx=release, pos=1, selected=selected)
    s.cover("RELEASE-PAIR", last, prior=first, occupancy=occ,
            expected=f"occ{occ}_{'bubble' if gap else 'adjacent'}_dual")
    if queued:
        await s.drain(queued, (2, 0, 3, 1))
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-READ-PIPE")
@pytest.mark.parametrize(
    "history,op",
    [pytest.param(history, op, id=history if op == 3 else f"release-{history}")
     for op, history in product((3, 7), ("adjacent", "gap", "interleaved-even"))],
)
async def test_read_pipe(sink_c_env, history, op):
    s = Schedule(sink_c_env, 18)
    x, a, b = ((name, beats(op, n)) for n, name in enumerate(("X", "A", "B"), 6))
    x_pair = await s.send(x)
    x_take = await s.take(task(x, 0))
    read_is(await s.edge(), x)
    a_pair = await s.send(a)
    b_pair = await s.send(b, selected=task(a, 0))
    if history == "interleaved-even":
        even = ("even", beats(op - 1, 9))
        await s.send(even, selected=task(a, 0))
    a_take = await s.take(task(a, 0))
    read_is(a_take, x)
    if history == "gap":
        read_is(await s.edge(selected=task(b, 1)), a)
    elif history == "interleaved-even":
        read_is(await s.take(task(even, 2)), a)
    b_take = await s.take(task(b, 1))
    if history in ("adjacent", "gap"):
        read_is(b_take, a)
    read_is(await s.edge(ready=True), b)
    await s.tail()
    if history == "gap":
        s.cover("READ-PIPE", a_take, c_pair=a_pair, history="hold", expected="holds_across_gap")
        s.cover("READ-PIPE", b_take, c_pair=b_pair, other_c_pair=a_pair,
                prior=a_take, history="prior_data", expected="updates_on_e1")
    else:
        s.cover("READ-PIPE", a_take, c_pair=a_pair, other_c_pair=x_pair,
                prior=x_take, history="prior_data", expected="updates_on_e1")
        s.cover("READ-PIPE", b_take, c_pair=b_pair, other_c_pair=a_pair,
                history="interleaved_even" if history == "interleaved-even" else "adjacent",
                expected="after_even" if history == "interleaved-even" else "adjacent_distinct")
    s.finish()


@pytest.mark.scenario("S-SC-FREE-FULL")
@pytest.mark.parametrize("op", [2, 3, 7], ids=["no-data", "data-3", "data-7"])
async def test_free_full(sink_c_env, op):
    s = Schedule(sink_c_env, 16)
    old = await s.fill(4, opcodes=(2, 2, op, 2))
    incoming = ("incoming", beats(6, 8))
    release = await s.take(old[2], tx=incoming, accept=False)
    data = op != 2
    after = await s.edge(tx=incoming, accept=not data, selected=old[0])
    after_two = await s.edge(tx=incoming if data else None, selected=old[0])
    ready = (release.pre.c_ready, release.post.c_ready, after.pre.c_ready, after.post.c_ready)
    assert ready == ((0, 0, 0, 1) if data else (0, 1, 1, 0))
    assert (release.pre.accepts_c, after.pre.accepts_c, after_two.pre.accepts_c) == (False, not data, data)
    await s.drain(old, (0, 3, 1))
    await s.take(task(incoming, 2))
    await s.tail()
    s.cover("FREE-FULL", release, occupancy=4, expected="data_accept_e2" if data else "no_data_accept_e1")
    s.finish()


@pytest.mark.scenario("S-SC-FREE-OTHER")
async def test_free_other(sink_c_env):
    await _check_free_other(sink_c_env, 3)


@pytest.mark.scenario("S-SC-FREE-OTHER")
async def test_release_data_free_other(sink_c_env):
    await _check_free_other(sink_c_env, 7)


async def _check_free_other(sink_c_env, op):
    s = Schedule(sink_c_env, 9)
    old, new = ("old", beats(op, 8)), ("new", beats(op, 9))
    await s.send(old)
    lo = await s.take(task(old, 0), tx=new)
    hi = await s.edge(tx=new, pos=1)
    read_is(hi, old)
    take = await s.take(task(new, 1))
    read_is(await s.edge(ready=True), new)
    await s.tail()
    s.cover("FREE-OTHER", lo, follow=take, c_pair=(lo, hi), expected_slot=1,
            history="other", expected="other_slot_data")
    s.finish()


@pytest.mark.scenario("S-SC-FREE-REUSE")
@pytest.mark.parametrize("delayed", [False, True], ids=["adjacent", "delayed"])
async def test_free_reuse(sink_c_env, delayed):
    s = Schedule(sink_c_env, 16)
    old = await s.fill(4)
    new = ("new", beats(3, 8))
    if delayed:
        release = await s.take(old[2], idle_c=new[1][0])
        await s.edge(selected=old[0], idle_c=new[1][0])
    else:
        await s.edge(tx=new, accept=False, selected=old[2])
        release = await s.take(old[2], tx=new, accept=False)
    assert (release.pre.c_ready, release.post.c_ready) == (0, 1)
    assert not release.pre.accepts_c
    pair = await s.send(new, selected=old[0])
    await s.drain(old, (0, 3, 1))
    take = await s.take(task(new, 2))
    await s.tail(read_due=True)
    history = "delayed" if delayed else "adjacent"
    s.cover("FREE-REUSE", release, follow=take, c_pair=pair, expected_slot=2, occupancy=4,
            history=history, expected=f"{history}_same_slot_data")
    s.finish()


@pytest.mark.scenario("S-SC-FREE-REUSE")
@pytest.mark.parametrize(
    "sink_c_env,delay,bubble",
    [(True, 1, False), (True, 2, False), (True, 1, True)],
    indirect=["sink_c_env"],
    ids=["adjacent", "delayed", "adjacent-pair-bubble"],
)
async def test_paired_release_same_slot(sink_c_env, delay, bubble):
    """Compare physical data and validity on independently scheduled ReleaseData."""
    s = Schedule(sink_c_env, 16)
    old = await s.fill(4, opcodes=(6, 6, 6, 6))
    new = ("paired-reuse", beats(7, 8))
    low, high = (beat.data for beat in new[1])
    if delay == 1:
        await s.edge(tx=new, accept=False, selected=old[2])
        release = await s.take(old[2], tx=new, accept=False)
    else:
        release = await s.take(old[2], idle_c=new[1][0])
        parked = await s.edge(selected=old[0], idle_c=new[1][0])
        assert parked.slot2_pre.clear_slot == 2
        assert parked.slot2_post.clear_slot is None
        assert not parked.slot2_post.descriptor_valid

    assert (release.pre.c_ready, release.post.c_ready) == (0, 1)
    assert not release.pre.accepts_c
    assert release.slot2_pre.descriptor_valid
    assert not release.slot2_post.descriptor_valid
    assert release.slot2_post.clear_slot == 2

    first = await s.edge(tx=new, selected=old[0])
    assert first.cycle == release.cycle + delay
    assert first.pre.accepts_c
    assert first.slot2_pre.clear_slot == (2 if delay == 1 else None)
    assert first.slot2_post.clear_slot is None
    assert first.slot2_post.data == (low, first.slot2_pre.data[1])
    assert first.slot2_post.valid == (delay == 2, False)
    assert not first.slot2_pre.descriptor_valid
    assert not first.slot2_post.descriptor_valid

    gap = None
    if bubble:
        gap = await s.edge(selected=old[0], idle_c=IDLE_IMAGE)
        assert not gap.pre.accepts_c
        assert gap.slot2_post.data == first.slot2_post.data
        assert gap.slot2_post.valid == first.slot2_post.valid
        assert not gap.slot2_post.descriptor_valid

    last = await s.edge(tx=new, pos=1, selected=old[0])
    assert last.pre.accepts_c
    assert not last.slot2_pre.descriptor_valid
    assert last.slot2_post.data == (low, high)
    assert last.slot2_post.valid == (delay == 2, True)
    assert last.slot2_post.descriptor_valid
    assert last.post.c_ready == 0  # All four slots hold descriptors again.

    await s.drain(old, (0, 3, 1))
    handoff = await s.take(task(new, 2))
    assert handoff.slot2_pre.descriptor_valid and not handoff.slot2_post.descriptor_valid
    read = await s.edge(ready=True)
    read_is(read, new)
    assert read.slot2_post.valid == (False, False)
    await s.tail()
    if not bubble:
        history = "adjacent" if delay == 1 else "delayed"
        s.cover("FREE-REUSE", release, follow=handoff, c_pair=(first, last), expected_slot=2,
                occupancy=4, history=history, expected=f"{history}_same_slot_data")
    s.finish()

    for label, edge in (("old-release", release), ("first", first), ("gap", gap), ("last", last),
                        ("new-handoff", handoff), ("new-read", read)):
        if edge is not None:
            print(f"slot2 {label} E{edge.cycle} N-={edge.slot2_pre!r} N+={edge.slot2_post!r}")


@pytest.mark.scenario("S-SC-REFILL-LIVE")
@pytest.mark.parametrize("hit_at_fire", [True, False], ids=["miss-to-lane0", "lane0-to-miss"])
async def test_refill_live(sink_c_env, hit_at_fire):
    s = Schedule(sink_c_env, 9)
    tx = ("live", beats(7, 8))
    selected = task(tx, 0)
    row = match(0, 8)
    initial = None if hit_at_fire else row
    first = await s.edge(tx=tx, mshr=initial)
    last = await s.edge(tx=tx, pos=1, mshr=initial)
    prior = await s.edge(selected=selected, mshr=initial)
    matched = await s.edge(selected=selected, mshr=row) if hit_at_fire else prior
    fire = await s.take(selected, mshr=row if hit_at_fire else None,
                        lane=0 if hit_at_fire else None, post_mshr=match(11, 8))
    read_is(await s.edge(), tx)
    await s.tail()
    s.cover("REFILL-LIVE", matched, expected="matched_wait_no_write")
    s.cover("REFILL-LIVE", fire, prior=prior, c_pair=(first, last),
            expected="miss_to_lane0_latched" if hit_at_fire else "lane0_to_miss_latched")
    s.finish()


REFILL_CONTROLS = {
    "zero": {}, "non7": {}, "valid": {"valid": 0}, "block": {"block_refill": 0},
    "set": {"set": 0x109}, "tag": {"tag": 0x124},
}


@pytest.mark.scenario("S-SC-REFILL-QUAL")
@pytest.mark.parametrize("route", [*range(16), *REFILL_CONTROLS],
                         ids=[*(f"lane{lane}" for lane in range(16)), *REFILL_CONTROLS])
async def test_refill_qual(sink_c_env, route):
    s = Schedule(sink_c_env, 7)
    tx = ("qualified", beats(3 if route == "non7" else 7, 8))
    pair = await s.send(tx)
    if isinstance(route, int):
        m, lane, expected = match(route, 8), route, f"lane{route}"
    else:
        m = None if route == "zero" else replace(match(15, 8), **REFILL_CONTROLS[route])
        lane, expected = None, f"{route}_no_write"
    fire = await s.take(task(tx, 0), mshr=m, lane=lane)
    read_is(await s.edge(), tx)
    await s.tail()
    s.cover("REFILL-QUAL", fire, c_pair=pair, history="zero" if route == "zero" else None,
            expected=expected)
    s.finish()


@pytest.mark.scenario("S-SC-REFILL-STREAM")
async def test_refill_stream(sink_c_env):
    s = Schedule(sink_c_env, 10)
    a, b = ("stream-a", beats(7, 8)), ("stream-b", beats(7, 9))
    first = await s.send(a)
    second = await s.send(b, selected=task(a, 0))
    fire = await s.take(task(a, 0), mshr=match(3, 8), lane=3)
    read_is(await s.take(task(b, 1), mshr=match(12, 9), lane=12), a)
    read_is(await s.edge(ready=True), b)
    await s.tail()
    s.cover("REFILL-STREAM", fire, c_pair=first, other_c_pair=second,
            expected="adjacent_writes_then_clear")
    s.finish()


@pytest.mark.scenario("S-SC-REFILL-STREAM")
async def test_refill_stream_equal_payload(sink_c_env):
    """Adjacent writes carry separate identities even when the data is equal."""
    s = Schedule(sink_c_env, 10)
    low, high = (1 << 255) | 0x31, (1 << 247) | 0xA2
    a = ("equal-a", tuple(replace(beat, data=data)
                          for beat, data in zip(beats(7, 8), (low, high), strict=True)))
    b = ("equal-b", tuple(replace(beat, data=data)
                          for beat, data in zip(beats(7, 9), (low, high), strict=True)))
    await s.send(a)
    await s.send(b, selected=task(a, 0))
    first = await s.take(task(a, 0), mshr=match(3, 8), lane=3)
    second = await s.take(task(b, 1), mshr=match(12, 9), lane=12)
    read_is(second, a)
    after = await s.edge(ready=True)
    read_is(after, b)
    expected_word = (high << 256) | low
    for edge, lane in ((first, 3), (second, 12)):
        assert edge.post.refill_write == (lane, expected_word)
    assert after.post.refill_write is None
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-RESET-QUEUE")
@pytest.mark.parametrize(
    "history,op",
    [pytest.param("idle", 2, id="idle"), pytest.param("queued", 2, id="queued"),
     pytest.param("queued", 6, id="release-queued")],
)
async def test_reset_queue(sink_c_env, history, op):
    s = Schedule(sink_c_env, 16)
    if history == "queued":
        seed = ("low-seed", beats(op, 8))
        await s.send(seed)
        await s.take(task(seed, 0))
        await s.fill(4, opcodes=(op,) * 4, prefer_high=False)
        focus = s.fills[3][-1]
    else:
        focus = await s.edge()
    reset = await s.reset()
    queued = {}
    for slot in range(4):
        tx = (f"fresh-{slot}", beats(6, 12 + slot, source=0x20 + slot))
        await s.send(tx, selected=queued.get(2 if slot == 3 else 0))
        queued[slot] = task(tx, slot)
    *_, last = await s.drain(queued, (2, 0, 3, 1))
    await s.tail()
    s.cover("RESET-QUEUE", focus, follow=last, async_reset=reset.pre,
            history=history, expected=f"{history}_recovered")
    s.finish()


@pytest.mark.scenario("S-SC-RESET-HALF")
@pytest.mark.parametrize("op,history", [(3, "task_half"), (5, "release_half"), (7, "task_half")],
                         ids=["task", "release", "release-data"])
async def test_reset_half(sink_c_env, op, history):
    s = Schedule(sink_c_env, 8)
    old = ("before-reset", beats(op, 8))
    new = ("after-reset", beats(op, 9, source=0x28))
    prior = await s.edge(tx=old)
    focus = await s.edge(idle_c=IDLE_IMAGE)
    reset = await s.reset()
    pair = await s.send(new)
    if op in (3, 7):
        follow = await s.take(task(new, 0))
        read_is(await s.edge(), new)
    else:
        follow = pair[-1]
    await s.tail()
    s.cover("RESET-HALF", focus, prior=prior, follow=follow, c_pair=pair, async_reset=reset.pre,
            history=history, expected=f"{history}_recovered")
    s.finish()


@pytest.mark.scenario("S-SC-RESET-INFLIGHT")
@pytest.mark.parametrize("hit", [False, True], ids=["miss", "hit"])
async def test_reset_inflight(sink_c_env, hit):
    s = Schedule(sink_c_env, 11)
    old = ("before-reset", beats(7, 8))
    new = ("after-reset", beats(7, 9, source=0x28))
    await s.send(old)
    focus = await s.take(task(old, 0), mshr=match(4, 8), lane=4)
    reset = await s.reset()
    pair = await s.send(new)
    follow = await s.take(task(new, 0), mshr=match(13, 9) if hit else None, lane=13 if hit else None)
    read_is(await s.edge(), new)
    await s.tail()
    s.cover("RESET-INFLIGHT", focus, follow=follow, c_pair=pair, async_reset=reset.pre,
            history="inflight", expected="inflight_recovered_hit" if hit else "inflight_recovered_miss")
    s.finish()


@pytest.mark.scenario("S-SC-FORM-HANDOFF")
@pytest.mark.parametrize("path", ["op2", "op3", "op7", "bypass-idle", "other-slot", "other-slot-paired"])
async def test_form_handoff(sink_c_env, path):
    s = Schedule(sink_c_env, 12)
    if path == "bypass-idle":
        idle = await s.edge(idle_c=IDLE_IMAGE, ready=True)
        s.cover("FORM-HANDOFF", idle, expected="no_accept_quiet")
        for op in (0, 1, 4, 5):
            tx = (f"bypass-{op}", beats(op, 8 + op))
            for pos in range(len(tx[1])):
                edge = await s.edge(tx=tx, pos=pos, ready=True)
                s.cover("FORM-HANDOFF", edge, expected="bypass_quiet")
    elif path == "other-slot":
        old = ("old", beats(6, 8))
        new = ("new", beats(2, 9))
        await s.send(old)
        concurrent = await s.take(task(old, 0), tx=new)
        handoff = await s.take(task(new, 1))
        s.cover("FORM-HANDOFF", concurrent, follow=handoff, expected="other_slot_handoff")
    elif path == "other-slot-paired":
        old = ("old", beats(6, 8))
        new = ("new-pair", beats(3, 9))
        old_task = task(old, 0)
        await s.send(old)
        first = await s.edge(tx=new, selected=old_task)
        concurrent = await s.take(old_task, tx=new, pos=1)
        handoff = await s.take(task(new, 1))
        read_is(await s.edge(), new)
        s.cover("FORM-HANDOFF", concurrent, prior=first, follow=handoff,
                expected="other_slot_handoff")
    else:
        op = int(path[-1])
        tx = (path, beats(op, 8))
        ingress = await s.send(tx)
        handoff = await s.take(task(tx, 0))
        if op & 1:
            s.cover("FORM-HANDOFF", ingress[0], history="first", expected="first_quiet")
        s.cover("FORM-HANDOFF", ingress[-1], prior=ingress[0] if op & 1 else None,
                follow=handoff, expected=f"op{op}_registered")
    await s.tail(read_due=path in ("op3", "op7"))
    s.finish()


FIELDS = [(op, error) for op, error in product((2, 3, 6, 7), (0, 1)) if (op, error) != (6, 0)]
PROJECTION = {
    "zero": (0, 0, 0, 0),
    "max": (0xFFFFFFFFFFFF, 0x3FFFFFFF, 0x3FF, 0x3F),
    "mixed": (0x48D5540, 0x123, 0x155, 0),
    "mixed-bit6-clear": (0x48D5500, 0x123, 0x155, 0),
}


@pytest.mark.scenario("S-SC-FIELDS-PROJECTION")
@pytest.mark.parametrize("variant", [*FIELDS, *PROJECTION, "address-change"],
                         ids=[*(f"op{op}-err{err}" for op, err in FIELDS), *PROJECTION, "address-change"])
async def test_fields_projection(sink_c_env, variant):
    s = Schedule(sink_c_env, 9)
    if isinstance(variant, tuple):
        op, error = variant
        tx = ("fields", beats(op, 8, corrupt=error, param=2, size=6 if op & 1 else 5))
        history, expected = "", f"op{op}_error{error}"
    elif variant == "address-change":
        tx = ("fields", beats(7, 8, corrupt=1))
        history, expected = "address_change", "latched_address"
    else:
        address, *_ = PROJECTION[variant]
        tx = ("fields", beats(6, 8, address=address))
        history = "mixed" if variant.startswith("mixed") else variant
        expected = f"projection_{history}"
    ingress = await s.send(tx)
    t = task(tx, 0)
    if variant == "address-change":
        # Change the live C key, source and size on the accepting edge.
        other = ("different-live-C", beats(2, 9, param=0, size=5))
        handoff = await s.take(t, tx=other)
        assert (handoff.pre.task("size"), handoff.pre.c("size")) == (6, 5)
        other_handoff = await s.take(task(other, 1))
        assert other_handoff.pre.task("size") == 5
    else:
        handoff = await s.take(t)
    if isinstance(variant, str) and variant in PROJECTION:
        assert tuple(handoff.pre.task(name) for name in ("tag", "set", "off")) == PROJECTION[variant][1:]
    s.cover("FIELDS-PROJECTION", handoff, prior=ingress[-1], expected_slot=0,
            c_pair=ingress if len(ingress) == 2 else None, history=history, expected=expected)
    await s.tail(read_due=len(ingress) == 2 and variant != "address-change")
    s.finish()
