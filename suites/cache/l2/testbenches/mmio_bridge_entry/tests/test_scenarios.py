"""Native transaction scenarios for the MMIOBridgeEntry verification spec.

Each history uses the root mmio_env fixture: Request for an upstream
offer, RxResponse and RxData for peer deliveries, and Stimulus for the other
producer inputs. Give mmio_env.cycle an input-derived EdgeExpectation for N^- and
N^+, and give each new offer a bounded Completion. Count handshakes only from
the common N^- snapshot. Record RXRSP as a valid-only delivery and check its
public effects at N^+. Use mmio_env.progress for per-UID accounting and mmio_env.finish
for drain and the two quiet edges. Use diagnostic=True on affected edges of
a leaf-port probe. The P-* references define inferred candidate expectations
for this cut. The scenario dispositions and OPEN items live in the spec.
"""

from dataclasses import replace
from random import Random

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.model import ResponseErrors, clean_rx_data, upstream_response, write_data
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion, CreditQuery, EdgeExpectation, Handshake, Outputs, Request,
    Response, RxResponse, Stimulus, TxRequest,
)


IDLE = Outputs(request_ready=True)
RECEIPT = RxResponse(0x132, 0x8, 0, 0, 0, False)
COMP = RxResponse(0x241, 0x4, 0, 0, 0, False)
DBID = RxResponse(0x451, 0x6, 0, 0xA62, 0, True)
COMBINED = replace(DBID, opcode=0x5)
READ_BYTES = bytes(lane + byte for lane in (0x10, 0x20, 0x30, 0x40) for byte in range(8))
CLEAN_DATA = clean_rx_data(READ_BYTES)
ATTRIBUTES = {
    (False, False): (3, True, False),
    (False, True): (3, True, True),
    (True, False): (2, False, True),
    (True, True): (2, False, True),
}


def read_request(uid=91, **fields):
    return replace(Request(uid, 4, 3, 0x15, 0x123456780010, False, False, 0xFF, 0, False), **fields)


def write_request(uid=92, **fields):
    return replace(Request(uid, 1, 3, 2, 0x2028, True, False, 0xA5, 0xFE7F3F1F0F070301, False), **fields)


def expected_txreq(request, entry_id, retry_type=None):
    order, device, ewa = ATTRIBUTES[request.mm, request.nc]
    return TxRequest(
        entry_id, 4 if request.opcode == 4 else 0x1C, request.size, request.address,
        retry_type is None, order, 0 if retry_type is None else retry_type, device, ewa,
    )


class Transaction:
    """Drive a written edge schedule through the public API using only planned state."""

    def __init__(self, mmio_env, request, entry_id=0, *, attempts=1, diagnostic=False):
        self.mmio_env = mmio_env
        self.request = request
        self.entry_id = entry_id
        self.read = request.opcode == 4
        self.write = request.opcode in (0, 1)
        self.completion = Completion(attempts, int(self.read), int(self.write), self.read)
        self.diagnostic = diagnostic
        self.busy = Outputs(request_ready=False, is_read=self.read)
        self.released = replace(self.busy, request_ready=True)
        self.first = replace(self.busy, tx_request=expected_txreq(request, entry_id))
        self.sent = replace(self.busy, rx_data_ready=self.read, waiting_for_receipt=self.read)
        self.state = self.first

    async def edge(self, after, *fires, before=None, checkpoints=(), completion=None,
                   diagnostic=False, **inputs):
        # State is always the prior expectation. A live-ID probe supplies a separate N^-.
        expected = EdgeExpectation(
            self.state if before is None else before, after, self.request.uid,
            frozenset(fires), frozenset(checkpoints),
        )
        inputs.setdefault("entry_id", self.entry_id)
        await self.mmio_env.cycle(
            Stimulus(**inputs), expected, completion=completion,
            diagnostic=self.diagnostic or diagnostic,
        )
        self.state = after

    async def accept(self, before=IDLE, *, offered=False, after=None, checkpoints=()):
        await self.edge(
            self.first if after is None else after, Handshake.REQUEST, before=before,
            request=self.request, completion=None if offered else self.completion,
            checkpoints=checkpoints,
        )
        progress = self.mmio_env.progress(self.request.uid)
        assert progress.accepted_at is not None
        if not offered:
            assert progress.accepted_at == progress.offered_at

    async def send(self, *, checkpoints=(), **inputs):
        await self.edge(
            self.sent, Handshake.TX_REQUEST, tx_request_ready=True,
            checkpoints=checkpoints, **inputs,
        )

    async def data(self, payload=CLEAN_DATA, *, errors=None, receipt=False,
                   checkpoints=(), **inputs):
        if errors is None:
            errors = ResponseErrors().after_edge(read_data=payload)
        response = upstream_response(self.request, errors, read_data=payload)
        after = replace(
            self.state, rx_data_ready=False, response=response,
            waiting_for_receipt=self.state.waiting_for_receipt and not receipt,
        )
        if receipt:
            inputs["rx_response"] = RECEIPT
        await self.edge(after, Handshake.RX_DATA, rx_data=payload, checkpoints=checkpoints, **inputs)

    async def receipt(self, *, after=None, checkpoints=(), **inputs):
        await self.edge(
            replace(self.state, waiting_for_receipt=False) if after is None else after,
            rx_response=RECEIPT, checkpoints=checkpoints, **inputs,
        )

    async def consume(self, *, checkpoints=(), receipt=False, **inputs):
        if receipt:
            inputs["rx_response"] = RECEIPT
        after = (replace(self.busy, waiting_for_receipt=True)
                 if self.state.waiting_for_receipt and not receipt else self.released)
        await self.edge(after, Handshake.RESPONSE, response_ready=True, checkpoints=checkpoints, **inputs)

    async def clean_write(self, *, checkpoints=(), **inputs):
        await self.edge(
            replace(self.busy, tx_data=write_data(self.request, COMBINED)),
            rx_response=COMBINED, checkpoints=checkpoints, **inputs,
        )
        await self.edge(
            replace(self.busy, response=upstream_response(self.request, ResponseErrors())),
            Handshake.TX_DATA, tx_data_ready=True, checkpoints=checkpoints, **inputs,
        )
        await self.consume(checkpoints=checkpoints, **inputs)

    def assert_released(self):
        progress = self.mmio_env.progress(self.request.uid)
        assert progress.cancelled_at is None
        assert (progress.tx_requests, progress.rx_data, progress.tx_data, progress.receipt_effects) == (
            self.completion.tx_requests, self.completion.rx_data, self.completion.tx_data,
            int(self.completion.read_receipt),
        )
        assert progress.offered_at <= progress.accepted_at
        assert progress.accepted_at <= progress.response_observed_at
        assert progress.response_observed_at < progress.response_consumed_at <= progress.released_at
        assert progress.released_at - progress.offered_at < self.completion.budget
        return progress


async def drain_clean(transaction, *, checkpoints=()):
    if transaction.read:
        await transaction.data(receipt=True, checkpoints=checkpoints)
        await transaction.consume(checkpoints=checkpoints)
    else:
        await transaction.clean_write(checkpoints=checkpoints)
    return transaction.assert_released()


def retry_ack(source=0x641, credit_type=15):
    return RxResponse(source, 3, 0, 0, credit_type, False)


def retry_outputs(transaction, ack):
    return replace(
        transaction.busy, tx_request=expected_txreq(transaction.request, transaction.entry_id, ack.credit_type),
    )


