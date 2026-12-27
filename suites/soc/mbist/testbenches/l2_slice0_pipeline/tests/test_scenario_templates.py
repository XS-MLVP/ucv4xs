"""Real native-DUT histories for the six active scenarios in this batch.

Each scenario builds its legal prestate through the public typed transaction
API, compares E-/E+ or W observations against an independent input-history
expectation, and settles the checker ledger. Product-level command legality,
target acceptance, and return consumption remain outside this leaf scope.
"""

import json
import os
import random
from dataclasses import dataclass, replace
from itertools import product

import pytest
from toffee import ScoreboardMismatch

from suites.soc.mbist.testbenches.l2_slice0_pipeline.checker import IncompleteObservations, LeafChecker
from suites.soc.mbist.testbenches.l2_slice0_pipeline.transactions import (
    ChildResponse,
    Command,
    LeafInputs,
    LeafObservation,
    ObservationId,
    Payload,
    Phase,
)


DIRECTORY, STORAGE, BOTH = (0,), (1,), (0, 1)
ARRAYS = (0x1A, 0x1B)
WIDE_BIT, NARROW_BIT = 1 << 147, 1 << 136
OLD = Payload(0x16A5, 0x0D3C, 0xA5, 0x53)
NEW = Payload(0x0B5A, 0x1753, 0x5A, 0x2A)
VISIBLE_NEW = replace(NEW, byte_enable=0x5B)
WIDTH_BASE = replace(OLD, write_data=WIDE_BIT | NARROW_BIT | 0x53)


@dataclass(frozen=True)
class Levels:
    directory: Command
    storage: Command
    ack: int
    word: int | None


def frame(
    array,
    *,
    req=1,
    broadcast=0,
    enables=(1, 1),
    payload=OLD,
    ack=(0, 0),
    words=(0, 0),
    reset=0,
):
    """Build one complete frame. The enable tuple is ordered read, write."""
    read, write = enables
    return LeafInputs(
        command=Command(
            array=array,
            broadcast=broadcast,
            request=req,
            write_enable=write,
            read_enable=read,
            payload=payload,
        ),
        directory=ChildResponse(ack=ack[0], read_data=words[0]),
        data_storage=ChildResponse(ack=ack[1], read_data=words[1]),
        reset=reset,
    )


def shown(saved, routes, word, *, req=None, ack=0, payload=None):
    """Project a saved command and payload onto explicitly expected routes."""
    command = saved.command
    payload = command.payload if payload is None else payload
    req = command.request if req is None else req
    children = []
    for route, array_bits, address_bits, be_bits, data_bits in (
        (0, 5, 10, 8, 148),
        (1, 6, 13, 1, 137),
    ):
        qualified = route in routes
        address_mask = (1 << address_bits) - 1 if qualified else 0
        children.append(
            Command(
                array=(
                    command.array & ((1 << array_bits) - 1)
                    if qualified
                    else 0
                ),
                broadcast=command.broadcast if qualified else 0,
                request=req,
                write_enable=command.write_enable if qualified else 0,
                read_enable=command.read_enable if qualified else 0,
                payload=Payload(
                    payload.write_address & address_mask,
                    payload.read_address & address_mask,
                    payload.byte_enable & ((1 << be_bits) - 1),
                    payload.write_data & ((1 << data_bits) - 1),
                ),
            )
        )
    return Levels(children[0], children[1], ack, word)


RANDOM_PAYLOAD_CASES = 8
RANDOM_SWAP_EDGES = 16
RANDOM_SEED = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))


def random_payload(rng):
    """Draw a complete payload vector across all parent input widths."""
    return Payload(
        write_address=rng.getrandbits(13),
        read_address=rng.getrandbits(13),
        byte_enable=rng.getrandbits(8),
        write_data=rng.getrandbits(148),
    )


def random_words(rng, *avoid):
    """Draw distinct nonzero wide/narrow return words within each route width."""
    while True:
        words = (rng.getrandbits(148), rng.getrandbits(137))
        if (
            all(words)
            and words[0] != words[1]
            and all(word not in words for word in avoid)
        ):
            return words


def array_for_route(rng, route):
    """Draw a legal array code from the selected inferred route segment."""
    start, stop = (0x11, 0x1B) if route == 0 else (0x1B, 0x23)
    return rng.randrange(start, stop)


def clear(word=None, *, req=0, ack=0):
    child = Command(array=0, request=req)
    return Levels(child, child, ack, word)


def tagged(tag):
    return WIDE_BIT | (0x10 + tag), NARROW_BIT | (0x80 + tag)


