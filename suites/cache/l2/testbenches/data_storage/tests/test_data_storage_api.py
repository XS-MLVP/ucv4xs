"""Exercise the DataStorage leaf via transactions and the independent input ledger."""

import asyncio
from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.data_storage.transactions import MainRequest, MbistCommand


_READ_BASIS = (
    "Independent input history and inferred P-INGRESS/P-STORAGE/P-READ/P-ECC "
    "in ut_project/docs/spec/design/data_storage.md"
)
_RESET_BASIS = (
    "Quiet reset with retained input history and inferred P-RESET "
    "in ut_project/docs/spec/design/data_storage.md"
)
_ACK_BASIS = (
    "Leaf command sampling and inferred P-MBIST-SELECT "
    "in ut_project/docs/spec/design/data_storage.md"
)
_WORD_A = (1 << 511) | (0x83 << 384) | (0x35 << 256) | (0x29 << 128) | 0x17
_WORD_B = (1 << 383) | (0x41 << 384) | (0x92 << 256) | (0x63 << 128) | 0xB4
_WAY_GUARD = (0x721 << 384) | (0x19 << 256) | (0x145 << 128) | 0x32
_ROW_GUARD = (0x304 << 384) | (0x85 << 256) | (0x63 << 128) | (1 << 127) | 0x91
_REWRITE = (0x158 << 384) | (0x247 << 256) | (0x369 << 128) | 0x48C


def _write(uid, way, set_index, payload):
    return MainRequest(uid, True, True, True, way, set_index, payload)


def _read(uid, written_row):
    return replace(written_row, uid=uid, write=False, payload=0)


class _History:
    """Match planned main-clock edges to one same-phase observation per edge."""

    def __init__(self, data_storage_env, model):
        self.env = data_storage_env
        self.model = model
        self.cycle = 0
        self.tick_origin = None
        self.events = []

    def _edge(self):
        self.cycle += 1
        return self.cycle, 2 * (self.cycle - 1)

    @staticmethod
    async def _observe(operation):
        async with asyncio.timeout(10):
            return await operation

    def _check_window(self, planned, sample, read_checkpoint):
        assert sample.phase == "rising"
        assert (sample.epoch, sample.cycle, sample.tick) == (
            planned.epoch, planned.cycle, self.tick_origin + planned.tick,
        )
        if planned.uid is None:
            self.env.check_outputs(
                sample, payload=planned.payload, error=planned.error,
                basis=_READ_BASIS, checkpoint="C-READ-EMPTY",
            )
            return None

        expected = replace(planned.response(), tick=self.tick_origin + planned.tick)
        response = self.env.check_read_response(
            expected, basis=_READ_BASIS, checkpoint=read_checkpoint,
        )
        self.events.append(
            f"{read_checkpoint} {response.uid} e{response.epoch}/c{response.cycle}/t{response.tick} "
            f"payload=0x{response.payload:x} error={int(response.error)}"
        )
        return response

    async def step(self, request=None, *, read_checkpoint="C-READ-WINDOW"):
        planned = self.model.step(*self._edge(), request)
        if request is None:
            observed = await self._observe(self.env.advance())
        elif request.write:
            observed = await self._observe(self.env.write(request))
        else:
            observed = await self._observe(self.env.request(request))

        if self.tick_origin is None:
            # Align the backend tick clock on the opening idle edge only.
            self.tick_origin = observed.rising.tick
        if request is not None:
            assert (observed.uid, observed.accepted, observed.accepted_bank) == (
                planned.offered_uid, planned.ingress_bank is not None, planned.ingress_bank,
            )
            self.events.append(
                f"C-INGRESS-QUAL {observed.uid} e{observed.rising.epoch}/"
                f"c{observed.rising.cycle}/t{observed.rising.tick} bank={observed.accepted_bank}"
            )
        return self._check_window(planned.window, observed.rising, read_checkpoint)

    async def readback(self, uid, written_row, *, checkpoint="C-READ-WINDOW"):
        await self.step(_read(uid, written_row))
        return await self.step(read_checkpoint=checkpoint)

    async def reset(self, uid):
        cancel = (uid,)
        asserted = self.model.quiet_reset(*self._edge(), cancel_read_uids=cancel)
        released = self.model.step(*self._edge()).window
        assert self.env.outstanding == {uid}
        observed = await self._observe(self.env.reset(cancel_read_uids=cancel))
        assert observed.cancelled_uids == {uid}
        assert not self.env.outstanding
        for window, cycle in ((asserted, observed.asserted), (released, observed.released)):
            self._check_window(window, cycle.rising, "C-READ-WINDOW")
            self.env.check_outputs(
                cycle.rising, payload=window.payload, error=window.error,
                mbist_ack=False, mbist_data=0, basis=_RESET_BASIS, checkpoint="C-RESET-CLEAR",
                uid=uid,
            )
        self.events.append(
            f"C-RESET-CLEAR cancelled {uid} e{asserted.epoch}/c{asserted.cycle}/"
            f"t{observed.asserted.rising.tick}; released c{released.cycle}"
        )

    async def ack(self, level, command=None):
        planned = self.model.step(*self._edge()).window
        if command is None:
            observed = await self._observe(self.env.advance())
            uid = None
        else:
            observed = await self._observe(self.env.command(command))
            assert observed.uid == command.uid
            uid = observed.uid
        self._check_window(planned, observed.rising, "C-READ-WINDOW")
        self.env.check_outputs(
            observed.rising, mbist_ack=level, basis=_ACK_BASIS, checkpoint="C-MBIST-ACK", uid=uid,
        )
        self.events.append(
            f"C-MBIST-ACK {uid or 'held-level'} c{planned.cycle}/t{observed.rising.tick} "
            f"ack={int(observed.rising.outputs.mbist_ack)}"
        )

    async def finish(self):
        await self.step()
        assert not self.env.outstanding
        self.env.finish()
        print("\n".join(self.events))
        print(f"settled with no outstanding UIDs after {self.cycle} planned main edges")


