"""Real DataStorage binding and same-phase transaction environment checks."""

import asyncio
from contextlib import nullcontext
from dataclasses import replace

import pytest
from toffee import Execution
from toffee.backend import RunLimit
from toffee.triggers import ClockCycles, FallingEdge, RisingEdge, ValueChange

from suites.cache.l2.testbenches.data_storage import env as env_module
from suites.cache.l2.testbenches.data_storage.coverage import ComparisonOutcome
from suites.cache.l2.testbenches.data_storage.env import DataStorageEnv
from suites.cache.l2.testbenches.data_storage.env.backend import DataStorageClockBackend
from suites.cache.l2.testbenches.data_storage.env.bundle import DataStorageBundle, PORT_SPECS
from suites.cache.l2.testbenches.data_storage.env.driver import DataStorageDriver
from suites.cache.l2.testbenches.data_storage.transactions import MainRequest, MbistCommand, ReadResponse, SliceControls


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_matches_native_export(data_storage_native_dut):
    bundle = DataStorageBundle(data_storage_native_dut)
    assert len(PORT_SPECS) == 77
    for name, spec in PORT_SPECS.items():
        signal = bundle[name]
        assert (signal.W() or 1) == spec.width, name
        assert bool(signal.IsInIO()) == (spec.direction == "input"), name
        assert bool(signal.IsOutIO()) == (spec.direction == "output"), name
        assert signal is getattr(data_storage_native_dut, name), name

    DataStorageDriver(bundle)
    with pytest.raises(ValueError, match="^DataStorage input 'io_en' is already claimed$"):
        bundle.claim_inputs("second_driver", ("io_en",))
    with pytest.raises(ValueError, match="^driver 'output_owner' cannot claim output 'io_rdata_data'$"):
        bundle.claim_inputs("output_owner", ("io_rdata_data",))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_execution_advances_native_xclock_edge(data_storage_native_dut):
    class ObservedBackend(DataStorageClockBackend):
        def __init__(self, clock):
            super().__init__(clock)
            self.hit_counts = set()

        def _convert_native_result(self, result, *args, **kwargs):
            self.hit_counts.add(result.hits.size())
            return super()._convert_native_result(result, *args, **kwargs)

    async def wait_for(trigger):
        return await trigger

    clock = data_storage_native_dut.GetXClock()
    backend = ObservedBackend(clock)
    before = clock.GetHalfTick()
    try:
        async with Execution(backend):
            rising = await RisingEdge(data_storage_native_dut.clock)
            assert rising.tick == clock.GetHalfTick()
            assert rising.tick > before
            assert rising.phase.name == "RISING_STABLE"
            assert rising.source is data_storage_native_dut.clock
            assert data_storage_native_dut.clock.value == 1

            falling = await FallingEdge(data_storage_native_dut.clock)
            assert falling.tick == clock.GetHalfTick()
            assert falling.tick == rising.tick + 1
            assert falling.phase.name == "FALLING_STABLE"
            assert data_storage_native_dut.clock.value == 0

            edge, cycles = await asyncio.gather(
                wait_for(RisingEdge(data_storage_native_dut.clock)),
                wait_for(ClockCycles(data_storage_native_dut.clock, 1)),
            )
            assert edge.tick == cycles.tick == falling.tick + 1
            assert edge.phase == cycles.phase
            assert edge.event_id != cycles.event_id

            low = await ValueChange(data_storage_native_dut.clock, sample=FallingEdge(data_storage_native_dut.clock))
            high = await ValueChange(data_storage_native_dut.clock, sample=RisingEdge(data_storage_native_dut.clock))
            assert low.value == 0
            assert high.value == 1
            assert low.tick == edge.tick + 1
            assert high.tick == low.tick + 1
        assert {1, 2} <= backend.hit_counts, backend.hit_counts
    finally:
        backend.close()
    assert not clock.IsControlled()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_backend_converts_native_run_limit_without_hits(data_storage_native_dut):
    clock = data_storage_native_dut.GetXClock()
    backend = DataStorageClockBackend(clock)
    before = clock.GetHalfTick()
    try:
        result = backend.run_until(RunLimit(1))
        assert clock.GetHalfTick() == before + 1
        assert result.advanced_ticks == 1
        assert result.stop_reason.name == "RUN_LIMIT"
        assert not result.hits
    finally:
        backend.close()
    assert not clock.IsControlled()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_captures_all_fields_at_related_clock_phases(data_storage_env):
    result = await data_storage_env.request(
        MainRequest(
            uid="env-en-only",
            enable=True,
            valid=False,
            write=False,
            way=3,
            set_index=4,
            payload=0x1234,
        ),
        diagnostic=True,
    )

    assert not result.accepted
    assert result.rising.phase == "rising"
    assert result.falling.phase == "falling"
    assert result.rising.epoch == result.falling.epoch
    assert result.rising.cycle == result.falling.cycle
    assert result.rising.tick < result.falling.tick
    assert len(result.rising.values) == len(PORT_SPECS)
    assert len(result.falling.values) == len(PORT_SPECS)
    assert result.rising["io_en"] == 1
    assert result.rising["io_req_valid"] == 0
    assert result.rising["io_req_bits_way"] == 3
    assert result.rising["io_req_bits_set"] == 4
    assert result.rising["io_wdata_data"] == 0x1234
    assert result.falling["io_en"] == 1
    assert result.falling["io_req_valid"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_delivers_first_mbist_ack_on_request_edge(data_storage_env):
    # The accepted input design document, P-MBIST-SELECT, describes
    # request sampling and ACK separately from target access and data capture.
    command = MbistCommand(
        uid="env-ack-rise",
        request=True,
        all_slices=False,
        array=0x1B,
        read=False,
        write=False,
        address=0,
        read_address=0,
        byte_enable=False,
        data=0,
    )
    assert await data_storage_env.sample_mbist_ack(command)
    idle = replace(command, uid="env-ack-fall", request=False)
    assert not await data_storage_env.sample_mbist_ack(idle)


_READ_BASIS = (
    "docs/spec/design/data_storage.md P-STORAGE/P-READ (inferred), "
    "docs/spec/verification/data_storage.md S-READ-WINDOW, and the isolated clean "
    "write stimulus provide the expected payload and its read window"
)


async def _prepare_isolated_read(agent):
    # P-INGRESS/P-HOLD: separate same-bank requests with an idle cycle.
    payload = int(
        "208811f0987432de745007a0e37e46a9"
        "ad9851140033d52251bc2c770b9daefe"
        "64de90275a610ccc4fb8686c0bdb83d2"
        "e873dca8b772c8ebf347c16f42280d19",
        16,
    )
    write = MainRequest(
        uid="env-preload", enable=True, valid=True, write=True,
        way=3, set_index=146, payload=payload,
    )
    ingress = await agent.request(write)
    assert ingress.accepted
    assert ingress.uid == write.uid
    assert not agent.outstanding  # The write has no leaf response.
    await agent.advance()
    return replace(write, uid="env-read", write=False, payload=0), payload, ingress


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_settles_accepted_read_at_first_response_window(data_storage_env):
    read, payload, preload = await _prepare_isolated_read(data_storage_env)
    response = await data_storage_env.read(
        read, expected_payload=payload, expected_error=False, basis=_READ_BASIS,
    )
    assert response == ReadResponse(
        uid=read.uid,
        epoch=preload.rising.epoch,
        cycle=preload.rising.cycle + 3,
        tick=preload.rising.tick + 6,
        payload=payload,
        error=False,
    )
    assert not data_storage_env.outstanding
    data_storage_env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_single_payload_error_at_first_response_window(
    data_storage_native_dut, monkeypatch, record_property,
):
    async with DataStorageEnv(data_storage_native_dut) as agent:
        read, payload, preload = await _prepare_isolated_read(agent)
        decode = agent.monitor.read_response
        observed = []

        def observe_response(uid, snapshot):
            response = decode(uid, snapshot)
            observed.append(response)
            return response

        monkeypatch.setattr(agent.monitor, "read_response", observe_response)
        with pytest.raises(AssertionError, match=r"\Adata_storage mismatch\n  mode: DIRECT") as error:
            await agent.read(
                read, expected_payload=payload ^ 1, expected_error=False, basis=_READ_BASIS,
            )
        assert observed == [ReadResponse(
            uid=read.uid,
            epoch=preload.rising.epoch,
            cycle=preload.rising.cycle + 3,
            tick=preload.rising.tick + 6,
            payload=payload,
            error=False,
        )]
        comparisons = [
            (entry.checkpoint, entry.phase, entry.outcome)
            for entry in agent.checker.coverage.comparisons
            if entry.stamp.uid == read.uid
        ]
        assert comparisons == [
            ("ENV-DRIVER-INPUTS", "rising-sample", ComparisonOutcome.PASS),
            ("ENV-READ-WINDOW", "rising-sample", ComparisonOutcome.FAIL),
        ]
        assert agent.outstanding == {read.uid}
        differences = str(error.value).split("  differences:\n", 1)[1].split("  status:", 1)[0]
        assert differences.splitlines() == [f"    payload: expected {payload ^ 1}, actual {payload}"]
        record_property("expected_read_window_rejection", f"{read.uid}: {error.value}")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_falling_read_sample_and_accepts_rising(data_storage_env):
    read, payload, _ = await _prepare_isolated_read(data_storage_env)
    ingress = await data_storage_env.request(read)
    assert ingress.accepted
    sample = await data_storage_env.advance()

    with pytest.raises(ValueError, match="^ordinary read response must use a rising-edge snapshot$"):
        data_storage_env.monitor.read_response(read.uid, sample.falling)
    assert data_storage_env.outstanding == {read.uid}

    actual = data_storage_env.monitor.read_response(read.uid, sample.rising)
    expected = ReadResponse(
        uid=read.uid,
        epoch=ingress.rising.epoch,
        cycle=ingress.rising.cycle + 1,
        tick=ingress.rising.tick + 2,
        payload=payload,
        error=False,
    )
    data_storage_env.complete(
        read.uid, expected=expected, actual=actual, basis=_READ_BASIS,
        checkpoint="ENV-READ-WINDOW", phase="rising-sample",
    )
    assert not data_storage_env.outstanding


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_requires_live_uid_and_rejects_unsettled_or_duplicate_completion(data_storage_env):
    read, payload, _ = await _prepare_isolated_read(data_storage_env)
    ingress = await data_storage_env.request(read)
    assert ingress.accepted
    sample = await data_storage_env.advance()
    actual = data_storage_env.monitor.read_response(read.uid, sample.rising)
    expected = ReadResponse(
        uid=read.uid,
        epoch=ingress.rising.epoch,
        cycle=ingress.rising.cycle + 1,
        tick=ingress.rising.tick + 2,
        payload=payload,
        error=False,
    )
    comparison = {
        "expected": expected,
        "actual": actual,
        "basis": _READ_BASIS,
        "checkpoint": "ENV-READ-WINDOW",
        "phase": "rising-sample",
    }
    with pytest.raises(ValueError, match="^transaction 'wrong-read' has no live completion obligation$"):
        data_storage_env.complete("wrong-read", **comparison)
    assert data_storage_env.outstanding == {read.uid}
    with pytest.raises(AssertionError) as unsettled:
        data_storage_env.finish()
    assert str(unsettled.value) == f"unsettled accepted transaction UIDs: {[read.uid]!r}"
    assert data_storage_env.outstanding == {read.uid}

    data_storage_env.complete(read.uid, **comparison)
    assert not data_storage_env.outstanding
    with pytest.raises(ValueError, match="^transaction 'env-read' has no live completion obligation$"):
        data_storage_env.complete(read.uid, **comparison)
    data_storage_env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    ("fail_in_body", "fail_in_cleanup"),
    [
        pytest.param(False, False, id="normal"),
        pytest.param(True, False, id="exception"),
        pytest.param(False, True, id="cleanup-error"),
        pytest.param(True, True, id="body-and-cleanup-error"),
    ],
)
async def test_environment_releases_native_clock_on_exit(
    data_storage_native_dut, fail_in_body, fail_in_cleanup, monkeypatch, record_property,
):
    clock = data_storage_native_dut.GetXClock()
    body_error = RuntimeError("environment body failed")
    cleanup_error = OSError("independent Execution cleanup error")

    if fail_in_cleanup:
        class FailingCleanupExecution(Execution):
            async def __aexit__(self, exc_type, exc, traceback):
                await super().__aexit__(exc_type, exc, traceback)
                raise cleanup_error

        monkeypatch.setattr(env_module, "Execution", FailingCleanupExecution)

    expected_error = body_error if fail_in_body else cleanup_error if fail_in_cleanup else None
    outcome = (
        pytest.raises(type(expected_error))
        if expected_error is not None
        else nullcontext()
    )
    with outcome as raised:
        async with DataStorageEnv(data_storage_native_dut) as agent:
            cycle = await agent.advance()
            assert clock.IsControlled()
            assert cycle.rising.tick + 1 == cycle.falling.tick
            if fail_in_body:
                raise body_error

    assert not clock.IsControlled()
    if expected_error is not None:
        assert raised.value is expected_error
    if fail_in_body and fail_in_cleanup:
        note = f"DataStorage environment cleanup also failed: {cleanup_error!r}"
        assert raised.value.__notes__ == [note]
        record_property("preserved_body_error", str(raised.value))
        record_property("preserved_cleanup_error", note)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_invalid_main_request_has_no_effect_and_uid_can_be_retried(data_storage_env):
    before = await data_storage_env.advance()
    write = MainRequest("api-write", True, True, True, 7, 1023, 1 << 511)
    for fields, error, field in (
        ({"uid": " "}, ValueError, "uid"),
        ({"uid": 7}, TypeError, "uid"),
        ({"enable": 1}, TypeError, "enable"),
        ({"valid": "yes"}, TypeError, "valid"),
        ({"write": 0}, TypeError, "write"),
        ({"way": True}, TypeError, "way"),
        ({"way": 8}, ValueError, "way"),
        ({"set_index": 1024}, ValueError, "set_index"),
        ({"payload": 1 << 512}, ValueError, "payload"),
    ):
        with pytest.raises(error, match=field):
            await data_storage_env.request(replace(write, **fields))
    with pytest.raises(TypeError, match="MainRequest"):
        await data_storage_env.request({"uid": write.uid})
    with pytest.raises(TypeError, match="unexpected keyword"):
        await data_storage_env.request(write, unknown=True)
    with pytest.raises(ValueError, match="mixed ordinary qualification"):
        await data_storage_env.request(replace(write, valid=False))
    with pytest.raises(TypeError, match="diagnostic"):
        await data_storage_env.request(write, diagnostic=1)

    first = await data_storage_env.write(write)
    assert first.rising.tick == before.rising.tick + 2
    assert first.accepted_bank == 1
    data_storage_env.finish()

    gap = await data_storage_env.advance()
    assert gap.rising.tick == first.rising.tick + 2
    read = replace(write, uid="api-read", write=False, payload=0)
    for expected_payload, expected_error, basis, error in (
        (True, False, _READ_BASIS, TypeError),
        (0, 0, _READ_BASIS, TypeError),
        (0, False, None, TypeError),
        (0, False, "", ValueError),
    ):
        with pytest.raises(error):
            await data_storage_env.read(
                read, expected_payload=expected_payload, expected_error=expected_error, basis=basis,
            )
    response = await data_storage_env.read(
        read, expected_payload=write.payload, expected_error=False, basis=_READ_BASIS,
    )
    assert response.tick == gap.rising.tick + 4

    # Keep the production storage history isolated. In this next sequence,
    # only the request presentation is being checked by the API selftest.
    anchor = await data_storage_env.write(replace(write, uid="api-anchor", set_index=1019, payload=0x53))
    probe = replace(write, uid="api-same-bank", set_index=1021, payload=0x25)
    with pytest.raises(ValueError, match="adjacent same-bank"):
        await data_storage_env.write(probe)
    diagnostic = await data_storage_env.write(probe, diagnostic=True)
    assert diagnostic.diagnostic and diagnostic.accepted_bank == 1
    assert diagnostic.rising.tick == anchor.rising.tick + 2

    with pytest.raises(ValueError, match="reused transaction uid"):
        await data_storage_env.write(probe, diagnostic=True)
    assert (await data_storage_env.advance()).rising.tick == diagnostic.rising.tick + 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_mbist_and_slice_inputs_are_validated_before_any_write(data_storage_env):
    before = await data_storage_env.advance()
    command = MbistCommand("api-command", True, False, 0x1A, False, False, 0, 0, False, 0)
    for fields, error, field in (
        ({"request": 1}, TypeError, "request"),
        ({"byte_enable": "true"}, TypeError, "byte_enable"),
        ({"array": 64}, ValueError, "array"),
        ({"address": -1}, ValueError, "address"),
        ({"read_address": 8192}, ValueError, "read_address"),
        ({"data": 1 << 137}, ValueError, "data"),
    ):
        with pytest.raises(error, match=field):
            await data_storage_env.command(replace(command, **fields))
    with pytest.raises(TypeError, match="memory_clock_hold"):
        data_storage_env.controls(SliceControls(7, hold=True, memory_clock_hold="enabled"))
    with pytest.raises(ValueError, match="slice_index"):
        data_storage_env.controls(SliceControls(8))
    with pytest.raises(ValueError, match="both sources low"):
        data_storage_env.controls(SliceControls(7, auxiliary_clock=True, auxiliary_clock_bypass=True))

    # Out-of-table selection still samples request. With no command
    # direction enabled, ACK provides no observed read or write result.
    sampled = await data_storage_env.command(command)
    assert sampled.uid == command.uid
    assert sampled.rising.tick == before.rising.tick + 2
    assert sampled.ack
    assert data_storage_env.observed_controls(7) == SliceControls(7)
    assert not data_storage_env.outstanding
    assert not await data_storage_env.sample_mbist_ack(replace(command, uid="api-withdraw", request=False))

    controls = SliceControls(7, bypass=True, memory_clock_hold=True)
    data_storage_env.controls(controls)
    await data_storage_env.advance()
    assert data_storage_env.observed_controls(7) == controls
    assert data_storage_env.observed_controls(6) == SliceControls(6)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_rejects_other_transactions_while_driver_is_waiting(data_storage_env, monkeypatch):
    write = MainRequest("api-locked", True, True, True, 0, 0, 9)
    send = data_storage_env.driver.send
    started = asyncio.Event()
    resume = asyncio.Event()

    async def wait_then_send(transaction):
        started.set()
        await resume.wait()
        return await send(transaction)

    monkeypatch.setattr(data_storage_env.driver, "send", wait_then_send)
    task = asyncio.create_task(data_storage_env.write(write))
    await started.wait()
    try:
        with pytest.raises(RuntimeError, match="another DataStorage operation"):
            await data_storage_env.advance()
        with pytest.raises(RuntimeError, match="another DataStorage operation"):
            data_storage_env.controls(SliceControls(0, hold=True))
        with pytest.raises(RuntimeError, match="another DataStorage operation"):
            data_storage_env.finish()
    finally:
        resume.set()
        result = await task
    assert result.uid == write.uid and result.accepted
    assert data_storage_env.observed_controls(0) == SliceControls(0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_reset_cancels_only_named_reads_that_have_not_reached_the_window(data_storage_env):
    read, payload, _ = await _prepare_isolated_read(data_storage_env)
    ingress = await data_storage_env.request(read)
    with pytest.raises(ValueError, match="explicit cancellation"):
        await data_storage_env.reset()
    assert data_storage_env.outstanding == {read.uid}
    reset = await data_storage_env.reset(cancel_read_uids=(read.uid,))
    assert reset.cancelled_uids == {read.uid}
    assert reset.asserted.rising.tick == ingress.rising.tick + 2
    assert reset.asserted.rising.epoch == ingress.rising.epoch + 1
    assert reset.released.rising.epoch == reset.asserted.rising.epoch
    assert reset.asserted.rising.outputs.payload == 0
    assert reset.asserted.rising.outputs.error is False
    assert reset.asserted.rising.outputs.mbist_ack is False
    assert reset.asserted.rising.outputs.mbist_data == 0
    assert not data_storage_env.outstanding

    new_read = replace(read, uid="api-recovered")
    issued = await data_storage_env.request(new_read)
    sample = await data_storage_env.advance()
    with pytest.raises(ValueError, match="after its response window"):
        await data_storage_env.reset(cancel_read_uids=(new_read.uid,))
    assert data_storage_env.outstanding == {new_read.uid}
    recovered = data_storage_env.check_read(
        new_read.uid, expected_payload=payload, expected_error=False, basis=_READ_BASIS,
    )
    assert recovered.tick == sample.rising.tick == issued.rising.tick + 2
    assert recovered.epoch == reset.released.rising.epoch
    assert not data_storage_env.outstanding


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_checks_independent_read_windows_during_alternating_requests(data_storage_env):
    first_payload = (0x11 << 384) | (0x23 << 256) | (0x47 << 128) | 0x81
    second_payload = (0x56 << 384) | (0xA8 << 256) | (0xCE << 128) | 0x12
    first = MainRequest("api-bank0-write", True, True, True, 3, 24, first_payload)
    second = MainRequest("api-bank1-write", True, True, True, 3, 25, second_payload)
    assert (await data_storage_env.write(first)).accepted_bank == 0
    assert (await data_storage_env.write(second)).accepted_bank == 1
    await data_storage_env.advance()

    bank0 = await data_storage_env.request(replace(first, uid="api-bank0-read", write=False, payload=0))
    bank1 = await data_storage_env.request(replace(second, uid="api-bank1-read", write=False, payload=0))
    assert data_storage_env.outstanding == {bank0.uid, bank1.uid}
    actual0 = data_storage_env.check_read(
        bank0.uid, expected_payload=first_payload, expected_error=False, basis=_READ_BASIS,
    )
    assert actual0.tick == bank1.rising.tick == bank0.rising.tick + 2
    assert data_storage_env.outstanding == {bank1.uid}

    observed = await data_storage_env.advance()
    actual1 = data_storage_env.check_read(
        bank1.uid, expected_payload=second_payload, expected_error=False, basis=_READ_BASIS,
    )
    assert actual1.tick == observed.rising.tick == bank1.rising.tick + 2
    data_storage_env.finish()



@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_observation_catalog(data_storage_native_dut):
    """Check the native read-only observation surface used by the monitor."""
    catalog = set(data_storage_native_dut.GetInternalSignalList())
    assert catalog
    for bank in range(2):
        for local_slice in range(4):
            base = f"DataStorageDut_top.DataStorage.arrays_{bank}.array_0_0_{local_slice}.array"
            clock = data_storage_native_dut.GetInternalSignal(f"{base}.RW0_clk")
            assert clock is not None and (clock.W() or 1) == 1
            path = f"{base}.array_ext.Memory"
            assert path in catalog
            memory = data_storage_native_dut.GetInternalSignal(path, is_array=True)
            assert memory.Size() == 4096
            assert memory.Data(0).W() == memory.Data(4095).W() == 137
    print(f"wave format={data_storage_native_dut.GetWaveFormat()!r}, internal signals={len(catalog)}")


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_target_phase(data_storage_env):
    """Calibrate settled low/main-rise/fall samples against a known write/read."""
    async def observe(operation):
        result = await operation
        for sample in (result.before, result.rising, result.falling):
            if sample is None:
                continue
            bank = sample.fabric.banks[0]
            target = sample.fabric.slices[0]
            print(sample.cycle, sample.tick, sample.phase, sample.fabric.main_clock,
                  bank.accepting, bank.holding, bank.read, bank.write, bank.address,
                  target.clock, target.enabled, target.write, target.address, target.latched_address,
                  hex(target.wdata), hex(sample.outputs.payload), sample.outputs.error)
        return result

    await observe(data_storage_env.advance())
    write = MainRequest("phase-write", True, True, True, 3, 26, 0xA544)
    committed = await observe(data_storage_env.write(write))
    await observe(data_storage_env.advance())
    read = replace(write, uid="phase-read", write=False, payload=0)
    await observe(data_storage_env.request(read))
    window = await observe(data_storage_env.advance())
    assert committed.before is not None
    assert not committed.before.fabric.slices[0].clock
    assert committed.rising.fabric.slices[0].clock
    assert not committed.falling.fabric.slices[0].clock
    target = committed.rising.fabric.slices[3]
    assert target.latched_address == 1549
    assert target.latched_word & ((1 << 128) - 1) == 0xA544
    assert window.rising.outputs.payload == write.payload
    data_storage_env.check_read(read.uid, expected_payload=write.payload, expected_error=False,
                   basis="Distinct known input write", checkpoint="C-READ-WINDOW")