def expected_fields(levels):
    """Serialize an independent expectation for checker negative replay."""
    fields = {"mbist_ack": levels.ack}
    for route, child in enumerate((levels.directory, levels.storage)):
        payload = child.payload
        fields.update(
            {
                f"toNextPipeline_{route}_{name}": value
                for name, value in (
                    ("array", child.array),
                    ("all", child.broadcast),
                    ("req", child.request),
                    ("writeen", child.write_enable),
                    ("readen", child.read_enable),
                    ("addr", payload.write_address),
                    ("addr_rd", payload.read_address),
                    ("be", payload.byte_enable),
                    ("indata", payload.write_data),
                )
            }
        )
    if levels.word is not None:
        fields["mbist_outdata"] = levels.word
    return fields


class History:
    """Run a scenario through env and check every W, E-, and E+ observation."""

    def __init__(self, l2_slice0_pipeline_env, nodeid, compare):
        self.env = l2_slice0_pipeline_env
        self.nodeid = nodeid
        self.compare = compare
        self.samples = []
        self.fixed = []
        self.coverage = None
        self.edge_count = 0
        self.reset_generation = 0
        self.reset_level = 0

    def record(self, checker, identity, driven, sample, *, before=None):
        observation = self.compare(
            checker, identity, driven, sample, before=before
        )
        self.coverage = checker.coverage
        self.samples.append((observation, (identity, driven, sample, before)))
        return observation

    def check(self, observation, phase, levels):
        identity = ObservationId(
            self.nodeid,
            self.reset_generation,
            self.edge_count,
            phase,
            len(self.fixed) + 1,
        )
        expected = LeafObservation(
            identity,
            levels.directory,
            levels.storage,
            levels.ack,
            levels.word,
        )
        assert observation == expected, f"fixed leaf expectation at {identity}"
        self.fixed.append(expected_fields(levels))

    async def reset(self):
        start = len(self.samples)
        asserted, released = await self.env.reset()
        assert len(self.samples) == start + 2
        self.reset_generation += 1
        self.check(asserted, Phase.WINDOW, clear())
        self.check(released, Phase.WINDOW, clear())

    async def window(self, stimulus, expected):
        start = len(self.samples)
        if stimulus.reset and not self.reset_level:
            self.reset_generation += 1
        observed = await self.env.window(stimulus)
        self.reset_level = stimulus.reset
        assert len(self.samples) == start + 1
        self.check(observed, Phase.WINDOW, expected)

    async def edge(self, stimulus, before, after):
        start = len(self.samples)
        result = await self.env.edge(stimulus)
        assert len(self.samples) == start + 2
        self.edge_count += 1
        self.check(self.samples[start][0], Phase.BEFORE_EDGE, before)
        self.check(result, Phase.EDGE, after)

    async def finish(self):
        assert len(self.samples) == len(self.fixed)
        await self.env.finish()

    def reject(self, phase, field, wrong, **other_wrong):
        """Replay frozen samples with one deliberately wrong fixed answer."""
        cursor = 0
        predictions = self.fixed
        assert len(self.samples) == len(predictions)
        assert self.samples[-1][0].identity.phase is phase
        for name, value in {field: wrong, **other_wrong}.items():
            assert predictions[-1][name] != value

        class FixedReplay:
            def predict(self, _phase, _inputs):
                nonlocal cursor
                expected = predictions[cursor].copy()
                cursor += 1
                if cursor == len(predictions):
                    expected.update({field: wrong, **other_wrong})
                return expected

        checker = LeafChecker(capture=False, model=FixedReplay())
        for _, (identity, driven, sample, before) in self.samples[:-1]:
            checker.expect(identity)
            self.compare(checker, identity, driven, sample, before=before)
        identity, driven, sample, before = self.samples[-1][1]
        checker.expect(identity)
        counts = [group.report() for group in checker.coverage.groups.values()]
        with pytest.raises(ScoreboardMismatch, match=field) as rejected:
            self.compare(checker, identity, driven, sample, before=before)
        assert any(repr(identity) in note for note in rejected.value.__notes__)
        assert [
            group.report() for group in checker.coverage.groups.values()
        ] == counts
        with pytest.raises(IncompleteObservations, match="unsettled"):
            checker.finish()

    def wait_count(self, route, result):
        report = self.coverage.groups["G-RETURN"].report()
        cross = next(
            item for item in report["crosses"] if item["name"] == "wait_empty"
        )
        key = json.dumps([str(route), result], separators=(",", ":"))
        return cross["counts"][key]


@pytest.fixture
def history(l2_slice0_pipeline_env, request, monkeypatch):
    """Record E- observations returned by env.edge without changing sampling."""
    run = History(l2_slice0_pipeline_env, request.node.nodeid, LeafChecker.observe)

    def record(checker, identity, driven, sample, *, before=None):
        return run.record(checker, identity, driven, sample, before=before)

    monkeypatch.setattr(LeafChecker, "observe", record)
    return run


