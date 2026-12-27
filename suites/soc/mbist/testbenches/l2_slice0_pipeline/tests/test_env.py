"""Native facility controls for the L2Slice transaction environment."""

import asyncio
from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice0_pipeline.transactions import ChildResponse, Command, LeafInputs, Payload, Phase


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

DIR_WORD = (1 << 147) | 0x175
DATA_WORD = (1 << 136) | 0x25A
PAYLOAD = Payload(
    write_address=0x16A5,
    read_address=0x1A39,
    byte_enable=0xA5,
    write_data=DIR_WORD,
)
BASE = LeafInputs(
    command=Command(
        array=0x1A,
        request=1,
        write_enable=1,
        read_enable=1,
        payload=PAYLOAD,
    ),
    directory=ChildResponse(read_data=DIR_WORD),
    data_storage=ChildResponse(ack=1, read_data=DATA_WORD),
)


async def test_native_leaf_phases(l2_slice0_pipeline_env, l2_slice0_pipeline_native_dut):
    clock = l2_slice0_pipeline_native_dut.GetXClock()
    initial_tick = clock.GetHalfTick()
    initial = await l2_slice0_pipeline_env.window(BASE)
    assert initial.identity.phase is Phase.WINDOW
    assert initial.identity.edge == 0
    assert initial.read_data is None
    assert (
        initial.ack,
        initial.directory.request,
        initial.data_storage.request,
    ) == (0, 0, 0)
    assert clock.GetHalfTick() == initial_tick

    first = await l2_slice0_pipeline_env.edge(BASE)
    assert first.identity.phase is Phase.EDGE
    assert first.identity.edge == 1
    assert clock.GetHalfTick() == initial_tick + 2
    assert (first.directory.array, first.data_storage.array) == (0x1A, 0)
    assert (
        first.ack,
        first.directory.request,
        first.data_storage.request,
    ) == (1, 1, 1)
    assert first.directory.payload == Payload(0x2A5, 0x239, 0xA5, DIR_WORD)
    assert first.data_storage.payload == Payload(0, 0, 1, 0x175)
    assert first.read_data == 0

    switched = replace(BASE, command=replace(BASE.command, array=0x1B))
    second = await l2_slice0_pipeline_env.edge(switched)
    assert second.identity.edge == 2
    assert (second.directory.array, second.data_storage.array) == (0, 0x1B)
    assert second.read_data == DIR_WORD

    idle = replace(
        switched,
        command=Command(),
        data_storage=ChildResponse(read_data=DATA_WORD),
    )
    withdrawn = await l2_slice0_pipeline_env.window(idle)
    assert withdrawn.identity.edge == 2
    assert (
        withdrawn.ack,
        withdrawn.directory.request,
        withdrawn.data_storage.request,
    ) == (0, 1, 1)
    assert withdrawn.read_data == DIR_WORD
    assert clock.GetHalfTick() == initial_tick + 4

    high_ack = replace(idle, directory=ChildResponse(ack=1, read_data=DIR_WORD))
    assert (await l2_slice0_pipeline_env.window(high_ack)).ack == 1
    asserted = await l2_slice0_pipeline_env.window(replace(high_ack, reset=1))
    assert asserted.identity.reset_generation == 1
    assert (asserted.directory, asserted.data_storage, asserted.ack) == (
        Command(),
        Command(),
        0,
    )
    assert asserted.read_data == DIR_WORD
    assert clock.GetHalfTick() == initial_tick + 4

    held = await l2_slice0_pipeline_env.edge(replace(high_ack, reset=1))
    assert held.identity.edge == 3
    assert held.read_data == DIR_WORD
    cleared = await l2_slice0_pipeline_env.edge(replace(switched, reset=1))
    assert cleared.read_data == 0
    released = await l2_slice0_pipeline_env.window(switched)
    assert released.identity.edge == 4
    assert released.read_data == 0

    recovered_first = await l2_slice0_pipeline_env.edge(switched)
    recovered_second = await l2_slice0_pipeline_env.edge(switched)
    assert (recovered_first.read_data, recovered_second.read_data) == (0, DATA_WORD)
    await l2_slice0_pipeline_env.finish()


@pytest.fixture
def native_observations(monkeypatch):
    """Record the real checker inputs without changing the compare path."""
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.checker import LeafChecker

    frames = []
    compare = LeafChecker.observe

    def record(self, identity, driven, sample, *, before=None):
        result = compare(self, identity, driven, sample, before=before)
        frames.append((identity, driven, sample, before))
        return result

    monkeypatch.setattr(LeafChecker, "observe", record)
    return frames, compare


