"""Scenario-indexed native tests for active MMIOBridgeEntry scenarios.

Each test builds its expected outputs from the accepted request ledger, the
pure-input model, and the planned peer deliveries before driving the native
DUT.  The environment compares complete N-/N+ snapshots, records only real
valid/ready handshakes, and enforces per-UID completion and a quiet tail.
"""

import os

from dataclasses import replace
import random

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.coverage import CoverageMonitor
from suites.cache.l2.testbenches.mmio_bridge_entry.env.bundle import PORTS
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion,
    CreditQuery,
    EdgeExpectation,
    Handshake,
    Outputs,
    Request,
    Response,
    RxResponse,
    Stimulus,
)


pytestmark = pytest.mark.api


IDLE = Outputs(request_ready=True)
READ_BYTES = bytes(
    lane + byte
    for lane in (0x10, 0x20, 0x30, 0x40)
    for byte in range(8)
)
READ_LANE = int.from_bytes(READ_BYTES[16:24], "little")
RECEIPT = RxResponse(0x132, 0x8, 0, 0, 0, False)
COMP = RxResponse(0x241, 0x4, 0, 0, 0, False)
DBID = RxResponse(0x451, 0x6, 0, 0xA62, 0, True)
COMBINED = replace(DBID, opcode=0x5)


