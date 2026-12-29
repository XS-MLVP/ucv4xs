"""Replay the cold refill subset from the bound external producer history."""

from collections import Counter
from dataclasses import replace
from types import MappingProxyType

import pytest

from suites.cache.l2.testbenches.directory.env.cold_refill_source import load_cold_installs
from suites.cache.l2.testbenches.directory.transactions import ColdRefill, Metadata, Read


_ANCHORS = {1023: (512, 513), 1022: (513, 513), 992: (513, 512)}


@pytest.fixture(scope="module")
def cold_installs():
    return load_cold_installs()


@pytest.mark.scenario("S-RESP-REFILL", "S-REPLACE-UPDATE", "S-WRITE-PAIR")
@pytest.mark.uncertain(
    reason="The cold leaf history checks only the reviewed candidate and PSEL transitions. "
           "General replacement words, origin payload, priority, saturation and parent integration remain open.",
    reference="operator_inputs/directory-refill-187-20261222/review.md",
)
async def test_cold_refill_psel_history(directory_env, cold_installs):
    for install in cold_installs:
        # Way 3 has a different invalid tag. A wide metadata write would turn
        # this miss into a hit if it touched a way other than the cold target.
        await directory_env.initialize_set(install.refill.set_index, {3: (0x12345, Metadata())})
    neighbors = [(Read(920, 0xA123), Metadata(state=1, alias=2)),
                 (Read(921, 0xB456), Metadata(state=3, accessed=1))]
    for read, meta in neighbors:
        await directory_env.initialize_set(read.set_index, {5: (read.tag, meta)})
        prior = await directory_env.offer(read)
        await directory_env.finish()
        assert directory_env.response(prior.accepted_uid).payload["way"] == 5

    counters = {}
    for install in cold_installs:
        checked, old, new = await directory_env.replay_cold_refill(install)
        assert checked.payload["way"] == 0
        assert checked.payload["meta"] == vars(install.meta)
        counters[install.refill.set_index] = old, new

        unselected = await directory_env.offer(Read(install.refill.set_index, 0x12345))
        neighbor_offers = [await directory_env.offer(read) for read, _ in neighbors]
        await directory_env.finish()
        assert not directory_env.response(unselected.accepted_uid).payload["hit"]
        for offer, (_, meta) in zip(neighbor_offers, neighbors, strict=True):
            result = directory_env.response(offer.accepted_uid).payload
            assert result["way"] == 5 and result["meta"] == vars(meta)

    assert Counter(new - old for old, new in counters.values()) == {-1: 3, 0: 90, 1: 3}
    assert {s: counters[s] for s in _ANCHORS} == _ANCHORS
    assert counters[cold_installs[-1].refill.set_index][1] == 512
    print("013: 96 checked PSEL transitions, 3 increment, 3 decrement, 90 hold")


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(("fault", "message"), [
    ("id", "replacement id mismatch"),
    ("missing", "missing replacement response"),
    ("duplicate_on_hold", "unexpected replacement valid"),
    ("early_hold_end", "replacement hold timing mismatch"),
    ("wrong_context", "Observed MSHR0 frame differs"),
], ids=["wrong-id", "missing", "duplicate-on-hold", "early-hold-end", "wrong-context"])
async def test_cold_refill_checker_rejects_wrong_feedback(directory_env, cold_installs, fault, message):
    install = cold_installs[0]
    await directory_env.initialize_set(install.refill.set_index, {})
    previous = None
    accept, pending, _ = install.mshr0
    if fault == "wrong_context":
        assert accept.req_timer != pending.req_timer

    def inject(sample):
        nonlocal previous
        if fault == "wrong_context" and sample.mshr0 == pending:
            return replace(sample, mshr0=accept)
        actual = sample.replacement
        if actual is not None:
            previous = actual
            if fault == "id":
                return replace(sample, replacement=MappingProxyType(dict(actual) | {"id": 1}))
            if fault == "missing":
                return replace(sample, replacement=None, edge=replace(sample.edge, replacement_valid=False))
        elif previous is not None and fault == "duplicate_on_hold":
            return replace(sample, replacement=previous, edge=replace(sample.edge, replacement_valid=True))
        elif previous is not None and fault == "early_hold_end":
            return replace(sample, replacement_hold=False)
        return sample

    directory_env.set_selftest_filter(inject)
    with pytest.raises(AssertionError, match=message):
        await directory_env.replay_cold_refill(install)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("args", [(1023, 8263, 1), (1023, 8262, 0), (927, 8263, 0)])
def test_cold_refill_rejects_unreviewed_request(args):
    with pytest.raises(ValueError, match="reviewed reverse address and MSHR0"):
        ColdRefill(*args)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_cold_refill_rejects_non_cold_mshr0(cold_installs):
    install = cold_installs[0]
    accept, pending, write = install.mshr0
    for wrong in (replace(pending, block=1), replace(pending, hit=1),
                  replace(pending, set_index=cold_installs[1].refill.set_index)):
        with pytest.raises(ValueError, match="same-target, nonblocking miss MSHR0"):
            replace(install, mshr0=(accept, wrong, write))


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("trial", ["cross", "data0", "data1"])
@pytest.mark.parametrize("ordinal", [0, 1])
def test_additional_parent_cold_source_audit(trial, ordinal):
    """Check that the original producer window and its leaf bindings agree."""
    from suites.cache.l2.testbenches.directory.env.cold_refill_source import load_parent_cold_window

    window = load_parent_cold_window(trial, ordinal, trace=True)
    assert window.install.refill.req_source == (2 if trial == "cross" else 3)