PRESETS = (
    pytest.param(0x1A, 0, DIRECTORY, id="directory"),
    pytest.param(0x1B, 0, STORAGE, id="storage"),
    pytest.param(0x1A, 1, BOTH, id="in-range-broadcast"),
    pytest.param(0x30, 1, BOTH, id="outside-broadcast"),
)


@pytest.mark.scenario("SC-SELECT-HOLD")
@pytest.mark.parametrize("array,broadcast,routes", PRESETS)
@pytest.mark.parametrize(
    "req", [pytest.param(1, id="miss"), pytest.param(0, id="idle")]
)
async def test_select_holds_four_histories(
    history, array, broadcast, routes, req
):
    await history.reset()
    preset = frame(array, broadcast=broadcast)
    held = shown(preset, routes, 0)
    await history.edge(preset, clear(), held)
    low_window = replace(
        preset,
        command=replace(
            preset.command,
            array=0x22,
            broadcast=1 - broadcast,
        ),
    )
    await history.window(low_window, held)
    history.reject(
        Phase.WINDOW,
        "toNextPipeline_0_all",
        1 - held.directory.broadcast,
    )
    inactive = frame(
        0x31 if req else (0x11 if array == 0x1B else 0x1B),
        req=req,
        enables=(0, 0),
    )
    await history.edge(
        inactive, held, shown(preset, routes, 0, req=req)
    )
    qualified = routes[0]
    history.reject(
        Phase.EDGE, f"toNextPipeline_{qualified}_array", 0
    )
    await history.finish()


@pytest.mark.scenario("SC-SELECT-BROADCAST")
@pytest.mark.parametrize(
    "array", [0x11, 0x22, 0x31], ids=["directory", "storage", "outside"]
)
@pytest.mark.parametrize(
    "broadcast", [0, 1], ids=["off", "on"]
)
async def test_select_broadcast_with_low_request(
    history, array, broadcast
):
    await history.reset()
    dual_arrays = {
        0x11: (0x11, 0x11),
        0x22: (0x02, 0x22),
        0x31: (0x11, 0x31),
    }
    preset = frame(0x1B)
    levels = shown(preset, STORAGE, 0)
    await history.edge(preset, clear(), levels)
    probe = frame(array, req=0, broadcast=broadcast, payload=NEW)
    expected = (
        shown(probe, BOTH, 0)
        if broadcast
        else shown(preset, STORAGE, 0, req=0)
    )
    if broadcast:
        assert (
            expected.directory.array,
            expected.storage.array,
        ) == dual_arrays[array]
    await history.edge(probe, levels, expected)
    if broadcast:
        history.reject(
            Phase.EDGE,
            "toNextPipeline_0_all",
            0,
            toNextPipeline_0_array=0,
            toNextPipeline_0_readen=0,
            toNextPipeline_0_addr=0,
        )
    await history.finish()


PAYLOAD_SOURCES = [
    pytest.param(0x1B, 1, 0, STORAGE, id="request"),
    pytest.param(0x22, 0, 1, BOTH, id="broadcast"),
    pytest.param(0x31, 1, 0, (), id="miss"),
    pytest.param(0x1B, 0, 0, (), id="idle"),
]
ENABLE_ROWS = [
    pytest.param(bits, id=f"en-{bits[0]}{bits[1]}")
    for bits in product((0, 1), repeat=2)
]


async def payload_history(
    history,
    preset_route,
    array,
    req,
    broadcast,
    routes,
    enables,
):
    await history.reset()
    preset = frame(ARRAYS[preset_route])
    held = shown(preset, (preset_route,), 0)
    await history.edge(preset, clear(), held)
    await history.window(
        replace(
            preset,
            command=replace(preset.command, payload=NEW),
        ),
        held,
    )
    history.reject(
        Phase.WINDOW, "toNextPipeline_0_indata", NEW.write_data
    )
    probe = frame(
        array,
        req=req,
        broadcast=broadcast,
        enables=enables,
        payload=NEW,
    )
    if routes:
        expected = shown(
            probe,
            routes,
            0,
            payload=NEW if any(enables) else OLD,
        )
    else:
        expected = shown(
            preset,
            (preset_route,),
            0,
            req=req,
        )
    await history.edge(probe, held, expected)
    if routes and enables == (0, 1):
        route = routes[0]
        old_read_address = (0x13C, 0x0D3C)[route]
        history.reject(
            Phase.EDGE,
            f"toNextPipeline_{route}_addr_rd",
            old_read_address,
        )
    await history.finish()