def seeded_rng(request):
    """Return the task seed and a deterministic Python stream for that seed."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    assert type(seed) is int
    return seed, random.Random(seed)


def random_access(rng, size, *, partial=False):
    """Generate an aligned candidate address and a legal byte mask."""
    address = rng.randrange(1 << (48 - size)) << size
    width = 1 << size
    access_mask = ((1 << width) - 1) << (address % 8)
    if not partial:
        return address, access_mask
    mask = access_mask & rng.getrandbits(8)
    return address, mask or access_mask


def read_request(uid=91, **fields):
    request = Request(
        uid=uid,
        opcode=0x4,
        size=3,
        source=0x15,
        address=0x123456780010,
        mm=False,
        nc=False,
        mask=0xFF,
        data=0,
        corrupt=False,
    )
    return replace(request, **fields)


def write_request(uid=92, **fields):
    request = Request(
        uid=uid,
        opcode=0x1,
        size=3,
        source=2,
        address=0x2028,
        mm=True,
        nc=False,
        mask=0xA5,
        data=0xFE7F3F1F0F070301,
        corrupt=False,
    )
    return replace(request, **fields)


def retry_ack(source=0x641, credit_type=15):
    return RxResponse(source, 0x3, 0, 0, credit_type, False)


def expected_edge(before, after, owner, *fires, checkpoints=()):
    return EdgeExpectation(
        before,
        after,
        owner_uid=owner,
        fires=frozenset(fires),
        checkpoints=frozenset(checkpoints),
    )


class Transaction:
    """Drive one logical transaction from a written edge schedule."""

    def __init__(
        self,
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        request,
        *,
        entry_id=0,
        attempts=1,
    ):
        self.env = mmio_bridge_entry_env
        self.model = mmio_bridge_entry_reference_model
        self.request = request
        self.entry_id = entry_id
        self.read = request.opcode == 0x4
        self.write = request.opcode in (0x0, 0x1)
        self.completion = Completion(
            tx_requests=attempts,
            rx_data=int(self.read),
            tx_data=int(self.write),
            read_receipt=self.read,
            budget=24,
        )
        self.clean_data = mmio_bridge_entry_reference_model.clean_rx_data(READ_BYTES)
        self.busy = Outputs(
            request_ready=False,
            is_read=self.read,
        )
        self.released = replace(self.busy, request_ready=True)
        self.first = replace(
            self.busy,
            tx_request=mmio_bridge_entry_reference_model.tx_request(
                request,
                live_io_id=entry_id,
            ),
        )
        self.sent = replace(
            self.busy,
            rx_data_ready=self.read,
            waiting_for_receipt=self.read,
        )
        self.state = self.first

    async def edge(
        self,
        after,
        *fires,
        before=None,
        checkpoints=(),
        completion=None,
        diagnostic=False,
        **inputs,
    ):
        inputs.setdefault("entry_id", self.entry_id)
        expected = expected_edge(
            self.state if before is None else before,
            after,
            self.request.uid,
            *fires,
            checkpoints=checkpoints,
        )
        actual = await self.env.cycle(
            Stimulus(**inputs),
            expected,
            completion=completion,
            diagnostic=diagnostic,
        )
        self.state = after
        return actual

    async def accept(
        self,
        before=IDLE,
        *,
        offered=False,
        after=None,
        checkpoints=(),
        diagnostic=False,
        **inputs,
    ):
        inputs["request"] = self.request
        await self.edge(
            self.first if after is None else after,
            Handshake.REQUEST,
            before=before,
            checkpoints=checkpoints,
            completion=None if offered else self.completion,
            diagnostic=diagnostic,
            **inputs,
        )
        progress = self.env.progress(self.request.uid)
        assert progress.accepted_at is not None
        if not offered:
            assert progress.accepted_at == progress.offered_at

    async def send(
        self,
        *,
        after=None,
        checkpoints=(),
        diagnostic=False,
        **inputs,
    ):
        inputs.setdefault("tx_request_ready", True)
        await self.edge(
            self.sent if after is None else after,
            Handshake.TX_REQUEST,
            checkpoints=checkpoints,
            diagnostic=diagnostic,
            **inputs,
        )

    async def data(
        self,
        payload,
        *,
        errors=None,
        receipt=False,
        checkpoints=(),
        diagnostic=False,
        **inputs,
    ):
        if errors is None:
            errors = self.model.errors.after_edge(read_data=payload)
        response = self.model.upstream_response(
            self.request,
            errors,
            read_data=payload,
        )
        after = replace(
            self.state,
            rx_data_ready=False,
            response=response,
            waiting_for_receipt=(
                self.state.waiting_for_receipt and not receipt
            ),
        )
        if receipt:
            inputs.setdefault("rx_response", RECEIPT)
        return await self.edge(
            after,
            Handshake.RX_DATA,
            rx_data=payload,
            checkpoints=checkpoints,
            diagnostic=diagnostic,
            **inputs,
        )

    async def receipt(
        self,
        *,
        after=None,
        checkpoints=(),
        diagnostic=False,
        **inputs,
    ):
        if after is None:
            after = replace(self.state, waiting_for_receipt=False)
        return await self.edge(
            after,
            rx_response=RECEIPT,
            checkpoints=checkpoints,
            diagnostic=diagnostic,
            **inputs,
        )

    async def consume(
        self,
        *,
        receipt=False,
        checkpoints=(),
        diagnostic=False,
        **inputs,
    ):
        if receipt:
            inputs.setdefault("rx_response", RECEIPT)
        after = (
            replace(self.busy, waiting_for_receipt=True)
            if self.state.waiting_for_receipt and not receipt
            else self.released
        )
        inputs["response_ready"] = True
        return await self.edge(
            after,
            Handshake.RESPONSE,
            checkpoints=checkpoints,
            diagnostic=diagnostic,
            **inputs,
        )

    async def clean_write(
        self,
        *,
        checkpoints=(),
        diagnostic=False,
        **inputs,
    ):
        payload = self.model.write_data(self.request, COMBINED)
        await self.edge(
            replace(self.busy, tx_data=payload),
            rx_response=COMBINED,
            checkpoints=checkpoints,
            diagnostic=diagnostic,
            **inputs,
        )
        result = replace(
            self.busy,
            response=self.model.upstream_response(
                self.request,
                self.model.errors,
            ),
        )
        await self.edge(
            result,
            Handshake.TX_DATA,
            tx_data_ready=True,
            checkpoints=checkpoints,
            diagnostic=diagnostic,
            **inputs,
        )
        await self.consume(
            checkpoints=checkpoints,
            diagnostic=diagnostic,
            **inputs,
        )

    def assert_released(self):
        progress = self.env.progress(self.request.uid)
        assert progress.cancelled_at is None
        assert (
            progress.tx_requests,
            progress.rx_data,
            progress.tx_data,
            progress.receipt_effects,
        ) == (
            self.completion.tx_requests,
            self.completion.rx_data,
            self.completion.tx_data,
            int(self.completion.read_receipt),
        )
        assert progress.offered_at <= progress.accepted_at
        assert progress.accepted_at <= progress.response_observed_at
        assert (
            progress.response_observed_at
            < progress.response_consumed_at
            <= progress.released_at
        )
        assert progress.released_at - progress.offered_at < (
            self.completion.budget
        )
        return progress


async def drain_clean(transaction, *, checkpoints=(), **inputs):
    if transaction.read:
        await transaction.data(
            transaction.clean_data,
            receipt=True,
            checkpoints=checkpoints,
            **inputs,
        )
        await transaction.consume(
            checkpoints=checkpoints,
            **inputs,
        )
    elif transaction.write:
        await transaction.clean_write(
            checkpoints=checkpoints,
            **inputs,
        )
    else:
        raise ValueError("drain_clean requires a candidate read or write")
    return transaction.assert_released()


def retry_outputs(transaction, ack):
    return replace(
        transaction.busy,
        tx_request=transaction.model.tx_request(
            transaction.request,
            live_io_id=transaction.entry_id,
            allow_retry=False,
            credit_type=ack.credit_type,
        ),
    )


async def start_delayed_retry(transaction, ack, **inputs):
    query = replace(
        transaction.busy,
        credit_query=CreditQuery(ack.credit_type, ack.source),
    )
    await transaction.edge(query, rx_response=ack, **inputs)
    await transaction.edge(
        retry_outputs(transaction, ack),
        credit_grant=True,
        **inputs,
    )


def _snapshot(**changes):
    values = dict.fromkeys(PORTS, 0)
    values.update(changes)
    return values


def _assert_rxdat_hold_monitor_rejects_drift(clean_data):
    """Environment-only negative control for the RXDAT hold monitor."""
    monitor = CoverageMonitor(capture=False)
    monitor.sample_cycle(
        1,
        _snapshot(
            io_req_valid=1,
            io_req_ready=1,
            io_req_bits_opcode=4,
            io_req_bits_address=0,
        ),
        _snapshot(io_isRead=1),
        checked=set(),
    )
    held = _snapshot(
        io_chi_tx_req_valid=1,
        io_chi_rx_dat_valid=1,
        io_chi_rx_dat_bits_data=clean_data.data,
        io_chi_rx_dat_bits_dataCheck=clean_data.data_check,
        io_chi_rx_dat_bits_poison=clean_data.poison,
        io_chi_rx_dat_bits_respErr=clean_data.error,
    )
    monitor.sample_cycle(2, held, held, checked=set())
    drifted = dict(held)
    drifted["io_chi_rx_dat_bits_data"] = clean_data.data ^ 1
    monitor.sample_cycle(3, drifted, drifted, checked=set())
    assert monitor.entry is not None
    assert monitor.entry.rxdat_hold_ok is False


@pytest.mark.scenario("S-ENTRY")
@pytest.mark.parametrize(
    "first_opcode",
    [0, 1, 4],
    ids=["full-write", "partial-write", "read"],
)
async def test_entry_latches_first_request_and_blocks_successor(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    first_opcode,
):
    """S-ENTRY: one accepted request owns the slot until every obligation ends.

    Legal stimulus:
        Release reset, keep TXREQ ready low, accept a candidate write A in the
        empty slot, then continuously offer a distinct read B (opcode, size,
        source, address, MM/NC, mask, data, and corrupt all differ).  Repeat
        with read A followed by write B.

    Independent expected:
        A is accepted only on a non-reset rising edge with req_valid and
        req_ready both high.  After that edge req_ready is low and isRead
        reflects A.  B cannot handshake or overwrite A's accepted snapshot, and
        later TXREQ/TXDAT/response fields derive from A rather than B.

    Completion:
        Settle A's applicable send, returns, data, and upstream consumption
        exactly once.  Only the N+ after the last obligation may restore
        req_ready; B is accepted on a later non-reset edge and completes with
        its own UID.  Two quiet edges must show no duplicate or same-edge
        replacement.
    """
    read = read_request(size=0, mask=1, data=0x19)
    write = write_request(
        opcode=1 if first_opcode == 4 else first_opcode,
        mask=0xFF if first_opcode == 0 else 0xA5,
    )
    first_request, successor_request = (
        (read, write) if first_opcode == 4 else (write, read)
    )
    first = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        first_request,
        entry_id=1,
    )
    successor = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        successor_request,
        entry_id=1,
    )
    checkpoints = ("C-ENTRY",)

    idle = expected_edge(IDLE, IDLE, None, checkpoints=checkpoints)
    await mmio_bridge_entry_env.cycle(
        Stimulus(tx_request_ready=True, tx_data_ready=True),
        idle,
    )
    await first.accept(checkpoints=checkpoints)
    await first.edge(
        first.first,
        completion=successor.completion,
        request=successor_request,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(successor_request.uid).accepted_at is None

    await first.send(
        request=successor_request,
        checkpoints=checkpoints,
    )
    if first.read:
        await first.data(
            first.clean_data,
            receipt=True,
            request=successor_request,
            checkpoints=checkpoints,
        )
        await first.consume(
            request=successor_request,
            checkpoints=checkpoints,
        )
    else:
        await first.clean_write(
            request=successor_request,
            checkpoints=checkpoints,
        )
    done = first.assert_released()

    await successor.accept(
        first.released,
        offered=True,
        checkpoints=checkpoints,
    )
    assert (
        mmio_bridge_entry_env.progress(successor_request.uid).accepted_at
        == done.released_at + 1
    )
    await successor.send(checkpoints=checkpoints)
    await drain_clean(successor)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-ENTRY-RESERVED")
@pytest.mark.parametrize(
    "order",
    ["response-first", "txreq-first", "partial-write-control"],
)
async def test_reserved_opcode_diagnostic_completes_txreq_and_response(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    order,
):
    """S-ENTRY-RESERVED: reserved-code diagnosis has independent TXREQ/response debts.

    Legal stimulus:
        Accept diagnostic opcode 0xF from idle, then delay either TXREQ ready
        or upstream response ready so both completion orders occur.  Pair the
        history with an opcode 0x1 normal write carrying the same payload.

    Independent expected:
        The diagnostic records non-read classification, sends TXREQ opcode
        0x1C, and presents no TXDAT or RXDAT readiness.  Its upstream response
        has opcode 0, latched size/source, and denied/corrupt clear.  TXREQ and
        response each settle once on a real handshake; either alone does not
        release ingress.  The opcode 0x1 control cannot present a response
        before TXREQ, completion, DBID, and TXDAT are all settled.

    Completion:
        The diagnostic UID completes one TXREQ acceptance and one response
        consumption, with req_ready restored only after both.  The write control
        completes its four obligations and releases.  Two quiet edges show no
        ghost TXDAT or RXDAT handshake.
    """
    if order == "partial-write-control":
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            write_request(),
            entry_id=1,
        )
        await transaction.accept()
        await transaction.send()
        await drain_clean(transaction)
        transaction.assert_released()
    else:
        request = write_request(opcode=0xF)
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            request,
            entry_id=1,
        )
        response = Response(
            0,
            request.size,
            request.source,
            False,
            None,
            False,
        )
        both = replace(transaction.first, response=response)
        checkpoints = ("C-ENTRY-DIAG",)
        await transaction.accept(
            after=both,
            checkpoints=checkpoints,
            diagnostic=True,
        )
        await transaction.edge(
            both,
            checkpoints=checkpoints,
            diagnostic=True,
        )
        if order == "response-first":
            await transaction.edge(
                transaction.first,
                Handshake.RESPONSE,
                response_ready=True,
                checkpoints=checkpoints,
                diagnostic=True,
            )
            await transaction.edge(
                transaction.released,
                Handshake.TX_REQUEST,
                tx_request_ready=True,
                checkpoints=checkpoints,
                diagnostic=True,
            )
        else:
            await transaction.edge(
                replace(transaction.busy, response=response),
                Handshake.TX_REQUEST,
                tx_request_ready=True,
                checkpoints=checkpoints,
                diagnostic=True,
            )
            await transaction.consume(
                checkpoints=checkpoints,
                diagnostic=True,
            )
        transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-TXREQ-ID-LIVE")
@pytest.mark.parametrize(
    "entry_id",
    [0, 1],
    ids=["restore-id0", "restore-id1"],
)
async def test_txreq_txn_id_tracks_live_io_id_while_blocked(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    entry_id,
):
    """S-TXREQ-ID-LIVE: live io_id propagates while other TXREQ fields stay latched.

    Legal stimulus:
        Accept one request, hold TXREQ ready low, toggle io_id between rising
        edges, and change unaccepted ingress payload.  Include paired histories
        with io_id held at 0 and held at 1.

    Independent expected:
        Before each edge, TXREQ txnID is the zero-extended current io_id and
        every other valid field still derives from the accepted request.
        io_id or ingress changes without ready high create no send attempt.
        Once ready is high with a preset io_id, exactly one TXREQ handshake
        occurs.

    Completion:
        After the single real TXREQ acceptance, deliver matching returns,
        consume the upstream response, and release the UID.  Blocked edges and
        the quiet tail contain no additional send attempt.
    """
    first = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(),
        entry_id=entry_id,
    )
    successor = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        write_request(),
        entry_id=entry_id,
    )
    checkpoints = ("C-TXREQ-FIELDS",)

    await first.accept(checkpoints=checkpoints)
    await first.edge(
        first.first,
        completion=successor.completion,
        request=successor.request,
        checkpoints=checkpoints,
        diagnostic=True,
    )
    alternate = replace(
        first.first,
        tx_request=replace(
            first.first.tx_request,
            txn_id=1 - entry_id,
        ),
    )
    await first.edge(
        alternate,
        before=alternate,
        request=successor.request,
        entry_id=1 - entry_id,
        checkpoints=checkpoints,
        diagnostic=True,
    )
    await first.edge(
        first.first,
        before=first.first,
        request=successor.request,
        entry_id=entry_id,
        checkpoints=checkpoints,
        diagnostic=True,
    )
    assert mmio_bridge_entry_env.progress(first.request.uid).tx_requests == 0

    await first.send(
        request=successor.request,
        checkpoints=checkpoints,
    )
    await first.data(
        first.clean_data,
        receipt=True,
        request=successor.request,
    )
    await first.consume(request=successor.request)
    done = first.assert_released()

    await successor.accept(
        first.released,
        offered=True,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(successor.request.uid).accepted_at == (
        done.released_at + 1
    )
    await successor.send(checkpoints=checkpoints)
    await drain_clean(successor)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RSP-GATE")
@pytest.mark.parametrize(
    "retry",
    [False, True],
    ids=["first-attempt", "retry-attempt"],
)
async def test_rxrsp_gate_rejects_invalid_closed_wrong_code_and_early_returns(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    retry,
):
    """S-RSP-GATE: RXRSP effects require every gate term and a prior TXREQ.

    Legal stimulus:
        Fix grant low.  From a read owing a receipt or a write owing completion
        or DBID after real TXREQ acceptance, drive RXRSP with valid low while
        carrying an action opcode, valid high with opcode 0x0, a matching
        action, an action after the relevant gate closes, and opcode 0x8 on the
        first TXREQ acceptance edge.  Follow every no-action control with a
        qualified return.

    Independent expected:
        The gate opens only when reset is low, a prior TXREQ acceptance exists,
        valid is high, and an outstanding response obligation remains.
        Invalid, closed, unmatched, or first-TXREQ-same-edge deliveries cause
        no wait, TXDAT, query, response, or req_ready effect.  A later qualified
        return changes public state only at N+; grant is held low throughout.

    Completion:
        Every no-action control is followed by the missing qualified return,
        all other obligations are settled, and the UID is consumed and released
        once.  No extra rewrite or ghost query appears.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(),
        entry_id=1,
        attempts=1 + int(retry),
    )
    checkpoints = ("C-RSP-GATE",)
    await transaction.accept()
    if retry:
        await transaction.send()
        await start_delayed_retry(transaction, retry_ack())

    await transaction.send(
        rx_response=RECEIPT,
        diagnostic=True,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(transaction.request.uid).receipt_effects == 0
    await transaction.edge(
        transaction.sent,
        rx_response=RECEIPT,
        rx_response_valid=False,
        diagnostic=True,
        checkpoints=checkpoints,
    )
    await transaction.edge(
        transaction.sent,
        rx_response=replace(RECEIPT, opcode=0),
        diagnostic=True,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(transaction.request.uid).receipt_effects == 0

    await transaction.receipt(checkpoints=checkpoints)
    await transaction.data(transaction.clean_data)
    await transaction.edge(
        transaction.state,
        rx_response=retry_ack(),
        diagnostic=True,
        checkpoints=checkpoints,
    )
    await transaction.consume()
    transaction.assert_released()

    consumed = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(uid=92, source=7, address=0x2028),
        entry_id=1,
    )
    await consumed.accept(transaction.released)
    await consumed.send()
    await consumed.data(consumed.clean_data)
    await consumed.consume()
    pending_receipt = mmio_bridge_entry_env.progress(consumed.request.uid)
    assert pending_receipt.response_consumed_at is not None
    assert pending_receipt.receipt_effects == 0
    assert pending_receipt.released_at is None

    await consumed.edge(
        consumed.state,
        rx_response=RECEIPT,
        rx_response_valid=False,
        diagnostic=True,
        checkpoints=checkpoints,
    )
    await consumed.edge(
        consumed.state,
        rx_response=replace(RECEIPT, opcode=0),
        diagnostic=True,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(consumed.request.uid) == pending_receipt
    await consumed.receipt(
        after=consumed.released,
        checkpoints=checkpoints,
    )
    assert (
        consumed.assert_released().released_at
        > pending_receipt.response_consumed_at
    )
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RSP-GATE", "S-CREDIT-WAIT", "S-REISSUE")
async def test_late_retry_ack_after_read_consumption_before_receipt(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
):
    """S-RSP-GATE diagnostic: late RetryAck while only the receipt is pending.

    Diagnostic boundary:
        The parent return contract does not establish whether a RetryAck after
        upstream read-response consumption but before the receipt is legal.
        This history records the current leaf behavior without promoting it to
        a confirmed requirement or a DUT defect.

    Independent expected for the current inferred contract:
        Consumption leaves only the receipt outstanding.  A RetryAck delivered
        while that obligation keeps the return gate open clears the current
        send record, exposes the source/credit query, and requires a same-UID
        retry after grant before the receipt can release the entry.

    Completion:
        The UID records two real TXREQ handshakes, one RXDAT, one receipt, one
        response consumption, and one release, with no extra tail event.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(uid=271),
        entry_id=1,
        attempts=2,
    )
    ack = retry_ack(source=0x271, credit_type=7)
    await transaction.accept()
    await transaction.send()
    await transaction.data(transaction.clean_data)
    await transaction.consume()
    pending_receipt = mmio_bridge_entry_env.progress(transaction.request.uid)
    assert pending_receipt.response_consumed_at is not None
    assert pending_receipt.receipt_effects == 0
    assert pending_receipt.released_at is None

    query = replace(
        transaction.busy,
        credit_query=CreditQuery(ack.credit_type, ack.source),
    )
    await transaction.edge(
        query,
        rx_response=ack,
        diagnostic=True,
        checkpoints=("C-RSP-GATE", "C-RSP-REWRITE", "C-CREDIT-WAIT"),
    )
    assert mmio_bridge_entry_env.progress(transaction.request.uid).tx_requests == 1

    retry = retry_outputs(transaction, ack)
    await transaction.edge(
        retry,
        credit_grant=True,
        diagnostic=True,
        checkpoints=("C-CREDIT-WAIT", "C-REISSUE"),
    )
    await transaction.edge(
        replace(transaction.busy, waiting_for_receipt=True),
        Handshake.TX_REQUEST,
        tx_request_ready=True,
        diagnostic=True,
        checkpoints=("C-REISSUE",),
    )
    assert mmio_bridge_entry_env.progress(transaction.request.uid).tx_requests == 2

    await transaction.receipt(
        after=transaction.released,
        diagnostic=True,
        checkpoints=("C-RSP-RECEIPT",),
    )
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RSP-REWRITE")
@pytest.mark.parametrize("probe", ["dbid", "retry", "denied"])
@pytest.mark.parametrize("open_gate", [True, False], ids=["open", "closed"])
async def test_rxrsp_rewrites_only_while_gate_open(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    probe,
    open_gate,
):
    """S-RSP-REWRITE: open-gate RXRSP updates payloads; closed-gate does not.

    Legal stimulus:
        Fix grant low.  For a sent write, deliver DBID opcode 0x6 while TXDAT
        ready is low, then opcode 0xE with different srcID/dbID/trace; pair it
        with opcode 0x5 that closes the gate before 0xE/0x6.  In another open
        write send RetryAck 0x3 with distinct srcID/pCrdType, paired with a
        closed-gate return.  For a read with RXDAT complete and response
        blocked, send completion RXRSP 0x4 with respErr=2 while the receipt gate
        is open, paired with a closed-gate delivery.

    Independent expected:
        Open-gate 0x5/0x6/0xE overwrite the TXDAT routing metadata from the
        latest qualified DBID return.  Open-gate RetryAck 0x3 rewrites shared
        source/credit metadata, clears allowRetry, and changes query/retry
        eligibility.  An open completion RSP may set denied on an already
        presented read response.  Closed-gate returns change no payload,
        query, or eligibility.  Old state is visible at N-, rewrites only at
        N+, and no TXDAT or response is accepted merely because RXRSP arrived.

    Completion:
        The RetryAck branch records its query, receives a grant, accepts one
        retry, and settles missing completion/data obligations.  Reads settle
        RXDAT, receipt, and one response consumption.  Every UID has one actual
        send/data/response/release, and blocked closed-gate payload remains
        stable until its real handshake.
    """
    checkpoints = ("C-RSP-REWRITE",)
    if probe == "denied":
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            read_request(),
            entry_id=1,
        )
        await transaction.accept()
        await transaction.send()
        await transaction.data(
            transaction.clean_data,
            receipt=not open_gate,
        )
        expected_response = replace(
            transaction.state.response,
            denied=open_gate,
        )
        await transaction.edge(
            replace(transaction.state, response=expected_response),
            rx_response=replace(COMP, error=2),
            diagnostic=True,
            checkpoints=checkpoints,
        )
        if open_gate:
            await transaction.receipt()
        await transaction.consume()
    else:
        retries = probe == "retry" and open_gate
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            write_request(),
            entry_id=1,
            attempts=1 + int(retries),
        )
        await transaction.accept()
        await transaction.send()
        if not open_gate:
            await transaction.edge(
                transaction.busy,
                rx_response=COMP,
            )
        data = mmio_bridge_entry_reference_model.write_data(
            transaction.request,
            DBID,
        )
        await transaction.edge(
            replace(transaction.busy, tx_data=data),
            rx_response=DBID,
        )

        probe_rsp = (
            RxResponse(0x123, 0xE, 0, 0x365, 0, False)
            if probe == "dbid"
            else retry_ack()
        )
        query = None
        if open_gate and probe == "dbid":
            data = mmio_bridge_entry_reference_model.write_data(
                transaction.request,
                probe_rsp,
            )
        if retries:
            data = replace(data, target=probe_rsp.source)
            query = CreditQuery(
                probe_rsp.credit_type,
                probe_rsp.source,
            )
        payload = replace(transaction.busy, tx_data=data)
        await transaction.edge(
            replace(payload, credit_query=query),
            rx_response=probe_rsp,
            diagnostic=True,
            checkpoints=checkpoints,
        )
        if retries:
            retry = retry_outputs(
                transaction,
                probe_rsp,
            ).tx_request
            await transaction.edge(
                replace(payload, tx_request=retry),
                credit_grant=True,
                diagnostic=True,
            )
            await transaction.edge(
                payload,
                Handshake.TX_REQUEST,
                tx_request_ready=True,
            )
        if open_gate:
            await transaction.edge(
                payload,
                rx_response=COMP,
                diagnostic=retries,
            )
        result = mmio_bridge_entry_reference_model.upstream_response(
            transaction.request,
            mmio_bridge_entry_reference_model.errors,
        )
        await transaction.edge(
            replace(transaction.busy, response=result),
            Handshake.TX_DATA,
            tx_data_ready=True,
        )
        await transaction.consume()
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-CREDIT-WAIT")
@pytest.mark.parametrize(
    "timing,credit_type",
    [
        pytest.param("same", 0, id="same-edge"),
        pytest.param("late", 0, id="delayed-low"),
        pytest.param("late", 15, id="delayed-high"),
        pytest.param("early", 15, id="early-pulse"),
    ],
)
async def test_credit_wait_samples_grant_on_retry_ack_edge(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    timing,
    credit_type,
):
    """S-CREDIT-WAIT: grant timing is sampled at RetryAck and never carried early.

    Legal stimulus:
        Accept read A and accept its first TXREQ.  Deliver RetryAck opcode 0x3
        with nonzero source and credit type in four histories: grant high on
        the same edge, grant delayed several edges, grant absent for a finite
        window, and a completed grant pulse before RetryAck followed by grant
        low on the RetryAck edge.

    Independent expected:
        RetryAck closes the current eligibility and clears allowRetry.  A
        same-edge grant permits the same-UID retry at N+ with query optionally
        never visible.  Without same-edge grant, N+ exposes query valid with
        the stored source/credit type and TXREQ valid low.  Raising grant
        before a rising edge has no combinational effect; an earlier ended
        grant does not satisfy the new wait.

    Completion:
        The no-grant window checks only held query and no retry; it is not a
        completion claim.  Supply a qualified grant and complete the same-UID
        retry, data, receipt, response consumption, and release, or cancel the
        local qualification under S-RESET-LOCAL while retaining the external
        accounting boundary.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(),
        entry_id=1,
        attempts=2,
    )
    ack = retry_ack(
        source=0x172 if credit_type == 0 else 0x641,
        credit_type=credit_type,
    )
    checkpoints = ("C-CREDIT-WAIT",)
    await transaction.accept()
    await transaction.send()

    retry = retry_outputs(transaction, ack)
    if timing == "same":
        await transaction.edge(
            retry,
            rx_response=ack,
            credit_grant=True,
            checkpoints=checkpoints,
        )
    else:
        if timing == "early":
            await transaction.edge(
                transaction.sent,
                credit_grant=True,
                diagnostic=True,
            )
            await transaction.edge(transaction.sent)
        query = replace(
            transaction.busy,
            credit_query=CreditQuery(
                ack.credit_type,
                ack.source,
            ),
        )
        await transaction.edge(
            query,
            rx_response=ack,
            checkpoints=checkpoints,
        )
        for _ in range(3):
            await transaction.edge(
                query,
                tx_request_ready=True,
                checkpoints=checkpoints,
            )
        assert mmio_bridge_entry_env.progress(transaction.request.uid).tx_requests == 1
        await transaction.edge(
            retry,
            credit_grant=True,
            checkpoints=checkpoints,
        )

    await transaction.send()
    await drain_clean(transaction)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-REISSUE")
async def test_retry_grant_reissues_same_uid_and_successor_gets_fresh_fields(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
):
    """S-REISSUE: a granted retry keeps UID history and a successor starts fresh.

    Legal stimulus:
        Accept read A, accept its first TXREQ, use nonzero pCrdType, deliver a
        qualified RetryAck 0x3, and sample grant high.  Backpressure the retry
        for at least two edges while keeping io_id fixed.  Continuously offer a
        distinct read or write B during A's blocked/reissue period, then accept
        B only after A completes.

    Independent expected:
        Retry becomes visible only at N+ after grant; while backpressured it
        holds valid and does not increment attempts.  It preserves A's address,
        size, read class, opcode, order, device, and EWA; allowRetry becomes
        false, pCrdType uses the stored RetryAck key, and txnID uses the fixed
        live io_id.  Read waiting is false between RetryAck and retry acceptance,
        then returns after that acceptance.  B cannot enter before A releases;
        B's first TXREQ has allowRetry true and pCrdType zero.

    Completion:
        A has two real TXREQ attempts, one RXDAT, one receipt, one upstream
        response consumption, and one release.  B then has one fresh ingress,
        one first TXREQ, and its own completed result.
    """
    first = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(mm=True, source=0xF),
        entry_id=1,
        attempts=2,
    )
    successor = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        write_request(),
        entry_id=1,
    )
    checkpoints = ("C-REISSUE",)
    await first.accept()
    await first.send(checkpoints=checkpoints)
    await start_delayed_retry(
        first,
        retry_ack(credit_type=5),
    )

    await first.edge(
        first.state,
        completion=successor.completion,
        request=successor.request,
        checkpoints=checkpoints,
    )
    await first.edge(
        first.state,
        request=successor.request,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(first.request.uid).tx_requests == 1
    await first.send(
        request=successor.request,
        checkpoints=checkpoints,
    )
    await first.data(
        first.clean_data,
        receipt=True,
        request=successor.request,
    )
    await first.consume(request=successor.request)
    done = first.assert_released()

    await successor.accept(
        first.released,
        offered=True,
    )
    assert mmio_bridge_entry_env.progress(successor.request.uid).accepted_at == (
        done.released_at + 1
    )
    await successor.send(checkpoints=checkpoints)
    await drain_clean(successor)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RXDAT-HOLD")
@pytest.mark.parametrize(
    "retry",
    [False, True],
    ids=["first-attempt", "retry-attempt"],
)
async def test_rxdat_hold_is_stable_until_first_ready_and_single_accept(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    retry,
):
    """S-RXDAT-HOLD: a held RXDAT beat is accepted only on its first ready edge.

    Legal stimulus:
        After accepting a read but before TXREQ acceptance or while retry is
        credit-blocked, drive RXDAT valid high and hold identical 256-bit data,
        32-bit check, four-bit poison, and two-bit respErr across every edge
        where ready is low, until the first ready edge after TXREQ acceptance.
        Add an environment-only negative control for a withdrawn beat or one
        drifting field.

    Independent expected:
        Every blocked edge records zero acceptance.  On the TXREQ acceptance
        edge N- ready is still low and N+ may raise it, so the held beat is
        accepted on a later rising edge.  That real handshake is recorded once
        and ready deasserts afterward.  The read response can present at most
        once.  The monitor, not the DUT, must reject the unstable negative
        control.

    Completion:
        The controlled history has exactly one RXDAT handshake, then one
        receipt, upstream response consumption, and release, followed by two
        quiet edges.  The negative control is reported only as facility
        validation, never as DUT functional credit.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(),
        entry_id=1,
        attempts=1 + int(retry),
    )
    checkpoints = ("C-RXDAT-EDGE",)
    await transaction.accept()
    if retry:
        await transaction.send()
        await start_delayed_retry(
            transaction,
            retry_ack(),
        )

    for _ in range(2):
        await transaction.edge(
            transaction.state,
            rx_data=transaction.clean_data,
            diagnostic=True,
            checkpoints=checkpoints,
        )
    await transaction.send(
        rx_data=transaction.clean_data,
        diagnostic=True,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(transaction.request.uid).rx_data == 0
    observed = await transaction.data(
        transaction.clean_data,
        checkpoints=checkpoints,
    )
    assert observed.response.data == READ_LANE
    await transaction.receipt()
    await transaction.consume()
    transaction.assert_released()

    if not retry:
        _assert_rxdat_hold_monitor_rejects_drift(transaction.clean_data)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RX-ERROR-DAT")
@pytest.mark.parametrize(
    "error,flip,poison",
    [
        pytest.param(0, 0, 0, id="err0"),
        pytest.param(1, 0, 0, id="err1"),
        pytest.param(2, 0, 0, id="err2"),
        pytest.param(3, 0, 0, id="err3"),
        pytest.param(0, 1 << 17, 0, id="selected-check"),
        pytest.param(0, 1, 0, id="unselected-check"),
        *(
            pytest.param(0, 0, 1 << bit, id=f"poison-{bit}")
            for bit in range(4)
        ),
    ],
)
async def test_rxdat_error_sources_drive_clean_and_corrupt_results(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    error,
    flip,
    poison,
):
    """S-RX-ERROR-DAT: DAT error, parity, and poison map to read corrupt state.

    Legal stimulus:
        For fresh UIDs, accept the same candidate read and settle TXREQ.  Vary
        RXDAT respErr through 0, 1, 2, and 3 with clean parity and no poison.
        Then hold respErr zero and flip representative dataCheck bits, including
        bits for unselected lanes.  Finally set each poison bit 0 through 3
        individually from the clean vector.

    Independent expected:
        RXDAT is accepted only on a valid/ready edge.  DAT respErr 0 or 1 gives
        (denied, corrupt) = (0, 0), 2 gives (0, 1), and 3 gives (1, 1).  Any
        parity mismatch across the full 32-byte beat or any poison bit gives
        (0, 1) while preserving the selected lane data.  A later clean UID
        restores (0, 0).

    Completion:
        Each UID completes one RXDAT, one upstream response consumption, one
        receipt, and one release.  A clean distinct-data successor proves no
        error or payload leak.  Protocol legality of error injection remains
        open under S-PROTOCOL-FIELDS.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(),
        entry_id=1,
    )
    payload = replace(
        transaction.clean_data,
        error=error,
        data_check=transaction.clean_data.data_check ^ flip,
        poison=poison,
    )
    planned = mmio_bridge_entry_reference_model.errors.after_edge(read_data=payload)
    injected = bool(error or flip or poison)
    checkpoints = ("C-RX-ERROR-SOURCES",)
    await transaction.accept()
    await transaction.send()
    observed = await transaction.data(
        payload,
        errors=planned,
        receipt=True,
        diagnostic=injected,
        checkpoints=checkpoints,
    )
    assert observed.response == mmio_bridge_entry_reference_model.upstream_response(
        transaction.request,
        planned,
        read_data=payload,
    )
    assert observed.response.data == READ_LANE
    await transaction.consume()
    done = transaction.assert_released()

    if injected:
        clean = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            read_request(uid=93, source=0xC, address=0x2018),
        )
        await clean.accept(transaction.released)
        assert mmio_bridge_entry_env.progress(clean.request.uid).accepted_at == (
            done.released_at + 1
        )
        await clean.send()
        await drain_clean(clean)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RX-ERROR-RSP")