@pytest.fixture(scope="module")
def additional_parent_cold():
    from suites.cache.l2.testbenches.directory.env.cold_refill_source import load_parent_cold_window

    cross = tuple(load_parent_cold_window("cross", ordinal) for ordinal in (0, 1))
    clean = tuple(load_parent_cold_window("data0", ordinal) for ordinal in (0, 1))
    marked = tuple(load_parent_cold_window("data1", ordinal) for ordinal in (0, 1))
    assert clean == marked
    return {"cross": cross, "same_set": clean}


@pytest.mark.scenario("S-RESP-REFILL", "S-WRITE-PAIR")
@pytest.mark.uncertain(
    reason="The observed allocation is checked against the independent invalid-way set. "
           "Priority within that set, the new PSEL domain and parent integration remain open.",
    reference="operator_inputs/directory-parents-20261222/review.md",
)
@pytest.mark.parametrize("history", ["cross", "same_set"])
async def test_additional_parent_cold_replay(directory_env, additional_parent_cold, history):
    first, second = additional_parent_cold[history]
    first_read = Read(first.install.refill.set_index, first.install.refill.tag)
    second_read = Read(second.install.refill.set_index, second.install.refill.tag)

    await directory_env.initialize_set(first_read.set_index, {})
    first_result = await directory_env.replay_parent_cold(first)
    assert first_result.payload["meta"] == vars(first.release_meta)
    if second.neighbor is not None:
        # Re-establish the parent prestate from its independently sampled
        # write inputs. The first leaf's free selection need not equal it.
        await directory_env.reset()
        neighbor = second.neighbor
        await directory_env.initialize_set(second_read.set_index, {
            neighbor.way: (neighbor.tag, second.neighbor_meta),
        })
        preserved_way, preserved_meta = neighbor.way, second.neighbor_meta
    else:
        await directory_env.initialize_set(second_read.set_index, {})
        preserved_way, preserved_meta = first_result.payload["way"], first.release_meta

    neighbor_before = await directory_env.offer(first_read)
    await directory_env.finish()
    assert directory_env.response(neighbor_before.accepted_uid).payload["meta"] == vars(preserved_meta)
    result = await directory_env.replay_parent_cold(second)
    assert result.payload["meta"] == vars(second.release_meta)

    target = await directory_env.offer(second_read)
    neighbor_after = await directory_env.offer(first_read)
    await directory_env.finish()
    assert directory_env.response(target.accepted_uid).payload["way"] == result.payload["way"]
    preserved = directory_env.response(neighbor_after.accepted_uid).payload
    assert preserved["way"] == preserved_way and preserved["meta"] == vars(preserved_meta)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(("fault", "message"), [
    ("live_way", "was not an eligible invalid candidate"),
    ("old_source", "ordinary response replacer_info mismatch"),
], ids=["occupied-way", "wrong-source"])
async def test_additional_parent_cold_rejects_wrong_feedback(directory_env, additional_parent_cold, fault, message):
    window = additional_parent_cold["same_set"][1]
    neighbor = window.neighbor
    await directory_env.initialize_set(neighbor.set_index, {
        neighbor.way: (neighbor.tag, window.neighbor_meta),
    })

    def inject(sample):
        if sample.replacement is None:
            return sample
        if fault == "live_way":
            payload = dict(sample.replacement) | {"way": neighbor.way, "way_oh": 1 << neighbor.way}
            return replace(sample, replacement=MappingProxyType(payload))
        ordinary = dict(sample.edge.ordinary) | {"replacer_info": (1, 5, 2, 0)}
        return replace(sample, edge=replace(sample.edge, ordinary=MappingProxyType(ordinary)))

    directory_env.set_selftest_filter(inject)
    with pytest.raises(AssertionError, match=message):
        await directory_env.replay_parent_cold(window)


@pytest.fixture(scope="module")
def full_set_groups():
    from suites.cache.l2.testbenches.directory.env.cold_refill_source import load_full_set_groups

    return load_full_set_groups()


@pytest.mark.scenario("S-RESP-REFILL", "S-REPLACE-UPDATE", "S-WRITE-PAIR")
@pytest.mark.uncertain(
    reason="Source-bound serial full-set CDP/I-cache history checks the actual victim against "
           "independent writes and verifies surviving ways. Exact victim priority, CDP production "
           "generality, PSEL and origin policy, busy/retry and integration remain open.",
    reference="operator_inputs/directory-fullset-20261222/review.md",
)
async def test_full_set_live_victim_history(directory_env, full_set_groups):
    assert len(full_set_groups) == 64
    for windows in full_set_groups:
        evicted = await directory_env.replay_full_set(windows)
        assert evicted in {window.install.refill.tag for window in windows[:-1]}


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize("field", ["tag", *vars(Metadata())])
async def test_full_set_rejects_wrong_victim(directory_env, full_set_groups, field):
    count = 0

    def inject(sample):
        nonlocal count
        if sample.replacement is None:
            return sample
        count += 1
        if count != 9:
            return sample
        payload = dict(sample.replacement)
        if field == "tag":
            payload["tag"] ^= 1
        else:
            data = dict(payload["meta"])
            data[field] ^= 1
            payload["meta"] = MappingProxyType(data)
        return replace(sample, replacement=MappingProxyType(payload))

    directory_env.set_selftest_filter(inject)
    match = "replacement victim " + (field if field == "tag" else f"meta.{field}")
    with pytest.raises(AssertionError, match=match):
        await directory_env.replay_full_set(full_set_groups[0])
    assert count == 9