@pytest.mark.scenario("SC-PAYLOAD-ENABLE")
@pytest.mark.parametrize(
    "preset_route,array,req,broadcast,routes,enables",
    [
        pytest.param(
            0,
            *source.values,
            *enable.values,
            id=f"{source.id}-{enable.id}",
        )
        for source, enable in product(PAYLOAD_SOURCES, ENABLE_ROWS)
    ]
    + [
        pytest.param(
            1,
            0x1A,
            1,
            0,
            DIRECTORY,
            (0, 0),
            id="request-en-00-storage-to-directory",
        )
    ],
)
async def test_payload_enable_cross_and_zero_enable_switches(
    history,
    preset_route,
    array,
    req,
    broadcast,
    routes,
    enables,
):
    await payload_history(
        history,
        preset_route,
        array,
        req,
        broadcast,
        routes,
        enables,
    )


@pytest.mark.scenario("SC-RETURN-BROADCAST")
@pytest.mark.parametrize(
    "old_route", [0, 1], ids=["old-directory", "old-storage"]
)
@pytest.mark.parametrize(
    "old_broadcast", [0, 1], ids=["old-single", "old-dual"]
)
@pytest.mark.parametrize(
    "broadcast", [0, 1], ids=["request", "broadcast"]
)
async def test_return_broadcast_uses_one_old_array_route(
    history, old_route, old_broadcast, broadcast
):
    await history.reset()
    preset_words = tagged(9)
    preset = frame(
        ARRAYS[old_route],
        broadcast=old_broadcast,
        words=preset_words,
    )
    routes = BOTH if old_broadcast else (old_route,)
    first = shown(preset, routes, 0)
    previous = shown(preset, routes, preset_words[old_route])
    await history.edge(preset, clear(), first)
    await history.edge(preset, first, previous)

    words = tagged(0)
    new_route = 1 - old_route
    probe = frame(
        ARRAYS[new_route],
        req=1 - broadcast,
        broadcast=broadcast,
        enables=(0, 0),
        words=words,
    )
    expected = shown(
        probe,
        BOTH if broadcast else (new_route,),
        words[old_route],
    )
    await history.edge(probe, previous, expected)
    history.reject(
        Phase.EDGE, "mbist_outdata", words[0] | words[1]
    )
    history.reject(
        Phase.EDGE, "mbist_outdata", preset_words[old_route]
    )
    await history.finish()


@pytest.mark.scenario("SC-RETURN-WAIT-EMPTY")
@pytest.mark.parametrize(
    "old_route", [0, 1], ids=["old-directory", "old-storage"]
)
@pytest.mark.parametrize(
    "broadcast", [0, 1], ids=["inactive-miss", "active-empty"]
)
async def test_return_low_ack_nonactivity_holds_then_active_empty_clears(
    history, old_route, broadcast
):
    await history.reset()
    saved_words = tagged(2)
    preset = frame(ARRAYS[old_route], words=saved_words)
    first = shown(preset, (old_route,), 0)
    saved = shown(preset, (old_route,), saved_words[old_route])
    await history.edge(preset, clear(), first)
    await history.edge(preset, first, saved)
    assert all(
        history.wait_count(old_route, result) == 0
        for result in ("hold", "load-outside", "empty")
    )

    probe_words = tagged(5)
    probe = frame(
        0x31,
        req=1 - broadcast,
        broadcast=broadcast,
        enables=(0, 0),
        words=probe_words,
    )
    if broadcast:
        loaded = shown(
            probe,
            BOTH,
            probe_words[old_route],
            payload=OLD,
        )
        await history.edge(probe, saved, loaded)
        assert history.wait_count(old_route, "load-outside") == 1
        history.reject(Phase.EDGE, "mbist_outdata", 0)
        follow = frame(
            ARRAYS[1 - old_route],
            enables=(0, 0),
            words=tagged(7),
        )
        await history.edge(
            follow,
            loaded,
            shown(follow, (1 - old_route,), 0, payload=OLD),
        )
        assert history.wait_count(old_route, "empty") == 1
        assert history.wait_count(old_route, "hold") == 0
        history.reject(
            Phase.EDGE, "mbist_outdata", probe_words[old_route]
        )
    else:
        await history.edge(probe, saved, saved)
        assert history.wait_count(old_route, "hold") == 1
        assert history.wait_count(old_route, "empty") == 0
        history.reject(Phase.EDGE, "mbist_outdata", 0)
    await history.finish()


SAVED_WORD = tagged(3)[0]


