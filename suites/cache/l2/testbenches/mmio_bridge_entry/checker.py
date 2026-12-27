"""Compare actual edge snapshots and settle transaction obligations by epoch and UID."""

from dataclasses import dataclass, field

from toffee import Scoreboard

from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion,
    Handshake,
    Outputs,
    Request,
    TransactionProgress,
)


READ = 0x4
WRITE = (0x0, 0x1)
RETRY_ACK = 0x3
READ_RECEIPT = 0x8
WRITE_COMPLETION = frozenset((0x4, 0x5))
WRITE_DBID = frozenset((0x5, 0x6, 0xE))
RESET_OUTPUTS = Outputs(request_ready=True)


class ObligationError(AssertionError):
    """An offered or accepted transaction violated its local completion plan."""


@dataclass(frozen=True)
class TransactionKey:
    epoch: int
    uid: int


@dataclass
class LedgerEntry:
    key: TransactionKey
    request: Request
    completion: Completion
    offered_at: int
    accepted_at: int | None = None
    entry_id: int | None = None
    response_observed_at: int | None = None
    response_consumed_at: int | None = None
    released_at: int | None = None
    cancelled_at: int | None = None
    receipts: int = 0
    counts: dict[Handshake, int] = field(default_factory=dict)
    delivered_rsp: set[int] = field(default_factory=set)
    granted: bool = False

    def outstanding(self):
        if self.cancelled_at is not None:
            return {}
        if self.accepted_at is None:
            return {"acceptance": 1}
        planned = {
            Handshake.TX_REQUEST: self.completion.tx_requests,
            Handshake.RX_DATA: self.completion.rx_data,
            Handshake.TX_DATA: self.completion.tx_data,
            Handshake.RESPONSE: 1,
        }
        debts = {
            event.value: count - self.counts.get(event, 0)
            for event, count in planned.items()
            if count != self.counts.get(event, 0)
        }
        if self.receipts != int(self.completion.read_receipt):
            debts["receipt_effect"] = int(self.completion.read_receipt) - self.receipts
        return debts


