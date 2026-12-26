"""Public transaction API for the TLB_3 environment.

Tests use these transaction methods instead of touching physical pins.  The API
keeps four distinct events separate:

* :meth:`offer_query` / :meth:`offer_queries` validate and queue a request
  (``offered``) without advancing the hardware.
* :meth:`accept` drives one rising edge and marks the queued requests accepted
  (``accepted``); TLB_3 has no ready/backpressure, so acceptance is immediate.
* :meth:`response` delivers the immutable sampled response for an accepted
  request (``completed``) with the widths sampled on this binding.
* :meth:`finish` checks that every offer was accepted or withdrawn, every
  accepted request produced its promised response, and no unexpected or late
  response appears in the idle observation window.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Tuple

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import (
    AcceptedQuery,
    Config,
    CycleSnapshot,
    Fence,
    Fill,
    LANES,
    OfferedQuery,
    Pending,
    ProcessedQuery,
    Query,
    Redirect,
    TransactionValidationError,
    normalize_queries,
    queries_from_mapping,
)


@dataclass(frozen=True)
class AcceptedBatch:
    """One acceptance edge with all accepted query handles and its snapshot."""

    queries: Tuple[AcceptedQuery, ...]
    accepted_cycle: int
    snapshot: CycleSnapshot

    def by_lane(self) -> Dict[int, AcceptedQuery]:
        return {accepted.query.lane: accepted for accepted in self.queries}


class TLB3Agent:
    """Transaction-level API over one bound TLB_3 environment."""

    def __init__(self, env) -> None:
        self.env = env
        self.ledger: Dict[str, list] = {
            "offered": [0, 0, 0],
            "accepted": [0, 0, 0],
            "completed": [0, 0, 0],
            "cancelled": [0, 0, 0],
            "unexpected": [0, 0, 0],
            "withdrawn": [0, 0, 0],
        }
        self._next_sequence = 0
        self._pending_offers: Dict[int, OfferedQuery] = {}
        self._batches_by_cycle: Dict[int, AcceptedBatch] = {}
        self._accepted_by_sequence: Dict[int, AcceptedQuery] = {}
        self._responses: Dict[int, ProcessedQuery] = {}
        self._cancelled_sequences = set()

    @property
    def outstanding(self) -> list:
        return [
            self.ledger["accepted"][lane] - self.ledger["completed"][lane]
            for lane in LANES
        ]

    @property
    def pending_offers(self) -> Tuple[OfferedQuery, ...]:
        return tuple(self._pending_offers.values())

    def _offer_one(self, query: Query) -> OfferedQuery:
        if not isinstance(query, Query):
            raise TypeError(f"query must be a Query, got {type(query).__name__}")
        query.validate()
        self._next_sequence += 1
        handle = OfferedQuery(sequence=self._next_sequence, query=query)
        self._pending_offers[handle.sequence] = handle
        self.ledger["offered"][query.lane] += 1
        return handle

    def offer(self, query: Query) -> OfferedQuery:
        """Validate and record one offered request without driving pins."""
        return self._offer_one(query)

    def offer_query(
        self,
        lane: int,
        vaddr: int,
        from_hw_prefetch: int = 0,
    ) -> OfferedQuery:
        """Validate and record one offered request without driving pins."""
        return self._offer_one(
            Query(lane=lane, vaddr=vaddr, from_hw_prefetch=from_hw_prefetch)
        )

    def offer_query_mapping(self, fields: Mapping[str, Any]) -> OfferedQuery:
        """Offer one request built from an exact mapping (no missing/unknown keys)."""
        return self._offer_one(Query.from_mapping(fields))

    def offer_queries(self, mapping: Mapping[int, Any]) -> Tuple[OfferedQuery, ...]:
        """Validate a multi-lane mapping and queue every request as offered."""
        queries = queries_from_mapping(mapping)
        return tuple(self._offer_one(query) for query in queries)

    async def accept(
        self,
        *offers: OfferedQuery,
        cfg: Optional[Config] = None,
        fill: Optional[Fill] = None,
        fence: Optional[Fence] = None,
        redirect: Optional[Redirect] = None,
        pending: Optional[Pending] = None,
    ) -> AcceptedBatch:
        """Drive one edge for the offered requests and mark them accepted."""
        if not offers:
            raise TransactionValidationError(
                "accept requires at least one offered query; use step() for idle cycles"
            )
        queries = []
        seen_lanes = set()
        for handle in offers:
            if not isinstance(handle, OfferedQuery):
                raise TypeError(
                    f"accept expects OfferedQuery handles, got {type(handle).__name__}"
                )
            current = self._pending_offers.get(handle.sequence)
            if current is None or current != handle:
                raise TransactionValidationError(
                    f"offered sequence {handle.sequence} is unknown or already accepted"
                )
            lane = handle.query.lane
            if lane in seen_lanes:
                raise TransactionValidationError(
                    f"duplicate offered query for lane {lane} on one edge"
                )
            seen_lanes.add(lane)
            queries.append(handle)

        snapshot = await self.env._step_raw(
            queries=tuple(handle.query for handle in queries),
            fill=fill,
            fence=fence,
            redirect=redirect,
            cfg=cfg,
            pending=pending,
        )

        for handle in queries:
            del self._pending_offers[handle.sequence]
        accepted_queries = []
        for handle in queries:
            self.ledger["accepted"][handle.query.lane] += 1
            accepted = AcceptedQuery(
                sequence=handle.sequence,
                query=handle.query,
                accepted_cycle=snapshot.cycle,
            )
            accepted_queries.append(accepted)
            self._accepted_by_sequence[accepted.sequence] = accepted
        batch = AcceptedBatch(
            queries=tuple(accepted_queries),
            accepted_cycle=snapshot.cycle,
            snapshot=snapshot,
        )
        self._batches_by_cycle[snapshot.cycle] = batch
        for lane in LANES:
            if snapshot.result(lane).valid and lane not in seen_lanes:
                self.ledger["unexpected"][lane] += 1
        return batch

    def _response_for(
        self, accepted: AcceptedQuery, batch: AcceptedBatch
    ) -> ProcessedQuery:
        cached = self._responses.get(accepted.sequence)
        if cached is not None:
            return cached
        if accepted.sequence in self._cancelled_sequences:
            raise TransactionValidationError(
                f"query sequence {accepted.sequence} was cancelled by reset"
            )
        record = ProcessedQuery(
            accepted=accepted,
            snapshot=batch.snapshot,
            sampled_widths=dict(batch.snapshot.sampled_widths),
        )
        self._responses[accepted.sequence] = record
        if batch.snapshot.result(accepted.query.lane).valid:
            self.ledger["completed"][accepted.query.lane] += 1
        return record

    def response(self, target: Any):
        """Return the response sample for an accepted query or batch.

        Delivery is idempotent: repeated calls return the same immutable record
        without counting the response twice.  Missing response validity stays
        visible in the record and in ``finish`` obligations.
        """
        if isinstance(target, AcceptedBatch):
            return tuple(
                self._response_for(accepted, target) for accepted in target.queries
            )
        if isinstance(target, AcceptedQuery):
            batch = self._batches_by_cycle.get(target.accepted_cycle)
            if batch is None:
                raise TransactionValidationError(
                    f"accepted sequence {target.sequence} has no recorded batch"
                )
            matched = [item for item in batch.queries if item.sequence == target.sequence]
            if not matched:
                raise TransactionValidationError(
                    f"accepted sequence {target.sequence} is not in its recorded batch"
                )
            return self._response_for(matched[0], batch)
        if isinstance(target, OfferedQuery):
            raise TransactionValidationError(
                f"offered sequence {target.sequence} has not been accepted"
            )
        raise TypeError(
            f"response expects AcceptedQuery or AcceptedBatch, got {type(target).__name__}"
        )

    def _record_edge(self, queries, snapshot: CycleSnapshot) -> None:
        valid_lanes = {query.lane for query in queries}
        for lane in LANES:
            if snapshot.result(lane).valid and lane not in valid_lanes:
                self.ledger["unexpected"][lane] += 1

    def _cancel_outstanding(self) -> None:
        for lane in LANES:
            owed = self.outstanding[lane]
            if owed > 0:
                self.ledger["cancelled"][lane] += owed
                self.ledger["completed"][lane] += owed

    async def reset(
        self,
        cfg: Optional[Config] = None,
        *,
        warmup_cycles: int = 2,
        hold_cycles: int = 2,
    ) -> None:
        # Asynchronous reset cancels in-flight responses; do not treat the
        # cancelled obligations as responses or errors.
        for offer in self._pending_offers.values():
            self.ledger["withdrawn"][offer.query.lane] += 1
        self._pending_offers.clear()
        for sequence in self._accepted_by_sequence:
            if sequence not in self._responses:
                self._cancelled_sequences.add(sequence)
        self._cancel_outstanding()
        await self.env._reset_raw(
            cfg, warmup_cycles=warmup_cycles, hold_cycles=hold_cycles
        )

    async def step(
        self,
        *,
        queries=None,
        fill: Optional[Fill] = None,
        fence: Optional[Fence] = None,
        redirect: Optional[Redirect] = None,
        cfg: Optional[Config] = None,
        pending: Optional[Pending] = None,
    ) -> CycleSnapshot:
        """Convenience one-edge transaction: offer, accept and deliver response."""
        query_tuple = normalize_queries(queries or ())
        if not query_tuple:
            snapshot = await self.env._step_raw(
                fill=fill,
                fence=fence,
                redirect=redirect,
                cfg=cfg,
                pending=pending,
            )
            self._record_edge((), snapshot)
            return snapshot
        offers = tuple(self._offer_one(query) for query in query_tuple)
        batch = await self.accept(
            *offers,
            fill=fill,
            fence=fence,
            redirect=redirect,
            cfg=cfg,
            pending=pending,
        )
        self.response(batch)
        return batch.snapshot

    async def idle(self, cycles: int = 1) -> CycleSnapshot:
        if cycles < 1:
            raise TransactionValidationError("idle cycles must be positive")
        snapshot = None
        for _ in range(cycles):
            snapshot = await self.step()
        return snapshot  # type: ignore[return-value]

    async def set_config(self, cfg: Config, *, settle_cycles: int = 2) -> None:
        if settle_cycles < 1:
            raise TransactionValidationError("settle_cycles must be positive")
        for _ in range(settle_cycles):
            await self.step(cfg=cfg)

    async def send_query(
        self,
        lane: int,
        vaddr: int,
        from_hw_prefetch: int = 0,
        **kwargs: Any,
    ) -> CycleSnapshot:
        return await self.step(
            queries=(Query(lane=lane, vaddr=vaddr, from_hw_prefetch=from_hw_prefetch),),
            **kwargs,
        )

    async def send_queries(self, mapping: Mapping[int, Any], **kwargs: Any) -> CycleSnapshot:
        return await self.step(queries=queries_from_mapping(mapping), **kwargs)

    async def finish(self, *, timeout_cycles: int = 1, observe_cycles: int = 1) -> None:
        """Settle response obligations without resetting or inventing responses.

        TLB_3 responses have a fixed one-cycle latency, so any accepted query
        must already be completed in its response snapshot.  The observation
        window then confirms that no late or duplicate response appears on an
        idle cycle.
        """
        if timeout_cycles < 0 or observe_cycles < 1:
            raise TransactionValidationError("invalid finish window")
        if self._pending_offers:
            raise AssertionError(
                f"offered requests were never accepted: {sorted(self._pending_offers)}"
            )
        owed = self.outstanding
        if any(owed):
            raise AssertionError(f"unsettled response obligations per lane: {owed}")
        for _ in range(observe_cycles):
            snapshot = await self.idle(1)
            if any(snapshot.result(lane).valid for lane in LANES):
                raise AssertionError("late or duplicate response observed in idle window")
        if any(self.ledger["unexpected"]):
            raise AssertionError(
                f"responses observed without an accepted query: {self.ledger['unexpected']}"
            )