async def nonzero_reset_history(history):
    """Establish qualified commands, a nonzero read word, and high ACK."""
    await history.reset()
    first = frame(
        0x11,
        broadcast=1,
        ack=(0, 1),
        words=tagged(2),
    )
    second = frame(
        0x1A,
        broadcast=1,
        payload=VISIBLE_NEW,
        ack=(0, 1),
        words=tagged(3),
    )
    first_levels = shown(first, BOTH, 0, ack=1)
    saved = shown(second, BOTH, SAVED_WORD, ack=1)
    await history.edge(first, clear(), first_levels)
    await history.edge(second, first_levels, saved)
    await history.window(second, saved)
    return second, saved


async def assert_reset_and_idle(history, previous, saved):
    held = clear(SAVED_WORD)
    await history.window(replace(previous, reset=1), held)
    history.reject(Phase.WINDOW, "mbist_outdata", 0)
    history.reject(
        Phase.WINDOW,
        "toNextPipeline_0_array",
        saved.directory.array,
        mbist_ack=1,
        toNextPipeline_1_req=1,
    )
    idle = frame(
        0x31,
        req=0,
        enables=(0, 0),
        ack=(0, 1),
        words=tagged(5),
        reset=1,
    )
    await history.edge(idle, held, held)


@pytest.mark.scenario("SC-RESET-CLEAR")
@pytest.mark.parametrize(
    "reset", [0, 1], ids=["released-control", "asserted"]
)
async def test_reset_clears_command_and_retains_or_updates_read_word(
    history, reset
):
    previous, saved = await nonzero_reset_history(history)
    words = tagged(6)
    active = frame(
        0x1B,
        payload=WIDTH_BASE,
        ack=(0, 1),
        words=words,
        reset=reset,
    )
    if reset:
        await assert_reset_and_idle(history, previous, saved)
        await history.edge(active, clear(SAVED_WORD), clear(0))
        history.reject(Phase.EDGE, "mbist_outdata", SAVED_WORD)
    else:
        await history.edge(
            active,
            saved,
            shown(active, STORAGE, words[0], ack=1),
        )
    await history.finish()


RANGE_ROUTES = dict.fromkeys(range(0x11, 0x1B), DIRECTORY) | dict.fromkeys(
    range(0x1B, 0x23), STORAGE
)
SWEEP = [pytest.param((array,), id=f"array-{array:02x}") for array in range(64)]
CONTINUOUS = [
    pytest.param(
        (0x19, 0x1A, 0x1B, 0x1C, 0x1B, 0x1A),
        id="adjacent-crossings",
    ),
    pytest.param((0x1F, 0x20), id="high-bit-crossing"),
]


@pytest.mark.scenario("SC-SELECT-RANGE")
@pytest.mark.parametrize("arrays", SWEEP + CONTINUOUS)
async def test_select_array_ranges(history, arrays):
    """Compare the complete decoder, boundaries, and continuous route switches."""
    await history.reset()
    first = arrays[0]
    routes = RANGE_ROUTES.get(first)
    preset_array = (
        0x19
        if routes == STORAGE or (routes is None and first % 2 == 0)
        else 0x1C
    )
    saved = frame(preset_array)
    saved_routes = RANGE_ROUTES[preset_array]
    levels = shown(saved, saved_routes, 0)
    await history.edge(saved, clear(), levels)
    for index, array in enumerate(arrays):
        probe = frame(array, payload=VISIBLE_NEW, words=tagged(index))
        routes = RANGE_ROUTES.get(array)
        if routes is None:
            expected = levels
        else:
            old_route = saved_routes[0]
            saved, saved_routes = probe, routes
            expected = shown(saved, saved_routes, tagged(index)[old_route])
        await history.edge(probe, levels, expected)
        levels = expected
    if first == 0x31:
        history.reject(
            Phase.EDGE,
            "toNextPipeline_0_array",
            0x11,
            toNextPipeline_0_readen=1,
        )
    await history.finish()


ALL_ONES = Payload(0x1FFF, 0x1FFF, 0xFF, (1 << 148) - 1)
IDLE_PAYLOAD = Payload()
WIDTH_FLIPS = [
    pytest.param(
        replace(
            WIDTH_BASE,
            **{field: getattr(WIDTH_BASE, field) ^ (1 << bit)},
        ),
        0x11,
        BOTH,
        id=f"{field}-bit-{bit}",
    )
    for field, bits in (
        ("write_address", (9, 10, 12)),
        ("read_address", (9, 10, 12)),
        ("byte_enable", (0, 1, 7)),
        ("write_data", (136, 137, 147)),
    )
    for bit in bits
]
WIDTH_CONTROLS = [
    pytest.param(WIDTH_BASE, 0x11, BOTH, id="base"),
    pytest.param(IDLE_PAYLOAD, 0x11, BOTH, id="all-zero"),
    pytest.param(ALL_ONES, 0x11, BOTH, id="all-one"),
    pytest.param(WIDTH_BASE, 0x31, BOTH, id="broadcast-high-array-bit"),
    pytest.param(WIDTH_BASE, 0x1A, DIRECTORY, id="directory-only"),
    pytest.param(WIDTH_BASE, 0x1B, STORAGE, id="storage-only"),
]