async def start_delayed_retry(transaction, ack, *, checkpoints=(), **inputs):
    wait = replace(transaction.busy, credit_query=CreditQuery(ack.credit_type, ack.source))
    await transaction.edge(wait, rx_response=ack, checkpoints=checkpoints, **inputs)
    await transaction.edge(retry_outputs(transaction, ack), credit_grant=True, checkpoints=checkpoints, **inputs)


@pytest.mark.scenario("S-ENTRY")
@pytest.mark.parametrize("first_opcode", [0, 1, 4], ids=["full-write", "partial-write", "read"])
async def test_entry_preserves_accepted_request_with_competing_offer(mmio_env, first_opcode):
    """P-INGRESS, P-TXREQ, P-TXDAT and P-UPSTREAM.

    From a reset, idle entry, offer an aligned candidate full or partial
    write A with TXREQ ready low. Then hold read B, with a distinct UID,
    opcode, source, size, address, attributes and data, until accepted.
    Repeat with read A and write B. Keep the slot ID fixed per transaction.
    At A's N^- entrance fire there is no new TXREQ. At N^+, ready drops
    and isRead classifies A. Derive all valid TXREQ, applicable TXDAT and
    response fields from A's accepted request and its scheduled returns.
    The conflicting B payload must leave those fields unchanged.
    Drain A with the appropriate matching returns and consumer fire. Check
    that the release edge retains A's classification and B can fire only
    from the next rising edge. Compare B against its own input history,
    drain both UID records exactly once and check the quiet tail.
    """
    read = read_request(size=0, mask=1, data=0x19)
    write = write_request(opcode=1 if first_opcode == 4 else first_opcode,
                          mask=0xFF if first_opcode == 0 else 0xA5)
    a, b = (read, write) if first_opcode == 4 else (write, read)
    first, next_entry = Transaction(mmio_env, a, 1), Transaction(mmio_env, b, 1)
    ck = ("C-ENTRY",)
    idle = EdgeExpectation(IDLE, IDLE, checkpoints=frozenset(ck))
    await mmio_env.cycle(Stimulus(), idle)
    await mmio_env.cycle(Stimulus(tx_request_ready=True, tx_data_ready=True), idle)
    await first.accept(checkpoints=ck)
    held = {"request": b, "checkpoints": ck}
    await first.edge(first.first, completion=next_entry.completion, **held)
    assert mmio_env.progress(b.uid).accepted_at is None
    await first.send(**held)
    if first.read:
        await first.data(receipt=True, **held)
        await first.consume(**held)
    else:
        await first.clean_write(**held)
    done = first.assert_released()
    await next_entry.accept(first.released, offered=True, checkpoints=ck)
    assert mmio_env.progress(b.uid).accepted_at == done.released_at + 1
    await next_entry.send()
    await drain_clean(next_entry)
    await mmio_env.finish()


@pytest.mark.scenario("S-ENTRY-RESERVED")
@pytest.mark.parametrize("order", ["response-first", "txreq-first", "partial-write-control"])
async def test_reserved_entry_drains_two_independent_outputs(mmio_env, order):
    """P-INGRESS leaf-port diagnostic paired with a candidate 0x1 write.

    Use a fixed aligned request with a nonzero subset mask and issue opcode
    0xF at an idle slot as a diagnostic. In separate histories stall TXREQ
    or the upstream response so the two receivers fire in both orders.
    Compare N^+ TXREQ and response presentation after the entrance fire.
    The accepted size/source, opcode=0 and clean error bits define the
    response. Expect non-read classification, no TXDAT, no RXDAT readiness.
    Score each N^- fire independently and keep the slot busy until both.
    The same payload at opcode 0x1 must wait for matched CompDBID and
    actual TXDAT before presenting. Drain each history and check two
    quiet edges; the 0xF probe has no producer-domain credit.
    """
    if order == "partial-write-control":
        transaction = Transaction(mmio_env, write_request())
        await transaction.accept()
        await transaction.send()
        await drain_clean(transaction)
    else:
        transaction = Transaction(mmio_env, write_request(opcode=0xF), diagnostic=True)
        request = transaction.request
        response = Response(0, request.size, request.source, False, None, False)
        both = replace(transaction.first, response=response)
        ck = ("C-ENTRY-DIAG",)
        await transaction.accept(after=both)
        await transaction.edge(both)
        if order == "response-first":
            await transaction.edge(transaction.first, Handshake.RESPONSE, response_ready=True)
            await transaction.edge(transaction.released, Handshake.TX_REQUEST,
                                   tx_request_ready=True, checkpoints=ck)
        else:
            await transaction.edge(replace(transaction.busy, response=response),
                                   Handshake.TX_REQUEST, tx_request_ready=True)
            await transaction.consume(checkpoints=ck)
        transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-TXREQ-FIELDS")
@pytest.mark.parametrize("opcode,size,entry_id,mm,nc", [
    pytest.param(4, 0, 0, False, False, id="read-size0-id0-mmnc00"),
    pytest.param(4, 3, 1, False, True, id="read-size3-id1-mmnc01"),
    pytest.param(0, 3, 0, True, False, id="full-size3-id0-mmnc10"),
    pytest.param(0, 0, 1, False, False, id="full-size0-id1-mmnc00"),
    pytest.param(1, 3, 1, True, True, id="partial-size3-id1-mmnc11"),
    pytest.param(1, 0, 0, False, True, id="partial-size0-id0-mmnc01"),
])
async def test_txreq_first_send_fields_across_request_attributes(mmio_env, opcode, size, entry_id, mm, nc):
    """P-TXREQ input truth table and accepted-request snapshot.

    Use candidate read 0x4, full write 0x0 and partial write 0x1 with
    natural alignment and matching masks. Sweep size 0/3, fixed entry IDs
    0/1, nonzero high address bits and MM/NC 00/01/10/11. Keep unconfirmed
    boundary combinations in the diagnostic domain. Stall TXREQ for at
    least two N^- edges and use a distinct blocked offer as a control.
    At valid snapshots and the fire compare opcode (0x04 read, 0x1C
    write), zero-extended size and ID, latched 48-bit address, and initial
    (allowRetry, pCrdType)=(1, 0). Expected (order, device, ewa) in MM/NC
    order is (3,1,0), (3,1,1), (2,0,1), (2,0,1). The 00/01 pair catches
    loss of NC and 01/10 catches loss of MM effects.
    Count one TXREQ after ready rises. Deliver the matching read or write
    obligations and consume the response. Drain any independently offered
    successor and finish with no duplicate sends or responses.
    """
    address = 0xA13524680040 if size == 3 else 0xE24613570043
    mask = 0xA5 if opcode == 1 and size == 3 else (0xFF if size == 3 else 0x08)
    a = Request(91, opcode, size, 0x15, address, mm, nc, mask, 0xFE7F3F1F0F070301, False)
    b = write_request() if opcode == 4 else read_request(92, source=0x3)
    first = Transaction(mmio_env, a, entry_id, diagnostic=mm and nc)
    next_entry = Transaction(mmio_env, b, entry_id)
    ck = ("C-TXREQ-FIELDS",)
    await first.accept(checkpoints=ck)
    held = {"request": b}
    await first.edge(first.first, completion=next_entry.completion, checkpoints=ck, **held)
    await first.edge(first.first, checkpoints=ck, **held)
    assert mmio_env.progress(a.uid).tx_requests == 0
    assert mmio_env.progress(b.uid).accepted_at is None
    await first.send(checkpoints=ck, **held)
    if first.read:
        await first.data(receipt=True, **held)
        await first.consume(**held)
    else:
        await first.clean_write(**held)
    done = first.assert_released()
    await next_entry.accept(first.released, offered=True)
    assert mmio_env.progress(b.uid).accepted_at == done.released_at + 1
    await next_entry.send()
    await drain_clean(next_entry)
    await mmio_env.finish()