@pytest.mark.parametrize(
    "error",
    [
        pytest.param(0, id="err0"),
        pytest.param(1, id="err1"),
        pytest.param(2, id="err2"),
        pytest.param(3, id="err3"),
    ],
)
async def test_rxrsp_error_sources_drive_write_denied_without_corrupt(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    error,
):
    """S-RX-ERROR-RSP: write completion error controls denied but not corrupt.

    Legal stimulus:
        For each fresh UID, accept an identical candidate write and settle
        TXREQ.  Deliver combined opcode 0x5 with respErr 0, 1, 2, or 3, complete
        one TXDAT handshake, and observe the upstream response.  Follow with a
        clean read of distinct identity and payload.

    Independent expected:
        The write response presents at N+ only after completion, DBID, and
        TXDAT are all settled.  RSP respErr 0 or 1 gives (denied, corrupt) =
        (0, 0); 2 or 3 gives (1, 0).  Non-read corrupt remains false, while
        opcode, size, and source use the accepted request ledger.  The clean
        successor gives (0, 0).

    Completion:
        Each write performs one TXDAT and one upstream response consumption,
        settles every obligation, and releases.  The clean successor settles
        independently.  Non-read data remains outside the comparison domain.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        write_request(),
        entry_id=1,
    )
    injected = bool(error)
    response = replace(COMBINED, error=error)
    planned = mmio_bridge_entry_reference_model.errors.after_edge(completion_error=error)
    await transaction.accept()
    await transaction.send()
    await transaction.edge(
        replace(
            transaction.busy,
            tx_data=mmio_bridge_entry_reference_model.write_data(
                transaction.request,
                response,
            ),
        ),
        rx_response=response,
        diagnostic=injected,
    )
    assert mmio_bridge_entry_env.progress(transaction.request.uid).tx_data == 0

    result = mmio_bridge_entry_reference_model.upstream_response(
        transaction.request,
        planned,
    )
    observed = await transaction.edge(
        replace(transaction.busy, response=result),
        Handshake.TX_DATA,
        tx_data_ready=True,
        checkpoints=("C-RX-ERROR-SOURCES",),
    )
    assert observed.response == result
    await transaction.consume()
    done = transaction.assert_released()

    clean = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(uid=93, source=1, address=0x2000),
    )
    await clean.accept(transaction.released)
    assert mmio_bridge_entry_env.progress(clean.request.uid).accepted_at == (
        done.released_at + 1
    )
    await clean.send()
    await drain_clean(clean)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RX-ERROR-PRIORITY")
@pytest.mark.parametrize(
    "order",
    ["simultaneous", "rsp-first", "sticky-denied", "comp-on-consume"],
)
async def test_rx_error_priority_and_sticky_state_clear_on_new_uid(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    order,
):
    """S-RX-ERROR-PRIORITY: same-edge priority, sticky errors, and new-UID reset.

    Legal stimulus:
        Start a read whose TXREQ is accepted and which owes both RXDAT and a
        receipt, with grant low.  On one edge deliver completion RXRSP 0x4 with
        respErr 0 and RXDAT with respErr 3 together.  In separate histories,
        deliver RSP Err0 one edge before DAT Err3; RSP Err2 before clean DAT;
        and RSP on the same edge as consumption of a blocked response.  End
        with a clean successor UID.

    Independent expected:
        Freeze all channels at N- before applying independent RSP and DAT
        updates.  Same-edge RSP Err0 plus DAT Err3 yields (0, 1).  RSP Err0
        followed by DAT Err3 yields (1, 1), and RSP Err2 followed by clean DAT
        yields (1, 0).  Consumption uses the N- response payload; a state
        update on that edge is not consumed twice.  Errors stay sticky across
        returns and clear only when a new UID is accepted, whose clean result
        is (0, 0).

    Completion:
        Every history settles RXDAT, receipt, one upstream consumption, and
        release with no duplicate response.  The successor confirms error
        clearing.  Cross-class legality and protocol priority remain open under
        S-PARENT-RETURN and S-PROTOCOL-FIELDS.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(),
        entry_id=1,
    )
    clean_data = transaction.clean_data
    error_data = replace(clean_data, error=3)
    checkpoints = ("C-RX-ERROR-PRIORITY",)
    await transaction.accept()
    await transaction.send()

    if order == "simultaneous":
        planned = mmio_bridge_entry_reference_model.errors.after_edge(
            completion_error=0,
            read_data=error_data,
        )
        observed = await transaction.data(
            error_data,
            errors=planned,
            rx_response=COMP,
            diagnostic=True,
            checkpoints=checkpoints,
        )
    elif order == "rsp-first":
        await transaction.edge(
            transaction.sent,
            rx_response=COMP,
            diagnostic=True,
            checkpoints=checkpoints,
        )
        planned = mmio_bridge_entry_reference_model.errors.after_edge(
            completion_error=0,
        ).after_edge(read_data=error_data)
        observed = await transaction.data(
            error_data,
            errors=planned,
            diagnostic=True,
            checkpoints=checkpoints,
        )
    elif order == "sticky-denied":
        await transaction.edge(
            transaction.sent,
            rx_response=replace(COMP, error=2),
            diagnostic=True,
            checkpoints=checkpoints,
        )
        planned = mmio_bridge_entry_reference_model.errors.after_edge(
            completion_error=2,
        ).after_edge(read_data=clean_data)
        observed = await transaction.data(
            clean_data,
            errors=planned,
            checkpoints=checkpoints,
        )
    else:
        planned = mmio_bridge_entry_reference_model.errors.after_edge(
            read_data=clean_data,
        )
        observed = await transaction.data(
            clean_data,
            errors=planned,
            checkpoints=checkpoints,
        )
    assert observed.response == mmio_bridge_entry_reference_model.upstream_response(
        transaction.request,
        planned,
        read_data=(
            error_data
            if order in ("simultaneous", "rsp-first")
            else clean_data
        ),
    )

    if order == "comp-on-consume":
        consumed = await transaction.consume(
            rx_response=replace(COMP, error=2),
            diagnostic=True,
            checkpoints=checkpoints,
        )
        assert consumed.response is None
    else:
        await transaction.consume()
    await transaction.receipt(
        after=transaction.released,
        checkpoints=checkpoints,
    )
    transaction.assert_released()

    clean = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(uid=92, address=0x2000, source=1),
    )
    await clean.accept(transaction.released)
    await clean.send()
    clean_errors = mmio_bridge_entry_reference_model.errors.after_edge(
        read_data=clean.clean_data,
    )
    clean_response = await clean.data(
        clean.clean_data,
        errors=clean_errors,
        receipt=True,
        checkpoints=checkpoints,
    )
    assert clean_response.response.denied is False
    assert clean_response.response.corrupt is False
    await clean.consume()
    clean.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RELEASE")