@pytest.mark.scenario("SC-PAYLOAD-WIDTH")
@pytest.mark.parametrize("payload,array,routes", WIDTH_FLIPS + WIDTH_CONTROLS)
async def test_payload_width_bit_pairs_and_unqualified_route(
    history, payload, array, routes
):
    """Compare every retained/cut boundary and both single-route projections."""
    await history.reset()
    preset = frame(0x11, req=0, broadcast=1, payload=WIDTH_BASE)
    base = Levels(
        Command(
            0x11,
            1,
            0,
            1,
            1,
            Payload(
                0x2A5,
                0x13C,
                0xA5,
                WIDE_BIT | NARROW_BIT | 0x53,
            ),
        ),
        Command(
            0x11,
            1,
            0,
            1,
            1,
            Payload(0x16A5, 0x0D3C, 1, NARROW_BIT | 0x53),
        ),
        0,
        0,
    )
    await history.edge(preset, clear(), base)
    if payload == WIDTH_BASE and array == 0x11:
        history.reject(
            Phase.EDGE,
            "toNextPipeline_0_addr",
            0x13C,
            toNextPipeline_0_addr_rd=0x2A5,
        )
    dual = routes == BOTH
    probe = frame(
        array,
        req=int(not dual),
        broadcast=int(dual),
        payload=payload,
    )
    expected = shown(probe, routes, 0)
    await history.edge(probe, base, expected)
    if payload.write_data & (1 << 137):
        history.reject(
            Phase.EDGE,
            "toNextPipeline_1_indata",
            expected.storage.payload.write_data | (1 << 137),
        )
    if not dual:
        unqualified = 1 - routes[0]
        history.reject(
            Phase.EDGE,
            f"toNextPipeline_{unqualified}_be",
            0,
            **{f"toNextPipeline_{unqualified}_indata": 0},
        )
    await history.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-PAYLOAD-WIDTH")
@pytest.mark.parametrize("seed", [RANDOM_SEED], ids=lambda value: f"seed-{value}")
async def test_random_payload_width_projections(history, l2_slice0_pipeline_native_seed, seed):
    """Expand payload combinations across random arrays, routes and enables."""
    assert seed == l2_slice0_pipeline_native_seed
    rng = random.Random((seed << 32) ^ 0x5041594C4F4144)
    await history.reset()

    saved_array = rng.randrange(64)
    saved_payload = random_payload(rng)
    preset = frame(
        saved_array,
        req=0,
        broadcast=1,
        enables=(1, 1),
        payload=saved_payload,
    )
    previous = shown(preset, BOTH, 0)
    await history.edge(preset, clear(), previous)

    for case in range(RANDOM_PAYLOAD_CASES):
        mode = case % 4
        if mode in (0, 3):
            broadcast = 1
            array = rng.randrange(64)
            req = rng.randrange(2)
        else:
            broadcast = 0
            route = mode - 1
            array = array_for_route(rng, route)
            req = 1

        enables = rng.choice(((0, 1), (1, 0), (1, 1)))
        payload = random_payload(rng)
        if payload == saved_payload:
            payload = replace(payload, write_data=payload.write_data ^ 1)
        words = random_words(rng)
        old_routes = RANGE_ROUTES.get(saved_array)
        word = 0 if old_routes is None else words[old_routes[0]]
        routes = BOTH if broadcast else RANGE_ROUTES[array]
        probe = frame(
            array,
            req=req,
            broadcast=broadcast,
            enables=enables,
            payload=payload,
            words=words,
        )
        expected = shown(probe, routes, word)
        await history.edge(probe, previous, expected)
        previous = expected
        saved_array = array
        saved_payload = payload

    await history.finish()