class EdgeChecker:
    """Use one Scoreboard for all channels, then update the accepted UID ledger."""

    def __init__(self):
        self._scoreboard = Scoreboard("mmio_bridge_entry public cut")
        self.epoch = 0
        self.entries = {}
        self.pending = None
        self.active = None
        self._reset = False

    def _check(self, edge, label, expected, actual):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as error:
            error.add_note(
                f"MMIOBridgeEntry edge {edge}, {label}, epoch {self.epoch}"
            )
            raise

    def progress(self, uid, *, epoch=None):
        key = TransactionKey(self.epoch if epoch is None else epoch, uid)
        entry = self.entries[key]
        return TransactionProgress(
            epoch=key.epoch,
            uid=key.uid,
            offered_at=entry.offered_at,
            accepted_at=entry.accepted_at,
            response_observed_at=entry.response_observed_at,
            response_consumed_at=entry.response_consumed_at,
            released_at=entry.released_at,
            cancelled_at=entry.cancelled_at,
            tx_requests=entry.counts.get(Handshake.TX_REQUEST, 0),
            rx_data=entry.counts.get(Handshake.RX_DATA, 0),
            tx_data=entry.counts.get(Handshake.TX_DATA, 0),
            receipt_effects=entry.receipts,
        )

    def validate_stimulus(self, edge, stimulus, completion, diagnostic):
        """Reject malformed offers and unsupported producer histories before driving."""
        request = stimulus.request
        if request is not None and (type(request.uid) is not int or request.uid < 0):
            raise ValueError("request.uid must be a nonnegative integer")
        if not stimulus.rx_response_valid and (
            not diagnostic or stimulus.rx_response is None
        ):
            raise ValueError("inactive RXRSP payload requires a diagnostic RxResponse")
        if stimulus.reset:
            if completion is not None:
                raise ValueError("reset cannot start a completion plan")
            if not diagnostic and any((
                request,
                stimulus.rx_response,
                stimulus.rx_data,
                stimulus.credit_grant,
            )):
                raise ValueError("candidate producers are quiet during reset")
            return

        if self.pending is not None:
            if request != self.pending.request or completion is not None:
                raise ObligationError(
                    f"edge {edge}: offer changed before acceptance: {self.pending.key}"
                )
        elif request is not None:
            key = TransactionKey(self.epoch, request.uid)
            if key in self.entries:
                raise ObligationError(f"edge {edge}: reused offered UID {key}")
            self._validate_completion(request, completion, diagnostic)
        elif completion is not None:
            raise ValueError("a completion plan requires a new request offer")

        if not diagnostic:
            self._validate_producers(stimulus)

    @staticmethod
    def _validate_completion(request, completion, diagnostic):
        if not isinstance(completion, Completion):
            raise TypeError("a new request offer requires a Completion")
        for name, minimum in (
            ("tx_requests", 1),
            ("rx_data", 0),
            ("tx_data", 0),
            ("budget", 1),
        ):
            value = getattr(completion, name)
            if type(value) is not int or value < minimum:
                raise ValueError(
                    f"completion.{name} must be an integer >= {minimum}"
                )
        if type(completion.read_receipt) is not bool:
            raise TypeError("completion.read_receipt must be a bool")
        if diagnostic:
            return
        read = request.opcode == READ
        if not read and request.opcode not in WRITE:
            raise ValueError(
                f"request.opcode {request.opcode:#x} is outside the candidate domain"
            )
        width = 1 << request.size
        if request.address % width:
            raise ValueError(
                "request.address must be aligned to the candidate access size"
            )
        mask = ((1 << width) - 1) << (request.address % 8)
        if (
            not request.mask
            or request.mask & ~mask
            or (request.opcode != 1 and request.mask != mask)
        ):
            raise ValueError(
                "request.mask must select legal bytes of the candidate access"
            )
        if request.corrupt:
            raise ValueError(
                "request.corrupt requires a diagnostic write or read probe"
            )
        if (completion.rx_data, completion.tx_data, completion.read_receipt) != (
            int(read),
            int(not read),
            read,
        ):
            raise ValueError(
                "completion must account for the candidate read or write obligations"
            )
        if completion.tx_requests not in (1, 2):
            raise ValueError(
                "candidate completion requires one send or one credited retry"
            )

    def _validate_producers(self, stimulus):
        active = self.active
        rsp = stimulus.rx_response
        opcode = rsp.opcode if rsp is not None else None
        if active is not None and stimulus.entry_id != active.entry_id:
            raise ValueError("entry_id changed during the accepted transaction")
        if opcode is None and stimulus.rx_data is None and not stimulus.credit_grant:
            return
        if active is None:
            raise ValueError("peer delivery requires an accepted entry")

        delivered = active.delivered_rsp
        retry = RETRY_ACK in delivered
        sent = active.counts.get(Handshake.TX_REQUEST, 0) == 1 + int(retry)
        read = active.request.opcode == READ
        if stimulus.credit_grant and (
            active.granted or not (retry or opcode == RETRY_ACK)
        ):
            raise ValueError("credit grant requires an unmatched RetryAck")
        if (rsp is not None or stimulus.rx_data is not None) and not sent:
            raise ValueError("peer return requires TXREQ acceptance on an earlier edge")
        if stimulus.rx_data is not None and (
            not read or active.counts.get(Handshake.RX_DATA, 0)
        ):
            raise ValueError("RXDAT requires an outstanding read data beat")
        if opcode is None:
            return
        if opcode == RETRY_ACK:
            if (
                delivered
                or active.completion.tx_requests != 2
                or stimulus.rx_data is not None
                or active.counts.get(Handshake.RX_DATA, 0)
            ):
                raise ValueError(
                    "RetryAck requires an unreplied first attempt and a retry plan"
                )
        elif read:
            if opcode != READ_RECEIPT or opcode in delivered:
                raise ValueError(
                    "read RXRSP requires an outstanding ReadReceipt"
                )
        elif (
            opcode not in WRITE_COMPLETION | WRITE_DBID
            or (opcode in WRITE_COMPLETION and WRITE_COMPLETION & delivered)
            or (opcode in WRITE_DBID and WRITE_DBID & delivered)
        ):
            raise ValueError(
                "write RXRSP requires a new completion or DBID delivery"
            )

    def observe(
        self,
        edge,
        stimulus,
        driven,
        before,
        after,
        expected,
        completion,
        *,
        diagnostic,
    ):
        """Compare frozen samples before mutating ledger or granting coverage credit."""
        before_outputs = before.outputs()
        after_outputs = after.outputs()
        fires = before.accepted()
        self._check(
            edge,
            "stable input image",
            driven,
            {name: before.pins[name] for name in driven},
        )
        self._check(edge, "N^- outputs", expected.before, before_outputs)
        self._check(edge, "N^+ outputs", expected.after, after_outputs)
        self._check(edge, "N^- handshakes", expected.fires, fires)

        if stimulus.reset:
            self._check(
                edge,
                "reset suppresses side effects before the edge",
                RESET_OUTPUTS,
                before_outputs,
            )
            self._check(
                edge,
                "reset suppresses side effects after the edge",
                RESET_OUTPUTS,
                after_outputs,
            )
            self._check(edge, "reset owner UID", expected.owner_uid, None)
            self._cancel(edge)
            return expected.checkpoints
        self._reset = False
        self._offer(edge, stimulus.request, completion)
        accepted = Handshake.REQUEST in fires
        current = self.active or (self.pending if accepted else None)
        self._check(
            edge,
            "edge owner UID",
            expected.owner_uid,
            current.key.uid if current else None,
        )
        if self.active is not None:
            if not diagnostic:
                if stimulus.rx_response is not None:
                    self.active.delivered_rsp.add(stimulus.rx_response.opcode)
                self.active.granted |= stimulus.credit_grant
            self._settle(
                edge,
                stimulus,
                before_outputs,
                after_outputs,
                fires,
            )
        elif fires - {Handshake.REQUEST} or any((
            before_outputs.tx_request,
            before_outputs.tx_data,
            before_outputs.response,
            before_outputs.credit_query,
        )) or (
            not accepted
            and any((
                after_outputs.tx_request,
                after_outputs.tx_data,
                after_outputs.response,
                after_outputs.credit_query,
            ))
        ):
            raise ObligationError(
                f"edge {edge}: side effect with no accepted UID"
            )
        if accepted:
            if self.active is not None or self.pending is None:
                raise ObligationError(
                    f"edge {edge}: entry accepted without an available slot and offer"
                )
            self.active, self.pending = self.pending, None
            self.active.accepted_at = edge
            self.active.entry_id = stimulus.entry_id
            if after_outputs.response is not None:
                self.active.response_observed_at = edge
        for entry in (self.active, self.pending):
            if (
                entry is not None
                and edge - entry.offered_at >= entry.completion.budget
            ):
                raise ObligationError(
                    f"edge {edge}: {entry.key} exceeded its local completion budget"
                )
        return expected.checkpoints

    def _offer(self, edge, request, completion):
        if request is not None and self.pending is None:
            key = TransactionKey(self.epoch, request.uid)
            self.pending = self.entries[key] = LedgerEntry(
                key,
                request,
                completion,
                edge,
            )

    def _settle(self, edge, stimulus, before, after, fires):
        entry = self.active
        for event in fires - {Handshake.REQUEST}:
            entry.counts[event] = entry.counts.get(event, 0) + 1
        if after.response is not None and entry.response_observed_at is None:
            entry.response_observed_at = edge
        if Handshake.RESPONSE in fires:
            entry.response_consumed_at = edge
        # RXRSP has no acceptance pulse. Record only a visible receipt effect.
        if (
            stimulus.rx_response_valid
            and stimulus.rx_response is not None
            and stimulus.rx_response.opcode == READ_RECEIPT
            and before.waiting_for_receipt
            and not after.waiting_for_receipt
        ):
            entry.receipts += 1
        debts = entry.outstanding()
        if any(count < 0 for count in debts.values()):
            raise ObligationError(
                f"edge {edge}: duplicate side effect for {entry.key}: {debts}"
            )
        if not before.request_ready and after.request_ready:
            if debts:
                raise ObligationError(
                    f"edge {edge}: {entry.key} released with outstanding {debts}"
                )
            entry.released_at = edge
            self.active = None

    def _cancel(self, edge):
        if self._reset:
            return
        for entry in (self.pending, self.active):
            if entry is not None:
                entry.cancelled_at = edge
        self.pending = self.active = None
        self.epoch += 1
        self._reset = True

    def assert_drained(self):
        outstanding = {
            entry.key: {
                **entry.outstanding(),
                **(
                    {"release": 1}
                    if entry.accepted_at is not None
                    else {}
                ),
            }
            for entry in (self.active, self.pending)
            if entry is not None
        }
        if outstanding:
            raise ObligationError(
                f"outstanding MMIOBridgeEntry obligations: {outstanding}"
            )