@pytest.mark.scenario("S-TXREQ-ID-LIVE")
@pytest.mark.parametrize("entry_id", [0, 1], ids=["restore-id0", "restore-id1"])
async def test_txreq_live_id_changes_at_comb_stable_before_send(mmio_env, entry_id):
    """P-TXREQ and the documented live-ID cut; diagnostic only.

    Offer an aligned candidate read and hold TXREQ ready low after it
    presents. Toggle Stimulus.entry_id between rising edges via the
    existing driver and compare the settled N^- TXREQ with fixed-ID
    0 and 1 controls. Only txnID bit 0 follows the input; compare the
    upper 11 bits with zero and the remaining fields with the accepted
    request. A latched-at-entrance ID would miss the change.
    No TXREQ fires during the blocked edges. Restore the planned slot ID,
    send once, deliver data and receipt after the fire, then consume,
    release and check the quiet tail for the original UID.
    """
    transaction = Transaction(mmio_env, read_request(), entry_id)
    ck = ("C-TXREQ-FIELDS",)
    await transaction.accept()
    await transaction.edge(transaction.first, checkpoints=ck)
    alternate = replace(
        transaction.first, tx_request=replace(transaction.first.tx_request, txn_id=1 - entry_id),
    )
    await transaction.edge(alternate, before=alternate, entry_id=1 - entry_id,
                           diagnostic=True, checkpoints=ck)
    await transaction.edge(transaction.first, before=transaction.first, checkpoints=ck)
    assert mmio_env.progress(transaction.request.uid).tx_requests == 0
    await transaction.send(checkpoints=ck)
    await drain_clean(transaction)
    await mmio_env.finish()


@pytest.mark.scenario("S-TXREQ-EDGE")
@pytest.mark.parametrize("retry", [False, True], ids=["one-send", "credited-retry"])
async def test_txreq_first_send_and_retry_advance_only_on_fire(mmio_env, retry):
    """P-TXREQ and P-CREDIT event schedule with a single logical UID.

    Accept a candidate read, keep its ID fixed and hold TXREQ ready low
    for at least two cycles. Compare an ordinary one-send history with
    a second history that delivers RetryAck only after the first send,
    grants credit, and stalls the retry for at least two cycles too.
    Compare valid TXREQ fields during each stall. RXDAT ready and receipt
    waiting stay low before each TXREQ fire, then rise at N^+ when those
    obligations remain due. Count the sends from N^- double-high alone.
    Plan one or two TXREQ fires under the original UID. Deliver matching
    DAT and receipt after the final send and require one response fire,
    release and silence, with no extra TXREQ.
    """
    transaction = Transaction(mmio_env, read_request(), 1, attempts=1 + int(retry))
    ck = ("C-TXREQ-EDGE",)
    await transaction.accept()
    for _ in range(2):
        await transaction.edge(transaction.first, checkpoints=ck)
    assert mmio_env.progress(transaction.request.uid).tx_requests == 0
    await transaction.send(checkpoints=ck)
    if retry:
        await start_delayed_retry(transaction, retry_ack())
        for _ in range(2):
            await transaction.edge(transaction.state, checkpoints=ck)
        assert mmio_env.progress(transaction.request.uid).tx_requests == 1
        await transaction.send(checkpoints=ck)
    await drain_clean(transaction)
    await mmio_env.finish()


@pytest.mark.scenario("S-RSP-GATE")
@pytest.mark.parametrize("retry", [False, True], ids=["first-attempt", "retry-attempt"])
async def test_rxrsp_public_effects_require_valid_opcode_and_prior_send(mmio_env, retry):
    """P-RXRSP candidate action schedule driven by pre-edge send history.

    After an actual initial or credited retry send, keep a read awaiting
    its receipt. Compare a typed RXRSP with valid=0 and opcode 0x8,
    valid=1 with opcode 0x00, and then a valid matching 0x8. Also compare
    valid 0x8 on the TXREQ
    fire with one on a later edge, and 0x3 after receipt while the read
    response is still blocked. Use diagnostic histories for these probes.
    Check N^- and N^+ receipt waiting, ready, TXDAT, credit query and
    response. Repeat both no-action deliveries after data and response
    consumption while another read still owes its receipt. Neither probe
    may clear the debt, reopen the slot, or present a second response.
    Only a qualified late 0x8 clears the debt. Closed-gate 0x3 leaves
    query and retry inactive. Count public effects separately from RXRSP
    deliveries and drain both UIDs.
    """
    transaction = Transaction(mmio_env, read_request(), 1, attempts=1 + int(retry))
    ck = ("C-RSP-GATE",)
    await transaction.accept()
    if retry:
        await transaction.send()
        await start_delayed_retry(transaction, retry_ack())
    await transaction.send(rx_response=RECEIPT, diagnostic=True, checkpoints=ck)
    assert mmio_env.progress(transaction.request.uid).receipt_effects == 0
    await transaction.edge(transaction.sent, rx_response=RECEIPT, rx_response_valid=False,
                           diagnostic=True, checkpoints=ck)
    await transaction.edge(transaction.sent, rx_response=replace(RECEIPT, opcode=0),
                           diagnostic=True, checkpoints=ck)
    assert mmio_env.progress(transaction.request.uid).receipt_effects == 0
    await transaction.receipt(checkpoints=ck)
    await transaction.data()
    await transaction.edge(transaction.state, rx_response=retry_ack(), diagnostic=True, checkpoints=ck)
    await transaction.consume()
    transaction.assert_released()

    consumed = Transaction(mmio_env, read_request(92, source=7, address=0x2028), 1)
    await consumed.accept(transaction.released)
    await consumed.send()
    await consumed.data()
    await consumed.consume()
    pending_receipt = mmio_env.progress(consumed.request.uid)
    assert pending_receipt.response_consumed_at is not None
    assert pending_receipt.receipt_effects == 0
    assert pending_receipt.released_at is None
    await consumed.edge(consumed.state, rx_response=RECEIPT, rx_response_valid=False,
                        diagnostic=True, checkpoints=ck)
    await consumed.edge(consumed.state, rx_response=replace(RECEIPT, opcode=0),
                        diagnostic=True, checkpoints=ck)
    assert mmio_env.progress(consumed.request.uid) == pending_receipt
    await consumed.receipt(after=consumed.released, checkpoints=ck)
    assert consumed.assert_released().released_at > pending_receipt.response_consumed_at
    await mmio_env.finish()