@pytest.mark.parametrize(
    "order",
    ["before", "same", "after", "write-last"],
)
async def test_release_requires_all_obligations_and_preserves_class_until_successor(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    order,
):
    """S-RELEASE: release is the conjunction of all debts, then one later ingress.

    Legal stimulus:
        Accept read A, settle TXREQ and RXDAT, and consume its upstream response
        before a delayed RXRSP 0x8.  While A owns the slot, continuously drive
        distinct B as a write in one branch and as a read in another.  Also
        exercise receipt-before-consume, receipt-same-edge-as-consume, and a
        normal write whose response consumption is last.

    Independent expected:
        On the final receipt edge, N- still shows resp_valid low, req_ready low,
        waitOnReadReceipt high, and B unaccepted.  N+ restores req_ready and
        clears wait while isRead still reflects A.  B handshakes only on a
        later rising edge and then updates isRead.  A write restores readiness
        only after completion, DBID, TXDAT, and response consumption.  No final
        obligation edge may release and accept B simultaneously.

    Completion:
        A records every event once and its release edge; B is accepted after
        release and completes.  UIDs do not exchange responses, attributes,
        errors, or send attempts.  Two quiet edges confirm the tail, and the
        classification update edge is checked.
    """
    write = order == "write-last"
    first_request, successor_request = (
        (write_request(), read_request())
        if write
        else (read_request(), write_request())
    )
    first = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        first_request,
        entry_id=1,
    )
    successor = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        successor_request,
        entry_id=1,
    )
    checkpoints = ("C-RELEASE",)
    await first.accept()
    await first.send()
    await first.edge(
        first.state,
        completion=successor.completion,
        request=successor_request,
        checkpoints=checkpoints,
    )

    if write:
        await first.clean_write(
            request=successor_request,
            checkpoints=checkpoints,
        )
    else:
        await first.data(
            first.clean_data,
            request=successor_request,
            checkpoints=checkpoints,
        )
        if order == "before":
            await first.receipt(
                request=successor_request,
                checkpoints=checkpoints,
            )
        await first.consume(
            receipt=order == "same",
            request=successor_request,
            checkpoints=checkpoints,
        )
        if order == "after":
            assert mmio_bridge_entry_env.progress(first_request.uid).released_at is None
            await first.receipt(
                after=first.released,
                request=successor_request,
                checkpoints=checkpoints,
            )
    done = first.assert_released()
    assert mmio_bridge_entry_env.progress(successor_request.uid).accepted_at is None
    assert (
        done.released_at - done.response_consumed_at
        == int(order == "after")
    )

    await successor.accept(
        first.released,
        offered=True,
        checkpoints=checkpoints,
    )
    assert mmio_bridge_entry_env.progress(successor_request.uid).accepted_at == (
        done.released_at + 1
    )
    await successor.send()
    await drain_clean(successor)
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RESET-LOCAL")
@pytest.mark.parametrize(
    "history",
    [
        "idle",
        "txreq-blocked",
        "txdat-blocked",
        "credit-pending",
        "receipt-pending",
        "response-blocked",
        "valid-during-reset",
    ],
)
async def test_async_reset_clears_local_control_and_first_reissue_resets_retry(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    history,
):
    """S-RESET-LOCAL: asynchronous reset restores local control and fresh retry state.

    Legal stimulus:
        Establish six public pre-states: idle, blocked TXREQ, blocked TXDAT,
        credit-query wait, read receipt owed, and blocked upstream response.
        Assert reset asynchronously between rising edges and hold it through a
        stable observation window.  In another branch assert reset high with
        req_ready high, drive req_valid across one edge, then withdraw it.
        Release reset and submit a distinct request B.

    Independent expected:
        After asynchronous assertion and before the next clock, req_ready is
        high while resp_valid, tx_req_valid, tx_dat_valid, rx_dat_ready,
        query_valid, waitOnReadReceipt, and isRead are all low.  Ingress
        double-high during reset establishes no UID.  After release no old
        qualification reappears; B's first TXREQ exposes allowRetry true and
        pCrdType zero.  Invalid payload, rdata, metadata, and error registers
        are not required to clear asynchronously.

    Completion:
        Local control qualifications are cleared in the reset image.  External
        TXREQ/TXDAT/response-consumption effects remain in the generation ledger
        for S-RESET-ISOLATION.  B independently completes send, applicable
        data, response consumption, and release with no old duplicate.
    """
    write = history == "txdat-blocked"
    request = write_request() if write else read_request()
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        request,
        entry_id=1,
        attempts=2 if history == "credit-pending" else 1,
    )
    cancelled = history not in ("idle", "valid-during-reset")
    before_reset = None
    old = None

    if cancelled:
        await transaction.accept()
        if history != "txreq-blocked":
            await transaction.send()
        if history == "txreq-blocked":
            await transaction.edge(transaction.state)
        elif history == "txdat-blocked":
            await transaction.edge(
                replace(
                    transaction.busy,
                    tx_data=mmio_bridge_entry_reference_model.write_data(
                        request,
                        DBID,
                    ),
                ),
                rx_response=DBID,
            )
            await transaction.edge(transaction.state)
        elif history == "credit-pending":
            ack = retry_ack()
            query = replace(
                transaction.busy,
                credit_query=CreditQuery(
                    ack.credit_type,
                    ack.source,
                ),
            )
            await transaction.edge(
                query,
                rx_response=ack,
            )
        elif history == "receipt-pending":
            await transaction.data(transaction.clean_data)
            await transaction.consume()
        elif history == "response-blocked":
            await transaction.data(
                transaction.clean_data,
                receipt=True,
            )
        before_reset = mmio_bridge_entry_env.progress(request.uid)

    checkpoints = ("C-RESET-LOCAL",)
    reset_edge = expected_edge(
        IDLE,
        IDLE,
        None,
        checkpoints=checkpoints,
    )
    if history == "valid-during-reset":
        await mmio_bridge_entry_env.cycle(
            Stimulus(reset=True, request=request),
            reset_edge,
            diagnostic=True,
        )
    else:
        await mmio_bridge_entry_env.cycle(Stimulus(reset=True), reset_edge)

    if cancelled:
        old = mmio_bridge_entry_env.progress(request.uid, epoch=before_reset.epoch)
        assert old.cancelled_at is not None
        assert old.released_at is None
        assert replace(old, cancelled_at=None) == before_reset
    with pytest.raises(KeyError):
        mmio_bridge_entry_env.progress(request.uid)

    await mmio_bridge_entry_env.cycle(Stimulus(), reset_edge)
    successor_request = read_request(
        uid=request.uid,
        source=0x7,
        address=0x28,
    )
    successor = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        successor_request,
        entry_id=1,
    )
    assert successor.first.tx_request.allow_retry is True
    assert successor.first.tx_request.credit_type == 0
    await successor.accept(checkpoints=checkpoints)
    await successor.send(checkpoints=checkpoints)
    done = await drain_clean(
        successor,
        checkpoints=checkpoints,
    )
    if cancelled:
        assert done.epoch == old.epoch + 1
        assert mmio_bridge_entry_env.progress(request.uid, epoch=old.epoch) == old
    await mmio_bridge_entry_env.finish()



