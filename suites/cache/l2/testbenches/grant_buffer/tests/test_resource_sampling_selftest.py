"""Audit the resource sampler with event prefixes from existing native histories."""

from collections import Counter, deque
from dataclasses import dataclass, replace

import pytest

from . import test_grant_histories as histories
from . import test_scenario_templates as scenarios
from suites.cache.l2.testbenches.grant_buffer.checker import GrantBufferChecker
from suites.cache.l2.testbenches.grant_buffer.coverage import GrantBufferCoverage
from suites.cache.l2.testbenches.grant_buffer.transactions import Opcode

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


@dataclass(frozen=True)
class Sample:
    counts: tuple
    pipes: tuple
    feedback: tuple
    points: tuple


def _record(monkeypatch):
    """Keep the checked monitor stream separate from the resource hook and its output."""
    edges, samples = [], []
    check = GrantBufferChecker.check_inputs
    resources = GrantBufferCoverage.observe_resources

    def checked(checker, intent, sample):
        check(checker, intent, sample)
        # Valid-only ingress. check_inputs compared valid and all active task fields.
        edges.append((intent.task, sample.observation, sample.pipes))

    def observed(coverage, **kwargs):
        assert len(edges) == len(samples) + 1
        group = coverage.groups["G-RESOURCE"]
        emit = type(group).sample
        points = []

        def tapped(runtime, row, *args, **options):
            if runtime is group:
                points.extend((key, value) for key, value in row.items()
                              if row.get("present_" + key))
            return emit(runtime, row, *args, **options)

        with monkeypatch.context() as patch:
            patch.setattr(type(group), "sample", tapped)
            resources(coverage, **kwargs)
        feedback = tuple(kwargs[k] for k in ("block_a", "block_c", "block_mshr"))
        samples.append(Sample(kwargs["occupancies"], kwargs["pipes"], feedback, tuple(points)))

    monkeypatch.setattr(GrantBufferChecker, "check_inputs", checked)
    monkeypatch.setattr(GrantBufferCoverage, "observe_resources", observed)
    return edges, samples


def _expected(counts, pipes, feedback):
    """Verification spec neighbor table, including the other two isolation limits."""
    points = [(name, "blocked" if bit else "open")
              for name, bit in zip(("block_a", "block_c", "block_mshr"), feedback, strict=True)]
    active = [channel for valid, channel in pipes if valid]
    # These histories use single-class A or C. A reserves all three resources.
    assert all(channel in (1, 4) for channel in active)
    d, e, h = counts
    d += len(active)
    e += active.count(1)
    h += active.count(1)
    for mode, de_limit, h_limit in (("ordinary", 16, 10), ("mshr", 15, 9)):
        for queue, total, limit, isolated in (
            ("d", d, de_limit, e < de_limit and h < h_limit),
            ("e", e, de_limit, d < de_limit and h < h_limit),
            ("h", h, h_limit, d < de_limit and e < de_limit),
        ):
            if isolated and limit - 1 <= total <= limit + 1:
                points.append((f"{mode}_{queue}", ("below", "equal", "above")[total - limit + 1]))
    for i, (valid, channel) in enumerate(pipes, 1):
        if len(active) == int(valid) and channel in (1, 4):
            label = {1: "bit0", 4: "bit2"}[channel] if valid else "invalid"
            points.append((f"stage{i}", label))
    return Sample(counts, pipes, feedback, tuple(points))


def _prefixes(edges):
    pending = deque()
    grants = set()
    sinks = {}
    tail = None
    h = 0
    for cycle, (task, obs, pipes) in enumerate(edges):
        assert obs.cycle == cycle
        slots = sum(slot.valid for slot in obs.slots)
        assert slots == len(grants)
        a, _, c, mshr = obs.feedback
        yield _expected((len(pending), slots, h), pipes, (a, c, mshr))

        if obs.e_fire:
            assert obs.slots[obs.e_sink].valid
            grants.remove(sinks.pop(obs.e_sink))
        if obs.d_fire:
            item = tail if tail is not None else pending.popleft()
            assert (obs.d.opcode, obs.d.source) == (item.response.opcode, item.response.source)
            if tail is not None:
                tail = None
            else:
                if obs.d.opcode in (Opcode.GRANT, Opcode.GRANT_DATA):
                    assert item.uid in grants and obs.d.sink not in sinks
                    sinks[obs.d.sink] = item.uid
                if obs.d.opcode in (Opcode.GRANT_DATA, Opcode.ACCESS_ACK_DATA):
                    tail = item
        if task is not None:
            assert task.merge is None
            if task.from_local_prefetch:
                assert task.response.opcode == Opcode.HINT_ACK
                h += 1
            else:
                pending.append(task)
                if task.response.opcode in (Opcode.GRANT, Opcode.GRANT_DATA):
                    grants.add(task.uid)
        h -= int(obs.h_fire)
        assert h >= 0
    assert not (pending or grants or sinks or tail or h)


def _compare(expected, actual):
    for cycle, (want, got) in enumerate(zip(expected, actual, strict=True)):
        for field in ("counts", "pipes", "feedback", "points"):
            lhs, rhs = getattr(want, field), getattr(got, field)
            if field == "points":
                lhs, rhs = Counter(lhs), Counter(rhs)
            if lhs != rhs:
                raise AssertionError(f"cycle {cycle} {field} expected {lhs} observed {rhs}")


