"""Seeded native scenarios with preplanned, bounded histories."""

import os

from hashlib import sha256
from random import Random

import pytest

from .mbist_history import MbistHistory, command
from suites.cache.l2.testbenches.data_storage.model import RAW_BITS, SLICE_BITS
from .scenario_history import ScenarioHistory, bank_of
from .test_data_storage_api import _read, _write


_LINE_MASK = (1 << (4 * SLICE_BITS)) - 1


def _line(rng):
    """Choose four distinct, nonzero full-width payload segments."""
    segments = []
    while len(segments) < 4:
        segment = rng.getrandbits(SLICE_BITS)
        if segment and segment not in segments:
            segments.append(segment)
    return sum(segment << (SLICE_BITS * i) for i, segment in enumerate(segments))


def _record_plan(record_property, seed, plan):
    digest = sha256(repr(plan).encode("ascii")).hexdigest()
    record_property("random_seed", seed)
    record_property("random_plan_sha256", digest)
    print(f"random seed={seed} plan_sha256={digest}")


@pytest.mark.random
@pytest.mark.scenario(
    "S-INGRESS-ADDR", "S-HOLD-ALTERNATE", "S-STORAGE-COMMIT",
    "S-READ-WINDOW", "S-ECC-CLEAN",
)
async def test_random_ordinary_addresses_rewrites_and_long_history(
    data_storage_env, data_storage_reference_model, request, record_property,
):
    """Check latest generations and guards through legal alternating and idle edges."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(f"ordinary:{seed}")
    edges = [None]
    rows = {}
    readback = {}
    unread = set()

    def offer(transaction):
        previous = edges[-1]
        if previous is not None and bank_of(previous) == bank_of(transaction):
            edges.append(None)
        edges.append(transaction)

    def write(key, payload):
        transaction = _write(f"ordinary-W{len(edges)}", *key, payload)
        offer(transaction)
        rows[key] = transaction
        unread.add(key)

    def read(key):
        transaction = _read(f"ordinary-R{len(edges)}", rows[key])
        offer(transaction)
        readback[transaction.uid] = rows[key].payload
        unread.discard(key)

    targets = []
    for group in rng.sample(range(256), 12):
        way = rng.randrange(8)
        for bank in range(2):
            set_index = 4 * group + bank
            target = (way, set_index)
            targets.append(target)
            for key in (target, (way, set_index + 2), (way ^ 1, set_index)):
                write(key, _line(rng))

    known = tuple(rows)
    for _ in range(160):
        if rng.randrange(3) != 0:
            read(rng.choice(known))
            continue
        key = rng.choice(targets)
        # Every generation gets a read before it can be superseded.
        if key in unread:
            read(key)
        old_payload = rows[key].payload
        payload = old_payload ^ _LINE_MASK
        if rng.randrange(2):
            prior = tuple((old_payload >> (i * SLICE_BITS)) & ((1 << SLICE_BITS) - 1)
                          for i in range(4))
            payload = _line(rng)
            while any((payload >> (i * SLICE_BITS)) & ((1 << SLICE_BITS) - 1) == segment
                      for i, segment in enumerate(prior)):
                payload = _line(rng)
        write(key, payload)

    # Compare latest targets and every untouched row/way/bank neighbor.
    for key in rng.sample(known, len(known)):
        read(key)
    assert not unread
    edges.append(None)
    _record_plan(record_property, seed, edges)
    writes = sum(item is not None and item.write for item in edges)
    record_property("random_main_edges", len(edges) + 1)
    record_property("random_writes", writes)
    record_property("random_reads", len(readback))
    print(f"ordinary plan: {len(edges) + 1} edges, {writes} writes, "
          f"{len(readback)} reads, {len(known)} known rows")

    history = ScenarioHistory(data_storage_env, data_storage_reference_model)
    pending = None
    for item in edges:
        response = await history.step(item, read_checkpoint="C-ECC-CLEAN")
        if pending is None:
            assert response is None
        else:
            assert response is not None
            assert (response.uid, response.payload, response.error) == (
                pending, readback[pending], False,
            )
        pending = item.uid if item is not None and not item.write else None
    assert pending is None
    await history.finish()


@pytest.mark.random
@pytest.mark.scenario("S-MBIST-ADDRESS", "S-MBIST-CAPTURE")
async def test_random_mbist_isolated_raw_rewrites_and_capture(
    data_storage_env, data_storage_reference_model, request, record_property,
):
    """Compare isolated low-address writes and captures across the two templates."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    rng = Random(f"mbist:{seed}")
    plan = []
    words = {}
    used_words = set()

    def write(index, address, *, complement=False):
        key = index, address
        word = words[key] ^ ((1 << RAW_BITS) - 1) if complement else rng.getrandbits(RAW_BITS)
        while word in used_words:
            word = rng.getrandbits(RAW_BITS)
        used_words.add(word)
        words[key] = word
        level = command(f"raw-W{len(plan)}", index, address, write=True, data=word)
        plan.append((index, level, True, None))

    def read(index, address):
        level = command(f"raw-R{len(plan)}", index, address, read=True)
        plan.append((index, level, rng.choice((True, False)), words[index, address]))

    groups = rng.sample(range(2048), 16)
    for pair_number, pair in enumerate(((0, 5), (1, 6), (2, 7), (3, 4))):
        for group in groups[4 * pair_number:4 * pair_number + 4]:
            address = 2 * group + rng.randrange(2)
            guard = address ^ 1
            for index in pair:
                write(index, address)
                write(index, guard)
            for index, peer in (pair, pair[::-1]):
                read(index, address)
                write(index, address, complement=True)
                read(index, address)
                read(index, guard)
                read(peer, address)
                read(peer, guard)

    _record_plan(record_property, seed, plan)
    record_property("random_mbist_commands", len(plan))
    writes = sum(level.write for _, level, _, _ in plan)
    print(f"MBIST plan: {len(plan)} isolated commands, {writes} writes, "
          f"{len(plan) - writes} checked R+2 captures")

    history = MbistHistory(data_storage_env, data_storage_reference_model)
    for index, level, hold_request, expected_word in plan:
        await history.single(level, (index,), hold_request=hold_request)
        assert not history.pending
        if expected_word is not None:
            assert history.captured[index] == expected_word
    await history.finish()