@pytest.mark.scenario("S-RSP-REWRITE")
@pytest.mark.parametrize("probe", ["dbid", "retry", "denied"])
@pytest.mark.parametrize("open_gate", [True, False], ids=["open", "closed"])
async def test_blocked_payload_rewrite_depends_on_rxrsp_gate(mmio_env, probe, open_gate):
    """P-RXRSP, P-TXDAT and P-UPSTREAM diagnostic action table.

    After a candidate write sends and receives DBID X, keep TXDAT ready
    low. Pair a write still owing completion with one already given 0x4.
    In fresh histories inject DBID Y with different source/DBID/trace or
    inject RetryAck from another source with no grant. Also pair reads
    holding a response with receipt owed or delivered, then inject 0x4
    Err2. Pre-arrange all injected deliveries as diagnostic Stimulus.
    Compare old fields at N^- and new fields at N^+. An open-gate DBID
    updates target, txnID and trace. Open-gate RetryAck changes target
    alone in TXDAT and opens credit query. Open-gate Err2 sets only
    denied in the blocked read. Closed-gate controls keep old payload
    and qualifiers. Neither blocked channel fires on a probe edge.
    For the open retry history grant credit and fire one retry before
    permitting TXDAT. Pay any remaining Comp or Receipt debt, then verify
    applicable data fire, response consumption, release and quiet tail.
    """
    ck = ("C-RSP-REWRITE",)
    if probe == "denied":
        transaction = Transaction(mmio_env, read_request(), diagnostic=True)
        await transaction.accept()
        await transaction.send()
        await transaction.data(receipt=not open_gate)
        expected = replace(transaction.state.response, denied=open_gate)
        await transaction.edge(replace(transaction.state, response=expected),
                               rx_response=replace(COMP, error=2), checkpoints=ck)
        if open_gate:
            await transaction.receipt()
        await transaction.consume()
    else:
        retries = probe == "retry" and open_gate
        transaction = Transaction(mmio_env, write_request(), attempts=1 + int(retries), diagnostic=True)
        await transaction.accept()
        await transaction.send()
        if not open_gate:
            await transaction.edge(transaction.busy, rx_response=COMP)
        data = write_data(transaction.request, DBID)
        await transaction.edge(replace(transaction.busy, tx_data=data), rx_response=DBID)
        probe_rsp = RxResponse(0x123, 0xE, 0, 0x365, 0, False) if probe == "dbid" else retry_ack()
        query = None
        if open_gate and probe == "dbid":
            data = write_data(transaction.request, probe_rsp)
        if retries:
            data = replace(data, target=probe_rsp.source)
            query = CreditQuery(probe_rsp.credit_type, probe_rsp.source)
        payload = replace(transaction.busy, tx_data=data)
        await transaction.edge(replace(payload, credit_query=query), rx_response=probe_rsp, checkpoints=ck)
        if retries:
            retry = retry_outputs(transaction, probe_rsp).tx_request
            await transaction.edge(replace(payload, tx_request=retry), credit_grant=True)
            await transaction.edge(payload, Handshake.TX_REQUEST, tx_request_ready=True)
        if open_gate:
            await transaction.edge(payload, rx_response=COMP)
        result = upstream_response(transaction.request, ResponseErrors())
        await transaction.edge(replace(transaction.busy, response=result),
                               Handshake.TX_DATA, tx_data_ready=True)
        await transaction.consume()
    transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-CREDIT-WAIT")
@pytest.mark.parametrize("timing,credit_type", [
    pytest.param("same", 0, id="same-edge"),
    pytest.param("late", 0, id="delayed-low"),
    pytest.param("late", 15, id="delayed-high"),
    pytest.param("early", 15, id="early-pulse"),
])
async def test_credit_query_samples_grant_at_the_rising_edge(mmio_env, timing, credit_type):
    """P-CREDIT candidate schedule with distinct RetryAck keys and times.

    Start with a real accepted read TXREQ still owing receipt. Deliver
    matching RetryAck (0x3), varying source and credit type 0/15. Plan
    same-edge grant, delayed grant and a bounded no-grant window. In the
    early-grant diagnostic let the isolated pulse end before RetryAck,
    then give a real matching grant later.
    At each N^- and N^+ compare the entire valid (srcID, pCrdType) query,
    read waiting and TXREQ validity. The delayed grant leaves query high
    at N^- and clears it at N^+, opening retry then. Same-edge grant needs
    no visible query. Early grant cannot satisfy later credit debt.
    Observe no new send before an effective grant. Resume and drain the
    same read through one retry, matching DAT/receipt, one consumption
    and release. The controlled no-grant interval checks waiting only.
    """
    transaction = Transaction(mmio_env, read_request(), 1, attempts=2)
    ack = retry_ack(source=0x172 if credit_type == 0 else 0x641, credit_type=credit_type)
    ck = ("C-CREDIT-WAIT",)
    await transaction.accept()
    await transaction.send()
    if timing == "early":
        await transaction.edge(transaction.sent, credit_grant=True, diagnostic=True)
        await transaction.edge(transaction.sent)
    retry = retry_outputs(transaction, ack)
    if timing == "same":
        await transaction.edge(retry, rx_response=ack, credit_grant=True, checkpoints=ck)
    else:
        query = replace(transaction.busy, credit_query=CreditQuery(credit_type, ack.source))
        await transaction.edge(query, rx_response=ack, checkpoints=ck)
        for _ in range(3):
            await transaction.edge(query, tx_request_ready=True, checkpoints=ck)
        assert mmio_env.progress(transaction.request.uid).tx_requests == 1
        await transaction.edge(retry, credit_grant=True, checkpoints=ck)
    await transaction.send()
    await drain_clean(transaction)
    await mmio_env.finish()


@pytest.mark.scenario("S-REISSUE")
async def test_credited_reissue_keeps_request_and_uid_until_release(mmio_env):
    """P-CREDIT expected TXREQ tuples from the accepted offer and grant history.

    After the first send of read A, deliver eligible RetryAck with a
    nonzero credit type and grant it. Hold retry ready low, keep A's slot
    ID fixed and hold a distinct B offer until it can fire.
    Compare both attempts' valid fields and N^- fires. A's address, size,
    opcode, order/device/ewa and txnID are unchanged; (allowRetry,
    pCrdType) changes from (1,0) to (0,received type). Read waiting
    returns only at N^+ of the retry fire. B starts with (1,0).
    Require one entrance and two sends for A, one DAT, one receipt and
    one response consumption. Confirm A's release and B's later entrance
    by their separate timestamps, compare B's own response and drain it.
    """
    first = Transaction(mmio_env, read_request(mm=True, source=0xF), 1, attempts=2)
    next_entry = Transaction(mmio_env, write_request(), 1)
    ck = ("C-REISSUE",)
    await first.accept()
    await first.send(checkpoints=ck)
    ack = retry_ack(credit_type=5)
    await start_delayed_retry(first, ack)
    held = {"request": next_entry.request}
    await first.edge(first.state, completion=next_entry.completion, **held)
    await first.edge(first.state, **held)
    assert mmio_env.progress(first.request.uid).tx_requests == 1
    await first.send(checkpoints=ck, **held)
    await first.data(receipt=True, **held)
    await first.consume(**held)
    done = first.assert_released()
    await next_entry.accept(first.released, offered=True)
    assert mmio_env.progress(next_entry.request.uid).accepted_at == done.released_at + 1
    await next_entry.send(checkpoints=ck)
    await drain_clean(next_entry)
    await mmio_env.finish()


@pytest.mark.scenario("S-RXDAT-EDGE")
@pytest.mark.parametrize("attempt", ["first", "retry", "after-receipt"])
async def test_rxdat_early_probe_is_ignored_before_matching_data_fire(mmio_env, attempt):
    """P-TXREQ and P-RXDAT readiness schedule with two distinct beats.

    For first-send and credited-retry reads, use a diagnostic early beat A
    with distinct data, Err, poison and check bits on the TXREQ fire.
    Withdraw A on the next cycle and send clean matching B when eligible.
    Include a candidate control that receives its receipt and still owes
    DAT before sending B. Keep producer-hold history in S-RXDAT-HOLD.
    On the early edge require N^- RXDAT ready low and no DAT fire; ready
    rises only at N^+ and no result is newly presented. On B's N^- fire
    compare all input fields and expect ready low at N^+ with the read
    result derived only from B's selected lane and clean error pair.
    Probe an extra valid without a second fire. Require one counted DAT,
    a matching receipt, one response consumption, release and quiet tail.
    """
    retry = attempt == "retry"
    transaction = Transaction(mmio_env, read_request(), attempts=1 + int(retry))
    ck = ("C-RXDAT-EDGE",)
    await transaction.accept()
    if retry:
        await transaction.send()
        await start_delayed_retry(transaction, retry_ack())
    early = replace(CLEAN_DATA, data=CLEAN_DATA.data ^ (0xFF << 128),
                    error=3, data_check=0, poison=0xF)
    if attempt == "after-receipt":
        await transaction.send()
        await transaction.receipt()
    else:
        await transaction.send(rx_data=early, diagnostic=True, checkpoints=ck)
        assert mmio_env.progress(transaction.request.uid).rx_data == 0
        await transaction.edge(transaction.sent)
    await transaction.data(receipt=attempt != "after-receipt", checkpoints=ck)
    await transaction.edge(transaction.state, rx_data=early, diagnostic=True)
    assert mmio_env.progress(transaction.request.uid).rx_data == 1
    await transaction.consume()
    transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-RXDAT-HOLD")