@pytest.fixture
def history(data_storage_env, data_storage_reference_model):
    return _History(data_storage_env, data_storage_reference_model)


@pytest.mark.api
@pytest.mark.scenario("S-INGRESS-QUAL", "S-READ-WINDOW", "S-ECC-CLEAN")
async def test_isolated_write_then_first_read_window(history):
    await history.step()
    row = _write("isolated-write", 7, 1023, _WORD_A)
    await history.step(row)
    await history.step()
    await history.readback("isolated-read", row, checkpoint="C-READ-WINDOW")
    await history.finish()


@pytest.mark.api
@pytest.mark.scenario("S-INGRESS-QUAL", "S-READ-WINDOW", "S-ECC-CLEAN")
async def test_bank_way_row_and_slice_isolation(history):
    await history.step()
    bank0 = _write("bank0", 2, 26, _WORD_A)
    bank1 = _write("bank1", 2, 27, _WORD_B)
    way_guard = _write("way-guard", 3, 26, _WAY_GUARD)
    row_guard = _write("row-guard", 2, 28, _ROW_GUARD)
    for row in (bank0, bank1, way_guard, row_guard):
        await history.step(row)
        await history.step()
    await history.readback("bank0-original", bank0)

    rewritten = replace(bank0, uid="bank0-rewrite", payload=_REWRITE)
    await history.step(rewritten)
    await history.step()
    for row in (rewritten, bank1, way_guard, row_guard):
        await history.readback(f"{row.uid}-read", row, checkpoint="C-ECC-CLEAN")
    await history.finish()


@pytest.mark.api
@pytest.mark.scenario("S-READ-EMPTY", "S-READ-WINDOW", "S-ECC-CLEAN")
async def test_qualified_zero_read_between_nonzero_and_empty_windows(history):
    await history.step()
    zero = _write("zero-row", 0, 10, 0)
    nonzero = _write("nonzero-row", 0, 12, _WORD_B)
    for row in (zero, nonzero):
        await history.step(row)
        await history.step()
    await history.readback("before-zero", nonzero)
    zero_response = await history.readback("zero-response", zero, checkpoint="C-READ-EMPTY")
    assert (zero_response.uid, zero_response.payload, zero_response.error) == ("zero-response", 0, False)
    await history.step()
    await history.readback("after-zero", nonzero)
    await history.finish()


@pytest.mark.api
@pytest.mark.scenario("S-HOLD-ALTERNATE", "S-READ-WINDOW")
async def test_adjacent_banks_each_settle_at_their_own_first_window(history):
    await history.step()
    even = _write("even-initialize", 3, 24, _WORD_A)
    odd = _write("odd-initialize", 3, 25, _WORD_B)
    await history.step(even)
    await history.step(odd)
    await history.step()
    for first, second in ((even, odd), (odd, even)):
        prefix = first.uid
        await history.step(_read(f"{prefix}-first", first))
        response = await history.step(_read(f"{prefix}-second", second))
        assert response.uid == f"{prefix}-first"
        assert history.env.outstanding == {f"{prefix}-second"}
        response = await history.step()
        assert response.uid == f"{prefix}-second"
        await history.step()
    await history.finish()


@pytest.mark.api
@pytest.mark.scenario("S-RESET-CLEAR", "S-RESET-RECOVER", "S-READ-WINDOW")
async def test_quiet_reset_cancels_pending_read_and_retains_written_row(history):
    await history.step()
    row = _write("before-reset-write", 1, 20, _WORD_A)
    neighbor = _write("before-reset-guard", 1, 22, _ROW_GUARD)
    await history.step(row)
    await history.step()
    await history.step(neighbor)
    await history.step()
    await history.readback("before-reset-known-row", row)
    pending = _read("cancelled-read", row)
    await history.step(pending)
    await history.reset(pending.uid)
    recovered = await history.readback("after-reset-new-read", row, checkpoint="C-RESET-RECOVER")
    assert recovered.uid != pending.uid
    await history.readback("after-reset-guard", neighbor, checkpoint="C-RESET-RECOVER")
    await history.finish()


@pytest.mark.api
@pytest.mark.scenario("S-MBIST-ACK")
async def test_mbist_ack_tracks_sampled_request_and_withdrawal(history):
    await history.step()
    # No read or write qualifier. ACK describes the leaf command-sampling edge.
    command = MbistCommand("miss-assert", True, False, 0x1A, False, False, 0, 0, False, 0)
    await history.ack(False)
    await history.ack(True, command)
    await history.ack(True)
    await history.ack(False, replace(command, uid="miss-withdraw", request=False))
    await history.ack(False)
    await history.finish()