def coverage_counts(checker):
    return {name: group.report() for name, group in checker.coverage.groups.items()}


@pytest.mark.parametrize(
    "control,field,wrong,phase",
    [
        ("outside-array", "toNextPipeline_0_array", 0x11, Phase.EDGE),
        ("unselected-ack", "mbist_ack", 0, Phase.EDGE),
        ("new-route-return", "mbist_outdata", DATA_WORD, Phase.EDGE),
        ("async-reset-word", "mbist_outdata", 0, Phase.WINDOW),
    ],
)
async def test_wrong_expected_rejected(
    l2_slice0_pipeline_env, native_observations, control, field, wrong, phase
):
    from toffee import ScoreboardMismatch

    from suites.soc.mbist.testbenches.l2_slice0_pipeline.checker import IncompleteObservations, LeafChecker
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.model import LeafModel

    other = replace(BASE, command=replace(BASE.command, array=0x1B))
    if control == "outside-array":
        await l2_slice0_pipeline_env.edge(other)
        result = await l2_slice0_pipeline_env.edge(replace(BASE, command=replace(BASE.command, array=0x31)))
        assert (result.directory.array, result.data_storage.array) == (0, 0x1B)
    else:
        result = await l2_slice0_pipeline_env.edge(BASE)
        if control == "unselected-ack":
            assert result.ack == 1
        elif control == "new-route-return":
            result = await l2_slice0_pipeline_env.edge(other)
            assert result.read_data == DIR_WORD
        else:
            await l2_slice0_pipeline_env.edge(BASE)
            result = await l2_slice0_pipeline_env.window(replace(BASE, reset=1))
            assert result.read_data == DIR_WORD
    await l2_slice0_pipeline_env.finish()
    assert result.identity.phase is phase

    frames, compare = native_observations

    class WrongExpectedOnce(LeafModel):
        def __init__(self):
            super().__init__()
            self.remaining = len(frames)

        def predict(self, observation_phase, inputs):
            expected = super().predict(observation_phase, inputs)
            self.remaining -= 1
            if self.remaining == 0:
                assert expected[field] != wrong
                expected[field] = wrong
            return expected

    negative = LeafChecker(capture=False, model=WrongExpectedOnce())
    for identity, driven, sample, before in frames[:-1]:
        negative.expect(identity)
        compare(negative, identity, driven, sample, before=before)

    identity, driven, sample, before = frames[-1]
    assert identity == result.identity
    negative.expect(identity)
    counts = coverage_counts(negative)
    with pytest.raises(ScoreboardMismatch, match=field) as rejected:
        compare(negative, identity, driven, sample, before=before)
    assert any(repr(identity) in note for note in rejected.value.__notes__)
    assert coverage_counts(negative) == counts
    with pytest.raises(IncompleteObservations, match="unsettled"):
        negative.finish()


async def test_obligations_reject_early_wrong_phase_and_incomplete_samples(
    l2_slice0_pipeline_env, native_observations
):
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.checker import (
        IncompleteObservations,
        LeafChecker,
        ObservationError,
    )

    await l2_slice0_pipeline_env.edge(BASE)
    (frames, compare) = native_observations
    (early_id, early_drive, early_sample, _), (
        edge_id,
        drive,
        sample,
        before,
    ) = frames
    assert (early_id.phase, edge_id.phase) == (Phase.BEFORE_EDGE, Phase.EDGE)
    assert before is early_sample

    checker = LeafChecker(capture=False)
    checker.expect(early_id, edge_id)
    with pytest.raises(ObservationError, match="out-of-order"):
        compare(checker, edge_id, drive, sample, before=before)
    compare(checker, early_id, early_drive, early_sample)
    with pytest.raises(ObservationError, match="duplicate observation"):
        compare(checker, early_id, early_drive, early_sample)

    counts = coverage_counts(checker)
    with pytest.raises(ObservationError, match="unexpected clock/observation phase"):
        compare(checker, edge_id, drive, early_sample, before=before)
    missing_ack = {
        name: value
        for name, value in sample.outputs.items()
        if name != "mbist_ack"
    }
    with pytest.raises(ObservationError, match="did not include all leaf pins"):
        compare(
            checker,
            edge_id,
            drive,
            replace(sample, outputs=missing_ack),
            before=before,
        )
    with pytest.raises(IncompleteObservations, match="unsettled"):
        checker.finish()
    assert coverage_counts(checker) == counts

    real = compare(checker, edge_id, drive, sample, before=before)
    assert real.read_data == 0
    checker.finish()