@pytest.mark.scenario("SC-ACK-QUAL")
@pytest.mark.parametrize(
    "array,broadcast,routes",
    (*PRESETS, pytest.param(0, 0, (), id="empty")),
)
@pytest.mark.parametrize("req", [0, 1], ids=["req-low", "req-high"])
async def test_ack_truth_table_across_qualification_histories(
    history, array, broadcast, routes, req
):
    """Compare sampled request and all live child-ACK combinations."""
    await history.reset()
    preset = frame(array, broadcast=broadcast)
    if routes:
        previous = shown(preset, routes, 0)
        await history.edge(preset, clear(), previous)
    else:
        previous = clear()
    sampled = replace(
        previous,
        directory=replace(previous.directory, request=req),
        storage=replace(previous.storage, request=req),
    )
    inactive = frame(0x31, req=req, enables=(0, 0))
    await history.edge(inactive, previous, sampled)

    combinations = ((0, 0), (0, 1), (0, 1), (1, 1), (1, 0), (0, 0))
    expected_ack = (
        (0, 1, 1, 1, 1, 0)
        if req
        else (0, 0, 0, 0, 0, 0)
    )
    for index, (acks, ack) in enumerate(
        zip(combinations, expected_ack, strict=True)
    ):
        probe = replace(
            inactive,
            directory=ChildResponse(acks[0]),
            data_storage=ChildResponse(acks[1]),
        )
        await history.window(probe, replace(sampled, ack=ack))
        if req and (
            index == 2
            or (index == 1 and routes != STORAGE)
            or (index == 4 and routes == STORAGE)
        ):
            history.reject(Phase.WINDOW, "mbist_ack", 0)
    await history.finish()


@pytest.mark.scenario("SC-ACK-PHASE")
@pytest.mark.parametrize(
    "case", ["request-transitions", "low-ack-overwrite"]
)
async def test_ack_request_edges_and_low_ack_updates(history, case):
    """Compare cross-edge request sampling with live child-ACK propagation."""
    await history.reset()
    if case == "request-transitions":
        preset = frame(0x1A, ack=(0, 1))
        high = shown(preset, DIRECTORY, 0, ack=1)
        low = shown(preset, DIRECTORY, 0, req=0)
        await history.edge(preset, clear(), high)
        asserted = frame(0x31, enables=(0, 0), ack=(0, 1))
        withdrawn = replace(
            asserted,
            command=replace(asserted.command, request=0),
        )
        await history.window(asserted, high)
        await history.window(withdrawn, high)
        history.reject(
            Phase.WINDOW,
            "mbist_ack",
            0,
            toNextPipeline_0_req=0,
            toNextPipeline_1_req=0,
        )
        await history.edge(withdrawn, high, low)
        await history.window(asserted, low)
        history.reject(
            Phase.WINDOW,
            "mbist_ack",
            1,
            toNextPipeline_0_req=1,
            toNextPipeline_1_req=1,
        )
        await history.edge(asserted, low, high)
    else:
        first, second = frame(0x1A), frame(0x1B, payload=NEW)
        first_levels = shown(first, DIRECTORY, 0)
        await history.edge(first, clear(), first_levels)
        await history.edge(
            second,
            first_levels,
            shown(second, STORAGE, 0),
        )
        history.reject(
            Phase.EDGE,
            "toNextPipeline_1_addr",
            OLD.write_address,
        )
    await history.finish()


@pytest.mark.scenario("SC-RETURN-SWAP")
async def test_return_uses_old_route_and_current_tagged_frame(history):
    """Compare old-route return selection across swaps and edge windows."""
    await history.reset()
    preset_words = tagged(9)
    preset = frame(0x1A, words=preset_words)
    await history.edge(preset, clear(), shown(preset, DIRECTORY, 0))
    previous = shown(preset, DIRECTORY, preset_words[0])
    await history.edge(preset, shown(preset, DIRECTORY, 0), previous)
    word_sources = (0, 0, 1, 0)
    for index, route in enumerate((0, 1, 0, 1)):
        old_route = word_sources[index]
        words = tagged(index)
        probe = frame(ARRAYS[route], enables=(0, 0), words=words)
        expected = shown(probe, (route,), words[old_route])
        await history.edge(probe, previous, expected)
        if index == 0:
            await history.window(
                replace(
                    probe,
                    directory=ChildResponse(read_data=tagged(8)[0]),
                    data_storage=ChildResponse(read_data=tagged(8)[1]),
                ),
                expected,
            )
        elif index == 1:
            history.reject(Phase.EDGE, "mbist_outdata", words[route])
            history.reject(Phase.EDGE, "mbist_outdata", tagged(0)[0])
        elif index == 2:
            history.reject(Phase.EDGE, "mbist_outdata", words[route])
            history.reject(
                Phase.EDGE,
                "mbist_outdata",
                (0x7FF << 137) | words[old_route],
            )
        previous = expected

    wide_ones = (1 << 148) - 1
    narrow_ones = (1 << 137) - 1
    directory = frame(ARRAYS[0], enables=(0, 0), words=(WIDE_BIT, 0))
    zero = shown(directory, DIRECTORY, 0)
    await history.edge(directory, previous, zero)

    storage = frame(ARRAYS[1], enables=(0, 0), words=(wide_ones, 0))
    full = shown(storage, STORAGE, wide_ones)
    await history.edge(storage, zero, full)
    history.reject(Phase.EDGE, "mbist_outdata", narrow_ones)

    directory = frame(ARRAYS[0], enables=(0, 0), words=(0, narrow_ones))
    narrow = shown(directory, DIRECTORY, narrow_ones)
    await history.edge(directory, full, narrow)
    history.reject(Phase.EDGE, "mbist_outdata", wide_ones)

    storage = frame(ARRAYS[1], enables=(0, 0), words=(0, NARROW_BIT))
    await history.edge(storage, narrow, shown(storage, STORAGE, 0))
    await history.finish()