def _reject(expected, samples, cycle, **change):
    # Change one observation offline. Never call the sampler with a changed value.
    altered = samples.copy()
    altered[cycle] = replace(samples[cycle], **change)
    field, = change
    with pytest.raises(AssertionError, match=rf"^cycle {cycle} {field} ") as error:
        _compare(expected, altered)
    print("resource control", error.value)


@pytest.mark.parametrize("history", ["release", "ack", "exchange", "bypass"])
async def test_resource_prefix(grant_buffer_env, monkeypatch, history):
    edges, samples = _record(monkeypatch)
    if history == "release":
        await histories.test_release_ack_d_boundary(grant_buffer_env)
    elif history == "ack":
        await histories.test_two_pending_acks_isolate_e_pressure(grant_buffer_env)
    elif history == "exchange":
        await histories.test_reply_exchange_across_grant_ack(grant_buffer_env, accept_d=True)
    else:
        await scenarios.test_prefetch_h_event_flow(grant_buffer_env)

    expected = list(_prefixes(edges))
    _compare(expected, samples)
    print("resource prefix", history, len(samples), "checked")
    if history == "release":
        # 68 refill edges, then replay starting at 1668. First drain at 1768.
        i = 68 + 1768 - 1668
        assert edges[i][1].d_fire and samples[i].counts == (16, 0, 0)
        assert samples[i + 1].counts == (15, 0, 0)
        _reject(expected, samples, i, counts=samples[i + 1].counts)
        _reject(expected, samples, i, points=samples[i + 1].points)
        _reject(expected, samples, i, points=samples[i].points + (("ordinary_d", "equal"),))
        _reject(expected, samples, 70, pipes=samples[69].pipes)
    elif history == "ack":
        assert edges[18][1].e_fire and samples[18].counts == (14, 16, 0)
        assert samples[19].counts == (14, 15, 0)
        _reject(expected, samples, 18, counts=samples[19].counts)
        _reject(expected, samples, 18, points=samples[19].points)
    elif history == "exchange":
        # The second beat fires at 4. The queued ReleaseAck still owns one D entry.
        assert edges[4][1].d_fire and edges[4][1].h_fire
        assert samples[4].counts == samples[5].counts == (1, 1, 1)
        _reject(expected, samples, 5, counts=(0, 1, 1))
    else:
        assert edges[1][1].h_fire and edges[3][1].h_fire
        assert [s.counts[2] for s in samples[:6]] == [0, 0, 0, 1, 1, 0]
        _reject(expected, samples, 2, counts=samples[3].counts)
        _reject(expected, samples, 4, counts=samples[5].counts)


@pytest.mark.parametrize("depth", [14, 15])
async def test_tail_capacity_faults(grant_buffer_env, monkeypatch, depth):
    """Audit every real sample, then flip one feedback bit on offline copies."""
    edges, samples = _record(monkeypatch)
    early, delayed = await histories._tail_pair(grant_buffer_env, depth)
    _compare(list(_prefixes(edges)), samples)
    rejected = 0
    for index, edge in enumerate(delayed):
        assert samples[edge.cycle].counts == (depth, 0, 0)
        assert samples[early[index].cycle].counts == (depth, 0, 0)
        for bit, name in ((0, "A"), (2, "C"), (3, "MSHR")):
            changed = list(edge.feedback)
            changed[bit] = not changed[bit]
            faulty = delayed.copy()
            faulty[index] = replace(edge, feedback=tuple(changed))
            reason = "changed" if depth == 15 and name == "MSHR" else "blocked"
            with pytest.raises(AssertionError, match=rf"^{name} {reason} at {edge.cycle}"):
                histories._check_tail_capacity(depth, early, faulty)
            rejected += 1
    assert rejected == 18
    if depth == 15:
        # A consistent alternative at equality is outside this oracle's scope.
        def invert_equality(window):
            return [replace(e, feedback=(*e.feedback[:3], not e.feedback[3])) for e in window]

        histories._check_tail_capacity(depth, invert_equality(early), invert_equality(delayed))
    print(f"FIFO={depth} checked={len(samples)} rejected={rejected} "
          f"alternative_equality_checked={depth == 15}")


@pytest.mark.parametrize("delay", [1, 2], ids=["same", "next"])
async def test_first_ack_sampling(grant_buffer_env, monkeypatch, delay):
    """Reject charging either fire to the wrong prefix on a copy of the sample."""
    edges, samples = _record(monkeypatch)
    await histories.test_first_ack_across_second_grant(grant_buffer_env, delay)
    expected = list(_prefixes(edges))
    _compare(expected, samples)
    assert [s.counts for s in samples[14:19]] == [
        (14, 14, 0), (13, 14, 0), (12, 12 + delay, 0), (12, 13, 0), (12, 12, 0),
    ]
    assert edges[15][1].d_fire and edges[14 + delay][1].e_fire
    assert edges[17][1].e_fire
    # Miss the second D, or move E across the snapshot. Only E=14 is a neighbor.
    _reject(expected, samples, 16, counts=(13, 12 + delay, 0))
    _reject(expected, samples, 16, counts=(12, 15 - delay, 0))
    alternate = samples[17 if delay == 2 else 15]
    _reject(expected, samples, 16, points=alternate.points)
    print(f"first E delay={delay} checked={len(samples)} rejected=3")