def test_leaf_input_construction():
    assert Payload() == Payload(0, 0, 0, 0)
    assert LeafInputs() == LeafInputs(Command(), ChildResponse(), ChildResponse(), 0)
    assert Command(
        array=0, request=1, write_enable=1, payload=Payload()
    ).payload == Payload()

    for construct, kwargs, message in (
        (Payload, {"write_address": 0}, "read_address"),
        (
            Payload,
            {
                "write_address": None,
                "read_address": 0,
                "byte_enable": 0,
                "write_data": 0,
            },
            "integer",
        ),
        (Command, {"request": 1}, "requires array"),
        (Command, {"broadcast": 1}, "requires array"),
        (Command, {"array": 0, "read_enable": 1}, "requires payload"),
        (Command, {"array": 0, "payload": {}}, "must be a Payload"),
        (LeafInputs, {"command": {}}, "must be a Command"),
        (LeafInputs, {"directory": None}, "Directory response"),
        (LeafInputs, {"data_storge": ChildResponse()}, "unexpected keyword"),
    ):
        with pytest.raises(TypeError, match=message):
            construct(**kwargs)

    for construct, kwargs, message in (
        (
            Payload,
            {
                "write_address": 1 << 13,
                "read_address": 0,
                "byte_enable": 0,
                "write_data": 0,
            },
            "13-bit",
        ),
        (Command, {"array": 1 << 6}, "6-bit"),
        (ChildResponse, {"ack": -1}, "1-bit"),
        (ChildResponse, {"read_data": 1 << 148}, "148-bit"),
        (
            LeafInputs,
            {"data_storage": ChildResponse(read_data=1 << 137)},
            "137-bit",
        ),
    ):
        with pytest.raises(ValueError, match=message):
            construct(**kwargs)


async def test_public_api_admission_and_reset_windows(l2_slice0_pipeline_env, monkeypatch):
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.driver import LeafDriver

    sent = []
    driver_send = LeafDriver.send

    async def record_send(driver, frame):
        sent.append(frame)
        return await driver_send(driver, frame)

    monkeypatch.setattr(LeafDriver, "send", record_send)

    for operation in (l2_slice0_pipeline_env.window, l2_slice0_pipeline_env.edge, l2_slice0_pipeline_env.reset):
        with pytest.raises(TypeError, match="expected LeafInputs"):
            await operation({"command": BASE.command})
    with pytest.raises(ValueError, match="change reset in a low window"):
        await l2_slice0_pipeline_env.edge(replace(BASE, reset=1))
    assert sent == []
    await l2_slice0_pipeline_env.finish()

    # Reset assertion and release remain adjacent even with a waiting window.
    (asserted, released), window = await asyncio.gather(
        l2_slice0_pipeline_env.reset(BASE), l2_slice0_pipeline_env.window(BASE)
    )
    assert sent == [replace(BASE, reset=1), BASE, BASE]
    for occurrence, observation in enumerate(
        (asserted, released, window), start=1
    ):
        assert observation.identity.occurrence == occurrence
        assert observation.identity.phase is Phase.WINDOW
        assert observation.identity.edge == 0
        assert observation.identity.reset_generation == 1
        assert (
            observation.directory,
            observation.data_storage,
            observation.ack,
        ) == (Command(), Command(), 0)

    # A low-request broadcast with maximum values is within the leaf domain.
    wide = Payload(0x1FFF, 0x1FFF, 0xFF, (1 << 148) - 1)
    broadcast = LeafInputs(
        command=Command(
            array=0x3F,
            broadcast=1,
            write_enable=1,
            read_enable=1,
            payload=wide,
        ),
        directory=ChildResponse(ack=1, read_data=(1 << 148) - 1),
        data_storage=ChildResponse(ack=1, read_data=(1 << 137) - 1),
    )
    result = await l2_slice0_pipeline_env.edge(broadcast)
    assert sent[-1] == broadcast
    assert result.identity.occurrence == 5
    assert result.identity.edge == 1
    assert result.identity.phase is Phase.EDGE
    assert result.directory == Command(
        0x1F, 1, 0, 1, 1, Payload(0x3FF, 0x3FF, 0xFF, (1 << 148) - 1)
    )
    assert result.data_storage == Command(
        0x3F, 1, 0, 1, 1, Payload(0x1FFF, 0x1FFF, 1, (1 << 137) - 1)
    )
    assert (result.ack, result.read_data) == (0, 0)
    await l2_slice0_pipeline_env.finish()