@pytest.mark.random
@pytest.mark.scenario("SC-RETURN-SWAP")
@pytest.mark.parametrize("seed", [RANDOM_SEED], ids=lambda value: f"seed-{value}")
async def test_random_return_route_and_word_patterns(history, l2_slice0_pipeline_native_seed, seed):
    """Expand route-swap histories and full-width return word patterns."""
    assert seed == l2_slice0_pipeline_native_seed
    rng = random.Random((seed << 32) ^ 0x52455453574150)
    await history.reset()

    current_route = rng.randrange(2)
    array = array_for_route(rng, current_route)
    saved_payload = random_payload(rng)
    words = random_words(rng)
    preset = frame(
        array,
        req=1,
        broadcast=0,
        enables=(1, 1),
        payload=saved_payload,
        words=words,
    )
    first = shown(preset, (current_route,), 0)
    await history.edge(preset, clear(), first)
    previous = shown(preset, (current_route,), words[current_route])
    await history.edge(preset, first, previous)

    for step in range(RANDOM_SWAP_EDGES):
        new_route = (
            1 - current_route if step % 2 == 0 else rng.randrange(2)
        )
        array = array_for_route(rng, new_route)
        words = random_words(rng, previous.word)
        probe = frame(
            array,
            req=1,
            broadcast=0,
            enables=(0, 0),
            payload=random_payload(rng),
            words=words,
        )
        expected = shown(
            probe,
            (new_route,),
            words[current_route],
            payload=saved_payload,
        )
        await history.edge(probe, previous, expected)
        previous = expected
        current_route = new_route

        if step == 0 or step % 7 == 0:
            changed_words = random_words(rng, expected.word)
            changed = replace(
                probe,
                directory=ChildResponse(read_data=changed_words[0]),
                data_storage=ChildResponse(read_data=changed_words[1]),
            )
            await history.window(changed, expected)

    await history.finish()


@pytest.mark.scenario("SC-RESET-RECOVER")
@pytest.mark.parametrize(
    "cleared", [False, True], ids=["held-word", "cleared-word"]
)
@pytest.mark.parametrize(
    "first_route", [0, 1], ids=["directory-first", "storage-first"]
)
async def test_reset_release_recovers_from_held_and_cleared_words(
    history, cleared, first_route
):
    """Compare release, inactive edge, first route, and cross-route recovery."""
    previous, saved = await nonzero_reset_history(history)
    await assert_reset_and_idle(history, previous, saved)
    if cleared:
        active = frame(
            0x1B,
            payload=WIDTH_BASE,
            ack=(0, 1),
            words=tagged(6),
            reset=1,
        )
        await history.edge(active, clear(SAVED_WORD), clear(0))
    word = 0 if cleared else SAVED_WORD
    first = frame(
        ARRAYS[first_route],
        payload=WIDTH_BASE,
        ack=(0, 1),
        words=tagged(7),
    )
    await history.window(first, clear(word))
    history.reject(
        Phase.WINDOW,
        "mbist_ack",
        1,
        toNextPipeline_0_req=1,
    )
    inactive = frame(
        0x31,
        enables=(0, 0),
        ack=(0, 1),
        words=tagged(7),
    )
    requested = clear(word, req=1, ack=1)
    await history.edge(inactive, clear(word), requested)
    first_levels = shown(first, (first_route,), 0, ack=1)
    await history.edge(first, requested, first_levels)
    if not cleared:
        history.reject(Phase.EDGE, "mbist_outdata", SAVED_WORD)
    second_words = tagged(8)
    second_route = 1 - first_route
    second = frame(
        ARRAYS[second_route],
        payload=NEW,
        ack=(0, 1),
        words=second_words,
    )
    await history.edge(
        second,
        first_levels,
        shown(
            second,
            (second_route,),
            second_words[first_route],
            ack=1,
        ),
    )
    history.reject(
        Phase.EDGE,
        "mbist_outdata",
        second_words[second_route],
    )
    await history.finish()