@pytest.mark.scenario("S-TXREQ-FIELDS")
@pytest.mark.parametrize(
    "opcode,size,mm,nc,entry_id",
    [
        pytest.param(4, 0, False, False, 0, id="read-size0-00"),
        pytest.param(4, 3, False, True, 1, id="read-size3-01"),
        pytest.param(1, 0, True, False, 0, id="partial-size0-10"),
        pytest.param(0, 3, True, True, 1, id="full-size3-11"),
    ],
)
async def test_txreq_field_matrix_and_first_backpressure(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    opcode,
    size,
    mm,
    nc,
    entry_id,
):
    """S-TXREQ-FIELDS: cover size, attribute, ID and opcode domains.

    Legal stimulus:
        Accept one request from each MM/NC corner with alternating fixed
        io_id, size 0 or 3, and the corresponding read/full-write/partial-write
        opcode.  Hold TXREQ ready low for one rising edge before acceptance.

    Independent expected:
        The stalled edge counts no attempt.  At acceptance the model derives
        every public TXREQ field from the accepted request and live io_id:
        opcode, size, 48-bit address, allowRetry/pCrdType and the current
        order/device/EWA truth table.

    Completion:
        Each transaction has one real TXREQ handshake and then completes all
        read or write obligations with one release and a quiet tail.
    """
    mask = 0xFF if size == 3 else 0x01
    address = 0x2008 if entry_id else 0x2000
    uid = 210 + opcode + size + entry_id
    if opcode == 4:
        request = read_request(
            uid=uid,
            size=size,
            mm=mm,
            nc=nc,
            mask=mask,
            address=address,
        )
    else:
        request = write_request(
            uid=uid,
            opcode=opcode,
            size=size,
            mm=mm,
            nc=nc,
            mask=mask,
            address=address,
        )

    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        request,
        entry_id=entry_id,
    )
    await transaction.accept()
    await transaction.edge(
        transaction.first,
        checkpoints=("C-TXREQ-EDGE",),
    )
    await transaction.send(
        checkpoints=("C-TXREQ-FIELDS", "C-TXREQ-EDGE"),
    )
    await drain_clean(transaction)
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-TXREQ-EDGE")
async def test_txreq_edge_stalled_first_and_retry_attempts(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
):
    """S-TXREQ-EDGE: only N- valid/ready attempts count, including a retry.

    Legal stimulus:
        Accept a read, hold its first TXREQ ready low for one edge, then
        accept it.  Deliver a qualified RetryAck with a same-edge grant so the
        same UID presents a retry, hold that retry ready low for one edge, then
        accept it.

    Independent expected:
        The two stalled edges count no attempt.  The two accepted edges each
        increment the same UID's attempt count once; the first exposes
        allowRetry true and the retry exposes allowRetry false with the stored
        credit key.

    Completion:
        The read then settles one RXDAT, one receipt, one upstream response
        consumption and one release, with no third TXREQ in the quiet tail.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(uid=230),
        entry_id=1,
        attempts=2,
    )
    await transaction.accept()
    await transaction.edge(
        transaction.first,
        checkpoints=("C-TXREQ-EDGE",),
    )
    await transaction.send(checkpoints=("C-TXREQ-EDGE",))
    assert mmio_bridge_entry_env.progress(transaction.request.uid).tx_requests == 1

    await start_delayed_retry(
        transaction,
        retry_ack(source=0x641, credit_type=15),
    )
    await transaction.edge(
        transaction.state,
        checkpoints=("C-TXREQ-EDGE",),
    )
    await transaction.send(checkpoints=("C-TXREQ-EDGE",))
    assert mmio_bridge_entry_env.progress(transaction.request.uid).tx_requests == 2

    await transaction.data(
        transaction.clean_data,
        receipt=True,
    )
    await transaction.consume()
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RSP-WRITE", "S-PRESENT")
@pytest.mark.parametrize(
    "mode",
    [
        "combined",
        "completion-then-dbid",
        "dbid-then-completion",
    ],
)
async def test_write_return_decode_and_orders(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    mode,
):
    """S-RSP-WRITE/S-PRESENT: decode completion/DBID actions and their orders.

    Legal stimulus:
        After one accepted and sent write, deliver either combined 0x5, pure
        completion 0x4 followed by DBID 0xE, or DBID 0x6 followed by pure
        completion 0x4.  Backpressure TXDAT until after the DBID edge and
        present the write response before consumption.

    Independent expected:
        Only 0x4/0x5 satisfy completion and only 0x5/0x6/0xE satisfy DBID.
        TXDAT appears only at N+ after DBID and carries that DBID return's
        metadata.  The upstream response remains invalid while completion or
        TXDAT is missing and appears only after both plus DBID are settled.

    Completion:
        Each write has one real TXDAT handshake, one response consumption and
        one release; the paired orders distinguish combined, completion-first
        and DBID-first histories.
    """
    index = (
        ["combined", "completion-then-dbid", "dbid-then-completion"]
    ).index(mode)
    request = write_request(
        uid=220 + index,
        address=0x2000 + 0x20 * index,
    )
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        request,
        entry_id=index % 2,
    )
    await transaction.accept()
    await transaction.send()

    completion = replace(COMP, source=0x241 + index)
    if mode == "combined":
        dbid_return = replace(
            COMBINED,
            source=0x451 + index,
            dbid=0xA62 + index,
            trace=bool(index % 2),
        )
    elif mode == "completion-then-dbid":
        dbid_return = replace(
            DBID,
            opcode=0xE,
            source=0x451 + index,
            dbid=0xA62 + index,
            trace=True,
        )
    else:
        dbid_return = replace(
            DBID,
            opcode=0x6,
            source=0x451 + index,
            dbid=0xA62 + index,
            trace=False,
        )

    payload = mmio_bridge_entry_reference_model.write_data(request, dbid_return)
    with_data = replace(transaction.busy, tx_data=payload)
    response = mmio_bridge_entry_reference_model.upstream_response(
        request,
        mmio_bridge_entry_reference_model.errors,
    )
    presented = replace(transaction.busy, response=response)

    if mode == "combined":
        await transaction.edge(
            with_data,
            rx_response=dbid_return,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        await transaction.edge(
            presented,
            Handshake.TX_DATA,
            tx_data_ready=True,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-RSP-WRITE",
                "C-PRESENT",
            ),
        )
    elif mode == "completion-then-dbid":
        await transaction.edge(
            transaction.busy,
            rx_response=completion,
            checkpoints=("C-PRESENT",),
        )
        await transaction.edge(
            with_data,
            rx_response=dbid_return,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        await transaction.edge(
            presented,
            Handshake.TX_DATA,
            tx_data_ready=True,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-RSP-WRITE",
                "C-PRESENT",
            ),
        )
    else:
        await transaction.edge(
            with_data,
            rx_response=dbid_return,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        await transaction.edge(
            transaction.busy,
            Handshake.TX_DATA,
            tx_data_ready=True,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        await transaction.edge(
            presented,
            rx_response=completion,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-RSP-WRITE",
                "C-PRESENT",
            ),
        )

    await transaction.consume(checkpoints=("C-CONSUME",))
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RSP-RECEIPT", "S-RXDAT-EDGE")
@pytest.mark.parametrize(
    "mode",
    [
        "receipt-before-data",
        "receipt-with-data",
        "receipt-with-consume",
        "receipt-after-consume",
    ],
)
async def test_receipt_data_and_consume_orders(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    mode,
):
    """S-RSP-RECEIPT/S-RXDAT-EDGE: receipt, data and consume are independent.

    Legal stimulus:
        For a sent read, place RXRSP 0x8 before RXDAT, on the same edge as
        RXDAT, on the same edge as response consumption, or after response
        consumption.  Keep the read data beat stable and consume exactly once.

    Independent expected:
        RXDAT acceptance alone unlocks read data presentation.  Receipt alone
        does not replace RXDAT, and consumption does not replace receipt; the
        response payload remains the model-selected lane in every ordering.

    Completion:
        Each history records one RXDAT, one receipt effect, one upstream
        response consumption and one release, including when receipt and
        consumption share an edge.
    """
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        read_request(uid=235),
        entry_id=1,
    )
    await transaction.accept()
    await transaction.send()

    if mode == "receipt-before-data":
        await transaction.receipt(checkpoints=("C-RSP-RECEIPT",))
        observed = await transaction.data(
            transaction.clean_data,
            checkpoints=("C-RSP-RECEIPT", "C-RXDAT-EDGE"),
        )
        await transaction.consume(
            checkpoints=("C-RSP-RECEIPT", "C-CONSUME"),
        )
    elif mode == "receipt-with-data":
        observed = await transaction.data(
            transaction.clean_data,
            receipt=True,
            checkpoints=("C-RSP-RECEIPT", "C-RXDAT-EDGE"),
        )
        await transaction.consume(
            checkpoints=("C-RSP-RECEIPT", "C-CONSUME"),
        )
    elif mode == "receipt-with-consume":
        observed = await transaction.data(
            transaction.clean_data,
            checkpoints=("C-RXDAT-EDGE",),
        )
        await transaction.consume(
            receipt=True,
            checkpoints=("C-RSP-RECEIPT", "C-CONSUME"),
        )
    else:
        observed = await transaction.data(
            transaction.clean_data,
            checkpoints=("C-RXDAT-EDGE",),
        )
        await transaction.consume(checkpoints=("C-CONSUME",))
        await transaction.receipt(
            after=transaction.released,
            checkpoints=("C-RSP-RECEIPT",),
        )

    assert observed.response.data == READ_LANE
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-TXDAT-EDGE", "S-TXDAT-BYTES")
@pytest.mark.parametrize(
    "lane,mask",
    [
        pytest.param(lane, mask, id=f"lane{lane}-mask{mask:02x}")
        for lane in range(4)
        for mask in (0xFF, 0xA5)
    ],
)
async def test_txdat_lane_mask_matrix_and_completion_orders(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    lane,
    mask,
):
    """S-TXDAT-EDGE/S-TXDAT-BYTES: full lane/mask cross and return ordering.

    Legal stimulus:
        For each address[4:3] lane and mask 0xFF/0xA5, accept and send one
        legal write, deliver a DBID-bearing return, hold TXDAT ready low for
        one edge, then accept it.  Cycle pure completion 0x4 so that it lands
        same-edge with TXDAT, before TXDAT, or after TXDAT.

    Independent expected:
        TXDAT appears only at N+ after DBID.  The model computes all 256 data
        bits, byte enables, per-byte odd parity, routing metadata and address
        bit-5-derived IDs.  The write response remains invalid until completion,
        DBID and TXDAT are all satisfied.

    Completion:
        Every lane/mask pair has one TXDAT handshake, one response consumption
        and one release, and the three pure-completion orders are all checked.
    """
    index = lane * 2 + int(mask == 0xA5)
    opcode = 0 if mask == 0xFF else 1
    address = 0x2000 + lane * 8 + (0x20 if mask == 0xA5 else 0)
    request = write_request(
        uid=240 + index,
        opcode=opcode,
        size=3,
        address=address,
        mask=mask,
        data=0x8877665544332211,
        mm=False,
        nc=False,
    )
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        request,
        entry_id=index % 2,
    )
    await transaction.accept()
    await transaction.send()

    completion = replace(COMP, source=0x241 + index)
    dbid_opcode = 14 if index % 3 == 1 else 6
    dbid_return = replace(
        DBID,
        opcode=dbid_opcode,
        source=0x451 + index,
        dbid=0x600 + index,
        trace=bool(index % 2),
    )
    payload = mmio_bridge_entry_reference_model.write_data(request, dbid_return)
    with_data = replace(transaction.busy, tx_data=payload)
    response = mmio_bridge_entry_reference_model.upstream_response(
        request,
        mmio_bridge_entry_reference_model.errors,
    )
    presented = replace(transaction.busy, response=response)
    mode = index % 3

    if mode == 0:
        await transaction.edge(
            with_data,
            rx_response=dbid_return,
            tx_data_ready=True,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        await transaction.edge(
            with_data,
            checkpoints=("C-TXDAT-EDGE",),
        )
        await transaction.edge(
            presented,
            Handshake.TX_DATA,
            tx_data_ready=True,
            rx_response=completion,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-TXDAT-BYTES",
                "C-RSP-WRITE",
                "C-PRESENT",
            ),
        )
    elif mode == 1:
        await transaction.edge(
            transaction.busy,
            rx_response=completion,
            checkpoints=("C-PRESENT",),
        )
        await transaction.edge(
            with_data,
            rx_response=dbid_return,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        await transaction.edge(
            with_data,
            checkpoints=("C-TXDAT-EDGE",),
        )
        await transaction.edge(
            presented,
            Handshake.TX_DATA,
            tx_data_ready=True,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-TXDAT-BYTES",
                "C-RSP-WRITE",
                "C-PRESENT",
            ),
        )
    else:
        await transaction.edge(
            with_data,
            rx_response=dbid_return,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        await transaction.edge(
            with_data,
            checkpoints=("C-TXDAT-EDGE",),
        )
        await transaction.edge(
            transaction.busy,
            Handshake.TX_DATA,
            tx_data_ready=True,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-TXDAT-BYTES",
                "C-PRESENT",
            ),
        )
        await transaction.edge(
            presented,
            rx_response=completion,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-RSP-WRITE",
                "C-PRESENT",
            ),
        )

    await transaction.consume(checkpoints=("C-CONSUME",))
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-TXDAT-BYTES")
@pytest.mark.parametrize(
    "mode",
    ["zero-mask", "corrupt"],
)
async def test_txdat_diagnostic_modes(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    mode,
):
    """S-TXDAT-BYTES: retain zero-mask and corrupt diagnostic encodings.

    Legal stimulus:
        Use diagnostic candidate writes with an all-zero byte mask and with
        request corrupt asserted, each paired with a combined DBID/completion
        return.  These histories remain outside confirmed producer legality.

    Independent expected:
        The zero-mask write exposes be=0, data=0 and dataCheck=0xFFFFFFFF.
        The corrupt write exposes respErr=2, poison=0xF and the model-computed
        data/check fields.  In both cases TXDAT is a single real handshake and
        the write response follows it.

    Completion:
        Each diagnostic UID settles TXDAT, response consumption and release
        without treating the diagnostic encoding as a confirmed legal domain.
    """
    if mode == "zero-mask":
        request = write_request(
            uid=260,
            opcode=1,
            size=3,
            address=0x2000,
            mask=0,
            data=0,
            corrupt=False,
        )
    else:
        request = write_request(
            uid=261,
            opcode=0,
            size=3,
            address=0x2000,
            mask=0xFF,
            data=0x8877665544332211,
            corrupt=True,
        )

    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        request,
        entry_id=1,
    )
    await transaction.accept(diagnostic=True)
    await transaction.send()
    payload = mmio_bridge_entry_reference_model.write_data(request, COMBINED)
    with_data = replace(transaction.busy, tx_data=payload)
    response = mmio_bridge_entry_reference_model.upstream_response(
        request,
        mmio_bridge_entry_reference_model.errors,
    )
    presented = replace(transaction.busy, response=response)

    await transaction.edge(
        with_data,
        rx_response=COMBINED,
        checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
    )
    await transaction.edge(
        with_data,
        checkpoints=("C-TXDAT-EDGE",),
    )
    await transaction.edge(
        presented,
        Handshake.TX_DATA,
        tx_data_ready=True,
        checkpoints=(
            "C-TXDAT-EDGE",
            "C-TXDAT-BYTES",
            "C-PRESENT",
        ),
    )
    await transaction.consume()
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-RXDAT-LANE")
@pytest.mark.parametrize("lane", range(4))
async def test_rxdat_lane_selection(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    lane,
):
    """S-RXDAT-LANE: select the full 64-bit lane from latched address[4:3].

    Legal stimulus:
        Complete four independent reads whose accepted addresses select lanes
        0, 1, 2 and 3.  Each receives the same 32-byte beat and is then consumed
        from the upstream response port.

    Independent expected:
        The model slices the selected eight-byte lane from the fixed byte
        vector and independently derives opcode, size, source and error flags.

    Completion:
        Each read records one RXDAT, one receipt, one response consumption and
        one release; all four lanes are observed at the consumption edge.
    """
    address = 0x2000 + lane * 8
    request = read_request(
        uid=270 + lane,
        size=3,
        address=address,
        mask=0xFF,
    )
    transaction = Transaction(
        mmio_bridge_entry_env,
        mmio_bridge_entry_reference_model,
        request,
        entry_id=lane % 2,
    )
    await transaction.accept()
    await transaction.send()
    observed = await transaction.data(
        transaction.clean_data,
        receipt=True,
        checkpoints=("C-RXDAT-EDGE", "C-PRESENT"),
    )
    expected = int.from_bytes(
        READ_BYTES[lane * 8:(lane + 1) * 8],
        "little",
    )
    assert observed.response.data == expected
    await transaction.consume(
        checkpoints=("C-RXDAT-LANE", "C-CONSUME"),
    )
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.scenario("S-CONSUME")
@pytest.mark.parametrize("kind", ["read", "write"])
async def test_response_consumption_backpressure(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    kind,
):
    """S-CONSUME: a valid response is consumed only on a ready-high edge.

    Legal stimulus:
        Present one read and one write response, hold io_resp_ready low for a
        checked edge, then raise it and consume once.

    Independent expected:
        During backpressure the response stays visible and unchanged and the
        consumption ledger remains empty.  Only the N- valid/ready double-high
        edge consumes once and deasserts the response.

    Completion:
        Each UID has exactly one response consumption, all other obligations
        are settled, and req_ready returns with a quiet tail.
    """
    if kind == "read":
        request = read_request(uid=280)
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            request,
            entry_id=1,
        )
        await transaction.accept()
        await transaction.send()
        await transaction.data(
            transaction.clean_data,
            receipt=True,
            checkpoints=("C-PRESENT",),
        )
    else:
        request = write_request(uid=281)
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            request,
            entry_id=1,
        )
        await transaction.accept()
        await transaction.send()
        payload = mmio_bridge_entry_reference_model.write_data(request, COMBINED)
        await transaction.edge(
            replace(transaction.busy, tx_data=payload),
            rx_response=COMBINED,
            checkpoints=("C-TXDAT-EDGE", "C-PRESENT"),
        )
        response = mmio_bridge_entry_reference_model.upstream_response(
            request,
            mmio_bridge_entry_reference_model.errors,
        )
        await transaction.edge(
            replace(transaction.busy, response=response),
            Handshake.TX_DATA,
            tx_data_ready=True,
            checkpoints=(
                "C-TXDAT-EDGE",
                "C-PRESENT",
            ),
        )

    await transaction.edge(
        transaction.state,
        checkpoints=("C-CONSUME",),
    )
    assert mmio_bridge_entry_env.progress(request.uid).response_consumed_at is None
    await transaction.consume(checkpoints=("C-CONSUME",))
    transaction.assert_released()
    await mmio_bridge_entry_env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-TXREQ-FIELDS", "S-RXDAT-LANE")
async def test_constrained_random_read_payload_and_route(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    request,
):
    """Randomize 48-bit addresses, source, size, attributes and RXDAT bytes.

    The task seed drives both the native fixture argument and this Python
    stream.  Each expected TXREQ, lane selection and response is derived from
    the accepted request and planned RXDAT beat, then settled by a checked
    response consumption and quiet tail.
    """
    _seed, rng = seeded_rng(request)
    previous = IDLE
    for index in range(4):
        size = rng.randrange(4)
        address, mask = random_access(rng, size)
        request_obj = Request(
            uid=400 + index,
            opcode=0x4,
            size=size,
            source=rng.randrange(1 << 5),
            address=address,
            mm=bool(rng.getrandbits(1)),
            nc=bool(rng.getrandbits(1)),
            mask=mask,
            data=rng.getrandbits(64),
            corrupt=False,
        )
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            request_obj,
            entry_id=rng.getrandbits(1),
        )
        await transaction.accept(before=previous)
        if rng.getrandbits(1):
            await transaction.edge(
                transaction.first,
                checkpoints=("C-TXREQ-EDGE",),
            )
        await transaction.send(checkpoints=("C-TXREQ-FIELDS",))

        block = bytes(rng.getrandbits(8) for _ in range(32))
        payload = mmio_bridge_entry_reference_model.clean_rx_data(block)
        observed = await transaction.data(
            payload,
            receipt=True,
            checkpoints=("C-RXDAT-EDGE",),
        )
        lane_start = (request_obj.address % 32 // 8) * 8
        expected_lane = int.from_bytes(
            block[lane_start:lane_start + 8],
            "little",
        )
        assert observed.response.data == expected_lane
        await transaction.consume(checkpoints=("C-RXDAT-LANE", "C-CONSUME"))
        transaction.assert_released()
        previous = transaction.state

    await mmio_bridge_entry_env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-TXREQ-FIELDS", "S-RSP-WRITE", "S-TXDAT-BYTES")
async def test_constrained_random_write_payload_and_route(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    request,
):
    """Randomize write address, mask, data and DBID route metadata.

    Each nonzero mask and 64-bit data value is mapped by the input-only model
    into the 32-byte TXDAT beat.  DBID-bearing returns vary source, transaction
    ID, trace and opcode; completion is supplied separately when required.
    Every sample checks one real TXDAT handshake, response consumption and
    release.
    """
    _seed, rng = seeded_rng(request)
    for index in range(4):
        size = rng.randrange(4)
        opcode = rng.choice((0x0, 0x1))
        address, mask = random_access(
            rng,
            size,
            partial=opcode == 0x1,
        )
        request_obj = write_request(
            uid=420 + index,
            opcode=opcode,
            size=size,
            source=rng.randrange(1 << 5),
            address=address,
            mm=bool(rng.getrandbits(1)),
            nc=bool(rng.getrandbits(1)),
            mask=mask,
            data=rng.getrandbits(64),
            corrupt=False,
        )
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            request_obj,
            entry_id=rng.getrandbits(1),
        )
        await transaction.accept()
        if rng.getrandbits(1):
            await transaction.edge(
                transaction.first,
                checkpoints=("C-TXREQ-EDGE",),
            )
        await transaction.send(checkpoints=("C-TXREQ-FIELDS",))

        dbid_return = RxResponse(
            source=rng.randrange(1 << 11),
            opcode=rng.choice((0x5, 0x6, 0xE)),
            error=0,
            dbid=rng.randrange(1 << 12),
            credit_type=rng.randrange(1 << 4),
            trace=bool(rng.getrandbits(1)),
        )
        payload = mmio_bridge_entry_reference_model.write_data(request_obj, dbid_return)
        with_data = replace(transaction.busy, tx_data=payload)
        await transaction.edge(
            with_data,
            rx_response=dbid_return,
            checkpoints=("C-TXDAT-EDGE", "C-RSP-WRITE"),
        )
        if rng.getrandbits(1):
            await transaction.edge(
                transaction.state,
                checkpoints=("C-TXDAT-EDGE",),
            )

        response = mmio_bridge_entry_reference_model.upstream_response(
            request_obj,
            mmio_bridge_entry_reference_model.errors,
        )
        presented = replace(transaction.busy, response=response)
        if dbid_return.opcode == 0x5:
            await transaction.edge(
                presented,
                Handshake.TX_DATA,
                tx_data_ready=True,
                checkpoints=(
                    "C-TXDAT-EDGE",
                    "C-TXDAT-BYTES",
                    "C-RSP-WRITE",
                ),
            )
        else:
            await transaction.edge(
                transaction.busy,
                Handshake.TX_DATA,
                tx_data_ready=True,
                checkpoints=("C-TXDAT-EDGE", "C-TXDAT-BYTES"),
            )
            completion = RxResponse(
                source=rng.randrange(1 << 11),
                opcode=0x4,
                error=0,
                dbid=0,
                credit_type=0,
                trace=False,
            )
            await transaction.edge(
                presented,
                rx_response=completion,
                checkpoints=("C-RSP-WRITE",),
            )

        await transaction.consume(checkpoints=("C-CONSUME",))
        transaction.assert_released()

    await mmio_bridge_entry_env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-CREDIT-WAIT", "S-REISSUE")
async def test_constrained_random_retry_key_and_reissue(
    mmio_bridge_entry_env,
    mmio_bridge_entry_reference_model,
    request,
):
    """Randomize RetryAck credit keys and the reissued request route.

    The input-only model stores each random 11-bit source and 4-bit credit
    type, checks the query key, then predicts the same-UID retry with
    allowRetry cleared and the random request fields preserved.  Each UID
    completes its second TXREQ, read data, receipt, response consumption and
    release.
    """
    _seed, rng = seeded_rng(request)
    previous = IDLE
    for index in range(3):
        size = rng.randrange(4)
        address, mask = random_access(rng, size)
        request_obj = read_request(
            uid=440 + index,
            size=size,
            source=rng.randrange(1 << 5),
            address=address,
            mm=bool(rng.getrandbits(1)),
            nc=bool(rng.getrandbits(1)),
            mask=mask,
            data=rng.getrandbits(64),
            corrupt=False,
        )
        transaction = Transaction(
            mmio_bridge_entry_env,
            mmio_bridge_entry_reference_model,
            request_obj,
            entry_id=rng.getrandbits(1),
            attempts=2,
        )
        await transaction.accept(before=previous)
        if rng.getrandbits(1):
            await transaction.edge(
                transaction.first,
                checkpoints=("C-TXREQ-EDGE",),
            )
        await transaction.send(checkpoints=("C-TXREQ-FIELDS",))

        ack = RxResponse(
            source=rng.randrange(1 << 11),
            opcode=0x3,
            error=0,
            dbid=rng.randrange(1 << 12),
            credit_type=rng.randrange(1 << 4),
            trace=bool(rng.getrandbits(1)),
        )
        await start_delayed_retry(
            transaction,
            ack,
            checkpoints=("C-CREDIT-WAIT",),
        )
        if rng.getrandbits(1):
            await transaction.edge(
                transaction.state,
                checkpoints=("C-TXREQ-EDGE",),
            )
        await transaction.send(
            checkpoints=("C-TXREQ-FIELDS", "C-REISSUE"),
        )
        await transaction.data(
            transaction.clean_data,
            receipt=True,
            checkpoints=("C-RXDAT-EDGE",),
        )
        await transaction.consume(checkpoints=("C-CONSUME",))
        transaction.assert_released()
        previous = transaction.state

    await mmio_bridge_entry_env.finish()
