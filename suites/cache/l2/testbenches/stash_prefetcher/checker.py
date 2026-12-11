"""Compare complete snapshots before updating any transaction obligation."""

from collections import Counter
from itertools import chain

from suites.cache.l2.testbenches.stash_prefetcher.coverage import LOCAL_IDS, TX_FIELDS
from suites.cache.l2.testbenches.stash_prefetcher.model import Pending, TransactionLedger
from suites.cache.l2.testbenches.stash_prefetcher.transactions import Accepted, ResponseProbe


class ContractViolation(AssertionError):
    """A specific observation or test-side obligation failed."""


class LeafChecker:
    def __init__(self, scoreboard, coverage):
        self._scoreboard = scoreboard
        self._coverage = coverage
        self.ledger = TransactionLedger()
        self._accept_edges = {}

    @property
    def coverage(self):
        return self._coverage

    def equal(self, label, expected, actual):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as error:
            raise ContractViolation(f"{label}: {error}") from error

    def validate_stimulus(self, stimulus):
        ledger = self.ledger
        if isinstance(stimulus.response, Accepted):
            reply = stimulus.response
            if ledger.inflight.get(reply.txn_id) is not reply:
                raise ContractViolation(
                    f"response owner is stale, unknown or already consumed: "
                    f"UID {reply.uid}, epoch {reply.epoch}, ID {reply.txn_id:#05x}"
                )
        if isinstance(stimulus.response, ResponseProbe) and stimulus.response.valid:
            if stimulus.response.txn_id in ledger.inflight:
                raise ContractViolation("valid response probe would consume an owned ID")
        if stimulus.hint is not None and stimulus.hint.uid in ledger.offered:
            raise ContractViolation(f"repeated offer UID {stimulus.hint.uid}")
        if stimulus.accept_uid is not None and stimulus.accept_uid not in ledger.pending:
            raise ContractViolation(f"UID {stimulus.accept_uid} is not pending before request acceptance")

    def verify_reset(self, cancel_uids, before):
        self.equal("explicit reset cancellations", frozenset(cancel_uids), self.ledger.outstanding)
        self.equal("reset has propagated", True, before.reset)
        self.equal("request candidate during reset", None, before.tx)
        self.equal("response ready during reset", False, before.rsp_ready)
        self.ledger.reset()
        self._accept_edges.clear()

    def _match_request(self, edge, stimulus):
        if edge.tx is None:
            if stimulus.accept_uid is not None:
                raise ContractViolation(f"missing request acceptance for UID {stimulus.accept_uid}")
            return None
        if stimulus.forbid_tx:
            raise ContractViolation(f"unexpected request at cycle {edge.cycle}: {dict(edge.tx)}")

        ledger = self.ledger
        txn_id = edge.tx["txnID"]
        if type(txn_id) is not int or txn_id not in LOCAL_IDS:
            raise ContractViolation(f"invalid request ID {txn_id!r} at cycle {edge.cycle}")
        if txn_id in ledger.inflight:
            raise ContractViolation(f"duplicate request ID {txn_id:#05x} at cycle {edge.cycle}")
        if stimulus.accept_uid is not None:
            if not edge.tx_fire:
                raise ContractViolation(f"UID {stimulus.accept_uid} did not transfer with valid and ready")
            item = ledger.pending.get(stimulus.accept_uid)
            matches = () if item is None else (item,)
        elif len(ledger.pending) == 1:
            matches = tuple(ledger.pending.values())
        else:
            # Compare against the pending relation from the input plan. The
            # observed address and ID can identify a candidate in that relation.
            matches = tuple(
                item for item in ledger.pending.values()
                if item.address == edge.tx["addr"]
                and item.hint.expected_id in (None, txn_id)
            )
        if not matches or (edge.tx_fire and len(matches) != 1):
            raise ContractViolation(
                f"cycle {edge.cycle}: request ID {txn_id:#05x} "
                f"has {len(matches)} eligible pending UIDs, pending={tuple(ledger.pending)}"
            )

        expected = matches[0].request_fields()
        if len(matches) == 1:
            (item,) = matches
            subject = f"UID {item.hint.uid}"
        else:
            # A stalled offer with indistinguishable candidates establishes no
            # ownership. Check common fields and require a distinguishable
            # history if the window declares any of them dropped.
            item = None
            if any(candidate.hint.uid in stimulus.candidate_drops for candidate in matches):
                raise ContractViolation("candidate drop needs a distinguishable waiting request")
            if any(candidate.hint.expected_id is None for candidate in matches):
                expected.pop("txnID", None)
            subject = "waiting candidates"
        self.equal(
            f"request fields for {subject} at cycle {edge.cycle}",
            expected, {field: edge.tx[field] for field in expected},
        )
        return item

    def consume(self, edge, stable, stimulus):
        """Return receipts only after pre-edge and post-edge comparisons."""
        if edge.tx is not None:
            self.equal("request fields", TX_FIELDS, frozenset(edge.tx))
        self._coverage.sample_edge(edge)
        hint = stimulus.hint
        self.equal("driven hint", (
            0 if hint is None else hint.addr,
            hint is not None and hint.valid, hint is not None and hint.enabled,
        ), (edge.hint_addr, edge.hint_valid, edge.hint_enable))
        self.equal("driven tx permission", stimulus.tx_ready, edge.tx_ready)
        self.equal("driven response", (stimulus.response_id, stimulus.response_valid),
                   (edge.rsp_id, edge.rsp_valid))
        self.equal("post-edge snapshot cycle and reset", (edge.cycle, edge.reset),
                   (stable.after_cycle, stable.reset))
        self.equal("response ID across the sampling window", stimulus.response_id, stable.rsp_id)

        if edge.reset:
            self.equal("no transfer during reset", (False, False, False),
                       (edge.hint, edge.tx_fire, edge.rsp_fire))
            self.equal("reset port state", (None, False, None, False),
                       (edge.tx, edge.rsp_ready, stable.tx, stable.rsp_ready))
            return None, None

        ledger = self.ledger
        owner = ledger.inflight.get(stimulus.response_id)
        self.equal(f"pre-edge response ready for {stimulus.response_id:#05x}",
                   owner is not None, edge.rsp_ready)
        authorized = owner is not None and stimulus.response is owner
        self.equal("authorized response consumption", authorized, edge.rsp_fire)
        item = self._match_request(edge, stimulus)
        accepting = item if edge.tx_fire else None

        qualifies = hint is not None and hint.valid and hint.enabled
        self.equal("qualified hint", qualifies, edge.hint)
        offered = Pending.from_hint(hint, edge.cycle, ledger.epoch) if qualifies else None
        pending_before = frozenset(ledger.pending)
        available = pending_before | ({hint.uid} if qualifies else set())
        if not set(stimulus.candidate_drops) <= available:
            raise ContractViolation(f"invalid candidate drop UIDs {stimulus.candidate_drops}")
        if item is not None and item.hint.uid in stimulus.candidate_drops:
            raise ContractViolation(f"candidate drop UID {item.hint.uid} is still visible")

        # The response uses exclusively pre-edge ownership. A successful TX
        # can establish eligibility in the propagated post-edge state only.
        sent_before = tuple(ledger.inflight)
        consumed_before = frozenset(ledger.consumed_ids)
        post_ids = set(sent_before)
        if authorized:
            post_ids.remove(owner.txn_id)
        txn_id = edge.tx["txnID"] if accepting else None
        if accepting:
            post_ids.add(txn_id)
        self.equal(f"post-edge response ready for {stimulus.response_id:#05x}",
                   stimulus.response_id in post_ids, stable.rsp_ready)

        if offered:
            ledger.offer(offered)
        if authorized:
            ledger.consume(owner)
        accepted = ledger.accept(accepting, cycle=edge.cycle, txn_id=txn_id) if accepting else None
        for uid in stimulus.candidate_drops:
            ledger.drop(uid)

        if accepted:
            self._accept_edges[accepted.uid] = edge
            compared = accepting.request_fields().keys()
            # Without an exact predeclared ID the valid full-ID domain and
            # active uniqueness were checked, but no allocation policy was.
            if TX_FIELDS <= compared:
                self._coverage.sample_tx_compared(edge, matched_fields=compared)
        if authorized:
            self._coverage.sample_source_compared(
                self._accept_edges.pop(owner.uid), (edge,),
                owned_once=True, stable_through_consume=True,
            )

        known_pending = {edge.tx["txnID"]} if item is not None else set()
        if (len(pending_before) <= len(known_pending)
                or edge.rsp_id in sent_before or edge.rsp_id > max(LOCAL_IDS)):
            self._coverage.sample_response_compared(
                edge, sent_before=sent_before, pending_before=known_pending,
                consumed_before=consumed_before, matched=True, stable=stable,
                checked_release=authorized,
            )
        return accepted, owner if authorized else None

    def assert_settled(self):
        ledger = self.ledger
        if ledger.outstanding:
            raise ContractViolation(
                f"unfinished transactions: pending UIDs={tuple(ledger.pending)}, "
                f"response UIDs={tuple(item.uid for item in ledger.inflight.values())}"
            )
        terminal_counts = Counter(chain(ledger.completed, ledger.dropped, ledger.cancelled))
        self.equal("every offered UID reaches one declared terminal state",
                   {uid: 1 for uid in ledger.offered}, dict(terminal_counts))