@pytest.mark.parametrize("retry", [False, True], ids=["first-attempt", "retry-attempt"])
async def test_rxdat_producer_holds_payload_until_first_fire(mmio_env, retry):
    """CK-INPUT candidate hold condition at the RXDAT cut.

    Build an accepted read with TXREQ stalled on its first or credited
    retry attempt. In a controlled leaf diagnostic, offer one RxData and
    reuse it on every blocked cycle through the first eligible DAT fire.
    Release TXREQ ready on a planned edge and keep the DAT producer stable.
    Compare N^- valid, data, dataCheck, poison and respErr on every
    blocked edge and at the fire. That TXREQ edge only opens RXDAT ready
    at N^+. The later RXDAT fire drops ready and allows presentation.
    Use the immutable input beat and stored address to predict the lane
    and both error bits. A withdrawn valid or single changed field is a
    separate monitor self-check, not a legal producer history.
    Require zero early fires, one actual DAT, matching receipt, one
    upstream consumption and release with no repeated presentation.
    """
    transaction = Transaction(mmio_env, read_request(), attempts=1 + int(retry))
    ck = ("C-RXDAT-EDGE",)
    await transaction.accept()
    if retry:
        await transaction.send()
        await start_delayed_retry(transaction, retry_ack())
    held = {"rx_data": CLEAN_DATA, "diagnostic": True, "checkpoints": ck}
    for _ in range(2):
        await transaction.edge(transaction.state, **held)
    await transaction.send(**held)
    assert mmio_env.progress(transaction.request.uid).rx_data == 0
    await transaction.data(CLEAN_DATA, diagnostic=True, checkpoints=ck)
    await transaction.receipt()
    await transaction.consume()
    transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-RXDAT-LANE")
@pytest.mark.parametrize("lane", range(4), ids=[f"lane-{i}" for i in range(4)])
async def test_rxdat_response_selects_latched_address_lane(mmio_env, lane):
    """P-RXDAT byte-array oracle with four independently distinguishable lanes.

    Use four candidate aligned reads at addresses selecting lanes 0–3;
    send each TXREQ before the matching clean RxData. Use bytes 0x10–17,
    0x20–27, 0x30–37 and 0x40–47 in increasing lane order. During the
    active read hold an unaccepted B at a different lane and source.
    Freeze B's blocked offer and the four DAT fields on the N^- DAT fire.
    Compare valid N^+ and subsequent N^- response fields against the
    latched A address: little-endian bytes 8*lane through 8*lane+7 supply
    64 bits (lane 2 gives 0x3736353433323130). Compare A's size/source
    and clean errors too. The paired address detects a live-address mux.
    Count one DAT and one response fire per read, with receipt and
    release. Once accepted, finish B under its independent plan as well.
    """
    a = read_request(address=0x123456780000 + 8 * lane)
    next_lane = (lane + 1) % 4
    b = read_request(92, address=0x123456780000 + 8 * next_lane, source=0x1E)
    first, next_entry = Transaction(mmio_env, a), Transaction(mmio_env, b)
    ck = ("C-RXDAT-LANE",)
    await first.accept()
    await first.send()
    held = {"request": b}
    await first.edge(first.state, completion=next_entry.completion, **held)
    await first.data(receipt=True, **held)
    # Fixed vector cross-check for the independent byte-array oracle.
    expected_lanes = (0x1716151413121110, 0x2726252423222120,
                      0x3736353433323130, 0x4746454443424140)
    assert first.state.response.data == expected_lanes[lane]
    await first.consume(checkpoints=ck, **held)
    done = first.assert_released()
    await next_entry.accept(first.released, offered=True)
    assert mmio_env.progress(b.uid).accepted_at == done.released_at + 1
    await next_entry.send()
    await next_entry.data(receipt=True)
    assert next_entry.state.response.data == expected_lanes[next_lane]
    await next_entry.consume(checkpoints=ck)
    next_entry.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-RX-ERROR-DAT")
@pytest.mark.parametrize("error,flip,poison,denied,corrupt", [
    pytest.param(0, 0, 0, False, False, id="err0"),
    pytest.param(1, 0, 0, False, False, id="err1"),
    pytest.param(2, 0, 0, False, True, id="err2"),
    pytest.param(3, 0, 0, True, True, id="err3"),
    pytest.param(0, 1 << 17, 0, False, True, id="selected-check"),
    pytest.param(0, 1, 0, False, True, id="unselected-check"),
    *(pytest.param(0, 0, 1 << bit, False, True, id=f"poison-{bit}") for bit in range(4)),
])
async def test_rxdat_error_table_and_full_beat_checks(mmio_env, error, flip, poison, denied, corrupt):
    """P-RXDAT candidate error table and independently computed byte parity.

    Send a clean candidate read for each fresh UID; deliver matching DAT
    once TXREQ has fired. Hold data fixed while sweeping Err 0/1/2/3 with
    clean check bits and poison=0, then use Err0 with one check bit
    flipped on the selected or a different lane. Also set each poison
    bit alone. Keep unconfirmed error encodings in the diagnostic domain.
    Compare N^- DAT acceptance and the read response at N^+ presentation
    and N^- consumption. Err 0/1/2/3 gives (denied, corrupt) of
    (0,0)/(0,0)/(0,1)/(1,1). A single check/poison error gives (0,1)
    with data unchanged, including a flipped check outside the read lane.
    Require exactly one data and response fire, receipt and release per
    UID. Follow an error with a clean read of distinct identity to detect
    error carry-over and check a quiet tail after all obligations settle.
    """
    transaction = Transaction(mmio_env, read_request())
    payload = replace(CLEAN_DATA, error=error, data_check=CLEAN_DATA.data_check ^ flip, poison=poison)
    await transaction.accept()
    await transaction.send()
    await transaction.data(payload, errors=ResponseErrors(denied, corrupt), receipt=True,
                           diagnostic=bool(error or flip or poison),
                           checkpoints=("C-RX-ERROR-SOURCES",))
    await transaction.consume()
    done = transaction.assert_released()
    if error or flip or poison:
        clean = Transaction(mmio_env, read_request(93, source=0xC, address=0x2018))
        await clean.accept(transaction.released)
        assert mmio_env.progress(clean.request.uid).accepted_at == done.released_at + 1
        await clean.send()
        await drain_clean(clean)
    await mmio_env.finish()


@pytest.mark.scenario("S-RX-ERROR-RSP")
@pytest.mark.parametrize("error,denied", [(0, False), (1, False), (2, True), (3, True)],
                         ids=["err0", "err1", "err2", "err3"])
