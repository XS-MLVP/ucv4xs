"""Independent contract checker for the WritebackQueue environment.

The checker consumes one immutable CycleSnapshot per rising edge.  It first
gathers all request/C/D events of that cycle, then updates its independent
ledger.  Expected source ids, channel, opcode, beat data and completion
obligations come from the requested payload history and the specification
helpers in transactions.py; no DUT internal state is read.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, List, Optional, Tuple

from toffee import Scoreboard

from transactions import (
    NUM_ENTRIES,
    WritebackRequest,
    expected_release_fields,
    source_for_index,
    validate_payload,
)

from .monitor import CycleSnapshot


class CheckerError(AssertionError):
    """Base error carrying the contract checkpoint that detected it."""

    def __init__(self, checkpoint: str, message: str):
        self.checkpoint = checkpoint
        self.message = message
        super().__init__(f"[{checkpoint}] {message}")


class RequestPayloadMismatchError(CheckerError):
    pass


class CapacityError(CheckerError):
    pass


class UnexpectedResponseError(CheckerError):
    pass


class FieldMismatchError(CheckerError):
    pass


class ChannelMismatchError(CheckerError):
    pass


class DuplicateResponseError(CheckerError):
    pass


class GrantReadyMismatchError(CheckerError):
    pass


class GrantAckError(CheckerError):
    pass


class ResetRecoveryError(CheckerError):
    pass


class MissBlockMismatchError(CheckerError):
    pass


class ZeroAcceptanceError(CheckerError):
    pass


class IncompleteObligationError(CheckerError):
    pass


@dataclass(frozen=True)
class ReleaseResponseEvent:
    """One successfully compared C-channel response beat observation."""

    cycle_index: int
    channel: int
    source: int
    beat_index: int
    final_beat: bool
    opcode: int
    param: int
    size: int
    address: int
    data: int
    corrupt: int


@dataclass(frozen=True)
class GrantAckEvent:
    """One successfully compared D-channel ReleaseAck handshake."""

    cycle_index: int
    channel: int
    source: int


@dataclass
class EntryState:
    request: WritebackRequest
    source: int
    channel: int
    expected_beats: int
    beats_seen: int = 0
    c_complete: bool = False
    waiting_ack: bool = False

    @property
    def phase(self) -> str:
        if self.c_complete and self.waiting_ack:
            return "waiting_ack"
        return f"c_beats_{self.beats_seen}_of_{self.expected_beats}"


class WritebackQueueChecker:
    """Track accepted identities and compare all observed handshakes."""

    def __init__(self, coverage: Optional[Any] = None) -> None:
        self.coverage = coverage
        self._entries: Dict[int, EntryState] = {}
        self._offered: Deque[WritebackRequest] = deque()
        self._in_reset_pulse = False
        self._epoch: Optional[Dict[str, Any]] = None
        self._prev_blocked_payload: Optional[Tuple[int, ...]] = None
        self.offered_count = 0
        self.accepted_count = 0
        self.completed_count = 0
        self.release_beats = 0
        self.grant_acks = 0
        self.reset_cycles = 0
        self._reset_active = False
        self.observed_cycles = 0
        self.release_events: List[ReleaseResponseEvent] = []
        self.grant_events: List[GrantAckEvent] = []
        self.request_scoreboard = Scoreboard("writeback_queue_request")
        self.release_scoreboard = Scoreboard("writeback_queue_release")

    # ------------------------------------------------------------------
    # Read-only ledger views used by tests/finish bookkeeping.
    # ------------------------------------------------------------------
    @property
    def outstanding(self) -> Tuple[EntryState, ...]:
        return tuple(self._entries.values())

    @property
    def outstanding_sources(self) -> Tuple[int, ...]:
        return tuple(sorted(self._entries))

    @property
    def pending_offers(self) -> Tuple[WritebackRequest, ...]:
        return tuple(self._offered)

    def is_quiescent(self) -> bool:
        return not self._entries and not self._offered

    # ------------------------------------------------------------------
    # Inputs from the environment driver (offered before acceptance).
    # ------------------------------------------------------------------
    def record_offered(self, request: WritebackRequest | Dict[str, int]) -> WritebackRequest:
        if not isinstance(request, WritebackRequest):
            request = validate_payload(dict(request))
        self._offered.append(request)
        self.offered_count += 1
        return request

    # ------------------------------------------------------------------
    # Per-cycle observation / independent comparison.
    # ------------------------------------------------------------------
    def observe(self, snapshot: CycleSnapshot) -> None:
        self.observed_cycles += 1
        if snapshot.reset:
            self.reset_cycles += 1
            if not self._in_reset_pulse:
                self._begin_reset_epoch(snapshot)
            self._in_reset_pulse = True
            # Reset contract for idle/after-completion use: the state machine
            # returns to empty.  In-flight reset cancellation is open and is
            # not asserted as a correctness claim here.
            self._entries.clear()
            return

        just_recovered = False
        if self._in_reset_pulse:
            self._in_reset_pulse = False
            self._check_reset_recovery(snapshot)
            just_recovered = True

        # Capture all same-cycle handshake snapshots before mutating state.
        occupancy_before = len(self._entries)
        entries_before = tuple(self._entries.values())
        channel_counts_before = (
            sum(1 for entry in entries_before if entry.channel == 0),
            sum(1 for entry in entries_before if entry.channel == 1),
        )
        release_start = len(self.release_events)
        pending: List[Tuple[str, Dict[str, Any]]] = []

        # 1) Miss block comparison for the unambiguous subset of the open
        #    granularity contract (exact match, different block, valid=0).
        self._check_miss_block(snapshot)

        # 2) Grant ready is combinational and only high for valid/source match
        #    on an entry already waiting for D ack (pre-edge ledger state).
        self._check_grant_ready(snapshot)
        self._collect_negative_grant_samples(
            snapshot, entries_before, pending
        )

        # 3) Request acceptance uses pre-edge occupancy.
        accepted_source: Optional[int] = None
        if snapshot.req_fire:
            accepted_source = self._accept_request(snapshot)

        # 4) C responses compare against accepted entries, beat by beat.
        for channel in (0, 1):
            if snapshot.release_fires[channel]:
                self._consume_release(
                    channel,
                    snapshot.release[channel],
                    snapshot,
                    channel_counts_before,
                    pending,
                )
        for channel in (0, 1):
            release = snapshot.release[channel]
            if release.valid and not release.ready:
                self._check_stalled_release(
                    channel, release, snapshot, pending
                )

        # 5) D ReleaseAck handshakes complete voluntary=1 entries.
        for channel in (0, 1):
            if snapshot.grant_fires[channel]:
                self._consume_grant(
                    channel, snapshot.grant[channel], snapshot, pending
                )

        # 6) All comparisons for this cycle succeeded; sample formal coverage
        #    from the same monitor snapshot / consumer path.
        self._sample_cycle_coverage(
            snapshot,
            occupancy_before,
            accepted_source,
            just_recovered,
            release_start,
            pending,
        )

    def _check_reset_recovery(self, snapshot: CycleSnapshot) -> None:
        if snapshot.req_ready != 1:
            raise ResetRecoveryError(
                "reset.recover",
                f"after reset release io_req_ready={snapshot.req_ready}, expected 1",
            )
        for channel in (0, 1):
            if snapshot.release[channel].valid != 0:
                raise ResetRecoveryError(
                    "reset.recover",
                    f"after reset release release_{channel}.valid="
                    f"{snapshot.release[channel].valid}, expected 0",
                )
            if snapshot.grant[channel].ready != 0:
                raise ResetRecoveryError(
                    "reset.recover",
                    f"after reset release grant_{channel}.ready="
                    f"{snapshot.grant[channel].ready}, expected 0",
                )
        if any(snapshot.miss.blocked):
            raise ResetRecoveryError(
                "reset.recover",
                f"after reset release block_miss_req={snapshot.miss.blocked}, expected 0",
            )

    def _check_grant_ready(self, snapshot: CycleSnapshot) -> None:
        for channel in (0, 1):
            grant = snapshot.grant[channel]
            expected = 0
            if grant.valid:
                entry = self._entries.get(grant.source)
                if entry is not None and entry.waiting_ack:
                    expected = 1
            if grant.ready != expected:
                raise GrantReadyMismatchError(
                    "grant.ready",
                    f"grant_{channel}.ready={grant.ready}, expected {expected} "
                    f"(valid={grant.valid}, source={grant.source}, "
                    f"waiting_ack={sorted(e.source for e in self._entries.values() if e.waiting_ack)})",
                )

    def _accept_request(self, snapshot: CycleSnapshot) -> None:
        if not self._offered:
            raise RequestPayloadMismatchError(
                "req.accept",
                f"unexpected request acceptance addr=0x{snapshot.req_addr:x} "
                "with no offered request",
            )
        offered = self._offered[0]
        actual_payload = {
            "param": snapshot.req_param,
            "voluntary": snapshot.req_voluntary,
            "hasData": snapshot.req_hasData,
            "corrupt": snapshot.req_corrupt,
            "addr": snapshot.req_addr,
            "data": snapshot.req_data,
        }
        expected_payload = offered.to_payload()
        try:
            self.request_scoreboard.check(
                expected=expected_payload, actual=actual_payload
            )
        except AssertionError as error:
            raise RequestPayloadMismatchError(
                "req.accept",
                f"accepted request payload mismatch: {error}",
            ) from error
        self._offered.popleft()

        occupied_indices = {source - 0x11 for source in self._entries}
        free_indices = [idx for idx in range(NUM_ENTRIES) if idx not in occupied_indices]
        if not free_indices:
            raise CapacityError(
                "req.accept",
                "request accepted while all 18 release entries are occupied",
            )
        index = free_indices[0]
        source = source_for_index(index)
        self._entries[source] = EntryState(
            request=offered,
            source=source,
            channel=offered.channel,
            expected_beats=offered.beats,
        )
        self.accepted_count += 1
        return source

    def _consume_release(
        self,
        channel: int,
        release,
        snapshot: CycleSnapshot,
        channel_counts_before: Tuple[int, int],
        pending: List[Tuple[str, Dict[str, Any]]],
    ) -> None:
        source = release.source
        entry = self._entries.get(source)
        if entry is None:
            raise UnexpectedResponseError(
                "release.fire",
                f"release_{channel} fire source=0x{source:x} has no active entry",
            )
        if entry.channel != channel:
            raise ChannelMismatchError(
                "release.fire",
                f"source=0x{source:x} responded on channel {channel}, expected {entry.channel}",
            )
        if entry.beats_seen >= entry.expected_beats:
            raise DuplicateResponseError(
                "release.fire",
                f"source=0x{source:x} received extra beat {entry.beats_seen + 1} "
                f"(expected {entry.expected_beats})",
            )
        beat_index = entry.beats_seen
        request = entry.request
        expected_fields = expected_release_fields(request, entry.source, beat_index)
        actual_fields = {
            "opcode": release.opcode,
            "param": release.param,
            "size": release.size,
            "source": release.source,
            "address": release.address,
            "data": release.data,
            "corrupt": release.corrupt,
        }
        try:
            self.release_scoreboard.check(
                expected=expected_fields, actual=actual_fields
            )
        except AssertionError as error:
            raise FieldMismatchError(
                "release.fire",
                f"source=0x{source:x} channel={channel} beat={beat_index}: {error}",
            ) from error
        entry.beats_seen += 1
        self.release_beats += 1
        final_beat = entry.beats_seen == entry.expected_beats
        self.release_events.append(
            ReleaseResponseEvent(
                cycle_index=snapshot.index,
                channel=channel,
                source=source,
                beat_index=beat_index,
                final_beat=final_beat,
                opcode=release.opcode,
                param=release.param,
                size=release.size,
                address=release.address,
                data=release.data,
                corrupt=release.corrupt,
            )
        )
        pending.append(
            (
                "release",
                {
                    "compared": True,
                    "opcode": release.opcode,
                    "channel": channel,
                    "voluntary": request.voluntary,
                    "has_data": request.hasData,
                    "param": release.param,
                    "corrupt": release.corrupt,
                    "size": release.size,
                    "addr_bit6": (release.address >> 6) & 1,
                    "addr_high_bit": (release.address >> 47) & 1,
                    "source": release.source,
                },
            )
        )
        pending.append(
            (
                "multibeat",
                {
                    "compared": True,
                    "has_data": request.hasData,
                    "beat_index": beat_index,
                    "beat_count": request.beats,
                    "stall": 0,
                    "last_beat": int(final_beat),
                    "data_zero": int(release.data == 0),
                },
            )
        )
        pending.append(
            (
                "arb",
                {
                    "compared": True,
                    "lock_active": int(bool(request.hasData)),
                    "channel": channel,
                    "multi_entry": int(channel_counts_before[channel] > 1),
                    "has_data": request.hasData,
                },
            )
        )
        if final_beat:
            entry.c_complete = True
            if request.voluntary == 0:
                pending.append(
                    (
                        "ack",
                        {
                            "compared": True,
                            "release_complete": 1,
                            "ack_kind": 4,
                            "voluntary": 0,
                            "has_data": request.hasData,
                            "channel": channel,
                        },
                    )
                )
                del self._entries[source]
                self.completed_count += 1
            else:
                entry.waiting_ack = True

    def _consume_grant(
        self,
        channel: int,
        grant,
        snapshot: CycleSnapshot,
        pending: List[Tuple[str, Dict[str, Any]]],
    ) -> None:
        source = grant.source
        entry = self._entries.get(source)
        if entry is None or not entry.waiting_ack:
            raise GrantAckError(
                "grant.fire",
                f"grant_{channel} fire source=0x{source:x} does not match a "
                "waiting entry",
            )
        pending.append(
            (
                "ack",
                {
                    "compared": True,
                    "release_complete": 1,
                    "ack_kind": 0,
                    "voluntary": entry.request.voluntary,
                    "has_data": entry.request.hasData,
                    "channel": channel,
                },
            )
        )
        del self._entries[source]
        self.grant_acks += 1
        self.completed_count += 1
        self.grant_events.append(
            GrantAckEvent(
                cycle_index=snapshot.index,
                channel=channel,
                source=source,
            )
        )

    # ------------------------------------------------------------------
    # Additional independent comparisons and coverage sampling helpers
    # ------------------------------------------------------------------
    def _check_miss_block(self, snapshot: CycleSnapshot) -> None:
        entries = tuple(self._entries.values())
        for lane in range(4):
            valid = snapshot.miss.valid[lane]
            bits = snapshot.miss.bits[lane]
            if not valid:
                expected = 0
            else:
                exact = any(entry.request.addr == bits for entry in entries)
                same_block = any(
                    (entry.request.addr >> 6) == (bits >> 6)
                    for entry in entries
                )
                if exact != same_block:
                    # Same-block different-offset granularity is open/deferred;
                    # do not assert a granularity choice here.
                    continue
                expected = int(exact)
            actual = snapshot.miss.blocked[lane]
            if actual != expected:
                raise MissBlockMismatchError(
                    "miss.block",
                    f"block_miss_req_{lane}={actual}, expected {expected} "
                    f"(valid={valid}, bits=0x{bits:x})",
                )

    def _collect_negative_grant_samples(
        self,
        snapshot: CycleSnapshot,
        entries_before: Tuple[EntryState, ...],
        pending: List[Tuple[str, Dict[str, Any]]],
    ) -> None:
        by_source = {entry.source: entry for entry in entries_before}
        for channel in (0, 1):
            grant = snapshot.grant[channel]
            if grant.valid:
                if grant.fire:
                    continue
                entry = by_source.get(grant.source)
                if entry is not None:
                    if entry.waiting_ack:
                        continue
                    ack_kind = 3  # premature ack for accepted not-waiting entry
                    reference = entry
                else:
                    ack_kind = 1  # wrong source
                    reference = next(
                        (e for e in entries_before if e.waiting_ack), None
                    )
                if reference is None:
                    continue
                pending.append(
                    (
                        "ack",
                        {
                            "compared": True,
                            "release_complete": 0,
                            "ack_kind": ack_kind,
                            "voluntary": reference.request.voluntary,
                            "has_data": reference.request.hasData,
                            "channel": channel,
                        },
                    )
                )
            elif grant.source != 0:
                reference = by_source.get(grant.source)
                if reference is None:
                    reference = next(
                        (e for e in entries_before if e.waiting_ack), None
                    )
                if reference is None:
                    continue
                pending.append(
                    (
                        "ack",
                        {
                            "compared": True,
                            "release_complete": 0,
                            "ack_kind": 2,  # valid low with source probe
                            "voluntary": reference.request.voluntary,
                            "has_data": reference.request.hasData,
                            "channel": channel,
                        },
                    )
                )

    def _check_stalled_release(
        self,
        channel: int,
        release,
        snapshot: CycleSnapshot,
        pending: List[Tuple[str, Dict[str, Any]]],
    ) -> None:
        entry = self._entries.get(release.source)
        if entry is None:
            return
        if entry.channel != channel:
            raise ChannelMismatchError(
                "release.hold",
                f"source=0x{release.source:x} asserted valid on channel {channel}, "
                f"expected {entry.channel}",
            )
        if entry.beats_seen >= entry.expected_beats:
            return
        expected = expected_release_fields(
            entry.request, entry.source, entry.beats_seen
        )
        actual = {
            "opcode": release.opcode,
            "param": release.param,
            "size": release.size,
            "source": release.source,
            "address": release.address,
            "data": release.data,
            "corrupt": release.corrupt,
        }
        if actual != expected:
            raise FieldMismatchError(
                "release.hold",
                f"source=0x{release.source:x} channel={channel} "
                f"beat={entry.beats_seen} stalled payload mismatch: "
                f"expected {expected}, observed {actual}",
            )
        pending.append(
            (
                "multibeat",
                {
                    "compared": True,
                    "has_data": entry.request.hasData,
                    "beat_index": entry.beats_seen,
                    "beat_count": entry.expected_beats,
                    "stall": 1,
                    "last_beat": 0,
                    "data_zero": int(release.data == 0),
                },
            )
        )

    def _epoch_fields(self, snapshot: CycleSnapshot, epoch: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "compared": True,
            "reset_active": int(bool(snapshot.reset)),
            "post_reset_ready": int(snapshot.req_ready),
            "post_reset_release_valid": int(any(r.valid for r in snapshot.release)),
            "post_reset_grant_ready": int(any(g.ready for g in snapshot.grant)),
            "post_reset_block": int(any(snapshot.miss.blocked)),
            "phase": int(epoch["phase"]),
        }

    def _begin_reset_epoch(self, snapshot: CycleSnapshot) -> None:
        self._epoch = {
            "phase": 1 if self.completed_count > 0 else 0,
            "first_source": None,
            "pending": [],
            "seen": set(),
        }
        if self.coverage is not None:
            self._record_epoch_event(snapshot, self._epoch)

    def _record_epoch_event(self, snapshot: CycleSnapshot, epoch: Dict[str, Any]) -> None:
        if self.coverage is None:
            return
        fields = self._epoch_fields(snapshot, epoch)
        if epoch["first_source"] is not None:
            fields["first_source"] = epoch["first_source"]
            self.coverage.sample_reset(fields)
        else:
            epoch["pending"].append(fields)

    def _flush_epoch(self, epoch: Dict[str, Any]) -> None:
        if self.coverage is None:
            return
        source = epoch["first_source"]
        for fields in epoch["pending"]:
            sample = dict(fields)
            sample["first_source"] = source
            self.coverage.sample_reset(sample)
        epoch["pending"].clear()

    def _sample_cycle_coverage(
        self,
        snapshot: CycleSnapshot,
        occupancy_before: int,
        accepted_source: Optional[int],
        just_recovered: bool,
        release_start: int,
        pending: List[Tuple[str, Dict[str, Any]]],
    ) -> None:
        if self.coverage is None:
            return
        coverage = self.coverage
        blocked_now = bool(snapshot.req_valid and not snapshot.req_ready)
        payload_key = (
            snapshot.req_param,
            snapshot.req_voluntary,
            snapshot.req_hasData,
            snapshot.req_corrupt,
            snapshot.req_addr,
            snapshot.req_data,
        )
        valid_ready_hold = blocked_now and self._prev_blocked_payload == payload_key
        self._prev_blocked_payload = payload_key if blocked_now else None
        coverage.sample_request(
            {
                "compared": True,
                "req_valid": snapshot.req_valid,
                "req_ready": snapshot.req_ready,
                "addr_bit6": (snapshot.req_addr >> 6) & 1,
                "param": snapshot.req_param,
                "voluntary": snapshot.req_voluntary,
                "has_data": snapshot.req_hasData,
                "corrupt": snapshot.req_corrupt,
                "occupancy": occupancy_before,
                "source": accepted_source,
                "valid_ready_hold": valid_ready_hold,
            }
        )
        for kind, fields in pending:
            if kind == "release":
                coverage.sample_release(fields)
            elif kind == "ack":
                coverage.sample_ack(fields)
            elif kind == "multibeat":
                coverage.sample_multibeat(fields)
            elif kind == "arb":
                coverage.sample_arb(fields)

        epoch = self._epoch
        if epoch is None:
            return
        if just_recovered:
            self._record_epoch_event(snapshot, epoch)
        new_releases = self.release_events[release_start:]
        if epoch["first_source"] is None and new_releases:
            epoch["first_source"] = new_releases[0].source
            fields = self._epoch_fields(snapshot, epoch)
            fields["first_source"] = epoch["first_source"]
            epoch["pending"].append(fields)
            self._flush_epoch(epoch)
        if snapshot.req_ready == 0 and "ready_low" not in epoch["seen"]:
            epoch["seen"].add("ready_low")
            self._record_epoch_event(snapshot, epoch)
        if any(snapshot.grant[ch].ready for ch in (0, 1)) and "grant_ready" not in epoch["seen"]:
            epoch["seen"].add("grant_ready")
            self._record_epoch_event(snapshot, epoch)
        if any(snapshot.miss.blocked) and "block_high" not in epoch["seen"]:
            epoch["seen"].add("block_high")
            self._record_epoch_event(snapshot, epoch)

    # ------------------------------------------------------------------
    # Completion obligations (no implicit flush/reset/response synthesis).
    # ------------------------------------------------------------------
    def assert_no_pending_offers(self) -> None:
        if self._offered:
            offers = ", ".join(
                f"addr=0x{req.addr:x}" for req in self._offered
            )
            raise ZeroAcceptanceError(
                "finish",
                f"offered request(s) were never accepted: {offers}",
            )

    def assert_complete(self) -> None:
        self.assert_no_pending_offers()
        if self._entries:
            details = ", ".join(
                f"source=0x{entry.source:x} phase={entry.phase}"
                for entry in sorted(self._entries.values(), key=lambda item: item.source)
            )
            raise IncompleteObligationError(
                "finish",
                f"outstanding obligations remain: {details}",
            )
        if self.accepted_count != self.completed_count:
            raise IncompleteObligationError(
                "finish",
                f"accepted={self.accepted_count} != completed={self.completed_count}",
            )

    def finish(self) -> None:
        self.assert_complete()


__all__ = [
    "CapacityError",
    "ChannelMismatchError",
    "CheckerError",
    "DuplicateResponseError",
    "EntryState",
    "FieldMismatchError",
    "GrantAckError",
    "GrantAckEvent",
    "GrantReadyMismatchError",
    "IncompleteObligationError",
    "MissBlockMismatchError",
    "ReleaseResponseEvent",
    "RequestPayloadMismatchError",
    "ResetRecoveryError",
    "UnexpectedResponseError",
    "WritebackQueueChecker",
    "ZeroAcceptanceError",
]