async def test_completion_rsp_error_changes_denied_with_clean_write_data(mmio_env, error, denied):
    """P-RXRSP and P-UPSTREAM candidate completion error table.

    For each fresh aligned write, send TXREQ first, then deliver matching
    CompDBID 0x5 while changing only RxResponse.error over 0/1/2/3. Use
    a clean request with fixed reference write payload. Keep unconfirmed
    injections distinct from candidate clean history.
    Check the RSP delivery and the later TXDAT N^- fire independently.
    At response presentation and N^- consumption expect opcode=0,
    accepted size/source, and (denied, corrupt) of
    (0,0)/(0,0)/(1,0)/(1,0). Compare the same Err labels with
    S-RX-ERROR-DAT as a control for conflating the error sources.
    Require one TXREQ, TXDAT and response fire and actual release per
    write. Follow an error with a clean read of different UID, compare
    its data and clean error pair, and drain both transactions.
    """
    transaction = Transaction(mmio_env, write_request())
    await transaction.accept()
    await transaction.send()
    rsp = replace(COMBINED, error=error)
    await transaction.edge(replace(transaction.busy, tx_data=write_data(transaction.request, rsp)),
                           rx_response=rsp, diagnostic=bool(error))
    assert mmio_env.progress(transaction.request.uid).tx_data == 0
    result = upstream_response(transaction.request, ResponseErrors(denied, False))
    await transaction.edge(replace(transaction.busy, response=result),
                           Handshake.TX_DATA, tx_data_ready=True,
                           checkpoints=("C-RX-ERROR-SOURCES",))
    await transaction.consume()
    transaction.assert_released()

    clean = Transaction(mmio_env, read_request())
    await clean.accept(transaction.released)
    await clean.send()
    await drain_clean(clean)
    await mmio_env.finish()


@pytest.mark.scenario("S-RX-ERROR-PRIORITY")
@pytest.mark.parametrize("order", ["simultaneous", "rsp-first", "sticky-denied", "comp-on-consume"])
async def test_simultaneous_and_separated_return_errors_are_distinguishable(mmio_env, order):
    """Candidate priority table from P-RXDAT and the design cut review.

    After a real read send with DAT and receipt outstanding, inject
    diagnostic Comp 0x4 Err0 and Err3 DAT on the same edge. Pair with
    Comp one edge earlier, Comp Err2 before clean DAT, and a fresh
    all-clean read. For the consumption control, keep a read presented
    and receipt outstanding, then deliver Err2 Comp on its response fire.
    Freeze both returns at N^-. Compare valid N^+ and consuming N^-
    response data and errors against (0,1)/(1,1)/(1,0)/(0,0) in order.
    Use old N^- response fields in the consumption control. An OR merge
    gives (1,1) for the first case; a later clean DAT must preserve denied
    in the third. Compute each pair from the planned event schedule.
    Require data, receipt, consumption, and release once per UID. Check
    no duplicate response and no error state carried to the clean read.
    Cross-class response injection remains a diagnostic.
    """
    transaction = Transaction(mmio_env, read_request(), diagnostic=True)
    ck = ("C-RX-ERROR-PRIORITY",)
    await transaction.accept()
    await transaction.send()
    if order == "simultaneous":
        await transaction.data(replace(CLEAN_DATA, error=3), errors=ResponseErrors(False, True),
                               rx_response=COMP, checkpoints=ck)
    elif order == "rsp-first":
        await transaction.edge(transaction.sent, rx_response=COMP)
        await transaction.data(replace(CLEAN_DATA, error=3), errors=ResponseErrors(True, True),
                               checkpoints=ck)
    elif order == "sticky-denied":
        await transaction.edge(transaction.sent, rx_response=replace(COMP, error=2))
        await transaction.data(errors=ResponseErrors(True, False), checkpoints=ck)
    else:
        await transaction.data(errors=ResponseErrors(), checkpoints=ck)
    await transaction.consume(**(
        {"rx_response": replace(COMP, error=2)} if order == "comp-on-consume" else {}
    ))
    await transaction.receipt(after=transaction.released)
    transaction.assert_released()

    clean = Transaction(mmio_env, read_request(92, address=0x2000, source=0x1))
    await clean.accept(transaction.released)
    await clean.send()
    await clean.data(errors=ResponseErrors(), receipt=True, checkpoints=ck)
    await clean.consume()
    clean.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-RELEASE")
@pytest.mark.parametrize("order", ["before", "same", "after", "write-last"])
async def test_release_waits_for_last_obligation_before_successor_fire(mmio_env, order):
    """P-UPSTREAM and P-RXRSP per-UID ordering from the event schedule.

    Send read A and deliver its matching DAT. Hold a distinct write B
    valid with stable fields while A is busy. Arrange 0x8 after, on, and
    before A's response fire in separate histories, plus a write A/read B
    control in which response consumption is the last write obligation.
    In the late case the final delivery has N^- ready=0, response valid=0
    and receipt waiting=1. At N^+ expect ready=1, waiting=0, and A's read
    classification still present. On the same-edge case count the receipt
    effect separately from response consumption and require no B fire.
    Compare B's entrance fire on the next edge, its new classification,
    TXREQ and result from B's own request. Drain both UIDs with separate
    timestamps and no repeated A response or inherited properties.
    """
    write = order == "write-last"
    a, b = (write_request(), read_request()) if write else (read_request(), write_request())
    first, next_entry = Transaction(mmio_env, a), Transaction(mmio_env, b)
    ck = ("C-RELEASE",)
    await first.accept()
    await first.send()
    held = {"request": b, "checkpoints": ck}
    await first.edge(first.state, completion=next_entry.completion, **held)
    if write:
        await first.clean_write(**held)
    else:
        await first.data(**held)
        if order == "before":
            await first.receipt(**held)
        await first.consume(receipt=order == "same", **held)
        if order == "after":
            assert mmio_env.progress(a.uid).released_at is None
            await first.receipt(after=first.released, **held)
    done = first.assert_released()
    assert mmio_env.progress(b.uid).accepted_at is None
    assert (done.released_at - done.response_consumed_at) == int(order == "after")
    await next_entry.accept(first.released, offered=True, checkpoints=ck)
    assert mmio_env.progress(b.uid).accepted_at == done.released_at + 1
    await next_entry.send()
    await drain_clean(next_entry)
    await mmio_env.finish()


@pytest.mark.scenario("S-RESET-LOCAL")
@pytest.mark.parametrize("history", [
    "idle", "txreq-blocked", "txdat-blocked", "credit-pending",
    "receipt-pending", "response-blocked", "valid-during-reset",
])
async def test_async_reset_clears_local_qualifiers_and_new_epoch_completes(mmio_env, history):
    """P-RESET public qualifier vector and epoch/UID ledger.

    Build the idle, blocked TXREQ, blocked TXDAT, credit pending, receipt
    pending and response blocked histories through real entrance/send
    handshakes and the applicable deliveries. Assert reset after a falling
    edge with quiet peers and observe it after settle before the next
    rise. In a separate diagnostic hold a valid offer across a reset edge.
    At N^- after reset assertion require entry ready=1 and response,
    TXREQ, TXDAT, RXDAT ready, credit query, read waiting and isRead all
    low. Invalid payload fields are outside the comparison. The reset-edge
    double high creates no UID. Check cancellation in the old epoch
    without losing its previously observed handshakes.
    Release reset, check a quiet cycle, then accept distinct B (reusing a
    UID value is a useful epoch control). Match B's own send, applicable
    data/receipt, consumption, release and quiet tail. Cross-epoch peer
    returns and external cancellation remain with S-RESET-ISOLATION.
    """
    write = history == "txdat-blocked"
    a = write_request() if write else read_request()
    transaction = Transaction(mmio_env, a, attempts=2 if history == "credit-pending" else 1)
    cancelled = history not in ("idle", "valid-during-reset")
    if cancelled:
        await transaction.accept()
        if history != "txreq-blocked":
            await transaction.send()
        if write:
            await transaction.edge(replace(transaction.busy, tx_data=write_data(a, DBID)),
                                   rx_response=DBID)
        elif history == "credit-pending":
            ack = retry_ack()
            await transaction.edge(replace(transaction.busy,
                                           credit_query=CreditQuery(ack.credit_type, ack.source)),
                                   rx_response=ack)
        elif history == "response-blocked":
            await transaction.data(receipt=True)
        elif history == "receipt-pending":
            await transaction.data()
            await transaction.consume()
        before_reset = mmio_env.progress(a.uid)

    ck = ("C-RESET-LOCAL",)
    reset_edge = EdgeExpectation(IDLE, IDLE, checkpoints=frozenset(ck))
    reset_offer = history == "valid-during-reset"
    await mmio_env.cycle(Stimulus(reset=True, request=a if reset_offer else None), reset_edge,
                    diagnostic=reset_offer)
    if cancelled:
        old = mmio_env.progress(a.uid, epoch=before_reset.epoch)
        assert old.cancelled_at is not None and old.released_at is None
        assert replace(old, cancelled_at=None) == before_reset
    with pytest.raises(KeyError):
        mmio_env.progress(a.uid)

    await mmio_env.cycle(Stimulus(), reset_edge)
    b = read_request(a.uid, source=0x7, address=0x28)
    new = Transaction(mmio_env, b, 1)
    await new.accept()
    await new.send()
    done = await drain_clean(new, checkpoints=ck)
    if cancelled:
        assert done.epoch == old.epoch + 1
        assert mmio_env.progress(a.uid, epoch=old.epoch) == old
    await mmio_env.finish()


@pytest.mark.scenario("S-RSP-WRITE", "S-TXDAT-EDGE", "S-PRESENT", "S-CONSUME")
@pytest.mark.parametrize("order,dbid_opcode", [
    pytest.param("before-dbid", 0x6, id="comp-then-dbid"),
    pytest.param("before-data", 0xE, id="dbid-then-comp"),
    pytest.param("same-data", 0x6, id="comp-with-data"),
    pytest.param("after-data", 0xE, id="comp-after-data"),
])
async def test_split_write_returns_compare_presentation_and_consumption(mmio_env, order, dbid_opcode):
    """P-RXRSP/P-TXDAT/P-UPSTREAM with independent completion and DBID inputs."""
    transaction = Transaction(mmio_env, write_request(), 1)
    await transaction.accept()
    await transaction.send()
    ck = ("C-RSP-WRITE", "C-TXDAT-EDGE", "C-PRESENT")
    await transaction.edge(transaction.busy, tx_data_ready=True, checkpoints=ck)
    assert mmio_env.progress(transaction.request.uid).tx_data == 0
    if order == "before-dbid":
        await transaction.edge(transaction.busy, rx_response=COMP, checkpoints=ck)
        await transaction.edge(transaction.busy, checkpoints=ck)

    dbid = DBID if dbid_opcode == 0x6 else RxResponse(0x267, 0xE, 0, 0xB31, 0, False)
    presented = replace(transaction.busy, tx_data=write_data(transaction.request, dbid))
    await transaction.edge(presented, rx_response=dbid,
                           tx_data_ready=order in ("before-dbid", "same-data"), checkpoints=ck)
    assert mmio_env.progress(transaction.request.uid).tx_data == 0
    if order == "before-data":
        await transaction.edge(presented, rx_response=COMP, checkpoints=ck)
    for _ in range(2):
        await transaction.edge(presented, checkpoints=ck)

    result = replace(transaction.busy, response=upstream_response(transaction.request, ResponseErrors()))
    if order == "after-data":
        await transaction.edge(transaction.busy, Handshake.TX_DATA, tx_data_ready=True, checkpoints=ck)
        await transaction.edge(transaction.busy, checkpoints=ck)
        await transaction.edge(result, rx_response=COMP, checkpoints=ck)
    elif order == "same-data":
        await transaction.edge(result, Handshake.TX_DATA, tx_data_ready=True,
                               rx_response=COMP, checkpoints=ck)
    else:
        await transaction.edge(result, Handshake.TX_DATA, tx_data_ready=True, checkpoints=ck)
    for _ in range(2):
        await transaction.edge(result, checkpoints=("C-CONSUME",))
    assert mmio_env.progress(transaction.request.uid).response_consumed_at is None
    await transaction.consume(checkpoints=("C-CONSUME",))
    transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-RSP-RECEIPT", "S-PRESENT", "S-CONSUME")
@pytest.mark.parametrize("order", ["before-data", "with-data", "before-consume", "with-consume", "after-consume"])
async def test_read_receipt_data_and_response_relative_edges(mmio_env, order):
    """P-RXRSP/P-UPSTREAM, with disjoint valid-only receipt and handshakes."""
    transaction = Transaction(mmio_env, read_request(), 1)
    await transaction.accept()
    await transaction.send()
    ck = ("C-RSP-RECEIPT", "C-PRESENT", "C-CONSUME")
    if order == "before-data":
        await transaction.receipt(checkpoints=ck)
    await transaction.data(receipt=order == "with-data", checkpoints=ck)
    ready_to_consume = mmio_env.progress(transaction.request.uid)
    assert ready_to_consume.response_observed_at is not None
    assert ready_to_consume.response_consumed_at is None
    for _ in range(2):
        await transaction.edge(transaction.state, checkpoints=ck)
    if order == "before-consume":
        await transaction.receipt(checkpoints=ck)
    await transaction.consume(receipt=order == "with-consume", checkpoints=ck)
    if order == "after-consume":
        assert mmio_env.progress(transaction.request.uid).released_at is None
        await transaction.receipt(after=transaction.released, checkpoints=ck)
    transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-TXDAT-BYTES")
@pytest.mark.parametrize("lane", range(4), ids=[f"lane-{i}" for i in range(4)])
@pytest.mark.parametrize("mask", [0xFF, 0xA5], ids=["full", "sparse"])
async def test_write_data_lane_and_byte_enable(mmio_env, lane, mask):
    """P-TXDAT byte placement, parity and metadata from accepted input."""
    high_bit = (lane + int(mask == 0xA5)) % 2
    request = write_request(opcode=int(mask == 0xA5), mask=mask,
                            address=0x2000 + (32 * high_bit) + (8 * lane))
    transaction = Transaction(mmio_env, request)
    await transaction.accept()
    await transaction.send()
    dbid = COMBINED if high_bit else RxResponse(0x267, 0x5, 0, 0xB31, 0, False)
    await check_write_bytes(transaction, dbid)
    await mmio_env.finish()


@pytest.mark.scenario("S-TXDAT-BYTES")
@pytest.mark.parametrize("case", ["zero-mask", "corrupt"])
async def test_write_data_diagnostic_bytes(mmio_env, case):
    """P-TXDAT leaf diagnostics with fixed metadata and bounded obligations."""
    request = write_request(mask=0 if case == "zero-mask" else 0xA5, corrupt=case == "corrupt",
                            address=0x2030)
    transaction = Transaction(mmio_env, request, diagnostic=True)
    await transaction.accept()
    await transaction.send()
    await check_write_bytes(transaction, COMBINED)
    await mmio_env.finish()


async def check_write_bytes(transaction, dbid):
    payload = write_data(transaction.request, dbid)
    presented = replace(transaction.busy, tx_data=payload)
    await transaction.edge(presented, rx_response=dbid, tx_data_ready=True)
    assert transaction.mmio_env.progress(transaction.request.uid).tx_data == 0
    await transaction.edge(presented)
    result = upstream_response(transaction.request, ResponseErrors())
    await transaction.edge(replace(transaction.busy, response=result), Handshake.TX_DATA,
                           tx_data_ready=True, checkpoints=("C-TXDAT-BYTES",))
    await transaction.consume()
    transaction.assert_released()




@pytest.mark.random
@pytest.mark.scenario("S-TXREQ-FIELDS", "S-TXDAT-BYTES", "S-CONSUME")
@pytest.mark.parametrize("offset", range(8), ids=[f"offset-{8 * i}" for i in range(8)])
async def test_random_write_payload_under_backpressure(mmio_env, mmio_scenario_random, offset):
    """Sample partial writes across every offset of an aligned 64-byte window."""
    rng = mmio_scenario_random
    address = 0x2000 + 64 * rng.randrange(4) + 8 * offset
    data = bytes(rng.sample(range(1, 256), 8))
    mask = rng.randrange(1, 0xFF)
    request = write_request(address=address, mask=mask, data=int.from_bytes(data, "little"))
    transaction = Transaction(mmio_env, request, entry_id=offset % 2)
    req_wait, dat_wait, resp_wait = rng.randint(2, 5), rng.randint(1, 4), rng.randint(1, 4)

    await transaction.accept()
    for _ in range(req_wait):
        await transaction.edge(transaction.first, checkpoints=("C-TXREQ-FIELDS",))
    await transaction.send(checkpoints=("C-TXREQ-FIELDS",))

    dbid = COMBINED
    presented = replace(transaction.busy, tx_data=write_data(request, dbid))
    await transaction.edge(presented, rx_response=dbid, tx_data_ready=True)
    for _ in range(dat_wait):
        await transaction.edge(presented, checkpoints=("C-TXDAT-BYTES",))

    result = replace(transaction.busy, response=Response(0, request.size, request.source, False, None, False))
    await transaction.edge(result, Handshake.TX_DATA, tx_data_ready=True, checkpoints=("C-TXDAT-BYTES",))
    for _ in range(resp_wait):
        await transaction.edge(result, checkpoints=("C-CONSUME",))
    await transaction.consume(checkpoints=("C-CONSUME",))
    transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.random
@pytest.mark.scenario("S-TXREQ-FIELDS", "S-RXDAT-LANE", "S-CONSUME")
@pytest.mark.parametrize("lane", range(4), ids=[f"lane-{i}" for i in range(4)])
async def test_random_read_lane_under_backpressure(mmio_env, mmio_scenario_random, lane):
    """Sample clean aligned reads using distinct bytes in the four candidate lanes."""
    rng = mmio_scenario_random
    lane_start = 8 * lane
    address = 0x123456780000 + 32 * rng.randrange(8) + lane_start
    block = bytes(rng.sample(range(1, 256), 32))
    request = read_request(address=address)
    transaction = Transaction(mmio_env, request, entry_id=lane % 2)
    req_wait, dat_wait, resp_wait = rng.randint(2, 5), rng.randint(1, 4), rng.randint(1, 4)

    await transaction.accept()
    for _ in range(req_wait):
        await transaction.edge(transaction.first, checkpoints=("C-TXREQ-FIELDS",))
    await transaction.send(checkpoints=("C-TXREQ-FIELDS",))
    await transaction.receipt()
    for _ in range(dat_wait):
        await transaction.edge(transaction.state)

    payload = clean_rx_data(block)
    expected_lane = int.from_bytes(block[lane_start:lane_start + 8], "little")
    response = Response(1, request.size, request.source, False, expected_lane, False)
    presented = replace(transaction.busy, response=response)
    await transaction.edge(presented, Handshake.RX_DATA, rx_data=payload, checkpoints=("C-RXDAT-LANE",))
    for _ in range(resp_wait):
        await transaction.edge(presented, checkpoints=("C-CONSUME",))
    await transaction.consume(checkpoints=("C-CONSUME",))
    transaction.assert_released()
    await mmio_env.finish()


@pytest.mark.scenario("S-TXREQ-FIELDS", "S-TXDAT-BYTES", "S-CONSUME")
@pytest.mark.parametrize(
    ("lane", "source_bytes"),
    [
        pytest.param(0, bytes.fromhex("13 aa 49 d8 6f 86 9d b4"), id="lane-0"),
        pytest.param(1, bytes.fromhex("5e 7d cc 62 7a 91 a8 bf"), id="lane-1"),
        pytest.param(2, bytes.fromhex("69 44 57 7f 85 9c b3 ca"), id="lane-2"),
        pytest.param(3, bytes.fromhex("74 7a 6a 79 b0 e7 be d5"), id="lane-3"),
    ],
)
async def test_native_coverage_write_data_fields(mmio_env, lane, source_bytes):
    """Compare distinct bytes, both byte parities and the returned DBID in each lane."""
    request = write_request(
        opcode=0,
        mask=0xFF,
        address=0x2000 + 32 * (lane % 2) + 8 * lane,
        data=int.from_bytes(source_bytes, "little"),
    )
    transaction = Transaction(mmio_env, request)
    await transaction.accept()
    await transaction.send(checkpoints=("C-TXREQ-FIELDS",))
    await check_write_bytes(transaction, replace(COMBINED, dbid=0xAEB))
    await mmio_env.finish()


@pytest.mark.scenario("S-TXREQ-FIELDS", "S-RXDAT-LANE", "S-CONSUME")
async def test_native_coverage_read_address_and_data_fields(mmio_env):
    """Compare a four-byte aligned address and the returned 64-bit lane."""
    base_block = bytes(range(0x45, 0x65))
    before = IDLE
    for uid, lane_byte in enumerate((0x70, 0x74), start=91):
        request = read_request(uid=uid, size=2, address=0x0400_0880_920C, mask=0xF0)
        transaction = Transaction(mmio_env, request, entry_id=1)
        await transaction.accept(before=before)
        await transaction.edge(transaction.first, checkpoints=("C-TXREQ-FIELDS",))
        await transaction.send(checkpoints=("C-TXREQ-FIELDS",))
        await transaction.receipt()

        block = base_block[:15] + bytes((lane_byte,)) + base_block[16:]
        expected_lane = int.from_bytes(block[8:16], "little")
        response = Response(1, request.size, request.source, False, expected_lane, False)
        presented = replace(transaction.busy, response=response)
        await transaction.edge(
            presented, Handshake.RX_DATA, rx_data=clean_rx_data(block), checkpoints=("C-RXDAT-LANE",),
        )
        await transaction.edge(presented, checkpoints=("C-CONSUME",))
        await transaction.consume(checkpoints=("C-CONSUME",))
        transaction.assert_released()
        before = transaction.released

    await mmio_env.finish()


@pytest.mark.scenario("S-RESET-LOCAL", "S-TXREQ-FIELDS", "S-RXDAT-LANE")
@pytest.mark.parametrize("mmio_env", ["quiet-first", "reset-first"], indirect=True)
async def test_startup_then_runtime_reset_completes_independent_request(mmio_env):
    """Reset after the first evaluation, then complete an independently planned read."""
    transaction = Transaction(mmio_env, read_request(uid=93), entry_id=1)
    await transaction.accept(checkpoints=("C-ENTRY",))
    await transaction.send(checkpoints=("C-TXREQ-FIELDS",))
    await drain_clean(transaction)
    transaction.assert_released()
    await mmio_env.finish()
